#!/usr/bin/env python3
"""Post-GA analysis: bootstrap AUC CI, secondary targets, precision/recall,
soft-routing expert blend (leave-fold-out params), validation AUC once.
No test access. Validation not used for combo selection."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path.home() / "workspace/airbnb-autoresearch-prepared"
sys.path.insert(0, str(ROOT / "external_features/scripts"))
sys.path.insert(0, str(Path(__file__).parent))
from ga_high_autonomy import Data, build_matrix  # noqa: E402
from ga_auc_search import Evaluator, load_folds, auc, engineered, COLS, GENOME  # noqa: E402
from catboost import CatBoostClassifier  # noqa: E402

OUT = ROOT / "tail_research/auc_search/results"
rng = np.random.default_rng(7)

def boot_auc_ci(y, s, n=2000):
    pos, neg = s[y == 1], np.sort(s[y == 0])
    vals = []
    for _ in range(n):
        ps = rng.choice(pos, len(pos))
        ns = np.sort(rng.choice(neg, len(neg)))
        lo = np.searchsorted(ns, ps, side="left")
        hi = np.searchsorted(ns, ps, side="right")
        vals.append(((lo + hi) / 2).sum() / (len(pos) * len(neg)))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]

def band_metrics(y, p):
    bands = {"overall": np.ones(len(y), bool), "P0-P50": y <= 125,
             "P50-P90": (y > 125) & (y <= 306), "P0-P90": y <= 306,
             "P90-P99": (y > 306) & (y <= 999), "P99+": y > 999,
             "999-2500": (y > 999) & (y <= 2500), ">2500": y > 2500}
    out = {}
    for k, m in bands.items():
        e = p[m] - y[m]
        out[k] = dict(n=int(m.sum()), mae=float(np.mean(np.abs(e))), bias=float(np.mean(e)))
    out["overall"].update(rmse=float(np.sqrt(np.mean((p - y) ** 2))),
                           r2=float(1 - np.sum((p - y) ** 2) / np.sum((y - y.mean()) ** 2)))
    return out

def paired_boot(y, p_new, p_base, mask, n=2000):
    idx = np.where(mask)[0]
    d = np.abs(p_new[idx] - y[idx]) - np.abs(p_base[idx] - y[idx])
    vals = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n)]
    return dict(delta_mae=float(d.mean()),
                ci95=[float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))], n=int(len(idx)))

def main():
    S = json.loads((OUT / "ga_state.json").read_text())
    D = Data()
    d = np.load(ROOT / "final_model_trial17/backup_staging/ga_oof_trial17_pred.npz")
    fold = np.full(len(D.y), -1); fold[d["idx"]] = d["fold"]
    folds = load_folds(D, fold)
    ev = Evaluator(D, folds); pool = ev.pool
    results = S["results"]
    parsi = {k: r for k, r in results.items() if r["nfeat"] <= 60}
    best_parsi_key = max(parsi, key=lambda k: parsi[k]["fitness"])
    best_auc_key = max(results, key=lambda k: results[k]["auc"])
    full_key = [k for k, r in results.items() if r["origin"] == "full194"][0]
    picks = {"best_parsimonious": best_parsi_key, "best_auc": best_auc_key, "full194": full_key}
    report = dict(stop_reason=S["stop_reason"], eval_count=S["eval_count"], gen=S["gen"],
                  restarts=S["restarts"], gen_best_history=S["gen_best_history"],
                  pareto=[results[k] for k in S["pareto"]], picks={})
    oof_probs = {}
    for label, k in picks.items():
        r = results[k]
        idxs = [pool.index(f) for f in r["features"]]
        # OOF prob for ALL rows: train on primary subset of fit folds
        names = r["features"]; cat = [n for n in names if n in ev.cat]
        oof = np.full(len(D.y), np.nan)
        for Xf, Xe, _, fit, ev_idx in folds:
            fm = ev.keep[fit]
            m = CatBoostClassifier(iterations=r["params"]["iterations"], depth=r["params"]["depth"],
                learning_rate=r["params"]["lr"], l2_leaf_reg=r["params"]["l2"],
                auto_class_weights=("Balanced" if r["params"]["balanced"] else None),
                random_seed=2024, thread_count=2, verbose=False, allow_writing_files=False,
                loss_function="Logloss")
            m.fit(Xf.loc[fm, names], ev.lab[fit][fm], cat_features=cat)
            oof[ev_idx] = m.predict_proba(Xe[names], thread_count=2)[:, 1]
        oof_probs[label] = oof
        y = D.y
        targets = {
            "primary_999_2500_vs_306_999": (ev.pos, ev.neg),
            "gt999_vs_rest": (y > 999, y <= 999),
            "lux_vs_le999_excl_gt2500": (ev.pos, y <= 999),
            "gt306_vs_rest": (y > 306, y <= 306),
            "gt500_vs_306_500": (y > 500, (y > 306) & (y <= 500)),
        }
        t_out = {}
        for tn, (pos, neg) in targets.items():
            keep = pos | neg; lab = pos[keep].astype(int)
            t_out[tn] = dict(n_pos=int(pos.sum()), n_neg=int(neg.sum()),
                             auc=auc(lab, oof[keep]), ci95=boot_auc_ci(lab, oof[keep]))
        # precision/recall on primary at thresholds
        pr = {}
        for thr in [0.3, 0.5, 0.7, 0.9]:
            pred = oof[ev.keep] >= thr; lab = ev.lab[ev.keep]
            tp = int((pred & (lab == 1)).sum()); fp = int((pred & (lab == 0)).sum())
            fn = int((~pred & (lab == 1)).sum())
            pr[str(thr)] = dict(tp=tp, fp=fp, fn=fn,
                                precision=tp / max(tp + fp, 1), recall=tp / max(tp + fn, 1))
        report["picks"][label] = dict(key=k, auc=r["auc"], fitness=r["fitness"],
            fold_aucs=r["fold_aucs"], nfeat=r["nfeat"], features=r["features"],
            params=r["params"], origin=r["origin"], gen=r["gen"],
            targets=t_out, precision_recall_primary=pr,
            prob_gt2500_median=float(np.median(oof[y > 2500])),
            prob_gt2500_mean=float(np.mean(oof[y > 2500])))
        print(label, r["nfeat"], round(r["auc"], 4), t_out["primary_999_2500_vs_306_999"], flush=True)
    np.savez(OUT / "oof_probs.npz", y=D.y, fold=fold, **oof_probs)
    # ---- routing with best parsimonious p ----
    t17 = pd.read_csv(ROOT / "tail_research/oof/trial17_oof_per_row.csv")
    exp = pd.read_csv(ROOT / "tail_research/oof/expert_per_row.csv")
    ids = [r["id"] for r in D.tr]
    base = t17.assign(id=t17.id.astype(str)).set_index("id").loc[ids, "pred"].values.astype(float)
    expert = exp.assign(id=exp.id.astype(str)).set_index("id").loc[ids, "pred"].values.astype(float)
    p = oof_probs["best_parsimonious"]; y = D.y
    def route_pred(kind, par, pp, bb, ee):
        if kind == "expert_blend":
            a, thr, wmax = par
            w = np.clip(a * (pp - thr), 0, wmax)
            return (1 - w) * bb + w * ee
        else:  # multiplicative calibration by p
            c, = par
            return bb * (1 + c * pp)
    grids = [("expert_blend", (a, thr, wmax)) for a in [0.5, 1, 2, 4]
             for thr in [0.3, 0.5, 0.7] for wmax in [0.25, 0.5, 1.0]] + \
            [("calib_mult", (c,)) for c in [0.05, 0.1, 0.2, 0.4]]
    routed = np.full(len(y), np.nan); chosen = {}
    for k in range(5):
        tr_m, te_m = fold != k, fold == k
        best = None
        for kind, par in grids:
            pred_tr = route_pred(kind, par, p[tr_m], base[tr_m], expert[tr_m])
            mae = np.mean(np.abs(pred_tr - y[tr_m]))
            if best is None or mae < best[0]:
                best = (mae, kind, par)
        chosen[str(k)] = [best[1], list(best[2])]
        routed[te_m] = route_pred(best[1], best[2], p[te_m], base[te_m], expert[te_m])
    # also routing with full194 p for comparison
    p_full = oof_probs["full194"]; routed_full = np.full(len(y), np.nan); chosen_full = {}
    for k in range(5):
        tr_m, te_m = fold != k, fold == k; best = None
        for kind, par in grids:
            pred_tr = route_pred(kind, par, p_full[tr_m], base[tr_m], expert[tr_m])
            mae = np.mean(np.abs(pred_tr - y[tr_m]))
            if best is None or mae < best[0]:
                best = (mae, kind, par)
        chosen_full[str(k)] = [best[1], list(best[2])]
        routed_full[te_m] = route_pred(best[1], best[2], p_full[te_m], base[te_m], expert[te_m])
    moe = pd.read_csv(ROOT / "tail_research/oof/moe_expert_lfo_per_row.csv")
    moe_pred = moe.assign(id=moe.id.astype(str)).set_index("id").loc[ids, "pred"].values.astype(float)
    report["routing_oof"] = dict(
        chosen=chosen, chosen_full194=chosen_full,
        trial17=band_metrics(y, base), routed_parsimonious=band_metrics(y, routed),
        routed_full194=band_metrics(y, routed_full), moe_prev=band_metrics(y, moe_pred),
        paired_vs_trial17={b: paired_boot(y, routed, base, m) for b, m in
            [("overall", np.ones(len(y), bool)), ("P0-P90", y <= 306),
             ("P90-P99", (y > 306) & (y <= 999)), ("P99+", y > 999)]},
        paired_full_vs_trial17={b: paired_boot(y, routed_full, base, m) for b, m in
            [("overall", np.ones(len(y), bool)), ("P0-P90", y <= 306),
             ("P90-P99", (y > 306) & (y <= 999)), ("P99+", y > 999)]})
    pd.DataFrame(dict(id=ids, fold=fold, y=y, p_parsimonious=p, p_full194=p_full,
                      trial17=base, expert=expert, routed=routed,
                      routed_full194=routed_full)).to_csv(OUT / "routing_oof_per_row.csv", index=False)
    # ---- validation AUC once (best parsimonious + full194) ----
    fit_all = np.arange(len(y))
    Xf, Xe, cat_idx, _ = build_matrix(D, GENOME, fit_all, np.array([], int), "valid")
    def to_df(X):
        df = pd.DataFrame(X, columns=COLS)
        for j, c in enumerate(COLS):
            df[c] = df[c].astype(str) if j in cat_idx else pd.to_numeric(df[c], errors="coerce").astype(float)
        return pd.concat([df, engineered(df)], axis=1)
    Xtr, Xva = to_df(Xf), to_df(Xe)
    vy = D.vy
    val_out = {}
    for label in ["best_parsimonious", "full194"]:
        r = results[picks[label]]; names = r["features"]
        cat = [n for n in names if n in ev.cat]
        m = CatBoostClassifier(iterations=r["params"]["iterations"], depth=r["params"]["depth"],
            learning_rate=r["params"]["lr"], l2_leaf_reg=r["params"]["l2"],
            auto_class_weights=("Balanced" if r["params"]["balanced"] else None),
            random_seed=2024, thread_count=2, verbose=False, allow_writing_files=False,
            loss_function="Logloss")
        m.fit(Xtr.loc[ev.keep, names], ev.lab[ev.keep], cat_features=cat)
        pv = m.predict_proba(Xva[names], thread_count=2)[:, 1]
        pos = (vy > 999) & (vy <= 2500); neg = (vy > 306) & (vy <= 999); keep = pos | neg
        lab = pos[keep].astype(int)
        val_out[label] = dict(n_pos=int(pos.sum()), n_neg=int(neg.sum()),
                              auc_primary=auc(lab, pv[keep]),
                              ci95=boot_auc_ci(lab, pv[keep]),
                              auc_gt999_vs_rest=auc((vy > 999).astype(int), pv))
        np.savez(OUT / f"validation_prob_{label}.npz", prob=pv, vy=vy)
        print("validation", label, val_out[label], flush=True)
    report["validation_auc_once"] = val_out
    (OUT / "analysis_results.json").write_text(json.dumps(report, indent=1))
    print("WROTE", OUT / "analysis_results.json")

if __name__ == "__main__":
    main()

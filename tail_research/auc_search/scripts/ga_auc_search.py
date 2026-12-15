#!/usr/bin/env python3
"""GA search for high-AUC feature combos: true luxury 999<price<=2500
vs 306<price<=999 (primary). Fitness = grouped 5-fold OOF AUC - 0.0002*nfeat.
Extinction conditions pre-registered in ../DESIGN_AND_EXTINCTION.md:
 budget <=300 evals, <=2 chunks (1080s foreground each);
 stagnation: 4 gens best fitness improvement <0.005 -> stop;
 success: OOF AUC>0.75 and bootstrap CI lower>0.70 -> stop, go routing;
 extinction: diversity (mean pairwise Jaccard dist) <0.10 or 3 gens no new
 Pareto combo -> restart once; second trigger -> terminate;
 hard deadline 2026-12-16 02:00 Asia/Taipei.
Resumable: state saved after every individual; interrupted individual is
re-evaluated with identical genome/params (not skipped).
Usage: ga_auc_search.py --max-secs 1080
"""
import argparse, hashlib, itertools, json, pickle, sys, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path.home() / "workspace/airbnb-autoresearch-prepared"
sys.path.insert(0, str(ROOT / "external_features/scripts"))
from ga_high_autonomy import Data, build_matrix  # noqa: E402
from catboost import CatBoostClassifier  # noqa: E402

OUT = ROOT / "tail_research/auc_search/results"; OUT.mkdir(parents=True, exist_ok=True)
META = json.loads((ROOT / "final_model_trial17/model/metadata.json").read_text())
GENOME, COLS = META["genome"], META["feature_names"]
TPE = timezone(timedelta(hours=8))
HARD_DEADLINE = datetime(2026, 12, 16, 2, 0, tzinfo=TPE)
MAX_EVALS = 300

def auc(y, s):
    y = np.asarray(y); s = np.asarray(s, float)
    ok = ~np.isnan(s); y, s = y[ok], s[ok]
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s), float); ranks[order] = np.arange(1, len(s) + 1)
    ss, r = s[order], ranks[order].copy(); i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            r[i:j + 1] = r[i:j + 1].mean()
        i = j + 1
    ranks[order] = r
    n1 = int(y.sum()); n0 = len(y) - n1
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

def engineered(df):
    """Row-wise interactions from numeric Trial17 columns. Returns DataFrame."""
    g = lambda c: pd.to_numeric(df[c], errors="coerce") if c in df else pd.Series(np.nan, index=df.index)
    lux_amen = ["amen_doorman","amen_elevator","amen_gym","amen_pool","amen_hot_tub",
                "amen_rooftop","amen_sauna","amen_piano","amen_building_staff",
                "amen_fireplace","amen_bathtub","amen_sound_system"]
    kw_lux = ["desc_kw_luxury","desc_kw_penthouse","desc_kw_elegant","desc_kw_stunning",
              "desc_kw_designer","desc_kw_skyline","desc_kw_view","desc_kw_terrace",
              "desc_kw_doorman","desc_kw_elevator","desc_kw_gym","desc_kw_pool",
              "desc_kw_fireplace","desc_kw_rooftop","desc_kw_balcony"]
    E = {}
    E["eng_luxury_amen_sum"] = sum(g(c).fillna(0) for c in lux_amen)
    E["eng_luxury_amen_x_accomm"] = E["eng_luxury_amen_sum"] * g("accommodates")
    E["eng_luxury_amen_x_bath"] = E["eng_luxury_amen_sum"] * g("bathrooms_num")
    E["eng_amen_per_accomm"] = g("amenities_count") / (g("accommodates") + 1)
    E["eng_bath_per_accomm"] = g("bathrooms_num") / (g("accommodates") + 1)
    E["eng_bath_x_bedrooms"] = g("bathrooms_num") * g("detailed_bedrooms")
    E["eng_accomm_x_bath"] = g("accommodates") * g("bathrooms_num")
    E["eng_accomm_x_bedrooms"] = g("accommodates") * g("detailed_bedrooms")
    E["eng_beds_x_bath"] = g("detailed_beds") * g("bathrooms_num")
    E["eng_kw_luxury_sum"] = sum(g(c).fillna(0) for c in kw_lux)
    E["eng_kw_luxury_x_amen"] = E["eng_kw_luxury_sum"] * g("amenities_luxury_count")
    E["eng_desc_len_x_kw"] = np.log1p(g("description_len").fillna(0)) * (E["eng_kw_luxury_sum"] + 1)
    E["eng_superhost_x_listings"] = g("host_is_superhost") * np.log1p(g("host_total_listings_count").fillna(0))
    E["eng_rating_x_reviews"] = g("rating") * np.log1p(g("number_of_reviews").fillna(0))
    E["eng_avail365_x_instant"] = g("availability_365") * g("instant_bookable")
    E["eng_min_nights_avg_x_max"] = g("minimum_nights_avg_ntm") * np.log1p(g("maximum_nights_capped").fillna(0))
    for c in ["dist_ues","dist_central_park","dist_times_sq","dist_fidi","dist_williamsburg"]:
        E[f"eng_inv_{c}"] = 1.0 / (1.0 + g(c).fillna(g(c).median()))
        E[f"eng_inv_{c}_x_luxury"] = E[f"eng_inv_{c}"] * (E["eng_luxury_amen_sum"] + 1)
    E["eng_latlon_x_accomm"] = g("latlon") * g("accommodates")
    E["eng_kmeans_margin_x_dist"] = g("kmeans_margin") * g("kmeans_dist")
    E["eng_occupancy_x_avail"] = g("estimated_occupancy_l365d") * g("availability_365")
    E["eng_reviews_ltm_x_rating"] = g("number_of_reviews_ltm") * g("rating")
    E["eng_private_bath_x_accomm"] = g("bath_private") * g("accommodates")
    E["eng_shared_bath_x_accomm"] = g("bath_shared") * g("accommodates")
    E["eng_guests_x_bath"] = g("guests_included") * g("bathrooms_num")
    E["eng_amen_count_x_bath"] = g("amenities_count") * g("bathrooms_num")
    E["eng_luxury_count_sq"] = g("amenities_luxury_count") ** 2
    E["eng_bathrooms_sq"] = g("bathrooms_num") ** 2
    E["eng_accomm_sq"] = g("accommodates") ** 2
    E["eng_host_years_x_super"] = g("hosts_time_as_host_years") * g("host_is_superhost")
    E["eng_verif_x_super"] = g("host_verifications_count") * g("host_is_superhost")
    return pd.DataFrame(E, index=df.index)

def load_folds(D, fold):
    cachef = Path("/tmp/fold_matrices.pkl")
    if cachef.exists():
        folds = pickle.loads(cachef.read_bytes())
    else:
        folds = []
        for k in range(5):
            fit = np.where(fold != k)[0]; ev = np.where(fold == k)[0]
            Xf, Xe, cat, _ = build_matrix(D, GENOME, fit, ev, k)
            def to_df(X):
                df = pd.DataFrame(X, columns=COLS)
                for j, c in enumerate(COLS):
                    df[c] = df[c].astype(str) if j in cat else pd.to_numeric(df[c], errors="coerce").astype(float)
                return df
            folds.append((to_df(Xf), to_df(Xe), [COLS[j] for j in cat], fit, ev))
        cachef.write_bytes(pickle.dumps(folds))
    out = []
    for Xf, Xe, cat, fit, ev in folds:
        out.append((pd.concat([Xf, engineered(Xf)], axis=1),
                    pd.concat([Xe, engineered(Xe)], axis=1), cat, fit, ev))
    return out

class Evaluator:
    def __init__(self, D, folds):
        self.y = D.y; self.folds = folds
        self.pos = (D.y > 999) & (D.y <= 2500)
        self.neg = (D.y > 306) & (D.y <= 999)
        self.keep = self.pos | self.neg
        self.lab = self.pos.astype(int)
        self.pool = list(folds[0][0].columns)
        self.cat = set(folds[0][2])
    def evaluate(self, idxs, params, return_oof=False):
        names = [self.pool[i] for i in idxs]
        cat = [n for n in names if n in self.cat]
        oof = np.full(len(self.y), np.nan); fold_aucs = []
        for Xf, Xe, _, fit, ev in self.folds:
            fm, em = self.keep[fit], self.keep[ev]
            m = CatBoostClassifier(
                iterations=params["iterations"], depth=params["depth"],
                learning_rate=params["lr"], l2_leaf_reg=params["l2"],
                auto_class_weights=("Balanced" if params["balanced"] else None),
                random_seed=2024, thread_count=2, verbose=False,
                allow_writing_files=False, loss_function="Logloss")
            m.fit(Xf.loc[fm, names], self.lab[fit][fm], cat_features=cat)
            p = m.predict_proba(Xe.loc[em, names], thread_count=2)[:, 1]
            oof[ev[em]] = p
            fold_aucs.append(auc(self.lab[ev][em], p))
        a = auc(self.lab[self.keep], oof[self.keep])
        if return_oof:
            return a, fold_aucs, oof
        return a, fold_aucs

def key_of(ind):
    return hashlib.sha256(json.dumps(ind, sort_keys=True).encode()).hexdigest()[:16]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max-secs", type=float, default=1080)
    args = ap.parse_args(); t_start = time.time()
    print("start", datetime.now(TPE).isoformat(), flush=True)
    D = Data()
    d = np.load(ROOT / "final_model_trial17/backup_staging/ga_oof_trial17_pred.npz")
    fold = np.full(len(D.y), -1); fold[d["idx"]] = d["fold"]
    folds = load_folds(D, fold)
    ev = Evaluator(D, folds); pool = ev.pool
    print(f"pool={len(pool)} pos={ev.pos.sum()} neg={ev.neg.sum()}", flush=True)
    state_f = OUT / "ga_state.json"
    if state_f.exists():
        S = json.loads(state_f.read_text())
        print(f"resume gen={S['gen']} evals={S['eval_count']} best={S['best_auc']:.4f}", flush=True)
    else:
        rng = np.random.default_rng(20261215)
        # univariate AUC (pooled, seed construction only) using fold0 fit matrix rows mapped back is complex;
        # use detailed train csv numeric columns for ranking seeds approximately via pool names present there.
        det = pd.read_csv(ROOT / "external_features/detailed_features_train.csv")
        # align det to D order via id
        ids = [r["id"] for r in D.tr]
        det["id"] = det["id"].astype(str)
        det = det.set_index("id").loc[ids].reset_index()
        uni = {}
        for c in pool:
            if c in det.columns:
                v = pd.to_numeric(det[c], errors="coerce").values
                m = ev.keep & ~np.isnan(v)
                if m.sum() > 100 and len(np.unique(v[m])) > 1:
                    uni[c] = max(auc(ev.lab[m], v[m]), auc(ev.lab[m], -v[m]))
        ranked = sorted(uni, key=uni.get, reverse=True)
        (OUT / "univariate_auc.json").write_text(json.dumps(
            {"note": "pooled descriptive, seed construction only", "auc": uni}, indent=1))
        print("univariate top", [(c, round(uni[c],3)) for c in ranked[:10]], flush=True)
        def idxs(names): return sorted(pool.index(n) for n in names if n in pool)
        base_params = dict(iterations=500, depth=6, lr=0.05, l2=3.0, balanced=True)
        small_params = dict(iterations=300, depth=5, lr=0.05, l2=3.0, balanced=True)
        seeds = []
        seeds.append(dict(idxs=list(range(len(COLS))), params=base_params, origin="full194"))
        seeds.append(dict(idxs=idxs(ranked[:20]), params=small_params, origin="uni_top20"))
        seeds.append(dict(idxs=idxs(ranked[:40]), params=small_params, origin="uni_top40"))
        seeds.append(dict(idxs=idxs([c for c in pool if c.startswith("amen_") or "luxury" in c]), params=small_params, origin="amenities_luxury"))
        seeds.append(dict(idxs=idxs(["accommodates","bathrooms_num","bath_shared","bath_private","detailed_bedrooms","detailed_beds","guests_included","numeric_bedrooms","bedrooms","beds","baths","room_type","eng_bath_per_accomm","eng_accomm_x_bath","eng_bath_x_bedrooms"]), params=small_params, origin="capacity"))
        seeds.append(dict(idxs=idxs([c for c in pool if c.startswith("desc_kw") or c in ("description_len","description_words","name_len","eng_kw_luxury_sum")]), params=small_params, origin="text"))
        seeds.append(dict(idxs=idxs([c for c in pool if c.startswith("dist_") or c in ("neighbourhood_group","neighbourhood","latitude","longitude","lat","lon","latlon","kmeans32","kmeans_dist","kmeans_margin") or c.startswith("eng_inv")]), params=small_params, origin="location"))
        seeds.append(dict(idxs=idxs([c for c in pool if c.startswith("host") or c in ("instant_bookable","availability_365","minimum_nights_avg_ntm","maximum_nights_capped","agent_stay_tier_v1","license")]), params=small_params, origin="host_booking"))
        seeds.append(dict(idxs=idxs([c for c in pool if c.startswith("eng_")]), params=small_params, origin="engineered_only"))
        weights = np.array([max(uni.get(c, 0.55) - 0.45, 0.02) for c in pool]); weights /= weights.sum()
        while len(seeds) < 24:
            k = int(rng.integers(12, 51))
            chosen = sorted(rng.choice(len(pool), size=k, replace=False, p=weights).tolist())
            seeds.append(dict(idxs=chosen, params=dict(
                iterations=int(rng.choice([300, 500])), depth=int(rng.choice([4, 5, 6])),
                lr=float(rng.choice([0.03, 0.05])), l2=float(rng.choice([3.0, 10.0])),
                balanced=bool(rng.integers(0, 2))), origin="random_seed"))
        S = dict(gen=0, population=seeds, results={}, eval_count=0, best_auc=0.0,
                 best_key=None, gen_best_history=[], pareto=[], restarts=0,
                 gens_since_pareto=0, stop_reason=None, pool=pool)
        state_f.write_text(json.dumps(S))
    rng = np.random.default_rng(20261215 + S["gen"] * 1000 + S["eval_count"])
    def save(): state_f.write_text(json.dumps(S))
    def pareto_update():
        pts = [(r["auc"], -r["nfeat"], k) for k, r in S["results"].items()]
        front = []
        for a, nf, k in pts:
            if not any(a2 >= a and nf2 >= nf and (a2 > a or nf2 > nf) for a2, nf2, _ in pts):
                front.append(k)
        new = [k for k in front if k not in S["pareto"]]
        S["pareto"] = front
        return new
    while True:
        if S["stop_reason"]:
            print("STOP", S["stop_reason"]); break
        if datetime.now(TPE) > HARD_DEADLINE:
            S["stop_reason"] = "hard_deadline"; save(); print("STOP hard_deadline"); break
        if S["eval_count"] >= MAX_EVALS:
            S["stop_reason"] = "budget_evals_300"; save(); print("STOP budget"); break
        # evaluate unevaluated in current population
        pending = [ind for ind in S["population"] if key_of(ind) not in S["results"]]
        if pending:
            if time.time() - t_start > args.max_secs:
                print(f"CHUNK_LIMIT gen={S['gen']} evals={S['eval_count']} best={S['best_auc']:.4f}", flush=True)
                save(); return
            ind = pending[0]; k = key_of(ind); t0 = time.time()
            a, fa = ev.evaluate(ind["idxs"], ind["params"])
            fit = a - 0.0002 * len(ind["idxs"])
            S["results"][k] = dict(auc=a, fitness=fit, fold_aucs=fa, nfeat=len(ind["idxs"]),
                                   features=[pool[i] for i in ind["idxs"]], params=ind["params"],
                                   origin=ind.get("origin", "ga"), gen=S["gen"])
            S["eval_count"] += 1
            if a > S["best_auc"]:
                S["best_auc"] = a; S["best_key"] = k
            save()
            print(f"eval {S['eval_count']} gen{S['gen']} {ind.get('origin','ga')} nfeat={len(ind['idxs'])} "
                  f"AUC={a:.4f} fit={fit:.4f} {time.time()-t0:.1f}s best={S['best_auc']:.4f}", flush=True)
            continue
        # generation complete: extinction checks
        pop_keys = [key_of(i) for i in S["population"]]
        gen_best = max(S["results"][k]["fitness"] for k in pop_keys)
        S["gen_best_history"].append(gen_best)
        new_pareto = pareto_update()
        S["gens_since_pareto"] = 0 if new_pareto else S["gens_since_pareto"] + 1
        # diversity
        sets = [set(i["idxs"]) for i in S["population"]]
        dists = [1 - len(a & b) / max(len(a | b), 1) for a, b in itertools.combinations(sets, 2)]
        diversity = float(np.mean(dists))
        hist = S["gen_best_history"]
        stagnant = len(hist) >= 5 and (max(hist[-4:]) - hist[-5]) < 0.005
        print(f"GEN {S['gen']} done best_fit={gen_best:.4f} best_auc={S['best_auc']:.4f} "
              f"diversity={diversity:.3f} new_pareto={len(new_pareto)} stagnant={stagnant}", flush=True)
        # success check on best parsimonious combo (<=60 feats): bootstrap quick
        cand = [(r["auc"], k) for k, r in S["results"].items() if r["nfeat"] <= 60]
        if cand and max(cand)[0] > 0.75 and S["gen"] >= 3:
            S["stop_reason"] = "success_auc_gt_0.75_parsimonious_after_gen3"
            save(); print("STOP success (CI verified in analysis step)"); break
        extinct = diversity < 0.10 or S["gens_since_pareto"] >= 3
        if stagnant or extinct:
            reason = "stagnation_4gen_lt_0.005" if stagnant else "extinction_diversity_or_pareto"
            if S["restarts"] == 0 and not stagnant:
                S["restarts"] += 1; S["gens_since_pareto"] = 0
                print(f"EXTINCTION restart once ({reason})", flush=True)
                # fall through to breeding with heavy immigration below
                heavy = True
            else:
                S["stop_reason"] = reason + (f"_after_restart{S['restarts']}" if S["restarts"] else "")
                save(); print("STOP", S["stop_reason"]); break
        else:
            heavy = False
        if time.time() - t_start > args.max_secs:
            print("CHUNK_LIMIT between generations"); save(); return
        # breed next generation
        scored = sorted(S["population"], key=lambda i: S["results"][key_of(i)]["fitness"], reverse=True)
        elites = scored[:4]
        children = [dict(idxs=list(e["idxs"]), params=dict(e["params"]), origin="elite") for e in elites]
        weights = None
        n_imm = 12 if heavy else 2
        while len(children) < 24 - n_imm:
            def tourney():
                c = [scored[i] for i in rng.integers(0, len(scored), 3)]
                return max(c, key=lambda i: S["results"][key_of(i)]["fitness"])
            p1, p2 = tourney(), tourney()
            s1, s2 = set(p1["idxs"]), set(p2["idxs"])
            child = set()
            for i in s1 | s2:
                if i in s1 and i in s2:
                    child.add(i)
                elif rng.random() < 0.5:
                    child.add(i)
            # mutation: add/remove few
            for _ in range(int(rng.integers(1, 6))):
                if rng.random() < 0.5 and len(child) > 8:
                    child.discard(int(rng.choice(list(child))))
                else:
                    child.add(int(rng.integers(0, len(pool))))
            while len(child) > 60:
                child.discard(int(rng.choice(list(child))))
            while len(child) < 8:
                child.add(int(rng.integers(0, len(pool))))
            params = dict(p1["params"])
            if rng.random() < 0.25:
                params = dict(iterations=int(rng.choice([300, 500])), depth=int(rng.choice([4, 5, 6])),
                              lr=float(rng.choice([0.03, 0.05])), l2=float(rng.choice([3.0, 10.0])),
                              balanced=bool(rng.integers(0, 2)))
            children.append(dict(idxs=sorted(child), params=params, origin="ga_child"))
        while len(children) < 24:
            k = int(rng.integers(12, 51))
            children.append(dict(idxs=sorted(rng.choice(len(pool), size=k, replace=False).tolist()),
                                 params=dict(iterations=300, depth=5, lr=0.05, l2=3.0, balanced=True),
                                 origin="immigrant"))
        S["population"] = children; S["gen"] += 1; save()
    save()
    print("DONE", S["stop_reason"], "evals", S["eval_count"], "best_auc", S["best_auc"])

if __name__ == "__main__":
    main()

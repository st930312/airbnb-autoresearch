"""Dual-model routing (matched->detailed, unmatched->base): OOF eval + one validation run.
Base G20-06+H1 t22 frozen params. Detailed = base + retained five families
(physical, amenities, host, booking, text) + detailed_matched flag.
OOF routing reuses existing per-row predictions (no refit).
Validation: fit both models on full train once, predict valid_X once. No test access.
Missing detailed values: train median imputation (full-train stats for validation fit).
"""
import csv, hashlib, json, sys, time
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor, __version__ as cbver

ROOT = Path.home() / "workspace/airbnb-autoresearch-prepared"
COPY = Path.home() / "workspace/airbnb-autoresearch-copy"
sys.path.insert(0, str(COPY))
sys.path.insert(0, str(ROOT / "external_features" / "scripts"))
from core.benchmark import read_csv
from core.exploration_worker import matrices, partition
from detailed_eda import FAMILIES

OPS = ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1",
       "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1",
       "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1",
       "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "drop_raw_minimum_nights",
       "agent_bath_privacy_v1"]
PARAMS = dict(iterations=1600, depth=8, learning_rate=0.025595482283338317,
              l2_leaf_reg=5.238904685362265, random_strength=0.25529189149723,
              subsample=0.9083945832507992, bootstrap_type="Bernoulli",
              grow_policy="Depthwise", boosting_type="Plain", loss_function="RMSE",
              random_seed=42, thread_count=2, verbose=False, allow_writing_files=False)
RETAINED = ["physical", "amenities", "host", "booking", "text"]
COLS = [c for n in RETAINED for c in FAMILIES[n]] + ["detailed_matched"]
OUT = ROOT / "external_features" / "detailed_oof"


def metrics(y, p):
    e = p - y
    return {"n": int(len(y)), "mae": float(np.mean(np.abs(e))),
            "rmse": float(np.sqrt(np.mean(e ** 2))),
            "r2": float(1 - np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)),
            "bias": float(np.mean(e))}


def paired(d, mask, rng, boots=2000):
    dm = d[mask]
    idx = rng.integers(0, len(dm), (boots, len(dm)))
    b = dm[idx].mean(axis=1)
    return {"delta_mae": float(dm.mean()),
            "ci95": [float(np.quantile(b, .025)), float(np.quantile(b, .975))]}


def load_det(path, ids):
    with open(path) as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(ids) == set(rows), f"id mismatch {path}"
    return {c: np.array([float(rows[i][c]) if rows[i][c] not in ("", None) else np.nan
                         for i in ids]) for c in COLS}


def load_pred(name, n, d0):
    p = np.full(n, np.nan)
    for k in range(5):
        d = np.load(d0 / f"{name}_fold{k}.npz")
        p[d["idx"]] = d["pred"]
    assert not np.isnan(p).any(), name
    return p


def evaluate(y, preds, matched, rng):
    masks = {"all": np.ones(len(y), bool), "p90_p99": (y > 306) & (y < 999),
             "matched": matched, "unmatched": ~matched}
    out = {}
    for name, p in preds.items():
        ent = {"metrics": {m: metrics(y[mk], p[mk]) for m, mk in masks.items()}}
        for ref in preds:
            if ref == name:
                continue
            d = np.abs(y - p) - np.abs(y - preds[ref])
            for m in masks:
                ent[f"paired_vs_{ref}_{m}"] = paired(d, masks[m], rng)
        out[name] = ent
    return out


def append_det(x, det, idx, med):
    for j, row in enumerate(x):
        row.extend(float(det[c][idx[j]]) if np.isfinite(det[c][idx[j]]) else med[c]
                   for c in COLS)
    return x


def main():
    t_start = time.time()
    rng = np.random.default_rng(201)
    rows = read_csv(ROOT / "prepared" / "train.csv")
    ids = [r["id"] for r in rows]
    y = np.array([float(r["price"]) for r in rows])
    fold = partition(rows)
    man = json.loads((ROOT / "external_features" / "oof" / "fold_manifest.json").read_text())
    assert hashlib.sha256(fold.tobytes()).hexdigest() == man["fold_hash"]
    assert hashlib.sha256("\n".join(ids).encode()).hexdigest() == man["ids_hash"]
    det_tr = load_det(ROOT / "external_features" / "detailed_features_train.csv", ids)
    matched_tr = det_tr["detailed_matched"] > 0.5

    # 1) Routing OOF from existing predictions
    base_oof = load_pred("base", len(y), ROOT / "external_features" / "oof")
    det_oof = load_pred("retained_combo", len(y), OUT)
    routed_oof = np.where(matched_tr, det_oof, base_oof)
    oof = evaluate(y, {"base": base_oof, "detailed": det_oof, "routed": routed_oof},
                   matched_tr, rng)
    print("OOF done", flush=True)

    # 2) Validation once: full-train fits
    vrows = read_csv(ROOT / "prepared" / "valid_X.csv")
    vids = [r["id"] for r in vrows]
    with open(ROOT / "prepared" / "valid_y.csv") as f:
        vy_map = {r["id"]: float(r["price"]) for r in csv.DictReader(f)}
    vy = np.array([vy_map[i] for i in vids])
    det_va = load_det(ROOT / "external_features" / "detailed_features_valid.csv", vids)
    matched_va = det_va["detailed_matched"] > 0.5

    x, vx, cat = matrices(rows, vrows, OPS)
    med = {}
    for c in COLS:
        m = np.nanmedian(det_tr[c]) if np.isfinite(det_tr[c]).any() else 0.0
        med[c] = float(m) if np.isfinite(m) else 0.0
    x_det = append_det([list(r) for r in x], det_tr, np.arange(len(rows)), med)
    vx_det = append_det([list(r) for r in vx], det_va, np.arange(len(vrows)), med)

    preds_va = {}
    for name, xtr, xva in (("base", x, vx), ("detailed", x_det, vx_det)):
        t0 = time.time()
        m = CatBoostRegressor(**PARAMS)
        m.fit(xtr, np.log1p(y), cat_features=cat)
        preds_va[name] = np.expm1(m.predict(xva, thread_count=2))
        print(name, "fit+predict", round(time.time() - t0), "s", flush=True)
    preds_va["routed"] = np.where(matched_va, preds_va["detailed"], preds_va["base"])
    val = evaluate(vy, preds_va, matched_va, rng)
    np.savez(OUT / "validation_routing_preds.npz", ids=np.array(vids), y=vy,
             matched=matched_va, **preds_va)

    res = {"params": PARAMS, "ops": OPS, "retained_families": RETAINED,
           "n_detailed_cols": len(COLS), "catboost": cbver,
           "train_matched": int(matched_tr.sum()), "train_n": int(len(y)),
           "valid_matched": int(matched_va.sum()), "valid_n": int(len(vy)),
           "oof": oof, "validation": val,
           "seconds": round(time.time() - t_start, 1)}
    (OUT / "detailed_routing_validation_results.json").write_text(json.dumps(res, indent=1))
    for sec in ("oof", "validation"):
        for name in ("base", "detailed", "routed"):
            mm = res[sec][name]["metrics"]
            print(sec, name, "mae", round(mm["all"]["mae"], 4),
                  "p90p99", round(mm["p90_p99"]["mae"], 4),
                  "rmse", round(mm["all"]["rmse"], 4), "r2", round(mm["all"]["r2"], 4),
                  "bias", round(mm["all"]["bias"], 3), flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()

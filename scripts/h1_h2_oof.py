"""Stage archive copy (2026-12-13); paths via AIRBNB_PREPARED/AIRBNB_WORK/AIRBNB_REPO env vars, defaults = original local layout. Train-only OOF; never opens valid/test."""
"""Train-only 5-fold OOF test: G20-06 vs +H1 / +H2 / +H1+H2.

Reads ONLY prepared/train.csv. Never opens valid_* or test_*.
Folds: exploration_worker.partition (grouped by lat/lon/room/beds, 5 folds).
Model: CatBoost fixed config (configs/catboost_fixed.json), log1p target,
same as the B2 branch. Per-fold: fit_schema + operators fitted on the 4
training folds only, predict the held-out fold, expm1 back to USD.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core.benchmark import read_csv
from core.exploration_worker import matrices, partition

import os
PREPARED = Path(os.environ.get("AIRBNB_PREPARED", "/home/hatch/workspace/airbnb-autoresearch-prepared/prepared"))
WORK = Path(os.environ.get("AIRBNB_WORK", "/home/hatch/workspace/airbnb-autoresearch-prepared"))
REPO = Path(os.environ.get("AIRBNB_REPO", "/home/hatch/workspace/airbnb-autoresearch-copy"))
OUT = WORK / "h1_h2_oof"
OUT.mkdir(parents=True, exist_ok=True)

G2006 = ["numeric_bedrooms", "rating_confidence",
         "agent_borough_stay_share_residual_v1", "agent_density_20_v1",
         "agent_extra_beds_v1", "agent_property_from_title_v1",
         "agent_review_age_cap_v1", "agent_stay_tier_v1",
         "agent_recent_established_v1", "agent_reviews_capacity_v1",
         "agent_cell_license_mix_v1", "drop_raw_minimum_nights"]

CONFIGS = {
    "G20-06": G2006,
    "G20-06+H1": G2006 + ["agent_bath_privacy_v1"],
    "G20-06+H2": G2006 + ["agent_operator_regime_v1"],
    "G20-06+H1+H2": G2006 + ["agent_bath_privacy_v1", "agent_operator_regime_v1"],
}


def mae(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    return float(np.mean(np.abs(a - p))) if len(a) else float("nan")


def cohort_masks(rows):
    mn = np.array([float(r["minimum_nights"]) if r["minimum_nights"] else np.nan
                   for r in rows])
    room = np.array([r["room_type"] for r in rows])
    size = np.array([float(r["calculated_host_listings_count"])
                     if r["calculated_host_listings_count"] else np.nan for r in rows])
    return {
        "all": np.ones(len(rows), bool),
        "private_room": room == "Private room",
        "mn30_entire": (room == "Entire home/apt") & (mn >= 30),
        "large_long_mega": (size >= 10) & ((mn >= 30) | (size >= 100)),
        "entire": room == "Entire home/apt",
    }


def main():
    only = sys.argv[1:] or list(CONFIGS)
    rows = read_csv(PREPARED / "train.csv")
    y = np.array([float(r["price"]) for r in rows])
    fold = partition(rows)
    print(f"n={len(rows)} fold sizes:", {int(k): int((fold == k).sum()) for k in range(5)},
          flush=True)
    cat = json.loads(REPO / "configs/catboost_fixed.json".read_text())
    cat.pop("status", None)
    cat.update(thread_count=2, verbose=False, allow_writing_files=False)

    for name in only:
        ops = CONFIGS[name]
        t0 = time.time()
        oof = np.full(len(rows), np.nan)
        for k in range(5):
            tr = [r for r, f in zip(rows, fold) if f != k]
            va = [r for r, f in zip(rows, fold) if f == k]
            x, vx, categorical = matrices(tr, va, ops)
            model = CatBoostRegressor(**cat)
            model.fit(x, np.log1p([float(r["price"]) for r in tr]),
                      cat_features=categorical)
            oof[fold == k] = np.expm1(model.predict(vx, thread_count=2))
            print(f"  {name} fold {k} done {time.time()-t0:.0f}s", flush=True)
        masks = cohort_masks(rows)
        res = {"config": name, "ops": ops, "n": len(rows),
               "seconds": round(time.time() - t0, 1),
               "oof_mae": {c: mae(y[m], oof[m]) for c, m in masks.items()},
               "oof_n": {c: int(m.sum()) for c, m in masks.items()},
               "oof_bias": {c: float(np.mean(oof[m] - y[m])) for c, m in masks.items()}}
        (OUT / f"{name.replace('+', '_')}.json").write_text(
            json.dumps({**res, "oof_pred": oof.tolist(),
                        "ids": [r["id"] for r in rows]}, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "ops"}, indent=1), flush=True)


if __name__ == "__main__":
    main()

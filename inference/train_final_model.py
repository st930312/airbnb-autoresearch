#!/usr/bin/env python3
"""Refit and freeze the formal Trial17 model (genome g8_i12, inner trial 17).

Reuses the original experiment code exactly (ga_high_autonomy.build_matrix /
sample_weights / target transform semantics and core.exploration_worker
matrices via the cached Data object), then serializes everything inference
needs into a portable model directory:

    model/main_model.cbm            CatBoost main model (detailed+coord)
    model/base_model.cbm            CatBoost base model (G20-06+H1 t22)
    model/metadata.json             genome, params, feature lists, category
                                    mapping, blend/calib, imputation medians,
                                    fitted operator tables, known metrics
    model/preprocessing_state.npz   train coordinates/room codes/stay flags
                                    (kNN operator state) + kmeans centers

Selection provenance: Trial17 was selected by train OOF (64.6193/165.0626)
before test was opened; test (52.0192/157.4091) was report-only and is not
used here. This script reads train + validation only (validation solely to
verify the refit reproduces 50.7885/158.0209/RMSE131.78/R2 0.5459).
No historical price feature is used.

Run (Python >=3.10, numpy, catboost==1.2.10):
    python train_final_model.py
Data/repo roots are portable: --prepared-root/--copy-root flags, or
AIRBNB_DATA_ROOT/AIRBNB_REPO_ROOT env vars; defaults are ../airbnb-data
(data layout: prepared/, external_features/ -- see MODEL_CARD.md) and the
repo root (parent of inference/, contains core/ and scripts/).
"""
import argparse
import os
import csv
import hashlib
import json
import math
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, __version__ as cbver

HERE = Path(__file__).resolve().parent
KNOWN = {"oof": {"mae": 64.6193, "p90_p99_mae": 165.0626},
         "validation": {"mae": 50.7885, "p90_p99_mae": 158.0209,
                        "rmse": 131.78, "r2": 0.5459},
         "test_report_only": {"mae": 52.0192, "p90_p99_mae": 157.4091,
                              "rmse": 130.59, "r2": 0.5548}}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def median_table(groups):
    return {k: {"n": len(v), "median": float(np.median(v))}
            for k, v in groups.items() if v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepared-root",
                    default=os.environ.get("AIRBNB_DATA_ROOT", str(HERE.parent / "airbnb-data")))
    ap.add_argument("--copy-root",
                    default=os.environ.get("AIRBNB_REPO_ROOT", str(HERE.parent)))
    ap.add_argument("--out-dir", default=str(HERE / "model"))
    args = ap.parse_args()
    root, copy = Path(args.prepared_root), Path(args.copy_root)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    # Propagate resolved roots to ga_high_autonomy (it reads these env vars
    # at import time); CLI flags therefore win over any pre-set env vars.
    os.environ["AIRBNB_DATA_ROOT"] = str(root)
    os.environ["AIRBNB_REPO_ROOT"] = str(copy)
    sys.path.insert(0, str(copy))
    sys.path.insert(0, str(copy / "scripts"))
    sys.path.insert(0, str(root / "external_features" / "scripts"))
    import ga_high_autonomy as ga
    assert Path(ga.ROOT) == root and Path(ga.COPY) == copy, (
        f"path mismatch: ga ROOT={ga.ROOT} COPY={ga.COPY} vs "
        f"--prepared-root={root} --copy-root={copy}")
    from core.agent_context import local_stay_share
    from core.agent_features import number, point
    from core.baseline import fit_schema

    ga_res = json.loads((root / "external_features/ga/ga_results.json").read_text())
    assert ga_res["final_trial"] == 17
    genome, params = ga_res["inner_genome"], ga_res["final_params"]
    print("genome", genome["name"], "params", params, flush=True)

    D = ga.Data()
    fit_idx = np.arange(len(D.y))
    Xf, Xe, cat, names = ga.build_matrix(D, genome, fit_idx, None, "valid")
    print("main matrix", Xf.shape, "valid", Xe.shape, "cat", cat,
          "extra names", len(names), flush=True)

    # ---------- fit main + base exactly as fit_predict / routing base ----------
    t0 = time.time()
    p = dict(params, loss_function="RMSE", random_seed=int(genome["seed"]),
             thread_count=2, verbose=False, allow_writing_files=False)
    main_model = CatBoostRegressor(**p)
    main_model.fit(Xf, np.log1p(D.y), cat_features=cat,
                   sample_weight=ga.sample_weights(D, genome, fit_idx))
    main_model.save_model(str(out / "main_model.cbm"))
    main_pred_va = np.maximum(np.expm1(main_model.predict(Xe, thread_count=2)), 0)
    print("main fit s", round(time.time() - t0, 1), flush=True)

    t0 = time.time()
    bp = dict(ga.T22, loss_function="RMSE", random_seed=42, thread_count=2,
              verbose=False, allow_writing_files=False)
    base_model = CatBoostRegressor(**bp)
    base_model.fit(D.base_x, np.log1p(D.y), cat_features=D.cat)
    base_model.save_model(str(out / "base_model.cbm"))
    base_pred_va = np.maximum(np.expm1(base_model.predict(D.base_vx, thread_count=2)), 0)
    print("base fit s", round(time.time() - t0, 1),
          "base_pred_va max|diff| vs frozen routing preds",
          float(np.max(np.abs(base_pred_va - D.base_pred_va))), flush=True)

    alpha = float(genome["blend_base"])
    a = np.where(D.matched_va, alpha / 3.0, alpha)
    pred_va = ((1 - a) * main_pred_va + a * D.base_pred_va) * float(genome["calib"])
    refit_metrics = ga.eval_all(D.vy, pred_va, D.matched_va)
    print("refit validation", json.dumps(refit_metrics["all"]),
          json.dumps(refit_metrics["p90_p99"]), flush=True)

    # ---------- preprocessing state ----------
    schema = fit_schema(D.tr)
    retained = [f for f in schema.fields if f != "minimum_nights"]
    ops = [o for o in ga.OPS if o != "drop_raw_minimum_nights"]
    base_names = retained + ops
    room_types = sorted({r["room_type"] for r in D.tr if r["room_type"]})
    room_code = {r: i for i, r in enumerate(room_types)}
    xyz = np.full((len(D.tr), 3), np.nan)
    codes = np.full(len(D.tr), -1, dtype=int)
    stay_flag = np.full(len(D.tr), -1, dtype=int)
    for i, r in enumerate(D.tr):
        pt = point(r)
        if pt is not None:
            xyz[i] = pt
            codes[i] = room_code.get(r["room_type"], -1)
            mn = number(r["minimum_nights"])
            if mn is not None and mn >= 0:
                stay_flag[i] = int(mn >= 30)

    # density_20 medians (distance to 21st incl. self, as in operator fit)
    dens_per_room, dens_all, rooms_with_tree = {}, [], []
    for room in room_types:
        idx = np.where(codes == room_code[room])[0]
        if len(idx) <= 20:
            continue
        rooms_with_tree.append(room)
        vals = []
        for s in range(0, len(idx), 512):
            chunk = xyz[idx[s:s + 512]]
            d = np.sqrt(((chunk[:, None, :] - xyz[idx][None]) ** 2).sum(-1))
            chord = np.sort(d, axis=1)[:, 20]
            vals.extend(np.log1p(2 * 6371 * np.arcsin(np.minimum(1, chord / 2))))
        dens_per_room[room] = float(np.median(vals))
        dens_all.extend(vals)

    # borough stay-share residual: share(train, True) group medians
    share_fn = local_stay_share(
        [{k: r[k] for k in ("latitude", "longitude", "room_type",
                            "minimum_nights")} for r in D.tr], 30, 40, 20)
    share_groups = defaultdict(list)
    for r in D.tr:
        if point(r) is None:
            continue
        s = share_fn(r, True)
        if r["neighbourhood_group"] and r["room_type"]:
            share_groups[f"{r['neighbourhood_group']}|{r['room_type']}"].append(s)
        if r["room_type"]:
            share_groups[r["room_type"]].append(s)
        share_groups[""].append(s)
    stay_stats_room, gpos, gtot = {}, 0, 0
    for room in room_types:
        flags = [number(r["minimum_nights"]) >= 30 for r in D.tr
                 if r["room_type"] == room
                 and number(r["minimum_nights"]) is not None
                 and number(r["minimum_nights"]) >= 0]
        stay_stats_room[room] = [int(sum(flags)), len(flags)]
        gpos += sum(flags); gtot += len(flags)

    # reviews_capacity medians
    rc_groups = defaultdict(list)
    for r in D.tr:
        n = number(r["number_of_reviews"])
        if n is None or n < 0:
            continue
        bed = 0 if r["bedrooms"].strip() == "Studio" else number(r["bedrooms"])
        layout = str(min(4, int(bed))) if bed is not None and bed >= 0 else ""
        if r["room_type"] and layout:
            rc_groups[f"{r['room_type']}|{layout}"].append(math.log1p(n))
        if r["room_type"]:
            rc_groups[r["room_type"]].append(math.log1p(n))
        rc_groups[""].append(math.log1p(n))

    # cell license mix counters
    total, cells = Counter(), {}
    for r in D.tr:
        label = r["license"].strip().casefold()
        obs = (label != "no license") if label else None
        if obs is None:
            continue
        total[obs] += 1
        lat, lon = number(r["latitude"]), number(r["longitude"])
        if lat is None or lon is None:
            continue
        key = f"{int(lat // 0.01)},{int(lon // 0.01)}"
        cell = cells.setdefault(key, {"count": 0, "positive": 0})
        cell["count"] += 1
        cell["positive"] += int(obs)

    latest = max(date.fromisoformat(r["last_review"]) for r in D.tr
                 if r["last_review"])
    lat_tr = np.array([float(r["latitude"]) for r in D.tr])
    lon_tr = np.array([float(r["longitude"]) for r in D.tr])
    centers = ga.kmeans(lat_tr, lon_tr)

    # detailed + coord imputation medians (cond by room_type|borough)
    fam_cols = [c for fam in genome["families"] for c in ga.FAMILIES[fam]]
    detailed_cols = fam_cols + ["detailed_matched"]
    coord_tr, _, coord_names = ga.extra_features(D, "coord", fit_idx, None, "valid")
    assert names == detailed_cols + coord_names, (names[:5], detailed_cols[:5])
    F = np.hstack([np.vstack([D.det_num_tr[c] for c in detailed_cols]).T, coord_tr])
    glob_med = np.array([np.nanmedian(F[:, j]) if np.isfinite(F[:, j]).any() else 0.0
                        for j in range(F.shape[1])])
    glob_med = np.where(np.isfinite(glob_med), glob_med, 0.0)
    cond_med = {}
    keys = [(r["room_type"], r["neighbourhood_group"]) for r in D.tr]
    for key in sorted(set(keys)):
        m = np.array([k == key for k in keys])
        med = np.array([np.nanmedian(F[m, j]) if np.isfinite(F[m, j]).any()
                        else glob_med[j] for j in range(F.shape[1])])
        cond_med[f"{key[0]}|{key[1]}"] = np.where(
            np.isfinite(med), med, glob_med).tolist()

    categories = {}
    for j in cat:
        categories[base_names[j]] = sorted({str(v) for v in D.base_x[:, j]})
    meta = {
        "model": "NYC Airbnb price, formal Trial17 (inner trial 17, genome g8_i12)",
        "selection": "train OOF before test opened; test report-only, not used for selection",
        "genome": genome, "main_params": p, "base_params": bp,
        "base_ops": ops, "base_schema_fields": retained,
        "schema_fields_all": list(schema.fields),
        "categorical_fields": list(schema.categorical),
        "missing_tokens": schema.missing_tokens,
        "cat_feature_indices": list(cat),
        "base_feature_names": base_names,
        "detailed_columns": detailed_cols, "coord_columns": coord_names,
        "feature_names": base_names + names,
        "categories_observed_train": categories,
        "room_types": room_types,
        "blend": {"alpha_unmatched": alpha, "alpha_matched": alpha / 3.0,
                  "scope": genome["blend_scope"], "calib": genome["calib"],
                  "formula": "calib*((1-a)*main + a*base)"},
        "density_medians": {"per_room": dens_per_room,
                            "fallback": float(np.median(dens_all)),
                            "rooms_with_tree": rooms_with_tree},
        "stay_share_stats": {"per_room": stay_stats_room,
                             "global": [int(gpos), int(gtot)]},
        "borough_share_medians": median_table(share_groups),
        "reviews_capacity_medians": median_table(rc_groups),
        "cell_license": {"total": int(sum(total.values())),
                         "total_positive": int(total[True]), "cells": cells},
        "latest_last_review": latest.isoformat(),
        "impute_global_medians": glob_med.tolist(),
        "impute_cond_medians": cond_med,
        "known_metrics": KNOWN, "refit_validation_metrics": refit_metrics,
        "base_pred_valid_max_abs_diff_vs_frozen": float(
            np.max(np.abs(base_pred_va - D.base_pred_va))),
        "catboost_version": cbver, "numpy_version": np.__version__,
        "n_train": int(len(D.y)), "train_matched": int(D.matched_tr.sum()),
        "files_sha256": {},
    }
    np.savez_compressed(out / "preprocessing_state.npz", train_xyz=xyz,
                        train_room_code=codes, train_stay_flag=stay_flag,
                        kmeans_centers=centers)
    for f in ("main_model.cbm", "base_model.cbm", "preprocessing_state.npz"):
        meta["files_sha256"][f] = sha256(out / f)
    (out / "metadata.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    np.savez(HERE / "refit_validation_pred.npz", ids=np.array([r["id"] for r in D.va]),
             y=D.vy, pred=pred_va, matched=D.matched_va)
    print("saved to", out, flush=True)

    # example input: one matched + one unmatched valid row, plus the matched
    # row with detailed columns blanked (brand-new listing path)
    det_va = {r["id"]: r for r in D.det_va}
    raw_cols = ["id", "name", "neighbourhood_group", "neighbourhood", "latitude",
                "longitude", "room_type", "minimum_nights", "number_of_reviews",
                "last_review", "reviews_per_month",
                "calculated_host_listings_count", "availability_365",
                "number_of_reviews_ltm", "license", "rating", "bedrooms",
                "beds", "baths"]
    picked = []
    for want in (True, False):
        row = next(r for r, m in zip(D.va, D.matched_va) if bool(m) == want)
        picked.append({**{c: row.get(c, "") for c in raw_cols},
                       **{c: det_va[row["id"]].get(c, "") for c in detailed_cols}})
    new_listing = dict(picked[0])
    new_listing["id"] = str(picked[0]["id"]) + "-as-new-listing"
    for c in detailed_cols:
        new_listing[c] = ""
    with open(HERE / "example_input.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=raw_cols + detailed_cols)
        w.writeheader()
        w.writerows(picked + [new_listing])
    print("example_input.csv rows", len(picked) + 1, flush=True)


if __name__ == "__main__":
    main()

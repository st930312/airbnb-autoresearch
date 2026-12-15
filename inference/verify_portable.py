#!/usr/bin/env python3
"""Verify portable predict.py reproduces Trial17 validation metrics.

Builds a merged validation input (valid_X raw + detailed_features_valid),
runs Trial17Predictor in this process (invoke from a clean directory in a
fresh interpreter for the handoff check), compares against known metrics
and the refit predictions, and writes validation_verification.json.
Validation labels are used only to score, as in the original evaluation.
"""
import argparse
import os
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
KNOWN = {"mae": 50.7885, "p90_p99_mae": 158.0209, "rmse": 131.78, "r2": 0.5459}


def metrics(y, p):
    e = p - y
    return {"n": int(len(y)), "mae": float(np.mean(np.abs(e))),
            "rmse": float(np.sqrt(np.mean(e ** 2))),
            "r2": float(1 - np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)),
            "bias": float(np.mean(e))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepared-root",
                    default=os.environ.get("AIRBNB_DATA_ROOT", str(HERE.parent / "airbnb-data")))
    ap.add_argument("--model-dir", default=os.environ.get("TRIAL17_MODEL_DIR"))
    args = ap.parse_args()
    root = Path(args.prepared_root)
    import sys
    sys.path.insert(0, str(HERE))
    from predict import Trial17Predictor

    with open(root / "prepared/valid_X.csv", newline="", encoding="utf-8-sig") as f:
        raw = list(csv.DictReader(f))
    with open(root / "external_features/detailed_features_valid.csv",
              newline="", encoding="utf-8-sig") as f:
        det = {r["id"]: r for r in csv.DictReader(f)}
    with open(root / "prepared/valid_y.csv", newline="", encoding="utf-8-sig") as f:
        ymap = {r["id"]: float(r["price"]) for r in csv.DictReader(f)}
    rows = [{**r, **det[r["id"]]} for r in raw]
    y = np.array([ymap[r["id"]] for r in raw])
    matched = np.array([float(det[r["id"]]["detailed_matched"]) > 0.5 for r in raw])
    pred = np.array(Trial17Predictor(args.model_dir).predict_rows(rows))
    out = {"known_validation": KNOWN,
           "portable_validation": {
               "all": metrics(y, pred),
               "p90_p99": metrics(y[(y > 306) & (y < 999)],
                                  pred[(y > 306) & (y < 999)]),
               "matched": metrics(y[matched], pred[matched]),
               "unmatched": metrics(y[~matched], pred[~matched])}}
    refit = HERE / "refit_validation_pred.npz"
    if refit.exists():
        d = np.load(refit)
        assert list(d["ids"]) == [r["id"] for r in raw]
        out["max_abs_diff_vs_refit_pred"] = float(np.max(np.abs(pred - d["pred"])))
        out["mean_abs_diff_vs_refit_pred"] = float(np.mean(np.abs(pred - d["pred"])))
    with open(HERE / "example_input.csv", newline="", encoding="utf-8-sig") as f:
        ex = list(csv.DictReader(f))
    ex_pred = Trial17Predictor(args.model_dir).predict_rows(ex)
    out["example_predictions"] = [{"id": r["id"], "predicted_price_usd": round(p, 2)}
                                  for r, p in zip(ex, ex_pred)]
    (HERE / "validation_verification.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

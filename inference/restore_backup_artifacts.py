#!/usr/bin/env python3
"""Restore per-fold artifacts ga_high_autonomy.Data() needs, from the
merged-format Google Drive backup ('Airbnb AutoResearch' folder).

Drive backup format vs. layout the experiment code reads:

    backup/base_oof_pred.npz            (idx, pred, fold; 14,531 rows)
      -> <data root>/external_features/oof/base_fold{0..4}.npz  (idx, pred)
    backup/validation_routing_preds.npz (ids, y, matched, base, detailed, routed)
      -> <data root>/external_features/detailed_oof/validation_routing_preds.npz

Usage:
    python restore_backup_artifacts.py --backup-dir <downloaded Drive files> \
        --prepared-root <data root>     # or AIRBNB_DATA_ROOT env var

Existing destination files are not overwritten unless --force is given.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np


def main(argv=None):
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backup-dir", required=True,
                    help="directory holding the downloaded Drive backup files")
    ap.add_argument("--prepared-root",
                    default=os.environ.get("AIRBNB_DATA_ROOT",
                                           str(here.parent / "airbnb-data")),
                    help="data root (same meaning as train_final_model.py)")
    ap.add_argument("--force", action="store_true",
                    help="overwrite existing destination files")
    args = ap.parse_args(argv)
    backup, root = Path(args.backup_dir), Path(args.prepared_root)

    merged = backup / "base_oof_pred.npz"
    routing_src = backup / "validation_routing_preds.npz"
    for p in (merged, routing_src):
        if not p.exists():
            print(f"missing backup file: {p} (download it from the Drive "
                  "'Airbnb AutoResearch' folder)", file=sys.stderr)
            return 2

    d = np.load(merged)
    if not {"idx", "pred", "fold"} <= set(d.files):
        print(f"{merged}: expected idx/pred/fold, got {d.files}", file=sys.stderr)
        return 2
    idx, pred, fold = d["idx"], d["pred"], d["fold"]
    if sorted(set(fold.tolist())) != [0, 1, 2, 3, 4] or \
            len(set(idx.tolist())) != len(idx) or not np.isfinite(pred).all():
        print(f"{merged}: fold/idx/pred sanity check failed", file=sys.stderr)
        return 2

    r = np.load(routing_src)
    if not {"ids", "y", "matched", "base", "detailed", "routed"} <= set(r.files):
        print(f"{routing_src}: unexpected keys {r.files}", file=sys.stderr)
        return 2

    oof_dir = root / "external_features" / "oof"
    det_dir = root / "external_features" / "detailed_oof"
    oof_dir.mkdir(parents=True, exist_ok=True)
    det_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for k in range(5):
        dest = oof_dir / f"base_fold{k}.npz"
        if dest.exists() and not args.force:
            print(f"skip existing {dest} (use --force to overwrite)")
            continue
        m = fold == k
        np.savez(dest, idx=idx[m], pred=pred[m])
        written.append(f"{dest} ({int(m.sum())} rows)")
    dest = det_dir / "validation_routing_preds.npz"
    if dest.exists() and not args.force:
        print(f"skip existing {dest} (use --force to overwrite)")
    else:
        np.savez(dest, **{k: r[k] for k in r.files})
        written.append(f"{dest} ({len(r['ids'])} rows)")
    for w in written:
        print("wrote", w)
    print("restore done; ga_high_autonomy.Data() can now read the data root")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

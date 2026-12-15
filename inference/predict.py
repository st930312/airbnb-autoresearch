#!/usr/bin/env python3
"""Portable inference for the frozen NYC Airbnb Trial17 model (genome g8_i12).

Dependencies: Python 3.10+, numpy, catboost==1.2.10 (training version).
No dependence on the original VM paths: the model directory defaults to
``<this file's directory>/model``, overridable with --model-dir or the
TRIAL17_MODEL_DIR environment variable. Model files downloaded from Drive
(trial17_main_model.cbm etc.) must be renamed: see MODEL_FILES / MODEL_CARD.

Input CSV: one row per listing with the raw listing columns (see
RAW_COLUMNS / metadata.json) and, when available, the detailed-feature
columns used by the model (metadata.json: detailed_columns). Detailed
columns may be omitted entirely for a brand-new listing: the row is then
treated as detailed-unmatched (detailed_matched=0, detailed values imputed
with the frozen train conditional medians), which is exactly the path the
model was trained/evaluated on for unmatched listings. No historical price
is used anywhere.

Blend (frozen genome): pred = calib * ((1-a)*main + a*base), where
a = 0.30 for detailed-unmatched rows and a = 0.30/3 = 0.10 for matched
rows (blend_scope="unmatched"), calib = 1.01. Main model target log1p,
base model (G20-06+H1 t22 params) target log1p; both exponentiated and
clipped at 0 before blending, matching ga_high_autonomy.fit_predict().

Usage:
    python predict.py --input example_input.csv
    python predict.py --input listings.csv --output predictions.csv
    python predict.py --model-dir /path/to/model --input listings.csv

As a library:
    from predict import Trial17Predictor
    p = Trial17Predictor()                 # or Trial17Predictor(model_dir)
    prices = p.predict_rows(list_of_dicts)  # list[float], USD/night
"""
import argparse
import csv
import os
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np

RAW_COLUMNS = ["id", "name", "neighbourhood_group", "neighbourhood",
               "latitude", "longitude", "room_type", "minimum_nights",
               "number_of_reviews", "last_review", "reviews_per_month",
               "calculated_host_listings_count", "availability_365",
               "number_of_reviews_ltm", "license", "rating", "bedrooms",
               "beds", "baths"]
MODEL_FILES = {"main_model.cbm": "trial17_main_model.cbm",
               "base_model.cbm": "trial17_base_model.cbm",
               "preprocessing_state.npz": "trial17_preprocessing_state.npz",
               "metadata.json": "trial17_metadata.json"}
ROOM_TYPES = ["Entire home/apt", "Hotel room", "Private room", "Shared room"]
BOROUGHS = ["Bronx", "Brooklyn", "Manhattan", "Queens", "Staten Island"]
# field -> (min, max) for numeric raw fields when present (empty = missing, allowed)
NUMERIC_RANGES = {"latitude": (-90, 90), "longitude": (-180, 180),
                  "minimum_nights": (1, 3650), "number_of_reviews": (0, None),
                  "reviews_per_month": (0, None),
                  "calculated_host_listings_count": (0, None),
                  "availability_365": (0, 365),
                  "number_of_reviews_ltm": (0, None), "beds": (0, None)}


def validate_rows(rows, detailed_columns=()):
    """Basic input validation; raises ValueError listing every problem.

    Required per row: latitude, longitude, room_type (model cannot place a
    listing without them). Other raw fields may be empty (missing, handled
    as in training) but if present must parse and be in range. Detailed
    columns are optional as a group (new listing = unmatched); if present
    they must be numeric or empty. Unknown extra columns are ignored.
    """
    errors = []
    for i, row in enumerate(rows):
        tag = f"row {i + 1}" + (f" (id={row.get('id')})" if row.get("id") else "")
        for f in ("latitude", "longitude", "room_type"):
            if row.get(f) in (None, ""):
                errors.append(f"{tag}: missing required field {f!r}")
        if row.get("room_type") and row["room_type"] not in ROOM_TYPES:
            errors.append(f"{tag}: room_type {row['room_type']!r} not in {ROOM_TYPES}")
        if row.get("neighbourhood_group") and row["neighbourhood_group"] not in BOROUGHS:
            errors.append(f"{tag}: neighbourhood_group {row['neighbourhood_group']!r} "
                          f"not in {BOROUGHS}")
        for f, (lo, hi) in NUMERIC_RANGES.items():
            v = row.get(f)
            if v in (None, ""):
                continue
            x = _num(v)
            if x is None:
                errors.append(f"{tag}: {f}={v!r} is not a number")
            elif x < lo or (hi is not None and x > hi):
                errors.append(f"{tag}: {f}={x} outside [{lo}, {hi}]")
        rating = str(row.get("rating", "")).strip()
        if rating and rating not in ("No rating", "New"):
            x = _num(rating)
            if x is None or not (0 < x <= 5):
                errors.append(f"{tag}: rating={rating!r} must be 0-5, 'No rating' or 'New'")
        bedrooms = str(row.get("bedrooms", "")).strip()
        if bedrooms and bedrooms not in ("Studio", "Not specified"):
            x = _num(bedrooms)
            if x is None or x < 0:
                errors.append(f"{tag}: bedrooms={bedrooms!r} must be >=0, 'Studio' or 'Not specified'")
        lr = str(row.get("last_review", "")).strip()
        if lr:
            try:
                date.fromisoformat(lr)
            except ValueError:
                errors.append(f"{tag}: last_review={lr!r} must be YYYY-MM-DD or empty")
        for c in detailed_columns:
            v = row.get(c)
            if v not in (None, "") and _num(v) is None:
                errors.append(f"{tag}: detailed column {c}={v!r} is not a number")
    if errors:
        raise ValueError("input validation failed:\n" + "\n".join(errors[:50]) +
                         (f"\n... and {len(errors) - 50} more" if len(errors) > 50 else ""))


CENTERS = {"times_sq": (40.7580, -73.9855), "central_park": (40.7829, -73.9654),
           "williamsburg": (40.7081, -73.9571), "astoria": (40.7720, -73.9301),
           "harlem": (40.8116, -73.9465), "prospect": (40.6602, -73.9690),
           "fidi": (40.7075, -74.0113), "ues": (40.7736, -73.9566)}
_BATH_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s+(shared|private)\s+baths?\b", re.I)


def _num(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _xyz(lat, lon):
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))


def _hav_km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2 +
         math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


class Trial17Predictor:
    def __init__(self, model_dir=None):
        from catboost import CatBoostRegressor
        here = Path(__file__).resolve().parent
        self.dir = Path(model_dir or os.environ.get("TRIAL17_MODEL_DIR")
                        or here / "model")
        missing = [f for f in MODEL_FILES if not (self.dir / f).exists()]
        if missing:
            raise FileNotFoundError(
                f"model files missing in {self.dir}: {missing}. Download from "
                "Google Drive folder 'Airbnb AutoResearch' and rename: " +
                ", ".join(f"{MODEL_FILES[f]} -> {f}" for f in missing) +
                " (see MODEL_CARD.md)")
        self.meta = json.loads((self.dir / "metadata.json").read_text())
        st = np.load(self.dir / "preprocessing_state.npz")
        self.train_xyz = st["train_xyz"]            # (n_train, 3) unit sphere
        self.train_room = st["train_room_code"]     # int codes, -1 unknown
        self.train_stay_flag = st["train_stay_flag"]  # min_nights>=30, -1 unknown
        self.kmeans_centers = st["kmeans_centers"]  # (32, 2) in lat*111/lon*85
        self.main = CatBoostRegressor()
        self.main.load_model(str(self.dir / "main_model.cbm"))
        self.base = CatBoostRegressor()
        self.base.load_model(str(self.dir / "base_model.cbm"))
        self._room_index = {r: np.where(self.train_room == i)[0]
                            for i, r in enumerate(self.meta["room_types"])}

    # ---- fitted-state helpers (train-frozen; is_train=False semantics) ----
    def _knn_same_room(self, row, k):
        """Indices/distances of k nearest train rows with same room_type."""
        xyz = _xyz(_num(row.get("latitude")), _num(row.get("longitude")))
        idx = self._room_index.get(row.get("room_type", ""), np.empty(0, int))
        if xyz is None or len(idx) == 0:
            return None, None
        d = np.sqrt(((self.train_xyz[idx] - np.array(xyz)) ** 2).sum(1))
        kk = min(k, len(idx))
        part = np.argpartition(d, kk - 1)[:kk]
        order = part[np.argsort(d[part])]
        return idx[order], d[order]

    def _density20(self, row):
        room = row.get("room_type", "")
        med = self.meta["density_medians"]
        if room not in med["rooms_with_tree"]:
            return med["per_room"].get(room, med["fallback"])
        _, d = self._knn_same_room(row, 20)
        if d is None or len(d) < 20:
            return med["per_room"].get(room, med["fallback"])
        chord = d[19]
        return math.log1p(2 * 6371 * math.asin(min(1.0, chord / 2)))

    def _local_stay_share(self, row):
        room = row.get("room_type", "")
        stats = self.meta["stay_share_stats"]
        pos, tot = stats["per_room"].get(room, stats["global"])
        prior = pos / max(1, tot)
        idx, _ = self._knn_same_room(row, 40)
        if idx is None:
            return prior
        flags = self.train_stay_flag[idx]
        flags = flags[flags >= 0]
        # Original operator's neighbour pool excludes rows with unknown
        # minimum_nights; take the 40 nearest among known-flag rows.
        if len(flags) < 40:
            idx_all, _ = self._knn_same_room(row, len(self._room_index.get(room, [])))
            if idx_all is not None:
                f = self.train_stay_flag[idx_all]
                flags = f[f >= 0][:40]
        return (float(flags.sum()) + 20 * prior) / (len(flags) + 20)

    def _borough_stay_residual(self, row):
        if _xyz(_num(row.get("latitude")), _num(row.get("longitude"))) is None:
            return 0.0
        share = self._local_stay_share(row)
        tab = self.meta["borough_share_medians"]
        for key in (f"{row.get('neighbourhood_group','')}|{row.get('room_type','')}",
                    row.get("room_type", ""), ""):
            ent = tab.get(key)
            if ent is not None and ent["n"] >= (30 if key else 1):
                return share - ent["median"]
        return 0.0

    def _reviews_capacity(self, row):
        n = _num(row.get("number_of_reviews"))
        if n is None or n < 0:
            return 0.0
        x = math.log1p(n)
        bed = row.get("bedrooms", "")
        value = 0 if str(bed).strip() == "Studio" else _num(bed)
        layout = str(min(4, int(value))) if value is not None and value >= 0 else ""
        tab = self.meta["reviews_capacity_medians"]
        room = row.get("room_type", "")
        keys = ([f"{room}|{layout}"] if room and layout else []) + \
               ([room] if room else []) + [""]
        for key in keys:
            ent = tab.get(key)
            if ent is not None and ent["n"] >= (20 if key else 1):
                return x - ent["median"]
        return 0.0

    def _cell_license_mix(self, row):
        lat, lon = _num(row.get("latitude")), _num(row.get("longitude"))
        if lat is None or lon is None:
            return math.nan
        key = f"{int(lat // 0.01)},{int(lon // 0.01)}"
        tab = self.meta["cell_license"]
        cell = tab["cells"].get(key, {"count": 0, "positive": 0})
        prior = tab["total_positive"] / max(1, tab["total"])
        return (cell["positive"] + 10 * prior) / (cell["count"] + 10)

    def _review_age(self, row, limit):
        latest = date.fromisoformat(self.meta["latest_last_review"])
        try:
            d = date.fromisoformat(str(row.get("last_review", "")))
        except ValueError:
            d = None
        if d is None:
            return math.log1p(limit + 1) if limit else math.nan
        age = max(0, (latest - d).days)
        return math.log1p(min(age, limit) if limit else age)

    # ---- base feature vector (schema fields minus minimum_nights + ops) ----
    def base_vector(self, row):
        meta = self.meta
        vec = []
        for field in meta["base_schema_fields"]:
            value = row.get(field, "")
            if field in meta["missing_tokens"]:
                token = meta["missing_tokens"][field]
                vec.append(token if value in (None, "") else str(value))
            elif value in (None, ""):
                vec.append(math.nan)
            else:
                vec.append(float(value))
        vec.extend(self._ops(row))
        return vec

    def _ops(self, row):
        out = []
        for op in self.meta["base_ops"]:
            if op == "numeric_bedrooms":
                v = str(row.get("bedrooms", "")).strip()
                bv = _num(v)
                out.append(0.0 if v == "Studio" else
                           math.nan if bv is None or bv < 0 else bv)
            elif op == "rating_confidence":
                rating = str(row.get("rating", "")).strip()
                rev = _num(row.get("number_of_reviews"))
                if rating in ("", "No rating", "New") or rev is None or rev < 0:
                    # Numeric rating without a review count cannot form the
                    # confidence shrinkage; treat as missing (NaN), exactly
                    # like "No rating"/"New" in training. validate_rows
                    # allows number_of_reviews to be empty, so this must
                    # not raise.
                    out.append(math.nan)
                else:
                    out.append((rev * float(rating) + 10 * 4.5) / (rev + 10))
            elif op == "agent_borough_stay_share_residual_v1":
                out.append(self._borough_stay_residual(row))
            elif op == "agent_density_20_v1":
                out.append(self._density20(row))
            elif op == "agent_extra_beds_v1":
                beds = _num(row.get("beds"))
                bed = row.get("bedrooms", "")
                bedrooms = 0 if str(bed).strip() == "Studio" else _num(bed)
                out.append(max(0.0, beds - bedrooms)
                           if beds is not None and bedrooms is not None
                           and min(beds, bedrooms) >= 0 else 0.0)
            elif op == "agent_property_from_title_v1":
                kinds = {"rental unit", "home", "condo", "townhouse", "loft",
                         "hotel", "guest suite", "serviced apartment",
                         "boutique hotel", "guesthouse"}
                prefix = " ".join(str(row.get("name", "")).casefold().split()).partition(" in ")[0]
                out.append(prefix if prefix in kinds else "other")
            elif op == "agent_review_age_cap_v1":
                out.append(self._review_age(row, 730))
            elif op == "agent_stay_tier_v1":
                x = _num(row.get("minimum_nights"))
                out.append("unknown" if x is None or x < 1 else "1-2" if x <= 2
                           else "3-6" if x <= 6 else "7-29" if x < 30
                           else "30" if x == 30 else "31+")
            elif op == "agent_recent_established_v1":
                age = self._review_age(row, 0)
                out.append(float(age <= math.log1p(30)
                                 and (_num(row.get("number_of_reviews")) or 0) >= 20))
            elif op == "agent_reviews_capacity_v1":
                out.append(self._reviews_capacity(row))
            elif op == "agent_cell_license_mix_v1":
                out.append(self._cell_license_mix(row))
            elif op == "agent_bath_privacy_v1":
                m = _BATH_RE.search(" ".join(str(row.get("name", "") or "").split()))
                out.append(math.nan if m is None else
                           1.0 if m.group(2).casefold() == "private" else 0.0)
            else:
                raise ValueError(f"unknown base op {op}")
        return out

    # ---- detailed + coord block with frozen conditional-median imputation ----
    def detailed_vector(self, row):
        meta = self.meta
        cols = meta["detailed_columns"]  # families + detailed_matched
        vals = []
        for c in cols:
            v = _num(row.get(c, ""))
            vals.append(math.nan if v is None else v)
        matched = vals[cols.index("detailed_matched")]
        if not math.isfinite(matched):
            matched = 0.0
            vals[cols.index("detailed_matched")] = 0.0
        vals.extend(self._coord(row))
        key = f"{row.get('room_type','')}|{row.get('neighbourhood_group','')}"
        cond = meta["impute_cond_medians"].get(key)
        glob = meta["impute_global_medians"]
        for j, v in enumerate(vals):
            if not math.isfinite(v):
                vals[j] = cond[j] if cond is not None else glob[j]
        return vals, matched > 0.5

    def _coord(self, row):
        lat, lon = _num(row.get("latitude")), _num(row.get("longitude"))
        if lat is None or lon is None:
            return [math.nan] * 16
        cols = [lat, lon, lat * lon, lat ** 2, lon ** 2]
        for cla, clo in CENTERS.values():
            cols.append(math.log1p(_hav_km(lat, lon, cla, clo)))
        x = np.array([lat * 111.0, lon * 85.0])
        d = np.sqrt(((self.kmeans_centers - x) ** 2).sum(1))
        srt = np.sort(d)
        cols += [float(d.argmin()), float(d.min()), float(srt[1] - d.min())]
        return cols

    def predict_rows(self, rows):
        rows = [{k: ("" if v is None else str(v)) for k, v in r.items()}
                for r in rows]
        if not rows:
            raise ValueError("no input rows")
        validate_rows(rows, self.meta["detailed_columns"])
        base_x = np.array([self.base_vector(r) for r in rows], dtype=object)
        det = [self.detailed_vector(r) for r in rows]
        main_x = np.hstack([base_x,
                            np.array([d[0] for d in det], dtype=object)])
        matched = np.array([d[1] for d in det])
        main_pred = np.maximum(np.expm1(self.main.predict(main_x)), 0)
        base_pred = np.maximum(np.expm1(self.base.predict(base_x)), 0)
        alpha = float(self.meta["genome"]["blend_base"])
        a = np.where(matched, alpha / 3.0, alpha)  # blend_scope=unmatched
        pred = (1 - a) * main_pred + a * base_pred
        return (pred * float(self.meta["genome"]["calib"])).tolist()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, help="input CSV of listings")
    ap.add_argument("--output", help="output CSV (default: stdout)")
    ap.add_argument("--model-dir", help="model directory (default: ./model "
                                        "next to this script)")
    args = ap.parse_args(argv)
    with open(args.input, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("no input rows", file=sys.stderr)
        return 1
    try:
        prices = Trial17Predictor(args.model_dir).predict_rows(rows)
    except (ValueError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    out = sys.stdout
    if args.output:
        out = open(args.output, "w", newline="", encoding="utf-8")
    w = csv.writer(out)
    w.writerow(["id", "predicted_price_usd_per_night"])
    for row, price in zip(rows, prices):
        w.writerow([row.get("id", ""), f"{price:.2f}"])
    if args.output:
        out.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

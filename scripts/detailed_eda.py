#!/usr/bin/env python3
"""Detailed listings (2019 + 2026) 配對、特徵產出與 EDA。

使用者 2026-12-14 決定：兩版都用、不管時間、重複資訊優先 2026。
不用歷史價格做特徵：detailed_features_{train,valid,test}.csv 不含任何價格欄；
合併全集表 detailed_union_all.csv 保留 price 供未來新訓練/測試集，
但本次 EDA 的 target 關係只用原始 train，新增列價格只做分布描述。

用法：
  python scripts/detailed_eda.py \
      --base ~/workspace/airbnb-autoresearch-prepared
輸出（external_features/）：detailed_features_{train,valid,test}.csv、
detailed_union_all.csv、DETAILED_EDA_REPORT.md、detailed_eda_stats.json
決定性、seed 固定記錄。
"""
import argparse
import ast
import hashlib
import json
import platform
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import warnings
warnings.filterwarnings("ignore")
from scipy import stats

SEED = 42

# 保留候選欄（兩版聯集；價格/身分/URL/scrape 欄在讀取時即排除，price 另行只進全集表）
KEEP = [
    "name", "description", "summary", "neighborhood_overview",
    "host_since", "hosts_time_as_host_years", "hosts_time_as_host_months",
    "hosts_time_as_user_years", "hosts_time_as_user_months",
    "host_response_time", "host_response_rate", "host_acceptance_rate",
    "host_is_superhost", "host_listings_count", "host_total_listings_count",
    "host_verifications", "host_has_profile_pic", "host_identity_verified",
    "host_neighbourhood", "neighbourhood_cleansed",
    "neighbourhood_group_cleansed", "zipcode",
    "property_type", "room_type", "accommodates", "bathrooms",
    "bathrooms_text", "bedrooms", "beds", "bed_type", "amenities",
    "guests_included", "minimum_nights", "maximum_nights",
    "minimum_minimum_nights", "maximum_minimum_nights",
    "minimum_nights_avg_ntm", "maximum_nights_avg_ntm",
    "has_availability", "availability_30", "availability_60",
    "availability_90", "availability_365", "availability_eoy",
    "number_of_reviews", "number_of_reviews_ltm", "number_of_reviews_l30d",
    "number_of_reviews_ly", "estimated_occupancy_l365d",
    "first_review", "last_review",
    "review_scores_rating", "review_scores_accuracy",
    "review_scores_cleanliness", "review_scores_checkin",
    "review_scores_communication", "review_scores_location",
    "review_scores_value", "license", "instant_bookable",
    "calculated_host_listings_count",
    "calculated_host_listings_count_entire_homes",
    "calculated_host_listings_count_private_rooms",
    "calculated_host_listings_count_shared_rooms", "reviews_per_month",
]
EXCLUDED = {
    "price/weekly_price/monthly_price/security_deposit/cleaning_fee/extra_people/price_quote_*/estimated_revenue_l365d":
        "價格或價格衍生，使用者否決歷史價格做特徵（price 僅保留在全集表供未來切分）",
    "listing_url/picture_url/host_url/host_profile_url/host_thumbnail_url/host_picture_url":
        "URL，無特徵價值",
    "host_id/host_name/host_profile_id": "身分識別",
    "scrape_id/last_scraped/calendar_last_scraped/calendar_updated/source":
        "scrape 中繼資料",
    "latitude/longitude": "原始資料已有，避免座標版本混雜",
    "host_location/host_about/city/state/country": "自由文字/常數，訊號弱",
}

AMENITY_FLAGS = {
    "doorman": ["doorman"], "elevator": ["elevator"],
    "gym": ["gym"], "pool": ["pool"], "hot_tub": ["hot tub"],
    "rooftop": ["rooftop"], "washer": ["washer"], "dryer": ["dryer"],
    "dishwasher": ["dishwasher"], "air_conditioning": ["air conditioning"],
    "heating": ["heating"], "dedicated_workspace": ["dedicated workspace"],
    "free_parking": ["free parking"], "paid_parking": ["paid parking"],
    "bathtub": ["bathtub"], "fireplace": ["fireplace", "indoor fireplace"],
    "kitchen": ["kitchen"], "wifi": ["wifi", "wireless internet"],
    "tv": ["tv", "cable tv", "hdtv"], "self_checkin": ["self check-in"],
    "lockbox": ["lockbox"], "smart_lock": ["smart lock"],
    "keypad": ["keypad"], "private_entrance": ["private entrance"],
    "patio_balcony": ["patio or balcony"], "backyard": ["backyard"],
    "garden": ["garden"], "bbq": ["bbq grill"],
    "coffee_maker": ["coffee maker"], "microwave": ["microwave"],
    "refrigerator": ["refrigerator"], "oven": ["oven"], "stove": ["stove"],
    "hair_dryer": ["hair dryer"], "iron": ["iron"],
    "hangers": ["hangers"], "essentials": ["essentials"],
    "smoke_alarm": ["smoke alarm", "smoke detector"],
    "carbon_monoxide": ["carbon monoxide alarm", "carbon monoxide detector"],
    "first_aid": ["first aid kit"], "fire_extinguisher": ["fire extinguisher"],
    "long_term_stays": ["long term stays allowed"],
    "luggage_dropoff": ["luggage dropoff allowed"],
    "pets_allowed": ["pets allowed"], "crib": ["crib"],
    "high_chair": ["high chair"], "sound_system": ["sound system"],
    "piano": ["piano"], "sauna": ["sauna"],
    "building_staff": ["building staff"],
    "window_ac": ["window ac"], "central_ac": ["central air conditioning"],
    "ceiling_fan": ["ceiling fan"], "portable_fan": ["portable fans"],
    "cleaning_products": ["cleaning products"],
    "shampoo": ["shampoo"], "body_soap": ["body soap"],
    "hot_water": ["hot water"], "bed_linens": ["bed linens"],
    "extra_pillows_blankets": ["extra pillows and blankets"],
    "room_darkening_shades": ["room-darkening shades"],
    "ethernet": ["ethernet connection"], "pocket_wifi": ["pocket wifi"],
    "breakfast": ["breakfast"], "wine_glasses": ["wine glasses"],
    "dining_table": ["dining table"], "desk": ["desk"],
}
DESC_KEYWORDS = ["luxury", "penthouse", "brownstone", "loft", "sunny",
                 "spacious", "renovated", "modern", "cozy", "quiet",
                 "rooftop", "terrace", "balcony", "garden", "fireplace",
                 "doorman", "elevator", "gym", "pool", "view", "skyline",
                 "historic", "charming", "bright", "private entrance",
                 "self check", "pet", "family", "romantic", "stylish",
                 "elegant", "stunning", "beautiful", "newly", "designer",
                 "townhouse", "duplex", "triplex", "basement", "attic",
                 "furnished", "utilities included", "all utilities",
                 "washer", "laundry", "dishwasher", "workspace", "desk"]

FAMILIES = {
    "physical": ["accommodates", "bathrooms_num", "bath_shared",
                 "bath_private", "detailed_bedrooms", "detailed_beds", "guests_included",
                 "accommodates_per_bedroom", "beds_per_accommodates"],
    "amenities": ["amenities_count", "amenities_luxury_count"] +
                 [f"amen_{k}" for k in AMENITY_FLAGS],
    "host": ["host_since_year", "hosts_time_as_host_years",
             "host_is_superhost", "host_listings_count",
             "host_total_listings_count", "host_identity_verified",
             "host_has_profile_pic", "host_verifications_count",
             "detailed_calculated_host_listings_count"],
    "review_scores": ["review_scores_rating_norm", "review_scores_accuracy_norm",
                      "review_scores_cleanliness_norm",
                      "review_scores_checkin_norm",
                      "review_scores_communication_norm",
                      "review_scores_location_norm",
                      "review_scores_value_norm", "review_scores_mean_norm",
                      "review_scores_min_norm"],
    "booking": ["maximum_nights_capped", "availability_30",
                "availability_60", "availability_90", "availability_eoy",
                "number_of_reviews_l30d", "number_of_reviews_ly",
                "estimated_occupancy_l365d", "instant_bookable",
                "minimum_nights_avg_ntm", "maximum_nights_avg_ntm"],
    "text": ["description_len", "description_words", "name_len"] +
            [f"desc_kw_{k.replace(' ', '_')}" for k in DESC_KEYWORDS],
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(x):
    if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
        return None
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return round(float(x), 6)
    return x


def parse_amenities(s):
    if not isinstance(s, str) or not s.strip() or s.strip() in ("[]", "{}"):
        return []
    s = s.strip()
    if s.startswith("["):
        try:
            return [str(a).strip().lower() for a in json.loads(s)]
        except Exception:
            pass
    inner = s.strip("{}")
    parts, cur, inq = [], "", False
    for ch in inner:
        if ch == '"':
            inq = not inq
        elif ch == "," and not inq:
            parts.append(cur); cur = ""
        else:
            cur += ch
    if cur:
        parts.append(cur)
    return [p.strip().strip('"').lower() for p in parts if p.strip()]


def parse_price(s):
    if pd.isna(s):
        return np.nan
    if isinstance(s, (int, float)):
        return float(s)
    t = re.sub(r"[^0-9.]", "", str(s))
    return float(t) if t else np.nan


def load_detailed(path, year):
    header = pd.read_csv(path, nrows=0).columns.tolist()
    usecols = ["id"] + [c for c in KEEP if c in header] + (["price"] if "price" in header else [])
    df = pd.read_csv(path, usecols=usecols, dtype={"id": str}, low_memory=False)
    df = df.drop_duplicates(subset="id", keep="first").set_index("id")
    df["price_num"] = df["price"].map(parse_price) if "price" in df else np.nan
    df = df.drop(columns=[c for c in ["price"] if c in df])
    return df


def merge_priority(d26, d19):
    """2026 優先、2019 補缺；回傳合併表與每欄來源分布。"""
    ids = d26.index.union(d19.index)
    out = pd.DataFrame(index=ids)
    source = {}
    for col in KEEP:
        a = d26[col] if col in d26 else pd.Series(np.nan, index=d26.index)
        b = d19[col] if col in d19 else pd.Series(np.nan, index=d19.index)
        a = a.reindex(ids); b = b.reindex(ids)
        out[col] = a.where(a.notna(), b)
        source[col] = {
            "from_2026": int(a.notna().sum()),
            "filled_2019": int((a.isna() & b.notna()).sum()),
            "still_missing": int((a.isna() & b.isna()).sum()),
        }
    out["in_2026"] = out.index.isin(d26.index).astype(int)
    out["in_2019"] = out.index.isin(d19.index).astype(int)
    out["price_2026"] = d26["price_num"].reindex(ids)
    out["price_2019"] = d19["price_num"].reindex(ids)
    out["price"] = out["price_2026"].where(out["price_2026"].notna(),
                                           out["price_2019"])
    out["price_source"] = np.where(out["price_2026"].notna(), "2026",
                                   np.where(out["price_2019"].notna(), "2019", "none"))
    return out, source


def derive(df):
    """由合併原始欄產出入模特徵（不含任何價格欄）。"""
    f = pd.DataFrame(index=df.index)
    f["detailed_matched"] = ((df["in_2026"] + df["in_2019"]) > 0).astype(int)
    f["detailed_in_2026"] = df["in_2026"]
    f["detailed_in_2019"] = df["in_2019"]
    num = lambda c: pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    for c in ["accommodates", "bedrooms", "beds", "guests_included",
              "host_listings_count", "host_total_listings_count",
              "calculated_host_listings_count",
              "calculated_host_listings_count_entire_homes",
              "calculated_host_listings_count_private_rooms",
              "calculated_host_listings_count_shared_rooms",
              "availability_30", "availability_60", "availability_90",
              "availability_365", "availability_eoy", "minimum_nights",
              "minimum_nights_avg_ntm", "maximum_nights_avg_ntm",
              "number_of_reviews", "number_of_reviews_ltm",
              "number_of_reviews_l30d", "number_of_reviews_ly",
              "estimated_occupancy_l365d", "reviews_per_month",
              "hosts_time_as_host_years", "hosts_time_as_host_months",
              "hosts_time_as_user_years", "hosts_time_as_user_months"]:
        f[c] = num(c)
    for c in ["bedrooms", "beds", "minimum_nights", "number_of_reviews",
              "number_of_reviews_ltm", "availability_365", "reviews_per_month",
              "calculated_host_listings_count"]:
        if c in f:
            f["detailed_" + c] = f.pop(c)
    f["maximum_nights_capped"] = num("maximum_nights").clip(upper=3650)
    # bathrooms：2026 bathrooms_text 優先解析，2019 bathrooms 數值補
    bt = df["bathrooms_text"].astype(str).str.lower() if "bathrooms_text" in df else pd.Series("", index=df.index)
    bnum = bt.str.extract(r"([\d.]+)")[0].astype(float)
    bnum = bnum.where(~bt.str.contains("half-bath", na=False), 0.5)
    f["bathrooms_num"] = bnum.where(bnum.notna(), num("bathrooms"))
    f["bath_shared"] = np.where(bt.str.contains("shared", na=False), 1.0,
                                np.where(bt.str.contains("bath", na=False), 0.0, np.nan))
    f["bath_private"] = np.where(bt.str.contains("private", na=False), 1.0,
                                 np.where(bt.str.contains("bath", na=False), 0.0, np.nan))
    f["accommodates_per_bedroom"] = f["accommodates"] / (f["detailed_bedrooms"].fillna(0) + 1)
    f["beds_per_accommodates"] = f["detailed_beds"] / f["accommodates"].replace(0, np.nan)
    # categorical 原樣保留（入模時編碼）
    for c in ["property_type", "bed_type",
              "neighbourhood_cleansed", "neighbourhood_group_cleansed",
              "zipcode", "host_response_time", "host_neighbourhood"]:
        if c in df:
            f[c] = df[c]
    if "room_type" in df:
        f["detailed_room_type"] = df["room_type"]
    for c in ["host_is_superhost", "host_has_profile_pic",
              "host_identity_verified", "instant_bookable", "has_availability"]:
        if c in df:
            f[c] = df[c].map(lambda v: 1.0 if v == "t" else (0.0 if v == "f" else np.nan))
    # host_since 年份
    hs = pd.to_datetime(df["host_since"], errors="coerce") if "host_since" in df else pd.Series(pd.NaT, index=df.index)
    f["host_since_year"] = hs.dt.year.astype(float)
    f["host_verifications_count"] = df["host_verifications"].map(
        lambda v: len(ast.literal_eval(v)) if isinstance(v, str) and v.startswith("[") else np.nan) \
        if "host_verifications" in df else np.nan
    for c in ["host_response_rate", "host_acceptance_rate"]:
        if c in df:
            f[c] = df[c].astype(str).str.rstrip("%").replace("nan", np.nan).astype(float)
    # review 分項正規化：2026 為 0-5、2019 rating 0-100 / 分項 0-10，統一到 0-5
    for c in ["review_scores_rating", "review_scores_accuracy",
              "review_scores_cleanliness", "review_scores_checkin",
              "review_scores_communication", "review_scores_location",
              "review_scores_value"]:
        v = num(c)
        scale = np.where(v > 10, 20.0, np.where(v > 5, 2.0, 1.0))
        f[c + "_norm"] = v / scale
    score_cols = [c + "_norm" for c in ["review_scores_accuracy",
                  "review_scores_cleanliness", "review_scores_checkin",
                  "review_scores_communication", "review_scores_location",
                  "review_scores_value"]]
    f["review_scores_mean_norm"] = f[score_cols].mean(axis=1)
    f["review_scores_min_norm"] = f[score_cols].min(axis=1)
    # amenities
    amen = df["amenities"].map(parse_amenities) if "amenities" in df else pd.Series([[]] * len(df), index=df.index)
    f["amenities_count"] = amen.map(len).astype(float)
    f.loc[df["amenities"].isna(), "amenities_count"] = np.nan
    luxury = {"doorman", "elevator", "gym", "pool", "hot tub", "rooftop",
              "sauna", "piano", "building staff", "free parking on premises"}
    f["amenities_luxury_count"] = amen.map(
        lambda lst: sum(1 for a in lst if any(k in a for k in luxury))).astype(float)
    f.loc[df["amenities"].isna(), "amenities_luxury_count"] = np.nan
    def amen_match(lst, keys):
        for a in lst:
            for k in keys:
                if a == k or a.startswith(k + " ") or a.startswith(k + " -") or a.endswith(" " + k):
                    if k == "dryer" and "hair" in a:
                        continue
                    return 1.0
        return 0.0
    for flag, keys in AMENITY_FLAGS.items():
        f[f"amen_{flag}"] = amen.map(lambda lst, keys=keys: amen_match(lst, keys))
        f.loc[df["amenities"].isna(), f"amen_{flag}"] = np.nan
    # description / name 文字
    desc = df["description"].fillna(df["summary"]) if "summary" in df else df["description"]
    dl = desc.astype(str).str.lower()
    has_desc = desc.notna()
    f["description_len"] = np.where(has_desc, desc.astype(str).str.len(), np.nan)
    f["description_words"] = np.where(has_desc, desc.astype(str).str.split().str.len(), np.nan)
    for kw in DESC_KEYWORDS:
        f[f"desc_kw_{kw.replace(' ', '_')}"] = np.where(
            has_desc, dl.str.contains(re.escape(kw), regex=True).astype(float), np.nan)
    if "name" in df:
        f["name_len"] = np.where(df["name"].notna(), df["name"].astype(str).str.len(), np.nan)
    return f, amen


def mi_binned(x, y, bins=20):
    def digitize(v):
        edges = np.unique(np.quantile(v, np.linspace(0, 1, bins + 1)[1:-1]))
        return np.digitize(v, edges)
    xi, yi = digitize(x), digitize(y)
    mi = 0.0
    for a in np.unique(xi):
        pa = (xi == a).mean()
        for b in np.unique(yi):
            pab = ((xi == a) & (yi == b)).mean()
            if pab > 0:
                mi += pab * np.log(pab / (pa * (yi == b).mean()))
    return float(mi)


def relation(s, price):
    d = pd.DataFrame({"x": pd.to_numeric(s, errors="coerce"), "p": price}).dropna()
    if len(d) < 30 or d["x"].nunique() < 2:
        return {"n": int(len(d))}
    logp = np.log1p(d["p"].astype(float)); x = d["x"].astype(float)
    return {"n": int(len(d)),
            "pearson_logprice": clean(np.corrcoef(x, logp)[0, 1]),
            "spearman_logprice": clean(stats.spearmanr(x, logp).statistic),
            "mi_nats": clean(mi_binned(x.values, logp.values))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(Path.home() / "workspace/airbnb-autoresearch-prepared"))
    args = ap.parse_args()
    base = Path(args.base).expanduser()
    det = base / "external/detailed"
    out_dir = base / "external_features"
    p26 = det / "listings_2026-09-14.csv.gz"
    p19 = det / "listings_2019-09-13.csv"

    d26 = load_detailed(p26, 2026)
    d19 = load_detailed(p19, 2019)
    union, source_dist = merge_priority(d26, d19)
    feats, amen_lists = derive(union)

    splits = {}
    for name, fn in [("train", "train.csv"), ("valid", "valid_X.csv"),
                     ("test", "test_X.csv")]:
        splits[name] = pd.read_csv(base / "prepared" / fn,
                                   dtype={"id": str}, low_memory=False)
    orig_ids = set()
    for s in splits.values():
        orig_ids |= set(s["id"])
    split_of = {}
    for name, s in splits.items():
        for i in s["id"]:
            split_of[i] = name

    # 配對率
    match = {}
    for name, s in splits.items():
        ids = s["id"]
        in26 = ids.isin(d26.index); in19 = ids.isin(d19.index)
        match[name] = {
            "n": int(len(ids)),
            "only_2026": int((in26 & ~in19).sum()),
            "only_2019": int((~in26 & in19).sum()),
            "both": int((in26 & in19).sum()),
            "either": int((in26 | in19).sum()),
            "neither": int((~in26 & ~in19).sum()),
        }
        match[name]["either_rate"] = round(match[name]["either"] / len(ids), 6)

    # 特徵表（無價格欄）
    feat_hashes = {}
    for name, s in splits.items():
        tab = feats.reindex(s["id"].values)
        tab.insert(0, "id", s["id"].values)
        tab["detailed_matched"] = tab["detailed_matched"].fillna(0).astype(int)
        tab["detailed_in_2026"] = tab["detailed_in_2026"].fillna(0).astype(int)
        tab["detailed_in_2019"] = tab["detailed_in_2019"].fillna(0).astype(int)
        p = out_dir / f"detailed_features_{name}.csv"
        tab.to_csv(p, index=False)
        feat_hashes[name] = {"path": str(p), "rows": int(len(tab)),
                             "cols": int(tab.shape[1]), "sha256": sha256(p)}

    # 合併全集表（保留 price 供未來切分；標記來源與 split）
    union_out = union.copy()
    union_out.insert(0, "id", union_out.index)
    union_out["in_original_split"] = union_out["id"].isin(orig_ids).astype(int)
    union_out["original_split"] = union_out["id"].map(split_of).fillna("none")
    union_out["source_years"] = np.where(
        (union_out["in_2026"] == 1) & (union_out["in_2019"] == 1), "both",
        np.where(union_out["in_2026"] == 1, "2026_only", "2019_only"))
    pu = out_dir / "detailed_union_all.csv"
    union_out.to_csv(pu, index=False)

    new_rows = union_out[union_out["in_original_split"] == 0]
    union_stats = {
        "rows_2026": int(len(d26)), "rows_2019": int(len(d19)),
        "union_rows": int(len(union_out)),
        "both_years": int(((union_out.in_2026 == 1) & (union_out.in_2019 == 1)).sum()),
        "only_2026": int(((union_out.in_2026 == 1) & (union_out.in_2019 == 0)).sum()),
        "only_2019": int(((union_out.in_2026 == 0) & (union_out.in_2019 == 1)).sum()),
        "overlap_original_20753": int(union_out["in_original_split"].sum()),
        "new_rows": int(len(new_rows)),
        "new_rows_with_price": int(new_rows["price"].notna().sum()),
        "union_with_price": int(union_out["price"].notna().sum()),
        "new_price_median": clean(new_rows["price"].median()),
        "new_price_mean": clean(new_rows["price"].mean()),
        "new_price_p90": clean(new_rows["price"].quantile(0.9)),
        "new_price_p99": clean(new_rows["price"].quantile(0.99)),
        "new_by_source": new_rows["source_years"].value_counts().to_dict(),
        "union_file": {"path": str(pu), "sha256": sha256(pu),
                       "cols": int(union_out.shape[1])},
    }

    # EDA：train target 關係
    train = splits["train"].set_index("id")
    ftr = feats.reindex(train.index)
    price = train["price"].astype(float)
    matched = ftr["detailed_matched"].fillna(0) == 1
    surv = {
        "matched_n": int(matched.sum()), "unmatched_n": int((~matched).sum()),
        "matched_price_median": clean(price[matched].median()),
        "unmatched_price_median": clean(price[~matched].median()),
        "matched_price_mean": clean(price[matched].mean()),
        "unmatched_price_mean": clean(price[~matched].mean()),
        "matched_price_p90": clean(price[matched].quantile(0.9)),
        "unmatched_price_p90": clean(price[~matched].quantile(0.9)),
    }
    numeric_cols = [c for c in feats.columns
                    if pd.api.types.is_numeric_dtype(feats[c])
                    and c not in ("detailed_matched", "detailed_in_2026",
                                  "detailed_in_2019")]
    col_stats = {}
    for c in numeric_cols:
        s = ftr[c]
        col_stats[c] = {
            "missing_rate_train": round(float(s.isna().mean()), 6),
            "coverage_matched": round(float(s[matched].notna().mean()), 6) if matched.sum() else None,
            "median": clean(s.median()), "mean": clean(s.mean()),
            **relation(s, price),
        }
    ranked = sorted(
        [(c, v.get("spearman_logprice")) for c, v in col_stats.items()
         if v.get("spearman_logprice") is not None],
        key=lambda t: -abs(t[1]))
    # amenities 旗標中位數差
    amen_stats = {}
    for flag in AMENITY_FLAGS:
        c = f"amen_{flag}"; s = ftr[c]
        on, off = price[s == 1], price[s == 0]
        amen_stats[flag] = {
            "coverage": round(float((s == 1).mean()), 6),
            "n_on": int((s == 1).sum()),
            "median_on": clean(on.median()) if len(on) else None,
            "median_off": clean(off.median()) if len(off) else None,
            "median_diff": clean(on.median() - off.median()) if len(on) and len(off) else None,
        }
    amen_top = Counter(a for lst in amen_lists.reindex(train.index).dropna()
                       for a in lst).most_common(40)
    # 與既有 base 欄相關（重點）
    base_cols = ["bedrooms", "beds", "baths", "rating", "minimum_nights",
                 "number_of_reviews", "availability_365",
                 "calculated_host_listings_count", "latitude", "longitude"]
    corr_focus = {}
    for c in [x for x in ranked[:15]]:
        col = c[0]
        row = {}
        for b in base_cols:
            d = pd.DataFrame({"x": pd.to_numeric(ftr[col], errors="coerce"), "y": pd.to_numeric(train[b], errors="coerce")}).dropna()
            if len(d) > 30 and d["x"].nunique() > 2 and d["y"].nunique() > 2:
                row[b] = clean(stats.spearmanr(d["x"], d["y"]).statistic)
        corr_focus[col] = row
    fam_rank = {}
    for fam, cols in FAMILIES.items():
        vals = [abs(col_stats[c]["spearman_logprice"]) for c in cols
                if c in col_stats and col_stats[c].get("spearman_logprice") is not None]
        fam_rank[fam] = {"max_abs_spearman": clean(max(vals)) if vals else None,
                         "mean_abs_spearman": clean(np.mean(vals)) if vals else None,
                         "n_cols": len(cols)}

    stats_out = {
        "seed": SEED,
        "environment": {"python": sys.version.split()[0],
                        "platform": platform.platform(),
                        "pandas": pd.__version__, "numpy": np.__version__,
                        "scipy": scipy.__version__},
        "inputs": {str(p26): sha256(p26), str(p19): sha256(p19)},
        "match_rates": match, "union": union_stats,
        "source_distribution": source_dist,
        "survivorship_train": surv,
        "feature_files": feat_hashes,
        "n_feature_cols": int(feats.shape[1]),
        "column_stats_train": col_stats,
        "ranked_by_abs_spearman": ranked,
        "amenity_flags": amen_stats,
        "amenity_top40_train_matched": amen_top,
        "corr_with_base_top15": corr_focus,
        "family_rank": fam_rank,
        "excluded_columns": EXCLUDED,
    }
    pj = out_dir / "detailed_eda_stats.json"
    pj.write_text(json.dumps(stats_out, ensure_ascii=False, indent=1, default=str))

    # 報告
    L = []
    L.append("# Detailed Listings（2019 + 2026）配對與 EDA 報告\n")
    L.append("使用者 2026-12-14 決定：兩版都用、不管時間、重複資訊優先 2026、"
             "2019 補缺；不用歷史價格做特徵。原始全列保留，合併全集表保留 "
             "price 供未來新訓練/測試集；本次 EDA target 關係只用原始 train，"
             "valid/test 只產特徵不碰標籤。Vintage 提醒：2026 欄位含未來狀態"
             "（superhost、review 分項、availability 等），2019 欄位為五年前狀態，"
             "解讀時須知。\n")
    L.append("## 1. 來源\n")
    L.append(f"- 2026 detailed：listings_2026-09-14.csv.gz，{len(d26):,} 列 × 90 欄，"
             f"sha256 `{sha256(p26)[:16]}…`，Inside Airbnb CC BY 4.0。")
    L.append(f"- 2019 detailed：listings_2019-09-13.csv（GitHub oggyluky11/Data 副本，"
             f"Inside Airbnb 2019-09-13 快照），{len(d19):,} 列 × 59 欄，"
             f"sha256 `{sha256(p19)[:16]}…`，CC BY 4.0。\n")
    L.append("## 2. 與原始 split 配對率\n")
    L.append("| split | n | 只2026 | 只2019 | 兩者 | 任一 | 都沒有 | 任一配對率 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for name, m in match.items():
        L.append(f"| {name} | {m['n']:,} | {m['only_2026']:,} | {m['only_2019']:,} "
                 f"| {m['both']:,} | {m['either']:,} | {m['neither']:,} "
                 f"| {m['either_rate']:.1%} |")
    L.append("\n## 3. 合併全集（未來新 split 規模）\n")
    u = union_stats
    L.append(f"- 2026 {u['rows_2026']:,} 列、2019 {u['rows_2019']:,} 列，"
             f"id 去重合併 {u['union_rows']:,} 列（兩年都有 {u['both_years']:,}、"
             f"只2026 {u['only_2026']:,}、只2019 {u['only_2019']:,}）。")
    L.append(f"- 與原始 20,753 列（train+valid+test）重疊 {u['overlap_original_20753']:,} 列；"
             f"新增 {u['new_rows']:,} 列，其中有 price {u['new_rows_with_price']:,} 列，"
             f"價格中位數 {u['new_price_median']}、平均 {u['new_price_mean']}、"
             f"P90 {u['new_price_p90']}、P99 {u['new_price_p99']}（2026 優先、2019 補，"
             "僅分布描述，未做特徵）。")
    L.append(f"- 全集有 price 共 {u['union_with_price']:,} 列，未來可切新 split 的規模約此數；"
             "注意價格 vintage 混雜（2026/2019），切分前須決定價格基準年。")
    L.append(f"- 全集表 detailed_union_all.csv（{u['union_file']['cols']} 欄，含 price、"
             "source_years、in_original_split、original_split）。\n")
    L.append("## 4. 存續偏誤（train）\n")
    L.append(f"matched {surv['matched_n']:,} 筆價格中位數 {surv['matched_price_median']}、"
             f"平均 {surv['matched_price_mean']}、P90 {surv['matched_price_p90']}；"
             f"unmatched {surv['unmatched_n']:,} 筆中位數 {surv['unmatched_price_median']}、"
             f"平均 {surv['unmatched_price_mean']}、P90 {surv['unmatched_price_p90']}。"
             "配不到的房源若價格分布不同，detailed 特徵的增量只適用於 matched 子群，"
             "OOF 須分 matched/unmatched 報告。\n")
    L.append("## 5. 欄位保留/排除\n")
    L.append(f"特徵表共 {feats.shape[1]} 欄（id 另計）。保留：物理屬性、amenities 展開、"
             "host 屬性、review 分項（正規化 0-5）、booking/availability、"
             "description/name 文字旗標、categorical 原欄。排除：")
    for k, v in EXCLUDED.items():
        L.append(f"- {k}：{v}")
    L.append("\n每欄來源分布（2026/2019補/仍缺）見 detailed_eda_stats.json "
             "source_distribution。\n")
    L.append("## 6. 與 log price 關係最強欄位（train，Spearman）\n")
    L.append("| 欄位 | Spearman | Pearson(log) | MI(nats) | n | train缺值率 | 中位數 |")
    L.append("|---|---|---|---|---|---|---|")
    for c, sp in ranked[:30]:
        v = col_stats[c]
        L.append(f"| {c} | {sp} | {v.get('pearson_logprice')} | {v.get('mi_nats')} "
                 f"| {v.get('n')} | {v['missing_rate_train']:.1%} | {v['median']} |")
    L.append("\n## 7. Amenities 旗標（覆蓋率與價格中位數差，train）\n")
    L.append("| 旗標 | 覆蓋率 | n_on | 中位數(有) | 中位數(無) | 差 |")
    L.append("|---|---|---|---|---|---|")
    for flag, v in sorted(amen_stats.items(),
                          key=lambda kv: -(abs(kv[1]["median_diff"] or 0))):
        L.append(f"| {flag} | {v['coverage']:.1%} | {v['n_on']:,} "
                 f"| {v['median_on']} | {v['median_off']} | {v['median_diff']} |")
    L.append("\n## 8. 家族潛力與 OOF 建議分組\n")
    for fam, v in sorted(fam_rank.items(),
                         key=lambda kv: -(kv[1]["max_abs_spearman"] or 0)):
        L.append(f"- {fam}：{v['n_cols']} 欄，max |Spearman| {v['max_abs_spearman']}，"
                 f"mean {v['mean_abs_spearman']}")
    L.append("\n建議 OOF 分組依序：physical、amenities、review_scores、host、"
             "booking、text；每組對主 base 做 train grouped OOF 配對，"
             "並分 matched/unmatched 報告。單變量強度不等於增量"
             "（外部環境特徵前例），須配對判定。")
    L.append("\n## 9. 復現\n")
    L.append("```\n~/workspace/airbnb-autoresearch-venv/bin/python "
             "external_features/scripts/detailed_eda.py "
             "--base ~/workspace/airbnb-autoresearch-prepared\n```")
    L.append(f"環境 Python {sys.version.split()[0]}、pandas {pd.__version__}、"
             f"numpy {np.__version__}、scipy {scipy.__version__}；seed {SEED}；"
             "MI 為分位分箱 20 箱 plug-in（同 external_eda）。")
    for name, h in feat_hashes.items():
        L.append(f"- detailed_features_{name}.csv：{h['rows']:,} 列 × {h['cols']} 欄，"
                 f"sha256 `{h['sha256'][:16]}…`")
    pr = out_dir / "DETAILED_EDA_REPORT.md"
    pr.write_text("\n".join(L) + "\n")
    print(json.dumps({"match": match, "union": union_stats,
                      "surv": surv, "top15": ranked[:15],
                      "family": fam_rank}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""外部特徵 EDA（步 1 連結驗證複核 + 步 2 完整 EDA）。

只用 train 做 target 關係分析；valid/test 只查覆蓋率，不讀 valid_y/test_y。
不跑模型 fit。MI 以分位分箱 plug-in 估計（環境無 sklearn，見報告說明）。

用法：
  python scripts/external_eda.py \
      --features-dir ~/workspace/airbnb-autoresearch-prepared/external_features \
      --train ~/workspace/airbnb-autoresearch-prepared/prepared/train.csv \
      --out-dir ~/workspace/airbnb-autoresearch-prepared/external_features
輸出：EXTERNAL_EDA_REPORT.md、external_eda_stats.json（決定性，無隨機成分；seed 固定記錄）。
"""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import stats

SEED = 42

FAMILIES = {
    "acs": ["acs_median_rent", "acs_median_income", "acs_median_home_value",
            "acs_renter_share", "acs_rent_dw500"],
    "subway": ["subway_nearest_entrance_log_m", "subway_nearest_entrance_m",
               "subway_complex_500m", "subway_routes_500m",
               "subway_complex_1000m", "cbd_distance_m"],
    "parks": ["park_nearest_ge1acre_m", "park_nearest_ge10acre_m",
              "park_area_500m_log_acres", "shoreline_nearest_m"],
    "nypd": ["nypd_felony_500m_log1p", "nypd_misdemeanor_500m_log1p"],
    "restaurants": ["restaurants_500m_log1p"],
    "employment": ["employment_500m_log1p"],
    "zillow": ["zori_2023_12", "zori_yoy"],
    "bus_ferry": ["bus_nearest_stop_m", "bus_stops_500m",
                  "ferry_nearest_m_vintage2026"],
    "landmarks": ["landmark_nearest_m", "landmarks_500m_log1p"],
}
MAIN_COLS = [c for cols in FAMILIES.values() for c in cols]  # 24
EXT_NONPRICE = [f"alt{y}_{s}" for y in (2023, 2019)
                for s in ("matched", "hist_reviews", "hist_min_nights",
                          "hist_reviews_per_month")]
EXT_PRICE = ["alt2023_hist_price_log", "alt2019_hist_price_log"]
DOF_COLS = ["dof_median_sale_500m_log", "dof_sales_500m_log1p"]
ORIG_NUMERIC = ["latitude", "longitude", "minimum_nights", "number_of_reviews",
                "reviews_per_month", "calculated_host_listings_count",
                "availability_365", "number_of_reviews_ltm", "bedrooms",
                "beds", "baths"]


def sha256(path: Path) -> str:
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


def describe(s: pd.Series) -> dict:
    v = s.dropna().astype(float)
    if len(v) == 0:
        return {"count": 0, "missing_rate": 1.0}
    q = np.quantile(v, [0, .01, .05, .25, .5, .75, .95, .99, 1])
    return {
        "count": int(len(v)), "missing": int(s.isna().sum()),
        "missing_rate": round(float(s.isna().mean()), 6),
        "mean": clean(v.mean()), "std": clean(v.std()),
        "min": clean(q[0]), "p01": clean(q[1]), "p05": clean(q[2]),
        "p25": clean(q[3]), "median": clean(q[4]), "p75": clean(q[5]),
        "p95": clean(q[6]), "p99": clean(q[7]), "max": clean(q[8]),
        "skew": clean(stats.skew(v)) if v.nunique() > 2 else None,
        "n_unique": int(v.nunique()),
        "n_negative": int((v < 0).sum()), "n_zero": int((v == 0).sum()),
    }


def mutual_information_binned(x: np.ndarray, y: np.ndarray, bins: int = 20) -> float:
    """分位分箱 plug-in MI（nats）。決定性估計，非 sklearn kNN 估計。"""
    def digitize(v):
        edges = np.unique(np.quantile(v, np.linspace(0, 1, bins + 1)[1:-1]))
        return np.digitize(v, edges)
    xi, yi = digitize(x), digitize(y)
    n = len(x)
    mi = 0.0
    for a in np.unique(xi):
        pa = (xi == a).mean()
        for b in np.unique(yi):
            pab = ((xi == a) & (yi == b)).mean()
            if pab > 0:
                mi += pab * np.log(pab / (pa * (yi == b).mean()))
    return float(mi)


def target_relation(s: pd.Series, price: pd.Series) -> dict:
    df = pd.DataFrame({"x": s, "p": price}).dropna()
    if len(df) < 30 or df["x"].nunique() < 3:
        return {"n": int(len(df)), "note": "insufficient variation"}
    logp = np.log1p(df["p"].astype(float))
    x = df["x"].astype(float)
    return {
        "n": int(len(df)),
        "pearson_price": clean(np.corrcoef(x, df["p"])[0, 1]),
        "pearson_logprice": clean(np.corrcoef(x, logp)[0, 1]),
        "spearman_price": clean(stats.spearmanr(x, df["p"]).statistic),
        "spearman_logprice": clean(stats.spearmanr(x, logp).statistic),
        "mi_binned20_logprice_nats": clean(
            mutual_information_binned(x.to_numpy(), logp.to_numpy())),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--features-dir", required=True)
    ap.add_argument("--train", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    fdir, out = Path(args.features_dir).expanduser(), Path(args.out_dir).expanduser()
    train_path = Path(args.train).expanduser()
    np.random.seed(SEED)

    files = {k: fdir / f"external_features_{k}.csv"
             for k in ("train", "valid", "test")}
    feats = {k: pd.read_csv(p, dtype={"id": str}) for k, p in files.items()}
    train = pd.read_csv(train_path, dtype={"id": str})
    merged = train.merge(feats["train"], on="id", how="inner",
                         validate="one_to_one")
    assert len(merged) == len(train) == len(feats["train"]), "train id 對齊失敗"

    result = {
        "meta": {
            "seed": SEED,
            "python": sys.version.split()[0], "platform": platform.platform(),
            "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "sklearn": "not available; MI = quantile-binned plug-in, 20 bins, nats",
            "input_sha256": {**{k: sha256(p) for k, p in files.items()},
                             "train_csv": sha256(train_path)},
            "rows": {k: int(len(v)) for k, v in feats.items()},
            "train_rows": int(len(train)),
            "id_unique": {k: int(v["id"].nunique()) for k, v in feats.items()},
            "id_overlap_train_valid": int(len(set(feats["train"]["id"])
                                              & set(feats["valid"]["id"]))),
            "id_overlap_train_test": int(len(set(feats["train"]["id"])
                                             & set(feats["test"]["id"]))),
            "id_overlap_valid_test": int(len(set(feats["valid"]["id"])
                                             & set(feats["test"]["id"]))),
            "main_cols": MAIN_COLS, "ext_nonprice_cols": EXT_NONPRICE,
            "ext_price_cols": EXT_PRICE, "dof_cols": DOF_COLS,
        },
        "missing_rate_by_split": {},
        "distribution_train": {},
        "target_relation_train": {},
        "extension_coverage_train": {},
        "group_medians_train": {},
        "corr_with_original_train": {},
        "high_corr_pairs_main": [],
    }
    all_cols = MAIN_COLS + DOF_COLS + EXT_NONPRICE + EXT_PRICE
    for col in all_cols:
        result["missing_rate_by_split"][col] = {
            k: round(float(feats[k][col].isna().mean()), 6) for k in feats}
    for col in MAIN_COLS:
        result["distribution_train"][col] = describe(merged[col])
        result["target_relation_train"][col] = target_relation(
            merged[col], merged["price"])
    for col in EXT_NONPRICE + EXT_PRICE + DOF_COLS:
        d = describe(merged[col])
        result["extension_coverage_train"][col] = {
            "missing_rate": d.get("missing_rate"), "count": d.get("count"),
            "median": d.get("median"), "mean": d.get("mean")}

    # 分組統計（train）：room_type / borough / 價格區間
    merged["price_band"] = pd.cut(
        merged["price"], [-np.inf, 125, 306, np.inf],
        labels=["<=P50(125)", "P50-P90(125-306)", ">P90(306)"])
    for group_col in ("room_type", "neighbourhood_group", "price_band"):
        g = {}
        for name, sub in merged.groupby(group_col, observed=True):
            g[str(name)] = {
                "n": int(len(sub)),
                "price_median": clean(sub["price"].median()),
                "feature_medians": {c: clean(sub[c].median())
                                    for c in MAIN_COLS},
            }
        result["group_medians_train"][group_col] = g

    # 與原始特徵相關（Spearman，train）
    orig = merged[ORIG_NUMERIC].apply(pd.to_numeric, errors="coerce")
    for col in MAIN_COLS:
        rel = {}
        for oc in ORIG_NUMERIC:
            df = pd.DataFrame({"x": merged[col], "y": orig[oc]}).dropna()
            if len(df) > 30 and df["x"].nunique() > 2 and df["y"].nunique() > 2:
                rel[oc] = clean(stats.spearmanr(df["x"], df["y"]).statistic)
        result["corr_with_original_train"][col] = dict(
            sorted(rel.items(), key=lambda kv: -abs(kv[1]))[:4])

    # 新欄彼此高相關對（Pearson，pairwise complete）
    corr = merged[MAIN_COLS].corr(method="pearson", min_periods=100)
    pairs = []
    for i, a in enumerate(MAIN_COLS):
        for b in MAIN_COLS[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r) and abs(r) > 0.7:
                pairs.append({"a": a, "b": b, "pearson_r": clean(r)})
    result["high_corr_pairs_main"] = sorted(
        pairs, key=lambda d: -abs(d["pearson_r"]))

    out.mkdir(parents=True, exist_ok=True)
    stats_path = out / "external_eda_stats.json"
    stats_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    report = build_report(result)
    report_path = out / "EXTERNAL_EDA_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"wrote {report_path} sha256={sha256(report_path)}")
    print(f"wrote {stats_path} sha256={sha256(stats_path)}")
    return 0


FAMILY_NOTES = {
    "acs": ("街區租金/收入水準是價格的直接市場訊號，預期增量最高；"
            "tract 邊界誤配為平滑噪音，home_value 有 top-code。"),
    "subway": ("可達性連續距離對偏移穩健；500m 計數在門檻附近敏感。"
               "2024 同年靜態快照，車站位置年內幾乎不變。"),
    "parks": ("現行版以 acquisitiondate 篩 ≤2024；polygon 距離對 150m 偏移"
              "中等敏感，市中心小廣場定義需事先寫死。"),
    "nypd": ("投訴密度混人口/商業密度與報案傾向（confound），"
             "方向可能反直覺，解讀不可標籤化街區。2023 年資料。"),
    "restaurants": ("商業活力代理；survivorship bias（只剩存續店家），"
                    "camis 去重。"),
    "employment": ("LODES 2021 block 就業數，CBD 距離以外的就業可達性；"
                   "block 代表點邊界效應。"),
    "zillow": ("ZIP 租金指數與目標概念最接近；事後修訂 vintage 噪音、"
               "ZIP 邊界誤判、約 12% 缺值。只用 ≤2023-12。"),
    "bus_ferry": ("公車 2023-12-31 切片可用；渡輪 2026 vintage 只作敏感度。"),
    "landmarks": ("歷史街區代理訊號，desdate 篩 ≤2023。"),
}


def fmt(v, nd=3):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def build_report(r: dict) -> str:
    m = r["meta"]
    L = []
    L.append("# 外部特徵 EDA 報告（步 1 連結驗證複核 + 步 2 完整 EDA）\n")
    L.append("日期：2026-12-13。範圍：主要階段 24 欄環境特徵為主；"
             "延伸欄位（非價格歷史 8 欄、歷史價格 2 欄）只記覆蓋與分布，"
             "不入主要分析；DOF 2 欄全缺值佔位。只用 train 做 target 關係，"
             "valid/test 只查覆蓋率，未讀 valid_y/test_y，未跑模型。\n")
    L.append("## 復現資訊\n")
    L.append(f"- 環境：Python {m['python']}、numpy {m['numpy']}、"
             f"pandas {m['pandas']}、scipy {m['scipy']}、seed {m['seed']}")
    L.append(f"- sklearn：{m['sklearn']}")
    for k, h in m["input_sha256"].items():
        L.append(f"- 輸入 {k} SHA-256：`{h}`")
    L.append("- 執行：`~/workspace/airbnb-autoresearch-venv/bin/python "
             "scripts/external_eda.py --features-dir <external_features> "
             "--train <prepared/train.csv> --out-dir <external_features>`")
    L.append("- 輸出：本報告與 `external_eda_stats.json`（全部數值的機器可讀版）；"
             "程式決定性、無隨機成分，重跑應得相同 hash。\n")

    L.append("## 步 1 連結驗證複核\n")
    L.append(f"- 列數：train {m['rows']['train']}、valid {m['rows']['valid']}、"
             f"test {m['rows']['test']}，與共同 split 一致；id 皆唯一"
             f"（{m['id_unique']}）。")
    L.append(f"- id 跨 split 重疊：train∩valid {m['id_overlap_train_valid']}、"
             f"train∩test {m['id_overlap_train_test']}、"
             f"valid∩test {m['id_overlap_valid_test']}（應皆為 0）。")
    L.append("- train 與特徵表以 id one-to-one merge 全數對齊。")
    L.append("- 座標偏移約 150m：距離/半徑聚合穩健，tract/ZIP 邊界誤配為"
             "平滑噪音；500m 計數在門檻附近敏感。\n")
    L.append("### 缺值率（分 split）\n")
    L.append("| 欄位 | train | valid | test |")
    L.append("|---|---|---|---|")
    for col, d in r["missing_rate_by_split"].items():
        L.append(f"| {col} | {d['train']:.3f} | {d['valid']:.3f} | {d['test']:.3f} |")
    L.append("")

    L.append("## 步 2 EDA（train only）\n")
    L.append("### 分布（主要 24 欄）\n")
    L.append("| 欄位 | n | 缺值率 | mean | std | p01 | p25 | median | p75 | p99 | skew | 負值數 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for col in MAIN_COLS:
        d = r["distribution_train"][col]
        L.append(f"| {col} | {d.get('count')} | {fmt(d.get('missing_rate'))} | "
                 f"{fmt(d.get('mean'),2)} | {fmt(d.get('std'),2)} | {fmt(d.get('p01'),2)} | "
                 f"{fmt(d.get('p25'),2)} | {fmt(d.get('median'),2)} | {fmt(d.get('p75'),2)} | "
                 f"{fmt(d.get('p99'),2)} | {fmt(d.get('skew'),2)} | {d.get('n_negative')} |")
    L.append("")
    L.append("### 與 target 關係（train）\n")
    L.append("MI 為分位分箱（20 箱）plug-in 估計，單位 nats；環境無 sklearn，"
             "非 kNN 估計，數值只作欄間相對比較。\n")
    L.append("| 欄位 | n | Pearson(price) | Pearson(log) | Spearman(price) | Spearman(log) | MI(log) |")
    L.append("|---|---|---|---|---|---|---|")
    ranked = sorted(MAIN_COLS, key=lambda c: -abs(
        r["target_relation_train"][c].get("spearman_logprice") or 0))
    for col in ranked:
        d = r["target_relation_train"][col]
        L.append(f"| {col} | {d.get('n')} | {fmt(d.get('pearson_price'))} | "
                 f"{fmt(d.get('pearson_logprice'))} | {fmt(d.get('spearman_price'))} | "
                 f"{fmt(d.get('spearman_logprice'))} | {fmt(d.get('mi_binned20_logprice_nats'),4)} |")
    L.append("")
    L.append("### 分組統計（train，特徵中位數）\n")
    for group_col, groups in r["group_medians_train"].items():
        L.append(f"#### 依 {group_col}\n")
        L.append("| 組別 | n | price 中位數 | " +
                 " | ".join(MAIN_COLS) + " |")
        L.append("|---|---|---|" + "---|" * len(MAIN_COLS))
        for name, g in groups.items():
            cells = " | ".join(fmt(g["feature_medians"][c], 2) for c in MAIN_COLS)
            L.append(f"| {name} | {g['n']} | {fmt(g['price_median'],1)} | {cells} |")
        L.append("")
    L.append("### 與原始特徵關係（Spearman，取絕對值前 4）\n")
    L.append("| 新欄 | 最相關原始欄（r） |")
    L.append("|---|---|")
    for col in MAIN_COLS:
        rel = r["corr_with_original_train"][col]
        txt = "；".join(f"{k} ({fmt(v)})" for k, v in rel.items())
        L.append(f"| {col} | {txt} |")
    L.append("")
    L.append("### 新欄彼此高相關對（|Pearson r| > 0.7）\n")
    if r["high_corr_pairs_main"]:
        L.append("| 欄 A | 欄 B | r |")
        L.append("|---|---|---|")
        for p in r["high_corr_pairs_main"]:
            L.append(f"| {p['a']} | {p['b']} | {fmt(p['pearson_r'])} |")
    else:
        L.append("無。")
    L.append("")
    L.append("### 延伸欄位覆蓋（不入主要分析）\n")
    L.append("| 欄位 | 階段 | 缺值率 | median |")
    L.append("|---|---|---|---|")
    for col in EXT_NONPRICE + EXT_PRICE + DOF_COLS:
        stage = ("延伸-非價格歷史" if col in EXT_NONPRICE else
                 "延伸-歷史價格" if col in EXT_PRICE else "DOF 佔位（缺 PLUTO）")
        d = r["extension_coverage_train"][col]
        L.append(f"| {col} | {stage} | {fmt(d.get('missing_rate'))} | {fmt(d.get('median'),3)} |")
    L.append("")
    L.append("## 家族層級小結與 OOF 優先序建議（只建議，未啟動）\n")
    fam_rank = []
    for fam, cols in FAMILIES.items():
        best = max(cols, key=lambda c: abs(
            r["target_relation_train"][c].get("spearman_logprice") or 0))
        fam_rank.append((fam, best,
                         r["target_relation_train"][best].get("spearman_logprice")))
    for fam, best, rho in sorted(fam_rank, key=lambda t: -abs(t[2] or 0)):
        L.append(f"- **{fam}**：最強欄 {best}，Spearman(log price)={fmt(rho)}。"
                 f"{FAMILY_NOTES[fam]}")
    L.append("")
    L.append("建議步 3 單族 OOF 順序依上表由強到弱，但 A/B/C 資格與 "
             "vintage 風險優先於 EDA 強度：ferry 只作敏感度、DOF 待 PLUTO、"
             "歷史價格與非價格歷史不進主要階段。EDA 強度不等於增量效益，"
             "與 base 特徵共線者增量可能小，須以 OOF 配對差值判定。")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())

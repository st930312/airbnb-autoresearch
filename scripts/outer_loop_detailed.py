"""Outer Loop on detailed retained combo. Train grouped 5-fold OOF only.
Benchmark: retained_combo OOF predictions reused (65.4422/172.1321).
Each candidate batch = retained 5-family cols + candidate interaction cols,
frozen base G20-06+H1 t22 params, fold manifest identical to external_oof.
Missing: fold-train median imputation (+ detailed_matched), except
conditional_impute batch which imputes by (room_type, borough) fold-train median.
No price feature, no validation/test. Resumable per fit;
OUTER_LOOP_CHUNK_SECS limits wall time between fits.
"""
import csv, hashlib, json, os, sys, time
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor, __version__ as cbver

ROOT = Path.home()/"workspace/airbnb-autoresearch-prepared"
COPY = Path.home()/"workspace/airbnb-autoresearch-copy"
sys.path.insert(0, str(COPY))
from core.benchmark import read_csv
from core.exploration_worker import matrices, partition
sys.path.insert(0, str(ROOT/"external_features"/"scripts"))
from detailed_eda import FAMILIES

OUT = ROOT/"external_features"/"outer_loop"; OUT.mkdir(parents=True, exist_ok=True)
DET_OUT = ROOT/"external_features"/"detailed_oof"
OPS = ["numeric_bedrooms","rating_confidence","agent_borough_stay_share_residual_v1",
"agent_density_20_v1","agent_extra_beds_v1","agent_property_from_title_v1",
"agent_review_age_cap_v1","agent_stay_tier_v1","agent_recent_established_v1",
"agent_reviews_capacity_v1","agent_cell_license_mix_v1","drop_raw_minimum_nights",
"agent_bath_privacy_v1"]
PARAMS = dict(iterations=1600, depth=8, learning_rate=0.025595482283338317,
 l2_leaf_reg=5.238904685362265, random_strength=0.25529189149723,
 subsample=0.9083945832507992, bootstrap_type="Bernoulli", grow_policy="Depthwise",
 boosting_type="Plain", loss_function="RMSE", random_seed=42, thread_count=2,
 verbose=False, allow_writing_files=False)
RETAINED = ["physical","amenities","host","booking","text"]
BASE_COLS = [c for n in RETAINED for c in FAMILIES[n]]

def load_all(ids):
    with open(ROOT/"external_features"/"detailed_features_train.csv") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(ids) == set(rows)
    return rows

def num(rows_d, ids, c):
    return np.array([float(rows_d[i][c]) if rows_d[i].get(c) not in ("", None)
                     else np.nan for i in ids], dtype=float)

def build_candidates(rows, ids, det_d):
    """Row-wise interaction features; no fitting, fold-safe by construction."""
    room = np.array([r["room_type"] for r in rows])
    boro = np.array([r["neighbourhood_group"] for r in rows])
    entire = (room == "Entire home/apt").astype(float)
    private = (room == "Private room").astype(float)
    manh = (boro == "Manhattan").astype(float)
    minn = np.array([float(r["minimum_nights"]) for r in rows])
    long30 = (minn >= 30).astype(float)
    def g(c): return num(det_d, ids, c)
    acc, bath_n, bath_sh = g("accommodates"), g("bathrooms_num"), g("bath_shared")
    amen_c, lux_c = g("amenities_count"), g("amenities_luxury_count")
    cand = {}
    cand["physical_interactions"] = {
        "acc_x_entire": acc*entire, "acc_x_private": acc*private,
        "bath_shared_x_private": bath_sh*private,
        "bathrooms_per_acc": bath_n/np.maximum(acc, 1),
        "acc_log": np.log1p(acc),
        "guests_included_ratio": g("guests_included")/np.maximum(acc, 1),
        "beds_minus_bedrooms": g("detailed_beds")-g("detailed_bedrooms"),
        "acc_minus_beds": acc-g("detailed_beds")}
    building = np.nansum(np.vstack([g("amen_doorman"), g("amen_elevator"),
                                     g("amen_gym"), g("amen_building_staff")]), axis=0)
    cand["amenities_interactions"] = {
        "amen_count_x_entire": amen_c*entire, "luxury_x_manh": lux_c*manh,
        "building_score": building, "building_x_entire": building*entire,
        "amen_per_acc": amen_c/np.maximum(acc, 1),
        "washer_dryer_both": g("amen_washer")*g("amen_dryer"),
        "amen_count_log": np.log1p(amen_c)}
    tot = g("calculated_host_listings_count_entire_homes") + \
          g("calculated_host_listings_count_private_rooms") + \
          g("calculated_host_listings_count_shared_rooms")
    cand["host_structure"] = {
        "calc_entire_count": g("calculated_host_listings_count_entire_homes"),
        "calc_private_count": g("calculated_host_listings_count_private_rooms"),
        "calc_shared_count": g("calculated_host_listings_count_shared_rooms"),
        "calc_private_share": g("calculated_host_listings_count_private_rooms")/np.maximum(tot, 1),
        "calc_entire_share": g("calculated_host_listings_count_entire_homes")/np.maximum(tot, 1),
        "host_response_rate": g("host_response_rate"),
        "host_acceptance_rate": g("host_acceptance_rate"),
        "superhost_x_entire": g("host_is_superhost")*entire,
        "host_listings_log": np.log1p(g("host_listings_count"))}
    cand["booking_interactions"] = {
        "instant_x_short": g("instant_bookable")*(1-long30),
        "instant_x_long": g("instant_bookable")*long30,
        "avail30_ratio": g("availability_30")/30.0,
        "avail90_ratio": g("availability_90")/90.0,
        "occupancy_x_avail90": g("estimated_occupancy_l365d")*g("availability_90")/90.0,
        "min_nights_avg_diff": g("minimum_nights_avg_ntm")-minn,
        "reviews_l30d_x_instant": g("number_of_reviews_l30d")*g("instant_bookable")}
    kw_cols = [c for c in FAMILIES["text"] if c.startswith("desc_kw_")]
    kw_sum = np.nansum(np.vstack([g(c) for c in kw_cols]), axis=0)
    cand["text_physical"] = {
        "kw_sum": kw_sum, "kw_luxury_x_entire": g("desc_kw_luxury")*entire,
        "desc_len_log": np.log1p(g("description_len")),
        "kw_furnished_x_long": g("desc_kw_furnished")*long30,
        "kw_view_x_manh": g("desc_kw_view")*manh,
        "kw_sum_x_entire": kw_sum*entire}
    miss = {}
    for fam in RETAINED:
        miss[f"miss_{fam}"] = np.mean(
            np.vstack([np.isnan(g(c)).astype(float) for c in FAMILIES[fam]]), axis=0)
    cand["matched_source_missing"] = {
        "in_2026": g("detailed_in_2026"), "in_2019": g("detailed_in_2019"),
        "both_years": g("detailed_in_2026")*g("detailed_in_2019"), **miss}
    ptype = np.array([det_d[i].get("property_type", "") for i in ids])
    top = ["Entire rental unit", "Private room in rental unit", "Entire condo",
           "Private room in home", "Entire home", "Entire loft",
           "Private room in condo", "Entire townhouse", "Entire serviced apartment",
           "Private room in townhouse", "Entire apartment", "Entire guest suite"]
    cand["property_type"] = {
        f"ptype_{j}": (ptype == t).astype(float) for j, t in enumerate(top)}
    cand["property_type"]["ptype_other"] = (
        ~np.isin(ptype, top) & (ptype != "")).astype(float)
    cand["conditional_impute"] = {}  # preprocessing variant, no new cols
    return cand

def residual_analysis(rows, y, det_d, ids):
    p = load_pred("retained_combo", len(y), DET_OUT)
    room = np.array([r["room_type"] for r in rows])
    boro = np.array([r["neighbourhood_group"] for r in rows])
    matched = num(det_d, ids, "detailed_matched") > 0.5
    in26, in19 = num(det_d, ids, "detailed_in_2026") > 0.5, num(det_d, ids, "detailed_in_2019") > 0.5
    bands = {"le125": y <= 125, "126_306": (y > 125) & (y <= 306),
             "307_999": (y > 306) & (y <= 999), "gt999": y > 999}
    groups = {**{f"room:{r}": room == r for r in sorted(set(room))},
              **{f"borough:{b}": boro == b for b in sorted(set(boro))},
              **{f"price:{k}": v for k, v in bands.items()},
              "matched": matched, "unmatched": ~matched,
              "only2026": in26 & ~in19, "only2019": in19 & ~in26,
              "both_years": in26 & in19, "neither": ~in26 & ~in19}
    out = {}
    for name, mk in groups.items():
        if mk.sum() == 0: continue
        e = p[mk] - y[mk]
        out[name] = {"n": int(mk.sum()), "mae": float(np.mean(np.abs(e))),
                     "bias": float(np.mean(e)),
                     "median_abs_err": float(np.median(np.abs(e)))}
    (OUT/"residual_analysis.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print("RESID", k, v["n"], round(v["mae"], 2), round(v["bias"], 2), flush=True)
    return out

def load_pred(name, n, base_dir=None):
    p = np.full(n, np.nan); d0 = base_dir or OUT
    for k in range(5):
        d = np.load(d0/f"{name}_fold{k}.npz"); p[d["idx"]] = d["pred"]
    assert not np.isnan(p).any(), name
    return p

def fit_config(name, extra, rows, y, fold, det, deadline, cond_impute=False):
    room = np.array([r["room_type"] for r in rows])
    boro = np.array([r["neighbourhood_group"] for r in rows])
    for k in range(5):
        fp = OUT/f"{name}_fold{k}.json"
        if fp.exists(): continue
        if time.time() > deadline:
            print("CHUNK EXIT", name, k, flush=True); return False
        t0 = time.time()
        tri = np.where(fold != k)[0]; vai = np.where(fold == k)[0]
        tr = [rows[i] for i in tri]; va = [rows[i] for i in vai]
        x, vx, cat = matrices(tr, va, OPS)
        use = BASE_COLS + ["detailed_matched"]
        arrays = {c: det[c] for c in use}; arrays.update(extra)
        cols = use + list(extra)
        med = {c: (float(np.nanmedian(arrays[c][tri]))
                   if np.isfinite(arrays[c][tri]).any() else 0.0) for c in cols}
        gmed = {}
        if cond_impute:
            for c in cols:
                for key in set(zip(room[tri], boro[tri])):
                    m = (room[tri] == key[0]) & (boro[tri] == key[1])
                    v = arrays[c][tri][m]
                    gmed[(c, key)] = float(np.nanmedian(v)) if np.isfinite(v).any() else med[c]
        for dst, idx in ((x, tri), (vx, vai)):
            for j, row in enumerate(dst):
                vals = []
                for c in cols:
                    v = arrays[c][idx[j]]
                    if not np.isfinite(v):
                        v = gmed.get((c, (room[idx[j]], boro[idx[j]])), med[c]) \
                            if cond_impute else med[c]
                    vals.append(float(v))
                row.extend(vals)
        m = CatBoostRegressor(**PARAMS); m.fit(x, np.log1p(y[tri]), cat_features=cat)
        pred = np.expm1(m.predict(vx, thread_count=2))
        np.savez(OUT/f"{name}_fold{k}.npz", idx=vai, pred=pred)
        fp.write_text(json.dumps({"config": name, "fold": k, "n": len(vai),
            "seconds": round(time.time()-t0, 1),
            "mae": float(np.mean(np.abs(y[vai]-pred)))}))
        print(name, k, "mae", round(float(np.mean(np.abs(y[vai]-pred))), 3),
              round(time.time()-t0), "s", flush=True)
    return True

def metrics(y, p):
    e = p - y
    return {"n": int(len(y)), "mae": float(np.mean(np.abs(e))),
            "rmse": float(np.sqrt(np.mean(e**2))),
            "r2": float(1-np.sum(e**2)/np.sum((y-y.mean())**2)),
            "bias": float(np.mean(e))}

def paired(d, mask, rng, boots=2000):
    dm = d[mask]; idx = rng.integers(0, len(dm), (boots, len(dm)))
    b = dm[idx].mean(axis=1)
    return float(dm.mean()), [float(np.quantile(b, .025)), float(np.quantile(b, .975))]

def summarize(rows, y, fold, det_d, ids, configs):
    room = np.array([r["room_type"] for r in rows])
    matched = num(det_d, ids, "detailed_matched") > 0.5
    bench_p = load_pred("retained_combo", len(y), DET_OUT)
    bench = np.abs(y - bench_p)
    masks = {"all": np.ones(len(y), bool), "p90_p99": (y > 306) & (y <= 999),
             "matched": matched, "unmatched": ~matched,
             "entire": room == "Entire home/apt", "private": room == "Private room"}
    out = {"retained_combo_benchmark":
           {"metrics": {m: metrics(y[mk], bench_p[mk]) for m, mk in masks.items()}}}
    rng = np.random.default_rng(201)
    for name in configs:
        p = load_pred(name, len(y)); d = np.abs(y - p) - bench
        ent = {"metrics": {m: metrics(y[mk], p[mk]) for m, mk in masks.items()},
               "fold_mae": [metrics(y[fold == k], p[fold == k])["mae"] for k in range(5)]}
        for m in ["all", "p90_p99", "matched", "unmatched"]:
            delta, ci = paired(d, masks[m], rng)
            ent[f"paired_{m}"] = {"delta_mae": delta, "ci95": ci}
        ent["retain"] = bool(ent["paired_all"]["delta_mae"] < 0
                             and ent["paired_all"]["ci95"][1] < 0)
        out[name] = ent
    (OUT/"outer_loop_results.json").write_text(json.dumps(out, indent=1))
    for n, v in out.items():
        if "paired_all" in v:
            print(n, round(v["metrics"]["all"]["mae"], 4),
                  round(v["metrics"]["p90_p99"]["mae"], 4),
                  "delta", round(v["paired_all"]["delta_mae"], 4),
                  [round(x, 3) for x in v["paired_all"]["ci95"]],
                  "retain", v["retain"], flush=True)
        else:
            print(n, round(v["metrics"]["all"]["mae"], 4),
                  round(v["metrics"]["p90_p99"]["mae"], 4), flush=True)
    return out

def main():
    deadline = time.time() + float(os.environ.get("OUTER_LOOP_CHUNK_SECS", "0") or 1e9)
    rows = read_csv(ROOT/"prepared"/"train.csv"); ids = [r["id"] for r in rows]
    y = np.array([float(r["price"]) for r in rows]); fold = partition(rows)
    man = json.loads((ROOT/"external_features"/"oof"/"fold_manifest.json").read_text())
    assert hashlib.sha256(fold.tobytes()).hexdigest() == man["fold_hash"]
    assert hashlib.sha256("\n".join(ids).encode()).hexdigest() == man["ids_hash"]
    det_d = load_all(ids)
    det = {c: num(det_d, ids, c) for c in BASE_COLS + ["detailed_matched"]}
    cand = build_candidates(rows, ids, det_d)
    residual_analysis(rows, y, det_d, ids)
    (OUT/"manifest.json").write_text(json.dumps(
        {"fold_hash": man["fold_hash"], "params": PARAMS, "ops": OPS,
         "catboost": cbver, "base_cols": BASE_COLS,
         "candidates": {k: list(v) for k, v in cand.items()},
         "benchmark": "detailed_oof/retained_combo_fold*.npz"}, indent=1))
    for name, extra in cand.items():
        if not fit_config(name, extra, rows, y, fold, det, deadline,
                          cond_impute=(name == "conditional_impute")):
            return
    res = summarize(rows, y, fold, det_d, ids, list(cand))
    retained = [n for n in cand if res[n]["retain"] and n != "conditional_impute"]
    print("RETAINED", retained, flush=True)
    if retained:
        extra = {}
        for n in retained: extra.update(cand[n])
        if not fit_config("outer_retained_combo", extra, rows, y, fold, det,
                          deadline,
                          cond_impute=res["conditional_impute"]["retain"]):
            return
        res = summarize(rows, y, fold, det_d, ids,
                        list(cand) + ["outer_retained_combo"])
    # Supplementary check (user-approved 2026-12-14): all eight candidate
    # batches together, incl. conditional imputation preprocessing.
    extra_all = {}
    for n in cand: extra_all.update(cand[n])
    if not fit_config("outer_all_eight", extra_all, rows, y, fold, det,
                      deadline, cond_impute=True):
        return
    cfgs = list(cand) + (["outer_retained_combo"] if retained else []) \
        + ["outer_all_eight"]
    res = summarize(rows, y, fold, det_d, ids, cfgs)
    res["_retained"] = retained
    (OUT/"outer_loop_results.json").write_text(json.dumps(res, indent=1))
    print("ALL DONE", flush=True)

if __name__ == "__main__":
    main()

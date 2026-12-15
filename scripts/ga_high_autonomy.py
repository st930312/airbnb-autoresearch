"""High-autonomy GA outer loop + inner TPE + OOF verification.
User-approved 2026-12-14. Hard lines: no price/historical-price feature,
no test access, CatBoost only. Everything else agent-designed.
Budgets (revised 2026-12-14, total 30h): outer GA <=12h, <=12 gens,
<=192 individuals, stop after 3 stagnant generations (best overall
improvement <0.05 AND high-price improvement <0.3 each gen);
inner TPE <=12h, target 150 valid trials, validation objective,
seeds = t22 params + pooled median, loss fixed RMSE, conditional space,
invalid combos not counted, interrupted trial rerun with exact params;
top-5 OOF verification <=3h; report reserve 3h (outside script).
Resumable: every fit lands on disk; GA_CHUNK_SECS bounds a foreground
chunk (deadline checked between fits). State in ga/state.json.
"""
import csv, hashlib, json, os, pickle, re, sys, time
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor, __version__ as cbver

# Portable roots (no original-VM paths): data root via AIRBNB_DATA_ROOT
# (layout: prepared/, external_features/ as in Drive backup), repo root
# (contains core/) via AIRBNB_REPO_ROOT; defaults are relative to this file
# (scripts/ in the repo -> repo root is parent, data in ../airbnb-data).
_HERE = Path(__file__).resolve().parent


def _flag_value(name):
    """--name VALUE / --name=VALUE from argv (shared with train_final_model)."""
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == name and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


# Priority: --prepared-root/--copy-root flag > env var > relative default.
# train_final_model.py also exports the env vars before importing this
# module, so both entry points resolve identical roots.
ROOT = Path(_flag_value("--prepared-root")
            or os.environ.get("AIRBNB_DATA_ROOT")
            or _HERE.parent / "airbnb-data")
COPY = Path(_flag_value("--copy-root")
            or os.environ.get("AIRBNB_REPO_ROOT")
            or _HERE.parent)
sys.path.insert(0, str(COPY))
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(ROOT / "external_features" / "scripts"))
from core.benchmark import read_csv
from core.exploration_worker import matrices, partition
from detailed_eda import FAMILIES

OUT = ROOT / "external_features" / "ga"
(OUT / "indiv").mkdir(parents=True, exist_ok=True)
(OUT / "inner").mkdir(parents=True, exist_ok=True)
(OUT / "oof").mkdir(parents=True, exist_ok=True)
OPS = ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1",
       "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1",
       "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1",
       "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "drop_raw_minimum_nights",
       "agent_bath_privacy_v1"]
T22 = dict(iterations=1600, depth=8, learning_rate=0.025595482283338317,
           l2_leaf_reg=5.238904685362265, random_strength=0.25529189149723,
           subsample=0.9083945832507992, bootstrap_type="Bernoulli",
           grow_policy="Depthwise", boosting_type="Plain")
POOLED = dict(iterations=2400, depth=9, learning_rate=0.0293, l2_leaf_reg=7.1371,
              random_strength=1.7053, subsample=0.8498, bootstrap_type="Bernoulli",
              grow_policy="Depthwise", boosting_type="Plain")
RETAINED = ["physical", "amenities", "host", "booking", "text"]
AREA_COLS = ["acs_median_rent", "acs_median_income", "acs_median_home_value",
             "acs_renter_share", "acs_rent_dw500", "subway_nearest_entrance_log_m",
             "subway_complex_500m", "subway_routes_500m", "subway_complex_1000m",
             "cbd_distance_m", "park_nearest_ge1acre_m", "park_nearest_ge10acre_m",
             "park_area_500m_log_acres", "shoreline_nearest_m",
             "nypd_felony_500m_log1p", "nypd_misdemeanor_500m_log1p",
             "restaurants_500m_log1p", "employment_500m_log1p", "zori_2023_12",
             "zori_yoy", "bus_nearest_stop_m", "bus_stops_500m",
             "landmark_nearest_m", "landmarks_500m_log1p"]
# NOTE: alt2023/alt2019 historical columns and ferry2026 excluded by design.
BUDGET = dict(outer_hours=12, max_gens=12, max_indiv=192, pop=16,
              inner_hours=12, inner_trials=150, oof_hours=3, total_hours=30)


def metrics(y, p):
    e = p - y
    return {"n": int(len(y)), "mae": float(np.mean(np.abs(e))),
            "rmse": float(np.sqrt(np.mean(e ** 2))),
            "r2": float(1 - np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)),
            "bias": float(np.mean(e))}


def eval_all(y, p, matched):
    masks = {"all": np.ones(len(y), bool), "p90_p99": (y > 306) & (y < 999),
             "matched": matched, "unmatched": ~matched}
    return {m: metrics(y[mk], p[mk]) for m, mk in masks.items()}


# ---------- data ----------
def load_table(path, ids):
    with open(path) as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(ids) == set(rows), path
    return [rows[i] for i in ids]


def num_col(rows, c):
    out = []
    for r in rows:
        v = r.get(c, "")
        try:
            out.append(float(v)) if v not in ("", None) else out.append(np.nan)
        except ValueError:
            out.append(np.nan)
    return np.array(out, dtype=float)


class Data:
    def __init__(self):
        cache = OUT / "cache.pkl"
        if cache.exists():
            self.__dict__.update(pickle.loads(cache.read_bytes()))
            return
        tr = read_csv(ROOT / "prepared" / "train.csv")
        va = read_csv(ROOT / "prepared" / "valid_X.csv")
        self.tr, self.va = tr, va
        self.y = np.array([float(r["price"]) for r in tr])
        with open(ROOT / "prepared" / "valid_y.csv") as f:
            vm = {r["id"]: float(r["price"]) for r in csv.DictReader(f)}
        self.vy = np.array([vm[r["id"]] for r in va])
        self.fold = partition(tr)
        x, vx, cat = matrices(tr, va, OPS)
        self.base_x = np.array(x, dtype=object)
        self.base_vx = np.array(vx, dtype=object)
        self.cat = list(cat)
        dtr = load_table(ROOT / "external_features" / "detailed_features_train.csv",
                         [r["id"] for r in tr])
        dva = load_table(ROOT / "external_features" / "detailed_features_valid.csv",
                         [r["id"] for r in va])
        atr = load_table(ROOT / "external_features" / "external_features_train.csv",
                         [r["id"] for r in tr])
        ava = load_table(ROOT / "external_features" / "external_features_valid.csv",
                         [r["id"] for r in va])
        self.det_tr, self.det_va = dtr, dva
        det_cols = [c for c in dtr[0] if c != "id"]
        self.det_num_tr = {c: num_col(dtr, c) for c in det_cols}
        self.det_num_va = {c: num_col(dva, c) for c in det_cols}
        self.area_tr = {c: num_col(atr, c) for c in AREA_COLS}
        self.area_va = {c: num_col(ava, c) for c in AREA_COLS}
        self.matched_tr = self.det_num_tr["detailed_matched"] > 0.5
        self.matched_va = self.det_num_va["detailed_matched"] > 0.5
        routing = (ROOT / "external_features" / "detailed_oof" /
                   "validation_routing_preds.npz")
        if not routing.exists():
            raise FileNotFoundError(
                f"{routing} missing. Download validation_routing_preds.npz "
                "from the Drive 'Airbnb AutoResearch' backup and run "
                "inference/restore_backup_artifacts.py --backup-dir <dir> "
                "--prepared-root <data root> to place it (see MODEL_CARD).")
        self.base_pred_va = np.load(routing)["base"]
        bp = np.full(len(self.y), np.nan)
        fold_files = [ROOT / "external_features" / "oof" / f"base_fold{k}.npz"
                      for k in range(5)]
        if all(p.exists() for p in fold_files):
            for p in fold_files:
                dd = np.load(p)
                bp[dd["idx"]] = dd["pred"]
        else:
            # Drive backup stores the merged format (idx/pred/fold); accept
            # it directly, or restore per-fold files with
            # inference/restore_backup_artifacts.py.
            merged = ROOT / "external_features" / "oof" / "base_oof_pred.npz"
            if not merged.exists():
                merged = ROOT / "base_oof_pred.npz"
            if not merged.exists():
                raise FileNotFoundError(
                    "base OOF predictions missing: neither "
                    "external_features/oof/base_fold{0..4}.npz nor merged "
                    "base_oof_pred.npz found under the data root. Download "
                    "base_oof_pred.npz from Drive and run "
                    "inference/restore_backup_artifacts.py (see MODEL_CARD).")
            dd = np.load(merged)
            bp[dd["idx"]] = dd["pred"]
        assert np.isfinite(bp).all(), "base OOF predictions incomplete"
        self.base_pred_oof = bp
        cache.write_bytes(pickle.dumps(self.__dict__))


# ---------- extra feature tags (agent-designed) ----------
CENTERS = {"times_sq": (40.7580, -73.9855), "central_park": (40.7829, -73.9654),
           "williamsburg": (40.7081, -73.9571), "astoria": (40.7720, -73.9301),
           "harlem": (40.8116, -73.9465), "prospect": (40.6602, -73.9690),
           "fidi": (40.7075, -74.0113), "ues": (40.7736, -73.9566)}
NAME_KW = ["penthouse", "luxury", "view", "skyline", "doorman", "elevator",
           "rooftop", "terrace", "brownstone", "loft", "studio", "private",
           "shared", "sunny", "spacious", "renovated", "modern", "cozy",
           "quiet", "garden", "balcony", "fireplace", "gym", "pool",
           "townhouse", "duplex", "basement", "attic", "furnished",
           "utilities", "washer", "laundry", "workspace", "charming",
           "bright", "historic", "elegant", "stunning", "designer", "floor"]


def hav_km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = (np.sin((lat2 - lat1) * p / 2) ** 2 +
         np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * np.arcsin(np.sqrt(a))


def kmeans(lat, lon, k=32, seed=7, iters=30):
    X = np.vstack([lat * 111.0, lon * 85.0]).T
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].copy()
    for _ in range(iters):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            if (lab == j).any():
                C[j] = X[lab == j].mean(0)
    return C


def loo_encode(keys_fit, ylog_fit, keys_self=None):
    """Leave-one-out mean for fit rows; full mean for other rows."""
    from collections import defaultdict
    s, n = defaultdict(float), defaultdict(int)
    for k, v in zip(keys_fit, ylog_fit):
        s[k] += v; n[k] += 1
    glob = float(np.mean(ylog_fit))
    if keys_self is None:
        return np.array([(s[k] - v) / (n[k] - 1) if n[k] > 1 else glob
                         for k, v in zip(keys_fit, ylog_fit)]), \
               np.array([n[k] for k in keys_fit], dtype=float)
    return np.array([s[k] / n[k] if k in s else glob for k in keys_self]), \
           np.array([n.get(k, 0) for k in keys_self], dtype=float)


def extra_features(D, tag, fit_idx, eval_idx, scope):
    """Return (fit_matrix, eval_matrix, names). scope: 'valid' or fold id.
    fit rows are train subset; eval rows are valid rows or held-out fold."""
    if scope == "valid":
        rows_fit = [D.tr[i] for i in fit_idx]; rows_ev = D.va
        det_fit = {c: v[fit_idx] for c, v in D.det_num_tr.items()}
        det_ev = D.det_num_va
        raw_fit, raw_ev = rows_fit, rows_ev
    else:
        rows_fit = [D.tr[i] for i in fit_idx]
        rows_ev = [D.tr[i] for i in eval_idx]
        det_fit = {c: v[fit_idx] for c, v in D.det_num_tr.items()}
        det_ev = {c: v[eval_idx] for c, v in D.det_num_tr.items()}
        raw_fit, raw_ev = rows_fit, rows_ev
    ylog = np.log1p(D.y[fit_idx])

    def both(fn):
        a, names = fn(raw_fit, det_fit, True)
        b, _ = fn(raw_ev, det_ev, False)
        return a, b, names

    if tag == "name_mine":
        def fn(rows, det, is_fit):
            names = [str(r.get("name", "")).lower() for r in rows]
            cols = [np.array([len(s) for s in names], float),
                    np.array([len(s.split()) for s in names], float),
                    np.array([sum(ch.isdigit() for ch in s) for s in names], float),
                    np.array([s.count("!") + s.count("★") for s in names], float)]
            nm = ["name_len2", "name_words", "name_digits", "name_excl"]
            for kw in NAME_KW:
                cols.append(np.array([kw in s for s in names], float))
                nm.append(f"name_kw_{kw}")
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "name_hash":
        def fn(rows, det, is_fit):
            M = np.zeros((len(rows), 64))
            for i, r in enumerate(rows):
                for tok in re.findall(r"[a-z]{3,}", str(r.get("name", "")).lower()):
                    M[i, int(hashlib.md5(tok.encode()).hexdigest(), 16) % 64] += 1
            return np.log1p(M), [f"name_hash{j}" for j in range(64)]
        return both(fn)
    if tag == "coord":
        lat_f = np.array([float(r["latitude"]) for r in raw_fit])
        lon_f = np.array([float(r["longitude"]) for r in raw_fit])
        C = kmeans(lat_f, lon_f)
        def fn(rows, det, is_fit):
            lat = np.array([float(r["latitude"]) for r in rows])
            lon = np.array([float(r["longitude"]) for r in rows])
            cols = [lat, lon, lat * lon, lat ** 2, lon ** 2]
            nm = ["lat", "lon", "latlon", "lat2", "lon2"]
            for cn, (cla, clo) in CENTERS.items():
                cols.append(np.log1p(hav_km(lat, lon, cla, clo)))
                nm.append(f"dist_{cn}")
            X = np.vstack([lat * 111.0, lon * 85.0]).T
            d = np.sqrt(((X[:, None, :] - C[None]) ** 2).sum(-1))
            cols += [d.argmin(1).astype(float), d.min(1),
                     np.sort(d, 1)[:, 1] - d.min(1)]
            nm += ["kmeans32", "kmeans_dist", "kmeans_margin"]
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "micro_price":
        def keys(rows, kind):
            if kind == "neigh":
                return [r["neighbourhood"] for r in rows]
            if kind == "boro_room":
                return [r["neighbourhood_group"] + "|" + r["room_type"] for r in rows]
            if kind == "neigh_room":
                return [r["neighbourhood"] + "|" + r["room_type"] for r in rows]
            step = 0.005 if kind == "grid005" else 0.01
            return [f"{round(float(r['latitude'])/step)}:{round(float(r['longitude'])/step)}"
                    for r in rows]
        cols_f, cols_e, nm = [], [], []
        for kind in ["neigh", "boro_room", "neigh_room", "grid005", "grid01"]:
            kf, ke = keys(raw_fit, kind), keys(raw_ev, kind)
            enc_f, cnt_f = loo_encode(kf, ylog)
            enc_e, cnt_e = loo_encode(kf, ylog, ke)
            cols_f += [enc_f, np.log1p(cnt_f)]; cols_e += [enc_e, np.log1p(cnt_e)]
            nm += [f"micro_{kind}", f"micro_{kind}_n"]
        return np.vstack(cols_f).T, np.vstack(cols_e).T, nm
    if tag == "review_mine":
        def fn(rows, det, is_fit):
            def g(c):
                out = []
                for r in rows:
                    try:
                        out.append(float(r[c]))
                    except (ValueError, TypeError, KeyError):
                        out.append(np.nan)
                return np.array(out)
            nrev, rpm, ltm = g("number_of_reviews"), g("reviews_per_month"), \
                g("number_of_reviews_ltm")
            avail, rating = g("availability_365"), g("rating")
            cols = [np.log1p(nrev), rpm, ltm / np.maximum(nrev, 1),
                    nrev / np.maximum(avail, 1), np.isnan(rating).astype(float),
                    (nrev == 0).astype(float)]
            nm = ["rev_log", "rev_pm", "rev_ltm_share", "rev_per_avail",
                  "rating_missing", "rev_zero"]
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "stay_mine":
        def fn(rows, det, is_fit):
            def g(c):
                out = []
                for r in rows:
                    try:
                        out.append(float(r[c]))
                    except (ValueError, TypeError, KeyError):
                        out.append(np.nan)
                return np.array(out)
            mn, avail = g("minimum_nights"), g("availability_365")
            beds, baths = g("beds"), g("baths")
            cols = [np.log1p(mn), (mn == 30).astype(float), (mn >= 90).astype(float),
                    avail / 365.0, mn * avail / 365.0, beds, baths,
                    beds / np.maximum(baths, 0.5)]
            nm = ["minn_log", "minn30", "minn90", "avail_ratio", "minn_avail",
                  "raw_beds", "raw_baths", "beds_per_bath"]
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "host_mine":
        def fn(rows, det, is_fit):
            def g(c):
                out = []
                for r in rows:
                    try:
                        out.append(float(r[c]))
                    except (ValueError, TypeError, KeyError):
                        out.append(np.nan)
                return np.array(out)
            hc = g("calculated_host_listings_count")
            cols = [np.log1p(hc), (hc >= 10).astype(float), (hc >= 100).astype(float),
                    det["calculated_host_listings_count_private_rooms"] /
                    np.maximum(det["detailed_calculated_host_listings_count"], 1),
                    det["host_response_rate"], det["host_acceptance_rate"],
                    det["hosts_time_as_host_years"]]
            nm = ["host_count_log", "host_big10", "host_mega100",
                  "host_private_share", "host_resp", "host_accept", "host_tenure"]
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "detailed_extra":
        skip = set(sum(FAMILIES.values(), [])) | {"id"}
        cols = [c for c in det_fit if c not in skip and
                not c.startswith("desc_kw_")]
        # numeric only: drop all-nan (categorical strings became nan)
        cols = [c for c in cols if np.isfinite(det_fit[c]).sum() > 100]
        return (np.vstack([det_fit[c] for c in cols]).T,
                np.vstack([det_ev[c] for c in cols]).T,
                [f"dx_{c}" for c in cols])
    if tag == "property_type":
        top = ["Entire rental unit", "Private room in rental unit", "Entire condo",
               "Private room in home", "Entire home", "Entire loft",
               "Private room in condo", "Entire townhouse",
               "Entire serviced apartment", "Private room in townhouse",
               "Entire apartment", "Entire guest suite", "Private room in loft",
               "Entire serviced apartment"]
        src_f = D.det_tr if scope == "valid" else [D.det_tr[i] for i in fit_idx]
        src_e = D.det_va if scope == "valid" else [D.det_tr[i] for i in eval_idx]
        if scope == "valid":
            src_f = [D.det_tr[i] for i in fit_idx]
        def fn(src):
            pt = np.array([r.get("property_type", "") for r in src])
            return np.vstack([(pt == t).astype(float) for t in top] +
                             [(~np.isin(pt, top) & (pt != "")).astype(float)]).T
        return fn(src_f), fn(src_e), [f"ptype{j}" for j in range(len(top) + 1)]
    if tag == "amenity_scores":
        groups = {"building": ["amen_doorman", "amen_elevator", "amen_gym",
                               "amen_building_staff", "amen_pool"],
                  "luxury2": ["amen_hot_tub", "amen_rooftop", "amen_fireplace",
                              "amen_piano", "amen_sauna", "amen_sound_system"],
                  "family": ["amen_crib", "amen_high_chair", "amen_bathtub",
                             "amen_backyard", "amen_garden"],
                  "work": ["amen_dedicated_workspace", "amen_wifi", "amen_desk",
                           "amen_pocket_wifi"],
                  "outdoor": ["amen_patio_balcony", "amen_backyard", "amen_bbq",
                              "amen_garden", "amen_rooftop"],
                  "access": ["amen_self_checkin", "amen_smart_lock",
                             "amen_private_entrance", "amen_lockbox"]}
        def fn(rows, det, is_fit):
            cols, nm = [], []
            for gn, cs in groups.items():
                cols.append(np.nansum(np.vstack([det[c] for c in cs]), axis=0))
                nm.append(f"amen_score_{gn}")
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "physical_ratios":
        def fn(rows, det, is_fit):
            acc = np.maximum(det["accommodates"], 1)
            cols = [det["bathrooms_num"] / acc, det["detailed_beds"] /
                    np.maximum(det["detailed_bedrooms"], 1),
                    acc / np.maximum(det["bathrooms_num"], 0.5),
                    det["guests_included"] / acc,
                    det["accommodates"] - det["detailed_beds"],
                    np.log1p(det["accommodates"])]
            nm = ["bath_per_acc", "beds_per_bedroom", "acc_per_bath",
                  "guests_ratio", "acc_minus_beds", "acc_log"]
            return np.vstack(cols).T, nm
        return both(fn)
    if tag == "missing_pattern":
        def fn(rows, det, is_fit):
            cols = [det["detailed_in_2026"], det["detailed_in_2019"],
                    det["detailed_in_2026"] * det["detailed_in_2019"]]
            nm = ["in2026", "in2019", "both_years"]
            for fam in RETAINED:
                cols.append(np.mean(np.vstack(
                    [np.isnan(det[c]).astype(float) for c in FAMILIES[fam]]), axis=0))
                nm.append(f"miss_{fam}")
            return np.vstack(cols).T, nm
        return both(fn)
    raise ValueError(tag)


ALL_TAGS = ["name_mine", "name_hash", "coord", "micro_price", "review_mine",
            "stay_mine", "host_mine", "detailed_extra", "property_type",
            "amenity_scores", "physical_ratios", "missing_pattern"]


def build_matrix(D, genome, fit_idx, eval_idx, scope):
    """Return X_fit(object), X_eval, cat_idx, col_names."""
    if scope == "valid":
        base_f, base_e = D.base_x[fit_idx], D.base_vx
        det_f = {c: v[fit_idx] for c, v in D.det_num_tr.items()}
        det_e = D.det_num_va
        area_f = {c: v[fit_idx] for c, v in D.area_tr.items()}
        area_e = D.area_va
        rows_f = [D.tr[i] for i in fit_idx]; rows_e = D.va
    else:
        base_f, base_e = D.base_x[fit_idx], D.base_x[eval_idx]
        det_f = {c: v[fit_idx] for c, v in D.det_num_tr.items()}
        det_e = {c: v[eval_idx] for c, v in D.det_num_tr.items()}
        area_f = {c: v[fit_idx] for c, v in D.area_tr.items()}
        area_e = {c: v[eval_idx] for c, v in D.area_tr.items()}
        rows_f = [D.tr[i] for i in fit_idx]; rows_e = [D.tr[i] for i in eval_idx]
    cols_f, cols_e, names = [], [], []
    fam_cols = [c for fam in genome["families"] for c in FAMILIES[fam]]
    if genome.get("prune") == "drop_amen_flags":
        fam_cols = [c for c in fam_cols if not c.startswith("amen_")]
    if genome.get("prune") == "drop_text_kw":
        fam_cols = [c for c in fam_cols if not c.startswith("desc_kw_")]
    fam_cols = fam_cols + ["detailed_matched"]
    for c in fam_cols:
        cols_f.append(det_f[c]); cols_e.append(det_e[c]); names.append(c)
    if genome.get("area"):
        ac = AREA_COLS if genome["area"] == "all" else \
            [c for c in AREA_COLS if any(c.startswith(p) for p in genome["area"])]
        for c in ac:
            cols_f.append(area_f[c]); cols_e.append(area_e[c]); names.append(c)
    for tag in genome.get("extra", []):
        a, b, nm = extra_features(D, tag, fit_idx, eval_idx, scope)
        for j in range(a.shape[1]):
            cols_f.append(a[:, j]); cols_e.append(b[:, j]); names.append(nm[j])
    F = np.vstack(cols_f).T if cols_f else np.zeros((len(fit_idx), 0))
    E = np.vstack(cols_e).T if cols_e else np.zeros((len(rows_e), 0))
    if genome.get("prune") == "drop_sparse":
        keep = [j for j in range(F.shape[1])
                if np.isfinite(F[:, j]).mean() > 0.5 and
                np.nanstd(F[:, j]) > 1e-9]
        F, E = F[:, keep], E[:, keep]
        names = [names[j] for j in keep]
    # imputation (fit stats only)
    med = np.array([np.nanmedian(F[:, j]) if np.isfinite(F[:, j]).any() else 0.0
                    for j in range(F.shape[1])])
    med = np.where(np.isfinite(med), med, 0.0)
    if genome.get("impute") == "cond":
        room_f = np.array([r["room_type"] for r in rows_f])
        boro_f = np.array([r["neighbourhood_group"] for r in rows_f])
        room_e = np.array([r["room_type"] for r in rows_e])
        boro_e = np.array([r["neighbourhood_group"] for r in rows_e])
        for j in range(F.shape[1]):
            gm = {}
            for key in set(zip(room_f, boro_f)):
                m = (room_f == key[0]) & (boro_f == key[1])
                v = F[m, j]
                gm[key] = np.nanmedian(v) if np.isfinite(v).any() else med[j]
            for M, room, boro in ((F, room_f, boro_f), (E, room_e, boro_e)):
                bad = ~np.isfinite(M[:, j])
                for i in np.where(bad)[0]:
                    M[i, j] = gm.get((room[i], boro[i]), med[j])
    else:
        for M in (F, E):
            idx = np.where(~np.isfinite(M))
            M[idx] = np.take(med, idx[1])
    if genome.get("impute") == "median_ind":
        pass  # indicators added below from pre-impute missingness not retained;
        # missing_pattern tag covers this axis instead.
    Xf = np.hstack([base_f, F.astype(object)])
    Xe = np.hstack([base_e, E.astype(object)])
    return Xf, Xe, D.cat, names


def target_transform(y, kind):
    if kind == "log1p":
        return np.log1p(y), lambda p: np.expm1(p)
    if kind == "sqrt":
        return np.sqrt(y), lambda p: np.maximum(p, 0) ** 2
    if kind == "log_clip999":
        return np.log1p(np.minimum(y, 999)), lambda p: np.expm1(p)
    if kind == "log_clip2000":
        return np.log1p(np.minimum(y, 2000)), lambda p: np.expm1(p)
    if kind == "raw_clip999":
        return np.minimum(y, 999), lambda p: p
    raise ValueError(kind)


def sample_weights(D, genome, fit_idx):
    y, m = D.y[fit_idx], D.matched_tr[fit_idx]
    w = np.ones(len(fit_idx))
    kind = genome.get("weight", "none")
    if kind == "high2":
        w = np.where(y > 306, 2.0, 1.0)
    elif kind == "high3":
        w = np.where(y > 306, 3.0, 1.0)
    elif kind == "high15":
        w = np.where(y > 306, 1.5, 1.0)
    elif kind == "log":
        w = 1.0 + np.log1p(y) / np.log1p(999)
    elif kind == "unmatched2":
        w = np.where(m, 1.0, 2.0)
    elif kind == "matched15":
        w = np.where(m, 1.5, 1.0)
    elif kind == "clip_tail":
        w = np.where(y > 999, 0.2, 1.0)
    return w


def fit_predict(D, genome, params, fit_idx, eval_idx, scope):
    Xf, Xe, cat, names = build_matrix(D, genome, fit_idx, eval_idx, scope)
    yt, inv = target_transform(D.y[fit_idx], genome.get("target", "log1p"))
    p = dict(params)
    p.update(loss_function="RMSE", random_seed=int(genome.get("seed", 42)),
             thread_count=2, verbose=False, allow_writing_files=False)
    if genome.get("depth_delta"):
        p["depth"] = int(np.clip(p["depth"] + genome["depth_delta"], 4, 10))
    if genome.get("iter_scale"):
        p["iterations"] = int(p["iterations"] * genome["iter_scale"])
    m = CatBoostRegressor(**p)
    m.fit(Xf, yt, cat_features=cat,
          sample_weight=sample_weights(D, genome, fit_idx))
    pred = np.maximum(inv(m.predict(Xe, thread_count=2)), 0)
    alpha = float(genome.get("blend_base", 0) or 0)
    if alpha:
        if scope == "valid":
            bp, matched = D.base_pred_va, D.matched_va
        else:
            bp, matched = D.base_pred_oof[eval_idx], D.matched_tr[eval_idx]
        a = np.where(matched, alpha / 3.0, alpha) \
            if genome.get("blend_scope") == "unmatched" else alpha
        pred = (1 - a) * pred + a * bp
    pred = pred * float(genome.get("calib", 1.0) or 1.0)
    return pred, names


# ---------- genome / population ----------
def G(name, idea, **kw):
    g = dict(name=name, idea=idea, families=list(RETAINED), area=None, extra=[],
             prune=None, target="log1p", weight="none", impute="median",
             blend_base=0, blend_scope="all", calib=1.0, seed=42,
             depth_delta=0, iter_scale=1.0)
    g.update(kw)
    return g


def gen0():
    return [
        G("baseline_retained", "retained five families, t22 params (reference)"),
        G("micro_price", "micro-location LOO price surface (neigh/grid/boro-room)",
          extra=["micro_price"]),
        G("name_mine", "name keyword mining", extra=["name_mine"]),
        G("coord_kmeans", "coordinate centres + kmeans32 clusters", extra=["coord"]),
        G("all_mine", "name+coord+micro+review+stay+host mining",
          extra=["name_mine", "coord", "micro_price", "review_mine",
                 "stay_mine", "host_mine"]),
        G("detailed_extra", "all remaining numeric detailed cols + property type",
          extra=["detailed_extra", "property_type"]),
        G("prune_amen", "drop 67 amenity flags, keep scores",
          prune="drop_amen_flags", extra=["amenity_scores"]),
        G("prune_sparse", "drop sparse/constant cols", prune="drop_sparse"),
        G("weight_high2", "high-price sample weight x2", weight="high2"),
        G("weight_log", "log-price sample weight", weight="log"),
        G("target_sqrt", "sqrt target", target="sqrt"),
        G("target_clip999", "log1p target clipped at 999", target="log_clip999"),
        G("area_readd", "re-add area external families on detailed base", area="all"),
        G("blend_unmatched", "blend 25% base model for unmatched",
          blend_base=0.25, blend_scope="unmatched"),
        G("review_back", "add review_scores family back",
          families=RETAINED + ["review_scores"]),
        G("cond_impute_miss", "conditional impute + missing pattern",
          impute="cond", extra=["missing_pattern", "physical_ratios"]),
    ]


def genome_hash(g):
    gg = {k: v for k, v in g.items() if k not in ("name", "idea")}
    return hashlib.sha256(json.dumps(gg, sort_keys=True).encode()).hexdigest()[:16]


def pareto(results):
    front = []
    for r in results:
        a, b = r["metrics"]["all"]["mae"], r["metrics"]["p90_p99"]["mae"]
        if not any(o is not r and o["metrics"]["all"]["mae"] <= a and
                   o["metrics"]["p90_p99"]["mae"] <= b and
                   (o["metrics"]["all"]["mae"] < a or
                    o["metrics"]["p90_p99"]["mae"] < b) for o in results):
            front.append(r)
    return front


def mutate(rng, parents, gen, idx):
    p1 = parents[rng.integers(len(parents))]["genome"]
    p2 = parents[rng.integers(len(parents))]["genome"]
    g = json.loads(json.dumps(p1))
    # crossover: take some axes from p2
    for axis in ["families", "area", "extra", "prune", "target", "weight",
                 "impute", "blend_base", "calib"]:
        if rng.random() < 0.35:
            g[axis] = json.loads(json.dumps(p2[axis]))
    # mutations (agent-designed pool)
    for _ in range(rng.integers(1, 4)):
        choice = rng.integers(10)
        if choice == 0:
            tag = ALL_TAGS[rng.integers(len(ALL_TAGS))]
            g["extra"] = sorted(set(g["extra"]) ^ {tag})
        elif choice == 1:
            g["weight"] = ["none", "high15", "high2", "high3", "log",
                           "unmatched2", "matched15", "clip_tail"][rng.integers(8)]
        elif choice == 2:
            g["target"] = ["log1p", "sqrt", "log_clip999",
                           "log_clip2000", "raw_clip999"][rng.integers(5)]
        elif choice == 3:
            g["prune"] = [None, "drop_amen_flags", "drop_text_kw",
                          "drop_sparse"][rng.integers(4)]
        elif choice == 4:
            fams = list(RETAINED)
            if rng.random() < 0.4:
                fams = fams + ["review_scores"]
            if rng.random() < 0.25 and len(fams) > 3:
                fams.remove(fams[rng.integers(len(fams))])
            g["families"] = fams
        elif choice == 5:
            g["area"] = [None, "all", ["acs_", "subway", "cbd", "zori"],
                         ["restaurants", "employment", "landmark"]][rng.integers(4)]
        elif choice == 6:
            g["blend_base"] = float(rng.choice([0, 0.1, 0.2, 0.3, 0.4]))
            g["blend_scope"] = ["all", "unmatched"][rng.integers(2)]
        elif choice == 7:
            g["calib"] = float(rng.choice([0.98, 0.99, 1.0, 1.01, 1.02, 1.03]))
        elif choice == 8:
            g["impute"] = ["median", "cond"][rng.integers(2)]
            g["seed"] = int(rng.choice([42, 7, 123, 2024]))
        else:
            g["depth_delta"] = int(rng.choice([-1, 0, 0, 1]))
            g["iter_scale"] = float(rng.choice([0.75, 1.0, 1.25]))
    g["name"] = f"g{gen}_i{idx}"
    g["idea"] = (f"crossover/mutation of {p1['name']}+{p2['name']}: "
                 f"extra={g['extra']} target={g['target']} weight={g['weight']} "
                 f"prune={g['prune']} area={g['area']} blend={g['blend_base']}")
    return g


# ---------- state ----------
def load_state():
    p = OUT / "state.json"
    if p.exists():
        return json.loads(p.read_text())
    st = {"start_ts": time.time(), "phase": "outer", "gen": 0,
          "population": gen0(), "evaluated": {}, "gen_best": [],
          "outer_stop_reason": None, "inner_start_ts": None,
          "oof_start_ts": None, "budget": BUDGET,
          "budget_revision": "2026-12-14 total 30h: outer12h/12gen/192, "
                             "inner12h/150 trials, oof3h, report3h"}
    save_state(st)
    return st


def save_state(st):
    (OUT / "state.json").write_text(json.dumps(st, indent=1))


def all_results(st):
    return list(st["evaluated"].values())


def eval_individual(D, st, genome):
    h = genome_hash(genome)
    if h in st["evaluated"]:
        return st["evaluated"][h], False
    t0 = time.time()
    pred, names = fit_predict(D, genome, T22, np.arange(len(D.y)), None, "valid")
    res = {"hash": h, "genome": genome, "gen": st["gen"],
           "metrics": eval_all(D.vy, pred, D.matched_va),
           "n_cols": len(names), "seconds": round(time.time() - t0, 1)}
    np.savez(OUT / "indiv" / f"{h}.npz", pred=pred)
    (OUT / "indiv" / f"{h}.json").write_text(json.dumps(res, indent=1))
    st["evaluated"][h] = res
    save_state(st)
    print("INDIV", genome["name"], round(res["metrics"]["all"]["mae"], 4),
          round(res["metrics"]["p90_p99"]["mae"], 4),
          round(res["metrics"]["all"]["rmse"], 2),
          round(res["metrics"]["all"]["r2"], 4), res["seconds"], "s", flush=True)
    return res, True


def outer_step(D, st, deadline):
    while True:
        pop = st["population"]
        pending = [g for g in pop if genome_hash(g) not in st["evaluated"]]
        if pending:
            if time.time() > deadline:
                print("CHUNK EXIT outer gen", st["gen"], "pending", len(pending),
                      flush=True)
                return
            eval_individual(D, st, pending[0])
            continue
        # generation complete
        results = all_results(st)
        best_all = min(r["metrics"]["all"]["mae"] for r in results)
        best_high = min(r["metrics"]["p90_p99"]["mae"] for r in results)
        st["gen_best"].append({"gen": st["gen"], "best_all": best_all,
                               "best_high": best_high,
                               "n_evaluated": len(results)})
        front = pareto(results)
        print("GEN DONE", st["gen"], "best", round(best_all, 4),
              round(best_high, 4), "pareto", len(front),
              "evaluated", len(results), flush=True)
        # stopping rules
        reason = None
        gb = st["gen_best"]
        if len(gb) >= 4:
            stag = all(gb[i - 1]["best_all"] - gb[i]["best_all"] < 0.05 and
                       gb[i - 1]["best_high"] - gb[i]["best_high"] < 0.3
                       for i in range(len(gb) - 2, len(gb)))
            # need 3 consecutive stagnant generations: last 3 transitions
            if len(gb) >= 4 and all(
                    gb[i - 1]["best_all"] - gb[i]["best_all"] < 0.05 and
                    gb[i - 1]["best_high"] - gb[i]["best_high"] < 0.3
                    for i in (len(gb) - 2, len(gb) - 1, len(gb)) if i < len(gb)):
                pass
            trans = [(gb[i - 1]["best_all"] - gb[i]["best_all"],
                      gb[i - 1]["best_high"] - gb[i]["best_high"])
                     for i in range(1, len(gb))]
            if len(trans) >= 3 and all(a < 0.05 and b < 0.3
                                       for a, b in trans[-3:]):
                reason = "3 stagnant generations"
        if st["gen"] + 1 >= BUDGET["max_gens"]:
            reason = reason or "max generations 12"
        if len(results) >= BUDGET["max_indiv"]:
            reason = reason or "max individuals 192"
        if time.time() - st["start_ts"] > BUDGET["outer_hours"] * 3600:
            reason = reason or "outer wall clock 12h"
        if reason:
            st["outer_stop_reason"] = reason
            st["phase"] = "inner"
            st["inner_start_ts"] = time.time()
            save_state(st)
            print("OUTER DONE", reason, flush=True)
            return
        # breed next generation from Pareto + top overall/high
        parents = front[:]
        for key in ("all", "p90_p99"):
            for r in sorted(results, key=lambda r: r["metrics"][key]["mae"])[:5]:
                if r not in parents:
                    parents.append(r)
        rng = np.random.default_rng(1000 + st["gen"])
        st["gen"] += 1
        newpop, seen = [], set(st["evaluated"].keys())
        tries = 0
        while len(newpop) < BUDGET["pop"] and tries < 500:
            tries += 1
            g = mutate(rng, parents, st["gen"], len(newpop))
            h = genome_hash(g)
            if h in seen:
                continue
            seen.add(h); newpop.append(g)
        st["population"] = newpop
        save_state(st)
        if time.time() > deadline:
            print("CHUNK EXIT bred gen", st["gen"], flush=True)
            return


# ---------- inner TPE ----------
def inner_step(D, st, deadline):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    results = all_results(st)
    best = min(results, key=lambda r: r["metrics"]["all"]["mae"])
    genome = best["genome"]
    st["inner_genome"] = genome
    save_state(st)
    storage = f"sqlite:///{OUT}/inner/study.sqlite"
    study = optuna.create_study(direction="minimize", storage=storage,
                                study_name="ga_inner", load_if_exists=True,
                                sampler=optuna.samplers.TPESampler(
                                    seed=410, n_startup_trials=4))
    # zombie rerun: RUNNING trials -> enqueue exact params, mark FAIL
    for t in study.trials:
        if t.state == optuna.trial.TrialState.RUNNING:
            study.enqueue_trial(t.params, user_attrs={"rerun_of": t.number})
            study.tell(t.number, state=optuna.trial.TrialState.FAIL)
            print("ZOMBIE rerun enqueued", t.number, flush=True)
    labels = {t.user_attrs.get("warm_seed") for t in study.trials}
    for label, seedp in (("t22", T22), ("pooled_median", POOLED)):
        if label not in labels:
            sp = {k: v for k, v in seedp.items() if k != "boosting_type"}
            study.enqueue_trial(sp, user_attrs={"warm_seed": label})

    def counted():
        n = 0
        for t in study.trials:
            if t.state == optuna.trial.TrialState.COMPLETE:
                n += 1
            elif t.state == optuna.trial.TrialState.PRUNED and \
                    "CatBoostError" not in str(t.user_attrs.get("fail", "")):
                n += 1
            elif t.state in (optuna.trial.TrialState.WAITING,
                             optuna.trial.TrialState.RUNNING):
                n += 1
        return n

    def objective(trial):
        bootstrap = trial.suggest_categorical(
            "bootstrap_type", ["Bayesian", "Bernoulli", "MVS"])
        grow = trial.suggest_categorical(
            "grow_policy", ["SymmetricTree", "Depthwise", "Lossguide"])
        params = dict(
            iterations=trial.suggest_int("iterations", 300, 3000, step=100),
            depth=trial.suggest_int("depth", 4, 10),
            learning_rate=trial.suggest_float("learning_rate", 0.008, 0.12, log=True),
            l2_leaf_reg=trial.suggest_float("l2_leaf_reg", 1, 35, log=True),
            random_strength=trial.suggest_float("random_strength", 0, 5),
            bootstrap_type=bootstrap, grow_policy=grow)
        if bootstrap != "Bayesian":
            params["subsample"] = trial.suggest_float("subsample", 0.65, 1.0)
        if grow == "SymmetricTree":
            params["boosting_type"] = trial.suggest_categorical(
                "boosting_type", ["Ordered", "Plain"])
        else:
            params["boosting_type"] = "Plain"
        trial.set_user_attr("effective_params", params)
        t0 = time.time()
        try:
            pred, _ = fit_predict(D, genome, params, np.arange(len(D.y)),
                                  None, "valid")
        except Exception as e:
            trial.set_user_attr("fail", f"{type(e).__name__}: {e}")
            raise optuna.TrialPruned()
        m = eval_all(D.vy, pred, D.matched_va)
        trial.set_user_attr("metrics", m)
        trial.set_user_attr("seconds", round(time.time() - t0, 1))
        np.savez(OUT / "inner" / f"trial{trial.number}.npz", pred=pred)
        (OUT / "inner" / f"trial{trial.number}.json").write_text(json.dumps(
            {"number": trial.number, "params": params, "metrics": m,
             "seconds": round(time.time() - t0, 1)}, indent=1))
        print("TRIAL", trial.number, round(m["all"]["mae"], 4),
              round(m["p90_p99"]["mae"], 4), round(m["all"]["rmse"], 2),
              round(m["all"]["r2"], 4), flush=True)
        return m["all"]["mae"]

    while counted() < BUDGET["inner_trials"]:
        if time.time() > deadline:
            print("CHUNK EXIT inner counted", counted(), flush=True)
            return
        if time.time() - st["inner_start_ts"] > BUDGET["inner_hours"] * 3600:
            print("INNER WALL CLOCK 12h, counted", counted(), flush=True)
            break
        study.optimize(objective, n_trials=1)
    st["inner_counted"] = counted()
    st["phase"] = "oof"
    st["oof_start_ts"] = time.time()
    save_state(st)
    print("INNER DONE counted", counted(), flush=True)


def top5_configs(st):
    import optuna
    study = optuna.load_study(
        study_name="ga_inner",
        storage=f"sqlite:///{OUT}/inner/study.sqlite")
    done = [t for t in study.trials
            if t.state == optuna.trial.TrialState.COMPLETE]
    def key_all(t):
        return t.user_attrs["metrics"]["all"]["mae"]
    def key_bal(t):
        m = t.user_attrs["metrics"]
        return m["all"]["mae"] + 0.1 * m["p90_p99"]["mae"]
    def key_high(t):
        return t.user_attrs["metrics"]["p90_p99"]["mae"]
    picks = []
    for key in (key_all, key_bal, key_high):
        for t in sorted(done, key=key):
            if t.number not in [p.number for p in picks]:
                picks.append(t); break
    for t in sorted(done, key=key_all):
        if len(picks) >= 5:
            break
        if t.number not in [p.number for p in picks]:
            picks.append(t)
    return [{"trial": t.number,
             "params": t.user_attrs["effective_params"],
             "valid_metrics": t.user_attrs["metrics"]} for t in picks[:5]]


def oof_step(D, st, deadline):
    genome = st["inner_genome"]
    if "top5" not in st:
        st["top5"] = top5_configs(st)
        save_state(st)
    for cfg in st["top5"]:
        for k in range(5):
            fp = OUT / "oof" / f"trial{cfg['trial']}_fold{k}.json"
            if fp.exists():
                continue
            if time.time() > deadline:
                print("CHUNK EXIT oof", cfg["trial"], k, flush=True)
                return
            if time.time() - st["oof_start_ts"] > BUDGET["oof_hours"] * 3600:
                print("OOF WALL CLOCK 3h", flush=True)
                finalize(D, st)
                return
            tri = np.where(D.fold != k)[0]; vai = np.where(D.fold == k)[0]
            t0 = time.time()
            pred, _ = fit_predict(D, genome, cfg["params"], tri, vai, "oof")
            np.savez(OUT / "oof" / f"trial{cfg['trial']}_fold{k}.npz",
                     idx=vai, pred=pred)
            fp.write_text(json.dumps(
                {"trial": cfg["trial"], "fold": k,
                 "seconds": round(time.time() - t0, 1),
                 "mae": float(np.mean(np.abs(D.y[vai] - pred)))}, indent=1))
            print("OOF", cfg["trial"], k,
                  round(float(np.mean(np.abs(D.y[vai] - pred))), 3), flush=True)
    finalize(D, st)


def finalize(D, st):
    if st.get("phase") == "done":
        print("ALL DONE already", flush=True)
        return
    genome = st["inner_genome"]
    oof_res = []
    for cfg in st["top5"]:
        p = np.full(len(D.y), np.nan)
        ok = True
        for k in range(5):
            f = OUT / "oof" / f"trial{cfg['trial']}_fold{k}.npz"
            if not f.exists():
                ok = False; break
            d = np.load(f); p[d["idx"]] = d["pred"]
        if ok:
            oof_res.append({**cfg, "oof_metrics":
                            eval_all(D.y, p, D.matched_tr)})
    if not oof_res:
        print("OOF incomplete, cannot finalize", flush=True)
        return
    final = min(oof_res, key=lambda c: c["oof_metrics"]["all"]["mae"])
    pred, names = fit_predict(D, genome, final["params"],
                              np.arange(len(D.y)), None, "valid")
    final_valid = eval_all(D.vy, pred, D.matched_va)
    np.savez(OUT / "final_valid_pred.npz", pred=pred)
    results = all_results(st)
    summary = {"budget": BUDGET, "budget_revision": st.get("budget_revision"),
               "outer_stop_reason": st.get("outer_stop_reason"),
               "gen_best": st["gen_best"], "n_individuals": len(results),
               "pareto": [{"name": r["genome"]["name"], "gen": r["gen"],
                           "metrics": r["metrics"], "genome": r["genome"]}
                          for r in pareto(results)],
               "individuals": sorted(
                   [{"name": r["genome"]["name"], "gen": r["gen"],
                     "idea": r["genome"]["idea"], "metrics": r["metrics"],
                     "genome": r["genome"]} for r in results],
                   key=lambda r: r["metrics"]["all"]["mae"]),
               "inner_genome": genome, "inner_counted": st.get("inner_counted"),
               "top5_oof": oof_res, "final_trial": final["trial"],
               "final_params": final["params"],
               "final_oof": final["oof_metrics"],
               "final_validation": final_valid,
               "baseline_validation": {"all_mae": 51.1315, "p90_p99_mae": 157.3923},
               "catboost": cbver}
    (OUT / "ga_results.json").write_text(json.dumps(summary, indent=1))
    write_report(summary)
    st["phase"] = "done"
    save_state(st)
    print("ALL DONE final trial", final["trial"],
          round(final_valid["all"]["mae"], 4),
          round(final_valid["p90_p99"]["mae"], 4), flush=True)


def write_report(s):
    L = ["# 高自主 GA 外圈 + 內圈 TPE 報告\n",
         "使用者 2026-12-14 批准。硬線：不用 price/歷史價格做特徵、不碰 test、"
         "維持 CatBoost。其餘 agent 自由提案 pipeline。\n",
         f"預算（修正版總 30 小時）：外圈上限 12 小時/12 代/192 個體，"
         f"內圈 12 小時/150 次有效 trial，OOF 複核 3 小時，報告預留 3 小時。\n",
         f"外圈截止原因：{s['outer_stop_reason']}；評估個體 {s['n_individuals']} 個。\n",
         "## 每代最佳演進\n",
         "| 代 | 最佳整體 MAE | 最佳高價 MAE | 累計個體 |",
         "|---|---|---|---|"]
    for g in s["gen_best"]:
        L.append(f"| {g['gen']} | {g['best_all']:.4f} | {g['best_high']:.4f} "
                 f"| {g['n_evaluated']} |")
    L += ["\n## Pareto 前緣\n",
          "| 個體 | 代 | 整體 | 高價 | RMSE | R2 | 想法 |",
          "|---|---|---|---|---|---|---|"]
    for r in s["pareto"]:
        m = r["metrics"]
        L.append(f"| {r['name']} | {r['gen']} | {m['all']['mae']:.4f} | "
                 f"{m['p90_p99']['mae']:.4f} | {m['all']['rmse']:.2f} | "
                 f"{m['all']['r2']:.4f} | {r['genome']['idea']} |")
    L += ["\n## 全部個體（依整體 MAE）\n",
          "| 個體 | 代 | 整體 | 高價 | RMSE | R2 | 想法 |",
          "|---|---|---|---|---|---|---|"]
    for r in s["individuals"]:
        m = r["metrics"]
        L.append(f"| {r['name']} | {r['gen']} | {m['all']['mae']:.4f} | "
                 f"{m['p90_p99']['mae']:.4f} | {m['all']['rmse']:.2f} | "
                 f"{m['all']['r2']:.4f} | {r['idea']} |")
    L += [f"\n## 內圈\n\n對外圈最佳整體個體 {s['inner_genome']['name']} 跑 "
          f"validation 目標 TPE，有效 trial {s['inner_counted']} 次，"
          "種子 t22 + pooled median，loss 固定 RMSE。\n",
          "## Top 5 OOF 複核\n",
          "| trial | valid 整體 | valid 高價 | OOF 整體 | OOF 高價 | OOF RMSE | OOF R2 |",
          "|---|---|---|---|---|---|---|"]
    for c in s["top5_oof"]:
        v, o = c["valid_metrics"], c["oof_metrics"]
        L.append(f"| {c['trial']} | {v['all']['mae']:.4f} | {v['p90_p99']['mae']:.4f} "
                 f"| {o['all']['mae']:.4f} | {o['p90_p99']['mae']:.4f} | "
                 f"{o['all']['rmse']:.2f} | {o['all']['r2']:.4f} |")
    fv, fo = s["final_validation"], s["final_oof"]
    L += [f"\n## 最終版\n\nOOF 定案 trial {s['final_trial']}，參數 "
          f"`{json.dumps(s['final_params'])}`。\n",
          f"- OOF：整體 {fo['all']['mae']:.4f}、高價 {fo['p90_p99']['mae']:.4f}、"
          f"RMSE {fo['all']['rmse']:.2f}、R2 {fo['all']['r2']:.4f}",
          f"- Validation 確認：整體 {fv['all']['mae']:.4f}、"
          f"高價 {fv['p90_p99']['mae']:.4f}、RMSE {fv['all']['rmse']:.2f}、"
          f"R2 {fv['all']['r2']:.4f}（基準 retained_combo 51.1315/157.3923）",
          "\n## 效度提醒\n\n外圈與內圈皆以 validation 挑選，adaptive "
          "overfitting 明講：validation 數字偏樂觀，定案以 OOF 為主證據，"
          "test 未碰。Detailed 欄位 vintage 混雜（2026 優先、2019 補缺）"
          "與存續偏誤提醒不變。微地點價格面為 train 內 LOO 編碼，"
          "不用同一房源歷史價格。\n",
          "## 復現\n\n```\ncd <repo> && "
          "python "
          "scripts/"
          "ga_high_autonomy.py\n```\n"]
    (ROOT / "GA_HIGH_AUTONOMY_REPORT.md").write_text("\n".join(L))


def main():
    deadline = time.time() + float(os.environ.get("GA_CHUNK_SECS", "0") or 1e9)
    D = Data()
    st = load_state()
    print("PHASE", st["phase"], "gen", st["gen"],
          "evaluated", len(st["evaluated"]), flush=True)
    if st["phase"] == "outer":
        outer_step(D, st, deadline)
    if st["phase"] == "inner" and time.time() <= deadline:
        inner_step(D, st, deadline)
    if st["phase"] == "oof" and time.time() <= deadline:
        oof_step(D, st, deadline)
    if st["phase"] == "done":
        print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()

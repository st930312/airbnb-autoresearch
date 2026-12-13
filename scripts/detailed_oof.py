"""Detailed feature family OOF on frozen base G20-06+H1 t22. Train only.
Fold partition identical to external_oof (verified via fold_manifest hash);
base OOF predictions reused from oof/base_fold*.npz (not rerun).
Six families from DETAILED_EDA_REPORT, then retained-combo + full-six.
Resumable per fit; DETAILED_OOF_CHUNK_SECS limits wall time between fits.
Missing values: fold-train median imputation + detailed_matched flag appended.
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

OUT = ROOT/"external_features"/"detailed_oof"; OUT.mkdir(parents=True, exist_ok=True)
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

sys.path.insert(0, str(ROOT/"external_features"/"scripts"))
from detailed_eda import FAMILIES  # exact EDA family definitions
ORDER = ["physical","amenities","review_scores","host","booking","text"]
FAM = {k: FAMILIES[k] for k in ORDER}

def load_det(ids):
    with open(ROOT/"external_features"/"detailed_features_train.csv") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(ids) == set(rows), "id mismatch"
    cols = sorted({c for v in FAM.values() for c in v} | {"detailed_matched"})
    return {c: np.array([float(rows[i][c]) if rows[i][c] not in ("", None) else np.nan
                         for i in ids]) for c in cols}

def fit_config(name, cols, rows, y, fold, det, deadline):
    for k in range(5):
        fp = OUT/f"{name}_fold{k}.json"
        if fp.exists(): continue
        if time.time() > deadline:
            print("CHUNK EXIT", name, k, flush=True); return False
        t0 = time.time()
        tri = np.where(fold != k)[0]; vai = np.where(fold == k)[0]
        tr = [rows[i] for i in tri]; va = [rows[i] for i in vai]
        x, vx, cat = matrices(tr, va, OPS)
        use = cols + ["detailed_matched"]
        med = {}
        for c in use:
            m = np.nanmedian(det[c][tri]) if np.isfinite(det[c][tri]).any() else 0.0
            med[c] = float(m) if np.isfinite(m) else 0.0
        for dst, idx in ((x, tri), (vx, vai)):
            for j, row in enumerate(dst):
                row.extend(float(det[c][idx[j]]) if np.isfinite(det[c][idx[j]])
                           else med[c] for c in use)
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

def load_pred(name, n, base_dir=None):
    p = np.full(n, np.nan); d0 = base_dir or OUT
    for k in range(5):
        d = np.load(d0/f"{name}_fold{k}.npz"); p[d["idx"]] = d["pred"]
    assert not np.isnan(p).any(), name
    return p

def paired(d, mask, rng, boots=2000):
    dm = d[mask]; idx = rng.integers(0, len(dm), (boots, len(dm)))
    b = dm[idx].mean(axis=1)
    return float(dm.mean()), [float(np.quantile(b, .025)), float(np.quantile(b, .975))]

def summarize(rows, y, fold, det, configs):
    room = np.array([r["room_type"] for r in rows])
    matched = det["detailed_matched"] > 0.5
    base_p = load_pred("base", len(y), ROOT/"external_features"/"oof")
    base = np.abs(y - base_p)
    masks = {"all": np.ones(len(y), bool), "p90_p99": (y > 306) & (y <= 999),
             "matched": matched, "unmatched": ~matched,
             "entire": room == "Entire home/apt", "private": room == "Private room",
             "shared": room == "Shared room", "hotel": room == "Hotel room"}
    out = {"base": {"metrics": {m: metrics(y[mk], base_p[mk]) for m, mk in masks.items()}}}
    rng = np.random.default_rng(201)
    for name in configs:
        p = load_pred(name, len(y)); d = np.abs(y - p) - base
        ent = {"metrics": {m: metrics(y[mk], p[mk]) for m, mk in masks.items()},
               "fold_mae": [metrics(y[fold == k], p[fold == k])["mae"] for k in range(5)]}
        for m in ["all", "p90_p99", "matched", "unmatched"]:
            delta, ci = paired(d, masks[m], rng)
            ent[f"paired_{m}"] = {"delta_mae": delta, "ci95": ci}
        ent["retain"] = bool(ent["paired_all"]["delta_mae"] < 0
                             and ent["paired_all"]["ci95"][1] < 0)
        out[name] = ent
    (OUT/"detailed_oof_results.json").write_text(json.dumps(out, indent=1))
    for n, v in out.items():
        if n == "base":
            print(n, round(v["metrics"]["all"]["mae"], 4),
                  round(v["metrics"]["p90_p99"]["mae"], 4), flush=True)
        else:
            print(n, round(v["metrics"]["all"]["mae"], 4),
                  round(v["metrics"]["p90_p99"]["mae"], 4),
                  "delta", round(v["paired_all"]["delta_mae"], 4),
                  [round(x, 3) for x in v["paired_all"]["ci95"]],
                  "retain", v["retain"], flush=True)
    return out

def main():
    deadline = time.time() + float(os.environ.get("DETAILED_OOF_CHUNK_SECS", "0") or 1e9)
    rows = read_csv(ROOT/"prepared"/"train.csv"); ids = [r["id"] for r in rows]
    y = np.array([float(r["price"]) for r in rows]); fold = partition(rows)
    man = json.loads((ROOT/"external_features"/"oof"/"fold_manifest.json").read_text())
    assert hashlib.sha256(fold.tobytes()).hexdigest() == man["fold_hash"], "fold mismatch"
    assert hashlib.sha256("\n".join(ids).encode()).hexdigest() == man["ids_hash"]
    det = load_det(ids)
    (OUT/"manifest.json").write_text(json.dumps(
        {"fold_hash": man["fold_hash"], "params": PARAMS, "ops": OPS,
         "catboost": cbver, "families": FAM,
         "base_reused": "external_features/oof/base_fold*.npz"}, indent=1))
    for name in ORDER:
        if not fit_config(name, FAM[name], rows, y, fold, det, deadline):
            return
    res = summarize(rows, y, fold, det, ORDER)
    retained = [n for n in ORDER if res[n]["retain"]]
    print("RETAINED", retained, flush=True)
    extra = {}
    if retained and len(retained) < len(ORDER):
        extra["retained_combo"] = [c for n in retained for c in FAM[n]]
    extra["full_six"] = [c for n in ORDER for c in FAM[n]]
    for name, cols in extra.items():
        if not fit_config(name, cols, rows, y, fold, det, deadline):
            return
    res = summarize(rows, y, fold, det, ORDER + list(extra))
    res["_retained"] = retained
    (OUT/"detailed_oof_results.json").write_text(json.dumps(res, indent=1))
    print("ALL DONE", flush=True)

if __name__ == "__main__":
    main()

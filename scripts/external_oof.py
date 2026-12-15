"""External feature step 3/4/5: single-family + Full OOF on frozen base G20-06+H1 t22.
Train only. Grouped 5-fold partition identical to h1_h2_oof.py.
Resumable: each fit saved as JSON+npz; rerun skips completed fits.
Chunk: EXTERNAL_OOF_CHUNK_SECS limits wall time, stops between fits.
"""
import csv, hashlib, json, os, sys, time
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor, __version__ as cbver

ROOT = Path.home()/"workspace/airbnb-autoresearch-prepared"
COPY = Path.home()/"workspace/airbnb-autoresearch-copy"
sys.path.insert(0, str(COPY))
from core.benchmark import read_csv
from core.exploration_worker import matrices, partition, derive

OUT = ROOT/"external_features"/"oof"; OUT.mkdir(parents=True, exist_ok=True)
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
FAM = {
 "acs":["acs_median_rent","acs_median_income","acs_median_home_value","acs_renter_share","acs_rent_dw500"],
 "subway":["subway_nearest_entrance_log_m","subway_nearest_entrance_m","subway_complex_500m","subway_routes_500m","subway_complex_1000m","cbd_distance_m"],
 "zillow":["zori_2023_12","zori_yoy"],
 "employment":["employment_500m_log1p"],
 "restaurants":["restaurants_500m_log1p"],
 "landmarks":["landmark_nearest_m","landmarks_500m_log1p"],
 "parks":["park_nearest_ge1acre_m","park_nearest_ge10acre_m","park_area_500m_log_acres","shoreline_nearest_m"],
 "nypd":["nypd_felony_500m_log1p","nypd_misdemeanor_500m_log1p"],
 "bus":["bus_nearest_stop_m","bus_stops_500m"],
 "ferry_sens":["ferry_nearest_m_vintage2026"],
}
FULL = [c for k,v in FAM.items() if k!="ferry_sens" for c in v]
CONFIGS = {"base":[], **FAM, "e2_market":"market", "e2_encoding":"encoding", "full":FULL}

def load_ext(ids):
    with open(ROOT/"external_features"/"external_features_train.csv") as f:
        rows={r["id"]:r for r in csv.DictReader(f)}
    cols=sorted({c for v in FAM.values() for c in v})
    return {c:np.array([float(rows[i][c]) if rows[i][c] not in ("",None) else np.nan for i in ids]) for c in cols}

def main():
    deadline=time.time()+float(os.environ.get("EXTERNAL_OOF_CHUNK_SECS","0") or 1e9)
    rows=read_csv(ROOT/"prepared"/"train.csv"); ids=[r["id"] for r in rows]
    y=np.array([float(r["price"]) for r in rows]); fold=partition(rows); ext=load_ext(ids)
    manifest={"fold_sizes":{int(k):int((fold==k).sum()) for k in range(5)},
      "fold_hash":hashlib.sha256(fold.tobytes()).hexdigest(),
      "ids_hash":hashlib.sha256("\n".join(ids).encode()).hexdigest(),
      "params":PARAMS,"ops":OPS,"catboost":cbver,"configs":{k:(v if isinstance(v,list) else v) for k,v in CONFIGS.items()}}
    (OUT/"fold_manifest.json").write_text(json.dumps(manifest,indent=1))
    done_all=True
    for name,spec in CONFIGS.items():
        for k in range(5):
            fp=OUT/f"{name}_fold{k}.json"
            if fp.exists(): continue
            if time.time()>deadline:
                print("CHUNK EXIT",name,k,flush=True); return
            done_all=False; t0=time.time()
            tri=np.where(fold!=k)[0]; vai=np.where(fold==k)[0]
            tr=[rows[i] for i in tri]; va=[rows[i] for i in vai]
            x,vx,cat=matrices(tr,va,OPS)
            if isinstance(spec,list) and spec:
                med={c:float(np.nanmedian(ext[c][tri])) for c in spec}
                for dst,idx in ((x,tri),(vx,vai)):
                    for j,row in enumerate(dst):
                        row.extend(float(ext[c][idx[j]]) if np.isfinite(ext[c][idx[j]]) else med[c] for c in spec)
            elif isinstance(spec,str):
                add,vadd,_,_,_=derive(tr,va,y[tri],spec,3)
                for dst,extra in ((x,add),(vx,vadd)):
                    for row,new in zip(dst,extra,strict=True): row.extend(new.tolist())
            m=CatBoostRegressor(**PARAMS); m.fit(x,np.log1p(y[tri]),cat_features=cat)
            pred=np.expm1(m.predict(vx,thread_count=2))
            np.savez(OUT/f"{name}_fold{k}.npz",idx=vai,pred=pred)
            fp.write_text(json.dumps({"config":name,"fold":k,"n":len(vai),
              "seconds":round(time.time()-t0,1),"mae":float(np.mean(np.abs(y[vai]-pred)))}))
            print(name,k,"mae",round(float(np.mean(np.abs(y[vai]-pred))),3),
                  round(time.time()-t0),"s",flush=True)
    if done_all or all((OUT/f"{n}_fold{k}.json").exists() for n in CONFIGS for k in range(5)):
        print("ALL DONE",flush=True); summarize(rows,y,fold)

def metrics(y,p):
    e=p-y; return {"n":len(y),"mae":float(np.mean(np.abs(e))),
      "rmse":float(np.sqrt(np.mean(e**2))),
      "r2":float(1-np.sum(e**2)/np.sum((y-y.mean())**2)),"bias":float(np.mean(e))}

def summarize(rows,y,fold):
    room=np.array([r["room_type"] for r in rows]); rng=np.random.default_rng(201)
    preds={}
    for name in CONFIGS:
        p=np.full(len(y),np.nan)
        for k in range(5):
            d=np.load(OUT/f"{name}_fold{k}.npz"); p[d["idx"]]=d["pred"]
        preds[name]=p
    base=np.abs(y-preds["base"]); out={}
    masks={"all":np.ones(len(y),bool),"p90_p99":(y>306)&(y<=999),
      "entire":room=="Entire home/apt","private":room=="Private room",
      "below_p50":y<=125,"p50_p90":(y>125)&(y<=306),"p99_plus":y>999}
    for name,p in preds.items():
        d=np.abs(y-p)-base; boots=[]
        for _ in range(2000):
            idx=rng.integers(0,len(y),len(y)); boots.append(d[idx].mean())
        out[name]={"metrics":{m:metrics(y[mk],p[mk]) for m,mk in masks.items()},
          "paired_delta_mae":float(d.mean()),
          "paired_ci95":[float(np.quantile(boots,.025)),float(np.quantile(boots,.975))],
          "fold_mae":[metrics(y[fold==k],p[fold==k])["mae"] for k in range(5)]}
    (OUT/"external_oof_results.json").write_text(json.dumps(out,indent=1))
    print(json.dumps({n:(round(v["metrics"]["all"]["mae"],4),
      round(v["metrics"]["p90_p99"]["mae"],4),round(v["paired_delta_mae"],4),
      [round(x,3) for x in v["paired_ci95"]]) for n,v in out.items()},indent=1))

if __name__=="__main__": main()

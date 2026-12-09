"""Controlled paired reruns and per-pipeline multi-objective CatBoost tuning."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from core.benchmark import read_csv
from core.data import sha
from core.evaluate import convert, digest, evaluate, index, thresholds
from core.t4 import BASE, probe, sandbox


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, result):
    staged = path.with_suffix(".tmp")
    staged.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    staged.replace(path)


def inputs(prepared, baseline):
    paths = {k: prepared / f"{k}.csv" for k in ("train", "valid_X", "valid_y")}
    fingerprint = {k: sha(p) for k,p in paths.items()}
    expected = read_json(baseline / "B1-run1/metrics.json")["input_hashes"]
    if fingerprint != expected:
        raise ValueError("prepared data differs from fixed baseline")
    return ([(r["id"], float(r["price"])) for r in read_csv(paths["valid_y"])],
            thresholds(float(r["price"]) for r in read_csv(paths["train"])),
            read_json(BASE / "configs/protocol.json"), fingerprint)


def fit(prepared, destination, candidate, reference, overrides=None):
    destination.mkdir()
    worker = sandbox(prepared, destination)
    command = ["prlimit","--as=4294967296","--fsize=67108864","--",*worker,
               "-m","core.t4_worker",candidate["branch"],*candidate["features"]]
    if overrides is not None:
        command += ["--model-overrides",json.dumps(overrides)]
    result = subprocess.run(command,check=True,text=True,capture_output=True,timeout=180,close_fds=True)
    produced = json.loads(result.stdout)
    predictions = produced.pop("predictions")
    labels, cutoffs, protocol, hashes = reference
    produced["metrics"] = evaluate(labels,predictions,cutoffs,produced["target"],protocol)
    produced["prediction_hash"] = digest(predictions)
    produced["model_hash"] = sha(destination / "model.cbm")
    produced["input_hashes"] = hashes
    write_json(destination / "metrics.json",produced)
    return produced, predictions


def paired_group(errors, prefix):
    changes = np.asarray(errors)
    rng = np.random.default_rng(201)
    samples = [float(np.mean(rng.choice(changes,len(changes),replace=True))) for _ in range(2000)]
    worst = np.argsort(np.abs(changes))[::-1][:5]
    return {"group":prefix,"n":len(changes),"mean_delta":float(np.mean(changes)),
            "median_delta":float(np.median(changes)), "improved":int(np.sum(changes < -1e-9)),
            "worsened":int(np.sum(changes > 1e-9)), "tied":int(np.sum(np.abs(changes)<=1e-9)),
            "paired_bootstrap_ci":np.quantile(samples,[.025,.975]).tolist(),
            "top_five_absolute_delta_share":float(np.abs(changes[worst]).sum()/max(1e-12,np.abs(changes).sum()))}


def paired(prepared, baseline, root, config):
    probe(prepared)
    root.mkdir(parents=True)
    reference=inputs(prepared,baseline)
    candidates=config["paired"]
    a,b=candidates
    if a["branch"] != b["branch"] or a["features"] + ["drop_raw_minimum_nights"] != b["features"]:
        raise ValueError("expected matched removal of the raw minimum-night field")
    matches=[]
    predictions=[]
    for c in candidates:
        result,pred=fit(prepared,root/c["id"],c,reference)
        matches.append({"id":c["id"],**result,
                        "matches_archived_prediction":result["prediction_hash"]==c["prediction_hash"]})
        predictions.append(dict(zip(index(pred),convert(index(pred).values(),result["target"],inverse=True),strict=True)))
    labels, cutoffs, _, _=reference
    groups={k:[] for k in ("overall","below_p50","p50_p90","p90_p99","p99_plus")}
    for id,y in labels:
        change=abs(predictions[1][id]-y)-abs(predictions[0][id]-y)
        groups["overall"].append(change)
        groups["below_p50" if y<cutoffs[0] else "p50_p90" if y<cutoffs[1] else "p90_p99" if y<cutoffs[2] else "p99_plus"].append(change)
    write_json(root/"paired.json",{"models":matches,"groups":[paired_group(v,k) for k,v in groups.items() if v]})


def tune_one(prepared, baseline, root, candidate, trials):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    output=root/candidate["id"]
    output.mkdir(exist_ok=True)
    reference=inputs(prepared,baseline)
    study=optuna.create_study(study_name=candidate["id"],directions=["minimize","minimize"],
            sampler=optuna.samplers.TPESampler(seed=410,n_startup_trials=4),
            storage=f"sqlite:///{output / 'study.sqlite'}",load_if_exists=True)

    def objective(trial):
        params={"iterations":trial.suggest_int("iterations",300,1800,step=100),
                "depth":trial.suggest_int("depth",4,8),
                "learning_rate":trial.suggest_float("learning_rate",.008,.12,log=True),
                "l2_leaf_reg":trial.suggest_float("l2_leaf_reg",1,35,log=True),
                "random_strength":trial.suggest_float("random_strength",0,5),
                "subsample":trial.suggest_float("subsample",.65,1.0)}
        try:
            r,_=fit(prepared,output/f"trial-{trial.number:02d}",candidate,reference,params)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as error:
            trial.set_user_attr("failure",str(getattr(error,"stderr","") or "")[-1200:])
            raise optuna.TrialPruned(type(error).__name__) from error
        m=r["metrics"]
        trial.set_user_attr("metrics",m)
        trial.set_user_attr("model_hash",r["model_hash"])
        return m["overall"]["mae"],m["groups"]["p90_p99"]["mae"]

    study.optimize(objective,n_trials=max(0,trials-len(study.trials)))
    rows=[{"number":t.number,"state":t.state.name,"params":t.params,"maes":t.values,**t.user_attrs}
          for t in study.trials]
    write_json(output/"summary.json",{"candidate":candidate,"trials":rows,"pareto":[t.number for t in study.best_trials]})
    print(candidate["id"],sum(t["state"]=="COMPLETE" for t in rows),len(rows),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("paired","tune"))
    for name in ("prepared","baseline","config","output"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    prepared,baseline,root=(p.resolve() for p in (args.prepared,args.baseline,args.output))
    config=read_json(args.config)
    if args.phase=="paired":
        paired(prepared,baseline,root,config)
        return
    probe(prepared)
    root.mkdir(parents=True,exist_ok=True)
    manifest=root/"frozen.json"
    run_config={"config":config,"sources":{p.name:sha(p) for p in (BASE/"core").glob("*.py")},
                "versions":sha(BASE/"uv.lock"),"inputs":inputs(prepared,baseline)[-1]}
    if manifest.exists() and read_json(manifest)!=run_config:
        raise ValueError("frozen study source, configuration, or dataset changed")
    write_json(manifest,run_config)
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(tune_one,prepared,baseline,root,c,config["trials_per_candidate"]) for c in config["candidates"]]
        for job in futures:
            job.result()


if __name__=="__main__":
    main()

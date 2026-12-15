"""Stage-report test evaluation, user-authorized 2026-12-15 10:02 CST; rerun 2026-12-15 11:52 CST after OOF final selection, replacing the earlier five-model test table with OOF top5 (final trial 17).
Refits frozen genomes/params on full train (deterministic seeds), predicts test once.
No test-based selection/tuning. Test is opened for stage report only;
after this it cannot serve as untouched final evaluation for these models.
"""
import csv, json, sys, time
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor

ROOT = Path.home() / "workspace/airbnb-autoresearch-prepared"
COPY = Path.home() / "workspace/airbnb-autoresearch-copy"
sys.path.insert(0, str(COPY))
sys.path.insert(0, str(ROOT / "external_features" / "scripts"))
from core.benchmark import read_csv
from core.exploration_worker import matrices
import ga_high_autonomy as ga

OUT = ROOT / "external_features" / "ga" / "test_stage_2026-12-15_final"
OUT.mkdir(parents=True, exist_ok=True)

def genome_by_name(name):
    for p in (ga.OUT / "indiv").glob("*.json"):
        d = json.loads(p.read_text())
        if d["genome"]["name"] == name:
            return d["genome"], d["metrics"]
    raise KeyError(name)

def main():
    t0 = time.time()
    D = ga.Data()  # train/valid cache
    te = read_csv(ROOT / "prepared" / "test_X.csv")
    tids = [r["id"] for r in te]
    with open(ROOT / "prepared" / "test_y.csv") as f:
        tym = {r["id"]: float(r["price"]) for r in csv.DictReader(f)}
    ty = np.array([tym[i] for i in tids])
    # base matrix for test (train-fitted transforms via matrices)
    _, base_tx, cat = matrices(D.tr, te, ga.OPS)
    base_tx = np.array(base_tx, dtype=object)
    assert list(cat) == list(D.cat), (cat, D.cat)
    # base t22 model refit -> test pred (blend component); verify vs known t22 test
    p = dict(ga.T22); p.update(loss_function="RMSE", random_seed=42,
                                thread_count=2, verbose=False,
                                allow_writing_files=False)
    m = CatBoostRegressor(**p)
    m.fit(D.base_x, np.log1p(D.y), cat_features=D.cat)
    base_pred_te = np.maximum(np.expm1(m.predict(base_tx, thread_count=2)), 0)
    base_metrics = ga.eval_all(ty, base_pred_te,
                               np.zeros(len(ty), bool))  # matched filled below
    print("BASE t22 test mae", base_metrics["all"]["mae"],
          "known 55.48940301263095 diff",
          base_metrics["all"]["mae"] - 55.48940301263095, flush=True)
    # swap eval side of D to test
    dte = ga.load_table(ROOT / "external_features" / "detailed_features_test.csv", tids)
    ate = ga.load_table(ROOT / "external_features" / "external_features_test.csv", tids)
    det_cols = [c for c in dte[0] if c != "id"]
    D.va = te
    D.base_vx = base_tx
    D.det_va = dte
    D.det_num_va = {c: ga.num_col(dte, c) for c in det_cols}
    D.area_va = {c: ga.num_col(ate, c) for c in ga.AREA_COLS}
    D.matched_va = D.det_num_va["detailed_matched"] > 0.5
    D.base_pred_va = base_pred_te
    print("test n", len(ty), "matched", int(D.matched_va.sum()), flush=True)

    # OOF top5 on the frozen g8_i12 genome; final selection by train OOF (trial 17),
    # test is reported only and must not be used to re-pick the model.
    ga_res = json.loads((ga.OUT / "ga_results.json").read_text())
    g8, _ = genome_by_name("g8_i12")
    jobs = []
    for ent in ga_res["top5_oof"]:
        jobs.append((f"inner_trial{ent['trial']}", g8, ent["params"],
                      ent["valid_metrics"], ent["oof_metrics"]))
    results = {"authorized": "2026-12-15 11:52 CST user: after OOF, rerun test replacing earlier five-model results; final by OOF",
               "note": "test opened; stage report only; not untouched final eval afterwards; no test-based selection/tuning; final_trial selected by train OOF before this test run",
               "final_trial": ga_res["final_trial"],
               "base_t22_test_check": ga.eval_all(ty, base_pred_te, D.matched_va),
               "models": {}}
    for label, genome, params, val, oof in jobs:
        ck = OUT / f"{label}.json"
        if ck.exists():
            results["models"][label] = json.loads(ck.read_text())
            print("SKIP done", label, flush=True); continue
        ts = time.time()
        pred, names = ga.fit_predict(D, genome, params,
                                     np.arange(len(D.y)), None, "valid")
        tm = ga.eval_all(ty, pred, D.matched_va)
        ent = {"genome": genome, "params": params, "validation": val, "oof": oof,
               "test": tm, "n_cols": len(names),
               "seconds": round(time.time() - ts, 1)}
        np.savez(OUT / f"{label}.npz", ids=np.array(tids), y=ty, pred=pred,
                 matched=D.matched_va)
        ck.write_text(json.dumps(ent, indent=1))
        results["models"][label] = ent
        print(label, "test", round(tm["all"]["mae"], 4),
              round(tm["p90_p99"]["mae"], 4), round(tm["all"]["rmse"], 2),
              round(tm["all"]["r2"], 4), ent["seconds"], "s", flush=True)
    results["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(results, indent=1))
    (ROOT / "test_stage_2026-12-15_results.json").write_text(json.dumps(results, indent=1))
    print("ALL DONE", results["seconds"], flush=True)

if __name__ == "__main__":
    main()

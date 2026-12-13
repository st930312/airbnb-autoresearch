"""Stage archive copy (2026-12-13). Paths are environment-overridable:
AIRBNB_REPO (checkout with core/), AIRBNB_PREPARED (prepared/ dir),
AIRBNB_WORK (parent of baseline/, runs-nosandbox/, OPTUNA_100_REPORT.md).
Defaults reproduce the original local layout under ~/workspace.
Requires the no-sandbox t4 shim (docs/no_sandbox_t4.patch) on machines where
unshare/bwrap is blocked; that is a protocol deviation, see REPRODUCE doc.
"""
"""Expanded Optuna tuning, Top 10 x 100 trials, serial, resumable (no-sandbox copy).

- Resumes the 8-trial studies in runs-nosandbox/optuna/ for G19-09, G20-03,
  G20-06, G10-09 (copied, not moved) and continues them to 100 trials total.
- Fresh candidates start at trial 0.
- Expanded space (copy only): iterations 300-3000 step 100, depth 4-10,
  lr 0.008-0.12 log, l2 1-35 log, random_strength 0-5, subsample 0.65-1.0,
  loss_function [RMSE, MAE], bootstrap_type [Bayesian, Bernoulli, MVS],
  grow_policy [SymmetricTree, Depthwise, Lossguide], boosting_type [Ordered, Plain].
  MAE loss is a protocol change vs fixed RMSE: flagged per-trial in summary
  (params.loss_function) and in the report; RMSE and MAE trials are ranked
  in separate tables.
  Dimension history (do NOT restart): trials 0-7 = original 6 dims; G19-09
  trial 8 = 9 dims (no boosting_type, run 2026-12-12 00:25 before the
  boosting_type follow-up); trials after that = 10 dims until the
  2026-12-12 conditional-space fix (user-approved): Bayesian trials then
  have no subsample param and Depthwise/Lossguide trials have no
  boosting_type param (effective Plain, in user_attrs.effective_params).
  Count dims per trial as len(params) in summary.json.
- Killed mid-fit (zombie RUNNING) trials are re-enqueued with their exact
  original params and marked FAIL; FAIL zombies do not count toward the
  100. PRUNED trials whose failure was a CatBoost invalid-combo error also
  do not count and are topped up; timeout-pruned trials DO count. So each
  candidate ends with 100 counted valid trials but more than 100 rows.
- Serial only: the no-sandbox shim's global /output symlink races between
  parallel fits. No pruner (timeout/CalledProcessError -> TrialPruned).
- Checkpoint: Optuna sqlite is written per trial; summary.json + report are
  rewritten after each candidate. Re-running this script resumes from sqlite.
- Validation only (fixed evaluator, overall MAE primary, P90-P99 secondary).
  1000 trials on the same validation set WILL adaptively overfit it: the
  report must say so prominently, with a paired bootstrap vs each parent.
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import os
sys.path.insert(0, os.environ.get("AIRBNB_REPO", "/home/hatch/workspace/airbnb-autoresearch-copy"))
from core.inner_loop import BASE, fit, inputs, read_json, write_json

PREPARED = Path(os.environ.get("AIRBNB_PREPARED", "/home/hatch/workspace/airbnb-autoresearch-prepared/prepared")).resolve()
WORK = Path(os.environ.get("AIRBNB_WORK", "/home/hatch/workspace/airbnb-autoresearch-prepared")).resolve()
BASELINE = (WORK / "baseline").resolve()
OLD_ROOT = (WORK / "runs-nosandbox/optuna").resolve()
ROOT = (WORK / "runs-nosandbox/optuna-100").resolve()
REPORT = WORK / "OPTUNA_100_REPORT.md"
COPY = Path(os.environ.get("AIRBNB_REPO", "/home/hatch/workspace/airbnb-autoresearch-copy"))
TARGET_TRIALS = int(__import__("os").environ.get("OPTUNA100_TARGET", "100"))
# Chunked foreground runs (user-approved 2026-12-12): background processes
# die within minutes when the VM is replaced, before a slow trial can even
# hit its 180 s timeout, so the watchdog runs this script in the foreground
# for a bounded chunk and exits cleanly; the next chunk resumes from sqlite.
CHUNK_SECS = int(__import__("os").environ.get("OPTUNA100_CHUNK_SECS", "0"))
DEADLINE = time.time() + CHUNK_SECS if CHUNK_SECS > 0 else None
ONLY = __import__("os").environ.get("OPTUNA100_ONLY", "")  # comma list of ids, or ""

# Warm start (user-approved 2026-12-13): top-10 RMSE-loss trials of the first
# four completed candidates converged (depth 8-10, iterations ~2400 median,
# lr ~0.029 median, subsample ~0.85, Bernoulli dominant, grow_policy only
# Depthwise/Lossguide, SymmetricTree never in top 40). Remaining candidates
# get 5 seed trials enqueued first: each completed candidate's best params
# plus the pooled-median config. Seeds count toward the 100. Search space
# unchanged. Flagged in report: remaining candidates are NOT pure-TPE
# comparable to the first four, and seeds were selected on validation.
WARM_CANDIDATES = {"G20-06+H1", "G20-06+H1+H2", "G19-02", "G20-04",
                   "G20-01", "G20-02"}
WARM_SEEDS = [
    ("best_G19-09_t124", {"bootstrap_type": "Bernoulli", "grow_policy": "Depthwise", "iterations": 1600, "depth": 8, "learning_rate": 0.025595482283338317, "l2_leaf_reg": 5.238904685362265, "random_strength": 0.25529189149723, "loss_function": "RMSE", "subsample": 0.9083945832507992}),
    ("best_G20-03_t35", {"bootstrap_type": "Bayesian", "grow_policy": "Depthwise", "iterations": 900, "depth": 8, "learning_rate": 0.06806103934041383, "l2_leaf_reg": 26.676519611601044, "random_strength": 0.3001905687416714, "loss_function": "RMSE"}),
    ("best_G20-06_t64", {"bootstrap_type": "Bernoulli", "grow_policy": "Lossguide", "iterations": 2700, "depth": 7, "learning_rate": 0.022512619797504324, "l2_leaf_reg": 3.2236350234852247, "random_strength": 1.5981479504360547, "loss_function": "RMSE", "subsample": 0.8583172442250361}),
    ("best_G10-09_t34", {"bootstrap_type": "MVS", "grow_policy": "Depthwise", "iterations": 2500, "depth": 9, "learning_rate": 0.03909260008789515, "l2_leaf_reg": 16.72274093615616, "random_strength": 1.6064836290479212, "loss_function": "RMSE", "subsample": 0.7284822657199206}),
    ("pooled_median_top40", {"bootstrap_type": "Bernoulli", "grow_policy": "Depthwise", "iterations": 2400, "depth": 9, "learning_rate": 0.0293, "l2_leaf_reg": 7.1371, "random_strength": 1.7053, "loss_function": "RMSE", "subsample": 0.8498}),
]

# Distinct B2 candidates. Replacements vs the task's draft list, recorded:
# - G20-06 appears twice in the draft (#3 Optuna t0 and #7 fixed) -> one entry.
# - E2-G03-12 / E2-G02-10 are feature-identical to G20-06 (verified in
#   ABLATION_TOP.md), so tuning them via the same fit() would duplicate the
#   G20-06 study exactly; they are NOT separate candidates here.
# - G19-08 / G16-08 (B1, 77 / 76 MAE) dropped per task note, replaced by
#   distinct B2 candidates G19-02, G20-04, G20-01, G20-02.
# - G20-06+H1+H2 joint (56.8083) added as a candidate.
CANDIDATES = [
    {"id": "G19-09", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_date_v1", "agent_cell_license_mix_v1", "agent_license_interaction_v1"], "resume_from": "G19-09", "prev_best": 55.9466},
    {"id": "G20-03", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "agent_recent_date_v1"], "resume_from": "G20-03", "prev_best": 55.9903},
    {"id": "G20-06", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "drop_raw_minimum_nights"], "resume_from": "G20-06", "prev_best": 56.0244},
    {"id": "G10-09", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_host_calendar_v1", "agent_room_property_type_v1"], "resume_from": "G10-09", "prev_best": 56.4544},
    {"id": "G20-06+H1", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "drop_raw_minimum_nights", "agent_bath_privacy_v1"], "resume_from": None, "prev_best": 56.7125},
    {"id": "G20-06+H1+H2", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1", "drop_raw_minimum_nights", "agent_bath_privacy_v1", "agent_operator_regime_v1"], "resume_from": None, "prev_best": 56.8083},
    {"id": "G19-02", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1"], "resume_from": None, "prev_best": 57.1379},
    {"id": "G20-04", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_stay_tier_v1", "agent_recent_date_v1", "agent_cell_license_mix_v1", "agent_license_interaction_v1"], "resume_from": None, "prev_best": 57.3324},
    {"id": "G20-01", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_recent_established_v1", "agent_cell_license_mix_v1"], "resume_from": None, "prev_best": 57.2639},
    {"id": "G20-02", "branch": "B2", "features": ["numeric_bedrooms", "rating_confidence", "agent_borough_stay_share_residual_v1", "agent_density_20_v1", "agent_extra_beds_v1", "agent_property_from_title_v1", "agent_review_age_cap_v1", "agent_stay_tier_v1", "agent_reviews_capacity_v1", "agent_cell_license_mix_v1"], "resume_from": None, "prev_best": 57.2939},
]


def tune_one_expanded(prepared, baseline, root, candidate, target):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    output = root / candidate["id"]
    output.mkdir(parents=True, exist_ok=True)
    if candidate.get("resume_from") and not (output / "study.sqlite").exists():
        src = OLD_ROOT / candidate["resume_from"]
        shutil.copytree(src, output, dirs_exist_ok=True)
        print(f"resumed {candidate['id']} from {src}", flush=True)
    reference = inputs(prepared, baseline)
    study = optuna.create_study(
        study_name=candidate["id"], directions=["minimize", "minimize"],
        sampler=optuna.samplers.TPESampler(seed=410, n_startup_trials=4),
        storage=f"sqlite:///{output / 'study.sqlite'}", load_if_exists=True)

    # Zombie RUNNING trials = process was killed mid-fit (e.g. VM replaced).
    # Their params were already suggested by TPE and may be a regional optimum,
    # so re-enqueue the exact same params, then mark the zombie FAIL.
    # FAIL zombies do not count toward the target (see n below).
    for t in list(study.trials):
        if t.state == optuna.trial.TrialState.RUNNING:
            print(f"{candidate['id']}: zombie RUNNING trial {t.number} "
                  f"params={t.params} -> enqueue rerun, mark FAIL", flush=True)
            study.enqueue_trial(t.params, user_attrs={"rerun_of_zombie": t.number})
            study._storage.set_trial_state_values(
                t._trial_id, optuna.trial.TrialState.FAIL)

    # Warm-start seeds (see WARM_SEEDS): enqueue once per candidate, labelled
    # in user_attrs so resumes never duplicate them. Enqueued WAITING trials
    # count toward the target in counted_trials() below.
    if candidate["id"] in WARM_CANDIDATES:
        existing = {t.user_attrs.get("warm_seed") for t in study.trials}
        for label, seed_params in WARM_SEEDS:
            if label not in existing:
                print(f"{candidate['id']}: enqueue warm seed {label}", flush=True)
                study.enqueue_trial(seed_params, user_attrs={"warm_seed": label})

    def objective(trial):
        # Conditional space (fixed 2026-12-12, user-approved): avoid CatBoost
        # invalid combos that wasted 17/54 trials before this fix --
        # Bayesian bootstrap rejects subsample; Ordered boosting rejects
        # nonsymmetric trees (Depthwise/Lossguide). Trials before the fix
        # have all 10 params; after it, Bayesian trials have no subsample
        # param and nonsymmetric trials have no boosting_type param
        # (effective boosting_type=Plain, recorded in user_attrs).
        bootstrap = trial.suggest_categorical(
            "bootstrap_type", ["Bayesian", "Bernoulli", "MVS"])
        grow = trial.suggest_categorical(
            "grow_policy", ["SymmetricTree", "Depthwise", "Lossguide"])
        params = {
            "iterations": trial.suggest_int("iterations", 300, 3000, step=100),
            "depth": trial.suggest_int("depth", 4, 10),
            "learning_rate": trial.suggest_float("learning_rate", .008, .12, log=True),
            "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1, 35, log=True),
            "random_strength": trial.suggest_float("random_strength", 0, 5),
            "loss_function": trial.suggest_categorical("loss_function", ["RMSE", "MAE"]),
            "bootstrap_type": bootstrap,
            "grow_policy": grow,
        }
        if bootstrap != "Bayesian":
            params["subsample"] = trial.suggest_float("subsample", .65, 1.0)
        if grow == "SymmetricTree":
            params["boosting_type"] = trial.suggest_categorical(
                "boosting_type", ["Ordered", "Plain"])
        else:
            params["boosting_type"] = "Plain"
        trial.set_user_attr("effective_params", params)
        try:
            r, _ = fit(prepared, output / f"trial-{trial.number:02d}", candidate, reference, params)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError) as error:
            trial.set_user_attr("failure", str(getattr(error, "stderr", "") or str(error))[-1200:])
            raise optuna.TrialPruned(type(error).__name__) from error
        m = r["metrics"]
        trial.set_user_attr("metrics", m)
        trial.set_user_attr("model_hash", r["model_hash"])
        trial.set_user_attr("loss_function", params["loss_function"])
        return m["overall"]["mae"], m["groups"]["p90_p99"]["mae"]

    # Count only valid evaluated / queued trials toward target.
    # Excluded: FAIL zombies (rerun enqueued above) and PRUNED trials whose
    # failure was a CatBoost invalid-combo error (17 such before the
    # conditional-space fix; user-approved 2026-12-12 to not count them and
    # top up to target valid trials). Timeout-pruned trials DO count:
    # that combo was valid, just too slow at 180 s.
    def counted_trials():
        n = 0
        for t in study.trials:
            if t.state == optuna.trial.TrialState.FAIL:
                continue
            if t.state == optuna.trial.TrialState.PRUNED:
                failure = str(t.user_attrs.get("failure", ""))
                if "CatBoostError" in failure:
                    continue
            n += 1
        return n

    while True:
        counted = counted_trials()
        n = max(0, target - counted)
        print(f"{candidate['id']}: {len(study.trials)} existing "
              f"({counted} counted valid, FAIL zombies + invalid-combo "
              f"PRUNED excluded), running {n} more to {target}", flush=True)
        if n == 0:
            break
        if DEADLINE is not None:
            remaining = DEADLINE - time.time()
            if remaining <= 0:
                print(f"CHUNK TIME UP {candidate['id']} counted={counted}/{target}",
                      flush=True)
                break
            # Optuna timeout stops after the current trial finishes, so a
            # slow trial still gets its full 180 s fit timeout.
            study.optimize(objective, n_trials=n, timeout=remaining)
            if counted_trials() < target:
                print(f"CHUNK DONE {candidate['id']} "
                      f"counted={counted_trials()}/{target}", flush=True)
                break
        else:
            study.optimize(objective, n_trials=n)
    rows = [{"number": t.number, "state": t.state.name, "params": t.params, "maes": t.values, **t.user_attrs}
            for t in study.trials]
    write_json(output / "summary.json",
               {"candidate": candidate, "trials": rows,
                "pareto": [t.number for t in study.best_trials],
                "expanded_space": True, "target_trials": target})
    complete = [r for r in rows if r["state"] == "COMPLETE"]
    best = min(complete, key=lambda r: r["maes"][0]) if complete else None
    print(f"DONE {candidate['id']} complete={len(complete)}/{len(rows)} "
          f"best={best['maes'] if best else None} trial={best['number'] if best else None}", flush=True)
    return best, rows



def _counted(rows):
    """Counted-valid trials in summary rows: exclude FAIL zombies and
    PRUNED invalid-combo (CatBoostError) trials; timeouts count."""
    n = 0
    for r in rows:
        if r["state"] == "FAIL":
            continue
        if r["state"] == "PRUNED" and "CatBoostError" in str(r.get("failure", "")):
            continue
        n += 1
    return n


def _sec(row):
    try:
        m = row["metrics"]["overall"]
        return f"{m['rmse']:.2f} / {m['r2']:.4f}"
    except Exception:
        return "- / -"

def update_report(results):
    lines = [
        "# Optuna 100 — expanded tuning, Top 10 (validation only)",
        "",
        "**WARNING — adaptive overfitting:** 1000 counted valid trials on the same 3,111-row validation set WILL adaptively overfit it. A 100-trial best is NOT a proven improvement over its parent without a paired bootstrap vs that parent, and it must not be cited as a generalisation gain. Q16 target 41.12; best before this run 55.9466 (G19-09 t7).",
        "",
        "**Method:** no-sandbox run (user-approved 2026-12-11), copy repo only, serial fits (1.5 shared CPUs, /output symlink race). Resumed 8-trial studies for G19-09/G20-03/G20-06/G10-09; fresh for the rest. TPE seed 410, n_startup 4, no pruner, 180 s fit timeout (timeout -> TrialPruned, recorded, and counts toward the 100). Expanded space: iterations 300-3000, depth 4-10, lr 0.008-0.12 log, l2 1-35 log, random_strength 0-5, subsample 0.65-1.0, loss_function [RMSE, MAE], bootstrap_type [Bayesian, Bernoulli, MVS], grow_policy [SymmetricTree, Depthwise, Lossguide], boosting_type [Ordered, Plain].",
        "**Counting (user-approved 2026-12-12):** each candidate runs to 100 counted valid trials. Trials killed mid-fit (zombie RUNNING, e.g. VM replaced) are re-enqueued with their exact original params and marked FAIL; FAIL zombies do not count. PRUNED trials whose failure was a CatBoost invalid-combo error (17 in G19-09 before the fix) do not count and are topped up. The trials column below is counted valid / total rows, so total can exceed 100.",
        "**Warm start (user-approved 2026-12-13):** after the first four candidates completed, their top-10 RMSE-loss trials had converged (depth 8-10, iterations ~2400 median, lr ~0.029, subsample ~0.85, Bernoulli dominant, grow_policy only Depthwise/Lossguide). The remaining six candidates (G20-06+H1 onward) each get 5 seed trials enqueued first — the four completed candidates' best params plus the pooled-median config — counted toward their 100, search space unchanged. They are therefore NOT pure-TPE comparable to the first four, and the seeds were selected on validation, adding to adaptive overfitting.",
        "**MAE loss is a protocol change** vs fixed RMSE CatBoost: MAE-loss trials are flagged and ranked separately below; do not mix them into the RMSE ranking.",
        "**Dimension history:** trials 0-7 = 6 dims (original inner loop); G19-09 trial 8 = 9 dims (loss/bootstrap/grow_policy added, no boosting_type); later trials = 10 dims (boosting_type [Ordered, Plain] added 2026-12-12, existing trials NOT restarted) until the conditional-space fix later on 2026-12-12 (user-approved, to stop wasting trials on invalid combos: Bayesian bootstrap rejects subsample, Ordered boosting rejects Depthwise/Lossguide). After the fix, Bayesian trials have no subsample param and Depthwise/Lossguide trials have no boosting_type param (effective boosting_type=Plain, recorded in user_attrs.effective_params), so len(params) is 8-10 depending on the branch taken.",
        "",
        "Replacements (recorded): G20-06 counted once (draft listed it twice); E2-G03-12/E2-G02-10 dropped as separate candidates — feature-identical to G20-06, tuning them would duplicate that study; B1 G19-08/G16-08 (77/76 MAE) dropped, replaced by distinct B2 G19-02/G20-04/G20-01/G20-02 and G20-06+H1+H2.",
        "",
        "Secondary metrics (RMSE, R2) are recorded for every trial in summary.json (metrics.overall.rmse / .r2) and in each trial-*/metrics.json; the best-trial table below lists them for the best overall trial of each candidate. User request 2026-12-12: always report RMSE and R2 alongside MAE.",
        "",
        "| candidate | trials (counted valid / total) | best overall (RMSE-loss) | best overall (MAE-loss) | best P90-P99 | RMSE / R2 of best RMSE-loss trial | prev 8-trial best |",
        "|---|---|---|---|---|---|---|",
    ]
    for c, best_rmse, best_mae, best_high, n, prev, *rest in results:
        sec = rest[0] if rest else "- / -"
        lines.append(f"| {c} | {n} | {best_rmse} | {best_mae} | {best_high} | {sec} | {prev} |")
    lines.append("")
    lines.append(f"Updated: {time.strftime('%Y-%m-%d %H:%M %Z', time.localtime())}. Output: runs-nosandbox/optuna-100/.")
    REPORT.write_text("\n".join(lines) + "\n")


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    cands = [c for c in CANDIDATES if not ONLY or c["id"] in ONLY.split(",")]
    results = []
    # On resume, rebuild results from existing summary.json files
    for c in cands:
        s = ROOT / c["id"] / "summary.json"
        if s.exists():
            d = read_json(s)
            comp = [r for r in d["trials"] if r["state"] == "COMPLETE"]
            if comp:
                rmse = [r for r in comp if r["params"].get("loss_function", "RMSE") == "RMSE"]
                mae = [r for r in comp if r["params"].get("loss_function") == "MAE"]
                _br = min(rmse, key=lambda r: r["maes"][0]) if rmse else None
                results.append((c["id"],
                                _br["maes"] if _br else "-",
                                min(mae, key=lambda r: r["maes"][0])["maes"] if mae else "-",
                                min(comp, key=lambda r: r["maes"][1])["maes"],
                                f"{_counted(d['trials'])} / {len(d['trials'])}", c["prev_best"], _sec(_br) if _br else "- / -"))
    update_report(results)
    for c in cands:
        best, rows = tune_one_expanded(PREPARED, BASELINE, ROOT, c, TARGET_TRIALS)
        comp = [r for r in rows if r["state"] == "COMPLETE"]
        rmse = [r for r in comp if r["params"].get("loss_function", "RMSE") == "RMSE"]
        mae = [r for r in comp if r["params"].get("loss_function") == "MAE"]
        results = [tuple(r) for r in results if r[0] != c["id"]]
        _br = min(rmse, key=lambda r: r["maes"][0]) if rmse else None
        results.append((c["id"],
                        _br["maes"] if _br else "-",
                        min(mae, key=lambda r: r["maes"][0])["maes"] if mae else "-",
                        min(comp, key=lambda r: r["maes"][1])["maes"] if comp else "-",
                        f"{_counted(rows)} / {len(rows)}", c["prev_best"], _sec(_br) if _br else "- / -"))
        update_report(results)
        if DEADLINE is not None and time.time() >= DEADLINE:
            print("CHUNK EXIT (deadline reached, resume next chunk)", flush=True)
            return
    # ALL DONE only when every candidate reached the counted-valid target;
    # a chunked exit above must never be mistaken for completion.
    done = all(_counted(read_json(ROOT / c["id"] / "summary.json")["trials"])
               >= TARGET_TRIALS
               for c in cands if (ROOT / c["id"] / "summary.json").exists())
    print("ALL DONE" if done and len(results) == len(cands)
          else "NOT DONE (chunk or partial run)", flush=True)


if __name__ == "__main__":
    main()

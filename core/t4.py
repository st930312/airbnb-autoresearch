"""Trusted G1 preflight and one bounded T4 batch."""
import argparse
import json
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from core.benchmark import read_csv
from core.data import sha
from core.evaluate import digest, evaluate, thresholds
from core.storage import Archive
from core.t4_worker import T4_FEATURES

BASE = Path(__file__).resolve().parents[1]
PROBE = """
import os
import os, socket, sys
from pathlib import Path
assert os.listdir('/input') and sorted(os.listdir('/input')) == ['train.csv', 'valid_X.csv']
for f in ('train.csv', 'valid_X.csv'):
    with open('/input/' + f) as source:
        assert source.read(2)
for f in sys.argv[1:]:
    try:
        with open(f):
            pass
    except (PermissionError, FileNotFoundError):
        continue
    raise AssertionError(f'forbidden input readable: {f}')
assert set(os.environ) <= {'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'LC_CTYPE', 'PWD'}
for address in [('1.1.1.1', 443), ('127.0.0.1', 443)]:
    with socket.socket() as conn:
        conn.settimeout(2)
        assert conn.connect_ex(address) != 0
assert sorted(os.listdir('/')) == ['dev', 'input', 'lib', 'lib64', 'opt', 'output', 'proc', 'project', 'tmp', 'usr']
print('train/valid_X readable; raw/test/valid_y/host paths denied; network unavailable; environment allowlisted')
"""


def sandbox(prepared, output):
    python = Path(sys.executable).resolve()
    runtime = python.parent.parent
    command = [
        "unshare", "-Urn", "bwrap", "--unshare-pid", "--die-with-parent", "--new-session",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind-try", "/lib", "/lib",
        "--ro-bind-try", "/lib64", "/lib64",
        "--ro-bind", str(runtime), str(runtime),
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--ro-bind", str(BASE / ".venv"), "/project/.venv",
        "--ro-bind", str(BASE / "core"), "/project/core",
        "--ro-bind", str(BASE / "configs"), "/project/configs",
        "--ro-bind", str(prepared / "train.csv"), "/input/train.csv",
        "--ro-bind", str(prepared / "valid_X.csv"), "/input/valid_X.csv",
        "--bind", str(output), "/output", "--chdir", "/project", "--clearenv",
    ]
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        command.extend(("--setenv", name, "2"))
    return command + ["/project/.venv/bin/python"]


def probe(prepared):
    with tempfile.TemporaryDirectory() as scratch:
        command = sandbox(prepared, Path(scratch))
        protected = [prepared / file for file in ("test_X.csv", "test_y.csv", "valid_y.csv")]
        protected += [prepared.parent / "raw.csv", prepared.parent / "split.csv"]
        forbidden = [str(path) for path in protected]
        forbidden.extend(f"/input/{name}" for name in ("raw.csv", "valid_y.csv", "test_X.csv", "test_y.csv"))
        result = subprocess.run(command + ["-c", PROBE, *forbidden], capture_output=True,
                                text=True, check=True, timeout=15, close_fds=True)
        return result.stdout.strip()


def run(prepared, root, baseline, candidates=None):
    evidence = probe(prepared)
    root.mkdir()
    (root / "isolation.txt").write_text(evidence + "\n")
    baseline_by_branch = {branch: json.loads((baseline / f"{branch}-run1/metrics.json").read_text())
                          for branch in ("B1", "B2")}
    paths = {key: prepared / f"{key}.csv" for key in ("train", "valid_X", "valid_y")}
    data = {key: sha(path) for key, path in paths.items()}
    if any(data != ref["input_hashes"] for ref in baseline_by_branch.values()):
        raise ValueError("baseline train/validation fingerprint mismatch")
    train = read_csv(paths["train"])
    valid = read_csv(paths["valid_y"])
    labels = [(row["id"], float(row["price"])) for row in valid]
    cutoffs = thresholds(float(row["price"]) for row in train)
    protocol = json.loads((BASE / "configs/protocol.json").read_text())
    archive = Archive(root / "archive.sqlite")
    context = {"data": data, "lock": sha(BASE / "uv.lock"),
               "worker": sha(BASE / "core/t4_worker.py"),
               "agent_features": sha(BASE / "core/agent_features.py"),
               "agent_context": sha(BASE / "core/agent_context.py"), "environment": platform.platform(),
               "agent_exploration": sha(BASE / "core/agent_exploration.py"),
               "agent_continuation": sha(BASE / "core/agent_continuation.py"),
               "agent_expansion": sha(BASE / "core/agent_expansion.py"),
               "protocol": digest({"protocol": protocol, "cutoffs": cutoffs})}
    start = time.monotonic()
    order = candidates if candidates is not None else [
        (branch, (feature,)) for feature in T4_FEATURES for branch in ("B1", "B2")]
    if not 1 <= len(order) <= 6 or len(set(order)) != len(order):
        raise ValueError("invalid candidate batch")
    result_rows = []

    for i, (branch, features) in enumerate(order):
        feature = "+".join(features)
        trial = f"{branch}-{feature}"
        if len(trial.encode("utf-8")) > 200:
            trial = f"{branch}-{digest(features)[:24]}"
        remaining = 600 - (time.monotonic() - start)
        if remaining <= 0 or i >= 6:
            raise RuntimeError("T4 budget exhausted")
        destination = root / trial
        destination.mkdir()
        attempt = {"branch": branch, "feature": feature, "parent": f"{branch}-run1"}
        archive.emit(trial, "running", attempt)
        launch = time.monotonic()
        try:
            worker = sandbox(prepared, destination)
            result = subprocess.run(
                ["prlimit", "--as=4294967296", "--fsize=67108864", "--", *worker,
                 "-m", "core.t4_worker", branch, *features],
                check=True, text=True, capture_output=True, timeout=min(120, remaining), close_fds=True)
            produced = json.loads(result.stdout)
            predictions = produced.pop("predictions")
            ref = baseline_by_branch[branch]
            if (produced["config"] != ref["config"] or produced["effective_config"] != ref["effective_config"]
                    or produced["catboost"] != ref["catboost"]):
                raise ValueError("candidate model settings differ from T3")
            metrics = evaluate(labels, predictions, cutoffs, produced["target"], protocol)
            if metrics["protocol_hash"] != ref["metrics"]["protocol_hash"]:
                raise ValueError("baseline evaluator fingerprint mismatch")
            record = {**attempt, **produced, "metrics": metrics,
                      "elapsed_seconds": time.monotonic() - launch,
                      "model_hash": sha(destination / "model.cbm"),
                      "prediction_hash": digest(predictions)}
            record["delta_overall_mae"] = metrics["overall"]["mae"] - ref["metrics"]["overall"]["mae"]
            record["delta_high_mae"] = metrics["groups"]["p90_p99"]["mae"] - ref["metrics"]["groups"]["p90_p99"]["mae"]
            (destination / "metrics.json").write_text(json.dumps(record, indent=2) + "\n")
            status = "completed"
            result_rows.append({"trial": trial, **record})
        except Exception as error:
            record = {**attempt, "error": type(error).__name__,
                      "stderr": (getattr(error, "stderr", "") or "")[-1500:]}
            status = "timeout" if isinstance(error, subprocess.TimeoutExpired) else "failed"
            result_rows.append({"trial": trial, "status": status, **record})
        archive.emit(trial, status, record,
                     state={"attempted": i + 1, "remaining": [list(pair) for pair in order[i + 1:]]})
        archive.checkpoint(root / "checkpoints", f"trial-{i + 1}", context=context)
        print(trial, status, record.get("delta_overall_mae"), record.get("delta_high_mae"), flush=True)
    (root / "summary.json").write_text(json.dumps(result_rows, indent=2) + "\n")
    archive.db.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared", type=Path)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--baseline", type=Path)
    args = cli.parse_args()
    prepared = args.prepared.resolve()
    if args.output is None:
        print(probe(prepared))
    elif args.baseline is None:
        cli.error("--baseline is required with --output")
    else:
        run(prepared, args.output.resolve(), args.baseline.resolve())

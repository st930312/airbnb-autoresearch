"""Run the bounded synthetic lifecycle and emit a restorable checkpoint."""
import argparse
import json
import platform
import shutil
import sys
from pathlib import Path

from core.data import sha
from core.evaluate import convert, digest, evaluate, thresholds
from core.pipeline import fit_transform
from core.registry import Registry, cache_key
from core.runner import Budget, dispatch
from core.storage import Archive, verify


def smoke(root):
    root.mkdir(parents=True)
    config = Path(__file__).resolve().parents[1] / "configs" / "protocol.json"
    protocol = json.loads(config.read_text())
    train = {"t1": {"rooms": 1}, "t2": {"rooms": 2}}
    train_y = {"t1": 0, "t2": 100}
    valid = {f"v{i}": {"rooms": i} for i in range(4)}
    labels = list(zip(valid, (20, 50, 95, 99), strict=True))
    genome = {"schema_version": 1, "target": {"type": "log1p", "params": {}}, "operators": []}
    _, valid_features, _ = fit_transform(Registry().resolve(genome, {"rooms"}), train, train_y, valid)
    cutoffs = thresholds(train_y.values())
    context = {"protocol": digest({"protocol": protocol, "cutoffs": cutoffs}),
               "data": digest([train, train_y, valid, labels]),
               "environment": digest([sys.version, platform.system(), platform.machine()])}
    key = cache_key(genome=genome, code_hashes=[], model={"name": "synthetic-predictor"},
                    protocol=context["protocol"], data=context["data"], split=digest([list(train), list(valid)]),
                    environment=context["environment"], seed=42, stage="smoke", fold="holdout")
    # The child produces fixed transformed prices. The parent owns labels.
    output = root / "predictions.json"
    predictions = list(zip(valid_features, convert([22, 54, 90, 101], "log1p"), strict=True))
    command = [sys.executable, "-c",
               "import sys; from pathlib import Path; Path(sys.argv[1]).write_text(sys.argv[2])",
               str(output.resolve()), json.dumps(predictions)]

    def collect():
        return evaluate(labels, json.loads(output.read_text()), cutoffs, "log1p", protocol)

    archive = Archive(root / "live.sqlite")
    budget = Budget(1, 5, 30, 1, 1, 256 * 1024**2, 10 * 1024**2, {"smoke": 1})
    result = dispatch(archive, budget, "trial-1", key, "smoke", command,
                      collect, root, metadata={"genome": genome, "seed": 42, **context})
    metrics = root / "metrics.json"
    metrics.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    archive.emit("run", "checkpoint_ready", {}, state={"seed": 42, "queue": [],
                                                       "search_state": {}, "attempts": 1})
    checkpoint = archive.checkpoint(root, "checkpoint", context=context, artifacts=(metrics,))
    verify(checkpoint, context)
    archive.db.close()
    shutil.copyfile(checkpoint / "archive.sqlite", root / "restored.sqlite")
    restored = Archive(root / "restored.sqlite")
    state = restored.reconcile()
    assert state["attempts"] == 1
    assert dispatch(restored, budget, "trial-2", key, "smoke", ["never-run"], collect, root) == result
    restored.db.close()
    return {"checkpoint_sha256": sha(checkpoint / "archive.sqlite"), "restore": "cache hit",
            "protocol_hash": context["protocol"], "trials": 1, "metrics": result}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    print(json.dumps(smoke(cli.parse_args().output), indent=2))

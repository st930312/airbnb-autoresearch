"""Execute frozen, reviewed proposals and retain their evidence and lineage."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from core.agent_features import OPERATORS
from core.t4 import run
from core.t4_worker import FORMAL_FEATURES, PROJECTIONS


def batch(prepared, baseline, root, manifest):
    entries = json.loads(manifest.read_text())
    if not 1 <= len(entries) <= 20:
        raise ValueError("a generation requires 1–20 reviewed proposals")
    seen = set()
    for entry in entries:
        for field in ("agent", "evidence", "hypothesis", "parent", "branch", "features"):
            if not entry[field]:
                raise ValueError(f"missing proposal field {field}")
        features = entry["features"]
        key = entry["branch"], tuple(sorted(features))
        if (entry["branch"] not in {"B1", "B2"} or key in seen
                or len(features) != len(set(features))
                or not set(features) <= set(FORMAL_FEATURES) | OPERATORS.keys() | PROJECTIONS.keys()):
            raise ValueError("invalid or duplicate candidate")
        seen.add(key)
    root.mkdir()
    (root / "proposals.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    outputs = [root / f"trial-{i:02d}" for i in range(1, len(entries) + 1)]
    with ProcessPoolExecutor(max_workers=min(4, len(entries))) as pool:
        jobs = [pool.submit(run, prepared, path, baseline, [(entry["branch"], tuple(entry["features"]))])
                for entry, path in zip(entries, outputs, strict=True)]
        for job in jobs:
            job.result()
    merged = [{**entry, "result": json.loads((path / "summary.json").read_text())[0]}
              for entry, path in zip(entries, outputs, strict=True)]
    (root / "summary.json").write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("prepared", "baseline", "output", "proposals"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    batch(args.prepared.resolve(), args.baseline.resolve(), args.output.resolve(), args.proposals.resolve())

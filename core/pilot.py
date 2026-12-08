"""Bounded two-round pilot using the trusted T4 evaluator and sandbox."""
import argparse
from pathlib import Path

from core.t4 import run
from core.t4_worker import FEATURES

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", action="append", required=True,
                        help="B1:feature+feature or B2:feature+feature")
    args = parser.parse_args()
    candidates = []
    for value in args.candidate:
        branch, _, names = value.partition(":")
        features = names.split("+")
        if branch not in {"B1", "B2"} or len(features) not in {2, 3} or len(set(features)) != len(features):
            parser.error(f"invalid candidate: {value}")
        if not set(features) <= set(FEATURES):
            parser.error("unknown feature")
        candidates.append((branch, tuple(name for name in FEATURES if name in features)))
    if len(candidates) > 2 or len(set(candidates)) != len(candidates):
        parser.error("pilot round permits at most two unique candidates")
    run(args.prepared.resolve(), args.output.resolve(), args.baseline.resolve(), candidates)

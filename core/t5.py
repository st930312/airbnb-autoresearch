"""Bounded Beam/GA over versioned deterministic feature operators."""
import argparse
import json
from pathlib import Path

from core.evaluate import digest
from core.pareto import crowding, fronts
from core.t4 import BASE, run
from core.t4_worker import FEATURES, T4_FEATURES

PLAN = json.loads((BASE / "configs/t5_search.json").read_text())


def genome(branch, features):
    return branch, tuple(name for name in FEATURES if name in features)


def objectives(row):
    m = row["metrics"]
    return m["overall"]["mae"], m["groups"]["p90_p99"]["mae"]


def ordered_keys(points):
    return [key for front in fronts(points)
            for key in crowding({key: points[key] for key in front})]


def select(points):
    order = ordered_keys(points)
    chosen = []
    for branch in ("B1", "B2"):
        chosen.append(min((key for key in points if key[0] == branch),
                          key=lambda key: (points[key][branch == "B1"], key)))
    for key in order:
        if key not in chosen:
            chosen.append(key)
    return chosen


def candidates_for(beam, known, size, generation):
    proposals = {}
    for branch, features in beam:
        for name in FEATURES[len(T4_FEATURES):]:
            if name not in features:
                key = genome(branch, (*features, name))
                proposals.setdefault(key, ("mutation_add", [(branch, features)]))
    if generation == 2:
        for first in beam:
            for second in beam:
                if first == second or first[0] != second[0]:
                    continue
                key = genome(first[0], (*first[1], *second[1]))
                if key not in {first, second}:
                    proposals[key] = ("crossover_union", [first, second])
        for branch, features in beam:
            for removed in features:
                key = genome(branch, tuple(name for name in features if name != removed))
                proposals.setdefault(key, ("mutation_remove", [(branch, features)]))

    selected = []
    for key, (kind, parents) in proposals.items():
        tokens = set(key[1])
        if key in known or not tokens or len(tokens) > PLAN["max_features"]:
            continue
        if {"stay_bands", "minimum_nights_30"} <= tokens:
            continue
        selected.append({"key": key, "operation": kind, "parents": parents})

    # Round-robin by branch, prioritizing crossover on the second generation.
    queues = {branch: sorted((p for p in selected if p["key"][0] == branch),
                             key=lambda p: p["operation"] != "crossover_union")
              for branch in ("B1", "B2")}
    result = []
    while any(queues.values()) and len(result) < size:
        for queue in queues.values():
            if queue and len(result) < size:
                result.append(queue.pop(0))
    return result


def shortlist(points):
    ordered = ordered_keys({key: value for key, value in points.items() if key[1]})
    selected = ordered[:PLAN["shortlist_pareto"]]
    output = [{"key": key, "role": "pareto_order"} for key in selected]
    for branch in ("B1", "B2"):
        others = [key for key in ordered if key[0] == branch and key not in selected]
        if not others:
            continue
        key = max(others, key=lambda x: (min(
            len(set(x[1]) ^ set(y[1])) for y in selected if y[0] == branch
        ), -ordered.index(x)))
        output.append({"key": key, "role": "wild_card", "reason": "within-branch operator diversity"})
    ranking = {key: i + 1 for i, front in enumerate(fronts(points)) for key in front}
    return [{**entry, "overall_mae": points[entry["key"]][0], "high_mae": points[entry["key"]][1],
             "pareto_front": ranking[entry["key"]]} for entry in output]


def search(prepared, base, previous, root):
    root.mkdir()
    points = {(branch, ()): objectives(json.loads((base / f"{branch}-run1/metrics.json").read_text()))
              for branch in ("B1", "B2")}
    for directory in previous:
        for row in json.loads((directory / "summary.json").read_text()):
            if "metrics" in row:
                points[genome(row["branch"], row["feature"].split("+"))] = objectives(row)
    known = set(points)
    log = []
    for generation, size in enumerate(PLAN["batch_sizes"], 1):
        candidates = candidates_for(select(points)[:4], known, size, generation)
        if not candidates:
            break
        keys = [entry["key"] for entry in candidates]
        baseline_best = [min(value[i] for value in points.values()) for i in range(2)]
        batch = root / f"generation-{generation}"
        run(prepared, batch, base, keys)
        rows = json.loads((batch / "summary.json").read_text())
        for row, entry in zip(rows, candidates, strict=True):
            key = entry["key"]
            known.add(key)
            if "metrics" in row:
                points[key] = objectives(row)
            log.append({"generation": generation, **entry, "trial": row["trial"],
                        "status": row.get("status", "completed")})
        gain = max(baseline_best[i] - min(value[i] for value in points.values()) for i in range(2))
        (root / "search-state.json").write_text(json.dumps({
            "plan_hash": digest(PLAN), "trials": log, "shortlist": shortlist(points),
            "archive": [{"key": key, "objectives": value} for key, value in points.items()],
            "latest_best_gain": gain,
        }, indent=2) + "\n")
        if gain < PLAN["stall_min_gain_usd"]:
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepared", "baseline", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--previous", type=Path, action="append", required=True)
    args = parser.parse_args()
    search(args.prepared.resolve(), args.baseline.resolve(), args.previous, args.output.resolve())

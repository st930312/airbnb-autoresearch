"""Resumable generation controller for fixed CatBoost feature search."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import itertools
import json
import random
from pathlib import Path

from core.data import sha
from core.pareto import fronts, crowding
from core.t4 import BASE, run
from core.t4_worker import FORMAL_FEATURES
from core.t5 import objectives

BRANCHES = ("B1", "B2")
MIN_GENERATIONS, MAX_GENERATIONS = 8, 12
SLOTS, WORKERS = 20, 4
FAMILIES = (
    {"minimum_nights_30", "stay_bands", "minimum_nights_log"},
    {"review_support", "rating_confidence", "recent_review_share"},
)
REFERENCE = (100.0, 400.0)


def key(branch, items):
    return branch, tuple(sorted(set(items)))


def valid(items):
    return 1 <= len(items) <= 5 and all(len(group & set(items)) <= 2 for group in FAMILIES)


def ranked(points):
    return [member for front in fronts(points)
            for member in crowding({member: points[member] for member in front})]


def population(points, branch):
    subset = {k: v for k, v in points.items() if k[0] == branch}
    anchors = [min(subset, key=lambda k: (subset[k][i], k)) for i in (0, 1)]
    return list(dict.fromkeys([*anchors, *ranked(subset)]))[:5]


def propose(points, seen, generation, exploratory):
    randomizer = random.Random(4200 + generation)
    chosen = []
    operations = ("add", "drop", "swap", "crossover")
    for branch in BRANCHES:
        beam = population(points, branch)
        pools = {name: [] for name in operations}
        for parent in beam:
            features = set(parent[1])
            for feature in FORMAL_FEATURES:
                if feature in features:
                    continue
                pools["add"].append((key(branch, features | {feature}), [parent]))
                for old in features:
                    pools["swap"].append((key(branch, (features - {old}) | {feature}), [parent]))
            for old in features:
                pools["drop"].append((key(branch, features - {old}), [parent]))
        for a, b in itertools.combinations(beam, 2):
            for operator in (set.union, set.intersection, set.symmetric_difference):
                pools["crossover"].append((key(branch, operator(set(a[1]), set(b[1]))), [a, b]))
        for pool in pools.values():
            pool.sort()
            randomizer.shuffle(pool)
        fallback = [key(branch, items) for size in range(1, 5)
                    for items in itertools.combinations(FORMAL_FEATURES, size) if valid(items)]
        randomizer.shuffle(fallback)
        if exploratory:
            fallback.sort(key=lambda child: -min(len(set(child[1]) ^ set(parent[1])) for parent in beam))
        for slot in range(SLOTS // 2):
            turn = operations[slot % len(operations)]
            move = None
            for operation in (() if slot >= 8 else (turn, *(op for op in operations if op != turn))):
                while pools[operation]:
                    child, parents = pools[operation].pop()
                    if child not in seen and child not in parents and valid(child[1]):
                        move = (child, operation, parents)
                        break
                if move:
                    break
            if not move:
                child = next(candidate for candidate in fallback if candidate not in seen)
                move = (child, "explore", [])
            seen.add(move[0])
            chosen.append(move)
    return chosen


def hypervolume(points):
    area, last = 0.0, REFERENCE[1]
    for x, y in sorted(set(points.values())):
        if x < REFERENCE[0] and y < last:
            area += (REFERENCE[0] - x) * (last - y)
            last = y
    return area


def shortlist(points):
    eligible = {k: v for k, v in points.items() if k[1]}
    layers = {k: i + 1 for i, front in enumerate(fronts(eligible)) for k in front}
    order = ranked(eligible)
    selected = order[:8]
    roles = ["pareto"] * len(selected)
    for branch in BRANCHES:
        alternatives = [k for k in order if k[0] == branch and k not in selected]
        if alternatives:
            chosen = max(alternatives, key=lambda k: (
                min((len(set(k[1]) ^ set(y[1])) for y in selected if y[0] == branch), default=0),
                -order.index(k)))
            selected.append(chosen)
            roles.append("wild_card")
    return [{"key": k, "overall_mae": eligible[k][0], "high_mae": eligible[k][1],
             "front": layers[k], "role": role} for k, role in zip(selected, roles, strict=True)]


def write(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def load_seed(baseline, previous):
    points = {(b, ()): objectives(json.loads((baseline / f"{b}-run1/metrics.json").read_text()))
              for b in BRANCHES}
    for directory in previous:
        for row in json.loads((directory / "summary.json").read_text()):
            if "metrics" in row:
                points[key(row["branch"], row["feature"].split("+"))] = objectives(row)
    return points


def train_batch(prepared, directory, baseline, candidates):
    import os
    os.environ["AIRBNB_FORMAL_SEARCH"] = "1"
    run(prepared, directory, baseline, candidates)


def search(prepared, baseline, previous, root, upto):
    root.mkdir(exist_ok=True)
    points = load_seed(baseline, previous)
    seen = set(points)
    state = []
    stall = 0
    recovered = False
    context = {str(path.relative_to(BASE)): sha(path) for path in (
        BASE / "core/formal_search.py", BASE / "core/t4.py", BASE / "core/t4_worker.py",
        BASE / "configs/protocol.json", BASE / "configs/catboost_fixed.json", BASE / "uv.lock")}
    context["data_manifest"] = sha(prepared / "manifest.json")
    context["seed_points"] = [[member, points[member]] for member in sorted(points)]
    context = json.loads(json.dumps(context))
    fingerprint = root / "context.json"
    if fingerprint.exists() and json.loads(fingerprint.read_text()) != context:
        raise ValueError("search source or data fingerprint changed")
    write(fingerprint, context)
    for generation in range(1, upto + 1):
        folder = root / f"generation-{generation:02d}"
        folder.mkdir(exist_ok=True)
        plan_file = folder / "plan.json"
        if plan_file.exists():
            moves = [(key(*k), operation, parents)
                     for k, operation, parents in json.loads(plan_file.read_text())]
            seen.update(move[0] for move in moves)
        else:
            moves = propose(points, seen, generation, stall >= 3)
            write(plan_file, moves)
        before = hypervolume(points)
        with ProcessPoolExecutor(max_workers=WORKERS) as pool:
            jobs = []
            batches = []
            for worker in range(WORKERS):
                path = folder / f"worker-{worker}"
                summary = path / "summary.json"
                batches.append(summary)
                if not summary.exists():
                    if path.exists():
                        suffix = sum(1 for _ in folder.glob(f"worker-{worker}-interrupted-*"))
                        path.rename(folder / f"worker-{worker}-interrupted-{suffix}")
                    jobs.append(pool.submit(train_batch, prepared, path, baseline,
                                            [move[0] for move in moves[worker::WORKERS]]))
            for job in jobs:
                job.result()
        rows = [row for batch in batches for row in json.loads(batch.read_text())]
        if len(rows) != SLOTS:
            raise RuntimeError("generation did not produce all trial records")
        for row in rows:
            if "metrics" in row:
                points[key(row["branch"], row["feature"].split("+"))] = objectives(row)
        gain = hypervolume(points) - before
        stall = stall + 1 if gain < 1.0 else 0
        state.append({"generation": generation, "trials": len(rows),
                      "successful": sum("metrics" in row for row in rows),
                      "hypervolume_gain": gain, "overall_best": min(v[0] for v in points.values()),
                      "high_best": min(v[1] for v in points.values()),
                      "operations": {op: sum(move[1] == op for move in moves)
                                     for op in ("add", "drop", "swap", "crossover", "explore")}})
        write(root / "state.json", {"generations": state, "shortlist": shortlist(points),
                                    "archive": [[member, score] for member, score in points.items()]})
        print(json.dumps(state[-1]), flush=True)
        if generation >= MIN_GENERATIONS and stall >= 3:
            if recovered:
                break
            recovered = True


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("prepared", "baseline", "output"):
        cli.add_argument(label, type=Path)
    cli.add_argument("--previous", type=Path, action="append", required=True)
    cli.add_argument("--generations", type=int, choices=range(1, MAX_GENERATIONS + 1), default=MAX_GENERATIONS)
    args = cli.parse_args()
    search(args.prepared.resolve(), args.baseline.resolve(), args.previous, args.output.resolve(), args.generations)

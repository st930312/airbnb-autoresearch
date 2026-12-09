"""Reviewed feature operators originating from agent hypotheses."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import cos, isfinite, log, log1p, radians, sin, sqrt
from statistics import median

SCARCITY_INPUTS = ("latitude", "longitude", "room_type")
BED_INPUTS = ("neighbourhood_group", "neighbourhood", "room_type", "beds")


def number(value):
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    return result if isfinite(result) else None


def point(row):
    lat, lon = (number(row[key]) for key in SCARCITY_INPUTS[:2])
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    lat, lon = radians(lat), radians(lon)
    return cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)


def scarcity(rows, radius, group_key="room_type"):
    from scipy.spatial import cKDTree

    groups = defaultdict(list)
    for row in rows:
        xyz = point(row)
        if xyz is not None and row[group_key]:
            groups[row[group_key]].append(xyz)
    trees = {key: cKDTree(coordinates) for key, coordinates in groups.items()}
    chord = 2 * sin(radius / (2 * 6_371_000))
    train_values = [1 / sqrt(count) for key, coordinates in groups.items()
                    for count in trees[key].query_ball_point(coordinates, chord, return_length=True)]
    fallback = median(train_values) if train_values else 1.0

    def transform(row, is_train):
        xyz = point(row)
        tree = trees.get(row[group_key])
        if xyz is None or tree is None:
            return fallback
        count = tree.query_ball_point(xyz, chord, return_length=True) - int(is_train)
        return 1 / sqrt(1 + count)

    return transform


def room_mix(rows, radius, smoothing):
    from scipy.spatial import cKDTree

    counts = defaultdict(int)
    groups = defaultdict(list)
    for row in rows:
        room = row["room_type"]
        if room:
            counts[room] += 1
            xyz = point(row)
            if xyz is not None:
                groups[room].append(xyz)
    total = sum(counts.values())
    coordinates = [xyz for values in groups.values() for xyz in values]
    all_tree = cKDTree(coordinates) if coordinates else None
    trees = {key: cKDTree(values) for key, values in groups.items()}
    chord = 2 * sin(radius / (2 * 6_371_000))

    def transform(row, is_train):
        room, xyz = row["room_type"], point(row)
        offset = int(is_train)
        if xyz is None or all_tree is None or counts[room] <= offset or total <= offset:
            return 0.0
        prior = (counts[room] - offset) / (total - offset)
        n = all_tree.query_ball_point(xyz, chord, return_length=True) - offset
        tree = trees.get(room)
        k = tree.query_ball_point(xyz, chord, return_length=True) - offset if tree else 0
        return log((k + smoothing * prior) / ((n + smoothing) * prior))

    return transform


def beds_percentile(rows, minimum):
    levels = (BED_INPUTS[:3], (BED_INPUTS[0], BED_INPUTS[2]), (BED_INPUTS[2],))
    bins = defaultdict(list)

    def keys(row):
        for level in levels:
            values = tuple(row[key] for key in level)
            if all(values):
                yield values

    for row in rows:
        beds = number(row["beds"])
        if beds is not None:
            for key in keys(row):
                bins[key].append(beds)
    for values in bins.values():
        values.sort()

    def transform(row, is_train):
        beds = number(row["beds"])
        if beds is not None:
            for key in keys(row):
                values = bins.get(key, ())
                n = len(values) - int(is_train)
                if n >= minimum:
                    lo, hi = bisect_left(values, beds), bisect_right(values, beds)
                    return (lo + hi - int(is_train)) / (2 * n)
        return .5

    return transform


def relative_review_activity(rows, minimum):
    levels = (BED_INPUTS[:3], (BED_INPUTS[0], BED_INPUTS[2]), (BED_INPUTS[2],))
    bins = defaultdict(list)

    def keys(row):
        for level in levels:
            group = tuple(row[k] for k in level)
            if all(group):
                yield group
        yield ()

    def activity(row):
        count = number(row["number_of_reviews_ltm"])
        return log1p(count) if count is not None and count >= 0 else None

    for row in rows:
        value = activity(row)
        if value is not None:
            for group in keys(row):
                bins[group].append(value)
    for values in bins.values():
        values.sort()

    def transform(row, is_train):
        value = activity(row)
        if value is None:
            return 0.0
        for group in keys(row):
            values = bins.get(group, ())
            n = len(values) - int(is_train)
            if n < (minimum if group else 1):
                continue
            removed = bisect_left(values, value) if is_train else len(values)
            lower, upper = (n - 1) // 2, n // 2
            center = (values[lower + int(lower >= removed)] + values[upper + int(upper >= removed)]) / 2
            return value - center
        return 0.0

    return transform


from core.agent_context import CONTEXT_OPERATORS
from core.agent_exploration import EXPLORATION_OPERATORS

OPERATORS = {
    **CONTEXT_OPERATORS,
    **EXPLORATION_OPERATORS,
    "agent_relative_recent_reviews_v1": ((*BED_INPUTS[:3], "number_of_reviews_ltm"), relative_review_activity, (30,)),
    "agent_local_room_mix_750_v1": (SCARCITY_INPUTS, room_mix, (750, 20)),
    "agent_local_room_scarcity_750_v1": (SCARCITY_INPUTS, scarcity, (750,)),
    "agent_neighbourhood_bed_percentile_v1": (BED_INPUTS, beds_percentile, (30,)),
}


def fit_agent_feature(name, train):
    columns, fit, params = OPERATORS[name]
    # Operators receive only declared feature columns. Targets and IDs never
    # enter their fitting or transformation interfaces.
    permitted = lambda row: {key: row[key] for key in columns}
    transform = fit([permitted(row) for row in train], *params)
    return lambda row, is_train: transform(permitted(row), is_train)

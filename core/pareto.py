import math


def fronts(points):
    if any(len(point) != 2 or not all(map(math.isfinite, point)) for point in points.values()):
        raise ValueError("two finite objectives required")
    remaining = dict(points)
    groups = []
    while remaining:
        front = sorted(key for key, (x, y) in remaining.items()
                       if not any(a <= x and b <= y and (a < x or b < y)
                                  for a, b in remaining.values()))
        groups.append(front)
        for key in front:
            del remaining[key]
    return groups


def crowding(points):
    distances = dict.fromkeys(points, 0.0)
    for axis in range(2):
        groups = {}
        for key, point in sorted(points.items()):
            groups.setdefault(point[axis], []).append(key)
        values = sorted(groups)
        if len(values) <= 1:
            continue
        span = values[-1] - values[0]
        for i, value in enumerate(values):
            addition = math.inf if i in (0, len(values) - 1) else (values[i+1] - values[i-1]) / span
            for key in groups[value]:
                distances[key] += addition
    return sorted(points, key=lambda key: (-distances[key], key))

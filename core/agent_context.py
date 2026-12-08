"""Train-fitted operators authored from agent hypotheses."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import asin, log1p, sin, sqrt
from statistics import median

GEO = ("latitude", "longitude", "room_type")
GROUP = ("neighbourhood_group", "neighbourhood", "room_type")


def group_deviation(rows, value, levels, min_count, log_scale=False):
    from core.agent_features import number

    def measure(row):
        x = number(row[value])
        if x is None or (log_scale and x < 0):
            return None
        return log1p(x) if log_scale else x

    def keys(row):
        for fields in levels:
            group = tuple(row[f] for f in fields)
            if all(group):
                yield group
        yield ()

    series = defaultdict(list)
    for row in rows:
        x = measure(row)
        if x is not None:
            for group in keys(row):
                series[group].append(x)
    for values in series.values():
        values.sort()

    def transform(row, is_train):
        x = measure(row)
        if x is None:
            return 0.0
        for group in keys(row):
            values = series.get(group, ())
            n = len(values) - int(is_train)
            if n >= (min_count if group else 1):
                removed = bisect_left(values, x) if is_train else len(values)
                a, b = (n - 1) // 2, n // 2
                return x - (values[a + int(a >= removed)] + values[b + int(b >= removed)]) / 2
        return 0.0

    return transform


def bathroom_surplus(rows, minimum, by_borough=False):
    def augment(row):
        from core.agent_features import number
        beds = 0 if row["bedrooms"].strip() == "Studio" else number(row["bedrooms"])
        return {**row, "bucket": str(min(4, int(beds))) if beds is not None else ""}

    levels = (("room_type", "bucket"), ("room_type",))
    if by_borough:
        levels = (("neighbourhood_group", "room_type", "bucket"), *levels)
    transform = group_deviation([augment(row) for row in rows], "baths", levels, minimum)
    return lambda row, is_train: transform(augment(row), is_train)


def nearby_entire_share(rows, neighbors, smoothing):
    from core.agent_features import point
    from scipy.spatial import cKDTree

    known = [(point(row), row["room_type"] == "Entire home/apt") for row in rows if row["room_type"]]
    local = [(xyz, value) for xyz, value in known if xyz is not None]
    tree = cKDTree([xyz for xyz, _ in local]) if local else None
    total = sum(value for _, value in known)

    def transform(row, is_train):
        xyz = point(row)
        remove = int(is_train and bool(row["room_type"]))
        current = row["room_type"] == "Entire home/apt"
        p = (total - remove * current) / max(1, len(known) - remove)
        if tree is None or xyz is None:
            return p
        drop = int(is_train and bool(row["room_type"]))
        k = min(len(local), neighbors + drop)
        indices = tree.query(xyz, k=k)[1]
        values = [local[int(i)][1] for i in (indices if k > 1 else [indices])]
        if drop:
            # Tied coordinate rows can have different room types. Query all
            # zero-distance ties to guarantee that the training row contributes once.
            tied = tree.query_ball_point(xyz, 1e-12)
            if len(tied) > k:
                values = [current, *values[:-1]]
            values.remove(current)
        return (sum(values) + smoothing * p) / (len(values) + smoothing)

    return transform


def nearby_stay_deviation(rows, neighbors, radius, minimum, output="median"):
    from core.agent_features import number, point
    from scipy.spatial import cKDTree

    entries = defaultdict(list)
    all_stays = defaultdict(list)
    for row in rows:
        x, xyz = number(row["minimum_nights"]), point(row)
        if x is not None and x >= 0:
            all_stays[""].append(log1p(x))
            if row["room_type"]:
                all_stays[row["room_type"]].append(log1p(x))
                if xyz is not None:
                    entries[row["room_type"]].append((xyz, log1p(x)))
    trees = {group: cKDTree([xyz for xyz, _ in items]) for group, items in entries.items()}
    fallback = group_deviation(rows, "minimum_nights", (("room_type",),), 1, True)
    chord = 2 * sin(radius / (2 * 6_371_000))

    def transform(row, is_train):
        x, xyz = number(row["minimum_nights"]), point(row)
        room = row["room_type"]
        if x is None or x < 0:
            return 0.0
        value = log1p(x)
        values = []
        if xyz is not None and room in trees:
            ids = trees[room].query_ball_point(xyz, chord)
            near = sorted((sum((a - b)**2 for a, b in zip(xyz, entries[room][i][0])), i)
                          for i in ids)
            if is_train:
                own = next((j for j, (dist, i) in enumerate(near)
                            if dist < 1e-24 and entries[room][i][1] == value), None)
                if own is not None:
                    near.pop(own)
            values = [entries[room][i][1] for _, i in near[:neighbors]]
        if len(values) < minimum:
            if output == "local_only":
                return None
            if output in {"median", "weighted"}:
                return fallback(row, is_train)
            values = list(all_stays.get(room, ()))
            if len(values) - int(is_train) < minimum:
                values = list(all_stays[""])
            if is_train and value in values:
                values.remove(value)
            if not values:
                return 0.0
        if output == "weighted":
            weighted = sorted((entries[room][i][1], 1/(1 + 2*6_371_000*asin(min(1, sqrt(d2)/2))/500))
                              for d2,i in near[:neighbors])
            half = sum(weight for _, weight in weighted) / 2
            cumulative = 0.0
            for peer, weight in weighted:
                cumulative += weight
                if cumulative >= half:
                    return value-peer
        if output == "dispersion":
            ordered = sorted(values)

            def quantile(q):
                index = q * (len(ordered) - 1)
                lower = int(index)
                return ordered[lower] + (index-lower) * (ordered[min(lower+1,len(ordered)-1)] - ordered[lower])

            return quantile(.75) - quantile(.25)
        if output == "percentile":
            return sum(1 if v < value else .5 if v == value else 0 for v in values) / len(values) - .5
        return value - median(values)

    return transform


def studio_rarity(rows, smoothing):
    from core.agent_features import number
    counts = defaultdict(lambda: [0, 0])

    def keys(row):
        return (), (row["room_type"],), tuple(row[k] for k in GROUP)

    for row in rows:
        studio = row["bedrooms"].strip() == "Studio"
        if studio or number(row["bedrooms"]) is not None:
            for group in keys(row):
                counts[group][0] += int(studio)
                counts[group][1] += 1

    def transform(row, is_train):
        if row["bedrooms"].strip() != "Studio":
            return 0.0
        offset = int(is_train)
        p = 0.0
        for group in keys(row):
            a, b = counts.get(group, (0, 0))
            if b > offset:
                p = (a - offset + smoothing * p) / (b - offset + smoothing) if len(group) == 3 else (a - offset) / (b - offset)
        return 1 - p

    return transform


def local_stay_share(rows, threshold, neighbors, smoothing):
    from core.agent_features import number, point
    from scipy.spatial import cKDTree

    totals, known = defaultdict(list), defaultdict(list)
    for row in rows:
        x, xyz, room = number(row["minimum_nights"]), point(row), row["room_type"]
        if x is not None and x >= 0:
            flag = x >= threshold
            totals[room].append(flag)
            if xyz is not None:
                known[room].append((xyz, flag))
    stats = {k: (sum(v), len(v)) for k, v in totals.items()}
    global_positive = sum(n for n, _ in stats.values())
    global_total = sum(n for _, n in stats.values())
    trees = {k: cKDTree([xyz for xyz, _ in v]) for k, v in known.items()}

    def transform(row, is_train):
        room, xyz, own = row["room_type"], point(row), number(row["minimum_nights"])
        n, count = stats.get(room, (global_positive, global_total))
        drop = int(is_train and own is not None and own >= 0)
        flag = own is not None and own >= threshold
        prior = (n - drop * flag) / max(1, count - drop)
        if xyz is None or room not in trees:
            return prior
        items = known[room]
        tree = trees[room]
        count = min(len(items), neighbors + drop)
        indices = tree.query(xyz, k=count)[1]
        values = [items[int(i)][1] for i in (indices if count > 1 else [indices])]
        if drop:
            if len(tree.query_ball_point(xyz, 1e-12)) > count:
                values = [flag, *values[:-1]]
            values.remove(flag)
        return (sum(values) + smoothing * prior) / (len(values) + smoothing)

    return transform


def short_stay_exposure(rows):
    from core.agent_features import number

    share = local_stay_share(rows, 30, 40, 20)

    def transform(row, is_train):
        nights = number(row["minimum_nights"])
        return share(row, is_train) if nights is not None and 1 <= nights < 30 else 0.0

    return transform


def borough_stay_share_residual(rows):
    from core.agent_features import point

    share = local_stay_share(rows, 30, 40, 20)
    fitted_rows = [{**row, "share": share(row, True)} for row in rows if point(row) is not None]
    residual = group_deviation(fitted_rows, "share",
                               (("neighbourhood_group", "room_type"), ("room_type",)), 30)

    def transform(row, is_train):
        if point(row) is None:
            return 0.0
        return residual({**row, "share": share(row, is_train)}, is_train)

    return transform


def local_stay_premium(rows):
    local = nearby_stay_deviation(rows, 30, 2000, 10, "local_only")
    borough = group_deviation(rows, "minimum_nights",
                              (("neighbourhood_group", "room_type"), ("room_type",)), 10, True)

    def transform(row, is_train):
        dev = local(row, is_train)
        return 0.0 if dev is None else borough(row, is_train) - dev

    return transform


def availability_deviation(rows, min_count):
    from core.agent_features import number

    def augment(row):
        nights = number(row["minimum_nights"])
        return {**row, "stay_policy": str(nights >= 30) if nights is not None else ""}

    fit = group_deviation([augment(row) for row in rows], "availability_365",
                          (("neighbourhood_group","room_type","stay_policy"),
                           ("room_type","stay_policy"), ("room_type",)), min_count)
    return lambda row, is_train: fit(augment(row), is_train) / 365


def immediate_stay_gradient(rows):
    from core.agent_features import point

    close = local_stay_share(rows, 30, 15, 20)
    broad = local_stay_share(rows, 30, 40, 20)
    return lambda row, is_train: (close(row, is_train) - broad(row, is_train)) if point(row) else 0.0


def availability_rank(rows, minimum):
    from core.agent_features import number

    def keys(row):
        return ((row["neighbourhood_group"],row["room_type"]), (row["room_type"],), ())

    bins = defaultdict(list)
    for row in rows:
        x = number(row["availability_365"])
        if x is not None:
            for group in keys(row):
                bins[group].append(x)
    for values in bins.values():
        values.sort()

    def transform(row, is_train):
        x = number(row["availability_365"])
        if x is not None:
            for group in keys(row):
                values = bins.get(group, ())
                n = len(values) - int(is_train)
                if n >= (minimum if group else 1):
                    return (bisect_left(values,x)+bisect_right(values,x)-int(is_train))/(2*n)-.5
        return 0.0

    return transform


def bedroom_surplus(rows, minimum):
    def augment(row):
        return {**row, "count": "0" if row["bedrooms"].strip()=="Studio" else row["bedrooms"]}

    fit = group_deviation([augment(row) for row in rows], "count",
                          (GROUP, ("neighbourhood_group","room_type"), ("room_type",)), minimum)
    return lambda row, is_train: max(0.0, fit(augment(row), is_train))


def derived_deviation(rows, field, levels, minimum, construct):
    def augment(row):
        return {**row, field: construct(row)}

    fitted = group_deviation([augment(row) for row in rows], field, levels, minimum)
    return lambda row, is_train: fitted(augment(row), is_train)


def weighted_rating_deviation(rows):
    from core.agent_features import number

    deviation = group_deviation(rows, "rating", (("room_type",),), 20)

    def transform(row, is_train):
        n = number(row["number_of_reviews"])
        return deviation(row,is_train) * n/(n+10) if n is not None and n > 0 else 0.0

    return transform


def bed_layout_deviation(rows):
    from core.agent_features import number

    def value(row):
        beds = number(row["beds"])
        bedrooms = 0 if row["bedrooms"].strip() == "Studio" else number(row["bedrooms"])
        if beds is None or bedrooms is None or min(beds, bedrooms) < 0:
            return None
        return log1p(beds) - log1p(bedrooms)

    return derived_deviation(rows, "bed_layout", (("room_type",),), 20, value)


def review_recency_residual(rows):
    from core.agent_features import number

    def counts(row):
        recent, lifetime = number(row["number_of_reviews_ltm"]), number(row["number_of_reviews"])
        return (recent, lifetime) if recent is not None and lifetime is not None and 0 <= recent <= lifetime else None

    totals = defaultdict(lambda: [0., 0.])
    for row in rows:
        pair = counts(row)
        if pair:
            for group in dict.fromkeys(("", row["room_type"])):
                totals[group][0] += pair[0]
                totals[group][1] += pair[1]

    def transform(row, is_train):
        pair = counts(row)
        if pair is None:
            return 0.0
        recent, lifetime = pair
        for group in (row["room_type"], ""):
            r, n = totals.get(group, (0., 0.))
            n -= int(is_train) * lifetime
            r -= int(is_train) * recent
            if n > 0:
                p = r/n
                return (recent+10*p)/(lifetime+10)-p
        return 0.0

    return transform


def unrated_recent_activity(rows):
    from core.agent_features import number

    def transform(row, is_train):
        recent = number(row["number_of_reviews_ltm"])
        return log1p(recent) if row["rating"].strip() == "No rating" and recent is not None and recent >= 0 else 0.0

    return transform


def extra_beds(rows):
    from core.agent_features import number

    def transform(row, is_train):
        beds = number(row["beds"])
        bedrooms = 0 if row["bedrooms"].strip() == "Studio" else number(row["bedrooms"])
        return max(0, beds-bedrooms) if beds is not None and bedrooms is not None and min(beds, bedrooms) >= 0 else 0.0

    return transform


def contextual_extra_beds(rows):
    from core.agent_features import number

    def augment(row):
        beds = number(row["beds"])
        bedrooms = 0 if row["bedrooms"].strip() == "Studio" else number(row["bedrooms"])
        value = max(0, beds-bedrooms) if beds is not None and bedrooms is not None and min(beds, bedrooms) >= 0 else None
        return {**row, "extra": value, "bedroom_key": str(bedrooms) if bedrooms is not None else ""}

    fitted = group_deviation([augment(row) for row in rows], "extra",
                             (("neighbourhood_group","room_type","bedroom_key"),
                              ("room_type","bedroom_key"), ("room_type",)), 30)
    return lambda row,is_train: fitted(augment(row),is_train)


def extra_beds_per_bath(rows):
    from core.agent_features import number
    extra = extra_beds(rows)

    def transform(row,is_train):
        baths = number(row["baths"])
        return extra(row,is_train) / max(1, baths) if baths is not None and baths >= 0 else 0.0

    return transform


def has_extra_bed(rows):
    extra = extra_beds(rows)
    return lambda row, is_train: float(extra(row, is_train) >= 1)


CONTEXT_OPERATORS = {
    "agent_has_extra_bed_v1": (("beds","bedrooms"), has_extra_bed, ()),
    "agent_stay_tight_1km_v1": ((*GEO, "minimum_nights"), nearby_stay_deviation, (20,1000,10)),
    "agent_stay_weighted_v1": ((*GEO, "minimum_nights"), nearby_stay_deviation, (30,2000,10,"weighted")),
    "agent_contextual_extra_beds_v1": (("neighbourhood_group","room_type","beds","bedrooms"), contextual_extra_beds, ()),
    "agent_extra_beds_per_bath_v1": (("beds","bedrooms","baths"), extra_beds_per_bath, ()),
    "agent_extra_beds_v1": (("beds","bedrooms"), extra_beds, ()),
    "agent_review_recency_residual_v1": (("number_of_reviews","number_of_reviews_ltm","room_type"), review_recency_residual, ()),
    "agent_unrated_recent_activity_v1": (("rating","number_of_reviews_ltm"), unrated_recent_activity, ()),
    "agent_weighted_rating_deviation_v1": (("rating","number_of_reviews","room_type"), weighted_rating_deviation, ()),
    "agent_bed_layout_deviation_v1": (("beds","bedrooms","room_type"), bed_layout_deviation, ()),
    "agent_comparable_availability_rank_v1": (("availability_365","room_type","neighbourhood_group"), availability_rank, (20,)),
    "agent_local_bedroom_surplus_v1": ((*GROUP, "bedrooms"), bedroom_surplus, (20,)),
    "agent_comparable_availability_v1": (("minimum_nights","availability_365","room_type","neighbourhood_group"), availability_deviation, (30,)),
    "agent_immediate_stay_gradient_v1": ((*GEO, "minimum_nights"), immediate_stay_gradient, ()),
    "agent_local_stay_premium_v1": ((*GEO, "minimum_nights", "neighbourhood_group"), local_stay_premium, ()),
    "agent_short_stay_peer_exposure_v1": ((*GEO, "minimum_nights"), short_stay_exposure, ()),
    "agent_borough_stay_share_residual_v1": ((*GEO, "minimum_nights", "neighbourhood_group"), borough_stay_share_residual, ()),
    "agent_borough_bathroom_surplus_v1": (("neighbourhood_group", "room_type", "bedrooms", "baths"), bathroom_surplus, (30, True)),
    "agent_local_30_share_v1": ((*GEO, "minimum_nights"), local_stay_share, (30, 40, 20)),
    "agent_stay_local_dispersion_v1": ((*GEO, "minimum_nights"), nearby_stay_deviation, (30, 2000, 10, "dispersion")),
    "agent_stay_local_percentile_v1": ((*GEO, "minimum_nights"), nearby_stay_deviation, (30, 2000, 10, "percentile")),
    "agent_studio_rarity_v1": ((*GROUP, "bedrooms"), studio_rarity, (20,)),
    "agent_bathroom_surplus_v1": (("room_type", "bedrooms", "baths"), bathroom_surplus, (20,)),
    "agent_nearby_stay_deviation_v1": ((*GEO, "minimum_nights"), nearby_stay_deviation, (30, 2000, 10)),
    "agent_nearby_entire_share_v1": (GEO, nearby_entire_share, (40, 5)),
}

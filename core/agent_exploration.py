"""Operators from the higher-autonomy proposal round."""
from collections import defaultdict
from math import asin, floor, log1p, log2, nan, sqrt
import re
from statistics import median

GEO = ("latitude", "longitude", "room_type")


def title_flag(rows, pattern):
    expression = re.compile(pattern, re.IGNORECASE)
    return lambda row, _: float(bool(expression.search(" ".join(row["name"].split()))))


def numeric_feature(rows, operation):
    from core.agent_features import number

    def get(row, field, default=0):
        value = number(row[field])
        return default if value is None else value

    def transform(row, _):
        if operation == "portfolio_home":
            return float(get(row, "calculated_host_listings_count") >= 10 and row["room_type"] == "Entire home/apt")
        if operation == "calendar_ends":
            return float(get(row, "availability_365", -1) in (0, 365))
        if operation == "reviewed_open":
            return float(get(row, "availability_365") == 365 and get(row, "number_of_reviews") >= 5)
        if operation == "fractional_bath":
            baths = get(row, "baths")
            return baths - floor(baths)
        if operation == "host_calendar":
            size, days = get(row, "calculated_host_listings_count"), get(row, "availability_365", -1)
            return log1p(size) * days/365 if size > 0 and 0 <= days <= 365 else nan
        raise ValueError(operation)

    return transform


def host_size(rows):
    from core.agent_features import number

    def measure(row):
        value = number(row["calculated_host_listings_count"])
        return log2(value) if value is not None and value >= 1 else None

    values = [x for row in rows if (x := measure(row)) is not None]
    fallback = median(values) if values else 0
    return lambda row, _: fallback if (value := measure(row)) is None else value


def density(rows, neighbors):
    from core.agent_features import point
    from scipy.spatial import cKDTree

    groups = defaultdict(list)
    for row in rows:
        if (xyz := point(row)) is not None and row["room_type"]:
            groups[row["room_type"]].append(xyz)

    def distance(chord):
        return log1p(2 * 6371 * asin(min(1, chord/2)))

    trees = {room: cKDTree(points) for room, points in groups.items() if len(points) > neighbors}
    values = {room: [distance(d) for d in tree.query(groups[room], k=[neighbors+1])[0][:,0]]
              for room, tree in trees.items()}
    fallback = median([d for data in values.values() for d in data]) if values else 0
    medians = {room: median(data) for room, data in values.items()}

    def transform(row, is_train):
        room, xyz = row["room_type"], point(row)
        if xyz is None or room not in trees:
            return medians.get(room, fallback)
        return distance(trees[room].query(xyz, k=[neighbors+int(is_train)])[0][0])

    return transform


def neighborhood_centrality(rows):
    from core.agent_features import number, point

    fields = ("latitude", "longitude")
    bins = defaultdict(lambda: [[], []])
    for row in rows:
        if point(row) is not None:
            for field, values in zip(fields, bins[row["neighbourhood"]], strict=True):
                values.append(number(row[field]))
    centers = {group: point(dict(zip(fields, (median(v) for v in samples), strict=True)))
               for group, samples in bins.items()}

    def transform(row, _):
        center, xyz = centers.get(row["neighbourhood"]), point(row)
        if center is None or xyz is None:
            return nan
        chord = sqrt(sum((a-b)**2 for a,b in zip(center, xyz, strict=True)))
        return 2*6371*asin(min(1, chord/2))

    return transform


EXPLORATION_OPERATORS = {
    "agent_title_transit_v1": (("name",), title_flag,
        (r"\b(?:subway|metro)\b|\b\d{1,2}\s*[- ]?\s*(?:min(?:ute)?s?)\s+(?:(?:walk|walking)\s+)?to\s+(?:the\s+)?(?:train|station)\b",)),
    "agent_title_view_v1": (("name",), title_flag, (r"\b(?:skyline|city|river|water|ocean|park) views?\b",)),
    "agent_title_outdoor_v1": (("name",), title_flag, (r"\b(?:balcon(?:y|ies)|terrace|patio|rooftop|garden)\b",)),
    "agent_host_log2_v1": (("calculated_host_listings_count",), host_size, ()),
    "agent_density_20_v1": (GEO, density, (20,)),
    "agent_neighborhood_center_v1": ((*GEO, "neighbourhood"), neighborhood_centrality, ()),
}
for name, columns in {
    "portfolio_home": ("calculated_host_listings_count", "room_type"),
    "calendar_ends": ("availability_365",),
    "reviewed_open": ("availability_365", "number_of_reviews"),
    "fractional_bath": ("baths",),
    "host_calendar": ("calculated_host_listings_count", "availability_365"),
}.items():
    EXPLORATION_OPERATORS[f"agent_{name}_v1"] = (columns, numeric_feature, (name,))

def hotel_title_room(rows):
    expression = re.compile(r"\b(?:boutique hotel|aparthotel|hotel suite|hotel room)\b", re.I)
    return lambda row, _: float(row["room_type"] != "Hotel room" and bool(expression.search(row["name"])))

EXPLORATION_OPERATORS["agent_title_hotel_room_v1"] = (("name", "room_type"), hotel_title_room, ())


def density_contrast(rows):
    same = density(rows, 20)
    project = lambda row: {**row, "room_type": "all"}
    cross = density([project(row) for row in rows], 20)

    def transform(row, is_train):
        from core.agent_features import point
        from math import expm1, log
        if point(row) is None:
            return 0.0
        return log((expm1(same(row, is_train)) + .1)/(expm1(cross(project(row), is_train)) + .1))

    return transform


def nearby_host_portfolio(rows):
    from core.agent_context import local_stay_share

    def project(row):
        return {**row, "minimum_nights": row["calculated_host_listings_count"]}

    fitted = local_stay_share([project(row) for row in rows], 2, 40, 20)
    return lambda row, is_train: fitted(project(row), is_train)


def portfolio_home_log(rows):
    from core.agent_features import number

    def transform(row, _):
        size = number(row["calculated_host_listings_count"])
        return log1p(size) if size is not None and size > 0 and row["room_type"] == "Entire home/apt" else 0.0

    return transform


def peer_host_availability(rows):
    from core.agent_context import group_deviation
    from core.agent_features import number

    def project(row):
        size = number(row["calculated_host_listings_count"])
        availability = number(row["availability_365"])
        if size is None or size < 1 or availability is None or not 0 <= availability <= 365:
            return None
        return {**row, "portfolio_band": str(sum(size >= k for k in (2,5,20)))}

    fitted = group_deviation([item for row in rows if (item := project(row))],
                             "availability_365", (("portfolio_band",),), 1)

    def transform(row, is_train):
        item = project(row)
        return log1p(float(row["calculated_host_listings_count"])) * fitted(item, is_train)/365 if item else nan

    return transform


def review_momentum(rows):
    from core.agent_features import number
    from math import asinh

    def transform(row, _):
        recent = number(row["number_of_reviews_ltm"])
        month = number(row["reviews_per_month"])
        if recent is None or month is None or min(recent, month) < 0:
            return nan
        usual = 12 * month
        return asinh((recent - usual)/sqrt(1 + recent + usual))

    return transform


def room_property_type(rows):
    kinds = {"rental unit", "home", "condo", "townhouse", "loft", "hotel",
             "guest suite", "serviced apartment", "boutique hotel", "guesthouse"}

    def transform(row, _):
        prefix = " ".join(row["name"].casefold().split()).partition(" in ")[0]
        room = " ".join(row["room_type"].casefold().split()) or "missing"
        return f"{room}|{prefix if prefix in kinds else 'other'}"

    return transform


EXPLORATION_CATEGORICAL = {"agent_room_property_type_v1"}
EXPLORATION_OPERATORS.update({
    "agent_density_contrast_v1": (GEO, density_contrast, ()),
    "agent_nearby_portfolio_v1": ((*GEO, "calculated_host_listings_count"), nearby_host_portfolio, ()),
    "agent_portfolio_home_log_v1": (("calculated_host_listings_count", "room_type"), portfolio_home_log, ()),
    "agent_peer_host_calendar_v1": (("calculated_host_listings_count", "availability_365"), peer_host_availability, ()),
    "agent_review_momentum_v1": (("number_of_reviews_ltm", "reviews_per_month"), review_momentum, ()),
    "agent_room_property_type_v1": (("name", "room_type"), room_property_type, ()),
})


def comparable_capacity(rows, radius):
    from core.agent_features import number, point
    from math import sin
    from scipy.spatial import cKDTree

    def group(row):
        bedrooms = 0 if row["bedrooms"].strip() == "Studio" else number(row["bedrooms"])
        return (row["room_type"], bedrooms) if row["room_type"] and bedrooms is not None and bedrooms >= 0 else None

    points = defaultdict(list)
    for row in rows:
        xyz, key = point(row), group(row)
        if xyz is not None and key is not None:
            points[key].append(xyz)
    trees = {k:cKDTree(v) for k,v in points.items()}
    chord = 2*sin(radius/(2*6_371_000))

    def transform(row, is_train):
        xyz, tree = point(row), trees.get(group(row))
        if xyz is None or tree is None:
            return 0.0
        return log1p(tree.query_ball_point(xyz,chord,return_length=True)-int(is_train))

    return transform


def capacity_layout(rows, mode):
    from core.agent_features import number

    def transform(row, _):
        baths = number(row["baths"])
        if mode == "fractional":
            return float(baths is not None and baths >= 0 and baths-floor(baths) > 1e-6)
        beds = number(row["beds"])
        return max(0, beds-2*baths) if beds is not None and baths is not None and min(beds,baths) >= 0 else nan

    return transform


def property_from_title(rows):
    classify = room_property_type(rows)
    return lambda row, is_train: classify(row,is_train).split("|",1)[1]


EXPLORATION_CATEGORICAL.add("agent_property_from_title_v1")
EXPLORATION_OPERATORS.update({
    "agent_comparable_capacity_v1": ((*GEO, "bedrooms"), comparable_capacity, (500,)),
    "agent_bath_fraction_flag_v1": (("baths",), capacity_layout, ("fractional",)),
    "agent_bath_shortfall_v1": (("beds","baths"), capacity_layout, ("shortfall",)),
    "agent_property_from_title_v1": (("name","room_type"), property_from_title, ()),
})

from core.agent_continuation import OPERATORS as CONTINUATION_OPERATORS
EXPLORATION_OPERATORS.update(CONTINUATION_OPERATORS)
EXPLORATION_CATEGORICAL.add("agent_review_recency_state_v1")
EXPLORATION_CATEGORICAL.update({
    "agent_license_state_v1", "agent_license_format_v1", "agent_stay_tier_v1", "agent_room_bath_v1",
})


def property_dispersion(rows):
    classify = room_property_type(rows)

    def project(row):
        return {**row, "room_type": classify(row, False)}

    prop = density([project(row) for row in rows],10)
    peers = density(rows,10)
    support = defaultdict(int)
    from core.agent_features import point
    from math import expm1
    for row in rows:
        support[classify(row,False)] += int(point(row) is not None)

    def transform(row, training):
        if support[classify(row,False)] > 10:
            value = prop(project(row),training)
        else:
            value = peers(row,training)
        return log1p(10*expm1(value))
    return transform

EXPLORATION_CATEGORICAL.add("agent_merged_stay_tier_v1")
EXPLORATION_OPERATORS["agent_property_dispersion_v1"] = ((*GEO,"name"),property_dispersion,())
EXPLORATION_CATEGORICAL.add("agent_extra_beds_room_v1")

# --- H1 / H2 (train-only hypotheses, 2026-12-11; copy only, not the repo) ---
_BATH_PRIVACY_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s+(shared|private)\s+baths?\b", re.IGNORECASE)


def bath_privacy(rows):
    """H1: 1.0 private bath, 0.0 shared bath, NaN when name gives no bath phrase.
    Pure text rule, no price used, no fitting."""
    def transform(row, _):
        match = _BATH_PRIVACY_RE.search(" ".join((row["name"] or "").split()))
        if match is None:
            return nan
        return 1.0 if match.group(2).casefold() == "private" else 0.0
    return transform


def operator_regime(rows):
    """H2: host-size x minimum_nights regime. Pure threshold rule, no price used.
    Precedence: size>=100 -> mega (regardless of nights); >=10 & nights>=30 ->
    large_long; >=10 -> large_short; 3-9 -> medium; <=2 / missing -> small.
    availability_365 is declared (per hypothesis spec) but not used by the rule."""
    from core.agent_features import number

    def transform(row, _):
        size = number(row["calculated_host_listings_count"])
        nights = number(row["minimum_nights"])
        if size is None or size <= 2:
            return "small"
        if size >= 100:
            return "mega"
        if size >= 10:
            return "large_long" if (nights is not None and nights >= 30) else "large_short"
        return "medium"
    return transform


EXPLORATION_OPERATORS["agent_bath_privacy_v1"] = (("name",), bath_privacy, ())
EXPLORATION_OPERATORS["agent_operator_regime_v1"] = (
    ("calculated_host_listings_count", "minimum_nights", "availability_365", "room_type"),
    operator_regime, ())
EXPLORATION_CATEGORICAL.add("agent_operator_regime_v1")

from core.agent_expansion import OPERATORS as EXPANSION_OPERATORS
EXPLORATION_OPERATORS.update(EXPANSION_OPERATORS)

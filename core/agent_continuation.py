"""Reviewed operators from the extended adaptive search."""
from collections import defaultdict
from math import asin, log1p, nan
import re
import unicodedata

from core.agent_context import availability_rank, extra_beds, group_deviation


def numeric_operator(rows, mode):
    from core.agent_features import number
    excess = extra_beds(rows)

    def transform(row, is_train):
        if mode == "half_bath":
            value = number(row["baths"])
            return float(value is not None and value >= 0 and abs(value % 1 - .5) < 1e-6)
        if mode == "short_stay":
            return float(number(row["minimum_nights"]) in (1, 2))
        if mode == "portfolio_beds":
            return excess(row, is_train) if (number(row["calculated_host_listings_count"]) or 0) >= 2 else 0.0
        if mode == "rating_ceiling":
            return float(number(row["rating"]) == 5 and (number(row["number_of_reviews"]) or 0) >= 10)
        if mode == "calendar_incompatible":
            nights, avail = number(row["minimum_nights"]), number(row["availability_365"])
            return float(avail < nights) if nights is not None and nights > 0 and avail is not None and 0 <= avail <= 365 else nan
        if mode == "review_recency_state":
            total, recent = number(row["number_of_reviews"]), number(row["number_of_reviews_ltm"])
            if total is None or recent is None or not 0 <= recent <= total:
                return "unknown"
            if total == 0:
                return "none"
            if recent == 0:
                return "historical_only"
            return "all_recent" if recent == total else "mixed"
        raise ValueError(mode)

    return transform


def title_structure(rows, mode):
    expression = re.compile(r"\b\d+(?:[.,]\d+)?\b" if mode == "numeric" else r"[^\W_]+")
    return lambda row, _: log1p(len(expression.findall(unicodedata.normalize("NFKC", row["name"]))))


def longitude_relative(rows):
    deviation = group_deviation(rows, "longitude", (("neighbourhood",),("neighbourhood_group",)), 20)
    return lambda row, training: 100 * deviation(row, training)


def reviews_capacity(rows):
    from core.agent_features import number

    def extend(row):
        value = 0 if row["bedrooms"].strip()=="Studio" else number(row["bedrooms"])
        return {**row, "layout": str(min(4, int(value))) if value is not None and value >= 0 else ""}

    calculate = group_deviation([extend(row) for row in rows], "number_of_reviews",
                                (("room_type","layout"),("room_type",)), 20, True)
    return lambda row, training: calculate(extend(row), training)


def boundary_distance(rows):
    from core.agent_features import point
    from scipy.spatial import cKDTree

    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        xyz = point(row)
        if xyz is not None and row["neighbourhood"]:
            grouped[row["neighbourhood_group"]][row["neighbourhood"]].append(xyz)
    trees = {borough: {name:cKDTree(points) for name,points in groups.items()}
             for borough,groups in grouped.items()}

    def transform(row, _):
        xyz = point(row)
        if xyz is None or not row["neighbourhood"]:
            return nan
        distance = min((tree.query(xyz)[0] for name, tree in trees.get(row["neighbourhood_group"],{}).items()
                        if name != row["neighbourhood"]), default=None)
        return nan if distance is None else log1p(2*6371*asin(min(1,distance/2)))

    return transform


def op(name, fields):
    return (fields,numeric_operator,(name,))


OPERATORS = {
    "agent_half_bath_v1": op("half_bath", ("baths",)),
    "agent_short_stay_v1": op("short_stay", ("minimum_nights",)),
    "agent_portfolio_beds_v1": op("portfolio_beds", ("beds","bedrooms","calculated_host_listings_count")),
    "agent_rating_ceiling_v1": op("rating_ceiling", ("rating","number_of_reviews")),
    "agent_calendar_incompatible_v1": op("calendar_incompatible", ("availability_365","minimum_nights")),
    "agent_review_recency_state_v1": op("review_recency_state", ("number_of_reviews","number_of_reviews_ltm")),
    "agent_title_numeric_v1": (("name",),title_structure,("numeric",)),
    "agent_title_words_v1": (("name",),title_structure,("words",)),
    "agent_relative_longitude_v1": (("latitude","longitude","neighbourhood","neighbourhood_group"),longitude_relative,()),
    "agent_reviews_capacity_v1": (("bedrooms","room_type","number_of_reviews"),reviews_capacity,()),
    "agent_boundary_distance_v1": (("latitude","longitude","neighbourhood","neighbourhood_group"),boundary_distance,()),
    "agent_calendar_peer_rank_v1": (("availability_365","room_type","neighbourhood_group"),availability_rank,(20,)),
}


def review_age(rows, limit):
    from datetime import date

    def parse(row):
        try:
            return date.fromisoformat(row["last_review"])
        except ValueError:
            return None

    latest = max((d for row in rows if (d := parse(row)) is not None), default=None)

    def transform(row, _):
        d = parse(row)
        if d is None or latest is None:
            return log1p(limit + 1) if limit else nan
        age = max(0, (latest-d).days)
        return log1p(min(age, limit) if limit else age)

    return transform


def semantic_feature(rows, mode):
    from core.agent_features import number

    def transform(row, _):
        if mode.startswith("license"):
            value = " ".join(row["license"].casefold().split())
            if value in {"","nan","none","null","n/a"}:
                return "missing"
            if value in {"no license","not licensed","unlicensed"}:
                return "unlicensed"
            if re.search(r"\bexempt(?:ion)?\b|\bnot required\b", value):
                return "exempt"
            if mode == "license_format":
                return "formatted" if re.search(r"\d", value) else "other"
            return "pending" if re.search(r"\bpending\b|\bapplied for\b|\bin progress\b", value) else "reported"
        if mode == "stay_tier":
            x = number(row["minimum_nights"])
            return "unknown" if x is None or x < 1 else "1-2" if x <= 2 else "3-6" if x <= 6 else "7-29" if x < 30 else "30" if x == 30 else "31+"
        if mode == "midrange_calendar":
            day = number(row["availability_365"])
            if day is None:
                return nan
            x = min(365,max(0,day))/365
            return 4*x*(1-x)
        if mode == "private_portfolio":
            size = number(row["calculated_host_listings_count"])
            return log1p(size) if row["room_type"]=="Private room" and size is not None and size>=0 else 0
        if mode == "room_bath":
            baths = number(row["baths"])
            band = "missing" if baths is None or baths < 0 else "0" if baths==0 else "0-1" if baths<=1 else "1-2" if baths<=2 else "2+"
            return f"{row['room_type'] or 'missing'}|{band}"
        raise ValueError(mode)

    return transform


def cell_room_share(rows):
    from collections import Counter
    from math import floor
    from core.agent_features import number

    def cell(row):
        lat, lon = number(row["latitude"]), number(row["longitude"])
        return (floor(lat*100),floor(lon*100)) if lat is not None and lon is not None else None

    totals, by_cell, rooms = Counter(), Counter(), Counter()
    for row in rows:
        label, c = row["room_type"], cell(row)
        if label:
            rooms[label] += 1
            if c is not None:
                totals[c] += 1
                by_cell[c,label] += 1
    n = sum(rooms.values())

    def transform(row, is_train):
        label,c = row["room_type"],cell(row)
        if not label or c is None:
            return nan
        exclude = int(is_train)
        p = (rooms[label]-exclude)/max(1,n-exclude)
        return (by_cell[c,label]-exclude+10*p)/(totals[c]-exclude+10)

    return transform


OPERATORS.update({
    "agent_review_age_cap_v1": (("last_review",),review_age,(730,)),
    "agent_review_age_v1": (("last_review",),review_age,(0,)),
    "agent_cell_room_share_v1": (("latitude","longitude","room_type"),cell_room_share,()),
})
for mode, columns in {
    "license_state": ("license",), "license_format": ("license",),
    "stay_tier": ("minimum_nights",), "midrange_calendar": ("availability_365",),
    "private_portfolio": ("room_type","calculated_host_listings_count"),
    "room_bath": ("room_type","baths"),
}.items():
    OPERATORS[f"agent_{mode}_v1"] = (columns,semantic_feature,(mode,))


def review_interaction(rows, mode):
    from datetime import date
    from core.agent_features import number

    def parse(row):
        try:
            return date.fromisoformat(row["last_review"])
        except ValueError:
            return None

    latest = max((d for row in rows if (d := parse(row)) is not None), default=None)

    def transform(row, _):
        d = parse(row)
        if latest is None or d is None:
            return 0.0
        age = (latest-d).days
        if mode == "open":
            return float(number(row["availability_365"]) == 365 and 0 <= age <= 90)
        n = number(row["number_of_reviews_ltm"])
        return log1p(min(730,max(0,age))) if n is not None and n >= 5 else 0.0

    return transform


def capacity_profile(rows):
    from core.agent_features import number

    def transform(row, _):
        beds,baths = (number(row[key]) for key in ("beds","baths"))
        bedrooms = 0 if row["bedrooms"].strip()=="Studio" else number(row["bedrooms"])
        if None in (beds,baths,bedrooms) or min(beds,baths,bedrooms) < 0:
            return nan
        return (beds-bedrooms)/(1+baths)

    return transform


def room_surprisal(rows):
    from collections import Counter
    from math import log
    room = Counter(r["room_type"] for r in rows if r["room_type"])
    local = Counter(r["neighbourhood"] for r in rows if r["room_type"])
    pairs = Counter((r["neighbourhood"],r["room_type"]) for r in rows if r["room_type"])
    total = sum(room.values())

    def transform(row, is_train):
        label, area = row["room_type"],row["neighbourhood"]
        offset = int(is_train)
        count = room[label]-offset
        if count <= 0 or total <= offset:
            return nan
        prior = count/(total-offset)
        return -log((pairs[area,label]-offset+10*prior)/(local[area]-offset+10))

    return transform


OPERATORS.update({
    "agent_review_age_active_v1": (("last_review","number_of_reviews_ltm"),review_interaction,("activity",)),
    "agent_recent_full_calendar_v1": (("last_review","availability_365"),review_interaction,("open",)),
    "agent_signed_capacity_profile_v1": (("beds","bedrooms","baths"),capacity_profile,()),
    "agent_neighborhood_room_surprisal_v1": (("neighbourhood","room_type"),room_surprisal,()),
})


def merged_tier(rows):
    tier = semantic_feature(rows,"stay_tier")
    def transform(row, training):
        value = tier(row,training)
        return "30+" if value in {"30","31+"} else value
    return transform


def stay_within_tier(rows):
    tier = semantic_feature(rows,"stay_tier")
    def project(row):
        return {**row,"tier":tier(row,False)}
    fit = group_deviation([project(r) for r in rows],"minimum_nights",(("tier",),),20,True)
    return lambda r,t: fit(project(r),t)


def age_long_stay(rows):
    from core.agent_features import number
    from statistics import median
    age = review_age(rows,0)
    clipped = log1p(730)
    values = [min(v,clipped) for row in rows if (v:=age(row,True))==v]
    center = median(values) if values else 0

    def transform(row, training):
        nights, value = number(row["minimum_nights"]),age(row,training)
        return min(value,clipped)-center if nights is not None and nights>=30 and value==value else 0.0
    return transform


def recent_established(rows):
    from core.agent_features import number
    age = review_age(rows,0)
    return lambda row,training: float(age(row,training)<=log1p(30)
                                      and (number(row["number_of_reviews"]) or 0)>=20)


def thin_review_calendar(rows):
    from core.agent_features import number
    def transform(row,_):
        a,n=(number(row[k]) for k in ("availability_365","number_of_reviews"))
        return log1p(a)/(1+log1p(n)) if a is not None and n is not None and 0<=a<=365 and n>=0 else nan
    return transform


OPERATORS.update({
 "agent_merged_stay_tier_v1": (("minimum_nights",),merged_tier,()),
 "agent_within_tier_stay_v1": (("minimum_nights",),stay_within_tier,()),
 "agent_long_stay_age_v1": (("last_review","minimum_nights"),age_long_stay,()),
 "agent_recent_established_v1": (("last_review","number_of_reviews"),recent_established,()),
 "agent_thin_review_calendar_v1": (("availability_365","number_of_reviews"),thin_review_calendar,()),
})


def extra_beds_room(rows):
    from core.agent_features import number
    extra = extra_beds(rows)
    def transform(row, training):
        beds = number(row["beds"])
        bedrooms = 0 if row["bedrooms"].strip()=="Studio" else number(row["bedrooms"])
        band = str(min(3,int(extra(row,training)))) if beds is not None and bedrooms is not None and min(beds,bedrooms)>=0 else "missing"
        return f"{row['room_type'] or 'missing'}|{band}"
    return transform


def final_scalar(rows, mode):
    from core.agent_features import number
    if mode == "recent_date":
        age = review_age(rows,0)
        return lambda row, training: float(age(row,training)<=log1p(30))

    def transform(row, _):
        if mode == "review_intensity":
            n,h = (number(row[k]) for k in ("number_of_reviews_ltm","calculated_host_listings_count"))
            return log1p(n)-log1p(h) if n is not None and n>=0 and h is not None and h>0 else nan
        if mode == "whole_week":
            nights = number(row["minimum_nights"])
            return float(nights is not None and nights>=7 and nights%7==0)
        beds,baths = (number(row[k]) for k in ("beds","baths"))
        return float(beds>=4 and baths<=1) if beds is not None and baths is not None and min(beds,baths)>=0 else nan
    return transform


OPERATORS.update({
 "agent_extra_beds_room_v1": (("room_type","beds","bedrooms"),extra_beds_room,()),
 "agent_recent_date_v1": (("last_review",),final_scalar,("recent_date",)),
 "agent_review_intensity_v1": (("number_of_reviews_ltm","calculated_host_listings_count"),final_scalar,("review_intensity",)),
 "agent_whole_week_v1": (("minimum_nights",),final_scalar,("whole_week",)),
 "agent_bath_constrained_v1": (("beds","baths"),final_scalar,("bath_constrained",)),
})

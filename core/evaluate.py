import hashlib
import json
import math
from statistics import mean


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def convert(values, target, *, inverse=False):
    if target not in ("raw", "log1p"):
        raise ValueError("unknown target")
    transform = (math.expm1 if inverse else math.log1p) if target == "log1p" else float
    try:
        result = [transform(value) for value in values]
    except (ValueError, OverflowError) as error:
        raise ValueError("target outside finite transform domain") from error
    if not all(map(math.isfinite, result)):
        raise ValueError("non-finite target or prediction")
    return result


def thresholds(train_prices):
    prices = sorted(convert(train_prices, "raw"))
    if not prices:
        raise ValueError("empty training prices")

    def linear(q):
        position = (len(prices) - 1) * q
        lower, upper = math.floor(position), math.ceil(position)
        return prices[lower] + (prices[upper] - prices[lower]) * (position - lower)

    return tuple(linear(q) for q in (.50, .90, .99))


def index(rows):
    indexed = {}
    for key, value in rows:
        if not isinstance(key, str) or not key or key in indexed:
            raise ValueError("invalid or duplicate ID")
        indexed[key] = value
    return indexed


def metrics(pairs):
    if not pairs:
        return dict(n=0, mae=None, rmse=None, r2=None, bias=None)
    actual = [y for y, _ in pairs]
    errors = [p - y for y, p in pairs]
    mse = mean(e * e for e in errors)
    average = mean(actual)
    variance = mean((y - average) ** 2 for y in actual)
    result = dict(n=len(pairs), mae=mean(map(abs, errors)), rmse=math.sqrt(mse),
                  r2=(1 - mse / variance) if variance else None, bias=mean(errors))
    if any(value is not None and not math.isfinite(value) for value in result.values()):
        raise ValueError("metric overflow")
    return result


def evaluate(labels, predictions, cutoffs, target, protocol):
    actual, predicted = index(labels), index(predictions)
    if not actual or actual.keys() != predicted.keys():
        raise ValueError("predictions must cover exactly the validation IDs")
    a, b, c = cutoffs
    if not all(map(math.isfinite, cutoffs)) or not a <= b <= c:
        raise ValueError("invalid cutoffs")
    ids = sorted(actual)
    usd = convert((predicted[key] for key in ids), target, inverse=True)
    groups = {key: [] for key in ("below_p50", "p50_p90", "p90_p99", "p99_plus")}
    pairs = list(zip(convert((actual[key] for key in ids), "raw"), usd, strict=True))
    for y, p in pairs:
        group = "below_p50" if y < a else "p50_p90" if y < b else "p90_p99" if y < c else "p99_plus"
        groups[group].append((y, p))
    return {"protocol_hash": digest({"protocol": protocol, "cutoffs": cutoffs}),
            "threshold_hash": digest(cutoffs), "overall": metrics(pairs),
            "groups": {name: metrics(group) for name, group in groups.items()},
            "search_eligible": bool(groups["p90_p99"])}

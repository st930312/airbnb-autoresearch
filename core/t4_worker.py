"""Fixed T4 worker. The sandbox supplies only train and validation features."""
import argparse
import json
import math
from pathlib import Path

from core.agent_exploration import EXPLORATION_CATEGORICAL
from core.agent_features import OPERATORS, fit_agent_feature
from core.baseline import fit_schema, transform
from core.benchmark import read_csv
from core.evaluate import convert

PROJECTIONS = {"drop_raw_minimum_nights": "minimum_nights"}

T4_FEATURES = ("rating_confidence", "numeric_bedrooms", "minimum_nights_30")
FEATURES = T4_FEATURES + ("stay_bands", "review_support", "beds_per_bedroom")
FORMAL_FEATURES = FEATURES + (
    "recent_review_share", "host_portfolio_band", "availability_band",
    "geo_grid_lat", "geo_grid_lon", "beds_per_bath", "reviews_per_available_night",
    "minimum_nights_log",
)



def extra_feature(name, row):
    if name == "rating_confidence":
        rating = row["rating"].strip()
        if rating in {"", "No rating", "New"}:
            return math.nan
        reviews = float(row["number_of_reviews"])
        return (reviews * float(rating) + 10 * 4.5) / (reviews + 10)
    if name == "numeric_bedrooms":
        value = row["bedrooms"].strip()
        if value == "Studio":
            return 0.0
        if value in {"", "Not specified"}:
            return math.nan
        return float(value)
    if name == "minimum_nights_30":
        return float(float(row["minimum_nights"]) >= 30)
    if name == "stay_bands":
        value = float(row["minimum_nights"])
        return float(sum(value >= boundary for boundary in (2, 7, 30)))
    if name == "review_support":
        reviews = float(row["number_of_reviews"])
        rating_present = row["rating"].strip() not in {"", "No rating", "New"}
        return float(sum(reviews >= boundary for boundary in (1, 5, 20)) + 4 * rating_present)
    if name == "beds_per_bedroom":
        bedrooms = extra_feature("numeric_bedrooms", row)
        beds = row["beds"].strip()
        if math.isnan(bedrooms) or not beds:
            return math.nan
        return float(beds) / max(bedrooms, 1)
    if name == "recent_review_share":
        return numeric(row, "number_of_reviews_ltm") / max(1, numeric(row, "number_of_reviews"))
    if name == "host_portfolio_band":
        return band(numeric(row, "calculated_host_listings_count"), (2, 5, 20))
    if name == "availability_band":
        return band(numeric(row, "availability_365"), (1, 30, 90, 180, 300))
    if name == "geo_grid_lat":
        value = numeric(row, "latitude")
        return math.floor(value * 200) if math.isfinite(value) else math.nan
    if name == "geo_grid_lon":
        value = numeric(row, "longitude")
        return math.floor(value * 200) if math.isfinite(value) else math.nan
    if name == "beds_per_bath":
        return numeric(row, "beds") / max(1, numeric(row, "baths"))
    if name == "reviews_per_available_night":
        return numeric(row, "number_of_reviews_ltm") / max(1, numeric(row, "availability_365"))
    if name == "minimum_nights_log":
        return math.log1p(numeric(row, "minimum_nights"))
    raise ValueError("unknown feature")


def numeric(row, key):
    try:
        return float(row[key])
    except (TypeError, ValueError):
        return math.nan


def band(value, thresholds):
    return float(sum(value >= cutoff for cutoff in thresholds)) if math.isfinite(value) else math.nan


def execute(branch, features, overrides=None):
    import time

    from catboost import CatBoostRegressor, __version__

    train = read_csv(Path("/input/train.csv"))
    valid = read_csv(Path("/input/valid_X.csv"))
    schema = fit_schema(train)
    drop = {PROJECTIONS[name] for name in features if name in PROJECTIONS}
    features = [name for name in features if name not in PROJECTIONS]
    retained = tuple(name for name in schema.fields if name not in drop)
    selected = [i for i, name in enumerate(schema.fields) if name not in drop]
    fitted = {name: fit_agent_feature(name, train) for name in features if name in OPERATORS}
    matrices = []
    for is_train, rows in ((True, train), (False, valid)):
        matrix = [[row[i] for i in selected] for row in transform(rows, schema)]
        for vector, row in zip(matrix, rows, strict=True):
            vector.extend(fitted[name](row, is_train) if name in fitted else extra_feature(name, row)
                          for name in features)
        matrices.append(matrix)
    train_x, valid_x = matrices
    config = json.loads(Path("/project/configs/catboost_fixed.json").read_text())
    config.pop("status")
    config.update(thread_count=2, verbose=False, allow_writing_files=False)
    if overrides is not None:
        allowed = {"iterations", "depth", "learning_rate", "l2_leaf_reg", "random_strength",
                   "subsample", "loss_function", "bootstrap_type", "grow_policy", "boosting_type"}
        # Optuna-100 expanded space (copy only, 2026-12-12): loss_function MAE is a
        # protocol change vs fixed RMSE — every MAE trial must be flagged in the report.
        if set(overrides) - allowed:
            raise ValueError("unsupported tuning override")
        config.update(overrides)
    target = "log1p" if branch == "B2" else "raw"
    y = convert((float(row["price"]) for row in train), target)
    model = CatBoostRegressor(**config)
    started = time.monotonic()
    special = [len(retained)+i for i, name in enumerate(features) if name in EXPLORATION_CATEGORICAL]
    model.fit(train_x, y, cat_features=[retained.index(key) for key in schema.categorical if key in retained] + special)
    fit_seconds = time.monotonic() - started
    preds = model.predict(valid_x, thread_count=2)
    model.save_model("/output/model.cbm")
    output = {"target": target, "config": config, "effective_config": model.get_all_params(),
              "catboost": __version__, "fit_seconds": fit_seconds, "schema": retained + tuple(features),
              "predictions": [(row["id"], float(value)) for row, value in zip(valid, preds, strict=True)]}
    print(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", choices=("B1", "B2"))
    parser.add_argument("feature", nargs="+", choices=(*FORMAL_FEATURES, *OPERATORS, *PROJECTIONS))
    parser.add_argument("--model-overrides", type=json.loads)
    args = parser.parse_args()
    if len(set(args.feature)) != len(args.feature):
        parser.error("duplicate features")
    execute(args.branch, args.feature, args.model_overrides)

"""Fixed T4 worker. The sandbox supplies only train and validation features."""
import argparse
import json
import math
from pathlib import Path

from core.baseline import fit_schema, transform
from core.benchmark import read_csv
from core.evaluate import convert

T4_FEATURES = ("rating_confidence", "numeric_bedrooms", "minimum_nights_30")
FEATURES = T4_FEATURES + ("stay_bands", "review_support", "beds_per_bedroom")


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
    raise ValueError("unknown feature")


def execute(branch, features):
    import time

    from catboost import CatBoostRegressor, __version__

    train = read_csv(Path("/input/train.csv"))
    valid = read_csv(Path("/input/valid_X.csv"))
    schema = fit_schema(train)
    matrices = []
    for rows in (train, valid):
        matrix = transform(rows, schema)
        for vector, row in zip(matrix, rows, strict=True):
            vector.extend(extra_feature(feature, row) for feature in features)
        matrices.append(matrix)
    train_x, valid_x = matrices
    config = json.loads(Path("/project/configs/catboost_fixed.json").read_text())
    config.pop("status")
    config.update(thread_count=2, verbose=False, allow_writing_files=False)
    target = "log1p" if branch == "B2" else "raw"
    y = convert((float(row["price"]) for row in train), target)
    model = CatBoostRegressor(**config)
    started = time.monotonic()
    model.fit(train_x, y, cat_features=[schema.fields.index(key) for key in schema.categorical])
    fit_seconds = time.monotonic() - started
    preds = model.predict(valid_x, thread_count=2)
    model.save_model("/output/model.cbm")
    output = {"target": target, "config": config, "effective_config": model.get_all_params(),
              "catboost": __version__, "fit_seconds": fit_seconds, "schema": schema.fields + tuple(features),
              "predictions": [(row["id"], float(value)) for row, value in zip(valid, preds, strict=True)]}
    print(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", choices=("B1", "B2"))
    parser.add_argument("feature", nargs="+", choices=FEATURES)
    args = parser.parse_args()
    if len(set(args.feature)) != len(args.feature):
        parser.error("duplicate features")
    execute(args.branch, args.feature)

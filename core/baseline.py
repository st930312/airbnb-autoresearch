"""Shared, train-fitted input adapter for the two eventual CatBoost branches."""
from dataclasses import dataclass
from math import isfinite, nan
from statistics import median

EXCLUDED = {"id", "name", "host_id", "host_name", "price", "split", "note"}
CATEGORICAL = {"neighbourhood_group", "neighbourhood", "room_type", "last_review",
               "license", "rating", "bedrooms", "baths"}


@dataclass(frozen=True)
class Schema:
    fields: tuple[str, ...]
    categorical: tuple[str, ...]
    missing_tokens: dict[str, str]


def fit_schema(train):
    if not train:
        raise ValueError("empty training data")
    fields = tuple(key for key in train[0] if key not in EXCLUDED)
    categorical = tuple(key for key in fields if key in CATEGORICAL)
    tokens = {}
    for key in categorical:
        observed = {row[key] for row in train}
        token = "__MISSING__"
        while token in observed:
            token += "_"
        tokens[key] = token
    return Schema(fields, categorical, tokens)


def transform(rows, schema):
    features = []
    for row in rows:
        if set(row) - EXCLUDED != set(schema.fields):
            raise ValueError("baseline feature schema mismatch")
        vector = []
        for key in schema.fields:
            value = row[key]
            if key in schema.missing_tokens:
                token = schema.missing_tokens[key]
                if value == token:
                    raise ValueError("observed category collides with fitted missing token")
                vector.append(token if value in (None, "") else str(value))
            elif value in (None, ""):
                vector.append(nan)
            else:
                numeric = float(value)
                if not isfinite(numeric):
                    raise ValueError("non-finite numeric feature")
                vector.append(numeric)
        features.append(vector)
    return features


def median_predict(train_prices, validation_ids):
    value = median(train_prices)
    if not isfinite(value):
        raise ValueError("non-finite training median")
    return [(key, value) for key in validation_ids]

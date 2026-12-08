"""Train-only fitting with label-free transforms and explicit ID alignment."""
import math


def validate(rows, ids, fields):
    if list(rows) != ids or len(ids) != len(set(ids)):
        raise ValueError("changed row IDs or order")
    for row in rows.values():
        if row.keys() != fields:
            raise ValueError("operator output schema mismatch")
        for value in row.values():
            if value is not None and not isinstance(value, str):
                if type(value) not in (float, int) or math.isinf(value):
                    raise ValueError("invalid feature value")


def fit_transform(resolved, train, labels, valid):
    if not train or train.keys() != labels.keys():
        raise ValueError("training label alignment mismatch")
    train_ids, valid_ids = list(train), list(valid)
    if set(train_ids).intersection(valid_ids):
        raise ValueError("train/validation overlap")
    fields = set(next(iter(train.values())))
    validate(train, train_ids, fields)
    validate(valid, valid_ids, fields)
    states = []
    for operator, params in resolved:
        fields.update(operator.writes)
        fitted = operator.factory(**params)
        if operator.needs_y:
            # The basic T2 runner rejects supervised operators until a trusted
            # out-of-fold engine supplies their training features.
            raise ValueError("supervised operators require a trusted OOF implementation")
        fitted.fit(train)
        train = fitted.transform(train)
        valid = fitted.transform(valid)
        validate(train, train_ids, fields)
        validate(valid, valid_ids, fields)
        states.append(fitted.state())
    return train, valid, states

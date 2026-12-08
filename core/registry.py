from dataclasses import dataclass
from math import isfinite

from core.evaluate import digest

FORBIDDEN = {"id", "price", "split", "note"}


@dataclass(frozen=True)
class Operator:
    family: str
    code_hash: str
    reads: tuple
    writes: tuple
    params: dict
    factory: object
    requires: tuple = ()
    conflicts: tuple = ()
    needs_y: bool = False
    train_only: bool = False
    row_preserving: bool = True
    cost: str = "low"


class Registry:
    def __init__(self):
        self.entries = {}

    def register(self, key, operator):
        if key in self.entries:
            raise ValueError("operator version already registered")
        if FORBIDDEN.intersection((*operator.reads, *operator.writes)):
            raise ValueError("operator references protected columns")
        self.entries[key] = operator

    def resolve(self, genome, fields):
        if set(genome) != {"schema_version", "target", "operators"} or genome["schema_version"] != 1:
            raise ValueError("invalid genome schema")
        target = genome["target"]
        if set(target) != {"type", "params"} or target["type"] not in {"raw", "log1p"} or target["params"] != {}:
            raise ValueError("invalid target")
        if FORBIDDEN.intersection(fields):
            raise ValueError("protected field in features")
        available, seen, resolved = set(fields), {}, []
        for spec in genome["operators"]:
            if set(spec) != {"id", "version", "params"}:
                raise ValueError("invalid operator specification")
            key = (spec["id"], spec["version"])
            operator = self.entries.get(key)
            if operator is None or key in seen:
                raise ValueError("unknown or duplicate operator")
            if not set(operator.requires) <= seen.keys() or not set(operator.reads) <= available:
                raise ValueError("missing operator dependency or input")
            if any(previous in operator.conflicts or key in entry.conflicts for previous, entry in seen.items()):
                raise ValueError("conflicting operators")
            if operator.train_only or not operator.row_preserving:
                raise ValueError("train-only row operations require a separate interface")
            params = spec["params"]
            if set(params) != operator.params.keys():
                raise ValueError("operator parameters do not match schema")
            for name, (kind, low, high) in operator.params.items():
                value = params[name]
                if type(value) is not kind or not isfinite(value) or not low <= value <= high:
                    raise ValueError("invalid operator parameter")
            available.update(operator.writes)
            seen[key] = operator
            resolved.append((operator, params))
        return resolved


def cache_key(*, genome, code_hashes, model, protocol, data, split, environment, seed, stage, fold):
    return digest(dict(genome=genome, code_hashes=code_hashes, model=model, protocol=protocol,
                       data=data, split=split, environment=environment, seed=seed, stage=stage, fold=fold))

"""One trusted T3 trial. Accept only prepared train/validation inputs."""
import argparse
import csv
import json
import resource
import sys
import time
from pathlib import Path

from core.baseline import fit_schema, median_predict, transform
from core.data import sha
from core.evaluate import convert, digest, evaluate, index, thresholds


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def execute(prepared, branch, output):
    if output.exists():
        raise FileExistsError(output)
    paths = {name: prepared / (name + ".csv") for name in ("train", "valid_X", "valid_y")}
    manifest = json.loads((prepared / "manifest.json").read_text())
    input_hashes = {name: sha(path) for name, path in paths.items()}
    if any(manifest["output"][paths[name].name] != value for name, value in input_hashes.items()):
        raise ValueError("prepared data fingerprint mismatch")
    train, valid, validation_y = (read_csv(paths[key]) for key in paths)
    train_y = index((row["id"], float(row["price"])) for row in train)
    valid_y = index((row["id"], float(row["price"])) for row in validation_y)
    valid_ids = list(index((row["id"], None) for row in valid))
    if (len(train_y), len(valid_y), len(valid_ids)) != (14531, 3111, 3111):
        raise ValueError("unexpected train/validation size")
    if train_y.keys() & valid_y.keys() or valid_y.keys() != set(valid_ids):
        raise ValueError("train/validation misalignment")
    root = Path(__file__).resolve().parents[1]
    protocol = json.loads((root / "configs/protocol.json").read_text())
    cutoffs = thresholds(train_y.values())
    target = "log1p" if branch == "B2" else "raw"
    config, schema, model = {}, None, None
    version, effective = None, None
    start = time.monotonic()
    if branch == "B0":
        predictions = median_predict(train_y.values(), valid_ids)
        fit_seconds = time.monotonic() - start
    else:
        from catboost import CatBoostRegressor, __version__

        version = __version__
        config = json.loads((root / "configs/catboost_fixed.json").read_text())
        config.pop("status")
        config.update(thread_count=2, verbose=False, allow_writing_files=False)
        schema = fit_schema(train)
        train_x, valid_x = transform(train, schema), transform(valid, schema)
        model = CatBoostRegressor(**config)
        started_fit = time.monotonic()
        model.fit(train_x, convert(train_y.values(), target), cat_features=[
            schema.fields.index(field) for field in schema.categorical])
        fit_seconds = time.monotonic() - started_fit
        effective = model.get_all_params()
        predictions = list(zip(valid_ids, map(float, model.predict(valid_x, thread_count=2)), strict=True))
    metrics = evaluate(valid_y.items(), predictions, cutoffs, target, protocol)
    result = {"branch": branch, "target": target, "metrics": metrics, "thresholds": cutoffs,
              "train_n": len(train_y), "valid_n": len(valid_y), "input_hashes": input_hashes,
              "config": config, "effective_config": effective, "config_hash": digest(config),
              "prediction_hash": digest(predictions), "fit_seconds": fit_seconds,
              "benchmark_seconds": time.monotonic() - start,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "catboost": version, "python": sys.version}
    if schema is not None:
        result["schema"] = vars(schema)
    output.mkdir(parents=True)
    if model is not None:
        model_path = output / "model.cbm"
        model.save_model(str(model_path))
        result["model_hash"] = sha(model_path)
    (output / "metrics.json").write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("branch", choices=["B0", "B1", "B2"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = execute(args.prepared, args.branch, args.output)
    print(json.dumps(result, sort_keys=True, indent=2))

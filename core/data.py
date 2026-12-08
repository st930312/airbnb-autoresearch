"""Trusted preparation. Keep this entry point and its outputs outside search."""
import argparse
import csv
import hashlib
import json
import math
import tempfile
from collections import Counter
from pathlib import Path

EXPECTED = dict(train=14531, valid=3111, test=3111, excluded=5)
COLUMNS = ("id,name,host_id,host_name,neighbourhood_group,neighbourhood,latitude,"
           "longitude,room_type,price,minimum_nights,number_of_reviews,last_review,"
           "reviews_per_month,calculated_host_listings_count,availability_365,"
           "number_of_reviews_ltm,license,rating,bedrooms,beds,baths").split(",")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) != len(columns) or set(fields) != set(columns):
            raise ValueError(f"bad CSV header: {path.name}")
        rows = {}
        for row in reader:
            if None in row or None in row.values() or not row["id"] or row["id"] in rows:
                raise ValueError(f"malformed row or duplicate ID: {path.name}")
            rows[row["id"]] = row
        return rows


def prepare(raw_path, split_path, output, expected=EXPECTED):
    if output.exists():
        raise FileExistsError(output)
    raw, assignments = read(raw_path, COLUMNS), read(split_path, ["id", "split", "note"])
    counts = Counter(row["split"] for row in assignments.values())
    if raw.keys() != assignments.keys() or counts != expected:
        raise ValueError(f"split coverage or count mismatch: {dict(counts)}")
    for row in raw.values():
        price = float(row["price"])
        if not math.isfinite(price) or price <= -1:
            raise ValueError("price outside finite log1p domain")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        root = Path(staging) / "prepared"
        root.mkdir(mode=0o700)
        xs = [column for column in COLUMNS if column != "price"]
        for part, names, cols in (
            ("train", "train", COLUMNS), ("valid", "valid_X", xs),
            ("valid", "valid_y", ["id", "price"]), ("test", "test_X", xs),
            ("test", "test_y", ["id", "price"]),
        ):
            with (root / f"{names}.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, cols, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(raw[key] for key in sorted(raw) if assignments[key]["split"] == part)
        manifest = {"counts": dict(counts), "raw_rows": len(raw),
                    "input": {"raw": sha(raw_path), "split": sha(split_path)},
                    "output": {path.name: sha(path) for path in sorted(root.glob("*.csv"))}}
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        root.rename(output)
    return manifest


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for parameter in ("raw", "split", "output"):
        cli.add_argument(parameter, type=Path)
    args = cli.parse_args()
    print(json.dumps(prepare(args.raw, args.split, args.output), indent=2))

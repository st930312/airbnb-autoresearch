"""Replay the reviewed agent-suggested candidates with frozen CatBoost settings."""
import argparse
from pathlib import Path

from core.t4 import run

RAW_PARENT = ("geo_grid_lat", "minimum_nights_log", "stay_bands")
LOG_PARENT = ("numeric_bedrooms", "rating_confidence")
CYCLES = {
    1: ("agent_local_room_scarcity_750_v1", "agent_neighbourhood_bed_percentile_v1"),
    2: ("agent_local_room_mix_750_v1", "agent_relative_recent_reviews_v1"),
}

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("prepared", "baseline", "output"):
        cli.add_argument(label, type=Path)
    cli.add_argument("--round", required=True, type=int, choices=CYCLES)
    args = cli.parse_args()
    raw, log = CYCLES[args.round]
    run(args.prepared.resolve(), args.output.resolve(), args.baseline.resolve(),
        [("B1", (*RAW_PARENT, raw)), ("B2", (*LOG_PARENT, log))])

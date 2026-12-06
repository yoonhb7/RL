"""Replay the separately calibrated west-corridor scenarios with field-based signal timing."""

import argparse
import csv
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from scenario import ARMS, ROOT, field_rates
from west_model import make_network, simulate


def run_one(task):
    job, output = task
    values = simulate(job, output)
    return {
        "period": values["period"],
        "seed": values["seed"],
        "mode": values["mode"],
        "through_share": values["share"],
        **{f"{a}_veh_h": n for a, n in zip(ARMS, values["q"])},
        **{f"{a}_kmh": v for a, v in zip(ARMS, values["speeds"])},
        **{f"{a}_entered": v for a, v in zip(ARMS, values["entered"])},
        **{f"{a}_passed": v for a, v in zip(ARMS, values["passed"])},
        "junction_collisions": values["collisions"],
        "unfinished_vehicles": values["unfinished"],
        "ped_overlap_warnings": values.get("ped_overlap_warnings"),
        "unfinished_people": values.get("people_unfinished"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period", choices=("am", "night"), nargs="+", default=("am", "night"))
    parser.add_argument(
        "--profile", choices=("candidate", "same-volume", "previous"), default="same-volume"
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=range(3101, 3111))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--keep-episodes",
        action="store_true",
        help="Keep route, signal, trip and diagnostic files per seed",
    )
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds) or len(set(args.period)) != len(args.period):
        parser.error("Provide unique seeds and periods")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Use a new or empty results directory")
    out.mkdir(exist_ok=True, parents=True)
    if args.profile != "previous":
        make_network(out)
        shutil.copyfile(ROOT / "west_clock.csv", out / "clock.csv")
    selection = json.loads((ROOT / "west_profile.json").read_text())
    jobs = []
    for p in args.period:
        q = selection[p]["rates"] if args.profile == "candidate" else field_rates(p)
        mode = "uniform" if args.profile == "previous" else "observed"
        share = None if mode == "uniform" else selection[p]["through_share"]
        for seed in args.seeds:
            keep = out / f"{p}-{seed}" if args.keep_episodes and mode != "uniform" else None
            jobs.append(((p, q, seed, mode, share, str(out)), keep))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run_one, jobs))
    with (out / "episodes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

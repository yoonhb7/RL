"""Check observed and simulated speeds before training for all three periods."""

import argparse
from pathlib import Path
from statistics import mean

from pm_comparison import measure
from run import write_csv
from scenario import ARMS, NIGHT_PED_RATE, PED_RATE, RATES, ROOT, SITE_PERIODS, calibration


def run_period(out, period, seeds):
    rows = [measure(out, policy, None, seed, period)
            for policy in ("fixed", "rule") for seed in seeds]
    write_csv(out / "episodes.csv", rows)
    comparison = []
    for policy in ("fixed", "rule"):
        cases = [row for row in rows if row["policy"] == policy]
        for arm in ARMS:
            observed = float(calibration[period, arm]["observed_kmh"])
            values = [row[f"{arm}_speed_kmh"] for row in cases
                      if row[f"{arm}_speed_kmh"] is not None]
            speed = mean(values) if values else None
            comparison.append(dict(
                period=period, policy=policy, direction=arm, seeds=len(values),
                vehicles_per_hour=sum(RATES[period]),
                pedestrians_per_hour=NIGHT_PED_RATE if period == "night" else PED_RATE,
                observed_kmh=observed, simulated_kmh=speed,
                simulated_minus_observed_kmh=speed - observed if speed is not None else None,
            ))
    write_csv(out / "speeds.csv", comparison)
    print(f"{period}: completed {len(rows)} evaluations in {out}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/time-of-day-pilot")
    parser.add_argument("--period", choices=SITE_PERIODS, nargs="+", default=SITE_PERIODS)
    parser.add_argument("--seeds", nargs="+", type=int, default=(1001, 1002))
    args = parser.parse_args()
    missing = [period for period in args.period if period not in RATES]
    if missing:
        parser.error(f"Missing demand profiles: {missing}")
    for period in args.period:
        run_period(args.out / period, period, args.seeds)


if __name__ == "__main__":
    main()

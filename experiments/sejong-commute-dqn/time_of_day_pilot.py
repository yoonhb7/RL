"""Check observed and simulated speeds before training for all three periods."""

import argparse
from pathlib import Path
from statistics import mean

from field_signal import ENTRY_MODES
from pm_comparison import measure
from run import write_csv
from scenario import ARMS, NIGHT_PED_RATE, PED_RATE, RATES, ROOT, SITE_PERIODS, calibration, field_rates


def run_period(out, period, seeds, policies=("site-fixed",), ped_entry="protected", profile="calibrated"):
    rates = field_rates(period, profile) if policies == ("site-fixed",) else RATES[period]
    rows = [measure(out, policy, None, seed, period, ped_entry=ped_entry, direction_rates=rates)
            for policy in policies for seed in seeds]
    write_csv(out / "episodes.csv", rows)
    comparison = []
    for policy in policies:
        cases = [row for row in rows if row["policy"] == policy]
        for arm in ARMS:
            observed = float(calibration[period, arm]["observed_kmh"])
            values = [row[f"{arm}_speed_kmh"] for row in cases
                      if row[f"{arm}_speed_kmh"] is not None]
            speed = mean(values) if values else None
            links = [row[f"{arm}_link_kmh"] for row in cases
                     if policy == "site-fixed" and row[f"{arm}_link_kmh"] is not None]
            link_speed = mean(links) if links else None
            comparison.append(dict(
                period=period, policy=policy, direction=arm, seeds=len(values),
                vehicles_per_hour=sum(rates), approach_vehicles_per_hour=rates[ARMS.index(arm)],
                demand_profile=profile, observed_reference="october_20_weekdays",
                pedestrians_per_hour=NIGHT_PED_RATE if period == "night" else PED_RATE,
                observed_kmh=observed, simulated_kmh=speed,
                link_kmh=link_speed, link_minus_observed_kmh=link_speed-observed if links else None,
                simulated_minus_observed_kmh=speed - observed if speed is not None else None,
            ))
    write_csv(out / "speeds.csv", comparison)
    print(f"{period}: completed {len(rows)} evaluations in {out}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--period", choices=SITE_PERIODS, nargs="+", default=SITE_PERIODS)
    parser.add_argument("--seeds", nargs="+", type=int, default=(1001, 1002))
    parser.add_argument("--policy", choices=("site-fixed", "legacy-pair"), default="site-fixed")
    parser.add_argument("--ped-entry", choices=ENTRY_MODES, default="protected")
    parser.add_argument("--demand-profile", choices=("calibrated", "original"))
    args = parser.parse_args()
    profile = args.demand_profile or ("calibrated" if args.policy == "site-fixed" else "original")
    if args.policy == "legacy-pair" and profile != "original":
        parser.error("Calibrated demand belongs to the site-fixed signal")
    missing = [period for period in args.period if period not in RATES]
    if missing:
        parser.error(f"Missing demand profiles: {missing}")
    out = args.out or ROOT / "results" / f"time-of-day-{args.policy}-{args.ped_entry}-{profile}"
    for period in args.period:
        run_period(out / period, period, args.seeds,
                   ("fixed", "rule") if args.policy == "legacy-pair" else ("site-fixed",), args.ped_entry, profile)


if __name__ == "__main__":
    main()

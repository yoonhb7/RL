"""Compare controllers on one modeled 18:00–19:00 demand profile."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean

from run import ALGORITHMS, BASELINES, DEMAND_SEEDS, DURATION, STUDY, WARMUP, evaluate, load_agent, write_csv
from scenario import ARMS, RATES, ROOT, calibration

def measure(out, policy, model, seed, period="pm", collect_stops=False, ped_entry="protected", direction_rates=None):
    agent, metadata = load_agent(model) if model else (None, {})
    if model and metadata["algorithm"] != policy:
        raise ValueError(f"Unexpected algorithm in checkpoint {model}")
    reward, train_seed = metadata.get("reward", "-"), metadata.get("seed")

    folder = out / "work" / f"{period}-{policy}-{train_seed if train_seed is not None else '-'}-{seed}"
    pattern = "even" if period == "night" else "burst"
    case = period, sum(RATES[period] if direction_rates is None else direction_rates), pattern, seed, f"{period}-stress"
    tripinfo = folder / "tripinfo.xml" if collect_stops else None
    return evaluate(folder, policy, reward, train_seed, case, WARMUP, DURATION,
                    agent, tripinfo=tripinfo, ped_entry=ped_entry, direction_rates=direction_rates)


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["policy"]].append(row)
    summary = []
    metrics = ("att_s", "aql", "throughput", "ped_p95_s", "unfinished_v", "pending_v",
               *(f"{a}_speed_kmh" for a in ARMS))
    for policy, group in groups.items():
        averages = {m: mean(r[m] for r in group) if all(r[m] is not None for r in group)
                    else None for m in metrics}
        summary.append(dict(policy=policy, runs=len(group), **averages))
    baselines = next(r for r in summary if r["policy"] == "rule")
    for row in summary:
        for arm in ARMS:
            metric = f"{arm}_speed_kmh"
            row[f"{arm}_topis_kmh"] = float(calibration["pm", arm]["observed_kmh"])
            row[f"{arm}_change_vs_rule_kmh"] = (
                row[metric] - baselines[metric]
                if row[metric] is not None and baselines[metric] is not None else None
            )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/pm-focus-cits-202610")
    parser.add_argument("--study", type=Path, default=STUDY)
    parser.add_argument("--train-seeds", nargs="+", type=int, default=(42, 43, 44))
    args = parser.parse_args()
    models = [(policy, args.study / f"{policy}-A-{seed}/model.pt")
              for policy in ALGORITHMS for seed in args.train_seeds]
    for _, model in models:
        if not model.is_file():
            parser.error(f"Missing checkpoint: {model}")
    rows = []
    for policy, model in ([(name, None) for name in BASELINES] + models):
        for seed in DEMAND_SEEDS:
            rows.append(measure(args.out, policy, model, seed))
        print(f"Completed {model.parent.name if model else policy}", flush=True)
    write_csv(args.out / "episodes.csv", rows)
    write_csv(args.out / "comparison.csv", summarize(rows))


if __name__ == "__main__":
    main()

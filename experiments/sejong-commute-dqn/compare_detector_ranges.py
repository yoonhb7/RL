"""Pair detector-range benchmark results and verify the shared simulation inputs."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from field_study import CASES, digest, settings_for, simulation
from run import BASELINES, prepare, write_csv


KEYS = ("case", "policy", "tr_seed", "demand_seed")
METRICS = (
    "throughput", "att_s", "aql", "vehicle_stop_seconds", "ped_p95_s", "ped_max_s",
    "uncrossed_p", "unfinished_v", "vehicles_never_inserted", "pending_vehicles_at_hour",
    "junction_collisions", "ped_overlap_warnings", "first_choices", "first_advances",
    *(f"{arm}_link_{metric}" for arm in "NESW" for metric in ("kmh", "passed", "by_end")),
)


def read_evaluation(folder):
    with (folder / "evaluation.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = {tuple(row[key] for key in KEYS): row for row in csv.DictReader(file)}
    return rows


def input_hashes(study):
    inputs = study / "inputs"
    paths = [inputs / name for name in ("site.net.xml", "west.net.xml")]
    paths.extend(inputs / period / file for period in ("am", "pm", "night")
                 for file in ("field.add.xml", "passage.add.xml"))
    paths.extend(inputs.rglob("*.rou.xml"))
    return {str(path.relative_to(inputs)): digest(path) for path in sorted(paths)}


def control_without_range(schema):
    other = {"version", "upstream_detector_end_m", "upstream_normalization", "control_settings"}
    result = {k: v for k, v in schema.items() if k not in other}
    result["control_settings"] = {k: v for k, v in schema["control_settings"].items() if k != "upstream_limits_m"}
    return result


def warmup_hash(study, cfg, case, seed, logs):
    """Compare the physical state without including range-dependent observations."""
    with simulation(study / "inputs", case, seed, cfg["warmup_s"], cfg["horizon_s"], "fixed", logs,
                    settings=settings_for(cfg["schema"])) as env:
        prepare(env)
        c = env.c
        state = dict(
            signals=[(i, c.trafficlight.getPhase(i), c.trafficlight.getSpentDuration(i),
                      c.trafficlight.getNextSwitch(i), c.trafficlight.getRedYellowGreenState(i))
                     for i in sorted(c.trafficlight.getIDList())],
            vehicles=[(i, c.vehicle.getLaneID(i), c.vehicle.getLanePosition(i), c.vehicle.getSpeed(i))
                      for i in sorted(c.vehicle.getIDList())],
            pedestrians=[(i, c.person.getRoadID(i), c.person.getPosition(i), c.person.getSpeed(i))
                         for i in sorted(env.active_people)],
            pending=sorted(env.pending),
        )
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def paired_rows(old, new):
    if old.keys() != new.keys():
        raise ValueError("The studies have different case/policy/seed pairs")
    for key, before in old.items():
        after = new[key]
        if before["demand_sha256"] != after["demand_sha256"]:
            raise ValueError(f"Demand differs at {key}")
        if before["policy"] in BASELINES and any(before[k] != after[k] for k in before if k != "warmup_sha256"):
            raise ValueError(f"Fixed or actuated policy changed at {key}")
        row = dict(zip(KEYS, key))
        for metric in METRICS:
            a = float(before[metric]) if before[metric] else None
            b = float(after[metric]) if after[metric] else None
            row.update({f"before_{metric}": a, f"after_{metric}": b,
                        f"delta_{metric}": b - a if a is not None and b is not None else None})
        yield row


def group_summary(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["case"], row["policy"]].append(row)
    for (case, policy), group in groups.items():
        row = dict(case=case, policy=policy, paired_runs=len(group))
        for metric in METRICS:
            for kind in ("before", "after", "delta"):
                key = f"{kind}_{metric}"
                available = [r[key] for r in group if r[key] is not None]
                row[key] = mean(available) if available else None
        changes = [r["delta_throughput"] for r in group]
        row.update(throughput_up=sum(x > 0 for x in changes), throughput_down=sum(x < 0 for x in changes),
                   delta_throughput_min=min(changes), delta_throughput_max=max(changes))
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--extended", type=Path, required=True)
    parser.add_argument("--repeat-baseline", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    baseline, extended, out = args.baseline.resolve(), args.extended.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    before, after = [json.loads((study / "config.json").read_text()) for study in (baseline, extended)]
    changed_config = {"schema", "sensor_plan_sha256"}
    if {k: v for k, v in before.items() if k not in changed_config} != {
            k: v for k, v in after.items() if k not in changed_config}:
        raise ValueError("Benchmark settings outside the detector schema changed")
    if control_without_range(before["schema"]) != control_without_range(after["schema"]):
        raise ValueError("The control schema changed beyond the detector ranges")
    inputs = input_hashes(baseline)
    if inputs != input_hashes(extended):
        raise ValueError("The road network, signals or route files differ")
    old_eval, new_eval = read_evaluation(baseline), read_evaluation(extended)
    pairs = list(paired_rows(old_eval, new_eval))
    exact_replay = None
    if args.repeat_baseline:
        repeated = read_evaluation(args.repeat_baseline)
        exact_replay = sum(repeated.get(key) == row for key, row in old_eval.items())
        if exact_replay != len(old_eval) or repeated.keys() != old_eval.keys():
            raise ValueError("The repeated baseline did not match the saved baseline")
    starts = {}
    for case in CASES:
        for seed in before["evaluation_seeds"]:
            key = f"{case}-{seed}"
            a = warmup_hash(baseline, before, case, seed, out / "warmup" / key / "baseline")
            b = warmup_hash(extended, after, case, seed, out / "warmup" / key / "extended")
            if a != b:
                raise ValueError(f"Physical warm-up state differs at {key}")
            starts[key] = a
    write_csv(out / "paired.csv", pairs)
    write_csv(out / "summary.csv", list(group_summary(pairs)))
    verification = dict(input_file_sha256=inputs, physical_warmup_sha256=starts, matched_pairs=len(pairs),
                        baseline_reproduced_rows=exact_replay,
                        fixed_and_actuated_identical_rows=sum(row["policy"] in BASELINES for row in pairs))
    (out / "verification.json").write_text(json.dumps(verification, indent=2) + "\n")
    print(f"{len(pairs)} matched detector-range pairs in {out}", flush=True)


if __name__ == "__main__":
    main()

"""Measure stopped-queue reach on the Children's Grand Park Station approach lanes."""

import argparse
import csv
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import numpy as np

from field_control import field_layout
from field_study import build_routes, period_of, route_path, settings_for, simulation
from run import ALGORITHMS, BASELINES, load_agent, prepare, write_csv
from sensor_plan import STOP_SPEED_M_S, UPSTREAM_M, lane_distances


TARGETS = {"am560": ("N", "E"), "am180": ("N", "E"), "pm": ("S",)}
ENTRY_MARGIN_M = 10


def measure(env, sections):
    """Report the farthest rear of a stopped vehicle, in each modeled approach."""
    lanes = env.c.lane
    vehicles = env.c.vehicle
    for arm, pieces in sections.items():
        tail, near_entry, total, outside = 0.0, 0, 0, 0
        limit = max(offset + length for offset, length in pieces.values())
        for lane, (offset, length) in pieces.items():
            if not lanes.getLastStepHaltingNumber(lane):
                continue
            for ident in lanes.getLastStepVehicleIDs(lane):
                if vehicles.getSpeed(ident) >= STOP_SPEED_M_S:
                    continue
                front = offset + length - vehicles.getLanePosition(ident)
                rear = front + vehicles.getLength(ident)
                tail = max(tail, rear)
                near_entry |= rear >= limit - ENTRY_MARGIN_M
                total += 1
                outside += front > UPSTREAM_M
        yield dict(arm=arm, tail_m=round(tail, 2), approach_limit_m=round(limit, 2),
                   any_stop_near_entry=int(near_entry), stopped=total, stopped_beyond_200m=outside)


def snapshot(inputs, case, demand_seed, policy, train_seed, agent, cfg, out):
    period = period_of(case)
    net = inputs / ("site.net.xml" if period == "pm" else "west.net.xml")
    layout, tree = field_layout(net), ET.parse(net)
    sections = {arm: lane_distances(tree, set(layout["lanes"][arm]), arm) for arm in TARGETS[case]}
    settings = settings_for(cfg["schema"])
    metadata = dict(case=case, policy=policy, train_seed=train_seed, demand_seed=demand_seed)
    rows = []
    with simulation(inputs, case, demand_seed, policy=policy, folder=out,
                    warmup=cfg["warmup_s"], duration=cfg["horizon_s"], settings=settings) as env:
        prepare(env)

        def record(env):
            if env.time < env.end:
                rows.extend(dict(**metadata, time_s=env.time, **sample) for sample in measure(env, sections))

        record(env)
        env.trace = record
        while env.time < env.end:
            action = 0
            if policy == "rule":
                action = env.rule()
            elif agent is not None:
                action = agent.act(env.observations(), env.mask())
            env.step(action, "A", env.end)
    return rows


def run_policy(task):
    study, inputs, seeds, policy, train_seed, cfg, logs = task
    agent = None
    label = policy if train_seed is None else f"{policy}-{train_seed}"
    if train_seed is not None:
        agent, _ = load_agent(study / label / "model.pt", cfg["schema"])
    return [row for case in TARGETS for seed in seeds
            for row in snapshot(inputs, case, seed, policy, train_seed, agent, cfg, logs / label / f"{case}-{seed}")]


def summarize(rows, group_by):
    groups = {}
    for row in rows:
        key = tuple(row[column] for column in group_by)
        groups.setdefault(key, []).append(row)
    for key, group in groups.items():
        tails = [row["tail_m"] for row in group]
        peak = max(group, key=lambda row: row["tail_m"])
        stopped = sum(row["stopped"] for row in group)
        outside = sum(row["stopped_beyond_200m"] for row in group)
        yield dict(zip(group_by, key), samples=len(group), approach_limit_m=peak["approach_limit_m"],
                   median_m=round(float(np.quantile(tails, 0.5)), 2),
                   p95_m=round(float(np.quantile(tails, 0.95)), 2), max_m=peak["tail_m"],
                   max_train_seed=peak["train_seed"], max_demand_seed=peak["demand_seed"], max_time_s=peak["time_s"],
                   share_seconds_tail_beyond_200m=sum(x > UPSTREAM_M for x in tails) / len(group),
                   share_stopped_beyond_200m=outside / stopped if stopped else 0.0,
                   seconds_within_10m_of_entry=sum(row["any_stop_near_entry"] for row in group))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--demand-seeds", type=int, nargs="+")
    parser.add_argument("--workers", type=int, default=11)
    args = parser.parse_args()
    study, out = args.study.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cfg = json.loads((study / "config.json").read_text(encoding="utf-8"))
    seeds = args.demand_seeds or cfg["evaluation_seeds"]
    inputs_study = study / "inputs"
    with TemporaryDirectory() as tmp:
        inputs = Path(tmp)
        for filename in ("site.net.xml", "west.net.xml"):
            (inputs / filename).symlink_to(inputs_study / filename)
        for period in ("am", "pm"):
            (inputs / period).mkdir()
            for filename in ("field.add.xml", "passage.add.xml", "area.add.xml", "sensor_plan.json"):
                (inputs / period / filename).symlink_to(inputs_study / period / filename)
        for case in TARGETS:
            for seed in seeds:
                start, target = route_path(inputs_study, case, seed), route_path(inputs, case, seed)
                if start.exists():
                    target.parent.mkdir(exist_ok=True)
                    target.symlink_to(start)
                else:
                    build_routes(inputs, case, seed, cfg["warmup_s"], cfg["horizon_s"])
        policies = [(p, None) for p in BASELINES]
        policies.extend((p, seed) for p in ALGORITHMS for seed in cfg["train_seeds"])
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            tasks = [(study, inputs, seeds, p, t, cfg, out / "logs") for p, t in policies]
            rows = [row for result in pool.map(run_policy, tasks) for row in result]
    with gzip.open(out / "queue_trace.csv.gz", "wt", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    write_csv(out / "queue_by_policy.csv", list(summarize(rows, ("case", "arm", "policy"))))
    write_csv(out / "queue_by_run.csv", list(summarize(rows, ("case", "arm", "policy", "train_seed", "demand_seed"))))
    print(f"{len(rows)} one-second observations in {out}", flush=True)


if __name__ == "__main__":
    main()

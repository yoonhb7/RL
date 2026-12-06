"""Replay saved detector-range actions and measure signal allocation and directional service."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path
from statistics import mean, quantiles
from xml.etree import ElementTree as ET

from compare_detector_ranges import input_hashes, read_evaluation
from field_control import ORDER
from field_study import period_of, settings_for, simulation
from run import prepare, write_csv


GREEN_PARTS = ("lead", "walk", "tail")
FINAL_WINDOW_S = 90


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def result_path(study, result):
    case, policy, train, demand = (result[k] for k in ("case", "policy", "tr_seed", "demand_seed"))
    return study / (f"{policy}-{train}" if train else policy) / f"{case}-{demand}"


def crossings(folder, start, end):
    """Use exit from the approach edge, including vehicles left over from warm-up."""
    rows = []
    for vehicle in ET.parse(folder / "vehicle_edges.xml").iter("vehicle"):
        route = vehicle.find("route")
        edges = route.get("edges").split()
        approach = edges[0][0]
        inbound, outbound = f"{approach}_in", next(e for e in edges if e.endswith("_out"))
        times = route.get("exitTimes", "").split()
        t = int(float(times[edges.index(inbound)]))
        if start <= t < end:
            arrival = int(float(times[-1]))
            rows.append((t, approach, outbound, vehicle.get("id").startswith("v1_"),
                         arrival if arrival >= t else None))
    return rows


def verify_decision(env, row):
    if (env.time, env.interval.arm, env.interval.part, env.time - env.phase_started_at, int(env.mask()[1])) != (
            int(row["time_s"]), row["vehicle_stage"], row["stage_part"], int(row["phase_elapsed_s"]),
            int(row["advance_allowed"])):
        raise ValueError(f"Signal decision does not match at {env.time}")
    if any(env.queues[i] != int(row[f"{arm}_whole_link_stopped_for_audit"]) for i, arm in enumerate(ORDER)):
        raise ValueError(f"Physical queues do not match at {env.time}")


def replay(study, baseline, cfg, result, logs):
    case, policy = result["case"], result["policy"]
    seed = int(result["demand_seed"])
    source = result_path(study, result)
    decisions = csv_rows(source / "sensor_trace.csv")
    chosen = Counter()
    frames = []
    warmup, duration = cfg["warmup_s"], cfg["horizon_s"]
    settings = settings_for(cfg["schema"])
    with simulation(baseline / "inputs", case, seed, warmup, duration, policy, logs, settings=settings) as env:
        prepare(env)
        starts_in_green = (env.interval.arm if env.interval.part in GREEN_PARTS else None)
        before_start = env.interval.part

        def record(env):
            frames.append((env.time - 1, env.interval.arm, env.interval.part, tuple(env.queues)))

        env.trace = record
        for row in decisions:
            verify_decision(env, row)
            action = int(row["requested_advance"])
            if policy != "fixed" and env.mask()[1]:
                chosen[env.interval.arm, "advance" if action else "hold"] += 1
            env.step(action, "A", env.end)
        if env.time != env.end or len(frames) != duration:
            raise ValueError(f"The replay does not cover the evaluation hour at {source}")
        destination = Counter(v.split("_")[1] for v in env.arrival if v.startswith("v1_"))
        if (sum(destination.values()) != int(result["throughput"])
                or env.queue_seconds != int(result["vehicle_stop_seconds"])
                or env.switches != int(result["switches"])):
            raise ValueError(f"Physical replay differs from saved results at {source}")
    return frames, chosen, destination, starts_in_green, before_start


def signal_intervals(frames, starts_in_green):
    is_green = lambda part: part in GREEN_PARTS
    for (arm, green), group in groupby(frames, key=lambda frame: (frame[1], is_green(frame[2]))):
        if not green:
            continue
        group = list(group)
        first, last = group[0][0], group[-1][0]
        yield dict(arm=arm, start_s=first, end_s=last + 1, green_s=last + 1 - first,
                   starts_before_hour=int(first == frames[0][0] and starts_in_green == arm),
                   ends_after_hour=int(last == frames[-1][0]),
                   stopped_at_green_start=group[0][3][ORDER.index(arm)],
                   stopped_at_green_end=group[-1][3][ORDER.index(arm)])


def mean_or_none(values):
    return mean(values) if values else None


def summarize_arms(result, frames, intervals, choices, destination, events, before_start, movements):
    exits = Counter(arm for _, arm, _, _, _ in events)
    protected = Counter(arm for _, arm, out, _, _ in events if movements[arm, out] in ("s", "l"))
    cohort = defaultdict(list)
    for time, arm, _, measured, arrival in events:
        if measured:
            cohort[arm].append((time, arrival))
    end = frames[-1][0] + 1
    actual_switches = Counter()
    last = before_start
    for _, arm, part, _ in frames:
        if part == "yellow" and last != part:
            actual_switches[arm] += 1
        last = part
    if sum(actual_switches.values()) != int(result["switches"]):
        raise ValueError("Measured yellow starts do not match SUMO switching total")
    for i, arm in enumerate(ORDER):
        measurements = cohort[arm]
        if sum(arrival is not None and arrival < end for _, arrival in measurements) != destination[arm]:
            raise ValueError("Vehicle-route exit times do not reproduce the directional destination counts")
        stages = [row for row in intervals if row["arm"] == arm]
        complete = [row for row in stages if not (row["starts_before_hour"] or row["ends_after_hour"])]
        intervals_red = [b["start_s"] - a["end_s"] for a, b in zip(stages, stages[1:])]
        advance, hold = (choices[arm, kind] for kind in ("advance", "hold"))
        green = sum(row["green_s"] for row in stages)
        yield dict(arm=arm, green_s=green, complete_greens=len(complete),
                   mean_green_per_complete_stage_s=mean_or_none([r["green_s"] for r in complete]),
                   mean_interval_between_greens_s=mean_or_none(intervals_red),
                   p95_interval_between_greens_s=quantiles(intervals_red, n=20, method="inclusive")[-1]
                   if len(intervals_red) > 1 else None,
                   eligible_holds=hold, requested_advances=advance, actual_green_ends=actual_switches[arm],
                   max_timer_ends=actual_switches[arm] - advance if result["policy"] != "fixed" else None,
                   mean_stopped=mean(q[i] for _, _, _, q in frames),
                   mean_stopped_at_green_end=mean_or_none([r["stopped_at_green_end"] for r in complete]),
                   stopline_passes_hour=exits[arm], straight_left_passes_hour=protected[arm],
                   straight_left_passes_per_green_min=60 * protected[arm] / green if green else None,
                   approach_entries=int(result[f"{arm}_link_entered"]),
                   entrant_stopline_passes_hour=int(result[f"{arm}_link_by_end"]),
                   link_kmh=float(result[f"{arm}_link_kmh"]),
                   scheduled_cohort_stopline_passes_hour=len(measurements),
                   scheduled_cohort_stopline_passes_last_90_s=sum(t >= end - FINAL_WINDOW_S for t, _ in measurements),
                   scheduled_cohort_after_stopline_en_route=len(measurements) - destination[arm],
                   scheduled_cohort_stopline_to_destination_s=mean_or_none(
                       [arrival - t for t, arrival in measurements if arrival is not None]),
                   scheduled_cohort_destinations_hour=destination[arm])


def quarter_hours(frames, events):
    for k, start in enumerate(range(frames[0][0], frames[-1][0] + 1, 900), 1):
        part = [frame for frame in frames if start <= frame[0] < start + 900]
        passed = Counter(arm for t, arm, _, _, _ in events if start <= t < start + 900)
        for i, arm in enumerate(ORDER):
            yield dict(quarter=k, arm=arm, green_s=sum(a == arm and segment in GREEN_PARTS for _, a, segment, _ in part),
                       mean_stopped=mean(q[i] for _, _, _, q in part), stopline_passes=passed[arm])


def run_task(task):
    study, baseline, cfg, profile, result, out = task
    run = result_path(out / profile / "logs", result)
    frames, choices, dest, begins_green, previous = replay(study, baseline, cfg, result, run)
    source = result_path(study, result)
    intervals = list(signal_intervals(frames, begins_green))
    events = crossings(source, frames[0][0], frames[-1][0] + 1)
    period = period_of(result["case"])
    net = baseline / "inputs" / ("site.net.xml" if period == "pm" else "west.net.xml")
    movements = {(c.get("from")[0], c.get("to")): c.get("dir")
                 for c in ET.parse(net).findall("connection[@tl='J']") if c.get("from").endswith("_in")}
    arms = summarize_arms(result, frames, intervals, choices, dest, events, previous, movements)
    meta = dict(profile=profile, **{k: result[k] for k in ("case", "policy", "tr_seed", "demand_seed")})
    return [dict(**meta, **row) for row in arms], [dict(**meta, **row) for row in intervals], [
        dict(**meta, **row) for row in quarter_hours(frames, events)]


def paired(rows, dimensions):
    groups = defaultdict(dict)
    keys = ("case", "policy", "tr_seed", "demand_seed", *dimensions)
    for row in rows:
        groups[tuple(row[k] for k in keys)][row["profile"]] = row
    for key, group in groups.items():
        a, b = group["before"], group["after"]
        change = {}
        for field in a.keys() - {"profile", *keys}:
            x, y = a[field], b[field]
            change.update({f"before_{field}": x, f"after_{field}": y,
                           f"delta_{field}": y - x if x is not None and y is not None else None})
        yield dict(zip(keys, key), **dict(sorted(change.items())))


def summary(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    for key, group in groups.items():
        averages = {k: mean_or_none([r[k] for r in group if r[k] is not None])
                    for k in group[0] if k.startswith(("before_", "after_", "delta_"))}
        yield dict(zip(keys, key), pairs=len(group), **averages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--extended", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    baseline, extended, out = (x.resolve() for x in (args.baseline, args.extended, args.out))
    evaluations = [read_evaluation(study) for study in (baseline, extended)]
    if evaluations[0].keys() != evaluations[1].keys() or input_hashes(baseline) != input_hashes(extended):
        raise ValueError("Paired runs and common simulation inputs must match")
    out.mkdir(parents=True, exist_ok=False)
    # Replay both action lists on the same physical input files and detector layout.
    cfg = json.loads((baseline / "config.json").read_text(encoding="utf-8"))
    jobs = [(study, baseline, cfg, profile, result, out)
            for study, profile, rows in zip((baseline, extended), ("before", "after"), evaluations)
            for result in rows.values()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(run_task, jobs))
    arms, intervals, quarters = ([r for result in results for r in result[i]] for i in range(3))
    arm_pairs = list(paired(arms, ("arm",)))
    quarter_pairs = list(paired(quarters, ("arm", "quarter")))
    write_csv(out / "arm_paired.csv", arm_pairs)
    write_csv(out / "arm_by_policy.csv", list(summary(arm_pairs, ("case", "policy", "arm"))))
    write_csv(out / "arm_by_training_seed.csv", list(summary(arm_pairs, ("case", "policy", "tr_seed", "arm"))))
    write_csv(out / "green_intervals.csv", intervals)
    write_csv(out / "quarter_paired.csv", quarter_pairs)
    write_csv(out / "quarter_by_policy.csv", list(summary(quarter_pairs, ("case", "policy", "arm", "quarter"))))
    (out / "replay_verification.json").write_text(
        json.dumps(dict(replays=len(results), paired_runs=len(jobs) // 2, seconds=cfg["horizon_s"],
                        same_baseline_on_both_replays=str(baseline), matched_timelines_at_every_decision=True,
                        matched_physical_queues_at_every_decision=True, matched_hourly_arrivals_stops_switches=True),
                   indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} signal replays, {len(arm_pairs)} matched direction rows", flush=True)


if __name__ == "__main__":
    main()

"""Build and calibrate two stand-alone SUMO demand scenarios."""

import csv
import argparse
from collections import defaultdict
import itertools
import math
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from statistics import mean
import random
import shutil
import subprocess
import sys
from uuid import uuid4
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
ARMS = {
    "N": ("군자역", 1040014200, 1194, 0.46, 0.89, 3, 2),
    "E": ("구의사거리", 1040013100, 1032, 0.90, -0.43, 3, 3),
    "S": ("건대입구역", 1040012100, 873, -0.46, -0.89, 4, 3),
    "W": ("화양삼거리", 1040013400, 334, -0.90, 0.43, 3, 2),
}
TARGETS = {"am": (14.15, 13.50, 20.26, 22.14), "pm": (18.62, 12.94, 13.75, 14.68)}
HOURS = {"am": "08:00–09:00", "pm": "18:00–19:00"}
STRAIGHT = dict(zip(ARMS, "SWNE"))
LEFT = dict(zip(ARMS, "ESWN"))
RIGHT = dict(zip(ARMS, "WNES"))
WARMUP = 600
END_DEMAND = WARMUP + 3600
CAL_END = WARMUP + 1200
RUN_END = END_DEMAND + 1800
SEEDS = (41, 42)
EXPORT_SEED = 123


def binary(name):
    suffix = ".exe" if os.name == "nt" else ""
    candidates = [
        Path(os.environ.get("SUMO_HOME", "")) / "bin" / (name + suffix),
        Path(sys.executable).parent / (name + suffix),
        ROOT.parent.parent / "work/runtime/sumo/bin" / (name + suffix),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    path = shutil.which(name)
    if path:
        return path
    raise FileNotFoundError(f"{name}: set SUMO_HOME to your SUMO installation")


def run(name, *args, folder=None):
    env = os.environ.copy()
    if os.name == "nt":
        node_bin = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin"
        if node_bin.is_dir():
            env["PATH"] = str(node_bin) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        [binary(name), *map(str, args)], cwd=folder, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode:
        raise RuntimeError(f"{name} exited with {result.returncode}: {result.stderr}")


def xml_write(path, root):
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


@contextmanager
def scratch():
    folder = ROOT.parent.parent / "tmp" / f"sejong-demand-{uuid4().hex}"
    folder.mkdir(parents=True)
    try:
        yield folder
    finally:
        for file in folder.iterdir():
            if file.is_file():
                file.unlink()
        folder.rmdir()


def build_network(folder):
    nodes = ET.Element("nodes")
    edges = ET.Element("edges")
    connections = ET.Element("connections")
    ET.SubElement(nodes, "node", id="J", x="0", y="0", type="traffic_light")
    for arm, (_, _, distance, x, y, incoming, outgoing) in ARMS.items():
        ET.SubElement(nodes, "node", id=arm, x=f"{x * distance:.2f}", y=f"{y * distance:.2f}")
        for suffix, source, target, lanes in (
            ("in", arm, "J", incoming), ("out", "J", arm, outgoing),
        ):
            ET.SubElement(edges, "edge", {
                "id": f"{arm}_{suffix}", "from": source, "to": target,
                "numLanes": str(lanes), "speed": "13.89", "length": str(distance),
            })
        turns = [(0, RIGHT[arm], 0), (incoming - 1, LEFT[arm], 1)]
        turns += [(lane, STRAIGHT[arm], to_lane)
                  for to_lane, lane in enumerate(through_lanes(arm))]
        for from_lane, dest, to_lane in turns:
            ET.SubElement(connections, "connection", {
                "from": f"{arm}_in", "to": f"{dest}_out",
                "fromLane": str(from_lane), "toLane": str(to_lane),
            })
    for filename, element in (("a.nod.xml", nodes), ("a.edg.xml", edges), ("a.con.xml", connections)):
        xml_write(folder / filename, element)
    net = ROOT / "intersection.net.xml"
    run("netconvert", "-n", folder / "a.nod.xml", "-e", folder / "a.edg.xml",
        "-x", folder / "a.con.xml", "-o", net, "--no-turnarounds", "true")
    tree = ET.parse(net)
    root = tree.getroot()
    links = sorted(
        (c for c in root.findall("connection") if c.get("tl") == "J"),
        key=lambda c: int(c.get("linkIndex")),
    )
    if [int(c.get("linkIndex")) for c in links] != list(range(len(links))):
        raise ValueError("Expected one distinct traffic light index per connection")
    reqs = {int(r.get("index")): r.get("foes")
            for r in root.find("junction[@id='J']").findall("request")}
    logic = root.find("tlLogic[@id='J']")
    logic.clear()
    logic.attrib.update(id="J", type="static", programID="pilot_fixed", offset="0")
    for axes, left_only, green_time in (("NS", False, 44), ("NS", True, 18),
                                       ("EW", False, 44), ("EW", True, 18)):
        green = []
        for i, link in enumerate(links):
            source, dest = link.get("from")[0], link.get("to")[0]
            if source in axes and (dest == LEFT[source]) == left_only:
                green.append(i)
        if any(reqs[a][-1-b] == "1" for a, b in itertools.permutations(green, 2)):
            raise ValueError(f"Conflicting green links for {axes}, left={left_only}: {green}")
        for color, time in (("G", green_time), ("y", 3), ("r", 2)):
            state = "".join(color if i in green else "r" for i in range(len(links)))
            ET.SubElement(logic, "phase", duration=str(time), state=state)
    xml_write(net, root)
    return net


def through_lanes(arm):
    incoming = ARMS[arm][5]
    # North, east and west share the right lane with the through movement.
    return range(int(arm == "S"), incoming - 1)


def make_routes(path, rates, seed, end=END_DEMAND):
    root = ET.Element("routes")
    ET.SubElement(root, "vType", id="car", length="5", minGap="2.5",
                  accel="2.6", decel="4.5", sigma="0.5", tau="1",
                  speedFactor="1.0", guiShape="passenger")
    vehicles = []
    for i, (arm, rate) in enumerate(zip(ARMS, rates)):
        rng = random.Random(seed * 101 + i)
        for dest in (STRAIGHT[arm], LEFT[arm], RIGHT[arm]):
            ET.SubElement(root, "route", id=f"{arm}{dest}", edges=f"{arm}_in {dest}_out")
        # Fixed counts per 15-minute bin, with randomized arrival times and turns.
        bins = [(t, min(900, end - t)) for t in range(WARMUP, end, 900)]
        for start, duration in [(0, WARMUP), *bins]:
            for _ in range(int(rate * duration / 3600)):
                depart = math.floor((start + rng.random() * duration) * 1000) / 1000
                choice = rng.random()
                if choice < 0.15:
                    dest, lane = LEFT[arm], ARMS[arm][5] - 1
                elif choice < 0.25:
                    dest, lane = RIGHT[arm], 0
                else:
                    dest, lane = STRAIGHT[arm], rng.choice(through_lanes(arm))
                vehicles.append((depart, arm, dest, lane))
    for i, (depart, arm, dest, lane) in enumerate(sorted(vehicles)):
        ET.SubElement(root, "vehicle", id=f"v{i}", type="car", route=f"{arm}{dest}",
                      depart=f"{depart:.3f}", departLane=str(lane), departSpeed="max")
    xml_write(path, root)


def make_measure(path, end):
    root = ET.Element("additional")
    ET.SubElement(root, "edgeData", id="topis_approaches", file="edge-speeds.xml",
                  begin=str(WARMUP), end=str(end), period=str(end - WARMUP),
                  edges=" ".join(f"{d}_in" for d in ARMS))
    xml_write(path, root)


def evaluate(net, rates, seed, routes=None, end=CAL_END):
    with scratch() as folder:
        measurement_end = min(end, END_DEMAND)
        if routes is None:
            routes = folder / "routes.rou.xml"
            make_routes(routes, rates, seed, end=measurement_end)
        measure = folder / "measure.add.xml"
        make_measure(measure, measurement_end)
        stats = folder / "stats.xml"
        run("sumo", "-n", net, "-r", routes, "-a", measure, "--begin", 0, "--end", end,
            "--seed", seed, "--time-to-teleport", -1, "--statistic-output", stats,
            "--no-step-log", "true", "--duration-log.disable", "true", folder=folder)
        interval = ET.parse(folder / "edge-speeds.xml").find(
            f".//interval[@begin='{WARMUP:.2f}'][@end='{measurement_end:.2f}']"
        )
        speed = {edge.get("id"): float(edge.get("speed")) * 3.6 for edge in interval}
        loaded = ET.parse(stats).find("vehicles")
        return tuple(speed[f"{d}_in"] for d in ARMS), {
            k: int(loaded.get(k)) for k in ("loaded", "inserted", "running", "waiting")
        }


def calibrate(net, target, pool):
    def evaluate_train(rates):
        return tuple(evaluate(net, rates, seed)[0] for seed in SEEDS)

    observed = {}

    def assess(rates):
        missing = dict.fromkeys(r for r in rates if r not in observed)
        for rates, samples in zip(missing, pool.map(evaluate_train, missing)):
            speeds = tuple(sum(x) / len(samples) for x in zip(*samples))
            loss = sum((a - b) ** 2 for a, b in zip(speeds, target))
            observed[rates] = (loss, speeds)

    levels = (800, 960, 1120, 1280, 1440, 1600, 1760)
    sweep = [tuple([rate] * len(ARMS)) for rate in levels]
    assess(sweep)
    rates = tuple(min(sweep, key=lambda r: abs(observed[r][1][i] - goal))[i]
                  for i, goal in enumerate(target))
    for step in (160, 80, 40):
        # The four arms interact through the junction. Re-evaluate changes
        # on the full network, and select according to the joint error.
        candidates = [rates]
        for i, delta in itertools.product(range(len(ARMS)), (-step, step)):
            trial = list(rates)
            trial[i] = min(1920, max(400, trial[i] + delta))
            candidates.append(tuple(trial))
        assess(candidates)
        rates = min(candidates, key=lambda r: observed[r][0])
    return rates, observed[rates][1]


def refine_hour(net, rates, target, pool):
    def run_hour(rates):
        return evaluate(net, rates, SEEDS[-1], end=END_DEMAND)[0]

    sweep = [tuple(max(160, min(1800, rate + offset)) for rate in rates)
             for offset in (-400, -240, -160, -80, 0, 80)]
    speeds = list(pool.map(run_hour, sweep))
    chosen = []
    for i, goal in enumerate(target):
        points = sorted(set((rates[i], speed[i]) for rates, speed in zip(sweep, speeds)))
        candidates = [(abs(speed - goal), rate) for rate, speed in points]
        for (a, sa), (b, sb) in zip(points, points[1:]):
            if (sa - goal) * (sb - goal) < 0:
                estimate = a + (b - a) * (goal - sa) / (sb - sa)
                candidates.append((0.0, 20 * round(estimate / 20)))
        chosen.append(min(candidates)[1])
    start = tuple(chosen)
    start_speed = run_hour(start)
    # Local coupling can change the result of the separate interpolations.
    # Try a simultaneous correction plus a smaller move halfway to it.
    correction = [
        20 * round(max(-100, min(100, 16 * (actual - goal))) / 20)
        for actual, goal in zip(start_speed, target)
    ]
    nearby = list(dict.fromkeys(
        tuple(max(160, min(1800, rate + 20 * round(d * weight / 20)))
              for rate, d in zip(start, correction))
        for weight in (0.5, 1.0)
    ))
    nearby = [r for r in nearby if r != start]
    final = [(start, start_speed), *zip(nearby, pool.map(run_hour, nearby))]
    return min(final, key=lambda row: sum((a-b)**2 for a, b in zip(row[1], target)))


def write_config(period):
    root = ET.Element("configuration")
    inp = ET.SubElement(root, "input")
    ET.SubElement(inp, "net-file", value="intersection.net.xml")
    ET.SubElement(inp, "route-files", value=f"{period}.rou.xml")
    time = ET.SubElement(root, "time")
    ET.SubElement(time, "end", value=str(RUN_END))
    proc = ET.SubElement(root, "processing")
    ET.SubElement(proc, "time-to-teleport", value="-1")
    random_ = ET.SubElement(root, "random_number")
    ET.SubElement(random_, "seed", value=str(EXPORT_SEED))
    xml_write(ROOT / f"{period}.sumocfg", root)


def fit_night():
    samples = defaultdict(list)
    source = ROOT / "topis_2026-10_weekday_4hours.csv"
    with source.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            samples[int(row["topis_link_id"])].append(float(row["speed_01_02_kmh"]))
    link_ids = tuple(arm[1] for arm in ARMS.values())
    if any(len(samples[link]) != 20 for link in link_ids):
        raise ValueError("Expected 20 weekday observations per night approach")
    goals = tuple(round(mean(samples[link]), 2) for link in link_ids)
    net = ROOT / "intersection.net.xml"
    with ThreadPoolExecutor(max_workers=5) as pool:
        initial, _ = calibrate(net, goals, pool)
        rates, fitted = refine_hour(net, initial, goals, pool)
        checks = list(pool.map(lambda seed: evaluate(net, rates, seed, end=END_DEMAND)[0],
                               (123, 124)))
    with (ROOT / "night_speed_fit.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("period", "direction", "topis_link_id", "topis_observed_kmh",
                         "estimated_veh_per_hour", "fit_seed42_kmh",
                         "check_seed123_kmh", "check_seed124_kmh"))
        for row in zip(ARMS, link_ids, goals, rates, fitted, *checks):
            writer.writerow(("01:00-02:00", *row))
    print("Night fitted vehicle flows:", rates, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refine-existing", action="store_true",
                        help="Reuse a 20-minute calibration CSV as the initial guess")
    parser.add_argument("--night", action="store_true",
                        help="Fit only the 01:00-02:00 profile on the existing vehicle network")
    args = parser.parse_args()
    if args.night:
        fit_night()
        return
    previous = {}
    if args.refine_existing:
        with (ROOT / "calibration.csv").open(encoding="utf-8-sig", newline="") as f:
            previous = {(row["period"], row["direction"]): row for row in csv.DictReader(f)}
        net = ROOT / "intersection.net.xml"
    else:
        with scratch() as folder:
            net = build_network(folder)
    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for period, goals in TARGETS.items():
            if previous:
                initial = tuple(int(previous[(period, arm)].get("initial_veh_per_hour")
                                    or previous[(period, arm)]["estimated_veh_per_hour"])
                                for arm in ARMS)
            else:
                initial, _ = calibrate(net, goals, pool)
            print(period, "initial", initial, flush=True)
            rates, fitted = refine_hour(net, initial, goals, pool)
            route = ROOT / f"{period}.rou.xml"
            make_routes(route, rates, EXPORT_SEED)
            write_config(period)
            exported, counts = evaluate(net, rates, EXPORT_SEED, routes=route, end=RUN_END)
            print(period, rates, goals, fitted, exported, counts, flush=True)
            for arm, goal, guess, rate, mean, speed in zip(ARMS, goals, initial, rates, fitted, exported):
                station, link_id, meters, *_ = ARMS[arm]
                results.append([
                    period, HOURS[period], arm, station, link_id, meters, goal, guess, rate,
                    round(mean, 2), round(speed, 2), round(speed - goal, 2),
                    *counts.values(),
                ])
    with (ROOT / "calibration.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["period", "kst", "direction", "from", "topis_link_id", "length_m",
                         "observed_kmh", "initial_veh_per_hour", "estimated_veh_per_hour", "fit_1h_kmh",
                         "export_seed_kmh", "export_error_kmh", "run_loaded",
                         "run_inserted", "run_running_at_end", "run_waiting_at_end"])
        writer.writerows(results)


if __name__ == "__main__":
    main()

"""D-4: SUMO saturation headways at the 1672 stop lines under the observed fixed plan.

Definition (FHWA Signal Timing Manual p. 22, glossary): "The average headway between
vehicles occurring after the fourth vehicle in the queue and continuing until the last
vehicle in the initial queue clears the intersection." Reference values: RX-6 p. 78,
through 2,000 and left/right 1,800 veh per green hour per lane (1.80 s and 2.00 s).
Demand is the corridor demand scaled up so that every approach queues at green onset.
"""

import argparse
import csv
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import corridor
from corridor_study import WARMUP, HORIZON, build_route, cached_layout
from environment import open_sumo
from field_control import intervals
from field_signal import PROGRAM_ID
from scenario import ARMS, topis


def run(job):
    inputs, period, seed, scale, vtype = job
    inputs = Path(inputs)
    net = inputs / "corridor.net.xml"
    program = inputs / period / "field.add.xml"
    timeline = intervals(period, program)
    layout, (_, _, passage_lanes) = cached_layout(net)
    with TemporaryDirectory(prefix="satflow-") as tmp:
        route = build_route(Path(tmp) / "r.rou.xml", inputs, period, seed, scale)
        if vtype:
            from xml.etree import ElementTree as ET
            tree = ET.parse(route)
            for vt in tree.getroot().findall("vType"):
                if vt.get("vClass") == "passenger":
                    vt.attrib.update(vtype)
            tree.write(route, encoding="UTF-8", xml_declaration=True)
        args = ["-n", str(net), "-r", str(route), "--seed", str(seed), "--additional-files",
                f"{program},{inputs / period / 'passage.add.xml'}", "--no-step-log", "true",
                "--duration-log.disable", "true", "--time-to-teleport", "-1", "--no-warnings", "true",
                "--pedestrian.striping.jamtime.crossing", "-1"]
        samples = []
        with open_sumo(args) as c:
            c.trafficlight.setProgram("J", PROGRAM_ID)
            corridor.activate(c)
            previous_part = None
            queue, seen, order = set(), set(), defaultdict(list)
            arm = None
            for t in range(1, WARMUP + HORIZON + 1):
                c.simulationStep()
                interval = timeline[c.trafficlight.getPhase("J")]
                if interval.part == "lead" and previous_part != "lead":
                    # Close the previous green and open a new one.
                    for lane, rows in order.items():
                        samples += headways(rows, lane)
                    arm = interval.arm
                    # Initial queue: vehicles stopped between the nearest upstream signal and the stop line.
                    last = [l for l in layout["lanes"][arm]
                            if l.startswith((f"{arm}_in_", f"{arm}_upstream_", f":{arm}_split"))]
                    queue = {v for lane in last for v in c.lane.getLastStepVehicleIDs(lane)
                             if c.vehicle.getSpeed(v) < 0.1}
                    seen, order = set(), defaultdict(list)
                previous_part = interval.part
                if arm is None or t < WARMUP:
                    continue
                for lane in passage_lanes[arm]:
                    for v, _, entry, _, _ in c.inductionloop.getVehicleData(f"passage_{lane}"):
                        if v in seen or entry < 0:
                            continue
                        seen.add(v)
                        route_edges = c.vehicle.getRoute(v)
                        dest = route_edges[-1][0]
                        move = ("through" if dest == topis.STRAIGHT[arm] else
                                "left" if dest == topis.LEFT[arm] else "right")
                        order[lane].append((entry, v, v in queue, move, arm))
        return [dict(period=period, seed=seed, scale=scale, vtype=json.dumps(vtype or {}), **s) for s in samples]


def headways(rows, lane):
    """Headways h_n = t_n - t_(n-1) for n >= 5 among the initial queue, until it clears."""
    out = []
    for n in range(4, len(rows)):
        (t0, _, q0, m0, arm), (t1, _, q1, m1, _) = rows[n - 1], rows[n]
        if not (q0 and q1):
            break
        out.append(dict(arm=arm, lane=lane, position=n + 1, movement=m1 if m0 == m1 else "mixed",
                        headway_s=t1 - t0))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True, help="corridor_study inputs folder")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=1.4)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--vtype", type=json.loads, default=None, help='e.g. {"sigma": "0"}')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    jobs = [(str(args.inputs.resolve()), p, s, args.scale, args.vtype) for p in ("am", "pm") for s in (6101, 6102, 6103)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for part in pool.map(run, jobs) for r in part]
    with (args.out / "headways.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    summary = []
    groups = defaultdict(list)
    for r in rows:
        groups[r["arm"], r["movement"]].append(r["headway_s"])
    for (arm, move), h in sorted(groups.items()):
        reference = 2000 if move == "through" else 1800
        flow = 3600 / mean(h)
        summary.append(dict(arm=arm, movement=move, headways=len(h), mean_headway_s=round(mean(h), 3),
                            saturation_flow_vphgpl=round(flow), rx6_reference=reference,
                            ratio=round(flow / reference, 3)))
    with (args.out / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, summary[0])
        w.writeheader()
        w.writerows(summary)
    for s in summary:
        print(s)


if __name__ == "__main__":
    main()

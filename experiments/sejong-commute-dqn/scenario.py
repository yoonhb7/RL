"""Pedestrian extension of the existing TOPIS-inspired four-arm geometry."""

import csv
import importlib.util
import itertools
import math
import random
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "sejong-topis-demand"
NET = ROOT / "intersection.net.xml"
spec = importlib.util.spec_from_file_location("topis_scenario", PARENT / "build_scenarios.py")
topis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(topis)
ARMS = tuple(topis.ARMS)
TRAIN_LEVELS = (1500, 2100, 2700)
TEST_LEVELS = (900, *TRAIN_LEVELS, 3150)
PERIODS = ("am", "pm")
SITE_PERIODS = (*PERIODS, "night")
PATTERNS = ("even", "burst")
PED_RATE = 480
NIGHT_PED_RATE = 24
YELLOW, ALL_RED = 3, 2
DECISION = 10
MIN_GREEN = (10, 10, 10, 10, 10)
MAX_GREEN = (60, 30, 60, 30, 20)
FIXED = (44, 18, 44, 18, 15)
PHASE_NAMES = ("NS through/right", "NS left", "EW through/right", "EW left", "Pedestrian")

with (PARENT / "calibration.csv").open(encoding="utf-8-sig", newline="") as file:
    calibration = {(row["period"], row["direction"]): row for row in csv.DictReader(file)}
RATES = {
    period: tuple(int(calibration[period, arm]["estimated_veh_per_hour"]) for arm in ARMS)
    for period in PERIODS
}
night_calibration = PARENT / "night_speed_fit.csv"
if night_calibration.is_file():
    with night_calibration.open(encoding="utf-8-sig", newline="") as file:
        night_rows = {row["direction"]: row for row in csv.DictReader(file)}
    RATES["night"] = tuple(int(night_rows[arm]["estimated_veh_per_hour"]) for arm in ARMS)
    for arm in ARMS:
        calibration["night", arm] = {"observed_kmh": night_rows[arm]["topis_observed_kmh"]}


def build():
    nodes, edges, connections = (ET.Element(root) for root in ("nodes", "edges", "connections"))
    ET.SubElement(nodes, "node", id="J", x="0", y="0", type="traffic_light")
    for arm, (_, _, length, x, y, incoming, outgoing) in topis.ARMS.items():
        ET.SubElement(nodes, "node", id=arm, x=f"{x * length:.2f}", y=f"{y * length:.2f}")
        for suffix, source, dest, lanes in (
            ("in", arm, "J", incoming), ("out", "J", arm, outgoing)
        ):
            ET.SubElement(edges, "edge", {
                "id": f"{arm}_{suffix}", "from": source, "to": dest,
                "numLanes": str(lanes), "speed": "13.89", "length": str(length),
                "sidewalkWidth": "2.5",
            })
        turns = [(0, topis.RIGHT[arm], 0), (incoming - 1, topis.LEFT[arm], 1)]
        turns.extend((lane, topis.STRAIGHT[arm], n)
                     for n, lane in enumerate(topis.through_lanes(arm)))
        for src_lane, dest, dest_lane in turns:
            ET.SubElement(connections, "connection", {
                "from": f"{arm}_in", "to": f"{dest}_out",
                "fromLane": str(src_lane + 1), "toLane": str(dest_lane + 1),
            })
        ET.SubElement(connections, "crossing", node="J", edges=f"{arm}_in {arm}_out", width="4.0")
    with topis.scratch() as folder:
        for name, root in [("j.nod.xml", nodes), ("j.edg.xml", edges), ("j.con.xml", connections)]:
            topis.xml_write(folder / name, root)
        topis.run("netconvert", "-n", folder / "j.nod.xml", "-e", folder / "j.edg.xml",
                  "-x", folder / "j.con.xml", "--no-turnarounds", "true",
                  "--output.street-names", "true", "-o", NET)
    layout = network_layout()
    return layout


def network_layout(net=NET):
    root = ET.parse(net).getroot()
    lanes = {arm: [] for arm in ARMS}
    movements = {arm: {} for arm in ARMS}
    phases = [set() for _ in PHASE_NAMES]
    for edge in root.findall("edge"):
        if edge.get("id").endswith("_in"):
            lanes[edge.get("id")[0]] = [lane.get("id") for lane in edge.findall("lane")
                                       if lane.get("allow") != "pedestrian"]
    crossings = {
        edge.get("crossingEdges").split()[0][0]: edge for edge in root.findall("edge")
        if edge.get("function") == "crossing"
    }
    vehicle_indices = set()
    for link in root.findall("connection[@tl='J']"):
        source, dest = link.get("from"), link.get("to")
        if source.endswith("_in") and dest.endswith("_out"):
            arm, turn = source[0], dest[0]
            idx = int(link.get("linkIndex"))
            group = 0 if arm in "NS" else 2
            phases[group + (turn == topis.LEFT[arm])].add(idx)
            vehicle_indices.add(idx)
            movements[arm].setdefault(turn, []).append(link.get("fromLane"))
    size = len(root.find("tlLogic[@id='J']/phase").get("state"))
    phases[-1] = set(range(size)) - vehicle_indices
    if len(crossings) != 4 or len(phases[-1]) < 4 or not all(phases):
        raise ValueError("Expected four pedestrian crossings and five usable green phases")
    # Vehicle link indices correspond to vehicle right-of-way indices at J.
    foes = {int(r.get("index")): r.get("foes")
            for r in root.find("junction[@id='J']").findall("request")}
    for phase in phases[:-1]:
        if any(foes[a][-1-b] == "1" for a, b in itertools.permutations(phase, 2)):
            raise ValueError(f"Conflicting protected vehicle movements: {phase}")
    states = ["".join("G" if i in phase else "r" for i in range(size)) for phase in phases]
    ped_clearance = math.ceil(max(float(edge.find("lane").get("length"))
                                  for edge in crossings.values()) / 1.0)
    return {
        "lanes": lanes, "movements": movements, "states": states,
        "crossings": {arm: crossings[arm].get("id") for arm in ARMS},
        "walking_areas": {e.get("id") for e in root.findall("edge") if e.get("function") == "walkingarea"},
        "vehicle_internals": [lane.get("id") for e in root.findall("edge") if e.get("function") == "internal"
                              for lane in e.findall("lane")],
        "clearance": ped_clearance, "all_red": "r" * size,
    }


def distribute(total, weights):
    raw = [total * weight / sum(weights) for weight in weights]
    counts = list(map(math.floor, raw))
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - counts[i], reverse=True)[:total - sum(counts)]:
        counts[i] += 1
    return counts


def make_demand(path, period, volume, pattern, seed, warmup, duration, layout):
    """Matched routes and person IDs. Bursts change pedestrian timing only."""
    vehicle_rng = random.Random(seed)
    pedestrian_rng = random.Random(seed + 1_000_000)
    burst_rng = random.Random(seed + 2_000_000)
    xml = ET.Element("routes")
    for i, color in zip(ARMS, ("220,90,90", "34,170,119", "231,162,43", "48,130,216")):
        ET.SubElement(xml, "vType", id=f"car{i}", vClass="passenger", length="5",
                      minGap="2.5", sigma="0.5", tau="1", speedFactor="1", color=color)
    ET.SubElement(xml, "vType", id="ped", vClass="pedestrian", maxSpeed="1.3",
                  speedFactor="1", color="200,65,205")
    events = []
    routes = {}
    people = {}
    pedestrian_rate = NIGHT_PED_RATE if period == "night" else PED_RATE
    for bucket, (offset, length) in enumerate(((0, warmup), (warmup, duration))):
        total = round(volume * length / 3600)
        for arm, count in zip(ARMS, distribute(total, RATES[period])):
            for n in range(count):
                depart = offset + vehicle_rng.random() * length
                dest = vehicle_rng.choices(
                    (topis.STRAIGHT[arm], topis.LEFT[arm], topis.RIGHT[arm]), (75, 15, 10)
                )[0]
                lane = vehicle_rng.choice(layout["movements"][arm][dest])
                ident = f"v{bucket}_{arm}_{n}"
                routes[ident] = depart
                events.append((depart, ident, arm, dest, lane))
        ped_total = round(pedestrian_rate * length / 3600)
        for i, count in enumerate(distribute(ped_total, (1, 1, 1, 1))):
            for n in range(count):
                depart = offset + pedestrian_rng.random() * length
                # The two sidewalks on an arm are separated by its crossing.
                src = dst = ARMS[i]
                if bucket and pattern == "burst" and i in (0, 1):
                    window = min(300, length)
                    block = min(int(depart - offset) // 600 * 600, max(0, length - window))
                    depart = offset + block + burst_rng.random() * min(60, length - block)
                ident = f"p{bucket}_{i}_{n}"
                people[ident] = depart
                events.append((depart, ident, src, dst, None))
    for depart, ident, arm, dest, lane in sorted(events):
        if lane is None:
            person = ET.SubElement(xml, "person", id=ident, depart=f"{depart:.3f}",
                                   departPos="-12", type="ped")
            ET.SubElement(person, "walk", edges=f"{arm}_in {dest}_out", arrivalPos="12")
        else:
            vehicle = ET.SubElement(xml, "vehicle", id=ident, type=f"car{arm}", depart=f"{depart:.3f}",
                                    departLane=lane, departSpeed="max")
            ET.SubElement(vehicle, "route", edges=f"{arm}_in {dest}_out")
    topis.xml_write(path, xml)
    return routes, people

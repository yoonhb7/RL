"""Vehicle and pedestrian demand on the Seoul TOPIS / C-ITS intersection."""

import csv
import importlib.util
import itertools
import math
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from site_geometry import APPROACHES, DESTINATIONS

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


def field_rates(period, profile="calibrated"):
    """Return the four hourly demands used with the observed fixed signal."""
    if profile == "original":
        return RATES[period]
    if profile != "calibrated":
        raise ValueError(f"Unknown field demand profile: {profile}")
    with (ROOT / "field_demand.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["period"] == period]
    if len(rows) != len(ARMS) or {row["arm"] for row in rows} != set(ARMS):
        raise ValueError(f"Incomplete field calibration for {period}")
    rates = {row["arm"]: int(row["vehicles_per_hour"]) for row in rows}
    return tuple(rates[arm] for arm in ARMS)


SPLIT_LINK_M = 0.10  # SUMO's short internal connection at each lane-count change.


def road(edges, name, source, target, lanes, length):
    ET.SubElement(edges, "edge", {
        "id": name, "from": source, "to": target, "numLanes": str(lanes),
        "speed": "13.89", "length": f"{length:.2f}", "sidewalkWidth": "2.5",
    })


def connect(connections, source, target, source_lane, target_lane, **attrs):
    # Lane 0 is the sidewalk. Vehicle lanes use SUMO indices starting at 1.
    ET.SubElement(connections, "connection", {
        "from": source, "to": target, "fromLane": str(source_lane),
        "toLane": str(target_lane), **attrs,
    })


def align_inbound_shapes(nodes, network):
    # netconvert clips the drawn roads at the junction boundary. Move their
    # upstream ends so a ruler in the GUI also measures the specified distances.
    for arm, site in APPROACHES.items():
        near_length = site.pocket_m or site.inbound_m
        sections = [(f"{arm}_in", f"{arm}_split" if site.pocket_lane else arm, near_length)]
        if site.pocket_lane:
            sections.append((f"{arm}_upstream", arm, site.inbound_m - near_length - SPLIT_LINK_M))
        x, y = topis.ARMS[arm][3:5]
        norm = math.hypot(x, y)
        shift = 0.0
        for edge, upstream_node, length in sections:
            lane = network.find(f"edge[@id='{edge}']/lane[@index='1']")
            points = [tuple(map(float, xy.split(","))) for xy in lane.get("shape").split()]
            shift += length - sum(math.dist(a, b) for a, b in zip(points, points[1:]))
            node = nodes.find(f"node[@id='{upstream_node}']")
            node.set("x", f"{float(node.get('x')) + shift * x / norm:.2f}")
            node.set("y", f"{float(node.get('y')) + shift * y / norm:.2f}")


def build(net=NET):
    nodes, edges, connections = (ET.Element(root) for root in ("nodes", "edges", "connections"))
    ET.SubElement(nodes, "node", id="J", x="0", y="0", type="traffic_light")
    exits = {lane: (f"{arm}_out", i) for arm, site in APPROACHES.items()
             for i, lane in enumerate(site.exit_lanes, 1)}
    for arm, site in APPROACHES.items():
        x, y = topis.ARMS[arm][3:5]
        norm = math.hypot(x, y)
        x, y = x / norm, y / norm
        ET.SubElement(nodes, "node", id=arm,
                      x=f"{x * site.inbound_m:.2f}", y=f"{y * site.inbound_m:.2f}")
        source, near_m = arm, site.inbound_m
        if site.pocket_lane:
            source, near_m = f"{arm}_split", site.pocket_m
            if not 0 < near_m < site.inbound_m - SPLIT_LINK_M:
                raise ValueError(f"{arm}: pocket length must fit inside the inbound link")
            ET.SubElement(nodes, "node", id=source, x=f"{x * near_m:.2f}", y=f"{y * near_m:.2f}",
                          type="unregulated", radius="0")
            road(edges, f"{arm}_upstream", arm, source, len(site.upstream_lanes),
                 site.inbound_m - near_m - SPLIT_LINK_M)
            for i, lane in enumerate(site.stop_lanes, 1):
                if lane == site.pocket_lane:
                    # The new curb/median lane branches from its adjacent through lane.
                    entry = 1 if i == 1 else len(site.upstream_lanes)
                else:
                    entry = site.upstream_lanes.index(lane) + 1
                connect(connections, f"{arm}_upstream", f"{arm}_in", entry, i,
                        length=str(SPLIT_LINK_M), speed="13.89")
        road(edges, f"{arm}_in", source, "J", len(site.stop_lanes), near_m)
        road(edges, f"{arm}_out", "J", arm, len(site.exit_lanes), site.outbound_m)
        for i, lane in enumerate(site.stop_lanes, 1):
            for target in DESTINATIONS[lane]:
                dest_edge, dest_lane = exits[target]
                connect(connections, f"{arm}_in", dest_edge, i, dest_lane)
        ET.SubElement(connections, "crossing", node="J", edges=f"{arm}_in {arm}_out", width="4.0")
    with TemporaryDirectory(dir=net.parent, prefix=".sejong-net-") as scratch:
        folder = Path(scratch)
        for name, root in [("j.edg.xml", edges), ("j.con.xml", connections)]:
            topis.xml_write(folder / name, root)
        compiled = folder / "j.net.xml"

        def compile_net():
            topis.xml_write(folder / "j.nod.xml", nodes)
            topis.run("netconvert", "-n", folder / "j.nod.xml", "-e", folder / "j.edg.xml",
                      "-x", folder / "j.con.xml", "--no-turnarounds", "true",
                      "--output.street-names", "true", "-o", compiled)

        compile_net()
        align_inbound_shapes(nodes, ET.parse(compiled).getroot())
        compile_net()
        layout = network_layout(compiled)
        # Discard netconvert's timestamp and temporary paths before hashing checkpoints.
        topis.xml_write(compiled, ET.parse(compiled).getroot())
        compiled.replace(net)
    return layout


def approach_layout(root, edges, stop_movements):
    """Trace stop-line connections back to the entry lanes and physical detectors."""
    lane_edge = {lane.get("id"): name for name, e in edges.items() for lane in e.findall("lane")}
    routes, approach_edges, lanes, movements = {}, {}, {}, {}
    groups = [[] for _ in range(4)]
    for arm in ARMS:
        near, upstream = f"{arm}_in", f"{arm}_upstream"
        routes[arm] = (upstream, near) if upstream in edges else (near,)
        turns = {}
        for dest, indices in stop_movements[arm].items():
            for i in indices:
                turns.setdefault(f"{near}_{i}", set()).add(dest)
        feeders = {}
        internal = set()
        if upstream in edges:
            for link in root.findall(f"connection[@from='{upstream}'][@to='{near}']"):
                if link.get("fromLane") != "0":
                    entry, terminal, via = link.get("fromLane"), link.get("toLane"), link.get("via")
                    feeders[terminal] = entry
                    turns[via] = turns[f"{near}_{terminal}"]
                    turns.setdefault(f"{upstream}_{entry}", set()).update(turns[via])
                    internal.add(lane_edge[via])
        movements[arm] = {dest: [feeders[i] if feeders else i for i in indices]
                          for dest, indices in stop_movements[arm].items()}
        approach_edges[arm] = (*routes[arm], *sorted(internal))
        lanes[arm] = [lane.get("id") for name in approach_edges[arm]
                      for lane in edges[name].findall("lane") if lane.get("allow") != "pedestrian"]
        # Shared lanes are observed once in the general group. Their occupants'
        # future turns are unknown to a lane detector.
        for lane in lanes[arm]:
            only_left = turns[lane] == {topis.LEFT[arm]}
            groups[(0 if arm in "NS" else 2) + only_left].append(lane)
    return dict(lanes=lanes, routes=routes, approach_edges=approach_edges,
                movements=movements, observation_groups=groups)


def network_layout(net=NET):
    root = ET.parse(net).getroot()
    edges = {e.get("id"): e for e in root.findall("edge")}
    stop_movements = {arm: {} for arm in ARMS}
    phases = [set() for _ in PHASE_NAMES]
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
            stop_movements[arm].setdefault(turn, []).append(link.get("fromLane"))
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
        **approach_layout(root, edges, stop_movements), "states": states,
        "crossings": {arm: crossings[arm].get("id") for arm in ARMS},
        "walking_areas": {e.get("id") for e in root.findall("edge") if e.get("function") == "walkingarea"},
        "vehicle_internals": [lane.get("id") for name, e in edges.items()
                              if name.startswith(":J_") and e.get("function") == "internal"
                              for lane in e.findall("lane")],
        "clearance": ped_clearance, "all_red": "r" * size,
    }


def distribute(total, weights):
    raw = [total * weight / sum(weights) for weight in weights]
    counts = list(map(math.floor, raw))
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - counts[i], reverse=True)[:total - sum(counts)]:
        counts[i] += 1
    return counts


def make_demand(path, period, volume, pattern, seed, warmup, duration, layout, direction_rates=None,
                bidirectional=False):
    """Matched routes and person IDs. Bursts change pedestrian timing only.

    With bidirectional=True half of the people on each crosswalk walk the other way
    (D-9, 2026-12-05). A separate random stream keeps every other draw unchanged.
    """
    weights = RATES[period] if direction_rates is None else tuple(direction_rates)
    if len(weights) != len(ARMS) or any(rate < 0 for rate in weights) or sum(weights) <= 0:
        raise ValueError("Provide four nonnegative approach rates with a positive total")
    vehicle_rng = random.Random(seed)
    pedestrian_rng = random.Random(seed + 1_000_000)
    burst_rng = random.Random(seed + 2_000_000)
    direction_rng = random.Random(seed + 4_000_000)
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
        for arm, count in zip(ARMS, distribute(total, weights)):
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
                reverse = bidirectional and direction_rng.random() < 0.5
                events.append((depart, ident, src, dst, "reverse" if reverse else None))
    for depart, ident, arm, dest, lane in sorted(events):
        if lane is None:
            person = ET.SubElement(xml, "person", id=ident, depart=f"{depart:.3f}",
                                   departPos="-12", type="ped")
            ET.SubElement(person, "walk", edges=f"{arm}_in {dest}_out", arrivalPos="12")
        elif lane == "reverse":
            person = ET.SubElement(xml, "person", id=ident, depart=f"{depart:.3f}",
                                   departPos="12", type="ped")
            ET.SubElement(person, "walk", edges=f"{dest}_out {arm}_in", arrivalPos="-12")
        else:
            vehicle = ET.SubElement(xml, "vehicle", id=ident, type=f"car{arm}", depart=f"{depart:.3f}",
                                    departLane=lane, departSpeed="max")
            ET.SubElement(vehicle, "route", edges=" ".join((*layout["routes"][arm], f"{dest}_out")))
    topis.xml_write(path, xml)
    return routes, people

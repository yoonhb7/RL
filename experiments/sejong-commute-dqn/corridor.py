"""Observed signals inside the four approach links of C-ITS intersection 1672.

Signal positions: C-ITS crossroad MAP (T-Data data_id 10144) matched to the TOPIS link
shapes, 2026-12-04 lookup. Signal timing: C-ITS SPaT history of five October 2026
weekdays (19, 21, 23, 27, 29), folded on each signal's own cycle by second of the hour
(work/sejong-inlink-signals-20261205/fold_own.py). Every signal runs a fixed clock, so
the controller at 1672 cannot change them.
"""

import csv
import itertools
import math
import random
from copy import deepcopy
from xml.etree import ElementTree as ET

from scenario import ARMS, NET, ROOT, network_layout, topis

CLOCK_FILE = ROOT / "inlink_clock.csv"
PROGRAM_ID = "cits-observed"
G, Y = "protected-Movement-Allowed", "protected-clearance"
# Distance from the upstream end of each TOPIS link, upstream to downstream (m).
SIGNALS = {
    "N": (("380", 94), ("2776", 207), ("791", 384), ("2777", 613), ("1695", 977)),
    "E": (("2775", 220), ("662", 461), ("1957", 595), ("1673", 816)),
    "S": (("21409", 245), ("1409", 378), ("1615", 599), ("4336", 684)),
    "W": (("21672", 194),),
}
LINK_M = {"N": 1194, "E": 1032, "S": 873, "W": 334}
# Only the west entry is released on the upstream through green (D-2, 화양시장 1671).
# The N/E/S link-start intersections are not gated: their through greens alone cannot
# carry the link demand and turning traffic also enters (D-3 decision, 2026-12-05).
WEST_GATE = "1671"
# Second of the hour at which the 1672 north green starts (C-ITS, all five days agree
# within one second). Simulation time 0 is that instant.
ANCHOR_S = {"am": 150, "pm": 76, "night": 6}
CONNECTION_M = 0.10


def segment_ids(arm):
    return [f"{arm}_c{k}" for k in range(len(SIGNALS[arm]))]


def first_edge(arm):
    """The original edge that starts at the link's upstream node."""
    return f"{arm}_upstream" if arm in "NW" else f"{arm}_in"


def build_network(folder):
    """Split each approach at its in-link signals; the stop-line edges keep their names."""
    prefix = folder / "base"
    topis.run("netconvert", "-s", NET, "--plain-output-prefix", prefix,
              "-o", folder / "export.net.xml", folder=folder)
    nodes, edges, conns = (ET.parse(folder / f"base.{t}.xml").getroot() for t in ("nod", "edg", "con"))
    for arm, signals in SIGNALS.items():
        edge = edges.find(f"edge[@id='{first_edge(arm)}']")
        start = nodes.find(f"node[@id='{edge.get('from')}']")
        end = nodes.find(f"node[@id='{edge.get('to')}']")
        length = float(edge.get("length"))
        x0, y0 = float(start.get("x")), float(start.get("y"))
        x1, y1 = float(end.get("x")), float(end.get("y"))
        lanes = [int(l.get("index")) for l in edge.findall("lane") if l.get("allow") != "pedestrian"]
        previous_node, previous_pos = edge.get("from"), 0.0
        for k, (site, pos) in enumerate(signals):
            if not previous_pos < pos < length:
                raise ValueError(f"{arm} signal {site} at {pos} m is outside {first_edge(arm)}")
            node = f"{arm}_{site}"
            f = pos / length
            ET.SubElement(nodes, "node", id=node, type="traffic_light", radius="0.0",
                          x=f"{x0 + (x1 - x0) * f:.2f}", y=f"{y0 + (y1 - y0) * f:.2f}")
            piece = deepcopy(edge)
            piece.attrib.update(id=f"{arm}_c{k}", to=node, length=f"{pos - previous_pos - (CONNECTION_M if k else 0):.2f}")
            piece.attrib["from"] = previous_node
            edges.append(piece)
            downstream = f"{arm}_c{k + 1}" if k + 1 < len(signals) else first_edge(arm)
            for lane in lanes:
                ET.SubElement(conns, "connection", {"from": f"{arm}_c{k}", "to": downstream,
                                                    "fromLane": str(lane), "toLane": str(lane),
                                                    "length": f"{CONNECTION_M:.2f}", "speed": edge.get("speed")})
            previous_node, previous_pos = node, pos
        edge.set("from", previous_node)
        edge.set("length", f"{length - previous_pos - CONNECTION_M:.2f}")
    for root, tag in ((nodes, "nod"), (edges, "edg"), (conns, "con")):
        ET.ElementTree(root).write(folder / f"corridor.{tag}.xml", encoding="UTF-8", xml_declaration=True)
    net = folder / "corridor.net.xml"
    topis.run("netconvert", "-n", folder / "corridor.nod.xml", "-e", folder / "corridor.edg.xml",
              "-x", folder / "corridor.con.xml", "-i", folder / "base.tll.xml", "--no-turnarounds", "true",
              "-o", net, folder=folder)
    topis.xml_write(net, ET.parse(net).getroot())
    check_lengths(net)
    return net


def check_lengths(net):
    """Each modelled approach must keep its TOPIS length from link start to the stop line."""
    tree = ET.parse(net)
    lengths = {e.get("id"): float(e.find("lane").get("length")) for e in tree.findall("edge")
               if e.get("function") != "internal"}
    for arm in ARMS:
        chain = [*segment_ids(arm), first_edge(arm)] + ([f"{arm}_in"] if arm in "NW" else [])
        total = sum(lengths[e] for e in chain) + CONNECTION_M * (len(chain) - 1)
        if abs(total - LINK_M[arm]) > 1.0:
            raise ValueError(f"{arm} approach is {total:.2f} m instead of {LINK_M[arm]} m")


def read_clock(period):
    """Per-second states of every in-link signal for one period, indexed by simulation second."""
    with CLOCK_FILE.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["period"] == period]
    clocks = {}
    for r in rows:
        cycle = int(r["cycle"])
        seq = clocks.setdefault(r["site"], [None] * cycle)
        for dt in range(int(r["duration"])):
            i = (int(r["start"]) + dt) % cycle
            if seq[i] is not None:
                raise ValueError(f"Overlapping clock rows for {period}/{r['site']}")
            seq[i] = r["state"]
    for site, seq in clocks.items():
        if None in seq:
            raise ValueError(f"Incomplete clock for {period}/{site}")
        k0 = ANCHOR_S[period] % len(seq)
        clocks[site] = seq[k0:] + seq[:k0]
    return clocks


def write_programs(path, period, net):
    """Static programs for the in-link signals, appended to an existing additional file."""
    clocks = read_clock(period)
    tree = ET.parse(path)
    root = tree.getroot()
    compiled = ET.parse(net)
    for arm, signals in SIGNALS.items():
        for site, _ in signals:
            tl = f"{arm}_{site}"
            size = len(compiled.find(f"tlLogic[@id='{tl}']/phase").get("state"))
            logic = ET.SubElement(root, "tlLogic", id=tl, type="static", programID=PROGRAM_ID, offset="0")
            for state, run in itertools.groupby(clocks[site]):
                color = "G" if state == G else "y" if state == Y else "r"
                ET.SubElement(logic, "phase", duration=str(sum(1 for _ in run)), state=color * size)
    topis.xml_write(path, root)


def activate(connection):
    for arm, signals in SIGNALS.items():
        for site, _ in signals:
            connection.trafficlight.setProgram(f"{arm}_{site}", PROGRAM_ID)


def corridor_layout(net):
    """Approach layout with every link segment from the TOPIS link start to the stop line."""
    layout = network_layout(net)
    tree = ET.parse(net)
    for arm in ARMS:
        chain = segment_ids(arm)
        original = layout["routes"][arm]
        lanes, via = [], []
        for k, edge in enumerate(chain):
            ids = [l.get("id") for l in tree.find(f"edge[@id='{edge}']").findall("lane")
                   if l.get("allow") != "pedestrian"]
            lanes += ids
            downstream = chain[k + 1] if k + 1 < len(chain) else original[0]
            via += [c.get("via") for c in tree.findall(f"connection[@from='{edge}'][@to='{downstream}']")
                    if c.get("via") and f"{edge}_{c.get('fromLane')}" in ids]
        layout["routes"][arm] = (*chain, *original)
        layout["approach_edges"][arm] = (*chain, *layout["approach_edges"][arm])
        layout["lanes"][arm] = [*lanes, *via, *layout["lanes"][arm]]
    return layout


def nearest_signal_m(net, layout):
    """Distance from the stop line to the closest upstream in-link signal, per arm."""
    from sensor_plan import lane_distances
    tree = ET.parse(net)
    result = {}
    for arm in ARMS:
        sections = lane_distances(tree, set(layout["lanes"][arm]), arm)
        last = first_edge(arm)
        result[arm] = round(max(o + l for lane, (o, l) in sections.items() if lane.startswith(f"{last}_")), 2)
    return result


def gate_west(path, period, seed):
    """Release west entries on the 화양시장 through green, as in west_model.gated_routes.

    A car drawn in red waits outside the measured link until green; queued cars leave at
    2-second spacing per feeder lane. The random draws match west_model (share 1.0).
    """
    clock = read_clock(period)[WEST_GATE]
    cycle = len(clock)
    tree = ET.parse(path)
    root = tree.getroot()
    rng = random.Random(seed + 6000000)
    next_depart = {}
    for car in root.findall("vehicle"):
        if car.get("id").split("_")[1] != "W":
            continue
        rng.random()  # through-share draw of west_model with share 1.0
        lane = rng.randrange(3)
        t = max(float(car.get("depart")), next_depart.get(lane, 0.0))
        while clock[math.ceil(t - 1e-9) % cycle] != G:
            t = math.floor(t + 1)
        car.set("depart", f"{t:.3f}")
        next_depart[lane] = t + 2.0
    vehicles = [v for v in root if v.tag != "vType"]
    root[:] = [v for v in root if v.tag == "vType"] + sorted(vehicles, key=lambda v: float(v.get("depart")))
    tree.write(path, encoding="UTF-8", xml_declaration=True)

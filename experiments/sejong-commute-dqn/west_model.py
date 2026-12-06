"""West-link diagnostic for the observed signals at Seoul intersections 1671, 21672 and 1672."""

import csv
import math
import random
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from environment import open_sumo
from field_signal import PROGRAM_ID, link_passages, write_program
from scenario import ARMS, NET, field_rates, make_demand, network_layout, topis

G = "protected-Movement-Allowed"
Y = "protected-clearance"


def make_network(folder):
    """Split the west approach at 194 m while retaining the main junction and its 334 m link."""
    topis.run(
        "netconvert",
        "-s",
        NET,
        "--plain-output-prefix",
        folder / "base",
        "-o",
        folder / "export.net.xml",
        folder=folder,
    )
    nodes, edges, conns = [
        ET.parse(folder / f"base.{tag}.xml").getroot() for tag in ("nod", "edg", "con")
    ]
    existing = edges.find("edge[@id='W_upstream']")
    west = nodes.find("node[@id='W']")
    stop = nodes.find("node[@id='W_split']")
    ratio = 194 / float(existing.get("length"))
    xy = {
        k: str(float(west.get(k)) + (float(stop.get(k)) - float(west.get(k))) * ratio)
        for k in ("x", "y")
    }
    ET.SubElement(nodes, "node", id="W_21672", type="traffic_light", radius="0.0", **xy)
    entry = deepcopy(existing)
    entry.attrib.update(id="W_outer", to="W_21672", length="194.00")
    edges.append(entry)
    existing.set("from", "W_21672")
    existing.set("length", f"{float(existing.get('length'))-194.0-0.10:.2f}")
    for lane in (1, 2, 3):
        ET.SubElement(
            conns,
            "connection",
            {
                "from": "W_outer",
                "to": "W_upstream",
                "fromLane": str(lane),
                "toLane": str(lane),
                "length": "0.10",
                "speed": "13.89",
            },
        )
    for root, tag in [(nodes, "nod"), (edges, "edg"), (conns, "con")]:
        ET.ElementTree(root).write(
            folder / f"corridor.{tag}.xml", encoding="UTF-8", xml_declaration=True
        )
    net = folder / "west.net.xml"
    topis.run(
        "netconvert",
        "-n",
        folder / "corridor.nod.xml",
        "-e",
        folder / "corridor.edg.xml",
        "-x",
        folder / "corridor.con.xml",
        "-i",
        folder / "base.tll.xml",
        "--no-turnarounds",
        "true",
        "-o",
        net,
        folder=folder,
    )
    compiled = ET.parse(net)
    topis.xml_write(net, compiled.getroot())
    return net


def read_clock(file, period):
    cycle = {"am": 170, "night": 150}[period]
    with file.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["period"] == period]
    clock = {}
    for r in rows:
        states = clock.setdefault(r["site"], [None] * cycle)
        for dt in range(int(r["duration"])):
            i = (int(r["start"]) + dt) % cycle
            assert states[i] is None
            states[i] = r["state"]
    assert all(all(v) for v in clock.values())
    return clock


def signal_program(folder, period, net, clock):
    path = folder / "field.add.xml"
    write_program(path, period, "protected", net)
    root = ET.parse(path).getroot()
    size = len(ET.parse(net).find("tlLogic[@id='W_21672']/phase").get("state"))
    tl = ET.SubElement(
        root, "tlLogic", id="W_21672", type="static", programID="west-observed", offset="0"
    )
    import itertools

    for v, interval in itertools.groupby(clock["21672"]):
        color = "G" if v == G else "y" if v == Y else "r"
        ET.SubElement(tl, "phase", duration=str(sum(1 for _ in interval)), state=color * size)
    ET.ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)
    return path


def gated_routes(path, clock, share, seed):
    """Form west entry platoons. Two observed incoming movements may feed this link.
    A car drawn in red waits outside the measured link until green; queued cars are
    released at assumed 2-second spacing on each feeder lane. No wait is added to its
    subsequent measured link time. Other demand records retain their original values.
    """
    tree = ET.parse(path)
    root = tree.getroot()
    rng = random.Random(seed + 6000000)
    west = [v for v in root.findall("vehicle") if v.get("id").split("_")[1] == "W"]
    C = len(clock["1671"])
    next_depart = {}
    for car in west:
        route = car.find("route")
        route.set("edges", "W_outer " + route.get("edges"))
        if share is None:
            continue
        through = rng.random() < share
        group = "1671" if through else "1671-left"
        approach_lane = rng.randrange(3) if through else 0
        queue = group, approach_lane
        t = max(float(car.get("depart")), next_depart.get(queue, 0.0))
        while clock[group][math.ceil(t - 1e-9) % C] != G:
            t = math.floor(t + 1)
        car.set("depart", f"{t:.3f}")
        next_depart[queue] = t + 2.0
    vehicles = [v for v in root if v.tag != "vType"]
    root[:] = [v for v in root if v.tag == "vType"] + sorted(
        vehicles, key=lambda v: float(v.get("depart"))
    )
    tree.write(path, encoding="UTF-8", xml_declaration=True)


def simulate(job, keep=None):
    from calibrate_field_demand import simulate as standard

    period, q, seed, mode, share, base = job
    if mode == "uniform":
        result = standard((period, q, seed))
        return dict(
            period=period,
            q=q,
            seed=seed,
            mode=mode,
            share=share,
            speeds=[result[a + "_kmh"] for a in ARMS],
            collisions=result["collisions"],
            unfinished=result["unfinished"],
            entered=[result[a + "_entered"] for a in ARMS],
            passed=[result[a + "_passed"] for a in ARMS],
        )
    base = Path(base)
    if keep is not None:
        keep.mkdir(parents=True, exist_ok=False)
    with nullcontext(keep) if keep is not None else TemporaryDirectory() as tmp:
        folder = Path(tmp)
        layout = network_layout()
        routes = folder / "routes.xml"
        make_demand(
            routes,
            period,
            sum(q),
            "burst" if period == "am" else "even",
            seed,
            300,
            3600,
            layout,
            q,
        )
        clock = read_clock(base / "clock.csv", period)
        gated_routes(routes, clock, share, seed)
        net = base / "west.net.xml"
        if mode == "open-mid":
            clock["21672"] = [G] * len(clock["21672"])
        program = signal_program(folder, period, net, clock)
        trips = folder / "trips.xml"
        args = [
            "-n",
            str(net),
            "-r",
            str(routes),
            "--seed",
            str(seed),
            "--no-step-log",
            "true",
            "--duration-log.disable",
            "true",
            "--time-to-teleport",
            "-1",
            "--collision.action",
            "warn",
            "--pedestrian.striping.jamtime.crossing",
            "-1",
            "--collision.check-junctions",
            "true",
            "--collision-output",
            str(folder / "collisions.xml"),
            "--tripinfo-output",
            str(trips),
            "--tripinfo-output.write-unfinished",
            "true",
            "--vehroute-output",
            str(folder / "vehicle_edges.xml"),
            "--vehroute-output.internal",
            "--vehroute-output.exit-times",
            "--vehroute-output.write-unfinished",
            "--additional-files",
            str(program),
            "--error-log",
            str(folder / "warnings.log"),
        ]
        with open_sumo(args) as c:
            c.trafficlight.setProgram("J", PROGRAM_ID)
            c.trafficlight.setProgram("W_21672", "west-observed")
            c.simulationStep(6300)
        stats = link_passages(folder, trips, 300, 3900)
        ped_overlaps = sum(
            "Collision of person" in line and "and person" in line
            for line in (folder / "warnings.log").open()
        )
        all_trips = ET.parse(trips)
        people_unfinished = sum(
            float(t.find("walk").get("arrival", "-1")) < 0
            for t in all_trips.iter("personinfo")
            if t.get("id").startswith("p1_")
        )
        finished = sum(
            t.get("id").startswith("v1_") and float(t.get("arrival")) >= 0
            for t in all_trips.iter("tripinfo")
        )
        return dict(
            period=period,
            q=q,
            seed=seed,
            mode=mode,
            share=share,
            speeds=[stats[a + "_link_kmh"] for a in ARMS],
            collisions=len(ET.parse(folder / "collisions.xml").findall("collision")),
            unfinished=sum(q) - finished,
            ped_overlap_warnings=ped_overlaps,
            people_unfinished=people_unfinished,
            entered=[stats[a + "_link_entered"] for a in ARMS],
            passed=[stats[a + "_link_passed"] for a in ARMS],
        )

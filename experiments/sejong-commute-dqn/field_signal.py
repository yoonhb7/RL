"""Regional fixed signal reconstructed from Seoul C-ITS intersection 1672."""
import csv
from xml.etree import ElementTree as ET

from scenario import ARMS, NET, ROOT, topis
from site_geometry import APPROACHES

PROGRAM_ID = "seoul-1672-fixed"
ENTRY_MODES = ("protected", "combined")


def timing_rows(period):
    with (ROOT / "field_signal_plan.csv").open(encoding="utf-8-sig") as file:
        stages = [r for r in csv.DictReader(file) if r["period"] == period]
    if [r["arm"] for r in stages] != list("NSEW"):
        raise ValueError(f"Expected N, S, E, W stages for {period}")
    return stages


def write_program(path, period, entry, net=NET):
    if entry not in ENTRY_MODES:
        raise ValueError(f"Unknown pedestrian admission mode: {entry}")
    stages = timing_rows(period)
    root = ET.parse(net).getroot()
    connections = root.findall("connection[@tl='J']")
    crossings = {e.get("id"): e.get("crossingEdges").split()[0][0]
                 for e in root.findall("edge[@function='crossing']")}
    size = len(root.find("tlLogic[@id='J']/phase").get("state"))
    extra = ET.Element("additional")
    tls = ET.SubElement(extra, "tlLogic", id="J", type="static", programID=PROGRAM_ID, offset="0")
    start_indices = set()
    for stage in stages:
        arm, crossing = stage["arm"], stage["crossing"]
        vehicles = [c for c in connections if c.get("from") == f"{arm}_in"]
        pedestrians = [int(c.get("linkIndex")) for c in connections if crossings.get(c.get("to")) == crossing]
        if not vehicles or not pedestrians or crossing != topis.RIGHT[arm]:
            raise ValueError(f"Missing or inconsistent links for {arm} / {crossing}")
        green, lead, walk, follow, yellow, red = (int(stage[k]) for k in
            ("vehicle_green", "ped_lead", "ped_G", "ped_P", "yellow", "post_red"))
        if min(green, walk, yellow) <= 0 or min(lead, follow, red, green-lead-walk-follow) < 0:
            raise ValueError(f"Invalid field timings for {period}/{arm}")
        admission = walk + (follow if entry == "combined" else 0)
        start_indices.add(len(tls))
        for duration, vehicle_color, open_crossing in (
            (lead, "green", False), (admission, "green", True),
            (green-lead-admission, "green", False), (yellow, "y", False), (red, "r", False),
        ):
            if not duration:
                continue
            state = ["r"] * size
            for c in vehicles:
                color = vehicle_color
                if vehicle_color == "green":
                    # The right turn crosses the concurrent walk and yields to pedestrians.
                    color = "g" if c.get("dir") == "r" else "G"
                state[int(c.get("linkIndex"))] = color
            if open_crossing:
                for idx in pedestrians:
                    state[idx] = "G"
            ET.SubElement(tls, "phase", duration=str(duration), state="".join(state))
    topis.xml_write(path, extra)
    return start_indices


def link_passages(folder, tripinfo, warmup, end):
    """Travel speed of actual link entrants, measured through stop-line edge exit."""
    trips = {t.get("id"): t for t in ET.parse(tripinfo).iter("tripinfo")}
    stats = {arm: dict(entered=0, passed=0, by_end=0, distance_m=0., time_s=0.) for arm in ARMS}
    with (folder / "link_passages.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(("vehicle", "arm", "entry_s", "entry_pos_m", "stopline_exit_s", "distance_m"))
        for vehicle in ET.parse(folder / "vehicle_edges.xml").iter("vehicle"):
            departure = float(vehicle.get("depart"))
            if not warmup <= departure < end:
                continue
            route = vehicle.find("route")
            edges = route.get("edges").split()
            arm = edges[0][0]
            idx = edges.index(f"{arm}_in") if f"{arm}_in" in edges else None
            times = route.get("exitTimes", "").split()
            exit_time = float(times[idx]) if idx is not None and idx < len(times) else -1.
            start_pos = float(trips[vehicle.get("id")].get("departPos"))
            distance = APPROACHES[arm].inbound_m - start_pos
            stats[arm]["entered"] += 1
            passed = exit_time > departure
            if passed:
                stats[arm]["passed"] += 1
                stats[arm]["by_end"] += int(exit_time < end)
                stats[arm]["distance_m"] += distance
                stats[arm]["time_s"] += exit_time-departure
            writer.writerow((vehicle.get("id"), arm, departure, start_pos,
                             exit_time if passed else "", round(distance, 2) if passed else ""))
    metrics = {}
    for arm, values in stats.items():
        for k,v in values.items():
            metrics[f"{arm}_link_{k}"] = v
        seconds = values["time_s"]
        metrics[f"{arm}_link_kmh"] = 3.6 * values["distance_m"] / seconds if seconds else None
    return metrics

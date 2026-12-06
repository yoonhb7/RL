"""Explicit detector coverage and live observations for the field benchmark."""

from collections import defaultdict
import json
from math import dist, isclose
from os import devnull
from xml.etree import ElementTree as ET

from field_control import ORDER
from scenario import ARMS, topis


NEAR_M = 100.0
UPSTREAM_M = 200.0
# Rounded up from the independent queue audit, bounded by each modeled approach.
QUEUE_TAIL_LIMITS_M = {"N": 1150.0, "E": 725.0, "S": 873.0}
SAMPLE_S = 1
STOP_SPEED_M_S = 0.1
LOOP_SETBACK_M = 1


def lane_distances(tree, lanes, arm):
    """Find the distance from each inbound lane's downstream end to the stop line."""
    lengths = {lane.get("id"): float(lane.get("length")) for lane in tree.findall("edge/lane")}
    predecessors = defaultdict(set)
    for link in tree.findall("connection"):
        source = f"{link.get('from')}_{link.get('fromLane')}"
        target = f"{link.get('to')}_{link.get('toLane')}"
        via = link.get("via")
        chain = [source, via, target] if via in lanes else [source, target]
        for upstream, downstream in zip(chain, chain[1:]):
            if upstream in lanes and downstream in lanes:
                predecessors[downstream].add(upstream)
    offsets = {lane: 0.0 for lane in lanes if lane.startswith(f"{arm}_in_")}
    pending = list(offsets)
    while pending:
        lane = pending.pop()
        for previous in predecessors[lane]:
            offset = offsets[lane] + lengths[lane]
            if previous in offsets:
                if not isclose(offsets[previous], offset, abs_tol=0.02):
                    raise ValueError(f"Multiple distances to the stop line for {previous}")
                continue
            offsets[previous] = offset
            pending.append(previous)
    if set(lanes) - offsets.keys():
        raise ValueError(f"Missing approach distances: {set(lanes) - offsets.keys()}")
    return {lane: (round(offsets[lane], 2), lengths[lane]) for lane in sorted(offsets)}


def west_signal_distance(net, layout):
    sections = lane_distances(ET.parse(net), set(layout["lanes"]["W"]), "W")
    return round(max(offset + length for lane, (offset, length) in sections.items()
                     if lane.startswith("W_upstream_")), 2)


def pedestrian_entrances(tree, crossings):
    """A waiting corner can lead to two crosswalks, each with two entrances."""
    zones = defaultdict(list)
    for arm, crossing in crossings.items():
        lane = tree.find(f"edge[@id='{crossing}']/lane")
        head, *_, tail = lane.get("shape").split()
        for connection, position, end in (
                (tree.find(f"connection[@to='{crossing}']"), head, "from"),
                (tree.find(f"connection[@from='{crossing}']"), tail, "to")):
            zone = connection.get(end)
            x, y = map(float, position.split(","))
            zones[zone].append(dict(arm=arm, crossing=crossing, x_m=x, y_m=y))
    if any(len(mouths) != 2 for mouths in zones.values()) or len(zones) != len(crossings):
        raise ValueError("Expected one entrance for each neighboring crosswalk at every corner")
    return dict(zones)


def detector_pieces(lengths, zone, low, high):
    pieces = []
    for lane, (offset, length) in lengths.items():
        near, far = max(low, offset), min(high, offset + length)
        if far - near < 0.001:
            continue
        start, end = round(offset + length - far, 2), round(offset + length - near, 2)
        pieces.append(dict(id=f"area_{zone}_{lane}", lane=lane, pos_m=start, end_pos_m=end,
                           near_stopline_m=round(near, 2), far_stopline_m=round(far, 2)))
    return pieces


def write_area_plan(folder, net, layout, west_limit_m, upstream_limits=None):
    tree = ET.parse(net)
    xml = ET.Element("additional")
    sections, limits, reference_lane_metres = {}, {}, {}
    for arm in ORDER:
        zones = {}
        original_limit = min(UPSTREAM_M, west_limit_m) if arm == "W" else UPSTREAM_M
        limit = (upstream_limits or {}).get(arm, original_limit)
        lengths = lane_distances(tree, set(layout["lanes"][arm]), arm)
        if limit > max(offset + length for offset, length in lengths.values()) + 0.001:
            raise ValueError(f"Detector end {limit}m is outside the {arm} approach")
        for zone, low, high in (("near", 0.0, NEAR_M), ("upstream", NEAR_M, limit)):
            zones[zone] = detector_pieces(lengths, zone, low, high)
            if not zones[zone]:
                raise ValueError(f"{arm} does not have coverage in the {zone} region")
            for piece in zones[zone]:
                ET.SubElement(xml, "laneAreaDetector", id=piece["id"], lane=piece["lane"],
                              pos=str(piece["pos_m"]), endPos=str(piece["end_pos_m"]), period="3600",
                              speedThreshold=str(STOP_SPEED_M_S), timeThreshold="0", file=devnull)
        sections[arm] = zones
        if upstream_limits:
            limits[arm] = limit
            reference = detector_pieces(lengths, "upstream", NEAR_M, original_limit)
            reference_lane_metres[arm] = sum(p["end_pos_m"] - p["pos_m"] for p in reference)
    topis.xml_write(folder / "area.add.xml", xml)
    spec = dict(sample_seconds=SAMPLE_S, stop_speed_m_s=STOP_SPEED_M_S, loop_setback_m=LOOP_SETBACK_M,
                near_limit_m=NEAR_M, upstream_limit_m=UPSTREAM_M, west_limit_m=west_limit_m,
                sections=sections, pedestrian_entrances=pedestrian_entrances(tree, layout["crossings"]))
    if upstream_limits:
        spec.update(upstream_limit_m=limits, upstream_reference_lane_m=reference_lane_metres)
    (folder / "sensor_plan.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


def count_vehicles(connection, sections):
    """Use the latest E2 detections; count each tracked vehicle by its current front position."""
    counts = []
    detector = connection.lanearea
    vehicles = connection.vehicle
    for zone in ("near", "upstream"):
        present = set()
        for piece in sections[zone]:
            lane = piece["lane"]
            for vehicle in detector.getLastStepVehicleIDs(piece["id"]):
                # Adjacent sensors can see different parts of the same vehicle.
                if vehicles.getLaneID(vehicle) != lane:
                    continue
                position = vehicles.getLanePosition(vehicle)
                if piece["pos_m"] <= position < piece["end_pos_m"]:
                    present.add(vehicle)
        counts.append((len(present), sum(vehicles.getSpeed(v) < STOP_SPEED_M_S for v in present)))
    return counts


def waiting_crossing(mouths, point):
    """Assign a tracked waiting position to the nearest of the corner's two entrances."""
    entrance = min(mouths, key=lambda mouth: dist(point, (mouth["x_m"], mouth["y_m"])))
    return ARMS.index(entrance["arm"])

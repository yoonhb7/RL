"""Four-stage control using quantities a field detector could measure."""

from dataclasses import dataclass
from math import ceil, floor, isfinite
from os import devnull
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from field_control import FieldEpisode, ORDER, intervals
from field_signal import timing_rows
from scenario import ARMS, topis
from sensor_plan import LOOP_SETBACK_M, UPSTREAM_M, count_vehicles, waiting_crossing
import numpy as np


DETECTOR_RANGE_M = 100
QUEUE_SPEED_M_S = 0.1
# Vehicle length plus standing minGap of the SUMO passenger vehicles.
QUEUED_VEHICLE_SPACE_M = 7.5
PASSAGE_GAP_S = 3
# The extra input is available phase extension time. No scheduled demand is observed.
OBS_SIZE = 23


@dataclass(frozen=True)
class ControlSettings:
    decision_seconds: int = 5
    max_green_factor: float = 1.25
    observe_upstream: bool = True
    right_turn_stopline: bool = False
    explicit_sensors: bool = False
    upstream_limits_m: dict[str, float] | None = None

    def __post_init__(self):
        if self.decision_seconds not in (5, 10) or self.max_green_factor not in (1.25, 1.5):
            raise ValueError("Compare decision intervals of 5 or 10 seconds and green factors of 1.25 or 1.5")
        if self.upstream_limits_m:
            if not self.explicit_sensors or not self.observe_upstream:
                raise ValueError("Extended detector ranges require explicit upstream sensors")
            if set(self.upstream_limits_m) - {"N", "E", "S"} or any(
                    not isfinite(end) or end < UPSTREAM_M for end in self.upstream_limits_m.values()):
                raise ValueError("Extend the N, E or S detector at or beyond 200m")


def build_stopline_yield_network(source, target):
    """Keep right-turn signal groups; move permissive yield to the junction entrance."""
    with TemporaryDirectory() as work:
        folder = Path(work)
        prefix = folder / "source"
        topis.run("netconvert", "-s", source, "--plain-output-prefix", prefix,
                  "-o", folder / "export.net.xml", folder=folder)
        connections = ET.parse(prefix.with_suffix(".con.xml"))
        for arm, dest in topis.RIGHT.items():
            links = connections.findall(f"connection[@from='{arm}_in'][@to='{dest}_out']")
            if not links:
                raise ValueError(f"Missing right-turn connection at J from {arm}")
            for link in links:
                link.set("contPos", "0")
        path = folder / "connections.xml"
        connections.write(path, encoding="UTF-8", xml_declaration=True)
        topis.run("netconvert", "-n", prefix.with_suffix(".nod.xml"), "-e", prefix.with_suffix(".edg.xml"),
                  "-x", path, "-i", prefix.with_suffix(".tll.xml"), "--no-turnarounds", "true",
                  "-o", target, folder=folder)


def crossing_lengths(net):
    tree = ET.parse(net)
    return {e.get("crossingEdges").split()[0][0]: float(e.find("lane").get("length"))
            for e in tree.findall("edge[@function='crossing']")}


def timing_limits(period, net, settings):
    """Use the observed service windows and check them against the modeled geometry."""
    lengths = crossing_lengths(net)
    rows = {}
    for row in timing_rows(period):
        green, lead, walk, clear, yellow, red = (
            int(row[k]) for k in ("vehicle_green", "ped_lead", "ped_G", "ped_P", "yellow", "post_red")
        )
        distance = lengths[row["crossing"]]
        # Police manual pp. 114–115: at least 4 s initial entry; 1 and 1.3 m/s
        # for total and flashing time, respectively. Round flashing as in the worked example.
        minimum_walk = ceil(4 + distance / 1.0)
        minimum_clear = floor(distance / 1.3 + 0.5)
        if walk + clear < minimum_walk or clear < minimum_clear or lead + walk + clear > green:
            raise ValueError(f"{period}/{row['arm']} observed timing too short for this SUMO crossing; "
                             "review crossing length and update the common fixed-time and adaptive programs")
        rows[row["arm"]] = dict(crossing=row["crossing"], length_m=distance,
                                handbook_walk_and_clear_s=minimum_walk, handbook_clear_s=minimum_clear,
                                minimum_s=lead + walk + clear, fixed_s=green,
                                maximum_s=ceil(green * settings.max_green_factor),
                                yellow_s=yellow, all_red_s=red)
    return rows


def detector_layout(net, layout):
    """Trace lane segments within the last 100 m and map each waiting area to its crossing."""
    tree = ET.parse(net)
    lanes = {lane.get("id"): (edge.get("id"), float(lane.get("length")))
             for edge in tree.findall("edge") for lane in edge.findall("lane")}
    zones = {}
    for link in tree.findall("connection[@tl='J']"):
        for arm, crossing in layout["crossings"].items():
            if link.get("to") == crossing:
                zones[link.get("from")] = ARMS.index(arm)
    if set(zones.values()) != set(range(len(ARMS))):
        raise ValueError("Missing detector mapping for a pedestrian waiting area")

    windows, passage_lanes = {}, {}
    for arm in ORDER:
        stopline = f"{arm}_in"
        near = [lane for lane in layout["lanes"][arm] if lanes[lane][0] == stopline]
        passage_lanes[arm] = near
        near_length = min(lanes[lane][1] for lane in near)
        windows[arm] = [(lane, max(0., lanes[lane][1] - DETECTOR_RANGE_M), lanes[lane][1]) for lane in near]
        for link in tree.findall(f"connection[@to='{stopline}']"):
            upstream, via = link.get("from"), link.get("via")
            if upstream != f"{arm}_upstream":
                continue
            feeder = f"{upstream}_{link.get('fromLane')}"
            if feeder not in lanes or via not in lanes:
                continue
            offset = near_length
            window = DETECTOR_RANGE_M - offset
            for lane in (via, feeder):
                length = lanes[lane][1]
                if window > 0:
                    segment = (lane, max(0., length - window), length)
                    if segment not in windows[arm]:
                        windows[arm].append(segment)
                window -= length
    return zones, windows, passage_lanes


def write_passage_detectors(path, passage_lanes):
    xml = ET.Element("additional")
    for lanes in passage_lanes.values():
        for lane in lanes:
            ET.SubElement(xml, "inductionLoop", id=f"passage_{lane}", lane=lane, pos=str(-LOOP_SETBACK_M),
                          period="3600", file=devnull)
    topis.xml_write(path, xml)


class DetectorEpisode(FieldEpisode):
    def __init__(self, connection, layout, vehicles, people, warmup, duration, fixed,
                 period, net, program, detectors, settings, area_plan=None):
        limits = timing_limits(period, net, settings)
        timeline = intervals(period, program, {a: row["maximum_s"] for a, row in limits.items()})
        super().__init__(connection, layout, vehicles, people, warmup, duration, fixed, timeline)
        self.decision_seconds = settings.decision_seconds
        self.observe_upstream = settings.observe_upstream
        self.wait_areas_by_crossing, self.windows, self.passage_lanes = detectors
        self.area_plan = area_plan
        self.assigned_crossings = {}
        self.phase_started_at = 0
        self.wait_areas = (area_plan["pedestrian_entrances"] if area_plan else self.wait_areas_by_crossing).keys()
        self.cycle_cap = sum(row["maximum_s"] + row["yellow_s"] + row["all_red_s"]
                             for row in limits.values())
        self.capacity = [sum(end - start for _, start, end in self.windows[arm]) / QUEUED_VEHICLE_SPACE_M
                         for arm in ORDER]
        self.upstream_capacity = [
            max(1.0, sum(connection.lane.getLength(lane) for lane in layout["lanes"][arm])
                / QUEUED_VEHICLE_SPACE_M - local_capacity)
            for arm, local_capacity in zip(ORDER, self.capacity)
        ]
        if area_plan:
            def storage(arm, zone):
                pieces = area_plan["sections"][arm][zone]
                return sum(p["end_pos_m"] - p["pos_m"] for p in pieces) / QUEUED_VEHICLE_SPACE_M
            self.capacity = [storage(arm, "near") for arm in ORDER]
            reference = area_plan.get("upstream_reference_lane_m")
            self.upstream_capacity = [
                reference[arm] / QUEUED_VEHICLE_SPACE_M if reference else storage(arm, "upstream")
                for arm in ORDER
            ]
        self.detected_at = -1
        self.upstream_stopped = [0] * 4
        self.stop_vehicles = [0] * 4
        self.approaching_vehicles = [0] * 4
        self.pedestrian_wait_seconds = 0
        self.residual_crossing_starts = 0

    def waiting_group(self, person, road):
        if not self.area_plan:
            return self.wait_areas_by_crossing[road]
        if person not in self.assigned_crossings:
            point = self.c.person.getPosition(person)
            self.assigned_crossings[person] = waiting_crossing(self.area_plan["pedestrian_entrances"][road], point)
        return self.assigned_crossings[person]

    def sample(self, observation_counts=False):
        previous_arm = self.interval.arm
        super().sample(observation_counts)
        if not self.transition:
            self.phase_started_at = self.time - self.elapsed
        if (previous_arm != self.interval.arm and self.on_crossing
                and self.warmup < self.time <= self.end):
            self.residual_crossing_starts += 1

    def tick_cost(self, reward, queued, ped_count):
        if self.warmup < self.time <= self.end:
            self.pedestrian_wait_seconds += ped_count
        return queued + ped_count

    def mask(self):
        valid = self.interval.part == "tail" and self.interval.minimum <= self.elapsed < self.interval.maximum
        return np.array([True, valid], dtype=bool)

    def observe_vehicles(self):
        if self.detected_at == self.time:
            return
        if self.area_plan:
            for i, arm in enumerate(ORDER):
                near, upper = count_vehicles(self.c, self.area_plan["sections"][arm])
                self.approaching_vehicles[i], self.stop_vehicles[i] = near
                self.upstream_stopped[i] = upper[1]
            self.detected_at = self.time
            return
        for i, arm in enumerate(ORDER):
            stopped = total = 0
            for lane, start, _ in self.windows[arm]:
                if start == 0:
                    total += self.c.lane.getLastStepVehicleNumber(lane)
                    stopped += self.c.lane.getLastStepHaltingNumber(lane)
                    continue
                for vehicle in self.c.lane.getLastStepVehicleIDs(lane):
                    if self.c.vehicle.getLanePosition(vehicle) >= start:
                        total += 1
                        stopped += int(self.c.vehicle.getSpeed(vehicle) < QUEUE_SPEED_M_S)
            self.stop_vehicles[i], self.approaching_vehicles[i] = stopped, total
        self.detected_at = self.time

    def observations(self):
        self.observe_vehicles()
        ped = [self.ped_groups[ARMS.index(a)] for a in ORDER]
        elapsed = self.elapsed
        remaining = max(0, self.interval.maximum - elapsed)
        if self.area_plan:
            upper = self.upstream_stopped
            elapsed = self.time - self.phase_started_at
            remaining = 0 if self.transition else remaining
        else:
            upper = [max(0, whole - local) for whole, local in zip(self.queues, self.stop_vehicles)]
        upstream = [n / cap for n, cap in zip(upper, self.upstream_capacity)] if self.observe_upstream else []
        return np.array(
            [n / capacity for n, capacity in zip(self.stop_vehicles, self.capacity)]
            + [n / capacity for n, capacity in zip(self.approaching_vehicles, self.capacity)]
            + [np.log1p(len(group)) for group in ped]
            + [max(group, default=0) / self.cycle_cap for group in ped]
            + [float(self.phase == i) for i in range(4)]
            + [elapsed / self.cycle_cap, float(self.transition), remaining / self.cycle_cap]
            + upstream,
            dtype=np.float32,
        )

    def sensor_snapshot(self):
        self.observe_vehicles()
        row = dict(time_s=self.time, vehicle_stage=self.interval.arm,
                   stage_part=self.interval.part, phase_elapsed_s=self.time - self.phase_started_at)
        for i, arm in enumerate(ORDER):
            group = self.ped_groups[ARMS.index(arm)]
            detected_stopped = self.stop_vehicles[i] + self.upstream_stopped[i]
            row.update({f"{arm}_near_total": self.approaching_vehicles[i],
                        f"{arm}_near_stopped": self.stop_vehicles[i],
                        f"{arm}_upper_stopped": self.upstream_stopped[i],
                        f"{arm}_whole_link_stopped_for_audit": self.queues[i],
                        f"{arm}_outside_sensor_stopped_for_audit": max(0, self.queues[i] - detected_stopped),
                        f"{arm}_waiting_people": len(group), f"{arm}_oldest_wait_s": max(group, default=0)})
        return row

    def rule(self):
        if not self.mask()[1]:
            return 0
        self.observe_vehicles()
        other_call = any(n for i, n in enumerate(self.approaching_vehicles) if i != self.phase)
        if not other_call and not any(self.ped_groups):
            return 0
        gap = min(self.c.inductionloop.getTimeSinceDetection(f"passage_{lane}")
                  for lane in self.passage_lanes[self.interval.arm])
        return int(gap >= PASSAGE_GAP_S)

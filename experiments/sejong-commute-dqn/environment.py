"""A shared SUMO episode and phase controller for all policies."""

from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
import os
import sys

from scenario import (ROOT, NET, ARMS, DECISION, MIN_GREEN, MAX_GREEN, FIXED,
                      YELLOW, ALL_RED, network_layout, make_demand, topis)

PREPARED = ROOT.parent.parent / "work/runtime"
if sys.prefix == sys.base_prefix and PREPARED.is_dir():
    sys.path.insert(0, str(PREPARED))
    os.environ.setdefault("SUMO_HOME", str(PREPARED / "sumo"))
DUTY_HANDLES = []
if os.name == "nt":
    dlls = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin"
    if dlls.is_dir():
        os.environ["PATH"] = str(dlls) + os.pathsep + os.environ.get("PATH", "")
        DUTY_HANDLES.append(os.add_dll_directory(str(dlls)))

from field_signal import PROGRAM_ID, write_program

import numpy as np

OBS_SIZE = 24
WAIT_THRESHOLD = 60
PED_WEIGHT = 2.0
LONG_WEIGHT = 3.0
REWARD_SCALE = 100.0
PED_PHASE = 4


@contextmanager
def open_sumo(command, gui=False):
    if gui:
        import traci
        from uuid import uuid4
        label = uuid4().hex
        traci.start([topis.binary("sumo-gui"), *command], label=label)
        connection = traci.getConnection(label)
    else:
        import libsumo as connection
        connection.start(["sumo", *command])
    try:
        yield connection
    finally:
        connection.close()


class Episode:
    def __init__(self, connection, layout, vehicles, people, warmup, duration, fixed=False, trace=None, field_starts=None):
        self.c = connection
        self.layout = layout
        self.vehicle_plan, self.person_plan = vehicles, people
        self.decision_seconds = DECISION
        self.warmup, self.end = warmup, warmup + duration
        self.active_people = set()
        self.pending = set()
        self.departure_schedule = iter(sorted((t, v) for v, t in vehicles.items()))
        self.next_departure = next(self.departure_schedule, None)
        self.wait_start, self.first_crossing, self.ped_wait = {}, {}, {}
        self.arrival = {}
        self.arrived_people = set()
        self.queue_seconds = 0
        self.switches = self.collisions = self.teleports = 0
        self.phase = self.elapsed = self.time = self.transition = 0
        self.clearance = 0
        self.fixed = fixed
        self.trace = trace
        self.crossing_ids = frozenset(layout["crossings"].values())
        self.wait_areas = {edge for edge in layout["walking_areas"] if edge.startswith(":J_")}
        self.ped_groups = [[] for _ in ARMS]
        self.on_crossing = set()
        self.groups = layout["observation_groups"]
        self.queues = [0] * 4
        self.vehicles = [0] * 4
        self.color = None
        self.field_starts = field_starts
        self.last_native_phase = None
        if field_starts is None:
            self.set_color(layout["states"][0])
        else:
            self.c.trafficlight.setProgram("J", PROGRAM_ID)

    def set_color(self, state):
        if state != self.color:
            self.c.trafficlight.setRedYellowGreenState("J", state)
            self.color = state

    def mask(self):
        valid = not self.transition and self.elapsed >= MIN_GREEN[self.phase]
        return np.array([True, valid], dtype=bool)

    def observations(self):
        counts = [len(group) for group in self.ped_groups]
        ages = [max(group, default=0) for group in self.ped_groups]
        values = ([q / 30 for q in self.queues] + [v / 90 for v in self.vehicles]
                  + [n / 15 for n in counts] + [w / 120 for w in ages]
                  + [float(self.phase == i) for i in range(5)]
                  + [self.elapsed / 60, float(bool(self.transition)), len(self.pending) / 30])
        return np.minimum(np.array(values, dtype=np.float32), 5.0)

    def start_switch(self):
        if self.warmup <= self.time < self.end:
            self.switches += 1
        if self.phase == PED_PHASE:
            self.transition = 2
            self.clearance = self.layout["clearance"]
            self.set_color(self.layout["all_red"])
        else:
            self.transition = 1
            self.clearance = YELLOW
            self.set_color(self.layout["states"][self.phase].replace("G", "y"))

    def signal_tick(self):
        if self.field_starts is not None:
            phase = self.c.trafficlight.getPhase("J")
            if (self.last_native_phase is not None and phase != self.last_native_phase
                    and phase in self.field_starts and self.warmup <= self.time < self.end):
                self.switches += 1
            self.last_native_phase = phase
            return
        if self.transition == 1 and self.clearance <= 0:
            self.transition = 2
            self.clearance = ALL_RED
            self.set_color(self.layout["all_red"])
        if self.transition == 2 and self.clearance <= 0:
            if self.phase == PED_PHASE:
                blocked = bool(self.on_crossing)
            else:
                blocked = any(self.c.lane.getLastStepVehicleNumber(lane)
                              for lane in self.layout["vehicle_internals"])
            if not blocked:
                self.phase = (self.phase + 1) % 5
                self.elapsed = self.transition = 0
                self.set_color(self.layout["states"][self.phase])
                return
        if not self.transition:
            limit = FIXED[self.phase] if self.fixed else MAX_GREEN[self.phase]
            if self.elapsed >= limit:
                self.start_switch()

    def sample(self, observation_counts=False):
        c = self.c
        self.active_people.update(c.simulation.getDepartedPersonIDList())
        done_people = c.simulation.getArrivedPersonIDList()
        self.arrived_people.update(done_people)
        self.active_people.difference_update(done_people)
        while self.next_departure is not None and self.next_departure[0] < self.time:
            self.pending.add(self.next_departure[1])
            self.next_departure = next(self.departure_schedule, None)
        self.pending.difference_update(c.simulation.getDepartedIDList())
        self.arrival.update((v, self.time) for v in c.simulation.getArrivedIDList())
        self.collisions += c.simulation.getCollidingVehiclesNumber()
        self.teleports += c.simulation.getStartingTeleportNumber()
        self.queues = [sum(c.lane.getLastStepHaltingNumber(lane) for lane in lanes)
                       for lanes in self.groups]
        if observation_counts:
            self.vehicles = [sum(c.lane.getLastStepVehicleNumber(lane) for lane in lanes)
                             for lanes in self.groups]
        self.ped_groups = [[] for _ in ARMS]
        self.on_crossing = set()
        for person in self.active_people:
            road = c.person.getRoadID(person)
            if road in self.crossing_ids:
                self.on_crossing.add(person)
                if person not in self.first_crossing:
                    self.first_crossing[person] = road
                    self.ped_wait[person] = self.time - self.wait_start.get(person, self.time)
            elif road in self.wait_areas and person not in self.first_crossing:
                if person in self.wait_start or c.person.getSpeed(person) < 0.1:
                    self.wait_start.setdefault(person, self.time)
                    group = self.waiting_group(person, road)
                    self.ped_groups[group].append(self.time - self.wait_start[person])

    def waiting_group(self, person, road):
        return int(person.split("_")[1])

    def tick_cost(self, reward, queued, ped_count):
        cost = queued + len(self.pending) + PED_WEIGHT * ped_count
        if reward == "B":
            cost += LONG_WEIGHT * sum(age >= WAIT_THRESHOLD for group in self.ped_groups for age in group)
        return cost

    def step(self, action, reward, limit):
        if action:
            if not self.mask()[action]:
                raise ValueError("Action requests an illegal signal transition")
            self.start_switch()
        cost = 0
        for _ in range(min(self.decision_seconds, limit - self.time)):
            self.signal_tick()
            self.c.simulationStep()
            self.time += 1
            if self.transition:
                self.clearance -= 1
            else:
                self.elapsed += 1
            self.sample(observation_counts=self.time % self.decision_seconds == 0)
            queued = sum(self.queues)
            ped_count = sum(map(len, self.ped_groups))
            if self.warmup < self.time <= self.end:
                self.queue_seconds += queued
            cost += self.tick_cost(reward, queued, ped_count)
            if self.trace is not None:
                self.trace(self)
        return -cost / REWARD_SCALE

    def rule(self):
        if not self.mask()[1]:
            return 0
        if self.phase == PED_PHASE:
            return int(not any(self.ped_groups) and any(self.queues))
        own = self.queues[self.phase]
        other = max(q for phase, q in enumerate(self.queues) if phase != self.phase)
        pedestrians = any(self.ped_groups)
        if not own:
            return int(other > 0 or pedestrians)
        if self.elapsed < FIXED[self.phase]:
            return 0
        oldest = max((max(group, default=0) for group in self.ped_groups), default=0)
        # A pedestrian call can end the discretionary extension only when
        # the controller can serve it by moving to the next phase.
        if self.phase + 1 == PED_PHASE and oldest >= WAIT_THRESHOLD:
            return 1
        return int((other > 0 or pedestrians) and own < other + 4)

    def measured(self, ident, departure):
        return self.warmup <= departure < self.end

    def metrics(self):
        veh = {v: t for v, t in self.vehicle_plan.items() if self.measured(v, t)}
        people = {p for p, t in self.person_plan.items() if self.measured(p, t)}
        att = [self.arrival[v] - departure for v, departure in veh.items() if v in self.arrival]
        waits = [self.ped_wait[p] for p in people if p in self.ped_wait]
        missing_v, missing_p = len(veh) - len(att), len(people) - len(waits)
        return {
            "vehicles": len(veh), "people": len(people),
            "att_s": float(np.mean(att)) if att and not missing_v else None,
            "att_completed_s": float(np.mean(att)) if att else None,
            "aql": self.queue_seconds / (self.end - self.warmup),
            "throughput": sum(self.arrival.get(v, float("inf")) <= self.end for v in veh),
            "ped_mean_s": float(np.mean(waits)) if waits and not missing_p else None,
            "ped_p95_s": float(np.percentile(waits, 95)) if waits and not missing_p else None,
            "ped_over60_pct": 100 * sum(wait > WAIT_THRESHOLD for wait in waits) / len(waits)
            if waits and not missing_p else None,
            "unfinished_v": missing_v, "uncrossed_p": missing_p,
            "remaining_p": len(people - self.arrived_people), "pending_v": len(veh.keys() & self.pending),
            "switches": self.switches, "collision_events": self.collisions, "teleports": self.teleports,
        }


@contextmanager
def episode(folder, period, volume, pattern, seed, warmup, duration, policy, gui=False, trace=None,
            tripinfo=None, ped_entry="protected", direction_rates=None):
    folder.mkdir(parents=True, exist_ok=True)
    routes = folder / "demand.rou.xml"
    layout = network_layout()
    vehicles, people = make_demand(routes, period, volume, pattern, seed, warmup, duration, layout, direction_rates)
    command = ["-n", str(NET), "-r", str(routes), "--seed", str(seed),
               "--no-step-log", "true", "--duration-log.disable", "true", "--time-to-teleport", "-1",
               "--collision.action", "warn", "--pedestrian.striping.jamtime.crossing", "-1"]
    additions = []
    field_starts = None
    if policy == "site-fixed":
        program = folder / "field_signal.add.xml"
        field_starts = write_program(program, period, ped_entry)
        additions.append(program)
        tripinfo = tripinfo or folder / "link_trips.xml"
        command += ["--vehroute-output", str(folder / "vehicle_edges.xml"),
                    "--vehroute-output.internal", "--vehroute-output.exit-times",
                    "--vehroute-output.write-unfinished", "--tripinfo-output.write-unfinished",
                    "--collision.check-junctions", "true", "--collision-output", str(folder / "collisions.xml"),
                    "--error-log", str(folder / "sumo-warnings.log")]
    if tripinfo is not None:
        command += ["--tripinfo-output", str(tripinfo)]
    if gui:
        from landmarks import write_gui_layers
        from xml.etree import ElementTree as ET

        j = ET.parse(NET).getroot().find("junction[@id='J']")
        origin = tuple(float(j.get(axis)) for axis in ("x", "y"))
        additional, settings = write_gui_layers(folder, origin)
        additions.append(additional)
        command += ["--start", "--quit-on-end", "--delay", "45", "--gui-settings-file", str(settings)]
    if additions:
        command += ["--additional-files", ",".join(map(str, additions))]
    with open_sumo(command, gui) as connection:
        env = Episode(connection, layout, vehicles, people, warmup, duration, policy == "fixed", trace, field_starts)
        if gui:
            connection.gui.setZoom("View #0", 670)
            connection.gui.setSchema("View #0", "Campus")
            junction = connection.junction.getPosition("J")
            connection.gui.setOffset("View #0", *junction)
        yield env

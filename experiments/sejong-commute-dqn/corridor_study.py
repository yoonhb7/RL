"""Main experiment at C-ITS 1672 with the observed in-link signals (decisions of 2026-12-05).

- Network: every C-ITS signal inside the four approach links (corridor.py, D-3).
- Demand: corridor_demand.csv, refitted to TOPIS with the in-link signals (D-2, D-3).
- Detection: E2 0-100 m and 100 m up to 200 m or the nearest upstream signal (D-7).
- State: the 27 detector inputs of detector_control plus 4 zone mean speeds (D-A).
- Reward: -(1/100) x sum over the 5 s of [sum over zone vehicles (1 - v/v_max)
  + waiting pedestrians], vehicle-second = person-second (D-B, section 5.1).
- Metrics: mean vehicle delay (timeLoss + departDelay) and mean pedestrian wait (D-C).
- Training: one agent per period, checkpoints every N episodes, chosen on the
  validation seeds by total person-delay (D-6, D-1). Test seeds are run separately.
"""

import argparse
import copy
import random
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
import csv
import hashlib
import json
import math
from os import devnull
from pathlib import Path
import shutil
from statistics import mean
import sys
import time
from xml.etree import ElementTree as ET

import numpy as np

import corridor
from detector_control import ControlSettings, DetectorEpisode, detector_layout, timing_limits, write_passage_detectors
from environment import open_sumo
from field_control import ORDER
from field_signal import link_passages, timing_rows, write_program
from run import ALGORITHMS, agent_for, load_learning, prepare, write_csv
from scenario import ARMS, NIGHT_PED_RATE, PED_RATE, ROOT, make_demand, topis
from sensor_plan import (LOOP_SETBACK_M, NEAR_M, SAMPLE_S, STOP_SPEED_M_S, UPSTREAM_M, detector_pieces,
                         lane_distances, pedestrian_entrances)

PERIODS = ("am", "pm", "night")
WARMUP, HORIZON, DRAIN = 900, 3600, 2400
VMAX = 13.89  # speed limit of every approach lane (50 km/h)
OBS = 31
SETTINGS = ControlSettings(decision_seconds=5, max_green_factor=1.25, observe_upstream=True, explicit_sensors=True)
VALIDATION_SEEDS = (7301, 7302, 7303)
# Test seeds fixed on 2026-12-06 before any use (D-1); not used for any earlier run or choice.
TEST_SEEDS = tuple(range(9101, 9111))
BASELINES = ("fixed", "rule")
DEMAND_FILE = ROOT / "corridor_demand.csv"
REWARD_SCALE = 100.0
# Round options (set per worker from the study config):
#   aligned: decisions at the minimum green and on a 5 s grid anchored at the observed green, so the
#            action space contains the observed fixed plan (round 1 used a plain 5 s grid).
#   spat:    upstream signal state (C-ITS SPaT) of the platoon source of each approach in the state.
#   reward:  "zone" (rounds 1-2: detector-zone delay) or "approach" (round 3: delay on every lane of the
#            TOPIS approach link plus vehicles waiting to enter; zone cost hid spillback, section 9.2).
#   ped:     "person" (person-second = vehicle-second) or "group" (round 3: waiting people weighted by
#            vehicles/pedestrians per hour so the cost is the sum of the two group means; Cederle beta 0.5).
#   stable:  round 4: Mao 2023 Table 2 (p.171) learner settings: Adam lr 3e-4, batch 128, gamma 0.99
#            per decision, soft target update tau 0.01 ("because of stabler performance", p.169).
#   cycle_cap: round 5: every cycle (north stage start to next north start) stays within the observed
#            field cycle (AM/PM 170 s, night 150 s); the controller only redistributes green inside it.
#            FHWA STM p.44 and p.186 (longer cycles add pedestrian delay, capacity only marginally),
#            RX-6 p.82 and p.109; the field cycle is shared with 1671/21672 (section 9.1).
#            "budget" (round 5): each cycle may use at most the field cycle, counted from its north start.
#            "forceoff" (round 6): fixed force-offs (FHWA STM p.15 and p.168): every stage must end by the
#            end of its observed green on the fixed 170/150 s grid, so cycle length and offsets are kept;
#            a stage may end early and the next stage may use the time up to its own force-off.
#            "forceoff-capped": also limit the elapsed time since the actual north start. An early
#            north start followed by a later one can otherwise exceed the cycle on a fixed grid.
#   ped_call: pedestrian-call operation (RX-6 printed p.31 / PDF p.39: 보행자 작동신호기 / 보행자 자동인식
#            신호기 may be installed "보행자 수가 적거나 일정 시간대에만 보행자가 횡단하는 경우"). The walk
#            interval of a stage is given only if someone is waiting at its crosswalk when the walk would
#            start; otherwise the stage skips it and its minimum green is the vehicle minimum, 15 s for a
#            main movement (RX-6 printed p.89: "보행 신호를 고려하지 않아도 되는 현시의 최소녹색시간은
#            주교통류(보통 직진)인 경우는 15초"; printed p.69: "보행신호가 작동되는 경우는 최소 녹색시간이
#            보행신호시간보다 짧아서는 안 된다").
#            The field fixed plan never skips (it is the observed plan).
#   smdp:    round 7 (D-15, DECISION_LOG D-MDP-01 of 12-02): store experience only between states where the
#            controller can actually choose (advance allowed), sum the rewards in between and discount by the
#            elapsed seconds, gamma_s ** E with gamma_s = 0.99 ** (1/10) (same horizon as before). Wan & Hwang
#            2018 Sec. 3.3 eqs. 4-5 discount by the time between decisions for the same reason.
#   demand_range: round 7 (D-11): each training episode draws one vehicle-demand scale from this range
#            (Kwesiga 2026 Sec. 5.3, Tan 2022 Tables 10-12, Poudel 1-2.25x). Pedestrian volume stays at A1.
OPTIONS = dict(aligned=False, spat=False, reward="zone", ped="person", stable=False, cycle_cap=False,
               ped_call=False, smdp=False, demand_range=None, network="corridor")
GAMMA_PER_SECOND = 0.99 ** (1 / 10)
Q_HORIZON_CUT_S = 1800  # D-14: only decisions at least this long before the hour ends enter the Q-bias
PED_CALL_MIN_GREEN = 15


def learn_soft(agent, batch_size, gamma, tau):
    """One DQN / Double DQN update with a Polyak target instead of the 250-update hard copy."""
    import torch
    from torch.nn import functional as F
    from traffic_rl.dqn import bootstrap_values
    batch = agent.rng.sample(agent.memory, batch_size)
    states, actions, rewards, next_states, dones, masks = zip(*batch)
    states = torch.as_tensor(np.array(states), dtype=torch.float32)
    next_states = torch.as_tensor(np.array(next_states), dtype=torch.float32)
    actions = torch.as_tensor(actions, dtype=torch.int64)
    rewards = torch.as_tensor(rewards, dtype=torch.float32)
    dones = torch.as_tensor(dones, dtype=torch.float32)
    masks = torch.as_tensor(np.array(masks), dtype=torch.bool)
    with torch.no_grad():
        values = bootstrap_values(agent.online(next_states), agent.target(next_states), masks, agent.double)
        targets = rewards + gamma * (1 - dones) * values
    current = agent.online(states).gather(1, actions[:, None]).squeeze(1)
    loss = F.smooth_l1_loss(current, targets)
    agent.optimizer.zero_grad()
    loss.backward()
    torch.nn.utils.clip_grad_norm_(agent.online.parameters(), 10.0)
    agent.optimizer.step()
    agent.updates += 1
    with torch.no_grad():
        for target, online in zip(agent.target.parameters(), agent.online.parameters()):
            target.mul_(1 - tau).add_(online, alpha=tau)
    return float(loss.item())
def learn_smdp(agent, batch_size):
    """One DQN / Double DQN update on decision-to-decision transitions with their own discount.

    Same loss, gradient clip and 250-update hard target copy as traffic_rl.dqn.DQNAgent.learn; only the
    discount differs per sample (gamma_s ** elapsed seconds).
    """
    import torch
    from torch.nn import functional as F
    from traffic_rl.dqn import bootstrap_values
    batch = agent.rng.sample(agent.memory, batch_size)
    states, actions, rewards, next_states, dones, masks, discounts = zip(*batch)
    states = torch.as_tensor(np.array(states), dtype=torch.float32)
    next_states = torch.as_tensor(np.array(next_states), dtype=torch.float32)
    actions = torch.as_tensor(actions, dtype=torch.int64)
    rewards = torch.as_tensor(rewards, dtype=torch.float32)
    dones = torch.as_tensor(dones, dtype=torch.float32)
    masks = torch.as_tensor(np.array(masks), dtype=torch.bool)
    discounts = torch.as_tensor(discounts, dtype=torch.float32)
    with torch.no_grad():
        values = bootstrap_values(agent.online(next_states), agent.target(next_states), masks, agent.double)
        targets = rewards + discounts * (1 - dones) * values
    current = agent.online(states).gather(1, actions[:, None]).squeeze(1)
    loss = F.smooth_l1_loss(current, targets)
    agent.optimizer.zero_grad()
    loss.backward()
    torch.nn.utils.clip_grad_norm_(agent.online.parameters(), 10.0)
    agent.optimizer.step()
    agent.updates += 1
    if agent.updates % 250 == 0:
        agent.target.load_state_dict(agent.online.state_dict())
    return float(loss.item())


# Platoon source per approach: nearest upstream signal; for the west the 화양시장 release (link start).
SPAT_SOURCE = {"N": "1695", "E": "1673", "S": "4336", "W": "1671"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def corridor_rates(period, scale=1.0):
    with DEMAND_FILE.open(encoding="utf-8-sig") as f:
        rows = {r["arm"]: int(r["vehicles_per_hour"]) for r in csv.DictReader(f) if r["period"] == period}
    return tuple(int(round(rows[a] * scale)) for a in ARMS)


def ped_weight(period):
    if OPTIONS.get("ped") != "group":
        return 1.0
    return sum(corridor_rates(period)) / (NIGHT_PED_RATE if period == "night" else PED_RATE)


def pattern_of(period):
    return "even" if period == "night" else "burst"


def obs_size():
    return OBS + 8 * bool(OPTIONS.get("spat"))


def study_agent_for(algorithm, seed):
    agent = agent_for(algorithm, seed, obs_size())
    if OPTIONS["network"] == "1205":
        import torch

        sys.path.insert(0, str(ROOT.parent / "sejong-field-4phase-dqn"))
        try:
            from v2_networks import DuelingQNet, StandardQNet
        finally:
            sys.path.pop(0)
        torch.manual_seed(seed)
        network = DuelingQNet if algorithm == "dueling" else StandardQNet
        agent.online = network(obs_dim=obs_size())
        agent.target = copy.deepcopy(agent.online).eval()
        agent.optimizer = torch.optim.Adam(agent.online.parameters(), lr=1e-3)
    return agent


def schema(period):
    return dict(version="corridor-1", period=period, obs=obs_size(), options=dict(OPTIONS), order="".join(ORDER), actions=["hold", "advance"],
                decision=SETTINGS.decision_seconds, max_green_factor=SETTINGS.max_green_factor,
                state="27 detector inputs (detector_control) + 4 zone mean speeds / 13.89",
                reward="-(zone delay sum(1-v/13.89) + waiting pedestrians) per second, 5 s sum / 100",
                detector="E2 0-100 m, 100 m to min(200 m, nearest upstream signal)",
                net="corridor.py", clock_sha256=digest(corridor.CLOCK_FILE), demand_sha256=digest(DEMAND_FILE),
                bootstrap_at_time_limit=True)


# ----------------------------------------------------------------------------- inputs

def write_area_plan(folder, net, layout, limits):
    tree = ET.parse(net)
    xml = ET.Element("additional")
    sections = {}
    for arm in ORDER:
        lengths = lane_distances(tree, set(layout["lanes"][arm]), arm)
        zones = {}
        for zone, low, high in (("near", 0.0, NEAR_M), ("upstream", NEAR_M, limits[arm])):
            zones[zone] = detector_pieces(lengths, zone, low, high)
            if not zones[zone]:
                raise ValueError(f"{arm} has no {zone} detector")
            for piece in zones[zone]:
                ET.SubElement(xml, "laneAreaDetector", id=piece["id"], lane=piece["lane"], pos=str(piece["pos_m"]),
                              endPos=str(piece["end_pos_m"]), period="3600", speedThreshold=str(STOP_SPEED_M_S),
                              timeThreshold="0", file=devnull)
        sections[arm] = zones
    topis.xml_write(folder / "area.add.xml", xml)
    spec = dict(sample_seconds=SAMPLE_S, stop_speed_m_s=STOP_SPEED_M_S, loop_setback_m=LOOP_SETBACK_M,
                near_limit_m=NEAR_M, upstream_limit_m=limits, sections=sections,
                pedestrian_entrances=pedestrian_entrances(tree, layout["crossings"]))
    (folder / "sensor_plan.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


def setup_inputs(folder):
    folder.mkdir(parents=True, exist_ok=False)
    net = corridor.build_network(folder)
    layout = corridor.corridor_layout(net)
    signal_m = corridor.nearest_signal_m(net, layout)
    limits = {a: min(UPSTREAM_M, signal_m[a]) for a in ARMS}
    for period in PERIODS:
        target = folder / period
        target.mkdir()
        program = target / "field.add.xml"
        write_program(program, period, "protected", net)
        corridor.write_programs(program, period, net)
        timing_limits(period, net, SETTINGS)
        _, _, lanes = detector_layout(net, layout)
        write_passage_detectors(target / "passage.add.xml", lanes)
        write_area_plan(target, net, layout, limits)
    shutil.copyfile(DEMAND_FILE, folder / "corridor_demand.csv")
    shutil.copyfile(corridor.CLOCK_FILE, folder / "inlink_clock.csv")
    return dict(nearest_signal_m=signal_m, detector_limit_m=limits)


_LAYOUT = {}


def cached_layout(net):
    key = str(net)
    if key not in _LAYOUT:
        layout = corridor.corridor_layout(net)
        _LAYOUT[key] = (layout, detector_layout(net, layout))
    return _LAYOUT[key]


def build_route(path, inputs, period, seed, scale=1.0):
    path.parent.mkdir(parents=True, exist_ok=True)
    rates = corridor_rates(period, scale)
    layout, _ = cached_layout(inputs / "corridor.net.xml")
    make_demand(path, period, sum(rates), pattern_of(period), seed, WARMUP, HORIZON, layout, rates)
    corridor.gate_west(path, period, seed)
    return path


def shared_route(inputs, period, seed, scale=1.0):
    tag = "" if scale == 1.0 else f"-x{scale:g}"
    path = inputs / "routes" / f"{period}{tag}" / f"{seed}.rou.xml"
    if not path.exists():
        build_route(path, inputs, period, seed, scale)
    return path


# ----------------------------------------------------------------------------- environment

class CorridorEpisode(DetectorEpisode):
    """Detector state plus zone speeds; reward = zone vehicle delay + waiting people."""

    def __init__(self, *args, **kwargs):
        self.zone = [dict(near_total=0, near_stopped=0, up_total=0, up_stopped=0, speed_sum=0.0, delay=0.0)
                     for _ in ORDER]
        self.greens, self.north_starts = {}, []
        self.scanned_at = -1
        self.zone_delay_seconds = 0.0
        self.vehicle_zone_delay = {}
        self.approach_delay_seconds = 0.0
        super().__init__(*args, **kwargs)
        self.ped_weight = ped_weight(args[7])
        self.points = {}
        for interval in self.timeline:
            low, ref, high = interval.minimum, interval.reference, interval.maximum
            self.points[interval.arm] = {low} | {ref + 5 * k for k in range(-40, 41) if low <= ref + 5 * k < high}
        rows = {r["arm"]: r for r in timing_rows(args[7])}
        self.cap_cycle = sum(int(r["vehicle_green"]) + int(r["yellow"]) + int(r["post_red"]) for r in rows.values())
        self.stage_min = {i.arm: i.minimum for i in self.timeline}
        self.stage_clear = {a: int(rows[a]["yellow"]) + int(rows[a]["post_red"]) for a in ORDER}
        self.cycle_start, self.last_stage = 0, self.phase
        # Pedestrian-call operation: tail interval of each stage and the decision grid without a walk.
        self.tail_index = {iv.arm: k for k, iv in enumerate(self.timeline) if iv.part == "tail"}
        self.points_no_walk = {}
        for interval in self.timeline:
            low, ref, high = PED_CALL_MIN_GREEN, interval.reference, interval.maximum
            self.points_no_walk[interval.arm] = {low} | {ref + 5 * k for k in range(-40, 41) if low <= ref + 5 * k < high}
        # Force-off of each stage: end of its observed vehicle green, seconds after the north start.
        self.force_off, clock = {}, 0
        for arm in ORDER:
            clock += int(rows[arm]["vehicle_green"])
            self.force_off[arm] = clock
            clock += self.stage_clear[arm]
        clocks = corridor.read_clock(args[7])
        self.spat = []
        for arm in ORDER:
            seq = [s == corridor.G for s in clocks[SPAT_SOURCE[arm]]]
            cycle = len(seq)
            to_change = [next(d for d in range(1, cycle + 1) if seq[(i + d) % cycle] != seq[i]) if len(set(seq)) > 1
                         else cycle for i in range(cycle)]
            self.spat.append((seq, to_change, cycle))

    def scan(self):
        if self.scanned_at == self.time:
            return
        c = self.c
        for i, arm in enumerate(ORDER):
            z = self.zone[i]
            speed_sum = delay = 0.0
            for name in ("near", "upstream"):
                present = {}
                for piece in self.area_plan["sections"][arm][name]:
                    lane = piece["lane"]
                    for v in c.lanearea.getLastStepVehicleIDs(piece["id"]):
                        # Adjacent sensors can see parts of one vehicle; count its front once.
                        if c.vehicle.getLaneID(v) != lane:
                            continue
                        if piece["pos_m"] <= c.vehicle.getLanePosition(v) < piece["end_pos_m"]:
                            present[v] = c.vehicle.getSpeed(v)
                stopped = sum(s < STOP_SPEED_M_S for s in present.values())
                if name == "near":
                    z["near_total"], z["near_stopped"] = len(present), stopped
                else:
                    z["up_total"], z["up_stopped"] = len(present), stopped
                for v, s in present.items():
                    loss = max(0.0, 1.0 - s / VMAX)
                    delay += loss
                    speed_sum += s
                    if v.startswith("v1_"):
                        self.vehicle_zone_delay[v] = self.vehicle_zone_delay.get(v, 0.0) + loss
            z["speed_sum"], z["delay"] = speed_sum, delay
        self.scanned_at = self.time

    def approach_delay(self):
        c = self.c
        total = 0.0
        for lanes in self.groups:
            for lane in lanes:
                n = c.lane.getLastStepVehicleNumber(lane)
                if n:
                    total += n * max(0.0, 1.0 - c.lane.getLastStepMeanSpeed(lane) / VMAX)
        return total

    def tick_cost(self, reward, queued, ped_count):
        self.scan()
        delay = sum(z["delay"] for z in self.zone)
        measured = self.warmup < self.time <= self.end
        if measured:
            self.pedestrian_wait_seconds += ped_count
            self.zone_delay_seconds += delay
        if OPTIONS.get("reward") == "approach":
            delay = self.approach_delay() + len(self.pending)
            if measured:
                self.approach_delay_seconds += delay
        return delay + self.ped_weight * ped_count

    def observe_vehicles(self):
        self.scan()
        for i, z in enumerate(self.zone):
            self.approaching_vehicles[i], self.stop_vehicles[i] = z["near_total"], z["near_stopped"]
            self.upstream_stopped[i] = z["up_stopped"]
        self.detected_at = self.time

    def observations(self):
        base = super().observations()
        if OPTIONS.get("cycle_cap"):
            # Time left to the effective maximum green (index 22 of the detector state).
            base[22] = 0.0 if self.transition else max(0, self.max_green() - self.elapsed) / self.cycle_cap
        speeds = []
        for z in self.zone:
            n = z["near_total"] + z["up_total"]
            speeds.append(z["speed_sum"] / n / VMAX if n else 1.0)
        extra = []
        if OPTIONS.get("spat"):
            for seq, to_change, cycle in self.spat:
                i = self.time % cycle
                extra += [float(seq[i]), to_change[i] / cycle]
        return np.concatenate([base, np.asarray(speeds + extra, dtype=np.float32)])

    def read_signal(self):
        super().read_signal()
        if not hasattr(self, "tail_index"):
            return
        if self.interval.part == "lead":
            self.stage_started_at = self.time - self.elapsed
        if self.walk_skipped is not None and self.interval.arm != self.walk_skipped:
            self.walk_skipped = None
        if self.walk_skipped == self.interval.arm and self.interval.part == "tail":
            # The program offset of the tail includes the skipped walk; count from the stage start.
            self.elapsed = self.time - self.stage_started_at

    walk_skipped = None
    stage_started_at = 0

    def stage_minimum(self):
        if self.walk_skipped == self.interval.arm and self.interval.part == "tail":
            return PED_CALL_MIN_GREEN
        return self.interval.minimum

    def skip_walk_if_no_call(self):
        """At the last second of the lead interval, go straight to the tail if nobody waits."""
        if not OPTIONS.get("ped_call") or self.fixed or self.interval.part != "lead":
            return
        tl = self.c.trafficlight
        if tl.getNextSwitch("J") > self.time + 1 + 1e-6:
            return
        if self.ped_groups[ARMS.index(self.interval.crossing)]:
            return
        tl.setPhase("J", self.tail_index[self.interval.arm])
        self.walk_skipped = self.interval.arm
        if self.warmup < self.time <= self.end:
            self.walks_skipped += 1

    walks_skipped = 0

    def max_green(self):
        """Static maximum, or the latest end that keeps this cycle within the field cycle."""
        limit = self.interval.maximum
        mode = OPTIONS.get("cycle_cap")
        if not mode:
            return limit
        start = self.time - self.elapsed
        if mode in ("forceoff", "forceoff-capped"):
            arm, cycle = self.interval.arm, self.cap_cycle
            earliest = start + self.stage_minimum()
            force = earliest + (self.force_off[arm] - earliest) % cycle
            limit = min(limit, force - start)
        if mode in ("budget", "forceoff-capped"):
            k = ORDER.index(self.interval.arm)
            used = start - self.cycle_start
            # Future pedestrian calls are unknown, so reserve the full required walk and clearance.
            rest = self.stage_clear[ORDER[k]] + sum(self.stage_min[a] + self.stage_clear[a] for a in ORDER[k + 1:])
            limit = min(limit, self.cap_cycle - used - rest)
        minimum = self.stage_minimum() if mode == "forceoff-capped" else self.interval.minimum
        return max(minimum, limit)

    def sample(self, observation_counts=False):
        before = self.interval.part
        super().sample(observation_counts)
        measured = self.warmup < self.time <= self.end
        if self.interval.part == "yellow" and before != "yellow" and measured:
            # D-14: green actually given to the stage (lead to yellow onset).
            yellow_start = self.time - (self.elapsed - self.interval.offset)
            self.greens.setdefault(self.interval.arm, []).append(yellow_start - self.stage_started_at)
        if self.phase != self.last_stage:
            if self.phase == 0:
                self.cycle_start = self.time - self.elapsed
                if measured:
                    self.north_starts.append(self.time)
            self.last_stage = self.phase

    greens = None
    north_starts = None

    def stage_statistics(self):
        cycles = [b - a for a, b in zip(self.north_starts, self.north_starts[1:])]
        row = dict(cycles=len(cycles), cycle_mean_s=mean(cycles) if cycles else None,
                   cycle_sd_s=float(np.std(cycles)) if cycles else None,
                   cycle_max_s=max(cycles) if cycles else None)
        for arm in ORDER:
            g = self.greens.get(arm, [])
            row[f"green_{arm}_mean_s"] = mean(g) if g else None
        return row

    def pressure_rule(self):
        """Cyclic max-pressure (Levin, Hu & Odell 2020, TR-C 120:102828, Sec. 3.4).

        With the pressures held over the planning horizon, the cyclic program keeps the current phase while
        it has the largest pressure and otherwise moves on toward the larger one ("When queues are shorter,
        cycle lengths will also decrease as phase switching occurs more frequently"). Pressure of a stage =
        vehicles seen by the detector zone of its approach (the exits are free-flowing, so the downstream
        term is zero). Same decision points, minimum/maximum greens, force-offs and pedestrian call as the
        other controllers.
        """
        if not self.mask()[1]:
            return 0
        self.observe_vehicles()
        pressure = [z["near_total"] + z["up_total"] for z in self.zone]
        own = pressure[self.phase]
        return int(own < max(p for i, p in enumerate(pressure) if i != self.phase))

    def mask(self):
        valid = self.interval.part == "tail" and self.stage_minimum() <= self.elapsed < self.max_green()
        return np.array([True, valid], dtype=bool)

    def signal_tick(self):
        self.skip_walk_if_no_call()
        if not self.fixed and self.interval.part == "tail":
            tl = self.c.trafficlight
            remaining = 0 if self.advance_requested else max(0, self.max_green() - self.elapsed)
            if tl.getNextSwitch("J") != self.time + remaining:
                tl.setPhaseDuration("J", remaining)
        self.advance_requested = False

    def at_decision_point(self):
        points = self.points_no_walk if self.walk_skipped == self.interval.arm else self.points
        return bool(self.mask()[1]) and self.elapsed in points[self.interval.arm]

    def step(self, action, reward, limit):
        if not OPTIONS.get("aligned"):
            return super().step(action, reward, limit)
        if action:
            if not self.mask()[action]:
                raise ValueError("Action requests an illegal signal transition")
            self.start_switch()
        cost, ticks = 0.0, 0
        while self.time < limit and ticks < self.decision_seconds:
            self.signal_tick()
            self.c.simulationStep()
            self.time += 1
            ticks += 1
            self.sample()
            queued = sum(self.queues)
            ped_count = sum(map(len, self.ped_groups))
            if self.warmup < self.time <= self.end:
                self.queue_seconds += queued
            cost += self.tick_cost(reward, queued, ped_count)
            if self.at_decision_point():
                break
        return -cost / REWARD_SCALE


@contextmanager
def simulation(inputs, period, route, seed, policy, folder=None):
    net = inputs / "corridor.net.xml"
    program = inputs / period / "field.add.xml"
    tree = ET.parse(route)
    plans = [{v.get("id"): float(v.get("depart")) for v in tree.findall(tag)} for tag in ("vehicle", "person")]
    area_plan = json.loads((inputs / period / "sensor_plan.json").read_text(encoding="utf-8"))
    additional = [program, inputs / period / "passage.add.xml", inputs / period / "area.add.xml"]
    args = ["-n", str(net), "-r", str(route), "--seed", str(seed),
            "--additional-files", ",".join(map(str, additional)), "--no-step-log", "true",
            "--duration-log.disable", "true", "--time-to-teleport", "-1", "--collision.action", "warn",
            "--collision.check-junctions", "true", "--pedestrian.striping.jamtime.crossing", "-1",
            "--step-length", str(SAMPLE_S)]
    if folder is not None:
        args += ["--error-log", str(folder / "warnings.log"), "--tripinfo-output", str(folder / "trips.xml"),
                 "--tripinfo-output.write-unfinished", "--collision-output", str(folder / "collisions.xml"),
                 "--vehroute-output", str(folder / "vehicle_edges.xml"), "--vehroute-output.internal",
                 "--vehroute-output.exit-times", "--vehroute-output.write-unfinished"]
    else:
        args += ["--no-warnings", "true"]
    with open_sumo(args) as c:
        corridor.activate(c)
        layout, detectors = cached_layout(net)
        yield CorridorEpisode(c, layout, *plans, WARMUP, HORIZON, policy == "fixed", period, net, program,
                              detectors, SETTINGS, area_plan)


# ----------------------------------------------------------------------------- evaluation

def q_value(agent, obs, action):
    import torch
    with torch.no_grad():
        return float(agent.online(torch.as_tensor(obs).unsqueeze(0))[0, action])


def q_bias(q_log, reward_log, start, stop):
    """D-14: greedy Q estimate minus the discounted return that followed (gamma_s per second).

    The return runs to the end of the evaluation run; decisions after `stop` are left out so that the
    cut-off tail weighs at most gamma_s ** 1800 = 0.16 of the return.
    """
    if not q_log:
        return dict(q_mean=None, return_mean=None, q_bias_mean=None, q_decisions=0)
    returns, g = {}, 0.0
    for i in range(len(reward_log) - 1, -1, -1):
        t, r = reward_log[i]
        nxt = reward_log[i + 1][0] if i + 1 < len(reward_log) else t
        g = r + GAMMA_PER_SECOND ** (nxt - t) * g
        returns[t] = g
    pairs = [(q, returns[t]) for t, q in q_log if start < t <= stop and t in returns]
    if not pairs:
        return dict(q_mean=None, return_mean=None, q_bias_mean=None, q_decisions=0)
    return dict(q_mean=mean(q for q, _ in pairs), return_mean=mean(g for _, g in pairs),
                q_bias_mean=mean(q - g for q, g in pairs), q_decisions=len(pairs))


def evaluate(inputs, period, seed, policy, agent, folder, route=None, keep=True):
    folder.mkdir(parents=True, exist_ok=True)
    route = route or shared_route(inputs, period, seed)
    demand_sha = digest(route)
    with simulation(inputs, period, route, seed, policy, folder) as env:
        prepare(env)
        limit = env.end + DRAIN
        advances = eligible = 0
        q_log, reward_log = [], []
        while env.time < limit:
            action = 0
            if policy == "rule":
                action = env.rule()
            elif policy == "pressure":
                action = env.pressure_rule()
            elif policy in ALGORITHMS:
                obs, mask = env.observations(), env.mask()
                action = agent.act(obs, mask)
                if mask[1]:
                    q_log.append((env.time, q_value(agent, obs, action)))
            if env.time < env.end and policy != "fixed" and env.mask()[1]:
                eligible += 1
                advances += action
            step_start = env.time
            reward_log.append((step_start, env.step(action, "A", env.end if env.time < env.end else limit)))
            if (env.time >= env.end and len(env.arrival) == len(env.vehicle_plan)
                    and len(env.arrived_people) == len(env.person_plan)):
                break
        m = env.metrics()
        m.update(env.stage_statistics(), walks_skipped=env.walks_skipped,
                 **q_bias(q_log, reward_log, env.warmup, env.end - Q_HORIZON_CUT_S))
        waits = [w for p, w in env.ped_wait.items() if p.startswith("p1_")]
        zone = [env.vehicle_zone_delay.get(v, 0.0) for v in env.vehicle_plan if v.startswith("v1_")]
        m.update(ped_max_s=max(waits) if waits else None, zone_delay_seconds=env.zone_delay_seconds,
                 pedestrian_wait_seconds=env.pedestrian_wait_seconds,
                 reward_cost=(env.approach_delay_seconds if OPTIONS.get("reward") == "approach" else env.zone_delay_seconds)
                 + env.ped_weight * env.pedestrian_wait_seconds, approach_delay_seconds=env.approach_delay_seconds,
                 vehicle_stop_seconds=env.queue_seconds, residual_crossing_starts=env.residual_crossing_starts,
                 approach_zone_delay_mean_s=mean(zone) if zone else None,
                 eligible_decisions=eligible, requested_advances=advances)
    trips = [t for t in ET.parse(folder / "trips.xml").iter("tripinfo") if t.get("id").startswith("v1_")]
    done = [t for t in trips if float(t.get("arrival")) >= 0]
    delay = [float(t.get("timeLoss")) + float(t.get("departDelay")) for t in done]
    by_arm = {a: [float(t.get("timeLoss")) + float(t.get("departDelay")) for t in done
                  if t.get("id").split("_")[1] == a] for a in ARMS}
    m.update(delay_mean_s=mean(delay) if delay and len(done) == len(trips) else None,
             delay_completed_mean_s=mean(delay) if delay else None,
             vehicles_measured=len(trips), vehicles_arrived=len(done),
             person_delay_total_s=sum(delay) + sum(waits),
             **{f"delay_{a}_s": mean(v) if v else None for a, v in by_arm.items()})
    m.update(link_passages(folder, folder / "trips.xml", WARMUP, WARMUP + HORIZON))
    with (folder / "warnings.log").open() as f:
        m["ped_overlap_warnings"] = sum("Collision of person" in line and "and person" in line for line in f)
    m["junction_collisions"] = len(ET.parse(folder / "collisions.xml").findall("collision"))
    if not keep:
        shutil.rmtree(folder)
    return dict(period=period, policy=policy, demand_seed=seed, demand_sha256=demand_sha, **m)


def load_weights(agent, path):
    torch, _, _ = load_learning(obs_size())
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    agent.online.load_state_dict(checkpoint["state_dict"])
    agent.online.eval()
    return checkpoint


# ----------------------------------------------------------------------------- training

def train_agent(task):
    inputs, out, algorithm, seed, period, cfg = task
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    OPTIONS.update(cfg.get("options", {}))
    agent = study_agent_for(algorithm, seed)
    episodes, every = cfg["episodes"], cfg["checkpoint_every"]
    decision = SETTINGS.decision_seconds
    total = episodes * math.ceil(HORIZON / decision)
    learning_start, learning_every = 256 * 10 // decision, 4 * 10 // decision
    gamma = 0.99 ** (decision / 10)
    agent.memory = deque(maxlen=20_000 * 10 // decision)
    stable = OPTIONS.get("stable")
    if stable:
        import torch
        gamma = 0.99
        agent.optimizer = torch.optim.Adam(agent.online.parameters(), lr=3e-4)
    model_schema = schema(period)
    metadata = dict(algorithm=algorithm, seed=seed, period=period, episodes=episodes, gamma=gamma, stable=bool(stable),
                    learning_start=learning_start, learning_every=learning_every,
                    replay_capacity=agent.memory.maxlen, epsilon="1 -> 0.05 linear over 70% of decisions")
    steps, rows = 0, []
    route = out / "train.rou.xml"
    smdp, demand_range = OPTIONS.get("smdp"), OPTIONS.get("demand_range")
    for k in range(episodes):
        demand_seed = 100_000 + seed * 1000 + k
        scale = 1.0
        if demand_range:
            # One draw per episode from its own stream, so the arrival draws keep their seeds.
            scale = round(random.Random(demand_seed + 9_000_000).uniform(*demand_range), 3)
        build_route(route, inputs, period, demand_seed, scale)
        gain, losses = 0.0, []
        with simulation(inputs, period, route, demand_seed, algorithm) as env:
            prepare(env)
            pending = None
            while env.time < env.end:
                state, mask = env.observations(), env.mask()
                epsilon = max(0.05, 1.0 - 0.95 * steps / max(1, total * 0.7))
                if smdp and mask[1]:
                    if pending is not None:
                        agent.memory.append((pending[0], pending[1], pending[2], state, False, mask,
                                             GAMMA_PER_SECOND ** (env.time - pending[3])))
                    action = agent.act(state, mask, epsilon)
                    pending = [state, action, 0.0, env.time]
                elif smdp:
                    action = 0
                else:
                    action = agent.act(state, mask, epsilon)
                step_start = env.time
                signal = env.step(action, "A", env.end)
                if smdp:
                    if pending is not None:
                        pending[2] += GAMMA_PER_SECOND ** (step_start - pending[3]) * signal
                else:
                    agent.memory.append((state, action, signal, env.observations(), False, env.mask()))
                steps += 1
                gain += signal
                if len(agent.memory) >= learning_start and steps % learning_every == 0:
                    if smdp:
                        losses.append(learn_smdp(agent, 64))
                    else:
                        losses.append(learn_soft(agent, 128, gamma, 0.01) if stable else agent.learn(gamma=gamma))
            if smdp and pending is not None:
                # Time-limit end: keep the bootstrap (Pardo et al.), as before.
                agent.memory.append((pending[0], pending[1], pending[2], env.observations(), False, env.mask(),
                                     GAMMA_PER_SECOND ** (env.time - pending[3])))
            rows.append(dict(episode=k + 1, demand_seed=demand_seed, scale=scale, epsilon=round(epsilon, 4),
                             total_reward=gain,
                             zone_delay_s=env.zone_delay_seconds, ped_wait_s=env.pedestrian_wait_seconds,
                             switches=env.switches, updates=agent.updates,
                             loss=float(np.mean(losses)) if losses else None))
        if (k + 1) % every == 0 or k + 1 == episodes:
            agent.save(out / "checkpoints" / f"ep{k + 1:04d}.pt", model_schema, {**metadata, "episode": k + 1})
    route.unlink(missing_ok=True)
    write_csv(out / "training.csv", rows)
    train_s = time.monotonic() - started
    # Choose the checkpoint with the lowest validation person-delay (vehicle delay + pedestrian wait).
    choice = []
    scales = cfg.get("validation_scales", [1.0])
    for path in sorted((out / "checkpoints").glob("ep*.pt")):
        load_weights(agent, path)
        results = [evaluate(inputs, period, s, algorithm, agent, out / "validation-tmp" / f"{path.stem}-{s}-{x:g}",
                            route=shared_route(inputs, period, s, x), keep=False)
                   for s in cfg["validation_seeds"] for x in scales]
        choice.append(dict(checkpoint=path.stem, episode=int(path.stem[2:]),
                           person_delay_total_s=mean(r["person_delay_total_s"] for r in results),
                           delay_mean_s=mean(r["delay_completed_mean_s"] for r in results),
                           ped_mean_s=mean(r["ped_mean_s"] for r in results if r["ped_mean_s"] is not None),
                           unfinished=sum(r["vehicles_measured"] - r["vehicles_arrived"] for r in results)))
    shutil.rmtree(out / "validation-tmp", ignore_errors=True)
    write_csv(out / "checkpoint_validation.csv", choice)
    eligible = [c for c in choice if c["unfinished"] == 0] or choice
    if OPTIONS.get("ped") == "group":
        best = min(eligible, key=lambda c: (c["delay_mean_s"] + c["ped_mean_s"], -c["episode"]))
    else:
        best = min(eligible, key=lambda c: (c["person_delay_total_s"], -c["episode"]))
    shutil.copyfile(out / "checkpoints" / f"{best['checkpoint']}.pt", out / "model.pt")
    load_weights(agent, out / "model.pt")
    rows = [dict(algorithm=algorithm, tr_seed=seed, checkpoint=best["checkpoint"],
                 **evaluate(inputs, period, s, algorithm, agent, out / f"validation-{s}"))
            for s in cfg["validation_seeds"]]
    write_csv(out / "evaluation.csv", rows)
    (out / "timing.json").write_text(json.dumps(dict(train_s=train_s, total_s=time.monotonic() - started,
                                                     chosen=best["checkpoint"])))
    print(f"{period} {algorithm} seed {seed}: chose {best['checkpoint']} in {time.monotonic() - started:.0f}s", flush=True)
    return rows


def run_baseline(task):
    inputs, out, policy, period, seeds, options = task[:6]
    scales = task[6] if len(task) > 6 else [1.0]
    OPTIONS.update(options)
    rows = [dict(algorithm=policy, tr_seed="", checkpoint="", scale=x,
                 **evaluate(inputs, period, s, policy, None, out / f"{period}-{s}-{x:g}",
                            route=shared_route(inputs, period, s, x)))
            for x in scales for s in seeds]
    write_csv(out / f"evaluation-{period}.csv", rows)
    return rows


T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
        11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 19: 2.093, 29: 2.045}


def t975(df):
    """Two-sided 95% Student t quantile (scipy in this environment conflicts with numpy)."""
    return T975.get(df) or T975[max(k for k in T975 if k <= df)]


def summarize(out, rows, baselines=BASELINES):
    """Mean over training seeds of the per-seed validation means, with paired differences to fixed."""
    summary = []
    scales = sorted({float(r.get("scale", 1.0) or 1.0) for r in rows})
    for period, scale in [(p, x) for p in PERIODS for x in scales]:
        here = [r for r in rows if r["period"] == period and float(r.get("scale", 1.0) or 1.0) == scale]
        fixed = {r["demand_seed"]: r for r in here if r["algorithm"] == "fixed"}
        for policy in (*baselines, *ALGORITHMS):
            group = [r for r in here if r["algorithm"] == policy]
            if not group:
                continue
            for metric in ("delay_completed_mean_s", "ped_mean_s", "ped_p95_s", "att_completed_s",
                           "approach_zone_delay_mean_s", "switches", "junction_collisions"):
                by_seed = {}
                for r in group:
                    if r[metric] is not None:
                        by_seed.setdefault(r["tr_seed"], []).append(r[metric])
                values = [mean(v) for v in by_seed.values()]
                diffs = {}
                for r in group:
                    base = fixed.get(r["demand_seed"])
                    if base and r[metric] is not None and base[metric] is not None:
                        diffs.setdefault(r["tr_seed"], []).append(r[metric] - base[metric])
                d = [mean(v) for v in diffs.values()]
                row = dict(period=period, scale=scale, policy=policy, metric=metric, n_train_seeds=len(values),
                           mean=mean(values) if values else None)
                if len(values) > 1:
                    half = t975(len(values) - 1) * np.std(values, ddof=1) / math.sqrt(len(values))
                    row.update(ci95_low=row["mean"] - half, ci95_high=row["mean"] + half)
                if d:
                    row["diff_vs_fixed"] = mean(d)
                    if len(d) > 1:
                        half = t975(len(d) - 1) * np.std(d, ddof=1) / math.sqrt(len(d))
                        row.update(diff_ci95_low=mean(d) - half, diff_ci95_high=mean(d) + half)
                summary.append(row)
    keys = list(dict.fromkeys(k for r in summary for k in r))
    with (out / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(summary)


def benchmark(args):
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Choose an empty results directory: {out}")
    inputs = out / "inputs"
    OPTIONS.update(aligned=args.aligned, spat=args.spat, reward=args.reward, ped=args.ped, stable=args.stable,
                   cycle_cap=args.cycle_cap or False, ped_call=args.ped_call, smdp=args.smdp,
                   demand_range=args.demand_range, network=args.network)
    baselines = tuple(args.baselines)
    info = setup_inputs(inputs)
    periods = args.periods
    for period in periods:
        for s in VALIDATION_SEEDS:
            for x in args.validation_scales:
                shared_route(inputs, period, s, x)
    cfg = dict(study="corridor-main", schema={p: schema(p) for p in periods}, episodes=args.episodes,
               checkpoint_every=args.checkpoint_every, train_seeds=args.train_seeds, baselines=list(baselines),
               validation_seeds=list(VALIDATION_SEEDS), validation_scales=list(args.validation_scales),
               warmup_s=WARMUP, horizon_s=HORIZON, drain_limit_s=DRAIN,
               rates_NESW={p: corridor_rates(p) for p in periods}, algorithms=args.algorithms,
               options=dict(OPTIONS), **info)
    (out / "config.json").write_text(json.dumps(cfg, indent=2))
    periods_by_workload = sorted(periods, key=lambda p: sum(corridor_rates(p)), reverse=True)
    tasks = [(inputs, out / f"{p}-{a}-{s}", a, s, p, cfg) for p in periods_by_workload for a in args.algorithms
             for s in args.train_seeds]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        base = [pool.submit(run_baseline, (inputs, out / policy, policy, p, VALIDATION_SEEDS, cfg["options"],
                                           cfg["validation_scales"]))
                for policy in baselines for p in periods]
        trained = [pool.submit(train_agent, t) for t in tasks]
        rows = [r for f in base + trained for r in f.result()]
    write_csv(out / "evaluation.csv", rows)
    summarize(out, rows, baselines)
    print(f"{len(rows)} evaluations in {out}", flush=True)


def _test_one(task):
    inputs, out, period, policy, tr_seed, seed, options = task[:7]
    scale, model = (task[7], task[8]) if len(task) > 8 else (1.0, "selected")
    OPTIONS.update(options)
    agent = None
    if policy in ALGORITHMS:
        agent = study_agent_for(policy, tr_seed)
        folder = out / f"{period}-{policy}-{tr_seed}"
        if model == "final":
            last = max((folder / "checkpoints").glob("ep*.pt"))
            load_weights(agent, last)
        else:
            load_weights(agent, folder / "model.pt")
    folder = out / "test" / f"{period}-{policy}-{tr_seed or 'base'}-{model}-{scale:g}-{seed}"
    row = evaluate(inputs, period, seed, policy, agent, folder, route=shared_route(inputs, period, seed, scale),
                   keep=False)
    return dict(algorithm=policy, tr_seed=tr_seed or "", model=model if agent else "", scale=scale, **row)


def test(args):
    """Evaluate the chosen models and both baselines of a finished study on the test seeds, once."""
    out = args.study.resolve()
    cfg = json.loads((out / "config.json").read_text())
    target = out / "test_evaluation.csv"
    if target.exists():
        raise FileExistsError(f"Test seeds were already evaluated for {out}")
    OPTIONS.update(cfg.get("options", {}))
    inputs = out / "inputs"
    periods = list(cfg["rates_NESW"])
    seeds = tuple(args.seeds) if args.seeds else TEST_SEEDS
    scales = tuple(args.scales)
    models = ("selected", "final") if args.final else ("selected",)
    baselines = cfg.get("baselines", list(BASELINES))
    for period in periods:
        for s in seeds:
            for x in scales:
                shared_route(inputs, period, s, x)
    opts = cfg.get("options", {})
    tasks = [(inputs, out, p, b, None, s, opts, x, "") for p in periods for b in baselines for s in seeds
             for x in scales]
    tasks += [(inputs, out, p, a, tr, s, opts, x, m) for p in periods for a in cfg["algorithms"]
              for tr in cfg["train_seeds"] for s in seeds for x in scales for m in models]
    (out / "test_protocol.json").write_text(json.dumps(dict(seeds=list(seeds), scales=list(scales), models=models,
                                                            baselines=baselines), indent=2))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(_test_one, tasks))
    write_csv(target, rows)
    print(f"{len(rows)} test evaluations in {target}", flush=True)


def warmup_check(args):
    """D-5: network vehicle count and zone queue over time under the fixed plan."""
    out = args.out.resolve()
    inputs = out / "inputs"
    if not inputs.exists():
        setup_inputs(inputs)
    jobs = [(inputs, p, s) for p in PERIODS for s in (5101, 5102, 5103)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for part in pool.map(_warmup_trace, jobs) for r in part]
    write_csv(out / "warmup_trace.csv", rows)


def _warmup_trace(job):
    inputs, period, seed = job
    route = build_route(inputs / "routes" / "warmup" / f"{period}-{seed}.rou.xml", inputs, period, seed)
    rows = []
    with simulation(inputs, period, route, seed, "fixed") as env:
        env.fixed = True
        while env.time < WARMUP + HORIZON:
            env.step(0, "A", WARMUP + HORIZON)
            if env.time % 60 == 0:
                rows.append(dict(period=period, seed=seed, minute=env.time // 60,
                                 vehicles_in_network=env.c.vehicle.getIDCount(),
                                 zone_stopped=sum(z["near_stopped"] + z["up_stopped"] for z in env.zone),
                                 link_stopped=sum(env.queues), waiting_people=sum(map(len, env.ped_groups))))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("benchmark")
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--episodes", type=int, default=150)
    b.add_argument("--checkpoint-every", type=int, default=10)
    b.add_argument("--train-seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    b.add_argument("--algorithms", nargs="+", default=list(ALGORITHMS), choices=ALGORITHMS)
    b.add_argument("--periods", nargs="+", default=list(PERIODS), choices=PERIODS)
    b.add_argument("--workers", type=int, default=22)
    b.add_argument("--network", choices=("corridor", "1205"), default="corridor",
                   help="Q-network architecture; data and control settings are selected separately")
    b.add_argument("--aligned", action="store_true", help="decision points include the observed green")
    b.add_argument("--spat", action="store_true", help="upstream signal state in the observation")
    b.add_argument("--reward", choices=("zone", "approach"), default="zone")
    b.add_argument("--ped", choices=("person", "group"), default="person")
    b.add_argument("--stable", action="store_true", help="Mao 2023 learner settings")
    b.add_argument("--cycle-cap", choices=("budget", "forceoff", "forceoff-capped"), default=None,
                   help="budget: elapsed cycle limit; forceoff: fixed offsets; forceoff-capped: both")
    b.add_argument("--ped-call", action="store_true",
                   help="walk only on a pedestrian call; 15 s vehicle minimum otherwise (RX-6 printed p.31, p.89)")
    b.add_argument("--smdp", action="store_true", help="decision-to-decision experience, discount per second (D-15)")
    b.add_argument("--demand-range", type=float, nargs=2, default=None,
                   help="training vehicle-demand scale drawn per episode, e.g. 0.7 1.3 (D-11)")
    b.add_argument("--validation-scales", type=float, nargs="+", default=[1.0])
    b.add_argument("--baselines", nargs="+", default=list(BASELINES), choices=("fixed", "rule", "pressure"))
    s = sub.add_parser("test")
    s.add_argument("--study", type=Path, required=True)
    s.add_argument("--workers", type=int, default=22)
    s.add_argument("--seeds", type=int, nargs="+", default=None, help="test seeds (default 9101-9110)")
    s.add_argument("--scales", type=float, nargs="+", default=[1.0])
    s.add_argument("--final", action="store_true", help="also evaluate the last checkpoint (D-13)")
    w = sub.add_parser("warmup")
    w.add_argument("--out", type=Path, required=True)
    w.add_argument("--workers", type=int, default=9)
    args = parser.parse_args()
    {"benchmark": benchmark, "warmup": warmup_check, "test": test}[args.command](args)


if __name__ == "__main__":
    main()

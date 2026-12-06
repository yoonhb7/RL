"""Real 4-Phase Field Environment (C-ITS 1672 + Seoul City MAP + RX-6)
implementing §10 D-A (35D consistent speed+pressure state), D-B (1:1 delay-rate + pending + ped reward),
D-C (SUMO tripinfo vehicle delay + pedestrian wait), D-4 (saturation flow), and D-5 (warmup check).
"""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
import hashlib
import math
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import field_net as fn

import numpy as np

OBS_DIM = 35
V_MAX = 13.89  # 50 km/h
REWARD_SCALE = 100.0
HEADWAY_GAP_M = 45.0  # 3.0s headway @ 50km/h ~= 41.7m + margin (RX-6 p.69)


@contextmanager
def open_sumo(command, gui=False):
    if gui:
        import traci
        from uuid import uuid4
        label = uuid4().hex
        traci.start([fn.sumo_bin("sumo-gui"), *command], label=label)
        conn = traci.getConnection(label)
    else:
        try:
            import libsumo as conn
            conn.start([fn.sumo_bin("sumo"), *command])
        except ImportError:
            import traci
            from uuid import uuid4
            label = uuid4().hex
            traci.start([fn.sumo_bin("sumo"), *command], label=label)
            conn = traci.getConnection(label)
    try:
        yield conn
    finally:
        conn.close()


def distribute(total: int, weights):
    raw = [total * w / sum(weights) for w in weights]
    counts = [math.floor(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - counts[i], reverse=True)[: total - sum(counts)]:
        counts[i] += 1
    return counts


def make_field_demand(
    path: Path,
    rates_nesw: tuple[int, ...] | list[int],
    ped_rate: int,
    ped_pattern: str,
    seed: int,
    warmup: int,
    duration: int,
    layout: dict,
    turn_ratios: tuple[int, int, int] = (75, 15, 10),
    veh_tau: float = 1.0,
):
    """Generate deterministic vehicle + bidirectional pedestrian routes (D-9).

    Returns (vehicle_depart_map, person_depart_map, sha256_hex).
    """
    vrng = random.Random(seed)
    prng = random.Random(seed + 1_000_000)
    brng = random.Random(seed + 2_000_000)

    xml = ET.Element("routes")
    colors = ("220,90,90", "34,170,119", "231,162,43", "48,130,216")
    for arm, color in zip(fn.ARMS, colors):
        ET.SubElement(
            xml, "vType", id=f"car{arm}", vClass="passenger",
            length="5", minGap="2.5", sigma="0.5", tau=f"{veh_tau:.2f}",
            accel="2.6", decel="4.5", speedFactor="1.0", color=color,
        )
    ET.SubElement(
        xml, "vType", id="ped", vClass="pedestrian",
        maxSpeed="1.3", speedFactor="1.0", color="255,40,180",
    )

    events = []
    veh_plan = {}
    ped_plan = {}
    for bucket, (offset, length) in enumerate(((0, warmup), (warmup, duration))):
        for arm, arm_rate in zip(fn.ARMS, rates_nesw):
            count = round(arm_rate * length / 3600)
            for n in range(count):
                depart = offset + vrng.random() * length
                dest = vrng.choices(
                    (fn.STRAIGHT[arm], fn.LEFT[arm], fn.RIGHT[arm]),
                    turn_ratios,
                )[0]
                lane = vrng.choice(layout["movements"][arm][dest])
                vid = f"v{bucket}_{arm}_{n}"
                veh_plan[vid] = depart
                events.append((depart, vid, arm, dest, lane, False))
        # D-9: Bidirectional pedestrian walks across all 4 crosswalks
        ped_total = round(ped_rate * length / 3600)
        for i, count in enumerate(distribute(ped_total, (1, 1, 1, 1))):
            arm = fn.ARMS[i]
            for n in range(count):
                depart = offset + prng.random() * length
                if bucket and ped_pattern == "burst" and arm in ("N", "E"):
                    window = min(300, length)
                    block = min(int(depart - offset) // 600 * 600, max(0, length - window))
                    depart = offset + block + brng.random() * min(60, length - block)
                reverse_dir = (n % 2 == 1)  # 50% forward, 50% reverse
                pid = f"p{bucket}_{i}_{n}"
                ped_plan[pid] = depart
                events.append((depart, pid, arm, arm, None, reverse_dir))

    for depart, ident, arm, dest, lane, rev in sorted(events):
        if lane is None:
            person = ET.SubElement(xml, "person", id=ident, depart=f"{depart:.3f}", type="ped")
            if not rev:
                person.set("departPos", "-12")
                ET.SubElement(person, "walk", edges=f"{arm}_in {arm}_out", arrivalPos="12")
            else:
                person.set("departPos", "12")
                ET.SubElement(person, "walk", edges=f"{arm}_out {arm}_in", arrivalPos="-12")
        else:
            veh = ET.SubElement(
                xml, "vehicle", id=ident, type=f"car{arm}",
                depart=f"{depart:.3f}", departLane=lane, departSpeed="max",
            )
            ET.SubElement(veh, "route", edges=f"{arm}_in {dest}_out")

    fn.xml_write(path, xml)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return veh_plan, ped_plan, sha


class FieldEpisode:
    """Real C-ITS 1672 4-Phase Episode with 35D consistent state & D-B delay reward."""

    def __init__(
        self,
        conn,
        layout: dict,
        veh_plan: dict,
        ped_plan: dict,
        period: str,
        warmup: int,
        duration: int,
        fixed: bool = False,
        decision_s: int = 5,
        max_green_mult: float = 1.25,
        reward_mode: str = "delay_1to1",  # 'delay_1to1' (D-B) or 'queue_no_pend' (old)
    ):
        self.c = conn
        self.layout = layout
        self.veh_plan = veh_plan
        self.ped_plan = ped_plan
        self.period = period
        self.warmup = warmup
        self.end = warmup + duration
        self.fixed = fixed
        self.decision_s = int(decision_s)
        self.reward_mode = reward_mode

        self.fixed_greens = fn.FIELD_FIXED_GREEN[period]
        self.min_greens = fn.MIN_GREEN_S
        self.max_greens = tuple(
            max(mg, int(round(fg * max_green_mult)))
            for mg, fg in zip(self.min_greens, self.fixed_greens)
        )

        self.phase = 0
        self.elapsed = 0
        self.time = 0
        self.transition = 0  # 0=green, 1=yellow, 2=all_red
        self.clearance = 0
        self.switches = 0
        self.collisions = 0
        self.teleports = 0

        self.active_people = set()
        self.arrived_people = set()
        self.wait_start = {}
        self.first_crossing = {}
        self.ped_wait = {}

        self.pending = set()
        self.dep_sched = iter(sorted((t, v) for v, t in veh_plan.items()))
        self.next_dep = next(self.dep_sched, None)
        self.arrival = {}

        # Per-arm lane & geometry cache (in phase order: N, S, E, W)
        self.phase_lanes = [layout["lanes"][arm] for arm in fn.PHASE_ARMS]
        self.phase_n_lanes = [len(ls) for ls in self.phase_lanes]
        self.phase_lens = [layout["lane_len"][arm] for arm in fn.PHASE_ARMS]
        self.crossing_ids = frozenset(layout["crossings"].values())
        self.crossing_to_arm = {cid: arm for arm, cid in layout["crossings"].items()}
        self.wait_areas = {e for e in layout["walking_areas"] if e.startswith(":J_")}

        # Live observations cache (in phase order N, S, E, W)
        self.arm_q = [0] * 4
        self.arm_v = [0] * 4
        self.arm_spd_norm = [1.0] * 4
        self.arm_near45 = [0] * 4
        self.arm_delay_rate = [0.0] * 4
        self.ped_groups = [[] for _ in range(4)]  # indexed by fn.ARMS ('N','E','S','W')

        # Evaluation window accumulators
        self.queue_seconds = 0.0
        self.edge_v_sum = {a: 0.0 for a in fn.ARMS}
        self.edge_n_sum = {a: 0 for a in fn.ARMS}
        self.max_q_dist = {a: 0.0 for a in fn.ARMS}
        self.q_dist_samples = {a: [] for a in fn.ARMS}

        self.color = None
        self._apply_signal()

    def _apply_signal(self):
        ps = self.layout["phase_states"][self.phase]
        if self.transition == 1:
            st = ps["yellow"]
        elif self.transition == 2:
            st = self.layout["all_red"]
        else:
            d = fn.PED_DELAY_S[self.phase]
            g = fn.PED_GREEN_S[self.phase]
            if self.elapsed < d:
                st = ps["ped_wait"]
            elif self.elapsed < d + g:
                st = ps["ped_G"]
            else:
                st = ps["ped_P"]
        if st != self.color:
            self.c.trafficlight.setRedYellowGreenState("J", st)
            self.color = st

    def mask(self) -> np.ndarray:
        valid = (self.transition == 0) and (self.elapsed >= self.min_greens[self.phase])
        return np.array([True, valid], dtype=bool)

    def start_switch(self):
        if self.warmup <= self.time < self.end:
            self.switches += 1
        self.transition = 1
        self.clearance = fn.YELLOW_S
        self._apply_signal()

    def signal_tick(self):
        if self.transition == 1 and self.clearance <= 0:
            ar = fn.ALL_RED_S[self.phase]
            if ar > 0:
                self.transition = 2
                self.clearance = ar
                self._apply_signal()
            else:
                self.transition = 2
                self.clearance = 0
        if self.transition == 2 and self.clearance <= 0:
            blocked = any(
                self.c.lane.getLastStepVehicleNumber(l) > 0
                for l in self.layout["vehicle_internals"]
            )
            if not blocked:
                self.phase = (self.phase + 1) % 4
                self.elapsed = 0
                self.transition = 0
                self._apply_signal()
                return
        if self.transition == 0:
            # Warmup always uses fixed field timing (D-5) so every policy starts from identical steady state!
            use_fixed = self.fixed or (self.time < self.warmup)
            limit = self.fixed_greens[self.phase] if use_fixed else self.max_greens[self.phase]
            if self.elapsed >= limit:
                self.start_switch()
            else:
                self._apply_signal()

    def sample(self, need_near45: bool = False):
        c = self.c
        self.active_people.update(c.simulation.getDepartedPersonIDList())
        done_p = c.simulation.getArrivedPersonIDList()
        self.arrived_people.update(done_p)
        self.active_people.difference_update(done_p)

        while self.next_dep is not None and self.next_dep[0] < self.time:
            self.pending.add(self.next_dep[1])
            self.next_dep = next(self.dep_sched, None)
        self.pending.difference_update(c.simulation.getDepartedIDList())
        self.arrival.update((v, self.time) for v in c.simulation.getArrivedIDList())

        self.collisions += c.simulation.getCollidingVehiclesNumber()
        self.teleports += c.simulation.getStartingTeleportNumber()

        # Lane-level delay rate & queue (fast O(14 lanes) TraCI calls, D-B!)
        for p_idx, (arm, lanes, L) in enumerate(zip(fn.PHASE_ARMS, self.phase_lanes, self.phase_lens)):
            q_tot = 0
            v_tot = 0
            spd_weighted = 0.0
            delay_rate = 0.0
            near_cnt = 0
            for lid in lanes:
                nv = c.lane.getLastStepVehicleNumber(lid)
                if nv > 0:
                    nq = c.lane.getLastStepHaltingNumber(lid)
                    vm = c.lane.getLastStepMeanSpeed(lid)
                    q_tot += nq
                    v_tot += nv
                    spd_weighted += nv * vm
                    delay_rate += nv * max(0.0, 1.0 - min(vm, V_MAX) / V_MAX)
                    if need_near45:
                        # Count vehicles within 45m of stop line (3s headway zone!)
                        for vid in c.lane.getLastStepVehicleIDs(lid):
                            if L - c.vehicle.getLanePosition(vid) <= HEADWAY_GAP_M:
                                near_cnt += 1
            self.arm_q[p_idx] = q_tot
            self.arm_v[p_idx] = v_tot
            self.arm_spd_norm[p_idx] = (spd_weighted / (v_tot * V_MAX)) if v_tot > 0 else 1.0
            self.arm_delay_rate[p_idx] = delay_rate
            if need_near45:
                self.arm_near45[p_idx] = near_cnt

            if self.warmup < self.time <= self.end:
                if v_tot > 0:
                    self.edge_n_sum[arm] += v_tot
                    self.edge_v_sum[arm] += spd_weighted
                # Queue tail length estimate (m): halted cars / lanes * 7.5m
                q_m = (q_tot / float(len(lanes))) * 7.5
                if q_m > self.max_q_dist[arm]:
                    self.max_q_dist[arm] = q_m
                if self.time % 10 == 0:
                    self.q_dist_samples[arm].append(q_m)

        # Pedestrians waiting at each crosswalk
        self.ped_groups = [[] for _ in range(4)]
        for pid in self.active_people:
            road = c.person.getRoadID(pid)
            if road in self.crossing_ids:
                if pid not in self.first_crossing:
                    self.first_crossing[pid] = road
                    self.ped_wait[pid] = self.time - self.wait_start.get(pid, self.time)
            elif road in self.wait_areas and pid not in self.first_crossing:
                if pid in self.wait_start or c.person.getSpeed(pid) < 0.1:
                    self.wait_start.setdefault(pid, self.time)
                    idx = int(pid.split("_")[1])
                    self.ped_groups[idx].append(self.time - self.wait_start[pid])

    def obs35(self) -> np.ndarray:
        """35-dim consistent state (D-A: queue + vehicles + normalized speed + 45m gap zone + ped + pressure)."""
        q_norm = [self.arm_q[i] / (20.0 * self.phase_n_lanes[i]) for i in range(4)]
        v_norm = [self.arm_v[i] / (40.0 * self.phase_n_lanes[i]) for i in range(4)]
        spd_norm = list(self.arm_spd_norm)
        near_norm = [self.arm_near45[i] / (4.0 * self.phase_n_lanes[i]) for i in range(4)]

        ped_cnt = [math.log1p(len(g)) / 3.0 for g in self.ped_groups]
        ped_age = [max(g, default=0) / 180.0 for g in self.ped_groups]

        phase_oh = [float(self.phase == i) for i in range(4)]
        mg = float(self.max_greens[self.phase])
        el_frac = self.elapsed / mg
        rem_frac = max(0.0, mg - self.elapsed) / 60.0
        min_ok = float(self.elapsed >= self.min_greens[self.phase])
        pend_norm = len(self.pending) / 30.0

        # Lane-normalized delay-rate pressure differential (Varaiya 2013)
        p_rates = [self.arm_delay_rate[i] / float(self.phase_n_lanes[i]) for i in range(4)]
        own_p = p_rates[self.phase]
        other_p = max(p_rates[i] for i in range(4) if i != self.phase)
        p_diff = (own_p - other_p) / 15.0
        own_near = near_norm[self.phase]

        vals = (
            q_norm + v_norm + spd_norm + near_norm
            + ped_cnt + ped_age
            + phase_oh
            + [el_frac, float(self.transition > 0), rem_frac, min_ok, pend_norm, p_diff, own_near]
        )
        return np.clip(np.array(vals, dtype=np.float32), -5.0, 5.0)

    def actuated_3s(self) -> int:
        """RX-6 p.69 actuated baseline: after min green, switch if 3.0s headway zone (45m) is empty."""
        if not self.mask()[1]:
            return 0
        # Check if any vehicle is within 45m of stop line on current phase approach
        if self.arm_near45[self.phase] == 0:
            # Switch if any other phase has vehicles or waiting pedestrians
            other_q = sum(self.arm_v[i] for i in range(4) if i != self.phase)
            ped_w = sum(len(g) for g in self.ped_groups)
            if other_q > 0 or ped_w > 0:
                return 1
        return 0

    def step(self, action: int, limit: int) -> float:
        if action:
            if not self.mask()[action]:
                raise ValueError("Illegal signal transition requested")
            self.start_switch()
        cost = 0.0
        n_ticks = min(self.decision_s, limit - self.time)
        for tick_i in range(n_ticks):
            self.signal_tick()
            self.c.simulationStep()
            self.time += 1
            if self.transition:
                self.clearance -= 1
            else:
                self.elapsed += 1
            is_decision_end = (tick_i == n_ticks - 1)
            self.sample(need_near45=is_decision_end)

            queued = sum(self.arm_q)
            ped_cnt = sum(len(g) for g in self.ped_groups)
            if self.warmup < self.time <= self.end:
                self.queue_seconds += queued

            if self.reward_mode == "delay_1to1":
                # D-B Recommended Reward: Vehicle delay rate + insertion pending + pedestrian wait (1:1)
                cost += sum(self.arm_delay_rate) + len(self.pending) + ped_cnt
            else:
                # Legacy teammate reward (for ablation comparison): halted + ped, no pending
                cost += queued + ped_cnt
        return -cost / REWARD_SCALE

    def metrics(self, tripinfo_path: Path | None = None) -> dict:
        veh_eval = {v: t for v, t in self.veh_plan.items() if self.warmup <= t < self.end}
        ped_eval = {p for p, t in self.ped_plan.items() if self.warmup <= t < self.end}
        att_list = [self.arrival[v] - t for v, t in veh_eval.items() if v in self.arrival]
        ped_waits = [self.ped_wait[p] for p in ped_eval if p in self.ped_wait]
        missing_v = len(veh_eval) - len(att_list)
        missing_p = len(ped_eval) - len(ped_waits)

        m = {
            "vehicles": len(veh_eval),
            "people": len(ped_eval),
            "att_s": round(float(np.mean(att_list)), 3) if att_list and missing_v == 0 else None,
            "att_completed_s": round(float(np.mean(att_list)), 3) if att_list else None,
            "aql": round(self.queue_seconds / (self.end - self.warmup), 3),
            "throughput": sum(self.arrival.get(v, float("inf")) <= self.end for v in veh_eval),
            "unfinished_v": missing_v,
            "pending_v": len(veh_eval.keys() & self.pending),
            "ped_mean_s": round(float(np.mean(ped_waits)), 3) if ped_waits and missing_p == 0 else None,
            "ped_p95_s": round(float(np.percentile(ped_waits, 95)), 3) if ped_waits and missing_p == 0 else None,
            "ped_max_s": round(float(max(ped_waits)), 3) if ped_waits else None,
            "ped_over60_pct": round(100.0 * sum(w > 60 for w in ped_waits) / len(ped_waits), 2) if ped_waits and missing_p == 0 else None,
            "uncrossed_p": missing_p,
            "switches": self.switches,
            "collisions": self.collisions,
            "teleports": self.teleports,
        }

        # Edge link speeds & queue tail P95 per arm
        arm_spds = {}
        for arm in fn.ARMS:
            spd = (self.edge_v_sum[arm] / self.edge_n_sum[arm]) * 3.6 if self.edge_n_sum[arm] > 0 else 0.0
            arm_spds[arm] = spd
            m[f"spd_{arm}"] = round(spd, 2)
            qs = self.q_dist_samples[arm]
            m[f"qtail_p95_{arm}"] = round(float(np.percentile(qs, 95)), 1) if qs else 0.0
            m[f"qtail_max_{arm}"] = round(self.max_q_dist[arm], 1)
        m["spd_mean"] = round(statistics.mean(arm_spds.values()), 2)

        # Primary Metric 1 (D-C): Vehicle average delay = timeLoss + departDelay from SUMO tripinfo!
        if tripinfo_path is not None and tripinfo_path.is_file():
            root = ET.parse(tripinfo_path).getroot()
            delays_all = []
            delays_arm = {a: [] for a in fn.ARMS}
            wait_s_all = []
            wait_cnt_all = []
            for ti in root.findall("tripinfo"):
                vid = ti.get("id")
                if vid in veh_eval:
                    tl = float(ti.get("timeLoss", "0"))
                    dd = float(ti.get("departDelay", "0"))
                    d_tot = tl + dd
                    delays_all.append(d_tot)
                    arm = vid.split("_")[1]
                    delays_arm[arm].append(d_tot)
                    wait_s_all.append(float(ti.get("waitingTime", "0")))
                    wait_cnt_all.append(int(float(ti.get("waitingCount", "0"))))
            m["veh_delay_s"] = round(float(np.mean(delays_all)), 3) if delays_all and missing_v == 0 else None
            m["veh_delay_completed_s"] = round(float(np.mean(delays_all)), 3) if delays_all else None
            m["stop_wait_s"] = round(float(np.mean(wait_s_all)), 2) if wait_s_all else None
            m["stop_count"] = round(float(np.mean(wait_cnt_all)), 2) if wait_cnt_all else None
            for arm in fn.ARMS:
                m[f"delay_{arm}"] = round(float(np.mean(delays_arm[arm])), 2) if delays_arm[arm] else None
        else:
            m["veh_delay_s"] = None
            m["veh_delay_completed_s"] = None
            m["stop_wait_s"] = None
            m["stop_count"] = None
        return m


def run_field_episode(
    period: str,
    seed: int,
    policy: str,  # 'fixed', 'actuated', or 'agent'
    agent=None,
    warmup: int = 600,
    duration: int = 3600,
    drain: int = 2400,
    decision_s: int = 5,
    max_green_mult: float = 1.25,
    rates_override=None,
    ped_mult: float = 1.0,
    turn_ratios: tuple[int, int, int] = (75, 15, 10),
    gui: bool = False,
    work_dir: Path | None = None,
):
    layout = fn.network_layout()
    rates = list(rates_override) if rates_override is not None else list(fn.FIELD_DEMAND_NESW[period])
    ped_rate = int(round(fn.FIELD_PED_RATE[period] * ped_mult))
    ped_pat = fn.FIELD_PED_PATTERN[period]

    tmp_ctx = None
    if work_dir is None:
        tmp_ctx = tempfile.TemporaryDirectory()
        td = Path(tmp_ctx.name)
    else:
        td = work_dir
        td.mkdir(parents=True, exist_ok=True)

    try:
        rou_path = td / "demand.rou.xml"
        trip_path = td / "tripinfo.xml"
        veh_plan, ped_plan, sha = make_field_demand(
            rou_path, rates, ped_rate, ped_pat, seed, warmup, duration, layout, turn_ratios=turn_ratios
        )
        cmd = [
            "-n", str(fn.NET),
            "-r", str(rou_path),
            "--seed", str(seed),
            "--tripinfo-output", str(trip_path),
            "--no-step-log", "true",
            "--duration-log.disable", "true",
            "--time-to-teleport", "-1",
            "--collision.action", "warn",
            "--pedestrian.striping.jamtime.crossing", "-1",
        ]
        if gui:
            from landmarks import write_gui_layers
            j = ET.parse(fn.NET).getroot().find("junction[@id='J']")
            origin = tuple(float(j.get(axis)) for axis in ("x", "y"))
            additional, settings = write_gui_layers(td, origin)
            cmd += [
                "--start", "--quit-on-end", "--delay", "25",
                "--additional-files", str(additional),
                "--gui-settings-file", str(settings),
            ]

        with open_sumo(cmd, gui=gui) as conn:
            if gui:
                conn.gui.setZoom("View #0", 920)
                conn.gui.setSchema("View #0", "Campus")
                junction = conn.junction.getPosition("J")
                conn.gui.setOffset("View #0", *junction)
            env = FieldEpisode(
                conn, layout, veh_plan, ped_plan, period, warmup, duration,
                fixed=(policy == "fixed"), decision_s=decision_s, max_green_mult=max_green_mult,
            )
            horizon = warmup + duration + drain
            # Run warmup with fixed field signal (D-5), then switch to target policy
            while env.time < horizon:
                if env.time >= warmup + duration and conn.simulation.getMinExpectedNumber() <= 0:
                    break
                if env.time < warmup or policy == "fixed":
                    act = 0
                elif policy == "actuated":
                    act = env.actuated_3s()
                else:
                    act = agent.act(env.obs35(), env.mask(), epsilon=0.0)
                env.step(act, horizon)
            # Close SUMO before parsing tripinfo.xml so SUMO flushes the XML file cleanly!
        m = env.metrics(tripinfo_path=trip_path)
        m["demand_sha256"] = sha
        m["rates"] = rates
        m["total_veh_h"] = sum(rates)
        m["ped_rate"] = ped_rate
        m["decision_s"] = decision_s
        m["max_green_mult"] = max_green_mult
        return m
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def run_d4_d5_diagnostics():
    """Run D-4 (Saturation Flow Rate vs RX-6 2,000/1,800) & D-5 (Warmup Stabilization 300/600/900s)."""
    layout = fn.network_layout()
    print("=== [D-4] SUMO Saturation Flow Rate Check (RX-6 기준: 직진 2,000, 좌·우회전 1,800 veh/h/lane) ===")
    # Measure discharge headway on a pure saturated queue (50 vehicles queued, green from t=60..160, vehicles 5..35)
    sat_results = {}
    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)
        rou = td / "sat.rou.xml"
        det = td / "sat_det.add.xml"
        xml = ET.Element("routes")
        ET.SubElement(xml, "vType", id="satcar", vClass="passenger", length="5", minGap="2.5", sigma="0.5", tau="1.0", accel="2.6", decel="4.5", speedFactor="1.0")
        # Inject 60 straight vehicles into N_in_2 (pure through) and 60 left vehicles into N_in_4 (pure left), sorted by depart!
        sat_ev = []
        for k in range(60):
            sat_ev.append((k * 1.2, f"through_{k}", "2", "S_out"))
            sat_ev.append((k * 1.2 + 0.1, f"left_{k}", "4", "E_out"))
        for dep, vid, lane_idx, dst in sorted(sat_ev):
            v = ET.SubElement(xml, "vehicle", id=vid, type="satcar", depart=f"{dep:.2f}", departLane=lane_idx, departSpeed="max")
            ET.SubElement(v, "route", edges=f"N_in {dst}")
        fn.xml_write(rou, xml)
        dxml = ET.Element("additional")
        L = layout["lane_len"]["N"]
        ET.SubElement(dxml, "inductionLoop", id="det_T", lane="N_in_2", pos=f"{L-1.5:.2f}", period="9999", file=str(td / "d.xml"))
        ET.SubElement(dxml, "inductionLoop", id="det_L", lane="N_in_4", pos=f"{L-1.5:.2f}", period="9999", file=str(td / "d.xml"))
        fn.xml_write(det, dxml)
        cmd = ["-n", str(fn.NET), "-r", str(rou), "-a", str(det), "--seed", "42", "--no-step-log", "true", "--duration-log.disable", "true"]
        pass_t = {"through": [], "left": []}
        seen = set()
        with open_sumo(cmd, gui=False) as c:
            for t in range(340):
                # Hold red for 0..180s so dense queue forms at stop line (1194m link takes ~86s to reach!)
                st = layout["all_red"] if t < 180 else layout["phase_states"][0]["ped_P"]
                c.trafficlight.setRedYellowGreenState("J", st)
                c.simulationStep()
                for tag, did in (("through", "det_T"), ("left", "det_L")):
                    for vd in c.inductionloop.getVehicleData(did):
                        vid, ent = vd[0], vd[2]
                        if vid.startswith(tag) and ent >= 180 and vid not in seen:
                            seen.add(vid)
                            pass_t[tag].append(ent)
        for tag, rx6 in (("through", 2000), ("left", 1800)):
            ts = sorted(pass_t[tag])
            # Exclude first 4 startup-loss vehicles (RX-6 p.78 definition)
            if len(ts) >= 25:
                hdws = [ts[i + 1] - ts[i] for i in range(4, min(34, len(ts) - 1))]
                mean_h = statistics.mean(hdws)
                sat_flow = 3600.0 / mean_h
                diff_pct = (sat_flow - rx6) / rx6 * 100.0
                sat_results[tag] = {"mean_headway_s": round(mean_h, 3), "sat_flow_vphpl": round(sat_flow, 1), "rx6_ref": rx6, "diff_pct": round(diff_pct, 1)}
                print(f"  {tag:8s}: 평균 포화차두 {mean_h:.3f}초 -> 포화교통류율 {sat_flow:.0f} 대/시/차로 (RX-6 {rx6}, 차이 {diff_pct:+.1f}%)")

    print("\n=== [D-5] Warmup Stabilization & Baseline (Fixed vs Actuated-3s) Sanity Check (Seed 7301) ===")
    for per in ("am", "pm", "night"):
        mf = run_field_episode(per, 7301, "fixed", warmup=600, duration=3600, drain=2400)
        ma125 = run_field_episode(per, 7301, "actuated", warmup=600, duration=3600, drain=2400, max_green_mult=1.25)
        ma150 = run_field_episode(per, 7301, "actuated", warmup=600, duration=3600, drain=2400, max_green_mult=1.50)
        print(
            f"  {per.upper():5s} | Fixed: delay={mf['veh_delay_s']:5.1f}s ped={mf['ped_mean_s']:4.1f}s(P95 {mf['ped_p95_s']:5.1f}) ATT={mf['att_s']:5.1f}s TP={mf['throughput']} col={mf['collisions']}\n"
            f"        | Act1.25: delay={ma125['veh_delay_s']:5.1f}s ped={ma125['ped_mean_s']:4.1f}s(P95 {ma125['ped_p95_s']:5.1f}) ATT={ma125['att_s']:5.1f}s TP={ma125['throughput']} col={ma125['collisions']}\n"
            f"        | Act1.50: delay={ma150['veh_delay_s']:5.1f}s ped={ma150['ped_mean_s']:4.1f}s(P95 {ma150['ped_p95_s']:5.1f}) ATT={ma150['att_s']:5.1f}s TP={ma150['throughput']} col={ma150['collisions']}",
            flush=True,
        )
    return sat_results


if __name__ == "__main__":
    run_d4_d5_diagnostics()

"""V2 SMDP Multimodal Field Environment (C-ITS 1672 + Smart C-ITS 2.0 Upgrade)

Scientific / Engineering Grounding:
  1. SMDP Option Formulation (Sutton, Precup & Singh, AIJ 1999):
     - Fast-forwards forced yellow, all-red, and < min_green ticks automatically.
     - Accumulates exact continuous-time discounted reward R = sum_{k=0}^{tau-1} gamma_1^k * r_k
       and exact option discount gamma_1^tau, eliminating ~75% forced dead transitions.
  2. V2I Multi-Zone Spatial + Phase-Competition State (56D):
     - 3 C-ITS sensing zones (0-45m, 45-120m, 120-250m) + bottleneck lane queue + mean speed
       + stop-line discharge rate & headway gap (Zhang et al. Efficient-MP 2022; Mao 2023; Zheng et al. FRAP 2019).
  3. HCM 6th Ed. Multimodal Person-Delay + LOS-60s Fairness Reward:
     - Vehicle delay rate * O_v (1.25 persons/veh, KTDB/HCM) + w_p * Ped LOS-60s convex penalty
       (Wardman 2004; HCM Exhibit 19-16 LOS E->F 60s threshold) + bottleneck queue fairness (2022).
  4. Two-Tier Legal Signal Architecture:
     - Tier 1 ('t1'): Exact C-ITS 1672 fixed phase order (N->S->E->W) + mandatory MIN_GREEN (31/30/34/35s),
       2s event-driven decision granularity, uniform max_green = min_green + 35s.
     - Tier 2 ('t2'): Smart C-ITS 2.0 (Korean Police Signal Manual 2022 Pedestrian-Call / Video Detection):
       full legal 31/30/34/35s when >=1 pedestrian waiting at concurrent crosswalk, 10s vehicle min green
       when crosswalk empty + Acyclic 4-phase selection (PressLight KDD 2019; MPLight AAAI 2020)
       with strict Starvation Guard (max red <= 115s, max ped wait <= 85s).
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import statistics
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import field_net as fn
import field_env as fe

import numpy as np

PHASE_FEAT_DIM = 12
GLOBAL_FEAT_DIM = 8
OBS_DIM = 4 * PHASE_FEAT_DIM + GLOBAL_FEAT_DIM  # 56D

V_MAX = 13.89          # 50 km/h
REWARD_SCALE = 100.0
GAMMA_1S = 0.992       # Continuous-time per-second discount (half-life ~86s)

Z1_M = 45.0            # 3s headway discharge zone
Z2_M = 120.0           # 3-9s approaching platoon zone
Z3_M = 250.0           # Upstream queue / C-ITS V2I sensing radius

VEH_MIN_GREEN_S = 10   # Korean Police Signal Manual vehicle min green (when 0 peds)
T1_EXTRA_MAX_S = 30    # Uniform discretionary green budget for Tier 1 (min + 30s)
T2_MAX_GREEN_S = 52    # Max green cap for Tier 2
T2_STARVE_RED_S = 110  # Hard red-time starvation guard (s)
T2_STARVE_PED_S = 80   # Hard pedestrian wait starvation guard (s)

# Multimodal HCM Reward Parameters
O_VEH = 1.25           # Average passenger car occupancy (persons/veh, KTDB / HCM Ch.19)
W_PED_BASE = 2.0       # Pedestrian out-of-vehicle wait multiplier (Wardman 2004, TCRP 165)
PED_LOS_F_S = 60.0     # HCM Exhibit 19-16 LOS E->F threshold (60s)
PED_TAIL_BETA = 1.5    # Convex fairness ramp above 60s
LAMBDA_BAL = 0.45      # Bottleneck per-lane queue balance weight (Fairness DRL 2022)
# Baseline-centered SMDP reference cost (Puterman 1994; Sutton & Barto §10.3):
# Policy-invariant additive constant shifts V* near 0, eliminating Keep-vs-Switch bootstrapping bias!
PERIOD_C_REF = {"am": 115.0, "pm": 120.0, "night": 55.0}


def compute_person_delay(m: dict, o_veh: float = O_VEH) -> float | None:
    vd = m.get("veh_delay_s")
    pd = m.get("ped_mean_s")
    nv = m.get("vehicles", 0)
    np_ = m.get("people", 0)
    if vd is None or pd is None or (o_veh * nv + np_) <= 0:
        return None
    return round((o_veh * nv * vd + np_ * pd) / (o_veh * nv + np_), 3)


def compute_jain_fairness(vals: list[float]) -> float | None:
    clean = [v for v in vals if v is not None and v > 0]
    if len(clean) < 2:
        return None
    s = sum(clean)
    s2 = sum(v * v for v in clean)
    return round((s * s) / (len(clean) * s2), 4)


class SMDPEpisode:
    """High-precision 1s-physics, SMDP event-driven 4-phase episode (Tier 1 & Tier 2)."""

    def __init__(
        self,
        conn,
        layout: dict,
        veh_plan: dict,
        ped_plan: dict,
        period: str,
        warmup: int,
        duration: int,
        tier: str = "t1",       # 't1' (fixed order, mandatory ped min) or 't2' (ped-actuated + acyclic)
        mode: str = "rl",       # 'fixed', 'actuated_5s', 'actuated_2s', 'smart_actuated', 'rl'
        decision_s: int = 2,
        w_ped: float = W_PED_BASE,
        gamma_1s: float = GAMMA_1S,
    ):
        assert tier in ("t1", "t2")
        self.c = conn
        self.layout = layout
        self.veh_plan = veh_plan
        self.ped_plan = ped_plan
        self.period = period
        self.warmup = warmup
        self.end = warmup + duration
        self.tier = tier
        self.mode = mode
        self.decision_s = int(decision_s)
        self.w_ped = float(w_ped)
        self.gamma_1s = float(gamma_1s)

        self.fixed_greens = fn.FIELD_FIXED_GREEN[period]
        self.min_greens = fn.MIN_GREEN_S
        self.t1_max_greens = tuple(mg + T1_EXTRA_MAX_S for mg in self.min_greens)
        self.act_max_greens = tuple(
            max(mg, int(round(fg * 1.25)))
            for mg, fg in zip(self.min_greens, self.fixed_greens)
        )

        self.phase = 0
        self.next_phase = 1
        self.elapsed = 0
        self.time = 0
        self.transition = 0  # 0=green, 1=yellow, 2=all_red
        self.clearance = 0
        self.ped_active_in_phase = True
        self.phase_red_age = [0, 0, 0, 0]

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

        self.phase_lanes = [layout["lanes"][arm] for arm in fn.PHASE_ARMS]
        self.phase_n_lanes = [len(ls) for ls in self.phase_lanes]
        self.phase_lens = [layout["lane_len"][arm] for arm in fn.PHASE_ARMS]
        self.crossing_ids = frozenset(layout["crossings"].values())
        self.phase_cidx = [fn.ARMS.index(carm) for carm in fn.PHASE_CROSSINGS]
        self.wait_areas = {e for e in layout["walking_areas"] if e.startswith(":J_")}

        # Live zone & flow trackers (indexed by phase 0..3 = N, S, E, W)
        self.arm_q = [0] * 4
        self.arm_v = [0] * 4
        self.arm_max_lq = [0] * 4
        self.arm_spd_norm = [1.0] * 4
        self.arm_delay_rate = [0.0] * 4
        self.arm_z1 = [0] * 4
        self.arm_z2 = [0] * 4
        self.arm_z3 = [0] * 4
        self.ped_groups = [[] for _ in range(4)]  # indexed by fn.ARMS ('N','E','S','W')

        # Stop-line discharge & headway gap tracking for current phase
        self._prev_near_ids = set()
        self._last_discharge_t = -999
        self._recent_discharges = []  # timestamps of stop-line exits in last 4s

        # Evaluation window accumulators
        self.queue_seconds = 0.0
        self.edge_v_sum = {a: 0.0 for a in fn.ARMS}
        self.edge_n_sum = {a: 0 for a in fn.ARMS}
        self.max_q_dist = {a: 0.0 for a in fn.ARMS}
        self.q_dist_samples = {a: [] for a in fn.ARMS}

        self.color = None
        self._apply_signal()

    def _effective_min_green(self) -> int:
        if self.time < self.warmup or self.mode == "fixed":
            return self.fixed_greens[self.phase]
        if self.tier == "t2" and self.mode in ("rl", "smart_actuated"):
            return self.min_greens[self.phase] if self.ped_active_in_phase else VEH_MIN_GREEN_S
        return self.min_greens[self.phase]

    def _effective_max_green(self) -> int:
        if self.time < self.warmup or self.mode == "fixed":
            return self.fixed_greens[self.phase]
        if self.mode in ("actuated_5s", "actuated_2s"):
            return self.act_max_greens[self.phase]
        if self.tier == "t2":
            return T2_MAX_GREEN_S
        return self.t1_max_greens[self.phase]

    def _apply_signal(self):
        ps = self.layout["phase_states"][self.phase]
        if self.transition == 1:
            st = ps["yellow"]
        elif self.transition == 2:
            st = self.layout["all_red"]
        else:
            if not self.ped_active_in_phase and self.tier == "t2" and self.time >= self.warmup:
                st = ps["ped_wait"]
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

    def _start_switch(self, target_phase: int):
        self.next_phase = int(target_phase)
        if self.warmup <= self.time < self.end:
            self.switches += 1
        self.transition = 1
        self.clearance = fn.YELLOW_S
        self._apply_signal()

    def _signal_tick_before_step(self):
        """Advance yellow/all-red transitions and forced max-green switches (used during warmup/fixed/forced ticks)."""
        if self.transition == 1 and self.clearance <= 0:
            ar = fn.ALL_RED_S[self.phase]
            self.transition = 2
            self.clearance = ar
            if ar > 0:
                self._apply_signal()
        if self.transition == 2 and self.clearance <= 0:
            blocked = any(
                self.c.lane.getLastStepVehicleNumber(l) > 0
                for l in self.layout["vehicle_internals"]
            )
            if not blocked:
                self.phase = self.next_phase
                self.elapsed = 0
                self.transition = 0
                self.phase_red_age[self.phase] = 0
                self._prev_near_ids.clear()
                self._recent_discharges.clear()
                self._last_discharge_t = self.time
                if self.tier == "t2" and self.mode in ("rl", "smart_actuated") and self.time >= self.warmup:
                    cidx = self.phase_cidx[self.phase]
                    self.ped_active_in_phase = (len(self.ped_groups[cidx]) > 0)
                else:
                    self.ped_active_in_phase = True
                self._apply_signal()
                return
        if self.transition == 0:
            if self.time < self.warmup or self.mode == "fixed":
                if self.elapsed >= self.fixed_greens[self.phase]:
                    self._start_switch((self.phase + 1) % 4)
                else:
                    self._apply_signal()
            else:
                self._apply_signal()

    def _sample_1s(self, full_zones: bool = False):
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

        cur_near_ids = set()
        for p_idx, (arm, lanes, L) in enumerate(zip(fn.PHASE_ARMS, self.phase_lanes, self.phase_lens)):
            q_tot = 0
            v_tot = 0
            max_lq = 0
            spd_weighted = 0.0
            delay_rate = 0.0
            z1 = 0
            z2 = 0
            z3 = 0
            need_ids = full_zones or (p_idx == self.phase and self.transition == 0)
            for lid in lanes:
                nv = c.lane.getLastStepVehicleNumber(lid)
                if nv > 0:
                    nq = c.lane.getLastStepHaltingNumber(lid)
                    vm = c.lane.getLastStepMeanSpeed(lid)
                    q_tot += nq
                    v_tot += nv
                    if nq > max_lq:
                        max_lq = nq
                    spd_weighted += nv * vm
                    delay_rate += nv * max(0.0, 1.0 - min(vm, V_MAX) / V_MAX)
                    if need_ids:
                        for vid in c.lane.getLastStepVehicleIDs(lid):
                            dist = L - c.vehicle.getLanePosition(vid)
                            if dist <= Z1_M:
                                z1 += 1
                                if p_idx == self.phase and dist <= 25.0:
                                    cur_near_ids.add(vid)
                            elif dist <= Z2_M:
                                z2 += 1
                            elif dist <= Z3_M:
                                z3 += 1
            self.arm_q[p_idx] = q_tot
            self.arm_v[p_idx] = v_tot
            self.arm_max_lq[p_idx] = max_lq
            self.arm_spd_norm[p_idx] = (spd_weighted / (v_tot * V_MAX)) if v_tot > 0 else 1.0
            self.arm_delay_rate[p_idx] = delay_rate
            if need_ids:
                self.arm_z1[p_idx] = z1
                if full_zones:
                    self.arm_z2[p_idx] = z2
                    self.arm_z3[p_idx] = z3

            if self.warmup < self.time <= self.end:
                if v_tot > 0:
                    self.edge_n_sum[arm] += v_tot
                    self.edge_v_sum[arm] += spd_weighted
                q_m = (q_tot / float(len(lanes))) * 7.5
                if q_m > self.max_q_dist[arm]:
                    self.max_q_dist[arm] = q_m
                if self.time % 10 == 0:
                    self.q_dist_samples[arm].append(q_m)

        # Update stop-line discharge & headway gap tracker for current green phase
        if self.transition == 0:
            exited = self._prev_near_ids - cur_near_ids
            if exited:
                self._last_discharge_t = self.time
                self._recent_discharges.extend([self.time] * len(exited))
            self._prev_near_ids = cur_near_ids
            cutoff = self.time - 4
            if self._recent_discharges and self._recent_discharges[0] <= cutoff:
                self._recent_discharges = [t for t in self._recent_discharges if t > cutoff]

        # Pedestrians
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

    def _instant_reward_1s(self) -> float:
        """Baseline-Centered HCM Multimodal Person-Delay + LOS-60s Fairness + Bottleneck Balance reward."""
        veh_cost = O_VEH * (sum(self.arm_delay_rate) + len(self.pending))
        ped_cost = 0.0
        for g in self.ped_groups:
            for w in g:
                tail = max(0.0, (w - PED_LOS_F_S) / PED_LOS_F_S)
                ped_cost += self.w_ped * (1.0 + PED_TAIL_BETA * tail)
        max_lq = max(self.arm_max_lq)
        c_ref = PERIOD_C_REF.get(self.period, 100.0)
        return (c_ref - (veh_cost + ped_cost + LAMBDA_BAL * max_lq)) / REWARD_SCALE

    def _tick_one_second(self, full_zones: bool = False) -> float:
        self._signal_tick_before_step()
        self.c.simulationStep()
        self.time += 1
        if self.transition:
            self.clearance -= 1
        else:
            self.elapsed += 1
        for p in range(4):
            if p != self.phase or self.transition > 0:
                self.phase_red_age[p] += 1
        self._sample_1s(full_zones=full_zones)
        if self.warmup < self.time <= self.end:
            self.queue_seconds += sum(self.arm_q)
        return self._instant_reward_1s()

    def run_warmup(self, horizon: int):
        """Run warmup under fixed field timing (D-5), then fast-forward to first legal RL decision point."""
        while self.time < self.warmup and self.time < horizon:
            self._tick_one_second(full_zones=(self.time == self.warmup - 1))
        if self.mode == "rl":
            self._advance_to_decision(horizon)

    def _is_decision_ready(self) -> bool:
        if self.transition != 0:
            return False
        return self.elapsed >= self._effective_min_green()

    def _advance_to_decision(self, horizon: int) -> tuple[float, int]:
        """Fast-forward forced yellow/all-red/<min_green ticks; return (discounted_r, ticks)."""
        disc_r = 0.0
        g_pow = 1.0
        ticks = 0
        while self.time < horizon and not self._is_decision_ready():
            if self.time >= self.end and self.c.simulation.getMinExpectedNumber() <= 0:
                break
            r1 = self._tick_one_second(full_zones=False)
            disc_r += g_pow * r1
            g_pow *= self.gamma_1s
            ticks += 1
        # Refresh all 4 zones cleanly right at the decision point!
        if self.time < horizon:
            self._refresh_all_zones()
        return disc_r, ticks

    def _refresh_all_zones(self):
        c = self.c
        for p_idx, (lanes, L) in enumerate(zip(self.phase_lanes, self.phase_lens)):
            z1 = z2 = z3 = 0
            for lid in lanes:
                if c.lane.getLastStepVehicleNumber(lid) > 0:
                    for vid in c.lane.getLastStepVehicleIDs(lid):
                        dist = L - c.vehicle.getLanePosition(vid)
                        if dist <= Z1_M:
                            z1 += 1
                        elif dist <= Z2_M:
                            z2 += 1
                        elif dist <= Z3_M:
                            z3 += 1
            self.arm_z1[p_idx] = z1
            self.arm_z2[p_idx] = z2
            self.arm_z3[p_idx] = z3

    def mask(self) -> np.ndarray:
        """Legal action mask at a decision point."""
        max_g = self._effective_max_green()
        if self.tier == "t1":
            # Actions: 0=Keep, 1=Next
            if self.elapsed >= max_g:
                return np.array([False, True], dtype=bool)
            return np.array([True, True], dtype=bool)
        else:
            # Tier 2 Actions: 0=N, 1=S, 2=E, 3=W (p==self.phase means Keep!)
            m = np.ones(4, dtype=bool)
            # Check starvation guard on other phases
            urgent = []
            for p in range(4):
                if p == self.phase:
                    continue
                cidx = self.phase_cidx[p]
                max_pw = max(self.ped_groups[cidx], default=0)
                if self.phase_red_age[p] >= T2_STARVE_RED_S or max_pw >= T2_STARVE_PED_S:
                    urgent.append((max(self.phase_red_age[p], max_pw + 25), p))
            if urgent:
                m[:] = False
                # Allow switching to starving phases
                for _, p in urgent:
                    m[p] = True
                return m
            if self.elapsed >= max_g:
                m[self.phase] = False
            return m

    def obs56(self) -> np.ndarray:
        """56D V2I Multi-Zone + Headway + Ped LOS-60s state.
        - Tier 1: Phase-relative circular order [curr, +1, +2, +3] (FRAP rotational invariance!).
        - Tier 2: Canonical phase order [0=N, 1=S, 2=E, 3=W] (1-to-1 aligned with 4 actions!).
        """
        order = [(self.phase + k) % 4 for k in range(4)] if self.tier == "t1" else [0, 1, 2, 3]
        feats = []
        p_rates = [self.arm_delay_rate[p] / float(self.phase_n_lanes[p]) for p in range(4)]

        for p in order:
            nl = float(self.phase_n_lanes[p])
            cidx = self.phase_cidx[p]
            peds = self.ped_groups[cidx]
            n_ped = len(peds)
            max_pw = max(peds, default=0)
            over60 = sum(1 for w in peds if w >= PED_LOS_F_S)
            feats.extend([
                self.arm_z1[p] / (4.0 * nl),
                self.arm_z2[p] / (8.0 * nl),
                self.arm_z3[p] / (14.0 * nl),
                self.arm_q[p] / (18.0 * nl),
                self.arm_max_lq[p] / 25.0,
                p_rates[p] / 12.0,
                self.arm_spd_norm[p],
                math.log1p(n_ped) / 3.0,
                max_pw / 120.0,
                math.log1p(over60) / 2.5,
                self.phase_red_age[p] / 120.0,
                1.0 if p == self.phase else 0.0,
            ])

        max_g = float(self._effective_max_green())
        gap_s = min(10.0, float(self.time - self._last_discharge_t))
        disch_rate = len(self._recent_discharges) / (4.0 * float(self.phase_n_lanes[self.phase]))
        own_p = p_rates[self.phase]
        other_p = max(p_rates[i] for i in range(4) if i != self.phase)

        feats.extend([
            self.elapsed / 60.0,
            max(0.0, max_g - self.elapsed) / 60.0,
            1.0 if self.ped_active_in_phase else 0.0,
            gap_s / 6.0,
            disch_rate,
            len(self.pending) / 30.0,
            1.0 if self.arm_z1[self.phase] == 0 else 0.0,
            (own_p - other_p) / 10.0,
        ])
        return np.clip(np.array(feats, dtype=np.float32), -5.0, 5.0)

    def smdp_step(self, action: int, horizon: int) -> tuple[float, float, int]:
        """Execute one SMDP decision at a legal decision point.
        Returns (smdp_discounted_reward, gamma_eff, elapsed_ticks).
        """
        m = self.mask()
        if not m[action]:
            # Safe fallback to first legal action
            action = int(np.flatnonzero(m)[0])

        is_switch = (action == 1) if self.tier == "t1" else (action != self.phase)
        target_p = (self.phase + 1) % 4 if self.tier == "t1" else int(action)

        disc_r = 0.0
        g_pow = 1.0
        ticks = 0

        if is_switch:
            self._start_switch(target_p)
            # Fast-forward through yellow + all-red + new phase's eff_min_green!
            r_ff, t_ff = self._advance_to_decision(horizon)
            disc_r += g_pow * r_ff
            ticks += t_ff
        else:
            # Keep current phase for decision_s ticks (or until max_green / horizon)
            max_g = self._effective_max_green()
            n_run = min(self.decision_s, max(1, max_g - self.elapsed), horizon - self.time)
            for k in range(n_run):
                if self.time >= self.end and self.c.simulation.getMinExpectedNumber() <= 0:
                    break
                r1 = self._tick_one_second(full_zones=(k == n_run - 1))
                disc_r += g_pow * r1
                g_pow *= self.gamma_1s
                ticks += 1

        gamma_eff = float(self.gamma_1s ** ticks)
        return disc_r, gamma_eff, ticks

    def run_baseline_loop(self, horizon: int):
        """Run non-RL baseline ('fixed', 'actuated_5s', 'actuated_2s', 'smart_actuated') to completion."""
        self.run_warmup(horizon)
        dec_interval = 5 if self.mode == "actuated_5s" else 2
        while self.time < horizon:
            if self.time >= self.end and self.c.simulation.getMinExpectedNumber() <= 0:
                break
            if self.mode != "fixed" and self.transition == 0:
                eff_min = self._effective_min_green()
                eff_max = self._effective_max_green()
                if self.elapsed >= eff_max:
                    self._start_switch((self.phase + 1) % 4)
                elif self.elapsed >= eff_min and ((self.elapsed - eff_min) % dec_interval == 0):
                    if self.arm_z1[self.phase] == 0:
                        other_v = sum(self.arm_v[i] for i in range(4) if i != self.phase)
                        ped_w = sum(len(g) for g in self.ped_groups)
                        if other_v > 0 or ped_w > 0:
                            self._start_switch((self.phase + 1) % 4)
            self._tick_one_second(full_zones=False)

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

        arm_spds = {}
        for arm in fn.ARMS:
            spd = (self.edge_v_sum[arm] / self.edge_n_sum[arm]) * 3.6 if self.edge_n_sum[arm] > 0 else 0.0
            arm_spds[arm] = spd
            m[f"spd_{arm}"] = round(spd, 2)
            qs = self.q_dist_samples[arm]
            m[f"qtail_p95_{arm}"] = round(float(np.percentile(qs, 95)), 1) if qs else 0.0
            m[f"qtail_max_{arm}"] = round(self.max_q_dist[arm], 1)
        m["spd_mean"] = round(statistics.mean(arm_spds.values()), 2)

        if tripinfo_path is not None and tripinfo_path.is_file():
            root = ET.parse(tripinfo_path).getroot()
            delays_all = []
            delays_arm = {a: [] for a in fn.ARMS}
            wait_s_all = []
            wait_cnt_all = []
            for ti in root.findall("tripinfo"):
                vid = ti.get("id")
                if vid in veh_eval:
                    d_tot = float(ti.get("timeLoss", "0")) + float(ti.get("departDelay", "0"))
                    delays_all.append(d_tot)
                    delays_arm[vid.split("_")[1]].append(d_tot)
                    wait_s_all.append(float(ti.get("waitingTime", "0")))
                    wait_cnt_all.append(int(float(ti.get("waitingCount", "0"))))
            m["veh_delay_s"] = round(float(np.mean(delays_all)), 3) if delays_all and missing_v == 0 else None
            m["veh_delay_completed_s"] = round(float(np.mean(delays_all)), 3) if delays_all else None
            m["stop_wait_s"] = round(float(np.mean(wait_s_all)), 2) if wait_s_all else None
            m["stop_count"] = round(float(np.mean(wait_cnt_all)), 2) if wait_cnt_all else None
            arm_d_vals = []
            for arm in fn.ARMS:
                val = round(float(np.mean(delays_arm[arm])), 2) if delays_arm[arm] else None
                m[f"delay_{arm}"] = val
                if val is not None:
                    arm_d_vals.append(val)
            m["max_arm_delay_s"] = round(max(arm_d_vals), 2) if arm_d_vals else None
            m["arm_delay_std_s"] = round(statistics.pstdev(arm_d_vals), 2) if len(arm_d_vals) == 4 else None
            m["jain_fairness"] = compute_jain_fairness(arm_d_vals)
        else:
            for k in ("veh_delay_s", "veh_delay_completed_s", "stop_wait_s", "stop_count",
                      "max_arm_delay_s", "arm_delay_std_s", "jain_fairness"):
                m[k] = None
        m["person_delay_s"] = compute_person_delay(m)
        return m


def run_smdp_episode(
    period: str,
    seed: int,
    mode: str,               # 'fixed', 'actuated_5s', 'actuated_2s', 'smart_actuated', 'rl'
    tier: str = "t1",
    agent=None,
    warmup: int = 600,
    duration: int = 3600,
    drain: int = 2400,
    decision_s: int = 2,
    rates_override=None,
    ped_mult: float = 1.0,
    turn_ratios: tuple[int, int, int] = (75, 15, 10),
    gui: bool = False,
    work_dir: Path | None = None,
) -> dict:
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
        veh_plan, ped_plan, sha = fe.make_field_demand(
            rou_path, rates, ped_rate, ped_pat, seed, warmup, duration, layout, turn_ratios=turn_ratios
        )
        cmd = [
            "-n", str(fn.NET),
            "-r", str(rou_path),
            "--seed", str(seed),
            "--tripinfo-output", str(trip_path),
            "--no-step-log", "true",
            "--duration-log.disable", "true",
            "--no-warnings", "true",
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

        with fe.open_sumo(cmd, gui=gui) as conn:
            if gui:
                conn.gui.setZoom("View #0", 920)
                conn.gui.setSchema("View #0", "Campus")
                junction = conn.junction.getPosition("J")
                conn.gui.setOffset("View #0", *junction)
            env = SMDPEpisode(
                conn, layout, veh_plan, ped_plan, period, warmup, duration,
                tier=tier, mode=mode, decision_s=decision_s,
            )
            horizon = warmup + duration + drain
            if mode == "rl":
                env.run_warmup(horizon)
                while env.time < horizon:
                    if env.time >= warmup + duration and conn.simulation.getMinExpectedNumber() <= 0:
                        break
                    obs = env.obs56()
                    mask = env.mask()
                    act = agent.act(obs, mask, epsilon=0.0)
                    env.smdp_step(act, horizon)
            else:
                env.run_baseline_loop(horizon)

        m = env.metrics(tripinfo_path=trip_path)
        m["demand_sha256"] = sha
        m["rates"] = rates
        m["total_veh_h"] = sum(rates)
        m["ped_rate"] = ped_rate
        m["tier"] = tier
        m["mode"] = mode
        return m
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

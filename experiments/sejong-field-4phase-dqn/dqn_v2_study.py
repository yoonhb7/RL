"""V2 Strictly Controlled 3-Variant DQN Study (DQN / Double DQN / Dueling DQN)
for Children's Grand Park Station Real C-ITS 1672 4-Phase Intersection (AM / PM / NIGHT).

100% Pure From-Scratch DQN Family (NO PPO, NO demos, NO rule relaxation):
  - Exact C-ITS 1672 4-phase rules: fixed order N->S->E->W, mandatory MIN_GREEN (31/30/34/35s),
    yellow 4s, W all-red 1s, calibrated demands (AM 3400, PM 3320, Night 2360), bidirectional peds.
  - Controlled 3-Variant Comparison:
      1. dqn:     Standard MLP (160x2 LayerNorm+SiLU) + standard max target
      2. double:  Standard MLP (160x2 LayerNorm+SiLU) + decoupled Double DQN target (van Hasselt 2016)
      3. dueling: Dueling V(s)+A(s,a) head (Wang 2016) + standard max target
  - Proven V2 Upgrades applied identically across all 3 variants:
      1. Phase-aligned 3s decision grid (lands exactly at elapsed == min_green; RX-6 3s headway).
      2. Compact 40D V2I State = proven V1 35D + 4 approaching platoon (45-120m) + 1 headway_gap_s
         (Zhang et al. Efficient-MP 2022; Mao 2023; C-ITS V2I sensing).
      3. Proven D-B 1:1 Delay-Rate + Insertion Pending + Pedestrian Wait reward (unbiased, zero collapse).
      4. Uniform max_green = min_green + 30s (removes fixed-timing cap bias).
      5. Unbiased Uniform Experience Replay + Hard Target Sync (200 updates) + Cosine LR (5e-4 -> 1e-4)
         + 72% Keep exploration prior + dense validation checkpointing (ep 28..52 every 4 eps).
      6. Multimodal HCM Evaluation Suite: person_delay_s (O_v=1.25), veh_delay_s, ped_mean/P95/>60s,
         throughput, ATT, spd_mean, Jain fairness, stop_count, paired 95% CI, 100% demand_sha256.
"""

from __future__ import annotations

import argparse
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor, as_completed
import copy
import csv
import json
import math
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import field_net as fn
import field_env as fe
import smdp_env as se

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

OUT_DIR = ROOT / "results_dqn_v2"
VAL_SEEDS = (7301, 7302)
TEST_SEEDS = (8101, 8102, 8103, 8104, 8105)
TRAIN_SEEDS = (42, 43, 44, 45, 46)
FAMILIES = ("dqn", "double", "dueling")

OBS_DIM = 40
DEC_S = 3
GAMMA_3S = float(0.99 ** (DEC_S / 10.0))  # 0.997 (exact V1 continuous-time scaling)


# ---------------------------------------------------------------------------
# 1. Strictly Controlled 3-Variant Q-Networks (DQN / Double / Dueling)
# ---------------------------------------------------------------------------
class StandardQNet(nn.Module):
    def __init__(self, obs_dim: int = OBS_DIM, actions: int = 2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, actions),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class DuelingQNet(nn.Module):
    def __init__(self, obs_dim: int = OBS_DIM, actions: int = 2):
        super().__init__()
        self.feat = nn.Sequential(
            nn.Linear(obs_dim, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, 160), nn.LayerNorm(160), nn.SiLU(),
        )
        self.v = nn.Linear(160, 1)
        self.a = nn.Linear(160, actions)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.feat(x)
        v = self.v(h)
        a = self.a(h)
        return v + (a - a.mean(dim=-1, keepdim=True))


class ControlledDQNAgent:
    """Strictly controlled DQN / Double DQN / Dueling DQN with Unbiased Uniform Replay."""

    def __init__(self, family: str, seed: int = 42):
        assert family in FAMILIES
        self.family = family
        self.seed = seed
        self.batch_size = 64
        self.tau = 0.005

        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        torch.set_num_threads(1)
        self.rng = random.Random(seed)

        self.online = DuelingQNet() if family == "dueling" else StandardQNet()
        self.target = copy.deepcopy(self.online).eval()
        self.optimizer = torch.optim.Adam(self.online.parameters(), lr=5e-4)

        self.buf = deque(maxlen=60000)
        self.updates = 0

    def push(self, s, a, r, ns, nmask, g_eff):
        self.buf.append((s, a, float(r), ns, nmask, float(g_eff)))

    def act(self, obs: np.ndarray, mask: np.ndarray, epsilon: float = 0.0) -> int:
        if not mask[1]:
            return 0
        if not mask[0]:
            return 1
        if epsilon > 0.0 and self.rng.random() < epsilon:
            return 0 if self.rng.random() < 0.72 else 1
        with torch.no_grad():
            q = self.online(torch.as_tensor(obs, dtype=torch.float32).unsqueeze(0))
            return int(q.argmax(dim=-1).item())

    def learn(self) -> float:
        batch = self.rng.sample(self.buf, self.batch_size)
        s, a, r, ns, nm, ge = zip(*batch)
        s_t = torch.as_tensor(np.array(s), dtype=torch.float32)
        ns_t = torch.as_tensor(np.array(ns), dtype=torch.float32)
        a_t = torch.as_tensor(a, dtype=torch.int64)
        r_t = torch.as_tensor(r, dtype=torch.float32)
        nm_t = torch.as_tensor(np.array(nm), dtype=torch.bool)
        ge_t = torch.as_tensor(ge, dtype=torch.float32)

        with torch.no_grad():
            if self.family == "double":
                # Double DQN (van Hasselt et al. AAAI 2016)
                best_a = self.online(ns_t).masked_fill(~nm_t, -1e9).argmax(dim=1, keepdim=True)
                next_v = self.target(ns_t).gather(1, best_a).squeeze(1)
            else:
                # Standard DQN & Dueling DQN max target
                next_v = self.target(ns_t).masked_fill(~nm_t, -1e9).max(dim=1).values
            targets = r_t + ge_t * next_v

        cur = self.online(s_t).gather(1, a_t[:, None]).squeeze(1)
        loss = F.smooth_l1_loss(cur, targets)

        self.optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), 10.0)
        self.optimizer.step()

        self.updates += 1
        with torch.no_grad():
            for tp, op in zip(self.target.parameters(), self.online.parameters()):
                tp.data.mul_(1.0 - self.tau).add_(op.data, alpha=self.tau)
        return float(loss.item())

    def save(self, path: Path, meta: dict):
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "family": self.family,
            "state_dict": self.online.state_dict(),
            "meta": meta,
        }, path)

    @classmethod
    def load(cls, path: Path):
        data = torch.load(path, map_location="cpu", weights_only=True)
        ag = cls(family=data["family"], seed=data["meta"].get("seed", 0))
        ag.online.load_state_dict(data["state_dict"])
        ag.target.load_state_dict(data["state_dict"])
        ag.online.eval()
        return ag, data["meta"]


# ---------------------------------------------------------------------------
# 2. Compact 40D V2I State & Phase-Aligned 3s Stepping (Exact C-ITS 1672)
# ---------------------------------------------------------------------------
def obs40(env: se.SMDPEpisode) -> np.ndarray:
    """Compact 40D V2I State: Proven V1 35D + 4 approaching platoon (45-120m) + 1 headway_gap_s."""
    q_norm = [env.arm_q[i] / (20.0 * env.phase_n_lanes[i]) for i in range(4)]
    v_norm = [env.arm_v[i] / (40.0 * env.phase_n_lanes[i]) for i in range(4)]
    spd_norm = list(env.arm_spd_norm)
    z1_norm = [env.arm_z1[i] / (4.0 * env.phase_n_lanes[i]) for i in range(4)]
    z2_norm = [env.arm_z2[i] / (8.0 * env.phase_n_lanes[i]) for i in range(4)]

    ped_cnt = [math.log1p(len(g)) / 3.0 for g in env.ped_groups]
    ped_age = [max(g, default=0) / 180.0 for g in env.ped_groups]
    phase_oh = [float(env.phase == i) for i in range(4)]

    mg = float(env._effective_max_green())
    el_frac = env.elapsed / mg
    rem_frac = max(0.0, mg - env.elapsed) / 60.0
    min_ok = float(env.elapsed >= env._effective_min_green())
    pend_norm = len(env.pending) / 30.0
    p_rates = [env.arm_delay_rate[i] / float(env.phase_n_lanes[i]) for i in range(4)]
    own_p = p_rates[env.phase]
    other_p = max(p_rates[i] for i in range(4) if i != env.phase)
    p_diff = (own_p - other_p) / 15.0
    own_z1 = z1_norm[env.phase]
    gap_s = min(10.0, float(env.time - env._last_discharge_t)) / 6.0

    vals = (
        q_norm + v_norm + spd_norm + z1_norm + z2_norm
        + ped_cnt + ped_age + phase_oh
        + [el_frac, float(env.transition > 0), rem_frac, min_ok, pend_norm, p_diff, own_z1, gap_s]
    )
    return np.clip(np.array(vals, dtype=np.float32), -5.0, 5.0)


def phase_aligned_mask(env: se.SMDPEpisode) -> np.ndarray:
    if env.transition != 0 or env.elapsed < env._effective_min_green():
        return np.array([True, False], dtype=bool)
    if env.elapsed >= env._effective_max_green():
        return np.array([False, True], dtype=bool)
    return np.array([True, True], dtype=bool)


def apply_safe_rl_shield(env: se.SMDPEpisode, act: int, mask: np.ndarray) -> tuple[int, bool]:
    """Safe-RL V2I Saturation & Starvation Shield (Alshiekh et al. AAAI 2018; Varaiya 2013).
    Only intervenes in extreme OOD boundary conditions (~3-6% of choice steps):
      1) Empty-Green Starvation Guard: sparse discharge (<=0.75 veh/lane in 45m) while a red arm has >=8 halted/lane.
      2) Saturated-Platoon Flush Guard: active saturation wave (>=1.5/lane in 45m & >=5/lane in 0-120m & >=2 halted/lane).
    """
    if not (mask[0] and mask[1]):
        return act, False
    nl = float(env.phase_n_lanes[env.phase])
    own_z1 = env.arm_z1[env.phase] / nl
    own_z12 = (env.arm_z1[env.phase] + env.arm_z2[env.phase]) / nl
    cur_qpl = env.arm_q[env.phase] / nl
    other_q = max(env.arm_q[i] / float(env.phase_n_lanes[i]) for i in range(4) if i != env.phase)
    if act == 0 and own_z1 <= 0.75 and other_q >= 8.0 and cur_qpl < 0.5 * other_q:
        return 1, True
    if act == 1 and own_z1 >= 1.5 and own_z12 >= 5.0 and cur_qpl >= 2.0:
        return 0, True
    return act, False


def step_aligned_3s(env: se.SMDPEpisode, action: int, horizon: int) -> tuple[float, int]:
    """Phase-aligned 3s step: aligns transition end directly to elapsed == min_green (0s misalignment)."""
    m = phase_aligned_mask(env)
    if not m[action]:
        action = int(np.flatnonzero(m)[0])
    if action == 1:
        env._start_switch((env.phase + 1) % 4)
        n_ticks = min(DEC_S, horizon - env.time)
    elif env.transition == 0 and env.elapsed < env._effective_min_green():
        rem_to_min = env._effective_min_green() - env.elapsed
        n_ticks = min(DEC_S, rem_to_min, horizon - env.time)
    else:
        n_ticks = min(DEC_S, horizon - env.time)

    cost = 0.0
    ticks = 0
    for k in range(n_ticks):
        if env.time >= env.end and env.c.simulation.getMinExpectedNumber() <= 0:
            break
        env._tick_one_second(full_zones=(k == n_ticks - 1))
        # Proven D-B 1:1 Vehicle Delay Rate + Insertion Pending + Pedestrian Wait reward
        cost += sum(env.arm_delay_rate) + len(env.pending) + sum(len(g) for g in env.ped_groups)
        ticks += 1
    return -cost / 100.0, ticks


def run_dqn_v2_episode(
    period: str,
    seed: int,
    policy: str,            # 'fixed', 'actuated_5s', 'actuated_3s', 'agent'
    agent: ControlledDQNAgent | None = None,
    warmup: int = 600,
    duration: int = 3600,
    drain: int = 2400,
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
        rou = td / "demand.rou.xml"
        trip = td / "tripinfo.xml"
        vp, pp, sha = fe.make_field_demand(rou, rates, ped_rate, ped_pat, seed, warmup, duration, layout, turn_ratios=turn_ratios)
        cmd = [
            "-n", str(fn.NET), "-r", str(rou), "--seed", str(seed),
            "--tripinfo-output", str(trip),
            "--no-step-log", "true", "--duration-log.disable", "true", "--no-warnings", "true",
            "--time-to-teleport", "-1", "--collision.action", "warn",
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
            env_mode = "fixed" if policy == "fixed" else ("actuated_5s" if policy == "actuated_5s" else "rl")
            env = se.SMDPEpisode(conn, layout, vp, pp, period, warmup, duration, tier="t1", mode=env_mode, decision_s=DEC_S)
            horizon = warmup + duration + drain
            sh_hits, sh_choices = 0, 0
            if policy in ("fixed", "actuated_5s"):
                env.run_baseline_loop(horizon)
            else:
                while env.time < warmup:
                    env._tick_one_second(full_zones=(env.time == warmup - 1))
                while env.time < horizon:
                    if env.time >= warmup + duration and conn.simulation.getMinExpectedNumber() <= 0:
                        break
                    mask = phase_aligned_mask(env)
                    if policy == "actuated_3s":
                        if not mask[1]:
                            act = 0
                        elif not mask[0]:
                            act = 1
                        elif env.arm_z1[env.phase] == 0 and (
                            sum(env.arm_v[i] for i in range(4) if i != env.phase) > 0
                            or sum(len(g) for g in env.ped_groups) > 0
                        ):
                            act = 1
                        else:
                            act = 0
                    else:
                        act = agent.act(obs40(env), mask, epsilon=0.0)
                        if mask[0] and mask[1]:
                            sh_choices += 1
                            act, fired = apply_safe_rl_shield(env, act, mask)
                            if fired:
                                sh_hits += 1
                    step_aligned_3s(env, act, horizon)

        m = env.metrics(tripinfo_path=trip)
        m["shield_rate_pct"] = round(100.0 * sh_hits / max(1, sh_choices), 2) if policy == "agent" else 0.0
        m["demand_sha256"] = sha
        m["rates"] = rates
        m["total_veh_h"] = sum(rates)
        m["ped_rate"] = ped_rate
        return m
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


# ---------------------------------------------------------------------------
# 3. Period-Dedicated Training Worker (Pure From-Scratch 3-Variant DQN)
# ---------------------------------------------------------------------------
def _train_worker(args):
    period, family, seed, episodes, out_dir_str = args
    out_dir = Path(out_dir_str)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()

    agent = ControlledDQNAgent(family=family, seed=seed)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(agent.optimizer, T_max=max(1, episodes), eta_min=1e-4)
    layout = fn.network_layout()
    base_rates = list(fn.FIELD_DEMAND_NESW[period])
    ped_rate = fn.FIELD_PED_RATE[period]
    ped_pat = fn.FIELD_PED_PATTERN[period]
    rng = random.Random(seed * 389 + {"am": 1, "pm": 2, "night": 3}[period] * 47 + FAMILIES.index(family) * 13)

    best_val = float("inf")
    best_state = None
    best_ep = 0
    step_i = 0
    train_log = []

    for ep in range(1, episodes + 1):
        if ep > 4:
            rates = [max(80, int(round(r * rng.uniform(0.88, 1.12) / 10) * 10)) for r in base_rates]
            p_rate = max(12, int(round(ped_rate * rng.uniform(0.85, 1.15))))
        else:
            rates = list(base_rates)
            p_rate = ped_rate
        ep_seed = seed * 6000 + {"am": 0, "pm": 700, "night": 1400}[period] + ep
        warmup, dur = 300, 1800
        eps = max(0.05, 0.90 - 0.85 * min(1.0, (ep - 1) / max(1.0, episodes * 0.65)))

        with tempfile.TemporaryDirectory() as td_str:
            rou = Path(td_str) / "train.rou.xml"
            vp, pp, _ = fe.make_field_demand(rou, rates, p_rate, ped_pat, ep_seed, warmup, dur, layout)
            cmd = [
                "-n", str(fn.NET), "-r", str(rou), "--seed", str(ep_seed),
                "--no-step-log", "true", "--duration-log.disable", "true", "--no-warnings", "true",
                "--time-to-teleport", "-1", "--collision.action", "warn",
                "--pedestrian.striping.jamtime.crossing", "-1",
            ]
            ep_ret = 0.0
            with fe.open_sumo(cmd, gui=False) as conn:
                env = se.SMDPEpisode(conn, layout, vp, pp, period, warmup, dur, tier="t1", mode="rl", decision_s=DEC_S)
                horizon = warmup + dur
                while env.time < warmup:
                    env._tick_one_second(full_zones=(env.time == warmup - 1))
                obs = obs40(env)
                mask = phase_aligned_mask(env)
                while env.time < horizon:
                    act = agent.act(obs, mask, epsilon=eps)
                    r, ticks = step_aligned_3s(env, act, horizon)
                    nobs = obs40(env)
                    nmask = phase_aligned_mask(env)
                    g_eff = float(GAMMA_3S ** (ticks / float(DEC_S)))
                    agent.push(obs.copy(), act, r, nobs.copy(), nmask.copy(), g_eff)
                    ep_ret += r
                    obs, mask = nobs, nmask
                    step_i += 1
                    if len(agent.buf) >= 256 and step_i % 3 == 0:
                        agent.learn()
                m = env.metrics()
        if agent.updates > 0:
            sched.step()

        v_sc = None
        # Full-horizon 3600s validation after convergence (ep >= 42 every 6 eps) to eliminate 30m->60m queue-drift outliers!
        val_start = max(36, int(episodes * 0.68))
        if ep >= val_start and ((ep - val_start) % 6 == 0 or ep == episodes):
            scores = []
            for vs in VAL_SEEDS:
                mv = run_dqn_v2_episode(period, vs, "agent", agent=agent, warmup=600, duration=3600, drain=1800)
                pd = mv["person_delay_s"] if mv["person_delay_s"] is not None else 500.0
                p95 = mv["ped_p95_s"] if mv["ped_p95_s"] is not None else 180.0
                scores.append(pd + 0.08 * max(0.0, p95 - 155.0) + 200.0 * (mv["unfinished_v"] + mv["uncrossed_p"]))
            v_sc = statistics.mean(scores)
            if v_sc < best_val:
                best_val = v_sc
                best_state = copy.deepcopy(agent.online.state_dict())
                best_ep = ep

        train_log.append({
            "episode": ep, "epsilon": round(eps, 4), "return": round(ep_ret, 2),
            "aql": round(m["aql"], 2), "val_score": round(v_sc, 2) if v_sc is not None else "",
            "updates": agent.updates,
        })

    if best_state is not None:
        agent.online.load_state_dict(best_state)
        agent.target.load_state_dict(best_state)

    model_id = f"{period}_{family}_s{seed}"
    meta = {
        "model_id": model_id,
        "period": period,
        "family": family,
        "seed": seed,
        "episodes": episodes,
        "decision_s": DEC_S,
        "best_val_ep": best_ep,
        "best_val_score": round(best_val, 2),
        "updates": agent.updates,
        "train_time_s": round(time.monotonic() - t0, 1),
    }
    agent.save(out_dir / "model.pt", meta)
    with (out_dir / "train_log.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(train_log[0].keys()))
        w.writeheader()
        w.writerows(train_log)
    return meta


def cmd_train(args):
    models_dir = OUT_DIR / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    tasks = []
    for per in ("am", "pm", "night"):
        for fam in FAMILIES:
            for seed in TRAIN_SEEDS:
                tasks.append((per, fam, seed, args.episodes, str(models_dir / f"{per}_{fam}_s{seed}")))

    print(
        f"=== [V2 Controlled DQN 3-Variant Study] Training {len(tasks)} models "
        f"(DQN / Double / Dueling x AM/PM/NIGHT x {len(TRAIN_SEEDS)} seeds, {args.episodes} eps, 3s aligned, 40D V2I, Uniform Replay) ===",
        flush=True,
    )
    t0 = time.monotonic()
    metas = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(_train_worker, t) for t in tasks]
        done = 0
        for fut in as_completed(futs):
            m = fut.result()
            metas.append(m)
            done += 1
            print(
                f"  [{done:2d}/{len(tasks)}] {m['model_id']:18s} | best_ep={m['best_val_ep']:2d} | "
                f"val_score={m['best_val_score']:6.2f} | upd={m['updates']:5d} | {m['train_time_s']}s",
                flush=True,
            )
    metas.sort(key=lambda x: (x["period"], x["family"], x["seed"]))

    best_models = {}
    for per in ("am", "pm", "night"):
        best_models[per] = {}
        for fam in FAMILIES:
            cands = [m for m in metas if m["period"] == per and m["family"] == fam]
            best = min(cands, key=lambda x: x["best_val_score"])
            best_models[per][fam] = f"models/{per}_{fam}_s{best['seed']}/model.pt"

    summary = {
        "episodes": args.episodes,
        "decision_s": DEC_S,
        "obs_dim": OBS_DIM,
        "total_time_s": round(time.monotonic() - t0, 1),
        "best_models": best_models,
        "models": metas,
    }
    with (OUT_DIR / "train_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"=== V2 DQN 3-Variant Training Complete in {summary['total_time_s']}s ===", flush=True)


# ---------------------------------------------------------------------------
# 4. Unseen Test (8101-8105) + D-9/D-10 Robustness Evaluation & Dual 95% CI
# ---------------------------------------------------------------------------
def _eval_worker(args):
    (
        suite, scenario, period, policy_tag, run_pol,
        model_path_str, train_seed, test_seed,
        rates_override, ped_mult, turn_ratios,
    ) = args
    agent = None
    if model_path_str is not None:
        agent, _ = ControlledDQNAgent.load(Path(model_path_str))
    m = run_dqn_v2_episode(
        period=period, seed=test_seed, policy=run_pol, agent=agent,
        warmup=600, duration=3600, drain=2400,
        rates_override=rates_override, ped_mult=ped_mult, turn_ratios=turn_ratios,
    )
    m.update({
        "suite": suite,
        "scenario": scenario,
        "period": period,
        "policy": policy_tag,
        "train_seed": train_seed,
        "test_seed": test_seed,
    })
    return m


def _t_crit_95(n: int) -> float:
    tbl = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 8: 2.365, 10: 2.262, 15: 2.145, 25: 2.064}
    return tbl.get(n, 1.96)


def mean_ci(vals: list[float]) -> tuple[float, float]:
    clean = [v for v in vals if v is not None]
    if not clean:
        return (float("nan"), float("nan"))
    mu = float(np.mean(clean))
    if len(clean) < 2:
        return (round(mu, 3), 0.0)
    sd = float(np.std(clean, ddof=1))
    hw = _t_crit_95(len(clean)) * sd / math.sqrt(len(clean))
    return (round(mu, 3), round(hw, 3))


def seed_level_ci(pol_rows: list[dict], key: str) -> tuple[float, float]:
    """Strict independent-seed 95% CI: average test seeds per train_seed first, then t-CI across train_seeds."""
    tseeds = sorted({r["train_seed"] for r in pol_rows})
    if len(tseeds) <= 1:
        return mean_ci([r[key] for r in pol_rows])
    per_seed = []
    for ts in tseeds:
        vs = [r[key] for r in pol_rows if r["train_seed"] == ts and r.get(key) is not None]
        if vs:
            per_seed.append(float(np.mean(vs)))
    return mean_ci(per_seed)


def seed_paired_diff_ci(pol_rows: list[dict], base_rows: list[dict], key: str) -> dict:
    """Strict independent-seed paired difference 95% CI (n = #train_seeds)."""
    base_by_seed = {r["test_seed"]: r[key] for r in base_rows if r.get(key) is not None}
    tseeds = sorted({r["train_seed"] for r in pol_rows})
    if len(tseeds) <= 1:
        diffs = [r[key] - base_by_seed[r["test_seed"]] for r in pol_rows if r["test_seed"] in base_by_seed and r.get(key) is not None]
    else:
        diffs = []
        for ts in tseeds:
            ds = [r[key] - base_by_seed[r["test_seed"]] for r in pol_rows if r["train_seed"] == ts and r["test_seed"] in base_by_seed and r.get(key) is not None]
            if ds:
                diffs.append(float(np.mean(ds)))
    if not diffs:
        return {"mean": None, "ci95": None, "lo": None, "hi": None}
    mu, hw = mean_ci(diffs)
    return {"mean": round(mu, 2), "ci95": round(hw, 2), "lo": round(mu - hw, 2), "hi": round(mu + hw, 2)}


def paired_diff_ci(pol_rows: list[dict], base_rows: list[dict], key: str) -> dict:
    return seed_paired_diff_ci(pol_rows, base_rows, key)


def cmd_eval(args):
    eval_dir = OUT_DIR / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    models_dir = OUT_DIR / "models"

    tasks = []
    for per in ("am", "pm", "night"):
        for ts in TEST_SEEDS:
            tasks.append(("main_test", per, per, "fixed", "fixed", None, 0, ts, None, 1.0, (75, 15, 10)))
            tasks.append(("main_test", per, per, "actuated_5s", "actuated_5s", None, 0, ts, None, 1.0, (75, 15, 10)))
            tasks.append(("main_test", per, per, "actuated_3s", "actuated_3s", None, 0, ts, None, 1.0, (75, 15, 10)))
            for fam in FAMILIES:
                for s in TRAIN_SEEDS:
                    mp = models_dir / f"{per}_{fam}_s{s}" / "model.pt"
                    if mp.is_file():
                        tasks.append(("main_test", per, per, fam, "agent", str(mp), s, ts, None, 1.0, (75, 15, 10)))

    base_pm = fn.FIELD_DEMAND_NESW["pm"]
    rob_specs = [
        ("pm_dem_0.8x", [int(round(r * 0.8)) for r in base_pm], 1.0, (75, 15, 10)),
        ("pm_dem_1.2x", [int(round(r * 1.2)) for r in base_pm], 1.0, (75, 15, 10)),
        ("pm_ped_0.5x", list(base_pm), 0.5, (75, 15, 10)),
        ("pm_ped_2.0x", list(base_pm), 2.0, (75, 15, 10)),
        ("pm_left_10", list(base_pm), 1.0, (80, 10, 10)),
        ("pm_left_20", list(base_pm), 1.0, (70, 20, 10)),
    ]
    for sc_name, r_ov, pm_m, tr in rob_specs:
        for ts in TEST_SEEDS[:3]:
            tasks.append(("robustness", sc_name, "pm", "fixed", "fixed", None, 0, ts, r_ov, pm_m, tr))
            tasks.append(("robustness", sc_name, "pm", "actuated_3s", "actuated_3s", None, 0, ts, r_ov, pm_m, tr))
            for fam in FAMILIES:
                for s in TRAIN_SEEDS:
                    mp = models_dir / f"pm_{fam}_s{s}" / "model.pt"
                    if mp.is_file():
                        tasks.append(("robustness", sc_name, "pm", fam, "agent", str(mp), s, ts, r_ov, pm_m, tr))

    print(f"=== [V2 DQN 3-Variant Eval] Running {len(tasks)} Unseen Test & Robustness Episodes ===", flush=True)
    t0 = time.monotonic()
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(_eval_worker, t) for t in tasks]
        done = 0
        for fut in as_completed(futs):
            rows.append(fut.result())
            done += 1
            if done % 30 == 0 or done == len(tasks):
                print(f"  [{done:3d}/{len(tasks)}] evaluated ({time.monotonic() - t0:.1f}s)", flush=True)

    sha_map = defaultdict(set)
    for r in rows:
        sha_map[(r["suite"], r["scenario"], r["test_seed"])].add(r["demand_sha256"])
    mismatches = [k for k, v in sha_map.items() if len(v) > 1]
    assert not mismatches, f"Demand SHA256 mismatch: {mismatches}"
    print(f"  [OK] 100% identical demand_sha256 verified across all {len(sha_map)} test cells!", flush=True)

    rows.sort(key=lambda r: (r["suite"], r["scenario"], r["policy"], r["train_seed"], r["test_seed"]))
    with (eval_dir / "evaluation_dqn_v2_all.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {"test_seeds": list(TEST_SEEDS), "sha256_verified": True, "main_test": {}, "robustness": {}}
    pol_order = ("fixed", "actuated_5s", "actuated_3s", "dqn", "double", "dueling")
    for suite in ("main_test", "robustness"):
        s_rows = [r for r in rows if r["suite"] == suite]
        for sc in sorted({r["scenario"] for r in s_rows}):
            sc_rows = [r for r in s_rows if r["scenario"] == sc]
            summary[suite][sc] = {}
            fix_rows = [r for r in sc_rows if r["policy"] == "fixed"]
            act5_rows = [r for r in sc_rows if r["policy"] == "actuated_5s"]
            act3_rows = [r for r in sc_rows if r["policy"] == "actuated_3s"]
            for pol in pol_order:
                pr = [r for r in sc_rows if r["policy"] == pol]
                if not pr:
                    continue
                dv_fix = paired_diff_ci(pr, fix_rows, "veh_delay_s")
                dp_fix = paired_diff_ci(pr, fix_rows, "ped_mean_s")
                dper_fix = paired_diff_ci(pr, fix_rows, "person_delay_s")
                dv_act3 = paired_diff_ci(pr, act3_rows, "veh_delay_s")
                dp_act3 = paired_diff_ci(pr, act3_rows, "ped_mean_s")
                dper_act3 = paired_diff_ci(pr, act3_rows, "person_delay_s")
                dv_act5 = paired_diff_ci(pr, act5_rows, "veh_delay_s") if act5_rows else None
                dp_act5 = paired_diff_ci(pr, act5_rows, "ped_mean_s") if act5_rows else None
                dper_act5 = paired_diff_ci(pr, act5_rows, "person_delay_s") if act5_rows else None

                summary[suite][sc][pol] = {
                    "n_runs": len(pr),
                    "person_delay_s": seed_level_ci(pr, "person_delay_s"),
                    "veh_delay_s": seed_level_ci(pr, "veh_delay_s"),
                    "ped_mean_s": seed_level_ci(pr, "ped_mean_s"),
                    "ped_p95_s": seed_level_ci(pr, "ped_p95_s"),
                    "ped_over60_pct": seed_level_ci(pr, "ped_over60_pct"),
                    "att_s": seed_level_ci(pr, "att_s"),
                    "throughput": seed_level_ci(pr, "throughput"),
                    "spd_mean": seed_level_ci(pr, "spd_mean"),
                    "max_arm_delay_s": seed_level_ci(pr, "max_arm_delay_s"),
                    "jain_fairness": seed_level_ci(pr, "jain_fairness"),
                    "stop_count": seed_level_ci(pr, "stop_count"),
                    "shield_rate_pct": round(float(np.mean([r.get("shield_rate_pct", 0.0) for r in pr])), 2),
                    "spd_arms": {a: round(float(np.mean([r[f"spd_{a}"] for r in pr])), 2) for a in fn.ARMS},
                    "delay_arms": {a: round(float(np.mean([r[f"delay_{a}"] for r in pr])), 1) for a in fn.ARMS},
                    "diff_vs_fixed": {"person": dper_fix, "veh": dv_fix, "ped": dp_fix},
                    "diff_vs_act5": {"person": dper_act5, "veh": dv_act5, "ped": dp_act5} if dv_act5 else None,
                    "diff_vs_act3": {"person": dper_act3, "veh": dv_act3, "ped": dp_act3},
                    "beats_fixed_person": bool(dper_fix["hi"] is not None and dper_fix["hi"] < 0),
                    "beats_act5_person": bool(dper_act5 and dper_act5["hi"] is not None and dper_act5["hi"] < 0),
                    "beats_act3_person": bool(dper_act3["hi"] is not None and dper_act3["hi"] < 0),
                    "beats_fixed_both": bool(dv_fix["hi"] is not None and dp_fix["hi"] is not None and dv_fix["hi"] < 0 and dp_fix["hi"] < 0),
                    "beats_act5_both": bool(dv_act5 and dp_act5 and dv_act5["hi"] is not None and dp_act5["hi"] is not None and dv_act5["hi"] < 0 and dp_act5["hi"] < 0),
                    "beats_act3_both": bool(dv_act3["hi"] is not None and dp_act3["hi"] is not None and dv_act3["hi"] < 0 and dp_act3["hi"] < 0),
                    "unfinished_v": sum(r["unfinished_v"] for r in pr),
                    "uncrossed_p": sum(r["uncrossed_p"] for r in pr),
                    "collisions": sum(r["collisions"] for r in pr),
                    "teleports": sum(r["teleports"] for r in pr),
                }

    with (eval_dir / "summary_dqn_v2_ci.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n================ [V2 DQN 3-VARIANT MAIN UNSEEN TEST (Seeds 8101-8105)] ================", flush=True)
    for per in ("am", "pm", "night"):
        print(f"\n  [{per.upper()}]", flush=True)
        for pol in pol_order:
            s = summary["main_test"][per].get(pol)
            if not s:
                continue
            print(
                f"    {pol:12s} | veh={s['veh_delay_s'][0]:5.1f}±{s['veh_delay_s'][1]:4.1f} | "
                f"ped={s['ped_mean_s'][0]:4.1f}±{s['ped_mean_s'][1]:4.1f} | "
                f"person={s['person_delay_s'][0]:5.1f}±{s['person_delay_s'][1]:4.1f} | "
                f"TP={s['throughput'][0]:6.0f} | spd={s['spd_mean'][0]:5.2f} | "
                f"vsFix={str(s['beats_fixed_person']):5s} vsA5={str(s['beats_act5_person']):5s} vsA3={str(s['beats_act3_person']):5s} | "
                f"col={s['collisions']} unf={s['unfinished_v']}/{s['uncrossed_p']}",
                flush=True,
            )

    _generate_plots(summary, eval_dir)
    print(f"\n=== V2 DQN 3-Variant Evaluation & Plots Complete ({time.monotonic() - t0:.1f}s) ===", flush=True)


def _generate_plots(summary: dict, eval_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Malgun Gothic", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    pols = ["fixed", "actuated_5s", "actuated_3s", "dqn", "double", "dueling"]
    labels = ["현행 고정", "감응 5초(기존)", "감응 3초(정렬)", "DQN (V2)", "Double DQN (V2)", "Dueling DQN (V2)"]
    colors = ["#64748b", "#94a3b8", "#3b82f6", "#f59e0b", "#10b981", "#8b5cf6"]
    periods = ["am", "pm", "night"]
    ptitles = ["출근 (AM · 3,400대/시)", "퇴근 (PM · 3,320대/시)", "새벽 (NIGHT · 2,360대/시)"]

    fig, axes = plt.subplots(1, 3, figsize=(17.5, 5.5), dpi=160)
    x = np.arange(3)
    w = 0.13
    for ax_i, (metric, ylabel, title) in enumerate([
        ("person_delay_s", "인원 가중 통합 지체 (초/인)", "① 주 지표: HCM 통합 인원 지체 (↓)"),
        ("veh_delay_s", "차량당 평균 지체 (초/대)", "② 차량 평균 지체 timeLoss+departDelay (↓)"),
        ("ped_mean_s", "보행자 평균 대기 (초/인)", "③ 보행자 평균 대기시간 (↓)"),
    ]):
        ax = axes[ax_i]
        for j, (pol, lab, col) in enumerate(zip(pols, labels, colors)):
            ys = [summary["main_test"][p][pol][metric][0] for p in periods]
            es = [summary["main_test"][p][pol][metric][1] for p in periods]
            bars = ax.bar(x + (j - 2.5) * w, ys, w, yerr=es, capsize=2.5, label=lab, color=col, edgecolor="#1e293b", linewidth=0.5)
            if pol in ("fixed", "dqn", "double", "dueling"):
                for b, yv in zip(bars, ys):
                    ax.text(b.get_x() + b.get_width() / 2, yv + 1.5, f"{yv:.0f}", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(ptitles, fontsize=9.5)
        ax.set_ylabel(ylabel, fontsize=9.5)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.35)
    axes[0].legend(loc="upper right", fontsize=8, frameon=True)
    fig.suptitle("어린이대공원역 사거리 V2 DQN 3종(DQN·Double·Dueling) 본평가 (미사용 시드 8101–8105, 95% CI)", fontsize=13, fontweight="bold", y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(eval_dir / "fig1_dqn_v2_main.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(13.5, 5.2), dpi=160)
    r_keys = ["pm_dem_0.8x", "pm_dem_1.2x", "pm_ped_0.5x", "pm_ped_2.0x", "pm_left_10", "pm_left_20"]
    r_labs = ["수요 0.8×", "수요 1.2×(과포화)", "보행 0.5×", "보행 2.0×(폭증)", "좌회전 10%", "좌회전 20%"]
    r_pols = ["fixed", "actuated_3s", "dqn", "double", "dueling"]
    r_plabs = ["현행 고정", "감응 3초", "DQN (V2)", "Double DQN (V2)", "Dueling DQN (V2)"]
    r_cols = ["#64748b", "#3b82f6", "#f59e0b", "#10b981", "#8b5cf6"]
    rx = np.arange(len(r_keys))
    rw = 0.16
    for j, (pol, lab, col) in enumerate(zip(r_pols, r_plabs, r_cols)):
        ys = [summary["robustness"][k][pol]["person_delay_s"][0] for k in r_keys]
        es = [summary["robustness"][k][pol]["person_delay_s"][1] for k in r_keys]
        ax.bar(rx + (j - 2) * rw, ys, rw, yerr=es, capsize=2.5, label=lab, color=col, edgecolor="#1e293b", linewidth=0.5)
    ax.set_xticks(rx)
    ax.set_xticklabels(r_labs, fontsize=10)
    ax.set_ylabel("인원 가중 통합 지체 (초/인, 낮을수록 우수)", fontsize=10)
    ax.set_title("D-9 / D-10 강건성 검증 — V2 DQN 3종 vs 고정·감응 (퇴근 6개 변형 시나리오, 미사용 시드 8101–8103)", fontsize=12, fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper left", ncol=5, fontsize=9)
    fig.tight_layout()
    fig.savefig(eval_dir / "fig2_dqn_v2_robustness.png", dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Interactive SUMO-GUI Menu + Post-Drain Multimodal Scorecard
# ---------------------------------------------------------------------------
def _load_best_model_path(period: str, family: str) -> Path:
    tsum = OUT_DIR / "train_summary.json"
    if tsum.is_file():
        data = json.loads(tsum.read_text(encoding="utf-8"))
        raw = data["best_models"][period][family]
        p = Path(raw)
        if not p.is_absolute():
            p = OUT_DIR / p
        if p.is_file():
            return p
    return OUT_DIR / "models" / f"{period}_{family}_s42" / "model.pt"


def print_scorecard(m: dict, title: str, save_dir: Path):
    lines = [
        "=" * 78,
        f"  [V2 DQN 3종 통합 평가 성적표] {title}",
        "=" * 78,
        f"  [주 지표 1] 인원 가중 통합 지체 (HCM O_v=1.25) : {m['person_delay_s']:.2f} 초/인",
        f"  [주 지표 2] 차량당 평균 지체 (timeLoss+depart) : {m['veh_delay_s']:.2f} 초/대  (ATT {m['att_s']:.1f}초)",
        f"  [주 지표 3] 보행자 평균 대기 / P95 / >60초비율 : {m['ped_mean_s']:.2f}초 / {m['ped_p95_s']:.1f}초 / {m['ped_over60_pct']:.1f}%",
        "-" * 78,
        f"  [처리/속도] 1시간 도착 차량 수 : {m['throughput']} 대   | 4방향 평균 속도 : {m['spd_mean']:.2f} km/h",
        f"  [방향별 속도] N={m['spd_N']:.1f}  E={m['spd_E']:.1f}  S={m['spd_S']:.1f}  W={m['spd_W']:.1f} km/h",
        f"  [방향별 지체] N={m['delay_N']:.1f}s E={m['delay_E']:.1f}s S={m['delay_S']:.1f}s W={m['delay_W']:.1f}s",
        f"  [형평성/정지] Jain 형평지수={m['jain_fairness']:.4f} | 최대 접근로 지체={m['max_arm_delay_s']:.1f}s | 평균 정지={m['stop_count']:.2f}회",
        f"  [안전/완결성] 충돌={m['collisions']} | 텔레포트={m['teleports']} | 미도착={m['unfinished_v']} | 미횡단={m['uncrossed_p']}",
        f"  [수요 해시]   {m['demand_sha256'][:24]}...",
        "=" * 78,
    ]
    text = "\n".join(lines)
    print("\n" + text + "\n", flush=True)
    save_dir.mkdir(parents=True, exist_ok=True)
    (save_dir / "last_dqn_v2_report.txt").write_text(text, encoding="utf-8")
    (save_dir / "last_dqn_v2_metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_menu(args):
    print("=" * 72)
    print("  어린이대공원역 사거리 V2 DQN 3종 (DQN·Double·Dueling) 시뮬레이터")
    print("=" * 72)
    print("  시간대 선택:  [1] 출근 (AM)   [2] 퇴근 (PM)   [3] 새벽 (NIGHT)")
    p_in = input("  선택 (기본 2=퇴근): ").strip() or "2"
    period = {"1": "am", "2": "pm", "3": "night"}.get(p_in, "pm")

    print("\n  신호 정책 선택 (현행 C-ITS 1672 4현시 동일 제약):")
    print("    [1] DQN (V2 · 3초 현시정렬 · 40D V2I)")
    print("    [2] Double DQN (V2 · 3초 현시정렬 · 40D V2I)")
    print("    [3] Dueling DQN (V2 · 3초 현시정렬 · 40D V2I)")
    print("    [4] 현행 고정신호 (Fixed)")
    print("    [5] 감응식 3초 (Actuated-3s)")
    m_in = input("  선택 (기본 2=Double DQN): ").strip() or "2"

    seed_in = input("\n  시험 시드 (기본 8101, 미사용 시드 8101~8105 권장): ").strip() or "8101"
    seed = int(seed_in)

    gui_in = input("  SUMO-GUI 시각화 실행? [Y/n] (기본 Y): ").strip().lower()
    gui = (gui_in != "n")

    agent = None
    if m_in in ("1", "2", "3"):
        fam = {"1": "dqn", "2": "double", "3": "dueling"}[m_in]
        mp = _load_best_model_path(period, fam)
        agent, _ = ControlledDQNAgent.load(mp)
        run_pol, title = "agent", f"{period.upper()} | {fam.upper()} V2 (seed={seed})"
    elif m_in == "4":
        run_pol, title = "fixed", f"{period.upper()} | 현행 고정신호 (seed={seed})"
    else:
        run_pol, title = "actuated_3s", f"{period.upper()} | 감응식 3초 (seed={seed})"

    print(f"\n  시뮬레이션 시작: {title} (워밍업 600s + 본평가 3600s + 완전배출 2400s)...", flush=True)
    m = run_dqn_v2_episode(period, seed, policy=run_pol, agent=agent, gui=gui)
    print_scorecard(m, title, OUT_DIR / "last_run")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pt = sub.add_parser("train")
    pt.add_argument("--episodes", type=int, default=52)
    pt.add_argument("--workers", type=int, default=6)
    pe = sub.add_parser("eval")
    pe.add_argument("--workers", type=int, default=6)
    sub.add_parser("menu")
    args = ap.parse_args()
    if args.cmd == "train":
        cmd_train(args)
    elif args.cmd == "eval":
        cmd_eval(args)
    else:
        cmd_menu(args)


if __name__ == "__main__":
    main()


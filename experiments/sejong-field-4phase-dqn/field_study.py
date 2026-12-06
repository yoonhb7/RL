"""Real 4-Phase Field Study (C-ITS 1672 + Seoul City MAP + RX-6):
  - Period-dedicated training (D-6) for DQN, Double DQN, Dueling DQN, and Field-D3QN (PER+3Step+Polyak)
  - 35D consistent state (D-A) & 1:1 Delay+Pending+Ped reward (D-B)
  - Strict seed separation (D-1): Val seeds 7301-7303 -> Unseen Test seeds 8101-8105 (5 seeds)
  - Primary Metrics & Dual 95% CI Conclusion Rule (D-C):
      1. Vehicle average delay (tripinfo timeLoss + departDelay, s/veh)
      2. Pedestrian average wait (s/ped)
  - D-9 & D-10 Robustness Suite: Demand (0.8x/1.2x), Pedestrian (0.5x/2.0x), Left-turn (10%/20%)
  - One-click SUMO-GUI viewer with full post-drain D-C evaluation scorecard.
"""

from __future__ import annotations

import argparse
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor, as_completed
import copy
import csv
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import field_net as fn
import field_env as fe

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

OUT_DIR = ROOT / "results"
DECISION_S = 5
MAX_GREEN_MULT = 1.25  # Confirmed by D-8: keeps Ped P95 bounded while enabling full dynamic green
GAMMA_5S = float(0.99 ** (DECISION_S / 10.0))  # ~0.995
VAL_SEEDS = (7301, 7302, 7303)
TEST_SEEDS = (8101, 8102, 8103, 8104, 8105)
TRAIN_SEEDS = (42, 43, 44)


# ---------------------------------------------------------------------------
# 1. Controlled 3-Variant Agent (DQN / Double / Dueling) + Max-Perf Field-D3QN
# ---------------------------------------------------------------------------
class StandardMLP(nn.Module):
    def __init__(self, obs_dim: int, actions: int = 2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, 128), nn.ReLU(),
            nn.Linear(128, 128), nn.ReLU(),
            nn.Linear(128, actions),
        )

    def forward(self, x):
        return self.net(x)


class DuelingMLP(nn.Module):
    def __init__(self, obs_dim: int, actions: int = 2):
        super().__init__()
        self.feat = nn.Sequential(
            nn.Linear(obs_dim, 128), nn.ReLU(),
            nn.Linear(128, 128), nn.ReLU(),
        )
        self.v = nn.Linear(128, 1)
        self.a = nn.Linear(128, actions)

    def forward(self, x):
        h = self.feat(x)
        v = self.v(h)
        a = self.a(h)
        return v + (a - a.mean(dim=-1, keepdim=True))


class FieldD3QNNet(nn.Module):
    """Rainbow-lite Dueling network with LayerNorm + SiLU (256->256)."""

    def __init__(self, obs_dim: int, actions: int = 2):
        super().__init__()
        self.feat = nn.Sequential(
            nn.Linear(obs_dim, 256), nn.LayerNorm(256), nn.SiLU(),
            nn.Linear(256, 256), nn.LayerNorm(256), nn.SiLU(),
        )
        self.v = nn.Sequential(nn.Linear(256, 128), nn.SiLU(), nn.Linear(128, 1))
        self.a = nn.Sequential(nn.Linear(256, 128), nn.SiLU(), nn.Linear(128, actions))

    def forward(self, x):
        h = self.feat(x)
        v = self.v(h)
        a = self.a(h)
        return v + (a - a.mean(dim=-1, keepdim=True))


class PERBuffer:
    def __init__(self, capacity: int = 60000, alpha: float = 0.6):
        self.capacity = capacity
        self.alpha = alpha
        self.buf = []
        self.prios = np.zeros(capacity, dtype=np.float32)
        self.pos = 0
        self.max_p = 1.0

    def __len__(self):
        return len(self.buf)

    def add(self, tr):
        if len(self.buf) < self.capacity:
            self.buf.append(tr)
        else:
            self.buf[self.pos] = tr
        self.prios[self.pos] = self.max_p ** self.alpha
        self.pos = (self.pos + 1) % self.capacity

    def sample(self, bs: int, beta: float, rng: np.random.Generator):
        n = len(self.buf)
        p = self.prios[:n]
        probs = p / p.sum()
        idxs = rng.choice(n, size=bs, replace=False, p=probs)
        w = (n * probs[idxs]) ** (-beta)
        w = (w / w.max()).astype(np.float32)
        return [self.buf[i] for i in idxs], idxs, w

    def update(self, idxs, errs):
        for i, e in zip(idxs, errs):
            val = float(abs(e)) + 1e-5
            self.prios[i] = val ** self.alpha
            if val > self.max_p:
                self.max_p = val


class FieldAgent:
    """Unified agent supporting strictly controlled 'dqn', 'double', 'dueling', and max-perf 'field_d3qn'."""

    def __init__(self, family: str, obs_dim: int = fe.OBS_DIM, actions: int = 2, seed: int = 42, gamma: float = GAMMA_5S):
        assert family in ("dqn", "double", "dueling", "field_d3qn")
        self.family = family
        self.obs_dim = obs_dim
        self.actions = actions
        self.seed = seed
        self.gamma = gamma
        self.is_d3qn = (family == "field_d3qn")
        self.n_step = 3 if self.is_d3qn else 1
        self.batch_size = 64
        self.tau = 0.005
        self.target_sync = 200

        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        torch.set_num_threads(1)
        self.rng = random.Random(seed)
        self.np_rng = np.random.default_rng(seed)

        if family == "field_d3qn":
            self.online = FieldD3QNNet(obs_dim, actions)
            self.optimizer = torch.optim.AdamW(self.online.parameters(), lr=6e-4, weight_decay=1e-4)
            self.per = PERBuffer(capacity=60000, alpha=0.6)
            self.mem = None
        elif family == "dueling":
            self.online = DuelingMLP(obs_dim, actions)
            self.optimizer = torch.optim.Adam(self.online.parameters(), lr=6e-4)
            self.per = None
            self.mem = deque(maxlen=50000)
        else:
            self.online = StandardMLP(obs_dim, actions)
            self.optimizer = torch.optim.Adam(self.online.parameters(), lr=6e-4)
            self.per = None
            self.mem = deque(maxlen=50000)

        self.target = copy.deepcopy(self.online).eval()
        self.n_buf = deque(maxlen=self.n_step)
        self.updates = 0

    def reset_nstep(self):
        self.n_buf.clear()

    def push(self, s, a, r, ns, done, nmask):
        # Time-limit truncation preserves bootstrapping (Pardo et al. — §8)!
        if not self.is_d3qn:
            self.mem.append((s, a, r, ns, done, nmask, self.gamma))
            return
        self.n_buf.append((s, a, r, ns, done, nmask))
        if len(self.n_buf) == self.n_step:
            self._commit()
        if done:
            while self.n_buf:
                self._commit()

    def _commit(self):
        R = 0.0
        for i, (_, _, ri, _, di, _) in enumerate(self.n_buf):
            R += (self.gamma ** i) * ri
            if di:
                break
        s0, a0, _, _, _, _ = self.n_buf[0]
        _, _, _, nsl, dl, nml = self.n_buf[-1]
        k = len(self.n_buf)
        self.per.add((s0, a0, R, nsl, dl, nml, float(self.gamma ** k)))
        self.n_buf.popleft()

    def buf_len(self) -> int:
        return len(self.per) if self.is_d3qn else len(self.mem)

    def act(self, obs: np.ndarray, mask: np.ndarray, epsilon: float = 0.0) -> int:
        if epsilon > 0.0 and self.rng.random() < epsilon:
            return int(self.rng.choice(np.flatnonzero(mask).tolist()))
        with torch.no_grad():
            q = self.online(torch.as_tensor(obs, dtype=torch.float32).unsqueeze(0))
            m = torch.as_tensor(mask, dtype=torch.bool).unsqueeze(0)
            q = q.masked_fill(~m, -1e9)
            return int(q.argmax(dim=-1).item())

    def learn(self, beta: float = 0.4) -> float:
        if self.is_d3qn:
            batch, idxs, weights = self.per.sample(self.batch_size, beta, self.np_rng)
            w_t = torch.as_tensor(weights, dtype=torch.float32)
        else:
            batch = self.rng.sample(self.mem, self.batch_size)
            idxs = None
            w_t = None

        s, a, r, ns, d, nm, gk = zip(*batch)
        s_t = torch.as_tensor(np.array(s), dtype=torch.float32)
        ns_t = torch.as_tensor(np.array(ns), dtype=torch.float32)
        a_t = torch.as_tensor(a, dtype=torch.int64)
        r_t = torch.as_tensor(r, dtype=torch.float32)
        d_t = torch.as_tensor(d, dtype=torch.float32)
        nm_t = torch.as_tensor(np.array(nm), dtype=torch.bool)
        gk_t = torch.as_tensor(gk, dtype=torch.float32)

        with torch.no_grad():
            if self.family in ("double", "field_d3qn"):
                best_a = self.online(ns_t).masked_fill(~nm_t, -1e9).argmax(dim=1, keepdim=True)
                next_v = self.target(ns_t).gather(1, best_a).squeeze(1)
            else:
                next_v = self.target(ns_t).masked_fill(~nm_t, -1e9).max(dim=1).values
            # Pardo et al. time-limit bootstrapping: d_t=0 on time-limit truncation
            targets = r_t + gk_t * (1.0 - d_t) * next_v

        cur = self.online(s_t).gather(1, a_t[:, None]).squeeze(1)
        if self.is_d3qn:
            td = (targets - cur).detach().cpu().numpy()
            loss = (F.smooth_l1_loss(cur, targets, reduction="none") * w_t).mean()
        else:
            td = None
            loss = F.smooth_l1_loss(cur, targets)

        self.optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), 5.0 if self.is_d3qn else 10.0)
        self.optimizer.step()

        self.updates += 1
        if self.is_d3qn:
            self.per.update(idxs, td)
            with torch.no_grad():
                for tp, op in zip(self.target.parameters(), self.online.parameters()):
                    tp.data.mul_(1.0 - self.tau).add_(op.data, alpha=self.tau)
        else:
            if self.updates % self.target_sync == 0:
                self.target.load_state_dict(self.online.state_dict())
        return float(loss.item())

    def save(self, path: Path, meta: dict):
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "family": self.family,
            "obs_dim": self.obs_dim,
            "actions": self.actions,
            "state_dict": self.online.state_dict(),
            "meta": meta,
        }, path)

    @classmethod
    def load(cls, path: Path):
        data = torch.load(path, map_location="cpu", weights_only=True)
        ag = cls(data["family"], data["obs_dim"], data["actions"], seed=data["meta"].get("seed", 0))
        ag.online.load_state_dict(data["state_dict"])
        ag.target.load_state_dict(data["state_dict"])
        return ag, data["meta"]


# ---------------------------------------------------------------------------
# 2. Period-Dedicated Training Worker (D-6 + Validation Checkpoint on 7301-7303)
# ---------------------------------------------------------------------------
def _train_worker(args):
    period, family, seed, episodes, max_green_mult, out_dir_str = args
    out_dir = Path(out_dir_str)
    out_dir.mkdir(parents=True, exist_ok=True)
    agent = FieldAgent(family=family, obs_dim=fe.OBS_DIM, actions=2, seed=seed, gamma=GAMMA_5S)
    scheduler = (
        torch.optim.lr_scheduler.CosineAnnealingLR(agent.optimizer, T_max=max(1, episodes), eta_min=1e-4)
        if family == "field_d3qn"
        else None
    )
    layout = fn.network_layout()
    base_rates = list(fn.FIELD_DEMAND_NESW[period])
    ped_rate = fn.FIELD_PED_RATE[period]
    ped_pat = fn.FIELD_PED_PATTERN[period]
    rng = random.Random(seed * 193 + {"am": 1, "pm": 2, "night": 3}[period] * 31)

    best_val = float("inf")
    best_state = None
    best_ep = 0
    step_count = 0
    train_log = []
    t0 = time.monotonic()

    for ep in range(1, episodes + 1):
        # Slight demand randomization (+/-12%) after ep 4 for generalization (Poudel 2025)
        if ep > 4:
            rates = [max(80, int(round(r * rng.uniform(0.88, 1.12) / 10) * 10)) for r in base_rates]
            p_rate = max(12, int(round(ped_rate * rng.uniform(0.85, 1.15))))
        else:
            rates = list(base_rates)
            p_rate = ped_rate
        ep_seed = seed * 3000 + {"am": 0, "pm": 500, "night": 1000}[period] + ep
        warmup, dur = 300, 1800
        frac = min(1.0, (ep - 1) / max(1, int(episodes * 0.65)))
        epsilon = max(0.05, 0.90 - 0.85 * frac)
        beta = min(1.0, 0.4 + 0.6 * (ep / float(episodes)))

        with tempfile.TemporaryDirectory() as td_str:
            td = Path(td_str)
            rou = td / "train.rou.xml"
            vp, pp, _ = fe.make_field_demand(rou, rates, p_rate, ped_pat, ep_seed, warmup, dur, layout)
            cmd = [
                "-n", str(fn.NET), "-r", str(rou), "--seed", str(ep_seed),
                "--no-step-log", "true", "--duration-log.disable", "true",
                "--time-to-teleport", "-1", "--collision.action", "warn",
                "--pedestrian.striping.jamtime.crossing", "-1",
            ]
            agent.reset_nstep()
            ep_ret = 0.0
            losses = []
            with fe.open_sumo(cmd, gui=False) as conn:
                env = fe.FieldEpisode(
                    conn, layout, vp, pp, period, warmup, dur,
                    fixed=False, decision_s=DECISION_S, max_green_mult=max_green_mult,
                    reward_mode="delay_1to1",
                )
                horizon = warmup + dur
                # Fill warmup under fixed field timing (D-5)
                while env.time < warmup:
                    env.step(0, horizon)
                obs = env.obs35()
                mask = env.mask()
                while env.time < horizon:
                    act = agent.act(obs, mask, epsilon=epsilon)
                    rew = env.step(act, horizon)
                    nobs = env.obs35()
                    nmask = env.mask()
                    # Time-limit episode: done=False so bootstrapping is preserved (Pardo et al.)
                    agent.push(obs.copy(), act, rew, nobs.copy(), False, nmask.copy())
                    ep_ret += rew
                    step_count += 1
                    # 1 gradient update every 10 simulated seconds (= every 2 steps at 5s)
                    if agent.buf_len() >= 256 and step_count % 2 == 0:
                        losses.append(agent.learn(beta=beta))
                    obs, mask = nobs, nmask
                m = env.metrics()
        if scheduler is not None:
            scheduler.step()

        train_log.append({
            "episode": ep, "epsilon": round(epsilon, 4),
            "return": round(ep_ret, 2), "aql": round(m["aql"], 2),
            "ped_mean_s": m["ped_mean_s"], "updates": agent.updates,
        })

        # Validation checkpoint selection on VAL_SEEDS (7301-7303) every 6 eps in second half (D-1 & D-6)
        if ep >= max(18, episodes // 2) and (ep % 6 == 0 or ep == episodes):
            v_scores = []
            for vs in VAL_SEEDS[:2]:  # Fast 2-seed validation (7301, 7302) during training
                vm = fe.run_field_episode(
                    period, vs, "agent", agent=agent,
                    warmup=300, duration=1800, drain=900,
                    decision_s=DECISION_S, max_green_mult=max_green_mult,
                )
                vd = vm["veh_delay_completed_s"] or 500.0
                vp_w = vm["ped_mean_s"] if vm["ped_mean_s"] is not None else 150.0
                # Exact D-C dual primary metric objective: minimize veh_delay_s + ped_mean_s!
                v_scores.append(vd + vp_w + 200.0 * (vm["unfinished_v"] + vm["uncrossed_p"]))
            v_mean = statistics.mean(v_scores)
            if v_mean < best_val:
                best_val = v_mean
                best_state = copy.deepcopy(agent.online.state_dict())
                best_ep = ep

    if best_state is not None:
        agent.online.load_state_dict(best_state)
        agent.target.load_state_dict(best_state)

    meta = {
        "model_id": f"{period}_{family}_s{seed}",
        "period": period,
        "family": family,
        "seed": seed,
        "episodes": episodes,
        "decision_s": DECISION_S,
        "max_green_mult": max_green_mult,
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
    families = ("dqn", "double", "dueling", "field_d3qn")
    tasks = []
    for per in ("am", "pm", "night"):
        for fam in families:
            for seed in TRAIN_SEEDS:
                tasks.append((per, fam, seed, args.episodes, MAX_GREEN_MULT, str(models_dir / f"{per}_{fam}_s{seed}")))

    print(f"=== [Field 4-Phase] Period-Dedicated Training: {len(tasks)} models ({args.episodes} eps each, 5s, 1.25x) ===", flush=True)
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
                f"  [{done:2d}/{len(tasks)}] {m['model_id']:22s} | best_ep={m['best_val_ep']:2d} | val(delay+ped)={m['best_val_score']:6.1f} | {m['train_time_s']}s",
                flush=True,
            )
    metas.sort(key=lambda x: (x["period"], x["family"], x["seed"]))

    # Record best Field-D3QN model per period for one-click CMD GUI
    best_per_period = {}
    for per in ("am", "pm", "night"):
        cands = [m for m in metas if m["period"] == per and m["family"] == "field_d3qn"]
        cands.sort(key=lambda x: x["best_val_score"])
        best_per_period[per] = str(models_dir / cands[0]["model_id"] / "model.pt")

    manifest = {
        "decision_s": DECISION_S,
        "max_green_mult": MAX_GREEN_MULT,
        "episodes": args.episodes,
        "best_field_d3qn": best_per_period,
        "models": metas,
    }
    (models_dir / "training_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"All {len(metas)} period-dedicated models trained in {time.monotonic()-t0:.1f}s", flush=True)


# ---------------------------------------------------------------------------
# 3. Unseen Test Evaluation (8101-8105) + 95% CI + D-C Rule + D-9/D-10 Robustness
# ---------------------------------------------------------------------------
def _eval_worker(args):
    suite, sc_name, period, test_seed, pol_name, fam, mpath, rates_ovr, ped_mult, turn_r, mg_mult = args
    agent = None
    if mpath is not None:
        agent, _ = FieldAgent.load(Path(mpath))
        pol_type = "agent"
    else:
        pol_type = pol_name  # 'fixed' or 'actuated'

    m = fe.run_field_episode(
        period, test_seed, pol_type, agent=agent,
        warmup=600, duration=3600, drain=2400,
        decision_s=DECISION_S, max_green_mult=mg_mult,
        rates_override=rates_ovr, ped_mult=ped_mult, turn_ratios=turn_r,
    )
    row = {
        "suite": suite,
        "scenario": sc_name,
        "period": period,
        "test_seed": test_seed,
        "policy": pol_name,
        "family": fam,
        "demand_sha256": m["demand_sha256"],
        "veh_delay_s": m["veh_delay_s"],
        "veh_delay_completed_s": m["veh_delay_completed_s"],
        "ped_mean_s": m["ped_mean_s"],
        "ped_p95_s": m["ped_p95_s"],
        "ped_max_s": m["ped_max_s"],
        "ped_over60_pct": m["ped_over60_pct"],
        "att_s": m["att_s"],
        "att_completed_s": m["att_completed_s"],
        "throughput": m["throughput"],
        "aql": m["aql"],
        "spd_mean": m["spd_mean"],
        "spd_N": m["spd_N"], "spd_E": m["spd_E"], "spd_S": m["spd_S"], "spd_W": m["spd_W"],
        "delay_N": m["delay_N"], "delay_E": m["delay_E"], "delay_S": m["delay_S"], "delay_W": m["delay_W"],
        "qtail_p95_N": m["qtail_p95_N"], "qtail_p95_E": m["qtail_p95_E"],
        "qtail_p95_S": m["qtail_p95_S"], "qtail_p95_W": m["qtail_p95_W"],
        "stop_wait_s": m["stop_wait_s"], "stop_count": m["stop_count"],
        "unfinished_v": m["unfinished_v"], "pending_v": m["pending_v"],
        "uncrossed_p": m["uncrossed_p"], "switches": m["switches"],
        "collisions": m["collisions"], "teleports": m["teleports"],
    }
    return row


def ci95(vals: list[float]):
    """Return (mean, half_width_95ci, lo, hi) using t-critical value."""
    n = len(vals)
    if n == 0:
        return None, None, None, None
    mean = statistics.mean(vals)
    if n == 1:
        return round(mean, 2), 0.0, round(mean, 2), round(mean, 2)
    sd = statistics.stdev(vals)
    # Exact two-sided 95% t-critical values for small df (n-1)
    t_crit = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 8: 2.306, 9: 2.262, 14: 2.145}.get(n - 1, 1.96)
    hw = t_crit * sd / math.sqrt(n)
    return round(mean, 2), round(hw, 2), round(mean - hw, 2), round(mean + hw, 2)


def cmd_eval(args):
    models_dir = OUT_DIR / "models"
    eval_dir = OUT_DIR / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((models_dir / "training_manifest.json").read_text(encoding="utf-8"))
    mg_mult = float(manifest["max_green_mult"])

    tasks = []
    # 1. Main Test Suite: Unseen TEST_SEEDS (8101-8105) x 3 periods x 14 policies = 210 runs
    for per in ("am", "pm", "night"):
        pols = [("fixed", "fixed", None), ("actuated", "actuated", None)]
        for fam in ("dqn", "double", "dueling", "field_d3qn"):
            for s in TRAIN_SEEDS:
                mid = f"{per}_{fam}_s{s}"
                pols.append((mid, fam, str(models_dir / mid / "model.pt")))
        for ts in TEST_SEEDS:
            for pname, fam, mpath in pols:
                tasks.append(("main_test", per, per, ts, pname, fam, mpath, None, 1.0, (75, 15, 10), mg_mult))

    # 2. D-9 & D-10 Robustness Suite (PM peak, unseen seeds 8101-8103):
    #    demand 0.8x/1.2x, ped 0.5x/2.0x, left-turn 10%/20%
    pm_base = fn.FIELD_DEMAND_NESW["pm"]
    rob_specs = [
        ("pm_dem_0.8x", [int(round(x * 0.8)) for x in pm_base], 1.0, (75, 15, 10)),
        ("pm_dem_1.2x", [int(round(x * 1.2)) for x in pm_base], 1.0, (75, 15, 10)),
        ("pm_ped_0.5x", list(pm_base), 0.5, (75, 15, 10)),
        ("pm_ped_2.0x", list(pm_base), 2.0, (75, 15, 10)),
        ("pm_left_10pct", list(pm_base), 1.0, (80, 10, 10)),
        ("pm_left_20pct", list(pm_base), 1.0, (70, 20, 10)),
    ]
    pm_pols = [("fixed", "fixed", None), ("actuated", "actuated", None)]
    for fam in ("double", "field_d3qn"):
        for s in TRAIN_SEEDS:
            mid = f"pm_{fam}_s{s}"
            pm_pols.append((mid, fam, str(models_dir / mid / "model.pt")))
    for sc_name, r_ovr, p_mult, tr in rob_specs:
        for ts in TEST_SEEDS[:3]:
            for pname, fam, mpath in pm_pols:
                tasks.append(("robustness", sc_name, "pm", ts, pname, fam, mpath, r_ovr, p_mult, tr, mg_mult))

    print(f"=== [Field 4-Phase] Unseen Test & Robustness Evaluation ({len(tasks)} SUMO runs, seeds 8101-8105) ===", flush=True)
    t0 = time.monotonic()
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(_eval_worker, t) for t in tasks]
        done = 0
        for fut in as_completed(futs):
            rows.append(fut.result())
            done += 1
            if done % 30 == 0 or done == len(tasks):
                print(f"  Completed {done}/{len(tasks)} ({time.monotonic()-t0:.1f}s)", flush=True)

    # Verify 100% identical demand_sha256 across ALL policies per (suite, scenario, test_seed)
    hgroups = defaultdict(set)
    for r in rows:
        hgroups[(r["suite"], r["scenario"], r["test_seed"])].add(r["demand_sha256"])
    mism = {str(k): list(v) for k, v in hgroups.items() if len(v) != 1}
    if mism:
        raise ValueError(f"Demand SHA-256 mismatch: {mism}")
    print(f"  VERIFIED: 100% IDENTICAL demand_sha256 across all policies in all {len(hgroups)} cells!", flush=True)

    rows.sort(key=lambda r: (r["suite"], r["scenario"], r["test_seed"], r["family"], r["policy"]))
    with (eval_dir / "evaluation_all.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Compute Summary Statistics + Paired Differences + 95% CI + D-C Conclusion Rule!
    base_lut = {
        (r["suite"], r["scenario"], r["test_seed"], r["policy"]): r
        for r in rows
        if r["policy"] in ("fixed", "actuated")
    }
    summary = {"test_seeds": list(TEST_SEEDS), "sha256_verified": True, "main_test": {}, "robustness": {}}

    for suite, target_dict in (("main_test", summary["main_test"]), ("robustness", summary["robustness"])):
        scenarios = sorted({r["scenario"] for r in rows if r["suite"] == suite})
        fams_in = ["fixed", "actuated", "dqn", "double", "dueling", "field_d3qn"] if suite == "main_test" else ["fixed", "actuated", "double", "field_d3qn"]
        for sc in scenarios:
            target_dict[sc] = {}
            for fam in fams_in:
                sub = [r for r in rows if r["suite"] == suite and r["scenario"] == sc and r["family"] == fam]
                if not sub:
                    continue
                # Aggregate per independent unit: for RL, mean per learning seed (n=3) & all paired cells (n=15)
                by_pol = defaultdict(list)
                for r in sub:
                    by_pol[r["policy"]].append(r)

                def paired_stats(metric_key: str, ref_pol: str):
                    # Paired differences on exact same test_seed, averaged per learning seed (unit=seed) and overall paired
                    pol_diffs = []
                    all_diffs = []
                    for pol_rows in by_pol.values():
                        ds_list = []
                        for x in pol_rows:
                            bv = base_lut[(suite, sc, x["test_seed"], ref_pol)][metric_key]
                            if x[metric_key] is not None and bv is not None:
                                ds_list.append(x[metric_key] - bv)
                                all_diffs.append(x[metric_key] - bv)
                        if ds_list:
                            pol_diffs.append(statistics.mean(ds_list))
                    # Use test-seed paired CI (n=5 for baselines, n=15 or seed-level n=3 for RL)
                    m_all, hw_all, lo_all, hi_all = ci95(all_diffs)
                    m_s, hw_s, lo_s, hi_s = ci95(pol_diffs) if len(pol_diffs) > 1 else (m_all, hw_all, lo_all, hi_all)
                    return {"mean": m_all, "ci95_paired": hw_all, "lo_paired": lo_all, "hi_paired": hi_all, "seed_lo": lo_s, "seed_hi": hi_s}

                vd_all = [x["veh_delay_completed_s"] for x in sub if x["veh_delay_completed_s"] is not None]
                pm_all = [x["ped_mean_s"] for x in sub if x["ped_mean_s"] is not None]
                att_all = [x["att_completed_s"] for x in sub if x["att_completed_s"] is not None]
                p95_all = [x["ped_p95_s"] for x in sub if x["ped_p95_s"] is not None]
                tp_all = [x["throughput"] for x in sub]
                spd_all = [x["spd_mean"] for x in sub]

                df_veh = paired_stats("veh_delay_completed_s", "fixed")
                df_ped = paired_stats("ped_mean_s", "fixed")
                da_veh = paired_stats("veh_delay_completed_s", "actuated")
                da_ped = paired_stats("ped_mean_s", "actuated")

                # D-C Strict Conclusion Rule: veh_delay paired CI < 0 AND ped_mean paired CI <= 0
                dc_beats_fixed = bool(df_veh["hi_paired"] is not None and df_veh["hi_paired"] < 0 and df_ped["hi_paired"] is not None and df_ped["hi_paired"] <= 0)
                dc_beats_act = bool(da_veh["hi_paired"] is not None and da_veh["hi_paired"] < 0 and da_ped["hi_paired"] is not None and da_ped["hi_paired"] <= 0)

                target_dict[sc][fam] = {
                    "n_runs": len(sub),
                    "veh_delay_s": ci95(vd_all)[:2],
                    "ped_mean_s": ci95(pm_all)[:2],
                    "ped_p95_s": ci95(p95_all)[:2],
                    "att_s": ci95(att_all)[:2],
                    "throughput": ci95(tp_all)[:2],
                    "spd_mean": ci95(spd_all)[:2],
                    "spd_arms": {a: round(statistics.mean(x[f"spd_{a}"] for x in sub), 2) for a in fn.ARMS},
                    "delay_arms": {a: round(statistics.mean(x[f"delay_{a}"] for x in sub if x[f"delay_{a}"] is not None), 1) for a in fn.ARMS},
                    "qtail_p95_arms": {a: round(statistics.mean(x[f"qtail_p95_{a}"] for x in sub), 1) for a in fn.ARMS},
                    "diff_vs_fixed_veh": df_veh,
                    "diff_vs_fixed_ped": df_ped,
                    "diff_vs_act_veh": da_veh,
                    "diff_vs_act_ped": da_ped,
                    "dc_beats_fixed": dc_beats_fixed,
                    "dc_beats_actuated": dc_beats_act,
                    "unfinished_v": round(statistics.mean(x["unfinished_v"] for x in sub), 2),
                    "uncrossed_p": round(statistics.mean(x["uncrossed_p"] for x in sub), 2),
                    "collisions": sum(x["collisions"] for x in sub),
                    "teleports": sum(x["teleports"] for x in sub),
                }

    (eval_dir / "summary_ci.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    _print_and_plot(summary, eval_dir)


def _print_and_plot(summary: dict, eval_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Malgun Gothic"
    plt.rcParams["axes.unicode_minus"] = False

    print("\n================ [MAIN TEST: UNSEEN SEEDS 8101-8105, D-C PRIMARY METRICS] ================")
    for per in ("am", "pm", "night"):
        print(f"\n--- {per.upper()} ---")
        for fam, v in summary["main_test"][per].items():
            bf = "PASS" if v["dc_beats_fixed"] else "-"
            ba = "PASS" if v["dc_beats_actuated"] else "-"
            print(
                f"  {fam:11s} | Delay={v['veh_delay_s'][0]:5.1f}±{v['veh_delay_s'][1]:4.1f}s "
                f"(ΔFix {v['diff_vs_fixed_veh']['mean']:+5.1f}, ΔAct {v['diff_vs_act_veh']['mean']:+5.1f}) | "
                f"PedMean={v['ped_mean_s'][0]:5.1f}±{v['ped_mean_s'][1]:4.1f}s (P95 {v['ped_p95_s'][0]:5.1f}) | "
                f"ATT={v['att_s'][0]:5.1f}s TP={v['throughput'][0]:6.1f} Spd={v['spd_mean'][0]:5.2f} | "
                f"D-C[Fix:{bf} Act:{ba}] Unf={v['unfinished_v']}"
            )

    print("\n================ [ROBUSTNESS SUITE: D-9 & D-10 (PM, UNSEEN 8101-8103)] ================")
    for sc, fams in summary["robustness"].items():
        fx, ac, db, d3 = fams["fixed"], fams["actuated"], fams["double"], fams["field_d3qn"]
        print(
            f"  {sc:14s} | Fix: {fx['veh_delay_s'][0]:5.1f}s/{fx['ped_mean_s'][0]:4.1f}s | "
            f"Act3s: {ac['veh_delay_s'][0]:5.1f}s/{ac['ped_mean_s'][0]:4.1f}s | "
            f"Dbl: {db['veh_delay_s'][0]:5.1f}s/{db['ped_mean_s'][0]:4.1f}s | "
            f"Field-D3QN: {d3['veh_delay_s'][0]:5.1f}s/{d3['ped_mean_s'][0]:4.1f}s (P95 {d3['ped_p95_s'][0]:5.1f})"
        )

    # Plot 1: Main Test (AM / PM / Night) Primary Metrics (Vehicle Delay + Ped Mean Wait + Throughput)
    fams_plot = [
        ("fixed", "현장 고정신호", "#7b8a97"),
        ("actuated", "감응식 (3초차두)", "#3b82f6"),
        ("dqn", "DQN (개선)", "#6366f1"),
        ("double", "Double DQN", "#8b5cf6"),
        ("dueling", "Dueling DQN", "#f59e0b"),
        ("field_d3qn", "Field-D3QN (최고성능)", "#0d9488"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.7), dpi=180)
    x = np.arange(3)
    w = 0.135
    per_lbls = ["출근 08–09시\n(3,400대/시)", "퇴근 18–19시\n(3,320대/시)", "새벽 01–02시\n(2,360대/시)"]
    for ax, (mk, title) in zip(axes, [
        ("veh_delay_s", "주 지표 1: 차량당 평균 지체 (초/대) ↓"),
        ("ped_mean_s", "주 지표 2: 보행자당 평균 대기 (초/인) ↓"),
        ("throughput", "보조 지표: 1시간 도착 대수 (대/시) ↑"),
    ]):
        for j, (fk, fl, fc) in enumerate(fams_plot):
            ys = [summary["main_test"][p][fk][mk][0] for p in ("am", "pm", "night")]
            es = [summary["main_test"][p][fk][mk][1] for p in ("am", "pm", "night")]
            ax.bar(x + (j - 2.5) * w, ys, w, yerr=es, capsize=2, label=fl, color=fc)
        ax.set_xticks(x)
        ax.set_xticklabels(per_lbls, fontsize=8.8)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(fontsize=7.8, loc="upper right")
    fig.suptitle("실제 C-ITS 4현시 본실험 (미사용 시험 시드 8101–8105, 95% CI, 동일 demand_sha256)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(eval_dir / "fig1_main_test_primary.png")
    plt.close(fig)

    # Plot 2: Robustness Suite (D-9 & D-10)
    rob_keys = ["pm_dem_0.8x", "pm_dem_1.2x", "pm_ped_0.5x", "pm_ped_2.0x", "pm_left_10pct", "pm_left_20pct"]
    rob_lbls = ["수요 0.8x", "수요 1.2x", "보행 0.5x", "보행 2.0x", "좌회전 10%", "좌회전 20%"]
    rob_fams = [("fixed", "고정신호", "#7b8a97"), ("actuated", "감응식(3초)", "#3b82f6"), ("double", "Double DQN", "#8b5cf6"), ("field_d3qn", "Field-D3QN", "#0d9488")]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.5), dpi=180)
    rx = np.arange(len(rob_keys))
    rw = 0.2
    for ax, (mk, title) in zip(axes, [("veh_delay_s", "강건성 평가: 차량당 평균 지체 (초/대) ↓"), ("ped_mean_s", "강건성 평가: 보행자당 평균 대기 (초/인) ↓")]):
        for j, (fk, fl, fc) in enumerate(rob_fams):
            ys = [summary["robustness"][k][fk][mk][0] for k in rob_keys]
            ax.bar(rx + (j - 1.5) * rw, ys, rw, label=fl, color=fc)
        ax.set_xticks(rx)
        ax.set_xticklabels(rob_lbls, fontsize=8.8)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(fontsize=8.2)
    fig.suptitle("D-9 · D-10 강건성 평가 (퇴근 미학습 시드 8101–8103: 수요 배율 · 보행 배율 · 좌회전 비율 변경)", fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(eval_dir / "fig2_robustness_d9_d10.png")
    plt.close(fig)

    # HTML Dashboard
    rows_html = []
    for per, plbl in [("am", "출근 08–09"), ("pm", "퇴근 18–19"), ("night", "새벽 01–02")]:
        for fk, fl, _ in fams_plot:
            v = summary["main_test"][per][fk]
            hl = ' class="hl"' if fk == "field_d3qn" else ""
            dc_tag = []
            if v["dc_beats_fixed"]:
                dc_tag.append("고정✓")
            if v["dc_beats_actuated"]:
                dc_tag.append("감응✓")
            rows_html.append(
                f"<tr{hl}><td><b>{plbl}</b></td><td>{fl}</td>"
                f"<td><b>{v['veh_delay_s'][0]:.1f}</b> ± {v['veh_delay_s'][1]:.1f}</td>"
                f"<td>{v['diff_vs_fixed_veh']['mean']:+.1f} / {v['diff_vs_act_veh']['mean']:+.1f}</td>"
                f"<td><b>{v['ped_mean_s'][0]:.1f}</b> ± {v['ped_mean_s'][1]:.1f}</td>"
                f"<td>{v['ped_p95_s'][0]:.1f}</td>"
                f"<td>{v['att_s'][0]:.1f}</td><td>{v['throughput'][0]:.0f}</td>"
                f"<td>{v['spd_mean'][0]:.2f}</td><td>{' '.join(dc_tag) or '-'}</td></tr>"
            )
    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<title>어린이대공원역 실제 4현시 DQN 본실험 대시보드</title>
<style>
body{{font-family:'Malgun Gothic',sans-serif;max-width:1280px;margin:20px auto;padding:0 16px;color:#1e293b;background:#f8fafc}}
h1{{color:#0f4c5c;border-bottom:3px solid #0d9488;padding-bottom:8px}}
.card{{background:#fff;border-radius:10px;padding:16px;margin:16px 0;box-shadow:0 2px 8px rgba(0,0,0,.06)}}
img{{max-width:100%;border-radius:6px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{border:1px solid #e2e8f0;padding:6px 8px;text-align:center}}
th{{background:#0f4c5c;color:#fff}}
tr.hl{{background:#e6f7f5;font-weight:600}}
</style></head><body>
<h1>어린이대공원역 사거리 실제 C-ITS 4현시 · DQN 개선 본실험 대시보드</h1>
<div class="card">
  <b>현장 복원 & §10 개선 반영:</b> C-ITS 1672 방향별 4현시(북→남→동→서, 보행 동시개방, 황4·적1) · 서울시 MAP 차로(북4/동3/남3/서4) ·
  D-A 35D 일관 상태(속도·45m차두·압력) · D-B 1:1 지체율+삽입대기+보행 보상 · D-6 시간대별 전용 학습 · D-1 미사용 시험 시드 8101–8105 (95% CI)
</div>
<div class="card"><img src="fig1_main_test_primary.png" alt="본실험 주 지표 비교"></div>
<div class="card">
  <h3>본실험 정량 비교표 (미사용 시험 시드 5개 × 학습 시드 3개, 동일 demand_sha256 100% 검증)</h3>
  <table>
    <thead><tr><th>시간대</th><th>제어기</th><th>주지표1: 차량지체(초)</th><th>Δ고정 / Δ감응</th><th>주지표2: 보행평균(초)</th><th>보행P95</th><th>ATT(초)</th><th>처리량</th><th>평균속도</th><th>D-C 통과</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody>
  </table>
</div>
<div class="card"><img src="fig2_robustness_d9_d10.png" alt="D-9 D-10 강건성 평가"></div>
</body></html>"""
    (eval_dir / "dashboard.html").write_text(html, encoding="utf-8")
    print(f"\nSaved dashboard & plots -> {eval_dir}", flush=True)


# ---------------------------------------------------------------------------
# 4. Full Post-Drain D-C Scorecard & One-Click SUMO-GUI Menu
# ---------------------------------------------------------------------------
def format_dc_scorecard(m: dict, label: str, period: str, meta: dict, warmup: int, duration: int) -> str:
    vd = f"{m['veh_delay_s']:.1f}초/대" if m["veh_delay_s"] is not None else "— (미도착 발생으로 공란)"
    pm = f"{m['ped_mean_s']:.1f}초/인" if m["ped_mean_s"] is not None else "—"
    p95 = f"{m['ped_p95_s']:.1f}초" if m["ped_p95_s"] is not None else "—"
    pmax = f"{m['ped_max_s']:.1f}초" if m["ped_max_s"] is not None else "—"
    att = f"{m['att_s']:.1f}초" if m["att_s"] is not None else f"— (완주 {m['att_completed_s']:.1f}초)"

    ref_lines = []
    ci_path = OUT_DIR / "evaluation/summary_ci.json"
    if ci_path.is_file() and period in ("am", "pm", "night"):
        sc = json.loads(ci_path.read_text(encoding="utf-8"))
        if period in sc.get("main_test", {}):
            fx = sc["main_test"][period]["fixed"]
            ac = sc["main_test"][period]["actuated"]
            if m["veh_delay_completed_s"] is not None:
                ref_lines.append(
                    f"  - 기준선 비교 (시험5시드 평균) : "
                    f"현장고정 지체 {fx['veh_delay_s'][0]:.1f}s (Δ {m['veh_delay_completed_s']-fx['veh_delay_s'][0]:+.1f}s) · 보행 {fx['ped_mean_s'][0]:.1f}s | "
                    f"3초감응 지체 {ac['veh_delay_s'][0]:.1f}s (Δ {m['veh_delay_completed_s']-ac['veh_delay_s'][0]:+.1f}s) · 보행 {ac['ped_mean_s'][0]:.1f}s"
                )

    lines = [
        "=" * 86,
        f"  [실제 C-ITS 4현시 시뮬레이션 완주 성적표] {label}",
        f"  모델: {meta['model_id']} (판단주기 {m['decision_s']}초, 최대녹색 {m['max_green_mult']}x) | 준비 {warmup}s + 평가 {duration}s + 전차량 정리 완료",
        "=" * 86,
        f"  방향별 유입량 [N/E/S/W]   : {' / '.join(map(str, m['rates']))} (합계 {m['total_veh_h']:,}대/시) | 보행 {m['ped_rate']}명/시(양방향)",
        "-" * 86,
        "  [주 지표 (D-C · RX-6 74쪽 '차량과 보행자에 대한 평균지체의 최소화')]",
        f"  ★ 주 지표 1 · 차량당 평균 지체 (timeLoss+departDelay) : {vd}",
        f"  ★ 주 지표 2 · 보행자당 평균 대기 (첫 횡단 전)          : {pm}",
        *ref_lines,
        "-" * 86,
        "  [보조 지표 · 차량 효율 및 접근로별 분해]",
        f"  - 평균 통행시간 (ATT)     : {att}  |  AQL: {m['aql']:.2f}대  |  1시간 처리량: {m['throughput']:,}대/시",
        f"  - 접근로별 지체 [N/E/S/W] : N {m.get('delay_N')}s / E {m.get('delay_E')}s / S {m.get('delay_S')}s / W {m.get('delay_W')}s",
        f"  - 접근로별 속도 [N/E/S/W] : 평균 {m['spd_mean']:.2f} km/h  (N {m['spd_N']} / E {m['spd_E']} / S {m['spd_S']} / W {m['spd_W']})",
        f"  - 대기열 후미 P95 거리(m) : N {m['qtail_p95_N']}m / E {m['qtail_p95_E']}m / S {m['qtail_p95_S']}m / W {m['qtail_p95_W']}m",
        f"  - 평균 정지 대기 / 횟수   : {m['stop_wait_s']}초/대  /  {m['stop_count']}회/대",
        "-" * 86,
        "  [보조 지표 · 보행자 & 안전·재현 유효성 점검]",
        f"  - 보행 P95 / 최장 / >60초 : P95 {p95}  |  최장 {pmax}  |  60초초과 {m['ped_over60_pct']}%  |  미횡단 {m['uncrossed_p']}명",
        f"  - 미도착 / 미진입 / 전환  : 미도착 {m['unfinished_v']}대  |  미진입 {m['pending_v']}대  |  전환 {m['switches']}회/시",
        f"  - 충돌 / 텔레포트         : 충돌 {m['collisions']}건  |  텔레포트 {m['teleports']}건",
        f"  - 동일 수요 해시(SHA-256) : {m['demand_sha256']}",
        "=" * 86,
    ]
    return "\n".join(lines)


def cmd_view(args):
    manifest_p = OUT_DIR / "models/training_manifest.json"
    if args.model is not None:
        mpath = args.model
    elif manifest_p.is_file():
        mf = json.loads(manifest_p.read_text(encoding="utf-8"))
        mpath = Path(mf["best_field_d3qn"][args.period])
    else:
        mpath = OUT_DIR / f"models/{args.period}_field_d3qn_s42/model.pt"

    agent, meta = FieldAgent.load(mpath)
    rates = list(fn.FIELD_DEMAND_NESW[args.period])
    if args.demand_mult != 1.0:
        rates = [int(round(r * args.demand_mult)) for r in rates]
    label = f"{args.period.upper()} 실제 4현시 ({sum(rates):,}대/시, 수요 {args.demand_mult}x, 보행 {args.ped_mult}x)"
    work_dir = OUT_DIR / f"gui_{args.period}"
    print(f"\n[SUMO-GUI 실행] {label} | {meta['model_id']}", flush=True)
    print("  ※ 평가 1시간 + 전 차량 정리 완료 즉시 D-C 전체 평가 지표 성적표가 출력·저장됩니다.", flush=True)
    print("  ※ GUI 상단 Delay를 0으로 줄이면 빠르게 완주해 성적표를 바로 확인할 수 있습니다.", flush=True)

    m = fe.run_field_episode(
        args.period, args.seed, "agent", agent=agent,
        warmup=args.warmup, duration=args.duration, drain=2400,
        decision_s=DECISION_S, max_green_mult=MAX_GREEN_MULT,
        rates_override=rates, ped_mult=args.ped_mult,
        gui=(not args.headless), work_dir=work_dir,
    )
    card = format_dc_scorecard(m, label, args.period, meta, args.warmup, args.duration)
    print("\n" + card, flush=True)
    (work_dir / "last_run_report.txt").write_text(card + "\n", encoding="utf-8")
    (work_dir / "last_run_metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[자동 저장] {work_dir / 'last_run_report.txt'}", flush=True)


def cmd_menu(args):
    dash = OUT_DIR / "evaluation/dashboard.html"
    while True:
        os.system("cls" if os.name == "nt" else "clear")
        print("=" * 86)
        print("  어린이대공원역 사거리 · 실제 C-ITS 4현시 Field-D3QN 최고성능 실행 메뉴")
        print("  (북→남→동→서 동시보행 · 서울시 MAP 차로 · 35D 일관상태 · D-B 지체율 보상 · 5초 주기)")
        print("=" * 86)
        print()
        print("  [1] SUMO GUI — 출근 08-09시 (3,400대/시 · 보행 480명 양방향 · Field-D3QN)")
        print("  [2] SUMO GUI — 퇴근 18-19시 (3,320대/시 · 보행 480명 양방향 · Field-D3QN)")
        print("  [3] SUMO GUI — 새벽 01-02시 (2,360대/시 · 보행 24명 양방향  · Field-D3QN)")
        print("  [4] SUMO GUI — 퇴근 강건성 테스트 (수요 1.2배 = 3,984대/시)")
        print("  [5] SUMO GUI — 퇴근 보행 폭증 테스트 (보행 2.0배 = 960명/시)")
        print("  [6] 성능 비교 HTML 대시보드 & 95% CI 그래프 열기")
        print("  [7] 미사용 시험 시드 5개(8101–8105) + D-9/D-10 강건성 전체 재평가")
        print("  [8] 36개 시간대별 전용 모델 처음부터 재학습 + 전체 평가")
        print("  [Q] 종료")
        print()
        print("  ※ 전 차량 정리 완료 시 주 지표(차량당 평균지체·보행당 평균대기)와 모든 보조 지표가")
        print("     자동 출력되고 txt/json으로 저장됩니다. (GUI 상단 Delay=0 시 즉시 완주)")
        print()
        try:
            sel = input("원하는 메뉴 번호 입력 후 Enter [1-8, Q]: ").strip().lower()
        except EOFError:
            break
        if sel in ("q", "0", "exit"):
            break
        elif sel in ("1", "2", "3", "4", "5"):
            cfg = {
                "1": ("am", 1.0, 1.0),
                "2": ("pm", 1.0, 1.0),
                "3": ("night", 1.0, 1.0),
                "4": ("pm", 1.2, 1.0),
                "5": ("pm", 1.0, 2.0),
            }[sel]
            v_args = argparse.Namespace(
                model=None, period=cfg[0], demand_mult=cfg[1], ped_mult=cfg[2],
                seed=8101, warmup=60, duration=3600, headless=False,
            )
            try:
                cmd_view(v_args)
            except Exception as exc:
                print(f"\n[오류] SUMO-GUI 실행 실패: {exc}")
            try:
                input("\n메뉴로 돌아가려면 Enter를 누르세요...")
            except EOFError:
                break
        elif sel == "6":
            if dash.is_file():
                os.startfile(str(dash))
                print(f"\n브라우저에서 대시보드를 열었습니다: {dash}")
            else:
                print("\n대시보드 파일이 없어 먼저 [7] 평가를 실행해 주세요.")
            try:
                input("\n메뉴로 돌아가려면 Enter를 누르세요...")
            except EOFError:
                break
        elif sel == "7":
            cmd_eval(argparse.Namespace(workers=6))
            if dash.is_file():
                os.startfile(str(dash))
            try:
                input("\n완료! 메뉴로 돌아가려면 Enter를 누르세요...")
            except EOFError:
                break
        elif sel == "8":
            cmd_train(argparse.Namespace(episodes=36, workers=6))
            cmd_eval(argparse.Namespace(workers=6))
            if dash.is_file():
                os.startfile(str(dash))
            try:
                input("\n완료! 메뉴로 돌아가려면 Enter를 누르세요...")
            except EOFError:
                break
        else:
            print("1~8 또는 Q를 입력해 주세요.")
            time.sleep(1.0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("menu")

    tr = sub.add_parser("train")
    tr.add_argument("--episodes", type=int, default=36)
    tr.add_argument("--workers", type=int, default=6)

    ev = sub.add_parser("eval")
    ev.add_argument("--workers", type=int, default=6)

    vw = sub.add_parser("view")
    vw.add_argument("--model", type=Path, default=None)
    vw.add_argument("--period", choices=("am", "pm", "night"), default="am")
    vw.add_argument("--demand-mult", type=float, default=1.0)
    vw.add_argument("--ped-mult", type=float, default=1.0)
    vw.add_argument("--seed", type=int, default=8101)
    vw.add_argument("--warmup", type=int, default=60)
    vw.add_argument("--duration", type=int, default=3600)
    vw.add_argument("--headless", action="store_true")

    al = sub.add_parser("all")
    al.add_argument("--episodes", type=int, default=36)
    al.add_argument("--workers", type=int, default=6)

    args = p.parse_args()
    if args.cmd == "menu":
        cmd_menu(args)
    elif args.cmd == "train":
        cmd_train(args)
    elif args.cmd == "eval":
        cmd_eval(args)
    elif args.cmd == "view":
        cmd_view(args)
    elif args.cmd == "all":
        cmd_train(args)
        cmd_eval(args)


if __name__ == "__main__":
    main()

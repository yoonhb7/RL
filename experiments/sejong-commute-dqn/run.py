"""Train, evaluate and replay DQN variants at the same SUMO intersection."""

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import csv
import hashlib
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from statistics import mean

from environment import OBS_SIZE, PED_WEIGHT, LONG_WEIGHT, WAIT_THRESHOLD, episode, np
from scenario import (ROOT, NET, ARMS, TEST_LEVELS, TRAIN_LEVELS, PERIODS, SITE_PERIODS, PATTERNS, RATES,
                      DECISION, MIN_GREEN, MAX_GREEN, FIXED, YELLOW, ALL_RED, PED_RATE, build, topis)

ALGORITHMS = ("dqn", "double", "dueling")
REWARDS = ("A", "B")
BASELINES = ("fixed", "rule")
WARMUP, DURATION, DRAIN = 300, 3600, 2400
TRAIN_SEEDS = (42, 43, 44)
DEMAND_SEEDS = (1001, 1002)


def load_learning():
    source = ROOT.parent.parent / "src"
    if not (source / "traffic_rl/dqn.py").is_file():
        source = ROOT.parent / "sejong-traffic-rl/src"
    sys.path.insert(0, str(source))
    import torch
    from traffic_rl.dqn import DQNAgent

    class DuelingNetwork(torch.nn.Module):
        def __init__(self):
            super().__init__()
            layers = torch.nn
            self.backbone = layers.Sequential(layers.Linear(OBS_SIZE, 128), layers.ReLU(),
                                              layers.Linear(128, 128), layers.ReLU())
            self.value = layers.Linear(128, 1)
            self.advantage = layers.Linear(128, 2)

        def forward(self, obs):
            features = self.backbone(obs)
            adv = self.advantage(features)
            return self.value(features) + (adv - adv.mean(dim=1, keepdim=True))

    return torch, DQNAgent, DuelingNetwork


def agent_for(algorithm, seed):
    torch, Agent, Dueling = load_learning()
    agent = Agent(OBS_SIZE, 2, seed, double=(algorithm == "double"))
    if algorithm == "dueling":
        agent.online = Dueling()
        agent.target = copy.deepcopy(agent.online).eval()
        agent.optimizer = torch.optim.Adam(agent.online.parameters(), lr=1e-3)
    # Existing learner consumes random-access samples and explicit next-action masks.
    agent.memory = deque(maxlen=20_000)
    return agent


def schema():
    return dict(version=1, net_sha256=hashlib.sha256(NET.read_bytes()).hexdigest(),
                obs=OBS_SIZE, obs_layout="phase-group vehicles, crossing ages and counts, signal timers",
                decision=DECISION, minimum=MIN_GREEN, maximum=MAX_GREEN,
                yellow=YELLOW, all_red=ALL_RED, ped_weight=PED_WEIGHT, long_weight=LONG_WEIGHT,
                wait_threshold=WAIT_THRESHOLD)


def train(folder, algorithm, reward, seed, episodes, warmup, duration):
    agent = agent_for(algorithm, seed)
    combinations = list(itertools.product(PERIODS, TRAIN_LEVELS, PATTERNS))
    random.Random(seed + 731).shuffle(combinations)
    total_decisions = episodes * (duration // DECISION)
    steps = 0
    rows = []
    for k in range(episodes):
        period, level, pattern = combinations[k % len(combinations)]
        demand_seed = 100_000 + seed * 1000 + k
        gain = 0.0
        losses = []
        with episode(folder / "work", period, level, pattern, demand_seed, warmup, duration, algorithm) as env:
            prepare(env)
            while env.time < env.end:
                state, mask = env.observations(), env.mask()
                epsilon = max(0.05, 1.0 - 0.95 * steps / max(1, total_decisions * 0.7))
                action = agent.act(state, mask, epsilon)
                signal = env.step(action, reward, env.end)
                agent.memory.append((state, action, signal, env.observations(), env.time == env.end, env.mask()))
                steps += 1
                gain += signal
                if len(agent.memory) >= 256 and steps % 4 == 0:
                    losses.append(agent.learn(gamma=0.99))
        rows.append(dict(episode=k + 1, period=period, level=level, pattern=pattern,
                         demand_seed=demand_seed, total_decisions=steps, updates=agent.updates,
                         total_reward=gain, loss=float(np.mean(losses)) if losses else None))
        if (k + 1) % 6 == 0:
            print(f"{algorithm} {reward} seed {seed}: {k+1}/{episodes} episodes", flush=True)
    metadata = dict(algorithm=algorithm, reward=reward, seed=seed, episodes=episodes,
                    updates=agent.updates, steps=steps, duration=duration, warmup=warmup)
    agent.save(folder / "model.pt", schema(), metadata)
    write_csv(folder / "training.csv", rows)
    agent.online.eval()
    return agent


def load_agent(path):
    torch, _, _ = load_learning()
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint["schema"] != schema():
        raise ValueError("Checkpoint does not match this network and configuration")
    metadata = checkpoint["metadata"]
    agent = agent_for(metadata["algorithm"], metadata["seed"])
    agent.online.load_state_dict(checkpoint["state_dict"])
    agent.online.eval()
    return agent, metadata


def prepare(env):
    """Identical fixed-time warm-up for every policy."""
    original = env.fixed
    env.fixed = True
    while env.time < env.warmup:
        env.step(0, "A", env.warmup)
    env.fixed = original


def evaluate(folder, policy, reward, train_seed, case, warmup, duration, agent=None,
             gui=False, trace=None, tripinfo=None):
    period, volume, pattern, demand_seed, scope = case
    started = time.monotonic()
    with episode(folder, period, volume, pattern, demand_seed, warmup, duration, policy, gui, trace,
                 tripinfo) as env:
        prepare(env)
        limit = env.end + DRAIN
        while env.time < limit:
            if policy == "fixed":
                action = 0
            elif policy == "rule":
                action = env.rule()
            else:
                action = agent.act(env.observations(), env.mask())
            env.step(action, reward, limit)
            if (env.time >= env.end and len(env.arrival) == len(env.vehicle_plan)
                    and len(env.arrived_people) == len(env.person_plan)):
                break
        metrics = env.metrics()
        if tripinfo is not None:
            scheduled = {vehicle for vehicle, depart in env.vehicle_plan.items()
                         if warmup <= depart < env.end}
            waits = [env.ped_wait[person] for person, depart in env.person_plan.items()
                     if warmup <= depart < env.end and person in env.ped_wait]
            metrics["ped_max_s"] = max(waits) if waits and not metrics["uncrossed_p"] else None
    if tripinfo is not None:
        trips = [trip for trip in ET.parse(tripinfo).iter("tripinfo")
                 if trip.get("id") in scheduled and float(trip.get("arrival")) >= 0]
        if len(trips) != metrics["vehicles"] - metrics["unfinished_v"]:
            raise ValueError(f"TripInfo and simulated arrivals disagree in {folder}")
        complete = bool(trips) and not metrics["unfinished_v"]
        metrics["stop_wait_s"] = mean(float(t.get("waitingTime")) for t in trips) if complete else None
        metrics["stop_count"] = mean(int(t.get("waitingCount")) for t in trips) if complete else None
    return dict(policy=policy, reward=reward, tr_seed=train_seed, period=period, volume=volume,
                pattern=pattern, demand_seed=demand_seed, scope=scope,
                runtime_s=round(time.monotonic() - started, 2), **metrics)


def cases(seeds, stress):
    for period, volume, pattern, seed in itertools.product(PERIODS, TEST_LEVELS, PATTERNS, seeds):
        yield period, volume, pattern, seed, "held-out" if volume not in TRAIN_LEVELS else "in-range"
    if stress:
        for period, seed in itertools.product(PERIODS, seeds):
            yield period, sum(RATES[period]), "burst", seed, "site-estimate"


def job(task):
    folder, policy, reward, seed, episodes, warmup, duration, eval_cases = task
    agent = train(folder, policy, reward, seed, episodes, warmup, duration) if policy in ALGORITHMS else None
    rows = []
    for case in eval_cases:
        rows.append(evaluate(folder / "work", policy, reward, seed, case, warmup, duration, agent))
    write_csv(folder / "evaluation.csv", rows)
    return rows


def worker_task(path):
    task = json.loads(path.read_text(encoding="utf-8"))
    task[0] = Path(task[0])
    job(task)


def launch_job(task):
    folder = task[0]
    folder.mkdir(parents=True, exist_ok=True)
    request = folder / "task.json"
    request.write_text(json.dumps([str(folder), *task[1:]], indent=2), encoding="utf-8")
    with (folder / "run.log").open("wb") as log:
        subprocess.run([sys.executable, "-u", str(ROOT / "run.py"), "worker", str(request)],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    with (folder / "evaluation.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_benchmark(args):
    for seeds in (args.train_seeds, args.demand_seeds):
        if len(seeds) != len(set(seeds)) or any(seed < 0 for seed in seeds):
            raise ValueError("Training and evaluation seed lists must each contain unique nonnegative seeds")
    out = args.out.resolve()
    if (out / "config.json").exists():
        raise FileExistsError(f"Choose an unused results directory: {out}")
    if not NET.is_file():
        build()
    out.mkdir(parents=True, exist_ok=True)
    eval_cases = tuple(cases(args.demand_seeds, args.site_stress))
    config = dict(episodes=args.episodes, warmup_s=args.warmup, horizon_s=args.duration,
                  train_seeds=args.train_seeds, evaluation_seeds=args.demand_seeds,
                  training_levels=TRAIN_LEVELS, evaluation_levels=TEST_LEVELS, ped_per_hour=PED_RATE,
                  stress_enabled=args.site_stress, simulation_binary=topis.binary("sumo"), schema=schema())
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    tasks = [
        (out / f"{model}-{r}-{s}", model, r, s, args.episodes, args.warmup, args.duration, eval_cases)
        for model, r, s in itertools.product(ALGORITHMS, REWARDS, args.train_seeds)
    ]
    for model, period in itertools.product(BASELINES, PERIODS):
        tasks.append((out / f"{model}-{period}", model, "-", None, 0, args.warmup, args.duration,
                      [case for case in eval_cases if case[0] == period]))
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as parallel:
        # Put the baseline jobs first so their results are available during training.
        pending = {parallel.submit(launch_job, task): task[0].name for task in [*tasks[-4:], *tasks[:-4]]}
        for future in as_completed(pending):
            result = future.result()
            rows.extend(result)
            print(f"Finished {pending[future]}: {len(result)} evaluations", flush=True)
    rows.sort(key=lambda r: (r["policy"], r["reward"], int(r["tr_seed"] or -1),
                             r["period"], int(r["volume"]), r["pattern"], int(r["demand_seed"])))
    write_csv(out / "evaluation.csv", rows)
    print(f"{len(rows)} evaluations in {out}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    worker = sub.add_parser("worker", help=argparse.SUPPRESS)
    worker.add_argument("task", type=Path)
    rule = sub.add_parser("rule", help="Re-evaluate the actuated comparator on a benchmark's cases")
    rule.add_argument("--study", type=Path, required=True)
    rule.add_argument("--out", type=Path, required=True)
    b = sub.add_parser("benchmark")
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--episodes", type=int, default=24)
    b.add_argument("--train-seeds", type=int, nargs="+", default=TRAIN_SEEDS)
    b.add_argument("--demand-seeds", type=int, nargs="+", default=DEMAND_SEEDS)
    b.add_argument("--warmup", type=int, default=WARMUP)
    b.add_argument("--duration", type=int, default=DURATION)
    b.add_argument("--workers", type=int, default=6)
    b.add_argument("--site-stress", action="store_true")
    v = sub.add_parser("view")
    v.add_argument("--out", type=Path, default=ROOT / "results/replay")
    v.add_argument("--policy", choices=BASELINES, default="rule")
    v.add_argument("--model", type=Path)
    v.add_argument("--period", choices=SITE_PERIODS, default="pm")
    v.add_argument("--volume", type=int)
    v.add_argument("--pattern", choices=PATTERNS)
    v.add_argument("--seed", type=int, default=1001)
    v.add_argument("--warmup", type=int, default=0)
    v.add_argument("--duration", type=int, default=900)
    args = p.parse_args()
    if args.command == "build":
        build()
        print(NET)
    elif args.command == "worker":
        worker_task(args.task)
    elif args.command == "rule":
        settings = json.loads((args.study / "config.json").read_text(encoding="utf-8"))
        stress = settings["stress_enabled"]
        warmup, duration = settings["warmup_s"], settings["horizon_s"]
        eval_cases = tuple(cases(settings["evaluation_seeds"], stress))
        tasks = [(args.out.resolve() / period, "rule", "-", None, 0, warmup, duration,
                  [case for case in eval_cases if case[0] == period]) for period in PERIODS]
        with ThreadPoolExecutor(max_workers=2) as parallel:
            rows = list(itertools.chain.from_iterable(parallel.map(launch_job, tasks)))
        write_csv(args.out / "evaluation.csv", rows)
    elif args.command == "benchmark":
        if args.episodes < 1 or args.warmup < 0 or args.duration < DECISION or args.workers < 1:
            p.error("Use positive episodes, duration, workers and nonnegative warmup")
        run_benchmark(args)
    else:
        policy, reward, seed, agent = args.policy, "-", None, None
        if args.period not in RATES:
            p.error("The selected time period is missing its fitted demand file")
        if args.model:
            agent, metadata = load_agent(args.model)
            policy, reward, seed = (metadata[k] for k in ("algorithm", "reward", "seed"))
        if args.period == "night":
            default_volume, default_pattern = sum(RATES["night"]), "even"
        else:
            default_volume, default_pattern = 2700, "burst"
        case = (args.period, args.volume if args.volume is not None else default_volume,
                args.pattern or default_pattern, args.seed, "replay")
        print(evaluate(args.out.resolve(), policy, reward, seed, case,
                       args.warmup, args.duration, agent, gui=True))


if __name__ == "__main__":
    main()

"""Train, evaluate and replay DQN variants at the same SUMO intersection."""

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import csv
import hashlib
import itertools
import math
import json
from pathlib import Path
import random
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from statistics import mean

from environment import OBS_SIZE, PED_WEIGHT, LONG_WEIGHT, WAIT_THRESHOLD, episode, np
from field_signal import ENTRY_MODES, link_passages
from scenario import field_rates
from scenario import (ROOT, NET, ARMS, TEST_LEVELS, TRAIN_LEVELS, PERIODS, SITE_PERIODS, PATTERNS, RATES,
                      DECISION, MIN_GREEN, MAX_GREEN, FIXED, YELLOW, ALL_RED, PED_RATE, build, topis)

ALGORITHMS = ("dqn", "double", "dueling")
REWARDS = ("A", "B")
BASELINES = ("fixed", "rule")
WARMUP, DURATION, DRAIN = 300, 3600, 2400
TRAIN_SEEDS = (42, 43, 44)
DEMAND_SEEDS = (1001, 1002)
STUDY = ROOT / "results/commute-cits-202610"
ALL_TRAIN_CASES = tuple(itertools.product(PERIODS, TRAIN_LEVELS, PATTERNS))
DEMAND_TRAIN_CASES = tuple(("am", level, "even") for level in TRAIN_LEVELS)


def load_learning(obs_size=OBS_SIZE):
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
            self.backbone = layers.Sequential(layers.Linear(obs_size, 128), layers.ReLU(),
                                              layers.Linear(128, 128), layers.ReLU())
            self.value = layers.Linear(128, 1)
            self.advantage = layers.Linear(128, 2)

        def forward(self, obs):
            features = self.backbone(obs)
            adv = self.advantage(features)
            return self.value(features) + (adv - adv.mean(dim=1, keepdim=True))

    return torch, DQNAgent, DuelingNetwork


def agent_for(algorithm, seed, obs_size=OBS_SIZE):
    torch, Agent, Dueling = load_learning(obs_size)
    agent = Agent(obs_size, 2, seed, double=(algorithm == "double"))
    if algorithm == "dueling":
        agent.online = Dueling()
        agent.target = copy.deepcopy(agent.online).eval()
        agent.optimizer = torch.optim.Adam(agent.online.parameters(), lr=1e-3)
    # Existing learner consumes random-access samples and explicit next-action masks.
    agent.memory = deque(maxlen=20_000)
    return agent


def schema():
    return dict(version=2, net_sha256=hashlib.sha256(NET.read_bytes()).hexdigest(),
                obs=OBS_SIZE, obs_layout="full approach general/shared and left-only lane counts, crossing ages and counts, signal timers",
                decision=DECISION, minimum=MIN_GREEN, maximum=MAX_GREEN,
                yellow=YELLOW, all_red=ALL_RED, ped_weight=PED_WEIGHT, long_weight=LONG_WEIGHT,
                wait_threshold=WAIT_THRESHOLD)


def train_demand_seed(seed, episode_index):
    return 100_000 + seed * 1000 + episode_index


def train(folder, algorithm, reward, seed, episodes, warmup, duration, training_cases=ALL_TRAIN_CASES,
          open_training=None, model_schema=None, exploration_episodes=None):
    model_schema = schema() if model_schema is None else model_schema
    agent = agent_for(algorithm, seed, model_schema["obs"])
    combinations = list(training_cases)
    random.Random(seed + 731).shuffle(combinations)
    exploration_episodes = episodes if exploration_episodes is None else exploration_episodes
    decision_seconds = model_schema["decision"]
    steps_per_episode = math.ceil(duration / decision_seconds)
    total_decisions = exploration_episodes * steps_per_episode
    learning_start = 256 * DECISION // decision_seconds
    learning_every = 4 * DECISION // decision_seconds
    gamma = 0.99 ** (decision_seconds / DECISION)
    truncate = model_schema.get("bootstrap_at_time_limit", False)
    agent.memory = deque(maxlen=20_000 * DECISION // decision_seconds)
    steps = 0
    rows = []
    for k in range(episodes):
        period, level, pattern = combinations[k % len(combinations)]
        demand_seed = train_demand_seed(seed, k)
        gain = 0.0
        losses = []
        context = (open_training(period, demand_seed) if open_training is not None else
                   episode(folder / "work", period, level, pattern, demand_seed, warmup, duration, algorithm))
        with context as env:
            prepare(env)
            while env.time < env.end:
                state, mask = env.observations(), env.mask()
                epsilon = max(0.05, 1.0 - 0.95 * steps / max(1, total_decisions * 0.7))
                action = agent.act(state, mask, epsilon)
                signal = env.step(action, reward, env.end)
                terminal = env.time == env.end and not truncate
                agent.memory.append((state, action, signal, env.observations(), terminal, env.mask()))
                steps += 1
                gain += signal
                if len(agent.memory) >= learning_start and steps % learning_every == 0:
                    losses.append(agent.learn(gamma=gamma))
        rows.append(dict(episode=k + 1, period=period, level=level, pattern=pattern,
                         demand_seed=demand_seed, total_decisions=steps, updates=agent.updates,
                         total_reward=gain, loss=float(np.mean(losses)) if losses else None))
        if (k + 1) % 6 == 0:
            print(f"{algorithm} {reward} seed {seed}: {k+1}/{episodes} episodes", flush=True)
    metadata = dict(algorithm=algorithm, reward=reward, seed=seed, episodes=episodes,
                    updates=agent.updates, steps=steps, duration=duration, warmup=warmup,
                    exploration_episodes=exploration_episodes, gamma=gamma, decision_seconds=decision_seconds,
                    replay_capacity=agent.memory.maxlen, learning_start=learning_start, learning_every=learning_every)
    agent.save(folder / "model.pt", model_schema, metadata)
    write_csv(folder / "training.csv", rows)
    agent.online.eval()
    return agent


def load_agent(path, model_schema=None):
    model_schema = schema() if model_schema is None else model_schema
    torch, _, _ = load_learning()
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint["schema"] != model_schema:
        raise ValueError("Checkpoint does not match the active network and observations. "
                         "Train a new checkpoint on this network with run.py benchmark.")
    metadata = checkpoint["metadata"]
    agent = agent_for(metadata["algorithm"], metadata["seed"], model_schema["obs"])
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
             gui=False, trace=None, tripinfo=None, ped_entry="protected", direction_rates=None):
    period, volume, pattern, demand_seed, scope = case
    started = time.monotonic()
    speed_sum = dict.fromkeys(ARMS, 0.0)
    vehicle_seconds = dict.fromkeys(ARMS, 0)

    def record_step(env):
        if env.warmup < env.time <= env.end:
            for arm, edges in env.layout["approach_edges"].items():
                for edge in edges:
                    count = env.c.edge.getLastStepVehicleNumber(edge)
                    if count:
                        speed_sum[arm] += count * env.c.edge.getLastStepMeanSpeed(edge)
                        vehicle_seconds[arm] += count
        if trace is not None:
            trace(env)

    with episode(folder, period, volume, pattern, demand_seed, warmup, duration, policy, gui, record_step,
                 tripinfo, ped_entry, direction_rates) as env:
        prepare(env)
        limit = env.end + DRAIN
        while env.time < limit:
            if policy in ("fixed", "site-fixed"):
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
    if policy == "site-fixed":
        metrics.update(link_passages(folder, tripinfo or folder / "link_trips.xml", warmup, warmup+duration))
        metrics["ped_entry"] = ped_entry
        log = folder / "sumo-warnings.log"
        metrics["pedestrian_overlap_warnings"] = 0
        if log.exists():
            with log.open(encoding="utf-8", errors="replace") as warnings:
                metrics["pedestrian_overlap_warnings"] = sum(
                    "Collision of person" in line and "and person" in line for line in warnings
                )
        metrics["junction_collisions"] = len(ET.parse(folder / "collisions.xml").findall("collision"))
    for arm, seconds in vehicle_seconds.items():
        metrics[f"{arm}_speed_kmh"] = 3.6 * speed_sum[arm] / seconds if seconds else None
    digest = hashlib.sha256((folder / "demand.rou.xml").read_bytes()).hexdigest()
    return dict(policy=policy, reward=reward, tr_seed=train_seed, period=period, volume=volume,
                pattern=pattern, demand_seed=demand_seed, scope=scope,
                demand_sha256=digest, runtime_s=round(time.monotonic() - started, 2), **metrics)


def cases(seeds, stress, demand_only=False):
    if demand_only:
        for (period, volume, pattern), seed in itertools.product(DEMAND_TRAIN_CASES, seeds):
            yield period, volume, pattern, seed, "in-range"
        return
    for period, volume, pattern, seed in itertools.product(PERIODS, TEST_LEVELS, PATTERNS, seeds):
        yield period, volume, pattern, seed, "held-out" if volume not in TRAIN_LEVELS else "in-range"
    if stress:
        for period, seed in itertools.product(PERIODS, seeds):
            yield period, sum(RATES[period]), "burst", seed, "site-estimate"


def job(folder, policy, reward, seed, episodes, warmup, duration, eval_cases, training_cases=ALL_TRAIN_CASES):
    agent = None
    if policy in ALGORITHMS:
        agent = train(folder, policy, reward, seed, episodes, warmup, duration, training_cases)
    rows = []
    for case in eval_cases:
        rows.append(evaluate(folder / "work", policy, reward, seed, case, warmup, duration, agent))
    write_csv(folder / "evaluation.csv", rows)
    return rows


def worker_task(path):
    task = json.loads(path.read_text(encoding="utf-8"))
    task[0] = Path(task[0])
    job(*task)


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
    for seed in args.train_seeds:
        used = range(train_demand_seed(seed, 0), train_demand_seed(seed, args.episodes))
        if any(demand_seed in used for demand_seed in args.demand_seeds):
            raise ValueError("An evaluation demand seed was also used to generate training demand")
    out = args.out.resolve()
    if (out / "config.json").exists():
        raise FileExistsError(f"Choose an unused results directory: {out}")
    if not NET.is_file():
        build()
    out.mkdir(parents=True, exist_ok=True)
    training_cases = DEMAND_TRAIN_CASES if args.demand_only else ALL_TRAIN_CASES
    rewards = ("A",) if args.demand_only else REWARDS
    eval_cases = tuple(cases(args.demand_seeds, args.site_stress, args.demand_only))
    periods = tuple(dict.fromkeys(case[0] for case in eval_cases))
    config = dict(episodes=args.episodes, warmup_s=args.warmup, horizon_s=args.duration,
                  train_seeds=args.train_seeds, evaluation_seeds=args.demand_seeds,
                  training_levels=TRAIN_LEVELS, evaluation_levels=TRAIN_LEVELS if args.demand_only else TEST_LEVELS,
                  training_cases=training_cases, rewards=rewards, demand_only=args.demand_only,
                  direction_weights={p: RATES[p] for p in periods}, ped_per_hour=PED_RATE,
                  stress_enabled=args.site_stress, simulation_binary=topis.binary("sumo"), schema=schema())
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    tasks = []
    for model, period in itertools.product(BASELINES, periods):
        tasks.append((out / f"{model}-{period}", model, "-", None, 0, args.warmup, args.duration,
                      [case for case in eval_cases if case[0] == period]))
    for model, reward, seed in itertools.product(ALGORITHMS, rewards, args.train_seeds):
        tasks.append((out / f"{model}-{reward}-{seed}", model, reward, seed, args.episodes,
                      args.warmup, args.duration, eval_cases, training_cases))
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as parallel:
        # Put the baseline jobs first so their results are available during training.
        pending = {parallel.submit(launch_job, task): task[0].name for task in tasks}
        for future in as_completed(pending):
            result = future.result()
            rows.extend(result)
            print(f"Finished {pending[future]}: {len(result)} evaluations", flush=True)
    hashes = {}
    for row in rows:
        key = (row["period"], row["volume"], row["pattern"], row["demand_seed"])
        if hashes.setdefault(key, row["demand_sha256"]) != row["demand_sha256"]:
            raise ValueError(f"Policies received different demand files for {key}")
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
    profiles = b.add_mutually_exclusive_group()
    b.add_argument("--decision-seconds", type=int, choices=(5, 10))
    b.add_argument("--max-green-factor", type=float, choices=(1.25, 1.5))
    profiles.add_argument("--field-v3", action="store_true", help="Reproduce the earlier four-stage controller")
    profiles.add_argument("--field-v5", action="store_true", help="Reproduce the earlier whole-approach observations")
    profiles.add_argument("--queue-tail-sensors", action="store_true", help="Extend the N/E/S E2 zones using the queue audit")
    profiles.add_argument("--legacy", action="store_true", help="Run the historical five-phase benchmark")
    profiles.add_argument("--site-stress", action="store_true")
    profiles.add_argument("--demand-only", action="store_true",
                          help="Compare vehicle volumes with AM direction weights, even pedestrian arrivals and reward A")
    v = sub.add_parser("view")
    v.add_argument("--out", type=Path, default=ROOT / "results/replay")
    view_profiles = v.add_mutually_exclusive_group()
    view_profiles.add_argument("--field-v3", action="store_true", help="Replay the earlier four-stage controller")
    view_profiles.add_argument("--field-v5", action="store_true", help="Replay the earlier whole-approach observations")
    view_profiles.add_argument("--queue-tail-sensors", action="store_true", help="Replay with the extended N/E/S E2 zones")
    view_profiles.add_argument("--legacy", action="store_true", help="Replay historical scenarios")
    v.add_argument("--am-west", type=int, choices=(560, 180), default=560)
    v.add_argument("--policy", choices=(*BASELINES, "site-fixed"), default="rule")
    v.add_argument("--demand-profile", choices=("original", "calibrated"))
    v.add_argument("--ped-entry", choices=ENTRY_MODES, default="protected")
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
        if settings.get("study") == "field-four-stage":
            from field_study import replay_rule
            return replay_rule(args, settings)
        if settings["schema"]["net_sha256"] != schema()["net_sha256"]:
            p.error("The study used a different network. Choose a study trained on the active network.")
        stress = settings["stress_enabled"]
        warmup, duration = settings["warmup_s"], settings["horizon_s"]
        eval_cases = tuple(cases(settings["evaluation_seeds"], stress, settings.get("demand_only", False)))
        periods = tuple(dict.fromkeys(case[0] for case in eval_cases))
        tasks = [(args.out.resolve() / period, "rule", "-", None, 0, warmup, duration,
                  [case for case in eval_cases if case[0] == period]) for period in periods]
        with ThreadPoolExecutor(max_workers=2) as parallel:
            rows = list(itertools.chain.from_iterable(parallel.map(launch_job, tasks)))
        write_csv(args.out / "evaluation.csv", rows)
    elif args.command == "benchmark":
        if args.episodes < 1 or args.warmup < 0 or args.duration < DECISION or args.workers < 1:
            p.error("Use positive episodes, duration, workers and nonnegative warmup")
        if args.legacy or args.site_stress or args.demand_only:
            run_benchmark(args)
        else:
            from field_study import benchmark
            benchmark(args)
    else:
        if not (args.legacy or args.volume is not None or args.pattern or args.demand_profile or args.ped_entry != "protected"):
            from field_study import view
            return view(args)
        policy, reward, seed, agent = args.policy, "-", None, None
        if args.period not in RATES:
            p.error("The selected time period is missing its fitted demand file")
        if args.model:
            agent, metadata = load_agent(args.model)
            policy, reward, seed = (metadata[k] for k in ("algorithm", "reward", "seed"))
        if args.demand_profile and policy != "site-fixed":
            p.error("--demand-profile applies to the site-fixed signal")
        rates = field_rates(args.period, args.demand_profile or "calibrated") if policy == "site-fixed" else None
        if args.period == "night":
            default_volume, default_pattern = sum(RATES["night"]), "even"
        else:
            default_volume, default_pattern = (sum(RATES[args.period]) if policy == "site-fixed" else 2700), "burst"
        if rates is not None:
            default_volume = sum(rates)
        case = (args.period, args.volume if args.volume is not None else default_volume,
                args.pattern or default_pattern, args.seed, "replay")
        print(evaluate(args.out.resolve(), policy, reward, seed, case,
                       args.warmup, args.duration, agent, gui=True, ped_entry=args.ped_entry, direction_rates=rates))


if __name__ == "__main__":
    main()

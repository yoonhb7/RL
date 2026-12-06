"""Compare an exact six-episode prefix of long training and replay reward components."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import field_study as field
from run import ALGORITHMS, load_agent, prepare, write_csv


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def prefix(task):
    study, out, policy, seed, cfg = task
    name = f"{policy}-{seed}"
    dest = out / name
    rows = field.run_policy((study / "inputs", dest, policy, seed, cfg))
    if read(dest / "training.csv") != read(study / name / "training.csv")[:cfg["episodes"]]:
        raise RuntimeError(f"Divergent training prefix for {name}")
    return rows


def returns(task):
    study, policy, seed, saved = task
    cfg = json.loads((study / "config.json").read_text())
    agent = None
    if policy in ALGORITHMS:
        agent, _ = load_agent(study / f"{policy}-{seed}" / "model.pt", cfg["schema"])
    results = []
    with TemporaryDirectory() as tmp:
        for row in saved:
            s = int(row["demand_seed"])
            with field.simulation(study / "inputs", row["case"], s, cfg["warmup_s"], cfg["horizon_s"],
                                  policy, Path(tmp)) as env:
                prepare(env)
                costs = [0, 0, 0]
                def trace(e):
                    costs[0] += sum(e.queues)
                    costs[1] += len(e.pending)
                    costs[2] += sum(map(len, e.ped_groups))
                env.trace = trace
                total = discounted = 0.
                eligible = switches = steps = 0
                first_choices = first_switches = capped_choices = 0
                previous_stage = None
                while env.time < env.end:
                    action = 0
                    if agent:
                        action = agent.act(env.observations(), env.mask())
                    elif policy == "rule":
                        action = env.rule()
                    if policy != "fixed":
                        if env.mask()[1]:
                            eligible += 1
                            stage = env.interval.arm, env.time - env.elapsed
                            if stage != previous_stage:
                                first_choices += 1
                                first_switches += action
                                previous_stage = stage
                            capped_choices += int(env.elapsed >= field.MAX_GREEN)
                    switches += action
                    reward = env.step(action, "A", env.end)
                    total += reward
                    discounted += .99 ** steps * reward
                    steps += 1
                np.testing.assert_allclose(total, -(costs[0] + costs[1] + 2*costs[2]) / 100)
                np.testing.assert_allclose(costs[0] / cfg["horizon_s"], float(row["aql"]))
                assert (eligible, switches) == (int(row["eligible_decisions"]), int(row["requested_advances"]))
                results.append(dict(episodes=cfg["episodes"], policy=policy, tr_seed=seed, case=row["case"],
                                    demand_seed=s, sum_A=total, discounted_A=discounted,
                                    first_choices=first_choices, first_switches=first_switches,
                                    choices_at_cap=capped_choices, vehicle_stop_seconds=costs[0], pending_seconds=costs[1], ped_wait_seconds=costs[2]))
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--short", required=True, type=Path)
    p.add_argument("--long", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=9)
    p.add_argument("--returns-only", action="store_true", help="Replay existing weights without retraining prefixes")
    args = p.parse_args()
    short, study, out = [v.resolve() for v in (args.short, args.long, args.out)]
    out.mkdir(parents=True, exist_ok=False)
    cfg = json.loads((study / "config.json").read_text())
    cfg["exploration_episodes"], cfg["episodes"] = cfg["episodes"], 6
    (out / "config.json").write_text(json.dumps(cfg, indent=2))
    tasks = [(study, out, p, s, cfg) for p in ALGORITHMS for s in cfg["train_seeds"]]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = [] if args.returns_only else [pool.submit(prefix, t) for t in tasks]
        replay = []
        for folder in (short, study):
            saved = read(folder / "evaluation.csv")
            for pol, s in sorted({(r["policy"], r["tr_seed"]) for r in saved}):
                if not s and folder == short:
                    continue
                group = [r for r in saved if (r["policy"], r["tr_seed"]) == (pol, s)]
                replay.append((folder, pol, int(s) if s else None, group))
        all_returns = [r for group in pool.map(returns, replay) for r in group]
        rows = [r for job in jobs for r in job.result()]
    if rows:
        write_csv(out / "prefix_evaluation.csv", rows)
    write_csv(out / "episode_returns.csv", all_returns)


if __name__ == "__main__":
    main()

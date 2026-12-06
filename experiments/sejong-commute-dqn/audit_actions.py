"""Check reward sensitivity and counterfactual actions on the existing four-stage benchmark."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import environment
import field_study as field
from run import ALGORITHMS, agent_for, load_agent, prepare, write_csv


def reward_job(task):
    study, out, episodes, weight = task
    cfg = json.loads((study / "config.json").read_text())
    cfg.update(episodes=episodes, train_seeds=[42], schema={**cfg["schema"], "ped_weight": weight})
    dest = out / f"dqn-42-{episodes}ep-ped{weight}"
    with patch.object(environment, "PED_WEIGHT", weight):
        rows = field.run_policy((study / "inputs", dest, "dqn", 42, cfg))
    (dest / "config.json").write_text(json.dumps(cfg, indent=2))
    return [dict(episodes=episodes, pedestrian_weight=weight, **r) for r in rows]


def reference(task):
    study, old, out, case, seed = task
    folder = out / f"{case}-{seed}"
    def simulation(name):
        return field.simulation(study / "inputs", case, seed, 300, 3600, "rule", folder / name)
    rows, observations = [], []
    with simulation("reference") as env:
        prepare(env)
        while env.time < env.end:
            action = int(env.mask()[1])
            if action:
                rows.append(dict(case=case, seed=seed, time=env.time, arm=env.interval.arm,
                                 elapsed=env.elapsed))
                observations.append(env.observations().copy())
            env.step(action, "A", env.end)
    import torch
    x = torch.from_numpy(np.stack(observations))
    for model in ALGORITHMS:
        fresh = agent_for(model, 42, field.model_schema()["obs"])
        fitted, _ = load_agent(old / f"{model}-42" / "model.pt", field.model_schema())
        with torch.no_grad():
            for label, agent in [("initial", fresh), ("trained", fitted)]:
                q = agent.online(x).numpy()
                for row, score in zip(rows, q):
                    row[f"{model}_{label}_Qadvance_minus_Qhold"] = float(score[1] - score[0])
    # Select two decisions per arm per route, without looking at outcomes or Q.
    pivots = [next(i for i, r in enumerate(rows) if r["time"] >= start and r["arm"] == arm)
              for start in (1200, 2700) for arm in field.ORDER]
    results = []
    for i in pivots:
        row = rows[i]
        branches = []
        for first in (0, 1):
            with simulation("replay") as env:
                prepare(env)
                while env.time < row["time"]:
                    env.step(int(env.mask()[1]), "A", env.end)
                assert env.mask()[1] and env.interval.arm == row["arm"] and env.elapsed == row["elapsed"]
                np.testing.assert_array_equal(env.observations(), observations[i])
                cumulative = np.zeros(3)
                components = np.zeros(3)
                def trace(e):
                    components[:] += [sum(e.queues), len(e.pending), sum(map(len, e.ped_groups))]
                env.trace = trace
                series = {}
                for k in range(18):
                    components.fill(0)
                    action = first if k == 0 else int(env.mask()[1])
                    actual = env.step(action, "A", env.end)
                    np.testing.assert_allclose(actual, -components @ np.array([1., 1., 2.]) / 100)
                    cumulative += .99 ** k * components
                    if k + 1 in (1, 6, 18):
                        series[(k + 1) * 10] = cumulative.copy()
                branches.append(series)
        for seconds in (10, 60, 180):
            delta = branches[0][seconds] - branches[1][seconds]
            results.append(dict(case=case, seed=seed, pivot=row["time"], arm=row["arm"], horizon=seconds,
                                veh_stop_reduction=delta[0], pending_reduction=delta[1],
                                ped_wait_reduction=delta[2], gain_w0=sum(delta[:2]) / 100,
                                gain_w1=sum(delta) / 100, gain_w2=(sum(delta) + delta[2]) / 100))
    return rows, results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", required=True, type=Path)
    p.add_argument("--original", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=8)
    args = p.parse_args()
    study, old, out = [v.resolve() for v in (args.study, args.original, args.out)]
    out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        reward_jobs = [pool.submit(reward_job, (study, out, n, w)) for n, w in product((6, 48), (0, 1))]
        tasks = [(study, old, out, case, seed) for case, seed in product(field.CASES, (4101, 4102))]
        pairs = list(pool.map(reference, tasks))
        sensitivity = [row for job in reward_jobs for row in job.result()]
    write_csv(out / "eligible_q.csv", [row for qs, _ in pairs for row in qs])
    write_csv(out / "counterfactual.csv", [row for _, results in pairs for row in results])
    write_csv(out / "reward_sensitivity.csv", sensitivity)


if __name__ == "__main__":
    main()

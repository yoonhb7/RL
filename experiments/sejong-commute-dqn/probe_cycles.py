"""Diagnostic: cycle-by-cycle lengths of the round-3 models, actuated and fixed control.

Question (2026-12-06): does the DQN change its cycle with traffic, or run one long cycle?
Records every north-stage start during the measured hour. Diagnostic seed 8101 at demand
0.8, 1.0 and 1.2; nothing is trained or selected.
"""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, pstdev

from corridor_study import (ALGORITHMS, OPTIONS, CorridorEpisode, evaluate, load_weights, shared_route,
                            study_agent_for)


def _one(task):
    study, period, policy, tr_seed, seed, scale, options = task
    OPTIONS.update(options)
    starts = []
    original = CorridorEpisode.sample

    def sample(self, observation_counts=False):
        before = self.phase
        original(self, observation_counts)
        if self.phase == 0 and before != 0 and self.warmup < self.time <= self.end:
            starts.append(self.time)

    CorridorEpisode.sample = sample
    agent = None
    if policy in ALGORITHMS:
        agent = study_agent_for(policy, tr_seed)
        load_weights(agent, study / f"{period}-{policy}-{tr_seed}" / "model.pt")
    inputs = study / "inputs"
    route = shared_route(inputs, period, seed, scale)
    folder = study / "probe" / "cycles" / f"{period}-{policy}-{tr_seed or 'base'}-{scale:g}-{seed}"
    row = evaluate(inputs, period, seed, policy, agent, folder, route=route, keep=False)
    cycles = [b - a for a, b in zip(starts, starts[1:])]
    return dict(period=period, policy=policy, tr_seed=tr_seed or "", scale=scale, demand_seed=seed,
                cycles=len(cycles), cycle_mean=mean(cycles), cycle_sd=pstdev(cycles), cycle_min=min(cycles),
                cycle_max=max(cycles), delay_mean_s=row["delay_mean_s"], ped_mean_s=row["ped_mean_s"],
                lengths=" ".join(map(str, cycles)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    study = args.study.resolve()
    cfg = json.loads((study / "config.json").read_text())
    options = cfg["options"]
    tasks = [(study, p, b, None, 8101, x, options) for p in ("am", "pm", "night") for b in ("fixed", "rule")
             for x in (0.8, 1.0, 1.2)]
    tasks += [(study, p, a, tr, 8101, x, options) for p in ("am", "pm", "night") for a in ALGORITHMS
              for tr in cfg["train_seeds"] for x in (0.8, 1.0, 1.2)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(_one, tasks))
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "cycles.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "runs", flush=True)


if __name__ == "__main__":
    main()

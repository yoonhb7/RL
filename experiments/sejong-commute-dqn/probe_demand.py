"""Diagnostic: chosen models and baselines of a finished study under scaled demand (D-10 probe).

The models were trained on the calibrated demand (scale 1.0). This only evaluates them; it does
not train or select anything. Diagnostic seeds 8101-8105 were never used before (2026-12-06);
the test seeds 9101-9110 are not touched.
"""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from corridor_study import (ALGORITHMS, BASELINES, OPTIONS, evaluate, load_weights, shared_route,
                            study_agent_for, write_csv)

PROBE_SEEDS = tuple(range(8101, 8106))


def _one(task):
    inputs, out, period, policy, tr_seed, seed, scale, options = task
    OPTIONS.update(options)
    agent = None
    if policy in ALGORITHMS:
        agent = study_agent_for(policy, tr_seed)
        load_weights(agent, out / f"{period}-{policy}-{tr_seed}" / "model.pt")
    route = shared_route(inputs, period, seed, scale)
    folder = out / "probe" / f"x{scale:g}" / f"{period}-{policy}-{tr_seed or 'base'}-{seed}"
    row = evaluate(inputs, period, seed, policy, agent, folder, route=route, keep=False)
    return dict(algorithm=policy, tr_seed=tr_seed or "", scale=scale, **row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--scales", type=float, nargs="+", default=[0.8, 1.2])
    parser.add_argument("--periods", nargs="+", default=None)
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    out = args.study.resolve()
    cfg = json.loads((out / "config.json").read_text())
    options = cfg.get("options", {})
    OPTIONS.update(options)
    inputs = out / "inputs"
    periods = args.periods or list(cfg["rates_NESW"])
    for scale in args.scales:
        for period in periods:
            for s in PROBE_SEEDS:
                shared_route(inputs, period, s, scale)
    tasks = [(inputs, out, p, b, None, s, x, options) for x in args.scales for p in periods
             for b in BASELINES for s in PROBE_SEEDS]
    tasks += [(inputs, out, p, a, tr, s, x, options) for x in args.scales for p in periods
              for a in cfg["algorithms"] for tr in cfg["train_seeds"] for s in PROBE_SEEDS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(_one, tasks))
    target = out / f"probe_{'_'.join(f'x{x:g}' for x in args.scales)}.csv"
    write_csv(target, rows)
    print(f"{len(rows)} probe evaluations in {target}", flush=True)


if __name__ == "__main__":
    main()

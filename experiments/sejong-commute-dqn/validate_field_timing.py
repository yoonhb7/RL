"""Choose the field controller timing on validation demand before comparing model variants."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

from field_study import PRIMARY, benchmark, write_csv


def run_candidate(task):
    out, step, factor, episodes, workers, corrected, upstream, demand_seeds = task
    folder = out / (f"{step}s-cap{factor:g}" + ("-upstream" if upstream else ""))
    args = SimpleNamespace(out=folder, episodes=episodes, decision_seconds=step,
                           max_green_factor=factor, train_seeds=(42, 43),
                           demand_seeds=demand_seeds,
                           observe_upstream=upstream, right_turn_stopline=corrected, field_v5=True,
                           warmup=300, duration=3600, workers=workers)
    rows = benchmark(args, algorithms=("dqn",))
    outcomes = [r for r in rows if r["policy"] == "dqn" and r["case"] in PRIMARY]
    health = ("junction_collisions", "teleports", "vehicles_never_inserted", "unfinished_v", "uncrossed_p")
    return dict(decision_seconds=step, max_green_factor=factor, evaluations=len(outcomes),
                admissible=all(not any(r[k] for k in health) for r in outcomes),
                average_wait_seconds=mean(r["equal_wait_seconds"] for r in outcomes),
                mean_boundary_delay=mean(r["depart_delay_mean_s"] for r in outcomes),
                residual_crossing_starts=sum(r["residual_crossing_starts"] for r in outcomes),
                **{key: sum(r[key] for r in outcomes) for key in health},
                observe_upstream=upstream, right_turn_stopline=corrected, directory=folder.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--episodes", type=int, default=24)
    parser.add_argument("--stopline-yield", action="store_true", help="Test moving right turn yield to the stop line")
    parser.add_argument("--upstream", action="store_true", help="Test including existing upstream approach queues")
    parser.add_argument("--demand-seeds", type=int, nargs="+")
    parser.add_argument("--workers-per-candidate", type=int, default=4)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with_upstream = args.upstream or args.stopline_yield
    seeds = args.demand_seeds or ((6201, 6202) if with_upstream else (6101, 6102))
    tasks = [(out, step, factor, args.episodes, args.workers_per_candidate, args.stopline_yield, with_upstream, seeds)
             for step, factor in product((5, 10), (1.25, 1.5))]
    if with_upstream:
        tasks.append((out, 10, 1.25, args.episodes, args.workers_per_candidate, args.stopline_yield, False, seeds))
    with ProcessPoolExecutor(max_workers=len(tasks), mp_context=multiprocessing.get_context("spawn")) as pool:
        rows = list(pool.map(run_candidate, tasks))
    write_csv(out / "selection.csv", rows)
    eligible = [r for r in rows if r["admissible"]]
    if not eligible:
        raise ValueError("No timing candidate passed the simulation completion checks")
    best = min(eligible, key=lambda r: r["average_wait_seconds"])
    (out / "selected.json").write_text(json.dumps(best, indent=2) + "\n", encoding="utf-8")
    print(best, flush=True)


if __name__ == "__main__":
    main()

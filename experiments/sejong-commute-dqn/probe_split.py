"""Diagnostic: is there a better static green split than the field plan inside the field cycle?

Every candidate keeps the field cycle (170 s) and the north start on the field grid, so the
west coordination and the pedestrian service frequency stay as in the field plan. Greens move
only on the controller's decision grid (minimum green, observed green +- 5k, below max green)
and never below the pedestrian minimum. Settings follow round 3 (aligned decisions, no cap).
Diagnostic seeds 8101-8105; nothing is trained or selected for the study.
"""

import argparse
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from corridor_study import OPTIONS, SETTINGS, CorridorEpisode, evaluate, shared_route, write_csv
from detector_control import timing_limits
from field_control import ORDER

PROBE_SEEDS = tuple(range(8101, 8106))


def grid(minimum, reference, maximum):
    return sorted({minimum} | {reference + 5 * k for k in range(-40, 41) if minimum <= reference + 5 * k < maximum})


def candidates(limits):
    """Splits with the field total green, each arm on its decision grid."""
    total = sum(limits[a]["fixed_s"] for a in ORDER)
    options = [grid(limits[a]["minimum_s"], limits[a]["fixed_s"], limits[a]["maximum_s"]) for a in ORDER]
    return [dict(zip(ORDER, g)) for g in itertools.product(*options) if sum(g) == total]


def _one(task):
    inputs, period, split, seed, options = task
    OPTIONS.update(options)

    def rule(self):
        return int(bool(self.mask()[1]) and self.elapsed >= split[self.interval.arm])

    CorridorEpisode.rule = rule
    route = shared_route(inputs, period, seed)
    tag = "-".join(str(split[a]) for a in ORDER)
    row = evaluate(inputs, period, seed, "rule", None, inputs.parent / "probe" / "split" / f"{period}-{tag}-{seed}",
                   route=route, keep=False)
    return dict(algorithm="split", split=tag, **row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True, help="a round-3 study folder (options and inputs)")
    parser.add_argument("--periods", nargs="+", default=["am", "pm"])
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    out = args.study.resolve()
    cfg = json.loads((out / "config.json").read_text())
    options = dict(cfg["options"], cycle_cap=False)
    inputs = out / "inputs"
    tasks = []
    for period in args.periods:
        limits = timing_limits(period, inputs / "corridor.net.xml", SETTINGS)
        for split in candidates(limits):
            tasks += [(inputs, period, split, s, options) for s in PROBE_SEEDS]
    print(len(tasks), "runs", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(_one, tasks))
    write_csv(out / "probe_split.csv", rows)
    print(f"{len(rows)} split evaluations in {out / 'probe_split.csv'}", flush=True)


if __name__ == "__main__":
    main()

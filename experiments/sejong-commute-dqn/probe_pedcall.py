"""Diagnostic: how much room does pedestrian-call operation open, before any training?

Policies (no learning): the field fixed plan; the 3 s gap actuated rule; "minimum" (end every
stage at its minimum green). The last two run with and without ped_call, with the cycle free
(round-3 settings) or with fixed force-offs on the field grid (round-6 settings).
Diagnostic seeds 8101-8105; nothing is trained or selected for the study.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from corridor_study import OPTIONS, CorridorEpisode, evaluate, shared_route, write_csv
from detector_control import DetectorEpisode

PROBE_SEEDS = tuple(range(8101, 8106))


def _one(task):
    inputs, period, policy, cap, ped_call, seed, options = task
    OPTIONS.update(options, cycle_cap=cap, ped_call=ped_call)
    if policy == "minimum":
        CorridorEpisode.rule = lambda self: int(bool(self.mask()[1]))
    else:
        CorridorEpisode.rule = DetectorEpisode.rule
    skipped = []
    original = CorridorEpisode.skip_walk_if_no_call

    def counting(self):
        before = self.walk_skipped
        original(self)
        if self.walk_skipped is not None and before is None and self.warmup < self.time <= self.end:
            skipped.append(self.time)

    CorridorEpisode.skip_walk_if_no_call = counting
    route = shared_route(inputs, period, seed)
    run = "fixed" if policy == "fixed" else "rule"
    tag = f"{period}-{policy}-{cap or 'free'}-{'call' if ped_call else 'always'}-{seed}"
    row = evaluate(inputs, period, seed, run, None, inputs.parent / "probe" / "pedcall" / tag, route=route, keep=False)
    CorridorEpisode.skip_walk_if_no_call = original
    return dict(algorithm=policy, cap=cap or "free", ped_call=ped_call, walks_skipped=len(skipped), **row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True, help="study folder for options and inputs")
    parser.add_argument("--periods", nargs="+", default=["night", "am", "pm"])
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    out = args.study.resolve()
    cfg = json.loads((out / "config.json").read_text())
    options = dict(cfg["options"])
    inputs = out / "inputs"
    tasks = [(inputs, p, "fixed", False, False, s, options) for p in args.periods for s in PROBE_SEEDS]
    tasks += [(inputs, p, pol, cap, call, s, options) for p in args.periods for pol in ("actuated", "minimum")
              for cap in (False, "forceoff") for call in (False, True) for s in PROBE_SEEDS]
    print(len(tasks), "runs", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(_one, tasks))
    write_csv(out / "probe_pedcall.csv", rows)
    print(f"{len(rows)} evaluations in {out / 'probe_pedcall.csv'}", flush=True)


if __name__ == "__main__":
    main()

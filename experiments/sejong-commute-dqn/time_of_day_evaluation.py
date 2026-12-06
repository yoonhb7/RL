"""Run the saved reward-A policies and baselines on identical time-of-day demand."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

from pm_comparison import measure
from run import ALGORITHMS, BASELINES, DEMAND_SEEDS, STUDY, TRAIN_SEEDS, schema
from scenario import ARMS, RATES, ROOT, SITE_PERIODS, calibration


def limit_worker_threads():
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")


@contextmanager
def scratch(parent, prefix):
    folder = Path(parent) / f"{prefix}-{uuid4().hex}"
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder)


def run_case(task):
    out, period, policy, model, train_seed, demand_seed = task
    with scratch(out, "episode") as work:
        row = measure(work, policy, model, demand_seed, period, collect_stops=True)
    expected = ("A", train_seed) if model else ("-", None)
    if (row["reward"], row["tr_seed"]) != expected:
        raise ValueError(f"Unexpected reward or training seed for {model}")
    return row


def worker(path):
    tasks = json.loads(path.read_text(encoding="utf-8"))
    rows = [run_case(task) for task in tasks]
    path.with_name("result.json").write_text(json.dumps(rows), encoding="utf-8")


def launch_group(out, tasks):
    with scratch(out, "worker") as work:
        request = work / "tasks.json"
        request.write_text(json.dumps(tasks), encoding="utf-8")
        log_path = work / "worker.log"
        with log_path.open("wb") as log:
            result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                     "--worker-task", str(request)],
                                    stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace")[-4000:])
        return json.loads((work / "result.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    parser.add_argument("--out", type=Path, default=ROOT / "results/time-of-day-performance-cits-202610")
    parser.add_argument("--period", choices=SITE_PERIODS, nargs="+", default=SITE_PERIODS)
    parser.add_argument("--train-seeds", type=int, nargs="+", default=TRAIN_SEEDS)
    parser.add_argument("--demand-seeds", type=int, nargs="+", default=DEMAND_SEEDS)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--worker-task", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_task is not None:
        limit_worker_threads()
        worker(args.worker_task)
        return
    for values in (args.period, args.train_seeds, args.demand_seeds):
        if len(values) != len(set(values)):
            parser.error("Periods and seeds must be unique within each argument")
    if args.workers < 1 or any(seed < 0 for seed in (*args.train_seeds, *args.demand_seeds)):
        parser.error("Use a positive worker count and nonnegative seeds")
    if any(period not in RATES for period in args.period):
        parser.error("Missing a selected demand profile")

    controllers = [(policy, None, None) for policy in BASELINES]
    for policy in ALGORITHMS:
        for seed in args.train_seeds:
            model = args.study.resolve() / f"{policy}-A-{seed}/model.pt"
            if not model.is_file():
                parser.error(f"Missing checkpoint: {model}. Train with run.py benchmark "
                             f"--out {args.study}, or pass the new study directory via --study.")
            controllers.append((policy, model, seed))

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    groups = [[(str(out), period, policy, str(model) if model else None, seed, demand_seed)
               for demand_seed in args.demand_seeds]
              for period in args.period for policy, model, seed in controllers]
    total = sum(map(len, groups))
    rows, route_hashes = [], {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(launch_group, out, group) for group in groups]):
            for row in future.result():
                rows.append(row)
                key = (row["period"], row["demand_seed"])
                if route_hashes.setdefault(key, row["demand_sha256"]) != row["demand_sha256"]:
                    raise ValueError(f"Policies received different demand files for {key}")
                print(f"[{len(rows)}/{total}] {row['period']} {row['policy']} "
                      f"model={row['tr_seed']} demand={row['demand_seed']}", flush=True)
    rows.sort(key=lambda row: (args.period.index(row["period"]),
                              (*BASELINES, *ALGORITHMS).index(row["policy"]),
                              row["tr_seed"] or 0, row["demand_seed"]))
    observed = {period: {arm: float(calibration[period, arm]["observed_kmh"])
                         for arm in ARMS} for period in args.period}
    payload = {"periods": list(args.period), "observed_kmh": observed, "episodes": rows,
               "network_sha256": schema()["net_sha256"]}
    data = out / "episodes.json"
    temporary = data.with_suffix(f".{uuid4().hex}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(data)

    from evaluation_table import write_report
    report = write_report(data)
    print(f"Saved {len(rows)} evaluations. Report: {report}", flush=True)


if __name__ == "__main__":
    main()

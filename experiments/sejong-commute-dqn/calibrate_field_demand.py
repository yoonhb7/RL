"""Fit four approach demands to TOPIS and evaluate on reserved dates and demand seeds."""

import argparse
import csv
import hashlib
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from environment import episode
from field_signal import link_passages
from scenario import ARMS, NET, PARENT, RATES, ROOT

PERIODS = ("am", "pm", "night")
HOUR = dict(am="08_09", pm="18_19", night="01_02")
LINK = dict(N="1040014200", E="1040013100", S="1040012100", W="1040013400")
FIT_DAYS = (14, 15, 16, 19, 21, 23, 27, 29)
CHECK_DAYS = (20, 22, 26, 28, 30)
FIT_SEEDS = (1101, 1102, 1103)
FINAL_FIT_SEEDS = (*FIT_SEEDS, 1104, 1105)
CHECK_SEEDS = (2101, 2102, 2103, 2104, 2105)
WARMUP, LENGTH, DRAIN = 300, 3600, 2400


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def observations(days):
    data = read_csv(PARENT / "topis_2026-10_weekday_4hours.csv")
    indexed = {(int(r["date_kst"][-2:]), r["topis_link_id"]): r for r in data}
    return {
        (p, day): [float(indexed[day, LINK[a]][f"speed_{HOUR[p]}_kmh"]) for a in ARMS]
        for p in PERIODS
        for day in days
    }


def simulate(job):
    period, rates, seed = job
    with TemporaryDirectory(prefix="sejong-demand-") as scratch:
        p = Path(scratch)
        with episode(
            p,
            period,
            sum(rates),
            "even" if period == "night" else "burst",
            seed,
            WARMUP,
            LENGTH,
            "site-fixed",
            direction_rates=rates,
        ) as env:
            env.c.simulationStep(WARMUP + LENGTH + DRAIN)
        trips = p / "link_trips.xml"
        stats = link_passages(p, trips, WARMUP, WARMUP + LENGTH)
        collisions = len(ET.parse(p / "collisions.xml").findall("collision"))
        trips_xml = ET.parse(trips)
        finished = sum(
            1
            for t in trips_xml.iter("tripinfo")
            if t.get("id").startswith("v1_") and float(t.get("arrival")) >= 0
        )
        inserted = sum(
            1
            for t in trips_xml.iter("tripinfo")
            if t.get("id").startswith("v1_") and float(t.get("depart")) >= 0
        )
        with (p / "sumo-warnings.log").open() as log:
            overlaps = sum("Collision of person" in line and "and person" in line for line in log)
        row = dict(
            period=period,
            seed=seed,
            **{f"q_{a}": q for a, q in zip(ARMS, rates)},
            demand_sha256=hashlib.sha256((p / "demand.rou.xml").read_bytes()).hexdigest(),
            collisions=collisions,
            ped_overlaps=overlaps,
            uninserted=sum(rates) - inserted,
            unfinished=sum(rates) - finished,
        )
        for a in ARMS:
            for key in ("kmh", "entered", "passed", "by_end"):
                row[f"{a}_{key}"] = stats[f"{a}_link_{key}"]
        return row


def grid(x, ceiling):
    return tuple(
        max(80, min(top, int(math.floor(v / 20 + 0.5)) * 20)) for v, top in zip(x, ceiling)
    )


def key(job):
    p, q, seed = job
    return f"{p}-{'-'.join(map(str,q))}-{seed}"


class Search:
    def __init__(self, out, pool):
        self.out = out
        self.pool = pool
        self.cache = out / "simulations"
        self.cache.mkdir(exist_ok=True, parents=True)
        field = observations(FIT_DAYS)
        self.target = {
            p: [mean(field[p, d][i] for d in FIT_DAYS) for i in range(4)] for p in PERIODS
        }
        self.used = set()
        self.candidates = {p: set() for p in PERIODS}
        self.fixed = {p: set() for p in PERIODS}

    def batch(self, by_period, seeds, label):
        jobs = list(
            dict.fromkeys(
                (p, q, s) for p, options in by_period.items() for q in options for s in seeds
            )
        )
        self.used.update(jobs)
        pending = [j for j in jobs if not (self.cache / (key(j) + ".json")).exists()]
        for j, row in zip(pending, self.pool.map(simulate, pending)):
            f = self.cache / (key(j) + ".json")
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(row))
            tmp.replace(f)
        print(label, len(pending), "new runs", flush=True)

    def results(self, p, q, seeds):
        return [json.loads((self.cache / (key((p, q, s)) + ".json")).read_text()) for s in seeds]

    def speeds(self, p, q, seeds=FIT_SEEDS):
        return [mean(r[a + "_kmh"] for r in self.results(p, q, seeds)) for a in ARMS]

    def score(self, p, q, seeds=FIT_SEEDS):
        rows = self.results(p, q, seeds)
        if any(r["collisions"] or r["uninserted"] or r["unfinished"] for r in rows):
            return float("inf")
        v = self.speeds(p, q, seeds)
        # A retained scenario input cannot be identified by its speed. Carry its
        # error to the report without trading off the other arms to reduce it.
        return mean((v[i] - self.target[p][i]) ** 2 for i in range(4) if i not in self.fixed[p])

    def best(self, p):
        return min(self.candidates[p], key=lambda q: (self.score(p, q), q))

    def coarse(self):
        steps = (0.08, 0.25, 0.4, 0.55, 0.7, 0.85, 1)
        trials = {
            p: list(
                dict.fromkeys(
                    [grid([q * x for q in RATES[p]], RATES[p]) for x in steps] + [tuple(RATES[p])]
                )
            )
            for p in PERIODS
        }
        self.batch(trials, FIT_SEEDS, "joint flow sweep")
        start = {}
        for p in PERIODS:
            sweep = [(q, self.speeds(p, q)) for q in trials[p]]
            proposal = []
            for i, target in enumerate(self.target[p]):
                # If every tested mean undershoots by >1 km/h, retain the previous scenario
                # value; a noisy maximum at sparse flow cannot identify field demand.
                if target > max(v[i] for _, v in sweep) + 1:
                    self.fixed[p].add(i)
                    proposal.append(RATES[p][i])
                    continue
                bracket = [
                    (a[i] + (b[i] - a[i]) * (target - v[i]) / (w[i] - v[i]))
                    for (a, v), (b, w) in zip(sweep, sweep[1:])
                    if min(v[i], w[i]) <= target <= max(v[i], w[i]) and v[i] != w[i]
                ]
                proposal.append(
                    bracket[-1]
                    if bracket
                    else min(sweep, key=lambda z: abs(z[1][i] - target))[0][i]
                )
            start[p] = grid(proposal, RATES[p])
            # Include the original rates if eligible and safe. Only compare candidates
            # which respect any direction retained for lack of identification.
            self.candidates[p].update(
                q for q in trials[p] if all(q[i] == RATES[p][i] for i in self.fixed[p])
            )
            print(
                p,
                "targets",
                self.target[p],
                "start",
                start[p],
                "retained",
                self.fixed[p],
                flush=True,
            )
        return start

    def refine(self):
        center = self.coarse()
        for step in (160, 80, 40, 20):
            groups = {}
            for p, q in center.items():
                options = {q}
                for i in range(4):
                    if i in self.fixed[p]:
                        continue
                    for shift in (-step, step):
                        trial = list(q)
                        trial[i] += shift
                        options.add(grid(trial, RATES[p]))
                groups[p] = sorted(options)
            self.batch(groups, FIT_SEEDS, f"coordinate probes {step}")
            blocks = {}
            for p, opts in groups.items():
                self.candidates[p].update(opts)
                q = center[p]
                proposal = list(q)
                for i in range(4):
                    if i in self.fixed[p]:
                        continue
                    # Interpolate the marginal speed response from full junction runs.
                    trace = sorted(
                        (x[i], self.speeds(p, x)[i])
                        for x in opts
                        if all(x[j] == q[j] for j in range(4) if j != i)
                    )
                    target = self.target[p][i]
                    roots = [
                        a + (b - a) * (target - v) / (w - v)
                        for (a, v), (b, w) in zip(trace, trace[1:])
                        if min(v, w) <= target <= max(v, w) and v != w
                    ]
                    proposal[i] = (
                        min(roots, key=lambda x: abs(x - q[i]))
                        if roots
                        else min(trace, key=lambda t: abs(t[1] - target))[0]
                    )
                proposal = grid(proposal, RATES[p])
                blocks[p] = sorted(
                    {proposal, grid([(a + b) / 2 for a, b in zip(proposal, q)], RATES[p])}
                )
            self.batch(blocks, FIT_SEEDS, f"joint update {step}")
            for p in PERIODS:
                self.candidates[p].update(blocks[p])
                center[p] = self.best(p)
                if not math.isfinite(self.score(p, center[p])):
                    raise ValueError(f"No eligible simulation for {p}")
                print(p, center[p], self.speeds(p, center[p]), flush=True)
        finalists = {
            p: sorted(
                (q for q in self.candidates[p] if math.isfinite(self.score(p, q))),
                key=lambda q: (self.score(p, q), q),
            )[:6]
            for p in PERIODS
        }
        for p in PERIODS:
            if not finalists[p]:
                raise ValueError(f"No eligible finalist in {p}")
        self.batch(finalists, FINAL_FIT_SEEDS, "five-seed finalists")
        ranked = []
        for p, candidates in finalists.items():
            candidates.sort(key=lambda q: (self.score(p, q, FINAL_FIT_SEEDS), q))
            center[p] = candidates[0]
            if not math.isfinite(self.score(p, center[p], FINAL_FIT_SEEDS)):
                raise ValueError(f"No eligible finalist for {p}")
            for pos, q in enumerate(candidates, 1):
                ranked.append(
                    dict(
                        period=p,
                        rank=pos,
                        **dict(zip(ARMS, q)),
                        fit_rmse=math.sqrt(self.score(p, q, FINAL_FIT_SEEDS)),
                    )
                )
        write_csv(self.out / "finalists.csv", ranked)
        return center


def summarize(path):
    selected = json.loads((path / "selected.json").read_text())
    fit = observations(FIT_DAYS)
    check = observations(CHECK_DAYS)
    runs = read_csv(path / "runs.csv")
    data = {(r["period"], tuple(int(r["q_" + a]) for a in ARMS), int(r["seed"])): r for r in runs}
    direction_rows, day_rows, profile_rows, west_rows, metrics_rows, period_rows = (
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for period in PERIODS:
        old, new = tuple(RATES[period]), tuple(selected["rates"][period])

        def values(q, seeds, arm, key="kmh"):
            return [float(data[period, q, s][arm + "_" + key]) for s in seeds]

        for idx, arm in enumerate(ARMS):
            kept = arm in selected["retained"][period]
            profile_rows.append(
                dict(
                    period=period,
                    arm=arm,
                    vehicles_per_hour=new[idx],
                    status="retained_unidentified" if kept else "fitted",
                )
            )
        for label, days, seeds, obs in (
            ("fit", FIT_DAYS, FINAL_FIT_SEEDS, fit),
            ("validation", CHECK_DAYS, CHECK_SEEDS, check),
        ):
            eligible = [i for i, a in enumerate(ARMS) if a not in selected["retained"][period]]
            errors = {profile: [] for profile in ("original", "calibrated")}
            fitted_errors = []
            for i, a in enumerate(ARMS):
                observed = [obs[period, d][i] for d in days]
                estimated = values(new, seeds, a)
                oldsim = mean(values(old, seeds, a))
                sim = mean(estimated)
                direction_rows.append(
                    dict(
                        period=period,
                        split=label,
                        arm=a,
                        old_q=old[i],
                        new_q=new[i],
                        change_q=new[i] - old[i],
                        delta_pct=100 * (new[i] - old[i]) / old[i],
                        observed_mean=mean(observed),
                        original_sim=oldsim,
                        calibrated_sim=sim,
                        bias=sim - mean(observed),
                        old_daily_mae=mean(abs(oldsim - v) for v in observed),
                        new_daily_mae=mean(abs(sim - v) for v in observed),
                        calibrated_seed_min=min(estimated),
                        calibrated_seed_max=max(estimated),
                    )
                )
                for d, v in zip(days, observed):
                    day_rows.append(
                        dict(
                            date=f"2026-10-{d:02d}",
                            split=label,
                            period=period,
                            arm=a,
                            topis_kmh=v,
                            old_sim_kmh=oldsim,
                            new_sim_kmh=sim,
                            old_minus_topis_kmh=oldsim - v,
                            new_minus_topis_kmh=sim - v,
                        )
                    )
                    errors["original"].append(oldsim - v)
                    errors["calibrated"].append(sim - v)
                    if i in eligible:
                        fitted_errors.append(sim - v)
            period_rows.append(
                dict(
                    period=period,
                    split=label,
                    original_total=sum(old),
                    calibrated_total=sum(new),
                    old_daily_mae=mean(abs(x) for x in errors["original"]),
                    new_daily_mae=mean(abs(x) for x in errors["calibrated"]),
                    fitted_arms_daily_mae=mean(abs(x) for x in fitted_errors),
                    fitted_arms="".join(ARMS[i] for i in eligible),
                )
            )
            for profile, qs in (("original", old), ("calibrated", new)):
                for seed in seeds:
                    r = data[period, qs, seed]
                    metrics_rows.append({**dict(profile=profile, split=label), **r})
        if "W" in selected["retained"][period]:
            for w in (80, 160, 320, 560, 800, 1040):
                q = (*new[:3], w)
                vals = values(q, FINAL_FIT_SEEDS, "W")
                west_rows.append(
                    dict(
                        period=period,
                        N=q[0],
                        E=q[1],
                        S=q[2],
                        W=w,
                        fit_days_observed=mean(fit[period, d][3] for d in FIT_DAYS),
                        west_sim_kmh=mean(vals),
                        west_seed_min=min(vals),
                        west_seed_max=max(vals),
                        collision_events=sum(
                            int(data[period, q, s]["collisions"]) for s in FINAL_FIT_SEEDS
                        ),
                    )
                )
    write_csv(path / "field_demand.csv", profile_rows)
    write_csv(path / "directional_comparison.csv", direction_rows)
    write_csv(path / "daily_comparison.csv", day_rows)
    write_csv(path / "period_comparison.csv", period_rows)
    write_csv(path / "west_sensitivity.csv", west_rows)
    write_csv(path / "paired_runs.csv", metrics_rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    import libsumo

    args.out.mkdir(parents=True, exist_ok=True)
    inputs = [
        NET,
        ROOT / "field_signal_plan.csv",
        ROOT / "field_signal.py",
        ROOT / "scenario.py",
        ROOT / "site_geometry.py",
        ROOT / "environment.py",
        Path(__file__),
        PARENT / "topis_2026-10_weekday_4hours.csv",
        PARENT / "calibration.csv",
        PARENT / "night_speed_fit.csv",
        PARENT / "build_scenarios.py",
    ]
    signature = {
        "sumo": list(libsumo.getVersion()),
        "files": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
    }
    marker = args.out / "inputs.json"
    if marker.exists() and json.loads(marker.read_text()) != signature:
        parser.error("Inputs or SUMO changed; use a new output directory")
    if not marker.exists() and (args.out / "simulations").exists():
        parser.error("This simulation cache has no input fingerprints; use a new output directory")
    marker.write_text(json.dumps(signature, indent=2))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        search = Search(args.out, pool)
        chosen = search.refine()
        lock = dict(
            rates=chosen,
            retained={p: [ARMS[i] for i in sorted(v)] for p, v in search.fixed.items()},
            fit_days=FIT_DAYS,
            validation_days=CHECK_DAYS,
            screen_seeds=FIT_SEEDS,
            fit_seeds=FINAL_FIT_SEEDS,
            validation_seeds=CHECK_SEEDS,
        )
        lock_path = args.out / "selected.json"
        if lock_path.exists() and json.loads(lock_path.read_text()) != json.loads(json.dumps(lock)):
            raise ValueError("Existing validation belongs to another fit")
        lock_path.write_text(json.dumps(lock, indent=2))
        west_checks = {
            p: sorted({(*chosen[p][:3], w) for w in (80, 160, 320, 560, 800, 1040)})
            for p in PERIODS
            if 3 in search.fixed[p]
        }
        search.batch(west_checks, FINAL_FIT_SEEDS, "west-only diagnostic")
        search.batch(
            {p: [tuple(RATES[p])] for p in PERIODS}, FINAL_FIT_SEEDS, "historical fit comparison"
        )
        search.batch(
            {p: [tuple(RATES[p]), chosen[p]] for p in PERIODS}, CHECK_SEEDS, "reserved seeds"
        )
        write_csv(
            args.out / "runs.csv",
            [search.results(p, q, [seed])[0] for p, q, seed in sorted(search.used)],
        )

    summarize(args.out)


if __name__ == "__main__":
    main()

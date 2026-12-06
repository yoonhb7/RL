"""Refit approach demand to TOPIS link speeds after adding the observed in-link signals (D-3).

Same targets and split as calibrate_field_demand.py: mean TOPIS speed of eight fit weekdays,
five reserved check weekdays, fixed observed 1672 signal. The model now has every C-ITS
signal inside the four links (corridor.py) and a 900 s warm-up (D-5 candidate).
Pedestrians keep one-way routes: two-way routes produced 15-40 vehicle-person collisions
per AM hour inside junction J in SUMO (seeds 1101-1102), one-way routes none. West keeps 560 (AM) and 160 (night) veh/h (D-2);
the PM west rate is refitted because PM previously had no upstream west signal.
"""

import argparse
import csv
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import corridor
from calibrate_field_demand import CHECK_DAYS, FIT_DAYS, observations
from environment import open_sumo
from field_signal import PROGRAM_ID, link_passages, write_program
from scenario import ARMS, field_rates, make_demand

WARMUP, LENGTH, DRAIN = 900, 3600, 2400
FIT_SEEDS = (1101, 1102, 1103)
FINAL_SEEDS = (1101, 1102, 1103, 1104, 1105)
CHECK_SEEDS = (2101, 2102, 2103, 2104, 2105)
PERIODS = ("am", "pm", "night")
FIXED_WEST = {"am": 560, "night": 160}  # D-2
SWEEP = (0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0, 1.15)


def setup(folder):
    folder.mkdir(parents=True, exist_ok=True)
    net = folder / "corridor.net.xml"
    if not net.exists():
        net = corridor.build_network(folder)
    for period in PERIODS:
        program = folder / f"{period}.add.xml"
        if not program.exists():
            write_program(program, period, "protected", net)
            corridor.write_programs(program, period, net)
    return net


def simulate(job):
    base, period, rates, seed = job
    base = Path(base)
    net = base / "corridor.net.xml"
    with TemporaryDirectory(prefix="corridor-fit-") as tmp:
        folder = Path(tmp)
        layout = corridor.corridor_layout(net)
        routes = folder / "routes.xml"
        make_demand(routes, period, sum(rates), "even" if period == "night" else "burst", seed,
                    WARMUP, LENGTH, layout, rates)
        corridor.gate_west(routes, period, seed)
        trips = folder / "trips.xml"
        args = ["-n", str(net), "-r", str(routes), "--seed", str(seed), "--no-step-log", "true",
                "--duration-log.disable", "true", "--time-to-teleport", "-1", "--collision.action", "warn",
                "--pedestrian.striping.jamtime.crossing", "-1", "--collision.check-junctions", "true",
                "--collision-output", str(folder / "collisions.xml"), "--tripinfo-output", str(trips),
                "--tripinfo-output.write-unfinished", "true", "--vehroute-output", str(folder / "vehicle_edges.xml"),
                "--vehroute-output.internal", "--vehroute-output.exit-times", "--vehroute-output.write-unfinished",
                "--additional-files", str(base / f"{period}.add.xml"), "--error-log", str(folder / "warnings.log")]
        with open_sumo(args) as c:
            c.trafficlight.setProgram("J", PROGRAM_ID)
            corridor.activate(c)
            c.simulationStep(WARMUP + LENGTH + DRAIN)
        stats = link_passages(folder, trips, WARMUP, WARMUP + LENGTH)
        tree = ET.parse(trips)
        measured = [t for t in tree.iter("tripinfo") if t.get("id").startswith("v1_")]
        done = [t for t in measured if float(t.get("arrival")) >= 0]
        delay = [float(t.get("timeLoss")) + float(t.get("departDelay")) for t in done]
        return dict(period=period, seed=seed, **{f"q_{a}": q for a, q in zip(ARMS, rates)},
                    **{f"{a}_kmh": stats[f"{a}_link_kmh"] for a in ARMS},
                    **{f"{a}_entered": stats[f"{a}_link_entered"] for a in ARMS},
                    collisions=len(ET.parse(folder / "collisions.xml").findall("collision")),
                    unfinished=sum(rates) - len(done), delay_mean_s=mean(delay) if delay else None)


class Fit:
    def __init__(self, out, workers):
        self.out = out
        self.cache = out / "simulations"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.pool = ProcessPoolExecutor(max_workers=workers)
        field = observations(FIT_DAYS)
        self.target = {p: [mean(field[p, d][i] for d in FIT_DAYS) for i in range(4)] for p in PERIODS}
        self.free = {p: [a for a in ARMS if not (a == "W" and p in FIXED_WEST)] for p in PERIODS}

    def key(self, p, q, s):
        return self.cache / f"{p}-{'-'.join(map(str, q))}-{s}.json"

    def run(self, jobs, label):
        jobs = list(dict.fromkeys(jobs))
        todo = [j for j in jobs if not self.key(*j).exists()]
        for j, row in zip(todo, self.pool.map(simulate, [(str(self.out), *j) for j in todo])):
            self.key(*j).write_text(json.dumps(row))
        print(label, len(jobs), "jobs", len(todo), "new", flush=True)

    def rows(self, p, q, seeds):
        return [json.loads(self.key(p, q, s).read_text()) for s in seeds]

    def speeds(self, p, q, seeds):
        rows = self.rows(p, q, seeds)
        return [mean(r[f"{a}_kmh"] for r in rows) for a in ARMS]

    def vector(self, p, scale=None, values=None):
        base = field_rates(p)
        q = []
        for i, a in enumerate(ARMS):
            if a not in self.free[p]:
                q.append(FIXED_WEST[p])
            elif values is not None:
                q.append(values[i])
            else:
                q.append(max(40, int(round(base[i] * scale / 20)) * 20))
        return tuple(q)

    def coarse(self):
        trials = {p: [self.vector(p, x) for x in SWEEP] for p in PERIODS}
        self.run([(p, q, s) for p in PERIODS for q in trials[p] for s in FIT_SEEDS], "coarse sweep")
        start, notes = {}, {}
        for p in PERIODS:
            sweep = [(q, self.speeds(p, q, FIT_SEEDS)) for q in trials[p]]
            proposal = list(self.vector(p, 1.0))
            for i, a in enumerate(ARMS):
                if a not in self.free[p]:
                    continue
                target = self.target[p][i]
                pts = sorted((q[i], v[i]) for q, v in sweep)
                roots = [x0 + (x1 - x0) * (target - v0) / (v1 - v0)
                         for (x0, v0), (x1, v1) in zip(pts, pts[1:])
                         if min(v0, v1) <= target <= max(v0, v1) and v0 != v1]
                if roots:
                    proposal[i] = roots[0]
                    notes[p, a] = "bracketed"
                else:
                    proposal[i] = min(pts, key=lambda t: abs(t[1] - target))[0]
                    notes[p, a] = "not bracketed: max model speed %.2f, min %.2f, target %.2f" % (
                        max(v for _, v in pts), min(v for _, v in pts), target)
            start[p] = tuple(max(40, int(round(x / 20)) * 20) for x in proposal)
            print(p, "target", [round(t, 2) for t in self.target[p]], "start", start[p], flush=True)
        return start, notes

    def refine(self, start):
        offsets = (-40, -20, 0, 20, 40)
        trials = {p: [tuple(q + (d if a in self.free[p] else 0) for q, a in zip(start[p], ARMS)) for d in offsets]
                  for p in PERIODS}
        self.run([(p, q, s) for p in PERIODS for q in trials[p] for s in FINAL_SEEDS], "local check")
        final = {}
        for p in PERIODS:
            choice = list(start[p])
            for i, a in enumerate(ARMS):
                if a in self.free[p]:
                    best = min(trials[p], key=lambda q: abs(self.speeds(p, q, FINAL_SEEDS)[i] - self.target[p][i]))
                    choice[i] = best[i]
            final[p] = tuple(choice)
        self.run([(p, final[p], s) for p in PERIODS for s in FINAL_SEEDS + CHECK_SEEDS], "final vector")
        return final

    def report(self, final, notes):
        check = observations(CHECK_DAYS)
        fit = observations(FIT_DAYS)
        rows = []
        for p in PERIODS:
            q = final[p]
            sim_fit = self.speeds(p, q, FINAL_SEEDS)
            sim_check = self.speeds(p, q, CHECK_SEEDS)
            checks = self.rows(p, q, CHECK_SEEDS)
            for i, a in enumerate(ARMS):
                topis_check = [check[p, d][i] for d in CHECK_DAYS]
                rows.append(dict(period=p, arm=a, veh_h=q[i], previous_veh_h=field_rates(p)[i],
                                 status="fitted" if a in self.free[p] else "fixed (D-2)",
                                 note=notes.get((p, a), ""), topis_fit_mean_kmh=round(self.target[p][i], 2),
                                 sim_fit_seeds_kmh=round(sim_fit[i], 2),
                                 topis_check_mean_kmh=round(mean(topis_check), 2),
                                 sim_check_seeds_kmh=round(sim_check[i], 2),
                                 check_mae_kmh=round(mean(abs(sim_check[i] - v) for v in topis_check), 2),
                                 collisions=sum(r["collisions"] for r in checks),
                                 unfinished=sum(r["unfinished"] for r in checks),
                                 delay_mean_s=round(mean(r["delay_mean_s"] for r in checks), 1)))
        with (self.out / "corridor_demand.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
        for r in rows:
            print(r, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    out = args.out.resolve()
    setup(out)
    fit = Fit(out, args.workers)
    start, notes = fit.coarse()
    final = fit.refine(start)
    fit.report(final, notes)
    (out / "final.json").write_text(json.dumps({p: list(q) for p, q in final.items()}, indent=2))


if __name__ == "__main__":
    main()

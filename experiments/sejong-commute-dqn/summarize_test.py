"""Round-7 test summary: paired differences to every baseline and the pre-set conclusion rule (D-C).

Analysis unit = training seed (DECISION_LOG D-EVAL-01): each model's mean over the test seeds,
then mean and 95% t-interval over the five training seeds. Baselines have no training seed; their
differences to the fixed plan use the demand seeds as the unit. "Better" vs a baseline only if the
vehicle-delay difference CI is below 0 and the pedestrian-wait difference CI is not above 0.
Vehicle delay = mean over vehicles that finished by the end of clearance (delay_completed_mean_s, the
validation metric). When a run leaves vehicles unfinished this understates its delay, so such cells carry a
dagger and the mean number of unfinished vehicles is printed.
"""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
ALGOS = ("dqn", "double", "dueling")
NAMES = {"fixed": "고정신호", "rule": "감응식", "pressure": "max-pressure", "dqn": "DQN", "double": "Double DQN",
         "dueling": "Dueling DQN"}
PERIODS = (("am", "출근"), ("pm", "퇴근"), ("night", "새벽"))


def ci(values):
    m = mean(values)
    h = T975[len(values) - 1] * stdev(values) / math.sqrt(len(values)) if len(values) > 1 else float("nan")
    return m, m - h, m + h


def num(r, k):
    v = r.get(k)
    return None if v in (None, "", "None") else float(v)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    with (args.study / "test_evaluation.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    base = {(r["period"], float(r["scale"]), r["algorithm"], r["demand_seed"]): r for r in rows if r["algorithm"] not in ALGOS}
    baselines = sorted({r["algorithm"] for r in rows if r["algorithm"] not in ALGOS}, key=list(NAMES).index)
    out = []
    for period, pname in PERIODS:
        for scale in sorted({float(r["scale"]) for r in rows}):
            if not any(r["period"] == period and float(r["scale"]) == scale for r in rows):
                continue
            print(f"\n### {pname} · 수요 {scale:g}배")
            print("| 정책 | 모델 | 차량 지체 | 보행 대기 | 미도착(대) | 주기 평균(표준편차) | " +
                  " | ".join(f"vs {NAMES[b]}: 차량 / 보행 [95% CI] · 규칙" for b in baselines) + " |")
            print("|" + "---|" * (6 + len(baselines)))
            for b in baselines:
                rs = [r for k, r in base.items() if k[0] == period and k[1] == scale and k[2] == b]
                cells = []
                for ref in baselines:
                    if ref == b:
                        cells.append("—")
                        continue
                    dv, dp = [], []
                    for r in rs:
                        o = base[(period, scale, ref, r["demand_seed"])]
                        dv.append(num(r, "delay_completed_mean_s") - num(o, "delay_completed_mean_s"))
                        dp.append(num(r, "ped_mean_s") - num(o, "ped_mean_s"))
                    v, p = ci(dv), ci(dp)
                    ok = v[2] < 0 and not p[1] > 0
                    cells.append(f"{v[0]:+.1f} [{v[1]:+.1f}, {v[2]:+.1f}] / {p[0]:+.1f} [{p[1]:+.1f}, {p[2]:+.1f}] · {'낫다' if ok else '아님'}")
                    out.append(dict(period=period, scale=scale, policy=b, model="", reference=ref, veh_diff=v[0],
                                    veh_lo=v[1], veh_hi=v[2], ped_diff=p[0], ped_lo=p[1], ped_hi=p[2], better=ok))
                cyc = [num(r, "cycle_mean_s") for r in rs]
                sd = [num(r, "cycle_sd_s") for r in rs]
                unf = mean(num(r, "unfinished_v") for r in rs)
                print(f"| {NAMES[b]} | — | {mean(num(r, 'delay_completed_mean_s') for r in rs):.1f}{'†' if unf else ''} | "
                      f"{mean(num(r, 'ped_mean_s') for r in rs):.1f} | {unf:.1f} | {mean(cyc):.0f} ({mean(sd):.1f}) | " + " | ".join(cells) + " |")
            for algo in ALGOS:
                for model in ("selected", "final"):
                    rs = [r for r in rows if r["period"] == period and float(r["scale"]) == scale
                          and r["algorithm"] == algo and r["model"] == model]
                    if not rs:
                        continue
                    by = defaultdict(list)
                    for r in rs:
                        by[r["tr_seed"]].append(r)
                    veh = ci([mean(num(r, "delay_completed_mean_s") for r in g) for g in by.values()])
                    ped = ci([mean(num(r, "ped_mean_s") for r in g) for g in by.values()])
                    cells = []
                    for ref in baselines:
                        dv = [mean(num(r, "delay_completed_mean_s") - num(base[(period, scale, ref, r["demand_seed"])], "delay_completed_mean_s")
                                   for r in g) for g in by.values()]
                        dp = [mean(num(r, "ped_mean_s") - num(base[(period, scale, ref, r["demand_seed"])], "ped_mean_s")
                                   for r in g) for g in by.values()]
                        v, p = ci(dv), ci(dp)
                        ok = v[2] < 0 and not p[1] > 0
                        cells.append(f"{v[0]:+.1f} [{v[1]:+.1f}, {v[2]:+.1f}] / {p[0]:+.1f} [{p[1]:+.1f}, {p[2]:+.1f}] · {'**낫다**' if ok else '아님'}")
                        out.append(dict(period=period, scale=scale, policy=algo, model=model, reference=ref,
                                        veh_diff=v[0], veh_lo=v[1], veh_hi=v[2], ped_diff=p[0], ped_lo=p[1],
                                        ped_hi=p[2], better=ok))
                    cyc = [mean(num(r, "cycle_mean_s") for r in g) for g in by.values()]
                    sd = [mean(num(r, "cycle_sd_s") for r in g) for g in by.values()]
                    unf = mean(num(r, "unfinished_v") for r in rs)
                    print(f"| {NAMES[algo]} | {'선택' if model == 'selected' else '마지막'} | {veh[0]:.1f} ± {veh[2] - veh[0]:.1f}{'†' if unf else ''} | "
                          f"{ped[0]:.1f} ± {ped[2] - ped[0]:.1f} | {unf:.1f} | {mean(cyc):.0f} ({mean(sd):.1f}) | " + " | ".join(cells) + " |")
    with (args.study / "test_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, out[0])
        w.writeheader()
        w.writerows(out)
    # Mechanism metrics (D-14)
    print("\n### 메커니즘 지표 (수요 1.0배, 선택 모델, 학습 시드 평균)")
    print("| 시간대 | 정책 | 건너뛴 보행 신호/시 | Q 편향(Q − 이후 할인 수익) | 녹색 북/남/동/서(초) | 학습 시드 간 차량 지체 표준편차 |")
    print("|---|---|---:|---:|---|---:|")
    for period, pname in PERIODS:
        for algo in (*baselines, *ALGOS):
            rs = [r for r in rows if r["period"] == period and float(r["scale"]) == 1.0 and r["algorithm"] == algo
                  and r.get("model", "") in ("", "selected")]
            if not rs:
                continue
            q = [num(r, "q_bias_mean") for r in rs if num(r, "q_bias_mean") is not None]
            greens = "/".join(f"{mean(num(r, f'green_{a}_mean_s') for r in rs):.0f}" for a in "NSEW")
            sd = ""
            if algo in ALGOS:
                by = defaultdict(list)
                for r in rs:
                    by[r["tr_seed"]].append(num(r, "delay_completed_mean_s"))
                sd = f"{stdev(mean(v) for v in by.values()):.1f}" if len(by) > 1 else ""
            print(f"| {pname} | {NAMES[algo]} | {mean(num(r, 'walks_skipped') for r in rs):.0f} | "
                  f"{mean(q):.1f} | {greens} | {sd} |" if q else
                  f"| {pname} | {NAMES[algo]} | {mean(num(r, 'walks_skipped') for r in rs):.0f} | — | {greens} | {sd} |")


if __name__ == "__main__":
    main()

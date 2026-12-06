"""Compare 1205 V2 results under the user's 12-05 demand against the original 1205 demand.

usage: python compare_userdemand.py NEW_CSV ORIGINAL_CSV > comparison.md

Unit of analysis (protocol.md): training seed (n = 3) for the DQN family, after averaging its
5 test seeds; fixed/actuated have one run per test seed (n = 5). Paired differences use the same
test seed. D-C rule: vehicle-delay CI < 0 and pedestrian-wait CI not > 0.
If a run left vehicles unfinished, veh_delay_s is empty; then the completed-vehicle mean is used
and the cell is marked with a dagger.
"""
import csv
import math
import sys
from collections import defaultdict
from statistics import mean, stdev

T = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776}  # two-sided 95% t, keyed by degrees of freedom
PERIODS = (("am", "출근"), ("pm", "퇴근"), ("night", "새벽"))
POLS = (("fixed", "고정신호"), ("actuated_3s", "감응 3초"), ("actuated_5s", "감응 5초"),
        ("dqn", "DQN"), ("double", "Double DQN"), ("dueling", "Dueling DQN"))
DQN = ("dqn", "double", "dueling")


def load(path):
    return [r for r in csv.DictReader(open(path, encoding="utf-8-sig")) if r["suite"] == "main_test"]


def val(r, key):
    """Return (value, used_fallback)."""
    if key == "veh":
        if r["veh_delay_s"] not in ("", "None"):
            return float(r["veh_delay_s"]), False
        return float(r["veh_delay_completed_s"]), True
    if key == "ped":
        return (float(r["ped_mean_s"]), False) if r["ped_mean_s"] not in ("", "None") else (math.nan, True)
    return float(r[key]), False


def ci(xs):
    m = mean(xs)
    if len(xs) < 2 or any(math.isnan(x) for x in xs):
        return m, math.nan
    return m, T[len(xs) - 1] * stdev(xs) / math.sqrt(len(xs))


def units(rows, per, pol, key):
    """List of per-unit values (training seed for DQN family, test seed otherwise) and dagger flag."""
    rs = [r for r in rows if r["period"] == per and r["policy"] == pol]
    flag = False
    if pol in DQN:
        g = defaultdict(list)
        for r in rs:
            v, f = val(r, key)
            flag |= f
            g[r["train_seed"]].append(v)
        return [mean(v) for v in g.values()], flag
    out = []
    for r in rs:
        v, f = val(r, key)
        flag |= f
        out.append(v)
    return out, flag


def paired(rows, per, pol, ref, key):
    base = {r["test_seed"]: val(r, key)[0] for r in rows if r["period"] == per and r["policy"] == ref}
    g = defaultdict(list)
    for r in rows:
        if r["period"] == per and r["policy"] == pol:
            g[r["train_seed"]].append(val(r, key)[0] - base[r["test_seed"]])
    m, h = ci([mean(v) for v in g.values()])
    return m, m - h, m + h


def verdict(rows, per, pol, ref):
    v = paired(rows, per, pol, ref, "veh")
    p = paired(rows, per, pol, ref, "ped")
    ok = v[2] < 0 and not p[1] > 0
    return ok, v, p


def fmt_ci(m, h, dagger=False, nd=1):
    s = f"{m:.{nd}f}" + (" ± " + f"{h:.{nd}f}" if not math.isnan(h) else "")
    return s + ("†" if dagger else "")


def fmt_diff(x):
    return f"{x[0]:+.1f} [{x[1]:+.1f}, {x[2]:+.1f}]"


def main():
    new, old = load(sys.argv[1]), load(sys.argv[2])
    print("# 1205 + 사용자 수요(12-05) 재학습 결과\n")
    print("값: 평균 ± 95% CI 반폭. DQN 3종은 학습 시드 3개 단위, 기준선은 시험 시드 5개 단위. "
          "판정은 같은 시험 시드끼리 짝 차이(학습 시드 단위, n = 3)에 D-C 규칙을 적용했다. "
          "† = 미도착 차량이 있어 도착 차량만 평균.\n")
    for per, per_ko in PERIODS:
        rates = {r["rates"] for r in new if r["period"] == per}
        print(f"## {per_ko} (수요 {', '.join(sorted(rates))})\n")
        print("| 정책 | 차량 지체(초) | 보행 대기(초) | 인원 지체(초) | 처리량(대) | 미도착(대) | vs 고정 | vs 감응 3초 | 원래 수요에서 vs 고정 / vs 감응 3초 |")
        print("|---|---|---|---|---|---|---|---|---|")
        for pol, ko in POLS:
            cells = []
            for key in ("veh", "ped", "person_delay_s", "throughput", "unfinished_v"):
                xs, dag = units(new, per, pol, key)
                nd = 0 if key in ("throughput",) else 1
                cells.append(fmt_ci(*ci(xs), dagger=dag, nd=nd) if key != "unfinished_v" else f"{mean(xs):.1f}")
            if pol in DQN:
                a = verdict(new, per, pol, "fixed")
                b = verdict(new, per, pol, "actuated_3s")
                oa = verdict(old, per, pol, "fixed")
                ob = verdict(old, per, pol, "actuated_3s")
                vs_f = ("**낫다**" if a[0] else "아님") + f"<br>차량 {fmt_diff(a[1])}<br>보행 {fmt_diff(a[2])}"
                vs_a = ("**낫다**" if b[0] else "아님") + f"<br>차량 {fmt_diff(b[1])}<br>보행 {fmt_diff(b[2])}"
                was = f"{'낫다' if oa[0] else '아님'} / {'낫다' if ob[0] else '아님'}"
            else:
                vs_f = vs_a = was = "–"
            print(f"| {ko} | " + " | ".join(cells) + f" | {vs_f} | {vs_a} | {was} |")
        print()


if __name__ == "__main__":
    main()

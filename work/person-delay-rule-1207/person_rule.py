"""Person-delay verdicts (training-seed unit, paired diff CI hi < 0) for several vehicle occupancies.
person = (O*Nv*dv + Np*dp) / (O*Nv + Np), as smdp_env.compute_person_delay.
usage: python person_rule.py LABEL=CSV ..."""
import csv, math, sys
from collections import defaultdict
from statistics import mean, stdev
T = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776}
def person(r, o):
    nv, npp, dv, dp = float(r["vehicles"]), float(r["people"]), float(r["veh_delay_s"]), float(r["ped_mean_s"])
    return (o * nv * dv + npp * dp) / (o * nv + npp)
def verdict(rows, per, pol, ref, o):
    base = {r["test_seed"]: person(r, o) for r in rows if r["period"] == per and r["policy"] == ref}
    g = defaultdict(list)
    for r in rows:
        if r["period"] == per and r["policy"] == pol:
            g[r["train_seed"]].append(person(r, o) - base[r["test_seed"]])
    xs = [mean(v) for v in g.values()]
    m = mean(xs); h = T[len(xs) - 1] * stdev(xs) / math.sqrt(len(xs))
    return m + h < 0, m
OS = (1.0, 1.2, 1.25, 1.5)
REFS = ("fixed", "actuated_5s", "actuated_3s")
for arg in sys.argv[1:]:
    lab, path = arg.split("=", 1)
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8-sig")) if r["suite"] == "main_test"]
    share = {}
    for per in ("am", "pm", "night"):
        r0 = [r for r in rows if r["period"] == per and r["policy"] == "fixed"][0]
        nv, npp = float(r0["vehicles"]), float(r0["people"])
        share[per] = round(100 * npp / (1.25 * nv + npp), 1)
    print(f"## {lab}  (보행자 몫 %, O=1.25: {share})")
    print("| O_v | vs 고정 | vs 감응 5초 | vs 감응 3초 |")
    for o in OS:
        cnt = [sum(verdict(rows, per, pol, ref, o)[0] for per in ("am", "pm", "night") for pol in ("dqn", "double", "dueling")) for ref in REFS]
        print(f"| {o} | " + " | ".join(map(str, cnt)) + " |")

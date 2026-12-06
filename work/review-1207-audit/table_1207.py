"""1207 main_test: per-policy means and D-C verdicts (training-seed unit, n=5) vs fixed / act3 / act5.
usage: python table_1207.py EVAL_CSV"""
import sys
from pathlib import Path
from statistics import mean
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "1205-userdemand-20261206" / "scripts"))
import compare_userdemand as c
rows = c.load(sys.argv[1])
REFS = (("fixed", "고정"), ("actuated_3s", "감응3"), ("actuated_5s", "감응5"))
print("| 시간대 | 정책 | 차량 지체 | 보행 대기 | shield % | vs 고정 (차량 / 보행) | vs 감응3 | vs 감응5 |")
print("|---|---|---|---|---|---|---|---|")
for per, ko in c.PERIODS:
    for pol, pko in c.POLS:
        v = c.fmt_ci(*c.ci(c.units(rows, per, pol, "veh")[0]))
        p = c.fmt_ci(*c.ci(c.units(rows, per, pol, "ped")[0]))
        sh = mean(float(r["shield_rate_pct"]) for r in rows if r["period"] == per and r["policy"] == pol)
        cells = []
        if pol in c.DQN:
            for ref, _ in REFS:
                ok, dv, dp = c.verdict(rows, per, pol, ref)
                cells.append(("**낫다** " if ok else "아님 ") + f"{c.fmt_diff(dv)} / {dp[0]:+.1f}")
        else:
            cells = ["–"] * 3
        print(f"| {ko} | {pko} | {v} | {p} | {sh:.1f} | " + " | ".join(cells) + " |")

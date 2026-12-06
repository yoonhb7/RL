"""Which (period, model, baseline) verdicts hold in every run, and how many seed-runs collapse (veh delay > 150 s).
usage: python robust_cells.py LABEL=CSV ..."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "1205-userdemand-20261206" / "scripts"))
import compare_userdemand as c
runs = [a.split("=", 1) for a in sys.argv[1:]]
data = {k: c.load(p) for k, p in runs}
REFS = (("fixed", "고정"), ("actuated_3s", "감응 3초"), ("actuated_5s", "감응 5초"))
print("| 시간대 | 모델 | " + " | ".join(r for _, r in REFS) + " |\n|---|---|---|---|---|")
for per, pko in c.PERIODS:
    for pol, ko in c.POLS:
        if pol not in c.DQN:
            continue
        cells = []
        for ref, _ in REFS:
            n = sum(c.verdict(data[k], per, pol, ref)[0] for k, _ in runs)
            cells.append(f"{n}/{len(runs)}")
        print(f"| {pko} | {ko} | " + " | ".join(cells) + " |")
print("\n| 실행 | 차량 지체 > 150초인 DQN 시험 실행 수 (출근·퇴근, 150회 중) |\n|---|---|")
for k, _ in runs:
    n = sum(1 for r in data[k] if r["policy"] in c.DQN and r["period"] in ("am", "pm") and float(r["veh_delay_s"]) > 150)
    print(f"| {k} | {n} |")

"""1207 shield on/off comparison on main_test (original, A stored models off, B retrain off, C retrain on).

usage: python compare_noshield.py LABEL=CSV [LABEL=CSV ...] > comparison.md  (first one is the reference for the baseline check)
Statistics and D-C rule from work/1205-userdemand-20261206/scripts/compare_userdemand.py
(training-seed unit, n = 5; baselines test-seed unit, n = 5).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "1205-userdemand-20261206" / "scripts"))
import compare_userdemand as c  # noqa: E402

REFS = (("fixed", "고정"), ("actuated_3s", "감응 3초"), ("actuated_5s", "감응 5초"))


def cell(rows, per, pol, ref):
    ok, v, p = c.verdict(rows, per, pol, ref)
    return ok, ("**낫다** " if ok else "아님 ") + f"{c.fmt_diff(v)} / 보행 {p[0]:+.1f}"


def main():
    RUNS = [tuple(a.split("=", 1)) for a in sys.argv[1:]]
    data = {k: c.load(p) for k, p in RUNS}
    RUNS = [(k, k) for k, _ in RUNS]
    # baselines must be identical across runs (same code path, no agent)
    for per, _ in c.PERIODS:
        for pol in ("fixed", "actuated_3s", "actuated_5s"):
            vals = [sorted(c.units(data[k], per, pol, "veh")[0]) for k, _ in RUNS]
            assert all(v == vals[0] for v in vals), (per, pol, vals)
    print("# `1207` 안전 규칙 켬/끔 비교 (시험 시드 8101–8105)\n")
    print("차이 = DQN − 기준선(초), [ ] = 95% CI, 학습 시드 5개 단위. 판정 = D-C 규칙. "
          "기준선 세 개는 모든 실행에서 같음을 확인했다.\n")
    counts = {k: {r: 0 for r, _ in REFS} for k, _ in RUNS}
    for per, per_ko in c.PERIODS:
        print(f"## {per_ko}\n")
        print("| 모델 | 실행 | 차량 지체 | 보행 대기 | vs 고정 | vs 감응 3초 | vs 감응 5초 |")
        print("|---|---|---|---|---|---|---|")
        for pol, ko in c.POLS:
            if pol not in c.DQN:
                continue
            for k, label in RUNS:
                rows = data[k]
                v = c.fmt_ci(*c.ci(c.units(rows, per, pol, "veh")[0]))
                p = c.fmt_ci(*c.ci(c.units(rows, per, pol, "ped")[0]))
                cells = []
                for ref, _ in REFS:
                    ok, txt = cell(rows, per, pol, ref)
                    counts[k][ref] += ok
                    cells.append(txt)
                print(f"| {ko} | {label} | {v} | {p} | " + " | ".join(cells) + " |")
        base = " · ".join(f"{ko} {c.fmt_ci(*c.ci(c.units(data[RUNS[0][0]], per, pol, 'veh')[0]))}"
                          for pol, ko in c.POLS if pol not in c.DQN)
        print(f"\n기준선 차량 지체: {base}\n")
    print("## \"낫다\" 개수 (9개 중)\n")
    print("| 실행 | vs 고정 | vs 감응 3초 | vs 감응 5초 |")
    print("|---|---|---|---|")
    for k, label in RUNS:
        print(f"| {label} | " + " | ".join(str(counts[k][r]) for r, _ in REFS) + " |")


if __name__ == "__main__":
    main()

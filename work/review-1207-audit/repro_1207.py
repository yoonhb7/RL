"""Re-run a few stored V2 evaluation rows of branch 1207 and compare metric by metric."""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import dqn_v2_study as d

KEYS = ["veh_delay_s", "ped_mean_s", "person_delay_s", "throughput", "switches", "shield_rate_pct", "demand_sha256"]
CASES = [("night", "fixed", None, 0), ("night", "actuated_3s", None, 0), ("night", "double", "night_double_s45", 45),
         ("am", "fixed", None, 0), ("am", "double", "am_double_s42", 42), ("pm", "double", "pm_double_s46", 46)]

def task(case):
    per, pol, model, s = case
    run_pol = "agent" if model else pol
    mp = str(Path("results_dqn_v2/models") / model / "model.pt") if model else None
    return case, d._eval_worker(("main_test", per, per, pol, run_pol, mp, s, 8101, None, 1.0, (75, 15, 10)))

stored = list(csv.DictReader(open("results_dqn_v2/evaluation/evaluation_dqn_v2_all.csv", encoding="utf-8-sig")))
with ProcessPoolExecutor(6) as pool:
    for case, m in pool.map(task, CASES):
        per, pol, model, s = case
        row = [r for r in stored if r["suite"] == "main_test" and r["period"] == per and r["policy"] == pol
               and r["test_seed"] == "8101" and r["train_seed"] == str(s)]
        assert len(row) == 1, (case, len(row))
        out = []
        for k in KEYS:
            a, b = m.get(k), row[0][k]
            same = str(a) == b if k == "demand_sha256" else abs(float(a) - float(b)) < 1e-6
            out.append(f"{k}={a if k!='demand_sha256' else str(a)[:8]} vs {b if k!='demand_sha256' else b[:8]} {'OK' if same else 'DIFF'}")
        print(per, pol, s, "|", "; ".join(out), flush=True)

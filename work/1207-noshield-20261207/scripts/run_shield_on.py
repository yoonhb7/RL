"""Control: branch 1207 (dc7b2ae) retrained and evaluated on this server with the shield ON (code unchanged).
Only OUT_DIR is redirected. Same runner logic as run_noshield.py, without the shield patch.

usage: python run_shield_on.py SRC_DIR OUT_DIR {train|eval} [workers]
"""
import argparse, sys
from pathlib import Path

SRC, OUT, CMD = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 23
sys.path.insert(0, str(SRC))
import dqn_v2_study as d  # noqa: E402

d.OUT_DIR = OUT
OUT.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    assert d.apply_safe_rl_shield.__name__ == "apply_safe_rl_shield"
    args = argparse.Namespace(episodes=60, workers=WORKERS)
    {"train": d.cmd_train, "eval": d.cmd_eval}[CMD](args)

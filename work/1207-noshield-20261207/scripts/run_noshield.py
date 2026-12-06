"""Run branch 1207 (commit dc7b2ae) V2 DQN study with the Safe-RL shield switched off.

Only change: dqn_v2_study.apply_safe_rl_shield is replaced by a no-op that returns the
agent's own action (never fires). The shield is used only in greedy runs
(run_dqn_v2_episode with policy "agent": checkpoint validation and test), never in
training, so:
  - eval  : the 1207 models (selected by shielded validation) evaluated without shield.
  - train : retraining with unshielded validation; training transitions are unchanged,
            only the checkpoint choice can differ.
Everything else (demand, network, state, action, reward, hyper-parameters, 60 episodes,
seeds 42-46, validation 7301-7302, test 8101-8105, robustness suite) is 1207 as committed.

usage: python run_noshield.py SRC_DIR OUT_DIR {check|train|eval} [workers]
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SRC, OUT, CMD = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 23
sys.path.insert(0, str(SRC))

import dqn_v2_study as d  # noqa: E402

ORIGINAL_SHIELD = d.apply_safe_rl_shield


def no_shield(env, act, mask):
    return act, False


d.apply_safe_rl_shield = no_shield
d.OUT_DIR = OUT
OUT.mkdir(parents=True, exist_ok=True)


def _child_view(_):
    import dqn_v2_study as d2
    return d2.apply_safe_rl_shield.__name__, str(d2.OUT_DIR), d2.TRAIN_SEEDS


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        seen = list(ex.map(_child_view, range(2)))
    assert all(s[0] == "no_shield" and s[1] == str(OUT) for s in seen), seen
    print("workers see:", seen[0], flush=True)
    if CMD == "check":
        sys.exit(0)
    (OUT / "shield_override.json").write_text(json.dumps(
        {"source_commit": (SRC.parent.parent / "SOURCE_COMMIT.txt").read_text().strip(),
         "apply_safe_rl_shield": "no-op (returns agent action, never fires)"}, indent=2))
    args = argparse.Namespace(episodes=60, workers=WORKERS)
    if CMD == "train":
        d.cmd_train(args)
    elif CMD == "eval":
        d.cmd_eval(args)
    else:
        raise SystemExit(f"unknown command {CMD}")

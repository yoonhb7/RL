"""Training-episode returns of the baselines, on exactly the training episodes of branch 1207.

For every trained model (period x family x seed) and every training episode, rebuild the
episode demand the way dqn_v2_study._train_worker does (same RNG for the +-12 % vehicle and
+-15 % pedestrian scaling, same ep_seed, same SUMO command, warm-up 300 s, 1,800 s window)
and run fixed / actuated_3s / actuated_5s, summing the training reward
(-(sum lane delay rate + pending + waiting peds) / 100 per second) over the same window.

usage: python baseline_returns.py STUDY_DIR OUT_CSV [workers]
"""
import csv
import random
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

STUDY, OUT = Path(sys.argv[1]), Path(sys.argv[2])
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 23
sys.path.insert(0, str(STUDY))
import dqn_v2_study as d  # noqa: E402
import field_env as fe  # noqa: E402
import field_net as fn  # noqa: E402
import smdp_env as se  # noqa: E402

EPISODES = 60
POLICIES = ("fixed", "actuated_3s", "actuated_5s")


def episode_specs(period, family, seed):
    """Replicates the demand draw of _train_worker (no other RNG consumer uses this generator)."""
    base_rates = list(fn.FIELD_DEMAND_NESW[period])
    ped_rate = fn.FIELD_PED_RATE[period]
    rng = random.Random(seed * 389 + {"am": 1, "pm": 2, "night": 3}[period] * 47 + d.FAMILIES.index(family) * 13)
    for ep in range(1, EPISODES + 1):
        if ep > 4:
            rates = [max(80, int(round(r * rng.uniform(0.88, 1.12) / 10) * 10)) for r in base_rates]
            p_rate = max(12, int(round(ped_rate * rng.uniform(0.85, 1.15))))
        else:
            rates, p_rate = list(base_rates), ped_rate
        ep_seed = seed * 6000 + {"am": 0, "pm": 700, "night": 1400}[period] + ep
        yield ep, rates, p_rate, ep_seed


def cost(env):
    return sum(env.arm_delay_rate) + len(env.pending) + sum(len(g) for g in env.ped_groups)


def run(task):
    period, family, seed, ep, rates, p_rate, ep_seed, policy = task
    layout = fn.network_layout()
    warmup, dur = 300, 1800
    with tempfile.TemporaryDirectory() as td:
        rou = Path(td) / "train.rou.xml"
        vp, pp, _ = fe.make_field_demand(rou, rates, p_rate, fn.FIELD_PED_PATTERN[period], ep_seed, warmup, dur, layout)
        cmd = ["-n", str(fn.NET), "-r", str(rou), "--seed", str(ep_seed),
               "--no-step-log", "true", "--duration-log.disable", "true", "--no-warnings", "true",
               "--time-to-teleport", "-1", "--collision.action", "warn",
               "--pedestrian.striping.jamtime.crossing", "-1"]
        ret = 0.0
        with fe.open_sumo(cmd, gui=False) as conn:
            mode = "rl" if policy == "actuated_3s" else policy
            env = se.SMDPEpisode(conn, layout, vp, pp, period, warmup, dur, tier="t1", mode=mode, decision_s=d.DEC_S)
            horizon = warmup + dur
            while env.time < warmup:
                env._tick_one_second(full_zones=(env.time == warmup - 1))
            if policy == "actuated_3s":
                while env.time < horizon:  # same rule as run_dqn_v2_episode, same step function as training
                    mask = d.phase_aligned_mask(env)
                    if not mask[1]:
                        act = 0
                    elif not mask[0]:
                        act = 1
                    elif env.arm_z1[env.phase] == 0 and (
                            sum(env.arm_v[i] for i in range(4) if i != env.phase) > 0
                            or sum(len(g) for g in env.ped_groups) > 0):
                        act = 1
                    else:
                        act = 0
                    r, _ = d.step_aligned_3s(env, act, horizon)
                    ret += r
            else:  # body of SMDPEpisode.run_baseline_loop, with the training reward summed per second
                dec_interval = 5 if env.mode == "actuated_5s" else 2
                while env.time < horizon:
                    if env.mode != "fixed" and env.transition == 0:
                        eff_min, eff_max = env._effective_min_green(), env._effective_max_green()
                        if env.elapsed >= eff_max:
                            env._start_switch((env.phase + 1) % 4)
                        elif env.elapsed >= eff_min and ((env.elapsed - eff_min) % dec_interval == 0):
                            if env.arm_z1[env.phase] == 0:
                                if sum(env.arm_v[i] for i in range(4) if i != env.phase) > 0 or sum(len(g) for g in env.ped_groups) > 0:
                                    env._start_switch((env.phase + 1) % 4)
                    env._tick_one_second(full_zones=False)
                    ret += -cost(env) / 100.0
    return period, family, seed, ep, policy, round(ret, 2), sum(rates), p_rate


if __name__ == "__main__":
    tasks = [(p, f, s, ep, rates, pr, es, pol)
             for p in ("am", "pm", "night") for f in d.FAMILIES for s in d.TRAIN_SEEDS
             for ep, rates, pr, es in episode_specs(p, f, s) for pol in POLICIES]
    if len(sys.argv) > 4 and sys.argv[4] == "smoke":
        tasks = [t for t in tasks if t[1] == "dqn" and t[2] == 42 and t[3] in (1, 30)]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh, ProcessPoolExecutor(WORKERS) as ex:
        w = csv.writer(fh)
        w.writerow(["period", "family", "train_seed", "episode", "policy", "return", "veh_per_h", "ped_per_h"])
        for i, row in enumerate(ex.map(run, tasks, chunksize=4), 1):
            w.writerow(row)
            if i % 500 == 0:
                print(f"{i}/{len(tasks)}", flush=True)
    print("done", len(tasks), flush=True)

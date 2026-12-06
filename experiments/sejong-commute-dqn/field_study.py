"""Matched-input benchmark on the four observed stages at Children's Grand Park Station."""

import hashlib
from dataclasses import asdict
import json
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree as ET

from detector_control import (DETECTOR_RANGE_M, OBS_SIZE as DETECTOR_OBS_SIZE, PASSAGE_GAP_S, ControlSettings,
                              DetectorEpisode, build_stopline_yield_network, detector_layout, timing_limits,
                              write_passage_detectors)
from environment import PED_WEIGHT, REWARD_SCALE, open_sumo
from field_control import FieldEpisode, MAX_GREEN, OBS_SIZE, ORDER, field_layout, intervals
from field_signal import link_passages, write_program
from run import ALGORITHMS, BASELINES, DRAIN, load_agent, prepare, train, train_demand_seed, write_csv
from scenario import ARMS, DECISION, NET, ROOT, field_rates, make_demand, network_layout
from sensor_plan import NEAR_M, QUEUE_TAIL_LIMITS_M, SAMPLE_S, UPSTREAM_M, west_signal_distance, write_area_plan
from west_model import gated_routes, make_network, read_clock, signal_program


PRIMARY = ("am560", "pm", "night")
CASES = (*PRIMARY, "am180")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model_schema(settings=None):
    schema = dict(version=3, obs=OBS_SIZE, order=ORDER, decision=DECISION, maximum=MAX_GREEN,
                observation="NSEW queues, vehicles, crossing counts, oldest waits; NSEW phase, timer, clearance, pending",
                actions=["hold", "advance"], pedestrian_entry="G", reward="A",
                ped_weight=PED_WEIGHT, reward_scale=REWARD_SCALE, net_sha256=digest(NET),
                signal_sha256=digest(ROOT / "field_signal_plan.csv"),
                upstream_sha256=digest(ROOT / "west_clock.csv"))
    if settings is not None:
        schema.update(version=4, obs=DETECTOR_OBS_SIZE, decision=settings.decision_seconds,
                      maximum=settings.max_green_factor, detector_range_m=DETECTOR_RANGE_M,
                      passage_gap_s=PASSAGE_GAP_S, control_settings=asdict(settings),
                      observation="NSEW detector stopped/total density, crossing counts/waits, phase and timers",
                      reward="stationary-vehicles-plus-waiting-pedestrians", ped_weight=1.0,
                      bootstrap_at_time_limit=True)
        if settings.right_turn_stopline or settings.observe_upstream:
            schema.update(version=5, obs=DETECTOR_OBS_SIZE + 4 * settings.observe_upstream,
                          observation=schema["observation"] + (", NSEW upstream queue density"
                                                               if settings.observe_upstream else ""))
        else:
            # Keep earlier detector-only checkpoints compatible.
            schema["control_settings"].pop("observe_upstream")
            schema["control_settings"].pop("right_turn_stopline")
        if settings.explicit_sensors:
            schema.update(version=6, sampling_seconds=SAMPLE_S, detector_range_m=NEAR_M,
                          upstream_detector_end_m=UPSTREAM_M,
                          observation="E2 NSEW near stopped/total and upper stopped; nearest crosswalk entrance; live timers")
        else:
            # Preserve the schema keys of checkpoints made before the explicit E2 regions.
            schema["control_settings"].pop("explicit_sensors")
        if settings.upstream_limits_m:
            schema.update(version=7, upstream_detector_end_m=settings.upstream_limits_m,
                          upstream_normalization="version-6 detector lane metres / 7.5")
        else:
            schema["control_settings"].pop("upstream_limits_m")
    return schema


def period_of(case):
    if case not in CASES:
        raise ValueError(f"Unknown field scenario {case}")
    return "am" if case.startswith("am") else case


def demand_rates(case):
    rates = list(field_rates(period_of(case)))
    if case == "am180":
        rates[ARMS.index("W")] = 180
    return rates


def setup_inputs(folder, settings=None):
    folder.mkdir(parents=True, exist_ok=False)
    net = make_network(folder)
    if settings is not None and settings.right_turn_stopline:
        build_stopline_yield_network(NET, folder / "site.net.xml")
        build_stopline_yield_network(net, net)
    else:
        shutil.copyfile(NET, folder / "site.net.xml")
    west_limit = west_signal_distance(net, field_layout(net)) if settings is not None and settings.explicit_sensors else None
    for period in ("am", "pm", "night"):
        target = folder / period
        target.mkdir()
        if period == "pm":
            write_program(target / "field.add.xml", period, "protected", folder / "site.net.xml")
        else:
            clock = read_clock(ROOT / "west_clock.csv", period)
            signal_program(target, period, net, clock)
        if settings is not None:
            used_net = folder / "site.net.xml" if period == "pm" else net
            timing_limits(period, used_net, settings)
            layout = field_layout(used_net)
            _, _, lanes = detector_layout(used_net, layout)
            write_passage_detectors(target / "passage.add.xml", lanes)
            if settings.explicit_sensors:
                write_area_plan(target, used_net, layout, west_limit, settings.upstream_limits_m)


def route_path(folder, case, seed):
    return folder / case / f"{seed}.rou.xml"


def build_routes(folder, case, seed, warmup, duration):
    period = period_of(case)
    path = route_path(folder, case, seed)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    rates = field_rates(period)
    make_demand(path, period, sum(rates), "even" if period == "night" else "burst",
                seed, warmup, duration, network_layout(), rates)
    if case == "am180":
        # Thin the same AM vehicle draw so all other arms and every pedestrian stay paired.
        tree = ET.parse(path)
        rng = random.Random(seed + 3_000_000)
        for bucket, length in enumerate((warmup, duration)):
            west = [v for v in tree.findall("vehicle") if v.get("id").startswith(f"v{bucket}_W_")]
            keep = min(len(west), round(180 * length / 3600))
            for car in rng.sample(west, len(west) - keep):
                tree.getroot().remove(car)
        tree.write(path, encoding="UTF-8", xml_declaration=True)
    if period != "pm":
        gated_routes(path, read_clock(ROOT / "west_clock.csv", period), 1.0, seed)


@contextmanager
def simulation(inputs, case, seed, warmup, duration, policy, folder, outputs=False, gui=False, settings=None):
    folder.mkdir(parents=True, exist_ok=True)
    period = period_of(case)
    net = inputs / ("site.net.xml" if period == "pm" else "west.net.xml")
    program = inputs / period / "field.add.xml"
    route = route_path(inputs, case, seed)
    tree = ET.parse(route)
    plans = [{v.get("id"): float(v.get("depart")) for v in tree.findall(tag)}
             for tag in ("vehicle", "person")]
    additional = [program]
    if settings is not None:
        additional.append(inputs / period / "passage.add.xml")
    area_plan = None
    if settings is not None and settings.explicit_sensors:
        area_plan = json.loads((inputs / period / "sensor_plan.json").read_text(encoding="utf-8"))
        additional.append(inputs / period / "area.add.xml")
    args = ["-n", str(net), "-r", str(route), "--seed", str(seed), "--additional-files", ",".join(map(str, additional)),
            "--no-step-log", "true", "--duration-log.disable", "true", "--time-to-teleport", "-1",
            "--collision.action", "warn", "--collision.check-junctions", "true",
            "--pedestrian.striping.jamtime.crossing", "-1", "--error-log", str(folder / "warnings.log")]
    if area_plan:
        args += ["--step-length", str(area_plan["sample_seconds"])]
    if outputs:
        args += ["--tripinfo-output", str(folder / "trips.xml"), "--tripinfo-output.write-unfinished",
                 "--vehroute-output", str(folder / "vehicle_edges.xml"), "--vehroute-output.internal",
                 "--vehroute-output.exit-times", "--vehroute-output.write-unfinished",
                 "--collision-output", str(folder / "collisions.xml")]
    if gui:
        args += ["--start", "--quit-on-end", "--delay", "45"]
    with open_sumo(args, gui) as connection:
        if period != "pm":
            connection.trafficlight.setProgram("W_21672", "west-observed")
        layout = field_layout(net)
        common = (connection, layout, *plans, warmup, duration, policy == "fixed")
        if settings is None:
            yield FieldEpisode(*common, intervals(period, program))
        else:
            detectors = detector_layout(net, layout)
            yield DetectorEpisode(*common, period, net, program, detectors, settings, area_plan)


def audit_pedestrian_labels(env, folder):
    crossing_arms = {crossing: arm for arm, crossing in env.layout["crossings"].items()}
    rows = []
    for person in sorted(env.person_plan):
        if not env.measured(person, env.person_plan[person]):
            continue
        assigned = env.assigned_crossings.get(person)
        detected = ARMS[assigned] if assigned is not None else ""
        actual = crossing_arms.get(env.first_crossing.get(person), "")
        rows.append(dict(person=person, detected_crossing=detected, actual_first_crossing=actual,
                         wait_s=env.ped_wait.get(person)))
    if rows:
        write_csv(folder / "pedestrian_detection.csv", rows)
    comparable = [r for r in rows if r["detected_crossing"] and r["actual_first_crossing"]]
    return dict(pedestrian_labels_checked=len(comparable),
                pedestrian_label_errors=sum(r["detected_crossing"] != r["actual_first_crossing"]
                                            for r in comparable))


def evaluate(inputs, case, seed, policy, tr_seed, agent, warmup, duration, folder, gui=False, settings=None):
    sensor_trace = []
    with simulation(inputs, case, seed, warmup, duration, policy, folder, outputs=True,
                    gui=gui, settings=settings) as env:
        prepare(env)
        initial = [env.c.trafficlight.getPhase("J"), env.elapsed, env.observations().tolist(),
                   sorted(env.c.vehicle.getIDList()), sorted(env.active_people), sorted(env.pending)]
        initial_hash = hashlib.sha256(json.dumps(initial).encode()).hexdigest()
        eligible = advances = 0
        first_choices = first_advances = 0
        previous_stage = None
        pending_at_end = 0
        limit = env.end + DRAIN
        while env.time < limit:
            action = 0
            if policy == "rule":
                action = env.rule()
            elif policy in ALGORITHMS:
                action = agent.act(env.observations(), env.mask())
            if env.time < env.end and settings is not None and settings.explicit_sensors:
                sensor_trace.append(dict(**env.sensor_snapshot(), advance_allowed=int(env.mask()[1]),
                                         requested_advance=action))
            if env.time < env.end and policy != "fixed":
                if env.mask()[1]:
                    eligible += 1
                    stage = env.interval.arm, env.time - env.elapsed
                    if stage != previous_stage:
                        first_choices += 1
                        first_advances += action
                        previous_stage = stage
                advances += action
            env.step(action, "A", env.end if env.time < env.end else limit)
            if env.time == env.end and settings is not None:
                pending_at_end = sum(v.startswith("v1_") for v in env.pending)
            if (env.time >= env.end and len(env.arrival) == len(env.vehicle_plan)
                    and len(env.arrived_people) == len(env.person_plan)):
                break
        metrics = env.metrics()
        waits = [wait for p, wait in env.ped_wait.items() if p.startswith("p1_")]
        metrics["ped_max_s"] = max(waits) if waits and not metrics["uncrossed_p"] else None
        if settings is not None:
            metrics.update(vehicle_stop_seconds=env.queue_seconds,
                           pedestrian_wait_seconds=env.pedestrian_wait_seconds,
                           equal_wait_seconds=env.queue_seconds + env.pedestrian_wait_seconds,
                           residual_crossing_starts=env.residual_crossing_starts,
                           pending_vehicles_at_hour=pending_at_end,
                           release_after_hour=sum(v.startswith("v1_") and t >= env.end
                                                  for v, t in env.vehicle_plan.items()),
                           first_choices=first_choices, first_advances=first_advances)
        if sensor_trace:
            metrics.update(audit_pedestrian_labels(env, folder))
    if sensor_trace:
        write_csv(folder / "sensor_trace.csv", sensor_trace)
    metrics.update(link_passages(folder, folder / "trips.xml", warmup, warmup + duration))
    if settings is not None:
        delays = [float(t.get("departDelay")) for t in ET.parse(folder / "trips.xml").iter("tripinfo")
                  if t.get("id").startswith("v1_") and float(t.get("depart")) >= 0]
        metrics.update(vehicles_never_inserted=metrics["vehicles"] - len(delays),
                       depart_delay_mean_s=sum(delays) / len(delays) if delays else None,
                       depart_delay_max_s=max(delays, default=None))
    with (folder / "warnings.log").open() as f:
        metrics["ped_overlap_warnings"] = sum("Collision of person" in line and "and person" in line for line in f)
    metrics["junction_collisions"] = len(ET.parse(folder / "collisions.xml").findall("collision"))
    return dict(case=case, period=period_of(case), policy=policy, tr_seed=tr_seed, demand_seed=seed,
                **dict(zip([f"q_{a}" for a in ARMS], demand_rates(case))),
                demand_sha256=digest(route_path(inputs, case, seed)), warmup_sha256=initial_hash,
                eligible_decisions=eligible, requested_advances=advances, **metrics)


def training_cases():
    return [(case, sum(demand_rates(case)), "even" if case == "night" else "burst") for case in PRIMARY]


def settings_for(schema):
    if schema["version"] == 4:
        return ControlSettings(**schema["control_settings"], observe_upstream=False, right_turn_stopline=False)
    return ControlSettings(**schema["control_settings"]) if schema["version"] in (5, 6, 7) else None


def run_policy(task):
    inputs, out, policy, seed, cfg = task
    out.mkdir(parents=True, exist_ok=False)
    warmup, duration = cfg["warmup_s"], cfg["horizon_s"]
    settings = settings_for(cfg["schema"])
    agent = None
    if policy in ALGORITHMS:
        def open_training(case, demand_seed):
            return simulation(inputs, case, demand_seed, warmup, duration, policy, out / "training", settings=settings)
        train(out, policy, "A", seed, cfg["episodes"], warmup, duration, training_cases(),
              open_training, cfg["schema"], exploration_episodes=cfg.get("exploration_episodes"))
        agent, _ = load_agent(out / "model.pt", cfg["schema"])
    rows = [evaluate(inputs, case, demand_seed, policy, seed, agent, warmup, duration,
                     out / f"{case}-{demand_seed}", settings=settings)
            for case in CASES for demand_seed in cfg["evaluation_seeds"]]
    write_csv(out / "evaluation.csv", rows)
    return rows


def benchmark(args, algorithms=ALGORITHMS):
    for seeds in (args.train_seeds, args.demand_seeds):
        if len(set(seeds)) != len(seeds) or min(seeds) < 0:
            raise ValueError("Use unique nonnegative seeds")
    training = set()
    for seed in args.train_seeds:
        combinations = training_cases()
        random.Random(seed + 731).shuffle(combinations)
        for k in range(args.episodes):
            training.add((combinations[k % len(combinations)][0], train_demand_seed(seed, k)))
    if set(args.demand_seeds).intersection(s for _, s in training):
        raise ValueError("Evaluation demand seeds overlap with training")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Choose an empty results directory: {out}")
    inputs = out / "inputs"
    settings = None if getattr(args, "field_v3", False) else ControlSettings(
        explicit_sensors=not getattr(args, "field_v5", False),
        upstream_limits_m=QUEUE_TAIL_LIMITS_M if getattr(args, "queue_tail_sensors", False) else None,
        **{key: getattr(args, key) for key in ("decision_seconds", "max_green_factor", "observe_upstream", "right_turn_stopline")
           if getattr(args, key, None) is not None})
    setup_inputs(inputs, settings)
    cfg = dict(study="field-four-stage", schema=model_schema(settings), episodes=args.episodes,
               train_seeds=args.train_seeds, evaluation_seeds=args.demand_seeds,
               warmup_s=args.warmup, horizon_s=args.duration, drain_limit_s=DRAIN,
               training_cases=PRIMARY, evaluation_rates_NESW={c: demand_rates(c) for c in CASES})
    if settings is not None and settings.explicit_sensors:
        cfg["sensor_plan_sha256"] = {p: digest(inputs / p / "sensor_plan.json") for p in ("am", "pm", "night")}
    if settings is not None:
        cfg["timing_limits"] = {p: timing_limits(p, inputs / ("site.net.xml" if p == "pm" else "west.net.xml"),
                                                 settings) for p in ("am", "pm", "night")}
    for case, seed in sorted(training | {(c, s) for c in CASES for s in args.demand_seeds}):
        build_routes(inputs, case, seed, args.warmup, args.duration)
    (out / "config.json").write_text(json.dumps(cfg, indent=2))
    tasks = [(inputs, out / p, p, None, cfg) for p in BASELINES]
    tasks += [(inputs, out / f"{p}-{s}", p, s, cfg) for p in algorithms for s in args.train_seeds]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [row for result in pool.map(run_policy, tasks) for row in result]
    for case in CASES:
        for seed in args.demand_seeds:
            group = [r for r in rows if (r["case"], r["demand_seed"]) == (case, seed)]
            identities = {(r["policy"], r["tr_seed"]) for r in group}
            matched = {(r["demand_sha256"], r["warmup_sha256"], r["vehicles"], r["people"]) for r in group}
            if len(identities) != len(tasks) or len(matched) != 1:
                raise ValueError(f"Unmatched policies, route files or starting states at {case}/{seed}")
    write_csv(out / "evaluation.csv", rows)
    print(f"{len(rows)} matched evaluations in {out}", flush=True)
    return rows


def replay_rule(args, cfg):
    if cfg["schema"] != model_schema(settings_for(cfg["schema"])):
        raise ValueError("Study uses another field schema")
    run_policy((args.study.resolve() / "inputs", args.out.resolve(), "rule", None, cfg))


def view(args):
    case = f"am{args.am_west}" if args.period == "am" else args.period
    out = args.out.resolve()
    from tempfile import TemporaryDirectory
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        inputs = Path(tmp) / "inputs"
        settings = None if args.field_v3 else ControlSettings(
            explicit_sensors=not args.field_v5,
            upstream_limits_m=QUEUE_TAIL_LIMITS_M if args.queue_tail_sensors else None)
        policy = "fixed" if args.policy == "site-fixed" else args.policy
        seed = agent = None
        if args.model:
            from run import load_learning
            torch, _, _ = load_learning()
            checkpoint = torch.load(args.model, map_location="cpu", weights_only=True)
            settings = settings_for(checkpoint["schema"])
            agent, metadata = load_agent(args.model, model_schema(settings))
            policy, seed = metadata["algorithm"], metadata["seed"]
        setup_inputs(inputs, settings)
        build_routes(inputs, case, args.seed, args.warmup, args.duration)
        print(evaluate(inputs, case, args.seed, policy, seed, agent, args.warmup, args.duration, out,
                       gui=True, settings=settings))


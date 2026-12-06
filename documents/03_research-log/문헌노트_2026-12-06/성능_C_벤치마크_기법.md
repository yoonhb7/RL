# Performance reader C: benchmarks, robustness and technique papers (2026-12-06)

Brief: `읽기_지침_성능.md` (same folder). Question: what let papers' RL beat fixed-time / actuated / max-pressure, and which of those levers are legitimately available at 어린이대공원역 (fixed-order 4-stage split phasing, pedestrian-driven min greens 30-35 s, coordinated 170/150 s corridor, stationary 1 h test demand, field plan as fixed baseline)?

Method: every PDF was extracted with `pdftotext -layout` (plus a reading-order extraction for two-column layouts). Tables that were images (GESA Table II, Kim et al. Fig. 8, RESCO Fig. 4) were rendered with `pdftoppm` and read off the image; numbers read from figures are marked "(I, read from Fig.)" and are only accurate to a few seconds.
(P) = what the paper states. (I) = my inference. Percentages are computed by me from the paper's tables unless quoted.
State/reward/metric details for RESCO, LibSignal, Xiao 2025, Xiao 2026, Expression (Zhang 2022) and Kwesiga are already in `../문헌노트_2026-12-05/상태보상지표_벤치마크_서베이.md` and are not repeated here. This note covers only baselines, results, action space, pedestrians, techniques and failure cases.

---

## 1. Ault & Sharon 2021, "Reinforcement Learning Benchmarks for Traffic Signal Control" (RESCO), NeurIPS D&B (R5)

1. **Setting.** (P) SUMO; Cologne (TAPAS) and Ingolstadt (InTAS) scenarios, each as single signal, corridor and region; plus synthetic 4x4 Grid and 4x4 Avenues (§3.3, Fig. 2-3). Action = acyclic choice of a non-conflicting phase combination, "acts are chosen for the next 10 seconds of simulation, with the first 3 seconds reserved for yellow" (§3.1). No min/max green beyond the 10 s step; no pedestrians; sensing 200 m (§4.2).
2. **Demand.** (P) Calibrated city demand from the full-city scenarios, cut out with the SUMO sub-scenario tool (Fig. 2 caption). Time-varying (scenario routes), not stated per hour.
3. **Baselines.** (P) §3.4: "Fixed-time ... The intervals are defined per intersection as part of the SUMO traffic scenario" (scenario default plans, not re-optimised). Max-pressure per Chen et al.; Greedy (max queue + approaching count) per Ma & Wu. No actuated baseline. "Hyper-parameters are constant throughout and not tuned to each scenario" (§4.2).
4. **Results.** (P) Table 1 reports "the best performing episode (not necessarily the final performance) ... averaged over five random seeds"; MPLight's Ingolstadt Region value (78 s) is episode 64, before divergence to >200 s (§4.2). Baselines appear only as dashed lines in Fig. 4. (I, read from Fig. 4) best baseline vs IDQN end of training:
   - Cologne Single: MP ~28 s, IDQN ~26-28 s (tie). Cologne Region: MP ~22 s, IDQN ~22 s (tie). Ingolstadt Region: MP ~76 s, IDQN ~75-90 s, oscillating (tie or loss). 4x4 Grid: MP ~34 s, IDQN ~34 s (tie). 4x4 Avenues: MP ~820 s, IDQN ~1,300 s (**RL loses by ~60%**).
   - Ingolstadt Single: Greedy ~23.7 s, IDQN ~22 s (-7%); fixed ~39.5 s. Ingolstadt Corridor: Greedy ~47 s, IDQN ~32 s (-30%); fixed ~91 s.
   - **Cologne Corridor: fixed-time ~47 s is the best baseline** (MP ~90 s, Greedy ~163 s). IDQN's curve oscillates between ~30 and ~180 s and ends near ~40 s; best-episode 23.99 s (Table 1). (I) On the only coordinated corridor with a sensible field plan, RL does not reliably beat fixed-time.
   - (P) §2: earlier work claimed "up to 73% in vehicle delays when compared to fixed-time" (Mousavi 2017) and Ault 2020 "up to a 19.4% improvement over an actuated controller" (§2.3).
5. **Action space.** Not varied. (P) "Expanding the state to include more measurements generally decreased performance on coordination tasks" (§4.2).
6. **Pedestrians.** None.
7. **Techniques.** (P) IDQN target update changed "to the Atari environment settings of 500 steps per update" (§3.4); IDQN/MPLight converge in ~100 episodes vs ~1,400 for FMA2C/IPPO (§4.1). §4.3: "Deep RL methods should give increased attention to hyper-parameter sensitivity as failing to do so may result in unstable or poor performance". "Synthetic scenarios ... relate poorly to more realistic scenarios" (§4.3).
8. **Implications.** (I) (a) With realistic SUMO demand, a decentralised DQN mostly **ties** max-pressure; large gains are against scenario-default fixed plans or greedy. (b) Our checkpoint instability matches IDQN's spiky Cologne curves; we already avoid best-episode reporting. (c) Corridor + field-like fixed plan is the hardest case for RL in this benchmark, which is our case.

---

## 2. Mei, Lei, Da, Shi, Wei 2024, "LibSignal: an open library for traffic signal control", Machine Learning 113 (R18)

1. **Setting.** (P) CityFlow and SUMO; single intersections (CityFlow1x1 configs, Cologne1x1) and networks (Cologne1x3, Grid4x4, HangZhou4x4, Manhattan). Action: acyclic phase choice, "does not have an assumption on a cycle-based signal plan" (§3.1); action interval 10 s; episodes 3,600 s. No pedestrians in CityFlow; SUMO has pedestrian signals but they are a source of cross-simulator discrepancy (§4.1).
2. **Demand.** (P) Open benchmark flow files (Table 1 datasets); dynamic routing off, teleport -1.
3. **Baselines.** (P) FixedTime: "predefined time duration and phase order" (Table 6) with **equal per-phase green t_fixed = 10 or 30 s** (Tables 8, 15); MaxPressure t_min 10 s; SOTL. No tuning to demand is described.
4. **Results (Table 8, SUMO, travel time s).**
   - vs MaxPressure, IDQN: CityFlow1x1 104.4 vs 113.4 (-8%); **Cologne1x1 61.7 vs 55.2 (+12%, RL loses)**; **Cologne1x3 80.8 vs 74.2 (+9%, RL loses)**; Grid4x4 149.1 vs 154.1 (-3%); HangZhou4x4 341.9 vs 350.4 (-2%) (Table 11); CityFlow1x1 configs 2-4: -9%, -2%, -9% (Table 11).
   - Only PressLight/MAPG beat MP on Cologne1x3 (71.0 / 70.8 vs 74.2, -4% / -5%).
   - vs FixedTime(30): CityFlow1x1 470.8 -> 104.4 (-78%); Cologne1x1 176.1 -> 61.7 (-65%).
   - (P) §4.2: "Traditional transportation methods like MaxPressure can achieve consistent satisfactory performance though it is not the best." (P) §4.3 claims Q-learning methods "outperform traditional non-RL algorithms all the time"; (I) the paper's own SUMO Cologne rows contradict this.
   - (P) "We represent the final results truncated at 200 training iterations" (§4.2), but Appendix A.6 / Table 12 give "the episode of best results" (185-197 of 200 for IDQN). (I) Unclear whether Table 8 is best or final episode.
5. **Action space.** (P) §2.1: acyclic "will be more flexible than a cyclic action, i.e., 'keep current phase or change to the next phase in a cycle'". No experiment.
6. **Pedestrians.** None modelled.
7. **Techniques.** (P) Table 15 IDQN: lr 1e-3, buffer 5,000, batch 64, γ 0.95 per 10 s step, target update every 10, grad clip 5, ε 0.1 -> 0.01, 200 episodes. Actor-critic needs >10x episodes (Fig. 7). SDs over runs are small for IDQN in SUMO (Table 13: Cologne1x1 0.144 s).
8. **Implications.** (I) The headline "RL >> fixed-time" in this benchmark is against equal-split 10/30 s plans. Against a real adaptive heuristic (MP) the single-intersection gap is -9% to +12%. LibSignal's γ 0.95 per 10 s (horizon ~200 s) is far shorter than our 0.995 per 5 s (horizon ~1,000 s).

---

## 3. Kwesiga, Guin, Abdelghany, Hunter 2026, "Evaluating the Robustness of RL-based ATSC", arXiv 2603.15283 (R26)

1. **Setting.** (P) One hypothetical 4-leg intersection, SUMO "default car following parameters ... left unchanged/uncalibrated" (§4.1). Full NEMA 8-phase ring-barrier; action = next compatible phase pair, invalid actions masked (IAM); "the RL agent [makes] decisions only when phase transitions are feasible" (§3.2.2). Protected lefts, right turns omitted. PPO.
2. **Demand.** (P) O-D patterns A-F (Fig. 5), dissimilarity by 1-SSIM (Table 2, max 0.603 A-D). "overall intersection volume-to-capacity ratio (v/c) lies between 0.5 and 1.05" (§4.3). Stationary within a 2 h run.
3. **Baselines.** (P) **Strong**: fully actuated control "optimized using Synchro" **separately for each test O-D pattern**, "the same minimum green and clearance intervals used in the RL formulation are applied" (§4.3.2).
4. **Results.** (P) Table 3 (pattern A, seen in training): delay reduction vs ASC 11.1-31.7% per movement (Model I) and 11.1-31.7% (Model II); 10 replications x 2 h, 15 min warm-up. Only per-movement % is reported, no overall delay or CI.
   - **RL losses:** Model I (trained on A only) is worse than ASC for EBL and EBT on dissimilar pattern D (§5.3, Fig. 9). Model II is slightly worse than ASC on low-volume NBL/SBL (60 veh/h): "movements with very small demand may receive less priority" (§5.3).
   - **Regime selection:** "At low demand levels (v/c < 0.5), minimum green times dominate signal operation and limit the effectiveness of adaptive control strategies. Conversely, when demand substantially exceeds capacity (v/c > 1.0), both RL-based and actuated signal control tend to operate similarly to fixed-time control ... Constraining the v/c range ensures that meaningful performance differences ... can be observed" (§4.3).
5. **Action space.** (P) Acyclic ring-barrier is credited as more realistic than "limited phase sets or fixed phase sequences" (§1). No ablation.
6. **Pedestrians.** None.
7. **Techniques.** (P) Training on several O-D patterns (Model II, A+B+C) gives robustness on unseen D-F "even under highly dissimilar unseen demand" (abstract) at the cost of slower convergence: ~500 vs ~1,250 episodes; run to 5,000 episodes (§5.1). Distributed asynchronous workers (§4.2.1). Delay reward / d_max 300 s (Table 1).
8. **Implications.** (I) (a) This is the only paper in the set that beats a baseline re-optimised for every test demand, and it does so with acyclic phase-pair choice on an uncalibrated network without pedestrians. (b) The v/c quote explains our night result (fixed plan already at the 147 s minimum; nothing to reallocate). (c) Multi-pattern training is a cheap, legitimate lever for us.

---

## 4. Xiao, Lu, Li, Tu, Li 2025, "Advances in RL for TSC: a review of recent progress", Intell. Transp. Infrastructure liaf009 (RX-15)

1. **Setting / 2. Demand / 4. Results.** (P) Narrative review. It reports **no head-to-head numbers** of RL vs fixed-time, actuated or MP. (I) It cannot be cited for effect sizes.
3. **Baselines.** (P) §3.1.4: fixed-time "struggles with real-time adaptability"; actuated "faces coordination challenges in dense networks"; §1 elsewhere: actuated "facing challenges in handling sustained congestion and fluctuating traffic patterns, due to its reliance on short-term data". (I) Qualitative only.
5. **Action space.** (P) §3.2.1 lists three action types: cyclic durations, acyclic phase selection ("Signal phases do not follow a fixed order"), hybrid phase+duration.
6. **Pedestrians.** (P) §5.1.3, Table 4: Zhu 2022, Liu 2024, Xu 2023b, Yazdani 2023 (secondary; details in the 12-05 note). §6.5: hybrid frameworks should use "RL for strategic phase selection while retaining deterministic timing constraints for minimum green times and pedestrian clearance intervals".
7. **Techniques.** (P) §4.2.1 meta-learning cites Kim 2023 (paper 12 below) for reward switching by context. §6.1 table lists curriculum learning, and Jiang 2024c "used curriculum learning alongside behavior cloning, guided by industrial traffic control solutions". §5.8 "action hysteresis": safety delays on actions "can compromise the effectiveness of control strategies". §6.2: "most current RL models, trained on existing datasets, struggle to handle entirely novel scenarios, often resulting in instability or suboptimal control during deployment".
8. **Implications.** (I) Supports keeping ped clearance and min green deterministic (our design). Behaviour cloning from the field plan / actuated controller as a warm start is mentioned but without numbers here.

---

## 5. Xiao, Li, Wang et al. 2026, "Intelligent TSC based on RL: a survey", Artif. Intell. Review 59:128 (RX-23)

1. **Setting.** (P) Survey plus a re-implementation study (§5, Tables 6-8) of PressLight, CoLight, HiLight, InitLight, FGLight (CityFlow) and X-Light, CoSLight (SUMO).
3. **Baselines.** (P) §3.1: fixed-time "can perform well under stable and recurrent traffic patterns. However, because the plan is not adjusted online, performance can deteriorate under incidents, demand surges, or other non-recurrent conditions." §3.2: MaxPressure has "strong throughput properties under standard assumptions" but optimises "a proxy objective".
4. **Results.** (P) Table 8 compares **RL methods only**; no fixed-time, actuated or MP rows. (P) §5: "In relatively stable traffic conditions, rule-based models such as InitLight ... remain applicable and effective" (I: InitLight is an RL initialisation method, so the label is odd).
5. **Action space.** (P) §4.1.3 five classes: phase-duration selection, cycle-level split, "Phase switching decision in a fixed phase sequence (phase-only)" (= ours), next-phase selection, joint phase+timing.
6. **Pedestrians.** (P) §6.1 lists "pedestrian interference" among effects simulators neglect.
7. **Techniques.** (P) §4.2.1 item 3, stability: policy gradient (Mousavi 2017), "dynamic discount factors" (Wan & Hwang 2018), "Double Dueling DQN (D3QN) with priority replay to stabilize training" (Liang 2019), A3C and n-step learning (Genders & Razavi). §6.2: "even minor variations in weights can result in substantially different learning outcomes"; peak (throughput) vs off-peak (delay) objectives differ. §6.4: "incorporating reference policies derived from Webster's formula accelerates early-stage training by approximately 40 percent" (Lu et al. 2025, secondary).
8. **Implications.** (I) A recent survey's own benchmark omits non-RL baselines, which is typical of the CityFlow line of work. The Webster/field-plan reference-policy idea is a plausible stability lever but secondary-cited only.

---

## 6. Zhang, Wu, Shen, Lü, Du, Wu 2022, "Expression might be enough" (Advanced-XLight), ICML (RX-10)

1. **Setting.** (P) CityFlow, multi-intersection grids (JiNan 3x4, HangZhou 4x4, New York 28x7); 4 phases, acyclic; "minimum action duration as 15 second", 3 s yellow + 2 s all-red (§5.1).
2. **Demand.** (P) Open real-world flow datasets (6 flows).
3. **Baselines.** (P) Fixed-Time: "a fixed cycle length with a predefined phase split among all the phases" (§5.4), tuning not described; Max-Pressure; Efficient-MP. Results = mean of last 10 test episodes, then mean of 3 runs (§5.4).
4. **Results (Table 2, ATT s).**
   - **Older RL loses to plain MP:** MPLight vs MP: JiNan1 297.5 vs 274.0 (+9%), HangZhou1 314.6 vs 288.5 (+9%), New York 1,321 vs 1,180 (+12%). AttendLight, PRGLight also worse than MP on JiNan1 and HangZhou1. CoLight roughly ties MP except New York (-10%).
   - **A heuristic beats prior SOTA RL:** "Advanced-MP can outperform the SOTA RL method: Efficient-CoLight in JiNan and HangZhou datasets ... easier to deploy because Advanced-MP only requires action duration and weight, and does not need intensive training" (§5.5.2).
   - Best RL (Advanced-CoLight) vs Advanced-MP: -2.5% to -3.2% on JiNan/HangZhou, -8.5% on New York. vs FixedTime: -43% (JiNan1 428.1 -> 245.7).
5. **Action space / interval.** (P) §5.5.3, Fig. 3: "Phase duration has a great influence on the model performance"; Advanced-MP improves with shorter action duration.
6. **Pedestrians.** None.
7. **Techniques.** (P) State representation is the credited lever ("a proper traffic state representation is more important than complex algorithms", abstract); effective-range running vehicles (Fig. 4; see 12-05 note §2). Transfer ratio t_transfer / t_train close to 1 (Fig. 5).
8. **Implications.** (I) Our actuated baseline matching DQN in AM/PM is the normal outcome when the comparison heuristic is a good adaptive rule. The 40% gains are against an untuned fixed split.

---

## 7. Zheng, Xiong, Zang et al. 2019, "Learning Phase Competition for Traffic Signal Control" (FRAP), CIKM

1. **Setting.** (P) CityFlow; single intersections (Jinan 7, Hangzhou 6, Atlanta 5) plus 3-, 5-approach and multi-intersection variants. Acyclic choice among 8 paired-movement phases; 10 s interval, 3 s yellow + 2 s all-red (§5.1, §5.5). Right turns free.
2. **Demand.** (P) Camera-recorded vehicle arrival times, fed at recorded times (§5.2), i.e. real time-varying demand.
3. **Baselines.** (P) "We tune the parameters of each method separately and report the best performance obtained" (§5.3). Fixedtime: "A grid search is conducted to find the best cycle"; Formula: cycle from "the preset volume for a uniform flow", splits by volume ratio (Webster-type); SOTL; DRL; IntelliLight; A2C.
4. **Results (Table 1-2, travel time on approaching lanes, s).**
   - Jinan1: Fixedtime 118.8, Formula 107.9, SOTL 97.8, IntelliLight 88.7, **FRAP 66.4** (-38% vs Formula). "Improvement" vs best baseline 11-48% (Jinan/Hangzhou), 3.8-21.5% (Atlanta).
   - (I) Some RL baselines lose to the Webster-type Formula: A2C 135.8 vs 107.9 on Jinan1; DRL 235.8 vs 195.9 on Jinan2. The Formula itself is weak on some sites (Atlanta5: 254.0 vs SOTL 73.9), i.e. a single volume-based plan on time-varying camera demand.
5. **Action space.** (P) §5.7.3: on Jinan intersection 1, "travel time is only 66.40s under the 8-phase setting, but increases to 81.97s under the 4-phase setting" (+23% for the restricted set); the 4-phase policy "wastes a significant amount of time on the movement with light traffic".
6. **Pedestrians.** (P) None; conclusion: "patterns of pedestrians and non-motorized vehicles need to be considered".
7. **Techniques.** (P) Phase-competition architecture with symmetry invariance; Ape-X distributed DQN with 3 actors; faster convergence (Fig. 8). Transfer heavy -> light flow nearly equals retraining (Fig. 11). Interval: "model performance is not sensitive to this parameter" (§5.5, Fig. 7).
8. **Implications.** (I) The clearest ablation number in the set for action-space freedom (+23% travel time from 8 to 4 phases). Not available to us: our phase order and composition are fixed by the field plan.

---

## 8. Wei, Zheng, Yao, Li 2018, "IntelliLight", KDD

1. **Setting.** (P) SUMO single intersection, **2 phases, hold/switch in fixed order** ("the traffic light can only change in a specific order", §3) — the closest action design to ours. 150 m approaches, 3 lanes, 3 s yellow; Δt = 5 s (Table 2). No min green stated.
2. **Demand.** (P) Synthetic Poisson configs (Table 4): WE and SN 0.4 veh/s each, or 0.033 veh/s each (120 veh/h), or switching one-direction flows; plus real Jinan camera volumes for 24 intersections over 31 days (Table 5), time-varying.
3. **Baselines.** (P) FT "pre-determined cycle and phase time plan", SOTL, DRL (van der Pol); "tune the parameter for all methods. We then report their best performance" (§5.4). (I) One FT plan for a whole time-varying day.
4. **Results (duration = travel time on approaches, s).** Config 2 (steady equal): FT 34.3 -> 27.5 (-20%); config 3 (steady unequal): 36.9 -> 26.6 (-28%); config 4 (mixed): 39.7 -> 26.0 (-35%); real data (Table 10): FT 84.5 ± 60.9 -> 50.5 ± 46.4 (-40%).
   - **RL losses:** plain DQN "DRL" is worse than FT in every config (e.g. 277.4 s and 469.4 s vs 42.2 / 39.7 s) and on real data (166.9 vs 84.5). IntelliLight "Base" (no phase gate, no memory palace) is **worse than FT in config 1 (92.1 vs 42.2)** and ties it in config 4 (39.0 vs 39.7).
5. **Action space.** Not varied.
6. **Pedestrians.** None.
7. **Techniques (ablation, Tables 6-9).** Memory Palace (separate replay per phase-action, equal sampling) + Phase Gate (phase-specific Q heads): config 1 Base 92.1 -> +MP 38.2 -> +MP+PG 24.1; config 4 39.0 -> 44.7 -> 26.0. Stated reason: with imbalanced traffic one memory "will be dominated by the phases and actions that appear most frequently", so rare phase-action pairs are learnt badly (§4.4). Interval: "Δt has minimal influence ... as long as Δt is between 5 seconds and 25 seconds" (§5.2). γ 0.8, memory 1,000. Fig. 2: reward is "not a comprehensive measure"; switching every 10 s can earn the same reward as a sensible plan.
8. **Implications.** (I) With 30-35 s min greens and a 5 s grid, our "advance" action is rare (4 advances among ~34 decisions per 170 s cycle). That is exactly the imbalance IntelliLight's memory palace targets. This is a directly applicable DQN lever with an ablation behind it (one paper, synthetic, run count not stated).

---

## 9. Zhang, Liu, Zhang, Zheng, Yu 2020, "GeneraLight", CIKM

1. **Setting.** (P) CityFlow; Hangzhou 1x1, Atlanta 1x5, Hangzhou 4x4; 8-phase acyclic; PressLight backbone with pressure reward normalised by lane capacity (Eq. 6-7).
2. **Demand.** (P) Eleven real 1 h flows (Hangzhou 1x1) expanded by a WGAN; test distributions at Wasserstein distance 0.005-0.1 from training (§4.1, Fig. 4-5).
3. **Baselines.** (P) **RL only** (DQN, IntelliLight, DDPG, FRAP, PressLight, CoLight, MetaLight, +MAML) plus a FreeFlow lower bound. No fixed-time, actuated or MP.
4. **Results (Table 1, Hangzhou 1x1 mean ATT s, D0 -> D0.01 -> D0.05 -> D0.1).** DQN 140.8 -> 283.3 -> 403.5 -> 690.4; FRAP 137.8 -> 168.6 -> 244.1 -> 530.0; PressLight 127.4 -> 293.0 -> 331.1 -> 705.9; GeneraLight 106.1 -> 105.5 -> 118.1 -> 459.2. Within D0, DQN spans 70.6-309.6 s across flows (max/min).
   - (P) §1: "most RL models are trained and tested in the same traffic flow environment, which results in a serious overfitting problem."
   - (I) Shifted test flows are also heavier (FreeFlow is constant, all methods rise at D0.1), so part of the rise is difficulty, not only shift. No non-RL row shows how a fixed plan would degrade.
5. **Action space.** Not varied.
6. **Pedestrians.** None.
7. **Techniques.** (P) MAML improves every baseline under shift ("all baselines combined with MAML perform much better", §5.6.1); flow clustering, 3 clusters best (Fig. 6); for fairness baselines got "a shared replay memory for different environments" (§5.3).
8. **Implications.** (I) Single-flow-trained DQNs are brittle to demand change. Training on a demand distribution (not one seed of one demand level) is the evidence-backed fix.

---

## 10. Wu, Lou, Shu, Ran 2023, "CenLight", IET ITS 17:1247

1. **Setting.** (P) Centralised PPO with LSTM action decomposition for grids. Synthetic SUMO grids 1x3-3x3, **two phases**, decisions every 3 s, 3 s yellow, 10-min episodes; real CityFlow datasets with 4 phases, 10 s (§5).
2. **Demand.** (P) 400/600 veh/h/lane (mode 1, uniform departures) or 0.11/0.17 veh/s/lane Poisson (mode 2) (Tables 3-4).
3. **Baselines.** (P) Table 2: **fixed-time 20 s / 20 s green + 3 s yellow; actuated 16-24 s**. Real-data comparison is RL-only (Table 1, vs CoLight etc.).
4. **Results.** (P) Mean queue, 1x3 at 400 veh/h: Ours 0.36, fixed 7.99, actuated 3.91; 3x3 at 600: 6.71, 58.27, 22.58 (Table 3). Real data: 4.3-9.4% ATT over CoLight (Table 1).
5. **Action space.** Not varied.
6. **Pedestrians.** None.
7. **Techniques.** (P) LSTM-agent learning curves are "much more stable" than an FCN-agent (§5.3.1, Fig. 6); a bootstrapped reward-to-go (Eq. 11) lowers critic loss and speeds training (Fig. 9); action ordering matters little to final reward (Table 7, Fig. 8).
8. **Implications.** (I) 80-95% queue reductions against a 20/20 s fixed plan and an actuated controller with a 16-24 s range are weak-baseline gains. Nothing transferable to our setting beyond "parallel/structured agents train more stably".

---

## 11. Jiang, Li, Li, Bai, Mao, Ketter, Zhao 2024, "A General Scenario-Agnostic RL for TSC" (GESA), IEEE T-ITS 25(9)

1. **Setting.** (P) SUMO; 7 scenarios co-trained (Grid 4x4/5x5, Arterial 4x4, Ingolstadt21, Cologne8, Nanshan, Fenglin real corridor). Acyclic 8-phase choice, "execution duration of each phase is fixed as 10 seconds, followed by a 5-second yellow" (App. D); state from 50 m E2 detectors (§IV-C); reward = weighted queue, wait, delay, pressure.
2. **Demand.** (P) Public scenario flows; Fenglin peak-hour camera counts with measured turning ratios (§V-A).
3. **Baselines.** (P) FTC: Grid/Arterial "E-10s, D-10s, A-10s, B-10s ..." (scenario default, 10 s per phase); Cologne8/Ingolstadt21 scenario plans; **Fenglin "based on the real situation"** (Table V). MaxPressure; MPLight; MetaLight. Test: 5 seeds averaged (App. C).
4. **Results (Table II, delay time; rendered from image).** GESA vs MP: Grid -11%, Arterial -41%, Ingolstadt21 -26%, Cologne8 -8%, **Fenglin -6%**. GESA vs FTC Fenglin: 2,672 vs 4,250 (-37%).
   - **RL losses on the real corridor:** single-scenario GESA-single 3,182 and MPLight 3,058 are **worse than MP 2,849** (+12%, +7%). Leave-one-out transfer gains over the best baseline fall to 1.5% (Fenglin) and 1.7% (Arterial) vs 21.4% on easy Grid (Table III).
   - (P) Arterial: GESA total reward slightly worse than MetaLight (-3.4%, Table II).
5. **Action space.** Not varied (acyclic throughout).
6. **Pedestrians.** None.
7. **Techniques.** (P) Co-training on many scenarios: "co-training can also converge faster and more stable" (§V-C.2, Fig. 7); reward rises monotonically with number of co-trained scenarios (Table IV). Failure mode of single-scenario training on the corridor: the agent learns that through traffic dominates and starves left turns, "once the agent is over-fitted in taking 'go straight' action, it is difficult to break out" (§V-E.1.b). Reward ablation (Table VI): wait-only reward degrades delay by ~150% on Ingolstadt21. Sequential (one scenario after another) training failed to converge (App. E-A).
8. **Implications.** (I) Real corridor + real field plan + MP baseline = the smallest gains (single-digit %) and single-scenario RL loses. Diversity of training situations is the credited fix for both performance and stability.

---

## 12. Kim, Kang, Sohn 2023, "A meta-RL algorithm for TSC to automatically switch reward functions according to saturation level", CACAIE 38:779

1. **Setting.** (P) **Seoul** real network, 15 jointly controlled intersections, Vissim 21. Action = joint phase choice "without a constant order" among the currently operated field phases; field cycles 120-190 s (§4.1). RL update every 20 s (17 s + 3 s amber) (Table 2). Single EDQN agent.
2. **Demand.** (P) Peak-hour entry volumes from a traffic impact study (Table 1, e.g. 2,506 and 3,107 veh/h entries). Saturated tasks = observed peak ±15%; unsaturated = 35-50% of peak; meta-test also 50-85% (§4.2). Turning rates periodically altered.
3. **Baselines.** (P) The **actual pretimed field plan** (Fig. 3, Fig. 8), one plan for all saturation levels. Earlier EDQN superiority over "pretimed, actuated, and fuzzy-based adaptive controllers" is only cited (Kim & Sohn 2022; Lee 2019).
4. **Results.** (P) "The meta-RL model outperformed the pretimed model at every saturation level under 85% when comparing the average delay. The meta-RL model, however, yielded larger variances than the fixed operation. Regarding the throughput comparison, the meta-model won the pretimed operation when the saturation level exceeded 80%" (§5.3). (I, read from Fig. 8) delay ~50 vs ~75 s at 30%, ~157 vs ~175 s at 90%; throughput **below** pretimed at every level < 80%; SD of delay 2.6 vs 1.1 s at 30%.
   - (P) §6: "Such instability is a well-known problem for RL-based models ... the structure of the Q-network must be carefully designed".
   - (I) Lower throughput with lower delay at undersaturated levels suggests some vehicles were held back (delay counted only for served vehicles?). The delay gain may be partly a survivorship artefact.
5. **Action space.** (P) "the performance of the SAC was competitive against that of a DQN without action coordination, even though the former fixed the order of signal phases and varied only the phase durations" (§5.3).
6. **Pedestrians.** None.
7. **Techniques.** (P) Reward is the **sign** of change (+1/-1) of total delay (unsaturated) or throughput (saturated) (§3.2). The meta-RL result "resides between" the delay-only and throughput-only models in each regime; it cannot beat the single-objective model in its own regime (§5.3, Fig. 5). Four asynchronous actor-learners; target update every 2,500 updates; replay 30,000; ~2,000 episodes, 5 days (§3.5, §5.2).
8. **Implications.** (I) Reward switching by saturation is a robustness device, not a performance lever at a fixed demand level. The one Seoul field-plan comparison shows RL wins mainly where one peak plan is applied to off-design (lighter) demand.

---

## 13. Hu, Du, Easa 2025, "Explainable RL for improved traffic signal control" (XRL), CACAIE

1. **Setting.** (P) SUMO single intersections: Cologne1x1 (LibSignal) and Zhengzhou1x1 (own data, cars + buses). Acyclic next phase, Δt = 10 s, 5 s yellow; vehicle-level V2I state; reward = negative control delay averaged over lanes (Eq. 1). 300 episodes x 1 h.
2. **Demand.** (P) Zhengzhou AM (undersaturated) and PM (oversaturated, directional v/c up to 1.01, Table 2), real counts.
3. **Baselines.** (P) Cologne: FixedTime 10/30, MaxPressure, SOTL, **SUMO built-in actuated**. Zhengzhou: "fixed-time signal timings optimized based on input traffic volumes" and SUMO actuated (§4.4).
4. **Results.**
   - Cologne1x1 (Table 3, ATT s): MP 57; IDQN 50 (-12%); PressLight 55 (-4%); **FRAP 93 and XRL 69 lose to MP**. SUMO actuated 276 s and SOTL 278 s (I: badly configured adaptive baselines).
   - Zhengzhou (Table 4): AM FT 110, actuated 99, IDQN 75, XRL 67 (-39% vs FT, -32% vs actuated); PM FT 168, actuated 121, XRL 94 (-44%, -22%).
   - **Transfer (Table 5, PM):** Cologne-trained XRL 157 s (-6.5% vs FT, **+30% vs actuated**); AM-trained 139 s (**+15% vs actuated**); locally trained 94 s.
5. **Action space.** (P) Table 1 note: "In a fixed phase sequence with variable cycles, the action determines whether to switch to the next phase ... Fixed phase sequences, though potentially safer and more familiar to drivers ..."; the paper chose variable sequence. No ablation.
6. **Pedestrians.** None.
7. **Techniques.** (P) Fig. 3 sensitivity: buffer size, learning rate and attention depth "significantly influence training dynamics"; buffer 5,000 best. Fine-tuning a transferred attention module gives "a better starting point than optimized fixed timings for online adaptation".
8. **Implications.** (I) When demand differs from training (AM -> PM or another city), RL falls below a simple actuated controller. Our DQN evaluated only at its training demand is the favourable case; off-design tests would likely show losses unless we train on varied demand.

---

## 14. Long, Zou, Zhou, Chung 2022, "Deep RL for transit signal priority in a connected environment", TR-C 142:103814

1. **Setting.** (P) SUMO single 4-arm intersection, standard 4-phase (NS through, NS left, WE through, WE left). Two action schemes: **FS = fixed sequence, keep/switch (= ours)** and VP = next phase with phase skipping (§2.1). Min green "Gmin = 10.5/1.2 = 9 s" from **pedestrian crossing** of a 10.5 m half-crosswalk; max green = FT + 10 s (§3.1.4). 3 s yellow; 1 s decisions.
2. **Demand.** (P) Sum of critical flow ratios 0.6 (normal) and 0.8 (high) (Table 2), 600 s of each per 1,500 s episode, random bus arrivals, occupancies and schedule deviations.
3. **Baselines.** (P) **Webster fixed-time** (cycle capped at 120 s; greens 9/10/15/14 s and 21/22/33/32 s) and active TSP (green extension / red truncation, or priority-based phase choice) (§3.2, App. I-II).
4. **Results (Table 4, improvement vs Webster FT; positive = better; mean of last 100 training episodes).**
   - FS eD3QNI: total person delay **+0.7%**, bus +1.6%, **car -6.2%**, queue -13.6%, lateness +3.3%.
   - VP eD3QNI: total +2.7%, bus +3.5%, **car -4.2%**, queue -4.3%, lateness +10.6%.
   - (P) "The fixed sequence of phases and satisfaction of minimum and maximum green times limit the flexibility of the proposed algorithm to make decisions, so the differences between scores of all methods are not very obvious" (§4.1.1).
   - (P) Below 40-60% connected-bus penetration eD3QNI is worse than the active TSP rules (§4.2.1).
5. **Action space.** (P) VP gives more improvement than FS (2.7% vs 0.7% person delay), at a larger car penalty (§4.1.3).
6. **Pedestrians.** (P) Only through the 9 s min green; no ped delay reported.
7. **Techniques (ablation).** (P) Invalid action masking (IAM) vs variable decision points (VDP): IAM converges at ~400 (FS) / ~600 (VP) episodes vs ~750 for VDP, reaches a higher average Q, and gives better delay (Fig. 7, Table 4). Dueling Double DQN with prioritized replay (PER rationale: "the agent can not learn useful knowledge from experiences with very negative rewards", §2.2). Hyperparameters (Table 3): γ 0.99 per 1 s, lr 1e-4, replay 20,000, batch 64, target every 2,000, 800 episodes.
8. **Implications.** (I) The closest analogue to our force-off result: keep/switch in fixed sequence, min greens set by pedestrians, Webster baseline -> gains under 1%, and the non-priority stream (cars) loses. This is published evidence that our "equal to fixed" outcome is what the constrained action space allows. IAM is a cheap, ablated DQN lever.

---

## 15. Maadi, Stein, Hong, Murray-Smith 2022, "Real-time ATSC in a CAV environment ... RL under vehicle speed guidance", Sensors 22:7501

1. **Setting.** (P) Vissim, one isolated 4-leg intersection with three phases (Vissim actuated-control template); A2C; agent "was able to choose a signal phase once every 5 s of green time"; acyclic (§3.1). State: queue lengths, last phase one-hot, elapsed time since last change and since each phase was last active, normalised to [0, 1].
2. **Demand.** (P) Time-varying arrival rates at 15-min intervals over 2 h (Fig. 2); unsaturated / saturated / oversaturated relative to HCM capacity (Eq. 8); CAV penetration 0-100%.
3. **Baselines.** (P) "a well-tuned fixed timing plan (with optimal speed advisory in a CAV environment) and actuated signal control" (VisVAP, FHWA-based) (§5).
4. **Results.** (P) Unsaturated, improvement of a performance index (queue ratio + stop-delay ratio) vs plain fixed: fixed+CAV 23%, actuated 40%, RL 70% (Fig. 6 text). RL PI "suddenly escalates when moving from 25% to 50%" CAVs (§4). Few other numbers given.
5. **Action space.** Not varied.
6. **Pedestrians.** None.
7. **Techniques.** (P) Reward = change in average queue (difference form). **Reward hacking:** "As the vehicle delay in PTV VISSIM is only counted after a vehicle passes the intersection, agents would converge to suboptimal policies that prevented vehicles from crossing the intersection" (§3.1). Two parallel environment instances "shown to stabilise training"; Adam 1e-4, gradient clipping 1.0, entropy 0.01; 100 episodes x 2 h.
8. **Implications.** (I) Gains come with time-varying demand against one static plan. The reward-hacking warning applies to any delay measured at trip end; our on-link instantaneous delay reward avoids it, but our metric must count unserved/backlogged vehicles (cf. Kim et al. throughput drop).

---

## Synthesis

### A. How often and by how much RL beats strong baselines (this set)
- vs **max-pressure** (adaptive heuristic): ties in most realistic SUMO cases (RESCO Fig. 4: 3 of 6 real tasks + Grid); loses by 9-12% for IDQN on Cologne1x1/1x3 (LibSignal Table 8) and by 60% on 4x4 Avenues (RESCO); older RL loses by ~9-12% (Expression Table 2); wins by 2-12% elsewhere. Large wins (25-41%) only with multi-scenario co-training (GESA Table II) or vs greedy.
- vs **tuned actuated**: 11-32% per movement only in Kwesiga (acyclic NEMA, uncalibrated, no pedestrians, v/c 0.5-1.05 chosen to show differences); RL **loses** by 15-30% after demand/site transfer (XRL Table 5).
- vs **Webster / field fixed-time with a fixed phase sequence**: +0.7% person delay, cars worse by 6% (Long Table 4, FS); Seoul field plan beaten in delay only at off-design (lighter) loads, with lower throughput and higher variance (Kim Fig. 8).
- vs **untuned fixed-time** (equal splits, scenario defaults): 40-95% (LibSignal, Expression, CenLight, GESA Grid/Arterial, FRAP).
- (I) Our results (cycle-free AM -24% vehicle delay but ped wait up; force-off ≈ fixed; night slightly worse) sit where this literature predicts for a fixed-sequence, long-min-green, field-plan comparison.

### B. Levers ranked (evidence strength x applicability to our constraints)
1. **Train on a demand distribution, and test at design and off-design demand.** Evidence strong: Kwesiga §5.3 (single-OD model loses to ASC on dissimilar OD; multi-OD model beats ASC re-optimised per pattern); GESA Tables II-IV and §V-E.1.b (single-scenario corridor training gets stuck, co-training more stable); GeneraLight Table 1 (DQN ATT ~2-5x worse under shifted flows); XRL Table 5. Applicability high (no rule change): randomise volume (e.g. ±15-30%), turning split and pedestrian volume per episode. Honest framing: our fixed plan is tuned to one stationary demand; Xiao 2026 §3.1 and Kim Fig. 8 indicate fixed plans lose mainly off-design. No paper in this set isolates fixed-time degradation under deviation, so we must measure it ourselves.
2. **Invalid-action masking in action selection and in the Bellman max** (instead of skipping decisions or letting the agent act during min green). Evidence medium (one ablation: Long Fig. 7/Table 4, convergence ~400-600 vs ~750 episodes and better delay; Kwesiga §3.2.2 uses it). Applicability high, cheap.
3. **Balanced replay per (stage, action) and/or stage-conditioned Q heads.** Evidence medium (IntelliLight Tables 6-9: config 1 92.1 -> 24.1 s, config 4 39.0 -> 26.0 s; plain DQN worse than FT in all configs). Applicability high: with 30-35 s min greens on a 5 s grid, "advance" samples are rare, the imbalance §4.4 describes.
4. **Training hygiene for stability.** Evidence weak (hyperparameter reports, no TSC ablations): several parallel environments (Maadi §3.1, Kim §3.5, FRAP Ape-X, Kwesiga §4.2.1); state normalised to [0, 1] + gradient clipping (Maadi; LibSignal grad_clip 5); target update interval (RESCO 500 steps); final/validation checkpoint, never best episode (RESCO §4.2). (I) Our γ 0.995 per 5 s (horizon ~1,000 s) is 5-10x longer than LibSignal 0.95/10 s (~200 s), Long 0.99/1 s (~100 s) and IntelliLight 0.8/5 s; a γ sweep (0.95-0.99) is a plausible cause of checkpoint instability, but this is inference.
5. **Action-space freedom (acyclic order, phase skip, short min green).** Evidence strongest in effect size: FRAP §5.7.3 (8 -> 4 phases: +23% travel time), Long §4.1.3 (VP 2.7% vs FS 0.7%), Kwesiga §4.3 (min green dominates at v/c < 0.5); every large benchmark win uses acyclic phase choice with 5-15 s minimums. Applicability **low**: our order and pedestrian minimums are fixed by the field plan and RX-6. The only candidate sub-lever is pedestrian-actuated minimum green (vehicle-only minimum when no pedestrian call). It is not in these papers and needs an RX-6/FHWA check. (I) It would matter only at night: with Poisson arrivals, P(no call per stage per cycle) ≈ 0.78 at night (24 ped/h over 4 crosswalks, 150 s cycle) vs ≈ 0.003 in AM (480/h, 170 s); if 24/h is per crosswalk, ≈ 0.37.
6. **State: effective, not more, observation.** Evidence medium (Expression Fig. 4; RESCO §4.2; details in the 12-05 note). Applicability medium.
7. **Reward variants** (multi-component, saturation-dependent). Evidence weak-medium (GESA Table VI; Kim Fig. 5: the meta-RL never beats the single-objective model in its own regime). Applicability low. Caution: a delay counted only at trip end invites reward hacking (Maadi §3.1).
8. **Decision interval and training length.** Evidence weak and mixed: interval insensitive for 5-25 s (IntelliLight §5.2, FRAP Fig. 7) vs "great influence" (Expression Fig. 3). Our 5 s is inside the tested range. Training lengths: 100-200 episodes (RESCO, LibSignal, Maadi) to 500-5,000 (Long, Kim, Kwesiga). Our 150 is at the low end; extend only if validation curves are still trending.

### C. Gains that came from weak baselines, unconstrained actions or unrealistic demand
- **Untuned fixed-time:** equal 10/30 s splits (LibSignal Tables 8/15; XRL Table 3), 20 s/20 s (CenLight Table 2), 10 s per phase scenario defaults (GESA App. D), unspecified "predefined split" (Expression §5.4), scenario-default plans (RESCO §3.4). Gains of 40-95% belong here.
- **Weak adaptive baselines:** SUMO default actuated at 276 s vs MP 57 s (XRL Table 3); actuated restricted to 16-24 s (CenLight); greedy (RESCO).
- **One static plan against time-varying demand:** IntelliLight real data (31 days, one FT), FRAP camera arrivals with one Formula plan, Maadi 15-min varying rates, Kim one peak plan at 30-90% load. Our stationary test with the period's own field plan removes this source of gain.
- **Unconstrained actions:** acyclic 4-8 phase choice with 5-15 s minimums in RESCO, LibSignal, Expression, FRAP, GeneraLight, GESA, XRL, Kwesiga, Kim, Maadi. FRAP's restricted 4-phase set alone costs 23%. None has 30-35 s pedestrian-driven minimums or a fixed order with 147 s of a 170 s cycle locked.
- **No pedestrians:** 14 of 15 papers. Long only uses a 9 s pedestrian-derived min green. No paper reports pedestrian delay, so the vehicle/pedestrian trade-off we see is invisible in this literature.
- **Favourable regime or simulator choices:** Kwesiga restricts v/c to 0.5-1.05 "to ensure meaningful differences" and uses an uncalibrated network; IntelliLight synthetic one-direction and 120 veh/h configs; GeneraLight WGAN flows; CityFlow (no pedestrians, no lane changing).
- **Optimistic reporting:** best episode (RESCO Table 1; LibSignal possibly); last-100-training-episode means (Long); lower delay with lower throughput and higher variance (Kim Fig. 8); per-movement % without overall CI (Kwesiga).
- **Where baselines were strong, RL gains were small or negative:** RESCO ties MP; LibSignal IDQN +9-12% worse than MP on Cologne; Advanced-MP heuristic beats prior SOTA RL (Expression §5.5.2); single-scenario RL loses to MP on GESA's real Fenglin corridor (+7-12%); fixed-sequence D3QN gains 0.7% over Webster with cars worse (Long); transferred RL loses to actuated by 15-30% (XRL).

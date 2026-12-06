# Performance notes A: single-intersection DQN papers (2026-12-06)

Reader brief: `읽기_지침_성능.md` (same folder). 15 papers, each read in full with `pdftotext -layout` (figure values read from rendered pages where noted).
Convention: **(P)** = stated in the paper, **(I)** = my inference. Locations are journal page numbers unless noted. "FT" = fixed-time, "MP" = max pressure, "LQF" = longest queue first.

Cross-paper facts worth stating up front:
- **No paper models pedestrians or pedestrian wait.** Only Kang 2023 mentions pedestrians (20 s green chunk "to meet the needs of pedestrians crossing", not simulated). Prastiyanto 2026, Naeem 2026 and Lv 2025 explicitly exclude pedestrians.
- **No paper uses a fixed stage order with ~30 s pedestrian-based minimum greens.** Fixed-order (hold/advance) papers use min green 0-15 s: Mao "phase shift" variant (5 s), Pálos (1 s), Li 2020 (15 s), Liang 2019 (0 s, cycle-level), Zhang 2025 (5 s step, min not given).
- **No paper evaluates against a field plan kept in its own period with coordination.** The two papers that use a field plan (Zhang 2025: 141 s; Lv 2025: 179 s) report their largest gains against it (51-58 %).

---

## 1. Mao, Li, Li 2023: A Comparison of DRL Models for Isolated TSC (IEEE ITS Magazine 15(1):160-180), closest prior work

1. **Setting (P).** One synthetic 4-way intersection, 4 phases (Fig. 3, p.166), SUMO 1.8. Δt = 5 s, yellow 3 s, no other min green, 3,600 s horizon, 60 s warm-up (p.167). Main action = acyclic **phase selection**. "Phase shift" (keep/change in fixed order) and "phase duration" are tested only in Fig. 12. No pedestrians, no neighbours. State = queue + mean speed per lane. Reward = β·(−queue) + (1−β)·throughput, β = 0.3 (eq. 2, p.164; Table 2 p.171).
2. **Demand (P).** Three cases (p.166): Env-Hangzhou, real 08-09 h data with 2,231 veh in 1 h. Env-fixed, binomial arrivals at 1 veh/s (≈3,600 veh/h), OD reshuffled each episode. Env-dynamic, arrival rate 0.2-1 veh/s (720-3,600 veh/h) drawn per episode. All three are stationary within an episode.
3. **Baselines (P).** "the fixed-time (FT) policy [54] and MP [55]" (p.174). [54] is Miller 1963. **No cycle or split values are given.** (I) A single FT plan is applied to every random flow in Env-fixed and Env-dynamic, so it is not tuned to the test demand.
4. **Results (P), Table 4, p.175** (FT / MP / DQN / DDQN / SAC):
   - Hangzhou: AWT 12.1 / 8.8 / 4.4 / 4.4 / 5.1 s; AQL 9.5 / 7 / 6.5 / 5.6 / 5.1.
   - Env-fixed: AWT 10.9 / 7.6 / 4.6 / 4.6 / 4.9.
   - Env-dynamic: AWT 12.5 / 8.9 / **10.5** / 3.0 / 2.4; AER −2013 / −1669 / −1382±156 / −328±62 / −392±15.
   - **RL lost (P):** in Env-dynamic DQN's AWT (10.5 s) is worse than MP's (8.9 s), and A2C is worse than FT on all three metrics (AWT 14.6 vs 12.5 s). In Env-fixed PPO is worse than MP (AER −3418 vs −3300) and A2C roughly ties FT (−4390 vs −4510). The paper's own explanation: "the DQN had good performance in env-Hangzhou and env-fixed but not in env-dynamic. The reason may be that the DQN suffers from overestimation" (p.174). Summary claim: "the DRL methods outperformed the fixed-time control and MP method in most cases" (p.175).
   - Protocol (P): training metrics are the best of 10 independent runs (p.169). Testing uses the best-trained model on 50 new random flows × 10 runs (p.174).
5. **Action-space effect (P), Fig. 12, p.177.** "The phase selection setting significantly outperformed other action choices in three traffic scenarios" (p.175). Tested with SAC; PPO gave consistent results. Bar heights (|average episode reward|, lower is better, read from the rendered figure, ±5 %), selection / shift / duration:
   - Hangzhou ≈ 730 / 1,300 / 1,750
   - Env-fixed ≈ 2,230 / 2,420 / 3,920
   - Env-dynamic ≈ 390 / 710 / 1,400
   - The selection values match SAC's Table 4 AER (−701, −2209, −392), so the reading is consistent.
   - **(I)** Under a fixed order on the real Hangzhou flow, SAC with phase shift (≈ −1,300) is **worse than acyclic MP (−1,108)** and only ≈20 % better than FT (−1,628). SAC with phase duration (≈ −1,750; also fixed order) is **worse than FT**. The paper itself describes phase shift as matching "drivers' psychological anticipation" (p.163). This is the closest evidence to our setting: once order is fixed, the RL margin over a decent baseline mostly disappears.
6. **Pedestrians.** None.
7. **Techniques (P).**
   - State (Fig. 11, p.177): queue + speed is best, two features beat one, and "considering more traffic information did not yield significantly better performance". Phase in the state gave no clear gain at an isolated intersection (p.175).
   - Reward (Fig. 13): queue + throughput gives the lowest AQL, and "by combing the positive and negative rewards the algorithm appeared to have less convergence time" (p.175).
   - Algorithm: DDQN and QR-DQN fix DQN's Env-dynamic failure (AER −328 vs −1382).
   - Training choices: soft target update τ = 0.01 "because of stabler performance" (pp.168-169); γ 0.99; 200 episodes; lr 3e-4; 2 hidden layers.
   - Transfer: "a model trained well for morning peak periods may not work for evening peaks", with a recommendation to train on generated typical scenarios (p.178).
8. **Implications.** (a) Expect fixed-order control to lose much of the RL advantage; Fig. 12 quantifies this. (b) DDQN plus soft target updates is the evidence-backed fix when plain DQN destabilises under varied demand. (c) The headline 50-80 % gains are against an unspecified FT and with an acyclic action, so they do not transfer to us.

## 2. Prastiyanto et al. 2026: DRL-based TSC in multi-intersection environments, comparative study of DQN variants (Sci. Rep. 16:35543)

1. **Setting (P).** 2×2 synthetic grid, 3 lanes per approach, SUMO. One shared policy per intersection, with no communication. The 4 phases are shown in Fig. 3. Action = one of 20 (phase × green 10/20/30/40/50 s); this is acyclic and lets the agent choose the duration (p.7). Case 2 adds a **free left turn assumed conflict-free** (p.6). "does not explicitly model pedestrian crossings" (p.6).
2. **Demand (P).** One fixed demand of 3,185 vehicles in 2,500 s with heterogeneous types (Tables 1-2, p.8). There is no demand-level sweep.
3. **Baselines (P).** "The FTSC duration was selected through manual tuning ... a 30 s cycle length was selected ... because it produced the shortest average waiting time" (p.8). (I) This is tuned to the same demand, though "cycle" probably means the phase duration (ambiguous). LQF and MP were added in revision.
4. **Results (P).** Table 5 (p.11), best training run: Case 1 wait FTSC 233.05 s, LQF 197.81, MP 201.65, best DRL 184.89 (−21 % vs FT, −6.5 % vs LQF). Case 2: FTSC 182.66, MP 147.17, best DRL 136.83 (−25 % vs FT, −7 % vs MP).
   - **RL lost (P), Table 8, p.13, offline test:** Case 2 DDQN 153.72 s and Dueling DDQN 154.52 s are **worse than MP 147.17 s**. Case 1 DDQN 200.0 s is worse than LQF 197.81 and ties MP 201.65.
   - The authors say differences among variants should be read as "comparable performance ... rather than as one method clearly dominating" (p.12).
   - Protocol: 10 training runs, the best kept (p.8). Testing uses "identical simulations", i.e. the training demand.
5. **Action space (P).** The free left-turn policy improves all metrics by 27-35 % (p.14). The authors call this "the combined effect of DRL-based control and a less restrictive traffic policy" (abstract).
6. **Pedestrians.** None.
7. **Techniques (P).** z-score normalisation of state and reward (pp.6-7). Dueling vs DDQN vs DQN within about 5 % with overlapping SDs (Tables 4-6). Training takes 100 episodes.
8. **Implications.** (I) This is the closest DQN/DDQN/Dueling comparison, and it agrees with ours that the variants are indistinguishable. Once a tuned FT and MP/LQF are present, DRL's margin is single-digit and sometimes negative. The large gains come from relaxed geometry or policy (the free left turn), which we cannot use.

## 3. Gao et al. 2017: Adaptive TSC, DRL with experience replay and target network (arXiv 1705.02755)

1. **Setting (P).** One synthetic 4-arm intersection with 4 lanes per road, 500 m roads, SUMO. Action = choose the EW or NS green group, each lasting a fixed τg = 10 s. A switch inserts yellow 6 s, then a left-turn green of 10 s, then yellow (Sec. II, pp.2-3; Sec. IV-A, p.6). Lefts are permissive behind a waiting area. No pedestrians. State = position/speed cell matrices; reward = change in vehicle staying time.
2. **Demand (P).** Bernoulli arrivals: busy roads 0 and 2 at 0.25 veh/s (900 veh/h), roads 1 and 3 at 0.15 veh/s (540 veh/h), ≈2,880 veh/h in total at ρ = 1. Rates are scaled by ρ ∈ [0.1, 1] in testing (p.7). Each episode is 1.5 h. Training: 2,000 episodes, ε = 0.1 fixed, γ = 0.95.
3. **Baselines (P).** LQF, and FT "turning on green lights for eligible traffic using a predetermined cycle" (p.7). **No timing values are given**, and the FT is not tuned per ρ (I).
4. **Results (P).** For busy roads: "up to 86% reduction when compared to fixed time control algorithm and up to 47% ... compared to longest queue first" (p.7). FT delay "increases exponentially" with ρ (p.7), so the 86 % comes from near or over saturation (I).
   - **RL lost on minor roads (P):** the gain "comes at the cost of slight increase in average vehicle delay at less busier roads 1, 3" (p.7; Fig. 11 zoom, p.9).
   - Results are from a single training run.
5. **Action space.** Not compared.
6. **Pedestrians.** None.
7. **Techniques (P).** Experience replay plus a soft target update (β = 0.001) are credited for stability. There is no ablation, only a convergence plot (Fig. 9, p.7).
8. **Implications.** (I) Gains are against an unspecified FT under unbalanced, high demand. This is not evidence for a lever we can use.

## 4. Genders & Razavi 2016: Using a deep RL agent for TSC (arXiv 1611.01142)

1. **Setting (P).** One synthetic intersection with 4 lanes per approach (dedicated left), 750 m. Acyclic choice among NSG, EWG, NSLG and EWLG. Each action lasts 2 s; transitions are 5 s (p.5). State = DTSE (position/speed cells over 75 m) + phase; reward = change in cumulative delay. The authors argue "defining the action space as choosing between fixed sequences of signal phases is limiting" (p.2).
2. **Demand (P).** Headways follow a Burr or inverse-Weibull distribution by flow class (Table II, p.6). Throughput is about 2,450 veh per 1.25 h (≈1,960 veh/h).
3. **Baselines (P).** **None from traffic engineering.** The only comparison is a shallow-NN Q-learning agent without replay (p.6).
4. **Results (P), Table III, p.7.** Computed from the last 100 *training* epochs: cumulative delay 719 vs 4,085 s (−82 %), queue 13 vs 33, travel time 157 vs 197 s, throughput equal.
5. **Action space.** Not compared; acyclic by design.
6. **Pedestrians.** None.
7. **Techniques (P).** DTSE + CNN + replay credited. Periodically clearing and refilling replay "improved learning" (p.5), but there is no ablation. Training: 1,600 epochs × 1.25 h.
8. **Implications.** (I) This gives no evidence of beating any signal-engineering baseline. It is cited widely but carries no weight for our question.

## 5. Wan & Hwang 2018: Value-based DRL for adaptive isolated intersection signal control (IET ITS 12(9):1005-1010)

1. **Setting (P).** One isolated intersection in VISSIM: 2 lanes plus a 20 m left-turn bay per approach. Action = pick one of 8 NEMA-style phases **every second**, acyclic, with "inter-green limitation and minimum green time" enforced; the values are not given (p.1006). Amber 3 s and all-red 3 s (Table 2, p.1008). State = phase, green/red durations, bay occupancy, cars within 200 m. Reward = system delay between decisions.
2. **Demand (P).** Training: total arrivals ~N(800,100) pcu/h per approach with random split. Test: unsaturated at 800 pcu/h per approach, and oversaturated at 2,000 pcu/h on N and W with 100 on E and S. Training is only **200 episodes × 600 s**.
3. **Baselines (P).** "The fix timing plans were calculated by the delay formulas from Webster [22] ... we used 180 s as our maximum cycle length" for the oversaturated case (pp.1008-1009). **Tuned to each test scenario.** Five random seeds per case.
4. **Results (P), p.1009.** The S-A model (described in §7) improves performance by 20 % (unsaturated) and 15 % (oversaturated) vs the optimised fixed plan, with throughput +17 % when oversaturated.
   - **RL lost (P):** "traditional DQN model could not get higher performance than optimised fix timing plan in the unsaturated scenario, and almost the same level on average throughput in the oversaturated scenario".
5. **Action space.** Not compared. The agent learned to empty the left bay before the through phase and to extend phases (p.1009).
6. **Pedestrians.** None. Fairness and red-light running flagged as open issues (p.1009).
7. **Techniques (P).**
   - (a) Action as network input, so a single Q output (S-A model).
   - (b) **Dynamic discount δ = 1 − E(1−γ)**, where E is the elapsed time between decisions (eq. 4-5, p.1008). Motivation: actions of different duration are otherwise discounted inconsistently. Plain DQN "seems to change phase at each state ... This phenomenon proved the idea about the discount factor" (p.1009).
   - Lower and more stable loss for S-A (Figs 9-10).
   - (a) and (b) are not separately ablated.
8. **Implications.** (I) This is the only paper with a demand-tuned Webster baseline, and plain DQN failed against it, which is consistent with our result. The lever we can use is **time-consistent discounting for transitions of unequal duration**. Check whether our "advance" transitions (yellow + all-red + forced min green) are stored as one step with γ applied once.

## 6. Naeem et al. 2026: Adaptive TSC model for a single isolated intersection using DRL (Sci. Rep. 16:37975)

1. **Setting (P).** One isolated intersection, 4 phases, acyclic phase selection. Each action lasts a fixed 10, 15, 20 or 40 s, plus a 4 s yellow on change (p.9). State = 80-cell occupancy. γ = 0.75. 100 episodes × 1.5 h (Table 2, p.11). The study "did not include pedestrian phases" (p.15).
2. **Demand (P).** 1,000 or 2,000 veh per 1.5 h episode (≈667 / 1,333 veh/h), Weibull arrivals. The benchmark uses a time-varying 12:00-18:00 profile (Table 4, p.12). **One test seed (10,000).**
3. **Baselines (P).** A mathematical model and a firefly heuristic (FBH) from the authors' earlier work. **No FT or actuated baseline.**
4. **Results (P).** RL beats FBH with 20 s actions (Fig. 9). With 40 s actions, "FBH showed a small advantage over RL for portions of the horizon" (p.13).
   - Reward test (Tables 5-7): waiting-time reward → 39 s average wait vs 60 s for the queue reward (10 s action, 1,000 veh).
   - At 2,000 veh: 304 vs 523 s; the composite reward does not dominate.
5. **Action duration (P).** 10 s vs 15 s chunks (Tables 5 vs 6): wait 39→75 s (waiting-time reward) and 60→118 s (queue reward). Shorter fixed chunks are clearly better here.
6. **Pedestrians.** None.
7. **Techniques (P).** "the composite reward does not consistently achieve the best value for every metric" (p.16). The reward picks the metric that improves.
8. **Implications.** (I) Reward-metric alignment matters more than reward sophistication. This paper is weak evidence overall: one seed and no FT baseline.

## 7. Li, Wu, Xu, Wang, Hu 2020: Adaptive TSC model on intersections based on DRL (J. Adv. Transp. 6505893)

1. **Setting (P).** Single intersection plus a 4-intersection grid; we focus on the single one. Each approach has 1 left, 1 through and 1 through/right lane. **Fixed order** NSG → NSLG → EWG → EWLG. Action = change or keep, decided **every 15 s**; a phase may be kept at most 3 rounds (≤45 s); yellow 3 s (p.4). No pedestrians. Reward = c − c·(W/Wm)², with waiting counted below 2 m/s.
2. **Demand (P), Table 2, p.10.** SL1: 8 movements × 500 veh/h (4,000 veh/h, steady, even). SL2: flows reverse direction at 1,800 s. SL3: steady, uneven (500/250). Travel times of 90-240 s indicate heavy saturation (I).
3. **Baselines (P).** "Webster fixed signal timing control ... duration of each of the phases are 15 s, 33 s, 8 s, and 17 s" (SL3 example), plus LQF and tabular Q-learning (p.9).
4. **Results (P), Tables 3-4, pp.10-11.** Travel time vs Webster: SL1 −7.7 %, SL2 −46.4 %, SL3 −30.7 %. Vs LQF: −3.5 / −47.8 / −26.6 %.
   - **Near tie (P):** "Although the Webster method performs fine under SL No. 1 (because a round-robin manner is suitable under evenly distributed steady traffic), it performs badly under the other two conditions" (p.9). In SL2 a single Webster plan faces a mid-run reversal of demand.
   - Evaluation runs on the training data sets; seeds are not reported.
5. **Decision interval (P), Fig. 12, p.13.** Travel time stays below 230 s for Δt ∈ [8, 27] s and is minimal at 15 s; it is worse below 8 s and at 40 s. "Δt has a negligible influence on performance as long as it is between 8 and 25 s" (p.4).
6. **Pedestrians.** None.
7. **Techniques (P).** CNN on position and speed maps; global state helps in the grid case (DQN base vs full: −10 to −32 %). The single-intersection improvement over tabular Q-learning is only 2.6-8.4 %.
8. **Implications.** (I) This is the closest action space to ours, hold/advance in a fixed order. **With steady, balanced demand the gain over Webster is only 7.7 %**; the big gains come from a demand pattern a fixed plan cannot match. This matches our stationary-demand finding.

## 8. Liang, Du, Wang, Han 2019: A deep RL network for traffic light cycle control (IEEE TVT 68(2):1243-1253)

1. **Setting (P).** One synthetic intersection with 3 lanes per approach, 150 m lanes, SUMO. **Fixed phase order, cycle-level action:** each cycle, one phase changes by ±5 s (9 actions), within **0-60 s per phase (min 0 s = phase skip)** (p.1247). Yellow 4 s. State = 60×60 position/speed grid. Reward = change in cumulative waiting between cycles. 3DQN = double + dueling + rank-based PER + soft target.
2. **Demand (P).** 1/10 veh/s per lane (≈4,320 veh/h in total). "Rush hours" doubles W→E (p.1252). Stationary.
3. **Baselines (P).** "the traffic light's duration is fixed. We set it to be 30 seconds and 40 seconds for every phase" (p.1251). Also ATSC (Webster on recent cycles) and a queue-state DQN. **The FT uses arbitrary equal splits.**
4. **Results (P).** Average wait ≈26 s vs >35 s for FT (≥25.7 %); rush hour 33 vs >45 s (26.7 %) (pp.1251-1252). These are **training-episode curves** (Figs 7-8, 10); there is no held-out test.
5. **Action space.** Not compared.
6. **Pedestrians.** None.
7. **Techniques (P), ablation Fig. 9.** Removing double, dueling or PER: the full model reaches >−47,000 cumulative reward vs <−50,000 for each ablation (≈6 %), and learns faster. There is no traffic-metric ablation.
8. **Implications.** (I) The cycle-level fixed-order action is close to a "split-adjusting" variant we could add, but the 25 % gain is against equal splits, and the 0 s minimum is not allowed for us.

## 9. Ducrocq & Farhi 2023: Deep reinforcement Q-learning for intelligent TSC with partial detection (IJITS Res. 21:192-206; HAL/arXiv version read)

1. **Setting (P).** One synthetic intersection in three variants: (a) 2-phase, 2×2 lanes; (b) 4-phase, 3×3 lanes; (c) 4-phase, 4×4 lanes. Acyclic phase selection, with Tg,min = 10 s, yellow 3 s, all-red 2 s (pp.3, 5-6). State = partial DTSE from connected vehicles (penetration 0-100 %). Reward = 1 − tsd/tsd_max (total squared delay, normalised by its running maximum "for learning stability", p.5). 3DQN.
2. **Demand (P).** **Randomised per episode:** 100-1,000 veh/h per approach, random turning ratios, random penetration (p.6). Training: 4 M steps. Test: 1,000 episodes per scenario (3,000 h).
3. **Baselines (P).** MP and SOTL (µ = 50, ν = 3) only. **No FT.**
4. **Results (P), Fig. 5, p.7; values read from the figure.** EMTD (DQN / MP / SOTL): (a) ≈54 / 68 / 90; (b) ≈38 / 91 / ~150; (c) ≈33 / 56 / 122.
   - DQN's main advantage is a much lower spread across episodes (Fig. 4).
   - **Near tie (P), 2-phase case:** "a small improvement ... We assume that this scenario is simple and does not allow for a relevant margin of progress and further optimization past actuated methods" (p.8).
   - Below 20 % penetration the agent holds phases "for very long times, creating jams"; the suggested fix is a maximum green (p.8).
5. **Action space.** Not compared.
6. **Pedestrians.** None. Listed as future work (p.9).
7. **Techniques (P).** Training on randomised demand. Reward normalisation and squared delay credited with fairness; grid-searched hyperparameters (lr 1e-4, γ 0.99, τ 1e-3). Partial detection: within 20 % of full detection for penetration ≥ 40 % (Fig. 7).
8. **Implications.** (I) Evidence for **training on randomised demand** (robust, low-variance policies) and for normalised, convex delay rewards. The headline margin over MP partly reflects MP's own instability with acyclic 10 s minimums.

## 10. Pálos & Huszák 2020: Comparison of Q-learning-based traffic light control methods and objective functions (SoftCOM 2020)

1. **Setting (P).** One intersection with **only through and right turns**, 2 phases, SUMO. **Fixed order:** extend or switch every 1 s, 3 s amber, no min green (p.3). State = count, occupancy and speed from 50 m detectors + phase (13 inputs).
2. **Demand (P).** Training on sinusoidal per-route insertion probabilities (eq. 5). The test is a single 1,000-step randomTrips run (p.4).
3. **Baselines (P).** **None** (no FT, actuated or MP).
4. **Results (P), Table II, p.5.** Waiting time: DQN 39.97 s, Dueling 40.31, Double 27.75, D3QN 26.33. Reward functions: speed (ASMax) and throughput−queue (TMQMax) make "the model decide to change the lamp phase in almost every step" (p.5).
5. **Action space.** Not compared.
6. **Pedestrians.** None.
7. **Techniques (P).** D3QN "represent a major advance" in learning dynamics (p.5), but this rests on one run and one short test (I).
8. **Implications.** (I) This is weak evidence. It does warn that a 1 s fixed-order hold/advance with no min green plus a speed or throughput reward yields flickering, which our min greens prevent.

## 11. Bouktif, Cheniki, Ouni, El-Sayed 2023: DRL for TSC with consistent state and reward design (KBS 267:110440)

1. **Setting (P).** One synthetic intersection with 4 lanes per approach (dedicated left), 750 m, SUMO. **Acyclic** 4-phase selection, green chunk 15 s + yellow 3 s (p.7). DDQN + PER. State/reward pairs are consistent: queue/queue (QSR), count/count (NSR), wait/wait (WSR).
2. **Demand (P), Table 2, p.8.** Flow1 4,000 veh/h (high), Flow2 1,500 (low), Weibull; Flow3 and Flow4 use the same levels with a normal profile. **Trained on Flow1 only**, tested on all flows with 10 seeds.
3. **Baselines (P).** "Fixed time ... The duration of green phases is set to 30 seconds and the yellow phase duration is 3 seconds" (p.9). This is an **equal-split 132 s cycle used for both 4,000 and 1,500 veh/h** (I). The other baselines are DTSE, LIT and PressLight agents on the same DDQN-PER.
4. **Results (P), Table 6, p.10.** Travel time: FT 260.7 / 164.5 / 217.3 / 161.4 s; best ours (NSR) 142.8 / 137.3 / 141.5 / 135.2; PressLight 145.5 / 138.4 / 144.2 / 136.1.
   - **Per demand level (I):** high demand −45 % vs FT, low demand **−16.5 %**.
   - Across all RL designs the spread is only 137-160 s, i.e. **design choices move the result by about 10 %, while the untuned FT accounts for the rest**.
5. **Action space.** Green chunk 10 / 15 / 30 s "affects the performance" (Fig. 8, figure only, p.13).
6. **Pedestrians.** None.
7. **Techniques (P).**
   - Penalty process (an extreme negative reward when the episode reward falls below a threshold): queue 40.8→26.5 with PP, t-test p = 0.001 (Table 9, p.12).
   - Ablation (pp.13-14): "the adoption of the DDQN and PER options improve slightly the stability of learning. But it is still not easy to conclude the positive impact on performance".
   - Robust to lr, initialisation and ε decay (Appendix).
8. **Implications.** (I) Algorithm additions buy stability, not mean performance. The gain shrinks at low demand even against a poor FT. A catastrophic-state penalty is a cheap stability lever.

## 12. Tan et al. 2022: DRL for TSC model and adaptation study (Sensors 22:8732)

1. **Setting (P).** One synthetic intersection with 4 lanes per direction, 750 m, SUMO. Acyclic 4-phase selection, green chunk 6 s + yellow 3 s (Table 4, p.10). State = max queue per 8 movements. Reward = −average delay. Plain DQN with γ 0.9, 200 episodes × 6,000 s.
2. **Demand (P), Table 5, p.11.** Four training designs over 5 × 1,200 s periods: Model 1 is all N-S (extreme), Model 2 balanced, Model 3 mildly unbalanced, Model 4 progressively unbalanced (the most diverse). The total volume is not stated.
3. **Baselines (P).** SAC (Mao's), an "adaptive signal control method" and a "multi-time fixed timing" plan. **Neither of the last two is specified.**
4. **Results (P).**
   - Generalisation (Tables 10-12, pp.14-15): average delay on new splits is Model 1 **802-941 s** (failure), Model 2 **263.85 s** on the extreme split, Model 4 4.3-8.1 s.
   - Execution (pp.16-18), test scenario 1: average *cumulative* delay DQN 13.75 s vs adaptive **11.34 s** vs SAC 14.02 vs fixed 19.87, so **DQN loses to adaptive control**. On average delay, the reward-aligned metric, DQN wins (4.11 vs 5.48 s). Test scenario 2: DQN best on both (15.13 vs 15.69 cumulative).
   - Authors: "The average cumulative delay data of the DQN model is a bit worse than it, but the gap is small" (p.16).
5. **Action space.** Not compared.
6. **Pedestrians.** None.
7. **Techniques (P).** **Diversity of training demand** is the main lever: "the more complex the designed traffic demand ... the greater the possibility for the model to explore the knowledge fully" (p.19). DQN wins on the metric it is rewarded for and can lose on others.
8. **Implications.** (I) This is the strongest single piece of evidence for training on varied demand. It also warns that a policy trained per period on one stationary demand can be brittle. Report the metric the reward targets *and* the others.

## 13. Kang, Huang, Lu, Liu 2023: A Dueling DQN method for low-carbon TSC (Applied Soft Computing 141:110304)

1. **Setting (P).** One synthetic intersection, 390 m legs, separate R/T/L lanes, SUMO. Acyclic 4-phase selection, **fixed 20 s green "to meet the needs of pedestrians crossing the street"** (p.2) + yellow 3 s + red 2 s (p.4). Dueling DQN. State = per-lane counts and queues + phase, either at the decision instant (FD1) or over the whole 20 s period (FD2/CD/LS = MLP, CNN or LSTM). Reward = −CO₂ or −delay over the period.
2. **Demand (P).** Training: 6 h with per-lane arrival rising hourly from about 2,000 to 4,200 veh/h in total (Table 3, p.10). Test: a 3 h rush of about 3,100-3,450 veh/h (Table 5, p.11), **inside the training range**, with 8 seeds.
3. **Baselines (P).** FT (no values given), MP, and **DWB = Webster re-optimised every 1,800 s**, cycle 100-200 s, min green 20 s (p.8), i.e. tuned online to demand.
4. **Results (P), Table 6, p.12.** Average delay: FT 60.62, DWB 50.26, MP 48.35, FD1 44.48, LS_20 42.85 s. **Vs re-tuned Webster −14.7 %, vs MP −11.4 %**, vs FT −29 %. The DRL variants span 42.9-48.8 s (Table 7).
5. **Action space.** Not compared.
6. **Pedestrians.** Only through the 20 s green length; not simulated.
7. **Techniques (P).** Decision-period state (LSTM over 20 samples) vs decision-instant state: 44.48→42.85 s (−3.7 %), with faster training (Table 4). CO₂ reward vs delay reward: similar (42.85 vs 43.76 s best).
8. **Implications.** (I) Even with acyclic control and no pedestrian timing, the margin over a demand-tuned Webster and over MP is only 11-15 %. Summarising within-interval history is a small but cheap state lever.

## 14. Lv, Wang, Ma 2025: Carbon emission reduction in traffic control, Rainbow DQN signal timing (Appl. Sci. 15:1101)

1. **Setting (P).** Real intersection in Jinhua (CN), SUMO, 400 m approaches, right turns uncontrolled. Phases NSG/NSLG/EWG/EWLG; extend by 5 s or switch; **min 10 s, max 50 s**, yellow 3 s (p.6). The order is not stated explicitly. In the volume sweep, "green signal duration to 3 s and the yellow light duration to 2 s" (p.21). Rainbow + ACmix attention. Reward = queue-weighted mix of Δwait and ΔCO₂ (eq. 11-13, p.8). No pedestrians (assumption 5, p.15).
2. **Demand (P).** Field peak 4,576 pcu/h, Weibull 2 h, 10 test flows from the same distribution. Volume sweep at 2,400 / 3,600 / 4,800 pcu/h (p.21).
3. **Baselines (P).**
   - **Field plan, cycle 179 s** (p.13).
   - "Webster" with greens 7/7/8/4 s + yellow 4 s (Table 4, p.14). (I) This is implausible for 4,576 pcu/h, so the baseline is broken.
   - Actuated with min 5 s and max 50 s.
4. **Results (P).** Wait 19.30 s for the proposed method: −57.95 % vs field timing, −27.58 % vs actuated, −14.5 % vs D3QN (pp.16-17).
   - Volume sweep (Table 9): Webster 13.51 / 20.51 / 35.91 s, actuated 10.89 / 18.34 / 39.26, proposed 4.38 / 6.88 / 11.46.
   - **RL lost or tied (P):** at 4,800 pcu/h D3QN (22.70 s) is worse than DQN (21.09). At 90 % EV share, the DQN/D3QN CO₂ results show "no significant difference compared with the actuated signal timing" (p.21).
   - Model chosen as the best training epoch (92nd for Rainbow) (p.16).
5. **Action space.** Not compared.
6. **Pedestrians.** None.
7. **Techniques (P).** Rainbow vs D3QN −14 % wait and vs DQN −17 %, but DQN and D3QN are mutually inconsistent. Credit goes to attention, Rainbow and the dynamic reward weights, all bundled with no clean ablation (I).
8. **Implications.** (I) Biggest gains against a long field cycle (179 s) with 3-10 s minimum greens and no pedestrians, which is exactly the constraint removal we cannot do. The −28 % vs actuated is the more credible number.

## 15. Zhang et al. 2025: TSC optimisation with an attention-mechanism, updated-weights double DQN (Complex & Intelligent Systems 11:217)

1. **Setting (P).** Real intersection in Quanzhou, VISSIM 4.30. **Fixed phase order (the field order), action keep/switch, step_time 5 s**, with min and max green (values not given) and yellow 3 s within the step (p.4; Table 2, p.11). The authors justify the fixed order: "the switching of signal phases should have a fixed sequence to avoid irregular changes between different phases" (p.4). State = DTSE over 200 m. Reward = speed change + (2/3 × fixed-plan average queue − current queue) (eq. 1-2, p.5).
2. **Demand (P), Table 1, p.10.** Video counts: off-peak 09-10 h and peak 17:30-18:30 (≈4,000-5,300 veh/h). Each iteration is 30 min; 200 iterations.
3. **Baselines (P).** **The field plan: 141 s cycle, phases 32/32/32/25 s** (p.8), applied unchanged to both off-peak and peak (I), plus DQN-family variants. No actuated or MP baseline.
4. **Results (P), Tables 3-4, p.12, averaged over the last 20 *training* rounds.**
   - Delay off-peak: fixed 36.83 s, DQN 18.33, DDQN 18.29, Dueling 18.83, D3QN 18.71, AMUW 17.96.
   - Delay peak: fixed 62.90, DQN 30.07, DDQN 29.15, Dueling 28.83, AMUW 27.93.
   - Vs fixed: −51 % and −56 %. Vs the next-best variant: 1.8-3.1 %.
5. **Action space.** Not compared.
6. **Pedestrians.** None ("pedestrian signal coordination" listed as future work, p.13).
7. **Techniques (P).** The attention block and the loss weighting are credited with 2-3 %. Variants spread about 5 % ("Least value" rows show D3QN/DRQN worst cases up to 46 s).
8. **Implications.** (I) This is the closest action space to ours (fixed order, 5 s, field-plan baseline). Its 51-56 % gain is plausible only because (i) the field plan's 141 s cycle is applied at off-peak too, (ii) there are no pedestrian minimum greens, so the agent can run short cycles, and (iii) results are training-time with no held-out seeds. Our cycle-free AM result (−24 % vehicles, +15-20 s pedestrian wait) is the same mechanism once pedestrian timing is charged.

---

## Synthesis

**Bottom line.** Every large gain in these 15 papers is against an untuned or mismatched baseline, uses an acyclic or short-minimum action, or both. **No paper includes pedestrians.** Where a paper did use a demand-tuned baseline or an adaptive one, the result was a small gain (7-15 %), a tie or a loss, the same pattern we see:
- Wan p.1009: plain DQN below the Webster-tuned plan.
- Li 2020 Table 4: −7.7 % in steady, balanced demand.
- Kang Table 6: −15 % vs re-tuned Webster.
- Prastiyanto Table 8: two variants lose to MP.
- Tan p.16: loses to adaptive control on cumulative delay.
- Ducrocq p.8: 2-phase case "no relevant margin".
- Mao Fig. 12 (I): fixed-order SAC below MP on real Hangzhou data.

DQN, Double DQN and Dueling are within about 5 % of each other wherever they were compared fairly (Prastiyanto Tables 5-8, Zhang 2025 Tables 3-4, Kang Table 7, Bouktif §6.6), which matches our finding.

**Levers ranked.** Evidence = strength of support; Applicability = fit to fixed N→S→E→W split phasing with pedestrian minimum greens, a coordinated corridor and our conclusion rule.

| # | Lever | Evidence | Applicability | Where |
|---|---|---|---|---|
| 1 | Train one policy on **varied demand** (volumes spanning AM/PM/night ± perturbation, random turning ratios and pedestrian rates), keep held-out test demand | Moderate: Tan Tables 10-12 (narrow training gives 264-941 s delay on unseen splits vs 4-8 s for diverse training); Ducrocq §V.A/Fig. 4 (randomised training gives low-variance EMTD); Mao p.178, env-dynamic | High; may also reduce our checkpoint-to-checkpoint instability (I) | Tan pp.14-15, 19; Ducrocq p.6, 8; Mao p.178 |
| 2 | **Time-consistent discounting and reward for transitions of unequal length** (γ^(Δt/5) and the reward summed over the same seconds when "advance" brings yellow + all-red + forced min green) | Moderate-low: one paper, 5 seeds, confounded with the S-A network, plus SMDP theory | High and cheap; **check our implementation first** | Wan §3.3 eq. 4-5, p.1008; p.1009 |
| 3 | **Align the reward with the pre-set metrics:** vehicle delay plus a pedestrian term weighted or constrained so the pedestrian-wait CI is not > 0 (rule-aware weight, not the veh/ped ratio) | Moderate: the reward chooses which metric improves (Naeem Table 5: 39 vs 60 s; Tan p.16; Bouktif Table 6 spread ≈10 %; Mao Fig. 13) | High: directly targets our +15-20 s pedestrian penalty (I) | Naeem pp.15-17; Tan pp.16-18; Bouktif p.10; Mao p.175 |
| 4 | **Stabilisers:** Double DQN target, soft target update (τ 0.001-0.01) instead of a hard copy every 250 updates, normalised reward (z-score or running max), penalty for catastrophic states (gridlock or pedestrian wait over a limit) | Moderate for stability, weak for mean gain: Mao Table 4 env-dynamic (DQN −1382±156 vs DDQN −328±62); Bouktif Table 9 (penalty: queue 40.8→26.5) and §6.6 ("slightly the stability"); Liang Fig. 9 (≈6 % reward) | High (instability is our symptom); expected mean gain small | Mao pp.168-169, 174-175; Bouktif pp.12-14; Ducrocq p.5; Prastiyanto pp.6-7 |
| 5 | **Longer training** (papers simulate 33 h (Wan) to 3,000 h (Gao), most ≥ 200 h; ours is 150 × 1 h per period) | Weak: no ablation anywhere | High and cheap; pair with #1 | Gao p.6; Genders p.5; Bouktif p.8; Ducrocq p.6; Kang Table 2 |
| 6 | **Cycle-level split adjustment within the field cycle** (±5 s on one stage per cycle, fixed order, coordinated cycle and offset kept) as an action variant alongside force-off | Weak: Liang's 25 % is against equal splits; Mao's phase-duration action was worst | Medium: keeps coordination and pedestrian minimums; at best expect parity to small gains (I) | Liang pp.1246-1247; Mao Fig. 12 |
| 7 | **State:** add within-interval history (decision-period summary); otherwise our 39-dim state is already richer than needed | Weak-moderate: Kang −3.7 %; Mao Fig. 11 ("more traffic information did not yield significantly better performance"); phase in the state not useful | Low marginal value | Kang Tables 6-7; Mao p.175 |
| 8 | **Decision interval** | Moderate: Li Fig. 12 plateau at 8-27 s; Naeem 10 vs 15 s chunks; Bouktif Fig. 8 | Low: our 5 s grid with hold already lies in the good region | Li pp.4, 12-13; Naeem Tables 5-6 |
| 9 | Algorithm upgrades (Dueling, PER, Rainbow, attention) | Weak and inconsistent: within about 5 % in fair comparisons; Rainbow +14-17 % only in a confounded bundle (Lv) | Low: will not change the verdict against a good fixed plan | Prastiyanto p.12; Zhang 2025 p.12; Lv pp.16-18 |

**Gains that came from weak baselines, unconstrained action spaces or unrealistic demand** (use these to say honestly why our gains are smaller):
- **Arbitrary equal-split FT, not tuned to demand.** Liang (30 or 40 s per phase, p.1251); Bouktif (30 s per phase at both 4,000 and 1,500 veh/h, p.9; −45 % / −16.5 %); Prastiyanto (equal 30 s, "cycle" wording ambiguous, p.8).
- **Unspecified FT applied to every random flow.** Mao (FT [54], p.174); Gao (an unspecified "predetermined cycle", p.7; "up to 86 %" near saturation).
- **Field plan used outside its period or against a broken Webster.** Zhang 2025 (the 141 s plan applied at off-peak, −51 %); Lv 2025 (179 s field cycle −58 %; "Webster" greens 7/7/8/4 s at 4,576 pcu/h).
- **Single plan against demand that reverses direction mid-run.** Li 2020 SL2 (−46 % vs −7.7 % with steady, even demand).
- **No signal-engineering baseline at all.** Genders (shallow NN), Pálos (none), Naeem (firefly heuristic), Ducrocq (MP/SOTL only).
- **Acyclic phase selection** in 10-11 of 15 papers. Lv is ambiguous, and Gao's 2-group choice is equivalent to hold/switch. Only Li 2020, Liang, Pálos and Zhang 2025 use a fixed order. Mao Fig. 12 attributes roughly a 1.8× smaller |reward| to it vs fixed order (Hangzhou and dynamic flows), i.e. our N→S→E→W constraint forgoes most of it.
- **Short or zero minimum greens and no pedestrians in every paper.** Minimums: Liang 0 s (phase skip), Pálos 1 s, Genders 2 s, Lv 3 s (volume sweep) or 10 s, Mao 5 s, Ducrocq 10 s, Tan 6 s chunks. Ours is 30-35 s per stage, and the night plan is already at the minimum with 3 s slack per cycle. Gains at low demand in the literature come from short, skippable phases that we cannot use.
- **Relaxed geometry or policy.** Prastiyanto's conflict-free free left turn (27-35 %).
- **Oversaturated or unbalanced synthetic demand,** where FT delay "increases exponentially". Gao (p.7); Li SL1-3 at 4,000 veh/h on single-lane movements; Liang ≈4,320 veh/h on 150 m lanes.
- **Optimistic evaluation.**
  - Training-time or training-demand evaluation: Genders, Liang, Zhang 2025, Li 2020, Prastiyanto.
  - Best of N runs or best epoch: Mao (best of 10), Prastiyanto (best of 10), Lv (best epoch).
  - A single test seed: Naeem, Pálos.
  - Our 10 fresh test seeds with validation-selected checkpoints, a paired CI, and a rule that also requires pedestrian wait not to worsen are stricter than any of these.

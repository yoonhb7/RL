# Reader B notes (2026-12-06): why do pedestrian-aware, fairness and corridor papers beat their baselines, and which levers can we use?

Brief: `읽기_지침_성능.md` (same folder). Earlier notes on some of these papers, which are not repeated here:
`../문헌노트_2026-12-05/보행논문A_Han_Cao_Polyantseva.md`, `보행논문B_Poudel_Galvao_Cederle.md`, `공정성_Mao_Raeis_Zhu.md`.
Those notes cover state, reward and hyperparameter details. This file covers the new questions: baselines, losses or ties, action-space constraints, how pedestrians and vehicles both improved, and coordination.

Conventions
- (P) = the paper states it, with its location. (I) = my inference. Quotes are verbatim from `pdftotext -layout` output.
- Page numbers are journal page numbers where the PDF prints them. Otherwise they are PDF pages.
- File note (P): `joint-pedestrian-vehicle-2025.pdf` and `Joint Pedestrian and Vehicle Traffic Optimization in Urban Environments using Reinforcement Learning.pdf` are byte-identical (same md5). Items 3 and 4 of the reading list are therefore one paper (Poudel et al.).
- File note (P): `single-agent-urban-corridors-2026.pdf` is Li et al. 2026, J. Adv. Transp. 2026:5134018. It is a different paper from `cenlight-2023.pdf`.

Our constraints, as used in the "Implications" items: fixed N→S→E→W split phasing. Each stage's min green equals pedestrian lead + G + P (31/30/34/35 s, sum 147 s). Field cycles are 170 s (AM, PM) and 150 s (night). The west neighbour is coordinated with us. Conclusion rule: vehicle-delay CI < 0 AND pedestrian-wait CI not > 0.

---

## 1. Han et al. (2022), "DRL for Intersection Signal Control Considering Pedestrian Behavior", Electronics 11:3519

1. Setting
   - (P) Single intersection with 100 m legs; a standard synthetic intersection plus a Fuzhou intersection (Wuyi–Qunzhong).
   - (P) Four phases: EW, EWL, SN, SNL (Table 1, p.6). Pedestrians cross only with the parallel through phase. Left phases carry no pedestrians.
   - (P) Action: acyclic phase selection every 1 s, with a 3 s yellow on change: "The agent selects the action phase every second so that the signal light's execution phase and time are not fixed" (§3.2.2, p.6).
   - (P) Min green is a soft reward penalty only: "the minimum green light time for vehicles is 10 s" (Eq. 8, p.7). Pedestrian clearance is not enforced.
   - (I) The agent can therefore give a crosswalk a green shorter than walk + clearance.
2. Demand
   - (P) A 15-min manual count (17:30–17:45) expanded to an hour (Table 4, p.12). Vehicles about 2,690 pcu/h; pedestrians 4,732/h.
   - (P) Stationary demand, one period.
3. Baselines
   - (P) "The fixed durations in this work were set to 30 s and 40 s" (p.10). These are arbitrary equal splits.
   - (P) Webster (p.10). Dueling DQN without pedestrian terms.
   - (P) No actuated baseline. No baseline was tuned to pedestrians.
4. Results
   - (P) Actual intersection, Table 5 (p.14). Pedestrian wait: Ours 11.67 s, Webster 48.42 s, FT40 32.06 s, Dueling DQN 28.30 s.
   - (P) Throughput: 1,190 vs 1,154 (Webster) vs 1,119 (FT40) pcu/h, i.e. +3.1% / +6.3%.
   - (P) Vehicle delay is given for the RL run only: "the average delay per vehicle was reduced to about 98 s" (p.13). No baseline vehicle delay is reported.
   - (P) Results are training-epoch averages: "we used the average value of each epoch as the result for each epoch" (p.11).
   - (P) No case where RL lost. Webster's pedestrian wait (48 s) was worse than FT40 (32 s); the paper does not explain this.
5. Action-space effect: (P) not studied.
6. Pedestrians
   - (P) Pedestrian position grid, pedestrian red duration in the state, and a hinge penalty on red time above 70 s: "the maximum waiting time for pedestrians to cross the street is 70 s so we take this value as 70 s [28,29]" (Eq. 7, p.7).
   - (I) Both groups improved through three conditions together: (i) phases selectable every 1 s, so cycles are far shorter than FT 30/40 s per phase or Webster; (ii) pedestrians are served by through phases that the agent picks often; (iii) the comparison is against arbitrary or Webster plans.
   - (I) The paper gives no vehicle-delay comparison, so "both improved" is shown only for pedestrian wait and throughput.
7. Techniques credited: (P) 3DQN, the pedestrian grid state, the 70 s hinge, and 6 parallel environments (Table 2). No ablation except the comparison with Dueling DQN without pedestrian terms.
8. Implications (I)
   - The 70 s hinge (cited to Chinese pedestrian-tolerance studies) is a template for a pedestrian long-wait term.
   - Its gain comes from acyclic 1-s control with no pedestrian clearance constraint. That lever is not available to us.

## 2. Cao et al. (2025), "Intelligent connected adaptive signal control considering pedestrians based on EXP-DDQN", PLOS ONE 20(6):e0322945

1. Setting
   - (P) Zhengzhou Longhu network imported from OSM, with 50% CAVs (p.13–14).
   - (P) Four-way intersections have "2 vehicle phases and 2 pedestrian phases" (p.13). The vehicle phases are NS through+left and EW through+left; the pedestrian phases are pedestrian-exclusive.
   - (P) Action: green increment ΔG within [Gmin, Gmax] (Eq. 16), plus a choice of next phase ψ ∈ {1..Ω, Ωp}, where Ωp is the pedestrian-exclusive phase (Eq. 17, p.8).
   - (P) "For unsaturated traffic conditions, strict phase order may not be necessary, allowing ψt direct jumps from the current phase to any other phase. However, in saturated or oversaturated conditions, fixed phase order constraints must be considered" (p.8). In that case ψ is limited to ±1, "with an additional Boolean variable indicating whether the pedestrian phase should be activated."
   - (P) Gmin and Gmax values, decision interval and yellow are not given numerically.
2. Demand
   - (P) Counts at nodes allocated by Monte Carlo (p.14). No veh/h is printed.
   - (P) Day split into AM, midday and PM peaks plus off-peak (p.17).
3. Baselines
   - (P) Webster [26], DQN and DDQN (p.16). There is no actuated baseline.
   - (P) How Webster handles the pedestrian phases is not stated. (I) Presumably it serves them every cycle.
4. Results
   - (P) Table 3 (p.20), Webster vs EXP-DDQN: vehicle delay 10.21 s vs 6.89 s (−32.5%); pedestrian wait 21.58 s vs 13.99 s (−35%); conflicts 745 vs 545.
   - (P) DQN 8.5 s / 19.33 s; DDQN 7.64 s / 16.24 s.
   - (P) Some local losses are admitted: "a few local intersections exhibit slightly higher delay metrics compared to some methods during specific time periods" (p.19).
   - (P) Limitation: "its performance may be limited in highly congested networks with extreme pedestrian flows" (p.20).
5. Action-space effect
   - (P) Acyclic vs ordered action is described but not compared numerically.
6. Pedestrians
   - (P) Pedestrian-exclusive phase activation is part of the action. The reward includes a Heaviside long-wait penalty, −η2·Θ(W − Wth) (Eq. 24, p.9).
   - (I) Both groups improve because a pedestrian-exclusive phase that Webster runs every cycle can be skipped when nobody waits and called early when a crowd forms. The vehicle delays (7–10 s) show strongly undersaturated conditions.
7. Techniques credited
   - (P) MC-greedy exploration plus prioritized replay (Table 1).
   - (P) Gain over DDQN: delay −9.8%, pedestrian wait −13.9% (p.19).
   - (P) Table 2 hyperparameters are visibly misaligned, e.g. "Number of Neurons per Layer 0.9". (I) They are not usable.
8. Implications (I)
   - The only paper in this set that explicitly restricts the phase order under saturation and makes pedestrian activation a separate Boolean. That is close to "pedestrian actuation within a fixed order", but it is not evaluated separately.
   - Its gains are against Webster with an always-served pedestrian-exclusive phase. Our site has no pedestrian-only stage, so the lever does not transfer directly.

## 3+4. Poudel et al. (2025), "Joint Pedestrian and Vehicle Traffic Optimization in Urban Environments using RL", arXiv:2504.05018v2 (two identical files)

1. Setting
   - (P) A 750 m campus corridor (Craver Rd): one intersection (INT) plus 7 signalized mid-block crosswalks, controlled by one PPO agent (§III, Fig. 1–2).
   - (P) INT action: one of 4 configurations, including a dedicated left turn (choice 3) and an all-pedestrian phase (choice 4). Mid-block action: binary vehicle green / pedestrian green.
   - (P) "Each action lasts for 10 simulation steps (N = 10)." "the duration of any other phase can be controlled by repeatedly selecting the same action" (p.3–4). Yellow is 4 s.
   - (I) The RL agent's pedestrian phases can be 10 s, shorter than the 16 s MUTCD pedestrian phase the baseline uses.
2. Demand
   - (P) "network-wide real-world demand of 2223 pedestrians/hr and 202 vehicles/hr" (p.3), from Wi-Fi logs and 21 min of video.
   - (P) Training scales demand per episode: "we randomly scale both pedestrian and vehicle demand between 1× and 2.25×" (§IV.A, p.4).
3. Baselines
   - (P) Unsignalized mid-blocks, and a "Signalized" fixed-time plan.
   - (P) "INT: Operates on a 5-phase cycle with 90-second green periods alternating between N-S and E-W" (p.5). "MB1-MB7: Operate on a 62-second cycle", with a 16 s pedestrian phase ("7-second minimum interval followed by a 9-second clearance") and a 46 s vehicle phase (p.5).
   - (P) There is no actuated or pedestrian push-button baseline.
4. Results
   - (P) At 1×: vehicle wait 20.8 s vs 31.3 s (−34%); pedestrian wait 2.1 s vs 5.9 s (−65%).
   - (P) At 2×: vehicle wait 20.5 s vs 42.6 s (−52%); pedestrian wait 2.0 s vs 6.0 s (−67%) (Fig. 3, p.5).
   - (P) RL only ties Unsignalized for pedestrians: 2.1 s vs 2.1 s at 1×.
   - (P) Unsignalized also ties RL for vehicles at 1×: 20.7 s vs 20.8 s.
5. Action-space effect
   - (P) No ablation.
   - (P) The RL agent switches "more than fivefold" as often: "an average of 284 switches compared to 54 in signalized control" (p.6).
   - (P) Limitation: the switching "breaks traffic flow continuity" (§V, p.7).
6. Pedestrians
   - (I) Both groups improve because a fixed 62 s mid-block cycle at 202 veh/h is replaced by service on demand. Pedestrians get green when present, and vehicles are not stopped for empty crosswalks. This amounts to pedestrian actuation versus a non-actuated plan.
   - (I) The 90 s INT green periods are a very long cycle for 202 veh/h.
7. Techniques credited
   - (P) Coordination emerging under a single agent: mid-blocks green together rises from 3.55 to 3.75 (Fig. 4b).
   - (P) Demand randomization, credited for generalization to unseen 0.5–2.75× (Fig. 3).
8. Implications (I)
   - Training on scaled demand is cheap and usable by us.
   - The headline gains come from a weak (non-actuated, long-green) baseline, very low vehicle demand, extra phases the baseline lacks, and RL pedestrian phases shorter than MUTCD.

## 5. Polyantseva, Gorodnichev & Kulagin (2026), "Adaptive TSC based on RL with consideration of vehicle and pedestrian flows", T-Comm 20(5):57–66

1. Setting
   - (P) One synthetic 4-arm, 12-lane intersection with signalized crossings and "Two main phases" (Table 2, p.62).
   - (P) Action: "a0 means maintaining the current phase, and a1 switching to the next phase" (p.60). This is hold/switch in fixed order.
   - (P) Minimum phase 10 s; decisions every 1 s.
   - (P) How pedestrian greens relate to the phases is not stated. (I) Probably concurrent with the vehicle phases.
2. Demand: (P) "Low, Medium, High Intensity" (Table 2), with no veh/h values. Routes come from SUMO tools and include buses and trucks (p.62).
3. Baselines
   - (P) "Fixed control ... phases switched according to a predetermined cycle" (p.61). Cycle and split values are not given.
   - (P) No actuated baseline.
4. Results
   - (P) Table 4 (p.62): pedestrian wait 45 → 25 steps; vehicle wait 60 → 42 steps.
   - (P) Table 5 (p.62), read literally, shows Fix better than DQN at every load. Low load: pedestrian 20 vs 31, vehicle 30 vs 39. High load: pedestrian 38 vs 62.
   - (P) The Medium rows of Table 5 equal Table 4's numbers with the labels swapped.
   - (I) The labels are probably swapped, as the 12-05 notes concluded. The table cannot support any claim.
   - (P) "At low traffic loads, the difference between the methods is usually smaller, since the fixed cycle does not yet introduce significant losses" (p.63).
5. Action-space effect: (P) none.
6. Pedestrians
   - (P) The pedestrian weight rises when the waiting count p ≥ p_th (β·k).
   - (P) "it becomes unprofitable for the agent to hold the vehicle phase for a long time if a group of people has already formed" (p.63).
   - (I) In a two-phase cycle, ending a long vehicle phase early shortens the cycle and helps pedestrians crossing the other way.
7. Techniques credited: (P) the reward design and a switching penalty. No ablation. "The obtained values should be considered the result of an initial simulation test" (p.62).
8. Implications (I)
   - The closest action design to ours (fixed order, hold/advance). Its fixed baseline is unspecified and its tables conflict.
   - It cannot be cited as evidence that hold/advance DQN beats a field plan.

## 6. Elharoun et al. (2025), "Adaptive TSC using DRL: a multi-objective approach for single and multi-intersection scenarios", IATSS Research 49:481–492

1. Setting
   - (P) Synthetic 4-arm intersection with 300 m legs; real Hangzhou and Cologne intersections; a 6-intersection Cologne corridor (§4.1).
   - (P) No pedestrians.
   - (P) Action: next green among NSG/EWG, with a 4-phase variant (§5.1.6). "the agent can only choose to change the phase if the current phase duration exceeds the minimum green time and can only maintain the current phase if the duration is less than the maximum green time" (§4.3.2, p.485). Yellow is 4 s.
   - (P) Decision interval: 3, 5 or 10 s were tested.
2. Demand
   - (P) Six synthetic scenarios (Table 2, p.484): 2,000–4,000 veh/h (v/c 0.37–0.95) balanced, and 1,800–2,400 veh/h unbalanced 2:1.
   - (P) Turning shares 80/10/10. Wiedemann-99 calibrated for Egypt.
3. Baselines
   - (P) Webster fixed-time, Eq. 4 (§4.5.1).
   - (P) Actuated: "calibrated in SUMO with the same green time settings as those for the DRL-based approaches" (§4.5.2, p.486). The gap setting is not given.
   - (P) Real-intersection fixed-time timing is not described.
4. Results (Table 5, p.489–490; PPO with 6 rewards; Fixed; Actuated)
   - (P) Scenario 1 (v/c 0.37): RL about 8.3 s; Fixed 13.41 s; Actuated 9.52 s.
   - (P) Scenario 4 (v/c 0.95): Reward 2 13.28 s; Fixed 17.03 s; Actuated 24.20 s. Reward 4 (CO₂) gives 29.23 s, worse than Fixed.
   - (P) Scenario 6 (unbalanced 2,400 veh/h): RL 9.84–9.95 s vs Actuated 9.61 s. **RL loses to actuated.**
   - (P) Scenario 5: RL 8.52 s vs Actuated 8.57 s. A tie. Rewards 4 and 5 (10.6 s) lose.
   - (P) Table 4 (p.489): DQN with Reward 3 or 5 gives 16.02 s vs Fixed 13.41 s. **DQN loses to Webster.**
   - (P) "In low-volume scenarios, the fixed method had the fewest conflicts" (§5.1.4).
   - (P) Real intersections (Table 8, p.490): Fixed 203.15 s and 96.21 s vs RL about 20–29 s.
   - (I) Fixed at 203 s, against actuated at 48 s, means the real-intersection fixed plan was clearly not tuned.
5. Action-space / interval effect
   - (P) "3-s and 5-s time interval allows all DRL agents to converge faster and more stably compared to using a 10-s interval" (§5.1.2, Fig. 4).
   - (P) State variants: "no significant difference in control performance" (§5.1.1, Fig. 3).
   - (P) Decentralized PPO on the corridor beat centralized: −26.4% delay (Table 12). There is no fixed-time comparison on the corridor.
6. Pedestrians: (P) none.
7. Techniques credited
   - (P) Reward choice (Tables 5–6) and the PPO algorithm.
   - (P) "As traffic demand increased, the performance gap between reward-based and traditional methods widened" (p.487).
8. Implications (I)
   - This is the best evidence in the set that RL can lose to or tie well-set actuated control under unbalanced moderate demand.
   - It supports our 5 s interval.
   - Its large real-intersection gains come from an untuned fixed plan.

## 7. Cederle, Scatto & Susto (2026), "Balancing Efficiency and Fairness in Traffic Light Control through DRL", IFAC WC 2026, pp.15055–15060

1. Setting
   - (P) One synthetic 4-way 3-lane intersection in FLOW/SUMO.
   - (P) Barnes Dance with three phases (two vehicle phases plus one all-pedestrian phase) and a 5 s yellow after each (p.15058).
   - (P) "we allow the agent to choose at each decision time the specific phase a ∈ A to activate" (§3.1, p.15057). This is acyclic.
   - (P) "the RL agent's control step is fixed at 10 seconds" (p.15058).
2. Demand
   - (P) Table 1: N/S 750–1,000 veh/h, E/W 400–600 veh/h; pedestrians 500 + 300 /h.
   - (P) The flow level changes every 2,000 steps in training (2e6 steps) and in a 20,000 s evaluation.
3. Baselines
   - (P) Webster per flow level (Table 3): N/S green 35/40/45 s, E/W 20/25/30 s, pedestrian green fixed at 15 s, each followed by a 5 s yellow. This gives 85/95/105 s cycles.
   - (P) "the baseline requires explicit reconfiguration of the traffic light cycle length each time the traffic flow varies" (p.15059).
4. Results
   - (P) "our method consistently reduces the individual waiting times for both vehicles and pedestrians across all traffic configurations, outperforming the optimal fixed-time traffic light baseline" (p.15059). This is shown in Fig. 2 only, without numbers.
5. Action-space effect: (P) not studied. (I) The 15 s scramble plus 5 s yellow (20 s of all-vehicle-red per cycle) is fixed in the baseline but optional for the RL agent.
6. Pedestrians
   - (P) β weights the pedestrian group (β ∈ {0.4, 0.5, 0.6}). It gives Pareto-front points: higher β favours pedestrians (Fig. 3–4).
   - (I) Both groups win because the scramble phase can be skipped or timed to demand. That is pedestrian actuation of an exclusive phase.
7. Techniques credited: (P) the fairness weight β and a stability penalty (k, τ) = (20, 3). There is no ablation of either.
8. Implications (I)
   - The β Pareto-front method is a clean way to report the vehicle/pedestrian trade-off.
   - The "both improve" result depends on an exclusive pedestrian phase we do not have.

## 8. Raeis & Leon-Garcia (2021), "A DRL Approach for Fair Traffic Signal Control", arXiv:2107.10146

1. Setting
   - (P) One 4-way intersection with two phases and a 3 s yellow; actions every 5 s.
   - (P) "the traffic light agent is not allowed to change the current phase if the time spent in this phase is less than δswitch seconds (including the 3 seconds required for the yellow light). This is to avoid frequent phase changes, as well as providing enough time for the pedestrians to cross the road" (§II, p.2). δswitch = 10 s (§IV-A).
2. Demand
   - (P) WE Poisson at 0.2 veh/s (720 veh/h). NS uses MMPP bursts (DFC test) or NHPP surges (TFC test) (Table II, p.5).
3. Baselines
   - (P) SOTL and Max-pressure (§IV-C). There is no fixed-time baseline.
   - (P) SOTL thresholds "need to be tuned"; tuning is not reported.
4. Results
   - (P) Figures only. "DFC2 has a much better performance in terms of reducing the 0.95 quantile and the worst case waiting times" than DFC0 (Fig. 2b–c).
   - (P) On test, DFC2 has the lowest maximum WE wait. "DFC2 and max-pressure has the best performance for the NS/SN traffic flow" (Fig. 3). That is a tie with max-pressure.
5. Action-space effect: (P) none.
6. Pedestrians: (P) none beyond the min-green rationale.
7. Techniques credited
   - (P) Reward Eq. 4: per waiting vehicle per step, −(1 + α(2dₙ − 1)), so the return is −Σw − αΣw². "the average return includes the second moments of the waiting times, which penalize the agent heavily for having extreme waiting times" (p.4).
   - (P) Warning: "a large Jain's fairness index is not necessarily desirable either ... which can jeopardise the throughput" (p.4).
8. Implications (I)
   - A quadratic per-person wait term is the cleanest way to target pedestrian tails in our reward. SUMO gives individual pedestrian waiting times.
   - No mean-efficiency cost is quantified.

## 9. Zhu et al. (2026), "DRL for TSC Using Fairness-Aware PPO with an Excess-Wait Penalty", ICAISM 2026, pp.196–200

1. Setting
   - (P) Isolated 4-arm intersection, 4 lanes per approach, four predefined phases selected acyclically.
   - (P) "The green and yellow durations were 10 s and 4 s" (§4.1, p.197).
2. Demand
   - (P) "800 vehicles were generated in the first 600 steps" (4,800 veh/h for 10 min), then 400 s more. (I) A heavy burst.
3. Baselines
   - (P) Fixed-Time (settings unspecified), DQN, and PPO-Basic (γ = 0).
   - (P) No seeds or repetitions are reported.
4. Results (Table 1, p.199)
   - (P) Average queue: Fixed 12.07, DQN 5.47, PPO-Basic 4.63, PPO-Ours 4.84.
   - (P) Maximum wait: Fixed 493 s, **DQN 911 s (worse than fixed)**, PPO-Basic 688 s, PPO-Ours 480 s.
   - (P) Long-wait ratio (τ = 100 s): Fixed 92.5% vs PPO-Ours 55.3%.
5. Action-space effect: (P) none.
6. Pedestrians: (P) none.
7. Techniques credited (P)
   - Excess-wait hinge E = Σ max(0, w − τ) plus long-wait counts in the state.
   - Table 2 γ ablation: γ = 0.2 gives average queue +4.6%, maximum queue +25%, maximum wait −30%, wait SD −38% vs γ = 0.
   - γ = 0.5 gives maximum wait 336 s but average queue +72%.
   - "the proposed reward should be interpreted as moving the policy to a different efficiency–fairness operating point, not as improving every metric" (p.199).
8. Implications (I)
   - Quantitative evidence that a hinge buys tail reduction at a small mean cost at moderate weight. It is a trade-off knob, not a free gain.
   - Free phase selection made the worst waits worse than fixed-time.

## 10. Li et al. (2026), "Single-Agent RL Model for Adaptive TSC in Urban Corridors", J. Adv. Transp. 2026:5134018

1. Setting
   - (P) Synthetic 6-intersection corridor with 500 m links, in SUMO mesoscopic mode (§4.1, p.8). No pedestrians.
   - (P) "It is assumed that the signal cycle, left-turn phase time, yellow time, all-red time, and offset time are predetermined and remain constant. The signal phase split is the only adjustable variable" (§3.1.2, p.6).
   - (P) Cycle 100 s, left 8 s, yellow 2 s, all-red 2 s. Initial N–S split 50 s; split bounds 30–70 s; step ±2 s.
   - (P) The action picks one intersection and changes its split by −2, 0 or +2 s, once per 100 s cycle (144 steps over 14,400 s).
2. Demand
   - (P) Two OD patterns: Scenario 1 with a dominant W→E direction, and Scenario 2 balanced. Volumes are not printed.
3. Baselines
   - (P) "the baseline case, which involves no adjustments to the signal timing schema" (§5.2, p.10). That is the 50 s initial split.
   - (P) Bounds and step size are "somewhat arbitrary" (§4.2, p.9).
4. Results
   - (P) Queues only. Baseline queues exceed 150 vehicles; controlled queues stay ≤ 50, mostly ≤ 30 (Fig. 8–11).
   - (P) "The standard deviation of queue lengths in the controlled case is reduced by 68%" in Scenario 2 (p.12).
   - (P) No delay or travel time. Evaluation used 5 episodes.
5. Action-space effect
   - (P) PPO learned faster and more stably than DQN (Fig. 6–7, RLlib defaults).
6. Pedestrians: (P) none.
7. Techniques credited: (P) queue-based state and reward with a heavy-congestion multiplier (wcp = 10), and the reduced action space (M × 3).
8. Implications (I)
   - This is the coordination-preserving design closest to our force-off variant: cycle, order and offsets fixed, split adjusted once per cycle.
   - Its only comparison is against an untuned 50/50 split under directional demand. It gives no evidence of gains over a well-set split.

## 11. Wei et al. (2019), "PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network", KDD'19, pp.1290–1298

1. Setting
   - (P) CityFlow arterials: 6 intersections (also 10, 20 and a 3×3 grid). Real datasets from Jinan, State College and four NYC avenues (Table 3).
   - (P) Four phases selected acyclically: "Note that in the real world the signal phases may organize in a cyclic way, while our action makes the traffic signal plan more flexible" (§4.1, p.1292).
   - (P) 5 s combined yellow + all-red (§6.2.1). No min green or decision interval is printed. No pedestrians.
2. Demand
   - (P) Synthetic arterial 600 or 1,400 veh/h/road; side street 180 or 420 (Table 2), flat or peak.
   - (P) Real data 2,982–6,790 veh/h (Table 3).
3. Baselines
   - (P) "FixedTime: Fixed-time with random offset [22]. Each phase has a fixed time of 15 seconds."
   - (P) GreenWave: Webster cycle, demand-proportional splits, offsets equal to free-flow travel time.
   - (P) MaxPressure; LIT and GRL (RL).
   - (P) "all methods are carefully tuned and their best results are reported (except the offsets of FixedTime because of its random nature)" (p.1295).
4. Results (Table 4, p.1296)
   - (P) HeavyFlat: PressLight 160.5 s, GreenWave 263.4 s, FixedTime 325.5 s.
   - (P) GreenWave is worse than random-offset FixedTime in LightFlat (98.4 vs 93.3), LightPeak and HeavyPeak.
   - (I) GreenWave was badly matched to bidirectional, turning traffic, so it is not a field-quality coordinated plan.
   - (P) **Tie:** under uniform one-directional flow, where GreenWave is optimal, "only our method PressLight achieves the same performance as GreenWave in both settings" (§6.6.1, Fig. 8).
5. Action-space effect: (P) not studied.
6. Pedestrians: (P) none.
7. Techniques credited (P), Table 5 ablation, HeavyFlat
   - LIT 233 s, + outgoing-lane counts 202 s, + incoming lanes split into 3 segments 200 s, + pressure reward 160 s.
   - Learned offsets of about 30 s on 300 m links (Fig. 9).
8. Implications (I)
   - Against a correctly coordinated plan, RL at best matches it.
   - Downstream (outgoing) occupancy and segment counts in the state are the evidence-backed state levers for an arterial setting.

## 12. Levin, Hu & Odell (2020), "Max-pressure signal control with cyclical phase structure", TR-C 120:102828

1. Setting
   - (P) An analytical cyclic max-pressure (cycle-MP) controller: "must actuate an exogenous set of phases in order, with each phase actuated at least one time step per cycle", with a maximum cycle length and adaptive shortening (abstract).
   - (P) Tested on the Austin downtown DTA network (546 intersections), with 15 s time steps and 2 s lost time per phase (§4).
   - (P) Not RL.
   - (P) Motivation: "Due to the need to also serve pedestrians, and the desire to avoid complaints about phase skipping from drivers, city engineers in Minnesota have criticized the lack of a signal cycle" (§1).
2. Demand: (P) calibrated AM OD, scaled to 10,000–26,000 veh/h (§4.1).
3. Baselines
   - (P) Acyclic MP (Varaiya), and fixed-cycle proportional MP (Le et al. 2015).
   - (P) No fixed-time baseline.
4. Results
   - (P) The order constraint costs: cycle-MP travel time is higher than MP, "the difference is only around 3 min" network-wide (§4.2), about 1.5 s per link (Fig. 4).
   - (P) The fixed cycle costs more: "Le et al. (2015)'s method was observed to be significantly worse than cycle-MP. We believe the differences are primarily due to cycle-MP shortening the cycle length adaptively in response to real-time demand" (§4.2).
   - (P) Worst turns: under cycle-MP no turn has an average red above 225 s; MP has turns above 400 s (Fig. 6).
5. Action-space effect
   - (P) "the maximum cycle length constraint is not a major limitation ... the exogenously-specified phases seems to limit the stability region" (§5).
6. Pedestrians
   - (P) "Pedestrians waiting for crosswalk actuation should also benefit because a maximum cycle length results in a maximum waiting time for pedestrians" (§5).
7. Techniques credited: (P) adaptive cycle shortening within fixed order.
8. Implications (I)
   - Within a fixed order, the main efficiency lever is shortening the cycle when queues clear. Our pedestrian-timed min greens (sum 147 s) leave almost no room to shorten.
   - Fixed order plus a maximum cycle bounds worst waits, including pedestrians'.

## 13. Galvão et al. (2026), "An Intelligent Arterial Traffic Control Framework for Visible Light-Connected Vehicles", Smart Cities 9:72

1. Setting
   - (P) Five synthetic intersections with 200–400 m links: a radial and a circular artery meeting at C1 (§3.1).
   - (P) Nine phases selected acyclically: eight vehicle phases plus pedestrian-exclusive P9.
   - (P) Pedestrian phase 8 s plus a 10 s clearance (p.19).
   - (P) DQN with a shared network (CTDE), compared with MAPPO.
   - (P) SAPA extends green 8–40 s using the upstream queue and downstream occupancy thresholds (35–40%) (§3.4, p.12–13).
2. Demand
   - (P) "Number of vehicles 1800, Number of pedestrians 2000" per 3,600 s (Table 4). The demand split is 50/50 or 65/35 radial/circular.
   - (P) "the scenario assumes a low vehicle-density environment" (p.19).
3. Baselines
   - (P) **No fixed-time or actuated baseline.**
   - (P) The ablation baseline is DQN with "a fixed phase duration of 8 s, representing the state-of-the-art baseline" (§4.4, p.23).
4. Results (Table 5, C1, p.26)
   - (P) Pedestrian halting: 7.2 (DQN-8 s) → 3.3 (SAPA) → 1.9 (MAPPO). Queue 19.3 → 12.1 → 10.8.
   - (P) "Regarding average waiting times, the values are largely similar" (p.25): 11.5 → 10.8 s.
5. Action-space effect
   - (P) Fixed 8 s phases vs adaptive 8–40 s phases. The −33% queue and −70% pedestrian halting are measured against 8 s phases.
6. Pedestrians
   - (I) Gains come from fewer, longer vehicle phases (fewer switches with 10 s clearances), which leave more room for the exclusive pedestrian phase.
7. Techniques credited: (P) SAPA (downstream-occupancy-aware extension) and a 50/50 reward weight "selected" after unreported trials (p.11).
8. Implications (I)
   - Evidence only for anti-spillback green extension. There is no evidence about beating any field plan.

## 14. Liu et al. (2023), "An adaptive timing mechanism for urban traffic pre-signal based on hybrid exploration strategy to improve DDQN", Complex & Intelligent Systems 9:2129–2145

1. Setting
   - (P) VISSIM; one approach with a bus pre-signal 40 m upstream of the main stop line.
   - (P) "the original periodic timing control scheme is used for the main signal in this study, while the duration of the pre-signal meets the minimum green light setting" (Action setting, p.2133).
   - (P) Main signal: 140 s field cycle (Quanzhou, 4 × 35 s) and 136 s (Zhuhai) (Fig. 6, p.2138).
   - (P) RL chooses only the green and red phase differences (pre-signal lead) within bounded integer windows.
2. Demand
   - (P) Field counts (Table 1, p.2137): Quanzhou 332 straight + 220 left veh/h; Zhuhai 991 + 257 veh/h; buses every 60–120 s.
3. Baselines
   - (P) Formula-based pre-signal timing [29]; DQN; Dueling DQN; DDQN. All use the same fixed main signal.
4. Results (Tables 3–4, p.2141–2142)
   - (P) Values are averages over training rounds 1101–1200, not separate test runs.
   - (P) Social-vehicle delay: formula 57.37 s vs HES-DDQN 52.00 s (−9.4%) in Quanzhou; 58.26 s vs 55.16 s (−5.3%) in Zhuhai.
   - (P) Straight-bus delay: 37.46 vs 37.46 s, a **tie**.
   - (P) Quanzhou left-turn bus delay: 45.64 s (formula) vs 46.27 s (HES-DDQN). **RL loses.**
   - (P) Zhuhai: Dueling DQN social delay 62.27 s is worse than formula 58.26 s; DQN 58.32 s ties it.
   - (P) "none of the above algorithms achieve stable optimization for both left-turn bus delays, and social vehicle stopping times" (p.2139).
5. Action-space effect: (P) not studied.
6. Pedestrians: (P) none. Future work mentions pedestrians (p.2139).
7. Techniques credited
   - (P) Hybrid ε-greedy/Boltzmann exploration: +3.8% and +4.8% vs DDQN.
   - (I) This is small, and it is measured on training rounds.
8. Implications (I)
   - This is the case most like our force-off result. When the field main-signal plan is kept and RL tunes only a bounded timing parameter, gains are single-digit percent at best, some metrics tie or lose, and DQN, Dueling and DDQN are close.

---

## Synthesis

### A. How did pedestrian-aware papers improve both groups at once?
- (P) Every "both improve" result in this set had at least one of the following four features. (I) None of them holds at our site.
  1. **An optional pedestrian-exclusive phase or crosswalk** that the baseline served every cycle and the agent served only on demand: Cao Ωp (Eq. 17), Cederle scramble (Table 3), Galvão P9, Poudel mid-blocks (62 s cycle) and scramble choice 4.
  2. **Acyclic control with short minimum phases** (1–10 s), i.e. short effective cycles: Han (1 s decisions, soft 10 s min), Poudel (10 s steps, 5× switching), Cederle (10 s), Zhu (10 s).
  3. **RL pedestrian greens shorter than walk + clearance.** In Poudel the RL agent's pedestrian phase can last 10 s, against the baseline's 16 s MUTCD phase. Han has no clearance enforcement at all.
  4. **Weak or untuned baselines.** Examples: arbitrary FT 30/40 s (Han); 90 s INT green periods at 202 veh/h (Poudel); Webster plans that ignore pedestrian demand (Han, Cao, Cederle); an unspecified fixed plan (Polyantseva, Zhu); no fixed baseline at all (Galvão, Raeis).
- (P) No paper kept a fixed phase order with pedestrian-derived min greens and compared against a field plan. The nearest cases:
  - Polyantseva: fixed order, 10 s min, unknown fixed plan, contradictory tables.
  - Cao: order restricted to ±1 under saturation, with a Boolean pedestrian activation, not evaluated separately.
  - Li corridor: fixed order and cycle, no pedestrians.
  - Levin: fixed order and maximum cycle, analytic, no RL.

### B. Levers ranked. Strength of evidence first, then applicability to us.
1. **Pedestrian actuation with a vehicle-only min green when there is no pedestrian call.**
   - Evidence: strong as a mechanism (Poudel Fig. 3, Cederle Fig. 2, Cao Table 3, Levin §5), but always tested against a non-actuated baseline.
   - Applicability: high at night only. (I) With 24 ped/h, each crosswalk probably sees about 6/h, so roughly 80% of stage instances would have no pedestrian call. That would let the 150 s night cycle shrink.
   - (I) In AM and PM, about 120/h per crosswalk gives under 1% of cycles without a call, so the lever does nothing there.
   - (I) It must also be given to the baseline (an actuated controller with pedestrian push-buttons). Otherwise we repeat the weak-baseline pattern.
   - (I) Whether the real controller has push-buttons needs checking in RX-6 and R1 before use.
2. **Short or adaptive cycle within a fixed order.**
   - Evidence: strong (Levin §4.2: adaptive cycle "significantly" beats fixed-cycle MP; Han). This is the main efficiency lever when the order is fixed.
   - Applicability: low. Min greens sum to 147 s, so the slack is 23 s per cycle in AM/PM and 3 s at night.
   - (I) Likely mechanism behind our +15–20 s pedestrian wait in cycle-free mode: the agent can lengthen every stage by up to 1.25 × observed green but can shorten only N/E (AM) or S/W (PM). The mean cycle then probably grows above 170 s.
   - Check: realized cycle length per run.
3. **A pedestrian long-wait term** (hinge or quadratic: Han Eq. 7, Cao Eq. 24, Zhu Table 2, Raeis Eq. 4).
   - Evidence: moderate. It is a trade-off knob. Zhu γ = 0.2 gives maximum wait −30% for average queue +4.6%.
   - Applicability: high (reward only). Expected effect for us: it moves the cycle-free policy toward the "ped CI not > 0" side of the rule while giving back part of the vehicle gain.
   - (I) Our reward already weights each waiting pedestrian by the veh/ped ratio (about 6.5 in AM), so the weight is not the binding constraint. The phase structure is.
4. **Keep cycle and offsets; adapt the split** (our force-off).
   - Evidence: consistent but small. Li splits beat only an untuned 50/50. The pre-signal paper gives −5 to −9%, with ties and losses. PressLight only ties an optimal GreenWave.
   - Applicability: high. It is the honest coordinated variant, and a tie with the field plan is the expected result.
5. **Downstream occupancy in the state; anti-spillback extension.**
   - Evidence: moderate (PressLight Table 5, 233 → 200 s; Galvão SAPA vs 8 s DQN).
   - Applicability: medium, for the 334 m west link and our upstream signals.
6. **Demand randomization in training** (Poudel ×1–2.25, Cederle).
   - Evidence: moderate for generalization.
   - Applicability: high. It may reduce checkpoint instability (I).
7. **Decision interval 3–5 s** (Elharoun Fig. 4). Already used.
   - PPO is more stable than DQN (Li Fig. 6–7, Zhu Fig. 2, Elharoun Table 4). That is outside our DQN-family scope, but it supports reporting our instability as a known DQN property.
8. **Algorithm add-ons** (PER, MC-greedy, hybrid exploration).
   - Evidence: weak, +4 to +10% over DDQN on training data (Cao, Liu).
   - Applicability: low. (I) These gains are an order of magnitude smaller than the baseline effects listed in C.

### C. Gains that came from weak baselines, unconstrained actions or unrealistic demand. These explain why our gains are smaller.
- Arbitrary or untuned fixed plans:
  - Han: FT 30/40 s per phase; Webster pedestrian wait 48 s.
  - Poudel: 90 s greens at 202 veh/h; 62 s non-actuated mid-blocks.
  - Elharoun: real-intersection fixed plan at 203 s and 96 s delay, against actuated at 48 s.
  - PressLight: 15 s phases with random offsets, and a GreenWave worse than random in 3 of 4 synthetic configurations.
  - Li: a 50/50 split under directional demand.
- Missing baselines:
  - No fixed or actuated baseline: Galvão (vs 8 s DQN), Raeis (SOTL/MP).
  - Fixed plan unspecified: Polyantseva, Zhu.
  - No actuated baseline: Han, Cao, Poudel, Cederle, PressLight.
- Extra freedom for RL:
  - Acyclic selection with 1–10 s minimum phases: Han, Poudel, Cederle, Zhu, Galvão, PressLight, Cao when unsaturated.
  - Optional exclusive pedestrian phases the baseline always ran: Cao, Cederle, Galvão, Poudel.
  - RL pedestrian green shorter than walk + clearance: Poudel, Han.
  - RL phases the baseline lacks (left turn, scramble): Poudel.
- Light or undersaturated demand:
  - Poudel 202 veh/h; Galvão "low vehicle-density"; Cao delays of 7–10 s.
  - One heavy burst of 4,800 veh/h for 10 min: Zhu.
- Evaluation on training episodes or rounds: Han, Liu. Figures only, no numbers: Cederle, Raeis.
- Where the comparison was fair or constrained, RL tied or lost:
  - Elharoun: actuated beats or ties RL in scenarios 5–6; DQN loses to Webster with Rewards 3 and 5.
  - PressLight: ties the optimal GreenWave.
  - Liu: field main signal kept; −5 to −9%, with ties and losses.
  - Zhu: DQN's maximum wait is worse than fixed.
  - Polyantseva: at low load "the fixed cycle does not yet introduce significant losses".
  - (I) This matches our own result: about a tie under force-off, and a vehicle gain bought with pedestrian wait when cycle-free.

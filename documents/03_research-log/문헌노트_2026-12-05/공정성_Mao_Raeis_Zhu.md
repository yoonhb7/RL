# Reading notes: Mao, Li & Li (2023); Raeis & Leon-Garcia (2021); Zhu et al. (2026)

Read in full with `pdftotext -layout` (2026-12-05). Figure bar values in Mao were read by eye from the
page images rendered at 220 dpi (pdftoppm) because the bars carry no printed numbers; treat those as
approximately +/-3 % of the axis. (P) = what the paper states; (I) = my inference.

Page conventions
- Mao: IEEE ITS Magazine 15(1), Jan/Feb 2023, magazine pp. 160-180 (= PDF pp. 1-21; PDF p. n = mag. p. 159+n). DOI 10.1109/MITS.2022.3144797.
- Raeis: arXiv:2107.10146v1 (21 Jul 2021), 7 PDF pages.
- Zhu: ICAISM 2026 (ACM), proceedings pp. 196-200. DOI 10.1145/3842793.3842825.

---------------------------------------------------------------------------------------------------

## 1. Mao, Li & Li (2023) "A Comparison of Deep Reinforcement Learning Models for Isolated Traffic Signal Control"

### 1.1 Purpose and questions (P)
p.161: three questions: "1) How should we select the model setting for the DRL algorithm? 2) Which DRL
algorithm is recommended for the traffic signal control problem? 3) How should the parameters for the
selected DRL algorithm be chosen?" Algorithms compared: DQN, Double DQN, QR-DQN (value-based), PG
(policy-based), A2C, PPO, SAC (actor-critic) (p.164, Table 1 p.166). **No Dueling DQN.**
Parameter tuning (Q3) done only on PPO and SAC (p.168). **Model-setting comparisons (state / action /
reward, Q1) done only with SAC** ("we selected the best-performing algorithm, the SAC ... Note that we
also tested PPO, and the results were consistent with the SAC", p.174). DQN/DDQN were NOT used for the
state/action/reward comparisons.

### 1.2 Environment (P)
- SUMO v1.8.0, Python TraCI, PyTorch 1.7.0 (p.166).
- Geometry: one synthetic four-way intersection, four phases (Fig. 3, p.166): NS through, NS left, EW
  through, EW left (protected-left "dual" phasing, from the image), 3 lanes per approach in the figure.
  "we have tested intersections with different lanes; the results are similar" (p.168). No pedestrians,
  no crosswalk phases, no right-turn rules mentioned.
- Speed limit 20 m/s; control interval dt = 5 s; "the green light is followed by a 3-s yellow light for
  safety purposes"; horizon T = 3,600 s; "a 60-s presimulation period is established for each
  experiment" (p.167). **No min green, max green, or all-red stated.** Reason for 5 s / 3 s / 60 s: none
  given (yellow: "for safety purposes").
- Demand (p.166, sidebar p.167): flows generated with SUMO random.py using "the binomial distribution
  B(b, 1/p)", p = average arrivals per second, b = max arrivals per second; OD randomised with two normal
  distributions (from [29] Lin et al. 2018). Three data sets:
  * Env-Hangzhou: real public data set hangzhou_1x1_bc-tyc_18041608_1h, 8-9 a.m. 16 Apr 2018,
    "a total of 2,231 vehicles" (i.e. ~2,231 veh/h) — real flows on the synthetic intersection.
  * Env-fixed flow: p = 1 veh/s (~3,600 veh/h), b = 3; OD changed every episode.
  * Env-dynamic flow: p from 0.2 to 1 veh/s (~720-3,600 veh/h), b from 2 to 5.
  "We can change the parameters of p and b to produce different saturation levels of the traffic flow"
  (p.166). The authors call Hangzhou and fixed "the simple scenarios, while env-dynamic is the hard one"
  (Fig. 4 caption, p.168). (I) The notation B(b,1/p) with mean p is internally inconsistent (a binomial
  B(b,1/p) has mean b/p); report it as stated. (I) These are not a controlled low/mid/high demand ladder
  of one site: fixed and dynamic differ in both mean and variability, and Hangzhou differs in OD.

### 1.3 State (P)
- Candidate elements, from survey [14] (p.163): queue length, waiting time, number of approaching
  vehicles ("wave"), speed, phase; images also used in literature.
- Selection criterion and reason (p.163): "A reasonable state description is required to be easily
  accessed and can extend to multi-intersection scenarios. In this sense, all five elements except
  waiting time are appropriate ... an image is not recommended as a traffic state because it cannot
  extend to large-scale networks". **Waiting time excluded from the state for accessibility reasons.**
- Default state, Eq. (1), p.163: s_t^i = { q_{t,l}^i , v_{t,l}^i }, l in L_i — per incoming lane: number
  of queued vehicles and mean speed. Reason: "the former item directly reflects the static
  characteristics of an intersection, and the mean speed is correlated to the dynamic features". No
  detection range, no queue definition (speed threshold) given.
- Comparison (Fig. 11, p.177; text p.175), SAC, metric = "strain of the average episode reward"
  (magnitude of the negative average episode reward in execution; lower = better). Approximate bar values:

  | State            | Hangzhou | Fixed  | Dynamic |
  |------------------|---------:|-------:|--------:|
  | Wave             | ~1,000   | ~2,730 | ~900    |
  | Queue            | ~900     | ~2,700 | ~700    |
  | Speed            | ~2,850   | ~3,250 | ~3,650  |
  | Wave + Queue     | ~790     | ~2,560 | ~490    |
  | Wave + Speed     | ~750     | ~2,680 | ~450    |
  | Wave + Phase     | ~765     | ~2,340 | ~510    |
  | **Queue + Speed**| **~720** | **~2,280** | **~400** |
  | Queue + Phase    | ~770     | ~2,420 | ~450    |

  Text (p.175): "the combination of queue length and speed appeared to achieve the best execution ...
  the state choice of queue length + speed outperformed wave + phase and queue + phase in our
  experiments. A possible reason is that for multi-intersection control tasks requiring coordination,
  the combination of road information and the current phase may be a better state choice. However, it
  is not obvious how to improve the control performance at an isolated intersection by adding the
  current phase to the state design." Also: "the algorithm tended to obtain better results with two
  traffic elements than with a single one ... considering more traffic information did not yield
  significantly better performance."
  Size of effect (I, from bar reading): Queue+Speed vs Queue alone: -20 % / -16 % / -43 %;
  Queue+Speed vs Wave+Phase: -6 % / -3 % / -22 %. Two-element combos are within ~10 % of each other in
  Hangzhou and Fixed. Speed alone is clearly bad.
- Final recommendation (p.178 and Conclusions p.179): "We recommend choosing the combination of queue
  length, approaching vehicles, and speed as the state." (Note: the three-element combination is
  recommended although Fig. 11 only shows two-element combos; the "more information" test is mentioned
  but not shown.)
- (I) Phase was tested under the phase-SELECTION action, where the agent can pick any phase; with a
  phase-SHIFT (keep/advance) action the current phase and its elapsed time are needed to know what
  "keep" means and whether min/max green binds, so this result does not transfer to our design.

### 1.4 Action (P)
- Three types (p.163): phase shift a_t in {0,1} keep/change, "This setting makes the phases change in a
  fixed order that accords with drivers' psychological anticipation"; phase selection a_t in A_i
  (flexible sequence); phase duration a_t in {b_min,...,b_max} ("b_min and b_max represent the minimum
  and maximum green interval" — values not given). Default = phase selection, reason: "because of its
  flexible phase sequence" (p.163).
- Comparison (Fig. 12, p.177; text p.175), SAC, strain of average episode reward (approx.):

  | Action          | Hangzhou | Fixed  | Dynamic |
  |-----------------|---------:|-------:|--------:|
  | Phase selection | ~740     | ~2,230 | ~395    |
  | Phase shift     | ~1,300   | ~2,410 | ~705    |
  | Phase duration  | ~1,745   | ~3,920 | ~1,410  |

  "The phase selection setting significantly outperformed other action choices in three traffic
  scenarios" (p.175). (I) Phase shift is ~76 % / ~8 % / ~78 % worse than selection by this metric. No
  min green / pedestrian constraint was imposed, so selection had more freedom than a real controller.

### 1.5 Reward (P)
- Candidate factors from survey [42] (p.163): queue length, waiting time, throughput, delay, speed.
  Criterion and reason: "We commonly require the reward to be easily measured after an action.
  Therefore, the queue length, vehicle throughput, and vehicle speed are appropriate to set as the
  reward." **Waiting time and delay excluded as reward candidates** (not easily measured after an action).
- Default reward, Eq. (2), p.164:
  r(s_t, a_t) = (1/dt) * sum_{tau=t}^{t+dt} [ -beta * sum_{l in L} q_{tau,l} + (1 - beta) * n_tau ],
  q = queue length of lane l, n_tau = vehicle throughput at step tau, beta = 0.3 (Table "2" p.171).
  Reason: "the queue length and intersection throughput reflect the congestion and traffic efficiency of
  an intersection in real time. In addition, defining positive and negative rewards for an agent can
  speed up the learning efficiency of DRL algorithms" (p.164). No reason given for beta = 0.3.
- Comparison (Fig. 13, p.177; text p.175), SAC, metric = AQL (vehicles), because "the scale of the
  average episode reward function is inconsistent" across rewards. Approx. bar values:

  | Reward              | Hangzhou | Fixed  | Dynamic |
  |---------------------|---------:|-------:|--------:|
  | Queue               | ~7.05    | ~14.7  | ~2.3    |
  | Throughput          | ~6.75    | ~16.0  | ~7.9    |
  | Speed               | ~5.8     | ~13.7  | ~2.7    |
  | **Queue+Throughput**| **~5.2** | **~13.3** | **~2.1** |
  | Queue+Speed         | ~5.4     | ~14.8  | ~2.2    |
  | Throughput+Speed    | ~5.5     | ~14.2  | ~2.2    |
  | Pressure            | ~7.15    | ~14.9  | ~2.4    |

  "the combination of queue length and throughput reward setting tended to yield the best outcome. We
  also observed that by combing the positive and negative rewards the algorithm appeared to have less
  convergence time" (p.175). (I) Queue+Throughput vs Queue alone: -26 % / -10 % / -9 % AQL. Pressure
  was no better than queue alone. Throughput alone collapses in the dynamic scenario (~7.9).
- (I) Caveats: (a) judged on AQL, which naturally favours queue-type rewards; (b) no waiting-time or
  delay reward was tested at all, so the paper is silent on queue vs delay vs waiting time; (c) SAC only.

### 1.6 Algorithms, hyperparameters (P)
- Table "2" (hyperparameters, p.171; the PDF labels it Table 2): Episodes 200; lr 3e-4 (all algorithms);
  gamma 0.99; beta 0.3; epsilon 1 -> 0.05 linear (DQN/DDQN/QR-DQN, from [12]); soft target update
  tau = 0.01 "because of stabler performance" (p.169); quantiles 10; c1 0.5; c2 0.01; lambda 0.98; target
  entropy -log(4). Replay buffer 50,000 "because the training results showed that the off-policy
  methods can converge in 70 episodes in our experimental setting"; base batch 128, update epoch 1,
  scaled with buffer size per [52] (p.169).
- Network: two hidden layers work well (Fig. 6, p.169). PPO value width 256; SAC value width 64-128,
  policy width 32-64 (p.169, p.179); empirical note from [53]: hidden neurons 128 or 256, depth 2-3
  (sidebar p.173). Width/depth only tuned for PPO and SAC.

### 1.7 Protocol, metrics (P)
- Training metrics (p.167): BCE (best convergence episode), BCT (best convergence time, s), BCP
  (convergence point of episode reward of the best experiment). "The results were obtained from the best
  of all the training experiments."
- Execution metrics (p.167): "average cumulative reward [AER], average queue length (AQL), and average
  waiting time (AWT). All the results are obtained by averaging on an episode scale." **No exact formulas
  for AQL or AWT are given** (cited to [9], [51]). Units: AQL in vehicles, AWT in s/vehicle (Table 4).
  (I) AWT values of 4-12 s/vehicle even for fixed-time suggest a per-step or per-present-vehicle average,
  not a per-trip control delay; do not compare these numbers with our delay values.
- Seeds / replication (p.170): "we ran 10 independent experiments with optimal parameters in each traffic
  flow setting. We set the current number of the episode as the random seed to generate the traffic
  flow for the current episode ... all experiments can simulate the same traffic flow in the same
  episode." (common random numbers across algorithms). Training table = best of 10 experiments (p.170).
- Execution (p.174): "the best-trained models of each algorithm were tested across 50 new random
  traffic flow settings in different scenarios. We ran 10 independent experiments for each traffic flow
  setting"; numbers = "mean and standard deviation of the average episode reward through 10
  experiments". No confidence intervals, no significance tests. (I) Selecting the best-trained model per
  algorithm is an optimistic selection.
- Baselines: fixed-time (Miller 1963 [54]) and Max-Pressure (Varaiya [55]) (p.174). Fixed-time plan
  details not given.

### 1.8 Results: training (P) — PDF "Table 3" (text calls it Table 2), p.174
| | DQN | DDQN | QR-DQN | PG | A2C | PPO | SAC |
|---|---|---|---|---|---|---|---|
| Hangzhou BCE (ep) | 60 | 55 | 53 | 100 | 75 | 33* | 35 |
| Hangzhou BCT (s) | 1,552 | 1,337 | 1,302 | 2,231 | 1,699 | 755* | 799 |
| Hangzhou BCP | -866 | -851 | -812 | -851 | -887 | -879 | -751* |
| Fixed BCE | 62 | 59 | 57 | 107 | 103 | 52 | 37* |
| Fixed BCT | 2,399 | 2,369 | 2,055 | 3,855 | 6,270 | 1,734 | 1,547* |
| Fixed BCP | -2,903 | -2,811 | -2,596 | -2,906 | -3,455 | -3,058 | -2,176* |
| Dynamic BCE | 74 | 72 | 72 | 152 | 175 | 53* | 55 |
| Dynamic BCT | 1,616 | 1,545 | 1,496 | 2,437 | 4,121 | 1,143* | 1,143 |
| Dynamic BCP | -490 | -431 | -421 | -509 | -2,153 | -979 | -387* |

"The double DQN and QR-DQN outperformed the DQN, which demonstrates that separating the action selection
and evaluation processes and estimating the value distributions are practical ways to enhance the
value-based RL algorithm's performance" (p.170). **DQN-family convergence needs 53-74 episodes of 3,600 s
at dt = 5 s.**

### 1.9 Results: execution (P) — PDF "Table 4" (text calls it Table 3), p.175
| | FT | MP | DQN | DDQN | QR-DQN | PG | A2C | PPO | SAC |
|---|---|---|---|---|---|---|---|---|---|
| HZ AER | -1,628 | -1,108 | -973±42 | -793±32 | -719±32 | -844±41 | -1,155±61 | -856±42 | -701±25* |
| HZ AQL (veh) | 9.5 | 7 | 6.5±0.2 | 5.6±0.1 | 5.3±0.1 | 5.8±0.1 | 7.3±0.1 | 5.9±0.1 | 5.1±0.1* |
| HZ AWT (s/veh) | 12.1 | 8.8 | 4.4±0.3 | 4.4±0.2* | 5±0.3 | 5.6±0.4 | 8.4±0.7 | 6.0±0.4 | 5.1±0.3 |
| Fixed AER | -4,510 | -3,300 | -2,234±79 | -2,179±74 | -2,232±79 | -2,887±114 | -4,390±346 | -3,418±190 | -2,209±60* |
| Fixed AQL | 23.6 | 18.2 | 13.1±0.4 | 12.9±0.3 | 13.1±0.3 | 16.1±0.5 | 23.1±1.6 | 18.6±0.9 | 12.9±0.2* |
| Fixed AWT | 10.9 | 7.6 | 4.6±0.1 | 4.6±0.1 | 4.5±0.1* | 6.7±0.2 | 9.6±0.7 | 7.2±0.4 | 4.9±0.1 |
| Dyn AER | -2,013 | -1,669 | -1,382±156 | -328±62 | -396±68 | -1,355±162 | -2,766±385 | -988±86 | -392±15* |
| Dyn AQL | 10.2 | 8.6 | 7.3±0.8 | 2.4±0.5 | 2.7±0.5 | 7.2±0.8 | 14.4±2 | 5.6±0.5 | 2±0.1* |
| Dyn AWT | 12.5 | 8.9 | 10.5±0.9 | 3±0.5 | 3.6±0.5 | 8.4±1 | 14.6±2.3 | 4.9±0.7 | 2.4±0.1* |

(Note: in Dyn AER the DDQN value -328 is numerically better than SAC's starred -392; the table stars SAC
anyway — a typo or table error in the paper. Flag if cited.)

DQN vs DDQN (I, computed): Hangzhou AQL -14 %, AWT 0 %; Fixed AQL -2 %, AWT 0 %; Dynamic AQL -67 %,
AWT -71 %, AER -76 %. Text (p.174): "the DQN had good performance in env-Hangzhou and env-fixed but not
in env-dynamic. The reason may be that the DQN suffers from overestimation and chooses overestimation
actions in some steps. This result indicated that the DQN is less robust than the double DQN and
QR-DQN." Value-based/off-policy beat on-policy: "for a discrete action space decision-making problem
such as traffic signal control, value-based/off-policy methods may yield better results; this is likely
caused by the approaches' good sample efficiency" (p.174).
Best DRL vs fixed-time (I): AQL -46 % / -45 % / -80 %; AWT -64 % / -59 % / -81 %.
AWT note (p.174): "Considering that the waiting time is not explicitly included in the objective, the
performance of the SAC on the AWT was acceptable."

### 1.10 Conclusions and stated limitations (P)
- Findings (p.178-179): DRL > FT and MP "in most cases"; off-policy/value-based > on-policy/policy-based;
  SAC recommended; phase selection best; state = queue + approaching vehicles + speed; reward = combine
  positive and negative terms "such as the throughput and queue length". "These findings match those
  from some previous studies [25]".
- Generalisation warning (p.178): "As pointed out in [24], a model trained well for morning peak periods
  may not work for evening peaks. To address this, we can use the method in [29] to generate typical
  traffic scenarios so that the algorithm can adapt to most cases" + online learning.
- Limitations: no explicit limitations section; future work = multi-intersection (p.179). (I) Unstated
  limitations: synthetic geometry, no pedestrians, no min green, model-setting tests only with SAC, AQL/AWT
  undefined, best-of-10 selection, mean±std only.

### 1.11 Does Mao cover our research gap? (I, based on 1.1, 1.2, 1.8, 1.9)
- Mao DOES compare DQN vs Double DQN (and QR-DQN) across three traffic-flow scenarios of different
  saturation/complexity at an isolated intersection, with a real one-hour flow data set (Hangzhou) on
  synthetic geometry. So the bare claim "no study compares DQN variants across demand levels at an
  isolated intersection" is **not safe**; Mao must be cited as closest prior work.
- What Mao does NOT do (gap remains): (1) no Dueling DQN; (2) no real site geometry or real signal plan
  (Fig. 3 is generic 4-phase protected-left); (3) no field-calibrated demand levels (AM/PM/night) of one
  site — scenarios differ in mean, variability and OD at once; (4) no pedestrians, no pedestrian-based
  min green, no fixed stage order (their winner is free phase selection); (5) DQN/DDQN results only
  under the SAC-chosen state/reward, not tuned per variant; (6) statistics mean±std of best model.
- Suggested wording: "Mao et al. (2023) compared DQN and Double DQN across three synthetic/real-flow
  scenarios at a generic intersection and found the DDQN advantage scenario-dependent (negligible in
  two, large in the dynamic one). We extend this to DQN/DDQN/Dueling at a real calibrated intersection
  with its operating constraints (fixed stage order, pedestrian minimum greens) and three observed
  demand periods."

### 1.12 Implications for our project (Mao)
1. **Training length conflict.** Mao's DQN/DDQN converge at 53-74 episodes of 3,600 s (Table "3",
   p.174) and were trained 200 episodes (Table "2", p.171); ours is 48 episodes. Our DQN variants are
   likely under-trained, which would bias the comparison and could disadvantage RL vs baselines (I).
   Action: plot learning curves; extend to >= 100-200 episodes or show convergence.
2. **Common random numbers.** Mao seeds each episode's flow by episode index so all algorithms see the
   same flows (p.170). Adopt the same: identical demand seeds for DQN/DDQN/Dueling and baselines.
3. **Replication.** Mao: 10 independent runs x 50 test flows (p.174). Ours: 3 training seeds — below
   Mao; report all seeds, not best-of (Mao's best-model selection is a practice to avoid) (I).
4. **Settings consistent with ours:** dt = 5 s (ours 5 s), T = 3,600 s (ours 1 h), warm-up 60 s (ours
   300 s, longer — fine), yellow 3 s (ours 4 s observed — ours is site-based, keep), epsilon 1 -> 0.05
   (same), gamma 0.99, 2 hidden layers (same), lr 3e-4 (ours 1e-3; Raeis also 1e-3 — fine).
   Mao uses soft target update tau = 0.01 "because of stabler performance" (p.169); ours hard update
   every 250 steps — acceptable but note (I).
5. **State:** our state already contains queue (stopped within 100 m) and approaching vehicles (all
   within 100 m) = Mao's recommended queue + wave. Missing element vs Mao recommendation: **mean speed per
   approach** (Eq. 1, p.163; Fig. 11). Low-cost ablation candidate (I). Mao's "phase adds nothing" does
   not apply to our keep/advance action (see 1.3 note) — keep stage one-hot + elapsed green (I).
6. **Action conflict:** our keep/advance = Mao's "phase shift", which scored worse than phase selection
   (Fig. 12). Justification for keeping it: real signal fixed sequence and pedestrian min greens; Mao
   itself says phase shift "accords with drivers' psychological anticipation" (p.163). State this as a
   deliberate realism constraint, not an oversight.
7. **Reward:** Mao favours queue (+ throughput, beta = 0.3). Our reward is queue-type (halting count) —
   consistent. Possible ablation: add (1-beta)*throughput (p.164). Mao gives no evidence on
   delay/waiting-time rewards (excluded a priori, p.163).
8. **Metrics:** Mao reports AER, AQL, AWT (p.167). We report average queue and travel time; add an
   explicitly defined average waiting time per vehicle so the result is comparable in kind (I).
9. **Demand-period transfer:** Mao/[24]: a model trained on AM peak may fail on PM peak (p.178). Decide
   explicitly: one model per demand period, or one model trained on mixed periods and tested on each (I).

---------------------------------------------------------------------------------------------------

## 2. Raeis & Leon-Garcia (2021) "A Deep Reinforcement Learning Approach for Fair Traffic Signal Control"

### 2.1 Motivation (P)
Abstract, p.1: "neglecting fairness can lead to situations where some vehicles experience extreme waiting
times, or where the throughput of a particular traffic flow is highly impacted by the fluctuations of
another conflicting flow". Two notions: delay-based fairness (individual vehicles, tail of delay
distribution) and throughput-based fairness (between conflicting flows NS vs WE) (p.1, p.2-3).
p.2: travel time is "a long-term metric that depends on a sequence of actions and therefore, the impact
of a single action cannot be assessed easily. As a result, the common approach is to consider other
short-term metrics such as the queue length or the delay of the vehicles."

### 2.2 Environment (P) — Sec. II p.2, Sec. IV-A p.5
- One intersection of two roads; W/E segments 250 m, 3 in + 3 out lanes, 50 km/h; N/S segments 200 m,
  2 in + 2 out lanes, 30 km/h. Two phases only: Green-WE, Green-NS (no left-turn phases).
- 3 s yellow before each change; 7 s minimum green; delta_switch = 10 s (incl. yellow). Reason (p.2):
  "This is to avoid frequent phase changes, as well as providing enough time for the pedestrians to
  cross the road" (pedestrians are not simulated). Agents act every 5 s after min green.
- Demand (Table II, p.5): Poisson WE/EW 0.2 veh/s (720 veh/h per direction), NS/SN 0.066 veh/s
  (~240 veh/h); MMPP (NS/SN) p_on->off 0.28, p_off->on 0.02; NHPP (NS/SN) lambda(t) = 0.25 for
  t in [0,500), 0.1 for t in [500,2000), period 2,000 s. Reason for MMPP/NHPP (p.5-6): "MMPP and NHPP
  generalize the traffic arrival patterns to non-renewal (correlated inter-arrival times) and
  non-stationary (time-varying) processes, which are more realistic traffic models"; MMPP ON/OFF "can
  represent platoons of vehicles". Reason for Poisson WE / bursty NS (p.6): major roads "have uniform
  continuous patterns, while the NS/SN are minor roads which have bursty traffic patterns".
- Episode: max 2,000 training steps; 400 episodes; **early termination if any road queue exceeds 100
  vehicles**; reason (p.5): "random exploration can easily lead to heavy congestion. In this case, the
  agent gets stuck in these congested states for a long time and cannot fix the situation as it has not
  been trained enough." No warm-up stated.
- Algorithm: DDQN (Eq. 1, p.2), soft target update tau << 1. Table I (p.5): Adam lr 0.001; replay
  1,000,000; batch 32; gamma 0.99; hidden layers (32, 32) ReLU; epsilon 0.5 -> 0.05.

### 2.3 Delay-based Fair Controller DFC_alpha (P) — Sec. III-A, p.3-4
- State: q = (q_N, q_E, q_S, q_W) queue lengths; (D_N, D_E, D_S, D_W) sums of waiting times of vehicles
  per approach; current phase. D_k can be estimated from queue time series only (Algorithm 1, p.3:
  D_k <- 2D_k^-1 - D_k^-2 + dq_k for red approaches, reset at phase change). Reason: measuring
  individual waiting times "will be possible in the near future", meanwhile estimate from queues.
- Action: choose Green-WE or Green-NS every delta seconds (5 s), next action delta_switch after a change.
- Reward, Eq. (4): r_t = - sum_{n in N_t} ( 1 + alpha * (2 d_n(t) - 1) ), d_n(t) = partial waiting time
  of vehicle n up to t; N_t = set of waiting vehicles at t (Sec. II defines it as "the set of all waiting
  vehicles at the intersection"; Sec. III says "vehicles in the intersection").
- Key derivation, Eq. (5)-(6), p.4: a vehicle waiting w_n steps contributes -(w_n + alpha*w_n^2), so
  E[sum_t r_t] = -E[sum_n w_n] - alpha*E[sum_n w_n^2]. "the average return includes the second moments
  of the waiting times, which penalize the agent heavily for having extreme waiting times". alpha = 0
  -> plain total waiting time (= queue reward).
- Reason against plain queue reward (p.3-4, verbatim): "While queue length based reward functions can
  minimize the total waiting time of the vehicles, they can lead to intolerable long waiting times for
  some vehicles, as they do not consider the time each vehicle has already been waiting."
- Jain's index, Eq. (7), p.4: J = (sum_n w_n)^2 / (N * sum_n w_n^2), range 1/N (worst) to 1 (best). Caveat
  stated: "a large Jain's fairness index is not necessarily desirable either, as it means all the
  vehicles should experience the same waiting times, which can jeopardise the throughput".
- Metrics (p.2): "Since there is no standard metric to measure the fairness in this context, we use
  different metrics such as the tail of the vehicles' delay distribution, 0.95 quantile and the Jain's
  fairness index". In results only 0.95 quantile, maximum waiting time, and CDFs are shown; **no Jain
  values are reported**.

### 2.4 Throughput-based Fair Controller TFC (P) — Sec. III-B, p.4-5
- State: vehicles within L metres per approach (v_N, v_E, v_S, v_W), L = 40 m; throughput deviation
  delta(t) = sum_tau B(tau) [T_NS(tau)/phi_NS - T_WE(tau)/phi_WE] (Eq. 8-9), B = 1 if both directions have
  vehicles within L; current phase.
- Reward, Eq. (10): r_t = - sum_k q_k(t) - beta*|delta(t)|; Eq. (11): E[sum r] = -E[sum_n w_n] -
  beta*E[sum_t |delta(t)|], using the identity that the time-sum of waiting-vehicle counts equals the sum
  of waiting times ("the summation of the number of waiting vehicles over time ... equals the summation
  of the waiting times of all the vehicles", p.5).
- Settings (p.6): phi_WE = 1.5, phi_NS = 1, "set based on the average arrival rates of each
  direction"; L = 40 m; beta = 0.01 (no reason given for L or beta).

### 2.5 Results (P)
- DFC training (Fig. 2, p.6), WE Poisson / NS MMPP: DFC_2 trained with 5 seeds, mean and standard-error
  bands. Read from Fig. 2b-c (approx.): end-of-training 0.95-quantile wait DFC_0 ~12.8 vs DFC_2 ~11.2;
  maximum waiting time DFC_0 ~65 (rising during training) vs DFC_2 ~26. Text: "DFC_2 has a much better
  performance in terms of reducing the 0.95 quantile and the worst case waiting times." Units are not
  printed; (I) seconds/steps.
- DFC test (Fig. 3, p.6), CDFs of waiting time per flow, markers = max: WE max wait approx DFC_2 ~17,
  DFC_0 ~20, Max-pressure ~22, SOTL ~32; NS: DFC_2 and Max-pressure ~26, DFC_0 ~76, SOTL tail beyond 100.
  "both traffic flows considered, DFC_2 has the best performance among the compared methods" (p.6).
  (I) Note DFC_0 (pure total-wait/queue reward) has the worst NS tail besides SOTL — direct evidence that
  a queue-type reward can starve the minor, bursty flow.
- TFC (Fig. 4, p.7), WE Poisson / NS NHPP, 8,000 s: TFC keeps WE throughput stable while MP and SOTL
  WE throughput is "highly affected by the variations of the NS traffic"; TFC average waiting times
  lower for both flows. Only plots, no numbers.
- Baselines (p.5): SOTL (min green, red-queue threshold, approaching-vehicle range rules) and
  Max-pressure. No fixed-time baseline.
- Statistics: training curves over 5 seeds with standard error; tests show single CDFs; no CI, no tests.
- Stated limitations: none explicit. (I) 2-phase toy intersection, no left turns, no pedestrians, few
  numbers, no mean-wait/throughput trade-off table, Jain index defined but not reported, units unclear.

### 2.6 Implications for our project (Raeis)
1. **Queue reward = total waiting time (resolves the 12-02 log conflict).** By Raeis Eq. (11) (p.5),
   sum over time of halting counts = sum of waiting times. Our reward sums halting vehicles +
   waiting pedestrians each second over 5 s, so the episode return = -(total vehicle waiting time +
   total pedestrian waiting time)/100 (I). So "reward = queue" and "objective = waiting delay" are the
   same objective in waiting-time (stopped-delay) terms. It is NOT identical to SUMO timeLoss/control
   delay (which also counts slowed, non-halted travel) (I). Write this into the decision log.
2. **Tail risk of queue reward.** Raeis (p.3-4) and Fig. 3 NS: alpha = 0 produces long tails for the
   minor/bursty flow. Our fixed cyclic order + max green = 1.25 x observed green bounds the worst-case
   wait structurally (I), so starvation is far less likely than in Raeis's free 2-phase selection. Still
   report tails (P95 and max wait) for vehicles and pedestrians per approach to show it.
3. **Optional fairness ablation:** DFC-style term costs nothing to implement: per step add
   alpha*(2*d_n - 1) per waiting user, return = -(sum w + alpha*sum w^2). Natural candidate for the
   pedestrian part, where SUMO gives each pedestrian's waiting time (I). If added, the state must carry
   accumulated waiting (Raeis includes D_k in the state) — we already have longest ped wait per crosswalk.
4. **Platoons / arrival process:** Raeis uses MMPP for platoon-like arrivals (p.5-6). Our N/E/S in-link
   signals are not modelled and departures are Poisson-like, so arrivals at the stop line may be less
   platooned than reality (I); W approach has the upstream signal modelled. Note as a realism gap.
5. **Early episode termination at queue > 100 veh** (p.5) is a training aid; we use time-limit
   bootstrap; not needed unless early training gridlocks (I).
6. **Fairness metrics:** add P95 and max vehicle waiting time (Raeis p.2, Fig. 2-3); Jain's index is
   optional and Raeis warns high J is not always desirable (p.4).

---------------------------------------------------------------------------------------------------

## 3. Zhu, Yu, Zeng, Xing, He & Hu (2026) "Deep Reinforcement Learning for Traffic Signal Control Using Fairness-Aware PPO with an Excess-Wait Penalty"

### 3.1 Motivation (P)
p.196: "most rewards emphasize average delay, queue length, throughput, or pressure, so aggregate
efficiency can improve while a subset of vehicles still experiences excessive waiting."

### 3.2 State and action (P) — Sec. 3.2, p.197
- Per incoming lane i (N = 16 lanes, 4 per approach): q_i^t queue length; w̄_i^t average waiting time;
  l_i^t = sum_{v in V_i^t} 1(w_v^t > tau) long-wait vehicle count, Eq. (1). State Eq. (2): concatenation,
  dimension 3N = 48. Reason: long-wait counts "so that the controller can observe where severe waiting
  is concentrated" (p.196) and "lane-level long-wait counts provide a more operational signal for phase
  selection because they indicate where severe waiting is accumulating" (p.197).
- No phase or elapsed-time in the state. Detection range not stated.
- Action Eq. (3): A = {a1..a4}, "each action is a predefined non-conflicting signal phase" (phase
  selection), held for one control interval.

### 3.3 Reward (P) — Sec. 3.3, p.197
- W̄_t = (1/|V_t|) sum_{v in V_t} w_v^t (Eq. 4), 0 if empty; Q̄_t = (1/N) sum_i q_i^t (Eq. 5);
  E_t = sum_{v in V_t} max(0, w_v^t - tau) (Eq. 6); r_t = -alpha*W̄_t - beta*Q̄_t - gamma*E_t (Eq. 7).
  V_t = "the vehicles present at the intersection".
- Values (p.197): tau = 100 s, alpha = beta = 1.0, gamma = 0.20 (main); gamma = 0 -> PPO-Basic.
- Reasons: gamma 0.20 "is used as a compromise setting rather than a universally best value" (p.199);
  tau and gamma "can be interpreted as policy design variables rather than purely algorithmic
  hyperparameters ... selected according to local traffic-management priorities" (p.199). **No reason
  given for tau = 100 s or alpha = beta = 1.**
- (I) Note W̄_t is the mean of accumulated waits of vehicles currently present, a different quantity
  from total waiting; E_t is linear above tau (hinge), whereas Raeis is quadratic everywhere.

### 3.4 Environment and training (P) — Sec. 4.1, p.197
SUMO, one four-arm intersection, four phases, 4 incoming + 4 outgoing lanes per approach; green 10 s,
yellow 4 s (no min/max green distinction, no all-red); episode 1,000 steps; 800 vehicles generated in the
first 600 steps, stochastic turning; PPO 500 training episodes, batch 64, lr 3e-4, clip 0.1. Discount
factor value, network size, warm-up, seeds, step length: **not stated**. DQN baseline configuration
(state/reward/hyperparameters): **not stated**.

### 3.5 Metrics (P) — Sec. 4.2, p.198
Efficiency: Average Queue Length, Maximum Queue Length. Fairness: Long-Wait Ratio, Maximum Waiting Time,
Waiting Time Standard Deviation. "Lower values are better for all metrics." Exact formulas not given;
(I) Long-Wait Ratio presumably = share of vehicles with w > tau = 100 s. **No mean waiting time or mean
delay is reported.**

### 3.6 Results (P) — Table 1 (p.199), Table 2 (p.200)
| Method | Avg Q | Max Q | Long-Wait | Max Wait (s) | Wait Std (s) |
|---|---|---|---|---|---|
| Fixed-Time | 12.068 | 22.812 | 92.46 % | 493.33 | 148.90 |
| DQN | 5.473 | 12.667 | 64.08 % | 911.00 | 206.09 |
| PPO-Basic (gamma 0) | 4.629 | 12.125 | 61.08 % | 688.33 | 158.87 |
| PPO-Ours (gamma 0.20) | 4.840 | 15.146 | 55.29 % | 480.23 | 98.45 |

Ablation (Table 2): gamma 0.05: 4.675 / 15.979 / 68.67 % / 526.67 / 111.55; gamma 0.10: 4.804 / 15.771 /
66.61 % / 557.33 / 132.74; gamma 0.50: 7.963 / 22.792 / 48.12 % / 336.33 / 131.26.
Text (p.198-199): "DQN lowers average queue length but still produces the largest maximum waiting time
... indicating that queue reduction alone may still leave individual vehicles with severe delay."
(I) Computed: PPO-Ours vs Basic: max wait -30 %, std -38 %, long-wait -5.8 pp, avg queue +4.6 %, max
queue +25 %. gamma = 0.5: max wait -51 % but avg queue +72 %. Non-monotonic long-wait ratio at gamma 0.05
and 0.10 (authors: "a weak penalty may not be sufficient to consistently change phase-selection
behavior", p.199). (I) Fixed-time max wait (493 s) is lower than DQN (911 s) and PPO-Basic (688 s): the
RL controllers beat fixed-time on queues but were WORSE on worst-case wait unless penalised. The very
high long-wait ratios (FT 92 %) imply an oversaturated scenario.
- Training (Fig. 2, p.199): "DQN fluctuates more, while the PPO-based methods have smoother
  average-queue trajectories."
- Statistics: single numbers, no seeds, no CI, no repetitions stated.

### 3.7 Stated limitations (P) — p.199-200
"this study evaluates the long-wait state feature and the excess-wait penalty as a combined design.
Future experiments should separate their individual effects and test whether the same trade-off
behavior holds under different traffic demand patterns." Future work: multi-intersection and "more
realistic traffic scenarios" (p.200).

### 3.8 Implications for our project (Zhu)
1. Evidence that a queue-type reward can leave severe individual waits (Table 1 DQN 911 s max wait vs
   FT 493 s, p.199) under free phase selection. With our fixed order and max-green cap this is bounded
   (I) — but we must SHOW it: report max and P95 wait per approach vs the fixed-time baseline.
2. Our pedestrian metric "% pedestrians waiting > 60 s" is the same form as Zhu's Long-Wait Ratio
   (threshold tau). Zhu gives no reason for its tau (100 s); our 60 s threshold needs its own source
   (e.g. a pedestrian-delay tolerance standard; not in these three papers) (I).
3. If an excess-wait term is tried (ablation), Zhu's hinge E_t = sum max(0, w - tau) and state feature
   l_i^t (count above tau) are the template; Zhu warns the two parts were not separated (p.199).
4. Zhu reports no mean wait, no seeds, no CI — weak evidence quality; use only as supporting evidence
   for the fairness trade-off, not for numbers (I).

---------------------------------------------------------------------------------------------------

## 4. Evidence for choosing state / reward / primary metric for our project

### 4.1 State
| # | Item | Evidence (location) | Status vs our setup |
|---|---|---|---|
| S1 | Queue (stopped vehicles) + approaching vehicles are the core state | Mao Eq. (1) p.163; Fig. 11 p.177; recommendation p.178-179 "queue length, approaching vehicles, and speed"; Raeis DFC state q_k p.3; Raeis TFC v_k within L = 40 m p.4; Zhu q_i p.197 | Ours has both (stopped within 100 m; all within 100 m) — consistent |
| S2 | Add mean speed per approach | Mao Eq. (1) p.163; Fig. 11: Queue+Speed best in 3/3 scenarios (approx. -3 % to -22 % vs Wave+Phase) | Missing — candidate ablation (I) |
| S3 | Current phase in state | Mao p.175: no clear gain at isolated intersection (under phase selection); Raeis includes phase p.3/p.4 | Keep: our keep/advance action needs phase + elapsed green + time-to-max (I) |
| S4 | Waiting-time information in state | Mao p.163 excludes it (hard to access); Raeis includes per-approach waiting-time sums (estimated from queues, Alg. 1 p.3); Zhu includes per-lane mean wait + long-wait count, reason "observe where severe waiting is concentrated" p.196-197 | Ours has longest ped wait per crosswalk — supported by fairness papers; needed if a wait-based reward term is used (I) |
| S5 | Detection range | Raeis TFC L = 40 m (p.6); Mao/Zhu not stated | Ours 100 m + upstream extension — no conflict, no direct evidence |
| S6 | Lane- vs approach-level | Mao and Zhu per lane; Raeis per approach | Ours per approach — acceptable (Raeis) (I) |

### 4.2 Reward
| # | Item | Evidence (location) | Status / recommendation |
|---|---|---|---|
| R1 | Queue-type reward (instantaneous, measurable) over delay/travel time | Mao p.163: reward must be "easily measured after an action" -> queue, throughput, speed; Raeis p.2: travel time is long-term, "impact of a single action cannot be assessed easily" -> short-term metrics | Ours = halting count — consistent |
| R2 | Queue sum over time == total waiting time | Raeis Eq. (11) and text p.5 | Our return = -(total veh waiting + total ped waiting)/100 (I). Resolves 12-02 "reward = delay" vs queue conflict if "delay" is defined as waiting (stopped) time; differs from SUMO timeLoss (I) |
| R3 | Add positive throughput term | Mao Eq. (2), beta = 0.3, p.164; Fig. 13: Queue+Throughput best AQL in 3/3 (approx. -26 %, -10 %, -9 % vs queue only); faster convergence p.175 | Optional ablation; evidence only from SAC and AQL (I) |
| R4 | Pressure reward | Mao Fig. 13: no better than queue alone | No evidence to switch |
| R5 | Fairness / long-wait terms | Raeis Eq. (4)-(6): -(sum w + alpha sum w^2), alpha = 2 cut max wait ~65 -> ~26 (Fig. 2c p.6); Zhu Eq. (6)-(7) hinge above tau = 100 s, gamma 0.2: max wait -30 %, avg queue +4.6 % (Table 1-2) | Ours has none. Because fixed order + max green bounds waits, keep as evaluation; optional ablation on the pedestrian term (I) |
| R6 | Pedestrian weight in reward | None of the three papers models pedestrians | No evidence here; keep the Cabrejas-Egea basis |

### 4.3 Primary metric and reporting
| # | Item | Evidence (location) | Recommendation |
|---|---|---|---|
| M1 | What papers report | Mao: AER, AQL (veh), AWT (s/veh), averaged per episode, mean ± std over 10 runs x 50 flows (p.167, p.174); Raeis: waiting-time CDF, 0.95 quantile, max wait (Fig. 2-3); Zhu: avg/max queue, long-wait ratio, max wait, wait std (p.198) | None of the three uses mean control delay as primary |
| M2 | Primary metric consistent with reward | Raeis Eq. (11) p.5 links queue reward to total waiting time | Primary = mean waiting (stopped) time per road user, or per vehicle with a separate pedestrian primary; if team keeps "mean delay per vehicle" (12-02), define it as SUMO timeLoss and note reward is a waiting-time proxy (I) |
| M3 | Secondary efficiency | Mao AQL (p.167); Zhu avg queue | Keep average queue, throughput |
| M4 | Secondary fairness | Raeis P95 + max wait (p.2, Fig. 2-3); Zhu max wait, std, long-wait ratio (p.198) | Add vehicle P95 and max wait (per approach); keep ped P95 and % > 60 s |
| M5 | Replication | Mao 10 runs, common random numbers per episode (p.170, p.174); Raeis 5 seeds, standard error (p.6); Zhu none | Ours 3 seeds is below both; use same demand seeds across all controllers; report all seeds (I) |
| M6 | Training length | Mao DQN/DDQN BCE 53-74 episodes, 200 trained (p.171, p.174); Raeis 400; Zhu 500 | Ours 48 episodes is likely too short — show convergence or extend (I) |
| M7 | Episode / warm-up | Mao T = 3,600 s, 60 s pre-simulation, dt 5 s (p.167) | Ours 1 h + 300 s warm-up, dt 5 s — consistent |
| M8 | Unfinished vehicles | Not addressed by these papers | (I) Mean travel time over arrived vehicles only is biased if controllers leave different numbers in the network; include unfinished vehicles' waiting/time loss |

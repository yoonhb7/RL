# Reader B notes: pedestrian-aware RL signal control (3 papers)

Reader: subagent B, 2026-12-05. Full text read with `pdftotext -layout` (text dumps kept next to this file as pB1/pB2/pB3.txt). Figure pages rendered to PNG and read to get approximate values where the text gives none; such values are marked "read from figure" and are (I) estimates.

Legend: (P) = paper states it. (I) = my inference. Page numbers are PDF pages (Poudel arXiv v2: 1-9; Galvão MDPI: "x of 28"; Cederle IFAC preprint: printed pages 15055-15060 = PDF p1-p6).

Cross-check against our code (read only, not edited): `experiments/sejong-commute-dqn/scenario.py`, `environment.py`, `run.py`, `src/traffic_rl/dqn.py`. Observed there: pedestrian vType `maxSpeed="1.3"`, `speedFactor="1"` (scenario.py:258); vehicle vTypes `sigma=0.5, tau=1, speedFactor=1` (scenario.py:256-257); sidewalkWidth 2.5 m (scenario.py:70); pedestrians split evenly over the 4 crosswalks `distribute(ped_total, (1,1,1,1))` (scenario.py:277); pedestrian waiting = speed < 0.1 m/s on junction walking area (environment.py:172-176); WARMUP 300, DURATION 3600, DRAIN 2400 (run.py:29); gamma 0.99, replay 50,000, learning_starts 256, train every 4 decisions (dqn.py:106).

---

## Paper 1. Poudel, Wang, Li, Zhu, Heaslip (2025), "Joint Pedestrian and Vehicle Traffic Optimization in Urban Environments using Reinforcement Learning", arXiv:2504.05018v2

### Setting
- (P) Real corridor: Craver Road, UNC Charlotte campus, 750 m, 8 signals = 1 intersection (INT) with 4 signalized crosswalks + 7 mid-block crosswalks MB1-MB7 (§III.A, p2; Fig. 1).
- (P) Single centralized agent controls all 8 signals with PPO (§IV.A, p4).
- (P) SUMO; vehicle model IDM; pedestrian model "Stripping" [striping] (Table I, p4).

### Demand (real data)
- (P) Pedestrians from university Wi-Fi logs (Sept 2021; 2,492 APs, 88,409 clients), processed with a "Point-Line-Plane" framework; visitors (<3 days/month, 11.81%) removed; multi-device users removed with K-means (§III.A, p2).
- (P) Vehicles from 4 videos, total 21 min, at INT; "converted to hourly rates, resulting in an average headway of 18 seconds" (§III.A, p2).
- (P) "network-wide real-world demand of 2223 pedestrians/hr and 202 vehicles/hr. Of these pedestrians, 990 (44%) have trips that cross the corridor" (§III.A, p3).
- (P) OD pairs from Traffic Analysis Zones (TAZ); pedestrian OD from Wi-Fi building visits; departure times "based on observed timestamps" (§III.A, p3).
- (P) Abstract/contributions: policy "manages high traffic volumes (up to 6,000 pedestrians/hr and 558 vehicles/hr)" (p1) (I: = 2.75 x base, the highest test scale).
- (P) Stated reason for real ped data: prior pedestrian-RL work "typically rel[ies] on synthetic demand data or remain[s] constrained to ideal road networks" (§II, p2); closest work [35] "relying on synthetic pedestrian demand" (p2).

### State / observation (§III.B, p3)
- (P) "Vehicles are detected within a 15-100m vicinity while pedestrians are detected within 5-10m."
- (P) Observation = stack of N=10 per-second vectors over the previous action interval: o_t = [v_1..v_N], v_k = [phi_{t-1}, {v_i(k)}_{i=1..M}, {p_i(k)}_{i=1..M}].
  - phi_{t-1}: signal phase during previous action.
  - v_i(k) = (v_in, v_inside, v_out): vehicle occupancy on incoming lanes, inside the controlled area, and outgoing lanes, per signal i.
  - p_i(k) = (p_in, p_out): pedestrian occupancy approaching and leaving the crosswalk.
- (P) Reason: "Traffic representation significantly impacts ATSC performance [40]"; stacking "to capture both spatial and temporal dynamics".
- (P) State and reward statistics normalized online with a Welford normalizer (§III.B, p4).
- (I) No elapsed-green time and no pedestrian wait time in the state; temporal info comes from stacking.

### Action (§III.B, p3-4; Fig. 2b,c)
- (P) Intersection: one of 4 configurations (Categorical): 1 = N-S vehicles + E,W ped crossings; 2 = E-W vehicles + N,S ped; 3 = dedicated left turns, all ped red; 4 = all-vehicle red, all-pedestrian green (scramble) (Fig. 2b).
- (P) Each mid-block: Bernoulli {vehicle go, pedestrian go}.
- (P) "Restricting the intersection action to pre-defined safe configurations inherently enforces safety ... and reduces the exploration space for more sample-efficient learning" (p3).
- (P) "a 4-timestep mandatory yellow phase is automatically introduced"; agent cannot control yellow; durations controlled "by repeatedly selecting the same action. Each action lasts for 10 simulation steps (N = 10)" (p4).
- (I) No explicit min/max green for the RL controller other than the 10-s action length; no pedestrian walk/clearance minimum is stated for RL-controlled crossings. No all-red stated for RL (only for fixed-time baseline).

### Reward: EI-MWAQ (§III.B, p4) - exact formula
- Intersection: Q_veh^int = N_veh^int * W_veh^int / (8|D|), Q_ped^int = N_ped^int * W_ped^int / (10|D|)
  - N = number of waiting vehicles / pedestrians, W = their MAXIMUM waiting time, |D| = number of incoming directions.
- Mid-block i: Q_veh^mb(i) = N_veh^mb(i) * W_veh^mb(i) / (8|D_mb|), Q_ped^mb(i) = N_ped^mb(i) * W_ped^mb(i) / 10.
- Aggregate over 7 mid-blocks with L2 norm: Q_veh^mb = ||(Q_veh^mb(i))_{i=1..7}||_2, same for ped.
- R_x = exp(Q_x) for each of the 4 terms; R = -(R_veh^int + R_ped^int + R_veh^mb + R_ped^mb), clipped to [-10^5, 0].
- (P) Waiting definition: "Vehicles are considered waiting below a speed of 0.2 m/s and pedestrians below a speed of 0.5 m/s"; "normalization constants 8 and 10 are empirically chosen" (p4).
- (P) Reason: "designed to reflect real-world behavior, where very long wait times lead to disproportionately high driver and pedestrian frustration"; base MWAQ [41 Koohy et al.] "uses the product of queue length and maximum waiting time to approximate worst-case delay" (p4).
- (P) Vehicle:pedestrian weighting: the four exponentiated terms are summed with equal weight; groups differ only via constants 8 (veh) vs 10 (ped). No reason beyond "empirically chosen".
- (I) The exponential makes the reward scale explode (hence clipping at -1e5 and Welford normalization). Hard to transfer: constants are tuned to their very low demand (202 veh/h).

### Training / env settings (Table I, p4; §IV.A, p4)
| Item | Value |
|---|---|
| Algorithm | PPO + GAE, separate actor/critic MLPs [512,256,128,64,32] |
| lr / gamma / GAE lambda / clip / VF coeff | 1e-4 / 0.99 / 0.95 / 0.2 / 0.5 |
| Update frequency / K-epochs | 1024 / 4 |
| Parallel actors / total sim steps | 24 / 6 x 10^6 |
| Time step / action duration | 1 s / 10 steps |
| Warm-up | random 100-250 timesteps, "all signals operate on fixed-time control" during warm-up |
| Episode horizon | 600 steps (= 10 min) |
| Demand randomization | "randomly scale both pedestrian and vehicle demand between 1x and 2.25x the original demand for each episode" |
| Extra variability | "SUMO's dynamic routing behavior" |
| Crossing width / sidewalk width | 4 m / 4 m |
| Vehicle speed limit | 50 km/h |
| Pedestrian walking speed | 2.78 m/s (Table I) |
- (P) Reason for demand scaling: "To ensure robust policy learning" (p4).
- (I) 2.78 m/s (= 10 km/h) is implausible as a mean walking speed and conflicts with the 3.5 ft/s (1.07 m/s) the same paper uses for clearance in its baseline (p5). Probably a SUMO maxSpeed setting; treat as an error / do not copy.
- (P) Seeds for training: not stated. Hardware: i9-14900KF + RTX A5000.

### Baselines (§IV.B, p4-5)
- (P) Unsignalized: mid-blocks as unsignalized crosswalks (pedestrian right-of-way, Uniform Vehicle Code; SUMO pedestrian interaction model); INT stays signalized.
- (P) Signalized (fixed-time): INT "5-phase cycle with 90-second green periods alternating between N-S and E-W"; "4-second yellow and 2-second all-red"; no dedicated left-turn phase; "Complementary pedestrian crossings activate simultaneously with their corresponding vehicle phases"; timings "derived ... through manual observation of video footage".
- (P) MB1-MB7: 62-s cycle per MUTCD [51] and Traffic Signal Timing Manual [52]: pedestrian phase 16 s = 7-s minimum walk (MUTCD 4I.06) + 9-s clearance = 32 ft / 3.5 ft/s; vehicle phase 46 s = 40 s green ("64% of the split distribution") + 4 s yellow + 2 s red clearance (TSTM 6.6.3, MUTCD 4F.17).
- (P) No actuated baseline; no RL baseline. Limitation stated: comparison to other RL controllers "proved challenging" (p7).

### Metrics and reporting (§IV.C, Fig. 3-4, p5-6)
- (P) Average wait time per pedestrian / per vehicle, total wait time per group; vehicle-pedestrian right-of-way conflicts (unsignalized only); total phase switches after warm-up; mean number of mid-blocks in vehicle-green.
- (P) Exact definition of "wait time" for metrics: not given separately (I: presumably the same speed thresholds 0.2 / 0.5 m/s, or SUMO waitingTime; unclear).
- (P) Evaluation at demand scales 0.5x to 2.75x; < 1x and > 2.25x are "unseen during training" (Fig. 3 caption).
- (P) "All values are averaged across 10 independent simulation runs with a total of 600 runs" (Fig. 3 caption). Fig. 4 shows std error bars. No CI, no significance tests, no training-seed variance.

### Results (P, §IV.C p5-6, Fig. 3 caption)
| Demand | Ped wait RL / Signalized / Unsignalized (s) | Veh wait RL / Signalized / Unsignalized (s) |
|---|---|---|
| 1x | 2.1 / 5.9 / 2.1 | 20.8 / 31.3 / 20.7 |
| 2x | 2.0 / 6.0 / 2.2 | 20.5 / 42.6 / 25.9 |
- (P) Total vehicle wait at 2x: Signalized 1.16 h, RL 0.55 h, Unsignalized 0.56 h.
- (P) Unseen demand: up to 67% ped and up to 39% veh reduction.
- (P) Conflicts at unsignalized mid-blocks: 1.8 (0.5x) to 28.1 (2.5x) (Fig. 4a).
- (P) Switches: RL 284 vs fixed-time 54 (>5x), std 9.23-16.42 (Fig. 4c, p6).

### Stated limitations (§V, p7)
1. "vehicle queue propagation upstream when signals are closely spaced (a back-spill effect)" under high demand, attributed to assuming independent signals.
2. "the high switching frequency ... breaks traffic flow continuity and may increase vehicle energy consumption".
3. Campus-only setting; generalization to other geometries not validated.
4. No comparison with other RL controllers.
- Future work: model adjacent-signal correlation, add flow continuity or energy terms to the reward.

### Implications for our project (Poudel)
- P1-a Demand randomization in training (add). Evidence: per-episode scale U[1, 2.25] (p4) and test at unseen scales (Fig. 3). Our training uses a fixed calibrated volume per period. Conflict: our policy is never shown demand variation beyond Poisson noise.
- P1-b Randomized warm-up length under fixed-time control (add, cheap). Evidence: "warmup period (randomly selected between 100 and 250 timesteps) during which all signals operate on fixed-time control" (p4). Ours: fixed 300 s (run.py:29). (I) Randomizing gives varied initial queues; ensure warm-up runs the field fixed-time plan.
- P1-c Evaluation runs: 10 independent runs per condition (Fig. 3 caption). Ours: 3 demand seeds. (I) Evaluation episodes are cheap; raise eval seeds to >= 10 per condition while keeping 3 training seeds.
- P1-d Waiting thresholds: veh 0.2 m/s, ped 0.5 m/s (p4) vs ours 0.1 m/s for both. (I) SUMO striping pedestrians may creep at a crosswalk edge; check that our 0.1 m/s rule does not undercount waiting pedestrians (compare counts at 0.1 vs 0.5 m/s in one run).
- P1-e Switching frequency is a known RL side-effect (p6-7). Ours: min green = ped timing (30-35 s) + fixed cyclic order, so switching is structurally limited (I). Keep "switches" in the report; it answers this limitation.
- P1-f Outgoing-lane occupancy in state (v_out, p3) and their back-spill limitation (p7). Ours: no exit-link occupancy. (I) Relevant for W (334 m link with upstream signal 화양시장): check spillback/blocking; if present, add exit occupancy.
- P1-g Do NOT copy: exponential EI-MWAQ (constants tuned to 202 veh/h, needs clipping), 2.78 m/s pedestrian speed, scramble phase (our site has none).
- P1-h Fixed-time baseline built from observed field timing + manual standards (p5) = same logic as ours (observed plan). Supports our observed-plan baseline.

---

## Paper 2. Galvão, Vieira, Vieira, Véstias, Louro (2026), "An Intelligent Arterial Traffic Control Framework for Visible Light-Connected Vehicles", Smart Cities 9(4):72

### Setting
- (P) Synthetic 5-intersection network C0-C4; two arterials ("circular" C0-C1-C2, "radial" C3-C1-C4), center C1 generates no demand (§3.1, p7-8; Fig. 2). Links: C0-C1 and C4-C1 ~400 m; C2-C1 and C3-C1 ~200 m (p8).
- (P) "Each intersection features two lanes per approach, with the right lane serving both through and right-turn movements and the left lane reserved exclusively for left turns" (§3.1, p7).
- (P) Nine phases per intersection: 8 vehicular (P1 N-S, P2 North, P3 South, P4 N/S left, P5 W-E, P6 West, P7 East, P8 W/E left) + P9 exclusive pedestrian phase "during which all vehicular movements are halted" (p8, Fig. 3).
- (P) Multi-agent DQN, one agent per intersection, all sharing one network and one replay buffer (CTDE) (§3.2, p9-10). MAPPO as comparison (§3.3).
- (P) VLC is a lab-scale proof-of-concept; SUMO data encoded and sent over a lab VLC link (§4.1, p14-16). (I) The VLC part has no effect on the control results; sensing is assumed perfect.

### State (§3.2, p10; Fig. 4b)
- (P) "The first two layers each contain 80 cells, ten per lane, encoding vehicle presence as binary occupancy values and normalized speed, respectively. The third layer comprises four cells reflecting pedestrian counts in designated waiting zones. This yields an input vector of 164 neurons."
- (P) Cell lengths / detection range: not stated (Fig. 4b only schematic). No phase or elapsed time in state (I: none mentioned).
- (I) The 80-cell / 10-per-lane layout, gamma 0.75, 400-wide hidden layers and "Training Epochs" parameter match the widely used open-source SUMO DQN code of A. Vidali (TLCS); the paper does not cite it. If so, cells are non-uniform (short near stop line, long far away) with ~750 m range; unverified.

### Action
- (P) DQN: choose one of 9 phases (§3.2, p9). Base DQN ("state-of-the-art baseline"): "fixed phase duration of 8 s", "can extend if the agent selects the same phase consecutively" (§4.4, p23).
- (P) DQN-SAPA: after the phase is chosen, SAPA sets its duration: extends green "proportionally" while downstream occupancy below threshold (40% for 400 m link; 35% when feeding a 200 m link); if occupancy near critical, green restricted to "the minimum time required, 8 s"; maximum 40 s (§3.4, p12-13). Priority weights: balanced 50-50, peak corridor up to 65%, left turns 25% (p13).
- (P) Reason for SAPA: "prevent spillback, reduce blocking, and maximize throughput"; base 8-s phases "limit[] the number of vehicles that can pass per green phase" and "frequent phase switching promotes stop-and-go behavior, increasing fuel consumption and emissions" (p12, p24).
- (P) Pedestrian phase: "8-s pedestrian phase, followed by a 10 s clearance interval" (§4.2, p19).
- (P) Yellow / all-red for vehicle phases: not stated. Min green 8 s, max 40 s (SAPA). MAPPO uses fixed 8-s phase durations and invalid-action masking (p12, p18).

### Reward (§3.2, p11) - exact formula
- (P) Eq. (2): r_t = p_veh (atwt_veh,t-1 - atwt_veh,t) + p_ped (atwt_ped,t-1 - atwt_ped,t)
- (P) Eq. (3): atwt_veh,t = sum_{veh=1..n} wt(veh,t); atwt_ped,t = sum_{ped=1..n} wt(ped,t); wt = "amount of time in seconds a vehicle/a pedestrian has a speed of less than 0.1 m/s at t since the spawn into the environment"; n = number of vehicles/pedestrians "in the environment in t per intersection".
- (P) Weights p_veh = p_ped = 0.5: "configured to achieve an equal 50/50 balance ... Previous experiments were conducted using different weight configurations, and the selected balance yielded the best overall performance" (p11). No data shown for other weights.
- (I) Text calls atwt an "average" but Eq. (3) is a sum (no division by n). Reward = reduction in accumulated waiting time between decisions (Vidali-style). Vehicles that leave drop out of the sum, which rewards discharging (I).

### Hyperparameters
- (P) DQN Table 1 (p10): input 164, 2 hidden layers x 400 ReLU, output 9, batch 128, discount 0.75, "Training Epochs" 100, lr 1e-4, Adam, MSE loss. Target network periodically synced (frequency not given).
- (P) MAPPO (p12): critic 2x256 on 820-dim global obs; actors 2x128 + one-hot agent ID; Adam lr 0.002, gamma 0.75, GAE lambda 0.75, clip 0.2, rollout 4096, 4 epochs, entropy 0.01, VF 0.5, grad clip 0.5.
- (P) Not stated: epsilon schedule, replay size, target update period, seeds.
- (P) Software: Python 3.10.15, TensorFlow 2.10.0 (p16).

### Demand / episodes (Table 2 p14; Table 4 p17)
- (P) Three strategies, each trained as a separate network: Standard (50/50 between arteries), Radial+Outbound (morning peak, 65% radial / 35% circular), Radial+Inbound (evening peak, 65/35) (§3.5, p13).
- (P) Table 4: vehicles 1,800; pedestrians 2,000; simulation steps 3,600; training episodes 200.
- (I) From Fig. 6-8 (p17-20): halting curves start at 0 at t=0, peak around 1,000-1,500 s and return to ~0 by ~3,000 s, so demand is a single bell-shaped wave with no warm-up and an empty network at the end (consistent with a Weibull departure generator). The averages in Table 5 therefore include empty-network periods.
- (P) Arrival process, turning ratios, pedestrian speed, pedestrian distribution over crossings: not stated.

### Metrics, reporting, results
- (P) Metrics: vehicle halting count per intersection over time (Fig. 6-7, 12-13), pedestrian halting at C1 (Fig. 8), phase activation share (Fig. 9-11), and Table 5 at C1: average queued vehicles, average halting pedestrians, average waiting time (s), average speed (km/h).
- (P) Table 5 (p26):

| Strategy | Model | Avg queued veh | Avg halting ped | Avg wait (s) | Avg speed (km/h) |
|---|---|---|---|---|---|
| Standard | DQN | 19.3 | 7.2 | 11.5 | 29.6 |
| Standard | DQN-SAPA | 12.1 | 3.3 | 10.8 | 34.4 |
| Standard | MAPPO | 10.8 | 1.9 | 10.2 | 32.2 |
| Outbound | DQN | 9.7 | 7.5 | 7.8 | 34.6 |
| Outbound | DQN-SAPA | 6.9 | 2.0 | 7.1 | 37.3 |
| Outbound | MAPPO | 9.5 | 1.5 | 7.8 | 34.7 |
| Inbound | DQN | 12.8 | 9.6 | 7.1 | 32.9 |
| Inbound | DQN-SAPA | 8.4 | 1.6 | 7.8 | 36.0 |
| Inbound | MAPPO | 8.2 | 1.2 | 7.9 | 34.6 |

- (P) Headline: SAPA ~33% shorter queues and ~70% fewer waiting pedestrians vs DQN; speed +~11% vs DQN and +6.11% vs MAPPO; "Regarding average waiting times, the values are largely similar" (p25-26). (I) Checked: queue reductions 37/29/34% (mean 33.5%), pedestrian 54/73/83% (mean 70%); waiting time is NOT consistently better (inbound: DQN 7.1 < SAPA 7.8).
- (P) No seeds, no repetitions, no std/CI, no fixed-time or actuated baseline (baselines = 8-s DQN and MAPPO only). Single time series per condition.

### Stated limitations (§5, p27)
- (P) Assumes perfect VLC sensing "without communication failures, interference, or data loss"; assumes 100% VLC penetration; future work on partial penetration and hybrid VLC/RF; MAPPO heavier computationally.
- (I) Unstated: synthetic network and demand, no field calibration, no traditional baseline, no statistics, metric averaged only at C1.

### Implications for our project (Galvão)
- G2-a Equal 50/50 vehicle:pedestrian weight in a waiting-time reward (Eq. 2, p11) supports our 1:1 weight. Their justification is weak ("yielded the best overall performance", no data); cite as supporting practice, not as evidence of optimality.
- G2-b 0.1 m/s waiting threshold for both vehicles and pedestrians (p11) = ours. Supports our threshold choice (contrast Poudel 0.2 / 0.5).
- G2-c Pedestrian waiting count per crossing zone in the state (4 cells, p10) supports our per-crosswalk log1p(waiting peds).
- G2-d Phase duration matters more than the learning algorithm: the 8-s DQN vs DQN-SAPA gap (Table 5) comes from a duration rule, not learning (I). For us: our min green (30-35 s from ped timing) and max green (1.25 x observed) are set from field data, so the comparison DQN/DDQN/Dueling is not confounded by an unrealistically short phase. Keep and document.
- G2-e Downstream occupancy / anti-blocking (SAPA thresholds 40% / 35%, p13). (I) Our state lacks exit-link occupancy; check W exit and short links for blocking (teleports, "jam" warnings). Not a priority unless spillback is seen.
- G2-f Negative example for reporting: no seeds, no CI, no fixed-time baseline, averages over an empty-network tail. Our plan (fixed-time + actuated baselines, seeds, CI, warm-up, constant-demand hour) is already stricter; keep it.
- G2-g Separate network per demand pattern (Table 2) is analogous to our per-period (AM/PM/night) training (I). Note the alternative (Cederle, Poudel): one agent trained across demand levels.

---

## Paper 3. Cederle, Scatto, Susto (2026), "Balancing Efficiency and Fairness in Traffic Light Control through Deep Reinforcement Learning", IFAC World Congress 2026 (preprint pp. 15055-15060)

### Setting
- (P) One "four-way three-lane" signalized intersection (Fig. 1, p2) with vehicles and pedestrians; FLOW platform on SUMO, Gymnasium API (§4, p3).
- (P) "internal time step of 1 second, while the RL agent's control step is fixed at 10 seconds" (§4, p3).
- (P) Algorithm: DDQN (§2 p2 "DQN is nowadays usually implemented considering the double network modification (DDQN)"; §4 p3 "train and evaluate our DDQN agent"). Hyperparameters: "we employed standard values from the literature, which are not reported here for brevity" (footnote 2, p4).

### State (§3.1, p3)
- (P) Five components, "Taking inspiration from Alegre (2019)" (sumo-rl):
  1. current phase a in A (discrete),
  2. elapsed time since last phase change T in R+,
  3. density d in [0,1]^{4x3}: "proportion of each lane's capacity currently occupied by vehicles",
  4. queue q in [0,1]^{4x3}: "normalized number of queued vehicles in each lane"; footnote 1: "A vehicle is said to be in queue if it's velocity v falls below a specified threshold v-bar" (value not given),
  5. pedestrians: "simply computed by counting the number of pedestrians n in N currently waiting to cross the intersection" (one scalar, not per crosswalk).
- (P) Detection range: not stated (I: sumo-rl default uses whole lane).
- (P) Reason: "all the described state components can be collected without the need for advanced sensors ... through the use of advanced camera systems" (p3).

### Action (§3.1 p3; §4 p4)
- (P) Agent chooses the specific phase to activate (not keep/switch): "we decided to extend the usual approach ... maintaining the current phase or switching to the next one, in order to provide the RL agent with more flexibility" (p3).
- (P) |A| = 3 (Table 2): Barnes Dance scheme, "two dedicated to vehicles and one for pedestrians. Each main phase is followed by a yellow transition phase, which is not managed by the RL agent, as usually done in literature" (§4, p4).
- (P) Yellow 5 s (Table 3, baseline; I: presumably same for RL). All-red: none listed. Min/max green for RL: not stated (I: min = 10-s control step).

### Reward (§3.2, p3) - exact formula
- (P) Eq. (2): R = (1 - beta) R_veh + beta R_ped + R_stab
- (P) R_veh = -(sum_{v in V} t_v) / |V|, normalized "by the total number of vehicles currently in the environment"; text says "penalty based on the cumulative waiting time of vehicles" but defines "t_v indicating the travel time for vehicle v" (I: internal inconsistency; waiting time is the intended meaning given the section title and Fig. 2-4 axes).
- (P) R_ped = -(sum_{n in N} t_n) / |N|, N = pedestrians currently in the environment, t_n = waiting time of pedestrian n.
- (P) Eq. (3): R_stab = -k if A subset of A_tau, else 0; A_tau = set of last tau actions; (k, tau) = (20, 3) (Table 2). (I) i.e., penalize when the last 3 actions covered all 3 phases (rapid cycling).
- (P) Fairness definition: "fairness refers to avoiding systematic over-prioritization of one category of road users at the expense of another" (§1, p2); "fairness is defined as the balanced allocation of service quality between different categories of road users" (§3.2, p3).
- (P) beta: "acts as a fairness trade-off coefficient ... Values of beta close to 0 prioritize vehicular efficiency, whereas values close to 1 prioritize pedestrian service"; "beta can be interpreted as a scalarization parameter controlling the operating point along the Pareto frontier" (p3). Default beta = 0.5 (p5).
- (P) R_stab reason: "needed to stabilize the traffic light phases, by introducing a penalty to discourage excessively frequent phase changes" (p3).
- (P) Privileged reward information: "while implementing such a reward function demands additional data beyond typical state space features - posing challenges in real-world applications - it remains feasible within simulated environments ... during simulation-based training, this detailed information aids in optimizing algorithm performance without concern for its computation post-deployment" (p3).
- (I) Key difference from ours: each group is normalized by its own population (mean wait per vehicle, mean wait per pedestrian), so pedestrians get weight beta regardless of how few they are. Our reward sums raw counts, so the group weight is proportional to group size.

### Demand (Table 1, p3; §4, p4; Table 2, p4)
| Level | N/S (veh/h) | E/W (veh/h) |
|---|---|---|
| Light | 750 | 400 |
| Moderate | 850 | 500 |
| Heavy | 1000 | 600 |
- (P) Pedestrians: N/S 500 ped/h, E/W 300 ped/h (constant across levels).
- (P) N/S always higher: "reflecting a common real-world situation where the main road intersects with a side road" (p4).
- (P) Training: 2e6 training steps; "Flow rate change frequency (steps) 2e3" (Table 2): flows switch among the three levels during training "mimicking realistic environments" (p4). (I) Steps likely = 1-s sim steps (evaluation "20000 time steps (approximately 5.5 hours)" uses that unit), so the level changes every ~33 min.
- (P) Arrival process, turning ratios, pedestrian speed, lane assignment: not stated.

### Baseline (§4.1, p4; Table 3)
- (P) Fixed-time with cycle from Webster's formula per flow level; reason: "represents a widely adopted solution in real-world urban deployments and provides an interpretable benchmark".
- (P) Table 3 (green/yellow seconds): Light N/S 35, Y 5, E/W 20, Y 5, Ped 15, Y 5 (cycle 85); Moderate 40/5/25/5/15/5 (95); Heavy 45/5/30/5/15/5 (105).
- (P) The baseline is re-tuned per flow level ("optimal fixed-time"), while RL is one agent; authors argue the baseline "requires explicit reconfiguration ... each time the traffic flow varies" (p5).
- (P) Fairness-aware RL methods not compared: they "focus exclusively on vehicular traffic" and adapting them "is therefore left as future work" (p4).

### Evaluation and results (§4.2, p4-5; Fig. 2-4)
- (P) One evaluation phase "lasting 20000 time steps (approximately 5.5 hours of simulation time)", flow "periodically varied according to the three configurations" (p4-5).
- (P) Metric: individual waiting times of vehicles and pedestrians (boxplots, Fig. 2, 4); average waiting times (Fig. 3 Pareto).
- (P) No seeds, no repetitions, no CI or tests reported. Pareto "front" from only 3 agents (beta = 0.4, 0.5, 0.6), each trained once (I: no training-seed variance).
- Read from figure (I, approximate medians, Fig. 2 p4):

| Level | Veh wait baseline / RL (s) | Ped wait baseline / RL (s) |
|---|---|---|
| Light | ~14 / ~8.5 | ~23 / ~16.5 |
| Moderate | ~16.5 / ~13.5 | ~28.5 / ~22.5 |
| Heavy | ~34 / ~34 | ~38 / ~23.5 |

  (I) At heavy flow the vehicle medians are about equal, so "consistently reduces the individual waiting times for both vehicles and pedestrians across all traffic configurations" (p5) is not clearly supported for vehicles under heavy flow.
- Read from figure (I, Fig. 3 p4): beta 0.4 -> ped ~31.1 s / veh ~11.05 s; beta 0.5 -> ~23.8 / ~12.9; beta 0.6 -> ~17.6 / ~15.6. Shifting beta by 0.1 trades ~6-7 s pedestrian wait for ~2-3 s vehicle wait.

### Stated limitations / future work (§3.2 p3; §5 p5)
- (P) Reward needs data beyond state features (real-world challenge); future: real-world traffic data, CO2 objective.
- (I) Unstated: synthetic geometry and demand, hyperparameters not reported, single run, scramble phase only (results may not transfer to concurrent ped phases).

### Implications for our project (Cederle)
- C3-a Our reward from simulator counts (whole link) while state comes from detector zones is explicitly defended here (p3 quote above). Cite this for our design note (§ reward vs state asymmetry).
- C3-b Group-normalized reward vs our raw-count sum. Conflict: our r = -(halting veh + waiting ped)/100 gives pedestrians weight proportional to their count (I: with 3,400 veh/h vs 480 ped/h, vehicles dominate). Cederle's mean-per-group with beta = 0.5 guarantees 50% weight to pedestrians. Our "1:1 weight following Cabrejas-Egea eq. 8" is 1:1 per person-second, not per group. Document which notion we use; optionally add a beta-style group-normalized variant as sensitivity.
- C3-c Pedestrian-vehicle trade-off reporting: report both groups side by side and, if compute allows, a 2-3 point weight sweep (e.g., ped weight 0.5, 1, 2) for one algorithm to show the trade-off (Fig. 3-4). Low priority given minimal-statistics rule.
- C3-d Webster-optimized fixed-time baseline per demand level (Table 3). Our observed plan may not be optimal for the simulated demand (I). Add "Webster / optimized fixed-time with our min-green constraints" as a stronger fixed-time baseline, or at least justify why the observed plan is the reference.
- C3-e State elements phase + elapsed time + per-lane queue + per-lane density + waiting pedestrians (p3) match ours closely (we have stopped/total per approach rather than per lane). Supports our 27-value state.
- C3-f Training across demand levels with periodic switches (Table 2) = second paper (with Poudel) that trains a single agent over varying demand. Supports P1-a.
- C3-g Stability penalty (k=20, tau=3) is unnecessary for us (I): our fixed cyclic order + ped-based min green already prevents rapid cycling.

---

## Cross-paper section: What our 어린이대공원역 setup is missing or should change

### A. Comparison table (our setup vs the three papers)

| Item | Ours (brief / code) | Poudel 2025 | Galvão 2026 | Cederle 2026 |
|---|---|---|---|---|
| Site | real 4-arm, Seoul | real corridor, 8 signals | synthetic 5 intersections | synthetic 1 intersection |
| Algorithm | DQN/DDQN/Dueling | PPO (single agent) | MA-DQN shared net, MAPPO | DDQN |
| Decision interval | 5 s | 10 s | phase-length (8 s / SAPA 8-40 s) | 10 s |
| Action | keep / advance (fixed order) | choose 1 of 4 configs + 7 binary | choose 1 of 9 phases | choose 1 of 3 phases |
| Ped phase type | concurrent crosswalk with non-conflicting stage | concurrent + scramble option | exclusive ped phase | Barnes Dance (scramble) |
| Veh detection | 100 m + upstream up to 1,150 m | 15-100 m, in/inside/out | 10 cells per lane (range not stated) | per lane, range not stated |
| Ped in state | log1p(waiting) per crosswalk + max wait | ped occupancy in/out, 5-10 m | ped count per waiting zone (4) | 1 scalar waiting count |
| Phase / elapsed in state | yes / yes | previous phase / no | no / no | yes / yes |
| Reward | -(halting veh + waiting ped)/100 per 5 s | -(exp terms of N x maxW), clipped | 0.5 dWait_veh + 0.5 dWait_ped | (1-b) mean veh wait + b mean ped wait + R_stab |
| Waiting threshold | 0.1 m/s both | veh 0.2, ped 0.5 m/s | 0.1 m/s both | v-bar not given |
| Veh:ped weight | 1:1 per person-second | equal terms, constants 8 vs 10 | 50/50 | beta = 0.5 (0.4-0.6 swept) |
| Yellow / all-red | 4 s / 1 s (field) | 4 timesteps (RL); 4 s + 2 s all-red (baseline) | not stated; ped 8 s + 10 s clearance | 5 s / none |
| Min / max green | ped lead+G+P (30-35 s) / 1.25 x observed | none / none (10-s action) | 8 s / 40 s | 10-s step / none |
| Episode | 300 s warm-up + 3,600 s | random 100-250 s warm-up + 600 s | 3,600 s, no warm-up, demand wave | 2e6 steps, flow switch every 2e3 |
| Demand variation in training | fixed calibrated per period + Poisson | x U[1, 2.25] per episode | separate net per strategy | cycle light/moderate/heavy |
| Ped volume | 480 ped/h assumed (24 night) | 2,223 ped/h network (real) | 2,000 peds/h, 5 intersections | 800 ped/h (500 N/S + 300 E/W) |
| Baselines | observed fixed-time; actuated (3 s gap) | observed fixed-time; unsignalized | 8-s DQN; MAPPO | Webster fixed-time per level |
| Eval runs / stats | 3 demand seeds, 3 training seeds, CI planned | 10 runs per demand, mean only | none | none |
| Primary metric | conflict: queue reward vs mean delay | avg wait per ped / per veh | avg queue, halting peds, avg wait, speed | individual wait per veh / ped |

### B. Missing items / changes (each with evidence)

1. **Resolve the reward vs primary-metric conflict by stating that our reward is a waiting-time reward.** (I) Summing halting counts each second over the 5-s step equals stopped vehicle-seconds + pedestrian waiting-seconds in that step, i.e., the increment of total waiting time with SUMO's 0.1 m/s definition; dqn.py:106 already labels it "stopped vehicle-seconds". All three papers use waiting time as the main evaluation metric: Poudel "average wait time per pedestrian/vehicle" + total wait (Fig. 3, p5); Galvão "Average Waiting Time" (Table 5, p26) and waiting-time reward (Eq. 2-3, p11); Cederle individual waiting time (Fig. 2-4, p4-5). Recommendation: primary = mean waiting time per vehicle (SUMO tripinfo waitingTime, 0.1 m/s); co-reported = mean pedestrian waiting time; secondary = total waiting time per group, P95 ped wait, % ped > 60 s, throughput, travel time, queue, switches. Update DECISION_LOG so "delay" means stopped time (waiting time), or add time-loss as a separate secondary if "delay" must mean time loss.

2. **Decide and document what "1:1 vehicle:pedestrian" means.** Our sum is 1:1 per person-second, so the pedestrian share of the reward scales with pedestrian count (I). Cederle normalizes per group then weights beta = 0.5 (Eq. 2, p3); Galvão weights 0.5/0.5 on summed waits (Eq. 2, p11); Poudel sums four group terms with separate constants (p4). None of the three gives data-backed evidence that 0.5 is optimal (Galvão: "yielded the best overall performance", no numbers; Cederle: Pareto points only). Recommendation: keep our 1:1 (Cabrejas-Egea eq. 8 + all three papers use equal weights), state explicitly "per user-second, not per group", and if compute allows run one sensitivity (ped weight x0.5 and x2, or a Cederle-style group-normalized variant) on one algorithm/period (Cederle Fig. 3-4 shows ~6-7 s ped vs ~2-3 s veh per 0.1 change in beta).

3. **Add demand variation in training and an unseen-demand evaluation.** Poudel: random scale U[1, 2.25] per episode, evaluated 0.5-2.75x incl. unseen (p4; Fig. 3). Cederle: flow switches among 3 levels every 2e3 steps (Table 2, p4). Ours: fixed calibrated volume per period. Recommendation (I): train with per-episode scale e.g. U[0.8, 1.2] around the TOPIS-calibrated volume (range to be justified from TOPIS day-to-day variation across the 13 weekdays) and evaluate at 0.8x / 1.0x / 1.2x; this matches the project's low/mid/high demand design and tests robustness to the calibration error (validation MAE 2.7-4.8 km/h).

4. **Randomize warm-up length and run warm-up under the field fixed-time plan.** Poudel: warm-up "randomly selected between 100 and 250 timesteps" with "all signals operat[ing] on fixed-time control" (p4). Ours: fixed 300 s. Galvão has no warm-up and its averages include empty-network periods (Fig. 6-8, p17-20; I), which is a negative example. Recommendation: keep >= 300 s (needed to fill 1 km links; I), but randomize e.g. 300-600 s in training; keep fixed 300 s (or same random draws, paired) in evaluation.

5. **Increase evaluation repetitions.** Poudel averages 10 independent runs per demand level (Fig. 3 caption, p5). Galvão and Cederle report single runs (no seeds). Recommendation (I): keep 3 training seeds (cost), but evaluate each trained model on >= 10 paired demand seeds; report mean +- 95% CI over training seeds and over eval seeds (consistent with the minimal-statistics rule).

6. **Strengthen the fixed-time baseline.** Cederle uses Webster-optimal fixed-time re-tuned per flow level (§4.1, Table 3, p4); Poudel uses observed timings + MUTCD/TSTM pedestrian timing (p5). Ours: observed plan + actuated. Recommendation: keep observed plan as the "field" baseline (Poudel-style), and add an optimized fixed-time plan for the simulated demand (Webster cycle and splits subject to our pedestrian minimum greens) so that RL gains are not just "observed plan is mistuned for the simulated demand" (I).

7. **Pedestrian demand is assumed; add sensitivity or field count.** Poudel stresses real pedestrian data and criticises synthetic pedestrian demand in prior work (§II p2; §III.A p2-3). Pedestrian volumes in the papers: 800 ped/h at one intersection (Cederle Table 1), 2,000/h over 5 intersections (Galvão Table 4), 2,223/h network base up to ~6,000/h (Poudel p1, p3). Ours: 480 ped/h, evenly split over 4 crosswalks (scenario.py:277). (I) A subway-station + park + university site plausibly has higher and unequal crosswalk volumes. Recommendation: one short field count per crosswalk if possible; otherwise evaluate at 0.5x / 1x / 2x pedestrian volume and report how ped wait and vehicle wait respond. Also consider unequal split per crosswalk (subway exits).

8. **Audit the pedestrian waiting threshold.** Poudel uses 0.5 m/s for pedestrians vs 0.2 m/s for vehicles (p4); Galvão uses 0.1 m/s for both (p11). Ours 0.1 m/s on the walking area (environment.py:173). (I) With SUMO striping, waiting pedestrians can move slowly while positioning; compare waiting counts at 0.1 vs 0.5 m/s in one run. If they differ, choose the one matching SUMO's own person waitingTime, and document.

9. **Pedestrian speed heterogeneity.** Ours: maxSpeed 1.3 m/s, speedFactor 1 (no spread) (scenario.py:258). Poudel Table I lists 2.78 m/s (implausible; conflicts with the 3.5 ft/s = 1.07 m/s used for its own clearance, p5) - do not copy. Galvão and Cederle do not state speed. Recommendation (I): take walking speed and spread from the Korean police signal manual / KHCM (clearance design speed, to be verified) and add a speedFactor distribution; the three papers give no usable value.

10. **Downstream / exit occupancy (optional).** Poudel's state includes outgoing-lane occupancy (p3) and lists back-spill as a limitation (p7); Galvão's SAPA uses downstream occupancy thresholds 40% / 35% (p13). Ours: no exit-link information. Recommendation (I): check teleports/jams at the W side (334 m link to 화양시장 signal); add exit occupancy only if blocking is observed.

11. **Keep (supported by the papers).**
   - Pedestrian waiting count per crosswalk in state: Galvão 4 waiting-zone cells (p10), Cederle waiting count (p3), Poudel ped occupancy (p3).
   - Phase + elapsed time in state: Cederle (p3); Poudel previous phase (p3).
   - 100 m vehicle detection: Poudel 15-100 m (p3).
   - Reward from privileged simulator data, state from detectors: Cederle (p3).
   - Restricted, safe action set (fixed cyclic order): Poudel "inherently enforces safety ... and reduces the exploration space" (p3).
   - Yellow not controlled by the agent: all three (Poudel p4, Cederle p4; Galvão implicit).
   - Field-based min green (ped lead + walk + flash) rather than a short generic 8-10 s: Galvão shows that phase-duration rules alone change queues by ~33% (Table 5), so durations must be realistic for a fair algorithm comparison (I).
   - Reporting switches: Poudel shows RL switching 5x more than fixed-time (284 vs 54, Fig. 4c) as a limitation; ours is structurally limited, and reporting it answers that critique.

12. **Do not adopt.** Exclusive pedestrian / scramble phase (all three papers use one; our site has none, and field fidelity takes priority). Exponential EI-MWAQ reward (constants empirically tuned to 202 veh/h, needs clipping; Poudel p4). Galvão's gamma 0.75 and 8-s phases. Cederle's R_stab (redundant with our constraints).

# Pedestrian-aware RL signal control: reading notes (set A)

Reader notes for the 어린이대공원역 DQN / DDQN / Dueling study. Full text read with `pdftotext -layout` for all three papers. Symbol-font formulas in Polyantseva were decoded from the PDF glyphs. Figures with timing data (Cao Fig 5/6, Figs 8–11; Han Figs 3, 7, 8) were rendered and read.

Labels: **(P)** = the paper states it. **(I)** = my inference. A location is given for every claim. Page numbers are the paper's own: Han "x of 16", Cao "x / 22", Polyantseva journal pages 57–66.

---

## Paper 1: Han, Zheng, Liao, Tang, Li, Zhu (2022). "Deep Reinforcement Learning for Intersection Signal Control Considering Pedestrian Behavior." Electronics 11, 3519.

### 1.1 Setting and algorithm
- (P) One isolated intersection. The algorithm is a Dueling Double DQN ("3DQN") with a CNN front end, trained with **6 parallel SUMO environments** feeding a single replay buffer (§1 contributions, p.2; §3.3, p.8; Table 2, p.10). Reason given (§3.3, p.8): "In each training of DQN, only one sample data can be obtained in the experience pool, which makes the number of samples grow slowly".
- (P) SUMO 1.8.0, TraCI, Python 3.7.3, TensorFlow-GPU 2.5.0 (§4.1, p.9).

### 1.2 State (§3.2.1, pp.4–6, Eqs. 1–4)
- (P) The state has four parts. Reason given: "In order to meet the needs of vehicles and pedestrians passing through the intersection, we set four states" (p.4).
  - **S1 = [s_W, s_E, s_S, s_N]^T** (Eq. 1). This is DTSE extended to sidewalks. Each approach of length l is split into l/c cells, where c = vehicle length. "If there are no vehicles or pedestrians in the grid cell, the value is set to 0; if the presence of vehicles is detected in the grid, it is recorded as 1; and if there are many pedestrians in the same grid, we superimpose them" (p.5). A sidewalk lane is added "on the right side of the lane" (Fig 3, p.5). The detection range is the whole 100 m approach (I), because every road is 100 m long (§4.2, §4.3).
  - **S2 = (x1, x2, x3, x4)**: one-hot of the 4 phases (Eq. 2, p.6).
  - **S3 = (lr0..lr3)**: pedestrian red-light duration for each of the 4 sidewalks/crosswalks (Eq. 3). Reason: "To increase pedestrians' rights of way and reduce their waiting times, we consider pedestrian safety factors" (p.6).
  - **S4 = (lg0..lg11)**: vehicle green duration for each of the 12 lanes (Eq. 4). Reason: "to prevent the problem of too short a duration of a green light due to the high priority of pedestrians" (p.6).
- (P) Why pedestrian positions are included (§2, p.3): earlier pedestrian-aware studies "did not consider pedestrian location information. As a result, the demands of pedestrians could not be determined in time".
- (I) No ablation in the paper isolates the effect of the position grid, so this reason is asserted, not tested.

### 1.3 Action (§3.2.2, p.6, Table 1)
- (P) The agent chooses one of 4 phases **every 1 s**. The order is acyclic: "The action phase in the first and next seconds can be the same or different. If the action phase is different, we insert a yellow light for 3 s". **Yellow 3 s. No all-red is mentioned.**
- (P) Phases (Table 1):
  - a1 = EW through + EW pedestrians
  - a2 = EW left, "pedestrians in any direction are not allowed to pass"
  - a3 = SN through + SN pedestrians
  - a4 = SN left
- (P) Right turns run on a dedicated lane whose signal "is always green" (§4.2, p.10).
- (I) Pedestrian green therefore overlaps permissive right turns that never stop. Vehicle–pedestrian conflict is left to SUMO's yielding rules, and the paper does not discuss it.

### 1.4 Reward (§3.2.3, pp.6–7, Eqs. 5–9)
- (P) Reward window: "The observation time of the agent in this work is only 1 s and the interval time is too short to calculate accurately. We use a time period ∆t to calculate the reward value". **∆t = 20 s.**
- (P) Components:
  - r_waiting = Σ_{i=t−∆t}^{t} d_i, the waiting time of all pedestrians in the window (Eq. 5). It enters with a negative sign.
  - r_throughput = Σ T_i, the vehicle throughput in the window, "except for right-turn vehicles" (Eq. 6). Reason: "To avoid our proposed model only considering the passing rights of pedestrians" (p.7).
  - r_maxred = Σ_n max(R_nt − R_max, 0), with **R_max = 70 s** (Eq. 7). Reason and source: "the maximum waiting time for pedestrians to cross the street is 70 s so we take this value as 70 s [28,29]". Refs 28 and 29 are Chinese studies of pedestrian waiting tolerance, one using survival analysis.
  - r_mingreen = Σ_n max(G_min − G_nt, 0), with **G_min = 10 s** from ref [30], Xu et al. 2010 (Eq. 8).
  - **r_t = r_throughput − r_waiting − r_mingreen − r_maxred** (Eq. 9).
- (P) **No weights are applied.** All four terms are added 1:1 although their units differ (vehicles vs pedestrian-seconds vs seconds). No reason is given for the 1:1 weighting.
- (P) Vehicle waiting or delay does **not** appear in the reward. Vehicles enter only through throughput.
- (I) Minimum green is a soft penalty, not a hard constraint, so the agent can learn to violate it.

### 1.5 Hyperparameters (Table 2, p.10)
- (P) Action size 4; batch 64; γ = 0.99; "Random probability 0.01"; "Greedy factor 0.01"; 300 episodes; 6 environments; replay capacity 20,000; FIFO deletion of old experience (Algorithm 2, p.9); MSE loss (Eq. 12).
- (P) Not reported: learning rate, optimizer, target-update period, CNN sizes, ε schedule, episode length, warm-up, seeds.

### 1.6 Scenarios and data (§4.2–4.3, pp.10–12)
- (P) **Standard intersection.** Four 100 m roads with 3 vehicle lanes per entrance, plus an always-green right-turn lane, "A pedestrian waiting area and eight sidewalks … and four pedestrian crossings" (p.10). The demand is not given.
- (P) **Actual intersection.** Wuyi Middle Rd – Qunzhong Rd, Fuzhou. Four 100 m roads with 5 entrance lanes each. Data: "from 5:30 to 5:45 p.m. on 16 March 2022. We expanded the 15 min traffic volume at the intersection to an hourly traffic volume" (p.12).
- (P) Table 4 (p.12), demand by approach:

  | Approach | Left (pcu/h) | Through (pcu/h) | Right (pcu/h) | Pedestrians (/h) |
  |---|---|---|---|---|
  | 1 | 338 | 427 | 137 | 1,768 |
  | 2 | 344 | 423 | 109 | 1,392 |
  | 3 | 176 | 235 | 182 | 1,028 |
  | 4 | 53 | 160 | 109 | 544 |

- (I) Totals are about 2,693 pcu/h of vehicles and 4,732 ped/h.
- (I) Turning shares vary widely by approach. Left is 16–39% and right is 12–34% (approach 1: 37/47/15 % L/T/R; approach 4: 16/50/34 %).
- (P) Not reported: pedestrian walking speed, how pedestrian departures are generated, SUMO pedestrian model (striping/JuPedSim), jaywalking settings, vehicle mix.
- (P) Stated limitation: "there may be inaccuracies in the vehicle and pedestrian traffic information collected by manual counting" (§5, p.14). Inter-intersection communication latency is also listed.

### 1.7 Baselines and metrics (§4.1–4.3)
- (P) Baselines: fixed-time 30 s and 40 s, Webster [32], and a Dueling DQN that has no pedestrian factor (pp.10–11).
- (P) Metrics (§4.1, p.10): "average waiting time of pedestrians and vehicles, the average number of waiting people, and throughput". Pedestrian waiting time is defined as "the average waiting time for all pedestrians and vehicles at the entrances of intersections in a period". Throughput is "the number of vehicles passing through an intersection in a period".
- (I) The waiting-time definition mixes pedestrians and vehicles, so it is ambiguous.
- (P) Protocol: "We collected the data from the 300 epochs of the simulation experiments and we used the average value of each epoch as the result for each epoch" (p.11). Reported values are training-curve levels after convergence ("after 200 epochs").
- (I) There is no separate test phase, no held-out seeds, no seed count and no CI.

### 1.8 Results
- (P) Standard intersection (Table 3, p.11):

  | Method | Ped wait (s) | Waiting peds |
  |---|---|---|
  | FT 40 s | 30.35 | 66.13 |
  | FT 30 s | 20.66 | 44.38 |
  | Webster | 15.91 | 35.61 |
  | Dueling DQN | 13.34 | 25.95 |
  | Ours | 7.99 | 10.07 |

- (P) Actual intersection (Table 5, p.14):

  | Method | Ped wait (s) | Waiting peds | Throughput |
  |---|---|---|---|
  | Webster | 48.42 | 83.25 | 1,154 pcu/h |
  | FT 40 s | 32.06 | 67.01 | 1,119 pcu/h |
  | Dueling DQN | 28.30 | 55.08 | "/" (not reported) |
  | Ours | 11.67 | 26.69 | 1,190 pcu/h |

- (P) Relative to Dueling DQN, ped wait falls 58.76% and waiting peds fall 51.54%. Throughput is +3.11% vs Webster and +6.34% vs FT 40 s.
- (P) Vehicle average delay is "about 98 s" after 300 epochs (Fig 9, p.13). **No baseline vehicle-delay numbers are given**, only "the delay and the waiting number of vehicles decreased" (p.13).
- (I) Throughput of about 1,190 pcu/h is far below the non-right-turn demand of about 2,156 pcu/h, and the delay is about 98 s. The scenario is therefore oversaturated, or throughput was counted over a sub-period. The paper does not say which.
- (P) The pedestrian gain is attributed to the baselines lacking a pedestrian factor: "which is related to the fact that these models did not add the pedestrian factor" (p.11).

### 1.9 Implications for our project (Han)
1. **Add a long-wait pedestrian term or metric** (Eq. 7, R_max = 70 s, refs 28–29). Our reward is linear in waiting-pedestrian counts and has no tolerance threshold.
   - Conflict (I): our observed cycle is 170 s and each crosswalk has a walk + flash of about 27–33 s. A fixed-time pedestrian can therefore face roughly 135 s of red. A 70 s hinge would be active for almost every pedestrian under every controller.
   - Any threshold must be justified for the Korean/site context (manual or survey) and not copied from Han. Our "% waiting > 60 s" metric also has no cited source. Han's 70 s is at least a cited value.
2. **Ablation: vehicle-only RL vs pedestrian-aware RL** (Han's Dueling DQN baseline, Tables 3 and 5). This is how Han shows what the pedestrian term buys. We could train the same DQN family with r = −halting vehicles only and report the pedestrian/vehicle trade-off. (I)
3. **Add a Webster optimized fixed-time baseline.** It is used by Han (pp.10–14) and by Cao. Our only fixed-time baseline is the observed plan, which may not be optimal for the simulated demand. (I)
4. **Turning ratios.** Han uses counted turning volumes, and they differ strongly by approach (Table 4). Our uniform 75/15/10 is assumed and would be a reviewer target. Han's counts are site-specific and must not be copied. (I)
5. **Pedestrian volume.** Han's urban counts are 544–1,768 ped/h per approach (Table 4). Our 480 ped/h is the total for 4 crosswalks (about 120 per crosswalk) and is assumed. If the real volume is several times higher, the pedestrian term would carry much more weight in our 1:1 reward. A field count or official pedestrian data is needed. (I)
6. **Keep our hard min green, yellow 4 s and all-red 1 s.** Han's 10 s soft min green and 3 s yellow with no all-red and no pedestrian clearance are weaker than our signal-manual-based values. Our setting is better justified, so this is not a gap. (I)
7. **Evaluation protocol.** Han reports values read from training epochs. We should keep a separate test run with held-out demand seeds and greedy policy. This is our current plan; Han is a counter-example to avoid. (I)
8. **State.** Han's S3 (pedestrian red duration per crosswalk) matches our "longest pedestrian wait / cycle cap", and S2/S4 match our stage one-hot and elapsed green. Our state already covers Han's non-grid features.
   - Han's argument for approaching-pedestrian *positions* ("demands … could not be determined in time") suggests adding a count of pedestrians walking toward each crosswalk within some radius. This is optional and was not ablated in Han. (I)
9. **Reward integration window.** Han integrates over ∆t = 20 s because 1 s is "too short to calculate accurately". Our 5 s integration of per-step counts follows the same idea (sum over the decision interval). (I)

---

## Paper 2: Cao, Sun, Zhang (Xingchen), Yang (2025). "Intelligent connected adaptive signal control considering pedestrians based on the EXP-DDQN algorithm." PLOS ONE 20(6): e0322945.

### 2.1 Setting and algorithm
- (P) The method is a DDQN with "MC-Greedy" exploration (Eq. 34), prioritized replay (Table 1 algorithm, p.16: p_t = |δ| + ϵ with importance weights w_t), an MLP, ReLU, Adam and MSE loss (Eqs. 29–33, pp.11–12).
- (P) The traffic mix is HDV (IDM) plus CAV (CACC/ACC). **50% of vehicles are CAVs** (p.14).
- (P) Network: Longhu, Zhengzhou autonomous-driving test zone, imported from OSM into SUMO (p.13). Fig 4 (p.14) shows **6 signalized intersections**. The main road is a dual six-lane road at 60 km/h (auxiliary lanes 40 km/h); the secondary road is a dual four-lane road at 40 km/h.
- (I) The paper does not say whether one agent controls all 6 signals or each has its own. The text mentions "global signal scheduling strategy" (p.20).

### 2.2 State (pp.3–7, Eqs. 1–14)
- (P) S_t = (S_t^(h), S_t^(c), S_t^(p), S_t^(l)) for HDV, CAV, pedestrian and light (Eq. 1).
  - HDV: (Q_t^h queue size, V_t^h speed distribution, X_t^h). X_t^h holds per-lane headway s, speed difference ∆v and start-up delay τ̂ (Eqs. 2, 5).
  - CAV: (Q_t^c queue length per lane, V_t^c mean speed per lane, X_t^c). X_t^c holds per-lane ∆x, ∆v and ∆a (Eqs. 6, 12).
  - Pedestrian: **S_t^(p) = {W_t, N_t, C_t}** = "pedestrian queuing/waiting information, arrival/demand information, and conflict/safety information" (Eq. 13, p.6–7). The exact variables are not specified.
  - Light: **S_l(t) = {φ(t), G_r(t), G_p(t)}** = current phase, remaining green duration, and duration of the pedestrian-exclusive phase (Eq. 14, p.7).
- (P) Normalization: "all input features were normalized using Z-score standardization … a weighting mechanism was applied to balance the contributions of macroscopic and microscopic indicators" (p.8). The weights are not given.
- (I) Most of the state (headways, accelerations) needs CAV connectivity and is not transferable to our detector-based setting. The transferable ideas are the pedestrian arrival/demand variable N_t and the remaining-green variable G_r.

### 2.3 Action (pp.7–8, Eqs. 15–17)
- (P) There are two action parts:
  - Green increments ∆G_t = [∆G_t,1 … ∆G_t,Ω] (Eq. 15), subject to **G_min ≤ G_cur + ∆G ≤ G_max** (Eq. 16). No G_min/G_max values are given in the text.
  - Next phase ψ_t ∈ {1..Ω, Ω_p}, where Ω_p is a pedestrian-exclusive phase (Eq. 17).
- (P) Phase-order rule (p.8): "For unsaturated traffic conditions, strict phase order may not be necessary … However, in saturated or oversaturated conditions, fixed phase order constraints must be considered. In such cases, ψt is further restricted to the index of the current phase ±1".
  - (I) This supports our fixed cyclic order for congested peak demand, but no source is cited for the rule.
- (P) Fig 5 (p.14), four-way intersection: Phase 1 is EW straight + right with 20 s green, 3 s yellow and 23 s red. Phase 2 is NS left + right with 20 s green and 3 s yellow. Cycle = 46 s. Pedestrian double-arrows run concurrently with the non-conflicting vehicle phase. **Yellow 3 s, no all-red.**
- (P) Fig 6 (p.15), three-way intersection: greens 53 / 12 / 20 s, each followed by 3 s yellow. Cycle = 97 s.
- (I) The text says each intersection has "2 vehicle phases and 2 pedestrian phases" (p.13), but Figs 5–6 show only concurrent pedestrian movements. The pedestrian-exclusive phase Ω_p is never shown in timing. This is internally inconsistent.

### 2.4 Reward (pp.8–10, Eqs. 18–28)
- (P) R_t = (R^(v), R^(p), R^(s), R^(c)), "a weighted combination" (Eq. 18, p.8). The components are:
  - **Vehicle.** R^(v) = −θ1 D_t^(h) − θ2 D_t^(c), the average delay per vehicle for HDV and CAV (Eqs. 21–23). D_t comes from an Akçelik-type analytical formula (Eqs. 19–20, ref [25] Akcelik 1981), not measured from simulation.
    - (I) Using an analytical delay inside a microsimulation is unusual and is not explained.
  - **Pedestrian.** **W_t^(p) = −η1·W_t − η2·Θ(W_t − W_th)** (Eq. 24). W_t is the average pedestrian waiting time and Θ is the Heaviside step, so the second term is an extra penalty once the average wait exceeds W_th. Reason (p.9): "pedestrian satisfaction decreases exponentially with waiting time, and queue lengths tend to accumulate non-linearly in high-flow scenarios". **No value for W_th, η1 or η2 is given.**
  - **Weighting reason** (p.9): "The waiting time of pedestrians is measured on an individual basis, while the waiting time of vehicles depends on the passenger capacity. Therefore, multiple optimization objectives are weighted and summed up [11]". Ref [11] is Zhang et al. 2024, Accid Anal Prev 199:107451.
    - (I) This is a person-based (occupancy) argument for unequal vehicle/pedestrian weights.
  - **Safety.** R^(s) = −(ξ1 C_t + ξ2 S_t^(c,s)). C_t is the number of conflicts with TTC below a threshold, and S = Σ 1/TTC_i (Eqs. 25–27). The TTC threshold is **not given**, and the paper does not say how TTC is computed in SUMO.
  - **Switching.** R^(c) = −δ Y_t, where Y_t is the number of phase switches or the excess over an allowed limit (Eq. 28). Reason (p.10): frequent switching "increase[s] vehicle start-up delays" and causes "'false green lights' or 'insufficient green duration,' which can tempt pedestrians to violate traffic rules".
- (P) Table 2 (p.17) "Reward Function Weights": Vehicle Throughput Efficiency 30%, Pedestrian Throughput Efficiency 20%, Safety 10%, Signal Stability 1000.
  - (I) **Table 2 looks misaligned by one row** in the target-network / reward / network block:
    - "Parameter Update Frequency 40%"
    - "Signal Stability 1000"
    - "Number of Hidden Layers 3*128"
    - "Number of Neurons per Layer 0.9"
  - (I) A plausible reading is target update = 1000 steps and weights 40/30/20/10 % for vehicle/pedestrian/safety/stability, but this cannot be confirmed. Do not cite exact weights from this table without that caveat.

### 2.5 Hyperparameters (Table 2, p.17, as printed)
- (P) LR 0.001; γ 0.9; ε 0.92 → 0.01 with "decay rate 20,000" using ε ← ε_min + (ε_max − ε_min)e^{−ρN} (Table 1); replay 100,000; batch 10; episodes 2,000; 128 time steps per episode; hidden "3*128".
- (P) Not reported: decision interval, episode duration in seconds, warm-up, seeds.
- (P) "the model showed significant convergence by the 150th episode" (p.15).

### 2.6 Demand and pedestrians
- (P) "The traffic volume distribution … was obtained by investigating the traffic flow at various nodes and comparing it with the inflow and outflow data of adjacent road segments. Based on Monte Carlo methods for random allocation modeling …" (p.14). "vehicles with a speed set to 0 were used to simulate the occurrence of emergency incidents" (pp.14–15).
- (P) **No numbers** are reported for vehicle volumes, pedestrian volumes, pedestrian speed, pedestrian generation or the SUMO pedestrian model.

### 2.7 Baselines, metrics, results
- (P) Baselines: Webster [26], DQN [27], DDQN (p.16).
- (P) Metrics (Table 3, p.20): pedestrian–vehicle conflict frequency (times), vehicle queue (veh), average delay (s), average pedestrian crossing wait (s). Results are shown as a 06:00–20:00 time series (Figs 8–11, pp.18–19), with the day split into AM 7–9, midday 12–14, PM 17–19 and off-peak (p.17).

  | Method | Conflicts | Queue (veh) | Delay (s) | Ped wait (s) |
  |---|---|---|---|---|
  | Webster | 745 | 5.97 | 10.21 | 21.58 |
  | DQN | 648 | 4.89 | 8.5 | 19.33 |
  | DDQN | 596 | 4.38 | 7.64 | 16.24 |
  | EXP-DDQN | 545 | 4.07 | 6.89 | 13.99 |

- (P) Claimed reductions for EXP-DDQN vs Webster, DQN and DDQN: conflicts −26.9 / −15.88 / −8.6 %, queue −31.83 / −16.77 / −7.08 %, delay −32.52 / −18.94 / −9.82 %, pedestrian wait −35.17 / −27.63 / −13.85 % (p.20). I checked: these percentages are computed exactly from Table 3.
- (I) Inconsistencies:
  - Table 3 is called "average daily results" (p.16) but the percentages are said to hold "during peak-demand periods" (p.20).
  - Peak windows are given as 7–9 / 17–19 (p.17) and as 6:30–8:30 / 16:00–19:00 (p.20).
  - Fig 10's axis says "queue(m)" while Table 3 says veh.
- (P) "Standard deviation and variance calculations indicate that EXP-DDQN and DDQN achieve more consistent performance" (p.20). **No SD values, seed counts or CIs are reported.**
- (I) Delays of 7–10 s mean the network is undersaturated, which is very different from our 170 s-cycle peak.
- (P) DDQN beats DQN on all four metrics (Table 3).
- (P) Stated limitation (p.20): "its performance may be limited in highly congested networks with extreme pedestrian flows". Future work is to add "advanced pedestrian behavior prediction models".

### 2.8 Implications for our project (Cao)
1. **Fixed phase order under saturation** (p.8). This gives some support for our keep/advance-in-fixed-order action at a congested peak intersection. The rule is uncited, so pair it with the Korean signal manual / observed plan as the primary reason. (I)
2. **Reward weighting.** Cao's reason, "waiting time of vehicles depends on the passenger capacity" (p.9, ref [11]), argues against counting one car = one pedestrian.
   - Our 1:1 count weight (after Cabrejas-Egea eq. 8) conflicts with this person-based view.
   - Option: weight vehicles by an average-occupancy factor from a Korean source, and keep 1:1 as a sensitivity case. (I)
3. **Long-wait pedestrian threshold.** Cao adds −η2·Θ(W_t − W_th) (Eq. 24). This is a second paper with a nonlinear long-wait term. No value is given, so it cannot be a numeric source. (I)
4. **Safety metric.** Cao's pedestrian–vehicle conflict count (TTC-based) is a metric we lack. Our right-turn-on-red-with-yield and permissive right turns create crosswalk conflicts, so a conflict count (TTC or PET, or SUMO yield/brake events at crossings) would show whether RL timing affects safety.
   - We must check what SUMO's SSM device supports for pedestrians before promising TTC. (I)
5. **Report by time period / demand level.** Cao splits the day into AM, midday, PM and off-peak. We already have AM / PM / night. Report every metric per period, not pooled. (I)
6. **Webster baseline.** Cao uses Webster like Han. Same recommendation as Han #3.
7. **Do not cite Cao for hyperparameters or weights** (Table 2 misalignment) or for effect sizes (no seeds, no SD). Cite it only for design ideas. (I)
8. **Switching penalty.** Cao includes −δY_t. Our hard minimum green already prevents rapid switching. A switching penalty is optional, and our "switches" metric already monitors switching. (I)

---

## Paper 3: Polyantseva, Gorodnichev, Kulagin (2026). "Adaptive traffic signal control based on reinforcement learning with consideration of vehicle and pedestrian flows." T-Comm 20(5): 57–66.

### 3.1 Setting and algorithm
- (P) Plain DQN with a target network, replay buffer and Huber loss on one SUMO intersection, controlled through TraCI (§§2–4, pp.59–61). The authors state their contribution is the reward: "The main contribution of this paper lies not in the application of DQN … but in the construction of a learning scheme with a multi-component adaptive reward function" (Introduction, p.58).

### 3.2 State (§2, pp.59–60)
- (P) **s_t = {n1, n2, …, n12, p, φ}**, 14 dimensions. n_i is the number of vehicles in lane i (12 lanes), p is "the number of pedestrians in the crossing zone" (one scalar for the whole intersection), and φ is the current phase.
- (P) n_i and p are normalized. Reason (p.60): "With different scales of input features, the network may overestimate some state components and largely ignore others".
- (P) Detection range, elapsed green and pedestrian waiting time are not in the state.

### 3.3 Action (§2, p.60)
- (P) **A = {a0, a1}**, keep the current phase or switch to the next phase. **This is the same action design as ours.** Reason: "This discrete set of actions was chosen deliberately. It simplifies control and makes the problem suitable for DQN, while still preserving the core control logic".
- (P) Minimum phase duration: "If a phase is active for less than the specified time, the switching action is blocked or considered undesirable" (p.60). **Minimum phase = 10 s** (Table 2, p.61).
- (P) The phase diagram has "Two main phases: movement in one direction and switching to the next phase" (Table 2).
- (P) Yellow, all-red and pedestrian clearance are not reported.

### 3.4 Reward (§2, p.60; decoded from Symbol-font glyphs)
- (P) **R_t = −α·W_c − β·W_p + η·Q + δ·P_prio − λ·S_switch**:
  - W_c = total vehicle waiting time
  - W_p = total pedestrian waiting time
  - Q = "the number of objects that passed the intersection per simulation step"
  - P_prio = pedestrian priority coefficient
  - S_switch = phase-switching penalty
- (P) P_prio = 1 if p < p_th, and k if p ≥ p_th, with k > 1.
- (P) β_t = β if p < p_th, and β·k_β if p ≥ p_th, with k_β > 1: "If the number of pedestrians exceeds the threshold, the weight of the pedestrian delay increases".
- (P) Reason for the adaptive weight (p.60): "This scheme avoids giving excessive priority to the pedestrian phase when the number of people is small, but increases its influence when the wait at the crossing becomes noticeable. It's a simple mechanism, but it makes the control less car-centric."
- (P) Reason for the switching penalty (p.63): "Without such a restriction, the agent might choose excessively frequent signal changes … it creates instability, increases time losses during transition phases, and can degrade safety."
- (P) **No values are given for α, β, η, δ, λ, p_th, k or k_β.**
- (I) As written, +δ·P_prio is a *positive* bonus that grows when pedestrians pile up (k > 1). Taken literally, it rewards pedestrian accumulation. The intended effect only holds through β_t, so the formula is either mis-signed or P_prio is meant as a multiplier. This is not reproducible as written.

### 3.5 Training and environment (Tables 2–3, p.62)
- (P) Simulation step 1 s; **episode = 1,000 simulation steps** (about 1,000 s); **100 training episodes**; **5 experiment repetitions**; load scenarios Low / Medium / High. Each of the 4 directions has 3 lanes (12 lanes). There are signalized pedestrian crossings.
- (P) Routes were generated with "standard SUMO tools", and vehicles include "cars, buses, trucks, and pedestrians" (p.62).
- (P) Agent: input 14; 2 actions; 2 × 64 ReLU; Adam with LR 0.001; γ 0.95; replay 10,000; batch 32; minimum buffer 1,000 before training; Huber loss; ε from 1.0 to a minimum of 0.01 with "rate of decrease 0.005", decreased at episode end (step 11, p.61); target update every 10 episodes.
- (I) With 100 episodes and a 0.005 decrease per episode, ε only falls to about 0.5 (linear) or about 0.61 (multiplicative). It never reaches 0.01, so either the schedule or the units are misreported.
- (P) Not reported: warm-up, pedestrian volume, walking speed, pedestrian generation, demand numbers for each load level, yellow, all-red.
- (P) The baseline is fixed-time only: "The comparison was conducted using the same network topology, the same traffic routes, and the same simulation duration" (p.61).

### 3.6 Metrics and results (pp.62–63)
- (P) Metrics: average vehicle waiting time, average pedestrian waiting time, total vehicle queue length (m), throughput (veh/min). Reasons (p.62): pedestrian waiting time "indicates whether gains are achieved at the expense of poor conditions for pedestrians"; queue length "reflects the accumulation of congestion".
- (P) Table 4 (mean ± SD across runs):

  | Metric | Fixed | DQN |
  |---|---|---|
  | Pedestrian wait (steps) | 45.0 ± 2.1 | 25.0 ± 1.6 |
  | Vehicle wait (steps) | 60.0 ± 2.8 | 42.0 ± 2.0 |
  | Queue (m) | 180 ± 7.4 | 120 ± 5.6 |
  | Throughput (veh/min) | 50 ± 1.9 | 65 ± 2.3 |

- (P) Table 5 (p.62), by load. Rows are printed as "DQN" vs "Fix":

  | Load | Method | Ped wait | Veh wait | Queue (m) | Throughput (veh/min) |
  |---|---|---|---|---|---|
  | Low | DQN | 31 ± 1.5 | 39 ± 2.0 | 96 ± 4.8 | 38 ± 1.4 |
  | Low | Fix | 20 ± 1.2 | 30 ± 1.7 | 72 ± 3.9 | 44 ± 1.6 |
  | Medium | DQN | 45 | 60 | 180 | 50 |
  | Medium | Fix | 25 | 42 | 120 | 65 |
  | High | DQN | 62 ± 3.4 | 84 ± 4.6 | 255 ± 11.2 | 56 ± 2.4 |
  | High | Fix | 38 ± 2.7 | 61 ± 3.5 | 178 ± 8.9 | 72 ± 2.8 |

- (I) **Table 5's labels appear swapped.** The "Medium DQN" row equals Table 4's *Fixed* values and "Medium Fix" equals Table 4's *Adaptive* values. Read literally, fixed-time beats DQN at every load, which contradicts the text ("the adaptive scheme maintains control"). Treat Table 5 as unreliable.
- (P) Self-assessment (p.63): "The obtained values should be considered the result of an initial simulation test … For a more rigorous evaluation, it is necessary to expand the experiment: add several load scenarios, compare the method not only with a fixed cycle but also with other adaptive or RL-based algorithms, and also report the spread of results across independent runs."
- (P) Why spread is reported (p.63): the final policy "may depend on the initial network initialization, the order of observations, and random actions during the exploration phase".
- (P) Limitations (p.64): one intersection only, and noise-free inputs ("In a real environment … detection errors, omissions, false alarms, and transmission delays"). The method "needs to be further tested under noisy observation conditions."

### 3.7 Implications for our project (Polyantseva)
1. **Closest action design to ours** (keep/switch + minimum phase, p.60). It can be cited as precedent for a binary keep/advance DQN with pedestrians, and its stated reason ("suitable for DQN while preserving core control logic") can go in our decision log. Their 10 s minimum is shorter than ours. Our pedestrian-timing-based 30–35 s minimum is better grounded (signal manual) and should be kept. (I)
2. **Density-triggered pedestrian weight** (β·k_β when p ≥ p_th). This is a third design that strengthens the pedestrian term nonlinearly, like Han's 70 s hinge and Cao's Heaviside. Our reward is linear only. No numeric values are given, so it is a design precedent, not a parameter source. (I)
3. **Reward uses total waiting time** (W_c, W_p), as in Han (pedestrian waiting time) and Cao (delay).
   - Our reward sums per-step counts over 5 s. If counted every 1 s sim step, that equals vehicle-seconds and pedestrian-seconds halted in the interval, i.e. the increment of accumulated waiting time. (I)
   - This could reconcile the 2026-12-02 log ("reward = delay") with the current "queue" reward: halted-count summed per second is stopped delay accrued.
   - Verify the sampling step in the code and record the equivalence in the decision log. (I)
4. **Seeds and spread.** Polyantseva uses 5 repetitions with mean ± SD and argues for spread. We use 3 training seeds × 3 demand seeds with 95% CI. Going to 5 training seeds would match this paper and would be safer for a 3-algorithm comparison. (I)
5. **Training budget.** Their budget is 100 episodes × 1,000 s ≈ 100k agent steps of 1 s. Ours is 48 × 3,600 s / 5 s ≈ 34.6k decisions per seed. Han used 300 episodes and Cao 2,000 × 128 steps.
   - Our budget is the smallest. Before comparing DQN/DDQN/Dueling, show learning-curve plateaus on a held-out evaluation, or raise the episode count. (I)
6. **Low / medium / high load breakdown.** Their claim is that RL gains are larger at medium/high load (p.63). We already have AM / PM / night. Keep per-scenario reporting. (I)
7. **Noisy detection** (limitation, p.64). Our state uses idealized detector zones. A robustness test with detector noise or dropout would answer the limitation that this paper and others raise. It is optional for a term project. (I)
8. **Vehicle mix.** They include buses and trucks (p.62). If our demand has passenger cars only, that is a realism gap for a Seoul arterial near a station with heavy bus traffic. Check the route file. (I)

---

## Cross-paper section: What our 어린이대공원역 setup is missing or should change

Our setup is checked against PROJECT_BRIEF.md "Current setup (as implemented, 2026-12-05)". Each item has its evidence location.

### A. Things the three papers share and we lack

1. **A nonlinear long-wait pedestrian term (in reward or as an evaluated threshold metric).**
   - Evidence:
     - Han Eq. 7: max(R − 70 s, 0), from refs 28–29, p.7.
     - Cao Eq. 24: −η2·Θ(W − W_th), p.9.
     - Polyantseva p.60: β·k_β when p ≥ p_th.
   - Ours: the reward is linear in waiting-pedestrian count. The longest pedestrian wait is in the state only.
   - Caveat (I): with a 170 s observed cycle, many pedestrians wait more than 70 s under any controller that respects the observed splits. If we adopt a threshold it must come from a Korean source (signal manual or pedestrian-tolerance study) and be tested for whether it is always active.
   - Our "% pedestrians waiting > 60 s" metric needs a cited threshold. Han's 70 s is cited; 60 s currently is not.
2. **A vehicle-only RL ablation.**
   - Evidence: Han Tables 3 and 5, where Dueling DQN without a pedestrian factor is the baseline, p.11 and p.14. This is how the pedestrian term's effect is shown.
   - Ours: not planned. (I) Add one vehicle-only reward run for the best variant.
3. **A Webster (optimized fixed-time) baseline.**
   - Evidence: Han pp.10–14 and Cao Table 3, p.20.
   - Ours: observed fixed-time + actuated only. (I) Webster on our calibrated demand separates "RL beats a badly tuned plan" from "RL beats a good plan".
4. **A pedestrian–vehicle conflict or safety metric.**
   - Evidence: Cao Eqs. 25–27 and Table 3 (TTC-based conflict count).
   - Ours: only collisions and teleports. Right-turn-on-red-with-yield crosses active crosswalks.
   - (I) Add a conflict proxy, for example SUMO SSM if it supports pedestrians (to verify), or a TraCI count of vehicles braking or yielding at crossings.

### B. Demand and environment gaps

5. **Turning ratios.**
   - Evidence: Han Table 4, p.12. Counted left shares are 16–39% and right shares 12–34%, varying by approach.
   - Ours: uniform 75/15/10 for all approaches, assumed.
   - (I) This is the single most contestable input. Try a site count, C-ITS movement data, or a sensitivity run (e.g. ±10 points left share).
6. **Pedestrian volume.**
   - Evidence: Han Table 4 counts 544–1,768 ped/h per approach (urban PM peak, field count). Cao and Polyantseva give none.
   - Ours: 480 ped/h total, assumed.
   - (I) Under our 1:1 reward, pedestrian volume sets how much the agent cares about pedestrians, so it needs a source (field count or official floating-population data) or a sensitivity range (e.g. 480 / 1,500 / 3,000 ped/h).
7. **Pedestrian behaviour parameters.**
   - None of the three papers reports pedestrian walking speed, generation process, SUMO pedestrian model or jaywalking. (P) Han §4, Cao pp.13–15, Polyantseva p.61.
   - (I) Our pedestrian settings must come from the Korean manual / FHWA STM (walking speed) and SUMO documentation, not from these papers. The papers cannot fill this gap.
8. **Vehicle mix.**
   - Evidence: Polyantseva p.62 includes buses and trucks. Han reports pcu.
   - (I) Check whether our demand is passenger cars only. If so, add a bus/heavy share or convert counts to pcu.
9. **Saturation and calibration.**
   - Han's actual site is oversaturated (delay about 98 s, throughput 1,190 < demand; Fig 9, Table 5). Cao's is undersaturated (delay 7–10 s; Table 3).
   - Neither paper validates its simulation against field speeds. Han expands one 15-min count ×4 (p.12).
   - (I) Our TOPIS-speed calibration with held-out days is stronger than any of the three. Keep it and state it as a strength.

### C. Controller and training settings

10. **Action design.**
    - Ours (keep/advance in fixed order) matches Polyantseva {a0, a1} (p.60). It is supported for saturated conditions by Cao ("fixed phase order constraints must be considered", p.8).
    - Han's acyclic 4-phase every 1 s (p.6) is less realistic for a Korean split-phase signal. (I) Keep ours.
11. **Minimum green, yellow, all-red.**
    - Papers: minimum green 10 s (Han soft penalty, ref [30]; Polyantseva hard constraint); yellow 3 s (Han p.6; Cao Fig 5); no all-red anywhere; no pedestrian clearance.
    - (I) Ours is better grounded: minimum green = pedestrian lead + walk + flash (30–35 s), yellow 4 s, 1 s all-red after W. Keep. These papers are not evidence for shorter minimums, because they ignore pedestrian clearance.
12. **Switching penalty.**
    - Cao Eq. 28 and Polyantseva use one; reasons are on p.10 and p.63.
    - (I) Our hard pedestrian-based minimum green already caps switching. A penalty is optional, and our "switches" metric already monitors it.
13. **Reward unit (queue vs delay).**
    - All three papers use waiting time or delay (Han Eq. 5 pedestrian waiting sum; Cao Eqs. 21–24 delay and average wait; Polyantseva W_c, W_p totals). None uses a pure snapshot queue.
    - (I) Our "sum over 5 s of halting counts" is equivalent to accrued stopped-time if sampled each 1 s step. Verify in code and record this. It resolves most of the conflict with the 2026-12-02 "reward = delay" log entry.
    - Consistency point: the brief says the reward counts come from the whole link while the state comes from detector zones. None of these papers addresses that mismatch; Polyantseva notes the state/reward link only in general terms (p.58: "If the state reflects one aspect of the traffic flow, while the reward optimizes another, learning becomes less robust").
14. **Vehicle vs pedestrian weight.**
    - Han uses 1:1:1:1 across different units with no reason (Eq. 9). Polyantseva's coefficients are unspecified. Cao argues for person-based weighting by vehicle occupancy (p.9, ref [11]).
    - (I) Our 1:1 count weight is defensible as a "per agent" choice (Cabrejas-Egea). Add an occupancy-weighted sensitivity run, or cite Cao [11] when explaining why 1:1 was kept.
15. **Training budget and convergence.**
    - Papers: Han 300 episodes, converging around 150–200 (pp.11–13). Cao 2,000 × 128 steps, converging around episode 150 (p.15). Polyantseva 100 × 1,000 s steps (Table 2).
    - (I) Our 48 episodes (about 34.6k decisions per seed) is the smallest. Show a greedy held-out evaluation curve before declaring convergence.
16. **Warm-up and episode length.**
    - Han and Cao report no warm-up. Polyantseva reports none; its episode is 1,000 s.
    - (I) Our 300 s warm-up + 1 h episode is more rigorous than all three. Check that 300 s fills the 1,194 m north link at peak, i.e. that queues are stationary.

### D. Evaluation and reporting

17. **Separate test runs, seeds and spread.**
    - Han reports training-epoch averages (p.11). Cao mentions SD but reports none (p.20). Only Polyantseva reports mean ± SD over 5 runs (Tables 4–5) and argues for spread (p.63).
    - (I) Keep our plan (held-out demand seeds, greedy policy, mean ± 95% CI) and consider 5 training seeds.
18. **Primary metric.**
    - Papers lead with pedestrian waiting time (Han Tables 3, 5) or report several co-equal metrics (Cao Table 3; Polyantseva Table 4). None pre-registers a primary metric.
    - (I) Our pre-set primary metric (e.g. mean person delay or vehicle delay) is a methodological improvement. Pedestrian mean wait and P95 wait are the secondary metrics every pedestrian paper reports.
    - Han's "number of waiting pedestrians" is cheap to add.
19. **Reliability flags for citing these papers.**
    - Han's results are training-curve values, and vehicle baselines are missing (p.13).
    - Cao's Table 2 appears misaligned, its period definitions are inconsistent, and it has no seeds.
    - Polyantseva's Table 5 labels appear swapped, its reward has a sign issue, and its coefficients are unreported.
    - (I) Cite these papers for design ideas and stated reasons, not for numeric parameters or effect sizes. The exception is Han's R_max = 70 s and G_min = 10 s, which are traced to cited sources.

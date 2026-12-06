# Speed-based demand calibration: notes on two papers

Reader notes for the 어린이대공원역 (C-ITS 1672) DQN project. Full texts read with `pdftotext -layout` (plus a non-layout pass for the two-column Vishnoi paper, and page renders of the figures). Labels: **(P)** = the paper states it, **(I)** = my inference. Page numbers: Guist = proceedings pages 63–83 (PDF page = proc. page − 62); Vishnoi = pages 1–4.

Our current procedure, used for comparison (from the brief and `documents/03_research-log/어린이대공원역_시간대별_유입량_재보정_2026-10/분석.md`, `.../어린이대공원역_서측_상류신호_재보정_2026-10/분석.md`):
- Grid search over 4 approach volumes (20 veh/h grid, 80 veh/h to the old value). Objective: the mean squared error between the 8-day calibration-mean TOPIS speed and the seed-mean SUMO speed, over the approaches we try to identify. West AM and night are left out of the ranking. Candidates with collisions or unfinished vehicles are excluded.
- SUMO speed = Σ distance (insertion → stop line) / Σ travel time × 3.6, for vehicles entering in the hour after a 300 s warm-up. Vehicles are tracked up to 2,400 s more.
- Validation: 5 held-out October weekdays (and 21 November weekdays for the west-signal refit). We report MAE, the signed difference and the seed min–max range. No acceptance threshold was set in advance (refit doc §3: "프로젝트에 사전 허용 오차가 정해져 있지 않아").
- Note (I): the brief quotes validation MAE 3.9 / 2.7 / 4.8 km/h. Those numbers come from the October refit, before the west upstream-signal model. The west refit doc reports 4-approach MAE 1.90 (AM) and 2.10 (night) on the October hold-out days, and 2.13 / 2.02 on the November days. Check which configuration the RL experiment actually uses.

---

## Paper 1 — Guist, Freymann, Lipinski, Reichsöllner, Sonntag (2026)

"A Dynamic Traffic Calibration Framework for SUMO Based on Historical Real-World Speed Data", SUMO User Conference 2026, SUMO Conf. Proc. 7, pp. 63–83, doi:10.52825/scp.v7i.3321. Code: github.com/keim-hs-esslingen/dynamicTrafficManagement [16].

### 1.1 Problem and what is calibrated
- (P) Input is only aggregated average speeds from TomTom Vector Flow Tiles. No OD matrix, turn counts or trajectories (Abstract; §1 p.64). "It relies exclusively on aggregated real-world speed data which change over daytime and does not model flows, densities or demands" (§1 p.64).
- (P) The final method calibrates the **traffic state (lane speeds), not demand**. Demand is a fixed random base demand from `randomTrips.py` + `duarouter` (§3.4 p.69). SUMO calibrators placed mid-lane act as **variable speed signs** that impose a time-dependent maximum speed per lane (§3.5 p.70; §5.1 p.72).
- (P) Stated objective: "to reproduce observed speeds rather than to capture demand–supply feedback such as congestion-induced re-routing" (§1 p.64).
- (P) Not calibrated: OD, departure times, driver or car-following parameters, signal plans. None of these are mentioned as calibrated.

### 1.2 How speed is mapped to demand (two approaches compared, §5)
- (P) **Speed-based** (§5.1 p.72): calibrator flow elements carry only a `speed` attribute; "all vehicles traversing this lane are limited to this max speed". No vehicles are added and no routeProbe is needed. Limitation stated: "it does not explicitly model the relationship between traffic generation and speed and therefore bypasses fundamental traffic flow mechanisms" (p.72).
- (P) **Flow-based (exploratory)** (§5.2 p.72–73): calibrators inject vehicles at a target flow. The flow comes from a postulated linear speed-deficit → flow mapping (Eq. 2 / Eq. 6):
  `q_l = q_0 + α · (v_l^free − v_l^obs)` [veh/h], where v_free = the speed limit from the network. q_0 and α are global (the same for all lanes).
  - Reasons given (p.72–73): (1) fundamental diagrams are roughly linear in the free-flow regime ("first-order approximation"); (2) nonlinear mappings "would add parameters that cannot be empirically identified"; (3) one global α because "lane-dependent parameters would increase flexibility but risk overfitting".
  - Injected vehicles take routes from routeProbe-recorded route distributions so that turning behaviour stays consistent with the base demand (p.73).
  - Optimizer: **none**. They do a manual one-dimensional sweep of α ∈ {10, 20, 30, 50, 100, 150} with q_0 = 10 fixed, and calibrator period = 50 s (§5.4.3 p.75).

### 1.3 Non-uniqueness and congested vs free-flow branch
- (P) They state it explicitly: "the system is under-determined: for a given observed lane speed v_l^obs, infinitely many combinations of flow and density may satisfy the fundamental relation … the traffic generation cannot be uniquely inferred from speed observations alone" (§5.2 p.72).
- (P) "The linear relationship represents a first-order approximation in the free-flow regime, while **the congested regime is not explicitly modeled** due to the lack of density or flow data" (§5.2 p.73).
- (P) Evidence from the α sweep (Table 3 p.76): MAE first falls (24.30 → 13.64 km/h at α = 50), then rises (17.61 at 100, 21.01 at 150). The Bias **changes sign** from +4.18 to −4.25 between α = 50 and 100. Their reading: "overly aggressive demand adjustments destabilize the traffic state … demonstrating the nonlinear response of the network to linear demand scaling" (p.76). In §5.5 (p.76–77): "Multiple traffic states may exhibit similar speeds but differ in density and flow."
- (P) How they "resolved" it: they **abandon demand recovery** and use speed enforcement, which they explicitly call "an upper bound on achievable calibration accuracy rather than … a demand-recovery method" (§5.5 p.77) and "a state calibration approach" (§7 p.79).
- (I) The sign flip of Bias between α = 50 and α = 100 is the network crossing from the under-saturated branch to the over-saturated branch. This is the same phenomenon as in our grid search, where the old candidates (4,620 / 5,220 / 3,840 veh/h) gave 2.6–5 km/h speeds and the refit moved them back.

### 1.4 Time resolution
- (P) TomTom data at 5–15 min resolution depending on rush hour: 67 timestamps over 15 h. Full-hour timestamps are missing because of a collection issue, and the authors say this has "no impact on the results" (§6 item 1 p.77).
- (P) Calibrator target speeds change at each timestamp (example XML with 300 s intervals, §3.5 p.70). The flow-based calibrator period is 50 s (p.75). An error time series is computed at 60 s intervals (§6 item 6 p.78).

### 1.5 Warm-up
- (P) "An initial warm-up phase of **400 seconds** was excluded from the evaluation to eliminate transient initialization effects and ensure steady-state traffic conditions" (§5.3.1 p.73). They give no derivation of the 400 s value.
- (P) Simulated lane speed = "time-weighted average over all simulation steps in which at least one vehicle was present on the respective lane" (§5.3.1 p.73).

### 1.6 Error metrics and acceptance thresholds
- (P) MAE is the **primary** metric (Eq. 3), plus RMSE (Eq. 4) and **Bias = mean signed error** (Eq. 5). All are computed over calibrated lanes only, in km/h (§5.3.2 p.74).
  - `MAE = (1/N) Σ_l |v_l^sim − v_l^obs|`, `RMSE = sqrt((1/N) Σ_l (v_l^sim − v_l^obs)^2)`, `Bias = (1/N) Σ_l (v_l^sim − v_l^obs)`.
  - Reasons (p.74): MAE is "directly interpretable … in physical units"; RMSE "penalizes larger deviations … sensitive to pronounced local mismatches, such as congestion near junctions or spillback"; Bias "captures systematic over- or underestimation".
- (P) **No acceptance threshold** is stated anywhere. GEH, MAPE and counts are not used.

### 1.7 Validation protocol
- (P) **No held-out days or links.** Calibration and evaluation use the same single day (Tue 27 Jan 2026, chosen as "a representative day with typical traffic conditions", §6 p.77) and the same 147 calibrated lanes. Uncalibrated lanes "were excluded from the error analysis, as no direct target values were defined" (§5.3.1 p.73–74).
- (I) Because speed caps are imposed directly, the in-sample MAE is close to circular. In Table 2 (p.75), MAE = 1.97 and Bias = −1.97, which implies that **every** lane's simulated speed ≤ target: a cap can only lower speeds. It cannot show whether the model generalises.

### 1.8 Data besides speed
- (P) None. No counts, no signal plans, no OD. The network comes from OSMWebWizard (§3.2 p.68; §4 p.71). The source of the signal programs is not stated (I: probably OSM/netconvert defaults). No network verification step: "This work does not introduce a dedicated verification or correction step for the generated SUMO network" (§4 p.71).
- (P) Future work lists counts/densities: "using other aggregated data sources, such as vehicle densities or the number of vehicles per hour, could … allow flow-based calibration based on observed traffic volumes" (§8 p.79).

### 1.9 SUMO settings
- (P) Step length 1 s. Horizon 54,000 s (05:00–20:00 UTC) (§6 p.77). Esslingen network: 15,379 lanes / 14,383 edges (§4 p.71). Of 295 relevant lanes, 50% were removed "to improve computational efficiency" → 147 calibrated lanes (§6 item 3 p.77).
- (P) randomTrips: passenger cars only, min trip length 100 m, random routing factor 2, fringe factor 100, period 1, fixed seed (§6 item 4 p.77). TomTom zoom level Z = 13 (§3.1 p.67). Speed mapping: lane-level nearest-segment matching with PostGIS buffer/intersect/distance (§3.3 p.68).
- (P) Car-following model, its parameters, teleport settings, number of replications or seeds: **not stated**. Only one fixed seed is mentioned.

### 1.10 Reported accuracy
| Source | Case | MAE | RMSE | Bias (km/h) |
|---|---|---|---|---|
| Table 2 p.75 | no calibration | 18.99 | 22.68 | +13.75 |
| Table 2 p.75 | speed-based | 1.97 | 4.25 | −1.97 |
| Table 2 p.75 | speed-based + 2 km/h offset | 2.24 | 3.15 | +0.25 |
| Table 3 p.76 | flow-based, best α = 50 | 13.64 | 17.87 | +4.18 |
| Table 4 p.79 | baseline (full 15 h scenario) | 16.36 | 19.20 | +6.50 |
| Table 4 p.79 | DTC speed-based (full 15 h scenario) | 3.21 | 5.46 | +1.42 |

- (P) The −1.97 bias is attributed to "aggregation effects, junction interactions, and the fact that target speeds are assigned at vehicle insertion" (p.75). The +2 km/h offset "mainly redistributes the error structure rather than fundamentally improving predictive performance" (p.75).
- (P) Fig. 5 (p.78): without calibration, the simulated mean speed starts near 50 km/h and drifts down to about 27 km/h, against a target of about 30–35 km/h. With calibration it tracks 24–36 km/h targets, but sits about 2 km/h low around 35,000–42,000 s.
- (I) Internal inconsistency: the uncalibrated baseline MAE is 18.99 in Table 2 but "MAE = 25.09 km/h" in the §5.4.3 text (p.76) and 16.36 in Table 4. The Table 2 / Table 4 difference may come from different runs (§5 vs §6), but 25.09 does not match either. The bias sign also differs between Table 2 (−1.97) and Table 4 (+1.42) with no explanation.

### 1.11 Stated limitations / future work
- (P) "Calibration based solely on speed data … does not guarantee a physically consistent reconstruction of traffic demand or microscopic behavior" (§7 p.79). The speed-based result holds "given that the number of the simulated vehicles is set constant by a randomized base traffic generation" (§8 p.79).
- (P) Future work: more accurate road widths (OSM often inaccurate), overlap-weighted speed assignment of TomTom segments to lanes, and adding density/flow data (§8 p.79).

### 1.12 Implications for our project
1. **Do not adopt speed-enforcing calibrators.** (I) For an RL signal-control study, a speed cap overwrites the delay the controller is supposed to change. Guist calls it "state calibration", not demand recovery (§5.5, §7). Our demand-based grid search is closer to their (failed) flow-based branch, which is the right family for us. We just have to state that the result is a non-unique, conditional estimate.
2. **Speed alone is under-determined** (§5.2, §5.5). Our refit doc already says "속도만으로 실제 대수를 유일하게 정할 수는 없다" (§5 item 4). Keep this caveat and back it with an identifiability check (see final section).
3. **Report Bias and RMSE in addition to MAE** (Eqs. 3–5). We report MAE and a signed difference; add RMSE and per-approach Bias with seed spread.
4. **Warm-up**: Guist uses 400 s; we use 300 s. Neither number is derived. See the final section for a site-specific check.
5. Guist has **no temporal or spatial hold-out**. Our day-split (8 calibration / 5 validation weekdays, plus November) is already stronger than this paper.

---

## Paper 2 — Vishnoi, Shetty, Tsogsuren, Arora, Osorio (2023)

"On the Use of Abundant Road Speed Data for Travel Demand Calibration of Urban Traffic Simulators", ACM SIGSPATIAL '23 (short paper, 4 pp.), doi:10.1145/3589132.3625566. Google Research.

### 2.1 Problem and what is calibrated
- (P) Offline calibration of **hourly OD demands** for a subset of OD pairs, so that simulated **segment space-mean speeds** match ground-truth (GT) speeds (§2 p.2). Feature vector x = hourly OD demands.
- (P) Exogenous (not calibrated) parameters u_2: "segment attributes, car-following parameters, network topology, and route-choice probabilities" (§2 p.2). Route choice is exogenous. The assignment matrix A is fixed: "we assume that the route choices are exogenous and independent of the actual flow of traffic" (§2 p.3).

### 2.2 Objective function
- (P) Eq. (1)–(2) (p.2): `min_x f(x) = (1/|I|) Σ_{i∈I} w_i (v_i^GT − E[v_i(x, u_1; u_2)])^2`, s.t. `0 ≤ x ≤ x_U`. This is a weighted MSE of segment space-mean speed with bound constraints.
- (P) **Segment weight that targets the non-uniqueness problem** (p.2): `w_i = min( v_i^GT / v_i^max , 1 − v_i^GT / v_i^max )`, where v_i^max = speed limit.
  - Reason, verbatim: "we put a lower weight on segments for which the GT speeds are either very close to the speed limit or are very close to 0 m/s. This is because traffic in these regimes is known to have a **many-to-one relationship between counts and speeds** (and hence demands and speeds) [4] which makes them less valuable than other segments which have a unique relationship between demands and speeds and thus drive the solver to a unique solution."
  - (I) w peaks at 0.5 when v/v_max = 0.5, and falls linearly to 0 at both free flow and standstill. It is a soft down-weighting of the two flat ends of the demand→speed curve: free-flow plateau and jam plateau.
- (P) "Unlike [7], here we do not consider a regularization term in the formulation" (p.2). In other words, they add no prior-OD term to resolve non-uniqueness.

### 2.3 Optimizer: physics-informed metamodel SO
- (P) Iterative simulation-based optimization. At each epoch k, a metamodel is fitted to all simulations so far, then a differentiable problem is solved with a gradient-based solver, and the solution is simulated (§2 p.2–3). Benchmark: SPSA [9].
- (P) Metamodel Eqs. (3)–(8) (p.3):
  - `m_k(x; β_k) = β_{k,0} f_A(x) + φ(x; β_k)`
  - `f_A(x) = (1/|I|) Σ w_i (v_i^GT − v_i^a)^2`
  - `φ(x; β_k) = β_{k,1} + Σ_z β_{k,z+1} x_z` (linear correction term)
  - **Urban-segment fundamental diagram** from Li, Arora & Osorio 2022 [4], "On the fundamental diagram of signal controlled urban roads":
    `v_i^a = v_i^min + (v_i^max − v_i^min) · (1 − (q_i / q_i^max)^{α_i1})^{α_i2}`
  - `q = A x` (segment demand = assignment matrix × OD demand), `0 ≤ x ≤ x_U`.
- (P) FD parameters: v_max, v_min and q_max are "fixed for each segment and set based on observed GT data". α_1 and α_2 are "either fitted based on simulated traffic data for the network or assigned according to observed values from the literature [4]" (p.3). Values are not reported.
- (I) Eq. (6) relates speed to segment **demand**, not to measured flow. It is monotone decreasing up to q_max, so in the interior there is a single speed for each demand. The non-uniqueness sits at the two flat ends: speed ≈ v_max for small q, and speed ≈ v_min once q ≥ q_max. q_max acts as a **capacity bound**. This is the formal version of our "two branches" problem for a signalised link.

### 2.4 Time resolution, warm-up, SUMO settings
- (P) Hourly OD demand (x = "vector of hourly OD demands", p.2).
- (P) Warm-up, step length, car-following model, teleport settings, signal plans: **not stated**. The Salt Lake City SUMO network has 15,254 segments, 2,282 major arterial segments "on which traffic is observed", 2,818 intersections (94 signalised), 62 OD pairs × 3 routes = 186 routes (§3 p.3).

### 2.5 Ground truth, error metric, acceptance
- (P) **Synthetic GT**: "GT field data is obtained from 10 simulation runs using the GT OD demands" (§3 p.3). The initial demand is uniformly random ("no historical data is available about the GT demands").
- (P) Metric: **nRMSE** (definition deferred to [1], Arora et al. 2021; not reproduced in this paper). Primary = in-sample nRMSE in speeds, "directly related to the metric minimized". Secondary = out-of-sample nRMSE in speeds, and in-sample and out-of-sample nRMSE in **counts** (p.4).
- (P) Acceptance: no numeric threshold. Count nRMSE "for the 331-segment case is large compared to acceptable levels observed in past work [10], but it reduces to closer to acceptable levels with more segments" (p.4). The level from [10] is not quoted.
- (P) Protocol: 5 algorithm runs per segment set. Each run terminates "once a total of 250 ODs have been simulated" (I: probably a budget of 250 simulated OD vectors, i.e. simulation evaluations; the wording is ambiguous). Final nRMSE is averaged over 5 simulation replications (p.3).

### 2.6 Validation protocol
- (P) **Spatial hold-out** by congestion level (p.3). Calibrate on 331 segments (GT v/v_limit ≤ 0.8), 456 (≤ 0.9) or all 2,282 (≤ 1.0), and evaluate on the rest. **Counts are used as an independent check** that is never fitted. This is possible only because the GT is synthetic.
- (P) "Out-of-sample nRMSE in speeds is smaller than in-sample nRMSE, which makes sense since out-of-sample segments mostly contain **free-flow speeds that are easier to calibrate**" (p.4).

### 2.7 Reported accuracy (Table 1 p.3)
| In-sample segs | Out-of-sample segs | Algorithm | In speeds | In counts | Out speeds | Out counts |
|---|---|---|---|---|---|---|
| 331 | 1,951 | metamodel | 0.346 | 0.603 | 0.212 | 0.884 |
| 331 | 1,951 | SPSA | 0.593 | 1.118 | 0.396 | 1.534 |
| 331 | 1,951 | initial | 0.718 | 1.231 | 0.438 | 1.72 |
| 456 | 1,826 | metamodel | 0.171 | 0.372 | 0.048 | 0.488 |
| 456 | 1,826 | SPSA | 0.542 | 1.028 | 0.380 | 1.356 |
| 456 | 1,826 | initial | 0.628 | 1.304 | 0.438 | 1.735 |
| 2,282 | 0 | metamodel | **0.049** | **0.387** | – | – |
| 2,282 | 0 | SPSA | 0.315 | 1.394 | – | – |
| 2,282 | 0 | initial | 0.461 | 1.624 | – | – |

- (P) Headline (Abstract, §4): the metamodel beats SPSA by 84.4% (speeds) and 72.2% (counts). With abundant data it improves on the initial demand by 89.2% (speeds) and 76.1% (counts). Adding more speed segments improves speeds by 42.0% and counts by 48.8%.
- (I) **Key fact for us:** with all 2,282 segments in-sample, the speed fit is nearly perfect (nRMSE 0.049), yet the count nRMSE is still 0.387, about 8× worse. **A good speed fit does not imply correct volumes.** This happens even in a synthetic world where the model is structurally correct.
- (I) Fig. 1 (p.4), visual reading: in the 331-segment metamodel panel, a few segments with GT ≈ 10–13 m/s are simulated at ≈ 0.5 m/s. SPSA panels show many segments with GT 10–15 m/s simulated at 0–2.5 m/s. These look like solutions trapped on the congested branch (over-demand), which is the failure mode the w_i weight is meant to suppress.

### 2.8 Stated limitations
- (P) "Future work will investigate how abundant speed data can help mitigate the **underdetermination (ill-posedness)** of calibration problems, which is critical for using traffic models to perform counterfactually robust transportation analysis" (§4 p.4).
- (P) The paper also notes, implicitly: synthetic GT only, exogenous fixed routes, no regularisation, and that nRMSE values "cannot be directly compared between segment sets" (p.4).

### 2.9 Implications for our project
1. **Weight or flag observations by identifiability** (w_i, p.2). Our analogue (I): the flat region for a signalised approach is near the *signal-delay speed ceiling*, not near the speed limit (see diagnostics below). West AM and night already sit above that ceiling, and night South is near it.
2. **Use a capacity bound** (q_max in Eq. 6). Our grid search has no capacity or saturation-flow check, so nothing prevents a candidate from sitting on the over-saturated plateau.
3. **"Counterfactually robust analysis" needs more than a speed fit** (§4). An RL controller is exactly such a counterfactual. Volumes that fit speed but are wrong by about 40% (cf. count nRMSE 0.387) could change the RL-vs-baseline ranking (I). Mitigate with demand-band sensitivity runs.
4. **Validation on easy (free-flow) cases overstates accuracy** (p.4). Report per-approach and per-period errors rather than only a pooled MAE. Note that our night period pools three near-ceiling approaches.
5. A metamodel or gradient optimizer is unnecessary for our 4-dimensional problem (I). The idea that transfers is the analytical prior: an FD or signal-delay model gives the starting range and the bounds.

---

## Cross-paper comparison with our procedure
| Item | Guist 2026 | Vishnoi 2023 | Ours |
|---|---|---|---|
| Calibrated quantity | lane speed caps (state); demand fixed random | hourly OD (62 pairs), routes fixed | 4 approach volumes per period; turning ratio fixed 75/15/10 |
| Objective | none (speed imposed); flow variant: manual α sweep | weighted MSE of space-mean speed, w = min(v/vmax, 1−v/vmax) | unweighted MSE of speed over the approaches we try to identify; W excluded AM/night |
| Optimizer | none / 1-D sweep | metamodel SO (analytical FD + linear correction) vs SPSA | grid search, 20 veh/h, then ±160/80/40/20 local moves, top-6 re-ranked on 5 seeds |
| Non-uniqueness | acknowledged; congested regime "not explicitly modeled" | down-weight near-free-flow & near-jam; q_max bound | acknowledged in text; no branch or capacity check |
| Time resolution | 5–15 min, dynamic over 15 h | hourly | hourly, stationary within hour |
| Warm-up | 400 s | not stated | 300 s |
| Metrics | MAE (primary), RMSE, Bias | nRMSE speeds (primary), counts (secondary) | MAE, signed diff, seed range |
| Acceptance threshold | none | "acceptable levels in past work [10]" (no number) | none (stated in our doc) |
| Hold-out | none (same day, same lanes) | spatial (segments) + counts | temporal (5 Oct days; 21 Nov days for W) |
| Other data | none | synthetic counts for validation | signal history (C-ITS), MAP; no counts at 1672/1671 |
| Replications | one fixed seed | 5 runs × 5 replications; GT from 10 runs | 3 search, 5 ranking, 5–10 validation seeds |
| SUMO model params | not stated (step 1 s) | not stated | (check our config) |

---

## Site diagnostics derived from these ideas (all (I), my own back-of-envelope, not from the papers)

Purpose: make Vishnoi's "flat end of the demand→speed curve" concrete for our signalised links using only signal history and link length. Assumptions: free speed 50 km/h; random arrivals; Webster uniform delay at zero demand, d1(0) = C(1−g/C)²/2; greens = observed through+left greens from `어린이대공원역_평일_고정신호_TOPIS_비교/분석.md` §2; link lengths N/E/S/W = 1,194 / 1,032 / 873 / 334 m.
**Speed ceiling** v_ceil = L / (L/v_free + d1(0)) is the highest link speed a single isolated signal allows when arrivals are random. Ratio = TOPIS calibration target / v_ceil. A ratio near 1 means the demand→speed curve is flat (demand poorly identified). A ratio > 1 means the target is unreachable without a different arrival pattern or fewer delays.

| Period | App. | g/C | v_ceil km/h | TOPIS target | ratio | implied delay vs 50 km/h (s, cycles) |
|---|---|---|---|---|---|---|
| AM | N | 0.265 | 32.6 | 14.43 | 0.44 | 212 s, 1.25 cyc |
| AM | E | 0.253 | 30.5 | 13.87 | 0.45 | 194 s, 1.14 cyc |
| AM | S | 0.176 | 26.1 | 21.09 | 0.81 | 86 s, 0.51 cyc |
| AM | W | 0.206 | 15.5 | 22.78 | **1.47** | 29 s, 0.17 cyc |
| PM | N | 0.182 | 30.1 | 18.45 | 0.61 | 147 s, 0.86 cyc |
| PM | E | 0.200 | 28.9 | 12.52 | 0.43 | 222 s, 1.31 cyc |
| PM | S | 0.247 | 28.3 | 12.98 | 0.46 | 179 s, 1.05 cyc |
| PM | W | 0.271 | 17.4 | 14.85 | 0.86 | 57 s, 0.33 cyc |
| Night | N | 0.207 | 32.3 | 25.76 | 0.80 | 81 s, 0.54 cyc |
| Night | E | 0.247 | 31.8 | 23.07 | 0.73 | 87 s, 0.58 cyc |
| Night | S | 0.200 | 28.4 | 25.70 | **0.91** | 59 s, 0.40 cyc |
| Night | W | 0.233 | 17.6 | 33.07 | **1.87** | 12 s, 0.08 cyc |

Readings (I):
- The ceiling formula reproduces our own SUMO west sensitivity runs. At 80 veh/h, AM W gave 14.32 against v_ceil 15.5, and night W gave 17.05 against 17.6. So the formula is a usable, cheap identifiability check. It explains, before any simulation, why the west targets were unreachable with random arrivals and why platoon arrival from 화양시장 fixed it (west refit §1: 13.63 → 20.18 km/h at the same 560 veh/h).
- Night S (0.91), PM W (0.86), AM S (0.81) and night N (0.80) sit in the flat upper part of the curve. Their calibrated volumes (e.g. night S 360 veh/h, cut by 820) are weakly identified. Many volumes give nearly the same speed: Vishnoi's "many-to-one" case.
- AM N/E and PM E/S imply **> 1 cycle of delay** over the link. With only one modelled signal on N/E/S, SUMO can reproduce this only by pushing the main intersection close to capacity (overflow queues). If part of the real delay comes from the unmodelled in-link signals, the calibrated volumes for those approaches are **over-estimated**, and the RL agent trains on an artificially near-saturated junction. The west case shows the effect can also go the other way: platooning raised speed. So the direction of the bias is uncertain until the in-link signals are modelled.
- Rough v/c using s = 1,800 veh/h/lane and all stop-line lanes (an over-estimate of capacity, because lane use is unknown) is 0.53–0.67 for N/E/S. In that case, the observed delays > 1 cycle cannot come from the main signal alone at those volumes. Either SUMO's effective capacity is much lower (lane use, left/right-turn lanes, SUMO discharge headway), or delay is coming from elsewhere. This must be checked by measuring SUMO's actual discharge rate.
- The old candidates (e.g. AM S 1,380 veh/h on g/C 0.176 → roughly 1,240 through+left against roughly 950 capacity, v/c ≈ 1.3) gave 2.6 km/h. They were on the over-saturated branch. The refit moved them off it. This is our own two-branch evidence and is worth one sentence in the report.

---

## What our demand calibration is missing or should change

Ranked by impact on a fair RL test. "Feasible?" means feasible with **only TOPIS hourly link speeds + C-ITS signal history (+ MAP geometry we already have)**.

1. **No branch / capacity (saturation-flow) check on the calibrated volumes.**
   Change: for every approach and period, compute v/c from the calibrated volume, the observed green and a measured SUMO saturation flow (run a queue-discharge test in our network to get veh/h/lane per lane group). Also check that queues do not grow over the hour (queue at the end of the hour vs at 10 min). Reject any candidate with v/c > 1 or a growing queue unless the TOPIS speed itself implies over-saturation.
   Evidence: Vishnoi Eq. (6) with the q_max capacity bound and the w_i rationale ("many-to-one … near 0 m/s"), p.2–3. Guist §5.2 p.73 ("congested regime is not explicitly modeled") and the Table 3 bias sign flip p.76. Fig. 1 of Vishnoi shows solutions trapped at ≈ 0 m/s.
   Feasible? **Yes.** Greens come from signal history; saturation flow comes from SUMO itself, and from the Korean manual for the reference value (cite the manual). No counts needed.

2. **No identifiability measure; volumes reported as point values.**
   Change: report the local sensitivity dv/dq around each chosen volume, or the speed-ceiling ratio above. Down-weight or flag approaches near the ceiling (ratio ≳ 0.8) or near jam, analogous to w_i. Replace single volumes with a **demand band**: all candidates within the seed noise of the best RMSE, as finalists.csv already shows (PM 860/760/1,000/700 vs …/680 gave 0.638 vs 0.647). Run the RL comparison at the band ends (this matches the planned low/mid/high demand design).
   Evidence: Vishnoi w_i (p.2); Table 1 p.3, where speed nRMSE 0.049 still leaves count nRMSE 0.387; §4 "underdetermination (ill-posedness) … counterfactually robust". Guist §5.5 p.76–77 and §7 p.79 ("does not guarantee a physically consistent reconstruction of traffic demand").
   Feasible? **Yes** (simulation only).

3. **In-link signals on N/E/S not modelled; arrival pattern assumed random.**
   Change: add the intermediate signals on the 1,194 / 1,032 / 873 m links from C-ITS signal history and MAP, as was done for the west approach. Re-run the calibration. Expect volumes, especially AM N/E and PM E/S, to change, because the implied delays are 1.1–1.3 cycles.
   Evidence: Vishnoi's FD is specifically for "signal controlled urban roads" [4] (p.1–3), so speed depends on signal control, not only on demand. Guist attributes residual bias to "junction interactions" (p.75). Strongest evidence is our own west refit (same 560 veh/h: 13.63 → 20.18 km/h once the upstream signal was modelled).
   Feasible? **Yes, if** those signals are in the Seoul C-ITS signal dataset. Check the MAP for intersections along each link. If they are missing, it is not feasible; then state it as a limitation.

4. **No pre-set acceptance criterion; only MAE + signed difference.**
   Change: add RMSE and Bias (Guist Eqs. 3–5), relative error or nRMSE (Vishnoi) so that slow and fast approaches are comparable, and per-approach and per-period tables (Vishnoi p.4: easy free-flow cases deflate pooled error). Fix a threshold **before** the next calibration. Neither paper gives a number. (I) The FHWA Traffic Analysis Toolbox Vol. III travel-time criterion (within ±15% for > 85% of cases) is the usual external reference; verify it from the source before citing.
   Evidence: Guist §5.3.2 p.74; Vishnoi §3 p.3–4; our refit doc §3 says no tolerance was set.
   Feasible? **Yes.**

5. **Warm-up 300 s is not justified for 0.9–1.2 km links at 14 km/h.**
   Change: AM N free travel takes 86 s, but at the observed 14.4 km/h the traversal is about 298 s. With C = 170 s, 300 s covers less than 2 cycles of queue build-up. Set warm-up to at least (longest link travel time at the target speed + 2–3 cycles), e.g. 600–900 s, or determine it by a stationarity check (vehicles in network / queue length plateau). Apply the same value in calibration and RL episodes.
   Evidence: Guist §5.3.1 p.73 uses 400 s "to eliminate transient initialization effects and ensure steady-state traffic conditions". Vishnoi does not state one.
   Feasible? **Yes.**

6. **Speed-measurement definition vs TOPIS link definition.**
   Change: document whether the TOPIS link spans node-to-node (including the downstream stop-line delay) and match the SUMO measurement segment exactly. Our current measure runs from the insertion point to the stop line. Guist maps at lane level with nearest-segment matching (§3.3 p.68) and lists overlap-weighted assignment as future work (§8 p.79). Vishnoi uses space-mean speed (p.2), which our Σdistance/Σtime already is. Guist uses a time-weighted lane average over steps with ≥ 1 vehicle (p.73), which is a different estimator.
   Feasible? **Yes** (TOPIS link table has link ID, direction and length; the west doc already flags the 334 m endpoint issue).

7. **Turning ratios (75/15/10) and pedestrian volumes are assumed and not identifiable from speed.**
   Change: treat them as sensitivity factors, e.g. left 10/15/20%, and report whether the RL ranking changes. Neither paper identifies turning ratios from speed. Guist takes them from random trips (`generateTurnRatios`, §3.4 p.69, "currently not actively utilized"). Vishnoi fixes routes exogenously (p.3).
   Feasible? **Calibrating them: no** (speed-only cannot identify them). **Sensitivity analysis: yes.**

8. **No independent (non-speed) validation.**
   Change: Vishnoi validates against counts that were never fitted (Table 1). We have none at 1672 or 1671 (west doc §3: the smart-intersection count files do not include them). Look for any other count source (e.g. Seoul traffic-volume survey points, or a short manual count). Otherwise state clearly that the volumes are speed-conditional.
   Feasible? **No** with TOPIS + signal history alone. The capacity check (item 1) is the only physics-based substitute.

9. **Within-hour stationarity.**
   Change: we use constant hourly Poisson demand. Guist drives 5–15 min targets (§6 p.77). With hourly TOPIS this cannot be calibrated. A peak-15-min variant could be a sensitivity case (I).
   Feasible? **Calibration: no** (hourly data only). **Sensitivity: yes.**

10. **Keep (do not change): demand-based rather than speed-capped calibration; temporal hold-out; multi-seed ranking.**
    Guist's speed-enforcement result (MAE 1.97–3.21 km/h) is an "upper bound … rather than a demand-recovery method" (§5.5 p.77) and would remove the very delay the RL agent controls. Our temporal hold-out is stronger than Guist (none) and complementary to Vishnoi (spatial). Our seed counts are comparable to Vishnoi's 5 × 5.
    Feasible? Already done.

Minor: SUMO car-following model, step length and teleport settings should be stated in our report. Neither paper states them except Guist's 1 s step, so there is no literature value to copy. Saturation flow (item 1) is where the car-following parameters (tau, minGap, accel) matter, so measure it rather than assume it.

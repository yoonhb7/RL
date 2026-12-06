# Research Decision Log

> RL Term Project (Team 1) — 재시작 버전 (2026-11-28~)
>
> 이 문서는 프로젝트의 **모든 설계 선택과 그 근거**를 한곳에 누적하는 살아있는 기록이다.
> 원칙: 모든 결정은 팀 논의 후 확정하며, 가능한 한 논문 근거(Reference)를 붙인다.

---

## 0. 사용 규칙

[전체 변경 이력](어린이대공원역_DQN_변경이력.md) · [대기열 길이와 검지 범위 비교](어린이대공원역_DQN_대기열길이와_검지범위_2026-12-05.md) · [녹색 배분과 처리량 진단](어린이대공원역_DQN_검지확대_현시와_처리량_원인분석_2026-12-05.md)

- **결정 ID**: `D-<영역>-<번호>` (예: `D-PROB-01`, `D-ENV-03`, `D-MDP-02`)
  - 영역 코드: `PROB`(문제 정의) · `ENV`(시뮬레이션 환경) · `MDP`(상태/행동/보상) · `ALG`(알고리즘) · `HP`(하이퍼파라미터) · `EXP`(실험 설계) · `EVAL`(평가 지표)
- **상태**: `🟡 논의 중` → `🟢 확정` / `🔴 기각` / `🔵 보류`
- **Reference ID**: `R<번호>` = 팀 참고문헌 목록 `[번호]`, `RX-<번호>` = 팀 목록 외 문헌 → **어떤 번호가 어떤 논문인지는 §3.1 매칭표 참고**
- **논의 기록**: 결정에 이르는 과정(사용자의 질문 → 조사 → 발견 → 결정·정정 → 남은 질문)은 **§6 논의 기록**에 시간순으로 남기고, 결정 항목에서는 `§6-#번호`로 연결한다. 주제별 문헌 조사 결과는 §3.6에 둔다.
- 확정된 결정을 바꿀 때는 기존 항목을 지우지 않고 `🔴 기각`(또는 `대체됨 → D-xxx`)으로 표시한 뒤 새 항목을 추가하고, §5 변경 이력에 남긴다.

### 결정 항목 템플릿

```markdown
### D-XXX-00. <결정 제목>
- **상태**: 🟡 논의 중
- **결정**: <무엇을 선택했는가>
- **근거**: <왜 — 논문 근거 + 우리 문제 맥락>
- **고려한 대안**: <대안 A — 기각 이유 / 대안 B — 기각 이유>
- **Reference**: R?, R?
- **관련 결정**: D-???
- **결정일**: YYYY-MM-DD
```

---

## 1. 문제 정의 (Problem Definition)

> 논의를 거쳐 채워나갈 섹션. 확정 전까지는 초안 상태로 둔다.

- **연구 배경 / 동기**: 도시 교통 혼잡은 경제적·환경적 비용을 유발하며, 신호 제어 최적화가 필요하다. → D-PROB-02 🟢 (R8, R2, R3)
- **문제 (기존 방법의 한계)**: 고정 신호는 과거 데이터 기반의 고정 페이즈로 실시간 수요 변동에 대응하지 못하고, 감응 신호는 현재의 국지적 상황만 반영한다. → D-PROB-03 🟢 (R1, R8)
- **연구 공백**: DQN 변형 간 성능 차이가 교통 수요 수준에 따라 어떻게 달라지는지는 체계적으로 검증되지 않았다 (잠정). → D-PROB-04 🟡 (R8, R13 검증 필요)
- **연구 목적**: 단일 교차로 환경에서 DQN, Double DQN, Dueling DQN의 성능을 저·중·고 교통 수요 조건별로 비교하고, 수요 수준에 따른 상대적 우위의 변화를 분석한다 (초안). → D-PROB-05 🟢 (문장 틀)
- **연구 질문 (RQ)**: _TBD_
- **가설**: (후보) Dueling DQN은 저수요 조건에서 상대적으로 유리할 것이다. → D-PROB-06 🟡 (R12, R8)
- **범위 (Scope)와 제외 범위**: (초안)
  - 본 연구는 **시뮬레이션(SUMO) 내 비교 연구**이며, 실제 현장 배치와 안전성 검증은 범위에서 제외한다. → R8 §V S6 (보조)
  - **단일 교차로**를 택한 이유: 연구 질문이 "통제된 조건에서 알고리즘 간 차이를 분리"하는 것이므로, 교차로 간 상호작용(상·하류 정체 전파, 연동)이라는 혼입 요인을 제거한다. R15 ¶6-①은 단일 교차로 연구가 현장 적용에는 불충분하다고 비판하지만, 이는 제어 성능의 현장 적용 관점이다. → 이 비판은 **한계로 인정**한다 (팀 판단 2026-11-30).
  - **표준 실험 환경이라는 근거** (2026-11-30, §6-#18): R13 서론 "value-based methods for RL testing at multi-intersections are not widely discussed and are **primarily focused on single intersections** such as [38, 43, 46]" ([38] = R23) → 단일 교차로는 한계(L1)일 뿐 아니라 **가치 기반 TSC 비교 연구의 표준 실험 환경**이다.
  - **차량 신호 제어만** 다룬다 — 보행자는 모델링하지 않는다 (실험 가정 A1, D-ENV-04).
- **실험 가정 (Assumptions)** — R7 §4.3 "Experimental Assumptions" 형식을 따른다:
  - A1. 보행자·자전거 등 비동력 교통은 고려하지 않는다 (D-ENV-04).
  - A2. 각 유입로는 **좌회전 전용 1 + 직진 전용 1 + 우회전 전용 1 차로**이며, 좌회전·우회전 차로는 대기 차량이 직진 차로를 막지 않을 만큼 충분히 길다 (D-ENV-01, 2026-12-01 변경 — 이전: 좌회전 전용 1 + 직진·우회전 공용 1).
  - A3. 신호 운영 제약(최소·최대 녹색, 황색, 전적색)은 기준서 값으로 고정한다 (D-ENV-03).
  - A4. 모든 차량은 **승용차 한 종류**이며 우선순위 차량(구급차 등)·대중교통은 없다 (D-ENV-05, 2026-12-01).
  - A5. 우회전(전용 차로)은 같은 접근로 직진 녹색에서는 진행하고, **적색에서는 정지선에서 일시정지한 뒤 신호에 따라 진행 중인 상충 차량이 없을 때** 진행한다 — 국내 신호 의미 기준(RX-6 15~16쪽), 우회전 삼색등 없음. "상충이 없다"의 판단은 SUMO 교차로 모델 파라미터로 정한다 (D-ENV-01, 2026-12-01).
- **한계 (후보)** — D-PROB-07 ②의 한계 절에 들어갈 항목:
  - L1. 단일 교차로 → 네트워크 수준(연동, 정체 전파)으로 일반화할 수 없다 (R15 ¶6-①). 단, 가치 기반 연구의 주류 환경이라는 점을 함께 서술 (R13 서론).
  - L2. 보행자 미고려 → 보행자를 고려하면 직진 최소 녹색이 약 21초로 늘어난다 (RX-6 88쪽 공식, 횡단 14 m 가정 계산) (D-ENV-04) 또 적색·녹색 우회전이 횡단보도 보행자에게 양보해야 해(도로교통법 제27조, RX-25) 우회전 처리량이 줄어든다 (D-ENV-01, 2026-12-01).
  - L3. Δt를 하나로 고정 → 최적 Δt는 교통 조건마다 다를 수 있다 (R15 §4.6, R17, RX-10) (D-MDP-01, D-EXP-04).
  - L4. 본 실험의 방향 분포는 하나 → 불균형 분포는 중간 수요에서만 보조 실험으로 확인 (D-EXP-05).
  - L5. 직진 최소 녹색 15초가 저수요에서 운영을 지배할 수 있다 (R26) (D-PROB-06).
  - L6. 결과는 우회전 처리 규칙(A5)에 의존한다 — R13은 회전 정책만 바꿔도 보상이 약 35% 달라졌다. 다른 나라 규칙(신호 연동·상시 허용)에서의 순위는 확인하지 않는다 (D-ENV-01).
  - L7. 승용차 한 종류(A4) → 이종 차량·우선순위 차량이 섞인 실제 교통에서의 성능은 보장하지 않는다 (D-ENV-05).
  - L8. 우회전은 에이전트가 제어하지 않고 규칙(A5)으로 처리한다 → 비교 대상은 **직진·좌회전 제어 성능**이며, 우회전에 미치는 간접 영향은 평가 지표의 이동류별 분해로만 확인한다 (D-ENV-01, D-EVAL-02).
  - L9. 실측 자료로 보정하지 않았다 — 가상 교차로, SUMO 기본 차량 모델 사용(D-ENV-05). RX-7은 Wiedemann-99로 이집트 교차로를 보정 (R13 한계 ①과 같음, 2026-12-01).
  - L10. 관측 오차·지연이 없는 완전 관측을 가정한다 — 검지기 기반 상태라도 감지 오류·통신 지연을 모델링하지 않음(D-MDP-02 측정 가능성) (R13 한계 ②, 2026-12-01).
  - L11. 안전을 평가하지 않는다 — 효율 지표만 쓰고 상충 횟수(예: TTC, RX-7) 같은 안전 대리 지표는 보지 않음. 적색 우회전(A5)의 안전성도 SUMO 양보 규칙에 맡김 (R13 한계 ④ "additional safety assessment would be required before real-world deployment", 2026-12-01).
  - L12. 하이퍼파라미터 한 세트를 모든 변형이 공유한다(D-ALG-01) → 그 값이 특정 변형에 더 맞으면 그 변형이 유리할 수 있다 (**우리 추론** — R13도 같은 설계이나 한계로 적지 않음). 완화책 🟡: 값의 출처(원논문 등)를 밝히거나, 학습률 등 한두 개만 작게 민감도 확인 (계산 예산 고려, 2026-12-01).
  - L13. 모델은 수요 수준마다 따로 학습하고 **같은 수준의 수요로 평가**한다 → 학습하지 않은 수준·패턴으로의 일반화는 주 결과에 포함하지 않는다(교차 평가는 보조 후보, D-EXP-01). R26: 패턴 하나로 학습한 모델은 많이 다른 수요에서 성능이 떨어짐 (2026-12-01).
  - L14. 저수요에서는 RX-6 29쪽 기준상 비보호 좌회전으로도 충분하지만, 통제된 비교를 위해 모든 수준에서 같은 보호 좌회전 4현시를 쓴다 → 저수요 결과는 국내 실무에서 쓰일 현시 설계와 다를 수 있다 (D-EXP-01 회전 비율, 2026-12-01). 불균형 보조 실험의 **부도로 좌회전**(87 veh/h, 곱 26,337)도 같은 상황 (D-EXP-05, 2026-12-01).
  - L15. 보상함수 하나로 실험하므로 알고리즘 순위는 **그 보상에 대한 결과**다 — R17에서 보상 간 순위가 수요 수준에 따라 바뀌었고(합성 보상의 평균 대기시간 1,000대에서 2위 → 2,000대에서 최하위), R17이 인용한 Touhbi 2017도 "the performance of the reward function depends on the traffic flow" (D-MDP-03, 2026-12-01).
- **향후 연구 (후보)**: 보행자 포함 제어(RX-15 23쪽), 선행 좌회전·직좌 동시신호 등 다른 좌회전 현시(D-MDP-01), 모든 수요 수준에서의 방향 불균형(D-EXP-05), 네트워크 확장, 이종 차량·우선순위 차량(R13 방식, D-ENV-05), 관측 불확실성(감지 오류·통신 지연, L10), 안전 지표 평가(L11) (R13 향후 연구와 같은 방향, 2026-12-01).
- **기여점 (Contribution)** — 초안 🟡 (2026-12-01, §6-#23, 결과가 나온 뒤 문구 확정): R13은 기여를 "a priority-aware evaluation framework"(비교 + 이종 차량 + 회전 정책)로 묶음. 우리 초안:
  1. **수요 수준(저·중·고)을 실험 요인으로 둔** DQN·Double DQN·Dueling DQN 비교 — D3QN을 넣으면 Double × Dueling 2×2 요인 분석 (D-PROB-04 공백 ①, D-EXP-03).
  2. 국내 기준(RX-6)으로 설정한 **단일 교차로 통제 환경** — 후행 이중좌회전, 이동류별 전용 차로, 적색 우회전, 기준서 신호 시간 (D-ENV-01·03, D-MDP-01).
  3. **선택 편향을 줄인 평가 프로토콜** — 다중 시드, 검증 수요로 모델 선택, 신뢰구간, 학습 곡선 (D-EVAL-01·02).
  4. **메커니즘 측정** — 불필요한 전환(H6-a), Q값 과대추정 (D-PROB-06, D-EVAL-02).

---

## 2. 결정 사항 (Decisions)

### 2.1 사전 합의 범위 (중간발표에서 유지)

### D-PROB-01. 비교 대상 알고리즘: DQN vs Double DQN vs Dueling DQN
- **상태**: 🟡 논의 중 — 범위는 합의됨, 근거·Reference 미정
- **결정**: 세 가지 가치 기반 심층 강화학습 모델을 비교한다.
- **근거** (일부, 2026-11-30 추가):
  - **가치 기반(Q-learning 계열)을 쓰는 이유**: R15 ¶4 — "Due to the characteristics of discrete and limited action space in traffic signal control, Q-learning becomes the most common algorithm of RL used in this area." Q-table은 상태가 복잡해지면 메모리·탐색 한계가 있어 신경망 근사(DQN)로 넘어간다 (R15 ¶4).
  - 우리 행동 공간도 이산 2개(D-MDP-01) → 가치 기반 DQN 계열이 자연스럽다. **← 1차 논리**
  - **보조 근거 — R13 서론 (2026-11-30, §6-#18)**: "Value-based methods such as Q-learning are popular methods for traffic problems because they do not require policy functions which make the logical architecture simpler and more efficient compared to others [33]." → 가치 기반을 고른 **이유를 명시한** 선례. 단, 근거는 개요 논문 [33] Gregurić et al. 2020(미보유) 하나라 **보조 근거로만** 쓴다.
  - **"왜 이 세 변형인가"는 아직 미정** → R13(DQN 변형 비교) 등에서 근거 확보 예정.
- **고려한 대안**: _TBD_ (D3QN 추가 여부는 §4 참고)
- **Reference**: R15 ¶4 (가치 기반 선택 근거), R13 서론 ¶5 (보조, [33] 2차 인용), _(변형 선택 근거 보충 예정)_
- **결정일**: 2026-11-28 (범위 합의), 2026-11-30 (근거 일부)

### D-EXP-01. 교통량 시나리오: 저 / 중 / 고 3단계 분석
- **상태**: 🟢 수요 수준 확정 (2026-12-01) — 지표 Y, 값 저 0.35 / 중 0.6 / 고 0.8, 회전 비율 70/20/10, 본 실험 균형. 남은 🟡: SUMO 포화교통류율 측정(사전 점검), 워밍업·테스트 시나리오 수(D-EVAL-01)
- **결정**: 교통 수요를 저·중·고 세 수준으로 나누어 성능을 비교 분석한다.
- **수요 설계 원칙** (2026-11-29 추가, 🟡):
  - 수요는 **대/시(veh/h) 단위로 명시**하고, 수준별(저·중·고)로 **통제된 조건**으로 생성한다.
  - **학습 수요**와 **평가 수요**의 관계(같은 분포인지, 다른 분포인지, 어떻게 생성하는지)를 명시적으로 설계한다.
  - 저·중·고를 나누는 **기준**(예: 포화도 v/c, 교통 용량 대비 비율 등)과 **학습 수요·평가 수요 각각의 근거 자료**를 확보해 보충한다.
- **근거**:
  - R8 §III 반면교사: 수요를 사인 함수(수식 5)로 생성하는데 주기가 약 5~6초(step)로 매우 짧아, 신호 주기 수준에서는 사실상 **단일 수준의 일정한 수요**(평균 약 P_max/2)가 됨. 수요 수준별 비교 없음. 또 평가 수요(randomTrips.py)를 학습 수요와 "완전히 다르게" 만들었다고만 서술하고 근거·분포를 밝히지 않음.
  - 따라서 수요를 정량 단위로 명시하고 수준별로 나누는 것은 R8 대비 우리 연구의 개선점이 된다.
- **용어 구분** (2026-11-29 추가): **"교통 조건(분포 패턴)"**과 **"수요 수준(저·중·고)"**은 다른 축이다.
  - R15의 "three different traffic conditions"는 수요의 양이 아니라 **분포 패턴**(균일 분포, 불균일 분포, 방향별 급변 — R15 서론 기여 (5))을 뜻함.
  - 우리 D-EXP-01의 축은 **수요의 양(수준)**이다. 논문을 인용할 때 두 개념을 섞지 않는다.
  - ~~방향 불균형(분포 패턴)을 범위에 넣을지는 R15 §4.3(데이터 설정)을 읽은 뒤 결정 (🟡).~~ → 아래 "방향 분포 설계"로 결정 (2026-11-30).
- **방향 분포 설계** (🟢 팀 결정 2026-11-30):
  - **본 실험**: 저·중·고 모든 수요 수준에 **같은 방향 분포 하나**를 쓴다 (3 알고리즘 × 3 수요 = 9조합, D-EXP-03 유지).
  - **보조 실험**: **중간 수요에서만 불균형 분포**로 돌려 결과를 보여주고, **연구 한계(L4)와 향후 연구**로 연결한다 (D-EXP-05).
  - 근거 (§3.6.3): R15 ¶6-② "the flow rates of all directions are equal. Even if an agent performs well under such traffic conditions, it cannot handle more complex environments" → 불균형도 다뤄야 한다는 비판. 흔한 방식은 균형 + 불균형 하나(2:1이 최다: RX-7, R15, R23). **수요 수준 × 균형/불균형을 모든 조합으로 교차한 논문은 없음** (RX-19 PressLight는 수요 × 시간 패턴 2×2, RX-7은 균형 4 + 불균형 2 비교차, RX-18 Wan은 수준과 불균형을 함께 바꿔 혼입). 모든 조합(18조합)은 계산 비용이 2배라 본 실험 + 보조 실험으로 절충.
  - 미결 🟡: 본 실험의 분포(균형이 자연스러움 — 보조 실험이 불균형이므로), 회전 비율(80/10/10: RX-7, 직진 75/회전 25: RX-9·R17. 이론적 근거를 댄 논문은 없고 실측 자료를 쓴 R6·R7만 경험적 근거). → **본 실험 분포는 균형 🟢, 회전 비율 70/20/10 🟢 (2026-12-01, 아래)**
  - **본 실험 = 네 방향 균형** (🟢 2026-12-01, 사용자 결정, §6-#28):
    - 선례(원문 확인): RX-7 Table 2 — 저~고 4개 수준(2,000 / 2,800 / 3,600 / 4,000 veh/h)이 **모두 "Balanced"**이고 불균형은 별도 2개 시나리오(1,800 / 2,400). 우리 구조(본 실험 균형 + 보조 실험 불균형)와 같다. R15도 균일(SL1)을 기본 조건으로 둠.
    - 이유(**우리 논리**, 통제된 비교 원칙 D-ALG-01·D-EXP-05 혼입 방지): 균형이면 남북·동서 현시 조건이 같아 수준 사이에 바뀌는 것이 **수요의 양 하나**뿐이다. 분포까지 바뀌면 차이가 수요 때문인지 분포 때문인지 가를 수 없다.
    - 한계 대응: R15 ¶6-② "the flow rates of all directions are equal. Even if an agent performs well under such traffic conditions, it cannot handle more complex environments" → 보조 실험(D-EXP-05)과 한계 L4로 대응.
    - "왜 본 실험이 균형인가"를 직접 쓴 논문은 없음.
- **수요 수준 정의 — 별도 조사 과제** (🟡 2026-11-30, 사용자: "저중고 수요 정의를 어떻게 할지도 근거를 논문들로 확보해야겠다"):
  - 확보된 재료 (§3.6.3, 원문 확인 표시 ✔):
    - **용량(v/c) 기준 정의** — R22 ✔ "oversaturated and unsaturated, with travel demands equal to 1.1 and 0.7 of saturated conditions"(포화 = 페이즈 용량, 포화교통류율 1,900 veh/h/차로 — HCM) / R26 ✔ v/c 0.5~1.05 범위와 그 이유("At low demand levels (v/c < 0.5), minimum green times dominate … when demand substantially exceeds capacity (v/c > 1.0), both RL-based and actuated signal control tend to operate similarly to fixed-time control") / RX-7 v/c 0.34~0.95를 저·중·고로 표현(Synchro 계산) / RX-12 임계 유량비 합 0.6·0.8.
    - veh/h만 제시하고 근거가 없는 논문: R7, RX-9, R17, RX-19, RX-18.
    - **국내 용량 계산 기준** — RX-6 78쪽: 포화교통류율 **직진 2,000, 좌회전 1,800 pcphgpl** (간편법; 이상적 조건 2,200).
  - **제약 조건**: 최대 녹색을 Webster로 계산하려면 기준 수요가 **v/c ≤ 1.0**이어야 함 (RX-6 89쪽, D-ENV-03). 고수요를 v/c > 1.0으로 정의하면 최대 녹색 계산은 v/c 1.0 이하 수요로 해야 함.
  - R26 경고: v/c < 0.5에서는 최소 녹색이 지배 → 저수요 정의와 가설 H6-a(D-PROB-06)가 연결됨.
  - 학습 수요와 평가 수요 분리는 흔함: 시드 변경(R17, RX-7), 학습에 안 쓴 패턴을 평가에 남김(R26, R14), 평가 수요를 다른 생성기로(R8), 학습 수요 무작위화(R24, RX-14, RX-18).
- **회전 비율 참고 사례 — R15** (2026-11-30, §4.3 Table 2): 8개 경로가 직진 4 + 좌회전 4(N→E, E→S, S→W, W→N), **우회전 0** → 직진 50 / 좌 50 / 우 0 %. 다른 논문(RX-7 80/10/10, RX-9·R17 75/25)과 매우 달라 **특이 사례로 조사에만 반영**하고 따르지 않음 (좌회전 페이즈 영향이 과장될 수 있음).
- **우회전 교통량 처리** (2026-12-01, §6-#21):
  - 🟢 **수요 수준(v/c)은 직진·좌회전만으로 정의**한다 — RX-6 79쪽 "우회전 전용차로가 제공되어 있는 교차로에서는 우회전은 고려하지 않고 좌회전과 직진에 대해서만 계산한다"(D-ENV-01 차로 구성). 우회전 교통량을 바꿔도 수요 수준 정의는 그대로다.
  - 🟡 **우회전 비율**: 국내 기준 자료 없음. 선례 — RX-12 약 7~8%(일반 수요, 우리 계산), RX-7 10%(80/10/10, 우리와 가장 가까운 v/c 기반 수요), R7 약 21%(중국 실측 Table 3 합산, 우리 계산), RX-11 약 32%(임의 수요, 우리 계산), R17·RX-9 회전 합계 25%. 후보: **10%(RX-7)** 또는 **약 20%(R7 실측)**. 비율이 클수록 적색 우회전과 교차 직진·대향 좌회전의 합류 상충이 늘어남 → 회전 비율 결정 때 함께 정한다.
- **회전 비율 결정** (🟢 2026-12-01, §6-#27, 조사 §3.6.14): **직진 70 / 좌회전 20 / 우회전 10 %** (네 접근로 같음).
  - 선례 조사 결과: 비율을 **이론적 근거로 정한 논문은 없음** — 실측 자료를 쓰거나(R7 ≈ 59/20/21, RX-12 좌 ≈ 32~33 %·우 ≈ 7~8 %, R26 좌회전 평균 ≈ 20 %) 임의로 정함(RX-7 80/10/10, RX-9·R17 직진 75/회전 25, R15 50/50/0, RX-11 ≈ 39/29/32). 그래서 **국내 기준으로 범위를 정한다**.
  - **좌회전 20 % — 근거 RX-6 29쪽 "기준 5 비보호좌회전"**: "대향직진교통량과 좌회전교통량이 차로별로 <표 2-3>보다 많을 때에는 보호좌회전, 적을 때에는 비보호좌회전으로 운영할 수 있다" — 비보호 조건 "첨두시간 좌회전 교통량은 90대/h 미만", "대향 직진교통량과 좌회전 교통량의 곱이 첨두시간에 직진 차로당 50,000대/시간까지". 우리 설계는 **보호 좌회전(후행 이중좌회전, D-MDP-01)**이므로 수요 수준에서 이 기준을 넘어야 설계가 국내 기준과 맞는다.
  - 대입 결과 (우리 계산, 직진 차로 1개, 네 방향 균형):

    | 비율 | 수준 | 접근로 좌회전 | 대향 직진 × 좌회전 | RX-6 판정 |
    |---|---|---|---|---|
    | 80/10/10 (RX-7) | 저 Y 0.35 | 38대/h | 11,805 | 비보호로 충분 |
    | | 중 Y 0.6 | 66대/h | 34,694 | **비보호로 충분** |
    | | 고 Y 0.8 | 88대/h | 61,678 | 보호 (곱 초과) |
    | **70/20/10** | 저 Y 0.35 | 76대/h | 20,165 | 비보호로 충분 |
    | | 중 Y 0.6 | 130대/h | 59,260 | **보호** |
    | | 고 Y 0.8 | 173대/h | 105,351 | **보호** |

    → 좌회전 10 %면 중수요에서도 보호 좌회전을 둘 근거가 없어 4현시 설계가 기준과 어긋남. 20 %면 중·고수요에서 기준에 맞고 실측 사례(R7·R26 ≈ 20 %)와도 비슷함. RX-7도 4현시 실험에서는 좌회전을 40 %로 올림 — "a four-phase traffic signal configuration to address increased left-turn demand, with left-turn movements set at 40 % and through and right-turn movements at 50 % and 10 %, respectively. This adjustment allowed for more precise left-turn control".
  - **우회전 10 % — 근거 약함(명시)**: 국내 기준 없음. 실측 범위(RX-12 ≈ 7~8 % ~ R7 ≈ 21 %) 안에서 RX-7과 같은 값. 우회전은 Y 계산에서 빠지므로(RX-6 79쪽) 바꿔도 Y·직진·좌회전 교통량은 그대로이고 교차로 총 대수만 달라짐.
  - 저수요에서는 RX-6 기준상 비보호로도 충분하지만 통제된 비교를 위해 **모든 수준에서 같은 현시 설계**를 유지 → 한계 L14.
  - 이전 예시(80/10/10, 아래 "수준별 대수 예시")는 회전 비율 미정 상태의 가정이었음 → 정정.
- **수요 수준 정의 — 지표와 값** (🟢 확정 2026-12-01, 사용자: "이대로 확정", §6-#29; 제안 §6-#25):
  - **지표 = 교차로 포화도 Y (임계 유량비 합)**: RX-6 59쪽 "유입 교통량을 포화교통류율로 나눈 값을 포화도 … 각 현시의 임계 포화도를 전체 신호현시로 더한 값이 교차로 포화도 λ" (= Webster 식의 Y, RX-6 89쪽). RX-12도 같은 지표 — "the summation of critical flow ratios at this intersection are about 0.6 and 0.8 to represent normal and high traffic demand". Y는 **수요와 포화교통류율만으로** 정해지고 신호 시간과 무관하다.
  - **v/c를 쓰지 않는 이유**: R1 3-8쪽 식 3-3 v/c = v·C/(s·g) — **녹색시간 g와 주기 C에 따라** 바뀐다. R22도 용량을 "s × g/C × N"으로 계산. RL·감응·Max Pressure는 주기가 고정되지 않으므로 v/c로는 같은 수요를 같은 값으로 정의할 수 없다 → 수요 수준은 Y로 정의하고, **비교용으로 Webster 신호 시간에서의 v/c를 함께 보고**한다(우리 판단). ※ 이전 제안 "v/c 0.5 / 0.75 / 0.95"(§6-#25 분석 답변)는 이 이유로 Y 기준으로 바꿈.
  - **v/c의 역할** (🟢 2026-12-01, §6-#28): 분석 축은 **Y 하나**. v/c는 수준 표에 **Webster 기준 참고값 한 줄**(0.51 / 0.78 / 0.90)로만 둔다.
    - 남기는 이유: Y 값을 고른 근거가 v/c로 적혀 있음 — R26(< 0.5 최소 녹색 지배, > 1.0 제어기 간 차이 소멸), R1 3-8쪽(< 0.85 안정), RX-6 89쪽(Webster는 v/c 1.0 이하) → 우리 수준이 이 범위 안임을 보이고, v/c로 수준을 쓴 논문(RX-7)과 비교하는 데 필요.
    - 하지 않는 것: 제어기마다 실제 운영된 v/c 분석(D-EVAL-02에서 🔵, 녹색시간 분포 분석이 같은 질문에 답함).
    - 관계: Y(정함) → veh/h(회전 비율·방향 분포·포화교통류율로 계산, SUMO에 넣음) → v/c(특정 신호 계획으로 계산, 보고용). veh/h와 v/c는 Y에서 따라 나오는 값이라 따로 정하지 않는다.
  - **경계의 근거**: R26 "At low demand levels (v/c < 0.5), minimum green times dominate signal operation … when demand substantially exceeds capacity (v/c > 1.0), both RL-based and actuated signal control tend to operate similarly to fixed-time control" / R1 3-8쪽 "volume-to-capacity ratios less than 0.85 are considered undersaturated and typically have sufficient capacity and stable operations. For … 0.85 to 1.00, traffic flow becomes less stable" / RX-6 89쪽 Webster는 "v/c비 1.0이하의 과포화 상태가 아닌 교차로에 적용".
  - **확정 값: 저 Y = 0.35 / 중 Y = 0.6 / 고 Y = 0.8** — Webster 환산(우리 계산, 주기당 손실시간 L = 20초 가정: 4현시 × 출발 손실 3초 + 전적색 2초 × 4): ※ 2026-12-01 정정 — 회전 비율 70/20/10, 최소 녹색 미달 시 **RX-6 90쪽 재배분 절차**(D-EXP-02와 같은 규칙) 적용

    | 수준 | Y | Webster 주기 C₀ = (1.5L + 5)/(1 − Y) → 적용 주기 | 그때의 v/c (임계 이동류) | 근거 |
    |---|---|---|---|---|
    | 저 | 0.35 | 54초 → 최소 주기 60초(최소 녹색 15·5·15·5 + 변환 5 × 4) → 좌회전 녹색 4.8초 < 최소 5초 → 5초 늘려 **65초** | ≈ 0.51 | R26 하한 0.5 위 |
    | 중 | 0.6 | 88초 | ≈ 0.78 | RX-12 "normal" 0.6, R1 안정 구간(< 0.85) |
    | 고 | 0.8 | 175초 | ≈ 0.90 | RX-12 "high" 0.8, R1 불안정 구간(0.85~1.0), 1.0 미만이라 Webster 적용 가능 |

  - **정정 (2026-12-01, §6-#27)**: 이전 표의 v/c 0.53 / 0.78 / 0.90은 Y·C/(C − L)로 녹색을 비율대로만 나눈 값이라 **최소 녹색을 무시**했다. RX-6 90쪽 "하나의 현시라도 최소녹색시간보다 작게 산출되었을 경우 주기가 90초 이하일 경우는 5초씩, 100초이상일 경우는 10초씩 증가시켜가며 현시별 녹색시간을 재배분"을 적용하면(우리 재계산, 90~100초 구간은 RX-6에 없어 5초씩):
    - 80/10/10이었다면: 저 110초·v/c 0.43 / 중 103초·0.74 / 고 176초·0.90 → 저수요가 R26 하한 0.5 아래. (다른 세션 검토에서 발견, 우리가 같은 값으로 재현)
    - 70/20/10: 저만 바뀜(60 → 65초, 0.53 → 0.51), 중·고는 재배분이 필요 없어 그대로 → **Y 0.35를 0.45로 올릴 필요 없음**.
    - 🔵 쓰지 않음: "Webster 주기 유지 + 모자란 현시에만 최소 녹색 보장" — RX-6 90쪽 절차와 다르고, D-EXP-02 Webster 베이스라인이 이미 RX-6 절차를 쓰므로 같은 규칙을 유지.
  - 표현 주의: Y 0.6·0.8을 쓴 선행연구는 **RX-12 한 편**이고 원문은 "normal and high traffic demand"이다.

  - 다른 논문 값(참고): RX-7 v/c 0.37 / 0.54 / 0.80 / 0.95(Synchro, "low, medium, and high"), R22 포화의 0.7 / 1.0 / 1.1 배, R26 0.5~1.05(패턴별 값 미보고). → 우리는 수준마다 **Y, Webster 환산 v/c, veh/h를 모두 보고**한다.
  - 고수요를 v/c > 1(과포화)로 두지 않는 이유: R26(제어 방식 간 차이가 사라짐), RX-6 89쪽(Webster 적용 불가 → 최대 녹색 계산 불가, D-ENV-03).
  - **쉬운 설명 (2026-12-01, §6-#26)**: Y = "한 시간 중 신호가 녹색이어야 하는 시간 비율". 예: 남북 직진 차로에 700대/시가 오고 포화교통류율이 2,000대/시면 이 차량을 다 보내는 데 한 시간의 35%가 녹색이어야 한다. 네 현시의 이 비율을 더한 것이 Y. 현시가 바뀔 때마다 황색·전적색·출발 지연으로 시간이 버려지므로 쓸 수 있는 녹색은 100%보다 적고, **v/c = 필요한 녹색 ÷ 쓸 수 있는 녹색**(예: 주기 175초, 손실 20초 → 쓸 수 있는 녹색 89%, v/c ≈ 0.80 ÷ 0.89 ≈ 0.90). 버려지는 시간은 신호 운영에 따라 달라지므로 수요 크기는 Y로 정하고 v/c는 비교용으로만 쓴다.
  - ~~**수준별 대수 예시** (80/10/10 가정): 교차로 약 1,540 / 2,630 / 3,510대/시~~ → **정정 (2026-12-01)**: 회전 비율 70/20/10 확정에 따라 다시 계산.
  - **수준별 대수** (🟢 계산식·입력값은 RX-6, 계산은 우리, 2026-12-01, §6-#27):
    - 근거: RX-6 59쪽 포화도·교차로 포화도 정의, 78쪽 포화교통류율 "직진차로 … 2,000", "좌회전차로 … 1,800"(pcphgpl), 79쪽 "우회전 전용차로가 제공되어 있는 교차로에서는 우회전은 고려하지 않고 좌회전과 직진에 대해서만 계산한다", 89쪽 Y = 현시별 "임계차로군의 교통량비(교통수요/포화교통류율)"의 합.
    - 식 (이동류마다 1차로, 4현시, 네 방향 균형): **Y = 2 × (0.7V ÷ 2,000) + 2 × (0.2V ÷ 1,800)**, V = 접근로 교통량.

      | 수준 | Y | 접근로 V | 직진 / 좌 / 우 | 교차로 전체 |
      |---|---|---|---|---|
      | 저 | 0.35 | 380 | 266 / 76 / 38 | **1,518대/시** |
      | 중 | 0.6 | 651 | 455 / 130 / 65 | **2,602대/시** |
      | 고 | 0.8 | 868 | 607 / 173 / 87 | **3,470대/시** |

    - 가정(우리): 네 방향 균형(본 실험 방향 분포, 🟡), 포화교통류율은 RX-6 간편법 값 — SUMO 실제 값은 아래 "사전 점검"에서 확인.
- **학습·평가 수요 설계** (🟢 2026-12-01, §6-#25): **수요 수준마다 따로 학습**하고, 검증·테스트 수요는 **같은 수준·같은 방향 분포에서 난수 시드만 다르게** 만든다(학습한 분포 안에서 평가).
  - 이유: 연구 질문은 "각 수요 수준에서 어느 변형이 더 잘 학습하는가"이므로 각 변형이 그 수준에서 최선의 정책을 학습할 기회를 같게 줘야 한다(우리 판단). 수준 간 일반화는 **다른 연구 질문**으로 따로 다뤄지는 주제 — GeneraLight "methods train the TSC policy in a traffic simulator with a traffic flow, and test the solution using the same traffic flow just like playing the same game"(→ 메타 RL로 일반화 연구), R14 "The focus of the research was … how to train a DRL signal control model that could be generalized to new traffic scenarios", R26(학습 패턴 수에 따른 강건성), RX-14(1×~2.25× 범위로 학습 후 범위 밖 수요로 평가).
  - 선례: R24 "trained a new agent for each scenario", R26 Model I(패턴 A로 학습 → 패턴 A 평가는 같은 분포, 10회 반복).
  - R26 결과: 패턴 하나로 학습한 모델은 "generalizes well to demand patterns that are similar … but exhibits reduced performance when applied to substantially different traffic distributions" → 교차 평가 결과는 **학습 수요 설계에 크게 좌우**되므로 주 결과에 섞지 않는다.
  - **보조 후보 — 수준 교차 평가** (🟡 사용자 결정 대기): 수준별로 학습한 모델을 다른 수준의 테스트 수요로도 평가(3 × 3 표). **추가 학습 없이 평가만** 하므로 계산 비용이 작고, "어느 변형이 학습하지 않은 수준에 덜 민감한가"를 보여줄 수 있다. 하지 않으면 한계 L13.
    - **다른 수준을 어떻게 정하나 (🟢 2026-12-01, §6-#26)**: **본 수준 3개(저·중·고)로 3 × 3 교차 평가**한다 — 새 수준을 정의할 필요가 없고(저·중·고는 R26·R1·RX-6으로 근거 확보), 추가 학습 없이 평가만 한다. 각 모델의 주 결과는 학습한 수준에서의 성능이고, 교차 평가는 "학습하지 않은 수준에 얼마나 민감한가"를 보는 보조 결과다.
    - 논문들이 시험 수요를 고른 방식: R26 — 학습 패턴과의 차이(1 − SSIM)를 단계적으로 달리해 선택(0.216에서는 잘 되고 0.603에서는 저하) / RX-14 — "randomly scale … demand between 1× and 2.25× the original demand for each episode"로 학습 후 0.5×~2.5×를 연속 평가, "The gray-shaded areas … indicate demand levels unseen during training" / R17 — 1,000·2,000대/에피소드 두 수준.
    - 🔵 보류: Y를 0.3~0.85에서 촘촘히 훑는 민감도 곡선(RX-14 방식) — 조건이 많아지고 해석이 연구 초점을 가져갈 수 있음(통계·범위 최소화 원칙).
- **수요 생성 방식** (🟢 2026-12-01, §6-#26, 조사 §3.6.13):
  - **학습은 에피소드 여러 개**로 한다(선례: R13 100, R17 100, R15 200, RX-9 501, R26 5,000). **에피소드마다 난수 시드를 바꿔 차량을 새로 발생**시키므로, 같은 수요 수준이라도 차량이 오는 시각·차로별 대수·총 대수가 에피소드마다 달라진다(R26 "stochastic vehicle arrivals introducing minor variations between simulation runs").
  - **도착 과정 = 포아송**: R25 "The majority of research assumes vehicle generation can be modeled as a Poisson process, which relies upon the negative exponential distribution, to model the time between vehicle generation events", R24 "traffic demand following a Poisson process", R23 "Bernoulli process (an approximation to Poisson process)", R4 "generated by Poisson distribution", GeneraLight 합성 Poisson 흐름. SUMO에서는 이동류마다 "초마다 확률 p로 발생"으로 구현. 총 대수는 평균 근처에서 흔들림(예: 고수요 평균 3,510대/시면 약 ±60대, 1표준편차 — 우리 계산). 실측 분포를 쓴 경우(R25 Burr·Inverse Weibull, R7·RX-9 Weibull)는 실측 자료가 있을 때의 선택.
  - **평균 비율은 고정, 발생만 무작위**: 방향 분포·회전 비율의 평균은 수준마다 고정하고, 발생 시각·대수만 무작위로 한다(R23·R26 Model I 방식). 🔵 쓰지 않음 — 비율 자체를 에피소드마다 무작위로 바꾸는 방식(RX-18 "arrival rates of four arms are random in each episode but the sum of them will be a constant", R24 접근로마다 100~1,000대/시 무작위): 학습을 강건하게 하지만(R26) 수요 조건이 또 하나의 변수가 되어 통제된 비교와 맞지 않음. 방향 불균형은 보조 실험(D-EXP-05)으로 따로 다룬다.
  - **에피소드 안 수요는 일정**: "수준"의 정의가 일정한 수요이고, 기준서도 일정한 분석 기간(15분·1시간, R1 6-37쪽) 단위로 분석. 🔵 쓰지 않음 — 시간대별 변동(R22 15분 간격, R8 사인 함수, RX-11 시간마다 증가).
- **수요 정의 조사에 추가 — SUMO 포화교통류율 측정** (🟡 2026-11-30, §6-#16): v/c로 수요를 정의하면 용량(포화교통류율)이 필요한데, SUMO 차량 모델의 실제 포화교통류율은 RX-6 값(직진 2,000·좌 1,800)과 다를 수 있다 → v/c를 veh/h로 바꾸기 전에 **우리 SUMO 교차로에서 포화교통류율을 직접 측정**할지 검토. ※ **우리 추론**, 선례 논문은 수요 정의 조사 때 찾는다. 참고: R15 SL1은 우리 계산(직진 2차로, RX-6 포화교통류율 가정)으로 임계 유량비 합 Y ≈ 0.81이고 평균 속도 2.29 m/s(≈ 8 km/h)로 혼잡.
- **수요와 측정 교통량의 구분** (🟢 근거 보강 2026-12-01, §6-#27): R1 3-5쪽 "Traffic demand represents the arrival pattern of vehicles at an intersection … while traffic volume is the measured departure rate from the intersection" — 과포화되면 실제로 통과한 대수(측정량)는 수요보다 작다. 우리 수요 수준(Y·veh/h)은 **도착 수요**로 정의한 것이고, RL 상태에는 관측할 수 있는 값만 넣는다(총 수요·진입 대기 대수는 넣지 않음, D-MDP-02와 일치).
- **사전 점검 — Webster 고정 신호로 세 수준 확인** (🟢 절차 / 🟡 판정 기준, 2026-12-01, §6-#27): RL 학습 전에 Webster 베이스라인(D-EXP-02)으로 저·중·고를 먼저 돌려, ① 위 "SUMO 포화교통류율 측정"을 함께 하고 ② 수준이 의도한 상태인지 확인한다.
  - 필요한 이유: 수준별 대수는 RX-6 **간편법** 포화교통류율로 계산했고, RX-6 78쪽도 실제 조건에서는 이 값이 달라 "보정하여 사용"한다고 씀 → SUMO에서 값이 다르면 같은 veh/h라도 Y가 달라진다. Webster 실행은 베이스라인으로 어차피 필요하므로 추가 비교가 아니다.
  - 판정 기준(우리 판단): 저수요 — 대기열이 녹색 한 번에 해소 / 고수요 — 대기열이 일부 남아도 계속 늘지 않음(R1 3-8쪽 v/c 0.85~1.0 "traffic flow becomes less stable") / 모든 수준 — 진입 지연(departDelay) ≈ 0, 우회전 대기열이 우회전 차로 길이 안.
- **근거 보충 TODO**: 저·중·고 기준값과 그 근거, 학습·평가 수요 생성 방식의 근거를 이후 논문·자료에서 확보.
- **고려한 대안**: R8처럼 확률 기반 연속 변동 수요 하나로 학습·평가 — 수요 수준별 분석이 불가능해 기각.
- **Reference**: R8 §III 수식 (5)·§IV (반면교사), R15 (Abstract·서론 기여 (5)·¶6-②·§4.3 Table 2), R22, R26, RX-6 29·59·78·79·89·90쪽, RX-7 (4현시 실험 좌회전 40 %), RX-12, R7, R1 3-5·3-8쪽, §3.6.3, §3.6.14, _(기준값 근거 보충 예정)_
- **관련 결정**: D-EXP-03, D-EXP-05, D-ENV-03, D-PROB-06
- **결정일**: 2026-11-28 (범위 합의), 2026-11-29 (수요 설계 원칙 추가), 2026-11-30 (방향 분포 설계 🟢, 수요 정의 조사 과제), 2026-12-01 (회전 비율 🟢, Webster 환산 v/c 정정)

### 2.2 문제 정의 (PROB)

### D-PROB-02. 연구 배경: 도시 교통 혼잡의 경제적·환경적 비용
- **상태**: 🟢 확정 — 단, 정량 수치 보강 필요 (R2, R3 원자료 확인 TODO)
- **결정**: 문제 정의의 출발점(동기)을 "도시 교통 혼잡이 경제적·생태적(환경적) 비용을 유발하므로 신호 제어 최적화가 필요하다"로 둔다.
- **근거**:
  - R8 ¶1: 대도시 인구 증가 → 교통 밀도 증가 → 정체·사고 증가, 신호 협조 최적화는 "economic and ecological reasons" 때문에 필요하다고 서술.
  - 단, R8의 해당 문장에는 **인용이 없음** → 단독 근거로는 약함. 국내 혼잡비용 통계(R2 e-나라지표 도로교통 혼잡비용, R3 한국교통연구원 국가교통비용지표)로 **정량 근거를 붙인다**.
- **고려한 대안**: R8 문장만 인용 — 근거 없는 서술을 재인용하는 것이므로 기각.
- **Reference**: R8 (Introduction ¶1), R2, R3
- **관련 결정**: D-PROB-03
- **결정일**: 2026-11-29

### D-PROB-03. 문제 정의: 기존 신호 제어(고정·감응식)의 한계
- **상태**: 🟢 확정 — 단, 1차 출처(R1 FHWA 매뉴얼) 원문 확인 TODO
- **결정**: 기존 신호 제어를 고정 신호(pre-timed)와 감응 신호(actuated)로 구분하고, 각각의 한계를 문제로 정의한다.
  - **고정 신호**: 시간대별 **과거 교통 데이터**로 미리 정한 페이즈 길이를 사용 → 실시간 수요 변동에 대응하지 못함.
  - **감응 신호**: **현재의 국지적 교통 상황만** 반영 → 장기적·전역적 최적화가 아닌 근시안적 대응.
  - → 실시간 수요 변화에 적응하며 장기 성과를 최적화하는 제어(= 강화학습 기반 적응형 제어)의 필요성으로 연결.
- **근거**:
  - R8 ¶2: "pre-timed control systems are using predefined signal phase lengths based on historical traffic data … actuated control system dynamicity controls the traffic taking only the current and local traffic conditions into account."
  - R8은 이 분류의 근거로 Mousavi et al. 2017(RL 논문)을 인용 → 1차 출처로는 부적절. 신호 운영 방식 분류의 **1차 출처는 FHWA Traffic Signal Timing Manual (R1)** 로 한다 (R8 자체의 참고문헌 [3]도 동일 매뉴얼).
- **고려한 대안**: R8이 인용한 Mousavi et al. 2017을 그대로 재인용 — 2차 출처이므로 기각.
- **Reference**: R1 (1차 출처), R8 (Introduction ¶2)
- **관련 결정**: D-PROB-02, D-PROB-05
- **결정일**: 2026-11-29

### D-PROB-04. 연구 공백 (Research Gap)
- **상태**: 🟡 논의 중 — 공백 주장의 타당성 검증 필요 (2026-11-30: R13 Abstract로 공백 재정의, 정독 후 확정)
- **결정 (잠정)**: R8 ¶4의 공백 주장 구조("대부분의 연구는 단일 알고리즘·단일 설정만 분석한다")를 참고하되, **우리 버전의 공백으로 재정의**한다.
  - 재정의 초안: "DQN 변형(DQN, Double DQN, Dueling DQN) 간 성능 차이가 **교통 수요 수준(저·중·고)에 따라 어떻게 달라지는지**는 체계적으로 검증되지 않았다."
- **근거**:
  - R8 ¶4: "In most of the cases, in the research papers only one type of algorithm is analyzed with a single reward function." — 단, **인용 없는 주장**이며 **2020년 시점** 기준.
  - 이후 R13 (Prastiyanto et al., 2026)이 다중 교차로에서 DQN 변형을 이미 비교 → R8의 공백 주장을 그대로 쓰면 반박 가능.
- **R13 Abstract 확인 (2026-11-30, §6-#17)**: R13의 기여 (1)이 "a comprehensive comparative analysis of four DRL variants in a multi-intersection environment"(DQN, DDQN, Dueling DQN, Dueling DDQN, "under identical multi-intersection conditions") → **"DQN 변형 비교" 자체는 공백이 아니다** (R8도 4종 비교). R13의 공백 축은 다중 교차로 + 이종 차량 + 회전 정책이고, **수요 수준은 축이 아님** — 본문 Table 2 "Number of vehicles in the 1st environment"(총 3,185대, 7차종)만 보이고 수요를 바꾼 실험은 보이지 않음(정독 후 확정).
- **공백 재정의 (🟡 2026-11-30, R13 정독 후 🟢 예정)**: 우리 공백은 다음 세 가지로 좁힌다.
  - ① **수요 수준(저·중·고)에 따른** DQN 변형 간 상대적 우위의 변화 — 핵심 공백
  - ② **단일 독립 교차로**에서 한 요소만 바꾸는 **통제된 비교** (R8은 target network 혼입 정황, R13은 정책·제어 혼입을 스스로 인정 — D-ALG-01)
  - ③ **다중 시드 + 구간 추정**으로 보고 (R8 단일 실행, R13은 10회지만 테스트는 최고 모델 하나 — D-EVAL-01)
  - 서술 시 "DQN 변형 비교 연구는 있으나(R8, R13) 수요 수준을 실험 요인으로 둔 비교는 없다"는 형태로 쓴다.
- **R13 Introduction·Methods (2026-11-30, §6-#18)**:
  - **R13 단일 수요 확정**: Methods "The traffic design will be simulated for 2500 s by generating 3185 vehicles … generated gradually with random routes" → 수요 수준을 바꾼 실험 없음.
  - **변형 하나만 쓰는 연구가 대부분**: R13이 정리한 선행 연구 — Gu [43] DDQN만, Kang [44](= RX-11) Dueling만, Wang & Ni [45]·Kumar [46] Dueling DDQN만. R13 공백 (1) "existing studies predominantly evaluate individual DRL algorithms in isolation" (R8 ¶4와 같은 주장, 둘 다 인용 없음).
  - **서술 초안**: "DQN 변형 간 비교는 R8(단일 교차로)과 R13(다중 교차로) 등 소수이며, 두 연구 모두 **단일 수요**에서 수행되어 **수요 수준을 실험 요인으로 둔 비교는 없다.**"
- **R13 완독 (2026-12-01, §6-#23)**: 끝까지 수요 수준을 바꾼 실험이 없고, R13이 스스로 꼽은 한계(실측 보정, 감지 오류·통신 지연·보행자, 협력 MARL 아님, 회전 안전, 가중치 민감도)와 향후 연구(실제 네트워크, 불확실성, 협력 MARL)에도 **수요 수준은 없음** → R13에 대해 공백 ① 확인 완료.
- **동기 보강 — R26 (2026-12-01, §6-#25)**: "robustness of trained RL models under varying traffic demand conditions has received limited systematic evaluation. Many studies train and test RL models under identical or narrowly defined traffic demand scenarios" → 수요 조건을 바꿔 평가해야 한다는 우리 동기를 뒷받침. 단 R26은 PPO이고 변형 비교가 아니라 공백 ①과 겹치지 않음.
- **R17 확인 (2026-12-01, §6-#30)**: R17(Naeem et al. 2026)은 **DQN 하나**로 보상함수 세 개를 비교한 연구 — "The current study does not propose a new DQN algorithm. Its contribution is the evaluation of a normalized composite reward". 수요는 두 수준(1,000·2,000대/에피소드)이지만 **변형 비교가 없다** → 공백 ①은 R17에 대해서도 유지. R17이 향후 연구로 "multiple random seeds, statistical uncertainty estimates"를 꼽음 → 공백 ③ 지지. 남은 확인: [66] Mao 2023(PDF 확보 필요).
- **검증 TODO**: R17 등 최신 연구에서 "수요 수준별 비교" 공백이 실제로 남아 있는지 확인 후 🟢로 확정 (R13은 확인 완료). **[66] Mao, Li & Li 2023 "A comparison of deep reinforcement learning models for isolated traffic signal control"(단일 교차로 DRL 비교)가 결정적 확인 대상** (2026-12-01). 변형 하나만 쓴 연구 중 수요를 바꿔 본 것이 있는지는 Gu 2020·Kumar 2024·Wang & Ni 2024 확보 시 확인 (§4). → **R17 확인 완료 (2026-12-01, 공백 유지)**
- **고려한 대안**: R8의 공백 문장을 그대로 사용 — 시점이 지났고 반례(R13)가 있어 기각. / "DQN 변형 비교가 부족하다"를 공백으로 씀 — R8·R13이 반례라 기각 (2026-11-30).
- **Reference**: R8 (Introduction ¶4), R13 (Abstract·서론 ¶6·공백 (1)·기여 (1)·Methods 2500 s/3185대·Table 2 — 검증 완료)
- **관련 결정**: D-PROB-01, D-EXP-01, D-PROB-05, D-ALG-01, D-EVAL-01
- **결정일**: 2026-11-29 (잠정), 2026-11-30 (R13 근거로 공백 ①②③ 재정의, §6-#17)

### D-PROB-05. 연구 목적 문장의 구조
- **상태**: 🟢 확정 (문장 틀) — 세부 변수 확정 시 문구 갱신
- **결정**: 연구 목적은 "**[환경]**에서 **[알고리즘 집합]**의 성능을 **[실험 조건]**별로 **[평가 지표]** 관점에서 비교·분석한다"의 구조로 서술한다.
  - 현재 초안: "단일 교차로 환경에서 DQN, Double DQN, Dueling DQN의 신호 제어 성능을 저·중·고 교통 수요 조건별로 비교하고, 수요 수준에 따른 알고리즘 간 상대적 우위의 변화를 분석한다."
  - ※ "단일 교차로"는 아직 확정되지 않은 환경 결정(D-ENV)에 종속 — 초안 표현임.
- **연구 질문의 동기 선례 (2026-11-30, §6-#17)**: R13 Abstract "algorithm performance is strongly influenced by traffic policy design and environmental complexity", 결론 "Among the evaluated models, **no single algorithm dominates all metrics**." → **조건에 따라 DQN 변형의 순위가 달라진다**는 관찰이 이미 있으므로, "수요 수준에 따라 상대적 우위가 바뀌는가"를 묻는 우리 목적 문장의 동기가 된다 (R13이 바꾼 조건은 회전 정책이지 수요가 아님 → D-PROB-04 공백 ①).
- **서론 서술 계획 (메모, 2026-11-30, §6-#18)**:
  - 구성: 배경(혼잡 비용) → 기존 신호 제어(고정·감응)의 한계 → DRL → DQN과 변형(목적은 원논문으로, D-PROB-08) → **공백을 번호 매겨 제시** → **기여를 번호 매겨 제시**. R8·R13 서론이 공통으로 이 흐름.
  - **위치 설정 — "통합"이 아니라 "분리"**: R13은 "By integrating these various factors"(다중 교차로·이종 차량·회전 정책)를 내세우다 회전 정책과 제어 효과를 분리하지 못함("combined effect"). 우리는 **요인 하나(수요 수준)만 바꾸고 나머지를 고정**하는 통제 설계임을 서론에서 명시한다.
- **근거**: R8 ¶5의 목적 서술 구조 — 환경(single intersection) × 알고리즘(DQN 4종) × 비교 축(objective function 6종) × 평가 관점(waiting time, halting vehicles, CO₂)을 한 문장에 명시.
- **고려한 대안**: 없음 (서술 형식에 관한 결정)
- **Reference**: R8 (Introduction ¶5), R13 (Abstract·Conclusion — 동기; 서론 구성·"integrating" 대비)
- **관련 결정**: D-PROB-01, D-PROB-04, D-EXP-01
- **결정일**: 2026-11-29

### D-PROB-06. 가설 후보: Dueling DQN은 저수요 조건에서 상대적으로 유리하다
- **상태**: 🟡 논의 중 — 가설 후보 등록, 추가 근거 확보 후 확정
- **결정 (잠정)**: "교통 수요가 낮은 조건에서는 Dueling DQN이 다른 변형보다 상대적으로 유리할 것이다"를 가설 후보로 둔다.
- **근거 (논리)**:
  - R12 (원논문): Dueling 구조는 상태 가치 V(s)를 행동과 분리해 학습하므로, **행동 선택이 환경에 큰 영향을 주지 않는 상태가 많을 때** 유리하다.
  - R8 §II-D: 교통 제어에서는 "교통 수요가 없는 기간에는 신호를 바꿀 필요가 없다는 것을 모델이 학습해야 한다"며 Dueling의 적합성을 설명. R8 결론에서도 Dueling 구조의 이점이 교통량이 없는 기간의 불필요한 신호 변경 회피에 중요하다고 서술.
  - 저수요 구간 → 어떤 페이즈를 선택해도 결과가 비슷한 상태가 많음 → Dueling의 이점이 드러날 가능성.
- **한계 / 검증 TODO**:
  - R8은 수요 수준별로 알고리즘을 비교하지 않았으므로 이 가설을 **직접 지지하는 실험 근거는 아직 없음**. R8 결과에서는 D3QN이 최우수였고 Dueling 단독은 DQN과 비슷한 수준.
  - **R8 §IV Table II (2026-11-29 추가)**: 전체 평균에서 **Dueling ≈ DQN**(대기시간 40.31 vs 39.97초, 정지 차량 4.222 vs 4.126) → 가설을 **지지하지 않음**. 다만 R8의 DQN·Dueling은 둘 다 target network가 없었을 정황(D-ALG-01)이 있고 단일 수요·단일 평가라, Dueling 구조 자체의 효과로 해석하기도 어렵다 → **지지도 반박도 아닌 약한 반대 정황**으로 기록.
  - R8 §V S3: "The benefits of the Dueling DQN architecture is crucial to avoid signal cycle changes during traffic-free periods" — §II-D의 논리를 결론에서 사실처럼 서술했으나 **무수요 구간 실험이 없어 검증되지 않은 주장**이다. → 우리가 정량 검증할 대상.
  - R8 결론(§V)의 **정성적 관찰**: WCTMax로 학습한 모델이 **SUMO GUI로 관찰했을 때** 고수요에서는 현재 쓰이는 고정 주기와 비슷하게, 저수요에서는 도착 차량을 고려해 더 빠르게 전환함 ("in the case of high traffic demand act in a similar way to the currently used fix period length cycle settings, but in the case of low traffic, it makes faster phase changes by taking into account the arriving vehicles") → **수요 수준에 따라 정책 행동이 달라진다**는 단서. 수요 수준별 분석(D-EXP-01, D-PROB-04)의 동기를 약하게 지지 (정량 근거는 아님).
  - 다른 논문(R13, R17 등)의 수요별 결과로 지지·반박 근거를 수집한 뒤 확정.
  - **R13 Abstract (2026-11-30)**: 오프라인 테스트 Case 2에서 Dueling DQN이 구급차 대기시간 167.6 → 42.2초(−74.83%)로 강점, 결론 "Dueling DQN shows strong reward and ambulance-priority performance"이나 "no single algorithm dominates all metrics". 단일 수요(로 보임)라 **수요 수준별 가설은 직접 검증 불가** → R13 Results 정독 때 Dueling의 강점이 어떤 조건(Case)에서 나왔는지 확인.
  - 반대 방향 가설(예: 고수요에서 과대추정 문제가 커져 Double DQN이 유리)도 함께 검토할 것.
- **⚠️ 가설이 지지되지 않을 위험 요인** (2026-11-30 추가):
  - **행동 수가 적음** (2026-12-01 보강: R13은 행동 20개, 우리는 2개): R12(원문 확인) "with 5 actions, both architectures converge at about the same speed. However, when we increase the number of actions, the dueling architecture performs better than the traditional Q-network." R13도 "Dueling DQN tends to exhibit improved performance compared to DQN when the action space is expanded." → 우리 행동은 2개라 Dueling의 이점이 작게 나타날 수 있다.
  - **저수요에서 최소 녹색이 지배**: R26(원문 확인) "At low demand levels (v/c < 0.5), minimum green times dominate signal operation and limit the effectiveness of adaptive control strategies." 우리 직진 최소 녹색 15초(D-ENV-03)가 저수요에서 정책 간 차이를 가릴 수 있다 → 저수요의 v/c 정의(D-EXP-01)와 함께 고려.
  - R13 Methods(2026-12-01)도 Dueling을 R12대로 "especially in situations where aₜ do not have a significant impact on the E … tends to exhibit improved performance compared to DQN when the action space is expanded"로 설명하고, R13의 행동은 20개 → R13에서 Dueling이 강했던 결과(Abstract "strong reward")가 **우리 2행동 환경으로 옮겨진다고 기대하기 어렵다**. Results 정독 때 R13 Dueling 강점의 크기를 확인.
  - **R13 Results (2026-12-01, §6-#22)**: 행동 20개인 R13에서도 Dueling 효과는 **학습 목표인 보상에서만** 보이고(Case 2 보상: Dueling 계열 −3,876·−4,001 vs 비Dueling −4,329·−4,272, Welch t ≈ 2.9~3.1 — **우리 계산**, 다중 비교 보정 없음) **교통 지표(평균 대기시간·속도)에서는 일관된 패턴이 없다**. → 행동 2개인 우리 환경에서는 효과가 더 작을 가능성(위험 요인 보강). 보상과 교통 지표의 결과가 다를 수 있으므로 가설은 **교통 지표**로 검정한다(D-EVAL-02 "보상은 진단용").
  - → 가설이 기각되더라도 "왜 기각되었는가"를 위 두 요인으로 해석할 수 있도록 결과 분석 계획에 포함한다 (D-PROB-07 ④).
- **하위 가설 H6-a (🟢 2026-11-29)**: "저수요 조건에서 Dueling DQN은 다른 변형보다 **불필요한 페이즈 전환이 적다**." — 가설의 **메커니즘**(R12 원리, R8 S3 주장)을 직접 측정 가능한 형태로 바꾼 것.
  - 측정: 저수요 조건에서 알고리즘별 **페이즈 전환 횟수**와 **불필요한 전환 횟수**를 비교 (D-EVAL-02). 불필요한 전환의 정의(예: 현재 녹색 방향에 대기 차량이 있는데 대기 차량이 없는 방향으로 전환)는 🟡.
  - 의의: R8이 주장만 하고 검증하지 않은 메커니즘을 정량 검증 → 기여점 후보.
- **Reference**: R12 (원리, 행동 수 효과), R8 §II-D·§V S3 (교통 맥락 해석, 미검증 주장), R13 (행동 공간 확장 시 Dueling 우위), R26 (저수요 최소 녹색 지배)
- **관련 결정**: D-PROB-01, D-EXP-01, D-ALG-01, D-EVAL-02, D-ENV-03, D-MDP-01
- **결정일**: 2026-11-29 (잠정), 2026-11-30 (위험 요인 추가)

### D-PROB-07. 결론·논의 작성 원칙
- **상태**: 🟢 확정
- **결정**: 최종 보고서의 결론·논의는 다음 원칙으로 쓴다.
  - 문장 선례 (R17, 2026-12-01, §6-#30): "The comparison is limited to the reported demand realization and does not establish general superiority across other traffic conditions", "Its main benefit is the ability to provide a tunable compromise … under the tested conditions" → 원칙 ①(실험 범위 안에서만 주장)을 문장으로 쓰는 예.
  - ① **실험 범위 안에서만 주장**한다 — 실험하지 않은 대상(다른 교차로 구조, 다른 과업 등)으로 일반화하지 않는다.
  - ② **한계(Limitations) 절을 따로** 두고, 단일 교차로·시뮬레이션·수요 생성 방식 등 설계상 한계를 명시한다.
  - ③ **정성 관찰과 정량 근거를 구분**해서 쓴다 — 시각적 관찰은 관찰로 표시하고, 수치·통계로 확인한 결과와 섞지 않는다.
  - ④ 메커니즘 주장(예: "Dueling이 불필요한 전환을 줄인다")은 **측정한 경우에만** 결론으로 쓰고, 측정하지 않았으면 가설·해석으로 표시한다.
- **근거 (R8 §V 반면교사)**:
  - S2: "learning dynamics of the D3QN model represent a major advance … as shown in Table II., so it can be used well to train additional routing agents" — 학습 동역학 주장의 근거로 평가 평균표를 들고, 차이가 작고 통계가 없는데 "큰 진전"이라 하며, 다루지 않은 routing 에이전트로 일반화.
  - S3: Dueling의 무수요 구간 이점을 실험 없이 결론으로 서술.
  - S5: SUMO GUI 관찰을 정량 근거 없이 결론에 포함.
  - S6: "unpredictable in some cases"라고 하면서 사례·데이터 미제시. R8에는 한계·향후 연구 절이 없음.
- **근거 추가 — R15 §4·§5 (2026-11-30, §6-#16)**: 결론 "The more complex the environment, the better the performance of our model"은 단일 교차로 결과에서 단조롭지 않다 — Q-learning 대비 통행시간 개선이 SL1 −2.6% → SL2 −8.4% → SL3 −4.5%. 게다가 세 조건은 총 수요도 달라(4,000/3,200/3,000 veh/h, D-EXP-05) "복잡도" 효과를 분리할 수 없고, 모두 단일 실행. → 원칙 ①·③의 사례.
- **좋은 예 — R13 (2026-11-30, §6-#17)**: "The interpretation of small performance differences among DRL variants has been revised to **avoid overclaiming algorithmic superiority when the margins are narrow**." 결론도 "no single algorithm dominates all metrics", 적응형 베이스라인에는 "remain competitive"로 표현, Case 2 개선을 "combined effect of DRL-based control and a less restrictive traffic policy"로 한정 → 원칙 ①·③의 직접 선례. (심사 과정에서 보강된 문구로 보임 — §6-#17)
- **근거 추가 — R13 Results (2026-12-01, §6-#22)**:
  - 반면교사 (원칙 ④): Dueling 성능을 구조 덕분이라 하고 "standard DQN tends to overestimate Q-values"라고 쓰지만 **Q값을 측정하지 않음**. "the state space size in Case 2 is smaller"라고 하지만 두 Case의 상태 정의는 **같은 8개 변수**. → 메커니즘 주장은 측정으로 뒷받침한다: Double의 과대추정 감소는 과대추정 측정(D-EVAL-02 진단 후보), Dueling의 효과는 H6-a(불필요한 전환) 측정.
  - 좋은 예 (서술 방식): 온라인 결과 "the algorithms should be interpreted as having comparable performance under this testing setting rather than as one method clearly dominating all others", 구급차 결과 "should be interpreted as trends within this offline testing scenario rather than a definitive ranking of algorithm superiority"(표본이 적을 때), "combined effect", 기여 (4) "performance observed during training does not necessarily generalize to deployment conditions" → 차이가 편차 안이면 "구분할 수 없음"으로 쓰고, 표본이 적은 결과는 경향으로 쓴다.
- **세부 원칙 — 한계 절은 영역별 점검표로 쓴다** (🟢 2026-12-01, §6-#23): R13 한계 절의 형식("First … Second … Finally" + 향후 연구)은 좋은 예지만 **환경 현실성 위주**라, 지금까지 찾은 R13의 문제(단일 수요, 학습 데이터·같은 시뮬레이션으로 평가, 최고 모델 선택, 검정 없음, 약한 고정 신호 기준선, 공유 하이퍼파라미터, 좌측통행·직좌 동시신호의 일반화)가 **한계로 적히지 않았다**. → 우리 한계 절은 **환경 / 수요 / 알고리즘·하이퍼파라미터 / 평가 / 일반화** 다섯 영역을 모두 점검해 쓴다(현재 L1~L12). 민감도·보조 실험(D-EXP-04 Δt, D-EXP-05 불균형)은 R13처럼 "a limited sensitivity analysis rather than a complete robustness study"의 성격으로 서술한다.
- **세부 원칙 — 초록·결론에도 Results의 단서를 붙인다** (🟢 2026-12-01, §6-#23): R13 Results는 구급차 결과를 "trends … rather than a definitive ranking"(구급차 5대, 최고 모델 하나)이라 했는데, 결론·초록은 "Dueling DQN shows strong … ambulance-priority performance", "−74.83%"로 강조(반면교사). 반면 결론의 "**under the evaluated simulation settings**"는 범위를 한정한 좋은 예. → 초록·결론에 쓰는 수치에는 표본 수·선택 방식·편차 등 Results의 단서를 함께 적는다.
- **Reference**: R8 §V (반면교사), R15 §4.5·§5 (반면교사), R13 (Statistical reporting·Abstract·Conclusion — 좋은 예; Results — 측정 없는 메커니즘 주장 반면교사·신중한 서술 좋은 예; Limitations·Conclusion — 한계 형식 좋은 예·빠진 한계 반면교사·결론 강조 반면교사)
- **관련 결정**: D-PROB-05, D-PROB-06, D-EVAL-01
- **결정일**: 2026-11-29

### D-PROB-08. 배경 절(RL·DQN 이론) 인용 계획
- **상태**: 🟢 확정 (2026-11-30)
- **결정**: 보고서의 배경 절(강화학습, Q-learning, DQN, Double DQN, Dueling DQN)은 **1차 출처**로 서술하고, 응용 논문(R8 §II, R15 §2)의 배경 서술은 인용하지 않는다.

  | 배경 절 내용 | 인용할 1차 출처 |
  |---|---|
  | RL 일반 (정의, 시행착오, 지연 보상, 정책, α·γ) | RX-20 Sutton & Barto 2018 |
  | Q-learning 식과 성질 (model-free, value-based, off-policy) | R9, RX-20 |
  | DQN (경험 재생 + target network) | R10 |
  | Double DQN | R11 |
  | Dueling DQN | R12 |
  | 교통 분야 RL 입문 (필요 시) | RX-21 Abdulhai & Kattan 2003 |

- **근거**:
  - R8 §II: DQN 수식에서 target network 누락, target network를 Double DQN의 기여처럼 서술, Dueling 출력 수 서술 오류 (D-ALG-01, R8 노트).
  - R15 §2 (2026-11-30): RL 정의를 스마트그리드 가격 논문 [31]로, 정책 정의를 로봇 축구 논문 [35]로 인용하는 등 오인용이 많고, Sutton & Barto의 제목도 틀리게 표기([36]). "Receiving states and actions as input"처럼 DQN 입력 서술도 부정확 (DQN 입력은 상태, 출력이 행동별 Q값 — R10). DQN 두 가지 변경 서술은 R10 Methods 문장을 거의 그대로 옮긴 것 → 인용하려면 R10을 직접 인용.
  - **R13 서론 (2026-11-30, §6-#18)**: 오인용이 R15보다 심함 — 신경망 효과에 [25] "Speech enhancement using progressive learning-based convolutional recurrent neural network", 정책 기반 RL 정의에 [31] "Policy-based reinforcement learning for time series anomaly detection", 운전자 우울에 [8] "Congestion prediction for large fleets of mobile robots", 가치 기반 정의에 [30] 다중 에이전트 가치 보정 논문, Q값 설명에 [34] 협력-경쟁 실험 논문. [1]은 연도(2009)와 DOI(2022) 불일치.
  - **변형 목적의 오서술 (R13)**: "DQN learning performance … can lead to overestimate bias [40]. Double DQN (DDQN) and Dueling DQN were introduced to address this issue [41,42]" → **Dueling은 과대추정 해결용이 아님**.
- **세부 원칙 — 각 변형의 목적은 원논문으로** (🟢 2026-11-30): 배경 절과 가설(D-PROB-06)에서 변형의 목적은 원논문 기준으로만 서술한다.
  - Double DQN (R11): max 연산자로 인한 **과대추정 편향 완화** — 행동 선택(온라인)과 평가(target) 분리.
  - Dueling DQN (R12): **상태 가치 V(s)와 행동 이점 A(s,a)를 분리**해, 행동 선택이 결과에 큰 영향을 주지 않는 상태가 많을 때 상태 가치를 더 잘 학습 — 과대추정 해결이 목적이 아님. 우리 가설 D-PROB-06의 논리가 이 원리에 기대므로, 응용 논문의 오서술을 가져오면 가설 논리가 틀어진다.
- **고려한 대안**: 응용 논문의 배경 서술을 재인용 — 오류·오인용이 전파되므로 기각.
- **Reference**: R9, R10, R11, R12, RX-20, RX-21 (1차 출처) / R13 서론 (반면교사, 2026-11-30) / R8 §II, R15 §2 (반면교사)
- **관련 결정**: D-ALG-01, D-PROB-07
- **결정일**: 2026-11-30

### D-PROB-09. 재현성 보고 원칙
- **상태**: 🟢 확정 (2026-11-30)
- **결정**: 보고서(부록 포함)에 **다른 사람이 실험을 그대로 다시 돌릴 수 있을 만큼** 설정을 모두 적는다. 최소 기재 항목:
  - 선례·반면교사 (R17, 2026-12-01, §6-#30): 코드·SUMO 네트워크·경로·설정 파일을 Zenodo에 공개("publicly available in Zenodo"), 설정 표(Table 2)에 SUMO 버전·시드까지 기재 — 좋은 선례. 반면 **target network 사용 여부와 ε 스케줄이 없음**("according to the exploration strategy used during training") → 이 두 항목을 우리 기재 목록에서 빠뜨리지 않는다.

  | 항목 | 기재 내용 |
  |---|---|
  | 네트워크 | 세 알고리즘 각각의 층 구성·크기·활성화 함수·초기화, Dueling의 V·A 분기 위치 |
  | 상태 | 변수 목록, 단위, 정규화 방식, 입력 차원 |
  | 보상 | 수식, 차량별 값을 합치는 방식(합계/평균), 시간 단위(시뮬레이션 1초 / 결정 1회), 판정 임계값, **에피소드 보상의 합산 단위(결정별 합 / 평균), 정규화 여부·방식** (2026-12-01 추가) |
  | 하이퍼파라미터 | 학습률, γ, ε 스케줄, 재생 메모리 크기, 학습 시작 전 채우는 크기, 배치, target 업데이트 주기, 학습 step 수 — **표와 본문이 일치하는지 확인**, **step의 단위(결정 1회 / 시뮬레이션 1초) 명시** (2026-12-01 추가) |
  | 환경 | SUMO 버전, 시뮬레이션 step 길이, 에피소드 길이, 종료 처리, 수요 생성 방식, **황색·전적색 길이, 우회전 처리(junction 유형·`jmStopSignWait`), 차종·차량 파라미터, 회전 비율** (2026-12-01 추가), **도착 과정(포아송), 워밍업·측정·정리 구간 길이, 텔레포트 설정, 남은 차량 처리** (2026-12-01 추가) |
  | 반복 | 시드 목록, 반복 횟수, 신뢰구간 산출 방식 (D-EVAL-01) |
  | 실행 환경 (2026-11-30 추가) | CPU/GPU, RAM, OS, Python·딥러닝 프레임워크·SUMO 버전, 실행 1회당 학습 시간, 메모리 사용량 |
  | 공개 (2026-11-30 추가) | 코드, 설정 파일, 수요(route) 파일, 시드 목록을 저장소로 공개 |

- **근거** (반면교사):
  - R15: 단일 교차로 네트워크 미공개 (§3.3 "The network structure of single-intersection case is not presented here"), 보상의 차량별 합산 방식과 Wₘ 단위 미기재, Table 1 학습률 α = 0.9(Adam 학습률로는 비정상), ε 서술이 본문("gradually increase until equals to 1")과 Table 1(0.1)에서 모순.
  - R8: 정규화 방식(0~10) 외 세부·시드 미기재, target network 주기를 "in Double DQN"으로만 기재 (D-ALG-01).
  - RX-3: 소수 시드·점추정 보고로는 결론이 뒤집힐 수 있음 (D-EVAL-01 (a)).
  - **R15 §4 (2026-11-30, §6-#16)** — 좋은 예: Table 7과 본문에 학습 시간(단일 6시간·다중 25시간), 메모리(51 MB·500 MB), CPU(Core M-5Y71 1.20 GHz)·RAM 8 GB, "Python 3.6 and Tensorflow 1.0.0" 공개 → **실행 환경 항목 추가**. 반면교사: "All data and program files included in this study are available upon request to the corresponding author" → **코드·설정·수요 파일 공개 항목 추가**.
  - **R13 (2026-11-30, §6-#17)** — 좋은 예: "The data supporting the findings of this study are publicly available in the Zenodo repository" + "Code availability" 절에서 코드도 Zenodo DOI(10.5281/zenodo.19739168)로 공개 → "공개" 항목의 선례.
  - **R13 Results (2026-12-01, §6-#22)** — 반면교사: Table 4 최고 보상(예: Dueling DQN −5,075)과 Fig. 4 축 범위(곡선이 약 −1.2×10⁴에서 평탄), 본문 "highest average reward per episode … −1.16 × 10⁴"가 서로 맞지 않아 **보상의 합산 단위를 알 수 없다**(우리 판독). 또 보상을 이동 통계 z-score로 정규화했다면 Case 간 보상 비교(약 35%)도 해석하기 어렵다. Table 7 "training time"도 정의("the time it takes for the algorithm to reach its optimal condition")·하드웨어가 불명확 → 보상 합산 단위·정규화, 학습 시간 정의를 명시한다.
  - **세부 원칙 — 코드를 공개해도 핵심 설정은 본문에 적는다** (🟢 2026-12-01, §6-#19): R13은 코드를 공개했지만 본문에 황색·전적색 길이, ε 감소의 step 단위, SUMO 버전, 경로 생성 시드, 베이스라인 녹색 규칙이 없다 → 독자가 코드를 열지 않으면 결과를 해석할 수 없다. 우리는 위 표의 항목을 **보고서 본문(또는 부록)에 모두 적고**, 코드 공개는 추가로 한다.
  - **RX-3 NeurIPS 체크리스트 반영 (2026-12-01, §6-#24)**: 위 표에 더해 **하이퍼파라미터를 어떻게 골랐는지**("how they were chosen" — 한계 L12와 연결), **데이터 분할**(학습·검증·테스트 수요), **오차 막대의 기준**(시드 단위 95% 신뢰구간)을 적는다. 계산 자원·라이선스·한계는 이미 항목에 있음.
  - **보고서 형식 (2026-12-01, §6-#23)**: R13의 back matter(Data availability, Code availability, Author contributions, Funding, Competing interests)를 참고해, 우리 보고서에 **데이터·코드 공개 위치**와 (선택) **팀원별 역할**을 적는다. 다른 논문의 그림·표를 재사용하면 라이선스를 확인해 출처를 표기한다 — R13은 CC BY 4.0, `references/papers/LICENSES.md`에 등록(2026-12-01).
- **고려한 대안**: 본문에 주요 값만 기재 — 위 두 논문처럼 재현이 불가능해지므로 기각.
- **Reference**: R15 §3·Table 1 (반면교사), R15 §4.5·Table 7 (실행 환경 공개 — 좋은 예)·Data Availability (반면교사), R13 Data·Code availability (공개 — 좋은 예), R8 §III·Table I (반면교사), RX-3
- **관련 결정**: D-PROB-07, D-ALG-01, D-EVAL-01, D-MDP-02, D-MDP-03
- **결정일**: 2026-11-30 (§6-#15), 2026-11-30 (실행 환경·공개 항목 추가, §6-#16)

### 2.3 시뮬레이션 환경 (ENV)

### D-ENV-01. 교차로 기하구조와 차로 구성
- **상태**: 🟢 확정 — **2026-12-01 차로 구성 변경**(2차로 → 3차로, 사용자 결정, §6-#21), 근거 조사 §3.6.10
- **결정**: 4갈래 단일 교차로. 각 유입로는 **3개 차로**로 구성한다 (안쪽부터):
  - 1차로: **좌회전 전용 차로**
  - 2차로: **직진 전용 차로**
  - 3차로: **우회전 전용 차로**
  - ~~이전 결정 (2026-11-29): 왕복 4차로, 유입로 2차로 = 좌회전 전용 + 직진·우회전 공용~~ → 근거 확인 결과 변경 (아래 "차로 구성 변경" 참고). 유출 차로 수·차로 길이는 기하구조 설계 때 결정.
- **차로 구성 변경의 근거** (🟢 2026-12-01, §3.6.10):
  - **RX-6 79쪽 (국내 1차 기준)**: "기본적으로 회전 이동류가 직진이동류와 함께 차로를 이용토록 하는 것은 교차로에 운영상 비효율적이기 때문에, 소통 효율의 증진과 합리적인 신호운영을 위해서는 각각의 이동류에 전용차로를 제공토록 해야 한다." 또 신호시간 계산은 "각각의 이동류가 전용차로를 갖고 전용현시에 의해 운영될 때만 정확한 결과를 산출" → **이동류별 전용 차로**가 기준의 권장 형태이며 계산도 정확해진다.
  - **RX-6 79쪽 (계산 방식)**: "우회전 전용차로가 제공되어 있는 교차로에서는 우회전은 고려하지 않고 좌회전과 직진에 대해서만 계산한다" → 수요 수준(v/c)·Webster를 직진·좌회전만으로 정의할 수 있다(D-EXP-01).
  - **좌회전 전용 차로는 페이즈 구성 때문에 필수**: RX-6 83쪽(공용 차로이면 직좌 동시신호·비보호만 가능), R1 4-9쪽 §4.3.2 보호 좌회전 "An exclusive left-turn lane is typically provided with this phasing".
  - **공용 차로의 막힘 문제**: RX-6 30쪽 "직진·우회전 공용차로에 … 우회전 대기차량으로 인해 신호를 따르는 다른 차량의 진행을 방해", R1 3-3쪽 "the ability for through vehicles in shared lanes to bypass right-turning vehicles that are waiting …" 제약 → 우회전 전용 차로면 적색 우회전이 직진 대기열과 섞이지 않는다.
  - **선례 (§3.6.10)**: 유입 3차로가 가장 흔함 — 좌 + 직 + 우 전용: RX-11, RX-22("three lanes (right, through, and left)"), RX-19(유입 12차로), RX-23("A typical configuration includes designated lanes for left-turn, through, and right-turn movements"), RX-10 / 좌 + 직 + 직·우: R15, R16, RX-12, R24 (b). 이전 2차로 구성은 RX-7 하나가 거의 유일.
  - **정정**: 이전 근거 "팀 판단: 국내 도시부 교차로에서 보편적인 구성"은 **출처가 없는 문장**이었음 → 삭제하고 위 기준서 근거로 대체 (2026-12-01).
- **근거 (기존, 유지)**:
  - 좌회전 전용 차로와 보호 좌회전 페이즈를 포함해야 현실적인 신호 운영(D-MDP-01의 직진–좌회전 순환)을 다룰 수 있다 (팀 판단 — 위 RX-6 83쪽·R1 4-9쪽으로 뒷받침).
  - R8(§III)은 직진·우회전만 허용하고 좌회전을 제외 → 상충 이동류가 적은 단순화된 환경. 우리는 좌회전을 포함해 이 단순화를 보완한다.
  - **R15 ¶6-③ (2026-11-30 추가, 첫 논문 근거)**: "the traffic signal phase setting in some of the previous works [19, 22–26] is too simple to represent a real road environment, which consists only two phases." → 좌회전을 포함한 4페이즈 구성이 필요하다는 근거.
  - **RX-6 국내 편람 83쪽 (2026-11-30 추가)**: "좌회전 전용차로가 제공되는 경우에는 어떤 형태의 좌회전 방식을 적용하여도 무방하다. 하지만, 직진/좌회전 공용차로로 되어 있는 경우에는 분리 좌회전(직좌 동시신호), 비보호좌회전 방식 중 하나를 선택" → **좌회전 전용차로**를 두었기 때문에 우리의 후행 이중좌회전(D-MDP-01)이 기준상 허용된다.
  - 차로 구성 선례 (원문 확인): RX-7 Elharoun 2025 "two lanes each. The right lane is designated for through traffic, and the left lane is reserved for left turns" (우리와 가장 가까움) · R26 "a dedicated left turn lane in both directions … All left turns in the network have protected only phases" · R24 "one incoming lane is reserved for … protected, left turns" · R15 "a left-only lane, a straight-only lane, and a straight-right lane".
  - **설계 메모 (2026-11-30)**: R1 §4.4는 후행 좌회전에서 "if a left-turn bay does not exist or is relatively short, then queued left-turn vehicles may block the inside through lane" → SUMO 모델에서 **좌회전 차로 길이를 고수요 대기열보다 충분히 길게** 둔다 (실험 가정 A2). 구체 길이는 기하구조 설계 시 결정.
- **세부 결정 — 우회전 처리** (🟢 2026-12-01 확정, §6-#18·#20·#21, 조사 §3.6.9): ~~직진·우회전 공용 차로의~~ **우회전 전용 차로의**(2026-12-01 차로 구성 변경) 우회전 차량은 **ⓑ 같은 접근로 직진 녹색에서는 진행, 적색에서는 정지선에서 일시정지한 뒤 상충 차량이 없을 때 진행**한다. 우회전 삼색등은 두지 않는다. 모든 제어기(RL 3종·베이스라인)에 같은 규칙을 적용한다.
  - 후보였던 것: ⓐ 신호 연동(직진 녹색에만 우회전) / **ⓑ 적색에도 일시정지 후 허용 (채택)** / ⓒ 상시 허용(신호 무관).
  - **근거 1 — 국내 1차 기준 (RX-6 15~16쪽 "신호의 종류 및 의미")**:
    - 녹색: "차마는 직진 또는 우회전할 수 있다."
    - 적색: "차마는 우회전하려는 경우 정지선, 횡단보도 및 교차로의 직전에서 정지한 후 신호에 따라 진행하는 다른 차마의 교통을 방해하지 않고 우회전할 수 있다." 단 "우회전 삼색등이 적색의 등화인 경우 우회전 할 수 없다."
    - → 국내에서는 **우회전 삼색등이 없으면 ⓑ가 기본 규칙**이다.
  - **근거 2 — 우리 모델에는 우회전 삼색등 설치 사유가 없음 (RX-6 30쪽)**: 설치 조건은 "보행자와 우회전 차량 간의 상충이 빈번한 경우", "1년 동안 3건 이상의 우회전 차량에 의한 사고", "대각선 횡단보도가 운영되는 경우나 좌측에서 접근하는 차량에 대한 확인이 어려운 경우"이고, 목적은 "우회전 차량과 보행자의 상충을 예방" → 보행자를 모델링하지 않고(A1) 사고·시거 문제도 없는 우리 모델에는 해당 사유가 없어 삼색등을 두지 않는다 → ⓑ가 적용된다.
    - ~~우리는 직진·우회전 공용 차로이므로 삼색등이 없는 것이 기준에 맞고~~ → 정정 (2026-12-01): 차로 구성을 우회전 **전용** 차로로 바꿔 "공용 차로라서 설치 불가" 논리는 더 이상 성립하지 않음. 설치 **사유가 없어서** 두지 않는 것으로 근거를 바꿈.
  - **근거 3 — 시뮬레이터가 그대로 지원 (RX-24, SUMO 문서 원문 확인 2026-12-01)**: 노드 유형 `traffic_light_right_on_red` — "The junction is controlled by a traffic light as for type traffic_light. Additionally, right-turning vehicles may drive in any phase whenever it is safe to do so (after stopping once)." 신호 상태 문자 `s` — "'green right-turn arrow' requires stopping - vehicles may pass the junction if no vehicle uses a higher prioritized foe stream. They always stop before passing." 정지 시간은 vType `jmStopSignWait`(기본 1 시뮬레이션 step). 네트워크 전체는 netconvert `--default.junctions.type traffic_light_right_on_red`로 지정 가능 → **별도 코드 없이 ⓑ를 구현**할 수 있다.
  - **근거 4 — 논문들은 자기 나라 규칙을 따름 (§3.6.9, 보유 논문 직접 조사)**: ⓐ 신호 연동 4편(R17, RX-9, R24, RX-17) + R13 Case 1 / ⓑ 적색 시 양보 후 허용 1편(RX-8 "right turn traffic can pass regardless of the signal, but it needs to yield on a red light" — "Follow the traffic rules in most countries") / ⓒ 상시 허용 6편(RX-11, RX-16, RX-19, RX-22, RX-23, R7) + R13 Case 2 / 우회전 없음 2편(R26, R15) / 신호 처리 미기재 9편. ⓒ 6편은 모두 중국 교차로·데이터를 쓴 논문이다. **이유를 쓴 논문**: RX-8(대부분 나라의 교통 규칙), RX-22("since right lanes do not conflict with other lanes"), RX-16("it is always permitted at an intersection"), R26("without loss of generality" — 논증 없음). → 정답이 하나로 정해진 문제가 아니라 **적용 지역의 규칙을 따르는 설계 선택**이므로, 국내 기준(RX-6)을 따른다. (ⓒ 논문들이 중국 규칙을 따른 것이라는 해석은 우리 판단 — 각 논문이 규칙을 명시하지는 않음)
  - **근거 5 — 회전 처리는 결과를 크게 바꾸므로 고정·명시** (R13, 2026-11-30): Case 1(가까운 쪽 회전도 신호 연동) vs Case 2("allows every vehicle to make a left turn at an intersection directly without considering the traffic light phase")에서 Case 2가 **항상** 더 좋았음(보상 약 35% 차이). **R13은 좌측통행** — Fig. 3(b)에서 차량이 도로 왼쪽 절반을 달리고, 모든 페이즈에서 녹색인 이동류가 네 모서리의 **가까운 쪽 회전**이다 (그림 확인 2026-12-01, §6-#19) → R13의 "직접 좌회전"은 **한국의 우회전**에 해당한다. 즉 R13 Case 1 = 우리 ⓐ, Case 2 = 우리 ⓒ.
  - **ⓐ를 택하지 않은 이유**: 선례는 가장 많지만(4편), 우회전 삼색등이 없는 국내 교차로에서 적색 우회전을 막을 근거가 없다 → 국내 운영과 다르다. 프로젝트 원칙(국내 기준 RX-6 우선)에 따라 ⓑ.
  - **ⓒ를 택하지 않은 이유**: 국내 기준의 "정지한 후" 의무와 다르고, R13에서 보듯 신호와 무관하게 빠지는 교통이 제어 성능을 부풀린다(R13 스스로 "combined effect … a less restrictive traffic policy").
  - **ⓑ 채택에 따른 처리**:
    - (1) **수요(v/c) 계산**: ~~RX-6 79쪽 — 공용 차로는 "「직진 + 우회전」을 하나의 단일 이동류" → 우회전을 직진 이동류에 포함~~ → **정정 (2026-12-01, 우회전 전용 차로로 변경)**: RX-6 79쪽 "우회전 전용차로가 제공되어 있는 교차로에서는 우회전은 고려하지 않고 좌회전과 직진에 대해서만 계산한다" → 우리 v/c·Webster 계산은 **직진·좌회전만** 쓴다(D-EXP-01). R1 3-16쪽도 HCM 방식이 "accounts for right turns on red by reducing the right-turn volume without regard to when the turns can actually be made" → 적색 우회전 효과는 계산식으로 정확히 잡기 어렵다는 점을 한계로 적는다.
    - (2) **상충**: 적색 우회전 차량은 교차 방향 직진과 대향 좌회전에 양보한다 — SUMO가 우선순위로 처리. 국내 기준도 이 둘을 우회전의 상충 대상으로 든다(RX-6 110쪽 "대향차로의 좌회전, 주도로의 직진 등과 같이 우회전하는 차량과 상충").
    - ~~(3) **영향 크기 (우리 추론, 미검증)**: 공용 차로 선두가 직진 차량이면 그 뒤 우회전 차량도 적색에서 갇히므로, 적색 우회전의 이득은 R13 Case 2(신호 무관 회전)보다 작을 것이다.~~ → 정정 (2026-12-01): 우회전 전용 차로로 바꿔 이 막힘은 생기지 않음. 적색 우회전과 R13 Case 2의 차이는 "정지 후 양보"뿐이다.
    - (4) **보고**: junction 유형, `jmStopSignWait` 값, 우회전 비율을 D-PROB-09 환경 항목에 기재한다.
    - (5) **구현 확인 (IMPL)**: SUMO에서 적색 우회전이 실제로 "정지 후 진행"으로 동작하는지, 상태 문자열에 `s`가 생성되는지 시험 실행으로 확인한다.
- **세부 — 적색 우회전의 "방해하지 않고" 기준** (🟢 2026-12-01, §6-#21):
  - **양보 대상 (법·기준)**: RX-6 15~16쪽 "신호에 따라 진행하는 다른 차마의 교통을 방해하지 않고"(해설: "방해받지 않는 때에") → **자기 녹색으로 진행 중인 차량**. RX-6 110쪽은 우회전의 상충 대상으로 "대향차로의 좌회전, 주도로의 직진 등"을 듦.
  - **보행자는 별도 조항 (RX-25)**: 도로교통법 제27조 ① 보행자가 "횡단보도를 통행하고 있거나 통행하려고 하는 때에는 그 횡단보도 앞 … 에서 일시정지", 제27조 ② 교통정리 교차로에서 좌·우회전 시 "신호기 … 의 신호나 지시에 따라 도로를 횡단하는 보행자의 통행을 방해하여서는 아니 된다", 제25조 ① 우회전 시 "신호에 따라 정지하거나 진행하는 보행자 또는 자전거등에 주의". ⚠️ 법령 미러 사이트의 2021·2022 시행본으로 확인 — **현행 원문(법제처)과 시행규칙 신호표, 경찰청 안내는 미확인**. 보행자 미모델링(A1)이라 시뮬레이션에는 나타나지 않음 → 한계 L2에 "보행자를 넣으면 적색 우회전이 더 제한된다"를 덧붙임.
  - **숫자 기준은 없음**: 법·편람 모두 "방해"를 시간 간격 등으로 정하지 않는다 → **시뮬레이터 모델 파라미터가 기준**이 되며, 그 값을 보고서에 명시한다.
  - **SUMO의 기준 (RX-24)**: 녹색이 아닌 우회전은 "treated like a priority stop: the vehicle must stop for a configurable time and then wait for a safe gap in traffic"(정지 시간 = vType `jmStopSignWait`, 기본 1 시뮬레이션 step). 상태 문자 `s` = "vehicles may pass the junction if no vehicle uses a higher prioritized foe stream. They always stop before passing." 간격 판단 파라미터: `jmTimegapMinor`(우선 차량 앞뒤로 지나갈 최소 시간 간격, 기본 1초), `jmCrossingGap`(보행자, 기본 10 m), `impatience`(기본 0), `jmIgnoreFoeProb`(기본 0). 문서는 "safe"를 숫자로 정의하지 않고, "the model in the latest revision may deviate somewhat"라고 밝힘 → **SUMO 버전을 고정**하고 파라미터 값을 보고(D-PROB-09). ⚠️ 파라미터 표는 웹 문서를 요약본으로 읽은 것이라 이름·기본값을 원문에서 재확인(§4).
  - **우리 페이즈별 상충 (우리 기하 추론 — 실제 상충은 SUMO가 계산, 시험 실행으로 확인)**: 남쪽 유입 → 동쪽 유출 우회전 기준

    | 진행 중 페이즈 | 같은 출구(동쪽)로 들어오는 흐름 | 우회전 |
    |---|---|---|
    | 남북 직진 (NSG) | 없음 — 자기 녹색, 대향 좌회전은 보호 페이즈라 정지 | 그냥 진행 |
    | 남북 좌회전 (NSLG) | 북쪽 유입 좌회전 | 정지 후 양보 |
    | 동서 직진 (EWG) | 서쪽 유입 직진 | 정지 후 양보 |
    | 동서 좌회전 (EWLG) | 없음 | 정지 후 진행 |

- **고려한 대안**: R8처럼 좌회전 제외 — 국내 교차로 운영과 거리가 멀어 기각. / 직진·좌회전 공용차로 — 편람상 직좌 동시신호·비보호만 가능해 우리 4페이즈 순환과 맞지 않아 기각. / **A. 좌회전 전용 + 직진·우회전 공용 2차로(이전 결정)** — RX-6 79쪽이 공용 차로를 비효율·부정확으로 보고, 선례도 RX-7 하나뿐이라 기각(2026-12-01). / **B. 좌회전 전용 + 직진 + 직진·우회전 공용 3차로** — R15(같은 페이즈 순서)·R16·RX-12 선례가 있지만 RX-6 79쪽이 권장하지 않는 공용 차로가 남고 적색 우회전이 직진 대기열과 섞여 기각(2026-12-01). / 우회전 ⓐ 신호 연동 — 국내 공용 차로 운영과 달라 기각. / 우회전 ⓒ 상시 허용 — 정지 의무와 다르고 성능을 부풀려 기각. / 우회전 제거(R26) — 국내 교차로에 없는 단순화라 기각.
- **Reference**: R8 §III (대비 사례), R15 ¶6-③, RX-6 15~16·30·74·79·83·110쪽, R1 §4.4·§4.3.2(4-9쪽)·3-3쪽·3-16쪽·4-4쪽, RX-25 (도로교통법 제25·27조), §3.6.10 (차로 구성 조사), RX-7·R24·R26 (선례), R13 Methods "Traffic policy and safety assumptions"·Fig. 3 (회전 정책 영향, 좌측통행), RX-24 (SUMO right-on-red), §3.6.9 (우회전 처리 조사)
- **관련 결정**: D-MDP-01, D-ENV-03, D-ENV-04, D-ENV-05, D-EXP-01, D-PROB-09
- **결정일**: 2026-11-29, 2026-12-01 (우회전 처리 ⓑ 확정, §6-#20), 2026-12-01 (차로 구성 3차로로 변경·적색 우회전 기준, §6-#21)

### D-ENV-02. 시뮬레이터와 제어 인터페이스
- **상태**: SUMO + TraCI 🟢 확정 / Gym 호환 인터페이스 🟡 논의 중
- **결정**:
  - 미시 교통 시뮬레이터 **SUMO**를 사용하고, **TraCI**(Traffic Control Interface)로 시뮬레이션 실행 중 신호를 제어·관측한다. 🟢
  - 강화학습 환경 인터페이스로 **Gym(Gymnasium) 표준**을 따를지는 다른 논문들의 사용 사례를 보고 결정한다. 🟡
- **근거**:
  - R8 §III: SUMO 단일 교차로 + TraCI로 실행 중 제어, Python 기반 도구로 신호 제어와 상태 측정 수행, OpenAI Gym 표준으로 환경 구성.
  - R15 (Abstract, 2026-11-29 추가): SUMO에서 DQN 신호 제어 모델 구축 → SUMO 사용 사례 2편째 (R8, R15). Gym 사용 여부와 제어 인터페이스(TraCI)는 R15 §4.1에서 확인.
  - SUMO 원출처 후보: Lopez et al. 2018 "Microscopic Traffic Simulation using SUMO" (§3.3 보유 PDF) — 인용 시 RX 번호 부여.
  - **R15 §3 도입·§4.1 (2026-11-30, 원문 확인)**: 3모듈 구조 — 신호 제어 핵심 알고리즘(ε-greedy 행동 선택·학습) ↔ **상호작용·제어 모듈**(상태 전달, 신호 변경, 보상 계산) ↔ 시뮬레이션 모듈(SUMO GUI) (Fig. 3). §4.1에서 TraCI를 "provides access to a running road traffic simulation, retrieves values of simulated objects, and manipulates their behaviour 'on-line'"로 소개 → 상호작용·제어 모듈 = TraCI 계층. **우리 구현의 참고 틀**: 에이전트(알고리즘별 교체) / 환경 래퍼(TraCI: 관측·신호 적용·최소·최대 녹색 강제·보상 계산) / SUMO. 세 알고리즘이 같은 환경 래퍼를 공유하면 통제된 비교(D-ALG-01)를 코드 구조로 보장할 수 있다 (우리 판단). Gym 사용 여부는 R15에 없음.
  - **근거 보충 TODO**: R5(RESCO), R18(LibSignal), R21(SUMO-RL) 등에서 SUMO·Gym 사용 현황 확인.
- **고려한 대안**: CityFlow 등 다른 시뮬레이터 — 비교 근거 확보 시 기록.
- **Reference**: R8 §III, R15 (Abstract, §3 Fig. 3, §4.1), _(Lopez 2018, R5, R18, R21 보충 예정)_
- **관련 결정**: D-ENV-01
- **결정일**: 2026-11-29

### D-ENV-03. 신호 운영 제약 (최소·최대 녹색, 황색, 전적색)
- **상태**: 원칙·최소 녹색·황색·전적색 🟢 확정 (2026-11-30) / 최대 녹색 값 🟡 (계산 기준 수요 결정 대기)
- **결정**:
  - **원칙**: 신호 운영 제약은 **기준서(국내 편람 RX-6 우선, FHWA R1 보조)로 정하고, 민감도 실험으로 정하지 않는다.** 민감도 실험은 기준서에 기준이 없는 RL 설계값(Δt)에만 쓴다 (D-EXP-04).
  - 황색·전적색 구간에는 에이전트가 개입할 수 없다 (고정 전이 구간).

  | 파라미터 | 값 | 핵심 근거 |
  |---|---|---|
  | 최소 녹색 — 직진(주교통류) | **15초** | RX-6 88쪽 "보행 신호를 고려하지 않아도 되는 현시의 최소녹색시간은 주교통류(보통 직진)인 경우는 15초" / R1 Table 5-3 주간선(40 mph 이하) 7~15초 범위 안 |
  | 최소 녹색 — 좌회전(비주교통류) | **5초** | RX-6 88쪽 "주교통류가 아닌 경우는 5초" / R1 Table 5-3 좌회전 2~5초 범위 안 |
  | 황색 | **3초** | RX-6 Table 1-1 (50 km/h, 횡단거리 20~25 m → 적용 3초) / R1 식 5-2 계산 약 3.3초, Table 5-7 30 mph 3.2초 / 논문 16편이 3초 |
  | 전적색 | **2초** | R1 식 5-2의 적색 정리 항 (W+L)/v 계산 약 1.9초 (50 km/h, W = 20 m, L = 20 ft) / R1 실무 범위 0.5~2.0초 / RX-6 "1~2초의 전적색" / 논문 6편이 2초 |
  | 최대 녹색 | **Webster 최적 녹색 × 1.5**, 모든 수요 수준에 같은 값으로 고정 (🟡 계산 기준 수요 미정) | RX-6 69쪽 "최적녹색시간 값을 적용하거나, 해당 녹색시간의 약 1.5배" / R1 §5.3.1 최소 지체 정주기 녹색 × 1.25~1.5, 예시 범위 Table 5-5 (직진 40~60초, 좌회전 15~30초)로 확인 |

  - 도로 유형: **주간선, 제한속도 50 km/h** (팀 결정 2026-11-30, 국내 도시부 기준) → R1 Table 5-3·5-5에서 "Major Arterial (speed limit is 40 mph or less)" 행 적용.
  - 직진 두 페이즈(남북·동서)가 모두 주교통류 → 직진 15초 / 좌회전 두 페이즈 5초. 최소 주기 = 15+3+2+5+3+2+15+3+2+5+3+2 = **60초** (계산).
- **근거**:
  - **최소 녹색의 성격** — R1 §5.3.1: "Minimum green is used to allow drivers to react to the start of the green interval and meet driver expectancy." 너무 짧으면 "risk of increased rear-end crashes". Lin의 시뮬레이션 연구(R1 내 인용)에서는 최소 녹색 4초 미만에서 지체가 최소이고 4→8초에서 약간 증가 → 최소 녹색은 **효율을 최적화하는 값이 아니라 운전자 기대·안전을 지키는 제약**이다. 따라서 민감도 실험 대상이 아니다. 실제로 최소 녹색·황색·전적색을 바꿔 가며 실험한 RL 논문도 없다 (§3.6.4).
  - **어떤 기준을 적용하나** — R1 Table 5-2: 정지선 검지 + 보행자 버튼이 있는 직진, 그리고 좌회전은 "Driver Expectancy"만 고려. 보행자가 있는데 버튼이 없으면 보행자 횡단시간도 고려. RX-6도 "횡단보도를 고려해야 하는 현시"와 "고려할 필요가 없는 현시"를 나눔 → 우리는 보행자 미고려(D-ENV-04)이므로 보행 미고려 기준을 쓴다.
  - **황색·전적색 공식의 차이 (알고 쓸 것)**:
    - R1 식 5-2: CP = [t + v/(2a)] (황색) + [(W + Lv)/v] (적색 정리). t = 1.0초, a = 10 ft/s², Lv = 20 ft가 흔히 인용됨.
    - RX-6 54쪽 (원문 이미지 확인): Y = t_b + v/(2a) + (w+l)/v **− t_s** (t_b 정지인지반응 1.0초, a 5.0 m/s², l 5 m, t_s 출발인지반응 및 여유시간 1.5초). 다음 현시 운전자의 출발 반응 1.5초를 빼서 정리 몫을 황색 안에 흡수 → 우리 규모에서는 황색 3초, 전적색 0초가 된다. 전적색은 "황색시간은 최대 5초로 하며, 이를 넘는 나머지 시간은 1∼2초의 전적색시간"으로 쓴다.
    - → **"황색 3초 + 전적색 2초"는 FHWA 공식에 따른, 국내 편람보다 보수적인(안전 여유가 있는) 설정**이다. 신호변환에 2초를 더 쓰는 만큼 녹색이 약간 줄지만, 모든 알고리즘·베이스라인에 똑같이 적용되므로 비교의 공정성에는 영향이 없다. (R1: 전적색은 "optional, and there is no consensus on its application or duration")
  - **최대 녹색을 수요마다 바꾸지 않는 이유**: R1 Table 5-6의 공식 Gmax = V·C/(1200·n) + 1처럼 최대 녹색은 수요에 따라 달라질 수 있지만, 수요 수준마다 다른 값을 주면 수요 간 비교에 제약 차이가 섞인다 (D-EXP-03). R1은 저수요에서는 최대 녹색을 높게 둬도 된다고 함("During periods of low volume … can be set fairly high") → 고수요 기준으로 계산한 값을 전 수준에 고정하는 것이 타당.
  - **Webster 계산의 적용 조건**: RX-6 89쪽 "이 공식은 교차로가 v/c비 1.0이하의 … 교차로에 적용토록 해야 하며 과포화된 교차로에 적용할 경우 주기가 비정상적으로 높게 산출된다" → 최대 녹색 계산 기준 수요는 v/c ≤ 1.0이어야 한다 → **저·중·고 수요 정의(D-EXP-01)와 함께 결정** 🟡.
  - **R8 대비 (기존 근거 유지)**:
    - R8 §III: 전환 시 3초 황색이 자동 삽입되며 개입 불가. 페널티형 보상은 황색 동안 누적되어 잦은 전환을 억제. **최소 녹색·최대 녹색·전적색 언급 없음** → 1초마다 전환이 가능한 구조로, 현실 신호 운영과 차이가 큼.
    - R8 §IV: 최소 녹색이 없는 환경에서 ASMax·TMQMax 보상으로 학습한 정책은 **거의 매 step 페이즈를 전환**했다(Fig. 9~11, 황색 과다). 약 227회 전환 추정, CO₂ 162,900 / 정지 차량 10.23으로 최악 → 최소 녹색 제약의 필요성.
    - R8 §V S6: 완전한 ML 기반 제어는 예측 불가능할 수 있다는 경고 → 예측 가능한 범위 안에서 움직이도록 전이 제약을 두는 동기 (보조 근거).
  - **논문 조사 (§3.6.4, §3.6.6)**: 황색 3초 16편, 전적색 2초 6편, 최소 녹색 10초 2편(R7, R24 — 근거는 R7이 중국 RL 논문 인용, R24 없음), 최대 녹색 50초(R7)·60초(R16). 공학 기준을 직접 인용한 RL 논문은 거의 없음 → 기준서를 1차 근거로 쓰는 것이 R8·R7보다 강한 근거.
- **고려한 대안**:
  - 직진 최소 녹색 10초(R7·R24 최빈값) — 근거가 선행 RL 논문 인용 또는 없음으로 약함. 기준서(RX-6) 값이 있으므로 기각 (2026-11-30 정정: 처음에 10초를 후보로 냈다가 15초로 바꿈, §6-#8).
  - 보행자 기준 최소 녹색(약 21초) — 보행자를 모델링하지 않으므로 기각 (D-ENV-04, 한계 L2).
  - 전적색 0초(RX-6 공식 결과) — 기준상 가능하지만, FHWA 공식·실무·논문 관행에 맞추고 안전 여유를 두기 위해 2초 선택 (팀 결정).
  - 최소 녹색을 민감도 실험으로 선택 — 운영 제약이므로 기각 (위 "최소 녹색의 성격").
  - 수요 수준별로 다른 최대 녹색 — 수요 간 비교에 혼입이 생겨 기각.
- **확인 TODO**: 우리 기하구조의 교차로 횡단거리 W(정지선 → 다음 현시 이동류와의 상충지점, RX-6 정의)를 계산해 황색 3초·전적색 2초가 공식과 맞는지 확인.
- **Reference**: RX-6 54~56쪽(신호변환시간)·68~69쪽(감응제어, 최대녹색)·88~90쪽(최소녹색, Webster), R1 §5.3.1~5.3.2 (Table 5-2·5-3·5-5·5-6·5-7, 식 5-2), R8 §III·§IV·§V S6 (대비 사례), §3.6.4·§3.6.6 (논문 조사)
- **관련 결정**: D-MDP-01, D-ENV-01, D-ENV-04, D-EXP-01, D-EXP-02, D-PROB-06
- **결정일**: 2026-11-29 (후보 등록), 2026-11-30 (값 확정)

### D-ENV-04. 보행자 미모델링 (실험 가정 A1)
- **상태**: 🟢 확정 (2026-11-30)
- **결정**: 보행자·자전거 등 비동력 교통은 시뮬레이션에 넣지 않는다. 이를 **실험 가정**으로 명시하고(R7 형식), 한계와 향후 연구로 연결한다.
- **근거**:
  1. **연구 범위와 복잡성** — RX-15 리뷰(원문 확인): "RL-TSC accounting for pedestrians presents greater challenges in state space design, reward formulation, and control strategy development compared to vehicle-focused TSC." → 보행자를 넣으면 상태·보상·행동 설계가 모두 바뀌어, 알고리즘 비교라는 우리 연구 질문과 다른 연구가 된다.
  2. **문헌 관행** — 보유 실증 RL 논문 32편 중 **29편이 보행자를 모델링하지 않음**, 실제로 모델링한 논문은 RX-14 한 편 (§3.6.7). RX-15(원문 확인): "Traditional RL-TSC research often focuses on vehicles, overlooking pedestrian dynamics." RX-14: "the majority of existing studies remain primarily focused on optimizing vehicle-centric outcomes."
  3. **기준서가 이 경우를 따로 정의** — RX-6 88쪽과 R1 Table 5-2가 "보행 신호를 고려하지 않아도 되는 현시"를 별도 경우로 정의 → 이 가정과 최소 녹색 15초/5초(D-ENV-03)가 일관된다.
  4. **통제된 비교** (팀 논리) — 보행자 도착은 또 하나의 확률 요인이므로, 알고리즘 차이를 분리하려면 빼는 것이 맞다.
- **선행 연구의 처리 방식** (원문 확인): 보행자를 빼면서 **명시적인 이유를 쓴 논문은 거의 없고**, 가정이나 한계로 선언만 한다.
  - R7 §4.3 "Experimental Assumptions": "(5) The impact of pedestrians, non-motorized vehicles, and weather conditions on the road system is not considered [55]" → 실험 가정 형식의 선례.
  - R17 한계: "the experiments considered vehicle movements only and did not include pedestrian phases, cyclists, emergency vehicles, or public-transport priority." → 향후 연구 "pedestrian-aware extensions".
  - R13 한계: "does not explicitly model sensing errors, communication delays, pedestrian movements, cyclists, or unexpected incidents."
  - RX-8(FRAP), R24, R6, 사전신호 논문(§3.3): 향후 연구로만 언급.
- **한계 (L2)**: 보행자를 고려했다면 직진 최소 녹색 = 보행자 초기진입시간(4~7초) + 횡단거리 ÷ 보행속도 1.0 m/s (RX-6 88쪽). 왕복 4차로 약 14 m 횡단보도를 가정하면 7 + 14 = **약 21초** (계산) → 현재 15초보다 길다.
- **향후 연구**: RX-15 23쪽 "using RL for strategic phase selection while retaining deterministic timing constraints for minimum green times and pedestrian clearance intervals." / RX-14처럼 보행자를 상태·보상에 포함.
- **고려한 대안**: 보행자 모델링 — 연구 질문이 바뀌고 설계 복잡도가 커져 기각. / 보행자는 빼되 최소 녹색만 보행자 기준(약 21초) — 보행자가 없는 환경에 보행자 제약만 넣는 것은 일관성이 없어 기각.
- **Reference**: RX-15 (17·23쪽), RX-14, R7 §4.3, R17, R13, RX-6 88쪽, R1 Table 5-2, §3.6.7
- **관련 결정**: D-ENV-03, D-PROB-07, §1 실험 가정·한계
- **결정일**: 2026-11-30

### D-ENV-05. 차종 구성 (실험 가정 A4)
- **상태**: 🟢 확정 (2026-12-01, 사용자 결정) / SUMO 차량 파라미터 값 🟡
- **결정**: 모든 차량을 **승용차 한 종류**로 둔다. 우선순위 차량(구급차 등)·버스·트럭·이륜차는 넣지 않고, **이종 차량·우선순위 가중치는 향후 연구**로 남긴다.
- **근거**:
  - 연구 질문이 "같은 조건에서 알고리즘 간 차이를 분리"하는 것이므로(D-ALG-01, §1 범위), 차종 구성이라는 추가 변동 요인을 넣지 않는다 (팀 판단).
  - **수요 정의와 바로 맞물림**: RX-6 79쪽 "소요현시율 = 승용차 환산교통량/포화교통류율" → 승용차만 있으면 veh/h = pcu/h라 v/c 계산(D-EXP-01)에 환산계수가 필요 없다 (우리 판단).
  - **이종 차량이 만드는 부담의 실제 사례**: R13 "Given the wide range of values produced by the heterogeneous vehicle composition in this study, both w_lane and queue_lane are normalized using z-score normalization" → 이종 차량 때문에 이동 통계 정규화가 필요해짐(D-MDP-02 정규화 축).
  - **선례 (보유 논문 확인 2026-12-01)**:
    - 단일 차종 명시: RX-11 "the vehicle setup is homogeneous"(가솔린 승용차 배출 기준), RX-16 "All vehicles in the simulation are passenger cars"(두 데이터셋 중 하나).
    - 차량 길이 하나만 제시(단일 차종으로 추정): R7·R14·R23 "vehicle length … 5 m".
    - 이종 차량: R13(7차종 + 우선순위 — 연구 질문이 우선순위), RX-12(승용차 + 버스 — 연구 질문이 대중교통 우선), RX-16 다른 데이터셋(승용차 + 버스).
    - → **이종 차량은 차종 자체가 연구 질문일 때** 쓰이고, 알고리즘·제어 비교에는 단일 차종이 흔하다.
- **미결 (🟡)**: SUMO 차량 파라미터(길이·가감속·최고속도·차량 추종 모델) — SUMO 기본 승용차 값을 쓸지, 국내 값으로 보정할지(RX-7은 Wiedemann-99로 이집트 교차로 보정). 결정 시 D-PROB-09에 기재.
- **고려한 대안**: R13처럼 이종 차량 + 우선순위 가중치 — 연구 질문이 바뀌고 상태·보상 정규화가 복잡해져 기각(향후 연구). / 국내 차종 구성 비율 반영 — 실측 자료가 없고 비교 목적에 필요하지 않아 기각.
- **Reference**: RX-6 79쪽, R13 Methods(Table 1·2, 식 (6) 정규화 이유), RX-11, RX-16, RX-12, R7, R14, R23
- **관련 결정**: D-ALG-01, D-EXP-01, D-MDP-02, D-MDP-03, D-PROB-09
- **결정일**: 2026-12-01

### 2.4 MDP 설계 — 상태 / 행동 / 보상 (MDP)

### D-MDP-01. 행동 공간: 고정 페이즈 순서 + {연장, 다음 페이즈 전환}
- **상태**: 행동 구조 🟢 / 페이즈 순서·방향 배정 🟢 (2026-11-30) / 시간 구조 🟢 (2026-11-30) / Δt 결정 방식 🟢 (2026-11-30) / Δt 값 🟡 (D-EXP-04로 선정)
- **결정**:
  - **페이즈 순서와 방향 배정**: 남북 직진 → 남북 좌회전 → 동서 직진 → 동서 좌회전의 4페이즈 순환으로 **고정**. 좌회전 페이즈는 마주 보는 두 방향의 좌회전을 동시에 준다 → 국내 편람 용어로 **후행 이중좌회전(Lag Dual Left)** (RX-6 84쪽 "양방향 직진현시 이후에 양방향 좌회전(전용좌회전)이 오는 경우를 후행 이중좌회전(Lag Dual Left)이라 한다").
  - **행동**: 이산 2개 — **현재 페이즈 연장(Δt만큼)** / **다음 페이즈로 전환**.
  - **시간 구조**: 페이즈가 시작되면 **최소 녹색**을 보장 → 그 뒤 매 Δt마다 에이전트가 연장/전환을 결정 → **최대 녹색**에 도달하면 강제 전환 → 전환 시 **황색 + 전적색** 후 다음 페이즈 시작 (값은 D-ENV-03).
  - **Δt**: **하나로 고정**하고, 값은 **민감도 실험으로 선정** (D-EXP-04).
- **근거 — ① 순서 고정**:
  - R15 ¶6-③ (원문): "A traffic signal usually changes in a round-robin manner, which is set with respect to the principles of transportation, as well as in line with people's habits and fairness guarantee. However, most of the previous research studies [11, 18, 30, 31] randomly choose one phase in each step, regardless of the sequence. This hopping phase design can be confusing for the driver … a lane with a minimum number of vehicles may never see a green light."
  - R6 (원문 확인): "most drivers are accustomed to driving scenarios with cyclic phase sequences … which may lead to dangerous driving behaviors when the changes in traffic signal sequences conflict with years of driving habits."
  - 같은 행동 설계의 선례 (원문 확인): R4 "a = 1: change the light to next phase Pn, and a = 0: keep the current phase Pc" / R15 NSG → NSLG → EWG → EWLG에서 유지·전환 / R7 "extend the current phase's green light duration by 5 s … switch to the next phase" / R6 A = {0, 1} / R8 / RX-12(Long 2022) 고정 순서 방식.
  - **정정 (2026-11-30, §6-#1)**: 처음에 "순서 고정은 R15 문헌 조사에서 소수(1/7)"라고 했으나, 그 수치는 R15가 고른 인용 기준일 뿐이고 RX-8(FRAP)의 분류에서는 "change to next phase" 4편 vs "setting a phase" 4편으로 동률 → **"두 방식 모두 널리 쓰인다"**로 기록한다.
  - DQN 계열은 이산 행동만 출력 → 2개 행동이 가장 단순하고 해석 가능. R8 §V S6(보조): 완전 ML 제어의 예측 불가능성 경고.
- **근거 — ② 직진 → 좌회전(후행 이중좌회전)**:
  - RX-6 83쪽: "좌회전 전용차로가 제공되는 경우에는 어떤 형태의 좌회전 방식을 적용하여도 무방하다" → 좌회전 전용차로(D-ENV-01)가 있으므로 **기준상 허용**.
  - RX-6 83쪽: "고정식 신호제어에서 양방향 좌회전 교통량이 비슷하며, 좌회전 전용차로가 제공되는 교차로의 경우 동시좌회전 신호방식을 채택하면 효과적이다" → 대칭 교차로인 우리 설정에 맞는 방향 배정.
  - R15와 같은 순서(NSG → NSLG → EWG → EWLG)라는 선례.
  - **솔직한 평가**: "후행(lag)이 선행(lead)보다 낫다"는 근거는 없다. 근거는 "기준상 허용 + 같은 설계의 선례 + 팀의 초기 설계"이다.
  - **반론** — R1 §4.4: "The most commonly used left-turn phase sequence is the 'lead-lead' sequence"(미국 기준). 후행 좌회전의 단점: "drivers tend not to react as quickly to the green arrow indication", 좌회전 차로가 짧으면 직진 차로를 막음 → 좌회전 차로 길이를 충분히 둔다 (D-ENV-01 설계 메모).
  - **정정 (2026-11-30, §6-#11)**: 앞서 "국내는 선 직진 후 좌회전이 표준"이라고 기억에 의존해 말했으나, 편람은 그렇게 정하지 않고 "전용차로가 있으면 어떤 방식이든 무방"이라고 한다.
- **근거 — ③ 시간 구조 (최소 녹색 + Δt 연장 + 최대 녹색)**:
  - **국내 감응제어 구조와 같다** — RX-6 68~69쪽: 감응제어에서 개별 현시는 초기시간(Initial Interval), 단위연장시간(Extension Interval), 최대녹색시간(Maximum Interval)으로 운영. "초기시간과 단위 연장시간 1회를 합한 시간 … 이 값이 최소녹색시간이 된다", "단위 연장시간동안 새로운 차량이 검지되면 추가로 단위 연장시간만큼 신호가 연장", "최대녹색시간까지 진행시 현시는 강제로 종료". R1 §5.4도 같은 구조(minimum green, passage time, maximum green).
  - 차이는 **연장 여부를 검지기 차두간격 대신 RL 에이전트가 판단**한다는 점뿐 → 우리 설계는 기존 감응제어의 판단 부분을 학습으로 바꾼 것으로 설명할 수 있다.
  - 선례: R7(Δt 5초 연장, 최소 10·최대 50초, 황색 3초 — 같은 구조), R6(green_time_min·green_time_max 사용), R24(연장 단위 = 최소 녹색).
  - "몇 초를 연장할지 DQN이 학습하지 못한다"는 고민(2026-11-29)은 이 구조로 해소: 예) 최소 15초 + Δt 5초 + 최대 G_max면 녹색 길이를 15, 20, 25, …초 중에서 상황을 보며 차례로 고르는 셈 (§6-#2).
- **근거 — ④ Δt를 하나로 두고 민감도 실험으로 선정**:
  - **행동 수 혼입 방지 (가장 강한 근거)** — R12(원문 확인): "with 5 actions, both architectures converge at about the same speed. However, when we increase the number of actions, the dueling architecture performs better than the traditional Q-network." R13(원문 확인): "Dueling DQN tends to exhibit improved performance compared to DQN when the action space is expanded." → 연장 길이를 여러 개(예: 5초/10초 연장)로 두면 **행동 수 자체가 Dueling에 유리한 요인**이 되어 알고리즘 비교에 혼입이 생긴다 (D-ALG-01). 통제된 비교를 위해 행동 공간을 2개로 고정한다.
  - **같은 설계의 선례는 모두 Δt 하나**: R15(15초), R7(5초), R24(연장 단위 = 최소 녹색 10초).
  - **영향이 작다는 보고**: R15 §3.1.2 "the action time interval Δt has a negligible influence on performance as long as it is between 8 and 25 s", R4 "minimal influence … as long as ∆t is between 5 seconds and 25 seconds"(데이터 미제시), RX-8(FRAP) "model performance is not sensitive to this parameter"(원문 확인).
  - **기준서에 Δt 기준이 없음**: RX-6의 단위연장시간과 R1의 passage time은 검지기 차두간격(3~4초)으로 정하는 **차량 단위 연장**이라 RL의 결정 간격과 다른 개념 → 값은 실험으로 정한다.
  - RX-13(Kim): 순서 고정 + 길이 조정 방식은 "may not be appropriate for a value-based RL algorithm that requires a discrete action variable" (연속적 길이 조정을 겨냥한 말이며, 이산 연장 단위인 우리 설계를 직접 반박하지는 않음).
  - **인정할 반론 (한계 L3)**: R15 §4.6 "the influence of Δt varies under different traffic conditions", R17 "treated as a scenario setting rather than as a universally optimal value", RX-10 "Phase duration has a great influence on the model performance."
  - 여러 개를 두는 쪽의 근거는 약함: R13(4 페이즈 × {10…50초} = 20개 행동, 값 선택 이유 없음).
- **R25 반론과 트레이드오프** (원문 확인): "defining the action space as choosing between fixed sequences of signal phases is limiting … it is conceivable that the optimal action given a certain traffic state is to have an advance left green signal phase succeed a through green signal phase." → 순서를 풀면 성능 상한이 높아질 수 있다(자율성). 반면 순서 고정은 운전자 예측 가능성·공정성(R15, R6), 작은 행동 공간에 따른 학습 안정성을 준다. **우리 연구 질문은 알고리즘 간 비교이므로 현실적 운영 제약 안에서 비교한다**는 이유로 순서 고정을 택한다.
- **R26 반론 (2026-12-01, §6-#25)**: "many existing RL formulations rely on simplified signal timing structures, such as limited phase sets or fixed phase sequences, which do not fully represent the complexity of field-deployed signal control systems based on ring–barrier configurations" → 미국식 8페이즈 ring–barrier 기준의 비판. 우리 대응: 국내 기준(RX-6 83~84쪽)은 고정 순서 4현시 운영이 표준이고, 연구 질문은 같은 운영 제약 안에서의 알고리즘 비교 → **인정할 반론**으로 기록(R25와 함께).
- **고려한 대안** (행동 설계 유형, §3.6.1):
  - ① 페이즈 직접 선택(순서 없음: R5, R25, RX-8 등) — 자율성은 높지만 예측 가능성·공정성 문제, R25 트레이드오프 참고. 기각.
  - ③ 페이즈 + 지속시간 동시 선택(R13) — 행동 수가 커져 Dueling 혼입(R12). 기각.
    - **R13 Methods에서 확인한 실제 문제 (2026-12-01, §6-#19)**: 행동 20개 = "four signal phases (Phase 0 through Phase 3) are each paired with five duration options of 10, 20, 30, 40, and 50 s", "Once an action is selected, it is executed in [full]" → 결정 1회의 길이가 10~50초로 **가변**인데 γ = 0.99를 결정 1회마다 적용 → 같은 γ라도 내다보는 시간이 결정마다 다르고, 실효 시계 ≈ 100회 결정 ≈ **1,000~5,000초**로 에피소드(2,500초)보다 길 수 있다 (**우리 계산**). ④를 보류한 이유("결정 간격이 가변이 되어 할인율 처리가 복잡")가 실제로 나타난 사례.
    - 최소 녹색이 사실상 모든 페이즈 10초(최소 후보값) — 직진·좌회전 구분 없음. 우리 기준(직진 15·좌 5초, D-ENV-03)과 다름.
  - ④ 페이즈 시작 시 지속시간 선택 — 보유 논문에 직접 구현 사례 없음(RX-16, R24는 문헌 분류에서만 언급), 결정 간격이 가변이 되어 할인율 처리 등이 복잡. 보류.
  - ⑤ 사이클 단위 조정(R16 ±5초) — 변화가 가장 보수적이지만 대응 속도가 느림. 기각.
  - 좌회전 순서 대안: **선행 좌회전**(좌회전 → 직진, R1 lead-lead), **직·좌 동시신호**(방향별 분리) → **향후 연구**로 남긴다 (팀 결정 2026-11-30).
    - **R13이 직·좌 동시신호** (2026-12-01, Fig. 3(b) 확인): Phase 0 남 → 1 서 → 2 북 → 3 동 접근로, 각 페이즈에서 그 접근로의 직진과 먼 쪽 회전이 함께 진행 → 우리 후행 이중좌회전과 **페이즈 구성이 달라** R13의 수치를 우리 결과와 직접 비교하지 않는다. 비교할 때는 페이즈 구성 차이를 함께 적는다.
- **Reference**: R15 ¶6-③·§3.1.2·§4.6, R6, R4, R7, R8 §III·§V S6, R12, R13 (Methods Action space·Fig. 3·Table 3 γ), R17, R24, R25, RX-6 68~69·83~84쪽, R1 §4.4·§5.4, RX-8, RX-10, RX-12, RX-13, §3.6.1·§3.6.5·§3.6.6
- **관련 결정**: D-ENV-01, D-ENV-03, D-ALG-01, D-EXP-04, D-PROB-06
- **결정 간격의 가변성과 할인 처리** (🟢 2026-12-02, 사용자 "다 기록", §6-#31):
  - 발견(**우리 계산**): "연장"이면 다음 결정까지 Δt초, "전환"이면 황색 3 + 전적색 2 + 최소 녹색(직진 15 / 좌회전 5)초 → **20초 또는 10초**. 우리 설계도 결정 간격이 일정하지 않다(R13에서 지적한 문제의 작은 형태, §6-#19). γ를 결정마다 똑같이 곱하면 행동에 따라 미래를 할인하는 정도가 달라진다.
  - 처리: 할인을 **결정 횟수가 아닌 경과 초 단위**로 적용 — 직전 결정에서 다음 결정까지 E초 걸렸으면 할인 γ_s^E(γ_s = 초당 할인율), 보상은 그 E초 동안의 값을 누적한다.
  - 선례(원문 확인): RX-18 §3.3 "the action execution time E needed to be considered into the discount factor. The execution time E is defined as the time interval between two decisions in a row", 식 (4) δ = 1 − E(1 − γ), "By using (5), we can ensure that at each time-step the Q value will have the same level of discount." RX-18 식은 근사이고 지수 형태 γ_s^E는 우리 선택(γ_s가 1에 가까우면 두 식이 거의 같음 — 예: γ_s 0.99, E 20초에서 0.80 vs 0.82, 우리 계산).
  - 효과: D-EXP-04에서 Δt를 바꿔도 **내다보는 시간(초)이 그대로** → D-EXP-04 γ 처리 메모의 ⓑ로 해소. 내다보는 시간의 값은 HP 단계(§2.6, §4).
- **결정일**: 2026-11-29 (행동 구조), 2026-11-30 (순서·방향 배정, 시간 구조, Δt 방식), 2026-12-02 (가변 결정 간격 → 초 단위 할인)

### D-MDP-02. 상태 설계 방침
- **상태**: 🟡 논의 중 — 방침 확정, 구체 상태 변수는 미정
- **결정 (방침)**:
  - 논문들을 읽으며 **공통적으로 사용되는 상태 변수**를 수집해 포함하고, 추가로 필요하다고 판단되는 변수는 **근거를 확보한 경우에만** 넣는다.
  - 수집 결과는 §3.5 설계 요소 비교표의 "상태" 열에 누적한다.
- **현재까지 수집 (R8)**: 유입로별 검지기(정지선 50m) 지표 3개 — 차량 수, 점유율, 평균 속도 — 0~10 정규화 + **현재 신호(페이즈)** → 입력 13개.
- ~~**현재까지 수집 (R15, 초록)**: 교차로의 실시간 **차량 수 + 평균 속도**~~ → **정정 (2026-11-30, §6-#14)**: 초록 표현만 보고 기록했던 내용. 원문 확인 결과 R15 **DQN의 상태는 차량 위치 행렬 + 속도 행렬**(Fig. 4 "processing maps of vehicle position and speed", §2 "the state space in our model includes several large matrixes that can be regarded as pictures" → CNN 사용). "평균 속도 + 차로별 차량 수 + 현재 페이즈"는 **비교용 Q-learning 베이스라인의 25차원 상태**(§4.4 "a tuple with 25 elements (average speed, vehicle number for 12 lanes, and a current traffic phase)"). 정확한 행렬 구성은 아래 "R15 §3.1.1 상세" 참고 (2026-11-30 확인).
- ~~**공통 상태 집계 (2026-11-29)**: 차량 수 2/2편 · 평균 속도 2/2편 …~~ → **정정된 집계**: R8은 벡터형(차량 수·점유율·평균 속도 + 현재 신호), R15 DQN은 행렬형(위치·속도) → 같은 정보(차량 존재·속도)를 다른 **표현**으로 씀. 표현 방식까지 구분해 직접 조사에서 다시 센다.
- **열린 질문 — 상태 표현과 네트워크 종류** (2026-11-30): 통제된 비교(D-ALG-01)를 위해 세 알고리즘은 같은 상태·같은 몸통 네트워크를 써야 하므로(Dueling은 출력부만 V·A로 분리), **상태 표현을 정하면 네트워크 종류가 따라 정해진다.**

  | 상태 표현 | 네트워크 | 사례 |
  |---|---|---|
  | 특징 벡터 (차로별 차량 수, 속도, 현재 페이즈 등) | 완전연결층 (MLP) | R8 (입력 13, Dense 512-256-64), R15의 Q-learning 베이스라인 (25차원) |
  | 이미지형 행렬 (차량 위치·속도 지도) | CNN | R15 DQN, R25·R4 (확인 필요) |

  → 상태 직접 조사 때 "벡터형 vs 행렬형"도 함께 집계한다.
- **R15 ¶5의 문헌 조사 (2차 집계, 2026-11-30 추가)** — R15가 인용한 논문 수 기준이며 우리가 직접 센 것이 아님: 대기 차량 수 6 [12,19–21,27,29] · 차량 속도 4 [11,18,23,27] · 교통류율 2 [15,30] · 대기열 길이 1 [12]. ※ 인용 [31]은 스마트그리드 논문으로 오인용이 섞여 있음 (R15 노트 참고).
- **직접 조사 TODO**: 보상(§3.6.2)처럼 보유 논문 전체의 상태 변수를 직접 조사해 "가장 많이 쓰이는 상태"를 근거와 함께 정한다 (사용자 요청 2026-11-30: "상태도 논문들에서 취합하면서 뭘 넣을지 근거와 함께").
- **R15 §3.1.1 상세 (2026-11-30, 원문 확인)**:
  - 상태 = **그림 4장**: ① 차량 위치 지도(차량 있으면 1) ② 차량 속도 지도(m/s) ③ 제어 교차로 신호 지도(녹색 차로 1, 적색 차로 0) ④ 다른 교차로 신호 지도(다중 교차로 전용).
  - 격자 한 칸 = **표준 차량 길이 × 차로 폭**, 두 칸에 걸친 차량은 "the grid to which its centre point belongs to".
  - 관측 가정: "Besides the two most common methods … loop, and video detectors, CAVs can be utilized as 'mobile detectors' to overcome those problems **in the near future**. CAVs can provide real-time vehicle location, speed, acceleration … [40]" → **모든 차량의 위치·속도를 안다고 가정**(미래 가정). R8은 정지선 50 m 검지기 지표만 사용(현재 장비로 측정 가능).
- **결정 축 추가 — 측정 가능성** (🟡 2026-11-30, §6-#15): 상태를 ⓐ **현실 검지기로 측정 가능한 정보로 제한**(R8 방식)할지, ⓑ **시뮬레이터가 주는 전체 정보**(R15 방식, CAV 가정)를 쓸지. 앞의 "벡터형 vs 행렬형" 축과 짝을 이룸 — 벡터형 + 검지기 기반 = R8, 행렬형 + 전체 관측 = R15. 상태 직접 조사 때 함께 집계한다.
- **상태 후보 — 현재 페이즈 + 현재 페이즈 경과 녹색시간** (🟡 2026-11-30, §6-#15):
  - 현재 페이즈: ~~2/2편~~ → **2/3편**(R8 "현재 신호", R15 신호 지도 포함 / **R13 미포함**, 2026-12-01). R13은 행동이 "페이즈 + 길이"를 매번 새로 고르는 방식(③)이라 현재 페이즈가 덜 필요했을 수 있다(우리 해석). 우리는 순서 고정 + 연장/전환이라 "다음 페이즈가 무엇인지"가 현재 페이즈로 정해지므로 필요하다.
  - 경과 녹색시간: 우리 환경은 최소 녹색과 최대 녹색을 강제하므로(D-ENV-03), 상태에 경과 시간이 없으면 **같은 상태에서 "연장"을 골라도 어떤 때는 연장되고 어떤 때는 강제 전환**된다 → 에이전트가 보는 상태만으로는 다음 상태가 결정되지 않아 마르코프 성질이 깨진다. R15도 "3라운드 넘으면 강제 전환" 규칙이 있는데 상태(그림 4장)에 몇 라운드째인지 정보가 없음 → 같은 문제의 실제 사례.
  - ※ 이 논리는 **우리 추론**이며, 경과 시간을 상태에 넣은 논문과 그 이유는 상태 직접 조사 때 수집한다.
  - **첫 선례 — R26 (2026-12-01, §6-#25)**: 상태 = 차로별 차량 수 + 신호 상태 "For phases currently receiving green, the corresponding entry records the elapsed green time" — 최소 녹색·clearance·barrier 제약이 있는 구조에서 경과 녹색시간을 상태에 넣음(우리와 같은 이유 구조, R26은 이유를 따로 쓰지 않음). 측정 가능성 가정: 차량 수는 "connected vehicle data or video-based detection", 신호 상태는 "real-time signal phase and timing (SPaT) data".
- **R13 상태 (Methods 원문 확인 2026-12-01, §6-#19)**:
  - 교차로별 8개 = 4 접근로 × ① w_lane "the sum of the product between each vehicle's priority weight and its accumulated waiting time across all vehicles present within 200 m of the stop line"(식 5) ② queue_lane "the distance from the stop line to the front bumper of the last queued vehicle, with a maximum detection range of 200 m".
  - 관측 시점: "sampled at the end of each signal phase at the moment the active green light transitions to yellow".
  - 정규화: z-score, "µ and σ are the running mean and standard deviation, updated at each target network synchronization interval" — 이유 "Given the wide range of values produced by the heterogeneous vehicle composition".
  - 측정 가능성: 대기열 길이는 검지기·영상으로 측정 가능하나 **차량별 누적 대기시간**은 개별 차량 추적이 필요 → 전체 관측 쪽(R15와 같은 쪽)에 가까움 (우리 판단).
  - 경과 녹색시간이 필요 없는 구조: 녹색 길이를 행동으로 고르므로 최소·최대 녹색 강제가 없음 → 우리 경과 시간 논리(위 후보)와 대비.
- **결정 축 추가 — 정규화 방식** (🟡 2026-12-01, §6-#19): ⓐ **고정 척도**(물리적 상한으로 나눔 — 예: 대기열 ÷ 차로 길이, R8 0~10) / ⓑ **이동 통계 z-score**(R13 — 학습 중 µ·σ가 바뀌어 같은 상황의 입력값이 학습 초반과 후반에 달라짐, 즉 입력 분포가 계속 움직임 — 우리 판단). 세 알고리즘에 같은 방식을 쓰는 것은 전제(D-ALG-01). 승용차 한 종류(D-ENV-05)라 값 범위가 R13보다 좁아 ⓐ가 가능할 수 있다 → 상태 직접 조사 때 함께 집계.
- **설계 메모 — 직진·좌회전 구분** (🟡 2026-12-01, 우리 추론): R13은 접근로 단위로 합쳐 직진과 회전을 구분하지 않는다(R13은 접근로별 페이즈라 문제가 적음). 우리는 **직진 페이즈와 좌회전 페이즈가 따로**라서, 상태도 좌회전 전용 차로와 직진 전용 차로를 **차로(이동류)별로 구분**해야 에이전트가 "지금 좌회전 페이즈로 넘어갈 가치"를 판단할 수 있다. (2026-12-01: 차로 구성 변경으로 "직진·우회전 공용" → "직진 전용")
- **우회전 차로를 상태에 넣을지** (🟡 2026-12-01, §6-#21, 조사 §3.6.11): 행동(고정 순서 안에서 유지/전환)이 다루는 것은 직진·좌회전이므로 **직진·좌회전 차로 위주로 구성하고 우회전 차로는 빼는 것을 권장**(우리 판단 — 우회전은 녹색을 두고 다른 이동류와 경쟁하지 않음, RX-6 79쪽 계산 방식과도 일치).
  - 뺀 선례: RX-8(FRAP) "there are 8 traffic movements controlled by the signal (right-turn not included)", 상태 = "the number of vehicles on each traffic movement" / RX-22(GESA) "with no need to control the right-turn behaviors, we first gather the observations with eight groups".
  - 넣은 선례: RX-11 유입 12차로 전부("right turn is not restricted"), RX-19(PressLight) 유입 12차로 각각, R18(LibSignal) 모든 차로.
  - → 선례가 갈리므로 상태 직접 조사 때 확정.
- **검토 포인트**: 현재 페이즈를 상태에 포함하는지(마르코프 성질), 실제 검지 장비로 측정 가능한 정보로 한정하는지, 정규화 방식(고정 척도 vs 이동 통계), 차로(이동류)별 구분.
- **Reference**: R8 §III, R15 (§2 행렬 상태·CNN, §3.1.1 그림 4장·격자·CAV 가정, Fig. 4·5, §4.4 Q-learning 베이스라인 25차원, ¶5 2차 집계), R13 Methods (State representation, 식 (5)(6))
- **관련 결정**: D-ENV-01, D-ENV-03, D-ENV-05, D-MDP-01, D-PROB-09
- **결정일**: 2026-11-29 (방침), 2026-11-30 (R15 §3.1.1, 측정 가능성 축, 경과 녹색시간 후보), 2026-12-01 (R13 상태, 정규화 축, 직진·좌회전 구분)

### D-MDP-03. 보상함수 방침
- **상태**: **보상함수는 하나** 🟢 (2026-12-01, 사용자: "우리도 일단 보상함수는 하나로 설계하려고하는데 단일항이될지 다항이 될지는 여러논문들을 통합하고 근거를 확보해서 가장 많이 사용되거나 근거가 충분하고 우리 모델에 적용할 수 있는 함수를 가져오면돼") / **단일 항 vs 여러 항, 구체 함수** 🟡 — 보유 논문 통합 조사(§3.6.2)로 "가장 많이 쓰임 + 근거 충분 + 우리 모델에 적용 가능" 기준으로 선택 → **구체 보상 = 지체(time loss) 🟢 (2026-12-02, 사용자 "오케이 그럼 이걸로 하자", §6-#32)**
  - ~~이전 상태: "하나만 쓴다" 방침 재검토 중(사용자 2026-11-30 "여러 개 쓸 수 있으면 여러 개 쓰는 것도 좋겠다")~~ → 2026-12-01 하나로 확정. 아래 선택지 ②(대안 보상으로 강건성 확인)는 🔵 보류.
- **보유 논문 30편 직접 조사 (2026-11-30, §3.6.2)**:
  - (a) 단일 항 보상 **17편** / (b) 여러 항의 가중합 보상 하나 5편 / (c) 보상 여러 개를 실험 요인으로 비교 5편 / (b)+(c) 3편 → **하나만 쓰는 논문이 가장 많다.**
  - 가중합(8편)은 가중치를 대부분 경험적으로 조정하거나 균등하게 둠. RX-11(Kang 2023, 원문 확인): "it is not easy to pick weights on these terms correctly. Improper weight selection may lead to poor performance and difficulty in training the DRL model [37]. So, most studies only select an evaluation index as the reward [38]."
  - 보상에 쓰인 양(논문 수, 중복 포함): 대기열·정지 차량 13 · 지체(time loss) 12 · 대기시간 11 · pressure 4 · 처리량 3 · 속도 3 · CO₂ 3 · 통행시간 2. 단일 항 17편만 보면 지체 6 · 대기열 5 · 대기시간 3 · pressure 3. → **재집계 (2026-12-02, §6-#31, 논문별 정의 원문 확인)**: 단일 항 17편을 엄격히 읽으면 **지체 5 · 대기열 5** · 대기시간 3 · pressure 3 · 기타 1(R23 "staying time" — 도로 진입부터의 체류 시간이라 지체도 정지 시간도 아님). 이전 "지체 6"은 R23을 지체로 센 값. 지체 5편 중 자유 속도 대비 손실(1 − v/v_max)로 **정의한 것은 R24·RX-16 2편**, 나머지 3편(R14·RX-18·R25)은 정의 없음. 보유 32편 전체(중복 포함): 대기열·정지 14 · 지체 12 · 대기시간 12 · pressure 6.
  - 형태: 단계 간 차이(차분형) 8편, 절대값·구간 누적형 21편.
  - R15 ¶5 2차 집계도 지체·대기시간이 최다(6), 그다음 통행시간·대기열 차이(각 3).
- **선택지 (결정 대기)**:
  - ① 주 보상 하나 — 근거가 가장 강함(17/30). 대기시간·지체·대기열 계열에서 선택.
  - ② **주 보상 하나 + 강건성 확인용 대안 보상 하나** (권장) — 대안 보상은 일부 조건에서만 돌려 "보상을 바꿔도 알고리즘 순위가 유지되는가"를 확인. R8의 OFAT 문제를 피하려면 세 알고리즘 모두에 적용해야 함.
  - ③ 가중합 하나 — 가중치 근거가 약해(RX-11) 비권장. → **🔵 쓰지 않음 (2026-12-01, R17 근거 추가, 아래)**
- **기존 결정 (잠정, 재검토 중)**:
  - 보상함수는 **하나만** 사용한다 (보상함수 비교는 연구 축에 넣지 않음 — 잠정).
  - 선택 기준: 논문들에서 **가장 많이 사용**되고 **근거가 분명한** 보상함수.
  - 수집 결과는 §3.5 설계 요소 비교표의 "보상" 열에 누적한다.
- **현재까지 수집 (R8)**: 6종 — WTMin(대기시간 최소화), ASMax(평균 속도 최대화), TTMin(통행시간 최소화), CTMax(완료 통행 수 최대화), WCTMax(경로 길이 가중 완료 통행 수 최대화), TMQMax(유입 − 정지 차량 수 최대화). R8 결론에서는 WCTMax가 가장 효과적.
- **검토 포인트**: CTMax·TTMin처럼 차량이 경로를 마쳐야 값이 생기는 보상은 지연 보상이라 행동과 결과를 연결하기(credit assignment) 어려울 수 있음. 정지 차량 판정 기준 0.1 m/s(R8, SUMO 기본값과 동일).
- **R8 §IV 결과에서 얻은 주의점** (2026-11-29 추가):
  - **보상과 평가 지표의 불일치**: 대기시간을 직접 줄이도록 설계한 WTMin의 실제 평균 대기시간(44.49초)이 WCTMax(26.33초)보다 나쁨 → "평가 지표와 같은 양을 보상으로 쓰면 그 지표가 가장 좋아진다"는 보장이 없다. 보상 선택 시 학습 안정성·신호 이상 행동까지 함께 봐야 한다. (단, R8의 평균은 서로 다른 평가 구간에서 계산되어 — D-EVAL-01 근거 참고 — 해석에 주의)
  - **보상에 따른 병적 정책**: ASMax·TMQMax는 거의 매 step 전환하는 정책을 만듦 → 보상함수 선택은 최소 녹색 제약(D-ENV-03 (b))과 함께 검토하고, 전환 횟수(D-EVAL-02)로 이상 행동을 점검한다.
  - R8 내 순위: WCTMax가 가장 안정적이고 지표도 가장 좋음(D3QN 기준). 단, 보상 비교가 D3QN 하나로만 이루어져 다른 알고리즘에도 같은 순위가 성립하는지는 알 수 없음.
- **R15 보상 (§3.1.3·Table 1, 2026-11-30 원문 확인)**:
  - 식 (2): "if the speed vᵢ of vehicle i is below 2 m/s, then it is regarded as low-speed driving or waiting, and its waiting time Wᵢ adds one. Once its speed reaches 2 m/s, Wᵢ resets." → 누적 지체가 아니라 **"지금 연속으로 저속·정지 중인 시간"**.
  - 식 (3): **rᵢ = c − c·(Wᵢ/Wₘ)²**, c = 0.15("the upper bound of reward"), Wₘ = 60("threshold value of Wᵢ when reward becomes negative"). Wᵢ > Wₘ이면 음수 → 오래 기다린 차량일수록 페널티가 **제곱으로** 커짐.
  - ⚠️ 불명확: 차량별 rᵢ를 **합치는 방식**(합계/평균) 미기재, Wₘ의 **시간 단위** 미기재("In each time step"이 시뮬레이션 1초면 60초, 결정 1회(15초)면 15분).
- **결정 항목 추가 — 정지(대기) 판정 속도 기준** (🟡 2026-11-30): R8 0.1 m/s(SUMO 기본값과 동일) vs R15 2 m/s("저속 주행 또는 대기"). 보상과 평가 지표(정지 차량 수, D-EVAL-02)에 같은 기준을 쓸지도 함께 정한다. → **확정 🟢 0.1 m/s (2026-12-01, §6-#30)**: SUMO TripInfo waitingTime 정의 "The time in which the vehicle speed was below or equal 0.1 m/s"(RX-24, 원문 확인), R8·R17도 0.1 m/s. 보상과 평가 지표(대기시간·정지 차량 수)에 **같은 기준**을 쓴다. R15의 2 m/s는 쓰지 않음(근거 없음).
- **보상 후보 범주 추가 — 공정성 반영 제곱형** (🟡 2026-11-30): 대기·지체를 제곱해 오래 기다린 차량에 큰 페널티 — R15(연속 대기 제곱), R24(지체 제곱, "공정성 위해", §3.6.2). 선택지 ①②의 구체 보상을 고를 때 "선형형 vs 제곱형"을 함께 검토한다.
- **R13 보상 (Methods 원문 확인 2026-12-01, §6-#19)**: r = −Σ차로 Σ차량 w_veh × t_veh — 우선순위 가중 **누적 대기시간의 음수**, 절대형·단일 항(§3.6.2 분류 (a)). 승용차 한 종류(D-ENV-05)면 가중치가 모두 같아 "누적 대기시간의 음수"가 된다. ⚠️ "The reward signal is also normalized using Eq. 6" → 보상도 **이동 통계 z-score**로 정규화 → 학습 중 µ·σ가 바뀌어 **같은 상황의 보상 값이 학습 시점마다 달라진다**(목표가 움직임 — 우리 판단). 보상 정규화 여부·방식도 D-PROB-09 기재 항목으로 둔다.
- **R26 보상 (2026-12-01, §6-#25)**: r = −Σ 차량 지체 / d_max, "d_max is the maximum expected vehicle delay for that intersection which can be estimated as a multiple of cycle length", d_max = 300초. SUMO "time loss"를 지체로 사용("SUMO does not directly output vehicle delay but instead outputs 'time loss' as a surrogate measure of delay") → **단일 항 지체 보상 + 고정 상수 정규화** 선례(R13 이동 통계 정규화와 대비, D-MDP-02 정규화 축).
- **R17 보상 비교 (2026-12-01, §6-#30, 원문 Table 5~7)**: DQN 하나로 보상 1(대기시간 차분 r = TW_{t−1} − TW_t, 정지 기준 "speed of less than 0.1 m/s") / 보상 2(대기열 차분) / 보상 3(정규화 가중합 β·Q/Q_ref + (1 − β)·W/W_ref의 차분)을 비교. 단일 실행.

  | 시험 | 평균 대기시간 (초) 1 / 2 / 3 | 최대 대기시간 (초) 1 / 2 / 3 | 평균 대기열 (대) 1 / 2 / 3 |
  |---|---|---|---|
  | 1,000대, Δt 10초 | 39 / 60 / 45 | 327 / 520 / 506 | 2.4 / 2.1 / 2.2 |
  | 1,000대, Δt 15초 | 75 / 118 / 92 | 830 / 980 / 660 | 3.1 / 3.16 / 3.11 |
  | 2,000대, Δt 10초 | 304 / 523 / 559 | 1,711 / 3,993 / 3,264 | 12 / 9.8 / 10.1 |

  - 저자 결론: "the composite reward does not consistently achieve the best value for every metric and traffic-demand level". 고수요에서 합성 보상은 평균 대기시간이 가장 나쁨(559초) → 보상 간 순위가 수요 수준에 따라 바뀜.
- **단일 항 vs 다항 → 단일 항 🟢, 가중합 🔵** (2026-12-01, 사용자 "다 기록해줘", §6-#30) — 사용자 기준("여러논문들을 통합하고 근거를 확보해서 가장 많이 사용되거나 근거가 충분하고 우리 모델에 적용할 수 있는 함수")에 따라:
  - ① 가장 많이 사용: 보유 30편 중 단일 항 17편(§3.6.2).
  - ② 근거: RX-11 "it is not easy to pick weights on these terms correctly. Improper weight selection may lead to poor performance", R17의 직접 비교에서 합성 보상이 일관되게 이기지 못함.
  - ③ 우리 모델에 적용 가능성: 합성 보상은 Q_ref·W_ref·β 세 값이 필요한데 R17도 "These reference values were selected from the expected operating range of the simulation environment"라고만 쓰고 값을 밝히지 않음 → **근거 없이 정해야 하는 값이 셋 늘어남**(우리 원칙 "근거가 확보되어야만 쓸 수 있어"와 충돌).
  - **가중합을 쓰지 않는 이유 — 논문 근거 정리** (2026-12-02, 사용자 "알겠어", §6-#31, 원문 확인):
    - RX-19(PressLight) 서론 + Fig. 1(a): "tuning the weights on these terms could lead to largely different results in terms of travel time", 그림 설명 "A heuristic parameter tuning of reward function could result in different performances" → 가중치만 바꿔도 결과가 크게 달라짐을 **실험 그림으로** 보임.
    - RX-11: "it is not easy to pick weights on these terms correctly. Improper weight selection may lead to poor performance and difficulty in training the DRL model [37]. So, most studies only select an evaluation index as the reward [38]." ([37] = RX-19 PressLight, [38] = Chu et al. 다중 에이전트 DRL)
    - RX-7 §5.1.5: 가중치 조합 3개(0.33/0.33/0.33, 0.4/0.4/0.2, 0.6/0.3/0.1)를 조합마다 100 에피소드씩 학습 → "adjusting weights in the multi-objective reward function strongly affects traffic efficiency, safety, and CO₂ emissions" → 가중치가 결과를 바꾸고, 조합마다 재학습이 필요(실행 수 증가).
    - R17 Table 5~7: 합성 보상이 "does not consistently achieve the best value", 기준값 Q_ref·W_ref 미공개(위 ③).
    - R7: "Multiple experiments have shown that setting the weighting coefficient …", "necessary to dynamically adjust the weight coefficients of carbon emissions and waiting time" → 가중치를 시행착오로 정함.
    - RX-9 (**2차 인용**): Zheng et al. 2019 [24]가 "found that formulating reward as queue length achieves better performance than the above mentioned formulae including the weighted sum of different reward definitions" — 원문 미확보(§4 확보 후보).
    - **반대 근거와 적용 범위**: R1 9-11쪽 적응 신호의 목표 "minimize total intersection delay, or some weighted combination of intersection delay and stops" → 실무에도 가중 조합이 있다. 그러나 R1 3-19쪽 "Stops tend to be used more frequently in arterial applications where progression between intersections (and thus reduction of stops) is a desired objective" → 정지 횟수 가중은 간선 연동용이고 우리는 독립 교차로라 해당하지 않음(우리 판단). R1 9-11쪽도 "the traffic engineer must ensure that the metric matches … the proper optimization objective"라고만 함.
- **단일 항의 범주 → 대기시간·지체 계열 (🟡 후보 좁힘, 2026-12-01, §6-#30)**: 대기열 계열은 제외 방향. → **지체로 확정 🟢 (2026-12-02, §6-#32)**
  - 근거: R17 대기열 보상은 최대 대기시간이 가장 김(520 / 980 / 3,993초), R17 "waiting time is a temporal measure … and can reveal prolonged delay or phase starvation" / R26 전체 지체 보상에서 교통량이 적은 이동류가 손해 → 우리 좌회전(전체의 20 %)이 같은 위험.
  - 우리 설계 메모: 고정 순서 + 최대 녹색(D-MDP-01, D-ENV-03)이라 한 페이즈가 영영 녹색을 못 받는 굶주림은 구조적으로 막힘 → 대기열 보상의 단점이 R17(순서 없는 페이즈 선택)보다 작을 수 있음(우리 추론). 그래도 차량별 대기 시간을 직접 반영하는 쪽이 평가 지표와 맞음.
  - 반대 사례: R8에서는 대기시간 보상(WTMin)이 대기시간 지표에서 1등이 아니었음 → "보상 = 지표면 그 지표가 가장 좋다"는 일반 법칙은 아님(R17은 지지, R8은 반대).
  - **최종 선택(대기시간 vs 지체 time loss)은 주 지표(D-EVAL-02)와 함께** 정한다. → **함께 결정 완료 (2026-12-02)**: 보상 = 지체, 주 지표 = 차량당 평균 지체.
- **"가장 많이 쓴 보상"으로 고르면? — 빈도 확인 결과** (2026-12-02, 사용자 "논문들에서 가장 많이 공통적으로 사용한 보상함수를 고른다면? 그렇게 해도 문제가 없는지 확인하고", §6-#31):
  - **빈도만으로는 하나로 정해지지 않는다 — 지체와 대기열이 거의 동률.** 단일 항 17편 엄격 집계 지체 5 = 대기열 5(R23을 지체로 세면 6 : 5), R13·R26을 더하면 6 : 5, LibSignal·RESCO(알고리즘마다 보상이 다른 라이브러리)를 빼면 5 : 4, RX-10의 대기열 모델까지 세면 대기열 6. 지체를 "자유 속도 대비 손실"로 정의한 논문만 세면 2~3편으로 대기열이 앞선다. 32편 전체로 세면 대기열 14 > 지체 12 = 대기시간 12.
  - 따라서 빈도 기준(사용자 기준 ①)은 **지체와 대기열 두 후보로 좁히는 데까지** 쓰고, 둘 사이는 기준서(RX-6 우선 규칙)와 보고된 문제로 가른다.
  - **보고된 문제 — 지체 보상**: R22 보상 해킹(통과 후 집계 → 구현으로 회피 가능, 위 "구현 주의"), R26 "movements with very small demand may receive less priority"(→ 이동류별 분해로 확인, D-EVAL-02), R25 "this may be in conflict with … minimization of delay"(공정성), R24는 공정성 때문에 제곱, RX-13 "the RL algorithm for delay minimization led to the smallest throughput"(과포화에서 — RX-13도 지체는 비포화에만 씀), R18 근사 지체 ≠ 실제 지체(평가 지표 쪽 지적).
  - **보고된 문제 — 대기열 보상**: R17 대기열 보상의 평균·최대 대기시간이 가장 김(60 / 520초 vs 대기시간 보상 39 / 327초, 고수요 최대 3,993 vs 1,711초), RX-7 "Reward 2, which emphasizes queue reduction, lowered average delays by 22 %, but increased traffic conflicts by 15 %", R5(RESCO) 대기열 보상은 "fails to normalize the benefits from optimized signal operation over travel times", R18 대기 상태 정의에 따라 성능이 "largely influence", R4 빈 도로에서 전환을 반복해도 같은 보상(대기 계열 공통, 추론).
  - **대기열 쪽 긍정 근거**: RX-8(FRAP) "Optimizing queue length has been proved to be equivalent to optimizing travel time"(근거 논문 인용), RX-9가 Zheng 2019를 인용(가중합보다 나음, 2차 인용).
  - **정리 (우리 판단)**: 빈도는 동률 → 기준서(RX-6 74쪽 "평균지체의 최소화", 89쪽 Webster 최적주기 = 지체 최소화, R1 3-14쪽 제어지체 서비스 수준)가 **지체**를 가리키고, 지체의 문제는 구현(누적 방식)과 평가(이동류별 분해)로 대응할 수 있지만 대기열의 문제(긴 최대 대기, 대기 정의 민감도)는 우리 좌회전(20 %) 같은 소수 이동류에 불리할 수 있다 → **권장: 보상 = 지체(time loss), 주 지표 = 차량당 평균 지체.** → **확정 🟢 (2026-12-02, 사용자 "오케이 그럼 이걸로 하자", §6-#32)**.
- **지체 보상 구현 주의** (🟢 원칙 2026-12-02, §6-#31): 지체를 보상에 쓸 때는 **접근로에 있는 차량의 지체를 step마다 누적**해 계산하고, 차량이 통과한 뒤 나오는 집계값(tripinfo timeLoss)은 보상에 쓰지 않는다.
  - 근거(반면교사, 원문 확인): R22 "As the vehicle delay in PTV VISSIM is only counted after a vehicle passes the intersection, agents would converge to suboptimal policies that prevented vehicles from crossing the intersection to avoid the associated penalty." / R18(LibSignal) §2.2: 속도로 근사한 지체는 "this approximated delay is not reflecting the actual delay"(근사식은 R18 §4.2, 원문 추가 확인 필요).
  - 차량별 지체율 정의 선례: R24 dᵢ(t) = 1 − vᵢ(t)/v_max("Minimizing delay translates to minimizing the lost travel time"). 우리 구현이 SUMO time loss 누적값과 맞는지 **시험 실행에서 확인**(§4).
  - 대기시간을 보조 지표로 잴 때도 SUMO의 누적 대기시간 계산 방식(관련 옵션 포함)을 문서로 확인한다(미확인).
- **보상 계산 범위** (🟡 2026-12-01, §6-#21, 조사 §3.6.11): 상태와 **같은 범위(직진·좌회전 차로)**로 계산하는 것을 권장 — 에이전트가 직접 바꿀 수 없는 우회전 대기를 보상에 넣으면 학습 신호에 잡음이 섞일 수 있음(우리 판단). 선례: RX-8(FRAP) 보상 "the average queue length of each traffic movement"(신호 제어 8개 이동류) / 대비: RX-11 CO₂(전체 차량), RX-19 압력(목표는 "average travel time of all vehicles"). 우회전 악화 여부는 평가 지표(D-EVAL-02 이동류별 분해)에서 확인. 보상함수 결정 때 함께 확정.
- **고려한 대안**: R8처럼 여러 보상함수 비교 — 연구 축이 알고리즘 × 수요 수준으로 이미 2개라 범위 과다, 잠정 기각.
- **Reference**: R8 §III·§IV·결론, R17 (Reward functions 식 (1)~(8)·Table 5~7·Conclusion), R15 ¶5 (2차 집계)·§3.1.3 식 (2)(3)·Table 1, R13 Methods (Reward, 식 (6) 보상 정규화), R24, RX-11, §3.6.2 (30편 조사)
- **관련 결정**: D-PROB-05, D-PROB-09, D-EXP-01, D-ENV-03, D-EVAL-02
- **결정일**: 2026-11-29 (잠정), 2026-11-30 (재검토 착수, 조사 결과 추가, R15 보상 상세·정지 판정 기준·제곱형 범주), 2026-12-01 (보상 하나 🟢, 단일 항 🟢, 정지 기준 0.1 m/s 🟢, 대기시간·지체 계열 🟡), 2026-12-02 (가중합 근거, 빈도 재집계, **보상 = 지체 🟢**)

### 2.5 알고리즘 및 네트워크 (ALG)

### D-ALG-01. 알고리즘 정의와 통제된 비교(Controlled Comparison) 원칙
- **상태**: 🟢 확정
- **결정**: 세 알고리즘은 **원논문 정의**를 따르며, 비교 대상 간에는 **해당 알고리즘의 핵심 요소 하나만** 다르게 하고 나머지 구성은 모두 동일하게 유지한다.
  - **DQN** (R10): Experience Replay + **Target Network** 포함. 타깃 `y = r + γ · max_a' Q_target(s', a')`.
  - **Double DQN** (R11): DQN과 동일하되 **타깃 계산만** 변경 — 행동 선택은 온라인 네트워크, 가치 평가는 target network. `y = r + γ · Q_target(s', argmax_a' Q_online(s', a'))`. 목적: max 연산자로 인한 **과대추정(overestimation) 편향 완화**.
  - **Dueling DQN** (R12): DQN과 동일하되 **네트워크 구조만** 변경 — 가치 스트림 V(s)(출력 1개)와 이점 스트림 A(s,a)(출력 |A|개)로 분리 후 `Q = V + (A − mean_a' A)`로 결합. 타깃 계산은 DQN과 동일.
  - 공통으로 고정할 요소(예): 상태·행동·보상 정의, 은닉층 규모(가능한 범위에서), 옵티마이저, 학습률, replay buffer 크기, 배치 크기, target 업데이트 주기, 탐색 스케줄, 학습 스텝 수, 시드 집합. — 구체 값은 HP 단계에서 결정.
  - **경험 재생을 세 알고리즘에 공통으로 쓰는 근거** (2026-11-30): Q-learning은 **정책 외 학습(off-policy)**이라(R9; R15 §2도 "model-free, value-based, and off-policy"로 명시) 과거 정책이 만든 경험으로 현재 정책을 학습할 수 있다 → 경험 재생이 성립. Double DQN·Dueling DQN도 같은 Q-learning 계열이므로 **같은 재생 메모리 구조와 설정**을 공유한다. 1차 출처: R10 (Methods), RX-20.
  - **"DQN" 표기가 모호한 사례 2편째 (R17, 2026-12-01, §6-#30)**: 설정 표에 경험 재생은 있으나 target network가 없음(쓰였는지 알 수 없음, R8은 미사용 정황) → TSC 논문의 "DQN"이 R10 정의와 같다고 가정할 수 없으므로 우리는 구성 요소(target network·갱신 주기)를 명시한다.
- **근거**:
  - 비교 연구에서 두 가지 이상이 동시에 달라지면 성능 차이의 원인을 특정할 수 없음 → 한 요소만 바꾸는 통제된 비교가 필요.
  - R8은 §II-B DQN 수식(2)를 같은 네트워크로 타깃을 계산하는 형태로 서술하고, §II-C에서 target network를 Double DQN의 특징처럼 설명함 → R8의 DQN–DDQN 비교에는 target network 유무와 타깃 계산 방식이 **동시에** 달라졌을 가능성이 있음. 이를 반면교사로 삼는다.
  - R8 Table I(§III에서 참조, 지면상 §IV 첫 단에 위치)에서 target network 업데이트 주기를 **"Target model weight updating frequency in Double DQN" = 500**으로만 기재 → R8의 DQN에 target network가 없었다는 **정황이 강화됨** (명시적 서술은 없어 결정적 증거는 아님).
  - **R8 §IV Table II (2026-11-29 추가)**: 평균 대기시간이 **DQN 39.97초 ≈ Dueling 40.31초** / **Double 27.75초 ≈ D3QN 26.33초**로 두 그룹으로 나뉘고, 이 경계가 **target network 유무와 정확히 일치**한다. R8의 기본 DQN → Double DQN 사이에는 ① target network 도입 ② 다음 행동의 선택(온라인)과 가치 평가(target) 분리가 **동시에** 적용되었으므로, 관측된 차이에서 두 변화의 개별 기여도를 식별할 수 없다. → 통제된 비교 원칙의 가장 직접적인 반면교사 사례. (R8이 혼입을 명시하지 않았으므로 "정황"으로 기록)
  - **R13 (2026-11-30, §6-#17)**: Case 2(직접 좌회전 허용)가 항상 더 좋지만 "this improvement is interpreted as the **combined effect** of DRL-based control and a less restrictive traffic policy" → 회전 정책과 제어가 함께 바뀌어 효과를 분리할 수 없음을 **스스로 인정**. 혼입 자체는 반면교사, 한계를 명시한 서술 방식은 좋은 예. (혼입 사례: R8 target network, RX-18·R15 수요·분포, R13 정책·제어)
  - 알고리즘 정의는 R8이 아니라 **원논문 R10, R11, R12**를 인용한다.
- **세부 결정 — DQN은 표준 DQN(R10)을 사용** (🟢 2026-11-29, 팀 결정): 수업에서 배운 형태, 즉 주기적으로 가중치를 복사하는 **target network를 포함한 DQN**을 기준 모델로 쓴다. 그러면 DQN → Double DQN 비교에서 target network는 양쪽에 동일하게 있고 **타깃 계산 방식만** 달라진다.

  | 비교 조건 | 다음 행동을 고르는 네트워크 | 고른 행동의 가치를 평가하는 네트워크 | 학습 타깃 y |
  |---|---|---|---|
  | R8의 기본 DQN (§II-B 수식 2) | 온라인 θ | 온라인 θ | `r + γ · max_a' Q_θ(s', a')` |
  | **표준 DQN (R10, 우리 채택)** | target θ⁻ | target θ⁻ | `r + γ · max_a' Q_θ⁻(s', a')` |
  | **Double DQN (R11, 우리 채택)** | 온라인 θ | target θ⁻ | `r + γ · Q_θ⁻(s', argmax_a' Q_θ(s', a'))` |

  - R8 기본 DQN → 표준 DQN = target network 도입 효과 / 표준 DQN → Double DQN = 행동 선택·평가 분리 효과. 우리 비교는 후자만 본다.
  - R11 원논문도 표준 DQN에 이미 있던 target network를 그대로 두고, 타깃 계산에서 행동을 고르는 네트워크만 바꾼다 (R11 원문 확인 시 해당 문장 위치 기록 TODO).
  - **교통 분야 선례 (2026-11-30)**: R15 §2 (원문 확인) — "DQN modifies standard Q-learning in two ways … experience replay … after every C update, we clone the network Q to obtain a target network Q̂ and use Q̂ for generating the Q-learning targets … This modification makes the algorithm more stable" (R10 인용) → R15는 **표준 DQN**을 사용. target network가 없었을 정황인 R8과 대비되는, 표준 DQN을 쓴 교통 신호 제어 선례. (R23도 제목에 "Experience Replay and Target Network"가 있어 읽으면 선례 추가 예상)
  - **교통 분야 선례 2 (2026-12-01, R13 Methods 원문 확인)**: "In DQN, only Q̂ is used to select and evaluate the a′ⱼ", DDQN "Q is employed to select an a′ⱼ at s′ⱼ … while Q̂ is used to evaluate", Dueling은 V·A 분리 후 평균을 빼서 결합(식 2·3), Dueling DDQN은 식 (4) → **위 표의 표준 DQN·Double DQN 정의와 정확히 같다.** 표준 DQN 교통 선례 2편(R15, R13).
  - **하이퍼파라미터 공유 선례 (R13 Table 3)**: 표 하나(학습률·γ·ε·재생 메모리·배치·target 주기·에피소드·은닉층)를 **네 알고리즘이 공유** — "변형끼리 나머지 구성을 같게 둔다"는 이 결정의 선례. 값은 §2.6·§3.5에 참고값으로만 둔다.
  - ⚠️ 공유의 대가 (2026-12-01, §6-#23): 한 세트가 특정 변형에 더 맞으면 그 변형이 유리해질 수 있다 → 한계 L12로 기록, 완화책 🟡 (우리 추론).
  - ⚠️ R13 내부 불일치: Methods의 Dueling 설명(R12와 같음)과 서론 ¶6("DDQN and Dueling DQN were introduced to address this issue [overestimate bias]")이 서로 다름 → 각 변형의 목적은 원논문으로 서술(D-PROB-08 세부 원칙)한다는 결정을 다시 뒷받침.
- **고려한 대안**: R8의 알고리즘 서술을 그대로 따름 — 원논문과 불일치(target network 귀속, Dueling 출력 수 서술 오류)로 기각. / R8처럼 target network 없는 DQN을 기준으로 둠 — 두 요인이 혼입되어 기각.
- **Reference**: R10, R11, R12 (정의), R9·RX-20 (off-policy와 경험 재생), R15 §2·R13 Methods Algorithm (표준 DQN 교통 선례), R13 Table 3 (하이퍼파라미터 공유 선례), R8 §II-B~D·Table I·Table II (반면교사)
- **관련 결정**: D-PROB-01, D-EXP-03
- **결정일**: 2026-11-29 (원칙), 2026-11-29 (표준 DQN 채택, Table II 근거 추가)

### 2.6 하이퍼파라미터 (HP)

_아직 결정 없음._ 논문별 값은 §3.5 비교표에 참고값으로 누적한다.

- **R13 Table 3 (2026-12-01, 참고값)**: 학습률 0.00001, γ 0.99, ε 1.0 → 0.01(감소율 "0.0001 per step"), 재생 메모리 5,000, 배치 256, target "Every 1000 steps", 학습 100 에피소드, 은닉층 "512 neurons, 4 layers", Adam·MSE. 네 알고리즘 공유(D-ALG-01 선례).
- **R17 Table 2 (2026-12-01, 참고값, §6-#30)**: 입력 80(8 이동류 차로군 × 10칸 점유 0/1) → 완전연결 은닉층 **5 × 400**(ReLU) → 출력 4(선형). Adam, MSE, 학습률 0.001, **γ 0.75**, 배치 100, 재생 메모리 50,000, 최소 재생 600, **에피소드가 끝난 뒤 800회 갱신**(step마다 갱신 아님), 100 에피소드 × 5,400초. target network·ε 미기재.
  - γ 0.75 × Δt 10초 → 실효 시계 ≈ 10 / (1 − 0.75) = **40초**(우리 계산) — R8 ≈ 10초, R15 ≈ 150초와 함께 γ–Δt 결정(§4)의 참고값.
  - ⚠️ **step 단위 미기재**: step이 결정 1회라면 학습 전체 ≈ 100 에피소드 × 결정 약 80회(2,500초 ÷ 평균 약 30초, **우리 추정**) ≈ 8,000 step → 감소율 0.0001/step이면 **학습이 끝날 때도 ε ≈ 0.2**(선형 감소 가정, 우리 계산). step이 시뮬레이션 1초라면 금방 최솟값에 도달. 어느 쪽인지 판단할 수 없다 → 우리는 ε 스케줄을 **결정 횟수 기준**으로 정의하고 단위를 명시한다(D-PROB-09).
  - 재생 메모리 5,000은 전체 전이 수(약 8,000, 추정)와 비슷한 규모.
  - 학습 시작: "If the experiences stored in D are sufficient or exceed the minibatch size (B)" → 재생 메모리가 배치 크기만큼 차면 바로 학습(따로 채우는 단계 없음). R15는 100 step 관측 후 학습(§4 IMPL 항목과 연결). **주의** (2026-11-30): R15 Table 1처럼 표와 본문이 어긋나거나 비정상적인 값(학습률 α 0.9, ε 모순, 재생 메모리 1,000)이 있는 논문의 값은 **참고값으로만** 쓰고 근거로 쓰지 않는다 (R15 노트 §3). 열린 항목은 §4 "알고리즘·하이퍼파라미터" 참고.
- **학습량 참고값 (2026-12-01, §6-#22)**: R13 Fig. 4 학습 곡선은 100 에피소드 중 **약 40~50 에피소드에서 평탄**(우리 눈 판독), 이후 네 변형의 곡선이 겹침 → 수렴의 약 2배를 학습. R15도 수렴 약 90 / 학습 200 에피소드. 우리 학습량도 시험 실행에서 본 수렴 시점의 약 2배를 기준 후보로 둔다(🟡).

### 2.7 실험 설계 (EXP)

### D-EXP-02. 비RL 베이스라인 후보군
- **상태**: 🟡 논의 중 — 후보군 등록, 최종 선택은 실험 설계 단계에서 확정
- **선정 원칙** (🟢 사용자 2026-11-30): "기존 방법보다 좋아야 우리 모델을 쓸 이유가 생긴다." → 어떤 베이스라인을 **왜** 기준선으로 삼는지 근거를 확보하고, 논문을 읽으며 후보를 계속 집계해 단일 교차로 프로젝트에 맞는 비교 모델을 정한다. 실질 기준: **단일 교차로 + SUMO에서 재현 가능 + 논문에서 많이 쓰임 + 기준서로 파라미터를 정할 수 있음**.
- **지금까지의 사용 현황** (§3.6.8): Webster 고정 신호 — R15, RX-7, RX-11, RX-18 / 고정 신호(일반) — R13, R5 / Max-pressure — R13, R5, RX-11, R24 / 감응 신호 — RX-7, R26, R7 / LQF — R15, R13 / SOTL — R24.
- **SCOOT·SCATS** (잠정 제외): R15 서론이 한계를 지적만 하고([4]~[6]), 지금까지 읽은 논문 중 실험 베이스라인으로 구현한 사례가 없다. 상용 시스템이라 SUMO에서 원래 알고리즘대로 재현하기 어렵다 (팀 판단 — 근거 문헌 보충 필요).
- **파라미터 설정 근거** (2026-11-30):
  - Webster 고정 신호 — **RX-6 89~90쪽 절차**: Webster 최적 주기(v/c ≤ 1.0에만 적용), 임계차로 소요현시율 비례 녹색 배분, 최소녹색 미달 시 "주기가 90초 이하일 경우는 5초씩, 100초이상일 경우는 10초씩 증가시켜가며" 재배분. 같은 계산이 최대 녹색(D-ENV-03)에도 쓰여 일관성이 생긴다.
  - Webster·최대 녹색 계산은 **직진·좌회전 이동류만** 사용 (우회전 전용차로, RX-6 79쪽, 2026-12-01).
  - 감응 신호 — **RX-6 68~69쪽**(초기시간, 단위연장시간 = 최대허용차두간격 3.0~4.0초 기반, 최대녹색) + **R1 §5.4**(passage time, recall).
  - **R15 Webster 사례 (2026-11-30, §4.4)**: SL3에서 페이즈 녹색 "15 s, 33 s, 8 s, and 17 s". 우리가 역산한 임계 y값(직진 2차로·포화교통류율 2,000/1,800 가정: 남북 직진 0.125, 남북 좌 0.278, 동서 직진 0.063, 동서 좌 0.139) 비율과 대체로 일치 (**우리 역산**, R15는 계산 과정 미공개). 동서 직진 **8초는 RX-6 88쪽 직진 최소 15초 미달** → R15는 최소 녹색을 적용하지 않음. 우리는 RX-6 89~90쪽 재배분 절차를 적용한다.
- **베이스라인 공정성 원칙** (🟢 2026-11-30, §6-#16): 모든 베이스라인(Webster, 감응, LQF, Max-pressure 등)은 RL과 **같은 운영 제약** — 최소 녹색(직진 15·좌 5초), 최대 녹색, 황색 3초, 전적색 2초, 해당되면 같은 결정 간격 — 에서 실행한다. 약한(제약 없는) 베이스라인을 이겨서 생기는 성능 과장을 막기 위함.
  - 반면교사 R15 §4.4·§4.5.1: LQF는 최대 녹색·공정성 제약 없이 15초마다 차량이 가장 많은 방향에 녹색 → SL2에서 "the small number of vehicles accumulated in North-South direction will never meet the green signal"(굶주림), 보상 0.08. 반면 DQN에는 "3라운드 초과 유지 금지" 상한이 있었음. Webster도 최소 녹색 미적용(위).
  - 원칙의 한계: 어떤 베이스라인은 원래 정의에 해당 제약이 없을 수 있음(LQF의 순서 건너뛰기 등) → 제약을 더한 변형을 쓰면 그 사실을 보고서에 명시.
- **적응형 베이스라인을 반드시 포함** (🟢 2026-11-30, §6-#17): R13 Abstract "DRL-based controllers generally outperform FTSC and **remain competitive against** adaptive baselines" → DRL이 LQF·Max Pressure는 확실히 이기지 못함. **고정 신호만 이기는 비교는 성능을 과장**하므로, 고정 신호(Webster) 외에 **적응형 베이스라인 최소 1개**(Max Pressure 또는 감응 신호)를 넣는다. R13에서는 두 적응형 베이스라인이 심사 과정에서 추가됨("the revised evaluation also includes …", §6-#17).
  - R13의 베이스라인 조건(본문 일부 확인): "evaluated under the same traffic demand, vehicle composition, simulation duration, and turning-policy scenarios as the DRL-based methods" — 운영 제약(최소·최대 녹색)까지 같았는지는 Methods 정독 때 확인. 고정 신호는 "manual tuning"으로 **주기 30초** 선택 → 4페이즈 주기로는 매우 짧아 Methods에서 페이즈 구성 확인 필요.
  - **Methods 정독 결과 (2026-12-01, §6-#19)**: ① FTSC "After manual tuning, a 30 s cycle length was selected for each case because it produced the shortest average waiting time (t_veh) and the highest average speed" → 4페이즈(Fig. 3)에 주기 30초면 페이즈당 약 7.5초 − 황색이라 비현실적으로 짧음. **"페이즈당 30초"를 뜻했을 가능성**도 있음(원문으로 판단 불가). 또 튜닝 기준이 **평가 지표 그 자체**(t_veh, v_veh)라 평가 시나리오에 맞춘 튜닝으로 보임. ② LQF·Max Pressure의 녹색 길이 규칙, 최소·최대 녹색, 황색·전적색이 **적혀 있지 않음** → 우리 공정성 원칙(같은 운영 제약)이 지켜졌는지 **확인할 수 없다**. → 우리는 각 베이스라인의 파라미터와 그 결정 근거(RX-6 절차)를 표로 보고한다(D-PROB-09).
  - **Results (2026-12-01, §6-#22)**: 평균 대기시간 — Case 1: FTSC 233.05 / LQF 197.81 / Max Pressure 201.65 / DRL 평균 최저 186.32초, Case 2: 182.66 / 162.70 / **147.17** / 140.87초(학습 데이터 기준). 비학습 방식 중 **Max Pressure가 가장 강함**(Case 2, 구급차 대기도 최저). DRL 대비 차이는 적응형 베이스라인과 **4~6%**, FTSC와 **약 20%**, 온라인 평균(Table 13: 147.89~149.52초)으로는 Max Pressure와 **거의 같음** → 약한 고정 신호만 이기면 성능이 과장된다는 원칙의 수치 사례. **적응형 베이스라인 1순위 후보 = Max Pressure** (🟢 2026-12-01).
- **기준선 구성** (🟢 2026-12-01, 사용자 "그래", §6-#25): **Webster 고정 신호 + 감응 신호 + Max Pressure** 세 가지. 모두 RL과 같은 운영 제약(최소 녹색, 황색, 전적색, 해당 시 최대 녹색)에서 실행.
  - 감응 신호 추가 이유: R26 "RL-based signal control algorithms are often benchmarked primarily against fixed-time signal control, rather than ASC, which represents the prevailing state of practice" — 현장 표준과 비교해야 "기존 방식보다 나은가"에 답할 수 있다. 우리 문제 정의(D-PROB-03)도 감응 신호의 한계를 지적. 파라미터는 RX-6 68~69쪽(초기시간, 단위연장시간, 최대녹색) + R1 §5.4. 학습이 없어 계산 비용이 거의 없다.
  - 공정성 선례: R26 ASC는 "the same minimum green and clearance intervals used in the RL formulation are applied" (Synchro로 패턴마다 최적화 — 우리는 Synchro 대신 RX-6 절차).
  - Max Pressure: R13에서 가장 강한 비학습 기준선(§6-#22). Webster: 최소 기준선(RX-6 89~90쪽).
- **결정 (잠정)**: RL 알고리즘 간 비교와 별도로, 고전 신호 제어 방법을 **정량적 베이스라인**으로 함께 비교한다. 후보:
  - **고정 신호 (Webster 공식 기반)** — 사이클 길이·녹색시간 배분을 Webster 공식으로 산정. "기존 방식 대비 개선"을 보여주는 최소 기준선. (D-PROB-03의 고정 신호 한계와 직접 연결)
  - **Max-pressure** — 유입 차량 수 − 유출 차량 수(압력)가 최대인 페이즈 선택. 강력한 비학습 적응형 기준선.
  - (선택) **감응 신호(actuated)** 또는 **SOTL** — 규칙 기반 적응형 제어. D-PROB-03의 감응 신호 한계와 연결.
  - (선택, 2026-11-29 추가) **LQF (Longest Queue First)** — 대기열이 가장 긴 방향에 녹색을 주는 규칙 기반 적응형 제어. R15 서론: "robust adaptive algorithm"이지만 짧은 대기열의 차량에 불공정할 수 있다고 소개 (R15 내부 인용 [9], [10]). ※ 우리처럼 페이즈 순서를 고정한 환경에서는 LQF가 순서를 건너뛰므로 행동 공간이 다른 기준선이 됨 → 채택 시 이 차이를 명시해야 함. **원문 확인 (2026-11-30)**: R15 §4.4 "In every fixed step (same as our method.), this method always chooses the direction with the highest number of cars be green, which means the sequence of phases can be disrupted."
  - 제외: GreenWave — 다중 교차로(오프셋) 전제 방법이므로 단일 교차로 환경에서는 해당 없음 (환경이 다중 교차로로 정해지면 재검토).
- **근거**:
  - R8 §II는 Webster, GreenWave, SOTL, Max-pressure를 소개만 하고 **실험에서 정량 비교하지 않음** (결론에서 고정 주기와 유사하게 동작한다고 정성적으로만 언급) → R8의 한계이자 우리가 보완할 수 있는 지점.
  - RL끼리만 비교하면 "RL이 기존 방법보다 나은가"를 답할 수 없음 → 비RL 기준선 필요.
  - **R15 (Abstract, 2026-11-29 추가)**: Q-learning, LQF, **Webster 고정 신호**와 **실제로 정량 비교** → Webster 베이스라인의 TSC 선례 (R8은 소개만 함). 비교 방법 상세는 R15 §4.4에서 확인.
  - R8 §V S6: R8 스스로 RL을 "전통적 방법을 **보완**하는 용도"로 위치시킴 → 그렇다면 전통적 방법과의 정량 비교가 있어야 보완 효과를 말할 수 있다 (2026-11-29 추가).
- **고려한 대안**: RL 3종만 비교 — 실용적 의미(기존 방식 대비 개선)를 보일 수 없어 기각 예정.
- **Reference**: R8 §II (고전 방법 소개, 정량 비교 부재), R8 §V S6, R15 (Abstract; Webster·LQF 정량 비교 선례; §4.4·§4.5.1 Webster 녹색 8초·LQF 굶주림 — 공정성 원칙 반면교사), R13 (Abstract "remain competitive", Adaptive baseline controllers — 적응형 베이스라인 필요성), R1 §5.4 (감응 파라미터), RX-6 68~69·89~90쪽 (감응·Webster 절차), RX-1 Webster 1958 (원출처), RX-2 Varaiya 2013 (Max-pressure 원출처), RX-4·RX-5 (LQF 원출처, R15 [9]·[10]), §3.6.8
- **검증 TODO**: 각 베이스라인의 원논문 확보, 다른 TSC 논문(R5, R13, R17 등)이 어떤 베이스라인을 썼는지 확인.
- **관련 결정**: D-PROB-03, D-ALG-01
- **결정일**: 2026-11-29 (잠정)

### D-EXP-03. 실험 설계: 알고리즘 × 수요 수준 전체 조합(Full Factorial)
- **상태**: 🟢 확정
- **결정**: 알고리즘 3종(DQN, Double DQN, Dueling DQN) × 수요 수준 3단계(저·중·고)의 **9개 조합을 모두** 학습·평가한다. 보상함수·상태·행동·하이퍼파라미터는 모든 조합에서 동일하게 고정한다 (D-ALG-01, D-MDP-03).
- **근거**:
  - 우리 연구 질문은 "수요 수준에 따라 알고리즘 간 **상대적 우위가 바뀌는가**"(D-PROB-05) → 알고리즘과 수요의 **상호작용**을 봐야 하므로 모든 조합이 필요하다.
  - R8 반면교사: 한 번에 한 요인만 바꾸는 방식(OFAT). Table II에서 **D3QN 행과 WCTMax 행의 수치가 완전히 같음**(56,181 / 3.645 / 26.33) → 알고리즘 비교는 WCTMax 보상 하나로, 보상함수 비교는 D3QN 하나로만 수행. 본문에 알고리즘 비교에 쓴 보상이 명시되지 않음. 이 설계로는 알고리즘 × 보상의 상호작용을 볼 수 없다.
- **계산 예산 메모** (🟡 2026-11-30, §6-#16): 시드 5개를 가정하면 학습 실행 수는

  | 실험 | 계산 | 실행 수 |
  |---|---|---|
  | 본 실험 (D-EXP-03) | 3 알고리즘 × 3 수요 × 5 | 45 |
  | Δt 민감도 (D-EXP-04) | ~~3 알고리즘 × 4 Δt × 3 수요 × 5 = 180~~ → 3 알고리즘 × **3 Δt** × 3 수요 × **3 시드** (2026-12-02) | **81** |
  | 불균형 보조 실험 (D-EXP-05) | 3 알고리즘 × 5 | 15 |
  | 합계 | | ~~약 240~~ → **약 141** (2026-12-02) |

  - 참고: R15는 단일 교차로 학습 1회(200 에피소드, CNN)에 노트북 CPU로 6시간 (Table 7). 벡터형 MLP면 훨씬 빠를 것으로 예상되나 측정 전.
  - → **시험 실행(pilot)으로 1회 시간을 잰 뒤** 시드 수와 민감도 실험 범위를 확정한다. 줄여야 할 경우의 우선순위(예: 민감도 실험만 시드 수 축소)도 미리 정한다 (§4).
- **고려한 대안**: R8식 OFAT(기준 조건 하나에서 요인을 하나씩 바꿈) — 상호작용을 볼 수 없어 기각.
- **Reference**: R8 §IV Table II (반면교사)
- **관련 결정**: D-PROB-05, D-EXP-01, D-ALG-01, D-MDP-03, D-EVAL-01
- **결정일**: 2026-11-29

### D-EXP-04. Δt 민감도 실험 (보조 실험)
- **상태**: 방식 🟢 (2026-11-30) / 후보값 {5, 10, 15}초·시드 3개 🟢 (2026-12-02) / 나머지 세부 설정 🟡
- **결정**: Δt(연장 단위 = 결정 간격, D-MDP-01)를 **하나로 고정**하기 위해, 본 실험 전에 민감도 실험으로 값을 고른다.
  - **대상 알고리즘**: **세 알고리즘(DQN, Double DQN, Dueling DQN) 모두** 돌리고, **세 알고리즘 평균이 가장 좋은 값**을 공통으로 적용 (🟢 사용자 2026-11-30). 이유: DQN 하나로 고르면 "DQN에 맞춘 Δt"라는 비판을 받을 수 있음 → 공정성 우선, 비용은 3배.
- **절차 (논문 7편에서 가져와 조합, §3.6.5)**:

  | 요소 | 방식 | 출처 |
  |---|---|---|
  | 재학습 | 후보 Δt마다 **처음부터 다시 학습**, 학습량 동일 | RX-7 (원문 확인) "We trained DRL models using three different time intervals, 3 s, 5 s and 10 s, across the same number of episodes", RX-9 |
  | 후보값 | **{5, 10, 15}초** (🟢 2026-12-02, §6-#31) — 5초: R7(같은 구조: 최소 녹색 + 5초 연장)·RX-7(3·5초가 더 빠르고 안정)·좌회전 최소 녹색 5초와 같은 단위 / 10초: 가장 많이 쓰임(9편) / 15초: R15(같은 행동 유형 유지·전환) §4.6 최솟값(단, 1회 실행). **20초는 🔵 제외**: RX-13 1편뿐이고 같은 구조 선례 없음 → 실행만 늘림(§6-#27 선별 기준 3). ~~이전: 예 {5, 10, 15, 20}초~~ | R7, RX-7, R15, §3.6.4 |
  | 하한 | 우리 Δt는 **최소 녹색 뒤에 붙는 연장 단위**이므로 R15의 "8초 미만은 비현실적"(녹색 전체 길이에 대한 말: "very few vehicles can pass through in such a short interval since people need time to react and start the vehicle")에 해당하지 않음. 출발 시간은 최소 녹색이 보장. 5초 연장 선례 R7, 3·5초 RX-7 | R15 §4.6, R7, RX-7 |
  | 수요 | **저·중·고 모두** (R15는 수요 1개만 시험했다고 스스로 인정: "the influence of Δt varies under different traffic conditions") | RX-10(데이터셋 5개) |
  | 반복 | 여러 시드, 평균과 분산 (D-EVAL-01) | RX-10 "average of three independent results" → **민감도 실험은 시드 3개** (🟢 2026-12-02): 민감도 선례 중 독립 반복의 평균을 보고한 것은 RX-10(3회)뿐(§3.6.5), 목적이 값 하나를 고르는 것이고 선택 규칙을 미리 정해 둠. 본 실험 시드(목표 10, 최소 5)는 그대로 |
  | 지표 | 주 평가 지표 + 평균 통행시간 + 수렴 안정성 | R15·RX-8·RX-10(통행시간), RX-7(수렴) |
  | 선택 규칙 | "만족 범위"(임계값 이하) 안에서 최솟값 + 현실 제약. **곡선이 평평하면 가장 많이 쓰인 10초** | R15, RX-8 |
  | 우리 개선 | 오차 막대 표시, 민감도 실험용 수요 시드를 최종 평가 시드와 분리(평가 데이터로 튜닝하지 않음), **"만족 범위" 기준(임계값)을 실험 전에 미리 정함** (2026-11-30) | 없음 (방법론 보완) |

- **선행 연구의 약점** (우리가 보완할 점): 수요 1개(R15, RX-7, RX-9), 시드 1개 또는 미기재, 분산을 보고한 논문 없음. R15의 범위 서술 불일치(§3.1.2는 8~25초, §4.6은 [8, 27]). RX-8은 그래프상 최솟값이 약 20초인데 인용으로 10초 채택.
- **R15 §4.6 추가 검토 (2026-11-30, §6-#16)**: "satisfactory (lower than 230 s)"의 230초에는 이유가 없고(사후 설정으로 보임), Fig. 12 세로축이 약 225~260초로 차이 자체가 작으며 값마다 1회 실행 → 15초가 "최솟값"인 것이 잡음일 수 있음. 보조 근거로 쓸 만한 논리: "the more frequent the decision-making, the higher the operating expenses (e.g., cost to switch light and observe the environment)" — Δt를 너무 작게 두지 않을 이유. 실행 수가 전체 계산 예산의 약 3/4을 차지 (D-EXP-03 계산 예산 메모).
- **γ 처리 메모** (🟡 2026-11-30, §6-#15): Δt를 바꾸면 같은 γ라도 **내다보는 시간(초)**이 바뀐다 — 실효 시계 ≈ Δt / (1 − γ). R8(Δt 1초, γ 0.9) ≈ 10초 / R15(Δt 15초, γ 0.9) ≈ 150초. 민감도 실험에서 ⓐ γ를 고정(Δt와 시계가 함께 바뀜 — R15 §4.6은 Δt만 바꾼다고 서술하고 γ 변경 언급이 없어 γ 고정으로 추정) 또는 ⓑ 실효 시계(초)를 고정하도록 Δt마다 γ를 조정 중 하나를 정해야 한다. 어느 쪽이든 보고서에 명시 (D-PROB-09). → **해소 (🟢 2026-12-02, §6-#31)**: 초 단위 할인(D-MDP-01 "결정 간격의 가변성과 할인 처리", RX-18 선례)으로 **ⓑ 실효 시계(초) 고정**. 시계 값은 HP 단계.
- **결과 해석 원칙**: 최적 Δt가 수요 수준마다 다르게 나오면 그 사실을 보고하고 한계 L3으로 기록한다 (값은 하나로 고정해 본 실험의 통제를 유지).
- **진행 순서** (2026-12-02, §6-#31): 보상 확정(D-MDP-03) → Δt 민감도 실험(이 보상으로) → 본 실험. Δt 실험이 보상을 쓰므로 보상이 먼저 정해져야 한다.
- **Reference**: R15 §3.1.2·§4.6·Table 1 (γ), R8 Table I (γ), RX-7 §5.1.2, RX-8 §5.4, RX-9 §6.5.4, RX-10 §5.5.3, R17, R4, §3.6.5
- **관련 결정**: D-MDP-01, D-ENV-03, D-EVAL-01, D-EXP-03
- **결정일**: 2026-11-30

### D-EXP-05. 보조 실험: 방향 불균형 분포
- **상태**: 🟢 확정 (설계) / 불균형 = 주도로 : 부도로 2:1 🟢 (2026-12-01)
- **결정**: **중간 수요**에서만 방향 불균형 분포로 세 알고리즘을 학습·평가한다. 본 실험(D-EXP-03)과 같은 설정을 쓰고 분포만 바꾼다.
- **목적**: 균형 분포만 쓰는 한계(R15 ¶6-②)를 일부 보완하고, 결과를 **연구 한계(L4)와 향후 연구**(모든 수요 수준에서의 불균형)로 연결 (사용자 2026-11-30).
- **비율 후보**: 2:1 (RX-7 "flow ratios of 2:1 between directions", R15 불균일 500/250, R23 busy/less-busy) — 가장 흔함.
- **불균형 정의** (🟢 2026-12-01, 사용자 결정, §6-#28): **주도로(남북) : 부도로(동서) = 2:1**, 같은 도로의 두 방향은 같게(남 = 북, 동 = 서). 회전 비율 70/20/10은 본 실험과 같음.
  - 선례: R15 SL3 남북 500 / 동서 250(Table 2), R23 "busy road" vs "less-busy road"(1/5 vs 1/10 veh/s). RX-7은 "flow ratios of 2:1 between directions"라고만 써서 도로 간인지 방향 간인지 알 수 없음. 한 도로 안에서 한 방향만 2배(출퇴근형)는 R16.
  - 이 정의를 고른 이유 (우리 계산, 중수요): 남북 현시에서 남·북이 같이 가므로 남 = 북이면 Y는 현시마다 그 값 하나 → **총 veh/h를 같게 두면 Y도 0.600 그대로**(Webster 주기 88초, v/c 0.78도 같음). 반면 북 : 남 = 2:1로 총 veh/h를 같게 두면 Y가 **0.70**으로 올라 다른 수요 수준이 된다(RX-6 59쪽 — 현시마다 **가장 큰** 포화도를 더하므로).
  - 수치(우리 계산, 중수요): 주도로 접근로 868 veh/h, 부도로 434 veh/h, 교차로 전체 2,602 veh/h(본 실험과 같음).
  - 부도로 좌회전 87 veh/h, 대향 직진 × 좌회전 26,337 → RX-6 29쪽 기준상 비보호로도 충분 → 한계 L14에 포함.
- **혼입 방지** (🟢 2026-11-30, §6-#16): 불균형 보조 실험은 **분포만 바꾸고 수요 수준은 본 실험의 중간 수요와 같게** 둔다.
  - 근거 (반면교사): R15 §4.3 Table 2의 세 조건은 분포 패턴만이 아니라 **총 유입량도 다르다** — SL1 균일 8경로 × 500 = **4,000 veh/h**, SL2 방향 급변 반 시간마다 4경로 × 800 = **3,200 veh/h**, SL3 불균일 = **3,000 veh/h** (우리 계산 임계 유량비 합 Y ≈ 0.81 / 반 시간마다 ≈ 0.64 / ≈ 0.60). → "조건이 복잡할수록 DQN이 유리"라는 비교에서 분포 효과와 수요 효과를 가를 수 없음. RX-18(수준과 불균형을 함께 바꿈)에 이어 2번째 혼입 사례 (§3.6.3). R13도 회전 정책 Case 비교에서 혼입을 스스로 인정("combined effect", D-ALG-01) → 조건을 바꾸는 보조 실험은 **한 번에 한 조건만** 바꾼다는 원칙의 근거가 3편.
  - **무엇을 같게 둘지** (🟡, 수요 정의와 함께 결정): ⓐ 총 veh/h 동일 / ⓑ 임계 v/c(임계 유량비 합) 동일 — 수요 수준을 v/c로 정의하면 ⓑ가 일관됨(대신 총 veh/h는 달라짐). → **해소 (🟢 2026-12-01, §6-#28)**: 기준은 **ⓑ Y**(수요 수준 정의와 일관). 위 "불균형 정의"(주도로 : 부도로)를 쓰면 ⓐ 총 veh/h도 자동으로 같아져 두 기준이 일치한다.
- **Reference**: R15 ¶6-②·§4.3 Table 2 (혼입 반면교사), RX-7, RX-18, R23, §3.6.3
- **관련 결정**: D-EXP-01, D-EXP-03
- **결정일**: 2026-11-30, 2026-12-01 (불균형 정의·같게 둘 양)

### 2.8 평가 지표 (EVAL)

### D-EVAL-01. 평가 프로토콜 원칙
- **상태**: 원칙 🟢 확정 / 구체 방식(에피소드 길이·워밍업 길이·집계 방법·시드 수) 🟡 — 다른 논문들의 방식을 보고 결정
- **통계 사용 범위** (🟢 2026-12-01, 사용자 결정, §6-#24): "우리는 지금 강화학습 프로젝트를 하는거자나, 너무 통계적인거가 옳다라는거를 보여주고자 하면 초점이 흐려줄 수 있으니까, 꼭 필요한 것들만" → 통계는 **결과를 믿을 수 있게 하는 최소한**만 쓴다: 다중 시드, 평균 ± 95% 신뢰구간, 차이(효과 크기)의 신뢰구간, 주 지표 사전 지정. 개선 확률·IQM·성능 프로파일·정규화 통합 순위·다중 비교 보정·분산분석 등은 **넣지 않는다**(🔵 보류 — 필요해지면 RX-3 참고).
- **결정 (원칙)**:
  - (a) **다중 시드 반복**: 각 조합(D-EXP-03)을 여러 학습 시드로 반복하고, 평균과 함께 **분산·신뢰구간**을 보고한다.
  - (b) **동일한 평가 구간**: 평가 에피소드는 **시뮬레이션 시간(초) 기준 고정 길이**로 하고 모든 조건에서 같게 한다. 그래프의 x축도 시뮬레이션 시간으로 둔다.
  - (c) **워밍업 처리 명시**: 평가 초반 차량이 아직 차지 않은 구간을 어떻게 처리하는지(제외 길이 등) 명시한다.
  - (d) **greedy 평가**: 평가 시에는 탐색을 끄고(ε = 0) 학습된 정책 그대로 행동한다.
  - (e) **학습 수요와 평가 수요를 분리**하고, 평가 수요의 생성 방식과 시드를 명시한다 (D-EXP-01).
  - (f) **평가할 모델은 검증 수요로 고른다** (🟢 2026-12-01, 사용자: "테스트 수요와 다른 검증 수요에서 고른 모델 … 이걸 평가해야 의미 있는거 아님?", §6-#22): 수요를 **학습 / 검증 / 테스트** 셋으로 나눈다. 학습 중 정해진 간격마다 저장한 모델(체크포인트)을 **검증 수요**에서 greedy로 평가해 **시드마다** 가장 좋은 체크포인트를 고르고, 고른 모델을 **테스트 수요**에서 평가해 보고한다. 시드 중 최고 하나를 고르지 않고 **모든 시드의 선택 모델**을 보고한다.
    - 이유: 학습 보상으로 고르면(R13) 학습 데이터에 맞춘 선택이 되고, 테스트 수요로 고르면 테스트 결과가 낙관적으로 치우친다(선택 편향). 검증과 테스트를 나누면 선택과 평가가 분리된다 (일반적인 학습–검증–테스트 분리 원칙에 따른 **우리 판단**, DRL 문헌 근거는 RX-3 등에서 보충 TODO).
    - DRL 학습은 불안정해 최종 모델이 최선이 아닐 수 있으므로 "최종 모델"보다 낫다. ~~보조로 최종 모델의 테스트 결과도 함께 적어~~ → **최종 모델의 테스트 결과도 주 결과 표에 함께** 싣는다(2026-12-01 RX-3 반영: RX-3는 학습 끝 성능을 "typical and relatively safe" 기본 프로토콜로 봄). 두 결과가 다르면 학습 불안정의 신호로 논의한다.
    - RX-3와의 관계: RX-3가 비판한 것은 "reporting the maximum evaluation score achieved during training"(선택에 쓴 데이터로 성능을 보고) — "generally incomparable with end-performance reported results". 우리는 검증 수요로 고르고 **별도 테스트 수요**로 평가하므로 이 부풀림을 피한다(우리 판단). 모든 알고리즘·베이스라인에 **같은 프로토콜**을 쓴다(RX-3: "evaluation protocols are not kept constant within comparisons" 비판).
    - 미결 🟡: 체크포인트 저장 간격, 검증 수요의 개수·생성 시드, 선택 기준 지표(주 지표 = 평균 대기시간 등, D-EVAL-02).
- **근거**:
  - R8 §IV 반면교사:
    - 평가 1회(1000 step), 시드 반복 없음, 분산·신뢰구간 없음, TensorBoard 평활화 곡선만 제시. 알고리즘 간 CO₂ 차이가 약 1%(56,181~56,846)인데 반복 없이 의미를 판단할 수 없다.
    - 그래프 x축이 **황색 구간을 뺀 에이전트 step**이라, 같은 1000 step 평가인데 곡선 길이가 다름(대략 ASMax 약 320, TMQMax 약 220, WCTMax 약 540, 알고리즘 비교 약 820). 같은 x 위치가 같은 시뮬레이션 시각이 아니다.
    - 평균값도 서로 다른 구간에서 계산됨 → 곡선이 일찍 끝난(=초반 저부하 구간만 포함된) TMQMax가 대기시간 1위(14.81초)인데 CO₂·정지 차량 수는 최악. 지표 간 결과가 모순된다.
    - 평가 시 ε 처리, 워밍업 처리에 대한 언급 없음.
  - RX-3 (Agarwal et al. 2021): 소수 시드의 점추정만으로 DRL 알고리즘을 비교하면 결론이 뒤집힐 수 있음 → 다중 시드 + 구간 추정 보고의 직접 근거 (원문 정독 시 구체 권고 — 집계 통계, 신뢰구간 방식 — 를 보충).
- **근거 추가 — R15 §4.5 (2026-11-30, §6-#16)**:
  - (a) 단일 교차로에서 DQN과 Q-learning의 통행시간 차이가 **−2.6% / −8.4% / −4.5%**(Table 4)인데 단일 실행·분산 없음 → 유의성 판단 불가. 우리 비교(DQN 변형끼리)는 차이가 더 작을 가능성이 높아 다중 시드·신뢰구간이 더 필요하다.
  - (e) "the values of DQN and Q-learning are those after training"이라고만 쓰고 별도 평가 수요를 언급하지 않음 → **학습 때와 같은 데이터 세트로 평가**한 것으로 보임 (추정) → 학습·평가 수요 분리의 반면교사.
  - (b) 에피소드 길이 모호: T = 200 반복 × 결정 15초 ≈ 3,000초(+ 황색)인데 수요 데이터는 0~3,600초, SL2 방향 전환은 1,800초 → 에피소드가 수요 파일 전체를 덮는지 불명확.
- **근거 추가 — R13 (2026-11-30, §6-#17, 정독 후 보강)**:
  - 선례: "each experiment was repeated **10 times**", 결과를 "best value, mean, and standard deviation"으로 보고, 표준편차를 "stability of each algorithm across the repeated runs"로 사용 → 반복 실행·분산 보고의 TSC 선례 (시드 수 10).
  - 반면교사 — **선택 편향**: "the best-performing model based on reward was selected for further evaluation" → 테스트(오프라인·온라인)와 대표 수치(구급차 −74.83% 등)가 **10회 중 최고 모델 하나**에서 나옴. 운 좋은 실행을 고르면 성능이 과대평가된다 (RX-3과 연결) → 우리는 **모든 시드의 학습 결과를 평가**하고, "최고값"은 보고하더라도 주 결과로 쓰지 않는다.
- **근거 추가 — R13 Methods·Results 도입 (2026-12-01, §6-#19)**:
  - (e) 반면교사: "the best model from each DRL algorithm was tested using **identical simulations**" → 학습과 같은 수요(실현값 하나)로 테스트 — 학습·평가 미분리 사례 2편째(R15 추정, R13 명시).
  - (d) 대비: "In online testing, the models continue to learn during evaluation, so exploration and parameter updates can introduce performance fluctuations" → 우리는 학습을 멈추고 ε = 0으로 평가(R13의 offline과 같은 방식). online 방식은 쓰지 않는다.
  - (a) 베이스라인 분산: "LQF and Max Pressure baselines are deterministic non-learning controllers under the fixed simulation setup … reported descriptively" → 수요가 하나라 베이스라인에 분산이 없음. 우리는 평가 수요를 **여러 시드로 생성**하므로 베이스라인도 시드별 결과·분산을 가진다 → RL과 같은 통계로 비교 가능.
- **근거 추가 — R13 Results (2026-12-01, §6-#22)**:
  - **선택 편향 네 겹**: ① 표의 "Best" 열로 순위 ② Fig. 4~6 학습 곡선이 최고 실행 하나("the 9th DQN training, the 3rd DDQN training, the 2nd Dueling DQN training, and the 7th Dueling DDQN training") ③ 테스트는 최고 모델 하나 ④ Table 8 온라인 값이 최고 실행으로 보임(Case 2 DDQN 132.24초 vs Table 13 온라인 평균 148.92초). → Case 2 "best DRL < Max Pressure"(136.83 < 147.17초)가 온라인 평균(147.89~149.52초)에서는 **사라짐**. 우리는 모든 시드의 분포를 베이스라인의 평가 시드 분포와 비교한다.
  - **학습 데이터 지표**: Table 4~7은 "using the same training data", "Average"는 각 실행의 학습 중 **최고 에피소드 값**의 평균으로 보임(우리 판독) → 최종 정책 성능이 아닌 낙관적 값. → 원칙 (e)(f).
- **근거 추가 — R17 (2026-12-01, §6-#30)**: 반면교사 4번째 — 학습 1회, 테스트 수요 실현값 하나("The comparison used the same traffic-demand realization"), 분산·신뢰구간 없이 단일 값 표(Table 5~7). 저자도 향후 연구로 "multi-seed experiments", "multiple random seeds, statistical uncertainty estimates"를 꼽음. 좋은 점: 학습 시드(에피소드 번호 0~99)와 테스트 시드(10,000)를 분리 → 원칙 (e)의 선례.
- **시드 수** (🟢 원칙 2026-12-01, §6-#22·#24): 조건(알고리즘 × 수요 수준)당 **시드 10개를 목표**로 하고, 계산 예산 때문에 줄이더라도 **5개 미만은 쓰지 않는다**. 최종 수는 시험 실행에서 잰 실행 간 편차로, 신뢰구간 폭이 예상되는 변형 간 차이보다 작아지는지를 보고 정한다.
  - RX-3: "3-10 runs are prevalent in deep RL", percentile 신뢰구간은 "good interval estimates for as few as N = 10 runs", "with 3 runs, bootstrap CIs underestimate the true 95% CIs".
  - R13 참고 수치(§6-#22, 우리 계산): 실행 간 평균 대기시간 변동계수 2.1~3.4%, 변형 간 차이 0.3~4% → 시드 5개면 약 4~6% 이상 차이만 구분 가능(정규근사). 계산 방식(검정력)은 참고로만 두고, 보고는 신뢰구간으로 한다(아래).
  - R13 수치로 본 예시(Welch t, 우리 계산, 보정 없음 — 참고): Case 1 평균 대기 Dueling DDQN vs DDQN t = −3.14 / vs DQN −1.84 / Case 2 DQN vs Dueling DDQN −1.35 / 온라인 평균 대기 −0.56·−0.61.
- **비교·보고 방식** (🟢 2026-12-01, §6-#24 — 이전 🟡 후보 "쌍별 비교 + 다중 비교 보정 / 2원 분석"을 대체):
  - 수요 수준마다 알고리즘별 **평균 ± 95% 신뢰구간**(시드 단위, t 구간)과 **알고리즘 간 차이의 95% 신뢰구간**(효과 크기)을 보고한다.
  - p값으로 "유의/비유의"를 가르지 않는다 — RX-3 Remark: "avoid statistical significance tests (e.g., p-value < 0.05) because of their dichotomous nature", "lack of statistically significant results does not demonstrate the absence of effect". 차이의 신뢰구간이 0을 포함하면 "이 실험으로는 **구분할 수 없음**"으로 쓴다(D-PROB-07).
  - 수요 수준에 따른 변화(연구 질문)는 **수요 수준별 차이를 한 그림**에 그려 보여준다(D-EXP-03).
  - 시드별 점수를 결과 그림에 점으로 함께 보여주고, 실행별 원 결과는 코드와 함께 파일로 공개한다(RX-3 "providing results for all runs", D-PROB-09).
  - 🔵 넣지 않음(통계 사용 범위 원칙): 개선 확률 P(X > Y), IQM, 성능 프로파일, Webster 정규화 통합 순위, 차이의 차이 신뢰구간, 다중 비교 보정·분산분석.
- **시드 원칙** (🟢 2026-12-01, §6-#24): 시드 목록은 실험 전에 정하고 결과를 보고 바꾸지 않는다. **평가(검증·테스트) 수요의 시드는 모든 알고리즘·베이스라인이 공유**(같은 시나리오로 비교 — 우리 판단), 학습 시드는 실행마다 독립. RX-3: "A run can be different from using a fixed random seed"(GPU 비결정성), "fixed seeds might benefit certain algorithms more than others".
- **분석 단위 = 학습 시드** (🟢 2026-12-01, §6-#25): 신뢰구간의 단위는 **학습된 모델 하나(학습 시드)**. 각 모델은 테스트 수요 시나리오 여러 개의 평균을 내고, 그 값을 시드끼리 비교한다. 평가 반복만 늘리면 학습의 흔들림이 빠져 실제보다 확실해 보인다. 반면교사: R26 "10 replicate simulation runs"는 **평가 반복**이고 모델마다 학습은 한 번(학습 곡선도 하나) → 학습 변동을 알 수 없음.
- **에피소드·평가 구간** (🟡 제안 2026-12-01, §6-#25, 조사 §3.6.12):
  - **측정 구간 = 3,600초(1시간), 수요 수준은 그 동안 일정**: 기준서의 분석 단위가 15분 또는 1시간(R1 6-37쪽 "an analysis period (15 minutes or one hour)", RX-6 76쪽 교통량을 "15분 단위, 한 시간 혹은 주기 단위로 조사"). 논문에서 가장 흔한 길이도 3,600초(R26 학습, RX-9, RX-22, R15).
    - **3,600초 근거 보강 (🟢 2026-12-01, §6-#27)**:
      - 수요 단위: 우리 수요는 **시간당 교통량(veh/h)**으로 정의 — R1 3-12쪽 Table 3-1 "assign hourly traffic volumes per lane", RX-6 79쪽 소요현시율도 시간당 교통량 기준 → 1시간이면 정의한 veh/h가 그대로 발생 대수가 된다.
      - 15분이 아니라 1시간인 이유 ①: 기준서의 15분은 **한 시간 안의 첨두 15분**을 반영하기 위한 것 — R1 3-12쪽 "The hourly traffic volumes are usually adjusted to represent the peak 15-minute …". 우리 수요는 에피소드 안에서 일정하므로 첨두 보정이 필요 없고, R1 예제도 "PHF = Peak Hour Factor (assumed to be 1.00 in this example)"(3-13쪽).
      - 이유 ② (우리 계산): 고수요 주기 약 175초 → 15분이면 약 5주기, 1시간이면 약 20주기. 포아송 발생에서 접근로당 대수의 상대 흔들림이 15분 약 7 %, 1시간 약 3.4 %.
      - 운영 단위: RX-6 66쪽 고정 신호는 "1일 시간대별로 운영자가 사전에 입력한 몇 개의 신호시간"으로 운영 → 한 시간대 안에서는 수요를 일정하다고 보고 신호를 설계.
      - 논문(보조 근거): 3,600초가 가장 흔하지만 길이의 이유를 쓴 논문은 없음(§3.6.12).
  - **워밍업 900초(15분), 모든 제어기 공통 고정 신호로 운영 후 측정 시작**: R26 평가 15분 워밍업 / RX-12 1,500초 중 300초 / RX-13 4,000초 중 400초 / RX-17 16,200초 중 1,800초("During the warm-up, the signal scheme is unchanged … vehicles are incrementally introduced into the road network to establish a stable initial state") / RX-14 100~250 step 고정 신호. → 공통 고정 신호로 워밍업하면 모든 제어기가 **같은 초기 상태**에서 시작(우리 판단). 900초는 고수요 Webster 주기(약 175초)의 5주기 이상.
  - 학습 에피소드도 같은 구조(워밍업 900초 + 3,600초), 워밍업 동안의 전이는 학습에 쓰지 않음(🟡).
  - 테스트 수요 시나리오 수: R26·RX-14는 10회 → 수준마다 **테스트 시나리오 10개**(시드 공유) 후보(🟡), 검증은 그보다 적게.
  - **측정 구간이 끝났을 때 남은 차량** (🟢 2026-12-01, §6-#26):
    - 문제: SUMO 원문 "By default, tripinfo-output is only written on vehicle arrival", "vehicles that have not arrived at simulation end (i.e. due to option --end) generate no output" → 끝까지 못 빠져나간 차량이 기록에서 빠져 **고수요 성능이 실제보다 좋아 보임**. 또 "Specify how long a vehicle may wait until being teleported, defaults to 300" → 300초 넘게 멈춘 차량이 순간이동으로 사라짐.
    - ① **정리 구간**: 측정 구간(3,600초)이 끝나면 **새 차량 발생만 멈추고** 시뮬레이션을 계속 돌려, 측정 구간에 들어온 차량이 모두 빠져나갈 때까지 기록한다. 주 지표는 **측정 구간에 진입한 차량**으로 계산(우리 판단 — 보유 논문에서 선례를 찾지 못함). 정리 구간 최대 길이는 🟡.
    - ② **남은 차량 수 보고**: 측정 구간이 끝난 시점에 처리되지 못한 차량 수를 함께 보고 — R1 용어 "Unmet demand: The number of vehicles on a signalized lane group that have not been served at any point in time as a result of operation in which demand exceeds capacity".
    - ③ **텔레포트 끄기**: "Setting --time-to-teleport to a negative value disables teleporting due to gridlock"(SUMO). 텔레포트가 생기면 실패로 기록. 선례: RX-9는 텔레포트에 벌점, R24는 문헌의 보상 요소로 "teleports of vehicles in SUMO [10]" 언급.
    - 보조: `--tripinfo-output.write-unfinished`("Write tripinfo output for vehicles which have not arrived at simulation end")는 남은 시간이 빠져 과소평가될 수 있어 보조 확인용으로만.
    - ④ **진입하지 못한 차량** (🟢 2026-12-01, §6-#27): SUMO는 도로에 자리가 없으면 차량을 바로 넣지 않고 기다리게 한다 — "If there is insufficient space for inserting the vehicle at its designated departure time … that vehicle is put into an insertion queue and insertion is repeatedly attempted in subsequent simulation steps"(VehicleInsertion), 기본값 "--max-depart-delay … defaults to -1 which means vehicles are never skipped". 이 차량은 ①의 "측정 구간에 진입한 차량"에서 빠지므로, **대기열을 입구까지 밀어낸 나쁜 제어기가 오히려 좋아 보일 수 있다**(우리 추론).
      - 처리: `--tripinfo-output.write-undeparted`("Write tripinfo output for vehicles which have not departed at simulation end because of depart delay", 기본 false)를 켜고, **진입하지 못한 차량 수를 ②의 남은 차량 수에 포함**하며, 진입 지연 departDelay("The time the vehicle had to wait before it could start his journey")의 평균도 함께 보고한다. 추가 비교 실행 없이 출력 설정만 바뀐다.
      - 🟡 확인 필요: SUMO TripInfo 문서는 waitingTime("speed was below or equal 0.1 m/s")·timeLoss 정의에 departDelay 포함 여부를 쓰지 않음 → 시험 실행으로 확인한 뒤, 주 지표에 진입 지연을 더할지 정한다.
  - **학습 에피소드의 끝** (🟢 재확인 2026-12-01): 시간 제한으로 끊긴 것이므로 마지막 전이를 종료(미래 가치 0)로 처리하지 않고(§4 구현 항목, R13·R15 반면교사), 다음 에피소드는 빈 도로 + 워밍업에서 새로 시작. 학습에는 정리 구간을 두지 않는다.
- **워밍업 두 종류 구분** (2026-11-30, §6-#15): ① **평가 워밍업**(이 항목 (c)) — 평가 에피소드 초반 차량이 차기 전 구간을 지표에서 제외 / ② **학습 시작 전 관측**(HP) — 학습 전에 재생 메모리를 일정 크기까지 채우는 단계. R15는 본문 §3.2에서 ②의 의미로 씀("the agent will observe without training for n steps until the replay memory reaches a certain size", n = 100)인데 Algorithm 1에는 "(13) Observe n steps before decision-making"으로 에피소드마다 하는 것처럼 적혀 있어 서술이 모호 → 우리는 두 값을 따로 정하고 따로 보고한다.
- **미결 (🟡)**: 평가 에피소드 길이(**= 수요 파일 길이로 맞춤**, 2026-11-30), 워밍업 길이, 지표 집계 방식(차량 단위 평균 / 시간 단위 평균), **미도착 차량 처리**(→ 2026-12-01 결정: 정리 구간 + 남은 차량 수 + 텔레포트 끄기, 위 "측정 구간이 끝났을 때 남은 차량") (2026-11-30: SUMO tripinfo는 기본적으로 도착한 차량만 기록하는 것으로 알고 있음 → 고수요에서 못 빠져나간 차량이 빠져 통행시간이 낮게 나옴. 미도착 차량 기록 옵션 `--tripinfo-output.write-unfinished` 존재 여부를 **SUMO 문서로 확인 TODO** — 우리 지식이며 R15 서술 아님), 시드 수 — 다른 TSC 논문(R5, R13, R17, R18 등)의 평가 방식을 확인 후 결정.
- **고려한 대안**: R8처럼 평가 1회 + 평활화 곡선 — 통계적 신뢰성이 없어 기각.
- **Reference**: RX-3 §1·§3·§4·§6·Remark (시드 수, 신뢰구간·효과 크기, 유의성 검정 회피, 학습 끝 성능 프로토콜, 시드 원칙, 모든 실행 공개), R8 §IV (반면교사), R15 §4.2·§4.3·§4.5 (반면교사), R13 (Statistical reporting — 10회 반복 선례·최고 모델 선택 반면교사·결정적 베이스라인; Offline and online testing — identical simulations 반면교사; Results Table 4~8·12~14·Fig. 4~6 — 선택 편향·학습 데이터 지표·실행 간 편차), RX-3
- **관련 결정**: D-EXP-01, D-EXP-03, D-EVAL-02
- **결정일**: 2026-11-29

### D-EVAL-02. 평가 지표 후보
- **상태**: 🟡 논의 중 — 후보 등록, 최종 지표는 EVAL 단계에서 확정 / **주 지표 = 차량당 평균 지체 🟢 (2026-12-02, §6-#32)** / 보조 지표 목록 🟡
- **후보**:
  - **평균 대기시간** (R8) — 우리 주 지표 후보 → **보조 지표로 (2026-12-02)**: 주 지표는 평균 지체
  - **주 지표는 실험 전에 하나로 정한다** (🟢 2026-12-01, §6-#24): RX-3 §5 "depending on the choice of metric, the ordering between algorithms changes", R13도 지표마다 순위가 바뀜 → 결과를 보고 유리한 지표를 고르지 않도록 주 지표를 사전 지정하고 나머지는 보조로 보고한다. (어느 지표를 주 지표로 할지는 🟡)
  - **주 지표 = 차량당 평균 지체** (🟢 2026-12-02, 사용자 "오케이 그럼 이걸로 하자", §6-#32):
    - 정의: 평가 구간(D-EVAL-01) 동안 **우회전을 포함한 전체 차량**의 SUMO time loss 평균(위 "평가 대상 차량 범위"). SUMO time loss를 지체의 대용으로 쓰는 선례: R26 "SUMO does not directly output vehicle delay but instead outputs 'time loss' as a surrogate measure of delay". 이동류별 분해도 함께 보고.
    - 근거: RX-6 74쪽 신호시간 계획 목표 "차량과 보행자에 대한 평균지체의 최소화", RX-6 89쪽 Webster 최적주기 = "지체를 최소화", R1 3-14쪽 서비스 수준을 제어지체로 정의하고 "intersection control delay consists of an average across all movements, weighted by volume"(= 차량당 평균, 우리 해석).
    - 보상과 같은 양(D-MDP-03 지체) — R17에서 보상과 같은 양의 지표가 그 지표에서 이기는 경향(3/3)이 있었고, R8은 반대 사례였음(보상 ≠ 지표 보장 없음). 그래서 보조 지표(평균 대기시간·정지 차량 수 등)도 함께 보고한다.
    - 남은 것: 진입하지 못한 차량의 진입 지연(departDelay)을 더할지 — 시험 실행 후(D-EVAL-01 ④).
  - **정지 차량 수** (R8, 정지 판정 0.1 m/s 미만)
  - **CO₂ 배출** (R8, SUMO 배출 모델)
  - ~~**평균 통행시간 (travel time)** (R15, 2026-11-29 추가) — R15는 평균 대기시간과 통행시간으로 평가. 평균 대기시간은 R8·R15 공통 (2/2편)~~ → **정정 (2026-11-30, §6-#16)**: 초록("reduces both the average waiting time and travel time")만 보고 쓴 내용. R15 Table 3·5가 실제로 보고한 지표는 **보상, 평균 통행시간, 평균 속도**이고 평균 대기시간은 표에 없음(대기시간은 보상을 통해 간접 반영). → **평균 통행시간** (R15) · **평균 속도** (R15) 후보. 평균 대기시간 사용은 R8 1편으로 다시 셈 (공통 집계는 지표 직접 조사 때).
  - **페이즈 전환 횟수** (진단용) — 정책이 매 step 전환하는 등 이상 행동을 하는지 확인
  - **학습 수렴 속도** (학습 곡선) — R8 Fig. 4에서 DQN이 가장 느리고 D3QN이 가장 빠름
  - **불필요한 전환 횟수** (가설 H6-a 측정용, 2026-11-29 추가) — 정의 🟡 (예: 현재 녹색 방향에 대기 차량이 있는데 대기 차량이 없는 방향으로 전환한 횟수)
- **분석 항목 — 수요별 녹색시간 분포** (🟡 2026-11-29 추가): 알고리즘 × 수요 수준별로 페이즈별 녹색시간의 평균·분산·히스토그램을 분석하고, 고정 신호(Webster, D-EXP-02)의 녹색시간과 비교한다. 근거: R8 §V S5가 "고수요에서는 고정 주기처럼, 저수요에서는 도착 차량을 고려해 빠르게 전환"을 SUMO GUI로 **눈으로만** 관찰 → 우리는 이를 정량적으로 재현하거나 반박한다.
  - 🔵 넣지 않음 (2026-12-01, §6-#27): 제어기별 "실제 운영된 녹색으로 계산한 v/c"(R1 식 3-3) — 녹색시간 분포 분석과 같은 데이터로 같은 질문(수요에 따라 녹색을 어떻게 썼나)에 답하므로 지표를 늘리지 않는다(통계·범위 최소화 원칙).
- **평가 대상 차량 범위** (🟢 2026-12-01, §6-#21): **주 지표는 우회전을 포함한 전체 차량**으로 계산하고, **이동류별(좌회전·직진·우회전) 분해**도 함께 보고한다. 상태·보상은 직진·좌회전 위주(D-MDP-02·03)이지만, 우회전도 적색 시 상충 흐름에 양보하므로 페이즈 선택의 간접 영향을 받는다 → 정책이 우회전을 악화시키는지 평가에서 확인.
  - 🔵 넣지 않음 (2026-12-01, §6-#27): "우회전 제외 평균"을 따로 두는 것 — 우회전 대기가 거의 없어 전체 평균을 희석한다는 우려는 이미 정한 **이동류별 분해**(직진·좌회전을 따로 보고)로 확인할 수 있어 지표를 늘리지 않는다.
  - R1 3-14쪽: "Control delay is calculated separately for each movement; intersection control delay consists of an average across all movements, weighted by volume." / R1 용어 "Intersection Delay - Average": 지체 합을 "the volume departing from the intersection"으로 나눔.
  - RX-6 74쪽: 신호시간 계획 목표 "차량과 보행자에 대한 평균지체의 최소화".
  - 선례: R18(LibSignal) "the average travel time of all vehicles entering and leaving the road network", RX-19(PressLight) "the average travel time of all vehicles".
  - 이동류별 분해 선례: R26 Fig. 8~11(이동류 8개의 지체 상자 그림), Table 3(이동류별 개선율). R26 발견 — 전체 지체를 줄이는 보상이라 **교통량이 적은 이동류(60 veh/h)가 손해**: "movements with very small demand may receive less priority" → 우리도 좌회전 교통량이 적은 수준에서 같은 현상이 생길 수 있어 이동류별 분해가 필요 (2026-12-01).
- **학습 곡선을 반드시 보고** (🟢 2026-12-01, 사용자: "학습곡선도 우리가 실험할때 보여줘야되는거 알지?", §6-#22):
  - 두 종류: ① **학습 보상 곡선**(에피소드별 학습 보상 — 학습 진단용) ② **검증 곡선**(체크포인트마다 검증 수요에서 greedy로 잰 주 교통 지표 — D-EVAL-01 (f)의 모델 선택 근거와 같은 데이터).
  - 알고리즘 × 수요 수준마다 **모든 시드의 평균 ± 95% 신뢰구간** 띠로 그린다. 최고 실행 하나만 그리지 않는다.
  - x축은 학습 에피소드(에피소드 길이가 고정이라 시뮬레이션 시간과 비례) 또는 결정 횟수로 하고 단위를 명시. 평활화를 쓰면 창 크기를 적고 원 곡선도 함께 둔다.
  - 반면교사: R13 Fig. 4~6(최고 실행 하나의 곡선), R15 Fig. 10·11(단일 곡선으로 수렴 판정), R8(TensorBoard 평활화 곡선만, x축이 황색 제외 step).
  - 선례: RX-3 Fig. 10 오른쪽(학습량에 따른 성능 곡선, "Shaded regions show pointwise 95% … CIs") (2026-12-01).
- **학습 시간·수렴 지표** (🟢 2026-12-01, §6-#22): 수렴 속도는 **에피소드·결정 횟수**로 재고(위 "수렴 판정 정량 기준"), 벽시계 학습 시간은 하드웨어와 함께 **실행 비용**으로 따로 보고(D-PROB-09). 반면교사: R13 Table 7 "training time"(정의 모호, 6,100~7,000초, 변형 간 차이 3~5%, 하드웨어 미기재).
- **진단 지표 후보 — Q값 과대추정 측정** (🟡 2026-12-01, §6-#22): Double DQN의 효과(과대추정 감소)를 주장하려면 **학습된 Q 추정값과 실제로 받은 할인 수익을 비교**해 과대추정 크기를 잰다. R11이 이 방식으로 보였다고 알고 있음(**R11 원문 확인 TODO**). R13은 측정 없이 주장(D-PROB-07 반면교사).
- **보상은 진단용** (🟢 2026-11-30, §6-#16): 방법 간 성능 비교는 **교통 지표**(대기시간·통행시간 등)로 하고, 보상은 **학습 곡선(학습 진단)**에만 쓴다. 근거(반면교사): R15 Table 3·4·5·6은 Webster·LQF의 "Reward"까지 비교하는데, 이 보상은 DQN이 최적화한 함수라 그 함수를 목표로 삼지 않은 베이스라인에 불리한 비교다.
- **수렴 판정 정량 기준** (🟡 2026-11-30, §6-#16): "학습 수렴 속도"를 지표로 쓰려면 정량 기준을 둔다 — 예: 학습 곡선 이동평균이 최종값의 ±x% 안에 처음 들어와 유지되는 에피소드를 **시드별로** 구해 평균·신뢰구간 보고 (x와 이동평균 창 크기 🟡). 근거(반면교사): R15 "Our model converges within 90 episodes"(단일), "converge and perform steady after 170 episodes"(다중)를 Fig. 10·11 곡선 하나로 판정. R8도 평활화 곡선만 제시. 참고값: R15는 수렴(약 90 에피소드)의 약 2배(200)를 학습.
- **근거**:
  - R8 §IV: 대기시간·정지 차량 수·CO₂로 평가. ASMax·TMQMax 보상에서 정책이 거의 매 step 전환했는데(황색 과다), 이를 수치로 보고하지 않고 그래프 모양으로만 드러남 → 전환 횟수를 별도 진단 지표로 두면 이상 정책을 바로 확인할 수 있다.
  - 주의: 지표는 D-EVAL-01(b)의 **동일 평가 구간**에서 계산해야 비교 가능하다 (R8 TMQMax 사례).
- **Reference**: R8 §IV, R8 §V S3·S5, R15 §4.5 Table 3~6·Fig. 10·11 (지표, 보상 비교·수렴 판정 반면교사), R13 Results Fig. 4~6·Table 7 (최고 실행 곡선·학습 시간 반면교사), R11 (과대추정 측정, 확인 TODO), R1 3-14쪽·용어집 (이동류별·교차로 평균 지체), RX-6 74쪽, R18, RX-19 (전체 차량 평균 통행시간)
- **관련 결정**: D-EVAL-01, D-MDP-03, D-PROB-06, D-EXP-02
- **결정일**: 2026-11-29 (후보 등록), 2026-11-29 (불필요한 전환·녹색시간 분포 추가), 2026-12-02 (주 지표 = 평균 지체)

---

## 3. 참고문헌 (References)

> 논문을 한 편씩 함께 읽으며 갱신한다. PDF는 모두 `references/papers/`에 있다.
>
> **번호 규칙**
> - `R<n>` = 팀 참고문헌 목록의 `[n]`과 같은 번호 (예: R8 = 팀 목록 [8])
> - `RX-<n>` = 팀 목록에 아직 없는 문헌의 임시 번호. 채택하면 팀 목록 번호를 받고 `R<n>`으로 바꾼다.
> - 읽기 상태: ⬜ 미독 · 🟨 읽는 중 · ✅ 완료 · ❌ 미확보(파일 없음)

### 3.1 Reference ID 매칭표 (팀 참고문헌 목록 전체)

| ID | 문헌 (저자, 제목, 게재처, 연도) | PDF 파일 (`references/papers/`) | 사용된 결정 | 읽기 상태 |
|----|------|------|------|------|
| R1 | P. Koonce et al., Federal Highway Administration, *Traffic Signal Timing Manual*, FHWA-HOP-08-024, June 2008 | `TRAFFIC SIGNAL TIMING MANUAL.pdf` (273쪽) | D-PROB-03, D-ENV-03, D-MDP-01, D-ENV-04, D-EXP-02 | 🟨 §4.4·§5.3·§5.4 읽음 (2026-11-30), 3-16·4-4쪽 우회전 (2026-12-01) |
| R2 | 국토교통부, "도로교통 혼잡비용," e-나라지표 (자료: 한국교통연구원), 2026-05-08 갱신 | — (웹 통계: URL·접속일 기록 필요) | D-PROB-02 | ❌ 미확인 |
| R3 | 한국교통연구원, "국가교통비용지표," 2023년 도로부문 교통혼잡비용 및 GDP 대비 비중 | — (웹 통계: URL·접속일 기록 필요) | D-PROB-02 | ❌ 미확인 |
| R4 | H. Wei, G. Zheng, H. Yao, Z. Li, "IntelliLight: A Reinforcement Learning Approach for Intelligent Traffic Light Control," KDD, 2018 | `IntelliLight: A Reinforcement Learning Approach for Intelligent Traffic Light Control.pdf` | D-MDP-01 (선례), D-EXP-04 (Δt 5초) | ⬜ |
| R5 | J. Ault, G. Sharon, "Reinforcement Learning Benchmarks for Traffic Signal Control," NeurIPS Datasets & Benchmarks, 2021 | `Reinforcement Learning Benchmarks for Traffic Signal Control.pdf` | D-EXP-02 (베이스라인), §3.6 조사 | ⬜ |
| R6 | H. Zhang et al., "Traffic signal optimization control method based on attention mechanism updated weights double deep Q network," Complex & Intelligent Systems, 2025 | `Traffic signal optimization control method based on attention mechanism updated weights double deep Q network.pdf` | D-MDP-01 (순서 고정 근거), D-ENV-04 | ⬜ |
| R7 | J. Lv, Z. Wang, J. Ma, "Carbon Emission Reduction in Traffic Control: A Signal Timing Optimization Method Based on Rainbow DQN," Applied Sciences, 2025 | `Carbon Emission Reduction in Traffic Control: A Signal Timing Optimization Method Based on Rainbow DQN.pdf` | D-MDP-01 (같은 구조 선례), D-ENV-03, D-ENV-04 (실험 가정 형식) | ⬜ |
| **R8** | **P. Pálos, Á. Huszák, "Comparison of Q-Learning based Traffic Light Control Methods and Objective Functions," SoftCOM, 2020** | `Comparison_of_Q-Learning_based_Traffic_Light_Control_Methods_and_Objective_Functions.pdf` | D-PROB-02~07, D-ALG-01, D-EXP-01~03, D-ENV-01~03, D-MDP-01~03, D-EVAL-01·02, §1 범위 | ✅ 완료 (2026-11-29) |
| R9 | C. J. C. H. Watkins, P. Dayan, "Q-learning," Machine Learning, 1992 | `Q-Learning.pdf` | — | ⬜ |
| R10 | V. Mnih et al., "Human-level control through deep reinforcement learning," Nature, 2015 | `Human-level control through deep reinforcement learning.pdf` | D-ALG-01 (표준 DQN) | ⬜ |
| R11 | H. van Hasselt, A. Guez, D. Silver, "Deep Reinforcement Learning with Double Q-Learning," AAAI, 2016 | `Deep Reinforcement Learning with Double Q-Learning.pdf` | D-ALG-01 | ⬜ |
| R12 | Z. Wang et al., "Dueling Network Architectures for Deep Reinforcement Learning," ICML, 2016 | `Dueling Network Architectures for Deep Reinforcement Learning.pdf` | D-ALG-01, D-PROB-06, D-MDP-01 (행동 수 효과) | ⬜ |
| R13 | D. Prastiyanto et al., "Deep reinforcement learning-based traffic signal control in multi-intersection environments: a comparative study of DQN variants," Scientific Reports, 2026 | `Deep reinforcement learning- based traffic signal control in multi-intersection environments: a comparative study of DQN variants.pdf` | D-PROB-04·05·06·07·09, D-ALG-01, D-MDP-01·02·03, D-ENV-01·04·05, D-EXP-02·05, D-EVAL-01, §2.6 HP | ✅ 완료 (2026-12-01) — Abstract·Introduction 2026-11-30, Methods·Results·Limitations·Conclusion 2026-12-01 |
| R14 | J. Tan et al., "Deep Reinforcement Learning for Traffic Signal Control Model and Adaptation Study," Sensors, 2022 | `Deep Reinforcement Learning for Traffic Signal Control Model and Adaptation Study.pdf` | — | ⬜ |
| R15 | D. Li, J. Wu, M. Xu, Z. Wang, K. Hu, "Adaptive Traffic Signal Control Model on Intersections Based on Deep Reinforcement Learning," J. Advanced Transportation, 2020 | `AdaptiveTrafficSignalControlModelonIntersectionsBasedon DeepReinforcementLearning.pdf` | D-PROB-01·07·08·09, D-ALG-01, D-MDP-01·02·03, D-ENV-01·02, D-EXP-01·02·03·04·05, D-EVAL-01·02, §1 범위 | ✅ 완료 (2026-11-30) |
| R16 | X. Liang, X. Du, G. Wang, Z. Han, "A Deep Reinforcement Learning Network for Traffic Light Cycle Control," IEEE Trans. Vehicular Technology, 2019 | `A_Deep_Reinforcement_Learning_Network_for_Traffic_Light_Cycle_Control.pdf` | — | ⬜ |
| R17 | D. Naeem et al., "Adaptive traffic signal control model for a single isolated intersection using deep reinforcement learning," Scientific Reports, 2026 | `Adaptive traffic signal control model for a single isolated intersection using deep reinforcement learning.pdf` | (D-PROB-04, D-PROB-06 검증 대상), D-MDP-01 (반론), D-ENV-04 (한계 문장 선례) | ✅ 완독 (2026-12-01) |
| R18 | H. Mei, X. Lei, L. Da, B. Shi, H. Wei, "LibSignal: An Open Library for Traffic Signal Control," Machine Learning, 2024 | `Libsignal: an open library for traffic signal control.pdf` | — | ⬜ |
| R19 | _(팀 목록 결번)_ | — | — | — |
| R20 | _(팀 목록 결번)_ | — | — | — |
| R21 | L. N. Alegre, "SUMO-RL," GitHub repository, 2019 | — (GitHub: URL·접속일 기록 필요) | — | ⬜ |
| R22 | S. Maadi et al., "Real-Time Adaptive Traffic Signal Control in a Connected and Automated Vehicle Environment…," Sensors, 2022 | `Real-Time Adaptive Traffic Signal Control in a Connected and Automated Vehicle Environment: Optimisation of Signal Planning with Reinforcement Learning under Vehicle Speed Guidance.pdf` | D-EXP-01 (v/c 기준 수요 정의) | ⬜ |
| R23 | J. Gao et al., "Adaptive Traffic Signal Control: Deep Reinforcement Learning Algorithm with Experience Replay and Target Network," arXiv:1705.02755, 2017 | `Adaptive Traffic Signal Control: Deep Reinforcement Learning Algorithm with Experience Replay and Target Network.pdf` | D-EXP-05 (불균형 선례) | ⬜ |
| R24 | R. Ducrocq, N. Farhi, "Deep Reinforcement Q-Learning for Intelligent Traffic Signal Control with Partial Detection," Int. J. ITS Research, 2023 | `Deep Reinforcement Q-Learning for Intelligent Traffic Signal Control with Partial Detection.pdf` | D-ENV-01, D-ENV-03, D-MDP-01 (연장 단위 = 최소 녹색) | ⬜ |
| R25 | W. Genders, S. Razavi, "Using a Deep Reinforcement Learning Agent for Traffic Signal Control," arXiv:1611.01142, 2016 | `Using a Deep Reinforcement Learning Agent for Traffic Signal Control.pdf` | D-MDP-01 (순서 고정 반론) | ⬜ |
| R26 | D. Kwesiga et al., "Evaluating the Robustness of Reinforcement Learning based Adaptive Traffic Signal Control," arXiv:2603.15283, 2026 | `Evaluating the Robustness of Reinforcement Learning based Adaptive Traffic Signal Control.pdf` | D-EXP-01 (v/c 범위와 이유), D-PROB-06 (저수요 경고), D-ENV-01 | ✅ 완료 (2026-12-01) |

### 3.2 팀 목록 외 문헌 (`RX-<n>`, 결정에 인용된 것)

| ID | 문헌 | PDF 파일 | 용도 | 사용된 결정 | 상태 |
|----|------|------|------|------|------|
| RX-1 | F. V. Webster, "Traffic Signal Settings," Road Research Technical Paper No. 39, HMSO, London, 1958 | ❌ 없음 | Webster 공식 원출처 (고정 신호 베이스라인) | D-EXP-02 | ❌ 미확보 |
| RX-2 | P. Varaiya, "Max pressure control of a network of signalized intersections," Transportation Research Part C, vol. 36, pp. 177–195, 2013 | ❌ 없음 | Max-pressure 원출처 | D-EXP-02 | ❌ 미확보 (서지 사항 원문 확인 필요) |
| RX-3 | R. Agarwal, M. Schwarzer, P. S. Castro, A. Courville, M. G. Bellemare, "Deep Reinforcement Learning at the Edge of the Statistical Precipice," NeurIPS, 2021 | `NeurIPS-2021-deep-reinforcement-learning-at-the-edge-of-the-statistical-precipice-Paper.pdf` | DRL 평가의 다중 시드·구간 추정 원칙, 학습 끝 성능 프로토콜, 유의성 검정 회피 | D-EVAL-01·02, D-PROB-09 | ✅ 본문·체크리스트 완독 (2026-12-01). 부록 A는 보유 PDF에 없음(arXiv 2108.13264 판에 있음, 필요 시 확보) |
| RX-4 | R. Wunderlich, C. Liu, I. Elhanany, T. Urbanik, "A novel signal-scheduling algorithm with quality-of-service provisioning for an isolated intersection," IEEE T-ITS, vol. 9, no. 3, pp. 536–547, 2008 (R15 [9]) | ❌ 없음 | LQF 원출처 (강건한 적응형) | D-EXP-02 | ❌ 미확보 |
| RX-5 | J. Wu, D. Ghosal, M. Zhang, C.-N. Chuah, "Delay-based traffic signal control for throughput optimality and fairness at an isolated intersection," IEEE TVT, vol. 67, no. 2, pp. 896–909, 2017 (R15 [10]) | ❌ 없음 | LQF의 공정성 문제 | D-EXP-02 | ❌ 미확보 |
| RX-6 | 경찰청, 『2026 교통신호기 설치·운영 업무편람』 (Traffic Signal Installation·Operation Guidelines), 2026 | `01 2026 교통신호기 설치운영 업무편람.pdf` (206쪽) | **국내 신호 운영 1차 기준** — 신호변환시간, 감응제어, 좌회전 현시, 포화교통류율, 최소녹색, Webster 주기 | D-ENV-01·03·04, D-MDP-01, D-EXP-01·02 | 🟨 54~56·68~69·78·83~84·88~90쪽 + 15~16·30·79·110쪽(우회전, 2026-12-01) 읽음 |
| RX-7 | M. Elharoun et al., "Adaptive traffic signal control using deep reinforcement learning: A multi-objective approach for single and multi-intersection scenarios," IATSS Research, 2025 | `adaptive-multi-objective-2025.pdf` | 차로 구성 선례, v/c 수요 수준, 2:1 불균형, Δt 3/5/10초 민감도 | D-ENV-01, D-EXP-01·04·05 | ⬜ (조사로 부분 확인) |
| RX-8 | G. Zheng et al., "Learning Phase Competition for Traffic Signal Control" (FRAP), CIKM, 2019 | `Learning PhaseCompetition for Traffic Signal Control.pdf` | 행동 방식 분류(4 대 4), Δt "not sensitive" | D-MDP-01, D-EXP-04 | ⬜ (조사로 부분 확인) |
| RX-9 | S. Bouktif et al., "Deep reinforcement learning for traffic signal control with consistent state and reward design approach," Knowledge-Based Systems, 2023 | `Deep reinforcement learning for traffic signal control with consistent state and reward design approach.pdf` | 녹색 10/15/30초 민감도, 회전 비율 75/25 | D-EXP-01·04 | ⬜ |
| RX-10 | L. Zhang et al., "Expression might be enough: representing pressure and demand for reinforcement learning based traffic signal control" (게재처·연도 확인 필요) | `Expression might be enough: representing pressure and demand for reinforcement learning based traffic signal control.pdf` | 행동 지속시간 민감도(데이터셋 5개, 3회 평균) | D-MDP-01, D-EXP-04 | ⬜ |
| RX-11 | L. Kang et al., "A Dueling Deep Q-Network method for low-carbon traffic signal control," Applied Soft Computing, 2023 | `A Dueling Deep Q-Network method for low-carbon traffic signal control.pdf` | 단일 보상을 쓰는 이유(가중치 선택의 어려움) | D-MDP-03 | ⬜ |
| RX-12 | M. Long et al., "Deep reinforcement learning for transit signal priority in a connected environment," Transportation Research Part C, 2022 | `Deep reinforcement learning for transit signal priority in a connected environment.pdf` | 고정 순서 방식 선례, 보행자 기반 최소 녹색 공식, 임계 유량비 수요 정의 | D-MDP-01, D-EXP-01 | ⬜ |
| RX-13 | G. Kim, J. Kang, K. Sohn, "A meta-reinforcement learning algorithm for traffic signal control to automatically switch different reward functions according to the saturation level of traffic flows," Computer-Aided Civil and Infrastructure Engineering (연도 확인 필요) | `Ameta–reinforcementlearningalgorithmfortrafficsignal controltoautomaticallyswitchdifferentrewardfunctions accordingtothesaturationleveloftrafficflows.pdf` | 길이 조정 행동과 가치 기반 RL의 관계 | D-MDP-01 | ⬜ |
| RX-14 | B. Poudel et al., "Joint Pedestrian and Vehicle Traffic Optimization in Urban Environments using Reinforcement Learning," arXiv:2504.05018, 2025 | `joint-pedestrian-vehicle-2025.pdf` | 보행자를 모델링한 유일한 사례, 차량 중심 연구 비판 | D-ENV-04 | ⬜ |
| RX-15 | F. Xiao et al., "Advances in reinforcement learning for traffic signal control: a review of recent progress," Intelligent Transportation Infrastructure, 2025 (리뷰) | `Advances in reinforcement learning for traffic signal control: a review of recent progress.pdf` | 보행자 RL-TSC의 복잡성·관행, 향후 연구 방향 | D-ENV-04, §1 향후 연구 | ⬜ (17·23쪽 원문 확인) |
| RX-16 | Y. Hu, L. Du et al., "Explainable reinforcement learning for improved traffic signal control," Computer-Aided Civil and Infrastructure Engineering, 2025 | `Explainablereinforcementlearningforimprovedtraffic signalcontrol.pdf` | 행동 유형 분류(길이 선택 방식 언급) | D-MDP-01 | ⬜ |
| RX-17 | Q. Li et al., "Single-Agent Reinforcement Learning Model for Adaptive Traffic Signal Control in Urban Corridors," J. Advanced Transportation, 2026 | `single-agent-urban-corridors-2026.pdf` | 녹색 배분 누적 조정 행동, Δs "somewhat arbitrary" | §3.6.1·§3.6.4 | ⬜ |
| RX-18 | C.-H. Wan, M.-C. Hwang, "Value-based deep reinforcement learning for adaptive isolated intersection signal control," IET Intelligent Transport Systems, 2018 | `IET Intelligent Trans Sys - 2018 - Wan - Value‐based deep reinforcement learning for adaptive isolated intersection signal.pdf` | 수요 수준과 불균형이 혼입된 설계(반면교사) | D-EXP-01 | ⬜ |
| RX-19 | H. Wei et al., "PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network," KDD, 2019 | `PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network.pdf` | 수요 × 시간 패턴 2×2 설계 | D-EXP-01 | ⬜ |
| RX-20 | R. S. Sutton, A. G. Barto, *Reinforcement Learning: An Introduction*, 2nd ed., MIT Press, 2018 (R15 [36], R15는 제목을 "Introduction to Reinforcement Learning"으로 잘못 표기) | ❌ 없음 | RL 일반·Q-learning·off-policy 배경의 1차 출처 | D-PROB-08, D-ALG-01 | ❌ 미확보 |
| RX-21 | B. Abdulhai, L. Kattan, "Reinforcement learning: Introduction to theory and potential for transport applications," Canadian Journal of Civil Engineering, vol. 30, no. 6, pp. 981–991, 2003 (R15 [32]) | ❌ 없음 | 교통 분야 RL 입문 (필요 시) | D-PROB-08 | ❌ 미확보 |
| RX-22 | H. Jiang et al., "A General Scenario-Agnostic Reinforcement Learning for Traffic Signal Control," IEEE T-ITS, 2024 (§3.6.2의 "GESA") | `A_General_Scenario-Agnostic_Reinforcement_Learning_for_Traffic_Signal_Control.pdf` | 우회전 상시 허용과 그 이유("right lanes do not conflict") | D-ENV-01 (§3.6.9) | ⬜ (우회전 서술 원문 확인) |
| RX-23 | H. Xiao et al., "Intelligent traffic signal control based on reinforcement learning: a survey," Artificial Intelligence Review, 2026 (서베이) | `Intelligent traffic signal control based on reinforcement learning: a survey.pdf` | 전형적 교차로 설정 서술(우회전 기본 허용) | D-ENV-01 (§3.6.9) | ⬜ (우회전 서술 원문 확인) |
| RX-24 | Eclipse SUMO Documentation — "Networks/PlainXML"(Node types), "Simulation/Traffic Lights"(signal state definitions), "netconvert"(--default.junctions.type), https://sumo.dlr.de/docs/ , 접속 2026-12-01 | — (웹 문서) | `traffic_light_right_on_red` 노드 유형, 상태 문자 `s`, `jmStopSignWait`, 교차로 모델 파라미터(`jmTimegapMinor` 등), "Simulation/Intersections", "sumo"(--time-to-teleport, --tripinfo-output.write-unfinished, --end), "Why Vehicles are teleporting", "TripInfo", "Simulation/VehicleInsertion"(insertion queue, departDelay), sumo 옵션 `--tripinfo-output.write-undeparted`·`--max-depart-delay` (2026-12-01 원문 확인) | D-ENV-01, D-ENV-02 | 🟨 노드 유형·상태 문자 원문 확인 (2026-12-01), 파라미터 표는 요약본으로만 확인 |
| RX-25 | 「도로교통법」 제25조(교차로 통행방법) ①, 제27조(보행자의 보호) ①② — casenote.kr 미러에서 확인한 시행 2021-01-01(제25조)·2022-07-12(제27조) 판 | — (웹: 현행 원문은 법제처 law.go.kr에서 확인 필요, 접속 2026-12-01) | 우회전 시 보행자 양보 의무 | D-ENV-01, D-ENV-04 | 🟨 옛 시행본만 확인 — 현행 원문·시행규칙 신호표 미확인 |

### 3.3 보유 중이지만 번호가 없는 PDF (5편 — 2026-12-01 Jiang 2024 → RX-22, Xiao 2026 → RX-23로 이동)

> `references/papers/`에 있지만 팀 목록에도, 결정에도 아직 쓰이지 않은 문헌. 결정에 인용하게 되면 `RX-<n>` 번호를 붙여 §3.2로 옮긴다. 저자·게재처는 각 PDF 첫 페이지 기준이며, `(확인 필요)`는 서지 사항을 원문으로 다시 확인해야 하는 항목이다.

| 문헌 (저자, 제목, 게재처, 연도) | PDF 파일 |
|------|------|
| M. Liu et al., "An adaptive timing mechanism for urban traffic pre-signal based on hybrid exploration strategy to improve double deep Q network," Complex & Intelligent Systems, 2023 (※ R6과 다른 논문) | `An adaptive timing mechanism for urban traffic pre-signal based on hybrid exploration strategy to improve double deep Q network.pdf` |
| J. Wu et al., "CenLight: Centralized traffic grid signal optimization via action and state decomposition," IET Intelligent Transport Systems, 2023 | `cenlight-2023.pdf` |
| H. Zhang et al., "GeneraLight: Improving Environment Generalization of Traffic Signal Control via Meta Reinforcement Learning," CIKM, 2020 | `GeneraLight: Improving Environment Generalization of Traffic Signal Control via Meta Reinforcement Learning.pdf` |
| M. W. Levin, J. Hu, M. Odell, "Max-pressure signal control with cyclical phase structure," Transportation Research Part C, 2020 | `Max-pressure signal control with cyclical phase structure.pdf` |
| P. A. Lopez et al., "Microscopic Traffic Simulation using SUMO," IEEE ITSC, 2018 | `Microscopic_Traffic_Simulation_using_SUMO.pdf` |

### 3.4 논문별 읽기 노트

#### R8. Comparison of Q-Learning based Traffic Light Control Methods and Objective Functions (Pálos & Huszák, SoftCOM 2020)

- **성격**: 6쪽 분량 IEEE 학회 논문. 우리 프로젝트(DQN 변형 비교)와 가장 직접적으로 겹치는 선행 연구.
- **근거로서의 무게**: 중간. 단독 근거보다는 선례·보조 근거로 사용하고, 핵심 근거는 저널 논문·원논문과 함께 묶는다. (전체 완독 후 유지 — 아래 "R8 종합 정리" 참고)

**Abstract**
- 단일 교차로, freely adaptable signal cycle 환경. ※ **정정 (2026-11-29)**: 처음에 "정해진 순서 없이 페이즈를 자유롭게 선택"으로 해석했으나 틀림. §III의 실제 행동은 "연장 / **다음** 페이즈로 전환"이므로 **페이즈 순서는 고정, 지속시간만 자유로운** 방식이다.
- DQN, Double DQN, Dueling DQN, Double Dueling DQN(D3QN) 4종 × objective function 6종 비교.
- 결론: D3QN이 여러 측면에서 가장 우수.
- 평가 관점(서론 ¶5): 대기시간, 정지 차량 수, CO₂ 배출.

**Introduction (문단별)**

| ¶ | 내용 | 역할 | 인용 | 우리 활용 |
|---|------|------|------|-----------|
| 1 | 대도시 인구 증가 → 교통 밀도 증가 → 정체·사고. 신호 협조 최적화는 경제적·생태적 이유로 필요 | 배경 | 없음 | D-PROB-02 (R2, R3로 수치 보강) |
| 2 | 고정 신호 = 과거 데이터 기반 고정 페이즈, 감응 신호 = 현재·국지 상황만 반영 | 기존 방법 한계 | Mousavi et al. 2017 | D-PROB-03 (1차 출처는 R1) |
| 3 | 데이터 저장·계산 능력 발전, 검지기 데이터 미활용 → ML | 기술적 기회 | 없음 | 사용 안 함 (연구 질문과 관련 약함) |
| 4 | Q-learning·DQN이 가장 많이 쓰임. "대부분의 연구는 단일 알고리즘·단일 보상함수만 분석" | 연구 공백 | 없음 | D-PROB-04 (재정의 후 검증) |
| 5 | 목적: DQN 4종 × 보상함수 6종 비교, 대기시간·정지 차량·CO₂ 평가 | 목적·기여 | — | D-PROB-05 (문장 틀) |
| 6 | 논문 구성 | — | — | — |

**Related Works (§II)**

| 위치 | 내용 | R8 내부 인용 → 우리 번호 | 우리 활용 |
|------|------|--------------------------|-----------|
| 도입 | 신호 제어 지능화 5단계(Gartner et al.) — 5단계 = 자기학습 알고리즘 | [2] Gartner 1995 (서지 표기 깨짐) | 사용 안 함 (후보 F, 미채택) |
| 고전 제어 | Webster(사이클·녹색시간 공식), GreenWave(오프셋), SOTL(임계값 규칙), Max-pressure(유입−유출 압력) | [3] = R1, [4]~[6] | D-EXP-02 베이스라인 후보군 |
| RL 개요 | 상태 = 실제 검지 장비(루프, 자기 센서, 카메라)로 얻는 정보 / 행동 = 녹색 연장·단축, 페이즈 전환, 프로그램 전환 | — | MDP 단계 열린 질문 (§4) |
| A. Q-learning | 수식 (1), 테이블 방식은 상태 공간이 단순해야 함 | [7]~[11] | 사용 안 함 |
| B. DQN | 수식 (2), Replay Buffer | — | D-ALG-01 (반면교사) |
| C. Double DQN | 수식 (3) | [16] = R11 | D-ALG-01 (정의는 R11 인용) |
| D. Dueling DQN | 수식 (4), 교통에서의 유용성(무수요 기간 불필요한 전환 회피), D3QN | [13] = R12 | D-ALG-01, D-PROB-06 |

- R8은 고전 방법을 소개만 하고 **정량 베이스라인 비교를 하지 않음** → D-EXP-02의 근거.

**Simulation Environment and Objective Function Setup (§III)**

| 항목 | R8 설정 | 우리 활용 |
|------|---------|-----------|
| 시뮬레이터 | SUMO + TraCI(실행 중 제어), Python, OpenAI Gym 표준 | D-ENV-02 |
| 교차로 | 4갈래 단일 교차로(Fig. 2), **직진·우회전만** (좌회전 없음) | D-ENV-01 (대비 사례) |
| 상태 | 유입로별 정지선 50m 검지기, 지표 3개(차량 수, 점유율, 평균 속도) 0~10 정규화, 4×3 + 현재 신호 = **입력 13개** | D-MDP-02 |
| 시간 단위 | 1 step = TraCI 1 step = **1초** | D-MDP-01 (Δt 논의) |
| 행동 | 2개: 현재 페이즈 연장 / 다음 페이즈로 전환 | D-MDP-01 (선례) |
| 황색 | 전환 시 **3초 황색 자동 삽입, 개입 불가**. 페널티형 보상은 황색 중에도 누적 → 잦은 전환 억제 | D-ENV-03 |
| 최소·최대 녹색, 전적색 | **언급 없음** | D-ENV-03 (대비 사례) |
| 수요 | 수식 (5) `D_i = P_max · (sin(s + i·s/10) + 1) / 2`, P_max = 0.1, s = 현재 step, i = 경로 번호. 무작위 성분 추가(방식 불명확) | D-EXP-01 (반면교사) |
| 보상함수 | 6종: WTMin(정지 = 0.1 m/s 미만), ASMax, TTMin, CTMax, WCTMax, TMQMax | D-MDP-03 |
| 네트워크 | Keras, Dense 512 → 256 → 64, ReLU, He 초기화. Dueling은 마지막 은닉층 뒤 V(출력 1) / A(출력 2) 분기 후 수식 (4) 결합. DQN은 선형 출력 2개 | HP 단계 참고값 |

**Table I — 하이퍼파라미터 (HP 단계 참고값)**

| 파라미터 | 값 | 비고 |
|----------|----|------|
| ε 시작값 | 1.0 | |
| ε 감소율 ("Discount factor of epsilon greedy policy") | 0.99 | 감소 단위(스텝/에피소드) 불명확 |
| ε 최솟값 | 0.02 | |
| 할인율 γ ("Discount factor of Q-value update") | 0.9 | 1초 step 기준 실효 시계 ≈ 1/(1−γ) = 10 step ≈ 10초 → 신호 주기보다 짧음 |
| 학습률 | 0.0005 | |
| 배치 크기 | 32 | |
| Target 업데이트 주기 ("in Double DQN") | 500 | DQN에는 target network가 없었을 정황 (D-ALG-01) |
| 학습 빈도 | 1 | |
| 학습 시작 전 스텝 | 1000 | |
| Replay buffer | 50,000 | |
| 차량 생성 최대 확률 P_max | 0.1 | |
| 학습 스텝 수 | 100,000 | |

**§III 검토 의견**
- **수요 수식 (5)**: `sin(s(1 + i/10))`의 주기는 약 4.8~6.3 step(≈ 5~6초). Fig. 3에서도 30 step 동안 약 5회 진동. 수요가 몇 초 단위로 요동하므로 "시간대별 수요 변화"로 볼 수 없고, 신호 주기 수준에서는 사실상 평균 약 P_max/2의 일정한 수요가 됨. 추정: 경로당 평균 약 0.05대/초 ≈ 180대/시 (시도 방식이 불명확해 추정치). → "모든 교통 상황을 경험한다"는 주장은 근거가 약하고, 수요 수준이 사실상 하나.
- **최소 녹색 부재**: 1초마다 전환 가능, 전환 억제 장치는 황색 페널티뿐 → 현실 적용성 낮음.
- **좌회전 부재**: 2페이즈 수준의 단순화.
- **γ와 결정 간격**: γ = 0.9 + 1초 step → 실효 시계 약 10초. 결정 간격 Δt와 γ는 HP 단계에서 함께 정해야 한다는 근거.
- **지연 보상**: CTMax·TTMin 등은 차량이 경로를 마쳐야 값이 생겨 credit assignment가 어려울 수 있음.
- 정규화 방식(0~10) 미기재, 시드 반복 언급 없음.

**주의할 점 (원논문 대비 정확도)**
- ¶5 "self-generated traffic demand prepares them for any eventuality"는 근거 없는 과장. 무작위 생성 수요가 일반화·강건성을 보장하지 않음 → 우리가 수요를 저·중·고로 **통제된 조건**으로 나누는 이유와 대비되는 사례로 활용 가능.
- **§II-B DQN 수식 (2)**: 타깃을 `R + γ · max Q(s', a')`로 **같은 네트워크**에서 계산하는 형태로 서술 → 원논문 DQN(R10)은 target network를 포함. R8의 DQN 구현에 target network가 없었다면 DQN–DDQN 비교에서 두 요소가 동시에 달라진 것. → §III Table I에서 target 업데이트 주기가 "in Double DQN"으로만 기재되어 **정황 강화** (명시적 서술은 없음).
- **§II-C Double DQN 설명**: target network를 Double DQN의 기여처럼 서술 → target network는 R10의 기여. DDQN의 핵심은 행동 선택(온라인)과 가치 평가(target)의 분리를 통한 과대추정 완화. 단, **수식 (3) 자체는 올바른 DDQN 타깃**. 할인율 표기가 γ → λ로 바뀌는 표기 불일치 있음.
- **§II-D Dueling 설명**: 이점(advantage) 스트림의 출력이 "뉴런 1개"라고 서술 → 실제로 출력 1개는 V(s), 이점 스트림은 |A|개. 수식 (4)(평균 차감 결합)는 R12와 일치. ※ §III 구현 설명(V 1개, A 2개)은 정확하므로 **§II-D의 서술상 실수**이며 구현 오류는 아님.
- → **알고리즘 정의는 원논문 R10, R11, R12를 인용**하고 R8은 인용하지 않는다 (D-ALG-01).
- ※ **위치 정정 (2026-11-29)**: Table I은 §III 본문에서 참조되지만 지면상으로는 §IV 첫 단(4쪽)에 배치되어 있다.

**Simulation Results (§IV)**

| 블록 | R8 내용 | 우리 활용 |
|------|---------|-----------|
| 평가 설정 | 학습 수요와 "완전히 다른" 수요를 SUMO `randomTrips.py`로 생성, **1000 step 평가 1회**. 목적: 과적합 방지·비교 가능성. 평가 수요의 수준·분포는 미기재 | D-EVAL-01 (e), D-EXP-01 |
| 지표 | ① 학습 중 보상 변화 ② 전체 대기시간 ③ 정지 차량 수 ④ CO₂ 배출. TensorBoard **평활화** 곡선으로 제시 | D-EVAL-02 |
| x축 | 황색 구간 step은 그래프에 나타나지 않음 → 에이전트 step 기준. 곡선 길이가 조건마다 다름 | D-EVAL-01 (b) |
| 학습 곡선 Fig. 4 (ASMax) | 네 모델 모두 비슷한 최대 보상에 도달. **DQN이 가장 느리고 D3QN이 가장 빠름** | D-EVAL-02 (수렴 속도) |
| 학습 곡선 Fig. 5 (WCTMax) | 더 요동함(보상 동역학이 복잡한 탓으로 추정). DQN의 수렴 수준이 낮음 | — |
| 알고리즘 평가 Fig. 6~8 | DQN·Dueling은 불안정하고 진동이 큼. Double·D3QN은 안정적이고 값이 낮음 | D-ALG-01 |
| 보상함수 평가 Fig. 9~11 (D3QN 고정) | ASMax·TMQMax는 거의 매 step 전환(황색 과다). WCTMax가 가장 안정적·낮음. TTMin은 값은 낮지만 요동 | D-ENV-03, D-MDP-03 |

**Table II — 평균값 요약**

| | CO₂ (mg/s) | 정지 차량 수 | 대기시간 (s) |
|---|---|---|---|
| DQN | 56,252 | 4.126 | 39.97 |
| Dueling DQN | 56,846 | 4.222 | 40.31 |
| Double DQN | 56,376 | 3.926 | 27.75 |
| **D3QN** | **56,181** | **3.645** | **26.33** |
| ASMax | 162,900 | 10.23 | 34.52 |
| TMQMax | 213,633 | 10.51 | **14.81** |
| CTMax | 56,449 | 4.548 | 41.90 |
| **WCTMax** | **56,181** | **3.645** | 26.33 |
| TTMin | 60,229 | 5.127 | 47.77 |
| WTMin | 95,474 | 8.264 | 44.49 |

**§IV 검토 의견**
1. **Target network 혼입 정황**: 대기시간이 DQN ≈ Dueling(약 40초) / Double ≈ D3QN(약 27초)으로 갈리고, 경계가 target network 유무(Table I "in Double DQN")와 정확히 일치. "Double 계열이 우수"라는 결론이 Double Q-learning 효과인지 target network 효과인지 분리할 수 없다. → D-ALG-01 (우리는 표준 DQN 채택)
2. **OFAT 설계**: D3QN 행 = WCTMax 행(수치 동일) → 알고리즘 비교는 WCTMax로, 보상 비교는 D3QN으로만 수행. 상호작용 미확인. → D-EXP-03
3. **x축·평균 구간 불일치**: 황색 step 제외로 곡선 길이가 다름(대략 ASMax 약 320, TMQMax 약 220, WCTMax 약 540, 알고리즘 비교 약 820). 같은 x 위치 ≠ 같은 시뮬레이션 시각. 평균도 서로 다른 구간에서 계산 → 일찍 끝난 TMQMax가 대기시간 1위(14.81)인데 CO₂·정지 차량은 최악 — 지표 간 모순. (곡선 끝 위치는 그래프 판독값이라 근사치) → D-EVAL-01 (b)
4. **통계 부재**: 평가 1회, 시드 반복·분산·신뢰구간 없음, 평활화 곡선만. 알고리즘 간 CO₂ 차이 약 1%. 평가 시 ε 처리·워밍업 언급 없음. → D-EVAL-01 (a)(c)(d)
5. **보상 관찰**: ASMax·TMQMax의 점멸형 정책(최소 녹색 부재 환경), WTMin 보상의 대기시간이 WCTMax보다 나쁨(보상–지표 불일치). → D-ENV-03, D-MDP-03, D-EVAL-02
6. **Dueling ≈ DQN**: 가설 D-PROB-06 지지 안 됨(단, 혼입으로 해석 불가). 결론의 수요별 행동 차이는 GUI 관찰 기반 정성 서술. → D-PROB-06

**Conclusions (§V)** — 6쪽, 6문장 한 문단 (마지막 두 문장은 Fig. 11 위쪽 단). 한계·향후 연구 절 없음.

| # | 원문 요지 | 성격 | 검토 | 우리 활용 |
|---|---|---|---|---|
| S1 | DQN 4종 × 보상 6종 조사·평가 | 요약 | — | — |
| S2 | D3QN의 "learning dynamics"가 단순 변형 대비 "major advance"(Table II) → 추가 routing 에이전트 학습에도 활용 가능 | 알고리즘 주장 | 근거가 평가 평균표(학습 동역학 근거는 Fig. 4~5), D3QN vs Double 차이 작음(26.33 vs 27.75초, CO₂ 약 0.3%)·통계 없음, routing은 실험 범위 밖 | §4 D3QN 추가 여부 메모, D-PROB-07 ① |
| S3 | Dueling 이점은 무수요 기간의 신호 주기 변경 회피에 결정적 | 메커니즘 주장 | §II-D 논리의 재서술, 무수요 실험 없음, Dueling 단독 ≈ DQN | D-PROB-06 하위 가설 H6-a, D-PROB-07 ④ |
| S4 | 3개 평가 지표 기준 WCTMax가 가장 효과적 | 보상 주장 | D3QN 하나로만 비교 (OFAT) | D-MDP-03 |
| S5 | SUMO GUI 관찰: 고수요에서는 고정 주기와 유사, 저수요에서는 도착 차량을 고려해 빠르게 전환 | 정성 관찰 | 수치 없음 | D-EVAL-02 녹색시간 분포 분석, D-PROB-06, D-PROB-07 ③ |
| S6 | 완전 ML 기반 관리는 경우에 따라 예측 불가능·보안상 용납 불가 문제 가능 → 전통적 방법을 보완하는 용도로 타당 | 함의·한계 | 사례·데이터 미제시 (§IV 점멸형 정책이 그런 사례로 읽힐 수 있음) | D-ENV-03·D-MDP-01 보조 근거, D-EXP-02, §1 범위 초안 |

**R8 종합 정리** (2026-11-29, 전체 완독)

- **근거로서의 무게**: 중간 — **선례 + 반면교사**로 사용. 주장 대부분이 통계 없는 단일 평가에 기대고, 한계 서술이 없다.
- **우리가 가져간 것 (선례·근거)**
  - 배경·문제 정의의 구조: 혼잡 비용 → 고정·감응 신호의 한계 → RL (D-PROB-02, 03; 1차 출처는 R1·R2·R3로 보강)
  - 연구 목적 문장의 틀: 환경 × 알고리즘 × 비교 축 × 평가 관점 (D-PROB-05)
  - SUMO + TraCI (D-ENV-02), 연장/다음 페이즈 2개 행동 (D-MDP-01)
  - 상태(검지기 지표 + 현재 신호)·보상 6종·하이퍼파라미터 참고값 (D-MDP-02, 03, §3.5, Table I)
  - 평가 지표: 대기시간·정지 차량 수(0.1 m/s)·CO₂ (D-EVAL-02)
  - Dueling의 교통 맥락 해석과 수요별 행동 차이 관찰 → 가설 후보와 검증 방법 (D-PROB-06, H6-a)
- **반면교사 목록**
  1. target network 없는 DQN → DQN–DDQN 비교에 두 요인 혼입 (D-ALG-01: 표준 DQN 채택)
  2. 알고리즘 서술 오류 (target network 귀속, Dueling 출력 수) → 정의는 원논문 인용 (D-ALG-01)
  3. 사실상 단일 수준 수요(초 단위 사인 진동), 평가 수요 근거 미기재 (D-EXP-01)
  4. 좌회전 없음, 최소·최대 녹색 없음 (D-ENV-01, D-ENV-03)
  5. OFAT 설계 (D-EXP-03)
  6. 평가 1회·시드 없음·평활화 곡선·x축/평균 구간 불일치 (D-EVAL-01)
  7. 비RL 베이스라인 정량 비교 없음 (D-EXP-02)
  8. 결론의 과잉 주장·미검증 메커니즘·한계 절 부재 (D-PROB-07)

#### R15. Adaptive Traffic Signal Control Model on Intersections Based on Deep Reinforcement Learning (Li et al., J. Advanced Transportation 2020)

- **서지**: D. Li, J. Wu, M. Xu, Z. Wang, K. Hu, *Journal of Advanced Transportation*, vol. 2020, Article ID 6505893, 14쪽, DOI 10.1155/2020/6505893 (Hindawi, 오픈액세스, CC BY). 칭화대 토목공학과.
- **성격**: 저널 논문. 알고리즘 비교가 아니라 **DQN 하나로 신호 제어 모델을 제안**하는 논문. 단일·다중(4개 교차로) 교차로 모두 다룸.
- **우리와의 관계**: **행동 설계가 우리와 동일** — 4페이즈 고정 순환(NSG → NSLG → EWG → EWLG) + {현재 페이즈 유지, 다음 페이즈로 전환} → D-MDP-01의 핵심 근거 후보. 다중 교차로·에이전트 협력 부분은 우리 범위 밖이라 참고만.
- **구성**: 1 서론 → 2 RL·DQN 소개 → 3 방법 (3.1 에이전트 설계, 3.2 DQN 신호 제어 알고리즘, 3.3 네트워크 구조) → 4 실험 (4.1 실험 설정, 4.2 파라미터, 4.3 데이터, 4.4 비교 방법, 4.5 성능 분석, 4.6 결정 간격 Δt의 영향) → 5 결론

**Abstract**

| 문장 | 내용 | 검토 | 우리 활용 |
|---|---|---|---|
| 1~2 | 기존 신호 제어 시스템·방법론은 문제 해결에 불충분 | 배경 (구체 한계는 서론) | — |
| 3 | SUMO에서 심층 강화학습으로 "truly adaptive" 신호 제어 모델 구축 | — | D-ENV-02 (SUMO 사례) |
| 4 | DQN 기반 모델이 에이전트·환경·행동을 정확히 표현 | DQN에 target network가 포함되는지 §3.2에서 확인 | D-ALG-01 (확인 예정) |
| 5 | 상태 = 교차로의 실시간 **차량 수 + 평균 속도** (※ 정정 2026-11-30: DQN 상태는 위치·속도 행렬, 이 표현은 Q-learning 베이스라인에 해당 — §2 노트) | R8과 공통 | D-MDP-02 |
| 6 | **평균 대기시간 감소**를 위해 최적 페이즈와 **지속시간**을 제공, 단일·다중 교차로 | 실제 행동은 유지/전환 2개 → 지속시간은 유지를 반복한 결과로 정해짐 (우리 D-MDP-01 구조와 동일). 보상 식은 §3.1에서 확인 | D-MDP-01, D-MDP-03 (확인 예정) |
| 7 | 다중 교차로에서 에이전트 간 협력으로 전체 성능 향상 | 우리 범위 밖 | — |
| 8 | **세 가지 교통 조건**의 데이터로 Q-learning, **LQF**, **Webster 고정 신호**보다 모든 경우에 우수함을 "prove" | Webster를 실제 정량 비교 (R8은 소개만). "교통 조건" = 분포 패턴(균일·불균일·방향 급변), 수요 수준 아님. 시뮬레이션 결과를 "증명"이라 한 것은 과장 — 통계 처리 여부 §4에서 확인 | D-EXP-02, D-EXP-01 (용어 구분) |
| 9 | 평균 대기시간·통행시간 모두 감소, **교통 환경이 복잡할수록 더 유리** | "조건에 따라 우위가 달라진다"는 형태의 주장 → §4 결과 확인 | D-EVAL-02 |

**Introduction (문단별)** — 2026-11-30

| ¶ | 내용 | 역할 | 인용 | 우리 활용 |
|---|------|------|------|-----------|
| 1 | 중국 교통부 자료: 정체 손실이 도시 주민 가처분소득의 20%, GDP의 5~8% 등 | 배경 | **없음** | 사용 안 함 (중국 수치, 출처 없음 — R2·R3 유지) |
| 2 | 도로 확장 vs 기존 도로 효율 향상, 신호 제어가 핵심 [1]. CAV 혼재 환경에서도 신호는 중요 [3]. 고정 신호는 순환만 하고 실제 교통을 고려하지 않음 | 배경·기존 한계 | [1], [3] (고정 신호 한계엔 없음) | D-PROB-03 보조 |
| 3 | SCOOT [4]·SCATS [5]는 실시간 적응성 부족 [6], RHODES [7]는 계산량 문제 [8], **LQF**는 강건 [9]하지만 짧은 대기열에 불공정 [10] | 기존 적응형 한계 | [4]~[10] | D-EXP-02 (LQF 원출처 RX-4·RX-5, SCOOT·SCATS 제외 논의) |
| 4 | RL은 시행착오·지연 보상 특성상 적합 [11]. **"Due to the characteristics of discrete and limited action space in traffic signal control, Q-learning becomes the most common algorithm"** [12~19]. Q-table 한계 → DQN [20], 연속 상태 DQN [11, 21~28] | RL·DQN 선택 동기 | 다수 | **D-PROB-01** |
| 5 | 설계 요소 문헌 조사: 상태(대기 차량 수 6, 속도 4, 교통류율 2, 대기열 길이 1), 행동(모든 페이즈 중 선택 6, 순서 유지 1 [22]), 보상(지체 6, 통행시간 3, 대기열 차이 3, 대기열 2, 처리량 1) | 관련 연구 | 다수 | D-MDP-02·03 (2차 집계) |
| 6 | **기존 연구의 문제 4가지** (아래) | 연구 공백 | 다수 | D-MDP-01, D-ENV-01, D-EXP-01, §1 범위 |
| 7 | 제안과 기여 (1)~(5) | 목적·기여 | — | 아래 |
| 8 | 논문 구성 | — | — | — |

**¶6 기존 연구의 문제 4가지**
- ① 단일 교차로만 다룸 [11,13,15,22~25] → 현장에서 불충분, 상·하류 정체 유발 가능 → **우리 한계 L1로 인정** (§1, 팀 판단 2026-11-30).
- ② 합성 데이터가 정적이고 모든 방향 균일 [13,14,18,19] → "congestion in the north-south lanes with no vehicles in other directions" 같은 상황을 못 다룸 → D-EXP-01 방향 분포, D-EXP-05.
- ③ 행동 설계 부적절 — 순환 방식은 "principles of transportation, … people's habits and fairness guarantee"에 맞음. hopping phase [11,18,30,31]는 운전자 혼란, 최소 차량 차로는 녹색을 못 받을 수 있음. 2페이즈 설정 [19,22~26]은 "too simple to represent a real road environment" → **D-MDP-01, D-ENV-01**.
- ④ 결정 간격 비현실적 — 매초 결정 [20,27]은 "may lead to chaos and even accidents"(인용 없음), 8초·15초 같은 고정 간격은 "without verifying reasonableness", "Different traffic conditions may need different intervals" → D-MDP-01 Δt, D-EXP-04, 한계 L3.

**¶7 기여**: (1) 다중 에이전트, (2) 전역 상태·정보 공유 → 범위 밖 / **(3) 4개 완전 페이즈 + {다음 페이즈 전환, 현재 유지}, "The agent must change to the next phase if the current phase has been maintained for three rounds" → "habituation and fairness are simultaneously guaranteed"** (D-MDP-01과 같은 구조) / (4) 교통 조건별 최적 결정 간격 실험(§4.6) / (5) 균일·불균일·방향 급변 세 조건.

**§2 Introduction to RL and DQN** — 2026-11-30

| ¶ | 내용 | R15 인용 | 검토 · 우리 활용 |
|---|---|---|---|
| 1 | RL 정의: 기대 이익 최대화, 정답 없이 시행착오, 행동이 이후 상태·보상에도 영향 | [31] 정의, [32] 시행착오 | ⚠️ [31]은 스마트그리드 가격 논문(오인용). [32] Abdulhai & Kattan 2003은 적절 → RX-21 |
| 2 | RL 구조(Fig. 1): 상태 감지기 I, 학습기 L, 행동 선택기 P, 환경 W. 양의 보상 행동은 강화, 음의 보상 행동은 약화 | [33] 중국어 리뷰 | 사용 안 함 |
| 3 | Q-learning = **model-free, value-based, off-policy** (R9). 식 (1) Q ← Q + α[r + γ max Q(s′,a′) − Q], α 학습률, γ 할인율 | [34] = R9, [35] 정책 정의, [36] Sutton & Barto | [35]는 로봇 축구 논문(부적절), [36] 제목 오류, 식의 γ가 "c"로 깨짐 → D-ALG-01 (off-policy → 경험 재생 근거), D-PROB-08 |
| 4 | Q-table 비용 → DQN = Q-learning + CNN. "Receiving states and actions as input" → 행동별 Q값 출력. **상태에 그림으로 볼 수 있는 큰 행렬이 있어 CNN 선택** | [37] Kaelbling 1996, [38] OverFeat | ⚠️ DQN 입력은 상태뿐(부정확한 서술). CNN은 DQN의 필수 요소가 아니라 R15 상태 표현에 따른 선택 → D-MDP-02 열린 질문 |
| 5 | DQN의 두 변경: ① 경험 재생 — (s, a, r, s′)를 재생 메모리에 쌓고 균등 무작위 미니배치 ② target network — C 업데이트마다 Q를 복사해 Q̂로 타깃 계산, 안정성 향상 | [39] = R10 | ✅ R10 Methods 문장을 거의 그대로 옮김 → **R15는 표준 DQN** (D-ALG-01 선례). 인용은 R10 직접 |

- §4.4 (원문 확인): 비교 방법 — Webster(SL3 예: 페이즈 15·33·8·17초), LQF("the sequence of phases can be disrupted"), Q-learning(25차원 상태: 평균 속도, 12차로 차량 수, 현재 페이즈), DQN 기본형(다중 교차로에서 정보 공유 없음).
- **구현 메모**: R15는 "the end of an episode occurs when a terminal state is reached"라고 쓰지만, 신호 제어는 본래 끝이 없는 과제라 에피소드는 시간 제한으로 끊는다 → §4 구현 체크리스트 참고.

**§3.1.2·§4.6 일부 확인 (2026-11-30, 조사 중 원문 확인)**
- §3.1.2: "a signal should be changed in a round-robin manner: NSG ⟶ NSLG ⟶ EWG ⟶ EWLG … A decision is made every 15 s … Δt has a negligible influence on performance as long as it is between 8 and 25 s … No phase is allowed to be maintained for more than three rounds, and a yellow light is added for 3 s whenever a phase change occurs."
- §4.6: 단일 에이전트, 수요 SL No.1(균일·정상)에서 3~40초 10개 값 → "satisfactory (lower than 230 s) when Δt is in the range of [8, 27] and reaches the minimum value at 15 s"; 8초 미만은 "out of reality … people need time to react and start the vehicle". ※ §3.1.2(8~25초)와 §4.6([8, 27])의 범위가 다름.
- 차로: "a left-only lane, a straight-only lane, and a straight-right lane".

**§3 Approach (2026-11-30, 원문 확인) + Table 1 (§4.2)**

| 절 | 내용 (원문) | 검토 | 우리 활용 |
|---|---|---|---|
| 도입 (Fig. 3) | 3모듈: 신호 제어 핵심 알고리즘 ↔ 상호작용·제어 모듈 ↔ 시뮬레이션 모듈(SUMO GUI). 상태 전달 → ε-greedy 행동 선택 → 신호 변경 → 보상 계산 → 학습 | 상호작용·제어 모듈 = TraCI 계층 (§4.1) | D-ENV-02 구현 참고 |
| 3.1.1 상태 | CAV를 "mobile detectors"로 쓰는 **미래 가정**[40]. 그림 4장(위치 0/1, 속도 m/s, 제어 교차로 신호 녹 1/적 0, 타 교차로 신호 — 다중 전용). 격자 = 표준 차량 길이 × 차로 폭, 걸친 차량은 중심점 칸 | 전체 관측 가정, 현재 신호 포함(R8과 같음), **경과 시간 없음** | D-MDP-02 측정 가능성 축·경과 녹색시간 후보 |
| 3.1.2 행동 | 순환 NSG → NSLG → EWG → EWLG, a = 1 전환 / a = 0 유지, **15초마다 결정**, 3라운드 초과 유지 금지, 전환 시 황색 3초 | 결정이 15초 단위라 **좌회전도 실질 최소 15초**(우리 5초, D-ENV-03), 최대 ≈ 45초, 전적색 없음 | 이미 D-MDP-01 근거 |
| 3.1.3 보상 | 식 (2) 2 m/s 미만이면 Wᵢ += 1, 2 m/s 이상이면 0으로 초기화. 식 (3) rᵢ = c − c(Wᵢ/Wₘ)². 평가에 평균 통행시간·평균 속도도 출력 | 연속 대기 + 제곱 페널티(공정성). **합산 방식·Wₘ 단위 미기재** | D-MDP-03 |
| 3.2 Algorithm 1 | 재생 메모리 D(용량 N, 가득 차면 오래된 것부터 교체), ε-greedy, 학습 전 n step 관측, 타깃 y = rⱼ(에피소드가 j+1에서 종료) / rⱼ + γ max Q̂(sⱼ₊₁, a′; θ⁻), MSE + Adam[41], C step마다 target 복사 | 표준 DQN 그대로. **T = 200 시간 제한 끝을 진짜 종료처럼 처리**(미래 가치 0) | D-ALG-01, §4 IMPL |
| 3.3 네트워크 (Fig. 8) | Eval_net·Target_net 같은 구조. 다중 교차로: 입력 4 × 301 × 301 → 합성곱 4층(잔차 연결, max pooling) + FC 2층 → 출력 2. "The network structure of single-intersection case is not presented here." | **단일 교차로 네트워크 미공개 → 재현 불가** | D-PROB-09 반면교사 |

Table 1 (원문 값과 R15의 설명):

| 파라미터 | 값 | R15 설명 | 검토 |
|---|---|---|---|
| 학습률 α | 0.9 | "Extent to which new information is covered by old information" | 표 형식 Q-learning α 정의를 그대로 씀. Adam 신경망 학습률로는 비정상적으로 큼 → 표기 오류 또는 개념 혼동 추정 |
| 할인율 γ (원문 "c"로 깨짐) | 0.9 | "Importance of future rewards" | Δt 15초 → 실효 시계 ≈ 150초 (R8 ≈ 10초) |
| ε | 0.1 | "90% … optimal strategy, … 10% … randomly explores" | 본문 §3.2 "ε will gradually increase until equals to 1"과 **모순** (ε = 무작위 확률이면 결국 완전 무작위) |
| 재생 메모리 N | 1000 | "Maximum size of the memory pool" | R10 100만, R8 5만에 비해 매우 작음 → 최근 경험만 재학습 |
| 배치 | 32 | — | R10과 같음 |
| 보상 c / Wₘ | 0.15 / 60 | 보상 상한 / 보상이 음수가 되는 Wᵢ 임계값 | Wₘ 단위 미기재 |
| target 업데이트 C | 200 | "Frequency with which the parameters of the target_net updates" | 단위(학습 step) 추정 |
| 관측 step n | 100 | "Number of steps to observe before training process" | Algorithm 1 서술(에피소드마다)과 모호 → D-EVAL-01 워밍업 구분 |
| 학습 규모 | 40,000 step = M 200 에피소드 × T 200 반복 | — | Δt 15초면 에피소드당 약 3,000초 (추정) |

**§3 불일치·누락 목록** (→ D-PROB-09 반면교사): ① 단일 교차로 네트워크 미공개 ② 보상 합산 방식·Wₘ 단위 미기재 ③ α 0.9 ④ ε 본문 ↔ 표 모순 ⑤ 관측 step n의 서술 모호 ⑥ 시간 제한 종료를 진짜 종료로 처리 ⑦ 3라운드 강제 전환 규칙이 있는데 상태에 경과 정보 없음(마르코프 성질, D-MDP-02).

**우리와의 차이 메모**: R15는 결정 간격이 15초라 **좌회전을 포함한 모든 페이즈가 실질 최소 15초**. 우리는 RX-6 88쪽 기준 좌회전 최소 5초 + Δt 연장(D-ENV-03, D-MDP-01) → R15와 수치 비교 시 이 차이를 고려.

**§4 Experiment and Results + §5 Conclusions (2026-11-30, 원문 확인)**

| 절 | 내용 (원문) | 검토 | 우리 활용 |
|---|---|---|---|
| 4.1 실험 설정 | SUMO + TraCI. 단일 교차로: 중심 노드 (300, 300), 상하좌우 200 m 노드(Fig. 9). 3차로(좌 전용·직진·직진우) | — | D-ENV-02 |
| 4.2 파라미터 | Table 1 (위 §3 표) | 에피소드 길이 ≈ 3,000초 vs 수요 3,600초 모호 | D-EVAL-01 (b) |
| 4.3 데이터 (Table 2) | 아래 풀이 | **총 수요 혼입**, 좌회전 50% | D-EXP-05, D-EXP-01 |
| 4.4 비교 방법 | Webster(SL3 15·33·8·17초), LQF(15초마다, 순서 무시), Q-learning(25차원, "other settings are the same"), DQN 기본형(다중) | Webster 8초 < 최소 15초, LQF 상한 없음 | D-EXP-02 공정성 원칙 |
| 4.5.1 단일 결과 (Table 3·4, Fig. 10) | 세 조건 모두 DQN 1위. SL2에서 Webster 대비 통행시간 −46.4%, 속도 >100%. "converges within 90 episodes" | 단일 실행, 보상으로도 비교, 눈으로 수렴 판정, 학습 데이터로 평가(추정) | D-EVAL-01·02, D-PROB-07 |
| 4.5.2 다중 결과 (Table 5·6, Fig. 11) | DQN(ours) > DQN(base) 항상 2위. Q-table 행이 40,000 step에 2만 개 이상 → Q-learning 실패. 170 에피소드 후 수렴 | 범위 밖. "표 형식은 상태가 커지면 실패"는 DQN 동기 사례 (배경 절은 1차 출처로, D-PROB-08) | — |
| Table 7·실행 환경 | 학습 6시간/51 MB(단일), 25시간/500 MB(다중), Core M-5Y71·RAM 8 GB, Python 3.6·TensorFlow 1.0.0 | ✅ 실행 환경 공개 | D-PROB-09, D-EXP-03 계산 예산 |
| 4.6 Δt (Fig. 12) | SL1·단일 에이전트, 3~40초 10개 값, 230초 이하 [8, 27], 최솟값 15초, 운영 비용 논리, "influence under other sets of simulation is not studied" | 230초 근거 없음, 1회 실행 | D-EXP-04 |
| 데이터 공개 | "available upon request to the corresponding author" | 코드 비공개 | D-PROB-09 |
| 5 결론 | DQN이 Q-learning·LQF·Webster·DQN 기본형보다 모든 경우 우수, "The more complex the environment, the better". 향후: 실제 지도, 실데이터·현장 실험, 에이전트 협력 강화 | 단일 교차로 개선률이 복잡도와 단조롭지 않음(2.6 → 8.4 → 4.5%), 수요 혼입 | D-PROB-07 사례. 향후 연구는 범위 밖 |

Table 2 풀이 (경로별 veh/h, 우회전 경로 없음):

| 조건 | 직진 (S→N, N→S / W→E, E→W) | 좌회전 (N→E, S→W / E→S, W→N) | 총 유입 | 임계 유량비 합 Y (우리 계산) |
|---|---|---|---|---|
| SL1 균일 (0~3,600초) | 500 / 500 | 500 / 500 | 4,000 veh/h | ≈ 0.81 |
| SL2 방향 급변 | 남북 800 (0~1,800초) / 동서 800 (1,800~3,600초) | 남북 800 (0~1,800초) / 동서 800 (1,800~3,600초) | 반 시간마다 3,200 veh/h | 반 시간마다 ≈ 0.64 (활성 페이즈 2개) |
| SL3 불균일 (0~3,600초) | 500 / 250 | 500 / 250 | 3,000 veh/h | ≈ 0.60 |

※ Y 계산 가정: 직진은 직진·직진우 2차로, 포화교통류율 직진 2,000·좌 1,800 (RX-6). R15는 v/c를 제시하지 않음.

Table 3 핵심 값 (단일 교차로, 평균 통행시간 초 / 평균 속도 m/s):

| 조건 | DQN | Q-learning | LQF | Webster |
|---|---|---|---|---|
| SL1 | 222.51 / 2.29 | 228.42 / 2.26 | 230.66 / 2.24 | 240.96 / 1.84 |
| SL2 | 89.31 / 4.83 | 97.55 / 4.52 | 170.93 / 2.63 | 166.61 / 2.24 |
| SL3 | 113.57 / 3.51 | 118.98 / 3.37 | 154.85 / 2.43 | 163.89 / 2.33 |

**R15 종합 — 가져간 것 / 반면교사** (완독 2026-11-30):
- 가져간 것: 고정 순서 + {유지, 전환} 행동(D-MDP-01), 표준 DQN 교통 선례(D-ALG-01), Webster·LQF 정량 비교 선례(D-EXP-02), Δt 민감도 실험 형식(D-EXP-04), 실행 환경 공개(D-PROB-09), 불균형 분포 필요성(D-EXP-05), 단일 교차로 한계 인정(L1).
- 반면교사: 배경 오인용(D-PROB-08), 단일 교차로 네트워크 미공개·HP 모순(D-PROB-09), 시간 제한 종료 처리(IMPL), 경과 정보 없는 상태(D-MDP-02), 분포·수요 혼입(D-EXP-05), 제약 없는 LQF·최소 녹색 미달 Webster(D-EXP-02), 보상으로 방법 비교·눈 수렴 판정(D-EVAL-02), 단일 실행·학습 데이터 평가(D-EVAL-01), 결론 과장(D-PROB-07).

**인용 정확도 주의 (R15를 재인용하면 안 되는 곳)**

| 위치 | 문제 |
|---|---|
| ¶1 중국 통계 | 출처 없음 |
| ¶5·¶6-③의 [31] | 스마트그리드 동적 가격 논문(Lu et al., Applied Energy 2018) — 신호 제어 행동 공간 예시로 **오인용** |
| [28] | 우리 R16과 같은 논문인데 저자를 "H. Zhu"로 표기 (팀 목록은 "Z. Han") → R16 원문으로 확인 TODO |
| [43] Webster | "Proceedings of the TRB's Conference, 1958"로 표기 — 원출처는 Road Research Technical Paper No. 39 (RX-1 표기가 맞음) |
| [20] Wan & Hwang 2019 | Springer 챕터 — 보유 RX-18(IET 2018)과 다른 출판물 |
| ¶6-④ "사고 위험" | 인용 없음 → 쓰려면 R1·RX-6과 묶어서 |
| 내부 인용 ↔ 팀 번호 | [11] = R25, [22] = R4, [23] = R23, [28] = R16, [34] = R9, [39] = R10 |

#### R13. Deep reinforcement learning-based traffic signal control in multi-intersection environments: a comparative study of DQN variants (Prastiyanto et al., Scientific Reports 2026)

- **서지**: D. Prastiyanto, A. A. Manaf, M. A. Maulana, R. M. Nurhakim, D. A. Ilham, E. Apriaskar, *Scientific Reports* 16:35543 (2026), DOI 10.1038/s41598-026-64762-8. 접수 2026-04-25, 승인 2026-07-28. Universitas Negeri Semarang(인도네시아). 19쪽. 데이터·코드 Zenodo 공개(DOI 10.5281/zenodo.19739168).
- **성격**: **DQN 변형 4종(DQN, DDQN, Dueling DQN, Dueling DDQN) 비교 연구** — 우리와 가장 가까운 선행 연구. 단, 4개 교차로 네트워크(공유 정책, 협력 MARL 아님), 이종 차량·우선순위 가중치, 회전 정책 2개(Case 1, Case 2 = 직접 좌회전 허용)가 실험 축이고 **수요 수준은 축이 아님**(단일 수요로 보임).
- **우리와의 관계**: 연구 공백(D-PROB-04)을 좁히는 반례이자 동기("no single algorithm dominates"), D3QN 추가 여부의 근거, 평가 프로토콜(10회 반복)·베이스라인(LQF, Max Pressure)·공개 방식의 선례.
- **구성**: Introduction(관련 연구·공백 3개·기여 3개) → Methods(RL, 알고리즘 4종, Traffic light system, Traffic policy and safety assumptions, Implementation details — 상태·행동·보상·우선순위 가중치·차량 구성·Table 3 하이퍼파라미터, Adaptive baseline controllers, Statistical reporting) → Results and discussion(보상, 평균 대기시간 tveh, 평균 속도 vveh, 학습 시간, 오프라인·온라인 테스트, 차종별, 구급차 가중치 민감도) → Limitations and future work → Conclusion.
- **심사 보강 흔적**: 본문에 "the revised evaluation also includes", "under the fixed simulation setup used in this revision", "has been revised to avoid overclaiming" → 적응형 베이스라인, 반복 실행 통계 보고, 과장 방지 문구가 심사 중 추가된 것으로 보임 (§6-#17).

**Abstract** (2026-11-30)

| 문장 | 내용 (원문) | 검토 | 우리 활용 |
|---|---|---|---|
| 1 | FTSC는 비적응형이라 "cannot respond effectively to variations in vehicle types, traffic demand, and intersection policies" | 문제 정의, D-PROB-03과 같은 방향 | D-PROB-03 보조 |
| 2 | 공백: "comprehensive evaluations under multi-intersection environments with heterogeneous vehicles and different turning policies remain limited" | 공백 축 = 다중 교차로 + 이종 차량 + 회전 정책 (수요 수준 아님) | D-PROB-04 |
| 3 | DQN, DDQN, Dueling DQN, Dueling DDQN 4종을 4개 교차로 네트워크에서 평가 | 서론 기여 (1) "under identical multi-intersection conditions" → **DQN 변형 비교 자체는 이미 있음** | D-PROB-04 재정의, D3QN 질문 |
| 4 | 이종 차량, 우선순위 가중치, 회전 정책 2개, "the revised evaluation also includes" FTSC·LQF·Max Pressure | 적응형 베이스라인은 심사 중 추가 | D-EXP-02 |
| 5 | "generally outperform FTSC and remain competitive against adaptive baselines" | 적응형 베이스라인은 확실히 이기지 못함 — 정직한 표현 | D-EXP-02, D-PROB-07 |
| 6 | Case 2가 항상 더 좋지만 "combined effect of DRL-based control and a less restrictive traffic policy" | 혼입을 스스로 인정 | D-ALG-01, D-EXP-05 |
| 7 | 오프라인 Case 2에서 Dueling DQN이 구급차 대기 167.6 → 42.2초(−74.83%) | 10회 중 최고 모델 하나의 결과로 보임 | D-EVAL-01, D-PROB-06 |
| 8 | "strongly influenced by traffic policy design and environmental complexity" (결론 "no single algorithm dominates all metrics") | 조건에 따라 순위가 바뀐다는 선례 | D-PROB-05·06 |

**본문 일부 확인 (Abstract 검증용, 2026-11-30)**
- Table 2 "Number of vehicles in the 1st environment": 오토바이 2,064, 승용차 1,032, 버스 37, 트럭 37, 구급차·소방차·경찰차 각 5 (총 3,185대). 수요를 바꾼 실험은 보이지 않음 → Methods 정독 때 확정.
- Statistical reporting: 10회 반복, best·mean·std 보고, 테스트는 reward 기준 최고 모델 → D-EVAL-01.
- Adaptive baseline controllers: LQF·Max Pressure는 "the same traffic demand, vehicle composition, simulation duration, and turning-policy scenarios"에서 평가, 학습이 없어 보상·학습 시간 비교에서는 제외.
- Results 도입: FTSC 주기는 수동 튜닝으로 **30초** — 4페이즈 주기로는 매우 짧음, 페이즈 구성 확인 필요.
- Limitations: 실측 검지기 보정 없음, 감지 오류·통신 지연·**보행자**·자전거·돌발 상황 미모델링(D-ENV-04에 이미 반영), 공유 정책이라 협력 MARL 아님, 자유 좌회전은 상충 없음 가정, 가중치 민감도는 제한적.

**Introduction** (2026-11-30)

| ¶ | 내용 (원문 요지) | 인용 | 검토 | 우리 활용 |
|---|---|---|---|---|
| 1 | 혼잡이 안전·생산성·연료·배출·우울에 주는 영향 | [1]~[8] | ⚠️ 우울에 [8] 로봇 혼잡 예측 논문(오인용), [1] 연도·DOI 불일치 | 재인용 금지 (D-PROB-08) |
| 2 | 대안(차량 감축·혼잡 통행료·도로 건설)의 한계 → 신호 제어가 "the most effective and popular strategy" | [9]~[15] | 일반 서술 | — |
| 3 | 고정 신호(FT)는 "cannot adjust to fluctuating traffic flow" | [16]~[19] | 2차 출처 | D-PROB-03 보조 (1차는 R1·RX-6) |
| 4 | AI → ML → RL → 신경망 → DRL이 "preferred approach" | [20]~[29] | ⚠️ 신경망 효과에 [25] 음성 향상 논문(오인용). [27] = R25 | 재인용 금지 |
| 5 | DRL 3계열, "Value-based methods … popular … because they do not require policy functions … simpler and more efficient" | [30]~[35] | 이유 명시는 쓸 만함, 근거는 [33] 하나(미보유). ⚠️ [30]·[31] 이상 탐지·[34] 오인용. [35] = R10 | D-PROB-01 보조 |
| 6 | 이종 차량, DQN 선행 연구, "DDQN and Dueling DQN were introduced to address this issue [overestimate bias]", Gu [43]·Kang [44]·Wang [45]·Kumar [46], "the combination of DDQN with Dueling DQN … is commonly used" | [36]~[46] | ⚠️ **Dueling 목적 오서술**. [38] = R23, [41] = R11, [42] = R12, [44] = RX-11 | D-PROB-08, D-PROB-04, D3QN 질문 |
| 7 | 다중 교차로 연구, "value-based methods … primarily focused on single intersections such as [38,43,46]" | [37], [47]~[49] | 단일 교차로가 가치 기반 연구의 주류 | §1 범위·L1 |
| 8 | 회전 정책: 연속 회전 [50], 자유 우회전 [51], 좌회전 전용 차로 [37], 좌회전 에이전트 분리 [43] | [50], [51] | [51] 제목은 "Delay underestimation at free right-turn channelized intersections" — 인용 취지와 달라 보임(원문 미확인) | D-ENV-01 우회전 처리 |
| 9 | "Most studies tend to focus on discussing only one or two factors. By integrating these various factors…" | — | 요인 **통합** 접근 (우리는 **분리**) | D-PROB-05 위치 설정 |
| 10~11 | 목적·SUMO("authentic simulation environment"), 공백 3개((1) "predominantly evaluate individual DRL algorithms in isolation" (2) 이종 차량·우선순위 (3) 회전 정책), 기여 3개, "systematically compared using consistent experimental settings" | — | 공백 (1)은 R8 ¶4와 같은 주장, 인용 없음. "consistent settings"는 Methods에서 확인 | D-PROB-04, 서론 구성 |

- **인용 번호 대응**: [27] = R25, [35] = R10, [38] = R23, [41] = R11, [42] = R12, [44] = RX-11, [52] = RX-20, [55] = Lopez 2018 SUMO (§3.3, 번호 미부여).
- **Methods 일부 확인 (Introduction 검증용)**: "simulated for 2500 s by generating 3185 vehicles … generated gradually with random routes" → **단일 수요 확정**. 2×2 네트워크에 같은 정책을 공유(shared-policy), 상태는 교차로별 8개(4방향 × 우선순위 가중 차로 가중치·대기열 길이). Case 1 "every vehicle intending to make a turn … follow the traffic light phase" / Case 2 "make a left turn … directly without considering the traffic light phase", "assumes that direct left-turn movements are conflict-free".

**인용 정확도 주의 (R13을 재인용하면 안 되는 곳)**

| 위치 | 문제 |
|---|---|
| ¶1 [8] | 로봇 혼잡 예측 논문을 운전자 우울 근거로 인용 |
| ¶1 [1] | 연도 2009 표기, DOI는 2022 |
| ¶4 [25] | 음성 향상 CRNN 논문을 신호 제어 신경망 효과 근거로 인용 |
| ¶5 [30]·[31]·[34] | 다중 에이전트 가치 보정, 시계열 이상 탐지, 협력-경쟁 실험 논문을 RL 계열·Q값 정의 근거로 인용 |
| ¶6 [40]~[42] | Dueling DQN을 과대추정 해결용으로 서술 (R12와 다름) |
| ¶8 [51] | 지체 과소추정 논문을 "우회전 허용이 흐름 개선" 근거로 인용 (원문 미확인) |
| 공백 (1) | "predominantly … in isolation" — 인용 없음 |

**Methods** (2026-12-01, Table 1·3과 Fig. 3 그림 확대 포함)

| 절 | 내용 (원문) | 검토 | 우리 활용 |
|---|---|---|---|
| Reinforcement learning | Q 정의 식 (1), Q-table → 신경망 = DQN | 일반 서술, [52] = RX-20 | — |
| Algorithm — DQN | "In DQN, only Q̂ is used to select and evaluate the a′ⱼ" | **표준 DQN(R10)** 정의 — 우리 D-ALG-01 표와 같음 | D-ALG-01 선례 |
| Algorithm — DDQN | "Q is employed to select an a′ⱼ at s′ⱼ … while Q̂ is used to evaluate", 과대추정 감소 | R11과 같음 | D-ALG-01 |
| Algorithm — Dueling | V·A 분리, 평균 빼기(식 2·3, "unidentifiable"), "especially in situations where aₜ do not have a significant impact … when the action space is expanded" | **R12와 같음** — 서론 ¶6의 "과대추정 해결용"과 논문 안에서 모순 | D-ALG-01, D-PROB-06·08 |
| Algorithm — Dueling DDQN | 식 (4) | 2×2 요인 설계의 넷째 칸 | §4 D3QN 질문 |
| Algorithm — 학습 절차 | "If the experiences stored in D are sufficient or exceed the minibatch size (B), the agent initiates the learning process", Adam, MSE, c step마다 θ̂ ← θ | 재생 메모리 ≥ 배치면 바로 학습 | §2.6 HP |
| Algorithm — 종료 | "When doneⱼ is true, indicating that (the step) is the last step of the current episode … Yⱼ = rⱼ" | 에피소드는 2,500초 **시간 제한** → 시간 제한 끝을 진짜 종료로 처리한 **두 번째 사례**(R15에 이어) | §4 IMPL |
| Traffic light system | 2×2 네트워크, 방향별 3차로(Fig. 2), 4페이즈(Fig. 3), Case 1·2 | 아래 Fig. 3 해석 | D-ENV-01, D-MDP-01 |
| Traffic policy and safety assumptions | Case는 "traffic policy scenarios rather than as identical traffic conditions", Case 2는 직접 회전이 "conflict-free"라고 가정, 2,500초·3,185대·"random routes" | 회전 비율·v/c 통제 없음 | D-ENV-01, D-EXP-01 |
| Multi-intersection control setting | 네 교차로가 같은 정책 공유, 상태는 교차로별 | 범위 밖(단일 교차로) | — |
| State representation | 8개 = 4방향 × (w_lane 식 (5), queue_lane), "sampled at the end of each signal phase at the moment the active green light transitions to yellow", z-score(식 6, running µ·σ, target 동기화마다 갱신) | 현재 페이즈 없음, 직진·회전 구분 없음, 누적 대기시간은 차량 추적 필요 | D-MDP-02 |
| Action space | 20개 = 4 페이즈 × {10, 20, 30, 40, 50초}, 선택한 길이를 끝까지 실행 | 유형 ③(§3.6.1), 가변 결정 간격 × γ 0.99 | D-MDP-01, D-PROB-06 |
| Reward | r = −Σ차로 Σ차량 w_veh × t_veh, "The reward signal is also normalized using Eq. 6" | 절대형 단일 항, 보상 이동 정규화 | D-MDP-03 |
| Table 1 | 차종 7개의 가감속·길이·최고속도·우선순위 가중치(구급차 20, 소방 10, 버스·트럭 5, 경찰 3, 승용차 2, 오토바이 0.5 등) | 이종 차량 — 우리는 승용차 한 종류 | D-ENV-05 |
| Table 3 | 학습률 0.00001, γ 0.99, ε 1.0 → 0.01 (0.0001 per step), 재생 5,000, 배치 256, target "Every 1000 steps", 100 에피소드, "512 neurons, 4 layers" | **네 알고리즘 공유**. step 단위 없음 → ε ≈ 0.2에서 끝났을 가능성(우리 계산) | D-ALG-01, §2.6 |
| Adaptive baselines | LQF·Max Pressure, 같은 수요·차종·시간·회전 정책, "deterministic non-learning controllers" | 녹색 길이 규칙·최소/최대 녹색·황색 미기재 | D-EXP-02, D-EVAL-01 |
| Statistical reporting | 10회 반복, best·mean·std, reward 기준 최고 모델로 테스트 | 이미 기록(§6-#17) | D-EVAL-01 |

- **Fig. 3 해석 (그림 확대, 2026-12-01)**:
  - (b) Case 2: Phase 0 남 → 1 서 → 2 북 → 3 동 접근로. 각 페이즈에서 해당 접근로의 직진과 먼 쪽 회전이 녹색 → **접근로별 직·좌 동시신호**. 차량 화살표가 도로의 **왼쪽 절반**에서 출발하고, 네 모서리의 **가까운 쪽 회전이 모든 페이즈에서 녹색** → **좌측통행** 확정(저자 소속 인도네시아와 일치). 따라서 Case 2의 "direct left turn"은 한국의 **우회전 상시 허용**(D-ENV-01 ⓒ)에 해당.
  - (a) Case 1: Phase 0~3이 **모두 같은 그림**(남쪽 접근로) — 그림 오류로 보임. Case 1 본문 "every vehicle intending to make a turn … follow the traffic light phase"로 해석(가까운 쪽 회전도 신호 연동 = 우리 ⓐ).
- **Results 도입부에서 함께 확인**: FTSC "After manual tuning, a 30 s cycle length was selected for each case because it produced the shortest average waiting time (t_veh) and the highest average speed" / 테스트 "the best model from each DRL algorithm was tested using identical simulations" / online "the models continue to learn during evaluation".
- **본문에 없는 것 (재현성)**: 황색·전적색 길이, ε 감소의 step 단위, SUMO 버전·TraCI 사용 여부, 경로 생성 시드, 회전 비율, LQF·Max Pressure의 녹색 규칙 → 코드는 Zenodo에 있으나 본문만으로는 재현·해석 불가(D-PROB-09 세부 원칙).

**Results and discussion** (2026-12-01, Table 4~14·Fig. 4 확인)

| 절 | 내용 (원문·표) | 검토 | 우리 활용 |
|---|---|---|---|
| 도입 | 지표 = 보상, t_veh, v_veh, 학습 시간. FTSC "30 s cycle length"는 t_veh·v_veh가 가장 좋은 값으로 수동 튜닝 | 평가 지표로 튜닝 | D-EXP-02 |
| Reward (Table 4, Fig. 4) | 10회 학습, Best: Case 1 Dueling DQN −5,075 / Case 2 Dueling DQN −3,434. Average: Case 1 Dueling DDQN −6,084(Dueling DQN −6,222) / Case 2 Dueling DQN −3,876. Case 2가 약 35% 우세 | Table 4 값과 Fig. 4 축 범위 불일치(합산 단위 불명), 곡선은 최고 실행 하나, 약 40~50 에피소드에서 평탄 | D-PROB-09, D-EVAL-01·02, §2.6 |
| Waiting time (Table 5, Fig. 5) | Average: Case 1 191.19 / 194.27 / 189.61 / **186.32**(std 5.3~6.5), Case 2 **140.87** / 141.75 / 141.37 / 143.27(std 3.0~4.8). FTSC 233.05·182.66, LQF 197.81·162.70, MP 201.65·**147.17** | 변동계수 2.1~3.4% vs 변형 간 차이 0.3~4% | D-EVAL-01 검정력, D-EXP-02 |
| Speed (Table 6, Fig. 6) | Average 차이 ≤ 0.13 m/s, std 0.08~0.13 | 차이가 편차 수준 | D-EVAL-01 |
| Training time (Table 7) | 6,124~6,907초, Case 1 Dueling DQN·Case 2 DQN 최단, "reach its optimal condition" | 정의·하드웨어 불명, 차이 3~5% | D-EVAL-02, D-PROB-09 |
| Offline·online (Table 8) | "the best model from each DRL algorithm was tested using identical simulations". 오프라인 Case 2 DQN 144.67초 vs MP 147.17초. 온라인 Case 2 DDQN 132.24초 | 온라인 값은 최고 실행으로 보임 (Table 13 평균 148.92) | D-EVAL-01 선택 편향 |
| 차종별 (Table 9·10), 구급차 (Table 11) | 모든 차종에서 FTSC보다 우수, Case 2 Dueling DQN 구급차 42.2초(−74.83%), 가중치 낮추면 95.4초, "trends … rather than a definitive ranking" | 구급차 5대 — 표본 적음, 신중한 서술은 좋은 예 | D-PROB-07 (우리는 단일 차종) |
| Online 반복 (Table 12~14, Fig. 7~9) | 온라인 평균 t_veh Case 1 199.87~201.70(std 7.0~7.5), Case 2 147.89~149.52(std 5.1~6.8). "comparable performance … rather than as one method clearly dominating" | 변형 간 차이 ≪ 편차 | D-PROB-07 좋은 예 |
| 기여 정리 | 공백 4개, "performance observed during training does not necessarily generalize to deployment conditions" | 학습·평가 분리의 근거 | D-EVAL-01 |

- **2×2로 다시 읽기 (우리 계산, 다중 비교 보정 없음)**: Case 2 보상에서 Dueling 계열(−3,876·−4,001)이 비Dueling(−4,329·−4,272)보다 좋음(Welch t: Dueling DQN vs DQN 3.08, vs DDQN 2.88). Double 유무는 차이 없음(Dueling DQN vs Dueling DDQN 1.06). 교통 지표에서는 일관된 패턴 없음 → D-PROB-06, §4 D3QN.
- **측정 없는 메커니즘 주장**: "standard DQN tends to overestimate Q-values"(Q값 측정 없음), "the state space size in Case 2 is smaller"(상태 정의는 같은 8개) → D-PROB-07.
- **Table 8 판독 주의**: pdftotext 추출에서 일부 칸 순서가 섞임 — 본문에 숫자가 언급된 값만 인용.
- **R13 인용 중 확보 후보**: [66] Mao 2023 단일 교차로 DRL 비교(최우선), [62], [68], [61] → §4.

**Limitations and future work · Conclusion · back matter** (2026-12-01, 완독)

| 절 | 내용 (원문) | 검토 | 우리 활용 |
|---|---|---|---|
| Limitations ① | "not calibrated using real-world detector data" | 우리도 같음 | L9 |
| Limitations ② | "does not explicitly model sensing errors, communication delays, pedestrian movements, cyclists, or unexpected incidents" | 보행자는 A1·L2, 관측 오차는 우리도 같음 | L10 |
| Limitations ③ | 공유 정책 → "should not be interpreted as a fully cooperative multi-agent reinforcement learning system" | 단일 교차로라 해당 없음 | — |
| Limitations ④ | "the free left-turn scenario assumes conflict-free turning movements, so additional safety assessment would be required before real-world deployment" | 안전 미평가 | L11 |
| Limitations ⑤ | 가중치 분석은 "a limited sensitivity analysis rather than a complete robustness study" | 정직한 서술 | D-PROB-07 (민감도 실험 서술) |
| Future work | 실제 네트워크 검증, 불확실성·통신 제약, 협력형 다중 에이전트 | 수요 수준 없음 | §1 향후 연구, D-PROB-04 |
| Conclusion | "remain competitive against LQF and Max Pressure baselines under the evaluated simulation settings", "no single algorithm dominates all metrics", "Dueling DQN shows strong reward and ambulance-priority performance", "combined effect", "a priority-aware evaluation framework" | 범위 한정 표현은 좋은 예, 구급차 강조는 Results보다 강함 | D-PROB-07, §1 기여점 |
| Back matter | Data·Code availability(Zenodo), Author contributions, Funding, Competing interests, CC BY 4.0, 접수 2026-04-25·승인 2026-07-28 | 보고서 형식 선례 | D-PROB-09, LICENSES.md |

- **R13이 한계로 적지 않은 것**: 단일 수요, 학습 데이터·같은 시뮬레이션으로 평가, 최고 모델 선택·Best 열 순위, 통계 검정 없음, 약한 고정 신호(30초 주기), 공유 하이퍼파라미터, 좌측통행·직좌 동시신호 → D-PROB-07 "한계 점검표".

**R13에서 가져온 것 — 총정리** (2026-12-01)

| 영역 | 가져온 것 | 결정 |
|---|---|---|
| 문제 정의 | DQN 변형 비교 자체는 공백 아님 → 공백을 수요 수준·통제된 비교·다중 시드로 재정의, R13 단일 수요 확인 | D-PROB-04 |
| 문제 정의 | 각 변형의 목적은 원논문으로(서론의 Dueling 오서술), 인용 정확도 주의 목록 | D-PROB-08 |
| 문제 정의 | 단일 교차로 = 가치 기반 연구의 표준 환경 | §1 범위·L1 |
| 알고리즘 | 표준 DQN·DDQN·Dueling·D3QN 정의가 우리와 같음, 하이퍼파라미터 공유 선례(+ 대가 L12) | D-ALG-01 |
| 알고리즘 | D3QN은 최고라서가 아니라 2×2 요인 분석 때문에 넣을지 판단 | §4 |
| 환경 | 좌측통행 확인 → 회전 정책 Case 1·2 = 우회전 ⓐ·ⓒ, 회전 처리만으로 약 35% 차이 → 우회전 고정·명시 | D-ENV-01 |
| 환경 | 이종 차량의 부담(정규화) → 승용차 한 종류 | D-ENV-05 |
| MDP | 행동 = 페이즈 + 길이(유형 ③), 가변 결정 간격 × γ 문제, 직좌 동시 페이즈 | D-MDP-01 |
| MDP | 현재 페이즈 미포함(2/3편), 이동 통계 정규화(상태·보상) | D-MDP-02·03 |
| 평가 | 10회 반복 선례, 최고 모델 선택·학습 데이터 평가·같은 시뮬레이션 테스트 반면교사 → 검증 수요로 모델 선택, 모든 시드 보고 | D-EVAL-01 |
| 평가 | 변형 간 차이 ≈ 실행 간 편차 → 시드 수는 검정력으로 | D-EVAL-01 |
| 평가 | 최고 실행 곡선 반면교사 → 학습 곡선 평균 ± CI, 보상은 진단용 | D-EVAL-02 |
| 베이스라인 | 적응형 베이스라인 필수, Max Pressure가 가장 강함, FTSC 30초 반면교사 | D-EXP-02 |
| 서술 | 측정 없는 메커니즘 주장 반면교사, "comparable performance"·"combined effect"·"under the evaluated simulation settings" 좋은 예, 한계 점검표, 초록·결론 단서 | D-PROB-07 |
| 재현성 | 코드 공개(Zenodo) 좋은 예, 본문 누락(황색, step 단위, 버전, 시드) 반면교사 | D-PROB-09 |
| 문헌 | [66] Mao 2023 (최우선), [62], [68], [61], Gu 2020, Kumar 2024, Wang & Ni 2024 | §4 |


#### R1. Traffic Signal Timing Manual (FHWA-HOP-08-024, 2008) — 부분 읽기

- **성격**: 미국 연방도로청 신호 운영 매뉴얼(273쪽). 신호 운영 파라미터의 **1차 공학 기준**. 국내 설정에서는 RX-6을 우선하고 R1은 보조·국제 기준으로 쓴다.
- **§4.4 좌회전 순서**: "The most commonly used left-turn phase sequence is the 'lead-lead' sequence" — 장점: 운전자가 선행 화살표에 빨리 반응, 좌회전·직진 상충 최소화. 후행(lag-lag)의 단점: "drivers tend not to react as quickly to the green arrow indication", 좌회전 차로가 없거나 짧으면 대기 좌회전 차량이 직진 차로를 막음. → D-MDP-01 반론, D-ENV-01 설계 메모.
- **§5.3.1 최소 녹색**: 목적은 운전자 반응·기대("meet driver expectancy"), 경우에 따라 대기열 해소·보행자 횡단. Table 5-2(어떤 기준을 적용할지), Table 5-3(운전자 기대 기준: 직진 주간선 40 mph 이하 7~15초, 보조간선 4~10초, 좌회전 2~5초), 식 5-1(보행자 Gp = PW + PC), Table 5-4(대기열 해소 Gq = 3 + 2n). Lin 연구: 최소 녹색 4초 미만에서 지체 최소, 4→8초에서 약간 증가.
- **§5.3.1 최대 녹색**: 목적은 다른 이동류 지체 제한·주기 상한. Table 5-5 예시(직진 주간선 40~60초, 보조간선 30~50초, 좌회전 15~30초), Table 5-6 Gmax = V·C/(1200 n) + 1 (최소 15초), 또는 최소 지체 정주기 녹색 × 1.25~1.5. 저수요에서는 높게(평균의 최대 1.7배) 둬도 됨.
- **§5.3.2 황색·적색 정리**: MUTCD 황색 3~6초, 적색 정리 6초 이하, 실무 0.5~2.0초. 적색 정리는 "optional, and there is no consensus". 식 5-2 CP = [t + 1.47v / (2(a + 32.2g))] + [(W + Lv)/(1.47v)], t = 1.0초, a = 10 ft/s², Lv = 20 ft. Table 5-7(30 mph: 황색 3.2초, 적색 정리 폭 50 ft 1.6초·70 ft 2.0초).
- **§5.3.3 보행자**: MUTCD 보행 시작(walk) 최소 7초(4초까지 허용), 보행 정리 = 횡단거리 ÷ 보행속도(MUTCD 4.0 ft/s, 권장 3.5 ft/s).
- **§5.4 감응 파라미터**: recall, passage time(= unit extension; 검지기 설계·차두간격으로 정함, 차량 단위 연장), 최대 녹색에서 강제 종료. "Research has shown that the best form of isolated operation occurs when fully-actuated controllers are used." → D-EXP-02 감응 베이스라인 설정 근거.
- **확인 TODO**: D-PROB-03(고정·감응 신호 분류)의 1차 출처 문장 위치(§5.2 "Modes of Traffic Signal Operation").

#### RX-3. Deep Reinforcement Learning at the Edge of the Statistical Precipice (Agarwal et al., NeurIPS 2021, Outstanding Paper) — 완독 (2026-12-01)

- **성격**: 실행 수가 적은 DRL 비교에서 점추정만 보고하면 결론이 뒤집힌다는 것을 Atari 100k(알고리즘마다 100회 실행)로 보이고, 신뢰구간·성능 프로파일·IQM을 제안. 라이브러리 rliable.
- **우리가 쓰는 것** (사용자 결정 "꼭 필요한 것들만", §6-#24):

| RX-3 내용 (원문) | 우리 결정 |
|---|---|
| "3-10 runs are prevalent", percentile CI는 "good … for as few as N = 10 runs", "with 3 runs, bootstrap CIs underestimate" | 시드 10개 목표, 5개 미만 금지 (D-EVAL-01) |
| Remark: "we recommend using confidence intervals … and showing effect sizes", "avoid statistical significance tests (e.g., p-value < 0.05) because of their dichotomous nature" | 평균 ± 95% CI + 차이의 CI, p값 이분법 없음 (D-EVAL-01) |
| "average the scores received in their final training episodes"가 "typical and relatively safe", 학습 중 최댓값 보고는 "generally incomparable" | 최종 모델 결과를 주 표에 함께, 같은 프로토콜 (D-EVAL-01 (f)) |
| §5 "depending on the choice of metric, the ordering between algorithms changes" | 주 지표 사전 지정 (D-EVAL-02) |
| §6 "providing results for all runs", "fixed seeds might benefit certain algorithms more than others", 각주 3 "A run can be different from using a fixed random seed" | 시드별 점·원 결과 공개, 시드 사전 지정 (D-EVAL-01, D-PROB-09) |
| Fig. 10 오른쪽 학습량별 성능 곡선 + 95% CI 띠 | 학습 곡선 선례 (D-EVAL-02) |
| NeurIPS 체크리스트(오차 막대, 하이퍼파라미터와 "how they were chosen", 데이터 분할, 계산 자원, 라이선스) | D-PROB-09 |

- **쓰지 않는 것 (🔵)**: 층화 부트스트랩(여러 과제 통합용), 성능 프로파일(점수 분포 곡선), IQM, 최적성 격차, 개선 확률 — 우리 질문은 수요 수준별 비교라 과제 통합이 필요 없고, 통계가 연구 초점을 흐리지 않도록 최소한만 쓴다.

#### R26. Evaluating the Robustness of Reinforcement Learning based Adaptive Traffic Signal Control (Kwesiga et al., arXiv:2603.15283, 2026) — 완독 (2026-12-01)

- **성격**: PPO + 8페이즈 ring–barrier, 단일 교차로. 학습 수요의 다양성에 따른 강건성(학습하지 않은 O–D 패턴에서의 성능)을 평가하고 감응 신호(ASC)와 비교. 분산 비동기 학습 구조.
- **구성**: Introduction → Related Studies(RL TSC, 강건성) → Model Formulation(PPO, 상태·행동·보상) → Case Study(네트워크, 분산 학습, 실험 설계, ASC) → Results(학습 곡선, 학습 패턴 평가, 미학습 패턴 평가) → Conclusion → Data availability.

| 항목 | 내용 (원문) | 우리 활용 |
|---|---|---|
| 동기 | "Many studies train and test RL models under identical or narrowly defined traffic demand scenarios", ASC가 아닌 고정 신호 비교 비판 | D-PROB-04, D-EXP-02 |
| 상태 | 차로별 차량 수 + 녹색 중 페이즈 경과 녹색시간(CV·영상 검지, SPaT) | D-MDP-02 (경과 시간 첫 선례) |
| 행동 | 다음 페이즈 쌍 8개, invalid action masking, Δt는 링 상태로 가변 | D-MDP-01 반론, §4 IMPL |
| 보상 | −Σ 지체 / d_max(300초), SUMO time loss | D-MDP-03 |
| 네트워크 | 주도로 직2 + 좌, 부도로 직1 + 좌, 보호 좌회전, 우회전 생략, SUMO 기본 차량 모델 | D-ENV-01 (이미 기록), L9 |
| 수요 | O–D 패턴 A~F, v/c 0.5~1.05와 그 이유, SSIM으로 패턴 유사도 | D-EXP-01 |
| 학습·평가 | Model I(A) / Model II(A·B·C), D·E·F는 평가 전용. 학습 에피소드 3,600초, 수렴 ≈ 500 / 1,250, 5,000까지 학습 | D-EXP-01, §2.6 참고 |
| 평가 | 10회 반복 × 2시간, 워밍업 15분, 이동류별 지체 상자 그림 | D-EVAL-01·02 |
| 기준선 | Synchro 최적화 ASC, RL과 같은 최소 녹색·clearance | D-EXP-02 |
| 결과 | ASC 대비 지체 11~32% 감소, 단일 패턴 모델은 다른 패턴에서 저하, 다중 패턴 모델은 강건, 저교통량 이동류 손해 | D-EXP-01, D-EVAL-02 |

- **반면교사·주의**: 모델마다 **학습 1회**(10회는 평가 반복), 학습 곡선 하나, 패턴별 v/c 미보고, Table 2에 본문에서 정의하지 않은 **G·H 열**, 하이퍼파라미터는 "Several combinations … were evaluated during preliminary experiments"라고만 기술, 데이터·코드는 "upon reasonable request". 저자 소속 각주의 이메일 배치가 어긋나 보임(형식 오류).

#### RX-6. 경찰청 『2026 교통신호기 설치·운영 업무편람』 — 부분 읽기

- **성격**: 국내 신호 운영 기준 문서(206쪽). 우리 교차로가 국내 도시부를 가정하므로 **신호 운영 값의 1차 근거**.
- **54~56쪽 신호변환시간**: "황색시간은 최대 5초로 하며, 이를 넘는 나머지 시간은 1∼2초의 전적색시간". 공식(원문 이미지 확인) Y = t_b + v/(2a) + (w+l)/v − t_s (t_b 1.0초, a 5.0 m/s², l 5 m, t_s 1.5초). Table 1-1: 50 km/h에서 횡단거리 20·25 m → 적용 3초, 30·35 m → 4초. 횡단거리 = 진행현시 정지선 → 다음 현시 이동류와의 상충지점.
- **68~69쪽 교통감응제어**: 초기시간 + 단위연장 1회 = 최소녹색, 단위연장(최대허용차두간격 3.0~4.0초 기반), 최대녹색에서 강제 종료. 최대녹색 = "해당 현시의 최적녹색시간 값을 적용하거나, 해당 녹색시간의 약 1.5배". 교통수요가 많으면 개별 현시가 최대치까지 가서 정주기처럼 동작.
- **78쪽 포화교통류율**: 이상적 2,200 pcphgpl(포화차두 1.63초), 간편법 직진 2,000 / 좌회전 1,800 / 우회전 1,800 pcphgpl.
- **83~84쪽 좌회전 현시**: 선행·후행 좌회전, 동시·분리 좌회전. "좌회전 전용차로가 제공되는 경우에는 어떤 형태의 좌회전 방식을 적용하여도 무방", "양방향 좌회전 교통량이 비슷하며, 좌회전 전용차로가 제공되는 교차로의 경우 동시좌회전 신호방식을 채택하면 효과적", 후행 이중좌회전(Lag Dual Left) 정의.
- **88쪽 최소녹색**: 보행 고려 시 = 보행자 초기진입시간(4~7초) + 횡단거리 ÷ 1.0 m/s (교통약자 0.7 m/s). **보행 고려 불필요 시 = 주교통류(보통 직진) 15초, 비주교통류 5초.**
- **89~90쪽 주기·녹색 배분**: 최소주기 = 각 현시 최소녹색 + 황색의 합. 최적 주기는 Webster 공식(v/c 1.0 이하에만 적용; 최적의 0.75~1.5배는 지체에 큰 영향 없음). 녹색은 임계차로 소요현시율에 비례 배분, 최소녹색 미달 시 5초(주기 90초 이하)·10초(100초 이상)씩 늘려 재배분.

#### R17. Adaptive traffic signal control model for a single isolated intersection using deep reinforcement learning (Naeem, Abohashima, Eltawil & Gheith, Scientific Reports 16:37975, 2026) — 완독 (2026-12-01)

- **성격**: 단일 독립 교차로, **DQN 하나**로 보상함수 3개(대기시간·대기열·정규화 가중합)를 비교하고 Firefly 휴리스틱과 비교. "The current study does not propose a new DQN algorithm."
- **구성**: 서론(TSC 용어) → 문헌(퍼지·메타휴리스틱·RL, Table 1) → 방법(교차로·상태·행동·보상·DQN·SUMO) → 결과(벤치마크 2 + 보상 시험 3 + β 민감도) → 한계 → 결론.

| 항목 | 내용 (원문) | 우리 활용 |
|---|---|---|
| 교차로 | 8 이동류(직진·우회전 공용 + 좌회전), 4페이즈 | §3.6.10 (이미 기록) |
| 상태 | 80원소 0/1 점유 벡터(8 차로군 × 10칸) | D-MDP-02 상태 조사 |
| 행동 | 4페이즈 중 직접 선택, Δt 10/15/20/40초("scenario setting"), 황색 4초, 같은 페이즈면 황색 없음 | §3.6.1·§3.6.4 (이미 기록), L3 |
| 보상 | 대기시간 차분(0.1 m/s) / 대기열 차분 / 가중합 차분(Q_ref·W_ref 값 미공개) | D-MDP-03 단일 항 🟢, 정지 기준 0.1 m/s 🟢 |
| 수요 | 1,000·2,000대/5,400초(≈ 667·1,333대/시, 우리 계산), Weibull(형상 2), 직진 75 / 회전 25 % | D-EXP-01 (이미 기록) |
| 학습·평가 | 100 에피소드, 학습 시드 0~99, 테스트 시드 10,000, 단일 실행 | D-EVAL-01 |
| 결과 | 지표마다 이기는 보상이 다름, 합성 보상은 일관된 우위 없음, 고수요에서 순위 변화 | D-MDP-03, L15 |
| 한계 | 단일 교차로, 보행자 등 미포함, Δt·β 소수 값 → 향후 "multi-seed experiments" | D-ENV-04 (이미 기록), D-EVAL-01 |
| 공개 | 코드·SUMO 파일 Zenodo | D-PROB-09 |

- **반면교사·주의**: target network·ε 미기재, 단일 실행·테스트 하나, Q_ref·W_ref 값 미공개, β 세 값만 시험, 그림 대부분이 수치 없이 곡선(Fig. 19 β 민감도는 값 판독 불가). 문헌 Table 1은 2차 정리라 인용하지 않음.
- **2차 출처로 확보할 만한 것**: [53] Touhbi et al. 2017 "Adaptive Traffic Signal Control: Exploring Reward Definition for Reinforcement Learning"(Procedia Comput. Sci.) — 보상 정의 비교, [52] Genders & Razavi 2018 "Evaluating reinforcement learning state representations for adaptive traffic signal control"(Procedia Comput. Sci.) — 상태 표현 비교("found few differences in the performance between the different state representations", 검지기 자료로 충분 — R17의 요약).

### 3.5 논문 간 설계 요소 비교표

> 논문을 읽을 때마다 한 행씩 추가한다. "가장 많이 쓰이는" 상태·보상·시간 파라미터·하이퍼파라미터를 고르는 근거(D-MDP-02, D-MDP-03, D-MDP-01, D-ENV-03, HP 단계)로 사용한다. 값이 논문에 없으면 `—`, 불명확하면 `?`.

| ID | 시뮬레이터 / 인터페이스 | 교차로·차로 (좌회전) | 상태 | 행동 | 결정 간격 Δt | 황색 / 전적색 | 최소·최대 녹색 | 보상 | 수요 생성 (수준 구분) | 네트워크 | γ | 학습 규모 | 평가 지표 | 시드 반복 |
|----|------|------|------|------|------|------|------|------|------|------|------|------|------|------|
| R8 | SUMO + TraCI / Gym | 4갈래 단일, 직진·우회전만 (좌회전 없음) | 검지기 50m: 차량 수·점유율·평균 속도(0~10) × 4방향 + 현재 신호 = 13 | 연장 / 다음 페이즈 (순서 고정) | 1초 | 3초 / — | — / — | 6종 비교 (WCTMax 최우수) | 사인 함수 확률 생성, 단일 수준 / 평가는 randomTrips.py (수준 미기재) | Dense 512-256-64, ReLU, He | 0.9 | 100,000 step | 대기시간, 정지 차량 수(0.1 m/s), CO₂ / 평가 1000 step × 1회, 평활화 곡선, x축 = 황색 제외 step | 없음 (단일 실행) |
| R15 | SUMO / TraCI(상호작용·제어 모듈, Gym 미기재) | 단일 + 다중(4개), 유입로 3차로(좌회전 전용·직진·직진우회전) | 그림 4장: 차량 위치(0/1)·속도(m/s)·제어 교차로 신호(녹 1/적 0)·타 교차로 신호(다중 전용), 격자 = 차량 길이 × 차로 폭, **CAV 전체 관측 가정**, 경과 시간 없음 (Q-learning 베이스라인은 25차원 벡터) | 유지 / 다음 페이즈 (순서 고정 NSG→NSLG→EWG→EWLG) | 15초 (§4.6 민감도 3~40초) | 3초 / — | 실질 15초(결정 간격, 좌회전 포함) / 3라운드 연속 유지 시 강제 전환 (≈ 45초) | 차량별 연속 저속(< 2 m/s) 카운터 Wᵢ, rᵢ = c − c(Wᵢ/Wₘ)², c 0.15·Wₘ 60 (합산 방식·단위 미기재) | veh/h/경로: SL1 균일 500 · SL2 방향 급변 800(1800초 전후 교대) · SL3 불균일 500/250 (Table 2) → 총 4,000/3,200/3,000 veh/h (패턴·수요 혼입), 직진 50·좌 50·우 0 %, 3,600초 | CNN, Eval·Target 동일 (다중: 4×301×301 → 합성곱 4층·잔차·max pooling + FC 2층 → 출력 2) / **단일 교차로 구조 미공개** | 0.9 (실효 시계 ≈ 150초) | 40,000 step = 200 에피소드 × 200 반복. 재생 1,000, 배치 32, target C 200, 학습 전 관측 100, Adam·MSE, α "0.9"(?), ε 0.1(본문과 모순) — 참고값으로만 | 보상·평균 통행시간·평균 속도 (Table 3; 대기시간은 표에 없음) / 베이스라인 Webster·LQF·Q-learning(+DQN 기본형) / 수렴은 곡선 눈 판정 / 평가 = 학습 데이터(추정) | 없음 (단일 실행). 학습 6시간(노트북 CPU) |
| R13 ✅ | SUMO / TraCI 여부 미기재 | 2×2 네트워크(공유 정책), 방향별 3차로(Fig. 2), **좌측통행**(Fig. 3(b)), **접근로별 직·좌 동시 4페이즈**, 회전 정책 Case 1(가까운 쪽 회전도 신호 연동) / Case 2(가까운 쪽 회전 상시 허용) | 교차로별 8개: 4방향 × (w_lane = Σ 우선순위 × 누적 대기시간(정지선 200 m 내), 대기열 길이 m(최대 200 m)), 녹색→황색 전환 순간 관측, running z-score(target 동기화마다 갱신), **현재 페이즈 없음** | 페이즈 + 녹색 길이 동시 선택 20개 (4 × {10,20,30,40,50초}) | 가변 10~50초 (+ 황색) | 미기재 / 미기재 | 사실상 10초 / 50초 (행동 후보값) | r = −Σ차로 Σ차량 w_veh × t_veh (가중 누적 대기, 절대형), 보상도 z-score 정규화 | **단일 수요**: 2,500초 동안 3,185대(7차종, 오토바이 65%, Table 2), 임의 경로, 점진 생성. Case 2개 | 은닉 512 × 4층, Adam·MSE, 4종 공유 (DQN·DDQN·Dueling·Dueling DDQN 정의는 R10~R12와 같음) | 0.99 (가변 간격 → 실효 시계 ≈ 1,000~5,000초, 우리 계산) | 100 에피소드. lr 0.00001, ε 1.0→0.01 (0.0001/step, step 단위 미기재), 재생 5,000, 배치 256(재생 ≥ 배치면 학습 시작), target 1,000 step — 참고값 | 보상, 평균 대기시간 t_veh, 평균 속도 v_veh, 학습 시간, 차종별 대기, offline·online 테스트(online은 평가 중 계속 학습) / 베이스라인 FTSC("30 s cycle", 평가 지표로 수동 튜닝)·LQF·Max Pressure(녹색 규칙 미기재) / 테스트 = 학습과 같은 시뮬레이션 | **10회 반복**, best·mean·std 보고(검정 없음), 테스트는 최고 모델 하나, 베이스라인은 결정적(분산 없음). 실행 간 t_veh 변동계수 2.1~3.4%, 변형 간 차이 0.3~4%, 학습 곡선은 최고 실행 하나(약 40~50/100 에피소드에서 평탄) |
| R26 ✅ | SUMO / TraCI | 4갈래 단일, 주도로 직2 + 좌, 부도로 직1 + 좌, 보호 좌회전, 우회전 생략 | 차로별 차량 수 + 녹색 중 페이즈 경과 녹색시간 (CV·영상 검지, SPaT 가정) | 다음 페이즈 쌍 8개 선택(ring–barrier), 불가능 행동 마스킹 | 가변 (링 상태 기반 Δt = min(Δt_r1, Δt_r2)) | clearance 적용(값 미기재) / — | 최소 녹색 적용(값 미기재) / — | r = −Σ 지체 / d_max(300초), SUMO time loss | O–D 패턴 A~F, v/c 0.5~1.05(패턴별 값 미보고). 학습 A 또는 A·B·C, 평가 D·E·F | PPO, 은닉 64-128-256, lr 3e-4(actor)·1e-3(critic) | 0.99 | 5,000 에피소드(3,600초), 수렴 ≈ 500 / 1,250 | 이동류별 지체(상자 그림) / 기준선 Synchro 최적화 ASC(같은 최소 녹색·clearance) / 평가 2시간 × 10회, 워밍업 15분 | 모델마다 학습 1회, 평가 반복 10회 |
| R17 ✅ | SUMO 1.20.0 / TraCI | 4갈래 단일, 직진·우 공용 + 좌회전, 8 이동류 | 80원소 0/1 점유(8 차로군 × 10칸) | 4페이즈 직접 선택 | 10/15/20/40초(시나리오 설정) | 4초 / — | — / — | 대기시간 차분 · 대기열 차분 · 정규화 가중합 차분(비교) | 1,000·2,000대/5,400초, Weibull(형상 2), 직진 75 / 회전 25 % | MLP 5 × 400, target network 미기재 | 0.75 | 100 에피소드 × 5,400초, 에피소드 후 800회 갱신 | 평균·최대 대기시간, 평균·최대 대기열 / Firefly 휴리스틱·수리 모형 | 없음 (단일 실행, 테스트 시드 1개) |


### 3.6 주제별 문헌 조사 (Cross-paper surveys)

> 사용자의 질문에 답하기 위해 보유 PDF 전체를 주제별로 조사한 결과 (2026-11-30). 조사 방식: 보유 PDF 텍스트 검색 + 해당 단락 읽기 (조사 에이전트) → **핵심 인용은 원문에서 다시 확인**(✔ 표시). 쪽수는 PDF 쪽 기준이라 인쇄 쪽과 다를 수 있다. 개별 값은 각 결정 항목에 인용하고, 여기에는 집계와 출처를 남긴다. 논의 경과는 §6 참고.

#### 3.6.1 행동 설계 유형 (§6-#1·#2 → D-MDP-01)

| 유형 | 정의 | 사례 |
|---|---|---|
| ① 페이즈 직접 선택 (순서 없음) | 결정 시점마다 어느 페이즈든 선택 | R5 RESCO, R14, R17, R23, R24, R25, R26, RX-7, RX-8, RX-11, RX-18, RX-19 등 |
| ② 순서 고정 + 유지/전환 (**우리**) | 고정 순환에서 "유지" 또는 "다음으로" | R4 ✔, R6 ✔, R7 ✔, R8, R15 ✔, RX-12 |
| ③ 페이즈 + 지속시간 동시 선택 | (페이즈, 초)를 한 행동으로 | R13 ✔ (4 × {10,20,30,40,50초} = 20개, 가변 결정 간격 × γ 0.99 — Methods 확인 2026-12-01) |
| ④ 순서 고정 + 페이즈 시작 시 길이 선택 | 다음 녹색 길이를 후보 중 선택 | 직접 구현 사례 없음 (RX-16, R24가 문헌 분류에서 언급) |
| ⑤ 사이클 단위 조정 | 다음 사이클 한 페이즈 ±5초 | R16, RX-17(녹색 배분 ±Δs) |

- 순서 고정 비율: R15 인용 기준 1/7은 R15의 선택 표본. RX-8(FRAP)의 분류는 4 대 4 → "두 방식 모두 널리 쓰인다".
- 정정: R17은 처음에 ④로 분류했으나 실제로는 ①(지속시간은 에이전트가 아니라 실험 설정값).
- 정정 (2026-12-01, §6-#19): R13 Methods 분석 답변에서 R13 행동을 "새 유형 ⑤"라고 말했으나, 이 표에 이미 ③으로 분류되어 있었음 → 새 유형 아님. ④(순서 고정 + 길이 선택)의 직접 구현 사례는 여전히 없음.
- **페이즈 구성도 함께 볼 것** (2026-12-01): 행동 유형이 같아도 페이즈 구성(후행 이중좌회전 / 직·좌 동시 / 좌회전 없음)이 다르면 수치를 직접 비교할 수 없다. R13 = 직·좌 동시(접근로별), R8 = 좌회전 없음, R15·R7 = 우리와 같은 NSG→NSLG→EWG→EWLG.

#### 3.6.2 보상함수 (§6-#3 → D-MDP-03)

- 30편 분류: (a) 단일 항 17 / (b) 가중합만 5 (R4, R6, GESA, 사전신호, RX-14) / (c) 대안 비교만 5 (R8, RX-11, RX-9, RX-12, RX-13) / (b)+(c) 3 (R7, R17, RX-7). → **정정 (2026-12-02, §6-#31)**: GESA(RX-22)는 단일 성분 vs 4성분 보상을 비교하므로 **(b)+(c)**("easy to fall into the sub-optimum when only optimizing one specific component").
- 쓰인 양(중복 포함): 대기열·정지 13 · 지체 12 · 대기시간 11 · pressure 4 · 처리량 3 · 속도 3 · CO₂ 3 · 통행시간 2. 단일 항 17편: 지체 6 · 대기열 5 · 대기시간 3 · pressure 3. → **재집계 (2026-12-02)**: 단일 항 17편 엄격 집계 지체 5 · 대기열 5 · 대기시간 3 · pressure 3 · 기타 1(R23), 32편 전체 대기열 14 · 지체 12 · 대기시간 12 · pressure 6 (D-MDP-03).
- 형태: 차분형 8 (R6, R7, R16, R17, R22, R23, R25, RX-13) / 절대·구간 누적 21.
- 보상 선택 이유를 쓴 논문: RX-11 ✔(가중치 선택이 어려워 대부분 지표 하나만 씀), RX-19(가중합은 결과가 크게 달라질 수 있음, pressure 이론), R24(지체가 가장 효율적인 지표 — 비교 연구 인용, 공정성 위해 제곱), R22(VISSIM 지체 계산 방식 때문에 reward hacking), RX-9(대기열이 가중합보다 낫다는 선행 연구), RX-8(대기열 = 통행시간 최적화와 동등). / 보강 (2026-12-02, §6-#31): R24가 인용한 비교 연구는 Touhbi 2017 [26], RX-9의 대기열 우위 근거는 Zheng 2019 [24] — 둘 다 원문 미확보(2차 인용). 가중합 반대 근거 정리는 D-MDP-03.

#### 3.6.3 수요 수준과 방향 분포 (§6-#4 → D-EXP-01, D-EXP-05)

| 논문 | 수요 수준과 기준 | 방향·회전 | 수준 × 패턴 결합 |
|---|---|---|---|
| R22 ✔ | 포화 = 페이즈 용량, 과포화 1.1배, 비포화 0.7배 (포화교통류율 1,900 veh/h/차로, HCM) | 15분 간격 시간 변동 | 수요 3 × CAV 비율 5 × 제어 4 (방향과는 교차 안 함) |
| RX-7 ✔ | 균형 2000/2800/3600/4000 veh/h (v/c 0.37/0.54/0.80/0.95), 불균형 1800/2400 (v/c 0.34/0.47), Synchro 계산 | 방향 2:1, 직진 80 / 좌 10 / 우 10 % | 균형 4 + 불균형 2 (교차 안 함) |
| R26 ✔ | 모든 O–D 패턴을 v/c 0.5~1.05 안에 (양 끝의 이유 명시) | O–D 패턴 A~F | 수준은 고정, 분포만 변화 |
| RX-12 | 임계 유량비 합 약 0.6 / 0.8 | 동서가 더 많음 | 두 수준이 같은 불균형 분포 |
| R7 | 실측 첨두 4576 pcu/h, 민감도 2400/3600/4800 | 실측 회전 비율 | 비율 고정, 수준 변화 (추정) |
| RX-9 | 저 1500 / 고 4000 veh/h | 직진 75 / 회전 25 % | 수준 × 도착 분포(Weibull, Normal) |
| R17 | 에피소드당 1000 / 2000대 (5400초) | 직진 75 / 회전 25 % | 개별 시험 |
| RX-19 | 경량: 간선 600·이면 180 / 중량: 1400·420 veh/h/도로 | 간선:이면 약 3.3:1 | 수요 × 시간 패턴 **2×2** |
| R15 ✔ | 경로당 500 veh/h (SL2는 800) → 총 4,000 / 3,200 / 3,000 veh/h | 균일 / 방향 급변 / 불균일 500·250, 직진 50 / 좌 50 / 우 0 % | ~~패턴만 변화~~ → 패턴과 총 수요가 **함께** 바뀜 (혼입, Table 2 재확인 2026-11-30, §6-#16) |
| R16 | 차로당 1/10 veh/s | 한 방향 2배(러시아워) | 균형 vs 한 방향 2배 |
| R23 ✔ | 단일 수준 | 바쁜 도로 1/5 vs 한가한 도로 1/10 veh/s (직진) | — |
| RX-18 | 학습 N(800,100) pcu, 평가 800 / 북·서 2000·동·남 100 | 이동류 비율 고정 | 수준과 불균형이 **함께** 바뀜 (혼입) |
| R24 | 에피소드마다 진입로당 100~1000 veh/h 무작위 | 차로 연결 수 비례 무작위 | 도메인 무작위화 |

- 종합: 용량(v/c) 기준 정의가 가장 방어하기 좋음(R22, RX-7, R26, RX-12). 불균형은 2:1이 최다. **수준 × 균형/불균형 전체 교차 사례 없음.** 회전 비율의 이론적 근거를 댄 논문 없음. 분포를 바꿀 때 총 수요까지 함께 바뀐 혼입 사례: RX-18, R15.
- 보강 (2026-12-01, §6-#28): 불균형 2:1의 뜻이 논문마다 다름 — 도로 간(주도로 : 부도로, R15 SL3·R23) vs 한 도로 안 방향 간(R16 러시아워), RX-7은 불명확. 도로 간 정의면 총 veh/h를 같게 둘 때 Y도 같게 유지된다(우리 계산, D-EXP-05).
- 도착 과정: Poisson/Bernoulli(R4, R23, R24), Weibull(R7, R17, RX-9), inverse Weibull·Burr(R25), randomTrips(R8 평가).

#### 3.6.4 Δt와 신호 시간 값 (§6-#5 → D-MDP-01, D-ENV-03)

- **Δt 최빈값**: 10초 9편(R5, R18, R23, R24, RX-8, CenLight 실측, GESA, RX-16, RX-14) · 5초 4편(R4, R6, R7, R22) · 15초 3편(R15, RX-9, RX-10) · 1~3초 5편(R8, RX-18, RX-12, R25, CenLight 합성) · 20초 1편(RX-13).
- **Δt 근거**: 실험 — R15 ✔, RX-7 ✔, RX-8 ✔, RX-9, RX-10 / 선행 연구 인용 — R5("follow Ma and Wu"), RX-8([14] El-Tantawy 2013), RX-16, CenLight / **근거 없음** — R6, R8, R13, R14, R17("scenario setting"), R18(라이브러리 기본값), R22, R23, R24, R25, RX-13, GESA, RX-18, RX-11, RX-17("somewhat arbitrary").
- **황색**: 3초 16편 · 4초 4편(R16, R17, RX-7, RX-14) · 5초 3편 · 6초 1편 · 2초 1편. **전적색**: 2초 6편(R24, RX-8 "similar to real world", RX-10, RX-14 기준선, RX-11, RX-17) · 3초 1편(RX-18).
- **최소 녹색**: 10초(R7, R24), 9초(RX-12 보행자 공식), 20초(RX-11), 15초(RX-10 최소 행동 지속). **최대 녹색**: 50초(R7), 60초(R16), 고정 신호 + 10초(RX-12), 3라운드(R15).
- 황색을 Δt 안에 포함: R4, R5, R6 / 밖에 추가: R7, R8, R15, R17, R24 등 → **우리는 밖에 추가** (D-MDP-01 시간 구조).
- 최소 녹색·황색·전적색을 바꿔 가며 실험한 논문 **없음**.

#### 3.6.5 Δt 민감도 실험 절차 (§6-#7 → D-EXP-04)

| 논문 | 변화시킨 값 | 재학습 | 수요 | 반복 | 지표 | 선택 방식 |
|---|---|---|---|---|---|---|
| R15 ✔ §4.6 | Δt 3~40초 10개 | 미기재 | 1개(SL1) | 미기재 | 평균 통행시간 | 만족 범위 [8, 27] + 최소 15초 + 현실 제약 |
| RX-7 ✔ §5.1.2 | 3/5/10초 | **예** (같은 에피소드 수) | 1개 | 같은 시드 | 학습 곡선(수렴) | 3·5초가 더 빠르고 안정 |
| RX-9 §6.5.4 | 녹색 10/15/30초 | 예 | 1개(고수요) | 미기재 | 대기열 | 정성적 (15초가 기본값) |
| R17 | 10/15/20/40초 | 시나리오별 | 여러 | 학습 시드 0~99, 평가 1개 | 대기열·대기시간 | 선택 안 함 ("scenario setting") |
| RX-8 ✔ §5.4 | 10/15/20/25/30초 | 미기재 | 미기재 | 미기재 | 통행시간 | "not sensitive" → 인용으로 10초 |
| RX-10 §5.5.3 | 10~30초 5초 간격 | 예 (추정) | **5개 데이터셋** | 3회 평균 | 통행시간 | 선택 안 함 (기본 15초 유지) |
| R4 | 5~25초 | — | — | — | — | 데이터 없이 "minimal influence" |

- 공통 약점: 수요 1개, 시드 1개·미기재, 분산 보고 없음.

#### 3.6.6 최소 녹색 근거 유형과 Δt 단일/다중 근거 (§6-#6·#8 → D-ENV-03, D-MDP-01)

| 근거 유형 | 사례 | 강도 |
|---|---|---|
| 1차 기준서 | RX-14가 MUTCD 4I.06·R1을 인용 (고정 신호 기준선에만) / **우리: RX-6 88쪽, R1 Table 5-3** | 강함 |
| 보행자 횡단 공식 | RX-12 ✔ "minimum green time Gmin to guarantee the safety of pedestrians to cross" (10.5 m ÷ 1.2 m/s ≈ 9초, 1.2 m/s 출처 없음) | 중간 |
| 차량 출발 지연 | R15 (8초 미만 비현실적), Levin 2020(§3.3) | 정성적 |
| 선행 RL 논문 인용 | R7 10초 → 중국 학술지 RL 논문 [19], [22] (R7 안에서도 감응 기준선은 5초로 불일치) | 약함 |
| 근거 없음 | R24 10초, RX-11 20초(보행자 필요만 언급), RX-10 15초(선행 값 복사) | 약함 |

- Δt 하나 근거: R12 ✔·R13 ✔(행동 수 증가 시 Dueling 우위), R15 ✔, RX-8 ✔, RX-7, R24, R7, RX-13 ✔, RX-16, R16("too large change → unstable"). 여러 개 근거: R13(이유 없음), 서베이(세밀한 제어). 조건 의존: R15 ✔, R17, R26(링 상태로 동적 Δt), RX-18(1초 결정 + 동적 할인), RX-10.

#### 3.6.7 보행자 처리 (§6-#10 → D-ENV-04)

- 실증 RL 논문 32편: (1) 보행자 모델링 1편(RX-14) / (2) 간접 처리 2편(RX-12 최소 녹색 공식, RX-11 20초) / (3) 언급 없음 22편 / (4) 가정·한계·향후 연구로 명시 7편(R17 ✔, R13 ✔, R7 ✔, 사전신호, RX-8, R24, R6) → **29/32편이 보행자를 모델링하지 않음**.
- 명시적 "이유"를 쓴 논문은 거의 없음. R7 ✔은 §4.3 "Experimental Assumptions"에 넣음. 이유로 쓸 수 있는 문헌: RX-15 ✔ 17쪽(보행자 포함 시 상태·보상·제어 설계가 더 어려움), RX-15 ✔ 17쪽·RX-14(관행).

#### 3.6.8 베이스라인 사용 현황 (§6-#9 → D-EXP-02)

| 베이스라인 | 사용 논문 (지금까지) |
|---|---|
| Webster 고정 신호 | R15, RX-7, RX-11, RX-18 |
| 고정 신호 (일반) | R13(수동 조정 30초 주기), R5 |
| Max-pressure | R13, R5, RX-11, R24 |
| 감응 신호 | RX-7, R26, R7 |
| LQF | R15, R13 |
| SOTL | R24 |
| SCOOT·SCATS | 서론에서 한계 지적만(R15), 구현 사례 없음 |

#### 3.6.9 우회전 처리 (§6-#20 → D-ENV-01)

보유 문헌 전체를 "right turn / turn right / right-turn / free right / right on red"로 검색해 원문을 확인 (2026-12-01). 우측통행 기준으로 정리하고, 좌측통행인 R13은 가까운 쪽 회전을 우회전으로 환산.

| 처리 | 정의 | 사례 (원문) |
|---|---|---|
| ⓐ 신호 연동 | 우회전이 같은 접근로 직진 녹색에만 진행 | R17 "S1 is the signal that manages the flow of the vehicles from North (N) and will proceed straight or turn right" · RX-9 "right-turns are jointed to 'going-straight' movements" · R24 4페이즈 "protected turn left movements only, or through and turn right movements" · RX-17 "north–south straight/right-turn phase (Phase 1)" · R13 Case 1 → **4편 + R13 Case 1** |
| ⓑ 적색에도 정지·양보 후 진행 | 적색이면 멈추거나 양보한 뒤 상충이 없을 때 진행 | **RX-6 15~16쪽 (국내 기준)** · RX-8 "right turn traffic can pass regardless of the signal, but it needs to yield on a red light" ("Follow the traffic rules in most countries") · RX-24 SUMO `traffic_light_right_on_red` ("after stopping once") → **논문 1편 + 기준·시뮬레이터** |
| ⓒ 상시 허용 (신호 무관) | 신호와 관계없이 우회전, 상충 시 양보 | RX-11 "right turn is not restricted" · RX-16 "Right turns are always permitted" / "a right turn does not require a signal because it is always permitted at an intersection" · RX-22 "four right movements that are free (since right lanes do not conflict with other lanes)" · RX-23 "on the right turn lane, vehicles are allowed to turn right by default" · RX-19 "Vehicles can always turn right when there is no conflicting traffic" · R7 "right-turning vehicles are allowed to turn right under safe conditions" (실측 교차로도 "not controlled by the traffic [signal]") · R13 Case 2 → **6편 + R13 Case 2** |
| 우회전 없음 | 네트워크·경로에서 제외 | R26 "Right turn movements are omitted from the network without loss of generality" · R15 (경로 8개 중 우회전 0) → **2편** |
| 신호 처리 미기재 | 우회전 차로·교통량은 있으나 신호와의 관계를 안 씀 | R8, R16, R25, R23, R14, R6, RX-7(우회전 10%), RX-12, RX-13(HCM 차로군 예시만) → **9편** |

- 기준서: RX-6 15~16쪽(신호 의미 — 적색 시 정지 후 우회전), 30쪽(우회전 삼색등은 우회전 전용차로에만), 79쪽(공용 차로는 직진 + 우회전을 한 이동류로 계산), 110쪽(우회전의 상충 대상 = 대향 좌회전·주도로 직진) / R1 4-4쪽("The right-turn movements are not typically assigned to separate phases … shares phase 4"), 3-16쪽(HCM의 적색 우회전 처리 한계).
- **적색 우회전의 판단 기준**은 D-ENV-01 "세부 — 적색 우회전의 '방해하지 않고' 기준" 참고 (2026-12-01).
- **관찰**: ⓒ 6편은 모두 중국 교차로·데이터를 사용 → 논문들은 대체로 **자기 지역 규칙**을 따른 것으로 보임(우리 해석 — 각 논문이 규칙 출처를 밝히지는 않음, 중국 규칙 원문 미확인). 이유를 쓴 논문은 RX-8·RX-22·RX-16·R26 넷뿐이고, **절반 가까이(9편)는 처리 방식을 아예 적지 않음** → D-PROB-09 기재 항목에 추가.


#### 3.6.10 접근로 차로 구성 (§6-#21 → D-ENV-01)

보유 문헌에서 "lane"과 좌·직·우 표현이 함께 나오는 문장을 모두 확인 (2026-12-01). 접근로당 유입 차로 기준.

| 구성 | 논문 (원문 요지) |
|---|---|
| A. 좌 전용 + 직·우 공용 (2차로, 이전 우리 결정) | RX-7 ("two lanes each. The right lane is designated for through traffic, and the left lane is reserved for left turns", 우회전 10%) · 참고: R17은 "8 movement-based lane groups"(직·우 + 좌)로 차로 단위 서술 없음, R26 부도로는 직진 1 + 좌 1(우회전 없음) |
| B. 좌 전용 + 직진 + 직·우 공용 (3차로) | R15 ("a left-only lane, a straight-only lane, and a straight-right lane", 우리와 같은 페이즈 순서) · R16 ("The right-most lane allows right-turn and through traffic, the middle lane only allows through traffic, and the left inner lane allows only left-turn traffic") · RX-12 ("one right-turn and through lane, one through lane, and one left-turn lane") · R24 시나리오 (b) (3차로, 하나는 보호 좌회전) |
| **C. 좌 전용 + 직진 전용 + 우 전용 (3차로, 채택)** | RX-11 (12차로, "right-turn, straight-going, and left-turn lanes") · RX-22 ("three lanes (right, through, and left) within each approach") · RX-19 ("twelve incoming lanes") · RX-23 ("A typical configuration includes designated lanes for left-turn, through, and right-turn movements") · RX-10 ("each road having three lanes") |
| 4차로 이상 | R23·R25 (좌 + 직 2 + 직·우) · R14 (좌 + 직 2 + 우) · RX-9 (좌 + 직·우 3) · RX-17 (직 2 + 좌 + 우) · R24 시나리오 (c) |
| 기타·미기재 | RX-16 (좌·직 공용 + 직), RX-18 ("two lanes plus one left turn bay"), R13 (3차로, 용도 Fig. 2 미확인), R7 (3차로로 보임, 용도 미확인), R8·R6·R4·R22·R5 (미기재·실도로) |

- 기준서: RX-6 79쪽(이동류별 전용차로 권장, 우회전 전용차로면 우회전은 계산 제외), 83쪽(좌회전 공용 차로면 직좌 동시·비보호만), 30쪽(공용 차로의 우회전 대기 차량이 다른 차량 진행 방해), 77쪽(기하구조 조사 항목 — 차로수, 공용차로 여부, 좌·우회전 차로 길이) / R1 4-9쪽 §4.3.2(보호 좌회전에는 좌회전 전용 차로), 3-3쪽(공용 차로의 우회 불가).
- **관찰**: 유입 3차로가 가장 흔하다(B 4편, C 5편). 이전 2차로 구성(A)은 RX-7 하나. C는 CityFlow 계열 표준 교차로(RX-19, RX-22, RX-10)와 RX-11에서 쓰였고, 국내 기준(RX-6 79쪽)의 권장 형태와 일치한다.

#### 3.6.11 우회전 이동류를 상태·보상·평가에서 다루는 방식 (§6-#21 → D-MDP-02, D-MDP-03, D-EVAL-02)

| 요소 | 우회전 제외 | 우회전 포함 | 우리 |
|---|---|---|---|
| 상태 | RX-8 (FRAP, 8개 제어 이동류만, "right-turn not included"), RX-22 (GESA, "no need to control the right-turn behaviors") | RX-11 (12차로 전부), RX-19 (유입 12차로), R18 (모든 차로) | 제외 권장 🟡 |
| 보상 | RX-8 ("the average queue length of each traffic movement") | RX-11 (전체 차량 CO₂), RX-19 (압력, 목표는 전체 차량 통행시간) | 상태와 같은 범위 권장 🟡 |
| 평가 | — | R18·RX-19 ("average travel time of all vehicles"), RX-11 (평균 통행시간·지체·속도), R1 3-14쪽 (이동류별 + 교통량 가중 교차로 평균) | **전체 차량 + 이동류별 분해** 🟢 |

- 우회전을 신호와 무관하게(또는 양보 후) 처리한 논문끼리도 상태·보상 처리가 갈린다. 평가를 우회전 제외로 한 논문은 찾지 못함.
- 우회전 비율 선례(D-EXP-01): RX-12 약 7~8%, RX-7 10%, R7 약 21%(실측), RX-11 약 32%, R17·RX-9 회전 합계 25% (비율 계산은 우리 계산).

#### 3.6.12 에피소드 길이와 워밍업 (§6-#25 → D-EVAL-01)

| 논문 | 에피소드(학습) | 평가 | 워밍업 |
|---|---|---|---|
| R26 ✔ | 3,600초 | 2시간 × 10회 반복 | **15분** 제외, 105분 측정 |
| RX-9 ✔ | 3,800초(교통 3,600초) | — | — |
| RX-22 ✔ | 3,600초 | — | — |
| R15 ✔ | 수요 3,600초(T = 200 × 15초, 모호) | 학습 데이터 | — |
| R13 ✔ | 2,500초 | 같은 시뮬레이션 | — |
| R17 ✔ | 5,400초(1.5시간) | 1,000·2,000대/에피소드 | — |
| R23 ✔ | 1.5시간 | — | — |
| R7 ✔ | 2시간 | — | — |
| RX-11 ✔ | 학습 21,600초 | 테스트 10,800초 | — |
| R14 ✔ | 1,200초 | — | — |
| RX-18 ✔ | 600초 | — | — |
| RX-12 ✔ | 1,500초 | — | **300초** |
| RX-13 ✔ | 4,000초 | — | **400초** |
| RX-17 ✔ | 16,200초 | — | **1,800초**, 그동안 신호 고정 |
| RX-14 ✔ | 600 step | 10회 | **100~250 step**(무작위), 고정 신호 |

- 기준서: R1 6-37쪽 분석 기간 "15 minutes or one hour", RX-6 76쪽 교통량 조사 15분·1시간 단위.
- 관찰: 3,600초가 가장 흔하지만 **길이를 정한 이유를 쓴 논문은 없음**(R14 "to ensure that the model was explored sufficiently" 정도). 워밍업을 둔 논문은 5편, 길이 근거도 없음 → 우리는 기준서 분석 단위(1시간)와 "모든 제어기 같은 초기 상태"를 이유로 쓴다.
- 보강 (2026-12-01, §6-#27): 1시간을 쓰는 이유는 기준서에서 가져온다 — 수요 단위가 시간당 교통량(R1 3-12쪽), 15분은 첨두 보정용(R1 3-12쪽, PHF 1.00 예제 3-13쪽), 고정 신호의 시간대별 운영(RX-6 66쪽). 자세한 내용은 D-EVAL-01.

#### 3.6.13 수요 생성 방식과 에피소드 끝 처리 (§6-#26 → D-EXP-01, D-EVAL-01)

| 항목 | 방식 | 논문 (원문 확인 ✔) |
|---|---|---|
| 도착 과정 | 포아송(또는 근사) | R25 ✔(다수 연구가 포아송 가정), R24 ✔, R23 ✔(Bernoulli ≈ Poisson), R4 ✔, GeneraLight ✔(합성) |
| | 실측 기반 분포 | R25 ✔(Burr·Inverse Weibull), R7 ✔(Weibull), RX-9 ✔(Weibull·Normal) |
| | 확률 함수·사인 | R8 ✔(사인 함수 확률), RX-11 ✔(구간별 확률) |
| 에피소드마다 바뀌는 것 | 발생만 무작위(평균 고정) | R26 ✔, R23 ✔ |
| | 비율도 무작위 | RX-18 ✔(네 방향 비율 무작위, 합 일정), R24 ✔(접근로마다 100~1,000대/시) |
| | 수요 크기 무작위 | RX-14 ✔(1×~2.25×) |
| 에피소드 안 시간 변동 | 있음 | R22 ✔(15분 간격), R8 ✔, RX-11 ✔, R15 ✔(1,800초 전후 방향 급변) |
| 에피소드 끝 남은 차량 | 텔레포트 벌점 | RX-9 ✔ |
| | 처리 방식 미기재 | 나머지 대부분 |

- 기준: R1 용어 "Unmet demand", 분석 기간 15분·1시간(6-37쪽) / SUMO 문서 tripinfo는 도착 차량만, 텔레포트 기본 300초(RX-24).
- 관찰: **에피소드 끝에 남은 차량을 어떻게 처리했는지 쓴 논문은 거의 없음** → 우리는 처리 방식을 명시한다(D-PROB-09).

#### 3.6.14 회전 비율 (§6-#27 → D-EXP-01)

| 방식 | 논문 (원문 확인 ✔) | 직진 / 좌 / 우 (%) | 정한 이유 |
|---|---|---|---|
| 실측 자료 | R7 ✔ (중국 실제 교차로, Table 3) | ≈ 59 / 20 / 21 (우리 합산) | 실측값 |
| | RX-12 ✔ (Table 2) | ≈ 60 / 32~33 / 7~8 (우리 계산) | 출처 미기재 |
| | R26 ✔ (O–D 패턴) | 좌회전 주도로 ≈ 11, 부도로 ≈ 49, 평균 ≈ 20 (그림으로 우리 계산) | 패턴 설계 |
| 임의 설정 | RX-7 ✔ (2현시 실험) | 80 / 10 / 10 | 없음 |
| | RX-7 ✔ (4현시 실험) | **50 / 40 / 10** | "to address increased left-turn demand … allowed for more precise left-turn control" |
| | RX-9 ✔, R17 ✔ | 직진 75 / 회전 25 | 없음 |
| | R15 ✔ | 50 / 50 / 0 | 없음 (특이 사례) |
| | RX-11 ✔ | ≈ 39 / 29 / 32 (발생 확률로 우리 계산) | 없음 |

- 기준: RX-6 29쪽 비보호좌회전 기준(좌회전 90대/h 미만, 대향 직진 × 좌회전 직진 차로당 50,000 이하) — 보호 좌회전 설계가 정당화되는 좌회전 범위를 준다.
- 관찰: **비율을 이론적 근거로 정한 논문은 없음**. 다만 RX-7은 보호 좌회전 4현시를 실험할 때 좌회전 비율을 올림 → 좌회전 비율은 현시 설계와 맞아야 한다는 실무적 판단. 우리는 이를 RX-6 기준으로 정량화해 좌회전 20 %를 정함.
---

## 4. 열린 질문 (Open Questions)

> 논문을 읽을 때마다 아래 항목 중 근거가 나오면 해당 결정에 바로 보충하고 체크한다.

**읽기 계획** (2026-12-01, §6-#23 — 사용자: "꼭 필요한 논문들 몇개 더 읽어보고 나머지는 필요할때마다 논문들에서 확보하면서 빈 논리를 채워나갈거야")
- 정독 (각 논문이 닫을 열린 결정 기준으로 선정):
  - [x] ~~**RX-3** Agarwal et al. 2021 (통계적 평가)~~ (2026-12-01 완독, §6-#24) → D-EVAL-01 시드 수·신뢰구간·집계·비교 방식, 모델 선택 근거
  - [x] ~~**R26** Kwesiga et al. 2026 (강건성)~~ (2026-12-01 완독, §6-#25) → D-EXP-01 수요 수준(v/c) 정의와 그 이유, 학습/검증/테스트 수요 설계, 저수요 최소 녹색 지배
  - [x] ~~**R17** Naeem et al. 2026 (단일 독립 교차로 DQN) → D-MDP-03 보상 선택(대기열·대기시간·합성 보상을 수요 수준별 비교), D-PROB-04 공백 확인~~ (2026-12-01 완독, §6-#30) → 보상 단일 항 🟢, 정지 기준 0.1 m/s 🟢, 대기시간·지체 계열 🟡, 공백 유지 확인
  - [ ] **RX-7** Elharoun et al. 2025 → D-EXP-01 v/c 수요 수준 계산(Synchro), D-EXP-04 Δt 3/5/10초, D-EXP-05 2:1 불균형, L11 안전 지표(TTC)
  - [ ] **[66] Mao, Li & Li 2023 확보 후 정독** → D-PROB-04 공백을 🟢로 바꾸는 결정적 확인
- 필요한 절만:
  - [ ] **R11** — 과대추정 측정 방법, target network 서술 위치 (D-EVAL-02, D-ALG-01)
  - [ ] **R10** — Methods 하이퍼파라미터 표 (§2.6 기준값)
  - [ ] **R5** — Max Pressure 등 베이스라인 구현·평가 관행 (D-EXP-02)
- 논문 정독 대신 **일괄 조사**(§3.6.2 보상 조사처럼 보유 논문 전체에서 정의만 추출): D-MDP-02 상태 변수
- 나머지 논문은 열린 결정에 근거가 필요할 때 해당 부분만 찾아 읽는다.

**문제 정의**
- [ ] 연구 질문(RQ)을 어떻게 정의할 것인가?
- [ ] 연구 공백(D-PROB-04) 검증: R13, R17 등에서 "수요 수준별 DQN 변형 비교"가 이미 수행되었는가? → **진행 (2026-11-30)**: R13은 DQN 변형 4종 비교이나 수요 수준은 축이 아님(단일 수요로 보임). 공백을 ①수요 수준 ②단일 교차로 통제된 비교 ③다중 시드로 재정의 (D-PROB-04). R13 본문 정독·R17 확인 후 확정 — **R17 (2026-12-01)**: DQN 하나·보상 비교 연구, 변형 비교 없음 → 공백 유지. 남은 확인 [66] Mao 2023
- [ ] 가설 D-PROB-06 검증: 수요 수준별 Dueling DQN 성능을 보고한 연구가 있는가? 반대 방향 가설(고수요에서 Double DQN 우위)도 검토
- [ ] 비교 알고리즘을 3종으로 유지할 것인가, D3QN(Double + Dueling)을 추가해 4종으로 할 것인가? (R8은 D3QN이 최우수, 단 target network 혼입 정황 — D-ALG-01. 추가 시 D-EXP-03은 4 × 3 = 12조합) — ※ R8 §V S2의 "D3QN은 큰 진전(major advance)" 주장은 근거가 약함: D3QN vs Double 차이가 대기시간 26.33 vs 27.75초, CO₂ 약 0.3%로 작고 시드 반복이 없음. 큰 차이는 target network 유무 그룹 사이 → R8은 D3QN 추가의 근거로 약하다. 다른 논문(R13 등) 확인 후 결정 — **R13 (2026-11-30)**: Dueling DDQN 포함 4종 비교, 결론 "no single algorithm dominates all metrics" → R13 Results에서 Dueling DDQN이 다른 3종보다 일관되게 나았는지 확인 후 판단 — **2×2 요인 설계 논리 (2026-11-30, §6-#18)**: DQN·Double·Dueling·D3QN은 **Double 적용 여부(타깃 계산) × Dueling 적용 여부(네트워크 구조)**의 2×2 → D3QN을 넣으면 두 요소의 **상호작용**까지 분석 가능(D-EXP-03 전체 조합 철학과 일관). R13 "the combination of DDQN with Dueling DQN … is commonly used in several studies" [45, 46], R8도 사용. 비용: 실행 수 약 +33% (D-EXP-03 계산 예산) — **R13 Results (2026-12-01, §6-#22)**: Dueling DDQN은 일부 지표(Case 1 평균 보상·대기·속도, 온라인 보상)에서만 1위, R13 결론도 "no single algorithm dominating all online metrics" → **"D3QN이 가장 좋아서 넣는다"는 근거는 없음**. 반면 R13 데이터를 Double × Dueling 2×2로 다시 읽으면(우리 계산) Case 2 보상에서 **Dueling 효과만** 보이고 Double 효과는 없음 → 이런 **요인 분리 분석이 D3QN을 넣는 이유**가 된다. 최종 판단은 계산 예산 시험 실행 후
- [x] ~~R1 FHWA 매뉴얼 PDF 확보~~ (2026-11-30, 사용자) — 국내 편람 RX-6도 확보
- [ ] 근거 자료 확보: R2·R3 통계 수치·URL·접속일
- [ ] D-PROB-01: "왜 이 세 변형인가"의 근거 (R13 등)

**환경 (ENV)**
- [x] ~~D-ENV-01 근거 보충~~ → R15 ¶6-③, RX-6 83쪽, 선례 RX-7·R26·R24·R15 (2026-11-30)
- [ ] 기하구조 설계: 좌회전 차로 길이(고수요 대기열보다 충분히), 교차로 횡단거리 W 계산 → 황색 3초·전적색 2초 공식 확인 (D-ENV-01, D-ENV-03)
- [ ] D-ENV-02: Gym(Gymnasium) 인터페이스를 쓸 것인가? R5·R18·R21 등의 사용 사례 확인. SUMO 원출처(Lopez 2018) RX 번호 부여
- [x] ~~**D-ENV-01 우회전 처리**~~ → **ⓑ 적색 시 일시정지 후 허용** 🟢 (RX-6 15~16·30쪽, SUMO `traffic_light_right_on_red`, §3.6.9 조사, R13 좌측통행 Fig. 3(b)로 확인, 2026-12-01)
- [ ] SUMO 교차로 모델 파라미터(`jmStopSignWait`, `jmTimegapMinor`, `jmCrossingGap`, `impatience` 등)의 이름·기본값을 문서 원문에서 재확인하고 사용할 값을 정함 (D-ENV-01, 2026-12-01)
- [ ] 우회전 녹색 시 SUMO 상태 문자(`G`/`g`) — 생성된 신호 프로그램(tlLogic)에서 확인 (문서에 없음, 2026-12-01)
- [ ] 페이즈별 적색 우회전 상충표(D-ENV-01)가 SUMO 계산과 일치하는지 시험 실행으로 확인 (2026-12-01)
- [ ] RX-25 현행 도로교통법·시행규칙 신호표 원문(법제처)과 경찰청 우회전 안내 확인 (2026-12-01)
- [ ] 기하구조: 유출 차로 수, 우회전 차로 길이(직진 차로를 막지 않도록, A2) (D-ENV-01, 2026-12-01) — **보강 2026-12-01 (다른 세션 검토)**: 우회전 차량은 진출 도로에서 교차 방향 직진·대향 좌회전 차량과 **합류**하므로 상충이 생긴다(RX-6 110쪽 "대향차로의 좌회전, 주도로의 직진 등과 같이 우회전하는 차량과 상충이 우려되는 경우") → **진출 도로 차로 구성**(우회전용 진출 차로를 따로 둘지)을 기하구조 설계 때 결정
- [ ] SUMO 적색 우회전 동작 확인: 시험 실행에서 정지 후 진행 여부, 상태 문자 `s` 생성, `jmStopSignWait` 값(기본 1 step)이 우리 step 길이에서 적절한지 (D-ENV-01, 2026-12-01)
- [x] ~~차종 구성~~ → **승용차 한 종류** 🟢 (D-ENV-05, 사용자 결정 2026-12-01)
- [ ] D-ENV-05 SUMO 차량 파라미터: 기본 승용차 vType(길이·가감속·최고속도·추종 모델)을 쓸지, 보정할지 (2026-12-01)
- [x] ~~D-ENV-03 값과 근거~~ → 최소 녹색 직진 15초·좌회전 5초, 황색 3초, 전적색 2초 🟢 (2026-11-30)
- [ ] D-ENV-03 최대 녹색: Webster 녹색 × 1.5를 **어떤 수요로** 계산할지 (v/c ≤ 1.0 필요) ↔ 수요 수준 정의와 함께

**MDP**
- [x] ~~D-MDP-01 페이즈 방향 배정~~ → 남북 직진 → 남북 좌회전 → 동서 직진 → 동서 좌회전 (후행 이중좌회전, RX-6 83~84쪽) 🟢 (2026-11-30)
- [x] ~~D-MDP-01 시간 파라미터 구조~~ → ①③ = 최소 녹색(D-ENV-03), ② = Δt 하나(민감도 실험으로 선정), 상한 = 최대 녹색 🟢 (2026-11-30)
- [x] D-EXP-04 Δt 후보값 목록 확정 (예: {5, 10, 15, 20}초) → **{5, 10, 15}초 🟢, 시드 3개 (2026-12-02, §6-#31)**
- [ ] D-MDP-02 상태 변수: 보유 논문 전체 상태 변수 **직접 조사**(§3.6처럼), 현재 페이즈 포함 여부, 측정 가능성, 정규화 방식
- [ ] D-MDP-02·03 **정규화 방식**: 고정 척도(R8) vs 이동 통계 z-score(R13, 상태·보상 모두) — 상태와 보상 각각 결정, 세 알고리즘 공통 (2026-12-01)
- [ ] D-MDP-02 상태를 **차로(이동류)별로 구분** — 좌회전 전용 / 직진 전용 (우리 추론, 상태 조사 때 선례 확인, 2026-12-01; 차로 구성 변경 반영)
- [ ] D-MDP-02·03 **우회전 차로를 상태·보상에 넣을지** — 제외 권장(RX-8·RX-22) vs 포함 선례(RX-11·RX-19·R18), §3.6.11 (2026-12-01)
- [ ] D-MDP-02 상태 표현 방식: **벡터형(MLP) vs 행렬형(CNN)** — 표현이 네트워크 종류를 결정하므로 상태 조사 때 함께 집계 (2026-11-30)
- [ ] D-MDP-02 측정 가능성: **현실 검지기로 측정 가능한 정보로 제한(R8) vs 시뮬레이터 전체 정보(R15, CAV 가정)** — 벡터·행렬 축과 짝으로 결정 (2026-11-30)
- [ ] D-MDP-02 상태 후보 "현재 페이즈 경과 녹색시간": 최소·최대 녹색 강제 시 마르코프 성질 유지 목적(우리 추론) — 넣은 논문과 그 이유를 상태 조사 때 수집 (2026-11-30)
- [x] D-MDP-03 정지(대기) 판정 속도 기준: 0.1 m/s(R8, SUMO 기본값) vs 2 m/s(R15) — 보상·평가 지표 공통 여부 포함 (2026-11-30) → **0.1 m/s 🟢** (SUMO waitingTime 정의, R8, R17, 보상·지표 공통, 2026-12-01)
- [x] D-MDP-03 보상함수: 선택지 ① 주 보상 하나 / ② 주 보상 + 강건성 확인용 대안 보상(권장) / ③ 가중합 중 결정 + 구체 보상 선택 (§3.6.2) — **진행 (2026-12-01, §6-#30)**: 하나 🟢, 단일 항 🟢(가중합 🔵), 대기열 계열 제외·대기시간/지체 계열 🟡 → **최종(대기시간 vs 지체)은 주 지표와 함께 결정** → **완료 (2026-12-02, §6-#32)**: 보상 = 지체(time loss) 🟢
- [x] ~~행동 공간 후보~~ → D-MDP-01에서 결정 (고정 순서 + 연장/전환)
- [~] 보상함수 비교를 연구 축으로 넣을 것인가? → 잠정 "넣지 않음"이었으나 재검토 중 (D-MDP-03 선택지 ②, 2026-11-30)

**실험 설계 (EXP)**
- [x] **수요 수준 값 결정**: 지표 Y(교차로 포화도) 🟡, 제안 저 0.35 / 중 0.6 / 고 0.8 (D-EXP-01, 2026-12-01) — 사용자 결정 대기 — **보강 2026-12-01**: 70/20/10 + RX-6 90쪽 재배분 적용 시 저수요 v/c 0.51 → Y 0.35 유지 가능(0.45로 올릴 필요 없음) → **확정 🟢 (사용자 "이대로 확정", 2026-12-01, §6-#29)**
- [x] ~~수준 교차 평가를 넣을지~~ → 본 수준 3개로 3 × 3 교차 평가(보조, 평가만) 🟢, 촘촘한 민감도 곡선은 🔵 (D-EXP-01, 2026-12-01)
- [x] ~~수요 생성 방식~~ → 에피소드마다 새 시드, 포아송 도착, 평균 비율 고정, 에피소드 안 일정 🟢 (D-EXP-01, 2026-12-01)
- [ ] 정리 구간 최대 길이, 텔레포트를 끈 상태에서 교착이 생길 때의 처리 (D-EVAL-01, 2026-12-01)
- [ ] 에피소드 구조 확정: 워밍업 900초(공통 고정 신호) + 측정 3,600초, 테스트 시나리오 10개 (D-EVAL-01, 2026-12-01) — 측정 3,600초 근거 확보 🟢 (R1 3-12·3-13쪽, RX-6 66쪽, 2026-12-01). 남은 것: 워밍업 길이, 테스트 시나리오 수
- [x] 저·중·고 교통량의 정량적 기준과 그 근거 (D-EXP-01) — **별도 조사 과제**: v/c 기준 선례(R22, R26, RX-7, RX-12), RX-6 포화교통류율(직진 2,000·좌회전 1,800), Webster v/c ≤ 1.0 제약, R26 저수요 경고 → **해소**: Y 0.35 / 0.6 / 0.8, 근거 RX-6 59·89·90쪽, R26, R1 3-8쪽, RX-12 (2026-12-01)
- [x] 본 실험의 방향 분포(균형?)와 회전 비율 (D-EXP-01), 보조 실험의 불균형 비율 (D-EXP-05, 후보 2:1) — 우회전 비율 후보 10%(RX-7) / 약 20%(R7 실측), v/c는 직진·좌회전만 (2026-12-01) → **회전 비율 70/20/10 🟢** (RX-6 29쪽 기준, §3.6.14, 2026-12-01). 남은 것: 본 실험 방향 분포(균형) 확정, 보조 실험 불균형 비율 → **본 실험 균형 🟢, 보조 실험 불균형 = 주도로 : 부도로 2:1 🟢 (2026-12-01, §6-#28) — 항목 해소**
- [ ] 학습 수요와 평가 수요의 생성 방식·관계와 각각의 근거 (D-EXP-01)
- [ ] 베이스라인 최종 선택 (D-EXP-02): 선정 원칙에 따라 논문을 읽으며 집계 계속 (§3.6.8). SCOOT·SCATS 제외 근거 문헌 보충
- [ ] 베이스라인 원출처 확보: RX-4·RX-5 (LQF)
- [ ] 베이스라인 원출처 확보: RX-1 Webster 1958, RX-2 Varaiya 2013
- [x] 불균형 보조 실험에서 중간 수요와 같게 둘 양: ⓐ 총 veh/h / ⓑ 임계 v/c (D-EXP-05, 수요 정의와 함께, 2026-11-30) → **해소**: 기준 Y, 도로 간 2:1 정의로 총 veh/h도 함께 같아짐 (D-EXP-05, 2026-12-01)
- [ ] **계산 예산**: 시험 실행으로 학습 1회 시간을 잰 뒤 시드 수·Δt 민감도 범위 확정, 줄일 경우 우선순위 결정 (시드 5개 가정 약 240회, D-EXP-03 메모, 2026-11-30) → 2026-12-02: Δt 민감도 81회로 축소, 합계 약 141회(본 실험 시드 5 가정). 시험 실행 후 최종 확인.
- [ ] 지체 보상 구현 확인 (2026-12-02, D-MDP-03): step마다 누적한 접근로 지체가 SUMO time loss와 맞는지, SUMO 누적 대기시간 계산 방식 — 시험 실행·문서 확인
- [ ] SUMO 포화교통류율 직접 측정 여부와 선례 (v/c → veh/h 변환, D-EXP-01, 2026-11-30) → **Webster 사전 점검에서 함께 측정**하기로 함 (D-EXP-01, 2026-12-01)
- [ ] 베이스라인에 운영 제약을 더한 변형(LQF 등)의 구체 규칙 (D-EXP-02 공정성 원칙, 2026-11-30)

**알고리즘·하이퍼파라미터 (ALG·HP)**
- [ ] 네트워크 구조와 하이퍼파라미터 값의 근거 수집 (§3.5; R8 Table I은 참고값)
- [ ] 결정 간격 Δt와 할인율 γ를 함께 정하기 — γ는 숫자가 아니라 **"몇 초 앞을 내다볼 것인가"(실효 시계 ≈ Δt / (1 − γ))**로 정한다. R8(Δt 1초, γ 0.9) ≈ 10초 / R15(Δt 15초, γ 0.9) ≈ 150초 ≈ R15 신호 한 주기(약 72~192초) 규모 (2026-11-30). Δt는 D-EXP-04로 선정되므로, 민감도 실험에서 γ를 고정할지 시계(초)를 고정할지도 결정 (D-EXP-04 γ 처리 메모) → **방식 해소 (2026-12-02, §6-#31)**: 초 단위 할인 γ_s^E(RX-18 선례) — 남은 것은 내다보는 시간(초) 값.
- [ ] 학습 시작 전 재생 메모리 채우는 크기(R15 n = 100)와 재생 메모리 크기(R10 100만, R8 5만, R15 1,000)의 근거 — 평가 워밍업과 별개 (D-EVAL-01 워밍업 구분, 2026-11-30)
- [x] ~~R8의 DQN 구현에 target network가 포함되었는가?~~ → Table I "in Double DQN" 기재 + Table II 성능이 target network 유무로 정확히 갈림 → 미포함 정황 (명시적 서술은 없음). 우리는 **표준 DQN(target network 포함)** 채택 (D-ALG-01, 2026-11-29)
- [ ] R11 원문에서 "표준 DQN의 target network를 그대로 두고 행동 선택만 바꾼다"는 서술 위치 확인 (D-ALG-01)
- [ ] R16 원문 첫 페이지로 저자 표기 확인 (R15 [28]은 "H. Zhu", 팀 목록은 "Z. Han")
- [ ] 확보 후보 문헌 (2026-11-30, R13 인용에서): Gu et al. 2020 "Double deep Q-network with a dual-agent for traffic signal control"(Appl. Sci.) · Kumar et al. 2024 "Adaptive traffic light control using deep reinforcement learning technique"(Multimed. Tools Appl.) · Wang & Ni 2024 "An enhanced dueling double deep Q-network with convolutional block attention module…"(IEEE Access) — 변형 하나만 쓴 연구 중 수요를 바꿔 본 것이 있는지 확인 (D-PROB-04). Lopez 2018 SUMO(§3.3 보유)는 D-ENV-02에서 인용 시 RX 번호 부여 (R13 [55]도 인용)
- [ ] 확보 후보 문헌 (2026-12-01, R13 Results 인용에서): **[66] F. Mao, Z. Li, L. Li, "A comparison of deep reinforcement learning models for isolated traffic signal control," IEEE Intell. Transp. Syst. Mag., 2023 — 단일 교차로 DRL 모델 비교 → D-PROB-04 공백 확인에 최우선** · [62] Q. U. Jamil et al. 2024 (DQN vs DDQN, Multimed. Tools Appl.) · [68] M. Noaeen et al. 2022 체계적 리뷰(Expert Syst. Appl.; "Most existing studies evaluate only a single algorithm against a baseline"의 출처) · [61] Y. He et al. 2023 (distributional D3QN)
- [ ] RX-20 Sutton & Barto 2018 확보 (배경 절 1차 출처, D-PROB-08)
- [ ] 확보 후보 (2026-12-01, R17 인용에서, 필요할 때): [53] Touhbi et al. 2017(보상 정의 비교 — 보상 최종 선택 때), [52] Genders & Razavi 2018(상태 표현 비교 — 상태 일괄 조사 때). 둘 다 Procedia Comput. Sci. / **추가 (2026-12-02, §6-#31)**: Zheng et al. 2019 "Diagnosing Reinforcement Learning for Traffic Signal Control"(arXiv, RX-9 [24]·RX-19 [35]가 인용, 보상 정의 비교). Touhbi 2017은 R24 [26]으로도 인용됨("delay was considered the most efficient metric for learning by a comparative study"). 두 편 모두 보상 선택의 직접 근거라 지금은 2차 인용으로 표시.

**구현 체크리스트 (IMPL)** — 근거 문헌 확보 전까지는 메모 수준
- [ ] 에피소드 종료 처리: 신호 제어는 끝이 없는 과제이므로 에피소드는 **시간 제한으로 끊는다**. 시간 제한으로 끊긴 마지막 전이를 진짜 종료 상태처럼(미래 가치 = 0) 처리하지 않도록 구현한다 (일반적 RL 구현 지식에 근거한 팀 판단, **근거 문헌 확보 TODO**). 계기: R15 §2 "the end of an episode occurs when a terminal state is reached" (2026-11-30). **실제 사례 (2026-11-30, R15 §3.2 Algorithm 1)**: 타깃을 "y = rⱼ if episode terminates at step j+1"로 두는데 R15 에피소드는 T = 200 반복에서 **시간으로 끊는 것**(교통이 끝나는 것이 아님) → 시간 제한 끝을 진짜 종료처럼 처리한 논문 사례. 이 처리의 옳고 그름에 대한 근거 문헌은 여전히 TODO

- [ ] 시간 제한 종료 처리 — 실제 사례 2편째 (2026-12-01): R13 "When doneⱼ is true … the last step of the current episode … Yⱼ = rⱼ", 에피소드 = 2,500초 시간 제한. 근거 문헌은 여전히 TODO
- [ ] ε 스케줄의 단위: **결정 횟수 기준**으로 정의하고 보고 (R13 "per step" 단위 미기재 반면교사, §2.6, 2026-12-01)

- [ ] 공유 하이퍼파라미터 완화책 (L12): 값 출처 명시 vs 학습률 등 소규모 민감도 확인 (D-ALG-01, 2026-12-01)
- [ ] 학습량: 시험 실행의 수렴 시점 × 약 2배 기준 후보 (R13·R15 참고값, §2.6, 2026-12-01)

- [ ] 행동 가리기(masking): 최소 녹색 전에는 "연장"만, 최대 녹색에서는 "전환"만 — **행동 선택과 학습 타깃의 max 계산 모두** 가능한 행동만 사용 (R26 invalid action masking 선례, 우리 판단, 2026-12-01)

**평가 (EVAL)**
- [ ] 평가 지표 최종 선택 (D-EVAL-02): 대기시간·정지 차량 수·CO₂ + 페이즈 전환 횟수(진단)·수렴 속도 중 주 지표와 보조 지표 → 주 지표 = 평균 지체 🟢 (2026-12-02), 보조 지표 목록만 남음
- [ ] 평가 구간을 어떻게 맞출 것인가 (D-EVAL-01 (b)(c)): 에피소드 길이(초), 워밍업 길이, 지표 집계 방식(차량 단위 / 시간 단위 평균) — 다른 논문들의 방식을 보고 결정 (팀이 아직 고민 중, 2026-11-29)
- [x] ~~시드 수와 신뢰구간 산출 방식~~ → 시드 10개 목표(5개 미만 금지, 최종 수는 시험 실행 편차로), 평균 ± 95% CI(t 구간) + 차이의 CI 🟢 (RX-3, 2026-12-01)
- [ ] 시험 실행으로 실행 간 편차를 재서 최종 시드 수 결정 (계산 예산과 함께, 2026-12-01)
- [x] ~~통계 비교 방식~~ → 차이의 95% CI로 보고, p값 이분법·다중 비교 보정·분산분석은 쓰지 않음 🟢 (RX-3, 통계 최소화 원칙, 2026-12-01)
- [x] 주 지표 하나 사전 지정 (D-EVAL-02, 2026-12-01) → **차량당 평균 지체 🟢 (2026-12-02, §6-#32)**
- [ ] 모델 선택 세부 (D-EVAL-01 (f)): 체크포인트 저장 간격, 검증 수요 개수·시드, 선택 기준 지표 (2026-12-01)
- [ ] 과대추정 측정 방법: R11 원문에서 Q 추정 vs 실제 수익 비교 방식 확인 (D-EVAL-02, 2026-12-01)
- [ ] 평가 수요: 학습 수요와 어떻게 다르게, 수준별로 몇 개 시나리오를 만들 것인가 (D-EVAL-01 (e), D-EXP-01)
- [x] ~~미도착 차량 처리 방식 + SUMO `--tripinfo-output.write-unfinished` 옵션 문서 확인~~ → SUMO 문서 확인, 정리 구간 + 남은 차량 수 + 텔레포트 끄기 🟢 (D-EVAL-01, 2026-12-01)
- [ ] 수렴 판정 기준값: 이동평균 창 크기, ±x% (D-EVAL-02, 2026-11-30)
- [ ] SUMO waitingTime·timeLoss에 진입 지연(departDelay)이 포함되는지 시험 실행으로 확인 → 주 지표에 진입 지연을 더할지 결정 (D-EVAL-01 ④, 문서에 명시 없음, 2026-12-01)
| 2026-12-05 | 서울 자료, 4현시 전환 시험, 상태·보상 개정과 새 검지 위치의 상세 이력을 한 문서로 연결했다. 차로별 E1/E2, 횡단보도 양쪽 입구, 1초 취득과 5초 결정을 구현하고 이전 보행 방향 오분류를 재현해 수정했다. [전체 변경 이력](어린이대공원역_DQN_변경이력.md) · [최신 검지 배치와 재검증](어린이대공원역_DQN_검지_환경과_재검증_2026-12-05.md) |

---

## 5. 변경 이력 (Changelog)

| 날짜 | 변경 내용 |
|------|-----------|
| 2026-11-28 | 문서 생성. 사전 합의 범위(D-PROB-01, D-EXP-01) 등록 |
| 2026-11-29 | R8 Abstract·Introduction 분석. D-PROB-02(배경)·03(기존 제어 한계)·05(연구 목적 틀) 🟢, D-PROB-04(연구 공백) 🟡 등록. §1 문제 정의 채움. 참고문헌 R1·R2·R3·R8·R13 등록, Reference ID를 팀 목록 번호와 일치시킴 |
| 2026-11-29 | R8 Related Works 분석. D-ALG-01(알고리즘 정의·통제된 비교) 🟢, D-EXP-02(베이스라인 후보군) 🟡, D-PROB-06(Dueling 저수요 가설 후보) 🟡 등록. R8 노트에 §II 표와 원논문 대비 오류(DQN 수식, Dueling 출력 수) 추가. R10~R12, 팀 목록 외 RX-1·RX-2 등록 |
| 2026-11-29 | §3 재구성: 3.1 팀 목록 전체(R1~R26) 매칭표(PDF 파일명·사용 결정·읽기 상태), 3.2 RX 문헌, 3.3 번호 없는 보유 PDF 21편, 3.4 읽기 노트 |
| 2026-11-29 | R8 §III 분석. D-ENV-01(왕복 4차로, 좌회전 전용 + 직진·우회전 공용) 🟢, D-ENV-02(SUMO+TraCI 🟢 / Gym 🟡), D-ENV-03(신호 전이 제약) 🟡, D-MDP-01(고정 순서 직진→좌회전→직진→좌회전 + 연장/전환) 🟢·시간 파라미터 🟡, D-MDP-02(상태 설계 방침) 🟡, D-MDP-03(단일 보상함수 방침) 🟡 등록. D-EXP-01에 수요 설계 원칙 추가. D-ALG-01에 Table I 정황 추가. R8 Abstract 해석 정정(페이즈 순서 고정), Dueling 오류를 서술 실수로 정정. §3.5 논문 간 설계 요소 비교표 신설. §4 열린 질문 영역별 재구성 |
| 2026-11-29 | D-MDP-01 페이즈 방향 배정은 논문 사례를 보고 결정하기로 함 (🟡) |
| 2026-11-29 | R8 §IV 분석. D-ALG-01에 Table II 혼입 근거 추가 + **표준 DQN(target network 포함) 채택** 🟢. D-EXP-03(알고리즘 × 수요 전체 조합) 🟢, D-EVAL-01(평가 프로토콜 원칙 🟢 / 구체 방식 🟡), D-EVAL-02(평가 지표 후보) 🟡 신설. D-ENV-03(최소 녹색 필요성), D-MDP-03(보상–지표 불일치·점멸형 정책 주의), D-PROB-06(Dueling ≈ DQN, 수요별 행동 정성 관찰) 근거 보강. R8 노트에 §IV 표·Table II·검토 의견 추가, Table I 위치 정정. RX-3 Agarwal 2021 등록(§3.3 → §3.2). §3.5 R8 행 평가 항목 보강 |
| 2026-11-29 | R8 §V 분석 및 **R8 완독**. D-PROB-06에 하위 가설 H6-a(저수요에서 Dueling의 불필요한 전환이 적다) 🟢 추가. D-EVAL-02에 불필요한 전환 지표·수요별 녹색시간 분포 분석 🟡 추가. D-ENV-03·D-MDP-01·D-EXP-02에 R8 S6 보조 근거 추가. §1 범위 초안(시뮬레이션 비교 연구, 실제 배치·안전성 검증 제외). D-PROB-07(결론·논의 작성 원칙) 🟢 신설. §4 D3QN 질문에 R8 S2 근거 약함 메모. R8 노트에 §V 표·종합 정리(가져간 것 / 반면교사 8개) 추가 |
| 2026-11-29 | R15 (Li et al. 2020) 읽기 시작 — Abstract 분석. §3.4 R15 노트·§3.5 R15 행(부분) 추가, §3.1 상태 🟨. D-MDP-02 공통 상태 집계(차량 수·평균 속도 2/2편), D-EXP-02에 R15의 Webster 정량 비교 선례 + LQF 후보 추가, D-EVAL-02에 평균 통행시간 추가, D-EXP-01에 "교통 조건(분포 패턴)" vs "수요 수준" 용어 구분, D-ENV-02에 SUMO 사례 추가 |
| 2026-11-30 | R15 서론 분석 반영(H~Q) + 주제별 문헌 조사 7건 + R1(FHWA)·RX-6(국내 편람) 부분 읽기. 🟢 확정: D-MDP-01(순서 고정 근거 정정, 후행 이중좌회전, 감응제어 시간 구조, Δt 하나 + 민감도 선정), D-ENV-03(최소 녹색 직진 15·좌회전 5초, 황색 3초, 전적색 2초, 최대 녹색 = Webster × 1.5 고정 원칙), D-ENV-04 신설(보행자 미모델링), D-EXP-04 신설(Δt 민감도: 세 알고리즘 모두), D-EXP-05 신설(중간 수요 불균형 보조 실험), D-EXP-01 방향 분포 설계, D-EXP-02 선정 원칙. 보강: D-PROB-01(가치 기반 근거 일부), D-PROB-06(행동 2개·저수요 최소 녹색 경고), D-ENV-01(R15·RX-6·선례, 좌회전 차로 길이), D-MDP-02(R15 2차 집계), D-MDP-03(30편 조사, 단일 보상 방침 재검토). §1에 범위·실험 가정·한계·향후 연구. §3: R1 보유, RX-4~RX-19 등록(§3.3에서 13편 이동), R15 서론·R1·RX-6 노트, §3.5 R15 행, **§3.6 주제별 문헌 조사 신설**. **§6 논의 기록 신설**(#1~#13, 정정 3건 포함). §0 규칙에 논의 기록 추가 |
| 2026-11-30 | R15 §2 분석. D-PROB-08 신설(배경 절은 1차 출처로 인용) 🟢. D-ALG-01에 R15 표준 DQN 교통 선례·off-policy → 경험 재생 공통 근거 추가. **D-MDP-02 정정**(R15 DQN 상태 = 위치·속도 행렬, "차량 수 + 평균 속도"는 Q-learning 베이스라인) + 벡터형 vs 행렬형 열린 질문. D-EXP-02 LQF 원문 확인. RX-20 Sutton & Barto, RX-21 Abdulhai & Kattan 등록. R15 §2 노트·인용 오류 추가, §3.5 R15 행 상태 정정. §4에 구현 체크리스트(IMPL) 신설 — 에피소드 종료 처리 |
| 2026-11-30 | R15 §3 Approach + Table 1 분석 (T1~T10 전부 반영). **D-PROB-09 신설**(재현성 보고 원칙) 🟢. D-MDP-02에 R15 §3.1.1 상세(그림 4장·격자·CAV 전체 관측 가정), **측정 가능성 축**(검지기 vs 전체 정보) 🟡, **현재 페이즈 + 경과 녹색시간 후보** 🟡(마르코프 성질, 우리 추론). D-MDP-03에 R15 보상 상세(식 2·3, 합산 방식·단위 미기재), **정지 판정 속도 기준**(0.1 vs 2 m/s) 결정 항목, 공정성 제곱형 범주(R15·R24). D-EXP-04에 γ 처리 메모(실효 시계). D-EVAL-01에 워밍업 두 종류 구분. D-ENV-02에 R15 3모듈 구조·TraCI. §2.6 HP 참고값 주의. R15 노트 §3 표·Table 1·불일치 7개·좌회전 실질 최소 15초 메모, §3.1 R15 상태, §3.5 R15 행 갱신. §4에 MDP 3개·HP 2개 항목, IMPL에 R15 Algorithm 1 사례. §5 표 중간 빈 줄 정리 |
| 2026-11-30 | R15 §4 실험·결과 + §5 결론 분석, **R15 완독** (U1~U13 전부 반영). 🟢: D-EXP-05 혼입 방지(분포만 바꾸고 수요 수준 동일), D-EXP-02 **베이스라인 공정성 원칙**, D-EVAL-02 보상은 진단용. 🟡: 같게 둘 양(총 veh/h vs 임계 v/c), 수렴 판정 정량 기준, SUMO 포화교통류율 측정, 계산 예산(약 240회, pilot 후 확정). 보강: D-PROB-07(R15 결론 사례), D-PROB-09(실행 환경·코드 공개 항목), D-EXP-01(회전 비율 특이 사례), D-EXP-02(Webster 8초 < 최소 15초), D-EXP-03(계산 예산 메모), D-EXP-04(만족 기준 사전 설정, 운영 비용 논리), D-EVAL-01(R15 근거, 에피소드 길이 = 수요 길이, 미도착 차량 처리). **정정 2건**: D-EVAL-02 "R15는 평균 대기시간으로 평가"(실제는 보상·통행시간·속도), §3.6.3 R15 "패턴만 변화"(실제는 총 수요도 변화). R15 노트 §4·§5 표·Table 2 풀이·Table 3 값·종합, §3.1 R15 ✅, §3.5 R15 행 완성. §4에 EXP 4개·EVAL 2개 항목 |
| 2026-11-30 | R13 (Prastiyanto et al. 2026) 읽기 시작 — Abstract 분석 (V1~V10 전부 반영). **D-PROB-04 공백 재정의**(DQN 변형 비교 자체는 공백 아님 → ①수요 수준 ②단일 교차로 통제된 비교 ③다중 시드) 🟡. 🟢 D-EXP-02 적응형 베이스라인 필수. 보강: D-PROB-05(순위가 조건에 따라 바뀐다는 동기), D-PROB-06(R13 Dueling 결과, 수요별 검증 불가), D-PROB-07(과장 방지 좋은 예), D-PROB-09(Zenodo 공개 좋은 예), D-ALG-01·D-EXP-05(혼입 자인 사례), D-EVAL-01(10회 반복 선례·최고 모델 선택 편향). V8(보행자 한계)은 D-ENV-04·§3.6.7에 이미 반영되어 있어 R13 노트에만 표시. §3.4 R13 노트 신설, §3.1 R13 🟨, §3.5 R13 행(부분), §4 공백·D3QN 질문 진행 메모 |
| 2026-11-30 | R13 Introduction 분석 (W1~W9 전부 반영). **R13 단일 수요 확정**(Methods 2,500초·3,185대). 🟢 D-PROB-08 세부 원칙(각 변형의 목적은 원논문으로 — R13의 "Dueling은 과대추정 해결용" 오서술). 🟡 D-ENV-01 **우회전 처리 결정 항목 신설**(R13 회전 정책 Case 영향, 좌측통행 확인 TODO). 보강: D-PROB-01(가치 기반 이유 보조 근거), D-PROB-04(변형 하나만 쓰는 연구가 대부분, 서술 초안), D-PROB-05(서론 구성·"통합 vs 분리" 위치 설정), §1 범위·L1(단일 교차로 = 가치 기반 연구의 표준 환경). R13 노트 Introduction 표·인용 대응·인용 정확도 주의, §3.1 R13 상태, §3.5 R13 행(상태·수요). §4: D3QN 2×2 요인 설계 논리, 우회전 처리, 확보 후보 문헌 |
| 2026-12-01 | R13 Methods 분석 (X1~X13 전부 반영) + **우회전 처리 전수 조사·확정** + 차종 구성 결정. 🟢 D-ENV-01 우회전 처리 **ⓑ 적색 시 일시정지 후 허용**(RX-6 15~16·30·79·110쪽, SUMO `traffic_light_right_on_red`, 보유 문헌 조사 §3.6.9 신설), **R13 좌측통행 확정**(Fig. 3(b)) → Case 1·2 = 우리 ⓐ·ⓒ. 🟢 **D-ENV-05 신설**(승용차 한 종류, 사용자 결정), 실험 가정 A4·A5, 한계 L6·L7. 🟢 D-PROB-09 세부 원칙(코드 공개해도 핵심 설정은 본문에). 보강: D-ALG-01(표준 DQN 선례 2편째, 하이퍼파라미터 공유 선례), D-MDP-01(R13 = 직·좌 동시, 유형 ③의 가변 간격 문제), D-PROB-06(행동 20 vs 2), D-MDP-02(R13 상태, 현재 페이즈 2/3편, **정규화 축**·직진/좌회전 구분), D-MDP-03(R13 보상·보상 정규화), D-EXP-02(FTSC 30초 모호·평가 지표로 튜닝, 베이스라인 제약 미기재), D-EVAL-01(identical simulations, online 학습, 결정적 베이스라인), §2.6(R13 Table 3, step 단위). RX-22·RX-23(§3.3에서 이동), RX-24(SUMO 문서) 등록. R13 노트 Methods 표·Fig. 3 해석, §3.5 R13 행, §3.1 상태, §3.6.1 정정. §4 갱신 |
| 2026-12-01 | 적색 우회전 기준·차로 구성·우회전의 RL 처리 조사 (Y1~Y7 전부 반영). 🟢 **D-ENV-01 차로 구성 변경**: 유입 2차로(좌 + 직·우 공용) → **3차로(좌 전용 + 직진 전용 + 우회전 전용)** — RX-6 79쪽(이동류별 전용차로 권장), 83쪽, R1 4-9·3-3쪽, 조사 §3.6.10 신설. 출처 없던 "국내 도시부 보편" 문장 정정. 🟢 적색 우회전 "방해하지 않고" 기준(양보 대상, 숫자 기준 없음 → SUMO 파라미터 보고, 페이즈별 상충표). ⓑ 근거 2·처리 (1)(3) 정정. 🟢 D-EXP-01 v/c는 직진·좌회전만, 🟡 우회전 비율 후보. 🟡 D-MDP-02·03 우회전 차로 상태·보상 제외 권장(§3.6.11 신설). 🟢 D-EVAL-02 전체 차량 + 이동류별 분해. A2·A5 수정, L8 추가. RX-25(도로교통법) 등록, RX-24 범위 확장. §4 갱신 |
| 2026-12-01 | R13 Results and discussion 분석 (Z1~Z14 전부 반영 + 사용자 답장 2건). 🟢 D-EVAL-01 **(f) 평가할 모델은 검증 수요로 선택**(학습/검증/테스트 분리, 시드마다 선택, 모든 시드 보고 — 사용자 판단), 시드 수는 시험 실행 편차로 검정력 계산(R13 기준 5개 부족 가능, 우리 계산), 선택 편향 네 겹·학습 데이터 지표 반면교사. 🟢 D-EVAL-02 **학습 곡선 필수 보고**(학습 보상 + 검증 곡선, 모든 시드 평균 ± 95% CI — 사용자 요청), 수렴은 에피소드·결정 수로·벽시계는 비용으로. 🟡 과대추정 측정 진단 후보, 통계 비교 방식. 🟢 D-EXP-02 적응형 베이스라인 1순위 Max Pressure. D-PROB-06(Dueling 효과는 보상에만), D-PROB-07(측정 없는 메커니즘 반면교사·신중한 서술 좋은 예), D-PROB-09(보상 합산 단위·학습 시간 정의), §2.6 학습량 참고값. §4: D3QN 2×2 재해석, 확보 문헌 [66] Mao 2023 최우선. R13 노트 Results 표, §3.5 R13 행, §3.1 상태 |
| 2026-12-01 | R13 Limitations·Conclusion·back matter 분석, **R13 완독** (AA1~AA10 전부 반영). 한계 L9(실측 보정 없음)·L10(완전 관측)·L11(안전 미평가)·L12(공유 하이퍼파라미터) 추가, 향후 연구 보강. 🟢 D-PROB-07 세부 원칙 2개(한계 절은 영역별 점검표, 초록·결론에도 Results 단서). 🟡 §1 기여점 초안 4개. D-PROB-04 R13 완독 확인·[66] 결정적 확인 대상. D-ALG-01 공유의 대가, D-PROB-09 보고서 형식·라이선스. R13 노트 마무리 표·**총정리**, §3.1 ✅, §3.5 행. `references/papers/LICENSES.md`에 R13(CC BY 4.0) 추가. §4 **읽기 계획**(정독 RX-3·R26·R17·RX-7·[66], 부분 R11·R10·R5, 상태 일괄 조사) |
| 2026-12-01 | **RX-3 완독** (BB 후보를 사용자 원칙 "꼭 필요한 것들만"으로 줄여 반영). 🟢 D-EVAL-01 **통계 사용 범위 원칙**(최소한만), 시드 10개 목표·5개 미만 금지, 평균 ± 95% CI + 차이의 CI(p값 이분법 없음, 이전 🟡 비교 방식 대체), 시드 원칙(사전 지정, 평가 수요 시드 공유), (f) 보완(최종 모델 결과도 주 표에, 같은 프로토콜). 🟢 D-EVAL-02 주 지표 사전 지정, 학습 곡선 선례. D-PROB-09 체크리스트 보강. 🔵 개선 확률·IQM·성능 프로파일·정규화 통합 순위·다중 비교 보정. RX-3 노트 신설, §3.2 ✅, §4 읽기 계획 체크 |
| 2026-12-01 | **R26 완독** (CC1~CC12 + 사용자 답장 반영). D-EXP-01: **수요 수준 지표 = 교차로 포화도 Y**(RX-6 59쪽, RX-12) 🟡 제안 저 0.35 / 중 0.6 / 고 0.8(Webster 환산 v/c ≈ 0.53 / 0.78 / 0.90, R26·R1 경계 근거) — 이전 v/c 제안 정정, 🟢 **수준마다 따로 학습·같은 분포로 평가**(GeneraLight·R14·R24·R26 근거), 🟡 수준 교차 평가(보조). 🟢 D-EVAL-01 분석 단위 = 학습 시드, 🟡 에피소드 구조(워밍업 900초 + 3,600초, 조사 §3.6.12 신설). 🟢 D-EXP-02 기준선 = Webster + **감응** + Max Pressure. 🟢 D-MDP-03 **보상함수는 하나**(단일/다항은 통합 조사로), 이전 선택지 ② 🔵. D-MDP-02 경과 녹색시간 첫 선례, D-EVAL-02 이동류별 분해 선례, D-MDP-01 R26 반론, L13, IMPL 행동 가리기. R26 노트, §3.1 ✅, §3.5 행, §4 |
| 2026-12-01 | 수요 수준 설명·교차 평가 수준·수요 생성·에피소드 끝 처리 근거 조사 (DD1~DD6 전부 반영). D-EXP-01: Y 쉬운 설명·수준별 대수 예시, 🟢 교차 평가는 본 수준 3개로 3 × 3(R26·RX-14·R17), 🟢 **수요 생성**(에피소드마다 새 시드, 포아송 도착, 평균 비율 고정, 에피소드 안 일정). D-EVAL-01: 🟢 **남은 차량 처리**(정리 구간 + 남은 차량 수 + 텔레포트 끄기, SUMO 문서·R1 "Unmet demand"), 학습 에피소드 끝 재확인. 조사 §3.6.13 신설, RX-24 범위 확장, D-PROB-09 환경 항목 보강, §4 |
| 2026-12-01 | 회전 비율·3,600초 근거 조사(EE1~EE5) + 다른 세션 검토(FF1~FF7)에서 **필요한 것만 선별** 반영. 🟢 D-EXP-01 **회전 비율 70/20/10**(RX-6 29쪽 비보호좌회전 기준 + 실측 ≈ 20 %, 우회전은 근거 약함 명시), 수준별 대수 재계산(1,518 / 2,602 / 3,470대/시, RX-6 59·78·79·89쪽 식), **Webster 환산 v/c 정정**(RX-6 90쪽 최소 녹색 재배분 → 0.51 / 0.78 / 0.90), 수요·측정량 구분(R1 3-5쪽), 🟢/🟡 Webster 사전 점검(SUMO 포화교통류율 측정 겸함). 🟢 D-EVAL-01 3,600초 근거(R1 3-12·3-13쪽, RX-6 66쪽), **진입하지 못한 차량 처리**(SUMO write-undeparted·departDelay, 원문 확인). 🔵 실현 v/c 지표, 우회전 제외 평균, 최소 녹색 대안 규칙, 저수요 Y 0.45 상향. L14 추가, 조사 §3.6.14 신설, RX-24 범위 확장, §4 갱신 |
| 2026-12-01 | 방향 분포·불균형 정의·v/c 역할 (GG1~GG3 전부 반영). 🟢 D-EXP-01 **본 실험 = 네 방향 균형**(RX-7 Table 2 선례 + 통제 원칙, 우리 논리 표시), 🟢 **v/c의 역할**(분석 축은 Y, v/c는 Webster 기준 참고값 한 줄). 🟢 D-EXP-05 **불균형 = 주도로 : 부도로 2:1**(R15 SL3·R23) → 총 veh/h와 Y가 함께 유지되어 ⓐ/ⓑ 미결 해소(기준 Y). L14에 부도로 좌회전 추가, §3.6.3 보강, §4 두 항목 해소 |
| 2026-12-01 | 🟢 **수요 수준 값 확정**(사용자 "이대로 확정"): Y 저 0.35 / 중 0.6 / 고 0.8 → 교차로 1,518 / 2,602 / 3,470 veh/h, Webster 기준 v/c 0.51 / 0.78 / 0.90. D-EXP-01 상태 🟢, §4 두 항목 해소 |
| 2026-12-01 | **R17 완독** (HH1~HH8 전부 반영). D-MDP-03: 🟢 **단일 항 보상**(30편 중 17편 + RX-11 + R17 직접 비교 + 가중합 기준값 미공개), 가중합 🔵, 🟡 대기시간·지체 계열로 좁힘(최종은 주 지표와 함께), 🟢 **정지 기준 0.1 m/s**(SUMO waitingTime 정의·R8·R17, 보상·지표 공통). D-PROB-04 R17 확인(공백 유지). L15 추가. D-EVAL-01·D-PROB-07·D-PROB-09·D-ALG-01 R17 근거, §2.6 R17 참고값. R17 노트, §3.1 ✅, §3.5 행, §4 갱신, 확보 후보 2편 |
| 2026-12-02 | 보상 선택·가중합 근거·Δt 처리 (II1~II6 반영, II2는 권장까지). D-MDP-03: **가중합 🔵의 논문 근거**(RX-19 Fig. 1(a)·RX-11·RX-7 §5.1.5·R17·R7·RX-9 2차 + R1 반대 근거와 적용 범위), **보상 빈도 재집계**(단일 항 지체 5 = 대기열 5, 32편 전체 대기열 14 · 지체 12 · 대기시간 12, GESA (b)+(c)로 정정), 지체 vs 대기열 보고된 문제 정리, 권장 = 지체(최종 🟡), 🟢 지체 보상 구현 주의(R22). D-MDP-01: 🟢 **결정 간격 가변(전환 시 20·10초) → 초 단위 할인 γ_s^E**(RX-18). D-EXP-04: 🟢 Δt {5, 10, 15}초·시드 3 → 81회(합계 약 141회), 진행 순서, γ 메모 해소. §3.6.2 보강, §4 Δt 후보·γ–Δt 해소, 확보 후보에 Zheng 2019 추가, 구현 확인 항목 |
| 2026-12-02 | **보상·주 지표 확정** (사용자 "오케이 그럼 이걸로 하자"). D-MDP-03 🟢 **보상 = 지체(time loss)**, D-EVAL-02 🟢 **주 지표 = 차량당 평균 지체**(전체 차량, SUMO time loss, R26 선례; 근거 RX-6 74·89쪽, R1 3-14쪽), 평균 대기시간은 보조 지표로. §4 보상·주 지표 항목 완료 |
| 2026-12-05 | 출근 북·동 및 퇴근 남 대기열 후미를 1초 간격으로 측정했다. 독립 수요 시드의 P95와 문헌을 근거로 북 1,150m·동 725m·남 873m까지 상류 검지를 넓힌 시험 배치를 만들어 동일 수요에서 고정·감응·세 DQN을 비교했다. [근거·비교·원자료](어린이대공원역_DQN_대기열길이와_검지범위_2026-12-05.md) |
| 2026-12-05 | 기존·확장 검지의 행동열을 같은 SUMO 입력으로 재생했다. 출근 세 DQN은 북측 녹색 증가와 동측 녹색 감소가 공통이었다. 퇴근 Dueling은 학습 시드 42·44에서 남측 녹색을 줄였고, 전체 평균에서 남측 통과가 시간 후반에 집중됐다. 정지선 통과와 목적지 도착의 차이를 동일 차량으로 대조했다. [방향별 원인 분석과 원자료](어린이대공원역_DQN_검지확대_현시와_처리량_원인분석_2026-12-05.md) |
---

## 6. 논의 기록 (Discussion Log)

> 결정에 이르는 **사고 과정**을 남긴다 (2026-11-30 신설). 형식: **질문**(사용자) → **조사**(무엇을 봤나) → **발견** → **결정·정정** → **남은 질문**. 2026-11-29까지의 R8 분석 논의는 §5 변경 이력과 각 결정 항목에 들어 있다.

### #1. 순서 고정은 소수인가? (2026-11-29~30)
- **질문**: R15 ¶5에서 순서 고정 행동이 1/7이라는데, 다른 논문은 행동을 어떻게 쓰나? (사이드 채팅에서 논의)
- **조사**: 보유 논문 약 35편의 행동 정의 (§3.6.1), R25·R6·R4·R7 원문 확인.
- **발견**: 행동 설계는 5유형. 1/7은 R15의 인용 표본일 뿐이고 RX-8 분류로는 4 대 4. R25는 순서 고정이 최적 정책을 제한한다고 반박. R6은 운전자 습관·공정성을 이유로 순서를 고정.
- **결정·정정**: "소수"가 아니라 **"두 방식 모두 널리 쓰인다"**로 정정. 순서 고정은 유지하되 R25 반론을 트레이드오프로 기록 (D-MDP-01).
- **남은 질문**: 없음.

### #2. 순서는 고정하고 길이만 바꾸는 방식은?
- **질문**: 몇 초를 바꿀지, 언제 전환할지를 정해야 할 텐데, 유지/전환과 길이까지 고려한 논문이 무엇인가?
- **조사**: §3.6.1 ②·④·⑤ 유형 논문.
- **발견**: 순서 고정 + 유지/전환 6편, 사이클 단위 조정 2~3편, 페이즈 시작 시 길이 선택은 직접 사례 없음. 유지/전환 + 최소 녹색 + Δt + 최대 녹색이면 녹색 길이를 순차적으로 고르는 효과 (R7·R6 선례).
- **결정·정정**: 시간 구조 = 최소 녹색 + Δt 연장 + 최대 녹색 (D-MDP-01). R17을 ④로 분류했던 것을 ①로 정정.
- **남은 질문**: Δt 값 → #5·#6.

### #3. 보상함수는 하나인가 여러 개인가?
- **질문**: 하나만 쓰는 논문이 많나, 여러 개 쓰는 논문이 많나? 여러 개 쓸 수 있으면 여러 개도 좋겠다. 가장 많이 쓰는 것으로, 근거 있게. 상태도 논문들에서 취합.
- **조사**: 30편 보상 정의 (§3.6.2).
- **발견**: 단일 항 17, 가중합 8(가중치 근거 약함), 비교 8. RX-11이 단일 보상을 쓰는 이유를 명시.
- **결정·정정**: "하나만" 방침을 재검토 중으로 열고 선택지 ①②③ 기록, ② 권장 (D-MDP-03). 상태는 직접 조사 TODO (D-MDP-02).
- **남은 질문**: 보상 선택지와 구체 보상 결정.

### #4. 방향별 유량 분포를 어떻게 다룰까?
- **질문**: R15 ¶6-②처럼 방향 분포도 고려해야 하는데, 다른 논문은 수요 수준과 분포를 어떻게 함께 다뤘나?
- **조사**: 21편 수요 설정 (§3.6.3), R22·R26 원문 확인.
- **발견**: 균형 + 불균형 하나가 흔함(2:1 최다). 수준 × 균형/불균형 전체 교차 사례 없음. v/c 기준 수준 정의가 가장 방어하기 좋음.
- **결정·정정**: 선택지 ①(분포 하나)·②(18조합)·③(본 실험 ① + 중간 수요 불균형 보조 실험) 중 **③ 선택** (사용자) → D-EXP-01, D-EXP-05, 한계 L4.
- **남은 질문**: 본 실험 분포와 회전 비율, 불균형 비율.

### #5. Δt는 논문에서 어떻게 정했고 근거가 있나?
- **질문**: Δt를 하나로 고정해야 진행할 수 있는데, 논문들은 어떻게 고정했고 근거가 있나? 민감도 분석을 한 논문은 또 있나?
- **조사**: 30편 Δt·신호 시간 값 (§3.6.4), R15 §4.6·R4 원문 확인.
- **발견**: 10초가 최빈(9편). 절반 이상이 근거 없음. 실험 근거는 R15·RX-7·RX-8·RX-9·RX-10. 민감도 분석 7편.
- **결정·정정**: Δt는 근거(R15·R4·RX-8)와 민감도 실험으로 정당화하는 방향.
- **남은 질문**: 하나로 둘지 여러 개로 둘지 → #6.

### #6. Δt를 하나로 둘까 여러 개로 둘까?
- **질문**: 여러 개 둔다면 그래야 한다는 명확한 근거, 하나만 둔다면 하나만 둬도 된다는 명확한 근거가 필요하다.
- **조사**: Δt 단일·다중·적응 관련 서술 (§3.6.6), R12·R13 원문 확인.
- **발견**: R12 — 행동 수가 늘면 Dueling이 유리 → 연장 길이를 여러 개 두면 알고리즘 비교에 혼입. 여러 개를 두는 쪽은 근거 약함.
- **결정·정정**: **Δt 하나 + 민감도 실험으로 선정** 🟢 (사용자: "이거를 근거로 가져오면 되겠네"). 반론(R15·R17·RX-10)은 한계 L3. D-PROB-06에 "행동 2개 → Dueling 이점이 작을 수 있음" 경고 추가 (사용자 동의). 민감도 실험은 **세 알고리즘 모두 + 평균 최적값 공통 적용** (사용자 선택).
- **남은 질문**: 후보값 목록.

### #7. 민감도 실험은 구체적으로 어떻게 하나?
- **질문**: 민감도 실험 방법이 논문에 있나?
- **조사**: 7편의 절차 (§3.6.5), RX-7·RX-8 원문 확인.
- **발견**: 후보마다 재학습(RX-7), 수요는 대부분 1개, 분산 보고 없음, 선택 규칙은 만족 범위 + 최솟값(R15) 또는 평평하면 기본값(RX-8).
- **결정·정정**: 7편에서 요소를 가져와 D-EXP-04 절차로 기록. 수요 3수준·다중 시드·오차 막대·튜닝 시드 분리는 우리 보완.
- **남은 질문**: 후보값.

### #8. 최소 녹색은 정확히 몇 초, 무슨 근거로?
- **질문**: 최소 녹색을 고정하려면 명확한 근거가 필요하다. 7~15초 범위 근거는 있는데 몇 초로 할지는? (도로 유형은 주간선으로 선택)
- **조사**: 논문 최소 녹색 근거 (§3.6.6) → 약함 → **사용자가 R1(FHWA)을 확보** → R1 §5.3 → 범위만 제시 → **사용자가 RX-6(국내 편람)을 확보** → 88쪽.
- **발견**: RX-6 "보행 신호를 고려하지 않아도 되는 현시의 최소녹색시간은 주교통류(보통 직진)인 경우는 15초, 주교통류가 아닌 경우는 5초". R1 Table 5-3 범위와 일치. 최소 녹색은 운전자 기대를 지키는 제약이라 민감도 실험 대상이 아님(R1 Lin 연구).
- **결정·정정**: 직진 15초 / 좌회전 5초 🟢. **정정**: 처음 낸 후보 "직진 10초"(R7·R24 근거)를 폐기.
- **남은 질문**: 없음.

### #9. 최대 녹색은 무엇으로 정하나?
- **질문**: 최대 녹색은 어떤 근거로?
- **조사**: RX-6 69쪽, R1 §5.3.1.
- **발견**: 두 기준서 모두 최적(Webster) 녹색 × 약 1.5 (R1은 1.25~1.5). Webster는 v/c ≤ 1.0에만 적용(RX-6 89쪽).
- **결정·정정**: 최대 녹색 = Webster 녹색 × 1.5, 모든 수요에 고정 (D-ENV-03).
- **남은 질문**: 계산 기준 수요 → **저·중·고 수요 정의를 먼저 논문 근거로 정해야 함** (사용자, D-EXP-01 조사 과제).

### #10. 보행자를 모델링하지 않는 근거는?
- **질문**: 보행자를 모델링 안 한 연구들은 어떤 근거로 안 했는지 썼을 것 → 그걸 가져와야 나중에 답할 수 있다.
- **조사**: 35편 보행자 처리 (§3.6.7), R7·R17·R13·RX-15 원문 확인.
- **발견**: 32편 중 29편이 보행자를 모델링하지 않음. **명시적 이유를 쓴 논문은 거의 없고** 가정·한계로 선언만 함(R7 실험 가정, R17·R13 한계). 이유로 쓸 수 있는 문헌: RX-15(보행자 포함 시 설계가 더 어려움, 관행).
- **결정·정정**: 실험 가정 A1으로 명시(R7 형식), 근거 1~4, 한계 L2(약 21초), 향후 연구 (D-ENV-04).
- **남은 질문**: 없음.

### #11. 직진 → 좌회전 순서의 근거와 "동시좌회전"
- **질문**: (FHWA lead-lead 지적 후) 국내 기준은? 동시좌회전은 향후 연구로 남기고, 직진 → 좌회전을 어떤 근거로 정했는지만 가져오면 된다.
- **조사**: R1 §4.4, RX-6 83~84쪽.
- **발견**: RX-6 "좌회전 전용차로가 제공되는 경우에는 어떤 형태의 좌회전 방식을 적용하여도 무방", 동시좌회전은 양방향 좌회전 교통량이 비슷하고 전용차로가 있을 때 효과적. 우리 설계(남북 좌회전 페이즈에서 양방향 좌회전을 동시에)가 이미 **동시좌회전 = 후행 이중좌회전**.
- **결정·정정**: 직진 → 좌회전 🟢, 근거 = 기준상 허용 + R15 선례 (D-MDP-01). 용어 정리: 향후 연구로 남길 대안은 **선행 좌회전**과 **직·좌 동시신호**. **정정**: 앞서 "국내는 선 직진 후 좌회전이 표준"이라고 기억으로 말했으나 편람은 그렇게 정하지 않음.
- **남은 질문**: 없음.

### #12. 황색 3초 + 전적색 2초는 문제없나?
- **질문**: 전적색 2초로 할 생각인데 근거 있나? 논문도 이렇게 많이 하지 않았나?
- **조사**: R1 식 5-2·Table 5-7, RX-6 54쪽 공식(이미지 확인), §3.6.4.
- **발견**: R1 공식 적색 정리 항 약 1.9초, 실무 0.5~2.0초, RX-6도 1~2초 전적색 사용, 논문 6편이 2초. RX-6 공식은 출발 반응 1.5초를 빼서 우리 규모에서는 전적색 0초가 됨.
- **결정·정정**: 황색 3초 + 전적색 2초 🟢 — "FHWA 공식에 따른, 편람보다 보수적인 설정"으로 기록 (D-ENV-03).
- **남은 질문**: 기하구조의 횡단거리 W로 확인.

### #13. 사고 과정이 로그에 잘 기록되고 있나?
- **질문**: DECISION_LOG.md에 내 사고 과정이 잘 기록되고 있나?
- **발견**: 결정·근거·대안·변경 이력은 남았지만, 질문 → 조사 → 정정의 과정은 남지 않았고, R15 서론 이후 논의가 아직 반영되지 않았음.
- **결정·정정**: §6 논의 기록과 §3.6 주제별 조사를 신설하고, H~Q 전체를 반영 (2026-11-30).

### #14. R15 §2(RL·DQN 배경)에서 무엇을 가져올까 (2026-11-30)
- **질문**: §2를 분석하고 프로젝트에 가져올 부분을 정밀 검토.
- **조사**: R15 §2 원문, §4.4 비교 방법, 참고문헌 [31]~[39].
- **발견**: R15는 R10을 거의 그대로 옮긴 **표준 DQN**(경험 재생 + C 업데이트마다 target 복사). 배경 서술에 오인용이 많음([31] 스마트그리드, [35] 로봇 축구, [36] 제목 오류). DQN 상태는 **위치·속도 행렬**이라 CNN을 씀.
- **결정·정정**: 배경 절은 1차 출처로 인용(D-PROB-08 🟢), R15를 표준 DQN 교통 선례로 추가(D-ALG-01), off-policy를 경험 재생 공통 사용의 근거로 기록. **정정**: 초록만 보고 D-MDP-02에 "R15 상태 = 차량 수 + 평균 속도"라고 기록했던 것을 바로잡음 — 그 표현은 Q-learning 베이스라인의 상태. 에피소드 종료 처리는 구현 체크리스트에 메모.
- **남은 질문**: 상태 표현 벡터형 vs 행렬형(→ 네트워크 종류), 에피소드 종료 처리의 근거 문헌.

### #15. R15 §3(Approach)에서 무엇을 가져올까 (2026-11-30)
- **질문**: §3을 분석하고 프로젝트에 가져올 부분을 정밀 검토.
- **조사**: R15 §3.1~3.3 원문, Algorithm 1, Fig. 3~8, Table 1(§4.2), §4.1 TraCI 서술. R8 노트와 대조.
- **발견**:
  - 상태는 그림 4장인데 **CAV로 모든 차량 위치를 안다는 미래 가정**에 기댐 — R8(검지기 50 m)과 측정 가능성이 다름.
  - "3라운드 넘으면 강제 전환" 규칙이 있는데 상태에 경과 정보가 없음 → 같은 상태·같은 행동에서 결과가 달라짐. 우리도 최소·최대 녹색을 강제하므로 같은 문제가 생김.
  - 보상은 "연속 저속 시간"의 제곱 페널티 — 공정성 반영(R24와 같은 범주). 정지 판정이 R8(0.1 m/s)과 다름(2 m/s). 합산 방식·단위 미기재.
  - γ 0.9가 R8과 같아도 Δt가 15배라 내다보는 시간이 ≈ 10초 vs ≈ 150초.
  - Table 1에 이상값·모순(α 0.9, ε 본문과 반대, 재생 메모리 1,000), 단일 교차로 네트워크 미공개, 시간 제한 끝을 진짜 종료로 처리.
- **결정·정정**: 사용자가 T1~T10 전부 기록 결정. 🟢 D-PROB-09 재현성 보고 원칙 신설. 🟡 측정 가능성 축, 경과 녹색시간 후보, 정지 판정 속도 기준, 제곱형 보상 범주, γ–Δt 처리 방식. 워밍업 두 종류 구분, 3모듈 구현 구조 참고, R15 HP는 참고값으로만. 정정 없음.
- **우리 추론으로 표시한 것**: 경과 녹색시간이 없으면 마르코프 성질이 깨진다는 논리, 공통 환경 래퍼로 통제된 비교를 코드 구조로 보장한다는 판단, α 0.9가 표기 오류·개념 혼동이라는 해석.
- **남은 질문**: 경과 녹색시간을 상태에 넣은 논문과 그 이유, 측정 가능성 축의 선택, 정지 판정 기준, γ 고정 vs 시계 고정, 시간 제한 종료 처리의 근거 문헌.

### #16. R15 §4(실험·결과)에서 무엇을 가져올까 + R15 완독 (2026-11-30)
- **질문**: §4를 분석하고 프로젝트에 가져올 부분을 정밀 검토.
- **조사**: R15 §4.1~4.6 원문, Table 2~7, Fig. 10~12, §5 결론. Table 2를 경로별로 풀어 총 유입량과 임계 유량비를 직접 계산 (가정: 직진 2차로, RX-6 포화교통류율).
- **발견**:
  - 세 "교통 조건"은 분포뿐 아니라 **총 수요도 다름**(4,000/3,200/3,000 veh/h) → 혼입. 우회전 0, 좌회전 50%.
  - LQF는 상한 없이 돌아 굶주림 발생, Webster는 최소 녹색 미달(8초) → 베이스라인이 RL과 같은 제약에서 돌지 않음.
  - 보상으로 베이스라인까지 비교, 수렴은 곡선을 눈으로 판정, 단일 실행, 학습 데이터로 평가(추정), 에피소드 길이와 수요 길이 모호.
  - 실행 환경(Table 7)은 잘 공개했지만 코드는 "upon request".
  - 실험 규모를 세어 보니 시드 5개 기준 약 240회 학습 → 계산 예산 문제.
- **결정·정정**: 사용자가 U1~U13 전부 기록 결정. 🟢 혼입 방지, 베이스라인 공정성 원칙, 보상은 진단용. 🟡 같게 둘 양, 수렴 기준, SUMO 포화교통류율 측정, 계산 예산. **정정 2건**: ① D-EVAL-02에 "R15는 평균 대기시간과 통행시간으로 평가, 평균 대기시간은 2/2편"이라고 쓴 것 — 초록만 보고 쓴 것으로, 표에는 대기시간이 없음(보상·통행시간·속도). ② §3.6.3에 R15를 "패턴만 변화"로 적은 것 — Table 2를 풀어 보니 총 수요도 바뀜.
- **우리 추론·지식으로 표시한 것**: 임계 유량비 Y 계산과 Webster 녹색 역산, SUMO tripinfo가 도착 차량만 기록한다는 지식(문서 확인 TODO), SUMO 포화교통류율이 편람 값과 다를 수 있다는 판단, 학습 데이터로 평가했다는 추정.
- **남은 질문**: 같게 둘 양(총 veh/h vs 임계 v/c), 수렴 기준값, pilot 실행 시간, SUMO 포화교통류율 측정 선례, 제약을 더한 베이스라인 변형 규칙.

### #17. R13 Abstract — DQN 변형 비교는 이미 있다 (2026-11-30)
- **질문**: 다음 논문으로 R13을 골라 분석 시작 (사용자: "R13 분석 시작"). 이유: DQN 변형 비교 선행 연구라 연구 공백 검증에 먼저 필요.
- **조사**: R13 Abstract, 서론 공백·기여 문단, Abstract 검증용으로 Table 2·Statistical reporting·Adaptive baseline controllers·Results 도입·Limitations·Data/Code availability.
- **발견**:
  - R13 기여 (1)이 "comprehensive comparative analysis of four DRL variants" → **DQN 변형 비교 자체는 공백이 아님**. R13의 축은 다중 교차로·이종 차량·회전 정책이고 수요는 하나로 보임.
  - "no single algorithm dominates all metrics", 성능이 정책·환경 복잡도에 "strongly influenced" → 조건에 따라 순위가 바뀐다는 선례.
  - 적응형 베이스라인에는 "remain competitive" 수준, Case 2 개선은 "combined effect"로 스스로 한정, 10회 반복이지만 테스트는 최고 모델 하나.
  - 본문에 "revised evaluation", "in this revision" 흔적 → 심사 중 적응형 베이스라인·반복 통계·과장 방지 문구가 추가된 것으로 보임. **이런 비교 연구에 심사자가 기대하는 항목**이며, 우리 설계(D-EXP-02 적응형 베이스라인, D-EVAL-01 다중 시드, D-PROB-07 결론 원칙)가 이미 이를 포함한다는 점을 확인.
- **결정·정정**: 사용자가 V1~V10 전부 기록 결정. D-PROB-04 공백을 ①②③으로 재정의(🟡, R13 정독·R17 확인 후 🟢). D-EXP-02 적응형 베이스라인 필수 🟢. 정정 없음.
- **우리 해석으로 표시한 것**: R13이 단일 수요라는 판단(Table 2만 확인, 정독 전), 대표 수치가 최고 모델 하나에서 나왔다는 해석, 심사 보강 흔적이라는 해석, 고정 신호 주기 30초가 짧다는 판단.
- **남은 질문**: R13 단일 수요 확정, 베이스라인 운영 제약이 같았는지, FTSC 30초 주기의 페이즈 구성, Dueling DDQN의 일관된 우위 여부(D3QN 추가 판단), 상태·보상·하이퍼파라미터(Methods).

### #18. R13 Introduction — 인용 품질, 단일 교차로의 위치, 회전 정책 (2026-11-30)
- **질문**: R13 Introduction을 분석하고 프로젝트에 가져올 부분을 정밀 검토.
- **조사**: R13 서론 문단 전체, 참고문헌 59개를 우리 목록과 대조, Methods 일부(Traffic light system, Traffic policy and safety assumptions, Multi-intersection control setting).
- **발견**:
  - Methods "2500 s … 3185 vehicles"로 **R13은 단일 수요 확정** → 공백 ① 근거.
  - 서론 오인용이 R15보다 심함(음성 향상·이상 탐지·로봇 논문 인용), **"Dueling DQN은 과대추정 해결용"이라는 오서술** — 우리 가설(D-PROB-06)이 R12의 원리에 기대므로 치명적일 수 있는 종류의 오류.
  - "value-based methods … primarily focused on single intersections" → 단일 교차로는 표준 환경.
  - 회전 정책(Case 1 vs 2)만으로 성능이 크게 달라짐 → 우리 우회전 처리가 정해져 있지 않다는 것을 발견.
  - DQN·Double·Dueling·D3QN이 2×2 요인 설계라는 점(우리 관찰).
- **결정·정정**: 사용자가 W1~W9 전부 기록 결정. 🟢 각 변형의 목적은 원논문으로 서술. 🟡 우회전 처리 결정 항목 신설. 단일 교차로를 "표준 환경"으로 정당화하는 근거 추가. 정정 없음.
- **우리 해석·추론으로 표시한 것**: R13 "직접 좌회전"이 한국의 우회전에 해당할 가능성(좌측통행 추론), [51] 인용 취지 불일치(원문 미확인), 2×2 요인 설계 논리, "통합 vs 분리" 위치 설정.
- **남은 질문**: 우회전 처리 선택과 국내 규정 근거, R13 좌측통행 여부, D3QN 추가 여부(R13 Results 후), 확보 후보 문헌 3편.

### #19. R13 Methods — 정의는 같고, 행동·페이즈·평가는 다르다 (2026-12-01)
- **질문**: R13 Methods(알고리즘, 교차로·페이즈, 상태·행동·보상, Table 1·3, 베이스라인)에서 우리 설계에 가져올 것과 피할 것은?
- **조사**: Methods 전문과 Table 1·3을 읽고, Fig. 3을 확대해 페이즈 그림을 직접 해석. Results 도입부(FTSC 튜닝, 테스트 방식)도 함께 확인.
- **발견**:
  - 알고리즘 정의(DQN = target으로 선택·평가, DDQN, Dueling 평균 빼기, D3QN)와 하이퍼파라미터 공유가 우리 D-ALG-01과 같다 → 통제된 비교의 선례. Methods의 Dueling 설명은 R12와 같아, 서론의 "과대추정 해결용"과 논문 안에서 모순.
  - Fig. 3(b)로 **좌측통행** 확정, 페이즈는 **접근로별 직·좌 동시**. Fig. 3(a) Case 1은 네 페이즈가 같은 그림(그림 오류).
  - 행동 = 페이즈 + 길이 20개 → 결정 간격이 10~50초로 가변인데 γ 0.99를 결정마다 적용(실효 시계 ≈ 1,000~5,000초, 우리 계산).
  - 상태에 현재 페이즈가 없음(2/3편이 포함), 상태·보상 모두 이동 통계 z-score 정규화(이유: 이종 차량의 넓은 값 범위).
  - Table 3에 step 단위가 없어 ε가 실제로 얼마까지 줄었는지 판단 불가(결정 단위면 ε ≈ 0.2, 우리 계산).
  - 시간 제한 끝을 진짜 종료로 처리(R15에 이어 2편째), "identical simulations"로 테스트, online 테스트는 평가 중 계속 학습, 베이스라인은 결정적이라 분산 없음, FTSC "30 s cycle"은 평가 지표로 튜닝·의미 모호, LQF·Max Pressure 규칙 미기재.
- **결정·정정**: X1~X13 전부 반영(사용자 "X 후보들은 너가 기록해줘"). 🟢 D-PROB-09 세부 원칙(코드 공개해도 본문 기재). 🟡 정규화 방식 결정 축, 차로별 상태 구분 메모. **정정**: 분석 답변에서 R13 행동을 "새 유형 ⑤"라고 했으나 §3.6.1에 이미 ③으로 분류되어 있었음 → 새 유형 아님(§3.6.1에 정정 기록).
- **우리 해석·추론으로 표시한 것**: γ 실효 시계·ε 최종값 계산, 결정 횟수 추정(약 80회/에피소드), 누적 대기시간의 측정 가능성 판단, 보상 정규화가 목표를 움직인다는 판단, 직진·좌회전 구분 필요성, FTSC "페이즈당 30초" 가능성.
- **남은 질문**: 정규화 방식(고정 vs 이동), 상태 조사, D3QN 추가(R13 Results 후), R13 Results·Limitations·Conclusion.

### #20. 우회전은 어떻게 처리하나 — 문헌 전수 조사와 확정 (2026-12-01)
- **질문** (사용자): "우리 이거 어떻게 처리해야되지? 다른 논문들에서는 어떤거를 기준으로 두고 했지? 우회전을 고려했나? 논문 싹다 뒤져서 근거 가지고 와서 우리 어떻게 할지 확정하자"
- **조사**:
  - 보유 PDF 43개 전체를 텍스트로 바꿔 "right turn / turn right / right-turn / free right / right on red"를 검색하고, 걸린 문장을 원문으로 확인.
  - 국내 편람(RX-6)의 "우회전" 97곳 중 기준 문장을 쪽수와 함께 확인(15~16·30·79·110쪽).
  - R1에서 우회전 페이즈 배정(4-4쪽)과 적색 우회전 처리(3-16쪽) 확인.
  - SUMO 공식 문서에서 적색 우회전 지원 여부 확인(RX-24).
- **발견**:
  - 논문들은 다섯 갈래로 나뉜다(§3.6.9): ⓐ 신호 연동 4편, ⓑ 적색 시 양보 후 허용 1편, ⓒ 상시 허용 6편, 우회전 없음 2편, **처리 미기재 9편**. "정답"이 정해진 문제가 아니라 지역 규칙을 따르는 선택이고, ⓒ 6편은 모두 중국 교차로·데이터를 썼다(지역 규칙을 따랐다는 것은 우리 해석).
  - 이유를 쓴 논문은 넷뿐: RX-8(대부분 나라의 규칙), RX-22(우회전 차로는 다른 차로와 상충 없음), RX-16(항상 허용되므로 신호 불필요), R26("without loss of generality" — 논증 없음).
  - 국내 기준(RX-6 15~16쪽): 적색에서도 "정지한 후 … 방해하지 않고 우회전할 수 있다", 우회전 삼색등이 적색이면 불가. 30쪽: 삼색등은 우회전 **전용** 차로에만 → 공용 차로인 우리에게는 삼색등이 없고 ⓑ가 적용된다.
  - SUMO는 `traffic_light_right_on_red` 노드 유형으로 "after stopping once" 적색 우회전을 그대로 지원한다.
  - R13 Case 1·2 = 우리 ⓐ·ⓒ(좌측통행 확정). 회전 처리만으로 보상이 약 35% 달라졌다.
- **결정**: 🟢 **ⓑ 녹색에서는 직진과 함께, 적색에서는 일시정지 후 상충이 없을 때 우회전**(D-ENV-01, 실험 가정 A5). v/c·Webster 계산은 RX-6 79쪽대로 우회전을 직진 이동류에 포함(적색 우회전 처리량은 반영 안 함 — 보수적). 모든 제어기에 같은 규칙. 한계 L6 추가.
- **함께 결정**: 🟢 **차종 구성 = 승용차 한 종류**(사용자 "이렇게 하자", D-ENV-05, A4, L7). 선례 확인: 단일 차종 명시 2편(RX-11, RX-16), 길이 하나만 제시 3편(R7·R14·R23), 이종 차량은 차종이 연구 질문인 논문(R13 우선순위, RX-12 버스 우선).
- **우리 해석·추론으로 표시한 것**: ⓒ 논문들이 중국 규칙을 따랐다는 해석, 공용 차로 때문에 적색 우회전의 이득이 R13 Case 2보다 작을 것이라는 추론, 단일 차종이 v/c 계산을 단순하게 한다는 판단, 길이 5 m만 적은 논문을 단일 차종으로 본 추정.
- **남은 질문**: SUMO에서 적색 우회전 동작 시험 확인, 회전 비율(D-EXP-01), SUMO 차량 파라미터(D-ENV-05).

### #21. 적색 우회전의 기준, 차로 구성의 근거, 우회전을 RL에서 어떻게 다룰까 (2026-12-01)
- **질문** (사용자):
  - "다른 차마의 교통을 방해하지 않고 우회전 할수 있다는게 어떤 기준인지를 알아야해. 보행자 신호가 될수도 있고 … sumo가 traffic light right on red로 지원한다는데 이거의 기준은 무엇인지"
  - "차선을 우리가 왕복 4차선에 좌회전 전용차선이랑 직진 우회전 같이 하는 차선 선택했나? 이런 설정 자체가 근거가 있는지 … 근거가 확보되어야만 쓸 수 있어."
  - (C 추천 후) "우회전 교통량이나 우리 강화학습에서는 어떻게 다룰건지 상태 보상이나 평가지표나 등등 … 근거가 있나?"
- **조사**: RX-6 신호 의미·우회전 관련 쪽(15~16·30·74·77·79·83·110쪽), R1(3-3·3-14·3-16·4-4·4-9쪽), 도로교통법 제25·27조(미러 사이트 옛 시행본), SUMO 문서 4쪽(노드 유형, 신호 상태, 차량 유형 파라미터, Intersections), 보유 논문 전체의 차로 구성 문장, 우회전 차로가 따로 있는 논문들의 상태·보상·평가 정의.
- **발견**:
  - 법·편람은 **누구에게 양보하는지**(신호에 따라 진행 중인 차량, 보행자는 별도 조항)만 정하고 **숫자 기준이 없다**. SUMO도 "safe"를 숫자로 정의하지 않고, 정지(`jmStopSignWait`) 후 우선순위가 높은 상충 흐름에 양보하는 교차로 모델 파라미터로 판단한다 → 기준 = 우리가 보고할 모델 파라미터.
  - 우리 페이즈 구성에서 녹색 우회전은 상충이 없고, 적색 우회전은 남북 좌회전·동서 직진 페이즈에서만 양보가 필요하다(우리 기하 추론).
  - 이전 차로 구성(좌 + 직·우 공용 2차로)의 "국내 도시부에서 보편적"이라는 근거는 **출처가 없었다**. 2차로 선례는 RX-7 하나. 유입 3차로가 가장 흔하고, **RX-6 79쪽이 이동류별 전용차로를 권장**한다.
  - 우회전을 따로 처리한 논문끼리도 상태·보상에 우회전을 넣는지는 갈리지만(FRAP·GESA 제외 / RX-11·PressLight·LibSignal 포함), 평가는 전체 차량이 표준이다(R1 3-14쪽 이동류별 + 교통량 가중 평균).
- **결정·정정**: 사용자 "다 기록해줘"로 Y1~Y7 반영.
  - 🟢 차로 구성 = 좌 전용 + 직진 전용 + 우회전 전용(Y1). 🟢 적색 우회전 기준 기록(Y2). 🟢 v/c는 직진·좌회전만(Y3), 🟡 우회전 비율. 🟡 상태·보상은 직진·좌회전 위주, 우회전 차로 제외 권장(Y4·Y5). 🟢 평가는 전체 차량 + 이동류별 분해(Y6). 🟢 A2 수정, L8 추가(Y7).
  - 사용자 확인 (요지): 행동이 직진·좌회전의 유지/전환이므로 상태·보상은 그 위주로, 평가 지표에서는 우회전까지 포함한다.
  - **정정**: ① D-ENV-01 "국내 도시부에서 보편적" — 출처 없는 문장이라 삭제. ② ⓑ 근거 2 "공용 차로라 삼색등을 둘 수 없음" → 전용 차로로 바뀌어 "설치 사유가 없어서 두지 않음"으로 교체. ③ 처리 (1) "우회전을 직진 이동류에 포함" → "직진·좌회전만 계산". ④ 처리 (3) 공용 차로 막힘 추론 → 전용 차로라 해당 없음.
- **우리 해석·추론으로 표시한 것**: 페이즈별 상충표, 우회전을 상태·보상에서 빼는 이유(녹색 경쟁 없음, 잡음), 우회전 비율 계산값(RX-12·R7·RX-11).
- **남은 질문**: 현행 법령 원문 확인, SUMO 파라미터 원문 재확인과 값 결정, 녹색 우회전 상태 문자, 우회전 비율, 상태·보상의 우회전 포함 여부(상태·보상 결정 때), 유출 차로 수·차로 길이.

### #22. R13 Results — 차이는 편차 안에 있고, 순위는 고른 값에서 나온다 (2026-12-01)
- **질문**: R13 Results and discussion(Table 4~14, Fig. 4~9)에서 우리 실험 설계에 가져올 것은? 사용자 추가 질문: "(b) 테스트 수요와 다른 검증 수요에서 고른 모델 — 이걸 평가해야 의미 있는거 아님?", "이거 학습곡선인가? 학습곡선도 우리가 실험할때 보여줘야되는거 알지?"
- **조사**: Results 전문과 Table 4~14를 읽고 Fig. 4(학습 곡선)를 그림으로 확인. 표의 평균·표준편차로 Welch t와 시드 수별 구분 가능 최소 차이를 계산.
- **발견**:
  - 변형 간 차이(평균 대기 0.3~4%)가 실행 간 변동(변동계수 2.1~3.4%)과 같은 크기 — 대부분 구분 불가(우리 계산). R13도 온라인 결과에서는 "comparable performance"라고 씀.
  - 순위는 "Best" 열·최고 실행 곡선·최고 모델 테스트·온라인 최고값에서 나옴 → Max Pressure 대비 우위가 온라인 평균에서는 사라짐.
  - Table 4~7은 학습 데이터로 계산한 지표이고, "Average"는 실행별 최고 에피소드 값의 평균으로 보임.
  - 2×2로 다시 읽으면 Case 2 보상에서 Dueling 효과만 보이고 Double 효과는 없음(행동 20개, R12와 일치). 교통 지표에서는 패턴 없음.
  - 메커니즘(과대추정, 상태 공간 크기)을 측정 없이 주장. 보상 합산 단위·학습 시간 정의가 불명확.
  - Fig. 4는 **학습 곡선**(에피소드별 학습 보상, 최고 실행 하나)이며 약 40~50/100 에피소드에서 평탄.
- **결정·정정**: 사용자 "답장 고려해서 Z 다 기록해줘".
  - 🟢 **평가할 모델 = 검증 수요에서 시드마다 고른 체크포인트, 테스트 수요에서 평가, 모든 시드 보고**(사용자 판단; 최종 모델 결과도 보조로). 이유는 선택과 평가의 분리 — 우리 판단, DRL 문헌 근거 보충 TODO.
  - 🟢 **학습 곡선 필수**: 학습 보상 곡선 + 검증 곡선, 모든 시드 평균 ± 95% CI.
  - 🟢 시드 수는 시험 실행 편차로 검정력 계산, 수렴은 에피소드·결정 수로, 적응형 베이스라인 1순위 Max Pressure, 메커니즘 주장에는 측정.
  - 🟡 통계 비교 방식, 과대추정 측정, 모델 선택 세부(체크포인트 간격·검증 수요), 학습량(수렴 × 약 2배).
  - 정정 없음.
- **우리 해석·추론으로 표시한 것**: Welch t·검정력 계산(정규근사, 보정 없음), "Average = 실행별 최고 에피소드 값 평균" 판독, Table 4와 Fig. 4 불일치 판독, 수렴 시점 눈 판독, 검증 수요 선택의 이유.
- **남은 질문**: R13 Limitations·Conclusion, [66] Mao 2023 확보, RX-3 정독(시드·신뢰구간·비교 방식), R11 과대추정 측정 방식.

### #23. R13 마무리 — 적힌 한계보다 빠진 한계, 그리고 앞으로 읽을 논문 (2026-12-01)
- **질문**: R13 Limitations and future work·Conclusion·back matter에서 가져올 것은? 사용자: "다 기록해주고, 내가 프로젝트를 하는데 더 읽어야할 논문을 몇 개 더 추려줘 … 꼭 필요한 논문들 몇개 더 읽어보고 나머지는 필요할때마다 논문들에서 확보하면서 빈 논리를 채워나갈거야"
- **조사**: R13 한계·결론·back matter 원문. 읽기 계획을 위해 보유 논문 전체에서 Double/Dueling 언급 수와 수요 수준 표현을 세고, R17·RX-7·R26 초록을 확인.
- **발견**:
  - R13 한계 5개 중 실측 보정·관측 오차·안전은 우리에게도 해당 → L9~L11. 하이퍼파라미터 공유는 R13도 우리도 같은데 R13은 적지 않음 → L12(우리 추론).
  - R13이 적지 않은 한계(단일 수요, 평가 방식, 선택 편향, 검정 없음, 약한 기준선, 일반화)가 더 중요 → 한계 절을 영역별 점검표로.
  - 결론·초록의 구급차 강조가 Results의 단서보다 강함.
  - R13 완독으로 수요 수준 공백(①) 확인. 남은 결정적 확인은 [66] Mao 2023.
  - 보유 논문 중 Double·Dueling을 많이 다루는 것은 R13·R8·R16 등이고, 단일 교차로 + 수요 수준 + 변형 비교를 함께 한 논문은 보유 목록에서 찾지 못함.
- **결정**: AA1~AA10 전부 반영(사용자 "다 기록해줘"). 🟢 한계 점검표, 초록·결론 단서. 🟡 기여점 초안.
- **읽기 계획** (§4): 정독 = RX-3(평가 통계), R26(수요 정의·강건성), R17(단일 교차로 DQN·보상 비교), RX-7(v/c 수요·Δt·불균형·안전), [66] Mao 2023(확보 후, 공백 확인). 부분 = R11(과대추정 측정), R10(하이퍼파라미터), R5(베이스라인). 상태 변수는 일괄 조사. 선정 기준 = **각 논문이 닫을 열린 결정**.
- **우리 해석·추론으로 표시한 것**: L12(공유 하이퍼파라미터의 대가), 기여점 초안, 읽기 우선순위 판단.
- **남은 질문**: 읽기 계획 순서대로 진행, [66] 확보 방법(학교 도서관·IEEE Xplore).

### #24. RX-3 — 통계는 결과를 믿게 할 만큼만 (2026-12-01)
- **질문**: RX-3(Agarwal et al. 2021)로 D-EVAL-01의 열린 항목(시드 수, 신뢰구간, 비교 방식, 집계, 모델 선택 근거)을 닫을 수 있나?
- **조사**: RX-3 본문·Remark·NeurIPS 체크리스트 완독(부록 A는 보유 PDF에 없음).
- **발견**:
  - 3~10회 실행이 흔하지만 신뢰구간은 10회부터 믿을 만하고, 3회면 과소추정. 유의성 검정은 이분법이라 피하고 신뢰구간·효과 크기를 권함.
  - 학습 끝 성능이 안전한 기본 프로토콜이고, 학습 중 최댓값 보고는 비교 불가. 우리 (f)는 검증·테스트 분리로 이 문제를 피하지만, 최종 모델 결과도 함께 보이는 게 안전.
  - 지표마다 순위가 바뀜(R13과 같음) → 주 지표 사전 지정. 모든 실행 결과 공개, 시드는 고정해도 공정성을 보장하지 않음.
  - 층화 부트스트랩·성능 프로파일·IQM·개선 확률은 여러 과제를 통합하는 벤치마크용 도구.
- **결정** (사용자: "너무 통계적인거가 옳다라는거를 보여주고자 하면 초점이 흐려줄 수 있으니까, 꼭 필요한 것들만 넣는 것이 좋다고 판단돼. 일단 기록해줘"):
  - 🟢 통계 사용 범위 = 최소한: 다중 시드(10개 목표, 5개 미만 금지), 평균 ± 95% CI, 차이의 CI, 주 지표 사전 지정, 시드 사전 지정·평가 수요 시드 공유, 최종 모델 결과 병기, 시드별 점·원 결과 공개.
  - 🔵 넣지 않음: 개선 확률, IQM, 성능 프로파일, 정규화 통합 순위, 차이의 차이 CI, 다중 비교 보정·분산분석.
  - **정정**: 지난번 🟡 "통계 비교 방식(쌍별 비교 + 다중 비교 보정 / 2원 분석)"은 RX-3 권고와 사용자 원칙에 따라 "차이의 신뢰구간 보고"로 대체. 시드 수의 근거도 "검정력"에서 "신뢰구간 폭 + RX-3 10회 기준"으로 바꿈(검정력 계산은 참고로 유지).
- **우리 해석·추론으로 표시한 것**: (f)가 RX-3 비판을 피한다는 판단, 평가 수요 시드 공유(짝 비교)의 이점.
- **남은 질문**: 주 지표 선택, 시험 실행으로 최종 시드 수 결정, 다음 읽기 = R26.

### #25. R26 — 수요 수준은 무엇으로 정의하고, 어떻게 학습·평가하나 (2026-12-01)
- **질문**: R26 분석 후 사용자 추가 질문 —
  - 수요 수준 값: "더 자세하게 논문들의 근거를 가지고 와서 내가 이해할 수 있게 설명해줘"
  - 수준 간 일반화: "다른 수준으로 일반화검증을 안하는게 의미가 있을까? … 뭐가 타당한건지 근거를 가져와"
  - 에피소드·평가 구간: "어떻게 해야 근거를 가질수 있을지 논문들에서도 가져와야하고"
  - 보상: "보상함수는 하나로 … 단일항이될지 다항이 될지는 여러논문들을 통합하고 근거를 확보해서"
- **조사**: R26 완독(그림 포함). 수요 지표: RX-6 59·89쪽, R1 3-8쪽, RX-12·R22·RX-7 원문. 일반화: 보유 논문 전체에서 generaliz·unseen·transfer 검색(GeneraLight, R14, R24, RX-14, FRAP 등). 에피소드·워밍업: 보유 논문 전체 검색 + R1 6-37쪽, RX-6 76쪽.
- **발견**:
  - v/c는 신호 시간(g/C)에 따라 바뀌므로 주기가 고정되지 않은 RL·감응 제어에서는 수요를 같은 값으로 정의할 수 없다. 국내 편람의 **교차로 포화도 Y**(임계 유량비 합)는 수요와 포화교통류율만으로 정해지고, RX-12도 같은 지표(0.6·0.8)를 씀.
  - 경계 근거: R26(v/c < 0.5 최소 녹색 지배, > 1.0 고정 신호처럼), R1(0.85 미만 안정, 0.85~1.0 불안정), RX-6(Webster는 1.0 이하). Webster 환산으로 Y 0.35 / 0.6 / 0.8 ≈ v/c 0.53 / 0.78 / 0.90(우리 계산).
  - 수준 간 일반화는 GeneraLight·R14·R26·RX-14가 **별도 연구 질문**으로 다루는 주제이고, 결과가 학습 수요 설계에 크게 좌우됨(R26). 수준마다 새로 학습하는 선례(R24) 있음.
  - 에피소드 3,600초가 가장 흔하지만 길이·워밍업의 이유를 쓴 논문은 없음. 기준서 분석 단위는 15분·1시간.
  - R26은 모델마다 학습 1회 — 10회는 평가 반복.
- **결정·정정**: 사용자 "답장확인하고 다 기록해줘".
  - 🟢 수준마다 따로 학습, 같은 분포의 다른 시드로 평가 / 분석 단위 = 학습 시드 / 기준선에 감응 신호 추가(사용자 "그래") / 보상함수는 하나(사용자) / 경과 녹색시간 선례(사용자 "그래").
  - 🟡 수요 지표 Y와 값 0.35 / 0.6 / 0.8(사용자 결정 대기), 수준 교차 평가(보조), 에피소드 구조(워밍업 900초 + 3,600초), 테스트 시나리오 10개.
  - **정정**: 분석 답변의 "v/c 0.5 / 0.75 / 0.95" 제안 → v/c가 신호 시간에 의존한다는 점을 반영해 **Y 기준**으로 바꿈. D-MDP-03 선택지 ②(대안 보상)는 사용자 결정으로 🔵.
- **우리 해석·추론으로 표시한 것**: Y를 쓰는 이유, Webster 환산(L = 20초 가정), 수준별 학습의 정당화, 공통 고정 신호 워밍업의 이점, 900초 = 고수요 주기의 5배 이상, 행동 가리기를 타깃 max에도 적용.
- **남은 질문**: 수요 값 확정, 교차 평가 여부, 에피소드 구조 확정, 보상함수 통합 조사, 다음 읽기 = R17(보상 비교).

### #26. 다른 수준은 어떻게 고르고, 차량은 어떻게 만들고, 남은 차량은 어떻게 셀까 (2026-12-01)
- **질문** (사용자):
  - "평가는 그 수준에서 하는게 맞지만, 일반화 성능을 보여주기 위해 다른 수준에서 민감도 평가를 한다는거지? 그러면 그 다른 수준을 어떻게 정하냐는거야. 근거"
  - 수요 수준 설명: "더 이해하기 쉽게 분석해서 다시 알려줘"
  - "학습을 하나의 에피소드로만 하는거야? … 각 차로별로 다양한 차량 수의 경우가 있을거고, 총 차량수도 다를거고 … 그 에피소드가 끝났을때 남아있는 차량은 어떻게 처리할건지"
- **조사**: 보유 논문 전체에서 도착 과정(Poisson·Weibull 등)·에피소드별 무작위화·텔레포트·미도착 차량 검색, RX-14 수요 배율 평가, R1 "Unmet demand"·잔여 대기열, SUMO 문서 3쪽(sumo 옵션, 텔레포트, TripInfo).
- **발견**:
  - 시험 수요를 고르는 방식은 학습 수요와의 차이를 단계적으로(R26), 배율을 연속으로(RX-14), 두 수준(R17). 우리 저·중·고는 이미 근거가 있는 값이라 그대로 쓰면 된다.
  - 학습은 에피소드 수백~수천 개, 에피소드마다 새 난수. 포아송 도착이 가장 흔함(R25 "The majority of research assumes … Poisson process").
  - 비율을 에피소드마다 무작위로 바꾸는 방식(RX-18, R24)은 강건성용이고 통제된 비교와는 맞지 않음.
  - SUMO tripinfo는 도착 차량만 기록하고 텔레포트 기본 300초 → 그대로 두면 고수요 성능이 좋아 보임. 남은 차량 처리를 쓴 논문은 거의 없음(RX-9 텔레포트 벌점 정도).
- **결정** (사용자 "다 기록해줘"): 🟢 3 × 3 교차 평가(보조), 수요 생성(새 시드·포아송·평균 비율 고정·에피소드 안 일정), 남은 차량 처리(정리 구간 + 남은 차량 수 + 텔레포트 끄기), 학습 에피소드 끝은 종료로 처리하지 않음. 🔵 촘촘한 민감도 곡선, 비율 무작위화, 시간 변동 수요. 정정 없음.
- **우리 해석·추론으로 표시한 것**: Y의 쉬운 설명과 수준별 대수(회전 비율 가정), 총 대수 흔들림 ±60대, 정리 구간 방식(선례 없음).
- **남은 질문**: 회전 비율, 정리 구간 최대 길이, 텔레포트를 끈 상태의 교착 처리, 수요 값 확정, 에피소드 구조 확정.

### #27. 회전 비율과 3,600초의 근거, 그리고 무엇을 넣고 뺄까 (2026-12-01)
- **질문**: 사용자 — "직진 80 / 좌회전 10 / 우회전 10% … 이렇게 설정하는 근거가 있어야지. 다른 논문들은 어떻게 왜 했는데", "3,600 초 설정에 대한 근거도 확보되어야해", 이어서 수준별 대수 계산에 "이거 계산한거 근거 있어?", 마지막으로 "돌려야하는게 비교해야하는게 너무 많은데, 필요한것들을 위주로 고르고 기록가능한가? 고르는데 근거가 확실해야돼".
- **조사**:
  - 회전 비율: 보유 논문 전체에서 비율과 이유를 모음(§3.6.14). 이유를 쓴 논문은 없음. RX-7만 4현시 실험에서 좌회전을 40 %로 올리며 이유를 적음. 국내 편람 29쪽 비보호좌회전 기준을 우리 수요에 대입 → 좌회전 10 %는 중수요에서 보호 좌회전 근거가 없음.
  - 대수 계산: 식과 입력값(포화도 정의, 포화교통류율, 우회전 제외, Webster Y)은 모두 RX-6 59·78·79·89쪽 원문. 네 방향 균형은 우리 가정.
  - 3,600초: R1 3-12쪽(시간당 교통량, 15분은 첨두 보정용), 3-13쪽(PHF 1.00 예제), 6-37쪽(분석 기간 15분 또는 1시간), RX-6 66쪽(시간대별 고정 신호). ※ 답변에서 "R1 3-11쪽"으로 말했던 인용은 쪽 표시를 다시 확인해 **3-12쪽**으로 정정.
  - 다른 세션(포크) 검토 7건: ① Webster 환산 v/c가 최소 녹색을 무시 ② SUMO 진입 대기 편향 ③ R1 3-5쪽 수요·측정량 구분 ④ 실현 v/c 지표 ⑤ Webster 사전 점검 ⑥ 진출 도로 합류 상충 ⑦ RX-12 표현. ①은 우리 코드로 재계산해 같은 값 재현, ②는 SUMO 문서 원문(TripInfo, VehicleInsertion, sumo 옵션 표)을 다시 열어 확인, ③⑦은 원문 확인.
- **선별 기준** (사용자 요청 — "고르는데 근거가 확실해야돼"): 후보마다 세 가지를 물었다.
  1. **빼면 결과가 틀리거나 치우치는가?** (타당성) → 넣는다.
  2. **이미 정한 결정이나 기준서와 어긋나는 것을 바로잡는가?** (일관성) → 넣는다.
  3. **실행·비교·지표를 늘리는가, 그리고 이미 정한 항목으로 같은 질문에 답할 수 있는가?** → 늘리기만 하고 대체 가능하면 뺀다(통계·범위 최소화 원칙, §6-#24).
- **선별 결과**:
  - 넣음 — 회전 비율 70/20/10과 그 조사(2: 4현시 보호 좌회전 설계가 RX-6 기준과 맞아야 함), 대수 재계산(2), 3,600초 근거(사용자 요구 근거), L14(한계 명시), v/c 표 정정(2: D-EXP-02가 이미 RX-6 90쪽 절차를 쓰는데 표만 어긋남), 진입하지 못한 차량 처리(1: 나쁜 제어기가 좋아 보이는 편향, 출력 설정만 바뀜), 수요·측정량 구분(근거 보강, 비용 없음), Webster 사전 점검(1: 간편법 포화교통류율이 SUMO와 다르면 수준 정의가 틀림, Webster는 어차피 돌리는 베이스라인), 진출 도로 차로 구성(네트워크를 만들려면 어차피 정해야 함 → §4 기존 항목에 이유만 추가), RX-12 표현(정확성).
  - 뺌 (🔵) — 실현 v/c 지표(3: 녹색시간 분포 분석과 같은 질문), 우회전 제외 평균(3: 이동류별 분해로 대체), 최소 녹색 대안 규칙 ②(2: RX-6과 다름), 저수요 Y 0.45 상향(70/20/10에서는 v/c 0.51로 R26 하한 위 → 필요 없음).
- **결정** (사용자: "필요한것들을 위주로 고르고 기록"): 위 선별 결과대로 기록. 수요 값(Y 0.35 / 0.6 / 0.8)은 여전히 사용자 결정 대기.
- **우리 해석·추론으로 표시한 것**: 비보호 기준 대입 계산, 수준별 대수, 최소 녹색 재배분 재계산(90~100초 구간 5초씩), 주기 수·흔들림 계산, 진입 대기 편향 추론, 사전 점검 판정 기준, 선별 기준 자체.
- **남은 질문**: 수요 값 확정, 본 실험 방향 분포(균형) 확정, departDelay가 waitingTime에 포함되는지(시험 실행), 진출 도로 차로 구성, SUMO 포화교통류율 측정 결과.

### #28. 본 실험은 균형으로, 불균형은 어떻게 정의하고, v/c는 어디까지 쓰나 (2026-12-01)
- **질문**: 사용자 — "우리 균형에서도 하고 불균형에서도 본다고 했나", "수준별 대수랑 v/c랑은 다른 개념인가 따로 고려해야하는건가", 이어서 "(본 실험 균형) 이렇게 하자. 근거는 있자나 그치", "ⓐ 총 veh/h 또는 ⓑ Y — 어떻게 해야됨?", "그러면 Y만 분석하고 v/c는 안해도되나?"
- **조사**:
  - 기존 결정 확인: 2026-11-30에 본 실험 = 분포 하나(모든 수준), 보조 실험 = 중수요만 불균형(D-EXP-05)으로 정했고, 본 실험 분포가 균형이라는 것만 🟡였음.
  - RX-7 Table 2 원문: 균형 4개 수준 + 불균형 2개 시나리오 → 본 실험 균형의 선례. 불균형 2:1은 "between directions"로만 적혀 도로 간인지 방향 간인지 불명확.
  - ⓐ/ⓑ 계산(우리, 중수요 70/20/10): 주도로 : 부도로 2:1(남 = 북, 동 = 서)이면 총 veh/h를 같게 둘 때 Y 0.600 그대로, Webster 주기·v/c도 같음. 북 : 남 = 2:1이면 Y 0.70으로 상승.
- **생각의 흐름**: ⓐ와 ⓑ 중 하나를 고르는 문제로 보였지만, 계산해 보니 불균형의 **정의**를 정하면 둘이 일치하거나 갈린다 → 선례가 많은 도로 간 정의를 쓰면 고를 필요가 없다. 원칙 기준은 수요 수준 정의와 같은 Y로 적어 둔다.
- **설명한 개념**: Y는 정하는 값, veh/h와 v/c는 Y에서 따라 나오는 값. v/c는 신호 계획에 따라 바뀌므로 분석 축이 될 수 없지만, Y 값을 고른 근거(R26·R1·RX-6)가 v/c로 적혀 있어 Webster 기준 참고값으로는 필요.
- **결정** (사용자 "다 기록해줘"): 🟢 본 실험 균형(GG1), 🟢 불균형 = 주도로 : 부도로 2:1, 기준 Y(GG2), 🟢 v/c는 참고값 한 줄(GG3).
- **우리 해석·추론으로 표시한 것**: 균형을 고른 통제 논리, ⓐ/ⓑ 계산, 불균형 수치(868 / 434 veh/h), 부도로 좌회전 비보호 판정.
- **남은 질문**: 수요 값(Y 0.35 / 0.6 / 0.8) 확정.

### #29. 수요 수준 값 확정 (2026-12-01)
- **질문**: 회전 비율(70/20/10)·방향 분포(균형)가 정해진 뒤 남은 수요 값 Y 0.35 / 0.6 / 0.8을 확정할지.
- **확인한 것**: 70/20/10 + RX-6 90쪽 최소 녹색 재배분을 적용한 Webster 기준 v/c 0.51 / 0.78 / 0.90 → 세 수준 모두 R26 하한 0.5와 Webster 적용 한계 1.0(RX-6 89쪽) 사이, 중수요는 R1 안정 구간(< 0.85), 고수요는 불안정 구간(0.85~1.0). 중·고 Y는 RX-12 "normal and high"와 같음.
- **결정** (사용자 "이대로 확정"): 🟢 Y 0.35 / 0.6 / 0.8 → 교차로 1,518 / 2,602 / 3,470 veh/h (§6-#27 계산).
- **남은 질문**: SUMO 실제 포화교통류율이 RX-6 간편법 값과 다르면 Webster 사전 점검에서 veh/h를 보정할지(Y를 유지하는 방향).

### #30. R17 — 합성 보상은 이기지 못했고, 보상은 단일 항으로 (2026-12-01)
- **질문**: 사용자 — "R17 분석해줘". 읽기 계획에서 R17이 닫을 결정은 D-MDP-03 보상(단일 항 vs 다항, 사용자: "단일항이될지 다항이 될지는 여러논문들을 통합하고 근거를 확보해서 …")과 D-PROB-04 공백 확인.
- **조사**: R17 전문(서론·문헌·방법·결과·한계·결론·Table 1~7). 그림 값은 판독하지 않고 표 값만 사용.
- **발견**:
  - R17은 DQN 하나 + 보상 비교 연구 → 변형 비교 없음, 공백 유지.
  - 합성 보상은 "does not consistently achieve the best value for every metric and traffic-demand level"이고, 고수요에서 평균 대기시간 최하위. 지표와 같은 양을 보상으로 쓴 쪽이 그 평균 지표에서 이기는 경향(대기시간 3/3, 대기열 2/3) — R8과는 반대 결과.
  - 합성 보상의 기준값(Q_ref, W_ref)이 공개되지 않음 → 우리가 쓰려면 근거 없는 값 세 개를 정해야 함.
  - 대기열 보상의 최대 대기시간이 매우 김 → 차량별 대기를 반영하지 않는 보상의 위험.
  - 설정 표에 target network·ε 없음 → "DQN" 표기 모호 2편째.
- **생각의 흐름**: 사용자가 정한 기준(가장 많이 사용 / 근거 충분 / 우리 모델에 적용 가능)을 그대로 적용하니 세 기준 모두 단일 항을 가리킴. 범주는 대기시간·지체 계열로 좁혀지지만, 둘 중 무엇을 쓸지는 결과를 평가할 주 지표와 같은 양으로 맞추는 것이 자연스러워 주 지표 결정과 묶음. 정지 기준은 평가에 SUMO waitingTime을 쓸 가능성이 높아 그 정의(0.1 m/s)와 맞춤.
- **결정** (사용자 "다 기록해줘"): 🟢 단일 항, 가중합 🔵, 🟢 정지 기준 0.1 m/s, 🟡 대기시간·지체 계열(최종은 주 지표와 함께), 🟢 L15, 공백 유지 확인.
- **우리 해석·추론으로 표시한 것**: 시간당 수요 환산, γ–Δt 실효 시계 40초, 고정 순서에서는 굶주림이 구조적으로 막힌다는 판단, "지표와 같은 보상이 이기는 경향"의 집계.
- **남은 질문**: 주 지표(대기시간 vs 지체)와 보상 최종 선택, 보상 형태(차분형 vs 절대형), [66] Mao 2023 확보.

### #31. 가장 많이 쓴 보상은 무엇이고, 가중합은 왜 안 쓰고, Δt는 어떻게 다루나 (2026-12-02)
- **질문**: 사용자 — "일단 단일 항만 하는걸로 하고, 어떤걸로 보상으로 할지는 근거가 있는 가장 합리적인 순으로 확인해서 주된걸로 보상으로 잡아야될 듯, 그리고 왜 가중합으로 잡지 않았는지 또한 기존 논문을 근거로 가져와야겠다", "그리고 그 델타 t 어떻게 고려해야되지", 이어서 "논문들에서 가장 많이 공통적으로 사용한 보상함수를 고른다면? 그렇게 해도 문제가 없는지 확인하고", 가중합 근거에는 "알겠어", "나머지 다 기록".
- **조사**:
  - 가중합: 보유 논문 원문에서 가중치 관련 서술 전수 검색 → RX-19·RX-11·RX-7·R17·R7·RX-9 문장 확인, R1 3-19쪽·9-11쪽에서 반대 근거 확인. RX-11의 근거 [37]이 PressLight(RX-19)임을 참고문헌에서 확인.
  - 보상 순위: 기준서(RX-6 74·89쪽, R1 3-14·9-11쪽) → 빈도 → 직접 비교 → 우리 적용성 순서로 지체·대기시간·대기열·pressure 비교. R24 "most efficient" 근거가 Touhbi 2017 [26]임을 확인.
  - 빈도 재집계: 하위 에이전트가 32편의 보상 정의를 원문 줄 번호와 함께 다시 읽음 → 6개 인용 표본(R5, RX-8, GESA ×2, R23, R25)을 직접 대조해 일치 확인.
  - Δt: D-MDP-01·D-EXP-04 기존 결정 재확인, RX-18 동적 할인 원문 확인.
- **발견**:
  - 가중합은 가중치에 따라 결과가 크게 바뀐다는 실험 근거(RX-19 Fig. 1(a), RX-7 §5.1.5)와 "그래서 대부분 지표 하나만 쓴다"는 서술(RX-11)이 있음.
  - **이전 집계 "지체 6"은 R23(staying time)을 지체로 센 값**이었고, 엄격히 세면 지체 5 = 대기열 5. 32편 전체로는 대기열 14가 가장 많음. GESA는 (b)+(c)로 정정.
  - **우리 설계도 결정 간격이 가변**(연장 Δt / 전환 후 20·10초) — R13에서 지적한 문제가 우리에게도 작은 형태로 있음.
- **생각의 흐름**: "가장 많이 쓴 것"을 그대로 적용하면 세는 방법에 따라 지체 또는 대기열이 1편 차이로 바뀜 → 빈도는 후보를 둘로 좁히는 데까지만 쓰고, 둘 사이는 편람 우선 규칙(기준서)과 보고된 문제로 판단. 지체의 문제는 구현·평가로 대응 가능하지만 대기열의 문제(긴 최대 대기)는 소수 이동류인 좌회전에 불리. Δt는 값을 정하기 전에 할인을 초 단위로 바꾸면 가변 간격 문제와 민감도 실험의 γ 혼입이 한 번에 풀림. 실행 수는 §6-#27 선별 기준 3으로 20초 후보를 뺌.
- **결정** (사용자 "나머지 다 기록"): 🟢 가중합 🔵 근거 정리(II1), 🟢 지체 보상 구현 주의(II3), 🟢 초 단위 할인(II4), 🟢 Δt {5, 10, 15}초·민감도 시드 3·81회(II5), 확보 후보 추가(II6), 빈도 재집계·정정 기록. 보상 최종 선택(II2)은 권장(지체)까지 기록하고 🟡.
- **우리 해석·추론으로 표시한 것**: 정지 횟수 가중이 독립 교차로에 해당하지 않는다는 판단, 결정 간격 20·10초 계산, γ_s^E 지수 형태 선택과 근사 비교, 20초 제외, 대기열 문제가 좌회전에 불리하다는 판단, R4 빈 도로 사례의 일반화.
- **남은 질문**: 보상 = 지체 / 주 지표 = 평균 지체 확정, 보상 형태(차분형 vs 절대형)·정규화, 내다보는 시간(초) 값, Zheng 2019·Touhbi 2017 원문 확인 여부.

### #32. 보상과 주 지표 확정 — 지체 (2026-12-02)
- **질문**: §6-#31의 권장("보상 = 지체(time loss), 주 지표 = 차량당 평균 지체")에 사용자 — "오케이 그럼 이걸로 하자. 기록해줘".
- **근거 요약**: 빈도는 지체와 대기열이 동률(단일 항 5 : 5)이라 후보를 둘로 좁히는 데까지만 사용 → 기준서(RX-6 74·89쪽, R1 3-14쪽)가 지체를 가리킴 → 지체의 보고된 문제(R22 보상 해킹, R26 소수 이동류 손해)는 구현(step마다 누적)과 평가(이동류별 분해)로 대응 가능, 대기열의 문제(R17 긴 최대 대기)는 소수 이동류인 좌회전에 불리(우리 판단).
- **결정**: 🟢 보상 = 지체(time loss), 🟢 주 지표 = 차량당 평균 지체(전체 차량, SUMO time loss), 평균 대기시간은 보조 지표.
- **우리 해석·추론으로 표시한 것**: R1의 교통량 가중 평균 = 차량당 평균이라는 해석, 대기열 문제가 좌회전에 불리하다는 판단.
- **남은 질문**: 보상 형태(차분형 vs 절대형)·정규화 방식, 제곱형(공정성, R24) 여부, 진입 지연 포함 여부(시험 실행), 보조 지표 목록, 내다보는 시간(초) 값.

# 어린이대공원역 사거리 실제 C-ITS 1672 4현시 DQN 3종 비교 (Branch `1207` 최종)

현행 서울시 C-ITS 1672 4현시 교차로(`북→남→동→서` 고정 순서, 법정 최소녹색 `31/30/34/35초`, 황색 `4초`, 서 전적색 `1초`, 서울시 MAP 차로 구성)에서 **고정신호 vs 감응식(5초·3초) vs 순수 `DQN` · `Double DQN` · `Dueling DQN` 3종**을 **출근(`AM`) · 퇴근(`PM`) · 새벽(`NIGHT`)** 전 시간대에 걸쳐 독립 5시드(`42–46`, 60에피소드, Polyak soft target + 3600초 전구간 검증 + Safe-RL V2I 쉴드)로 통제 비교한 최종 재현 패키지입니다.

* **전체 결과·차트·논문 근거 보고서**: [results_dqn_v2/DQN_V2_최종보고서.md](results_dqn_v2/DQN_V2_최종보고서.md)
* **현장 설계·규격 통합 문서**: [docs/어린이대공원역_DQN_통합작업문서.md](docs/어린이대공원역_DQN_통합작업문서.md)

---

## 1. 다른 컴퓨터에서 똑같이 실행하기 (환경 설치)

### ① 저장소 브랜치 `1207` 받기
```bash
git clone -b 1207 https://github.com/yoonhb7/RL.git
cd RL/experiments/sejong-field-4phase-dqn
```

### ② Python 3.10+ 가상환경 생성 및 패키지 설치
```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Windows (CMD):
.\.venv\Scripts\activate.bat
# macOS / Linux:
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```
> * `eclipse-sumo==1.28.0`이 SUMO 실행 파일(`sumo`, `sumo-gui`, `netconvert`)을 함께 설치합니다.
> * `libsumo`가 없는 환경에서는 코드가 자동으로 `traci` 백엔드로 전환되어 실행됩니다.
> * 사전 빌드된 도로망(`intersection_4phase.net.xml`)과 **학습 완료된 45개 V2 최종 DQN 모델(`results_dqn_v2/models/`)**이 포함되어 있어, 설치 직후 바로 시뮬레이션·평가를 실행할 수 있습니다.

---

## 2. 바로 실행 명령어

### ① 원클릭 SUMO-GUI 시뮬레이션 + 자동 성적표 확인
* **Windows**: 루트 또는 이 폴더의 `START_DQN_V2.cmd` 더블클릭
* **공통 CLI (Windows / macOS / Linux)**:
  ```bash
  python -X utf8 dqn_v2_study.py menu
  ```
  * 시간대(`1=출근 / 2=퇴근 / 3=새벽`), 정책(`1=DQN / 2=Double DQN / 3=Dueling DQN / 4=현행 고정 / 5=감응 3초`), 미사용 시험 시드(`8101~8105`), GUI 여부를 선택하면 시뮬레이션 종료 후 통합 성적표가 출력·저장됩니다.

### ② 미사용 시험 시드(`8101–8105`) + 강건성 6종 전체 576회 재평가
```bash
python -X utf8 dqn_v2_study.py eval --workers 6
```
* 결과 저장: `results_dqn_v2/evaluation/` (`summary_dqn_v2_ci.json`, `evaluation_dqn_v2_all.csv`, `fig1_dqn_v2_main.png`, `fig2_dqn_v2_robustness.png`)

### ③ 45개 모델(`DQN / Double / Dueling × AM / PM / NIGHT × 5시드 42–46`) 처음부터 재학습
```bash
python -X utf8 dqn_v2_study.py train --episodes 60 --workers 6
```

### ④ 포화교통류율(D-4) 및 워밍업(D-5) 진단 단독 실행
```bash
python -X utf8 field_env.py
```

---

## 3. V2 DQN 3종 본평가 핵심 결과 (독립 5시드 `42–46` × 미사용 시험 시드 `8101–8105`, 95% CI)

> 전 33개 시험 셀 `demand_sha256` 100% 일치 · 충돌 0 · 텔레포트 0 · 미도착 0 · 미횡단 0 · Safe-RL 쉴드 개입률 `1.0~6.6%` (`Double` 퇴근 `1.9%`, 새벽 `1.0%`)

| 시간대 | 지표 | 현행 고정 | 감응 5초(기존) | 감응 3초(정렬) | DQN | **Double DQN** | **Dueling DQN** |
|---|---|---:|---:|---:|---:|---:|---:|
| **출근 (AM)** | 인원 지체 (↓) | 107.8 ± 15.7 | 88.7 ± 10.0 | 85.9 ± 4.0 | 95.5 ± 20.5 | **82.1 ± 3.4** (`vs감응3초 낫다`) | **80.9 ± 0.8** 🏆 (`vs감응3초 낫다`) |
| | 차량 / 보행 (↓) | 111.7 / 73.0 | 87.5 / 99.2 | 84.5 / 98.7 | 97.3 / 79.1 | **82.4 / 79.5** | **80.8 / 81.5** |
| **퇴근 (PM)** | 인원 지체 (↓) | 150.9 ± 24.1 | 86.6 ± 7.0 | 83.4 ± 5.3 | 80.6 ± 8.8 | **76.5 ± 1.5** 🏆 (`vs감응3초 낫다`) | 83.4 ± 17.1 |
| | 차량 / 보행 (↓) | 159.6 / 75.3 | 86.7 / 85.3 | 82.3 / 93.1 | 81.3 / 74.3 | **76.9 / 72.7** (고정보다 짧음!) | 84.5 / 74.4 |
| **새벽 (NIGHT)** | 인원 지체 (↓) | 72.7 ± 3.2 | 66.9 ± 1.9 | 65.0 ± 1.2 | **62.9 ± 0.6** 🏆 (`vs감응3초 낫다`) | **63.3 ± 0.2** (`vs감응3초 낫다`) | **63.1 ± 0.6** (`vs감응3초 낫다`) |
| | 차량 / 보행 (↓) | 72.7 / 66.2 | 67.0 / 64.0 | 64.9 / 71.9 | **62.8 / 64.3** | **63.2 / 68.2** | **63.1 / 65.6** |

* **`Double DQN`**이 출근(`−3.8초`)·퇴근(`−6.9초`)·새벽(`−1.7초`) **전 시간대에서 고정·감응 5초·감응 3초를 95% CI 기준으로 모두 통계적 완승**했습니다.

---

## 4. 폴더 구성
```text
experiments/sejong-field-4phase-dqn/
├── README.md                        # 본 재현 가이드
├── requirements.txt                 # 재현용 고정 패키지 목록
├── START_DQN_V2.cmd                 # Windows 원클릭 V2 DQN 3종 시뮬레이터
├── dqn_v2_study.py                  # V2 DQN 3종(DQN/Double/Dueling) 학습·576회 평가·GUI 메뉴
├── smdp_env.py                      # 40D V2I 구역 상태·HCM 인원 통합 지체·Jain 형평성 지표
├── field_env.py                     # 수요 생성기(demand_sha256)·D-4/D-5 진단·V1 환경
├── field_net.py                     # 서울시 MAP + C-ITS 1672 4현시 SUMO 도로망 생성기
├── intersection_4phase.net.xml      # 사전 생성·검증된 실제 4현시 교차로 도로망
├── landmarks.py                     # SUMO-GUI 캠퍼스 랜드마크·보행자 시각화 레이어
├── field_study.py                   # 기존 V1(5초 35D) 비교용 코드
├── docs/
│   └── 어린이대공원역_DQN_통합작업문서.md
├── results_dqn_v2/
│   ├── DQN_V2_최종보고서.md           # V2 최종 보고서 (논문 근거·표·차트)
│   ├── dqn_v2_final_report.md       # 동일 영문 파일명 사본
│   ├── train_summary.json           # 45개 모델 학습 요약 (상대경로)
│   ├── models/                      # 학습 완료된 45개 모델 체크포인트(.pt) + train_log.csv
│   └── evaluation/                  # 576회 평가 CSV/JSON + 본평가·강건성 차트 PNG
└── results/
    └── evaluation/                  # V1(5초) 비교 기준 평가 JSON/CSV/차트
```

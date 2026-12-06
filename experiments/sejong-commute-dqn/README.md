# 어린이대공원역 사거리 · 시간대별 DQN 평가

출근(08–09시), 퇴근(18–19시), 새벽(01–02시)의 같은 차량·보행 수요에 고정시간, 감응식, DQN·Double DQN·Dueling DQN을 적용한다. 학습·평가·화면 재생에는 2026년 10월 서울시 자료를 반영한 도로망을 사용한다. 아래의 66회 시범 결과와 PDF는 차로를 수정하기 전의 기록이다.

- [시간대별 평가표](results/time-of-day-performance/evaluation.html) · [실행별 원자료](results/time-of-day-performance/episodes.json)
- [팀 공유 PDF](TEAM_BRIEF.pdf)
- [TOPIS에서 추출한 속도](../sejong-topis-demand/topis_2026-10_weekday_4hours.csv) · [출퇴근 보정표](../sejong-topis-demand/calibration.csv) · [새벽 보정표](../sejong-topis-demand/night_speed_fit.csv)

[대기열 길이와 검지 범위 비교](../../documents/03_research-log/어린이대공원역_DQN_대기열길이와_검지범위_2026-12-05.md) · [전체 변경 이력](../../documents/03_research-log/어린이대공원역_DQN_변경이력.md) · [문헌별 원문 확인 범위](../../exa-results/어린이대공원역_DQN_원문_검토_2026-12-04.md)

## SSH 서버에서 실행

서버 프로젝트는 `/home/oper/osh/RL-Term-Project-GitHub`다. 기본 명령 `run.py benchmark`는 서울시 1672번 교차로의 북→남→동→서 직좌 동시 현시를 사용해 고정시간·감응식·DQN·Double DQN·Dueling DQN을 비교한다. 고정시간 신호는 출퇴근 170초, 새벽 150초 주기를 반복한다. [현시 입력표](field_signal_plan.csv) · [평일 신호 이력과 방향 매핑](../../documents/03_research-log/어린이대공원역_평일_고정신호_TOPIS_비교/분석.md)

| 시나리오 | 북 | 동 | 남 | 서 | 합계 (대/시) | 보행 (명/시) | 사용 |
|---|---:|---:|---:|---:|---:|---:|---|
| 출근 기본 | 1,280 | 1,000 | 560 | 560 | 3,400 | 480 | 학습·평가 |
| 퇴근 | 860 | 760 | 1,000 | 700 | 3,320 | 480 | 학습·평가 |
| 새벽 | 900 | 940 | 360 | 160 | 2,360 | 24 | 학습·평가 |
| 출근 대체 | 1,280 | 1,000 | 560 | 180 | 3,020 | 480 | 평가 전용 |

수요는 1시간에 걸쳐 발생한다. AM 두 조건은 같은 시드에서 같은 북·동·남 차량과 보행자를 사용한다. 대체안은 기본안의 서측 차량을 추출한 뒤 기존 상류 신호 규칙으로 방출 시각을 다시 계산한다. 출근·새벽에는 서측 상류 방출과 중간 신호를 적용하고, 퇴근은 기존 단일교차로 보정 환경을 쓴다. 서측 상류에서 직진으로 유입되는 비율 100%, 보행량과 보행 집중 도착은 시나리오 가정이다. [시간대별 유입량](field_demand.csv) · [수요 보정과 독립 날짜 검증](../../documents/03_research-log/어린이대공원역_시간대별_유입량_재보정_2026-10/분석.md) · [서측 신호와 가정](../../documents/03_research-log/어린이대공원역_서측_상류신호_재보정_2026-10/분석.md)

네 적응 제어기는 5초마다 현시를 유지하거나 다음 방향으로 전환한다. 차량 북·남·동·서의 직진과 좌회전이 함께 켜질 때 각각 서·동·북·남 횡단보도 한 곳에 보행 진입을 연다. 보행 시작 전 대기와 G·P를 포함한 최소 녹색은 북 31·남 30·동 34·서 35초다. 최대 녹색은 시간대별 대표 신호 녹색의 1.25배를 올림한 값이다. 황색 4초와 서측 뒤 전적색 1초는 모두 공통이다. [관측 신호시간](field_signal_plan.csv) · [시간 후보 검증](../../work/sejong-upstream-validation/selection.csv)

상태 27개는 정지선 앞 0–100m에 있는 정지·전체 차량, 횡단보도별 대기 인원·최장 대기, 현시와 타이머, 상류 100–200m의 정지 차량이다. 서측 상류 검지는 139.90m에서 끝난다. 센서와 보행 대기는 1초마다 갱신하며 정책은 5초마다 읽는다. 감응식은 정지선 1m 전 가상 E1의 검지 공백과 차량·보행 호출을 확인한다. 각 시간대의 설정은 실행 폴더 inputs 아래의 area.add.xml, passage.add.xml, sensor_plan.json에 저장된다. 전체 링크 정지차량은 학습 비용과 분석에 쓴다. [센서 배치와 오분류 교정](../../documents/03_research-log/어린이대공원역_DQN_검지_환경과_재검증_2026-12-05.md) · [현재 상태와 보상](detector_control.py)

서버 프로젝트 최상위에서 다음 명령으로 학습·평가를 재현한다. 결과 폴더에는 새 이름을 지정할 수 있다.

```bash
.venv/bin/python experiments/sejong-commute-dqn/run.py benchmark --episodes 48 --train-seeds 42 43 44 --demand-seeds 7301 7302 7303 --workers 11 --out work/sejong-explicit-sensors-repeat
```

준비 300초는 모두 동일한 고정신호를 쓰고, 3,600초의 수요 입력 뒤 최대 2,400초 더 정리한다. 모든 정책에 같은 수요 XML과 SUMO 시드를 적용하며, 수요 해시와 준비 종료 상태를 비교한다. 결과에는 네 방향의 구간속도와 통과 대수, 시간 내 목적지 도착, 미삽입 및 삽입 지연, 횡단보도 대기와 충돌 관련 결과가 들어 있다. [평가 CSV](../../work/sejong-explicit-sensors-20261205/evaluation.csv) · [실험 설정](../../work/sejong-explicit-sensors-20261205/config.json)

화면 재생은 `run.py view --policy rule --period am --am-west 180` 또는 `run.py view --period am --model work/sejong-explicit-sensors-20261205/double-42/model.pt`로 실행한다. 이전 23개 상태·보행 계수 2의 4현시는 `benchmark --field-v3`로 재현한다. 직전의 27개 상태와 전체 접근로 관측은 `benchmark --field-v5`에서 재현한다. GUI는 체크포인트를 열 때 저장된 상태·시간 설정을 확인한다.

### 대기열을 반영한 검지 범위 비교

`benchmark --queue-tail-sensors`는 북 1,150m·동 725m·남 873m까지 상류 정지차량을 읽는다. 기준은 본 교차로 정지선이다. 세 시간대에 같은 위치를 사용하고, 서측 상류 구간은 139.90m에서 끝난다. 위 학습·평가 명령에 이 옵션을 추가하고 새 출력 폴더를 지정한다. 확장 배치 모델을 재생할 때는 `view --model work/sejong-queue-range-extended-20261205/double-42/model.pt`에 원하는 시간대와 수요 시드를 지정한다. 측정 절차와 분석의 재현 명령은 상세 기록에 있다. [거리 선정 근거와 내역](../../documents/03_research-log/어린이대공원역_DQN_대기열길이와_검지범위_2026-12-05.md) · [정책별 비교표](../../work/sejong-queue-range-extended-20261205/comparison/summary.csv)

### 고정신호 보정과 과거 실험 재현

화양시장의 차량 방출과 서측 중간 신호를 반영한 출근·새벽 실험은 서버 프로젝트 최상위에서 `.venv/bin/python experiments/sejong-commute-dqn/run_west_signal.py --profile candidate --out work/west-replay-new`로 재현한다. 기존 대수를 유지한 비교는 `--profile same-volume`이다. [가정·11월 검증](../../documents/03_research-log/어린이대공원역_서측_상류신호_재보정_2026-10/분석.md)

현재의 현장 기반 고정신호는 `site-fixed`다. 시간대별 네 방향에서 관측된 순서와 지속시간을 사용한다. [프로그램 입력표](field_signal_plan.csv) · [5일 원자료와 실행 결과](../../documents/03_research-log/어린이대공원역_평일_고정신호_TOPIS_비교/분석.md)

서버 프로젝트 최상위에서 다음 명령으로 세 시간대 기준선을 다시 실행할 수 있다.

```bash
.venv/bin/python experiments/sejong-commute-dqn/time_of_day_pilot.py --policy site-fixed --ped-entry protected --seeds 1001 1002
```

결과는 `experiments/sejong-commute-dqn/results/time-of-day-site-fixed-protected-calibrated/` 아래 시간대별로 저장된다. `--out`으로 별도 위치를 지정할 수 있다. 화면에서 볼 때는 `run.py view --policy site-fixed --period am`을 같은 프로젝트 Python으로 실행한다. `pm`은 퇴근, `night`는 새벽이다. `--ped-entry combined`는 후속 P까지 보행 진입을 여는 진단 옵션이다. 이 조건의 퇴근 한 실행에서 충돌·미도착이 발생했다. 예전 5단계 고정·감응식 점검은 `time_of_day_pilot.py --policy legacy-pair`로 구분한다. 기존 유입량은 현장 고정신호에서도 `--demand-profile original`로 재현할 수 있다. 시간대별 기준선 실행기의 속도표는 기존과 같이 10월 20일치 평일 평균과 대조한다. 보정일과 검증일을 나눈 표는 아래 실행 결과에서 확인할 수 있다.

유입량 탐색과 독립 검증을 다시 수행할 때는 서버 프로젝트 최상위에서 `.venv/bin/python experiments/sejong-commute-dqn/calibrate_field_demand.py --out work/sejong-demand-refit-repeat`를 실행한다. [실행 입력](field_demand.csv) · [5일의 날짜별 검증](../../work/sejong-demand-refit-202610/daily_comparison.csv)


### 중간발표 수요를 사용한 별도 동작 확인

다음은 이미 완료한 실행의 재현 명령이다. 세 수요는 중간발표에서 가정한 3,000대/시 용량의 50·70·90%다.

```bash
cd /home/oper/osh/RL-Term-Project-GitHub
.venv/bin/python experiments/sejong-commute-dqn/run.py benchmark --demand-only --episodes 3 --train-seeds 42 --demand-seeds 1001 1002 --workers 3 --out work/sejong-demand-pilot
```

`--demand-only`는 출근 후보에서 가져온 북·동·남·서 **비율**을 1,340:1,340:1,380:560으로 고정한다. 직진·좌·우회전 확률은 75/15/10%, 보행은 네 횡단보도 합계 480명/시이며 각 횡단보도에 120명을 배정한다. 균등 시간 분포에서 도착 시각을 뽑으며, 같은 평가 시드에서 보행자별 예정 시각과 횡단 경로는 세 차량 수요 모두 동일하다. 회전의 실제 표본 비율은 실행마다 다를 수 있다. 차량 출발 예정 총량만 네 방향 합계 1,500·2,100·2,700대/시로 바꾼다.

세 DQN은 각자 세 수준을 섞어 같은 보상 A로 학습하고, 각 수준을 별도의 수요 시드에서 평가한다. 같은 수준과 시드에서 고정시간·감응식·세 DQN이 받은 차량과 보행 경로 파일의 SHA-256이 일치하는지 검사한다. `config.json`에는 실험 조건, `evaluation.csv`에는 방향별 SUMO 속도·처리량·평균 대기열·보행 대기 P95·미도착 및 미횡단 수가 들어간다. 속도는 매초 해당 접근로에 있던 차량의 평균을 차량 수로 가중한 값이다. [실행 코드](run.py) · [수요 생성](scenario.py)

서버에서 학습 시드 42로 모델당 3에피소드, 평가 시드 1001·1002로 30회 동작을 확인했다. 준비 300초와 본 평가 3,600초를 사용했다. 지역 본실험에서는 재보정한 세 시간대에 대해 별도 검증 수요에서 학습량을 정하고 여러 학습 시드로 반복한다. 이전 실행 결과가 있는 폴더에는 새 실험을 덮어쓰지 않으므로 `--out`에 새 이름을 지정한다. [서버의 동작 확인 결과](../../work/sejong-demand-check-20261204/evaluation.csv) · [연구 설계와 보정 범위](../../documents/03_research-log/어린이대공원역_DQN_연구_논의_총정리_2026-12-04.md#firstexp)

차로 길이를 수정한 뒤에는 `.venv/bin/python experiments/sejong-commute-dqn/run.py build`로 도로망을 다시 만들고, `.venv/bin/python -m pytest -q tests`로 검사한다. 화면을 표시할 수 있는 SSH 연결에서는 `.venv/bin/python experiments/sejong-commute-dqn/run.py view --policy rule --period am --volume 2100 --pattern even`으로 감응식 주행을 볼 수 있다.

## 도로망과 기존 5현시 실험의 상태 측정

방향은 차량이 교차로에 들어오는 쪽이다. 두 거리 열은 2026년 10월 서울 TOPIS 원자료의 방향별 ‘거리’다. 차로 순서는 운전자 기준 오른쪽에서 중앙선 쪽이다. [TOPIS 도로별 일자별 통행속도](https://topis.seoul.go.kr/refRoom/openRefRoom_1.do?tab=velocityDaily) · [서울시 차로 MAP](https://t-data.seoul.go.kr/dataprovide/trafficdataviewfile.do?data_id=10145) · [차로 간 연결](https://t-data.seoul.go.kr/dataprovide/trafficdataviewfile.do?data_id=10146)

| 진입 방향 | 진입 링크 ID · 거리 | 반대 방향 진출 링크 ID · 거리 | 진입 차로 구성 | 정지선에서 가능한 이동 |
|---|---|---|---|---|
| 북 · 군자역 | 1040014200 · 1,194m | 1040014300 · 1,198m | 3차로, 마지막 50.13m는 4차로 | 우 / 직 / 직 / 좌 |
| 동 · 구의사거리 | 1040013100 · 1,032m | 1040013000 · 1,035m | 3차로 | 직·우 / 직 / 좌 |
| 남 · 건대입구역 | 1040012100 · 873m | 1040012000 · 877m | 3차로 | 직·우 / 직·좌 / 좌 |
| 서 · 화양삼거리 | 1040013400 · 334m | 1040013500 · 336m | 3차로, 마지막 42.85m는 4차로 | 직·우 / 직 / 직·좌 / 좌 |

서울시 C-ITS 교차로 1672의 2026-10-20 등록 자료에서 북쪽 41번 차로와 서쪽 24번 차로의 첫 노드는 정지선 쪽 위치를 정한다. 두 번째 노드부터 마지막까지 각 이동량의 평면 거리 합을 cm에서 m로 환산하면 각각 50.126m, 42.853m다. 인접한 북쪽 42~44번은 약 174m, 서쪽 21~23번은 약 93m까지 기록돼 있다. 모형은 두 짧은 차로의 기록 끝을 추가 차로가 열리는 위치로 사용한다. 도로 폭이 서서히 넓어지기 시작하는 지점과 실제 대기 공간의 길이는 현장 확인 대상이다. 동·남쪽은 별도 확장 위치가 확인되지 않아 각 링크 3차로로 구현했다. [서울시 차로 노드 좌표](https://t-data.seoul.go.kr/dataprovide/trafficdataviewfile.do?data_id=10147) · [ITE MAP 좌표 설명 §3.3.3.4.1.11–15](https://www.ite.org/ITEORG/assets/File/CTI%204501%20ConOps%20Final.pdf#page=109) · [모형 입력값과 원본 좌표](site_geometry.py)

네 방향 모두 진출은 3차로다. 정지선에서 서울시 자료의 19개 차로 간 연결을 사용한다. 북쪽 상류의 바깥 차로에서 우회전 차로로, 서쪽 상류의 안쪽 차로에서 좌회전 차로로 진입할 수 있다. 모형에서는 TOPIS 진입 링크 거리를 상류 유입 경계부터 정지선까지 배정했다. SUMO의 분기 연결부 0.10m까지 포함해 진행 경로별 진입 거리 합이 표와 일치한다. 교차로 내부 이동 거리는 별도로 계산한다. 도로 축과 주변 지형은 도식화했고 신호 제어 대상은 어린이대공원역 사거리 한 곳이다.

상태의 차량 수·대기열과 속도 평가는 상류, 분기 연결부, 정지선 앞을 모두 포함한다. 차량 상태는 점유한 차로로 집계한다. 남북·동서 각각에서 좌회전으로만 이어지는 차로를 한 묶음으로, 직진·우회전·겸용 차로를 다른 묶음으로 센다. 예를 들어 서쪽 직진·좌회전 겸용 차로의 차량은 일반 묶음에 한 번만 더한다. 따라서 좌회전 묶음은 좌회전 전용 연결의 점유량이며, 겸용 차로 안의 좌회전 예정 차량 수는 별도로 관측하지 않는다. 방향별 속도는 매초 구간에 있는 차량 수로 평균속도를 가중한다. 기존 수요 후보와 회전 비율은 입력 가정이며, 새 도로망을 기준으로 시간대별 속도 재현도를 다시 평가해야 한다.

SUMO 1.28.0에서 수요 시드 1001로 고정시간 신호를 확인했다. 준비 5분, 수요 입력 1시간, 정리 최대 40분 기준으로 평가 차량 중 미도착은 출근 84/4,620대, 퇴근 258/5,220대, 새벽 0/3,840대였다. 세 실행 모두 충돌, 차량 강제 이동, 미횡단 보행자는 0이었다. 이 수치는 기존 수요 후보 한 세트를 넣은 실행 결과다.

현장 조사로 정지선부터 추가 차로 시작점까지 측정하면 `site_geometry.py`의 해당 방향에 `surveyed_pocket_m`을 미터 단위로 설정하고 `run.py build`를 실행한다. 원본 좌표를 보존하면서 새 길이가 주행 거리, 차로 분기점, 화면 표시와 후속 학습에 적용된다. 접근로 전체 길이는 같은 파일의 `inbound_m`과 `outbound_m`에서 관리한다.

## 이전 도로망의 시범 평가 결과 · 66회

| 제어기 | 출근 통행시간 (초) | 퇴근 처리량 (대/시) | 퇴근 정리 후 미도착 (대) | 새벽 정지 대기 (초/대) |
|---|---:|---:|---:|---:|
| 고정시간 | 763.5 | 3,774.0 | 0.0 | 369.9 |
| 감응식 | 795.5 | 3,767.5 | 0.0 | 409.6 |
| DQN | — | 4,053.0 | 59.2 | — |
| Double DQN | — | 4,106.7 | 11.5 | — |
| Dueling DQN | 655.8 | 3,840.7 | 20.2 | 326.3 |

정리 후 미도착이 있는 실행이 하나라도 있으면 해당 제어기의 전체 통행시간·정지 대기를 공란으로 표시한다. Dueling DQN의 새벽 최장 보행 대기는 220초이고 감응식은 190초였다. 퇴근 Double DQN은 감응식보다 처리량이 약 9% 많았고 6회 중 4회에서 미도착 차량이 남았다. 방향별 속도, 보행 지표와 모든 실행 수치는 위의 평가표에서 확인할 수 있다.

## Windows에서 바로 보기

이 폴더의 `START_SIMULATION.cmd`는 현장 4현시 모델을 재생한다. 서버 검증 위치에 Double DQN 체크포인트가 있으면 이를 쓰고, 처음에는 감응식으로 재생한다. `START_EVALUATION.cmd`는 최신 4현시 검증 CSV를 열며 `--run`으로 새 폴더에 학습·평가를 다시 실행한다. 과거 HTML 평가표는 `--legacy`로 연다.

## 기존 학습 조건의 모델을 새 도로망에서 학습하고 시간대별 후보로 평가하기

Python 3.12 환경에서 아래 패키지를 설치한다. 기본 평가에는 `libsumo`가 필요하며 SUMO GUI 재생에는 SUMO 설치와 `SUMO_HOME` 또는 PATH 설정이 필요하다.

```powershell
python -m pip install -r requirements-verified.txt libsumo==1.28.0
python -X utf8 experiments/sejong-commute-dqn/run.py build
python -X utf8 experiments/sejong-commute-dqn/run.py benchmark --legacy --out experiments/sejong-commute-dqn/results/commute-cits-202610
python -X utf8 experiments/sejong-commute-dqn/time_of_day_evaluation.py
```

위 명령은 저장소 루트에서 실행한다. 생성한 도로망도 저장소에 포함되어 있다. 학습 전 고정시간·감응식만 실행하려면 `python experiments/sejong-commute-dqn/time_of_day_pilot.py --seeds 1001`을 사용한다. 이전 체크포인트는 도로망 식별값이 달라 새 평가에서 거부된다. 시간대별 평가는 기본 학습 시드 42·43·44와 수요 시드 1001·1002로 66회 실행되며, 결과는 `results/time-of-day-performance-cits-202610`에 저장된다. 비교할 시간대와 시드, 작업자 수, 별도 결과 폴더를 지정할 수 있다.

```powershell
python -X utf8 experiments/sejong-commute-dqn/time_of_day_evaluation.py --period night --train-seeds 42 --demand-seeds 1001 --workers 2 --out results/local/sejong-night
```

이미 저장된 원자료로 표만 다시 만들 수도 있다.

```powershell
python -X utf8 experiments/sejong-commute-dqn/evaluation_table.py experiments/sejong-commute-dqn/results/time-of-day-performance/episodes.json
```

평균 통행시간·정지 대기·정지 횟수는 평가 차량이 모두 도착한 경우에 제시한다. 처리량은 평가 1시간에 도착한 차량 수다. 정리 뒤 미도착 차량과 보행 대기 P95·최댓값을 함께 확인한다. TOPIS 비교는 속도 재현 오차이며, 정책의 개선 효과는 같은 SUMO 수요의 감응식과 비교한다.

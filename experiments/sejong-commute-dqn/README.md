# 어린이대공원역 사거리 · 시간대별 DQN 평가

출근(08–09시), 퇴근(18–19시), 새벽(01–02시)의 같은 차량·보행 수요에 고정시간, 감응식, DQN·Double DQN·Dueling DQN을 적용한다. 현재 결과는 기존 보상 A 체크포인트의 시범 평가다. 팀에서 설계한 새 차량 장기 지체 보상과 통합 모형 재보정은 본실험에 반영할 예정이다.

- [시간대별 평가표](results/time-of-day-performance/evaluation.html) · [실행별 원자료](results/time-of-day-performance/episodes.json)
- [팀 공유 PDF](TEAM_BRIEF.pdf)
- [TOPIS에서 추출한 속도](../sejong-topis-demand/topis_2026-10_weekday_4hours.csv) · [출퇴근 보정표](../sejong-topis-demand/calibration.csv) · [새벽 보정표](../sejong-topis-demand/night_speed_fit.csv)

## 시범 평가 결과 · 66회

| 제어기 | 출근 통행시간 (초) | 퇴근 처리량 (대/시) | 퇴근 정리 후 미도착 (대) | 새벽 정지 대기 (초/대) |
|---|---:|---:|---:|---:|
| 고정시간 | 763.5 | 3,774.0 | 0.0 | 369.9 |
| 감응식 | 795.5 | 3,767.5 | 0.0 | 409.6 |
| DQN | — | 4,053.0 | 59.2 | — |
| Double DQN | — | 4,106.7 | 11.5 | — |
| Dueling DQN | 655.8 | 3,840.7 | 20.2 | 326.3 |

정리 후 미도착이 있는 실행이 하나라도 있으면 해당 제어기의 전체 통행시간·정지 대기를 공란으로 표시한다. Dueling DQN의 새벽 최장 보행 대기는 220초이고 감응식은 190초였다. 퇴근 Double DQN은 감응식보다 처리량이 약 9% 많았고 6회 중 4회에서 미도착 차량이 남았다. 방향별 속도, 보행 지표와 모든 실행 수치는 위의 평가표에서 확인할 수 있다.

## Windows에서 바로 보기

저장소를 내려받아 최상위 `START_EVALUATION.cmd`를 더블클릭하면 함께 제공한 평가표가 기본 브라우저에 열린다. 이때는 Python·SUMO 설치가 필요 없다. CMD에서 `R`을 누르면 기존 보상 A 모델로 다시 평가하고, 끝나면 갱신된 표를 연다. GitHub 파일 미리보기에서 HTML을 볼 수 없으면 저장소를 내려받아 CMD나 HTML 파일을 연다.

## 다시 평가하기

Python 3.12 환경에서 아래 패키지를 설치한다. 기본 평가에는 `libsumo`가 필요하며 SUMO GUI 재생에는 SUMO 설치와 `SUMO_HOME` 또는 PATH 설정이 필요하다.

```powershell
python -m pip install -r requirements-verified.txt libsumo==1.28.0
python -X utf8 experiments/sejong-commute-dqn/time_of_day_evaluation.py
```

기본값은 학습 시드 42·43·44와 수요 시드 1001·1002를 사용한 66회다. 비교할 시간대와 시드, 작업자 수, 별도 결과 폴더를 지정할 수 있다.

```powershell
python -X utf8 experiments/sejong-commute-dqn/time_of_day_evaluation.py --period night --train-seeds 42 --demand-seeds 1001 --workers 2 --out results/local/sejong-night
```

이미 저장된 원자료로 표만 다시 만들 수도 있다.

```powershell
python -X utf8 experiments/sejong-commute-dqn/evaluation_table.py experiments/sejong-commute-dqn/results/time-of-day-performance/episodes.json
```

평균 통행시간·정지 대기·정지 횟수는 평가 차량이 모두 도착한 경우에 제시한다. 처리량은 평가 1시간에 도착한 차량 수다. 정리 뒤 미도착 차량과 보행 대기 P95·최댓값을 함께 확인한다. TOPIS 비교는 속도 재현 오차이며, 정책의 개선 효과는 같은 SUMO 수요의 감응식과 비교한다.

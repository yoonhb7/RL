"""Render a standalone evaluation report from saved episode results."""

import argparse
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from statistics import mean
from uuid import uuid4


PERIOD_LABELS = {"am": "출근 08:00–09:00", "pm": "퇴근 18:00–19:00", "night": "새벽 01:00–02:00"}
POLICY_LABELS = {"fixed": "고정시간", "rule": "감응식", "dqn": "DQN", "double": "Double DQN",
                 "dueling": "Dueling DQN"}
DIRECTIONS = {"N": "군자역", "E": "구의사거리", "S": "건대입구역", "W": "화양삼거리"}

CSS = """
:root{color-scheme:light;--ink:#1c2a35;--muted:#485d6c;--accent:#0d5864;--line:#d8e4ea;--pale:#edf6f5}
*{box-sizing:border-box}body{margin:0;background:#f3f7f8;color:var(--ink);font:15px/1.6 'Malgun Gothic',system-ui,sans-serif}
main{max-width:1320px;margin:auto;padding:32px 24px 52px}header,section,footer{padding:24px;background:#fff;border:1px solid var(--line);border-radius:12px}
h1,h2,h3{line-height:1.3;margin:0 0 12px}h1{font-size:29px;letter-spacing:-.045em}h2{font-size:24px}h3{font-size:16px;margin-top:20px}
p{margin:8px 0;color:var(--muted)}nav{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}a,button{color:var(--accent)}
nav a,button{border:1px solid var(--line);border-radius:6px;padding:4px 10px;background:#fff;text-decoration:none;font:inherit;cursor:pointer}
section,footer{margin-top:18px}.table{overflow:auto;max-width:100%}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
caption{text-align:left;color:var(--muted);padding-bottom:4px;font-size:13px}th,td{padding:8px 12px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
thead th{color:#fff;background:var(--accent);font-weight:600}th:first-child,td:first-child{text-align:left}tbody tr:nth-child(even){background:#f6f9fa}
tbody th{font-weight:600}tbody tr.reference{background:var(--pale)}.gap{color:#536670}.notice{background:var(--pale);border-left:3px solid var(--accent);padding:8px 12px}
footer ul{padding-left:22px}footer li{margin-bottom:5px}small{color:var(--muted)}
@media(max-width:640px){main{padding:12px}header,section,footer{padding:15px}h1{font-size:24px}th,td{padding:6px 8px}}
@page{size:A4 landscape;margin:12mm}
@media print{body{background:#fff}main{padding:0}nav{display:none}header,section,footer{border:0;break-inside:avoid;padding:12px}th,td{padding:5px 6px;font-size:10px}thead th{background:#fff;color:#000}}
"""


def average(rows, key):
    values = [row[key] for row in rows]
    return mean(values) if values and all(value is not None for value in values) else None


def number(value, digits=1, signed=False):
    if value is None:
        return '<span class="gap" aria-label="산출 불가">—</span>'
    return f"{value:{'+' if signed else ''},.{digits}f}"


def table(headers, rows, caption):
    header = "".join(f'<th scope="col">{label}</th>' for label in headers)
    lines = []
    for label, cells, reference in rows:
        columns = "".join(f"<td>{cell}</td>" for cell in cells)
        style = ' class="reference"' if reference else ""
        lines.append(f'<tr{style}><th scope="row">{label}</th>{columns}</tr>')
    return (f'<div class="table"><table><caption>{caption}</caption><thead><tr>{header}</tr></thead>'
            f'<tbody>{"".join(lines)}</tbody></table></div>')


def render_period(period, rows, observed):
    by_policy = defaultdict(list)
    for row in rows:
        by_policy[row["policy"]].append(row)
    speed_by_policy = {policy: [average(samples, f"{arm}_speed_kmh") for arm in DIRECTIONS]
                       for policy, samples in by_policy.items()}
    seen = list(observed[arm] for arm in DIRECTIONS)
    reference = speed_by_policy["rule"]
    real_gap = mean(abs(v - actual) for v, actual in zip(speed_by_policy["fixed"], seen))
    traffic_rows = []
    speeds = [("TOPIS 관측", [*(number(v, 2) for v in seen), number(mean(seen), 2), "—"], True)]
    for policy, label in POLICY_LABELS.items():
        samples = by_policy[policy]
        missing_runs = sum(row["unfinished_v"] > 0 for row in samples)
        vehicle_stats = [number(average(samples, key), digits) for key, digits in (
            ("att_s", 1), ("stop_wait_s", 1), ("stop_count", 2), ("throughput", 1), ("aql", 1),
            ("ped_p95_s", 1), ("uncrossed_p", 1))]
        worst_ped = (max(row["ped_max_s"] for row in samples)
                     if all(row["ped_max_s"] is not None for row in samples) else None)
        missing = f'{number(average(samples, "unfinished_v"))} <small>({missing_runs}/{len(samples)}회)</small>'
        traffic_rows.append((label, [str(len(samples)), *vehicle_stats, number(worst_ped, 0), missing],
                             policy == "rule"))
        directional = speed_by_policy[policy]
        overall = mean(directional) if all(value is not None for value in directional) else None
        delta = overall - mean(reference) if overall is not None and None not in reference else None
        speeds.append((label, [*(number(value, 2) for value in directional), number(overall, 2),
                              number(delta, 2, signed=True)], policy == "rule"))

    main_metric = "차량당 정지 대기" if period == "night" else "평균 통행시간"
    top = (f'<section id="{period}"><h2>{PERIOD_LABELS[period]}</h2><p>추정 차량 {rows[0]["vehicles"]:,}대/시 · '
           f'보행 가정 {rows[0]["people"]:,}명/시 · 우선 지표 <strong>{main_metric}</strong></p>')
    performance = table(["제어기", "실행", "평균 통행시간 (초)", "정지 대기 (초/대)", "정지 (회/대)",
                         "처리량 (대/시)", "평균 대기열 (대)", "보행 P95 (초)", "미횡단 (명)",
                         "최장 보행 대기 (초)", "정리 후 미도착 (대)"],
                        traffic_rows, "실행별 지표의 평균. 최장 보행 대기는 반복 중 가장 긴 값.")
    speed_table = table(["제어기", *DIRECTIONS.values(), "4방향 평균", "감응식 대비 변화"], speeds,
                        "진입로 속도 (km/h). 제어 효과는 동일 SUMO 수요의 감응식을 기준으로 계산.")
    return (top + "<h3>차량·보행 성과</h3>" + performance + "<h3>방향별 통행속도</h3>" + speed_table
            + f'<p>TOPIS 대비 고정시간의 방향별 평균 절대 오차 {number(real_gap, 2)} km/h</p></section>')


def write_report(data):
    payload = json.loads(data.read_text(encoding="utf-8"))
    notice = ("서울시 2026년 10월 차로 길이와 연결을 반영한 도로망에서 학습·평가한 결과."
              if "network_sha256" in payload else
              "차로 길이를 갱신하기 전에 학습한 정책과 도로망으로 실시한 시범 평가.")
    rows = payload["episodes"]
    periods = payload["periods"]
    sections = [render_period(period, [row for row in rows if row["period"] == period],
                              payload["observed_kmh"][period]) for period in periods]
    navigation = "".join(f'<a href="#{period}">{PERIOD_LABELS[period]}</a>' for period in periods)
    train_seeds = "·".join(str(s) for s in sorted({row["tr_seed"] for row in rows if row["tr_seed"] is not None}))
    demand_seeds = "·".join(str(s) for s in sorted({row["demand_seed"] for row in rows}))
    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>어린이대공원역 사거리 시뮬레이션 평가표</title>
<style>{CSS}</style></head><body><main><header>
<h1>어린이대공원역 사거리 시뮬레이션 평가표</h1>
<p>총 {len(rows)}회 · 기존 보상 A · 학습 시드 {train_seeds} · 수요 시드 {demand_seeds}</p>
<p class="notice">{notice}</p>
<nav aria-label="평가표 이동">{navigation}<a href="{escape(data.name)}" download>실행별 원자료 JSON</a><button onclick="print()">인쇄 · PDF 저장</button></nav>
</header>{''.join(sections)}<footer><h2>지표 읽는 법</h2><ul>
<li>평균 통행시간은 예정 출발부터 도착까지로 진입 전 대기를 포함한다. 정리 후 미도착이 있는 실행이 하나라도 있으면 해당 제어기의 전체 평균 통행시간·정지 지표는 공란이다.</li>
<li>정지 지표는 SUMO TripInfo의 <code>waitingTime</code>과 <code>waitingCount</code>를 사용한다. 진입 후 속도 0.1 m/s 이하의 정지 시간·발생 횟수 기준이다. <a href="https://sumo.dlr.de/docs/Simulation/Output/TripInfo.html">SUMO 정의</a></li>
<li>처리량과 속도는 평가 1시간에 측정했다. 정리 후 미도착은 이후 최대 40분을 더 실행한 시점의 평균 잔여 대수이며 괄호는 미도착이 발생한 실행 수다.</li>
<li>보행 P95는 실행별 95백분위의 평균이다. 미횡단 보행자가 남은 실행이 있으면 해당 제어기의 P95와 최장 대기는 공란이다.</li>
<li>같은 시간대·수요 시드에서 모든 제어기에 동일한 수요 파일을 적용했다. TOPIS와의 차이는 재현도, 감응식과의 차이는 현재 SUMO 모형 안에서의 정책 효과다.</li>
</ul></footer></main></body></html>"""
    target = data.with_name("evaluation.html")
    temporary = target.with_suffix(f".{uuid4().hex}.tmp")
    temporary.write_text(html, encoding="utf-8")
    temporary.replace(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    print(write_report(parser.parse_args().data))

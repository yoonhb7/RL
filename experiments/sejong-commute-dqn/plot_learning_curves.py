"""D-13: learning curves of a finished corridor study as one SVG (standard library only).

Row 1: training reward per episode (10-episode moving average), mean over training seeds with a
pointwise 95% t-band. Row 2: validation objective per checkpoint (vehicle mean delay + pedestrian
mean wait, the checkpoint-selection metric), same aggregation, with the fixed-time value dashed.
Colors: first three slots of the dataviz reference categorical palette (fixed order).
"""

import argparse
import csv
import math
from pathlib import Path
from statistics import mean, stdev

ALGOS = (("dqn", "DQN", "#2a78d6"), ("double", "Double DQN", "#eb6834"), ("dueling", "Dueling DQN", "#1baf7a"))
PERIODS = (("am", "출근"), ("pm", "퇴근"), ("night", "새벽"))
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
FONT = "Noto Sans CJK KR, Noto Sans KR, Malgun Gothic, sans-serif"


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def band(series):
    """Pointwise mean and 95% t half-width over equally long series."""
    out = []
    for values in zip(*series):
        m = mean(values)
        h = T975[len(values) - 1] * stdev(values) / math.sqrt(len(values)) if len(values) > 1 else 0.0
        out.append((m, h))
    return out


def moving(values, window=10):
    return [mean(values[max(0, i - window + 1):i + 1]) for i in range(len(values))]


def panel(x0, y0, w, h, xs, curves, title, ylabel, reference=None):
    """curves: list of (color, label, [(mean, half)]) on shared xs."""
    lo = min(m - e for _, _, c in curves for m, e in c)
    hi = max(m + e for _, _, c in curves for m, e in c)
    if reference is not None:
        lo, hi = min(lo, reference), max(hi, reference)
    pad = (hi - lo) * 0.06 or 1.0
    lo, hi = lo - pad, hi + pad
    sx = lambda x: x0 + (x - xs[0]) / (xs[-1] - xs[0]) * w
    sy = lambda y: y0 + h - (y - lo) / (hi - lo) * h
    parts = [f'<text x="{x0}" y="{y0 - 10}" font-size="13" fill="{INK}" font-weight="600">{title}</text>']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        y = sy(v)
        parts.append(f'<line x1="{x0}" x2="{x0 + w}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{x0 - 6}" y="{y + 4:.1f}" font-size="11" fill="{INK2}" text-anchor="end">{v:,.0f}</text>')
    for x in (xs[0], xs[len(xs) // 2], xs[-1]):
        parts.append(f'<text x="{sx(x):.1f}" y="{y0 + h + 16}" font-size="11" fill="{INK2}" text-anchor="middle">{x}</text>')
    parts.append(f'<text x="{x0 + w / 2}" y="{y0 + h + 32}" font-size="11" fill="{INK2}" text-anchor="middle">{ylabel}</text>')
    if reference is not None:
        y = sy(reference)
        parts.append(f'<line x1="{x0}" x2="{x0 + w}" y1="{y:.1f}" y2="{y:.1f}" stroke="{INK2}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        parts.append(f'<text x="{x0 + w - 4}" y="{y - 5:.1f}" font-size="11" fill="{INK2}" text-anchor="end">고정신호 {reference:,.0f}</text>')
    for color, _, c in curves:
        upper = " ".join(f"{sx(x):.1f},{sy(m + e):.1f}" for x, (m, e) in zip(xs, c))
        lower = " ".join(f"{sx(x):.1f},{sy(m - e):.1f}" for x, (m, e) in reversed(list(zip(xs, c))))
        parts.append(f'<polygon points="{upper} {lower}" fill="{color}" fill-opacity="0.14" stroke="none"/>')
    for color, _, c in curves:
        line = " ".join(f"{sx(x):.1f},{sy(m):.1f}" for x, (m, _) in zip(xs, c))
        parts.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>')
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", default="")
    args = parser.parse_args()
    study = args.study.resolve()
    evaluation = read(study / "evaluation.csv")
    w, h, gap_x, gap_y, left, top = 300, 170, 90, 95, 70, 90
    width, height = left + 3 * w + 2 * gap_x + 30, top + 2 * h + gap_y + 70
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
             f'font-family="{FONT}">', f'<rect width="100%" height="100%" fill="{SURFACE}"/>',
             f'<text x="{left}" y="28" font-size="16" fill="{INK}" font-weight="700">{args.title}</text>']
    lx = left
    for _, label, color in ALGOS:
        parts.append(f'<rect x="{lx}" y="44" width="14" height="4" rx="2" fill="{color}"/>')
        parts.append(f'<text x="{lx + 20}" y="50" font-size="12" fill="{INK}">{label}</text>')
        lx += 130
    parts.append(f'<text x="{lx}" y="50" font-size="12" fill="{INK2}">선: 학습 시드 5개 평균 · 띠: 95% 신뢰구간</text>')
    for j, (period, pname) in enumerate(PERIODS):
        x0 = left + j * (w + gap_x)
        train_curves, valid_curves, xs_t, xs_v = [], [], None, None
        for algo, label, color in ALGOS:
            seeds = sorted({p.name.rsplit("-", 1)[1] for p in study.glob(f"{period}-{algo}-*") if p.is_dir()})
            train, valid = [], []
            for s in seeds:
                folder = study / f"{period}-{algo}-{s}"
                t = read(folder / "training.csv")
                train.append(moving([float(r["total_reward"]) for r in t]))
                v = read(folder / "checkpoint_validation.csv")
                valid.append([float(r["delay_mean_s"]) + float(r["ped_mean_s"]) for r in v])
                xs_t = [int(r["episode"]) for r in t]
                xs_v = [int(r["episode"]) for r in v]
            if train:
                train_curves.append((color, label, band(train)))
                valid_curves.append((color, label, band(valid)))
        fixed = [float(r["delay_completed_mean_s"]) + float(r["ped_mean_s"]) for r in evaluation
                 if r["period"] == period and r["algorithm"] == "fixed"]
        parts += panel(x0, top, w, h, xs_t, train_curves, f"{pname} · 학습 보상", "에피소드 (10회 이동평균)")
        parts += panel(x0, top + h + gap_y, w, h, xs_v, valid_curves, f"{pname} · 검증 목표(초)",
                       "체크포인트 에피소드", reference=mean(fixed) if fixed else None)
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()

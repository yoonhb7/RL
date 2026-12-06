"""Learning curves of branch 1207 (DQN / Double DQN / Dueling DQN x AM / PM / night, 5 seeds).

y = episode return = sum of the per-step training reward over the 1,800 s training window
    (reward per step = -(sum over seconds of lane delay rate + pending + waiting peds) / 100).
    All training episodes have the same length, so the sum and the per-second mean differ only
    by the constant 18 (mean cost per second = -return / 18).
x = training episode (1-60).

Conventions taken from the literature (doc §9.19):
  - episode reward / cumulative reward per episode on y (Mao 2023 Fig. 8, Liang 2019 Fig. 7,
    Long 2022 Fig. 5, Bouktif 2023 Fig. 4),
  - smoothing with a moving window (RESCO 5 episodes, Bouktif 10, Long 20) -> 5 here,
  - several seeds as mean and band (RESCO: 5 seeds, +-1 SD) -> mean and 95 % t-CI over the
    5 training seeds (statistics rule of this project),
  - baselines as dashed reference lines (RESCO Fig. 4).

usage: python plot_learning_curves.py MODELS_DIR TRAIN_SUMMARY BASELINE_CSV OUT_DIR
"""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402

MODELS, SUMMARY, BASE_CSV, OUT = (Path(a) for a in sys.argv[1:5])
OUT.mkdir(parents=True, exist_ok=True)

for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f.replace(" ", "") or "Noto Sans CJK" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams.update({
    "font.family": ["Noto Sans CJK KR", "Noto Sans CJK JP", "DejaVu Sans"],
    "axes.unicode_minus": False, "font.size": 11, "axes.titlesize": 13, "axes.labelsize": 11,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8984",
    "axes.labelcolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e",
    "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.8, "figure.facecolor": "#fcfcfb",
    "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb", "text.color": "#0b0b0b",
})

PERIODS = (("am", "출근 (3,400대/시)"), ("pm", "퇴근 (3,320대/시)"), ("night", "새벽 (2,360대/시)"))
FAMS = (("dqn", "DQN", "#2a78d6"), ("double", "Double DQN", "#eb6834"), ("dueling", "Dueling DQN", "#1baf7a"))
BASES = (("fixed", "고정신호", (0, (6, 3)), "#52514e"), ("actuated_3s", "감응 3초", (0, (1.5, 2)), "#52514e"),
         ("actuated_5s", "감응 5초", (0, (6, 2, 1.5, 2)), "#8a8984"))
SEEDS = (42, 43, 44, 45, 46)
EP = 60
WIN = 5
T95 = {4: 2.776}


def smooth(y, w=WIN):
    """Trailing moving average (first points use what is available)."""
    y = np.asarray(y, float)
    c = np.cumsum(np.insert(y, 0, 0.0))
    out = np.empty_like(y)
    for i in range(len(y)):
        lo = max(0, i - w + 1)
        out[i] = (c[i + 1] - c[lo]) / (i + 1 - lo)
    return out


def mean_ci(mat):
    m = mat.mean(0)
    h = T95[mat.shape[0] - 1] * mat.std(0, ddof=1) / math.sqrt(mat.shape[0])
    return m, h


def load_returns():
    ret = {}
    for p, _ in PERIODS:
        for f, _, _ in FAMS:
            for s in SEEDS:
                rows = list(csv.DictReader(open(MODELS / f"{p}_{f}_s{s}" / "train_log.csv", encoding="utf-8-sig")))
                assert len(rows) == EP
                ret[(p, f, s)] = np.array([float(r["return"]) for r in rows])
    return ret


def load_baselines():
    b = defaultdict(lambda: np.full(EP, np.nan))
    for r in csv.DictReader(open(BASE_CSV, encoding="utf-8")):
        b[(r["period"], r["family"], int(r["train_seed"]), r["policy"])][int(r["episode"]) - 1] = float(r["return"])
    return b


ret = load_returns()
base = load_baselines()
summ = {m["model_id"]: m for m in json.load(open(SUMMARY))["models"]}
eps = np.arange(1, EP + 1)


def mark_phases(ax):
    ax.axvspan(40, 60, color="#efeee9", zorder=0, lw=0)
    ax.text(41, 1.0, "탐색률 0.05 · 검증 구간", transform=ax.get_xaxis_transform(), va="top", ha="left",
            fontsize=9, color="#52514e")


# ---------------------------------------------------------------- Figure 1: main
fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), constrained_layout=True)
summary_rows = []
cross_fixed = {}
for ax, (p, pko) in zip(axes, PERIODS):
    mark_phases(ax)
    for pol, bko, ls, col in BASES:
        mat = np.vstack([smooth(base[(p, f, s, pol)]) for f, _, _ in FAMS for s in SEEDS])
        y = mat.mean(0)
        ax.plot(eps, y, ls=ls, color=col, lw=1.6, zorder=2, label=f"{bko} (같은 에피소드)")
    for f, fko, col in FAMS:
        mat = np.vstack([smooth(ret[(p, f, s)]) for s in SEEDS])
        m, h = mean_ci(mat)
        ax.fill_between(eps, m - h, m + h, color=col, alpha=0.16, lw=0, zorder=3)
        ax.plot(eps, m, color=col, lw=2.0, zorder=4, label=fko)
        raw = np.vstack([ret[(p, f, s)] for s in SEEDS])
        fx_s = np.vstack([smooth(base[(p, f2, s, "fixed")]) for f2, _, _ in FAMS for s in SEEDS]).mean(0)
        cross_fixed[(p, f)] = next((int(e) for e, v, b in zip(eps, m, fx_s) if v > b and all(m[k] > fx_s[k] for k in range(int(e) - 1, min(EP, int(e) + 4)))), None)
        summary_rows.append((p, f, raw[:, :5].mean(), raw[:, -10:].mean(),
                             float(np.mean([summ[f"{p}_{f}_s{s}"]["best_val_ep"] for s in SEEDS]))))
    ax.set_title(pko, loc="left", fontweight="bold")
    ax.set_xlim(1, EP)
    ax.set_xlabel("학습 에피소드")
    ax.set_xticks([1, 10, 20, 30, 40, 50, 60])
axes[0].set_ylabel("에피소드 보상 합계 (1,800초, 높을수록 좋음)")
h, l = axes[0].get_legend_handles_labels()
order = [3, 4, 5, 0, 1, 2]
fig.legend([h[i] for i in order], [l[i] for i in order], loc="outside lower center", ncol=6, frameon=False, fontsize=11)
fig.suptitle("1207 학습곡선: 에피소드 보상 합계 (학습 시드 5개 평균, 띠 = 95% CI, 5회 이동평균)",
             x=0.01, ha="left", fontsize=14, fontweight="bold")
fig.savefig(OUT / "fig1_learning_curves_reward.png", dpi=200)
plt.close(fig)

# ------------------------------------------------- Figure 2: paired vs actuated 3 s
fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), constrained_layout=True)
paired_rows = []
for ax, (p, pko) in zip(axes, PERIODS):
    mark_phases(ax)
    ax.axhline(0, color="#52514e", lw=1.2, ls=(0, (1.5, 2)), zorder=2)
    ax.annotate("감응 3초와 같음", (EP, 0), xytext=(4, 0), textcoords="offset points", va="center",
                fontsize=9, color="#52514e", annotation_clip=False)
    fx = np.vstack([smooth(base[(p, f, s, "fixed")] - base[(p, f, s, "actuated_3s")]) for f, _, _ in FAMS for s in SEEDS]).mean(0)
    ax.plot(eps, fx, color="#52514e", lw=1.4, ls=(0, (6, 3)), zorder=2)
    ax.annotate("고정신호", (EP, fx[-1]), xytext=(4, 0), textcoords="offset points", va="center",
                fontsize=9, color="#52514e", annotation_clip=False)
    for f, fko, col in FAMS:
        mat = np.vstack([smooth(ret[(p, f, s)] - base[(p, f, s, "actuated_3s")]) for s in SEEDS])
        m, h = mean_ci(mat)
        ax.fill_between(eps, m - h, m + h, color=col, alpha=0.16, lw=0, zorder=3)
        ax.plot(eps, m, color=col, lw=2.0, zorder=4, label=fko)
        d = np.vstack([ret[(p, f, s)] - base[(p, f, s, "actuated_3s")] for s in SEEDS])
        per_seed_last = d[:, -10:].mean(1)
        mm = per_seed_last.mean()
        hh = T95[4] * per_seed_last.std(ddof=1) / math.sqrt(5)
        first_pos = next((int(e) for e, v in zip(eps, m) if v > 0), None)
        paired_rows.append((p, f, mm, mm - hh, mm + hh, first_pos))
    ax.set_title(pko, loc="left", fontweight="bold")
    ax.set_xlim(1, EP)
    ax.set_xlabel("학습 에피소드")
    ax.set_xticks([1, 10, 20, 30, 40, 50, 60])
axes[0].set_ylabel("보상 합계 차이: DQN − 감응 3초 (같은 에피소드)")
axes[0].legend(loc="lower right", frameon=False)
fig.suptitle("같은 학습 에피소드 수요에서 감응 3초 대비 보상 차이 (0보다 크면 DQN이 나음, 띠 = 95% CI)",
             x=0.01, ha="left", fontsize=14, fontweight="bold")
fig.savefig(OUT / "fig2_reward_minus_actuated3s.png", dpi=200)
plt.close(fig)

# ----------------------------------------------------- Figure 3: per seed (appendix)
fig, axes = plt.subplots(3, 3, figsize=(15, 11), sharex=True, constrained_layout=True)
for i, (p, pko) in enumerate(PERIODS):
    lo = min(smooth(ret[(p, f, s)]).min() for f, _, _ in FAMS for s in SEEDS)
    hi = max(smooth(ret[(p, f, s)]).max() for f, _, _ in FAMS for s in SEEDS)
    for j, (f, fko, col) in enumerate(FAMS):
        ax = axes[i, j]
        ax.axvspan(40, 60, color="#efeee9", zorder=0, lw=0)
        b3 = np.vstack([smooth(base[(p, f, s, "actuated_3s")]) for s in SEEDS]).mean(0)
        ax.plot(eps, b3, color="#52514e", lw=1.2, ls=(0, (1.5, 2)))
        for s in SEEDS:
            y = smooth(ret[(p, f, s)])
            ax.plot(eps, y, color=col, lw=1.1, alpha=0.55)
            be = summ[f"{p}_{f}_s{s}"]["best_val_ep"]
            ax.plot([be], [y[be - 1]], marker="o", ms=6, color=col, mec="#fcfcfb", mew=1.5, zorder=5)
        ax.set_ylim(lo - 0.03 * (hi - lo), hi + 0.03 * (hi - lo))
        ax.set_title(f"{pko.split(' ')[0]} · {fko}", loc="left", fontsize=12, fontweight="bold")
        if j == 0:
            ax.set_ylabel("에피소드 보상 합계")
        if i == 2:
            ax.set_xlabel("학습 에피소드")
        ax.set_xlim(1, EP)
        ax.set_xticks([1, 10, 20, 30, 40, 50, 60])
fig.suptitle("시드별 학습곡선 (선 = 학습 시드 5개, 점 = 검증으로 고른 체크포인트, 점선 = 감응 3초, 5회 이동평균)",
             x=0.01, ha="left", fontsize=14, fontweight="bold")
fig.savefig(OUT / "fig3_learning_curves_per_seed.png", dpi=170)
plt.close(fig)

# ---------------------------------------------------------------- numbers for the text
with open(OUT / "learning_curve_numbers.md", "w", encoding="utf-8") as fh:
    fh.write("| 시간대 | 모델 | 처음 5회 평균 보상 | 마지막 10회 평균 보상 | 고른 체크포인트 회차(평균) |\n|---|---|---|---|---|\n")
    for p, f, a, z, be in summary_rows:
        fh.write(f"| {p} | {f} | {a:.0f} | {z:.0f} | {be:.1f} |\n")
    fh.write("\n| 시간대 | 모델 | 고정신호를 넘어 5회 이상 유지한 첫 회차 (5회 이동평균) |\n|---|---|---|\n")
    for (p, f), e in cross_fixed.items():
        fh.write(f"| {p} | {f} | {e} |\n")
    fh.write("\n| 시간대 | 기준선 | 처음 5회 평균 | 마지막 10회 평균 |\n|---|---|---|---|\n")
    for p, _ in PERIODS:
        for pol, bko, _, _ in BASES:
            mat = np.vstack([base[(p, f, s, pol)] for f, _, _ in FAMS for s in SEEDS])
            fh.write(f"| {p} | {bko} | {mat[:, :5].mean():.0f} | {mat[:, -10:].mean():.0f} |\n")
    fh.write("\n| 시간대 | 모델 | 마지막 10회 (DQN − 감응 3초) 평균 [95% CI, 시드 5개] | 5회 이동평균이 처음 0을 넘은 회차 |\n|---|---|---|---|\n")
    for p, f, mm, lo_, hi_, fp in paired_rows:
        fh.write(f"| {p} | {f} | {mm:+.0f} [{lo_:+.0f}, {hi_:+.0f}] | {fp if fp else '없음'} |\n")
print("saved", OUT)

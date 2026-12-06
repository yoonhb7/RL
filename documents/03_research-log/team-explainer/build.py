"""Build the team design-rationale page.

Source conventions (src.html):
  <fn>...</fn>        footnote text; numbered globally, listed at the end of its <section class="chapter">
  {R8}, {RX-6}, ...   citation token -> numbered link into the bibliography
  <!--BIBLIOGRAPHY--> replaced by the generated reference list
"""
import re, sys, io

SRC, OUT = sys.argv[1], sys.argv[2]

# Ordered bibliography: (group title, [(id, html)]). Only cited entries are printed.
BIB = [
 ("기준서·공식 문서", [
  ("RX-6", "경찰청, 『2026 교통신호기 설치·운영 업무편람』, 2026."),
  ("R1", "P. Koonce et al., <i>Traffic Signal Timing Manual</i>, FHWA-HOP-08-024, Federal Highway Administration, 2008."),
  ("RX-24", "Eclipse SUMO Documentation — TripInfo, Vehicle Insertion, sumo options, Networks/PlainXML(Node types), Simulation/Traffic Lights. https://sumo.dlr.de/docs/ (접속 2026-12-01)."),
  ("RX-25", "「도로교통법」 제25조(교차로 통행방법), 제27조(보행자의 보호). 시행 2021-01-01·2022-07-12 판으로 확인, 현행 원문은 확인 예정."),
  ("R2", "국토교통부, “도로교통 혼잡비용,” e-나라지표(자료: 한국교통연구원). 수치 확인 예정."),
  ("R3", "한국교통연구원, “국가교통비용지표.” 수치 확인 예정."),
 ]),
 ("강화학습 기초와 실험 방법론", [
  ("RX-20", "R. S. Sutton, A. G. Barto, <i>Reinforcement Learning: An Introduction</i>, 2nd ed., MIT Press, 2018."),
  ("R9", "C. J. C. H. Watkins, P. Dayan, “Q-learning,” <i>Machine Learning</i>, 1992."),
  ("R10", "V. Mnih et al., “Human-level control through deep reinforcement learning,” <i>Nature</i>, 2015."),
  ("R11", "H. van Hasselt, A. Guez, D. Silver, “Deep Reinforcement Learning with Double Q-Learning,” AAAI, 2016."),
  ("R12", "Z. Wang et al., “Dueling Network Architectures for Deep Reinforcement Learning,” ICML, 2016."),
  ("RX-3", "R. Agarwal, M. Schwarzer, P. S. Castro, A. Courville, M. G. Bellemare, “Deep Reinforcement Learning at the Edge of the Statistical Precipice,” NeurIPS, 2021."),
 ]),
 ("교통 신호 제어 강화학습 연구", [
  ("R8", "P. Pálos, Á. Huszák, “Comparison of Q-Learning based Traffic Light Control Methods and Objective Functions,” SoftCOM, 2020."),
  ("R13", "D. Prastiyanto et al., “Deep reinforcement learning-based traffic signal control in multi-intersection environments: a comparative study of DQN variants,” <i>Scientific Reports</i>, 2026."),
  ("R15", "D. Li, J. Wu, M. Xu, Z. Wang, K. Hu, “Adaptive Traffic Signal Control Model on Intersections Based on Deep Reinforcement Learning,” <i>J. Advanced Transportation</i>, 2020."),
  ("R17", "D. Naeem, H. Abohashima, A. Eltawil, M. Gheith, “Adaptive traffic signal control model for a single isolated intersection using deep reinforcement learning,” <i>Scientific Reports</i>, 2026."),
  ("R26", "D. Kwesiga et al., “Evaluating the Robustness of Reinforcement Learning based Adaptive Traffic Signal Control,” arXiv:2603.15283, 2026."),
  ("R4", "H. Wei, G. Zheng, H. Yao, Z. Li, “IntelliLight: A Reinforcement Learning Approach for Intelligent Traffic Light Control,” KDD, 2018."),
  ("R5", "J. Ault, G. Sharon, “Reinforcement Learning Benchmarks for Traffic Signal Control,” NeurIPS Datasets &amp; Benchmarks, 2021."),
  ("R6", "H. Zhang et al., “Traffic signal optimization control method based on attention mechanism updated weights double deep Q network,” <i>Complex &amp; Intelligent Systems</i>, 2025."),
  ("R7", "J. Lv, Z. Wang, J. Ma, “Carbon Emission Reduction in Traffic Control: A Signal Timing Optimization Method Based on Rainbow DQN,” <i>Applied Sciences</i>, 2025."),
  ("R18", "H. Mei, X. Lei, L. Da, B. Shi, H. Wei, “LibSignal: An Open Library for Traffic Signal Control,” <i>Machine Learning</i>, 2024."),
  ("R22", "S. Maadi et al., “Real-Time Adaptive Traffic Signal Control in a Connected and Automated Vehicle Environment: Optimisation of Signal Planning with Reinforcement Learning under Vehicle Speed Guidance,” <i>Sensors</i>, 2022."),
  ("R23", "J. Gao et al., “Adaptive Traffic Signal Control: Deep Reinforcement Learning Algorithm with Experience Replay and Target Network,” arXiv:1705.02755, 2017."),
  ("R24", "R. Ducrocq, N. Farhi, “Deep Reinforcement Q-Learning for Intelligent Traffic Signal Control with Partial Detection,” <i>Int. J. ITS Research</i>, 2023."),
  ("R25", "W. Genders, S. Razavi, “Using a Deep Reinforcement Learning Agent for Traffic Signal Control,” arXiv:1611.01142, 2016."),
  ("RX-7", "M. Elharoun et al., “Adaptive traffic signal control using deep reinforcement learning: A multi-objective approach for single and multi-intersection scenarios,” <i>IATSS Research</i>, 2025."),
  ("RX-8", "G. Zheng et al., “Learning Phase Competition for Traffic Signal Control” (FRAP), CIKM, 2019."),
  ("RX-9", "S. Bouktif et al., “Deep reinforcement learning for traffic signal control with consistent state and reward design approach,” <i>Knowledge-Based Systems</i>, 2023."),
  ("RX-10", "L. Zhang et al., “Expression might be enough: representing pressure and demand for reinforcement learning based traffic signal control.” 게재처·연도 확인 예정."),
  ("RX-11", "L. Kang et al., “A Dueling Deep Q-Network method for low-carbon traffic signal control,” <i>Applied Soft Computing</i>, 2023."),
  ("RX-12", "M. Long et al., “Deep reinforcement learning for transit signal priority in a connected environment,” <i>Transportation Research Part C</i>, 2022."),
  ("RX-13", "G. Kim, J. Kang, K. Sohn, “A meta-reinforcement learning algorithm for traffic signal control to automatically switch different reward functions according to the saturation level of traffic flows,” <i>Computer-Aided Civil and Infrastructure Engineering</i>. 연도 확인 예정."),
  ("RX-14", "B. Poudel et al., “Joint Pedestrian and Vehicle Traffic Optimization in Urban Environments using Reinforcement Learning,” arXiv:2504.05018, 2025."),
  ("RX-15", "F. Xiao et al., “Advances in reinforcement learning for traffic signal control: a review of recent progress,” <i>Intelligent Transportation Infrastructure</i>, 2025."),
  ("RX-17", "Q. Li et al., “Single-Agent Reinforcement Learning Model for Adaptive Traffic Signal Control in Urban Corridors,” <i>J. Advanced Transportation</i>, 2026."),
  ("RX-18", "C.-H. Wan, M.-C. Hwang, “Value-based deep reinforcement learning for adaptive isolated intersection signal control,” <i>IET Intelligent Transport Systems</i>, 2018."),
  ("RX-19", "H. Wei et al., “PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network,” KDD, 2019."),
  ("RX-22", "H. Jiang et al., “A General Scenario-Agnostic Reinforcement Learning for Traffic Signal Control,” <i>IEEE T-ITS</i>, 2024."),
  ("RX-23", "H. Xiao et al., “Intelligent traffic signal control based on reinforcement learning: a survey,” <i>Artificial Intelligence Review</i>, 2026."),
  ("GENERALIGHT", "H. Zhang et al., “GeneraLight: Improving Environment Generalization of Traffic Signal Control via Meta Reinforcement Learning,” CIKM, 2020."),
 ]),
 ("다른 논문을 거쳐 인용한 문헌 (원문 미확인)", [
  ("TOUHBI", "S. Touhbi et al., “Adaptive Traffic Signal Control: Exploring Reward Definition for Reinforcement Learning,” <i>Procedia Computer Science</i>, 2017. R24가 인용."),
  ("ZHENG", "G. Zheng et al., “Diagnosing Reinforcement Learning for Traffic Signal Control,” arXiv, 2019. RX-9와 RX-19가 인용."),
 ]),
]
BIB_HTML = {k: v for _, items in BIB for k, v in items}

src = io.open(SRC, encoding="utf-8").read()

# ---- citations: number in bibliography order, only cited ones ----
TOKEN = re.compile(r"\{(R\d+|RX-\d+|TOUHBI|ZHENG|GENERALIGHT)\}")
cited = set(TOKEN.findall(src))
unknown = cited - set(BIB_HTML)
assert not unknown, f"unknown citation ids: {unknown}"
num = {}
for _, items in BIB:
    for k, _v in items:
        if k in cited:
            num[k] = len(num) + 1

def cite(m):
    k = m.group(1)
    return f'<a class="cite" href="#ref-{k}" title="{k}">[{num[k]}]</a>'
src = TOKEN.sub(cite, src)

# ---- footnotes: global numbering, list at end of each chapter ----
counter = [0]
def do_chapter(m):
    body = m.group(0)
    notes = []
    def fn(mm):
        counter[0] += 1
        n = counter[0]
        notes.append((n, mm.group(1).strip()))
        return (f'<sup class="fnref"><a href="#fn-{n}" id="fnref-{n}" '
                f'aria-describedby="fn-{n}">{n}</a></sup>')
    body = re.sub(r"<fn>(.*?)</fn>", fn, body, flags=re.S)
    if notes:
        items = "\n".join(
            f'<li id="fn-{n}" value="{n}"><span class="fntext">{t}</span> '
            f'<a class="back" href="#fnref-{n}" aria-label="본문으로">↩</a></li>'
            for n, t in notes)
        block = (f'<aside class="notes" aria-label="각주"><h4>각주</h4>'
                 f'<ol>{items}</ol></aside>')
        body = body[: body.rfind("</section>")] + block + "</section>"
    return body

src = re.sub(r'<section class="chapter"[\s\S]*?</section>', do_chapter, src)
assert "<fn>" not in src, "footnote outside a chapter"

# ---- bibliography ----
parts = []
for title, items in BIB:
    rows = [f'<li id="ref-{k}" value="{num[k]}"><span class="refid">{k}</span>{v}</li>'
            for k, v in items if k in cited]
    if rows:
        parts.append(f'<h3>{title}</h3><ol class="refs">' + "".join(rows) + "</ol>")
src = src.replace("<!--BIBLIOGRAPHY-->", "\n".join(parts))

io.open(OUT, "w", encoding="utf-8").write(src)
print(f"footnotes: {counter[0]}, references: {len(num)}")

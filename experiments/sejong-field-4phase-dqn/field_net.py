"""Exact Seoul City MAP + C-ITS 1672 Real 4-Phase SUMO Network Builder
and D-4 (Saturation Flow Rate) / D-5 (Warmup Stabilization) Diagnostics.

Ground-truth site specs from 어린이대공원역_DQN_통합작업문서.md (§3.1, §3.2, §4.2):
  - Lanes at stop line:
      N_in (1194m): 4 lanes [0:Right, 1:Through, 2:Through, 3:Left]  (+ sidewalk)
      E_in (1032m): 3 lanes [0:Through+Right, 1:Through, 2:Left]     (+ sidewalk)
      S_in ( 873m): 3 lanes [0:Through+Right, 1:Through+Left, 2:Left](+ sidewalk)
      W_in ( 334m): 4 lanes [0:Through+Right, 1:Through, 2:Through+Left, 3:Left] (+ sidewalk)
  - C-ITS 1672 4-Phase order (one approach full movement + 1 concurrent crosswalk):
      Phase 0: N vehicles + W crosswalk (delay 2s, G 12s, P 17s -> min green 31s)
      Phase 1: S vehicles + E crosswalk (delay 3s, G 10s, P 17s -> min green 30s)
      Phase 2: E vehicles + N crosswalk (delay 3s, G 10s, P 21s -> min green 34s)
      Phase 3: W vehicles + S crosswalk (delay 3s, G 12s, P 20s -> min green 35s)
  - Yellow: 4s after every phase; All-red: 1s after Phase 3 (W)
  - Observed field fixed greens:
      AM (170s): N=45, S=30, E=43, W=35
      PM (170s): N=31, S=42, E=34, W=46
      Night (150s): N=31, S=30, E=37, W=35
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
DL_ROOT = ROOT.parent.parent
PREPARED = DL_ROOT / "work/runtime"
if sys.prefix == sys.base_prefix and PREPARED.is_dir():
    sys.path.insert(0, str(PREPARED))
    os.environ.setdefault("SUMO_HOME", str(PREPARED / "sumo"))
if os.name == "nt":
    for dll_dir in (
        Path.home() / "miniconda3/envs/yooniverse/Library/bin",
        Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin",
        PREPARED / "sumo/bin",
    ):
        if dll_dir.is_dir() and str(dll_dir) not in os.environ.get("PATH", ""):
            os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ.get("PATH", "")

import shutil
import subprocess

NET = ROOT / "intersection_4phase.net.xml"

# (name, length_m, unit_x, unit_y, in_lanes, out_lanes)
ARM_SPECS = {
    "N": ("군자역 방면", 1194, 0, 1, 4, 3),
    "E": ("구의사거리 방면", 1032, 1, 0, 3, 3),
    "S": ("건대입구역 방면", 873, 0, -1, 3, 3),
    "W": ("화양삼거리 방면", 334, -1, 0, 4, 3),
}
ARMS = ("N", "E", "S", "W")
PHASE_ARMS = ("N", "S", "E", "W")  # C-ITS 1672 exact phase order: 북 -> 남 -> 동 -> 서
PHASE_CROSSINGS = ("W", "E", "N", "S")  # Concurrent crosswalk per phase: 북->서, 남->동, 동->북, 서->남
PHASE_NAMES = ("북(N) 직·좌 + 서(W) 보행", "남(S) 직·좌 + 동(E) 보행", "동(E) 직·좌 + 북(N) 보행", "서(W) 직·좌 + 남(S) 보행")

STRAIGHT = {"N": "S", "S": "N", "E": "W", "W": "E"}
LEFT = {"N": "E", "S": "W", "E": "S", "W": "N"}
RIGHT = {"N": "W", "S": "E", "E": "N", "W": "S"}

# Exact Seoul City MAP lane movement permissions (0-indexed among vehicle lanes; +1 for SUMO lane with sidewalk)
# Format: arm -> list of (veh_lane_idx, turn_type, dst_veh_lane_idx)
LANE_CONNECTIONS = {
    # N: 4 lanes [0:Right, 1:Through, 2:Through, 3:Left] -> out 3 lanes
    "N": [
        (0, "R", 0),
        (1, "T", 0),
        (2, "T", 1),
        (3, "L", 2),
    ],
    # E: 3 lanes [0:Through+Right, 1:Through, 2:Left] -> out 3 lanes
    "E": [
        (0, "R", 0),
        (0, "T", 0),
        (1, "T", 1),
        (2, "L", 2),
    ],
    # S: 3 lanes [0:Through+Right, 1:Through+Left, 2:Left] -> out 3 lanes
    "S": [
        (0, "R", 0),
        (0, "T", 0),
        (1, "T", 1),
        (1, "L", 1),
        (2, "L", 2),
    ],
    # W: 4 lanes [0:Through+Right, 1:Through, 2:Through+Left, 3:Left] -> out 3 lanes
    "W": [
        (0, "R", 0),
        (0, "T", 0),
        (1, "T", 1),
        (2, "T", 2),
        (2, "L", 1),
        (3, "L", 2),
    ],
}

# C-ITS 1672 field timing parameters (§3.1)
YELLOW_S = 4
ALL_RED_S = (0, 0, 0, 1)  # 1s all-red only after W (Phase 3)
PED_DELAY_S = (2, 3, 3, 3)  # Ped wait after vehicle green starts
PED_GREEN_S = (12, 10, 10, 12)  # Ped steady green G (entry allowed)
PED_FLASH_S = (17, 17, 21, 20)  # Ped flashing/clearance P (finish crossing, no new entry)
MIN_GREEN_S = tuple(d + g + p for d, g, p in zip(PED_DELAY_S, PED_GREEN_S, PED_FLASH_S))  # (31, 30, 34, 35)

# Field observed fixed greens in phase order (N, S, E, W)
FIELD_FIXED_GREEN = {
    "am": (45, 30, 43, 35),     # sum=153 + 16(Y) + 1(AR) = 170s
    "pm": (31, 42, 34, 46),     # sum=153 + 16(Y) + 1(AR) = 170s
    "night": (31, 30, 37, 35),  # sum=133 + 16(Y) + 1(AR) = 150s
}

# Field calibrated hourly vehicle demands (§4.2, order N, E, S, W)
FIELD_DEMAND_NESW = {
    "am": (1280, 1000, 560, 560),     # 3,400 veh/h
    "pm": (860, 760, 1000, 700),      # 3,320 veh/h
    "night": (900, 940, 360, 160),    # 2,360 veh/h
}
FIELD_PED_RATE = {"am": 480, "pm": 480, "night": 24}
FIELD_PED_PATTERN = {"am": "burst", "pm": "burst", "night": "even"}


def sumo_bin(name: str) -> str:
    fname = f"{name}.exe" if os.name == "nt" else name
    cands = [PREPARED / "sumo/bin" / fname]
    if os.environ.get("SUMO_HOME"):
        cands.append(Path(os.environ["SUMO_HOME"]) / "bin" / fname)
    try:
        import sumo as _sumo_pkg
        cands.append(Path(_sumo_pkg.SUMO_HOME) / "bin" / fname)
    except Exception:
        pass
    for c in cands:
        if c.is_file():
            return str(c)
    found = shutil.which(name)
    return found if found else name


def xml_write(path: Path, root: ET.Element):
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def build_network(out_net: Path = NET) -> dict:
    out_net.parent.mkdir(parents=True, exist_ok=True)
    nodes = ET.Element("nodes")
    edges = ET.Element("edges")
    conns = ET.Element("connections")

    ET.SubElement(nodes, "node", id="J", x="0", y="0", type="traffic_light")
    for arm, (_, length, ux, uy, in_l, out_l) in ARM_SPECS.items():
        ET.SubElement(nodes, "node", id=arm, x=f"{ux * length:.2f}", y=f"{uy * length:.2f}")
        ET.SubElement(edges, "edge", {
            "id": f"{arm}_in", "from": arm, "to": "J",
            "numLanes": str(in_l), "speed": "13.89", "length": str(length),
            "sidewalkWidth": "2.5",
        })
        ET.SubElement(edges, "edge", {
            "id": f"{arm}_out", "from": "J", "to": arm,
            "numLanes": str(out_l), "speed": "13.89", "length": str(length),
            "sidewalkWidth": "2.5",
        })
        for src_v, ttype, dst_v in LANE_CONNECTIONS[arm]:
            dst_arm = STRAIGHT[arm] if ttype == "T" else (LEFT[arm] if ttype == "L" else RIGHT[arm])
            ET.SubElement(conns, "connection", {
                "from": f"{arm}_in", "to": f"{dst_arm}_out",
                "fromLane": str(src_v + 1), "toLane": str(dst_v + 1),
            })
        ET.SubElement(conns, "crossing", node="J", edges=f"{arm}_in {arm}_out", width="4.0")

    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)
        xml_write(td / "j.nod.xml", nodes)
        xml_write(td / "j.edg.xml", edges)
        xml_write(td / "j.con.xml", conns)
        cmd = [
            sumo_bin("netconvert"),
            "-n", str(td / "j.nod.xml"),
            "-e", str(td / "j.edg.xml"),
            "-x", str(td / "j.con.xml"),
            "--no-turnarounds", "true",
            "--output.street-names", "true",
            "--junctions.corner-detail", "5",
            "-o", str(out_net),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"netconvert failed:\n{res.stderr}")
    return network_layout(out_net)


def network_layout(net_path: Path = NET) -> dict:
    if not net_path.is_file():
        return build_network(net_path)
    root = ET.parse(net_path).getroot()
    lanes = {arm: [] for arm in ARMS}
    lane_len = {}
    movements = {arm: {} for arm in ARMS}
    for edge in root.findall("edge"):
        eid = edge.get("id")
        if eid in ("N_in", "E_in", "S_in", "W_in"):
            arm = eid[0]
            vlanes = [l for l in edge.findall("lane") if l.get("allow") != "pedestrian"]
            lanes[arm] = [l.get("id") for l in vlanes]
            lane_len[arm] = float(vlanes[0].get("length"))

    crossings = {
        edge.get("crossingEdges").split()[0][0]: edge
        for edge in root.findall("edge")
        if edge.get("function") == "crossing"
    }
    size = len(root.find("tlLogic[@id='J']/phase").get("state"))

    # Map every traffic light link index to its exact vehicle/crossing role
    veh_links_by_arm = {arm: {"T": [], "L": [], "R": []} for arm in ARMS}
    cross_links_by_arm = {arm: [] for arm in ARMS}

    for conn in root.findall("connection[@tl='J']"):
        idx = int(conn.get("linkIndex"))
        src, dst = conn.get("from"), conn.get("to")
        if src.endswith("_in") and dst.endswith("_out"):
            arm, dst_arm = src[0], dst[0]
            if dst_arm == STRAIGHT[arm]:
                veh_links_by_arm[arm]["T"].append(idx)
            elif dst_arm == LEFT[arm]:
                veh_links_by_arm[arm]["L"].append(idx)
            elif dst_arm == RIGHT[arm]:
                veh_links_by_arm[arm]["R"].append(idx)
            movements[arm].setdefault(dst_arm, []).append(conn.get("fromLane"))
        else:
            # Pedestrian crossing link
            for carm, cedge in crossings.items():
                cid = cedge.get("id")
                if src == cid or dst == cid or conn.get("via", "").startswith(cid):
                    cross_links_by_arm[carm].append(idx)
                    break

    # Fallback: identify crossing indices by matching crossing edge id against connection 'to'/'from'
    all_veh_idx = {i for a in ARMS for t in ("T", "L", "R") for i in veh_links_by_arm[a][t]}
    rem_ped_idx = sorted(set(range(size)) - all_veh_idx)
    if sum(len(v) for v in cross_links_by_arm.values()) != len(rem_ped_idx):
        # Match by junction connection order for crossings
        cross_links_by_arm = {arm: [] for arm in ARMS}
        for conn in root.findall("connection[@tl='J']"):
            idx = int(conn.get("linkIndex"))
            if idx in rem_ped_idx:
                target_id = conn.get("to") if conn.get("to", "").startswith(":J_c") else conn.get("from")
                for carm, cedge in crossings.items():
                    if cedge.get("id") == target_id:
                        cross_links_by_arm[carm].append(idx)
                        break

    # Build exact 3-substate signal strings per phase p in 0..3:
    #   - ped_wait: vehicle green (T/L='G', R='G'), all crossings 'r'
    #   - ped_G:    vehicle green (T/L='G', R='g' yielding to concurrent crossing!), concurrent crossing 'G'
    #   - ped_P:    vehicle green (T/L='G', R='g' yielding to finishing peds!), concurrent crossing 'r' (finish only)
    #   - yellow:   vehicle 'y', all crossings 'r'
    #   - all_red:  all 'r'
    # Plus RTOR (right-turn on red with stop/yield 's' when non-conflicting? Keep clean 'r' or 's' only when exit crossing is red)
    phase_states = []
    for p_idx, (arm, carm) in enumerate(zip(PHASE_ARMS, PHASE_CROSSINGS)):
        c_idxs = set(cross_links_by_arm[carm])
        tl_idxs = set(veh_links_by_arm[arm]["T"]) | set(veh_links_by_arm[arm]["L"])
        r_idxs = set(veh_links_by_arm[arm]["R"])

        # Right-turn on red ('s' = stop & yield per Road Traffic Act Art.25/27) for other arms whose entry & exit crossings are RED
        rtor_idxs = set()
        for oarm in ARMS:
            if oarm != arm and oarm != carm and RIGHT[oarm] != carm:
                rtor_idxs.update(veh_links_by_arm[oarm]["R"])

        def make_str(ped_on: bool, is_yellow: bool = False):
            ch = ["r"] * size
            if is_yellow:
                for i in tl_idxs | r_idxs:
                    ch[i] = "y"
                return "".join(ch)
            for i in tl_idxs:
                ch[i] = "G"
            for i in r_idxs:
                # Own right turn exits across concurrent crosswalk (e.g. N->W crosses W), so yield ('g')
                ch[i] = "g"
            for i in rtor_idxs:
                ch[i] = "s"
            if ped_on:
                for i in c_idxs:
                    ch[i] = "G"
            return "".join(ch)

        phase_states.append({
            "arm": arm,
            "crossing_arm": carm,
            "ped_wait": make_str(ped_on=False),
            "ped_G": make_str(ped_on=True),
            "ped_P": make_str(ped_on=False),
            "yellow": make_str(ped_on=False, is_yellow=True),
        })

    return {
        "lanes": lanes,
        "lane_len": lane_len,
        "movements": movements,
        "crossings": {arm: crossings[arm].get("id") for arm in ARMS},
        "crossing_lens": {arm: float(crossings[arm].find("lane").get("length")) for arm in ARMS},
        "walking_areas": {e.get("id") for e in root.findall("edge") if e.get("function") == "walkingarea"},
        "vehicle_internals": [
            l.get("id") for e in root.findall("edge")
            if e.get("function") == "internal"
            for l in e.findall("lane")
            if l.get("allow") != "pedestrian"
        ],
        "phase_states": phase_states,
        "all_red": "r" * size,
        "signal_size": size,
        "cross_links_by_arm": cross_links_by_arm,
    }


if __name__ == "__main__":
    lay = build_network(NET)
    print("Built Real 4-Phase Field Network:", NET)
    print("Lanes:", lay["lanes"])
    print("Crossing lengths (m):", {k: round(v, 2) for k, v in lay["crossing_lens"].items()})
    print("Cross link indices:", lay["cross_links_by_arm"])
    for i, ps in enumerate(lay["phase_states"]):
        print(f"  Phase {i} ({ps['arm']} + ped {ps['crossing_arm']}): G={ps['ped_G']} | P={ps['ped_P']} | Y={ps['yellow']}")

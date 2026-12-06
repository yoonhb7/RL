"""Hold/advance on the observed four-stage SUMO program at junction 1672."""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

from environment import Episode, WAIT_THRESHOLD, np
from field_signal import timing_rows
from scenario import ARMS, network_layout


ORDER = "NSEW"
MAX_GREEN = 60
OBS_SIZE = 23


@dataclass(frozen=True)
class Interval:
    arm: str
    crossing: str
    part: str
    offset: int
    minimum: int
    reference: int
    maximum: int


def intervals(period, program, limits=None):
    """Map native phase indices to controller timers for protected-only admission."""
    result = []
    durations = []
    for row in timing_rows(period):
        lead, walk, clear, green, yellow, red = (
            int(row[k]) for k in ("ped_lead", "ped_G", "ped_P", "vehicle_green", "yellow", "post_red")
        )
        minimum = lead + walk + clear
        if not 0 < minimum <= green <= MAX_GREEN or clear <= 0:
            raise ValueError(f"Invalid green limits in {row}")
        offset = 0
        for part, length in (("lead", lead), ("walk", walk), ("tail", green - lead - walk),
                             ("yellow", yellow), ("red", red)):
            if length:
                maximum = MAX_GREEN if limits is None else limits[row["arm"]]
                result.append(Interval(row["arm"], row["crossing"], part, offset, minimum, green, maximum))
                durations.append(length)
                offset += length
    actual = ET.parse(program).findall("tlLogic[@id='J']/phase")
    if durations != [int(p.get("duration")) for p in actual]:
        raise ValueError("Timing rows disagree with the native SUMO protected-entry program")
    return result


def field_layout(net):
    layout = network_layout(net)
    tree = ET.parse(net)
    outer = tree.find("edge[@id='W_outer']")
    if outer is not None:
        lanes = [l.get("id") for l in outer.findall("lane") if l.get("allow") != "pedestrian"]
        via = [c.get("via") for c in tree.findall("connection[@from='W_outer'][@to='W_upstream']")
               if f"W_outer_{c.get('fromLane')}" in lanes]
        layout["lanes"]["W"].extend([*lanes, *via])
    return layout


class FieldEpisode(Episode):
    def __init__(self, connection, layout, vehicles, people, warmup, duration, fixed, timeline):
        super().__init__(connection, layout, vehicles, people, warmup, duration, fixed, field_starts=set())
        self.timeline = timeline
        self.groups = [layout["lanes"][arm] for arm in ORDER]
        self.advance_requested = False
        self.read_signal()

    def read_signal(self):
        tl = self.c.trafficlight
        self.interval = self.timeline[tl.getPhase("J")]
        self.phase = ORDER.index(self.interval.arm)
        self.elapsed = self.interval.offset + int(tl.getSpentDuration("J"))
        self.transition = self.interval.part in ("yellow", "red")

    def measured(self, ident, departure):
        # Upstream gating can move a scheduled departure across the warm-up or hour boundary.
        return ident.startswith(("v1_", "p1_"))

    def mask(self):
        return np.array([True, self.interval.part == "tail" and self.elapsed >= self.interval.minimum])

    def observations(self):
        ped = [self.ped_groups[ARMS.index(a)] for a in ORDER]
        values = ([q / 30 for q in self.queues] + [v / 90 for v in self.vehicles]
                  + [len(g) / 15 for g in ped] + [max(g, default=0) / 120 for g in ped]
                  + [float(self.phase == i) for i in range(4)]
                  + [self.elapsed / MAX_GREEN, float(self.transition), len(self.pending) / 30])
        return np.minimum(np.array(values, dtype=np.float32), 5.0)

    def rule(self):
        if not self.mask()[1]:
            return 0
        own = self.queues[self.phase]
        other = max(q for i, q in enumerate(self.queues) if i != self.phase)
        waiting = any(self.ped_groups)
        if own == 0:
            return int(other > 0 or waiting)
        if self.elapsed < self.interval.reference:
            return 0
        next_arm = ORDER[(self.phase + 1) % 4]
        next_crossing = next(i.crossing for i in self.timeline if i.arm == next_arm)
        oldest = max(self.ped_groups[ARMS.index(next_crossing)], default=0)
        return int(oldest >= WAIT_THRESHOLD or ((other > 0 or waiting) and own < other + 4))

    def start_switch(self):
        self.advance_requested = True

    def signal_tick(self):
        if not self.fixed and self.interval.part == "tail":
            tl = self.c.trafficlight
            remaining = 0 if self.advance_requested else max(0, self.interval.maximum - self.elapsed)
            if tl.getNextSwitch("J") != self.time + remaining:
                tl.setPhaseDuration("J", remaining)
        self.advance_requested = False

    def sample(self, observation_counts=False):
        previous = self.interval
        self.read_signal()
        if (self.interval.part == "yellow" and previous.part != "yellow"
                and self.warmup <= self.time - 1 < self.end):
            self.switches += 1
        super().sample(observation_counts=(self.time == self.warmup or
                                          (self.time - self.warmup) % self.decision_seconds == 0))


"""October 2026 Seoul TOPIS links and C-ITS MAP lanes at intersection 1672."""

from dataclasses import dataclass
from math import hypot


@dataclass(frozen=True)
class Approach:
    # Directional TOPIS distances, in meters. Lane IDs are ordered curb to median.
    inbound_m: int
    outbound_m: int
    stop_lanes: tuple[int, ...]
    exit_lanes: tuple[int, ...]
    pocket_lane: int | None = None
    pocket_offsets_cm: tuple[tuple[int, int], ...] = ()
    surveyed_pocket_m: float | None = None

    def __post_init__(self):
        if self.pocket_lane is None and self.surveyed_pocket_m is not None:
            raise ValueError("A surveyed length needs a pocket lane")
        if self.pocket_lane is not None and self.pocket_lane not in (self.stop_lanes[0], self.stop_lanes[-1]):
            raise ValueError("The added turn lane must be at the curb or median")

    @property
    def pocket_m(self):
        if self.surveyed_pocket_m is not None:
            return round(self.surveyed_pocket_m, 2)
        # Node zero locates the stop line relative to the MAP reference point.
        return round(sum(hypot(x, y) for x, y in self.pocket_offsets_cm[1:]) / 100, 2)

    @property
    def upstream_lanes(self):
        return tuple(lane for lane in self.stop_lanes if lane != self.pocket_lane)


APPROACHES = {
    "N": Approach(1194, 1198, (41, 42, 43, 44), (47, 46, 45), 41,
                  ((444, 2900), (491, 871), (491, 871), (495, 869),
                   (503, 864), (530, 848), (7, 11))),
    "E": Approach(1032, 1035, (61, 62, 63), (66, 65, 64)),
    "S": Approach(873, 877, (1, 2, 3), (6, 5, 4)),
    "W": Approach(334, 336, (21, 22, 23, 24), (27, 26, 25), 24,
                  ((-4263, 1641), (-942, 335), (-941, 340),
                   (-940, 342), (-943, 332), (-269, 94))),
}

# C-ITS lane-to-lane connections at J, including shared turn lanes.
DESTINATIONS = {
    41: (27,), 42: (5,), 43: (4,), 44: (64,),
    61: (27, 47), 62: (26,), 63: (4,),
    1: (46, 66), 2: (26, 45), 3: (25,),
    21: (6, 66), 22: (65,), 23: (46, 64), 24: (45,),
}

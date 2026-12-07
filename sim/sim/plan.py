"""Sim plan 005 configs. Each: id, block, n, bots (per seat), opts, games.

Sanity sim for the playtest build (no balance ladder). Gifts run first (calibration pass: V = gift
delta for the five reworked jokers), then every other block with the calibrated values.
"""

from __future__ import annotations

D = "drafter"
GIFT_N = 3000
# gift probes (vs builder, 2p): id -> (joker, options)
GIFTS = {
    "loophole": ("loophole", {}),
    "silver_lining_x10": ("silver_lining", {"silver_lining_x": 10}),
    "silver_lining_x5": ("silver_lining", {"silver_lining_x": 5}),
    "silver_lining_x15": ("silver_lining", {"silver_lining_x": 15}),
    "low_ball": ("low_ball", {}),
    "couples": ("couples", {}),
    "tinker_step2": ("tinker", {"tinker": "step2"}),
    "tinker_nolimit": ("tinker", {"tinker": "nolimit"}),
    "huge_straight": ("huge_straight", {}),
    "deep_pockets": ("deep_pockets", {}),
}
REFS = ("huge_straight", "deep_pockets")  # 004 gift deltas +12.0 / +18.2 (reference only)
BASELINES = {"action_off": {"action_phase": "off"}, "jokers_off": {"jokers": "off"}}


class _Plan:
    def __init__(self, scale: float):
        self.scale = scale
        self.out: list = []

    def add(self, cid, block, n, bots, opts, games):
        if any(c["id"] == cid for c in self.out):
            raise ValueError(f"duplicate config {cid}")
        g = max(4, int(games * self.scale))
        self.out.append({"id": cid, "block": block, "n": n, "bots": bots, "opts": opts, "games": g})


def gifts(scale: float = 1.0, refs: int = GIFT_N) -> list:
    p = _Plan(scale)
    for cid, (j, o) in GIFTS.items():
        n = refs if cid in REFS else GIFT_N
        p.add(f"gift/{cid}/2p", "gifts", 2, [f"gift_{j}", "builder"], o, n)
    return p.out


def rest(scale: float = 1.0) -> list:
    p = _Plan(scale)
    for n, games in ((1, 1000), (2, 4000), (4, 3000)):
        p.add(f"core/{D}/{n}p", "core", n, [D] * n, {}, games)
    for a, b, games in ((D, "greedy+", 3000), (D, "random", 1000), ("greedy", "random", 1000)):
        p.add(f"match/{a}-{b}/2p", "matchups", 2, [a, b], {}, games)
    for name, o in BASELINES.items():
        for n in (2, 4):
            p.add(f"base/{name}/{n}p", "baselines", n, [D] * n, o, 2000)
    p.add(f"tinker/nolimit/{D}/4p", "tinker", 4, [D] * 4, {"tinker": "nolimit"}, 2000)
    for n in (2, 4):
        jo = {"board": "jokers_only"}
        p.add(f"smoke/jokers_only/{n}p", "jokers_only smoke", n, [D] * n, jo, 500)
    return p.out

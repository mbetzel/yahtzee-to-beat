"""Sim plan 004 configs. Each: id, block, stage, n, bots (per seat template), opts, games.

Stage 0 runs in five sequential steps (0a ladder, 0b confirm, 0c Add die, 0d calibrate, 0e core0);
each step uses the previous step's winner (new core weights, ADD_V). Stage 1 runs with the chosen
core and the calibrated joker values. Default `pull_min_bid` is 14; 16 only in the contingency.
"""

from __future__ import annotations

from engine.bots.scripted import LADDER_C, LADDER_K, LADDER_U, ladder_name
from engine.game import SPEC

D = "drafter"
D3 = "drafter003"
ARCHS = ("arch_small", "arch_kinds", "arch_straights", "arch_upper")
SPACE_BARS = ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card")
# A28 boards besides S (default): name -> option overrides. J = jokers_only with Long Arms x3;
# J2 = jokers_only at the default two copies (mirror only).
BOARDS = {
    "S0": {"dice_set": "none"},
    "S2": {"dice_set": "two"},
    "J": {"board": "jokers_only", "long_arms_copies": 3},
}
J2 = {"board": "jokers_only"}
BASELINES = {
    "jokers_off": {"jokers": "off"},
    "action_off": {"action_phase": "off"},
    "jokers_off_none": {"jokers": "off", "dice_set": "none"},
}
# stage-1 floors when the budget rule scales games down (plan 004 §Sim plan)
FLOORS = {"abl/spaces/": 4000, "pull/rush/": 3000}
RUNGS = [
    (k, u, c) for k in LADDER_K for c in LADDER_C for u in LADDER_U
]  # 4 x 2 x 4 = 32
CONTROL = (1.0, 0.0, 16)  # = drafter003
ADDVS = (0, 3, 6)


def rung_name(r: tuple) -> str:
    return ladder_name(*r)


def n_changed(r: tuple) -> int:
    """Weights that differ from drafter003 (k 1, u 0, c 16)."""
    return (r[0] != CONTROL[0]) + (r[1] != CONTROL[1]) + (r[2] != CONTROL[2])


def _cfg(cid, block, stage, n, bots, opts, games):
    return {
        "id": cid,
        "block": block,
        "stage": stage,
        "n": n,
        "bots": bots,
        "opts": opts,
        "games": games,
        "floor": next((min(games, f) for pre, f in FLOORS.items() if cid.startswith(pre)), 0),
    }


class _Plan:
    def __init__(self, scale: float = 1.0):
        self.scale = scale
        self.out: dict = {}

    def add(self, cid, block, n, bots, opts, games, stage=1):
        if cid in self.out:
            raise ValueError(f"duplicate config {cid}")
        self.out[cid] = _cfg(cid, block, stage, n, bots, opts, max(4, int(games * self.scale)))

    def vs(self, probe, n, other=D):
        return [probe] + [other] * (n - 1)

    def list(self) -> list:
        return list(self.out.values())


def step_0a(scale: float = 1.0) -> list:
    p = _Plan(scale)
    for r in RUNGS:
        p.add(f"lad/{rung_name(r)}/2p", "0a ladder", 2, [rung_name(r), D3], {}, 3000, 0)
    return p.list()


def step_0b(top: list, scale: float = 1.0) -> list:
    p = _Plan(scale)
    for r in top:
        nm = rung_name(r)
        p.add(f"conf/{nm}/2p", "0b confirm", 2, [nm, D3], {}, 5000, 0)
        p.add(f"conf/{nm}/4p", "0b confirm", 4, p.vs(nm, 4, D3), {}, 2000, 0)
    return p.list()


def step_0c(scale: float = 1.0) -> list:
    p = _Plan(scale)
    for v in ADDVS:
        p.add(f"addv/{v}/2p", "0c Add die", 2, [f"addv{v}", D], {}, 3000, 0)
        p.add(f"addv/{v}/4p", "0c Add die", 4, p.vs(f"addv{v}", 4), {}, 2000, 0)
    return p.list()


def step_0de(scale: float = 1.0) -> list:
    """0d calibrate (gift probes vs builder) and 0e core0 (pass-0 drafter mirror)."""
    p = _Plan(scale)
    heavy = {"wild_ones", "deep_pockets", "scrapper"}
    for j in SPEC["jokers"]:
        games = 3000 if j in heavy else 2000
        p.add(f"gift/{j}/2p", "0d calibrate", 2, [f"gift_{j}", "builder"], {}, games, 0)
    p.add("gift/pull/2p", "0d calibrate", 2, ["gift_pull", "builder"], {}, 2000, 0)
    for d in (2, 4):
        p.add(f"gift/deep_pockets_d{d}/2p", "0d calibrate", 2, ["gift_deep_pockets", "builder"],
              {"dp_discount": d}, 3000, 0)  # fmt: skip
    k2 = {"scrapper_keep": 2}
    p.add("gift/scrapper_k2/2p", "0d calibrate", 2, ["gift_scrapper", "builder"], k2, 3000, 0)
    p.add("scr/scratcher_k3/2p", "0d calibrate", 2, ["scratcher_gift", "builder"], {}, 3000, 0)
    p.add("scr/scratcher_k2/2p", "0d calibrate", 2, ["scratcher_gift", "builder"], k2, 3000, 0)
    p.add("gift/scrapper_dp/2p", "0d calibrate", 2, ["gift_scrapper_dp", "builder"], {}, 2000, 0)
    for n in (2, 4):
        p.add(f"core0/{D}/{n}p", "0e core0", n, [D] * n, {}, 2000, 0)
    return p.list()


def stage_1(scale: float = 1.0) -> list:
    p = _Plan(scale)
    add, vs = p.add, p.vs
    for n in (1, 2, 4):
        add(f"core/{D}/{n}p", "core", n, [D] * n, {}, 5000)
    for a, b, games in ((D, "greedy+", 5000), (D, "random", 2000), ("greedy", "random", 2000)):
        add(f"match/{a}-{b}/2p", "matchups", 2, [a, b], {}, games)
    for a in ("arch_small003", "arch_upper003"):
        for n in (2, 4):
            add(f"s1ref/{a}/{n}p", "S1 refs", n, vs(a, n), {}, 2000)
    for a in ARCHS:
        for n in (2, 4):
            add(f"arch/{a}/{n}p", "archetypes", n, vs(a, n), {}, 2000)
    add("pull/rush/14/2p", "pull", 2, vs("rush_pull", 2), {}, 4000)
    add("pull/rush/14/4p", "pull", 4, vs("rush_pull", 4), {}, 2000)
    for d in (2, 4):
        add(f"dp/d{d}/mirror/4p", "deep pockets", 4, [D] * 4, {"dp_discount": d}, 2000)
    add("scr/k2/mirror/4p", "scrapper", 4, [D] * 4, {"scrapper_keep": 2}, 2000)
    add("row/r4/mirror/4p", "row", 4, [D] * 4, {"shop_row_4p": 4}, 2000)
    for a in ARCHS:
        add(f"row/r4/{a}/4p", "row", 4, vs(a, 4), {"shop_row_4p": 4}, 2000)
    for sp in SPACE_BARS:
        add(f"abl/spaces/bar_{sp}/2p", "ablation", 2, vs(f"bar_{sp}", 2), {}, 5000)
        add(f"abl/spaces/bar_{sp}/4p", "ablation", 4, vs(f"bar_{sp}", 4), {}, 2000)
    for name, o in BOARDS.items():
        for n in (2, 4):
            add(f"score/{name}/mirror/{n}p", "scorecard", n, [D] * n, o, 2000)
            for a in ARCHS:
                add(f"score/{name}/{a}/{n}p", "scorecard", n, vs(a, n), o, 2000)
    for n in (2, 4):
        add(f"score/J2/mirror/{n}p", "scorecard", n, [D] * n, J2, 2000)
    for name, o in BASELINES.items():
        for n in (2, 4):
            add(f"base/{name}/{n}p", "baselines", n, [D] * n, o, 2000)
    return p.list()


def contingency(scale: float = 1.0) -> list:
    """Only if A4 / A35 fail at pull_min_bid 14."""
    p = _Plan(scale)
    o = {"pull_min_bid": 16}
    for n in (2, 4):
        p.add(f"cont/mirror/16/{n}p", "contingency 16", n, [D] * n, o, 2000)
    p.add("cont/rush/16/2p", "contingency 16", 2, p.vs("rush_pull", 2), o, 4000)
    p.add("cont/rush/16/4p", "contingency 16", 4, p.vs("rush_pull", 4), o, 2000)
    return p.list()


def rescale(cfgs: list, factor: float) -> list:
    """Scale stage-1 games by `factor` (budget rule), respecting each config's floor."""
    out = []
    for c in cfgs:
        games = max(c["floor"], int(c["games"] * factor)) if factor < 1 else c["games"]
        out.append({**c, "games": min(c["games"], max(4, games))})
    return out

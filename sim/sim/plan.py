"""Sim plan 003 configs. Each: id, block, stage, n, bots (per seat template), opts, games.

Stage 0 = calibration (gift probes with M2 priors, v_pull 6.2) + pass-0 core. Stage 1 = everything
else, run with the calibrated joker values and v_pull. Default pull_cost is flat14 everywhere
except the pull block.
"""

from __future__ import annotations

from engine.game import SPEC

D = "drafter"
ARCHS = ("arch_small", "arch_kinds", "arch_straights", "arch_upper")
SPACE_BARS = ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card")
JO_BARS = ("cash_in", "face_chip", "card")
PULL_COSTS = ("flat14", "flat16", "escalate", "flat12")  # flat12 = 0.2.0 reference only
# A28 boards besides S (default) and S-shared (shop block): name -> option overrides
BOARDS = {
    "J": {"board": "jokers_only"},
    "S0": {"dice_set": "none"},
    "S2": {"dice_set": "two"},
    "J0": {"board": "jokers_only", "dice_set": "none"},
}
BASELINES = {
    "jokers_off": {"jokers": "off"},
    "action_off": {"action_phase": "off"},
    "pull_none": {"pull_cost": "none"},
    "jokers_off_none": {"jokers": "off", "dice_set": "none"},
}
# stage-1 floors when the budget rule scales games down (plan 003 §Sim plan)
FLOORS = {"abl/spaces/": 4000, "pull/rush/": 3000}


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


def plan_003(scale: float = 1.0) -> list:
    out: dict = {}

    def add(cid, block, n, bots, opts, games, stage=1):
        if cid in out:
            raise ValueError(f"duplicate config {cid}")
        out[cid] = _cfg(cid, block, stage, n, bots, opts, max(4, int(games * scale)))

    def vs(probe, n):
        return [probe] + [D] * (n - 1)

    # ---- stage 0
    for j in SPEC["jokers"]:
        add(f"gift/{j}/2p", "calibrate", 2, [f"gift_{j}", "builder"], {}, 2000, 0)
    add("gift/pull/2p", "calibrate", 2, ["gift_pull", "builder"], {}, 2000, 0)
    for n in (2, 4):
        add(f"core0/{D}/{n}p", "core0", n, [D] * n, {}, 2000, 0)
    # ---- stage 1
    for n in (1, 2, 4):
        add(f"core/{D}/{n}p", "core", n, [D] * n, {}, 5000)
    for n in (2, 4):
        add(f"core/builder/{n}p", "core", n, ["builder"] * n, {}, 2000)
    for a, b, games in ((D, "greedy+", 5000), (D, "random", 2000), ("greedy", "random", 2000)):
        add(f"match/{a}-{b}/2p", "matchups", 2, [a, b], {}, games)
    for a in ARCHS:
        for n in (2, 4):
            add(f"arch/{a}/{n}p", "archetypes", n, vs(a, n), {}, 2000)
    for pc in PULL_COSTS:
        add(f"pull/rush/{pc}/2p", "pull", 2, vs("rush_pull", 2), {"pull_cost": pc}, 4000)
        add(f"pull/rush/{pc}/4p", "pull", 4, vs("rush_pull", 4), {"pull_cost": pc}, 2000)
        if pc != "flat14":  # the flat14 mirror is the core block
            for n in (2, 4):
                add(f"pull/mirror/{pc}/{n}p", "pull", n, [D] * n, {"pull_cost": pc}, 2000)
    # scratch rule block (A11, A37, A38)
    k3 = {"scrapper_keep": 3}
    add("scr/joker/gift_scrapper_keep3/2p", "scratch", 2, ["gift_scrapper", "builder"], k3, 3000)
    add("scr/joker/scratcher_gift_all/2p", "scratch", 2, ["scratcher_gift", "builder"], {}, 3000)
    add("scr/joker/scratcher_gift_keep3/2p", "scratch", 2, ["scratcher_gift", "builder"], k3, 3000)
    p1 = {"scratch_rule": "plus1"}
    p2 = {"scratch_rule": "plus2"}
    for n in (2, 4):
        add(f"scr/plus1/mirror/{n}p", "scratch", n, [D] * n, p1, 2000)
        add(f"scr/plus2/mirror/{n}p", "scratch", n, [D] * n, p2, 2000)
    add("scr/plus1/scratcher/2p", "scratch", 2, vs("scratcher", 2), p1, 3000)
    add("scr/plus1/gift_scrapper/2p", "scratch", 2, ["gift_scrapper", "builder"], p1, 3000)
    add("scr/plus2/scratcher/2p", "scratch", 2, vs("scratcher", 2), p2, 3000)
    add("scr/plus2/scratcher/4p", "scratch", 4, vs("scratcher", 4), p2, 2000)
    add("scr/all/mirror/2p", "scratch", 2, [D] * 2, {"scratch_rule": "all"}, 2000)
    # seat rule reference (A14, A36)
    sep = {"seat_space": "separate"}
    for n in (2, 4):
        add(f"seat/separate/mirror/{n}p", "seat", n, [D] * n, sep, 2000)
    add("seat/separate/bar_turn_order/2p", "seat", 2, vs("bar_turn_order", 2), sep, 5000)
    # 0.2.0 shared shop (reference)
    sh = {"shop_mode": "shared"}
    for n in (2, 4):
        add(f"shop/shared/mirror/{n}p", "shop", n, [D] * n, sh, 2000)
        for a in ARCHS:
            add(f"shop/shared/{a}/{n}p", "shop", n, vs(a, n), sh, 2000)
    for n in (2, 4):
        add(f"chip/gain2/mirror/{n}p", "chip", n, [D] * n, {"face_chip_gain": 2}, 2000)
    # ablations
    for sp in SPACE_BARS:
        add(f"abl/spaces/bar_{sp}/2p", "ablation, spaces", 2, vs(f"bar_{sp}", 2), {}, 5000)
        add(f"abl/spaces/bar_{sp}/4p", "ablation, spaces", 4, vs(f"bar_{sp}", 4), {}, 2000)
    jo = {"board": "jokers_only"}
    for sp in JO_BARS:
        add(
            f"abl/jokers_only/bar_{sp}/2p", "ablation, jokers_only", 2, vs(f"bar_{sp}", 2), jo, 3000
        )
        add(
            f"abl/jokers_only/bar_{sp}/4p", "ablation, jokers_only", 4, vs(f"bar_{sp}", 4), jo, 2000
        )
    # A28 scorecard boards (S = core + archetypes blocks)
    for name, o in BOARDS.items():
        for n in (2, 4):
            add(f"score/{name}/mirror/{n}p", "scorecard", n, [D] * n, o, 2000)
            for a in ARCHS:
                add(f"score/{name}/{a}/{n}p", "scorecard", n, vs(a, n), o, 2000)
    for name, o in BASELINES.items():
        for n in (2, 4):
            add(f"base/{name}/{n}p", "baselines", n, [D] * n, o, 2000)
    return list(out.values())


def rescale(cfgs: list, factor: float) -> list:
    """Scale stage-1 games by `factor` (budget rule), respecting each config's floor."""
    out = []
    for c in cfgs:
        games = max(c["floor"], int(c["games"] * factor)) if factor < 1 else c["games"]
        out.append({**c, "games": min(c["games"], max(4, games))})
    return out

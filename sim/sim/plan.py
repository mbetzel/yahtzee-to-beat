"""Sim plan 002 configs. Each: id, block, stage, n, bots (per seat template), opts, games.

Stage 0 = calibration (gift probes with M3 priors) + pass-0 core. Stage 1 = everything else, run
with the calibrated joker values.
"""

from __future__ import annotations

from engine.game import SPEC

D = "drafter"
BOARD_SPACES = list(SPEC["spaces"])
JO_SPACES = [*SPEC["jokers_only"]["spaces"], "card"]
SCORECARD = {
    "shared": {},
    "bump": {"shop_mode": "bump"},
    "cards": {"shop_mode": "cards"},
    "purchase1": {"shop_mode": "purchase"},
    "purchase1.5": {"shop_mode": "purchase", "price_scale": 1.5},
    "purchase2": {"shop_mode": "purchase", "price_scale": 2.0},
    "purchase_all": {"shop_mode": "purchase", "purchase_pay": "all"},
    "noextra": {"extra_spaces": "none"},
    "jo_cards": {"board": "jokers_only"},
    "jo_purchase": {"board": "jokers_only", "shop_mode": "purchase"},
}
ARCHS = ("arch_small", "arch_kinds", "arch_straights", "arch_upper")


def _cfg(cid, block, stage, n, bots, opts, games):
    return {
        "id": cid,
        "block": block,
        "stage": stage,
        "n": n,
        "bots": bots,
        "opts": opts,
        "games": games,
    }


def plan_002(scale: float = 1.0) -> list:
    out: dict = {}

    def add(cid, block, n, bots, opts, games, stage=1):
        if cid not in out:
            out[cid] = _cfg(cid, block, stage, n, bots, opts, max(4, int(games * scale)))

    def vs(probe, n):
        return [probe] + [D] * (n - 1)

    for j in SPEC["jokers"]:
        add(f"gift/{j}/2p", "calibrate", 2, [f"gift_{j}", "builder"], {}, 2000, 0)
    for n in (2, 4):
        for b in (D, "builder"):
            add(f"core0/{b}/{n}p", "core0", n, [b] * n, {}, 2000, 0)
    for n in (1, 2, 4):
        for b in (D, "builder"):
            add(f"core/{b}/{n}p", "core", n, [b] * n, {}, 5000)
    for a, b in ((D, "greedy+"), (D, "random"), ("greedy", "random")):
        add(f"match/{a}-{b}/2p", "matchups", 2, [a, b], {}, 5000)
    for a in ARCHS:
        for n in (2, 4):
            add(f"arch/{a}/{n}p", "archetypes", n, vs(a, n), {}, 2000)
    for pc in ("flat12", "flat10", "flat8"):
        add(f"probe/rush_pull/{pc}/2p", "probes", 2, vs("rush_pull", 2), {"pull_cost": pc}, 2000)
        add(f"probe/pullmirror/{pc}/2p", "probes", 2, [D, D], {"pull_cost": pc}, 2000)
    add("probe/scratcher/2p", "probes", 2, vs("scratcher", 2), {}, 2000)
    for d in ("d6hi", "d6mid", "d6even", "d6odd"):
        add(f"probe/die_{d}/2p", "probes", 2, vs(f"die_{d}", 2), {}, 2000)
    for board, spaces in (("spaces", BOARD_SPACES), ("jokers_only", JO_SPACES)):
        for sp in spaces:
            for n in (2, 4):
                o = {} if board == "spaces" else {"board": "jokers_only"}
                add(f"abl/{board}/bar_{sp}/{n}p", "ablation", n, vs(f"bar_{sp}", n), o, 2000)
        for n in (2, 4):  # drafter mirror reference for the ablation
            o = {} if board == "spaces" else {"board": "jokers_only"}
            add(f"abl/{board}/mirror/{n}p", "ablation", n, [D] * n, o, 2000)
    for name, o in SCORECARD.items():
        for n in (2, 4):
            if name == "shared":
                continue  # = core drafter mirror and arch block
            add(f"score/{name}/mirror/{n}p", "scorecard", n, [D] * n, o, 2000)
            for a in ARCHS:
                add(f"score/{name}/{a}/{n}p", "scorecard", n, vs(a, n), o, 2000)
    sweeps = {
        "space_slots=single": {"space_slots": "single"},
        "turn_order_effect=first": {"turn_order_effect": "first"},
        "jokers_only_row=n+1": {"board": "jokers_only", "jokers_only_row": "players_plus_1"},
        "jokers_only_row=n+3": {"board": "jokers_only", "jokers_only_row": "players_plus_3"},
        "shop_refill=each_buy": {"shop_refill": "each_buy"},
        "start_joker=none|shared": {"start_joker": "none"},
        "start_joker=none|jokers_only": {"board": "jokers_only", "start_joker": "none"},
        "jokers_max=3": {"jokers_max": 3},
    }
    for name, o in sweeps.items():
        for n in (2,) if name == "jokers_max=3" else (2, 4):  # 3 is the 4p default
            add(f"sweep/{name}/{n}p", "sweeps", n, [D] * n, o, 2000)
    add("sweep/jokers_max=5/2p", "sweeps", 2, [D, D], {"jokers_max": 5}, 2000)
    oat = {
        "price_scale=0": {"price_scale": 0},
        "pull_cost=none": {"pull_cost": "none"},
        "jokers=off": {"jokers": "off"},
        "action_phase=off": {"action_phase": "off"},
    }
    for name, o in oat.items():
        for n in (2, 4):
            add(f"oat/{name}/{n}p", "oat", n, [D] * n, o, 2000)
    return list(out.values())

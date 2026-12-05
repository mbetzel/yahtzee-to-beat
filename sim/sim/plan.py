"""Sim plan 001 configs. Each: id, block, n, bots (per seat template), opts, games."""

from __future__ import annotations

from engine.game import SPEC

B = "builder"


def _cfg(cid, block, n, bots, opts, games):
    return {"id": cid, "block": block, "n": n, "bots": bots, "opts": opts, "games": games}


def plan_001(scale: float = 1.0) -> list:
    out = []

    def add(cid, block, n, bots, opts, games):
        out.append(_cfg(cid, block, n, bots, opts, max(4, int(games * scale))))

    for n in (1, 2, 4):
        add(f"core/mirror/{n}p", "core", n, [B] * n, {}, 5000)
    for a, b in (("builder", "greedy"), ("builder", "random"), ("greedy", "random")):
        add(f"match/{a}-{b}/2p", "match", 2, [a, b], {}, 5000)
    probes = ["scratcher"] + [f"space_{s}" for s in SPEC["spaces"]]
    probes += [f"die_{d}" for d in ("d6hi", "d6mid", "d6even", "d6odd")]
    for pr in probes:
        for n in (2, 4):
            add(f"probe/{pr}/{n}p", "probe", n, [pr] + [B] * (n - 1), {}, 2000)
    for pc in SPEC["options"]["pull_cost"]:
        for pm in (6, 7, 8):
            for n in (2, 4):
                o = {"pull_cost": pc, "pull_max": pm}
                add(f"pull/{pc}/{pm}/mirror/{n}p", "pull", n, [B] * n, o, 2000)
                add(f"pull/{pc}/{pm}/rush/{n}p", "pull", n, ["rush_pull"] + [B] * (n - 1), o, 2000)
    for pl in SPEC["options"]["placement"]:
        for od in SPEC["options"]["order"]:
            for n in (2, 4):
                o = {"placement": pl, "order": od}
                add(f"place/{pl}/{od}/mirror/{n}p", "place", n, [B] * n, o, 2000)
                if od == "space":
                    add(
                        f"place/{pl}/{od}/turnorder/{n}p",
                        "place",
                        n,
                        ["space_turn_order"] + [B] * (n - 1),
                        o,
                        2000,
                    )
    for lm in SPEC["options"]["level_mode"]:
        for ls in SPEC["options"]["level_scale"]:
            for n in (2, 4):
                o = {"level_mode": lm, "level_scale": ls}
                for wk in ("weak_pair", "weak_upper", "weak_chance"):
                    add(f"weak/{lm}/{ls}/{wk}/{n}p", "weak", n, [wk] + [B] * (n - 1), o, 2000)
    for ds in SPEC["options"]["die_set"]:
        o = {"die_set": ds}
        add(f"dice/{ds}/mirror/2p", "dice", 2, [B, B], o, 2000)
        types = ["d6hi", "d6mid", "d6even", "d6odd"] + (["d8", "d12"] if ds != "d6" else [])
        for t in types:
            add(f"dice/{ds}/die_{t}/2p", "dice", 2, [f"die_{t}", B], o, 2000)
    for k, v in (("pull_draw", "random"), ("space_costs", "base"), ("action_phase", "off")):
        for n in (2, 4):
            add(f"oat/{k}={v}/{n}p", "oat", n, [B] * n, {k: v}, 2000)
    return out

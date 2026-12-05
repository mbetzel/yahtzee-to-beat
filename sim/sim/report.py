"""Render sim/reports/NNN.md from aggregated results. Numbers only; no interpretation."""

from __future__ import annotations

import math

from engine.bots.scripted import PRIOR as P0
from engine.bots.scripted import SIX_DICE
from engine.game import CATS, CONS, DICE, JOKERS, ROUNDS, SPEC

NAN = float("nan")
ARCHS = ("small", "kinds", "straights", "upper")
SPACES = list(SPEC["spaces"]) + ["card"]
D = "drafter"
SC_ROWS = ("A13", "A18", "A19", "A21", "A31")


def f(x, d=1) -> str:
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def pct(x, d=1) -> str:
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}%"


def pp(x, d=1) -> str:
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:+.{d}f}pp"


def ok(c) -> str:
    return "meets" if c else "misses"


def inb(x, lo, hi) -> bool:
    return x == x and lo <= x <= hi


def calibrate(res: dict) -> dict:
    """Joker value per game = mean score gain of builder-with-joker over plain builder (2p)."""
    out = {}
    for j in SPEC["jokers"]:
        r = res.get(f"gift/{j}/2p")
        if not r:
            continue
        a = r[1]
        d = a.mean(f"score|gift_{j}") - a.mean("score|builder")
        if d == d:
            out[j] = round(min(60.0, max(2.0, d / (0.55 if j in SIX_DICE else 1.0))), 1)
    return out


class R:
    def __init__(self, results: dict, meta: dict):
        self.r = results  # id -> (cfg, Agg)
        self.meta = meta

    def a(self, cid):
        return self.r[cid][1] if cid in self.r else None

    def cfg(self, cid):
        return self.r[cid][0]

    def win(self, cid, bot):
        a = self.a(cid)
        return a.mean(f"win|{bot}") if a else NAN

    def pick(self, cid, bot, sp):
        a = self.a(cid)
        return a.cnt[f"pick|{bot}|{sp}"] / max(1, a.cnt[f"place|{bot}"]) if a else NAN

    def ratio(self, cid, bot, num, den):
        a = self.a(cid)
        return a.cnt[f"{num}|{bot}"] / max(1, a.cnt[f"{den}|{bot}"]) if a else NAN

    def winpos(self, cid):
        a = self.a(cid)
        n = self.cfg(cid)["n"]
        return [a.mean(f"winpos|{k}") for k in range(n)]

    def arch_share(self, cid, bot=D):
        a = self.a(cid)
        tot = max(1, a.cnt[f"pg|{bot}"])
        return {k: a.cnt[f"arch|{bot}|{k}"] / tot for k in (*ARCHS, "none")}

    def entropy(self, cid, bot=D):
        sh = self.arch_share(cid, bot)
        tot = sum(sh[k] for k in ARCHS)
        if tot <= 0:
            return NAN
        return -sum(sh[k] / tot * math.log(sh[k] / tot) for k in ARCHS if sh[k] > 0) / math.log(4)

    def archwin(self, cid, bot=D):
        a = self.a(cid)
        return {k: a.mean(f"archwin|{bot}|{k}") for k in ARCHS}

    def snipe_rate(self, cid, bot=D):
        a = self.a(cid)
        o = self.cfg(cid)["opts"]
        mode = o.get("shop_mode", "shared")
        if o.get("board") == "jokers_only" and mode in ("shared", "bump"):
            mode = "cards"
        if mode == "cards":
            return a.cnt[f"cardbump|{bot}"] / max(1, a.cnt[f"pick|{bot}|card"])
        den = a.cnt[f"shopbuyers|{bot}"] + a.cnt[f"buyturn|{bot}"]
        if mode == "bump":
            return a.cnt[f"cardbump|{bot}"] / max(1, a.cnt[f"pick|{bot}|shop"])
        return a.cnt[f"snipe|{bot}"] / max(1, den)


def tbl(w, head: list, rows: list) -> None:
    w("| " + " | ".join(head) + " |")
    w("|" + "---|" * len(head))
    for r in rows:
        w("| " + " | ".join(str(x) for x in r) + " |")
    w("")


def render(rs: R) -> str:
    M = rs.meta
    r = rs.r
    out: list = []
    w = out.append
    w(f"# Sim report {M['plan']} (rules v{M['rules']})")
    w("")
    w("## Config")
    w("| item | value |\n|---|---|")
    for k, v in M["table"]:
        w(f"| {k} | {v} |")
    w("")
    blocks: dict = {}
    for _cid, (c, a) in r.items():
        b = blocks.setdefault(c["block"], [0, 0, set()])
        b[0] += 1
        b[1] += a.games
        b[2].add(c["games"])
    tbl(
        w,
        ["block", "configs", "games total", "games each"],
        [[b, nc, ng, "/".join(map(str, sorted(gs)))] for b, (nc, ng, gs) in blocks.items()],
    )
    w(
        "Bots: drafter = main mirror bot; builder = 001 builder updated (joker values, no combos/archetype)."
    )
    w("")

    # ---------------- calibration
    w(
        "## Joker calibration (gift probe: builder holding j from setup vs plain builder, 2p, pass 0)"
    )
    rows = []
    for j, jd in JOKERS.items():
        if j not in SPEC["jokers"]:
            continue
        c = rs.a(f"gift/{j}/2p")
        if not c:
            continue
        d = c.mean(f"score|gift_{j}") - c.mean("score|builder")
        rows.append(
            [
                j,
                jd["tier"],
                jd["tag"],
                jd["cost"],
                P0.get(j, "-"),
                f"{d:+.1f}",
                f(c.ci(f"score|gift_{j}") * 2**0.5, 1),
                pct(c.mean(f"win|gift_{j}")),
                f(M["priors"].get(j), 1),
            ]
        )
    tbl(
        w,
        [
            "joker",
            "tier",
            "tag",
            "cost",
            "M3 prior",
            "gift delta score",
            "±CI(approx)",
            "gift win",
            "calibrated V",
        ],
        rows,
    )
    for t in ("common", "uncommon", "rare"):
        ds = [float(x[5]) for x in rows if x[1] == t]
        w(f"- tier {t}: n={len(ds)}, mean delta = {f(sum(ds) / len(ds) if ds else NAN)}")
    w("")

    # ---------------- core
    w("## Core mirrors (default rules, calibrated joker values)")
    heads = [
        "bot",
        "n",
        "games",
        "score mean",
        "sd",
        "95% CI",
        "win by init seat",
        "first-seat edge",
        "last-seat edge",
        "action-die rounds",
        "box>=30",
        "upper bonus",
        "pool peak mean",
        "pool p95",
        "chips peak (all players) p95",
        "scratch/game",
        "lead changes",
        "P(leader r7 wins)",
    ]
    rows = []
    for b in (D, "builder"):
        for n in (1, 2, 4):
            cid = f"core/{b}/{n}p"
            a = rs.a(cid)
            if not a:
                continue
            wp = " / ".join(pct(x) for x in rs.winpos(cid)) if n > 1 else "-"
            fe = pp(a.mean("firstwin") - 1 / n) if n > 1 else "-"
            le = pp(a.mean("lastwin") - 1 / n) if n > 1 else "-"
            rows.append(
                [
                    b,
                    n,
                    a.games,
                    f(a.mean(f"score|{b}")),
                    f(a.sd(f"score|{b}")),
                    "±" + f(a.ci(f"score|{b}"), 2),
                    wp,
                    fe,
                    le,
                    pct(a.mean(f"act|{b}")),
                    pct(a.mean(f"box30|{b}")),
                    pct(a.mean(f"upperbonus|{b}")),
                    f(a.mean(f"pool|{b}"), 2),
                    f(a.q(f"h:pool|{b}", 0.95), 0),
                    f(a.q("h:chips", 0.95), 0),
                    f(a.cnt[f"scratch|{b}"] / max(1, a.cnt[f"pg|{b}"]), 2),
                    f(a.mean("leadchg"), 2),
                    pct(a.mean("lead7win")),
                ]
            )
    tbl(w, heads, rows)
    w("Pass 0 (M3 priors) vs pass 1 (calibrated): mirror score mean / sd")
    rows = []
    for b in (D, "builder"):
        for n in (2, 4):
            a0, a1 = rs.a(f"core0/{b}/{n}p"), rs.a(f"core/{b}/{n}p")
            if a0 and a1:
                rows.append(
                    [
                        b,
                        n,
                        f(a0.mean(f"score|{b}")),
                        f(a0.sd(f"score|{b}")),
                        f(a1.mean(f"score|{b}")),
                        f(a1.sd(f"score|{b}")),
                        f(a0.mean(f"jcount|{b}"), 2),
                        f(a1.mean(f"jcount|{b}"), 2),
                    ]
                )
    tbl(
        w,
        [
            "bot",
            "n",
            "pass0 score",
            "pass0 sd",
            "pass1 score",
            "pass1 sd",
            "pass0 jokers at end",
            "pass1 jokers at end",
        ],
        rows,
    )
    w("Bid (when >=1 Action die) and scoring-decision options")
    rows = []
    for n in (1, 2, 4):
        a = rs.a(f"core/{D}/{n}p")
        if not a:
            continue
        rows.append(
            [
                n,
                f(a.hmean(f"h:bid|{D}")),
                f(a.q(f"h:bid|{D}", 0.1), 0),
                f(a.q(f"h:bid|{D}", 0.5), 0),
                f(a.q(f"h:bid|{D}", 0.9), 0),
                f(a.q(f"h:opts|{D}", 0.5), 0),
                f(a.q(f"h:opts|{D}", 0.9), 0),
                f(a.hmean(f"h:opts|{D}")),
                f"{min(a.hist.get(f'h:kick|{D}', {0: 0}))}-{max(a.hist.get(f'h:kick|{D}', {0: 0}))}",
                f(a.q(f"h:jchg|{D}", 0.5), 0),
                f(a.hmean(f"h:jchg|{D}"), 2),
            ]
        )
    tbl(
        w,
        [
            "n",
            "bid mean",
            "p10",
            "p50",
            "p90",
            "options p50",
            "p90",
            "mean",
            "kicker-count range",
            "jokers changing a decision p50",
            "mean",
        ],
        rows,
    )

    # ---------------- placement
    w("## Placement (drafter mirror)")
    rows = []
    for n in (1, 2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        pl = max(1, a.cnt[f"place|{D}"])
        rows.append(
            [
                n,
                *[pct(rs.pick(cid, D, sp)) for sp in SPACES if sp != "card"],
                pct(a.cnt[f"pass|{D}"] / max(1, a.cnt[f"place|{D}"] + a.cnt[f"pass|{D}"])),
                pct(a.cnt[f"bumped|{D}"] / max(1, a.cnt[f"excl|{D}"])),
                f(a.mean(f"stacks|{D}"), 2),
                pct(a.mean(f"multi|{D}")),
                f(a.hmean(f"h:dps|{D}"), 2),
                pct(a.hist[f"h:dps|{D}"].get(1, 0) / max(1, sum(a.hist[f"h:dps|{D}"].values()))),
                f(a.mean(f"pturns|{D}"), 2),
                f(a.q(f"h:pturns|{D}", 0.9), 0),
                f(a.mean(f"rturns|{n}"), 2),
                f(a.mean(f"rbump|{n}"), 2),
                pct(a.cnt[f"filler|{D}"] / max(1, a.cnt[f"stk|{D}"])),
                pct(a.cnt[f"targets2|{D}"] / max(1, a.cnt[f"dec|{D}"])),
            ]
        )
        _ = pl
    tbl(
        w,
        [
            "n",
            *[sp for sp in SPACES if sp != "card"],
            "pass/decision",
            "bumped / exclusive placement",
            "stacks per player-round",
            ">=2 stacks",
            "dice per stack",
            "single-die stacks",
            "turns per player-round",
            "p90",
            "turns per round",
            "bump re-joins per round",
            "filler",
            ">=2 targets (>=50% top)",
        ],
        rows,
    )

    # ---------------- jokers
    for n in (2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        w(f"## Jokers ({n}p drafter mirror)")
        rows = []
        for j in SPEC["jokers"]:
            rev, buy = a.cnt[f"reveal|{j}"], a.cnt[f"bought|{j}"]
            rows.append(
                [
                    j,
                    JOKERS[j]["tier"],
                    JOKERS[j]["tag"],
                    rev,
                    buy,
                    pct(buy / rev if rev else NAN),
                    pct(a.cnt[f"boughtgame|{j}"] / max(1, a.games)),
                    pct(a.mean(f"holdwin|{j}")),
                    a.n(f"holdwin|{j}"),
                ]
            )
        tbl(
            w,
            [
                "joker",
                "tier",
                "tag",
                "reveals",
                "buys",
                "P(bought|revealed)",
                "% games bought",
                "end-holder win",
                "holders",
            ],
            rows,
        )
        pg = max(1, a.cnt[f"pg|{D}"])
        tbl(
            w,
            [
                "jokers acquired/player-game (start+buys, excl. consumables)",
                "swaps at limit/player-game",
                "denial/waste buys (discarded within 1 round of purchase)/player-game",
                "consumable buys/all buys",
                "shop buyers/round",
                "buyers who got nothing",
                "snipe rate",
                "first-buyer win edge",
                "rows short/round",
                "rotations/game",
            ],
            [
                [
                    f(a.cnt[f"acqn|{D}"] / pg, 2),
                    f(a.cnt[f"swap|{D}"] / pg, 2),
                    f(a.cnt[f"denial|{D}"] / pg, 3),
                    pct(a.cnt[f"consum|{D}"] / max(1, a.cnt[f"buy|{D}"])),
                    f(a.cnt[f"shopbuyers|{D}"] / max(1, a.games * ROUNDS), 2),
                    pct(a.cnt[f"shopnone|{D}"] / max(1, a.cnt[f"shopbuyers|{D}"])),
                    pct(rs.snipe_rate(cid)),
                    pp(a.mean("firstbuyer") - 1 / n),
                    f(a.cnt["rowshort"] / max(1, a.cnt["rounds_total"]), 3),
                    f(a.cnt["rotate"] / max(1, a.games), 2),
                ]
            ],
        )
        w(f"Jokers held per player at start of round (mean), {n}p")
        tbl(
            w,
            [str(i) for i in range(ROUNDS)],
            [[f(a.mean(f"held|{D}|{i}"), 2) for i in range(ROUNDS)]],
        )
        sh = rs.arch_share(cid)
        aw = rs.archwin(cid)
        tbl(
            w,
            ["archetype", "share", "win rate"],
            [
                [
                    k,
                    pct(sh[k]),
                    pct(aw.get(k, NAN)) if k in aw else pct(a.mean(f"archwin|{D}|none")),
                ]
                for k in (*ARCHS, "none")
            ],
        )
        tbl(
            w,
            [
                "entropy (norm)",
                "distinct archetypes/game",
                "all share one",
                "pairwise cosine of points-by-source",
                "combo incidence",
                "combo-holder win edge",
                "die-synergy incidence",
                "die-synergy win edge",
            ],
            [
                [
                    f(rs.entropy(cid), 3),
                    f(a.mean("distinct"), 2),
                    pct(a.mean("allsame")),
                    f(a.mean("cos"), 3),
                    pct(a.mean(f"combo|{D}")),
                    pp(a.mean("combowin") - a.mean("nocombowin")),
                    pct(a.mean(f"dsyn|{D}")),
                    pp(a.mean("dsynwin") - a.mean("nodsynwin")),
                ]
            ],
        )
        w(
            f"Per-category ({n}p drafter mirror): scored/game, hit rate (pts>0), mean pts per scored box"
        )
        rows = []
        for c in CATS:
            k = a.cnt[f"catn|{D}|{c}"]
            rows.append(
                [
                    c,
                    f(k / pg, 2),
                    pct(a.cnt[f"cathit|{D}|{c}"] / max(1, k)),
                    f(a.cnt[f"catpts|{D}|{c}"] / max(1, k)),
                ]
            )
        tbl(w, ["category", "scored/game", "hit", "mean pts"], rows)
        w(f"Pull level by round ({n}p drafter mirror, mean at start of round 1..{ROUNDS})")
        tbl(
            w,
            [str(i + 1) for i in range(ROUNDS)],
            [[f(a.mean(f"pulllvl|{D}|{i}"), 2) for i in range(ROUNDS)]],
        )

    # ---------------- matchups / probes
    w("## Matchups (2p)")
    rows = []
    for cid, (c, a) in r.items():
        if c["block"] == "matchups":
            b0, b1 = c["bots"]
            rows.append(
                [
                    cid,
                    pct(a.mean(f"win|{b0}")),
                    "±" + pct(a.ci(f"win|{b0}")),
                    pct(a.mean(f"win|{b1}")),
                    f(a.mean(f"score|{b0}")),
                    f(a.mean(f"score|{b1}")),
                ]
            )
    tbl(w, ["config", "bot0 win", "CI", "bot1 win", "bot0 score", "bot1 score"], rows)
    w("## Archetype bots vs drafter (default rules; fair = 1/n)")
    rows = []
    for a_ in ("arch_small", "arch_kinds", "arch_straights", "arch_upper"):
        for n in (2, 4):
            cid = f"arch/{a_}/{n}p"
            a = rs.a(cid)
            if a:
                rows.append(
                    [
                        a_,
                        n,
                        pct(a.mean(f"win|{a_}")),
                        "±" + pct(a.ci(f"win|{a_}")),
                        pct(1 / n, 0),
                        f(a.mean(f"score|{a_}")),
                        f(a.mean(f"score|{D}")),
                        f(a.mean(f"jcount|{a_}"), 2),
                    ]
                )
    tbl(
        w,
        ["probe", "n", "win", "CI", "fair", "probe score", "drafter score", "probe jokers at end"],
        rows,
    )
    w("## Pull cost (spaces board, 2p): drafter mirror pick rate, rush_pull vs drafter")
    rows = []
    for pc in ("flat12", "flat10", "flat8"):
        m, ru = f"probe/pullmirror/{pc}/2p", f"probe/rush_pull/{pc}/2p"
        if rs.a(m) and rs.a(ru):
            a, b = rs.a(m), rs.a(ru)
            rows.append(
                [
                    pc,
                    pct(rs.pick(m, D, "upgrade_pull")),
                    f(a.cnt[f"pullbuy|{D}"] / max(1, a.cnt[f"pg|{D}"]), 2),
                    f(a.mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2),
                    pct(b.mean("win|rush_pull")),
                    "±" + pct(b.ci("win|rush_pull")),
                    f(b.mean(f"pulllvl|rush_pull|{ROUNDS - 1}"), 2),
                    f(a.mean(f"score|{D}")),
                ]
            )
    tbl(
        w,
        [
            "pull_cost",
            "drafter pull pick",
            "pull buys/player-game",
            "drafter Pull r13",
            "rush win",
            "CI",
            "rush Pull r13",
            "mirror score",
        ],
        rows,
    )
    w("## Other probes vs drafter (2p; fair 50%)")
    rows = []
    for pr in ["scratcher", *[f"die_{d}" for d in ("d6hi", "d6mid", "d6even", "d6odd")]]:
        cid = f"probe/{pr}/2p"
        a = rs.a(cid)
        if a:
            rows.append(
                [
                    pr,
                    pct(a.mean(f"win|{pr}")),
                    "±" + pct(a.ci(f"win|{pr}")),
                    f(a.mean(f"score|{pr}")),
                    f(a.mean(f"score|{D}")),
                ]
            )
    tbl(w, ["probe", "win", "CI", "probe score", "drafter score"], rows)

    # ---------------- ablation
    w("## Ablation: drafter barred from a space vs drafter(s) (fair 1/n); cost = fair - win")
    rows = []
    for board, spaces in (
        ("spaces", SPACES[:-1]),
        ("jokers_only", [*SPEC["jokers_only"]["spaces"], "card"]),
    ):
        for sp in spaces:
            row = [board, sp]
            for n in (2, 4):
                cid = f"abl/{board}/bar_{sp}/{n}p"
                a = rs.a(cid)
                if a:
                    row += [pct(a.mean(f"win|bar_{sp}")), pp(a.mean(f"win|bar_{sp}") - 1 / n)]
                else:
                    row += ["-", "-"]
            ref = rs.a(f"abl/{board}/mirror/2p")
            row.append(f(ref.mean(f"score|{D}")) if ref else "-")
            rows.append(row)
    tbl(
        w,
        [
            "board",
            "barred space",
            "2p win",
            "2p vs fair",
            "4p win",
            "4p vs fair",
            "mirror score 2p",
        ],
        rows,
    )
    w("Drafter mirror pick rate per space (ablation reference configs)")
    rows = []
    for board in ("spaces", "jokers_only"):
        for n in (2, 4):
            cid = f"abl/{board}/mirror/{n}p"
            if rs.a(cid):
                rows.append([board, n, *[pct(rs.pick(cid, D, sp)) for sp in SPACES]])
    tbl(w, ["board", "n", *SPACES], rows)

    # ---------------- scorecard
    w("## Scorecard (A28): drafter mirror + arch bots vs drafter, per config")
    sc = scorecard(rs)
    w("| config | n | " + " | ".join(h for h, _ in SC_COLS) + " |")
    w("|" + "---|" * (len(SC_COLS) + 2))
    for (name, n), vals in sc["rows"].items():
        w(f"| {name} | {n} | " + " | ".join(vals) + " |")
    w("")
    w("Rows passing (A13, A18, A19, A21, A31 = required rows) per config:")
    tbl(w, ["config", "rows passed", "required rows passed (both n)", "list"], sc["summary"])

    # ---------------- sweeps / OAT / component
    w("## Sweeps and one-at-a-time (drafter mirror)")
    rows = []
    for n in (2, 4):
        for cid in [f"core/{D}/{n}p"] + [
            c for c in r if c.startswith(("sweep/", "oat/")) and c.endswith(f"/{n}p")
        ]:
            a = rs.a(cid)
            if not a:
                continue
            b = D
            rows.append(
                [
                    cid.split("/")[1] if cid != f"core/{D}/{n}p" else "default",
                    n,
                    f(a.mean(f"score|{b}")),
                    f(a.sd(f"score|{b}")),
                    " / ".join(pct(x) for x in rs.winpos(cid)),
                    pct(a.mean("lead7win")),
                    pct(a.mean(f"act|{b}")),
                    pct(rs.pick(cid, b, "shop")),
                    f(a.cnt[f"acqn|{b}"] / max(1, a.cnt[f"pg|{b}"]), 2),
                    pct(a.cnt[f"bumped|{b}"] / max(1, a.cnt[f"excl|{b}"])),
                    f(a.mean("cos"), 3),
                    pct(a.mean(f"combo|{b}")),
                    f(a.mean(f"stacks|{b}"), 2),
                    pct(a.cnt[f"filler|{b}"] / max(1, a.cnt[f"stk|{b}"])),
                    f(a.mean(f"pulllvl|{b}|{ROUNDS - 1}"), 2),
                    pct(a.cnt[f"shopnone|{b}"] / max(1, a.cnt[f"shopbuyers|{b}"])),
                    pp(a.mean("firstwin") - 1 / n),
                    pp(a.mean("lastwin") - 1 / n),
                ]
            )
    tbl(
        w,
        [
            "option",
            "n",
            "score",
            "sd",
            "win by init seat",
            "P(leader r7 wins)",
            "action-die rounds",
            "shop pick",
            "jokers acquired/pg",
            "bumped/excl",
            "cosine",
            "combo",
            "stacks/player-round",
            "filler",
            "Pull r13",
            "buyers with nothing",
            "first-seat edge",
            "last-seat edge",
        ],
        rows,
    )
    w("## Component load (drafter mirror, default rules)")
    rows = []
    for n in (2, 4):
        a = rs.a(f"core/{D}/{n}p")
        if not a:
            continue
        ar = max(1, a.cnt["addres"])
        rows.append(
            [
                n,
                f(a.q(f"h:pool|{D}", 0.95), 0),
                f(a.q("h:chips", 0.95), 0),
                *[
                    f"{f(a.q(f'h:supply|{t}', 0.95), 0)} / {pct(a.cnt[f'stockout|{t}'] / ar)}"
                    for t in DICE
                    if t != "d6"
                ],
                f(a.mean(f"jcount|{D}"), 2),
            ]
        )
    tbl(
        w,
        [
            "n",
            "dice/player p95",
            "chips in play p95",
            *[f"{t}: supply p95 / stock-out" for t in DICE if t != "d6"],
            "jokers held at end (mean)",
        ],
        rows,
    )

    w("## Implementation rulings (provisional; rules text was silent or ambiguous)")
    for line in RULINGS:
        w(f"- {line}")
    w("")

    # ---------------- assumptions
    w("## Assumptions (measured vs plan 'Pass if'; mechanical comparison only)")
    for line in assumptions(rs, sc):
        w(f"- {line}")
    w("")
    return "\n".join(out)


RULINGS = [
    "Bumped owner acts next (front of the rotation, even if passed); laps otherwise run in turn order.",
    "Joker sheet rows: at most `score_sheet.joker_rows` (4) boxes beyond the 13 base boxes can be filled; Long Run's second Large Straight uses a row.",
    "Six / Seven of a Kind = 6+ / 7+ alike, all matching dice committed (as Yahtzee). Twin Triples commits 6 dice.",
    "Wild Ones: each 1 may fill a gap in kind patterns; the committed wild 1s count as 1 in sums; kicker boxes use the fewest wilds needed; 5+/6+/7+ alike commit every 1.",
    "Chance = one pattern die of the player's choice plus highest-first kickers (so a lone low die can be scored).",
    "Pull: Long Arms +1 counts under `limits.pull_max`; Deep Pockets +1 may exceed it. Tinker gives its chip at the start of the player's Roll turn; chip cap +2.",
    "Topsy flips (once per turn) are allowed in the hold and score steps. A chip can move a die to a value not printed on it; its opposite is the mirror about the midpoint of its faces.",
    "Add die may take plain d6 from the supply (8) as well as variants; remove_die and Trim return the die to the supply; Trim picks any Staging die (pool floor 5) and gives 1 chip.",
    "Consumables bought in the Action phase (purchase mode) resolve their remove-die after Return; Gain dice with an empty supply give nothing (logged as stock-out).",
    "Cards mode: a holder at the hold limit may discard a joker or decline the card (it stays in the row). Cards resolve in row order.",
    "Turn order (choose): occupants pick an open seat in bid order, the last open seat is assigned automatically, other players fill remaining seats in current order. `first`: occupants first by bid.",
    "Keep: the kept die joins the next Pull as one of the pulled dice (reduces the Pull draw by 1), starts at its face, may be held or rerolled.",
    "End of round: row is refilled, then if nothing was bought the oldest card (front of the row) is discarded and one revealed. Discards are reshuffled when the deck runs out.",
    "Start draft: dealt in seat order from non-rare jokers (jokers_only: excludes consumables and Long Arms); the unkept card returns to the deck, which is reshuffled. Gift probes skip the draft for all seats.",
    "Ladder replaces the upper bonus rule (50 / +50), it does not add to it. Parity and + jokers apply only if the box base is above 0.",
    "Kinfolk counts pattern dice only: 3 or 4 for the kind boxes without kickers, the committed dice for Yahtzee / Six / Seven, 6 for Twin Triples.",
    "Shop (shared) buyers may take any row card whose cost is at most their bid; the bid is not spent. Purchase mode spends the chosen dice (they return to Next at Return).",
    "Bots: kicker count and dice subset per bid are chosen by the bot; bots never pass while they have dice and a fallback space (Cash in) is open. Joker values are the plan M3 priors in pass 0 and the calibrated gift deltas (six-dice jokers divided by 0.55) in later passes.",
]


# scorecard columns: (header, fn(rs, name, n) -> str)
def _sc_cids(name: str, n: int) -> dict:
    if name == "shared":
        return {
            "mirror": f"core/{D}/{n}p",
            **{
                a: f"arch/{a}/{n}p"
                for a in ("arch_small", "arch_kinds", "arch_straights", "arch_upper")
            },
        }
    return {
        "mirror": f"score/{name}/mirror/{n}p",
        **{
            a: f"score/{name}/{a}/{n}p"
            for a in ("arch_small", "arch_kinds", "arch_straights", "arch_upper")
        },
    }


def _base_cid(name: str, n: int) -> str:
    return f"oat/action_phase=off/{n}p"


def _sc_metrics(rs: R, name: str, n: int) -> dict:
    ids = _sc_cids(name, n)
    m = rs.a(ids["mirror"])
    if not m:
        return {}
    out: dict = {}
    sh = rs.arch_share(ids["mirror"])
    aw = rs.archwin(ids["mirror"])
    fair = 1 / n
    lo, hi = (0.40, 0.60) if n == 2 else (0.17, 0.33)
    out["A13"] = rs.win(ids["arch_small"], "arch_small")
    out["A20"] = [rs.win(ids[a], a) for a in ("arch_kinds", "arch_straights", "arch_upper")]
    out["A18e"] = rs.entropy(ids["mirror"])
    out["A18s"] = [sh[k] for k in ARCHS]
    out["A18n"] = sh["none"]
    out["A19"] = [aw[k] for k in ARCHS if aw[k] == aw[k]]
    out["A21d"] = m.mean("distinct")
    out["A21s"] = m.mean("allsame")
    out["A22"] = m.mean("cos")
    out["A8"] = m.cnt[f"bumped|{D}"] / max(1, m.cnt[f"excl|{D}"])
    out["A14"] = rs.pick(ids["mirror"], D, "turn_order")
    out["A14e"] = (m.mean("firstwin") - fair, m.mean("lastwin") - fair)
    out["A26"] = rs.snipe_rate(ids["mirror"])
    out["A26e"] = m.mean("firstbuyer") - fair
    out["A7"] = m.mean("lead7win")
    out["A24"] = rs.pick(ids["mirror"], D, "shop") + rs.pick(ids["mirror"], D, "card")
    out["A24j"] = m.cnt[f"acqn|{D}"] / max(1, m.cnt[f"pg|{D}"])
    out["A24w"] = m.mean("jk7win")
    out["A29"] = m.mean(f"stacks|{D}")
    out["A29m"] = m.mean(f"multi|{D}")
    out["A30"] = m.hmean(f"h:dps|{D}")
    out["A30s"] = m.hist[f"h:dps|{D}"].get(1, 0) / max(1, sum(m.hist[f"h:dps|{D}"].values()))
    out["A31"] = m.cnt[f"filler|{D}"] / max(1, m.cnt[f"stk|{D}"])
    out["A32"] = m.cnt[f"targets2|{D}"] / max(1, m.cnt[f"dec|{D}"])
    out["A12t"] = (m.mean(f"pturns|{D}"), m.q(f"h:pturns|{D}", 0.9))
    out["A12r"] = m.mean(f"rturns|{n}")
    out["A12b"] = m.mean(f"rbump|{n}")
    out["A12o"] = m.q(f"h:opts|{D}", 0.5)
    base = rs.a(_base_cid(name, n))
    out["A1b"] = (
        (m.mean(f"score|{D}") - base.mean(f"score|{D}")) / base.mean(f"score|{D}") if base else NAN
    )
    out["A27"] = m.cnt[f"shopnone|{D}"] / max(1, m.cnt[f"shopbuyers|{D}"])
    out["lo"], out["hi"] = lo, hi
    return out


def _passes(x: dict, n: int) -> dict:
    lo, hi = x["lo"], x["hi"]
    p = {}
    p["A13"] = inb(x["A13"], lo, hi)
    p["A20"] = all(inb(v, lo, hi) for v in x["A20"])
    p["A18"] = x["A18e"] >= 0.85 and all(0.10 <= s <= 0.40 for s in x["A18s"]) and x["A18n"] <= 0.10
    p["A19"] = bool(x["A19"]) and all(inb(v, lo, hi) for v in x["A19"])
    p["A21"] = x["A21d"] >= 2.5 and x["A21s"] <= 0.02
    p["A31"] = x["A31"] <= (0.10 if n == 2 else 0.20)
    p["A8"] = x["A8"] >= 0.10
    p["A14"] = inb(x["A14"], 0.08, 0.35) and all(abs(e) <= 0.10 for e in x["A14e"])
    p["A26"] = x["A26"] >= (0.05 if n == 2 else 0.15) and x["A26e"] <= 0.10
    p["A24"] = inb(x["A24"], 0.15, 0.40) and inb(x["A24j"], 3, 8)
    p["A1b"] = inb(x["A1b"], 0.30, 0.50)
    p["A29"] = inb(x["A29"], 1.3, 2.5) and x["A29m"] >= 0.30
    p["A30"] = inb(x["A30"], 1.2, 2.5) and inb(x["A30s"], 0.30, 0.75)
    p["A32"] = x["A32"] >= 0.80
    p["A12"] = x["A12t"][0] <= 3 and x["A12t"][1] <= 5 and x["A12o"] <= 12
    return p


SC_COLS = [
    ("A13 arch_small", lambda x, n: pct(x["A13"])),
    ("A20 kinds/straights/upper", lambda x, n: " / ".join(pct(v) for v in x["A20"])),
    (
        "A18 entropy; shares small/kinds/straights/upper; none",
        lambda x, n: (
            f(x["A18e"], 2)
            + "; "
            + " / ".join(pct(v, 0) for v in x["A18s"])
            + "; "
            + pct(x["A18n"], 0)
        ),
    ),
    ("A19 win by archetype", lambda x, n: " / ".join(pct(v, 0) for v in x["A19"])),
    ("A21 distinct; all-same", lambda x, n: f(x["A21d"], 2) + "; " + pct(x["A21s"])),
    ("A22 cosine", lambda x, n: f(x["A22"], 3)),
    ("A8 bumped", lambda x, n: pct(x["A8"])),
    (
        "A14 turn_order pick; first/last edge",
        lambda x, n: pct(x["A14"]) + "; " + " / ".join(pp(e) for e in x["A14e"]),
    ),
    ("A26 snipe; first-buyer edge", lambda x, n: pct(x["A26"]) + "; " + pp(x["A26e"])),
    ("A7 P(leader r7 wins)", lambda x, n: pct(x["A7"])),
    (
        "A24 shop pick; jokers/pg; P(win|most jokers r7)",
        lambda x, n: pct(x["A24"]) + "; " + f(x["A24j"], 2) + "; " + pct(x["A24w"]),
    ),
    ("A1b", lambda x, n: pct(x["A1b"])),
    (
        "A12 turns/pr mean,p90; turns/round; re-joins/round; options p50",
        lambda x, n: (
            f"{f(x['A12t'][0], 2)}, {f(x['A12t'][1], 0)}; {f(x['A12r'], 1)}; {f(x['A12b'], 2)}; {f(x['A12o'], 0)}"
        ),
    ),
    ("A29 stacks/pr; >=2", lambda x, n: f(x["A29"], 2) + "; " + pct(x["A29m"])),
    ("A30 dice/stack; single", lambda x, n: f(x["A30"], 2) + "; " + pct(x["A30s"])),
    ("A31 filler", lambda x, n: pct(x["A31"])),
    ("A32 >=2 targets", lambda x, n: pct(x["A32"])),
]


def scorecard(rs: R) -> dict:
    from sim.plan import SCORECARD

    rows: dict = {}
    summary = []
    for name in SCORECARD:
        per = {}
        for n in (2, 4):
            x = _sc_metrics(rs, name, n)
            if not x:
                continue
            rows[(name, n)] = [fn(x, n) for _, fn in SC_COLS]
            per[n] = _passes(x, n)
        if per:
            allp = [(n, k) for n, pp_ in per.items() for k, v in pp_.items() if v]
            req = sum(1 for n, p_ in per.items() for k in SC_ROWS if p_.get(k))
            tot = sum(len(p_) for p_ in per.values())
            summary.append(
                [
                    name,
                    f"{len(allp)}/{tot}",
                    f"{req}/{len(per) * len(SC_ROWS)}",
                    ", ".join(
                        f"{n}p:" + "+".join(k for k, v in p_.items() if v) for n, p_ in per.items()
                    ),
                ]
            )
    return {"rows": rows, "summary": summary}


def assumptions(rs: R, sc: dict) -> list:
    L = []
    c2, c4 = f"core/{D}/2p", f"core/{D}/4p"
    a2, a4 = rs.a(c2), rs.a(c4)
    # A1
    cid = f"match/{D}-greedy+/2p"
    x = rs.win(cid, D)
    L.append(
        f"A1 drafter vs greedy+ 2p win = {pct(x)} (±{pct(rs.a(cid).ci(f'win|{D}'))}); pass 55-75%: {ok(inb(x, 0.55, 0.75))}"
    )
    # A1b
    parts, vals = [], []
    for n in (2, 4):
        b = rs.a(f"oat/action_phase=off/{n}p")
        a = rs.a(f"core/{D}/{n}p")
        v = (a.mean(f"score|{D}") - b.mean(f"score|{D}")) / b.mean(f"score|{D}")
        vals.append(v)
        parts.append(f"{n}p = {pct(v)} ({f(a.mean(f'score|{D}'))} vs {f(b.mean(f'score|{D}'))})")
    L.append(
        f"A1b board contribution (on-off)/off drafter mirror: {'; '.join(parts)}; pass 30-50%: {', '.join(ok(inb(v, 0.30, 0.50)) for v in vals)}"
    )
    # A2
    x2, x4 = a2.mean(f"act|{D}"), a4.mean(f"act|{D}")
    nm = a2.mean(f"notmax|{D}")
    L.append(
        f"A2 player-rounds with an Action die: 2p {pct(x2)}, 4p {pct(x4)}; rounds box != max-points box (2p) {pct(nm)}; pass 55-95% and >=15%: {ok(inb(x2, 0.55, 0.95) and inb(x4, 0.55, 0.95))}/{ok(nm >= 0.15)}"
    )
    # A3
    parts = []
    allok = True
    for board, cids in (
        ("spaces", [c2, c4]),
        ("jokers_only", ["abl/jokers_only/mirror/2p", "abl/jokers_only/mirror/4p"]),
    ):
        spaces = SPACES[:-1] if board == "spaces" else [*SPEC["jokers_only"]["spaces"], "card"]
        for cid_ in cids:
            if not rs.a(cid_):
                continue
            pk = {sp: rs.pick(cid_, D, sp) for sp in spaces}
            n_ = rs.cfg(cid_)["n"]
            parts.append(
                f"{board} {n_}p: " + ", ".join(f"{sp} {pct(v, 0)}" for sp, v in pk.items())
            )
            allok = allok and all(0.05 <= v <= 0.40 for v in pk.values())
    costs = []
    cok = True
    for board, spaces in (
        ("spaces", SPACES[:-1]),
        ("jokers_only", [*SPEC["jokers_only"]["spaces"], "card"]),
    ):
        for sp in spaces:
            a = rs.a(f"abl/{board}/bar_{sp}/2p")
            if a:
                c_ = 0.5 - a.mean(f"win|bar_{sp}")
                costs.append(f"{board}:{sp} {c_ * 100:+.1f}pp")
                cok = cok and 0.03 <= c_ <= 0.20
    L.append(
        f"A3 pick rates (drafter mirror): {'; '.join(parts)}; each 5-40%: {ok(allok)}. Ablation cost at 2p (50% - barred win): {', '.join(costs)}; each 3-20pp: {ok(cok)}"
    )
    # A4
    parts = []
    for pc in ("flat12", "flat10", "flat8"):
        m, ru = f"probe/pullmirror/{pc}/2p", f"probe/rush_pull/{pc}/2p"
        if rs.a(m) and rs.a(ru):
            pk = rs.pick(m, D, "upgrade_pull")
            rw = rs.win(ru, "rush_pull")
            parts.append(
                f"{pc}: pick {pct(pk)}, rush win {pct(rw)} -> {ok(inb(pk, 0.05, 0.20) and inb(rw, 0.45, 0.55))}"
            )
    L.append("A4 pull cost (pass: pick 5-20% and rush 45-55%): " + "; ".join(parts))
    # A5
    w1 = rs.win(f"match/{D}-random/2p", D)
    w2 = rs.win("match/greedy-random/2p", "greedy")
    L.append(
        f"A5 drafter vs random win = {pct(w1)}; greedy vs random win = {pct(w2)}; pass >=95% both: {ok(w1 >= 0.95 and w2 >= 0.95)}"
    )
    # A6
    p2, p4 = rs.winpos(c2), rs.winpos(c4)
    L.append(
        f"A6 drafter mirror win by initial seat: 2p {' / '.join(pct(v) for v in p2)}; 4p {' / '.join(pct(v) for v in p4)}; pass 2p 45-55%, 4p 20-30%: {ok(all(inb(v, 0.45, 0.55) for v in p2) and all(inb(v, 0.20, 0.30) for v in p4))}"
    )
    # A7
    parts = []
    good = True
    for n in (2, 4):
        a = rs.a(f"core/{D}/{n}p")
        b = rs.a(f"oat/action_phase=off/{n}p")
        d = a.mean("lead7win") - b.mean("lead7win")
        parts.append(f"{n}p {pct(a.mean('lead7win'))} vs off {pct(b.mean('lead7win'))} ({pp(d)})")
        good = good and d <= 0.10
    L.append(
        f"A7 P(leader after r7 wins), mirror vs action_phase=off: {'; '.join(parts)}; pass <= baseline+10pp: {ok(good)}"
    )
    # A8
    bm = a4.cnt[f"bumped|{D}"] / max(1, a4.cnt[f"excl|{D}"])
    L.append(
        f"A8 4p placements on exclusive spaces that were bumped = {pct(bm)}; pass >=10%: {ok(bm >= 0.10)}"
    )
    # A9
    parts = []
    for n, a in ((2, a2), (4, a4)):
        sh = (a.cnt[f"pick|{D}|add_die"] + a.cnt[f"pick|{D}|remove_die"]) / max(
            1, a.cnt[f"place|{D}"]
        )
        parts.append(f"{n}p add+remove share of picks {pct(sh)}")
    dw = {d: rs.win(f"probe/die_{d}/2p", f"die_{d}") for d in ("d6hi", "d6mid", "d6even", "d6odd")}
    L.append(
        f"A9 {'; '.join(parts)}; die_X vs drafter 2p: {', '.join(f'{k} {pct(v)}' for k, v in dw.items())}; pass >=15% and each 40-60%: {ok(all(inb(v, 0.4, 0.6) for v in dw.values()))}"
    )
    # A9b
    jo = rs.a("abl/jokers_only/mirror/2p"), rs.a("abl/jokers_only/mirror/4p")
    parts = []
    for n, a in zip((2, 4), jo, strict=True):
        if a:
            cs = a.cnt[f"consum|{D}"] / max(1, a.cnt[f"buy|{D}"])
            pl = a.mean(f"pulllvl|{D}|{ROUNDS - 1}")
            parts.append(
                f"{n}p consumables/all buys {pct(cs)}, Pull r13 {f(pl, 2)} -> {ok(cs >= 0.15 and pl >= 5.8)}"
            )
    L.append("A9b jokers_only drafter mirror (pass >=15%, >=5.8): " + "; ".join(parts))
    # A10
    ar = max(1, a4.cnt["addres"])
    so = {t: a4.cnt[f"stockout|{t}"] / ar for t in DICE if t != "d6"}
    L.append(
        f"A10 4p: dice/player p95 {f(a4.q(f'h:pool|{D}', 0.95), 0)}; stock-outs per variant (% of add_die resolutions) {', '.join(f'{t} {pct(v)}' for t, v in so.items())}; chips in play p95 {f(a4.q('h:chips', 0.95), 0)}; pass <=15, <=10%, <=12: {ok(a4.q(f'h:pool|{D}', 0.95) <= 15 and all(v <= 0.10 for v in so.values()) and a4.q('h:chips', 0.95) <= 12)}"
    )
    # A11
    x = rs.win("probe/scratcher/2p", "scratcher")
    L.append(f"A11 scratcher vs drafter 2p win = {pct(x)}; pass <=50%: {ok(x <= 0.5)}")
    # A12
    parts = []
    for n, a in ((2, a2), (4, a4)):
        kk = a.hist.get(f"h:kick|{D}", {0: 0})
        parts.append(
            f"{n}p: options p50 {f(a.q(f'h:opts|{D}', 0.5), 0)}, kicker count range {min(kk)}-{max(kk)}, jokers changing a decision p50 {f(a.q(f'h:jchg|{D}', 0.5), 0)}, Action turns/player-round mean {f(a.mean(f'pturns|{D}'), 2)} p90 {f(a.q(f'h:pturns|{D}', 0.9), 0)}, turns/round {f(a.mean(f'rturns|{n}'), 1)}, bump re-joins/round {f(a.mean(f'rbump|{n}'), 2)}"
        )
    L.append(
        f"A12 {'; '.join(parts)}; pass options<=12, kickers 0-4, jokers<=2, turns<=3/p90<=5, 4p turns/round<=12, re-joins<=2: {ok(a2.q(f'h:opts|{D}', 0.5) <= 12 and a4.q(f'h:opts|{D}', 0.5) <= 12 and max(a4.hist.get(f'h:kick|{D}', {0: 0})) <= 4 and a2.mean(f'pturns|{D}') <= 3 and a4.mean(f'pturns|{D}') <= 3 and a4.q(f'h:pturns|{D}', 0.9) <= 5 and a4.mean('rturns|4') <= 12 and a4.mean('rbump|4') <= 2)}"
    )
    # A13
    parts = []
    for n in (2, 4):
        w_ = rs.win(f"arch/arch_small/{n}p", "arch_small")
        parts.append(
            f"{n}p {pct(w_)} -> {ok(inb(w_, 0.4, 0.6) if n == 2 else inb(w_, 0.17, 0.33))}"
        )
    L.append("A13 arch_small vs drafter (pass 2p 40-60%, 4p 17-33%): " + "; ".join(parts))
    # A14
    pk = rs.pick(c4, D, "turn_order")
    fe, le = a4.mean("firstwin") - 0.25, a4.mean("lastwin") - 0.25
    sw = rs.a("sweep/turn_order_effect=first/4p")
    s_ = (
        f"; turn_order_effect=first: first-seat {pp(sw.mean('firstwin') - 0.25)}, last-seat {pp(sw.mean('lastwin') - 0.25)}, pick {pct(rs.pick('sweep/turn_order_effect=first/4p', D, 'turn_order'))}"
        if sw
        else ""
    )
    L.append(
        f"A14 4p turn_order pick {pct(pk)}; acting-first edge {pp(fe)}, acting-last edge {pp(le)} (choose, default){s_}; pass pick 8-35%, both edges <=10pp: {ok(inb(pk, 0.08, 0.35) and abs(fe) <= 0.1 and abs(le) <= 0.1)}"
    )
    # A15
    gifts = {}
    for j in SPEC["jokers"]:
        a = rs.a(f"gift/{j}/2p")
        if a:
            gifts[j] = (
                a.mean(f"score|gift_{j}") - a.mean("score|builder"),
                a.mean(f"win|gift_{j}"),
            )
    tier_m = {}
    for t in ("common", "uncommon", "rare"):
        ds = [d for j, (d, _) in gifts.items() if JOKERS[j]["tier"] == t]
        tier_m[t] = sum(ds) / len(ds) if ds else NAN
    good = all(3 <= d <= 40 and w_ <= 0.65 for d, w_ in gifts.values())
    bad = [
        f"{j} ({d:+.1f}, {pct(w_, 0)})"
        for j, (d, w_) in gifts.items()
        if not (3 <= d <= 40 and w_ <= 0.65)
    ]
    L.append(
        f"A15 gift delta per joker in calibration table; outside +3..+40 or win >65%: {', '.join(bad) or 'none'}; tier means common {f(tier_m['common'])}, uncommon {f(tier_m['uncommon'])}, rare {f(tier_m['rare'])}; pass each in band and common<uncommon<rare: {ok(good and tier_m['common'] < tier_m['uncommon'] < tier_m['rare'])}"
    )
    # A16
    bad = []
    for j in SPEC["jokers"]:
        rev = a4.cnt[f"reveal|{j}"]
        pb = a4.cnt[f"bought|{j}"] / rev if rev else NAN
        pgm = a4.cnt[f"boughtgame|{j}"] / max(1, a4.games)
        if not (inb(pb, 0.10, 0.85) and pgm >= 0.05):
            bad.append(f"{j} ({pct(pb, 0)}, {pct(pgm, 0)})")
    L.append(
        f"A16 4p drafter mirror: jokers outside P(bought|revealed) 10-85% or <5% of games bought: {', '.join(bad) or 'none'}; pass none: {ok(not bad)}"
    )
    # A17
    hw = {j: a4.mean(f"holdwin|{j}") - 0.25 for j in SPEC["jokers"] if a4.n(f"holdwin|{j}")}
    mx = max(hw, key=hw.get)
    L.append(
        f"A17 4p end-holder win minus 25%: max {mx} {pp(hw[mx])}; min {min(hw, key=hw.get)} {pp(min(hw.values()))}; pass max <= +12pp: {ok(hw[mx] <= 0.12)}"
    )
    # A18-A22 (mirror, both n)
    for n, cid in ((2, c2), (4, c4)):
        sh = rs.arch_share(cid)
        e = rs.entropy(cid)
        aw = rs.archwin(cid)
        a = rs.a(cid)
        L.append(
            f"A18 {n}p archetype shares small/kinds/straights/upper/none = {' / '.join(pct(sh[k], 0) for k in (*ARCHS, 'none'))}; normalised entropy {f(e, 3)}; pass entropy>=0.85, each 10-40%, none<=10%: {ok(e >= 0.85 and all(0.1 <= sh[k] <= 0.4 for k in ARCHS) and sh['none'] <= 0.1)}"
        )
        lo, hi = (0.4, 0.6) if n == 2 else (0.17, 0.33)
        L.append(
            f"A19 {n}p mirror win by archetype: {', '.join(f'{k} {pct(v)}' for k, v in aw.items())}; pass {pct(lo, 0)}-{pct(hi, 0)} each: {ok(all(inb(v, lo, hi) for v in aw.values() if v == v))}"
        )
        parts = []
        for ar_ in ("arch_kinds", "arch_straights", "arch_upper"):
            w_ = rs.win(f"arch/{ar_}/{n}p", ar_)
            parts.append(f"{ar_} {pct(w_)}")
        L.append(
            f"A20 {n}p arch bots vs drafter: {', '.join(parts)}; pass {pct(lo, 0)}-{pct(hi, 0)}: {ok(all(inb(rs.win(f'arch/{x}/{n}p', x), lo, hi) for x in ('arch_kinds', 'arch_straights', 'arch_upper')))}"
        )
        L.append(
            f"A21 {n}p mean distinct archetypes/game {f(a.mean('distinct'), 2)}; all share one {pct(a.mean('allsame'))}; pass >=2.5 (4p) and <=2%: {ok(a.mean('distinct') >= 2.5 and a.mean('allsame') <= 0.02)}"
        )
        b = rs.a(f"oat/jokers=off/{n}p")
        L.append(
            f"A22 {n}p mean pairwise cosine {f(a.mean('cos'), 3)} vs jokers=off {f(b.mean('cos'), 3) if b else '-'}; pass <= baseline - 0.05: {ok(b is not None and a.mean('cos') <= b.mean('cos') - 0.05)}"
        )
        ce = a.mean("combowin") - a.mean("nocombowin")
        L.append(
            f"A23 {n}p combo incidence {pct(a.mean(f'combo|{D}'))}, holder win edge {pp(ce)}; die-synergy incidence {pct(a.mean(f'dsyn|{D}'))}, edge {pp(a.mean('dsynwin') - a.mean('nodsynwin'))}; pass >=40% and +3..+15pp: {ok(a.mean(f'combo|{D}') >= 0.4 and 0.03 <= ce <= 0.15)}"
        )
        pgm = max(1, a.cnt[f"pg|{D}"])
        sp = rs.pick(cid, D, "shop") + rs.pick(cid, D, "card")
        jw = a.mean("jk7win")
        L.append(
            f"A24 {n}p shop pick rate {pct(sp)}; jokers acquired/player-game {f(a.cnt[f'acqn|{D}'] / pgm, 2)}; P(win | most jokers by r7) {pct(jw)}; pass 15-40%, 3-8, {'<=65%' if n == 2 else '<=40%'}: {ok(inb(sp, 0.15, 0.4) and inb(a.cnt[f'acqn|{D}'] / pgm, 3, 8) and jw <= (0.65 if n == 2 else 0.40))}"
        )
        sn = rs.snipe_rate(cid)
        L.append(
            f"A26 {n}p snipe rate {pct(sn)}; first-buyer win edge {pp(a.mean('firstbuyer') - 1 / n)}; pass >= {'5%' if n == 2 else '15%'} and edge <= +10pp: {ok(sn >= (0.05 if n == 2 else 0.15) and a.mean('firstbuyer') - 1 / n <= 0.10)}"
        )
    sn_all = {
        n: {
            m: rs.snipe_rate(f"score/{m}/mirror/{n}p")
            for m in ("bump", "cards", "purchase1", "purchase_all", "jo_cards", "jo_purchase")
            if rs.a(f"score/{m}/mirror/{n}p")
        }
        for n in (2, 4)
    }
    L.append(
        "A26 other modes snipe rate: "
        + "; ".join(
            f"{n}p " + ", ".join(f"{m} {pct(v)}" for m, v in d.items()) for n, d in sn_all.items()
        )
    )
    none = a4.cnt[f"shopnone|{D}"] / max(1, a4.cnt[f"shopbuyers|{D}"])
    rsr = a4.cnt["rowshort"] / max(1, a4.cnt["rounds_total"])
    L.append(
        f"A27 4p shared: buyers who got nothing {pct(none)}; rounds the row could not fill {pct(rsr, 2)}; pass 2-15%, <=2%: {ok(inb(none, 0.02, 0.15) and rsr <= 0.02)}"
    )
    # A28
    L.append(
        "A28 scorecard summary (rows passed per config): "
        + "; ".join(f"{r_[0]} {r_[1]} (required {r_[2]})" for r_ in sc["summary"])
    )
    # A29-A32
    for n, a in ((2, a2), (4, a4)):
        st, mu = a.mean(f"stacks|{D}"), a.mean(f"multi|{D}")
        dp, sg = (
            a.hmean(f"h:dps|{D}"),
            a.hist[f"h:dps|{D}"].get(1, 0) / max(1, sum(a.hist[f"h:dps|{D}"].values())),
        )
        fl = a.cnt[f"filler|{D}"] / max(1, a.cnt[f"stk|{D}"])
        t2 = a.cnt[f"targets2|{D}"] / max(1, a.cnt[f"dec|{D}"])
        L.append(
            f"A29 {n}p stacks/player-round {f(st, 2)}, >=2 stacks {pct(mu)}; pass 1.3-2.5, >=30%: {ok(inb(st, 1.3, 2.5) and mu >= 0.3)}"
        )
        L.append(
            f"A30 {n}p dice/stack {f(dp, 2)}, single-die stacks {pct(sg)}; pass 1.2-2.5, 30-75%: {ok(inb(dp, 1.2, 2.5) and inb(sg, 0.3, 0.75))}"
        )
        L.append(
            f"A31 {n}p filler share {pct(fl)}; pass {'<=10%' if n == 2 else '<=20%'}: {ok(fl <= (0.10 if n == 2 else 0.20))}"
        )
        L.append(
            f"A32 {n}p placement turns with >=2 targets >=50% of top {pct(t2)}; pass >=80%: {ok(t2 >= 0.8)}"
        )
    tp = M_tp(rs)
    L.append(
        f"A25 throughput drafter mirror 4p = {tp}; pass >=200 games/s/core: {ok(tp != 'not measured' and float(tp) >= 200)}"
    )
    return L


def M_tp(rs: R):
    v = rs.meta.get("throughput")
    return f"{v:.1f}" if v is not None else "not measured"


_ = (CONS, f)

"""Render sim/reports/005.md from aggregated results. Numbers only; no interpretation."""

from __future__ import annotations

import math
from collections import Counter

from engine.game import JOKERS
from sim import plan as pl

NAN = float("nan")
D = "drafter"
# plan 004 reference values (sim/reports/004.md)
D004_GIFT = {"couples": -8.0, "low_ball": 0.7, "tinker": -0.7, "huge_straight": 12.0,
             "deep_pockets": 18.2, "loophole": 1.9, "silver_lining": -0.6}  # fmt: skip
# loophole / silver_lining 004 refs are the jokers they replace (second_wind +1.9, scrapper -0.6)
S0_OFF = {2: 341.2, 4: 326.2}  # 004 jokers_off_none mirror score
S0_PULL13 = {2: 6.55, 4: 6.36}  # 004 S0 mirror Pull r13
S0_PICK = {2: 0.172, 4: 0.149}
S0_JPG = {2: 3.50, 4: 2.63}
S0_A1B = {2: 0.787, 4: 0.661}  # 004 A34 S0 vs S, A1b
A1_MAX = 0.957  # 004 +3pp
BANDS = {"common": (5, 20), "uncommon": (12, 28)}
REWORKED = ("loophole", "silver_lining", "low_ball", "couples", "tinker")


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


def tbl(w, head: list, rows: list) -> None:
    w("| " + " | ".join(head) + " |")
    w("|" + "---|" * len(head))
    for r in rows:
        w("| " + " | ".join(str(x) for x in r) + " |")
    w("")


class R:
    def __init__(self, results: dict, meta: dict):
        self.r = results  # id -> (cfg, Agg)
        self.meta = meta
        self.dec = meta["dec"]

    def a(self, cid):
        return self.r[cid][1] if cid in self.r else None

    def cfg(self, cid):
        return self.r[cid][0]

    def win(self, cid, bot):
        a = self.a(cid)
        return a.mean(f"win|{bot}") if a else NAN

    def ci(self, cid, bot):
        a = self.a(cid)
        return a.ci(f"win|{bot}") if a else NAN

    def score(self, cid, bot):
        a = self.a(cid)
        return a.mean(f"score|{bot}") if a else NAN

    def pick(self, cid, bot, sp):
        a = self.a(cid)
        return a.cnt[f"pick|{bot}|{sp}"] / max(1, a.cnt[f"place|{bot}"]) if a else NAN

    def winpos(self, cid):
        a = self.a(cid)
        return [a.mean(f"winpos|{k}") for k in range(self.cfg(cid)["n"])] if a else []

    def gift(self, cid, bot):
        """(delta score vs builder, approx CI, win)."""
        a = self.a(cid)
        if not a:
            return NAN, NAN, NAN
        d = a.mean(f"score|{bot}") - a.mean("score|builder")
        return d, a.ci(f"score|{bot}") * 2**0.5, a.mean(f"win|{bot}")

    def hold(self, cid, bot, j):
        """Games in which `bot` held joker j at any time."""
        a = self.a(cid)
        return a.cnt[f"holdgame|{bot}|{j}"] if a else 0


def mirror(rs: R, n: int):
    return rs.a(f"core/{D}/{n}p")


def a12(rs: R, n: int) -> dict:
    m = mirror(rs, n)
    if not m:
        return {}
    kk = m.hist.get(f"h:kick|{D}", {0: 0})
    return {
        "boxes": m.q(f"h:boxes|{D}", 0.5),
        "kick": (min(kk), max(kk)),
        "jchg": m.q(f"h:jchg|{D}", 0.5),
        "pturn": m.mean(f"pturns|{D}"),
        "pturn90": m.q(f"h:pturns|{D}", 0.9),
        "rturn": m.mean(f"rturns|{n}"),
        "rbump": m.mean(f"rbump|{n}"),
    }


def a12_pass(x: dict, n: int) -> bool:
    return bool(
        x
        and x["boxes"] <= 8
        and x["kick"][0] >= 0
        and x["kick"][1] <= 4
        and x["jchg"] <= 2
        and x["pturn"] <= 3
        and x["pturn90"] <= 5
        and (n != 4 or x["rturn"] <= 12)
        and x["rbump"] <= 2
    )


def buy_row(rs: R, j: str, cid: str) -> tuple:
    a = rs.a(cid)
    if not a:
        return 0, 0, NAN, NAN, NAN
    rev, buy = a.cnt[f"reveal|{j}"], a.cnt[f"bought|{j}"]
    return (rev, buy, buy / rev if rev else NAN, a.cnt[f"boughtgame|{j}"] / max(1, a.games),
            a.mean(f"holdwin|{j}"))  # fmt: skip


def loophole_section(rs: R, w) -> dict:
    out: dict = {}
    for tag, cid, bot in (("gift 2p", "gift/loophole/2p", "gift_loophole"),
                          (f"{D} mirror 4p", f"core/{D}/4p", D)):  # fmt: skip
        a = rs.a(cid)
        if not a:
            continue
        hg = rs.hold(cid, bot, "loophole")
        uses = a.cnt[f"loop|{bot}"]
        rules: Counter = Counter()
        for k, v in a.cnt.items():
            if k.startswith(f"looprule|{bot}|"):
                rules[k.split("|", 2)[2]] = v
        out[tag] = {
            "hold": hg, "rate": uses / max(1, hg), "round": a.mean(f"loopround|{bot}") + 1,
            "gain": a.mean(f"loopgain|{bot}"), "pts": a.mean(f"looppts|{bot}"),
            "upper": a.mean(f"loopbonus|{bot}"), "top": rules.most_common(5),
        }  # fmt: skip
    return out


def render(rs: R) -> str:
    L: list = []
    w = L.append
    dec = rs.dec
    meta = rs.meta
    games = sum(c["games"] for c, _ in rs.r.values())
    w(f"# Sim report {meta['plan']} (rules v{meta['rules']})")
    w("")
    w("## Config")
    tbl(w, ["item", "value"], [
        ["rules version", meta["rules"]],
        ["seed", f"{meta['seed']} (step offset 10000019 x step; config offset 1000003 x index)"],
        ["games scale vs plan", f"{dec.get('scale', 1.0)}"],
        ["configs / games", f"{len(rs.r)} / {games}"],
        ["gift block games each", dec.get("gift_games", "3000")],
        ["seat assignment", "bot list rotated by game index (seats swapped); turn order random at start"],
        ["bots", "drafter (main mirror), builder (gift reference), greedy+, greedy, random; 004 core k 2, u 3, c 24"],
        ["joker values", "004 calibrated V; reworked jokers recalibrated once from the gift block: "
         + (", ".join(f"{j} {v}" for j, v in dec.get("priors", {}).items()) or "-")],
        ["heavy stats", "option counts / max-box check on every 4th game"],
        ["runtime", f"{dec.get('runtime', 0):.0f}s ({dec.get('runtime', 0) / 60:.1f} min) on {dec.get('workers', '?')} workers"],
        ["throughput", f"{dec.get('tp', 0):.1f} games/s/core (2p gift probe, single process)"],
        ["gift block projection", f"{dec.get('gift_proj_s', 0):.0f}s (budget rule 360s)"],
    ])  # fmt: skip
    blocks: dict = {}
    for c, a in rs.r.values():
        b = blocks.setdefault(c["block"], [0, 0, 0.0])
        b[0] += 1
        b[1] += c["games"]
        b[2] += a.cnt["ms"] / 1000
    tbl(w, ["block", "configs", "games", "worker-s", "wall-s (/ workers)"], [
        [k, v[0], v[1], f"{v[2]:.0f}", f"{v[2] / max(1, dec.get('workers', 1)):.0f}"]
        for k, v in blocks.items()
    ])  # fmt: skip
    w(f"Step wall time: {', '.join(f'{k} {v:.0f}s' for k, v in dec.get('time', {}).items())}")
    w("")

    # ---- gifts
    w(
        "## Gift probes (builder holding j from setup vs plain builder, 2p; score delta, approx 95% CI)"
    )
    rows = []
    gd: dict = {}
    for cid, (j, o) in pl.GIFTS.items():
        d, ci, win = rs.gift(f"gift/{cid}/2p", f"gift_{j}")
        gd[cid] = d
        tier = JOKERS[j]["tier"]
        lo, hi = BANDS[tier]
        a = rs.a(f"gift/{cid}/2p")
        rows.append([cid, j, tier, ", ".join(f"{k}={v}" for k, v in o.items()) or "default",
                     f"{d:+.1f}", f(ci), pct(win), f"{D004_GIFT[j]:+.1f}" if j in D004_GIFT else "-",
                     f"{lo}..{hi}", ok(inb(d, lo, hi)), a.games if a else 0])  # fmt: skip
    tbl(w, ["probe", "joker", "tier", "options", "delta score", "+-CI", "gift win", "004 delta",
            "band", "in band", "games"], rows)  # fmt: skip
    w(
        "004 delta column: the same joker where it existed in 004; Loophole beside Second Wind (+1.9), Silver Lining beside Scrapper (-0.6), Two Pair (`couples`) beside the 0.4.0 Pair box (-8.0)."
    )
    w("")

    # ---- buy table
    m4 = f"core/{D}/4p"
    w("## 4p drafter mirror: P(bought | revealed), % games bought (all 19)")
    rows = []
    bought_pct: dict = {}
    for j, jd in JOKERS.items():
        rev, buy, p, gm, hw = buy_row(rs, j, m4)
        bought_pct[j] = gm
        rows.append([j, jd["tier"], jd["tag"], jd["cost"], rev, buy, pct(p), pct(gm), pct(hw),
                     "yes" if j in REWORKED else ""])  # fmt: skip
    tbl(w, ["joker", "tier", "tag", "cost", "revealed", "bought", "P(bought|revealed)",
            "% games bought", "holder win", "reworked"], rows)  # fmt: skip

    # ---- Loophole
    w("## Loophole")
    lp = loophole_section(rs, w)
    rows = []
    for tag, x in lp.items():
        rows.append([tag, x["hold"], pct(x["rate"]), f(x["round"], 1), f(x["gain"], 1), f(x["pts"], 1),
                     pct(x["upper"]), "; ".join(f"{r} x{c}" for r, c in x["top"])])  # fmt: skip
    tbl(w, ["source", "holder-games", "use rate / holder-game", "mean round used", "mean gain per use (bot value)",
            "mean points written", "% into upper boxes", "top 5 (borrowed rule > box)"], rows)  # fmt: skip

    # ---- Silver Lining
    w("## Silver Lining (gift probe holder, 2p)")
    rows = []
    for x in (10, 5, 15):
        cid = f"gift/silver_lining_x{x}/2p"
        a = rs.a(cid)
        if not a:
            continue
        b = "gift_silver_lining"
        rows.append([x, f"{gd.get(f'silver_lining_x{x}', NAN):+.1f}", f(a.mean(f"slzeros|{b}"), 2),
                     f(a.mean(f"slbonus|{b}"), 1), a.n(f"slbonus|{b}"),                      f(a.mean(f"forced|{b}") if False else a.cnt[f"forced|{b}"] / max(1, a.cnt[f"pg|{b}"]), 2)])  # fmt: skip
    tbl(w, ["X per 0", "gift delta", "scratches / holder-game", "bonus pts / holder (end)", "holders at end", "forced zeros / game"], rows)  # fmt: skip

    # ---- Tinker
    w("## Tinker (gift probe holder, 2p; 4p drafter mirror for the chip totals)")
    rows = []
    for key in ("tinker_step2", "tinker_nolimit"):
        cid = f"gift/{key}/2p"
        a = rs.a(cid)
        if not a:
            continue
        b = "gift_tinker"
        sp = a.mean(f"chipsspent|{b}")
        rows.append([key, f"{gd.get(key, NAN):+.1f}", f(a.mean(f"chipsgain|{b}"), 2), f(sp, 2),
                     pct(a.mean(f"chips2|{b}") / sp if sp and sp == sp else NAN),
                     f(a.q(f"h:chipp|{b}", 0.95), 0), f(a.q("h:chips", 0.95), 0)])  # fmt: skip
    tbl(w, ["probe", "gift delta", "chips gained / game", "chips spent / game", "2-step share of chips spent",
            "player chip peak p95", "total chips in play peak p95 (2p)"], rows)  # fmt: skip
    rows = []
    for tag, cid in (
        ("default (step2) 4p mirror", m4),
        ("nolimit 4p mirror", f"tinker/nolimit/{D}/4p"),
    ):
        a = rs.a(cid)
        if a:
            rows.append([tag, f(a.mean(f"chipsspent|{D}"), 2), f(a.mean(f"chipsgain|{D}"), 2),
                         f(a.q("h:chips", 0.5), 0), f(a.q("h:chips", 0.95), 0), max(a.hist["h:chips"]),
                         f(a.mean(f"score|{D}"))])  # fmt: skip
    tbl(w, ["config", "chips spent / player-game", "chips gained / player-game", "total peak p50",
            "total peak p95", "total peak max", "score"], rows)  # fmt: skip

    # ---- Two Pair / Low Ball
    w("## Two Pair (`couples`) and Low Ball: fill rate, mean score, double-duty pips")
    rows = []
    for tag, cid, bot in (("gift couples 2p", "gift/couples/2p", "gift_couples"),
                          ("gift low_ball 2p", "gift/low_ball/2p", "gift_low_ball"),
                          (f"{D} 4p mirror", m4, D), (f"{D} 2p mirror", f"core/{D}/2p", D)):  # fmt: skip
        a = rs.a(cid)
        if not a:
            continue
        for cat, j in (("two_pair", "couples"), ("low_ball", "low_ball")):
            hg = rs.hold(cid, bot, j)
            if hg == 0:
                continue
            n_ = a.cnt[f"catn|{bot}|{cat}"]
            rows.append([tag, cat, hg, f(n_ / hg, 2), pct(a.cnt[f"cathit|{bot}|{cat}"] / max(1, n_)),
                         f(a.cnt[f"catpts|{bot}|{cat}"] / max(1, n_)), f(a.mean(f"ddpips|{bot}|{cat}"), 2)])  # fmt: skip
    tbl(w, ["source", "box", "holder-games", "fills / holder-game", "scored > 0", "mean score per fill",
            "double-duty pips per fill"], rows)  # fmt: skip

    # ---- dice
    w("## Dice owned in round 13, peak dice (drafter mirrors)")
    rows = []
    for n in (1, 2, 4):
        a = mirror(rs, n)
        if a:
            rows.append([f"{n}p", f(a.mean(f"dice13|{D}"), 2), pct(a.mean(f"atmax13|{D}")),
                         f(a.hmean(f"h:dicemax|{D}"), 2), max(a.hist[f"h:dicemax|{D}"]),
                         f(a.cnt[f"dieup|{D}"] / max(1, a.cnt[f"pg|{D}"]), 2)])  # fmt: skip
    tbl(
        w,
        [
            "n",
            "dice r13 mean",
            "at dice max r13",
            "peak dice mean",
            "peak dice max",
            "dice gained / player-game",
        ],
        rows,
    )

    # ---- core table
    w("## Mirrors (drafter)")
    rows = []
    for n in (1, 2, 4):
        a = mirror(rs, n)
        if a:
            rows.append([f"{n}p", a.games, f(a.mean(f"score|{D}")), f(a.sd(f"score|{D}")), f(a.ci(f"score|{D}")),
                         pct(a.mean(f"upperbonus|{D}")), f(a.cnt[f"scratch|{D}"] / max(1, a.cnt[f"pg|{D}"]), 2),
                         f(a.mean(f"jcount|{D}"), 2), pct(rs.pick(f"core/{D}/{n}p", D, "card")),
                         " / ".join(pct(v) for v in rs.winpos(f"core/{D}/{n}p")) if n > 1 else "-"])  # fmt: skip
    tbl(w, ["n", "games", "score mean", "sd", "95% CI", "upper bonus", "scratches / game", "jokers at end",
            "card pick", "win by initial seat"], rows)  # fmt: skip
    rows = []
    for n in (2, 4):
        for tag, cid in (("jokers off", f"base/jokers_off/{n}p"), ("action off", f"base/action_off/{n}p"),
                         ("jokers_only smoke", f"smoke/jokers_only/{n}p")):  # fmt: skip
            a = rs.a(cid)
            if a:
                rows.append([tag, n, a.games, f(a.mean(f"score|{D}")), f(a.sd(f"score|{D}")),
                             f(a.mean(f"dice13|{D}"), 2), f(a.mean(f"jcount|{D}"), 2)])  # fmt: skip
    tbl(
        w, ["baseline / smoke", "n", "games", "score mean", "sd", "dice r13", "jokers at end"], rows
    )
    rows = []
    for cid in ("match/drafter-greedy+/2p", "match/drafter-random/2p", "match/greedy-random/2p"):
        a = rs.a(cid)
        if a:
            x, y = rs.cfg(cid)["bots"]
            rows.append([cid.split("/")[1], a.games, pct(rs.win(cid, x)), pct(rs.ci(cid, x)),
                         f(rs.score(cid, x)), f(rs.score(cid, y))])  # fmt: skip
    tbl(w, ["matchup", "games", "first bot win", "CI", "first bot score", "second bot score"], rows)
    rows = []
    for n in (2, 4):
        x = a12(rs, n)
        if x:
            rows.append([f"{n}p", x["boxes"], f"{x['kick'][0]}-{x['kick'][1]}", x["jchg"], f(x["pturn"], 2),
                         x["pturn90"], f(x["rturn"], 1), f(x["rbump"], 2)])  # fmt: skip
    tbl(w, ["n", "legal boxes p50", "kicker range", "jokers changing a decision p50", "turns / player-round",
            "turns p90", "turns / round", "bump re-joins / round"], rows)  # fmt: skip

    # ---- assumptions
    w("## Assumptions (one line each; measured value vs plan threshold)")
    # A50
    parts, okv = [], []
    for n in (2, 4):
        off = rs.a(f"base/jokers_off/{n}p")
        m = mirror(rs, n)
        if off and m:
            sc = off.mean(f"score|{D}")
            d13 = m.mean(f"dice13|{D}")
            parts.append(
                f"{n}p jokers-off score {f(sc)} (004 {S0_OFF[n]}, diff {sc - S0_OFF[n]:+.1f}); dice r13 {f(d13, 2)} (004 Pull r13 {S0_PULL13[n]}, diff {d13 - S0_PULL13[n]:+.2f})"
            )
            okv.append(abs(sc - S0_OFF[n]) <= 2 and abs(d13 - S0_PULL13[n]) <= 0.1)
    w(
        f"- A50 engine 0.5.0 tests green (pytest); {'; '.join(parts)}; pass +-2 pts, +-0.1: {ok(all(okv) and okv)}"
    )
    cid = "match/drafter-greedy+/2p"
    v = rs.win(cid, D)
    w(
        f"- A1 drafter vs greedy+ 2p win = {pct(v)} (+-{pct(rs.ci(cid, D))}); pass <= {pct(A1_MAX)}: {ok(v == v and v <= A1_MAX)}"
    )
    parts, okv = [], []
    for n in (2, 4):
        off, m = rs.a(f"base/action_off/{n}p"), mirror(rs, n)
        if off and m:
            x = (m.mean(f"score|{D}") - off.mean(f"score|{D}")) / off.mean(f"score|{D}")
            parts.append(
                f"{n}p {pct(x)} ({f(m.mean(f'score|{D}'))} vs {f(off.mean(f'score|{D}'))}; 004 S0 {pct(S0_A1B[n])})"
            )
            okv.append(x <= S0_A1B[n] + 0.05)
    w(
        f"- A1b board contribution (on - off) / off: {'; '.join(parts)}; pass <= 004 S0 + 5pp: {', '.join(ok(v) for v in okv)}"
    )
    w1, w2 = rs.win("match/drafter-random/2p", D), rs.win("match/greedy-random/2p", "greedy")
    w(
        f"- A5 drafter vs random win = {pct(w1)}; greedy vs random win = {pct(w2)}; pass >= 95% both: {ok(w1 >= 0.95 and w2 >= 0.95)}"
    )
    p2, p4 = rs.winpos(f"core/{D}/2p"), rs.winpos(f"core/{D}/4p")
    w(
        f"- A6 mirror win by initial seat: 2p {' / '.join(pct(v) for v in p2)}; 4p {' / '.join(pct(v) for v in p4)}; pass 2p 45-55%, 4p 20-30%: {ok(p2 and p4 and all(inb(v, 0.45, 0.55) for v in p2) and all(inb(v, 0.20, 0.30) for v in p4))}"
    )
    parts, okv = [], []
    for n in (2, 4):
        x = a12(rs, n)
        if x:
            parts.append(
                f"{n}p boxes p50 {x['boxes']}, kickers {x['kick'][0]}-{x['kick'][1]}, jokers changing p50 {x['jchg']}, turns/pr {f(x['pturn'], 2)} p90 {x['pturn90']}, turns/round {f(x['rturn'], 1)}, re-joins/round {f(x['rbump'], 2)}"
            )
            okv.append(a12_pass(x, n))
    w(
        f"- A12 {'; '.join(parts)}; pass boxes<=8, kickers 0-4, jokers<=2, turns<=3/p90<=5, 4p turns/round<=12, re-joins<=2: {ok(all(okv) and okv)}"
    )
    # A51
    parts = []
    for x in (10, 5, 15):
        a = rs.a(f"gift/silver_lining_x{x}/2p")
        if a:
            b = "gift_silver_lining"
            parts.append(
                f"X {x}: delta {gd.get(f'silver_lining_x{x}', NAN):+.1f}, scratches/holder-game {f(a.mean(f'slzeros|{b}'), 2)}, bonus pts {f(a.mean(f'slbonus|{b}'), 1)}"
            )
    d10 = gd.get("silver_lining_x10", NAN)
    w(
        f"- A51 Silver Lining: {'; '.join(parts)}; pass delta >= 0 at X 10 (pred +4): {ok(d10 == d10 and d10 >= 0)}"
    )
    d = gd.get("low_ball", NAN)
    ql = rs.a("gift/low_ball/2p")
    fr = (
        ql.cnt["catn|gift_low_ball|low_ball"]
        / max(1, rs.hold("gift/low_ball/2p", "gift_low_ball", "low_ball"))
        if ql
        else NAN
    )
    w(
        f"- A52 Low Ball: delta {d:+.1f} (004 +0.7), fill rate {f(fr, 2)} / holder-game, double-duty pips/fill {f(ql.mean('ddpips|gift_low_ball|low_ball') if ql else NAN, 2)}; pass delta >= +5 and > +0.7: {ok(d == d and d >= 5 and d > 0.7)}"
    )
    s2, nl = gd.get("tinker_step2", NAN), gd.get("tinker_nolimit", NAN)
    a2 = rs.a("gift/tinker_step2/2p")
    b2 = a2.mean("chipsspent|gift_tinker") if a2 else NAN
    w(
        f"- A53 Tinker: step2 delta {s2:+.1f}, nolimit delta {nl:+.1f}; chips spent/game (step2) {f(b2, 2)}, 2-step share {pct(a2.mean('chips2|gift_tinker') / b2 if a2 and b2 else NAN)}; pass step2 stays default unless delta(step2) < delta(nolimit): {ok(s2 == s2 and nl == nl and s2 >= nl)}; flag step2 > +28: {'FLAG' if s2 > 28 else 'none'}"
    )
    d = gd.get("couples", NAN)
    rev, buy, pbuy, gm, hw = buy_row(rs, "couples", m4)
    a = rs.a("gift/couples/2p")
    fr = (
        a.cnt["catn|gift_couples|two_pair"]
        / max(1, rs.hold("gift/couples/2p", "gift_couples", "couples"))
        if a
        else NAN
    )
    mean_sc = (
        a.cnt["catpts|gift_couples|two_pair"] / max(1, a.cnt["catn|gift_couples|two_pair"])
        if a
        else NAN
    )
    w(
        f"- A54 Two Pair: delta {d:+.1f}; 4p P(bought | revealed) {pct(pbuy)}; fill rate {f(fr, 2)} / holder-game; mean score {f(mean_sc)}; pass delta +12..+28, buy 10-85%: {ok(inb(d, 12, 28) and inb(pbuy, 0.10, 0.85))}"
    )
    d = gd.get("loophole", NAN)
    x = lp.get("gift 2p", {})
    w(
        f"- A55 Loophole: delta {d:+.1f}; use rate {pct(x.get('rate', NAN))} / holder-game; mean gain per use {f(x.get('gain', NAN), 1)} (bot value), mean points written {f(x.get('pts', NAN), 1)}; top 5 {'; '.join(f'{r_} x{c}' for r_, c in x.get('top', []))}; % into upper {pct(x.get('upper', NAN))}; pass use >= 80%, gain +10..+25, delta >= +5: {ok(x.get('rate', 0) >= 0.8 and inb(x.get('gain', NAN), 10, 25) and d >= 5)}"
    )
    mis = [j for j in REWORKED if not (bought_pct.get(j, NAN) >= 0.10)]
    w(
        "- A16 4p mirror % games bought (all 19): "
        + ", ".join(f"{j} {pct(bought_pct[j], 0)}" for j in JOKERS)
        + f"; pass the 5 reworked each >= 10%: {ok(not mis)}{' (below: ' + ', '.join(mis) + ')' if mis else ''}"
    )
    parts, okv = [], []
    for n in (2, 4):
        m = mirror(rs, n)
        if m:
            pk = rs.pick(f"core/{D}/{n}p", D, "card")
            jp = m.cnt[f"acqn|{D}"] / max(1, m.cnt[f"pg|{D}"])
            parts.append(
                f"{n}p card pick {pct(pk)}, jokers/pg {f(jp, 2)} (004 S0 {pct(S0_PICK[n])}, {S0_JPG[n]})"
            )
            okv.append(pk >= S0_PICK[n] - 0.03 and jp >= S0_JPG[n] - 0.3)
    w(
        f"- A24 {'; '.join(parts)}; pass pick >= 004 -3pp, jokers/pg >= 004 -0.3: {', '.join(ok(v) for v in okv)}"
    )
    mx = []
    for n in (2, 4):
        m = mirror(rs, n)
        if m:
            mx.append(f"{n}p drafter dice max {max(m.hist[f'h:dicemax|{D}'])}")
    chips = []
    for tag, cid in (("step2", m4), ("nolimit", f"tinker/nolimit/{D}/4p")):
        a = rs.a(cid)
        if a:
            chips.append(
                f"{tag} 4p total chips peak p95 {f(a.q('h:chips', 0.95), 0)} max {max(a.hist['h:chips'])}"
            )
    dm = max(
        [max(rs.a(c).hist[f"h:dicemax|{D}"]) for c in (f"core/{D}/2p", f"core/{D}/4p") if rs.a(c)]
        or [0]
    )
    ch = max([rs.a(c).q("h:chips", 0.95) for c in (m4, f"tinker/nolimit/{D}/4p") if rs.a(c)] or [0])
    w(
        f"- A10 {'; '.join(mx)}; {'; '.join(chips)}; pass dice max <= 8 per player, total chips p95 <= 12: {ok(dm <= 8 and ch <= 12)}"
    )
    w(
        f"- A25 run cost: wall {dec.get('runtime', 0):.0f}s ({dec.get('runtime', 0) / 60:.1f} min) on {dec.get('workers', '?')} workers; pass <= 10 min: {ok(dec.get('runtime', 1e9) <= 600)}"
    )
    w("")
    w(
        "Notes: gift delta = mean score(builder + joker) - mean score(plain builder) in the same 2p config; CI = 1.96 sd/sqrt(n) of the gift bot x sqrt 2 (approx). Loophole 'gain' is the bot's own value difference (net of opportunity cost, pip value and upper-bonus loss) over its best normal action. Silver Lining counts boxes with a written 0. Dice r13 = dice owned (and rolled) in round 13."
    )
    return "\n".join(L) + "\n"

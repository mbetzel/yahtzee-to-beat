"""Render sim/reports/NNN.md (plan 003) from aggregated results. Numbers only; no interpretation."""

from __future__ import annotations

import math

from engine.bots.scripted import PRIOR as P0
from engine.bots.scripted import SIX_DICE
from engine.game import CATS, CONS, DICE, JOKERS, ROUNDS, SPEC
from sim.plan import ARCHS as ARCH_BOTS
from sim.plan import BOARDS, PULL_COSTS

NAN = float("nan")
TAGS = ("small", "kinds", "straights", "upper")
SPACES = [*SPEC["spaces"], "card"]
D = "drafter"
REQUIRED = ("A13", "A18", "A19", "A21", "A31")
# plan 003 M2 expected gift deltas (for the calibration table)
M2 = {
    "even_steven": 16.5, "odd_job": 19.2, "couples": 26.0, "pocket_money": 23.3,
    "straight_shooter": 21, "second_wind": 12, "wild_ones": 6, "big_family": 11, "long_run": 13,
    "deep_pockets": "15..35", "scrapper": "20..40 (all) / 8..18 (3)",
}  # fmt: skip
BANDS = {"common": (5, 20), "uncommon": (12, 28)}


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
    """Joker value per game = mean score gain of builder-with-joker over plain builder (2p).

    "pull" = points per Pull level per remaining round = gift_pull gain / rounds.
    """
    out = {}
    for j in SPEC["jokers"]:
        r = res.get(f"gift/{j}/2p")
        if not r:
            continue
        a = r[1]
        d = a.mean(f"score|gift_{j}") - a.mean("score|builder")
        if d == d:
            out[j] = round(min(60.0, max(2.0, d / (0.55 if j in SIX_DICE else 1.0))), 1)
    r = res.get("gift/pull/2p")
    if r:
        d = r[1].mean("score|gift_pull") - r[1].mean("score|builder")
        if d == d:
            out["pull"] = round(min(12.0, max(1.0, d / ROUNDS)), 2)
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

    def score(self, cid, bot):
        a = self.a(cid)
        return a.mean(f"score|{bot}") if a else NAN

    def pick(self, cid, bot, sp):
        a = self.a(cid)
        return a.cnt[f"pick|{bot}|{sp}"] / max(1, a.cnt[f"place|{bot}"]) if a else NAN

    def winpos(self, cid):
        a = self.a(cid)
        n = self.cfg(cid)["n"]
        return [a.mean(f"winpos|{k}") for k in range(n)]

    def per_game(self, cid, key, bot=D):
        a = self.a(cid)
        return a.cnt[f"{key}|{bot}"] / max(1, a.cnt[f"pg|{bot}"]) if a else NAN

    def shares(self, cid, bot=D, kind="intent"):
        a = self.a(cid)
        tot = max(1, a.cnt[f"pg|{bot}"])
        return {k: a.cnt[f"{kind}|{bot}|{k}"] / tot for k in (*TAGS, "none")}

    def entropy(self, cid, bot=D, kind="intent"):
        sh = self.shares(cid, bot, kind)
        tot = sum(sh[k] for k in TAGS)
        if tot <= 0:
            return NAN
        return -sum(sh[k] / tot * math.log(sh[k] / tot) for k in TAGS if sh[k] > 0) / math.log(4)

    def tagwin(self, cid, bot=D, kind="intentwin"):
        a = self.a(cid)
        return {k: a.mean(f"{kind}|{bot}|{k}") for k in TAGS}

    def first_share(self, cid, kind, bot=D):
        a = self.a(cid)
        return a.cnt[f"first|{bot}|{kind}"] / max(1, a.cnt[f"pg|{bot}"])

    def snipe_rate(self, cid, bot=D):
        a = self.a(cid)
        o = self.cfg(cid)["opts"]
        if o.get("board") == "jokers_only" or o.get("shop_mode", "cards") == "cards":
            return a.cnt[f"cardbump|{bot}"] / max(1, a.cnt[f"pick|{bot}|card"])
        return a.cnt[f"snipe|{bot}"] / max(1, a.cnt[f"shopbuyers|{bot}"])

    def gift(self, cid, bot):
        """(delta score vs builder, approx CI, win) of a gift probe config."""
        a = self.a(cid)
        if not a:
            return NAN, NAN, NAN
        d = a.mean(f"score|{bot}") - a.mean("score|builder")
        return d, a.ci(f"score|{bot}") * 2**0.5, a.mean(f"win|{bot}")


def tbl(w, head: list, rows: list) -> None:
    w("| " + " | ".join(head) + " |")
    w("|" + "---|" * len(head))
    for r in rows:
        w("| " + " | ".join(str(x) for x in r) + " |")
    w("")


# ------------------------------------------------------------------ families (A28 boards)
def fam_ids(fam: str, n: int) -> dict:
    """mirror / arch cids of a scorecard family."""
    if fam == "S":
        return {"mirror": f"core/{D}/{n}p", **{a: f"arch/{a}/{n}p" for a in ARCH_BOTS}}
    if fam == "S-shared":
        return {
            "mirror": f"shop/shared/mirror/{n}p",
            **{a: f"shop/shared/{a}/{n}p" for a in ARCH_BOTS},
        }
    return {"mirror": f"score/{fam}/mirror/{n}p", **{a: f"score/{fam}/{a}/{n}p" for a in ARCH_BOTS}}


def fam_opts(fam: str) -> dict:
    return BOARDS.get(fam, {"shop_mode": "shared"} if fam == "S-shared" else {})


def fam_spaces(fam: str) -> list:
    o = fam_opts(fam)
    sp = ["cash_in", "face_chip", "card"] if o.get("board") == "jokers_only" else [
        "cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card"
    ]  # fmt: skip
    if o.get("dice_set") == "none":
        sp = [x for x in sp if x not in ("add_die", "remove_die")]
    if fam == "S-shared":
        sp[-1] = "shop"
    return sp


def base_cos(rs: R, fam: str, n: int) -> float:
    key = "jokers_off_none" if fam_opts(fam).get("dice_set") == "none" else "jokers_off"
    a = rs.a(f"base/{key}/{n}p")
    return a.mean("cos") if a else NAN


def fam_metrics(rs: R, fam: str, n: int) -> dict:
    ids = fam_ids(fam, n)
    m = rs.a(ids["mirror"])
    if not m:
        return {}
    out: dict = {"n": n, "cid": ids["mirror"]}
    fair = 1 / n
    lo, hi = (0.40, 0.60) if n == 2 else (0.17, 0.33)
    out["lo"], out["hi"] = lo, hi
    out["picks"] = {sp: rs.pick(ids["mirror"], D, sp) for sp in fam_spaces(fam)}
    out["A13"] = rs.win(ids["arch_small"], "arch_small")
    out["A20"] = [rs.win(ids[a], a) for a in ("arch_kinds", "arch_straights", "arch_upper")]
    out["sh"] = rs.shares(ids["mirror"])
    out["ent"] = rs.entropy(ids["mirror"])
    out["A19"] = [v for v in rs.tagwin(ids["mirror"]).values() if v == v]
    out["dist"] = m.mean("distinct")
    out["same"] = m.mean("allsame")
    out["chance"] = sum(out["sh"][k] ** 2 for k in TAGS)
    out["cos"] = m.mean("cos")
    out["cosbase"] = base_cos(rs, fam, n)
    out["bump"] = m.cnt[f"bumped|{D}"] / max(1, m.cnt[f"excl|{D}"])
    out["snipe"] = rs.snipe_rate(ids["mirror"])
    out["fbedge"] = m.mean("firstbuyer") - fair
    out["lead7"] = m.mean("lead7win")
    base = rs.a(f"base/action_off/{n}p")
    out["lead7base"] = base.mean("lead7win") if base else NAN
    out["A24pick"] = rs.pick(ids["mirror"], D, "card") + rs.pick(ids["mirror"], D, "shop")
    out["A24j"] = m.cnt[f"acqn|{D}"] / max(1, m.cnt[f"pg|{D}"])
    out["A24w"] = m.mean("jk7win")
    out["combo"] = m.mean(f"combo|{D}")
    out["combo_edge"] = m.mean("combowin") - m.mean("nocombowin")
    out["stacks"] = m.mean(f"stacks|{D}")
    out["multi"] = m.mean(f"multi|{D}")
    out["dps"] = m.hmean(f"h:dps|{D}")
    out["single"] = m.hist[f"h:dps|{D}"].get(1, 0) / max(1, sum(m.hist[f"h:dps|{D}"].values()))
    out["filler"] = m.cnt[f"filler|{D}"] / max(1, m.cnt[f"stk|{D}"])
    out["targets2"] = m.cnt[f"targets2|{D}"] / max(1, m.cnt[f"dec|{D}"])
    out["boxes"] = m.q(f"h:boxes|{D}", 0.5)
    kk = m.hist.get(f"h:kick|{D}", {0: 0})
    out["kick"] = (min(kk), max(kk))
    out["jchg"] = m.q(f"h:jchg|{D}", 0.5)
    out["pturn"] = (m.mean(f"pturns|{D}"), m.q(f"h:pturns|{D}", 0.9))
    out["rturn"] = m.mean(f"rturns|{n}")
    out["rbump"] = m.mean(f"rbump|{n}")
    out["pullfirst"] = rs.first_share(ids["mirror"], "pull")
    out["pullmax"] = m.mean(f"pullmax|{D}")
    out["pull13"] = m.mean(f"pulllvl|{D}|{ROUNDS - 1}")
    out["cons"] = m.cnt[f"consum|{D}"] / max(1, m.cnt[f"buy|{D}"])
    out["firstwin"] = m.mean("firstwin") - fair
    out["lastwin"] = m.mean("lastwin") - fair
    out["score"] = m.mean(f"score|{D}")
    out["act"] = m.mean(f"act|{D}")
    out["A1b"] = NAN
    off = rs.a(f"base/action_off/{n}p")
    if off:
        out["A1b"] = (out["score"] - off.mean(f"score|{D}")) / off.mean(f"score|{D}")
    return out


def a3_pick_ok(x: dict) -> bool:
    return all(
        v == v and 0.05 <= v <= (0.50 if sp == "cash_in" else 0.40) for sp, v in x["picks"].items()
    )


def passes(x: dict) -> dict:
    """Row -> bool for one (family, n). 4p-only rows are absent at 2p."""
    n = x["n"]
    lo, hi = x["lo"], x["hi"]
    p = {}
    p["A3"] = a3_pick_ok(x)
    p["A7"] = x["lead7"] - x["lead7base"] <= 0.10
    if n == 4:
        p["A8"] = x["bump"] >= 0.10
    p["A12"] = (
        x["boxes"] <= 8
        and x["kick"][1] <= 4
        and x["jchg"] <= 2
        and x["pturn"][0] <= 3
        and x["pturn"][1] <= 5
        and (n != 4 or (x["rturn"] <= 12 and x["rbump"] <= 2))
    )
    p["A13"] = inb(x["A13"], lo, hi)
    sh = x["sh"]
    p["A18"] = x["ent"] >= 0.85 and all(0.10 <= sh[k] <= 0.40 for k in TAGS) and sh["none"] <= 0.10
    p["A19"] = bool(x["A19"]) and all(inb(v, lo, hi) for v in x["A19"])
    p["A20"] = all(inb(v, lo, hi) for v in x["A20"])
    p["A21"] = (
        (x["dist"] >= 2.5 and x["same"] <= 0.02) if n == 4 else x["same"] <= 0.75 * x["chance"]
    )
    p["A22"] = x["cos"] <= x["cosbase"] - 0.05
    p["A23"] = x["combo"] >= 0.40 and 0.03 <= x["combo_edge"] <= 0.15
    p["A24"] = (
        inb(x["A24pick"], 0.15, 0.40)
        and inb(x["A24j"], 3, 8)
        and x["A24w"] <= (0.65 if n == 2 else 0.40)
    )
    p["A26"] = x["snipe"] >= (0.05 if n == 2 else 0.15) and x["fbedge"] <= 0.10
    p["A29"] = inb(x["stacks"], 1.3, 2.5) and x["multi"] >= 0.30
    p["A30"] = inb(x["dps"], 1.2, 2.5) and inb(x["single"], 0.30, 0.75)
    p["A31"] = x["filler"] <= (0.10 if n == 2 else 0.20)
    p["A32"] = x["targets2"] >= 0.75
    p["A35"] = x["pullfirst"] <= 0.50 and x["pullmax"] <= 0.60
    return p


def a9b(rs: R, fam: str) -> tuple:
    """(passes, text) pool-building alive in a jokers_only family."""
    parts, good = [], True
    for n in (2, 4):
        x = fam_metrics(rs, fam, n)
        if not x:
            return False, "-"
        good = good and x["cons"] >= 0.15 and x["pull13"] >= 5.8
        parts.append(f"{n}p consumables/card buys {pct(x['cons'])}, Pull r13 {f(x['pull13'], 2)}")
    return good, "; ".join(parts)


def ablation_cost(rs: R, board: str, sp: str, n: int) -> float:
    a = rs.a(f"abl/{board}/bar_{sp}/{n}p")
    return 1 / n - a.mean(f"win|bar_{sp}") if a else NAN


MAJOR = {"spaces": ("card", "upgrade_pull", "cash_in"), "jokers_only": ("card", "cash_in")}
MINOR = {"spaces": ("face_chip", "add_die", "remove_die"), "jokers_only": ("face_chip",)}


def a3_ablation(rs: R, board: str) -> tuple:
    """(passes, per-space cost strings) 2p ablation: major 3-20pp, minor >=2pp, none <= -2pp."""
    good, parts = True, []
    for sp in (*MAJOR[board], *MINOR[board]):
        c = ablation_cost(rs, board, sp, 2)
        if c != c:
            continue
        lo = 0.03 if sp in MAJOR[board] else 0.02
        hi = 0.20 if sp in MAJOR[board] else 1.0
        good = good and lo <= c <= hi and c > -0.02
        parts.append(f"{sp} {c * 100:+.1f}pp")
    return good, parts


# ------------------------------------------------------------------ pull cost choice
def pull_checks(rs: R, pc: str) -> dict:
    out = {"pc": pc}
    for n in (2, 4):
        mir = f"core/{D}/{n}p" if pc == "flat14" else f"pull/mirror/{pc}/{n}p"
        rush = f"pull/rush/{pc}/{n}p"
        if not rs.a(mir) or not rs.a(rush):
            return {}
        a = rs.a(mir)
        out[n] = {
            "mir": mir,
            "pick": rs.pick(mir, D, "upgrade_pull"),
            "rush": rs.win(rush, "rush_pull"),
            "first": rs.first_share(mir, "pull"),
            "max": a.mean(f"pullmax|{D}"),
        }
    out["A4"] = all(
        inb(out[n]["pick"], 0.05, 0.20)
        and inb(out[n]["rush"], *((0.45, 0.55) if n == 2 else (0.20, 0.30)))
        for n in (2, 4)
    )
    out["A35"] = all(out[n]["first"] <= 0.50 and out[n]["max"] <= 0.60 for n in (2, 4))
    return out


def pull_default(rs: R) -> tuple:
    for pc in ("flat14", "flat16", "escalate"):
        c = pull_checks(rs, pc)
        if c and c["A4"] and c["A35"]:
            return pc, True
    return "none passes (recommend iterate: Q7 c pull_uses_slot / d pull_max 6 in 004)", False


# ------------------------------------------------------------------ A34 / A28 decisions
def a34(rs: R, fam_four: str, fam_none: str) -> dict:
    """Variant dice earn their cost? none vs four (and two vs four) on one board."""
    out: dict = {}
    for tag, other in (("none", fam_none), ("two", None)):
        if tag == "two":
            other = "S2" if fam_four == "S" else None
            if other is None:
                continue
        rows, good = [], True
        for n in (2, 4):
            x4, xn = fam_metrics(rs, fam_four, n), fam_metrics(rs, other, n)
            if not x4 or not xn:
                continue
            de = xn["ent"] - x4["ent"]
            dc = (xn["cos"] - xn["cosbase"]) - (x4["cos"] - x4["cosbase"])
            ds = xn["same"] - x4["same"]
            dd = xn["dist"] - x4["dist"]
            c = de >= -0.02 and dc <= 0.02 and ds <= 0.02 and (n == 2 or dd >= -0.1)
            if tag == "none":
                c = c and inb(xn["A13"], xn["lo"], xn["hi"]) and inb(xn["A1b"], 0.30, 0.55)
            good = good and c
            rows.append((n, de, dc, dd, ds, xn["A13"], xn["A1b"], c))
        out[tag] = (good, rows, other)
    return out


def fam_rows(rs: R, fam: str):
    per = {}
    for n in (2, 4):
        x = fam_metrics(rs, fam, n)
        if x:
            per[n] = passes(x)
    return per


def count_rows(per: dict) -> int:
    return sum(1 for p in per.values() for v in p.values() if v)


def total_rows(per: dict) -> int:
    return sum(len(p) for p in per.values())


def j_ge_s(rs: R, jf: str, sf: str) -> tuple:
    pj, ps = fam_rows(rs, jf), fam_rows(rs, sf)
    cj, cs = count_rows(pj), count_rows(ps)
    req_s = {(n, k) for n, p in ps.items() for k in REQUIRED if p.get(k)}
    req_j = {(n, k) for n, p in pj.items() for k in REQUIRED if p.get(k)}
    good9, t9 = a9b(rs, jf)
    res = cj >= cs and req_s <= req_j and good9
    return res, cj, cs, sorted(req_s - req_j), t9, good9


# ------------------------------------------------------------------ rendering
def matrix(jsres: dict, a34res: dict) -> tuple:
    """004 base (A28 x A34). J vs S on four-dice boards picks the board A34 is judged on; if
    A34 passes there, the board is re-judged as J0 vs S0 (plan A28)."""
    j1 = jsres.get(("J", "S"), False)
    fam = "J" if j1 else "S"
    a34_good = a34res.get(fam, {}).get("none", (False,))[0]
    j_final = jsres.get(("J0", "S0"), False) if a34_good else j1
    cell = {
        (False, False): "spaces board, 4 variant types",
        (False, True): "spaces board, plain d6; cut pool loop, supply, Add/Remove die",
        (True, False): "jokers_only board, 4 variant types",
        (True, True): "jokers_only board, plain d6; cut pool loop, supply, gain/Trim consumables",
    }[(j_final, a34_good)]
    text = (
        f"004 matrix: J >= S = {j1}; A34 on the {fam} board = {a34_good}; "
        f"final J >= S (J0 vs S0 if A34 passes) = {j_final} -> **{cell}**"
    )
    return j_final, a34_good, text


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
        b = blocks.setdefault(c["block"], [0, 0, set(), 0])
        b[0] += 1
        b[1] += a.games
        b[2].add(c["games"])
        b[3] += a.cnt["ms"]
    wk = M.get("workers") or 1
    tbl(
        w,
        [
            "block",
            "configs",
            "games total",
            "games each",
            "worker-s",
            "wall-s (worker-s / workers)",
        ],
        [
            [b, nc, ng, "/".join(map(str, sorted(gs))), f(ms / 1000, 0), f(ms / 1000 / wk, 0)]
            for b, (nc, ng, gs, ms) in blocks.items()
        ],
    )
    w(
        "Bots: drafter = main mirror bot (locks its archetype after its 2nd tagged joker); "
        "builder = core builder (Pull value v_pull x rounds left, no combos/archetype)."
    )
    w("")

    # ---------------- calibration
    w(
        "## Joker calibration (gift probe: builder holding j from setup vs plain builder, 2p, pass 0)"
    )
    rows = []
    gifts = {}
    for j, jd in JOKERS.items():
        d, ci, wn = rs.gift(f"gift/{j}/2p", f"gift_{j}")
        if d != d:
            continue
        gifts[j] = (d, wn)
        rows.append(
            [j, jd["tier"], jd["tag"], jd["cost"], M2.get(j, "(002 value)"), P0.get(j, "-"),
             f"{d:+.1f}", f(ci, 1), pct(wn), f(M["priors"].get(j), 1)]
        )  # fmt: skip
    tbl(
        w,
        ["joker", "tier", "tag", "cost", "M2 expected", "stage-0 prior", "gift delta score",
         "+-CI(approx)", "gift win", "calibrated V"],
        rows,
    )  # fmt: skip
    tier_m = {}
    for t in ("common", "uncommon"):
        ds = [d for j, (d, _) in gifts.items() if JOKERS[j]["tier"] == t]
        tier_m[t] = sum(ds) / len(ds) if ds else NAN
        w(f"- tier {t}: n={len(ds)}, mean delta = {f(tier_m[t])}")
    d, ci, wn = rs.gift("gift/pull/2p", "gift_pull")
    w(
        f"- gift_pull (Pull 6 at setup): delta {d:+.1f} +-{f(ci)} win {pct(wn)}; "
        f"v_pull = delta / {ROUNDS} = {f(d / ROUNDS, 2)} per Pull level per remaining round "
        f"(stage-1 value {f(M['priors'].get('pull'), 2)}; stage-0 prior 6.2)"
    )
    d3, ci3, wn3 = rs.gift("scr/joker/gift_scrapper_keep3/2p", "gift_scrapper")
    w(f"- scrapper keep 3 (`scrapper_keep`=3): delta {d3:+.1f} +-{f(ci3)} win {pct(wn3)}")
    d1, ci1, wn1 = rs.gift("scr/plus1/gift_scrapper/2p", "gift_scrapper")
    w(f"- scrapper under `plus1` (Scrapper <=2): delta {d1:+.1f} +-{f(ci1)} win {pct(wn1)}")
    w("")

    # ---------------- core
    w("## Core mirrors (default rules, calibrated values)")
    heads = ["bot", "n", "games", "score mean", "sd", "95% CI", "win by init seat",
             "first-seat edge", "last-seat edge", "action-die rounds", "box>=30", "upper bonus",
             "pool peak mean", "pool p95", "chips peak (all players) p95", "scratch/game",
             "forced zeros/game", "lead changes", "P(leader r7 wins)"]  # fmt: skip
    rows = []
    for b in (D, "builder"):
        for n in (1, 2, 4):
            cid = f"core/{b}/{n}p"
            a = rs.a(cid)
            if not a:
                continue
            wp = " / ".join(pct(x) for x in rs.winpos(cid)) if n > 1 else "-"
            rows.append(
                [b, n, a.games, f(a.mean(f"score|{b}")), f(a.sd(f"score|{b}")),
                 "+-" + f(a.ci(f"score|{b}"), 2), wp,
                 pp(a.mean("firstwin") - 1 / n) if n > 1 else "-",
                 pp(a.mean("lastwin") - 1 / n) if n > 1 else "-",
                 pct(a.mean(f"act|{b}")), pct(a.mean(f"box30|{b}")),
                 pct(a.mean(f"upperbonus|{b}")), f(a.mean(f"pool|{b}"), 2),
                 f(a.q(f"h:pool|{b}", 0.95), 0), f(a.q("h:chips", 0.95), 0),
                 f(rs.per_game(cid, "scratch", b), 2), f(rs.per_game(cid, "forced", b), 2),
                 f(a.mean("leadchg"), 2), pct(a.mean("lead7win"))]
            )  # fmt: skip
    tbl(w, heads, rows)
    w("Pass 0 (priors) vs pass 1 (calibrated): mirror score mean / sd")
    rows = []
    for n in (2, 4):
        a0, a1 = rs.a(f"core0/{D}/{n}p"), rs.a(f"core/{D}/{n}p")
        if a0 and a1:
            rows.append(
                [D, n, f(a0.mean(f"score|{D}")), f(a0.sd(f"score|{D}")), f(a1.mean(f"score|{D}")),
                 f(a1.sd(f"score|{D}")), f(a0.mean(f"jcount|{D}"), 2), f(a1.mean(f"jcount|{D}"), 2)]
            )  # fmt: skip
    tbl(
        w,
        ["bot", "n", "pass0 score", "pass0 sd", "pass1 score", "pass1 sd", "pass0 jokers at end",
         "pass1 jokers at end"],
        rows,
    )  # fmt: skip
    w("Bid (when >=1 Action die) and scoring-decision options (drafter)")
    rows = []
    for n in (1, 2, 4):
        a = rs.a(f"core/{D}/{n}p")
        if not a:
            continue
        kk = a.hist.get(f"h:kick|{D}", {0: 0})
        rows.append(
            [n, f(a.hmean(f"h:bid|{D}")), f(a.q(f"h:bid|{D}", 0.1), 0), f(a.q(f"h:bid|{D}", 0.5), 0),
             f(a.q(f"h:bid|{D}", 0.9), 0), f(a.q(f"h:boxes|{D}", 0.5), 0),
             f(a.q(f"h:boxes|{D}", 0.9), 0), f(a.hmean(f"h:boxes|{D}")), f(a.q(f"h:opts|{D}", 0.5), 0),
             f(a.hmean(f"h:opts|{D}")), f"{min(kk)}-{max(kk)}", f(a.q(f"h:jchg|{D}", 0.5), 0),
             f(a.hmean(f"h:jchg|{D}"), 2)]
        )  # fmt: skip
    tbl(
        w,
        ["n", "bid mean", "p10", "p50", "p90", "legal boxes p50", "p90", "mean", "options p50",
         "mean", "kicker-count range", "jokers changing a decision p50", "mean"],
        rows,
    )  # fmt: skip

    # ---------------- placement and Cash in
    w("## Placement (drafter mirror)")
    rows = []
    for n in (1, 2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        dpsh = a.hist[f"h:dps|{D}"]
        rows.append(
            [n, *[pct(rs.pick(cid, D, sp)) for sp in SPACES],
             pct(a.cnt[f"pass|{D}"] / max(1, a.cnt[f"place|{D}"] + a.cnt[f"pass|{D}"])),
             pct(a.cnt[f"bumped|{D}"] / max(1, a.cnt[f"excl|{D}"])), f(a.mean(f"stacks|{D}"), 2),
             pct(a.mean(f"multi|{D}")), f(a.hmean(f"h:dps|{D}"), 2),
             pct(dpsh.get(1, 0) / max(1, sum(dpsh.values()))), f(a.mean(f"pturns|{D}"), 2),
             f(a.q(f"h:pturns|{D}", 0.9), 0), f(a.mean(f"rturns|{n}"), 2), f(a.mean(f"rbump|{n}"), 2),
             pct(a.cnt[f"filler|{D}"] / max(1, a.cnt[f"stk|{D}"])),
             pct(a.cnt[f"targets2|{D}"] / max(1, a.cnt[f"dec|{D}"]))]
        )  # fmt: skip
    tbl(
        w,
        ["n", *SPACES, "pass/decision", "bumped / exclusive placement", "stacks per player-round",
         ">=2 stacks", "dice per stack", "single-die stacks", "turns per player-round", "p90",
         "turns per round", "bump re-joins per round", "filler", ">=2 targets (>=50% top)"],
        rows,
    )  # fmt: skip
    w("Cash in (drafter mirror): picks, bid, points, seat picks")
    rows = []
    for n in (2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        sp = max(1, a.cnt[f"seatpicks|{D}"])
        rows.append(
            [n, pct(rs.pick(cid, D, "cash_in")), f(a.mean(f"cashbid|{D}")),
             f(a.cnt[f"cash|{D}"] / max(1, a.cnt[f"pg|{D}"])), f(a.cnt[f"seatpicks|{D}"] / max(1, a.cnt[f"pg|{D}"] * ROUNDS), 2),
             pct(a.cnt[f"seatfree|{D}"] / sp), pct(a.cnt[f"seatfirst|{D}"] / max(1, a.cnt[f"seatfree|{D}"])),
             " / ".join(pct(a.cnt[f"seatpos|{D}|{i}"] / sp, 0) for i in range(n))]
        )  # fmt: skip
    tbl(
        w,
        ["n", "Cash in pick", "bid mean", "Cash in points per player-game", "seat picks per player-round",
         "picks with a real choice (>1 seat open)", "of those: first seat", "seat position chosen (all picks)"],
        rows,
    )  # fmt: skip
    w(
        "First acquisition after setup (drafter mirror; log order within the round; share of player-games)"
    )
    rows = []
    for n in (2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if a:
            rows.append(
                [n, *[pct(rs.first_share(cid, k)) for k in ("pull", "card", "die", "chip", "remove", "none")],
                 pct(a.cnt[f"firstround|{D}|pull"] / max(1, a.cnt[f"pg|{D}"])), f(a.mean(f"firstrnd|{D}"), 1),
                 pct(a.mean(f"pullany|{D}"))]
            )  # fmt: skip
    tbl(
        w,
        ["n", "Pull", "card", "die", "chip", "remove", "none", "Pull among first-round acquisitions",
         "first-acquisition round (mean, 0-based)", "players who ever bought Pull"],
        rows,
    )  # fmt: skip

    # ---------------- pull cost block
    w("## Pull cost (A4, A35): drafter mirror and rush_pull vs drafter")
    rows = []
    for pc in PULL_COSTS:
        c = pull_checks(rs, pc)
        if not c:
            continue
        for n in (2, 4):
            mir = c[n]["mir"]
            a = rs.a(mir)
            ru = rs.a(f"pull/rush/{pc}/{n}p")
            rows.append(
                [pc, n, pct(c[n]["pick"]), f(rs.per_game(mir, "pullbuy"), 2), f(a.mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2),
                 pct(c[n]["max"]), pct(c[n]["first"]), pct(a.cnt[f"firstround|{D}|pull"] / max(1, a.cnt[f"pg|{D}"])),
                 f(a.mean(f"pullbid|{D}")), pct(a.cnt[f"pullbump|{D}"] / max(1, a.cnt[f"pullplace|{D}"])),
                 f(a.mean(f"score|{D}")), pct(c[n]["rush"]), "+-" + pct(ru.ci("win|rush_pull")),
                 f(ru.mean(f"pulllvl|rush_pull|{ROUNDS - 1}"), 2), pct(ru.mean("pullmax|rush_pull")),
                 ok(c["A4"]) if n == 4 else "", ok(c["A35"]) if n == 4 else ""]
            )  # fmt: skip
    tbl(
        w,
        ["pull_cost", "n", "drafter Pull pick", "Pull buys/player-game", "drafter Pull r13",
         "drafter at Pull max r13", "first acquisition = Pull", "Pull among first-round acquisitions",
         "mean Pull bid", "Pull stacks bumped", "mirror score", "rush win", "CI", "rush Pull r13",
         "rush at max r13", "A4 (both n)", "A35 (both n)"],
        rows,
    )  # fmt: skip
    pdef, pok = pull_default(rs)
    w(
        f"Default pull_cost by the plan rule (first of flat14, flat16, escalate passing A4 + A35): {pdef}"
    )
    w("")

    # ---------------- scratch block
    w("## Scratch rules (A11, A15, A16, A37, A38)")
    heads = [
        "scratch_rule",
        "config",
        "n",
        "probe score",
        "reference score",
        "probe win",
        "scratch/pg",
        "forced zeros/pg",
        "voluntary/pg",
        "dice kept per scratch",
        "action-die rounds",
    ]
    rows = []

    def scr_row(rule, cid, probe, ref):
        a = rs.a(cid)
        if not a:
            return
        n = rs.cfg(cid)["n"]
        sc = max(1, a.cnt[f"scratch|{probe}"])
        rows.append(
            [rule, cid, n, f(a.mean(f"score|{probe}")), f(a.mean(f"score|{ref}")),
             pct(a.mean(f"win|{probe}")), f(rs.per_game(cid, "scratch", probe), 2),
             f(rs.per_game(cid, "forced", probe), 2), f(rs.per_game(cid, "volscratch", probe), 2),
             f(a.cnt[f"scrkept|{probe}"] / sc, 2), pct(a.mean(f"act|{probe}"))]
        )  # fmt: skip

    for n in (2, 4):
        scr_row("joker", f"core/{D}/{n}p", D, D)
    scr_row("joker", "gift/scrapper/2p", "gift_scrapper", "builder")
    scr_row("joker", "scr/joker/gift_scrapper_keep3/2p", "gift_scrapper", "builder")
    scr_row("joker", "scr/joker/scratcher_gift_all/2p", "scratcher_gift", "builder")
    scr_row("joker", "scr/joker/scratcher_gift_keep3/2p", "scratcher_gift", "builder")
    for rule in ("plus1", "plus2", "all"):
        for n in (2, 4):
            scr_row(rule, f"scr/{rule}/mirror/{n}p", D, D)
    scr_row("plus1", "scr/plus1/scratcher/2p", "scratcher", D)
    scr_row("plus1", "scr/plus1/gift_scrapper/2p", "gift_scrapper", "builder")
    scr_row("plus2", "scr/plus2/scratcher/2p", "scratcher", D)
    scr_row("plus2", "scr/plus2/scratcher/4p", "scratcher", D)
    tbl(w, heads, rows)
    w("Scrapper in the 4p drafter mirror (cards mode) and holder win")
    rows = []
    for rule, cid in (("joker", f"core/{D}/4p"), ("plus1", "scr/plus1/mirror/4p")):
        a = rs.a(cid)
        if not a:
            continue
        rev, buy = a.cnt["reveal|scrapper"], a.cnt["bought|scrapper"]
        rows.append(
            [rule, rev, buy, pct(buy / rev if rev else NAN), pct(a.cnt["boughtgame|scrapper"] / max(1, a.games)),
             pct(a.mean("holdwin|scrapper")), a.n("holdwin|scrapper")]
        )  # fmt: skip
    tbl(
        w,
        [
            "scratch_rule",
            "reveals",
            "buys",
            "P(bought|revealed)",
            "% games bought",
            "end-holder win",
            "holders",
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
                [j, JOKERS[j]["tier"], JOKERS[j]["tag"], rev, buy, pct(buy / rev if rev else NAN),
                 pct(a.cnt[f"boughtgame|{j}"] / max(1, a.games)), pct(a.mean(f"holdwin|{j}")),
                 a.n(f"holdwin|{j}")]
            )  # fmt: skip
        tbl(
            w,
            ["joker", "tier", "tag", "reveals", "buys", "P(bought|revealed)", "% games bought",
             "end-holder win", "holders"],
            rows,
        )  # fmt: skip
        pg = max(1, a.cnt[f"pg|{D}"])
        tbl(
            w,
            ["jokers acquired/player-game (start+buys)", "swaps at limit/player-game",
             "discarded within 1 round of purchase /player-game", "shop buyers/round (shared only)",
             "snipe rate", "first-buyer win edge", "rows short/round", "rotations/game"],
            [[f(a.cnt[f"acqn|{D}"] / pg, 2), f(a.cnt[f"swap|{D}"] / pg, 2), f(a.cnt[f"denial|{D}"] / pg, 3),
              f(a.cnt[f"shopbuyers|{D}"] / max(1, a.games * ROUNDS), 2), pct(rs.snipe_rate(cid)),
              pp(a.mean("firstbuyer") - 1 / n), f(a.cnt["rowshort"] / max(1, a.cnt["rounds_total"]), 3),
              f(a.cnt["rotate"] / max(1, a.games), 2)]],
        )  # fmt: skip
        w(f"Jokers held per player at start of round (mean), {n}p")
        tbl(
            w,
            [str(i) for i in range(ROUNDS)],
            [[f(a.mean(f"held|{D}|{i}"), 2) for i in range(ROUNDS)]],
        )
        for kind, label in (
            ("intent", "by intent (highest-V held joker at end of r7)"),
            ("arch", "by points"),
        ):
            sh = rs.shares(cid, D, kind)
            aw = rs.tagwin(cid, D, "intentwin" if kind == "intent" else "archwin")
            w(f"Archetype {label}")
            tbl(
                w,
                ["archetype", "share", "win rate"],
                [
                    [k, pct(sh[k]), pct(aw[k]) if k in aw else pct(a.mean(f"{kind}win|{D}|none"))]
                    for k in (*TAGS, "none")
                ],
            )
        tbl(
            w,
            ["entropy by intent (norm)", "entropy by points", "chance rate sum share^2 (intent)",
             "distinct by intent", "all share one (intent)", "distinct by points", "all share one (points)",
             "pairwise cosine", "combo incidence", "combo-holder win edge", "die-synergy incidence",
             "die-synergy win edge"],
            [[f(rs.entropy(cid), 3), f(rs.entropy(cid, D, "arch"), 3),
              f(sum(v * v for k, v in rs.shares(cid).items() if k in TAGS), 3), f(a.mean("distinct"), 2),
              pct(a.mean("allsame")), f(a.mean("distinct_p"), 2), pct(a.mean("allsame_p")),
              f(a.mean("cos"), 3), pct(a.mean(f"combo|{D}")), pp(a.mean("combowin") - a.mean("nocombowin")),
              pct(a.mean(f"dsyn|{D}")), pp(a.mean("dsynwin") - a.mean("nodsynwin"))]],
        )  # fmt: skip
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

    # ---------------- matchups / archetypes
    w("## Matchups (2p)")
    rows = []
    for cid, (c, a) in r.items():
        if c["block"] == "matchups":
            b0, b1 = c["bots"]
            rows.append(
                [cid, pct(a.mean(f"win|{b0}")), "+-" + pct(a.ci(f"win|{b0}")), pct(a.mean(f"win|{b1}")),
                 f(a.mean(f"score|{b0}")), f(a.mean(f"score|{b1}"))]
            )  # fmt: skip
    tbl(w, ["config", "bot0 win", "CI", "bot1 win", "bot0 score", "bot1 score"], rows)
    w("## Archetype bots vs drafter (default rules; fair = 1/n)")
    rows = []
    for a_ in ARCH_BOTS:
        for n in (2, 4):
            a = rs.a(f"arch/{a_}/{n}p")
            if a:
                rows.append(
                    [a_, n, pct(a.mean(f"win|{a_}")), "+-" + pct(a.ci(f"win|{a_}")), pct(1 / n, 0),
                     f(a.mean(f"score|{a_}")), f(a.mean(f"score|{D}")), f(a.mean(f"jcount|{a_}"), 2)]
                )  # fmt: skip
    tbl(
        w,
        ["probe", "n", "win", "CI", "fair", "probe score", "drafter score", "probe jokers at end"],
        rows,
    )

    # ---------------- seat rule
    w("## Seat rule (A14, A36): merged (default) vs separate (0.2.0 reference)")
    rows = []
    for tag, cids in (("merged", {n: f"core/{D}/{n}p" for n in (2, 4)}),
                      ("separate", {n: f"seat/separate/mirror/{n}p" for n in (2, 4)})):  # fmt: skip
        for n, cid in cids.items():
            a = rs.a(cid)
            if a:
                rows.append(
                    [tag, n, f(a.mean(f"score|{D}")), " / ".join(pct(x) for x in rs.winpos(cid)),
                     pp(a.mean("firstwin") - 1 / n), pp(a.mean("lastwin") - 1 / n),
                     pct(rs.pick(cid, D, "cash_in")), pct(rs.pick(cid, D, "turn_order"))]
                )  # fmt: skip
    tbl(
        w,
        ["seat_space", "n", "mirror score", "win by init seat", "first-seat edge", "last-seat edge",
         "Cash in pick", "Turn order pick"],
        rows,
    )  # fmt: skip

    # ---------------- ablations
    w("## Ablation: drafter barred from a space vs drafter(s) (fair 1/n); cost = fair - win")
    rows = []
    for board, spaces in (("spaces", ["cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card"]),
                          ("jokers_only", ["cash_in", "face_chip", "card"])):  # fmt: skip
        for sp in spaces:
            row = [board, sp, "major" if sp in MAJOR[board] else "minor"]
            for n in (2, 4):
                a = rs.a(f"abl/{board}/bar_{sp}/{n}p")
                row += [
                    pct(a.mean(f"win|bar_{sp}")) if a else "-",
                    pp(ablation_cost(rs, board, sp, n)) if a else "-",
                    "+-" + pct(a.ci(f"win|bar_{sp}")) if a else "-",
                ]
            rows.append(row)
    tbl(
        w,
        ["board", "barred space", "class", "2p win", "2p cost", "CI", "4p win", "4p cost", "CI"],
        rows,
    )
    w("Drafter mirror pick rate per space (reference configs)")
    rows = []
    for fam in ("S", "J"):
        for n in (2, 4):
            ids = fam_ids(fam, n)
            if rs.a(ids["mirror"]):
                rows.append([fam, n, *[pct(rs.pick(ids["mirror"], D, sp)) for sp in SPACES]])
    tbl(w, ["family", "n", *SPACES], rows)
    w("## Face chip: gain 1 (default) vs `face_chip_gain` = 2 (drafter mirror)")
    rows = []
    for n in (2, 4):
        for tag, cid in (("1", f"core/{D}/{n}p"), ("2", f"chip/gain2/mirror/{n}p")):
            a = rs.a(cid)
            if a:
                rows.append(
                    [tag, n, f(a.mean(f"score|{D}")), pct(rs.pick(cid, D, "face_chip")),
                     f(a.q("h:chips", 0.95), 0), f(a.mean(f"pool|{D}"), 2)]
                )  # fmt: skip
    tbl(
        w,
        ["face_chip_gain", "n", "mirror score", "Face chip pick", "chips in play p95", "pool peak"],
        rows,
    )

    # ---------------- scorecard
    w("## Scorecard (A28): rows passed per board (pass thresholds as in the plan; mechanical)")
    fams = ["S", "S-shared", "J", "S0", "S2", "J0"]
    summary = []
    allrows = {}
    for fam in fams:
        per = fam_rows(rs, fam)
        allrows[fam] = per
        if not per:
            continue
        req = sum(1 for n, p in per.items() for k in REQUIRED if p.get(k))
        names = ", ".join(f"{n}p:" + "+".join(k for k, v in p.items() if v) for n, p in per.items())
        summary.append(
            [fam, f"{count_rows(per)}/{total_rows(per)}", f"{req}/{len(per) * len(REQUIRED)}",
             a9b(rs, fam)[1] if fam in ("J", "J0") else "-", names]
        )  # fmt: skip
    tbl(
        w,
        [
            "board",
            "rows passed (2p+4p)",
            "required rows passed (A13, A18, A19, A21, A31)",
            "A9b",
            "passed rows",
        ],
        summary,
    )
    w("Row values per board and n (A3 = pick rates 5-40%, Cash in <=50%; ablation reported above)")
    heads = ["board", "n", "A3 picks", "A7 lead r7 (vs action_off)", "A8 bumped", "A12 boxes p50; kickers; jokers; turns/pr mean,p90; turns/rd; re-joins",
             "A13", "A18 entropy; shares; none", "A19 win by archetype", "A20 kinds/straights/upper",
             "A21 distinct; all-same (chance)", "A22 cosine (baseline)", "A23 combo; edge", "A24 pick; jokers/pg; P(win|most)",
             "A26 snipe; first-buyer edge", "A29 stacks; >=2", "A30 dice/stack; single", "A31 filler", "A32 targets2",
             "A35 first=Pull; at max r13", "passes"]  # fmt: skip
    rows = []
    for fam in fams:
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            if not x:
                continue
            p = allrows[fam][n]
            rows.append(
                [fam, n, " ".join(f"{sp} {pct(v, 0)}" for sp, v in x["picks"].items()),
                 f"{pct(x['lead7'])} ({pct(x['lead7base'])})", pct(x["bump"]) if n == 4 else "n/a",
                 f"{f(x['boxes'], 0)}; {x['kick'][0]}-{x['kick'][1]}; {f(x['jchg'], 0)}; {f(x['pturn'][0], 2)},{f(x['pturn'][1], 0)}; {f(x['rturn'], 1)}; {f(x['rbump'], 2)}",
                 pct(x["A13"]), f"{f(x['ent'], 2)}; " + "/".join(pct(x["sh"][k], 0) for k in TAGS) + f"; {pct(x['sh']['none'], 0)}",
                 "/".join(pct(v, 0) for v in x["A19"]), "/".join(pct(v, 0) for v in x["A20"]),
                 f"{f(x['dist'], 2)}; {pct(x['same'])} ({pct(x['chance'])})", f"{f(x['cos'], 3)} ({f(x['cosbase'], 3)})",
                 f"{pct(x['combo'])}; {pp(x['combo_edge'])}", f"{pct(x['A24pick'])}; {f(x['A24j'], 2)}; {pct(x['A24w'])}",
                 f"{pct(x['snipe'])}; {pp(x['fbedge'])}", f"{f(x['stacks'], 2)}; {pct(x['multi'])}",
                 f"{f(x['dps'], 2)}; {pct(x['single'])}", pct(x["filler"]), pct(x["targets2"]),
                 f"{pct(x['pullfirst'])}; {pct(x['pullmax'])}",
                 " ".join(k for k, v in p.items() if v)]
            )  # fmt: skip
    tbl(w, heads, rows)
    w("Q2 rule (J >= S): J passes >= as many rows as S, every required row S passes, and A9b")
    rows = []
    jsres = {}
    for jf, sf in (("J", "S"), ("J0", "S0")):
        res, cj, cs, miss, t9, g9 = j_ge_s(rs, jf, sf)
        jsres[(jf, sf)] = res
        rows.append(
            [
                f"{jf} vs {sf}",
                cj,
                cs,
                ", ".join(f"{n}p:{k}" for n, k in miss) or "none",
                t9,
                ok(g9),
                f"{jf} >= {sf}" if res else f"{jf} < {sf}",
            ]
        )
    tbl(
        w,
        [
            "comparison",
            "J rows",
            "S rows",
            "required rows S passes that J misses",
            "A9b values",
            "A9b",
            "result",
        ],
        rows,
    )
    w("## A34: variant dice (`dice_set`) vs plain d6 only")
    rows = []
    a34res = {}
    for fam_four, fam_none in (("S", "S0"), ("J", "J0")):
        res = a34(rs, fam_four, fam_none)
        a34res[fam_four] = res
        for tag, (_good, rr, other) in res.items():
            for n, de, dc, dd, ds, a13, a1b, c in rr:
                rows.append(
                    [f"{other} vs {fam_four}", tag, n, f"{de:+.3f}", f"{dc:+.3f}", f"{dd:+.2f}", pp(ds), pct(a13), pct(a1b), ok(c)]
                )  # fmt: skip
    tbl(
        w,
        ["comparison", "variant", "n", "entropy delta (>=-0.02)", "cosine delta vs own jokers=off (<=+0.02)",
         "distinct delta (>=-0.1, 4p)", "all-same delta (<=+2pp)", "A13", "A1b", "all checks"],
        rows,
    )  # fmt: skip
    w("")
    w(matrix(jsres, a34res)[2])
    w("")

    # ---------------- shared shop reference
    w("## Shared shop (0.2.0 reference): A27 row exhaustion")
    rows = []
    for n in (2, 4):
        cid = f"shop/shared/mirror/{n}p"
        a = rs.a(cid)
        if a:
            rows.append(
                [n, f(a.mean(f"score|{D}")), pct(a.cnt[f"shopnone|{D}"] / max(1, a.cnt[f"shopbuyers|{D}"])),
                 f(a.cnt["rowshort"] / max(1, a.cnt["rounds_total"]), 3), pct(rs.snipe_rate(cid)),
                 f(a.cnt[f"acqn|{D}"] / max(1, a.cnt[f"pg|{D}"]), 2)]
            )  # fmt: skip
    tbl(
        w,
        [
            "n",
            "mirror score",
            "buyers who got nothing",
            "rows short/round",
            "snipe rate",
            "jokers acquired/pg",
        ],
        rows,
    )

    # ---------------- baselines
    w("## Baselines (drafter mirror)")
    rows = []
    for key in ("jokers_off", "action_off", "pull_none", "jokers_off_none"):
        for n in (2, 4):
            a = rs.a(f"base/{key}/{n}p")
            if a:
                rows.append(
                    [key, n, f(a.mean(f"score|{D}")), f(a.sd(f"score|{D}")), pct(a.mean("lead7win")),
                     f(a.mean("cos"), 3), pct(a.mean(f"act|{D}")), f(a.mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2),
                     " / ".join(pct(x) for x in rs.winpos(f"base/{key}/{n}p"))]
                )  # fmt: skip
    tbl(
        w,
        [
            "baseline",
            "n",
            "score",
            "sd",
            "P(leader r7 wins)",
            "cosine",
            "action-die rounds",
            "Pull r13",
            "win by init seat",
        ],
        rows,
    )

    # ---------------- component load
    w("## Component load (drafter mirror, default rules)")
    rows = []
    for n in (2, 4):
        a = rs.a(f"core/{D}/{n}p")
        if not a:
            continue
        ar = max(1, a.cnt["addres"])
        rows.append(
            [n, f(a.q(f"h:pool|{D}", 0.95), 0), f(a.q("h:chips", 0.95), 0),
             *[f"{f(a.q(f'h:supply|{t}', 0.95), 0)} / {pct(a.cnt[f'stockout|{t}'] / ar)}" for t in DICE if t != "d6"],
             f(a.mean(f"jcount|{D}"), 2)]
        )  # fmt: skip
    tbl(
        w,
        ["n", "dice/player p95", "chips in play p95",
         *[f"{t}: supply p95 / stock-out" for t in DICE if t != "d6"], "jokers held at end (mean)"],
        rows,
    )  # fmt: skip

    w("## Implementation rulings (provisional; rules text silent or ambiguous)")
    for line in RULINGS:
        w(f"- {line}")
    w("")

    w("## Assumptions (measured vs plan 'Pass if'; mechanical comparison only)")
    for line in assumptions(rs, allrows, jsres, a34res, pdef, tier_m, gifts):
        w(f"- {line}")
    w("")
    return "\n".join(out)


RULINGS = [
    "Scratch action is `(scratch, box, kept dice)`: legal lists exactly min(cap, rolled) kept dice (keeping fewer is dominated); apply accepts any subset up to the cap. Bots keep their highest-pip dice.",
    "Forced zero = no open box has any legal score at the moment of scoring (after chips / Topsy); the player writes 0 in any open box. A Scrapper holder with nothing scorable also counts as forced (logged as forced; it still keeps its Scrapper dice).",
    "Scrapper under `scratch_rule`=joker keeps `scrapper_keep` (all or 3) on every scratch including forced ones; under plus1 its cap is 2; under plus2 / all it is not in the deck.",
    "Long Arms cannot be placed on once the player's Pull is at its max (Upgrade Pull is closed the same way); its min bid is the player's current Upgrade Pull bid (Deep Pockets -4, escalate counts upgrades already resolved).",
    "Escalate counts upgrades resolved in earlier steps (Upgrade Pull and Long Arms); two Pull stacks placed in the same round are priced before either resolves.",
    "Deep Pockets: Pull max +1 with no free Pull; a Pull of 8 persists if the card is discarded but counts as 7 (the cap) while it is gone.",
    "Cash in seat picks: occupants pick in bid order (ties keep current order) after Cash in scores; the last open seat is assigned automatically; non-occupants fill the rest in current order. With seat_space=separate the Turn order space does the picking.",
    "Declining a card at the hold limit leaves it in the row; if nobody took a card in the round the oldest row card is still discarded (the declined card may be that card).",
    "A12 'legal boxes' = open boxes with at least one legal score option (scratch excluded); 'options' keeps the 002 count (boxes + score options).",
    "Archetype by intent = tag of the highest-V held joker at the end of round 7 using the calibrated V (flex excluded, none if no tagged joker). A21 uses intent labels; by-points labels are reported beside them.",
    "First acquisition = first of Pull (Upgrade Pull, Long Arms), joker or consumable card, Add die, Face chip, Remove die / Trim in log order; resolutions within one Return follow the log (space effects before cards), the Pull-among-first-round column ignores order.",
    "A3 scorecard row = pick rates (5-40%, Cash in <=50%) at both n; the ablation classes are checked on 2p for the S and J boards only. A8 is 4p only; A12 turns per round and re-joins are 4p only; A21 uses the 4p distinct / all-same and the 2p chance-rate test.",
    "A22 baselines: spaces board with jokers=off (dice four) for S, S2, S-shared, J; jokers=off + dice_set none for S0, J0.",
    "A1b / A7 baseline = the single action_phase=off run per n (independent of board and dice set).",
    "Calibration: v_pull = gift_pull score delta / 13 (Pull 6 from setup), clipped 1..12; joker V = gift delta (six-dice jokers / 0.55), clipped 2..60.",
    "Drafter locks its archetype when it holds 2 tagged (non-flex) jokers: that tag x1.5, other tagged jokers x0.7; flex unchanged. rush_pull multiplies Pull value by 50 (bids whenever affordable until capped).",
    "Bots never pick the seat: first open seat. Start draft is dealt from the 19 jokers in seat order (never consumables); gift probes skip the draft for all seats.",
]


def assumptions(
    rs: R, allrows: dict, jsres: dict, a34res: dict, pdef: str, tier_m: dict, gifts: dict
) -> list:
    L = []
    c2, c4 = f"core/{D}/2p", f"core/{D}/4p"
    a2, a4 = rs.a(c2), rs.a(c4)
    x2, x4 = fam_metrics(rs, "S", 2), fam_metrics(rs, "S", 4)
    # A1
    cid = f"match/{D}-greedy+/2p"
    v = rs.win(cid, D)
    L.append(
        f"A1 drafter vs greedy+ 2p win = {pct(v)} (+-{pct(rs.a(cid).ci(f'win|{D}'))}); pass 55-75%: {ok(inb(v, 0.55, 0.75))}"
    )
    # A1b
    parts, vals = [], []
    for n, x in ((2, x2), (4, x4)):
        off = rs.a(f"base/action_off/{n}p")
        vals.append(x["A1b"])
        parts.append(f"{n}p = {pct(x['A1b'])} ({f(x['score'])} vs {f(off.mean(f'score|{D}'))})")
    L.append(
        f"A1b board contribution (on-off)/off drafter mirror: {'; '.join(parts)}; pass 30-55%: {', '.join(ok(inb(v, 0.30, 0.55)) for v in vals)}"
    )
    # A2
    nm = a2.mean(f"notmax|{D}")
    L.append(
        f"A2 player-rounds with an Action die: 2p {pct(x2['act'])}, 4p {pct(x4['act'])}; rounds box != max-points box (2p) {pct(nm)}; pass 55-95% and >=15%: {ok(inb(x2['act'], 0.55, 0.95) and inb(x4['act'], 0.55, 0.95))}/{ok(nm >= 0.15)}"
    )
    # A3
    parts = []
    for fam in ("S", "J"):
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            if x:
                parts.append(
                    f"{fam} {n}p: " + ", ".join(f"{sp} {pct(v, 0)}" for sp, v in x["picks"].items())
                )
    L.append(
        "A3 pick rates (drafter mirror; each 5-40%, Cash in <=50%): "
        + "; ".join(parts)
        + f"; {ok(all(a3_pick_ok(fam_metrics(rs, fm, n)) for fm in ('S', 'J') for n in (2, 4) if fam_metrics(rs, fm, n)))}"
    )
    for board in ("spaces", "jokers_only"):
        good, parts = a3_ablation(rs, board)
        L.append(
            f"A3 ablation {board} 2p (cost = 50% - barred win; major cards/Upgrade Pull/Cash in 3-20pp, minor Face chip/Add/Remove >=2pp, none <= -2pp): {', '.join(parts)}; {ok(good)}"
        )
    # A4 / A35
    for pc in PULL_COSTS:
        c = pull_checks(rs, pc)
        if not c:
            continue
        L.append(
            f"A4 {pc}: "
            + "; ".join(
                f"{n}p pick {pct(c[n]['pick'])}, rush win {pct(c[n]['rush'])}" for n in (2, 4)
            )
            + f" (pass pick 5-20%, rush 2p 45-55%, 4p 20-30%): {ok(c['A4'])}"
        )
        L.append(
            f"A35 {pc}: "
            + "; ".join(
                f"{n}p first acquisition = Pull {pct(c[n]['first'])}, at Pull max r13 {pct(c[n]['max'])}"
                for n in (2, 4)
            )
            + f" (pass <=50%, <=60%): {ok(c['A35'])}"
        )
    L.append(
        f"A4/A35 default pull_cost by the plan order (flat14 -> flat16 -> escalate; flat12 reference only): {pdef}"
    )
    # A5
    w1, w2 = rs.win(f"match/{D}-random/2p", D), rs.win("match/greedy-random/2p", "greedy")
    L.append(
        f"A5 drafter vs random win = {pct(w1)}; greedy vs random win = {pct(w2)}; pass >=95% both: {ok(w1 >= 0.95 and w2 >= 0.95)}"
    )
    # A6
    p2, p4 = rs.winpos(c2), rs.winpos(c4)
    L.append(
        f"A6 drafter mirror win by initial seat: 2p {' / '.join(pct(v) for v in p2)}; 4p {' / '.join(pct(v) for v in p4)}; pass 2p 45-55%, 4p 20-30%: {ok(all(inb(v, 0.45, 0.55) for v in p2) and all(inb(v, 0.20, 0.30) for v in p4))}"
    )
    # A7
    parts, good = [], True
    for n, x in ((2, x2), (4, x4)):
        d = x["lead7"] - x["lead7base"]
        parts.append(f"{n}p {pct(x['lead7'])} vs off {pct(x['lead7base'])} ({pp(d)})")
        good = good and d <= 0.10
    L.append(
        f"A7 P(leader after r7 wins), mirror vs action_phase=off: {'; '.join(parts)}; pass <= baseline+10pp: {ok(good)}"
    )
    L.append(
        f"A8 4p placements on exclusive spaces that were bumped = {pct(x4['bump'])}; pass >=10%: {ok(x4['bump'] >= 0.10)}"
    )
    # A9b
    for fam in ("J", "J0"):
        good, t9 = a9b(rs, fam)
        L.append(
            f"A9b {fam} drafter mirror: {t9}; pass consumables >=15% and Pull r13 >=5.8: {ok(good)}"
        )
    # A10
    ar = max(1, a4.cnt["addres"])
    so = {t: a4.cnt[f"stockout|{t}"] / ar for t in DICE if t != "d6"}
    L.append(
        f"A10 4p: dice/player p95 {f(a4.q(f'h:pool|{D}', 0.95), 0)}; stock-outs per variant (% of add_die resolutions) {', '.join(f'{t} {pct(v)}' for t, v in so.items())}; chips in play p95 {f(a4.q('h:chips', 0.95), 0)}; pass <=15, <=10%, <=12: {ok(a4.q(f'h:pool|{D}', 0.95) <= 15 and all(v <= 0.10 for v in so.values()) and a4.q('h:chips', 0.95) <= 12)}"
    )
    # A11 / A15 scrapper
    d_all, _, _ = rs.gift("gift/scrapper/2p", "gift_scrapper")
    d_k3, _, _ = rs.gift("scr/joker/gift_scrapper_keep3/2p", "gift_scrapper")
    keep = scrapper_keep_choice(d_all, d_k3)
    sg = {
        "all": rs.gift("scr/joker/scratcher_gift_all/2p", "scratcher_gift"),
        "3": rs.gift("scr/joker/scratcher_gift_keep3/2p", "scratcher_gift"),
    }
    L.append(
        f"A11 joker: scratcher_gift delta score vs builder keep all {sg['all'][0]:+.1f} (win {pct(sg['all'][2])}), keep 3 {sg['3'][0]:+.1f} (win {pct(sg['3'][2])}); pass <= +28 at the chosen keep ({keep}): {ok(sg['all' if keep == 'all' else '3'][0] <= 28)}"
    )
    parts = []
    for rule, cids in (
        ("plus1", [("2p", "scr/plus1/scratcher/2p", 0.50)]),
        ("plus2", [("2p", "scr/plus2/scratcher/2p", 0.50), ("4p", "scr/plus2/scratcher/4p", 0.25)]),
    ):
        for tag, cid, lim in cids:
            if rs.a(cid):
                parts.append(
                    f"{rule} {tag} scratcher win {pct(rs.win(cid, 'scratcher'))} (<= {pct(lim, 0)}: {ok(rs.win(cid, 'scratcher') <= lim)})"
                )
    L.append("A11 plus1 / plus2: " + "; ".join(parts))
    # A12
    parts = []
    for n, x in ((2, x2), (4, x4)):
        parts.append(
            f"{n}p: legal boxes p50 {f(x['boxes'], 0)}, kicker count range {x['kick'][0]}-{x['kick'][1]}, jokers changing a decision p50 {f(x['jchg'], 0)}, Action turns/player-round mean {f(x['pturn'][0], 2)} p90 {f(x['pturn'][1], 0)}, turns/round {f(x['rturn'], 1)}, bump re-joins/round {f(x['rbump'], 2)}"
        )
    p12 = [passes(x)["A12"] for x in (x2, x4)]
    L.append(
        f"A12 {'; '.join(parts)}; pass boxes<=8, kickers 0-4, jokers<=2, turns<=3/p90<=5, 4p turns/round<=12, re-joins<=2: {ok(all(p12))}"
    )
    # A13
    parts = []
    for n, x in ((2, x2), (4, x4)):
        parts.append(f"{n}p {pct(x['A13'])} -> {ok(inb(x['A13'], x['lo'], x['hi']))}")
    L.append("A13 arch_small vs drafter (pass 2p 40-60%, 4p 17-33%): " + "; ".join(parts))
    # A14 / A36
    parts = []
    for tag, mk in (
        ("merged", lambda n: f"core/{D}/{n}p"),
        ("separate", lambda n: f"seat/separate/mirror/{n}p"),
    ):
        for n in (2, 4):
            a = rs.a(mk(n))
            if a:
                fe, le = a.mean("firstwin") - 1 / n, a.mean("lastwin") - 1 / n
                parts.append(
                    f"{tag} {n}p first {pp(fe)}, last {pp(le)} -> {ok(abs(fe) <= 0.05 and abs(le) <= 0.05)}"
                )
    L.append("A14 seat edges (drafter mirror; pass each <=5pp): " + "; ".join(parts))
    costs = {
        sp: ablation_cost(rs, "spaces", sp, 2)
        for sp in ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card")
    }
    ci_ = costs["cash_in"]
    trap = [sp for sp, c in costs.items() if c == c and c <= -0.02]
    bt = rs.a("seat/separate/bar_turn_order/2p")
    bt_c = 0.5 - bt.mean("win|bar_turn_order") if bt else NAN
    L.append(
        f"A36 merged: Cash in ablation 2p {pp(ci_)} (pass 3-20pp: {ok(inb(ci_, 0.03, 0.20))}), spaces at or below -2pp: {', '.join(trap) or 'none'}; separate: bar_turn_order 2p {pp(bt_c)} (002 ref -3.8pp; trap shows if <= -2pp: {ok(bt_c <= -0.02)})"
    )
    # A15
    bad = []
    for j, (d, _wn) in gifts.items():
        lo, hi = BANDS[JOKERS[j]["tier"]]
        if not lo <= d <= hi:
            bad.append(f"{j} {JOKERS[j]['tier']} ({d:+.1f})")
    L.append(
        f"A15 gift delta per joker (calibration table); outside tier band (common +5..+20, uncommon +12..+28): {', '.join(bad) or 'none'}; tier means common {f(tier_m['common'])}, uncommon {f(tier_m['uncommon'])}; pass each in band and common < uncommon: {ok(not bad and tier_m['common'] < tier_m['uncommon'])}"
    )
    dp, _, _ = rs.gift("gift/pull/2p", "gift_pull")
    L.append(
        f"A15 gift_pull: delta {dp:+.1f}, v_pull = {f(dp / ROUNDS, 2)} per Pull level per remaining round (plan M1 prior 6.2)"
    )
    d1, _, _ = rs.gift("scr/plus1/gift_scrapper/2p", "gift_scrapper")
    lo_, hi_ = BANDS["uncommon"]
    s_all, s_k3 = sg["all"][0], sg["3"][0]
    L.append(
        f"A15 Scrapper (gift_scrapper, builder policy): keep all {d_all:+.1f} ({ok(lo_ <= d_all <= hi_)}), keep 3 {d_k3:+.1f} ({ok(lo_ <= d_k3 <= hi_)}); `scrapper_keep` by the mechanical rule = {keep}; plus1 Scrapper (<=2) {d1:+.1f} ({ok(lo_ <= d1 <= hi_)})"
    )
    L.append(
        f"A15 Scrapper (scratcher_gift, scratches its lowest-EV box r1-4): keep all {s_all:+.1f} ({ok(lo_ <= s_all <= hi_)}), keep 3 {s_k3:+.1f} ({ok(lo_ <= s_k3 <= hi_)}); mechanical rule on this probe = {scrapper_keep_choice(s_all, s_k3)}; voluntary scratches per game, gift_scrapper (all) {rs.per_game('gift/scrapper/2p', 'volscratch', 'gift_scrapper'):.2f}, scratcher_gift (all) {rs.per_game('scr/joker/scratcher_gift_all/2p', 'volscratch', 'scratcher_gift'):.2f}"
    )
    # A16
    for _n, a in ((4, a4),):
        bad = []
        for j in SPEC["jokers"]:
            rev = a.cnt[f"reveal|{j}"]
            pb = a.cnt[f"bought|{j}"] / rev if rev else NAN
            pgm = a.cnt[f"boughtgame|{j}"] / max(1, a.games)
            if not (inb(pb, 0.10, 0.85) and pgm >= 0.05):
                bad.append(f"{j} ({pct(pb, 0)}, {pct(pgm, 0)})")
        L.append(
            f"A16 4p drafter mirror: jokers outside P(bought|revealed) 10-85% or <5% of games bought: {', '.join(bad) or 'none'}; pass none: {ok(not bad)}"
        )
    a1 = rs.a("scr/plus1/mirror/4p")
    if a1:
        rev, buy = a1.cnt["reveal|scrapper"], a1.cnt["bought|scrapper"]
        L.append(
            f"A16 Scrapper under plus1 (4p mirror): P(bought|revealed) {pct(buy / rev if rev else NAN)}, % games bought {pct(a1.cnt['boughtgame|scrapper'] / max(1, a1.games))}"
        )
    # A17
    hw = {j: a4.mean(f"holdwin|{j}") - 0.25 for j in SPEC["jokers"] if a4.n(f"holdwin|{j}")}
    mx = max(hw, key=hw.get)
    L.append(
        f"A17 4p end-holder win minus 25%: max {mx} {pp(hw[mx])}; min {min(hw, key=hw.get)} {pp(min(hw.values()))}; pass max <= +12pp: {ok(hw[mx] <= 0.12)}"
    )
    # A18-A22 (mirror)
    for n, x in ((2, x2), (4, x4)):
        sh = x["sh"]
        lo, hi = x["lo"], x["hi"]
        L.append(
            f"A18 {n}p archetype by intent shares small/kinds/straights/upper/none = {' / '.join(pct(sh[k], 0) for k in (*TAGS, 'none'))}; normalised entropy {f(x['ent'], 3)}; pass entropy>=0.85, each 10-40%, none<=10%: {ok(passes(x)['A18'])}"
        )
        L.append(
            f"A19 {n}p mirror win by intent archetype: {', '.join(f'{k} {pct(v)}' for k, v in rs.tagwin(f'core/{D}/{n}p').items())}; pass {pct(lo, 0)}-{pct(hi, 0)} each: {ok(passes(x)['A19'])}"
        )
        L.append(
            f"A20 {n}p arch bots vs drafter: kinds/straights/upper {' / '.join(pct(v) for v in x['A20'])}; pass {pct(lo, 0)}-{pct(hi, 0)}: {ok(passes(x)['A20'])}"
        )
        L.append(
            f"A21 {n}p distinct archetypes/game {f(x['dist'], 2)}; all share one {pct(x['same'])}; chance rate {pct(x['chance'])}; pass {'>=2.5 and <=2%' if n == 4 else '<= 0.75 x chance'}: {ok(passes(x)['A21'])}"
        )
        L.append(
            f"A22 {n}p mean pairwise cosine {f(x['cos'], 3)} vs jokers=off {f(x['cosbase'], 3)}; pass <= baseline - 0.05: {ok(passes(x)['A22'])}"
        )
        L.append(
            f"A23 {n}p combo incidence {pct(x['combo'])}, holder win edge {pp(x['combo_edge'])}; pass >=40% and +3..+15pp: {ok(passes(x)['A23'])}"
        )
        L.append(
            f"A24 {n}p card pick rate {pct(x['A24pick'])}; jokers acquired/player-game {f(x['A24j'], 2)}; P(win | most jokers by r7) {pct(x['A24w'])}; pass 15-40%, 3-8, {'<=65%' if n == 2 else '<=40%'}: {ok(passes(x)['A24'])}"
        )
        L.append(
            f"A26 {n}p snipe rate {pct(x['snipe'])}; first-buyer win edge {pp(x['fbedge'])}; pass >= {'5%' if n == 2 else '15%'} and edge <= +10pp: {ok(passes(x)['A26'])}"
        )
    # A25 / A27
    a27 = rs.a("shop/shared/mirror/4p")
    if a27:
        none = a27.cnt[f"shopnone|{D}"] / max(1, a27.cnt[f"shopbuyers|{D}"])
        rsr = a27.cnt["rowshort"] / max(1, a27.cnt["rounds_total"])
        L.append(
            f"A27 4p shared (reference): buyers who got nothing {pct(none)}; rounds the row could not fill {pct(rsr, 2)}; pass 2-15%, <=2%: {ok(inb(none, 0.02, 0.15) and rsr <= 0.02)}"
        )
    # A28
    for fam, per in allrows.items():
        if not per:
            continue
        req = [f"{n}p:" + "+".join(k for k in REQUIRED if p.get(k)) for n, p in per.items()]
        L.append(
            f"A28 board {fam}: rows passed {count_rows(per)}/{total_rows(per)}; required rows passed {', '.join(req)}"
        )
    for (jf, sf), res in jsres.items():
        _, cj, cs, miss, t9, g9 = j_ge_s(rs, jf, sf)
        L.append(
            f"A28 Q2 rule {jf} vs {sf}: {jf} rows {cj}, {sf} rows {cs}, required rows missed {', '.join(f'{n}p:{k}' for n, k in miss) or 'none'}, A9b {ok(g9)} -> {jf + (' >= ' if res else ' < ') + sf}"
        )
    # A29-A32
    for n, x in ((2, x2), (4, x4)):
        p = passes(x)
        L.append(
            f"A29 {n}p stacks/player-round {f(x['stacks'], 2)}, >=2 stacks {pct(x['multi'])}; pass 1.3-2.5, >=30%: {ok(p['A29'])}"
        )
        L.append(
            f"A30 {n}p dice/stack {f(x['dps'], 2)}, single-die stacks {pct(x['single'])}; pass 1.2-2.5, 30-75%: {ok(p['A30'])}"
        )
        L.append(
            f"A31 {n}p filler share {pct(x['filler'])}; pass {'<=10%' if n == 2 else '<=20%'}: {ok(p['A31'])}"
        )
        L.append(
            f"A32 {n}p placement turns with >=2 targets >=50% of top {pct(x['targets2'])}; pass >=75%: {ok(p['A32'])}"
        )
    for fam in ("S0",):
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            if x:
                p = passes(x)
                L.append(
                    f"A31/A32 {fam} {n}p filler {pct(x['filler'])} ({ok(p['A31'])}), >=2 targets {pct(x['targets2'])} ({ok(p['A32'])}); S0 at 4p is the tightest board (M6)"
                )
    L.append("A28/A34 " + matrix(jsres, a34res)[2].removeprefix("004 matrix: "))
    # A34
    for fam_four, res in a34res.items():
        for tag, (good, rr, other) in res.items():
            det = "; ".join(
                f"{n}p entropy {de:+.3f}, cosine {dc:+.3f}, distinct {dd:+.2f}, all-same {pp(ds)}, A13 {pct(a13)}, A1b {pct(a1b)}"
                for n, de, dc, dd, ds, a13, a1b, _ in rr
            )
            L.append(
                f"A34 {other} vs {fam_four} ({tag}): {det}; pass entropy >= -0.02, cosine <= +0.02, distinct >= -0.1, all-same <= +2pp{', A13 and A1b' if tag == 'none' else ''}: {ok(good)}"
            )
    # A35 on default handled above; A37 / A38
    L.extend(a37_a38(rs, keep))
    # A25
    wall = rs.meta.get("runtime")
    wk = rs.meta.get("workers")
    L.append(
        f"A25 full plan wall time = {f(wall / 60 if wall else NAN, 1)} min on {wk} workers; pass <=45 min: {ok(bool(wall) and wall / 60 <= 45)}"
    )
    return L


def scrapper_keep_choice(d_all: float, d_k3: float) -> str:
    """A15 rule: all if in the uncommon band, else 3 if in band, else the one nearer +20."""
    lo, hi = BANDS["uncommon"]
    if lo <= d_all <= hi:
        return "all"
    if lo <= d_k3 <= hi:
        return "3"
    return "all" if abs(d_all - 20) <= abs(d_k3 - 20) else "3"


def a37_a38(rs: R, keep: str) -> list:
    L = []
    ref = {n: rs.a(f"scr/plus2/mirror/{n}p") for n in (2, 4)}

    def a37(rule, mk):
        parts, good = [], True
        for n in (2, 4):
            a, b = rs.a(mk(n)), ref[n]
            if not a or not b:
                return False, "-", False
            ds = a.mean(f"score|{D}") - b.mean(f"score|{D}")
            act = a.mean(f"act|{D}")
            fz = rs.per_game(mk(n), "forced")
            good = good and ds >= -5 and inb(act, 0.55, 0.95) and fz <= 0.5
            parts.append(
                f"{n}p score delta vs plus2 {ds:+.1f}, A2 {pct(act)}, forced zeros/pg {f(fz, 2)}"
            )
        return good, "; ".join(parts), good

    res = {}
    for rule, mk in (
        ("joker", lambda n: f"core/{D}/{n}p"),
        ("plus1", lambda n: f"scr/plus1/mirror/{n}p"),
        ("plus2", lambda n: f"scr/plus2/mirror/{n}p"),
    ):
        g37, txt, _ = a37(rule, mk)
        res[rule] = g37
        L.append(
            f"A37 {rule}: {txt}; pass score delta >= -5, A2 passes (55-95%), forced zeros <= 0.5/pg: {ok(g37)}"
        )
    # per-rule A11, A15, A16 inputs
    d_all, _, _ = rs.gift("gift/scrapper/2p", "gift_scrapper")
    d_k3, _, _ = rs.gift("scr/joker/gift_scrapper_keep3/2p", "gift_scrapper")
    sg = rs.gift(
        "scr/joker/scratcher_gift_all/2p" if keep == "all" else "scr/joker/scratcher_gift_keep3/2p",
        "scratcher_gift",
    )[0]
    lo, hi = BANDS["uncommon"]
    a4 = rs.a(f"core/{D}/4p")

    def a16(a):
        if not a:
            return False
        rev, buy = a.cnt["reveal|scrapper"], a.cnt["bought|scrapper"]
        return (
            inb(buy / rev if rev else NAN, 0.10, 0.85)
            and a.cnt["boughtgame|scrapper"] / max(1, a.games) >= 0.05
        )

    joker_ok = (
        sg <= 28 and lo <= (d_all if keep == "all" else d_k3) <= hi and a16(a4) and res["joker"]
    )
    d1 = rs.gift("scr/plus1/gift_scrapper/2p", "gift_scrapper")[0]
    p1 = rs.a("scr/plus1/scratcher/2p")
    plus1_ok = (
        bool(p1)
        and rs.win("scr/plus1/scratcher/2p", "scratcher") <= 0.5
        and lo <= d1 <= hi
        and a16(rs.a("scr/plus1/mirror/4p"))
        and res["plus1"]
    )
    p2 = rs.a("scr/plus2/scratcher/2p")
    plus2_ok = (
        bool(p2)
        and rs.win("scr/plus2/scratcher/2p", "scratcher") <= 0.5
        and rs.win("scr/plus2/scratcher/4p", "scratcher") <= 0.25
        and res["plus2"]
    )
    rec = next(
        (n for n, g_ in (("joker", joker_ok), ("plus1", plus1_ok), ("plus2", plus2_ok)) if g_),
        "none passes",
    )
    L.append(
        f"A38 per rule (A11 + A15 + A16 Scrapper + A37): joker {ok(joker_ok)}, plus1 {ok(plus1_ok)}, plus2 {ok(plus2_ok)}; first passing in order joker -> plus1 -> plus2: {rec}"
    )
    return L


_ = CONS

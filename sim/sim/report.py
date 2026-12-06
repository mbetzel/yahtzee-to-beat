"""Render sim/reports/004.md from aggregated results. Numbers only; no interpretation."""

from __future__ import annotations

import math

from engine.bots.scripted import PRIOR003
from engine.game import CATS, DICE, JOKERS, ROUNDS, SPEC
from sim import plan as pl
from sim.orchestrate import calibrate  # noqa: F401  (re-exported)

NAN = float("nan")
TAGS = ("small", "kinds", "straights", "upper")
SPACES = [*SPEC["spaces"], "card"]
D = "drafter"
REQUIRED = ("A13", "A18", "A19", "A21", "A31")
BANDS = {"common": (5, 20), "uncommon": (12, 28)}
# plan 003 gift deltas (sim/reports/003.md) for the calibration table
D003 = {
    "second_wind": 10.1, "wild_ones": 1.3, "topsy": 9.5, "tinker": 13.2, "deep_pockets": 30.3,
    "small_fry": 22.0, "ladder": 24.1, "even_steven": 10.1, "odd_job": 20.3, "pocket_money": 25.5,
    "couples": 15.2, "low_ball": 5.0, "kinfolk": 21.0, "big_family": 9.7, "twin_triples": 4.4,
    "straight_shooter": 20.4, "huge_straight": 5.4, "long_run": 16.3, "scrapper": 0.8,
}  # fmt: skip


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
        return a.cnt[f"cardbump|{bot}"] / max(1, a.cnt[f"pick|{bot}|card"])

    def gift(self, cid, bot):
        """(delta score vs builder, approx CI, win) of a gift probe config."""
        a = self.a(cid)
        if not a:
            return NAN, NAN, NAN
        d = a.mean(f"score|{bot}") - a.mean("score|builder")
        return d, a.ci(f"score|{bot}") * 2**0.5, a.mean(f"win|{bot}")

    def buy(self, cid, j):
        """(reveals, buys, P(bought|revealed), % games bought, end-holder win, holders)."""
        a = self.a(cid)
        if not a:
            return 0, 0, NAN, NAN, NAN, 0
        rev, buy = a.cnt[f"reveal|{j}"], a.cnt[f"bought|{j}"]
        return (rev, buy, buy / rev if rev else NAN, a.cnt[f"boughtgame|{j}"] / max(1, a.games),
                a.mean(f"holdwin|{j}"), a.n(f"holdwin|{j}"))  # fmt: skip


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
        return {"mirror": f"core/{D}/{n}p", **{a: f"arch/{a}/{n}p" for a in pl.ARCHS}}
    if fam == "R4":  # shop_row_4p 4 (4p only)
        return {"mirror": f"row/r4/mirror/{n}p", **{a: f"row/r4/{a}/{n}p" for a in pl.ARCHS}}
    return {"mirror": f"score/{fam}/mirror/{n}p", **{a: f"score/{fam}/{a}/{n}p" for a in pl.ARCHS}}


def fam_opts(fam: str) -> dict:
    if fam == "R4":
        return {"shop_row_4p": 4}
    return pl.BOARDS.get(fam, {})


def fam_spaces(fam: str) -> list:
    o = fam_opts(fam)
    sp = ["cash_in", "face_chip", "card"] if o.get("board") == "jokers_only" else [
        "cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card"
    ]  # fmt: skip
    if o.get("dice_set") == "none":
        sp = [x for x in sp if x not in ("add_die", "remove_die")]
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
    out["A24pick"] = rs.pick(ids["mirror"], D, "card")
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
    """(passes, text) pool-building alive in a jokers_only family (consumables >=15%, Pull r13 >=5.8)."""
    parts, good = [], True
    for n in (2, 4):
        x = fam_metrics(rs, fam, n)
        if not x:
            return False, "-"
        good = good and x["cons"] >= 0.15 and x["pull13"] >= 5.8
        parts.append(f"{n}p consumables/card buys {pct(x['cons'])}, Pull r13 {f(x['pull13'], 2)}")
    return good, "; ".join(parts)


def ablation_cost(rs: R, sp: str, n: int) -> float:
    a = rs.a(f"abl/spaces/bar_{sp}/{n}p")
    return 1 / n - a.mean(f"win|bar_{sp}") if a else NAN


MAJOR = ("card", "upgrade_pull", "cash_in")
MINOR = ("face_chip", "add_die", "remove_die")


def a3_ablation(rs: R, n: int) -> tuple:
    """(passes, per-space cost strings): major 3-20pp (Upgrade Pull > 20pp accepted), minor >=2pp, none <= -2pp."""
    good, parts = True, []
    for sp in (*MAJOR, *MINOR):
        c = ablation_cost(rs, sp, n)
        if c != c:
            continue
        lo = 0.03 if sp in MAJOR else 0.02
        hi = 1.0 if sp in ("upgrade_pull", *MINOR) else 0.20
        good = good and lo <= c <= hi and c > -0.02
        parts.append(f"{sp} {c * 100:+.1f}pp")
    return good, parts


# ------------------------------------------------------------------ pull (A4 / A35)
def pull_checks(rs: R, mir: dict, rush: dict) -> dict:
    out: dict = {}
    for n in (2, 4):
        if not rs.a(mir[n]) or not rs.a(rush[n]):
            return {}
        a = rs.a(mir[n])
        out[n] = {
            "mir": mir[n],
            "rush": rush[n],
            "pick": rs.pick(mir[n], D, "upgrade_pull"),
            "rushwin": rs.win(rush[n], "rush_pull"),
            "first": rs.first_share(mir[n], "pull"),
            "max": a.mean(f"pullmax|{D}"),
        }
    out["A4"] = all(
        inb(out[n]["pick"], 0.05, 0.20)
        and inb(out[n]["rushwin"], *((0.45, 0.55) if n == 2 else (0.20, 0.30)))
        for n in (2, 4)
    )
    out["A35"] = all(out[n]["first"] <= 0.50 and out[n]["max"] <= 0.60 for n in (2, 4))
    return out


PULL14 = ({2: f"core/{D}/2p", 4: f"core/{D}/4p"}, {2: "pull/rush/14/2p", 4: "pull/rush/14/4p"})
PULL16 = ({2: "cont/mirror/16/2p", 4: "cont/mirror/16/4p"}, {2: "cont/rush/16/2p", 4: "cont/rush/16/4p"})


# ------------------------------------------------------------------ A34 / A28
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


def a34(rs: R) -> dict:
    """Plan 004 A34 on the new drafter: S0 vs S and S2 vs S."""
    out: dict = {}
    rows_s = count_rows(fam_rows(rs, "S"))
    for alt, slack in (("S0", 2), ("S2", 1)):
        rows, good = [], True
        for n in (2, 4):
            x4, xa = fam_metrics(rs, "S", n), fam_metrics(rs, alt, n)
            if not x4 or not xa:
                good = False
                continue
            de = xa["ent"] - x4["ent"]
            dc = (xa["cos"] - xa["cosbase"]) - (x4["cos"] - x4["cosbase"])
            ds = xa["same"] - x4["same"]
            dd = xa["dist"] - x4["dist"]
            da13 = abs(xa["A13"] - x4["A13"])
            c = (
                de >= -0.02
                and dc <= 0.02
                and ds <= 0.02
                and (n == 2 or dd >= -0.1)
                and da13 <= 0.05
                and inb(xa["A1b"], 0.30, 0.55)
            )
            good = good and c
            rows.append((n, de, dc, dd, ds, da13, xa["A1b"], c))
        rows_a = count_rows(fam_rows(rs, alt))
        rows_ok = rows_a >= rows_s - slack
        out[alt] = {"checks": good, "rows": rows, "rows_alt": rows_a, "rows_S": rows_s,
                    "rows_ok": rows_ok, "pass": good and rows_ok}  # fmt: skip
    decision = "cut" if out["S0"]["pass"] else ("two" if out["S2"]["pass"] else "keep four")
    out["decision"] = decision
    return out


def j_ge_s(rs: R) -> tuple:
    pj, ps = fam_rows(rs, "J"), fam_rows(rs, "S")
    cj, cs = count_rows(pj), count_rows(ps)
    req_s = {(n, k) for n, p in ps.items() for k in REQUIRED if p.get(k)}
    req_j = {(n, k) for n, p in pj.items() for k in REQUIRED if p.get(k)}
    good9, t9 = a9b(rs, "J")
    res = cj >= cs and req_s <= req_j and good9
    return res, cj, cs, sorted(req_s - req_j), t9, good9


def tier_means(gifts: dict) -> dict:
    out = {}
    for t in ("common", "uncommon"):
        ds = [d for j, (d, _) in gifts.items() if JOKERS[j]["tier"] == t]
        out[t] = sum(ds) / len(ds) if ds else NAN
    return out


def scrapper_deltas(rs: R) -> dict:
    """A11: Scrapper delta = max(gift_scrapper EV policy, scratcher_gift) at each keep."""
    g3 = rs.gift("gift/scrapper/2p", "gift_scrapper")[0]
    g2 = rs.gift("gift/scrapper_k2/2p", "gift_scrapper")[0]
    s3 = rs.gift("scr/scratcher_k3/2p", "scratcher_gift")[0]
    s2 = rs.gift("scr/scratcher_k2/2p", "scratcher_gift")[0]

    def mx(a, b):
        v = [x for x in (a, b) if x == x]
        return max(v) if v else NAN

    return {"g3": g3, "g2": g2, "s3": s3, "s2": s2, "d3": mx(g3, s3), "d2": mx(g2, s2)}


def scrapper_keep_rule(d3: float, d2: float) -> int:
    lo, hi = BANDS["uncommon"]
    if inb(d3, lo, hi):
        return 3
    if inb(d2, lo, hi):
        return 2
    return 3 if abs(d3 - 20) <= abs(d2 - 20) else 2


def dp_rows(rs: R) -> list:
    """A44 rows in default order 3, 2, 4: (d, gift cid, 4p cid, delta, ci, win, buy, pass)."""
    out = []
    for d, gc, mc in ((3, "gift/deep_pockets/2p", f"core/{D}/4p"),
                      (2, "gift/deep_pockets_d2/2p", "dp/d2/mirror/4p"),
                      (4, "gift/deep_pockets_d4/2p", "dp/d4/mirror/4p")):  # fmt: skip
        dl, ci, wn = rs.gift(gc, "gift_deep_pockets")
        b = rs.buy(mc, "deep_pockets")
        good = inb(dl, 12, 28) and b[2] == b[2] and b[2] <= 0.85
        out.append((d, gc, mc, dl, ci, wn, b, good))
    return out


# ------------------------------------------------------------------ rendering
def render(rs: R) -> str:
    M = rs.meta
    dec = rs.dec
    r = rs.r
    out: list = []
    w = out.append
    w(f"# Sim report {M['plan']} (rules v{M['rules']})")
    w("")
    core = dec.get("core", {})
    tp = dec.get("tp")
    bud = dec.get("budget", {})
    total = sum(c["games"] for c, _ in r.values())
    runtime = dec.get("runtime", 0.0)
    w("## Config")
    tbl(
        w,
        ["item", "value"],
        [
            ["rules version", M["rules"]],
            ["seed", f"{M['seed']} (step offset 10000019 x step; config offset 1000003 x index; game seed = offset + game index)"],
            ["games scale vs plan", dec.get("scale", 1.0)],
            ["configs / games", f"{len(r)} / {total}"],
            ["seat assignment", "bot list rotated by game index (seats swapped); turn order random at start"],
            ["heavy stats", "option counts and max-box check on every 4th game"],
            ["new core (chosen)", f"k {core.get('k')}, u {core.get('u')}, c {core.get('c')}, ADD_V {core.get('add_v')} (A40 {ok(dec.get('a40'))})"],
            ["joker values", "stages 0a-0c and 0d probes: plan 003 calibrated V (control rung = drafter003); stage 1: recalibrated V (0d), v_pull " + f(dec.get("priors", {}).get("pull"), 2)],
            ["runtime", f"{runtime:.0f}s ({runtime / 60:.1f} min) on {M['workers']} workers"],
            ["throughput", f"{tp:.1f} games/s/core (4p drafter mirror, single process, 003-core bots)" if tp else "-"],
            ["budget rule", f"stage 0 {bud.get('stage0_s', 0):.0f}s; projected total {bud.get('projected_s', 0):.0f}s vs {orc_budget()}s; stage-1 scale {bud.get('scale1', 1.0):.2f}"],
            ["contingency (`pull_min_bid` 16)", "run" if dec.get("contingency") else "not triggered (A4 / A35 pass at 14)"],
        ],
    )  # fmt: skip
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
        ["block", "configs", "games total", "games each", "worker-s", "wall-s (worker-s / workers)"],
        [[b, nc, ng, "/".join(map(str, sorted(gs))), f(ms / 1000, 0), f(ms / 1000 / wk, 0)]
         for b, (nc, ng, gs, ms) in blocks.items()],
    )  # fmt: skip
    tbl(
        w,
        ["step", "wall-s"],
        [[k, f(v, 0)] for k, v in dec.get("time", {}).items()],
    )
    w(
        "Bots: drafter = main mirror bot (new core + combos, denial, archetype lock); builder = new core, "
        "no combos / archetype; drafter003 / arch_small003 / arch_upper003 = frozen 003 bots (k 1, u 0, c 16, "
        "ADD_V 9, 003 V). arch_* (new) = new core + joker / die preferences only."
    )
    w("")

    # ---------------- stage 0
    w("## Stage 0a: bot ladder (rung vs drafter003, 2p x3000)")
    rows = []
    for rg in pl.RUNGS:
        nm = pl.rung_name(rg)
        cid = f"lad/{nm}/2p"
        a = rs.a(cid)
        if not a:
            continue
        rows.append(
            [nm, rg[0], rg[1], rg[2], pct(a.mean(f"win|{nm}")), "+-" + pct(a.ci(f"win|{nm}")),
             f(a.mean(f"score|{nm}")), f(a.mean(f"score|{pl.D3}")), pct(a.mean(f"notmax|{nm}")),
             pct(a.mean(f"upperbonus|{nm}")), pct(rs.pick(cid, nm, "add_die")),
             "top 4" if rg in dec.get("top", []) else ""]
        )  # fmt: skip
    tbl(
        w,
        ["rung", "k", "u", "c", "win", "CI", "score", "drafter003 score", "A2 box != max",
         "upper bonus rate", "Add die pick", "0b"],
        rows,
    )  # fmt: skip
    w("## Stage 0b: confirm (top 4 vs drafter003; 2p x5000, 1 vs 3 4p x2000)")
    rows = []
    for rg, w2, w4 in dec.get("confirm", []):
        nm = pl.rung_name(rg)
        rows.append(
            [nm, pct(w2), "+-" + pct(rs.ci(f"conf/{nm}/2p", nm)), pct(w4), "+-" + pct(rs.ci(f"conf/{nm}/4p", nm)),
             f(rs.score(f"conf/{nm}/2p", nm)), pl.n_changed(rg), "chosen" if rg == dec.get("pick") else ""]
        )  # fmt: skip
    tbl(w, ["rung", "2p win", "CI", "4p win (fair 25%)", "CI", "2p score", "non-003 weights", ""], rows)
    pick = dec.get("pick")
    w(
        f"Chosen rung: {pl.rung_name(pick) if pick else 'none (no top-4 rung reached 26% at 4p)'}; "
        f"core used: k {core.get('k')}, u {core.get('u')}, c {core.get('c')}."
    )
    w("")
    w("## Stage 0c: Add die value ADD_V (addv{x} vs new drafter with ADD_V 9)")
    tbl(
        w,
        ["ADD_V", "2p win", "CI", "4p win (fair 25%)", "CI", "2p Add die pick", "4p Add die pick"],
        [[v, pct(w2), "+-" + pct(rs.ci(f"addv/{v}/2p", f"addv{v}")), pct(w4),
          "+-" + pct(rs.ci(f"addv/{v}/4p", f"addv{v}")), pct(rs.pick(f"addv/{v}/2p", f"addv{v}", "add_die")),
          pct(rs.pick(f"addv/{v}/4p", f"addv{v}", "add_die"))]
         for v, w2, w4 in dec.get("addv_rows", [])],
    )  # fmt: skip
    w(f"Adopted ADD_V: {core.get('add_v')} (rule: best 2p win if >= 51.5%, else 9).")
    w("")

    # ---------------- calibration
    w("## Joker calibration (gift probe: builder holding j from setup vs plain builder, 2p; new core)")
    rows, gifts = [], {}
    for j, jd in JOKERS.items():
        d, ci, wn = rs.gift(f"gift/{j}/2p", f"gift_{j}")
        if d != d:
            continue
        gifts[j] = (d, wn)
        lo, hi = BANDS[jd["tier"]]
        rows.append(
            [j, jd["tier"], jd["tag"], jd["cost"], f(D003.get(j)), f"{d:+.1f}", f(ci, 1), pct(wn),
             f"{lo:+d}..{hi:+d}", ok(lo <= d <= hi), f(dec.get("priors", {}).get(j), 1), f(PRIOR003.get(j), 1)]
        )  # fmt: skip
    tbl(
        w,
        ["joker", "tier", "tag", "cost", "003 delta", "004 gift delta", "+-CI(approx)", "gift win",
         "tier band", "in band", "calibrated V", "003 V"],
        rows,
    )  # fmt: skip
    tm = tier_means(gifts)
    for t in ("common", "uncommon"):
        n_ = sum(1 for j in gifts if JOKERS[j]["tier"] == t)
        w(f"- tier {t}: n={n_}, mean delta = {f(tm[t])} (003: {'11.2' if t == 'common' else '16.9'})")
    d, ci, wn = rs.gift("gift/pull/2p", "gift_pull")
    w(f"- gift_pull (Pull 6 at setup): delta {d:+.1f} +-{f(ci)} win {pct(wn)}; v_pull = delta / {ROUNDS} = {f(d / ROUNDS, 2)} (003: 5.61)")
    w("")
    w("Deep Pockets / Scrapper / combo probes (builder vs builder, 2p)")
    rows = []
    for tag, cid, bot in (
        ("deep_pockets discount 3 (default)", "gift/deep_pockets/2p", "gift_deep_pockets"),
        ("deep_pockets discount 2", "gift/deep_pockets_d2/2p", "gift_deep_pockets"),
        ("deep_pockets discount 4", "gift/deep_pockets_d4/2p", "gift_deep_pockets"),
        ("gift_scrapper keep 3 (builder policy)", "gift/scrapper/2p", "gift_scrapper"),
        ("gift_scrapper keep 2", "gift/scrapper_k2/2p", "gift_scrapper"),
        ("scratcher_gift keep 3 (scratches r1-4)", "scr/scratcher_k3/2p", "scratcher_gift"),
        ("scratcher_gift keep 2", "scr/scratcher_k2/2p", "scratcher_gift"),
        ("scrapper + deep_pockets", "gift/scrapper_dp/2p", "gift_scrapper_dp"),
        ("wild_ones", "gift/wild_ones/2p", "gift_wild_ones"),
    ):
        dl, ci, wn = rs.gift(cid, bot)
        a = rs.a(cid)
        rows.append(
            [tag, f"{dl:+.1f}", f(ci, 1), pct(wn),
             f(rs.per_game(cid, "volscratch", bot), 2) if a else "-", f(rs.per_game(cid, "forced", bot), 2) if a else "-"]
        )  # fmt: skip
    tbl(w, ["probe", "delta score vs builder", "+-CI", "win", "voluntary scratches/game", "forced zeros/game"], rows)
    sd = scrapper_deltas(rs)
    keep = scrapper_keep_rule(sd["d3"], sd["d2"])
    w(f"- Scrapper delta = max(gift_scrapper, scratcher_gift): keep 3 {f(sd['d3'])}, keep 2 {f(sd['d2'])}; mechanical keep by the A11 rule = {keep}")
    w("")

    # ---------------- core
    w("## Core mirrors (default rules, new core, calibrated values)")
    heads = ["bot", "n", "games", "score mean", "sd", "95% CI", "win by init seat",
             "first-seat edge", "last-seat edge", "action-die rounds", "box>=30", "upper bonus",
             "pool peak mean", "pool p95", "chips peak (all players) p95", "scratch/game",
             "forced zeros/game", "lead changes", "P(leader r7 wins)"]  # fmt: skip
    rows = []
    for n in (1, 2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        wp = " / ".join(pct(x) for x in rs.winpos(cid)) if n > 1 else "-"
        rows.append(
            [D, n, a.games, f(a.mean(f"score|{D}")), f(a.sd(f"score|{D}")),
             "+-" + f(a.ci(f"score|{D}"), 2), wp,
             pp(a.mean("firstwin") - 1 / n) if n > 1 else "-",
             pp(a.mean("lastwin") - 1 / n) if n > 1 else "-",
             pct(a.mean(f"act|{D}")), pct(a.mean(f"box30|{D}")),
             pct(a.mean(f"upperbonus|{D}")), f(a.mean(f"pool|{D}"), 2),
             f(a.q(f"h:pool|{D}", 0.95), 0), f(a.q("h:chips", 0.95), 0),
             f(rs.per_game(cid, "scratch", D), 2), f(rs.per_game(cid, "forced", D), 2),
             f(a.mean("leadchg"), 2), pct(a.mean("lead7win"))]
        )  # fmt: skip
    tbl(w, heads, rows)
    w("Pass 0 (stage 0e, pre-calibration V) vs pass 1 (calibrated): mirror score mean / sd")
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

    # ---------------- placement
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
    w("First acquisition after setup (drafter mirror; log order within the round; share of player-games)")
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

    # ---------------- pull
    w("## Pull price (A4, A35): `pull_min_bid` 14 (default) and 16 (contingency)")
    rows = []
    pc14 = pull_checks(rs, *PULL14)
    pc16 = pull_checks(rs, *PULL16)
    for label, pc in (("14", pc14), ("16", pc16)):
        if not pc:
            continue
        for n in (2, 4):
            mir, ru = pc[n]["mir"], rs.a(pc[n]["rush"])
            a = rs.a(mir)
            rows.append(
                [label, n, pct(pc[n]["pick"]), f(rs.per_game(mir, "pullbuy"), 2), f(a.mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2),
                 pct(pc[n]["max"]), pct(pc[n]["first"]), pct(a.cnt[f"firstround|{D}|pull"] / max(1, a.cnt[f"pg|{D}"])),
                 f(a.mean(f"pullbid|{D}")), pct(a.cnt[f"pullbump|{D}"] / max(1, a.cnt[f"pullplace|{D}"])),
                 f(a.mean(f"score|{D}")), pct(pc[n]["rushwin"]), "+-" + pct(ru.ci("win|rush_pull")),
                 f(ru.mean(f"pulllvl|rush_pull|{ROUNDS - 1}"), 2), pct(ru.mean("pullmax|rush_pull")),
                 ok(pc["A4"]) if n == 4 else "", ok(pc["A35"]) if n == 4 else ""]
            )  # fmt: skip
    tbl(
        w,
        ["pull_min_bid", "n", "drafter Pull pick", "Pull buys/player-game", "drafter Pull r13",
         "drafter at Pull max r13", "first acquisition = Pull", "Pull among first-round acquisitions",
         "mean Pull bid", "Pull stacks bumped", "mirror score", "rush win", "CI", "rush Pull r13",
         "rush at max r13", "A4 (both n)", "A35 (both n)"],
        rows,
    )  # fmt: skip
    w("")

    # ---------------- jokers
    for n in (2, 4):
        cid = f"core/{D}/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        w(f"## Jokers ({n}p drafter mirror)")
        rows = []
        for j in SPEC["jokers"]:
            rev, buy, pb, pgm, hw, nh = rs.buy(cid, j)
            rows.append([j, JOKERS[j]["tier"], JOKERS[j]["tag"], rev, buy, pct(pb), pct(pgm), pct(hw), nh])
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
             "discarded within 1 round of purchase /player-game", "snipe rate", "first-buyer win edge",
             "rows short/round", "rotations/game"],
            [[f(a.cnt[f"acqn|{D}"] / pg, 2), f(a.cnt[f"swap|{D}"] / pg, 2), f(a.cnt[f"denial|{D}"] / pg, 3),
              pct(rs.snipe_rate(cid)), pp(a.mean("firstbuyer") - 1 / n),
              f(a.cnt["rowshort"] / max(1, a.cnt["rounds_total"]), 3), f(a.cnt["rotate"] / max(1, a.games), 2)]],
        )  # fmt: skip
        w(f"Jokers held per player at start of round (mean), {n}p")
        tbl(w, [str(i) for i in range(ROUNDS)], [[f(a.mean(f"held|{D}|{i}"), 2) for i in range(ROUNDS)]])
        for kind, label in (("intent", "by intent (highest-V held joker at end of r7)"), ("arch", "by points")):
            sh = rs.shares(cid, D, kind)
            aw = rs.tagwin(cid, D, "intentwin" if kind == "intent" else "archwin")
            w(f"Archetype {label}")
            tbl(
                w,
                ["archetype", "share", "win rate"],
                [[k, pct(sh[k]), pct(aw[k]) if k in aw else pct(a.mean(f"{kind}win|{D}|none"))]
                 for k in (*TAGS, "none")],
            )  # fmt: skip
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
        w(f"Per-category ({n}p drafter mirror): scored/game, hit rate (pts>0), mean pts per scored box")
        rows = []
        for c in CATS:
            k = a.cnt[f"catn|{D}|{c}"]
            rows.append([c, f(k / pg, 2), pct(a.cnt[f"cathit|{D}|{c}"] / max(1, k)),
                         f(a.cnt[f"catpts|{D}|{c}"] / max(1, k))])  # fmt: skip
        tbl(w, ["category", "scored/game", "hit", "mean pts"], rows)
        w(f"Pull level by round ({n}p drafter mirror, mean at start of round 1..{ROUNDS})")
        tbl(w, [str(i + 1) for i in range(ROUNDS)], [[f(a.mean(f"pulllvl|{D}|{i}"), 2) for i in range(ROUNDS)]])

    w("## Deep Pockets sweep (A44): discount 3 / 2 / 4")
    rows = []
    for d, _gc, mc, dl, ci, wn, b, good in dp_rows(rs):
        rows.append(
            [d, f"{dl:+.1f}", f(ci, 1), pct(wn), b[0], b[1], pct(b[2]), pct(b[3]), pct(b[4]), b[5],
             pct(rs.pick(mc, D, "upgrade_pull")), f(rs.a(mc).mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2) if rs.a(mc) else "-",
             ok(good)]
        )  # fmt: skip
    tbl(
        w,
        ["dp_discount", "gift delta", "+-CI", "gift win", "4p reveals", "4p buys", "P(bought|revealed)",
         "% games bought", "end-holder win", "holders", "drafter Upgrade Pull pick (4p)", "drafter Pull r13 (4p)",
         "A44 (delta +12..+28, buy <=85%)"],
        rows,
    )  # fmt: skip
    w("## Scrapper (A11, A16): `scrapper_keep` 3 (default) / 2")
    rows = []
    for keep_, cid in ((3, f"core/{D}/4p"), (2, "scr/k2/mirror/4p")):
        a = rs.a(cid)
        if not a:
            continue
        rev, buy, pb, pgm, hw, nh = rs.buy(cid, "scrapper")
        rows.append(
            [keep_, f(sd[f"g{keep_}"]), f(sd[f"s{keep_}"]), f(sd[f"d{keep_}"]),
             ok(inb(sd[f"d{keep_}"], 12, 28)), rev, buy, pct(pb), pct(pgm), pct(hw), nh,
             f(rs.per_game(cid, "volscratch"), 2)]
        )  # fmt: skip
    tbl(
        w,
        ["scrapper_keep", "gift_scrapper delta", "scratcher_gift delta", "Scrapper delta (max)",
         "in +12..+28", "4p reveals", "buys", "P(bought|revealed)", "% games bought", "end-holder win",
         "holders", "drafter voluntary scratches/game (4p)"],
        rows,
    )  # fmt: skip
    w("## Wild Ones (A45)")
    dl, ci, wn = rs.gift("gift/wild_ones/2p", "gift_wild_ones")
    rev, buy, pb, pgm, hw, nh = rs.buy(f"core/{D}/4p", "wild_ones")
    tbl(
        w,
        ["gift delta", "+-CI", "gift win", "4p reveals", "buys", "P(bought|revealed)", "% games bought",
         "end-holder win", "003 delta"],
        [[f"{dl:+.1f}", f(ci, 1), pct(wn), rev, buy, pct(pb), pct(pgm), pct(hw), "+1.3"]],
    )  # fmt: skip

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
    w("## Archetype bots vs drafter (default rules; fair = 1/n). 003 definitions = S1 references (A41)")
    rows = []
    for a_ in (*pl.ARCHS, "arch_small003", "arch_upper003"):
        for n in (2, 4):
            cid = f"s1ref/{a_}/{n}p" if a_.endswith("003") else f"arch/{a_}/{n}p"
            a = rs.a(cid)
            if a:
                rows.append(
                    [a_, n, pct(a.mean(f"win|{a_}")), "+-" + pct(a.ci(f"win|{a_}")), pct(1 / n, 0),
                     f(a.mean(f"score|{a_}")), f(a.mean(f"score|{D}")), f(a.mean(f"jcount|{a_}"), 2)]
                )  # fmt: skip
    tbl(
        w,
        ["probe", "n", "win", "CI", "fair", "probe score", "drafter score", "probe jokers at end"],
        rows,
    )  # fmt: skip

    # ---------------- row
    w("## Shop row at 4p (A43): `shop_row_4p` 3 (default) vs 4")
    rows = []
    for tag, fam in (("3", "S"), ("4", "R4")):
        x = fam_metrics(rs, fam, 4)
        if not x:
            continue
        p = passes(x)
        rows.append(
            [tag, pct(x["A24pick"]), f(x["A24j"], 2), pct(x["A24w"]), pct(x["snipe"]), pp(x["fbedge"]),
             pct(x["filler"]), pct(x["A13"]), " / ".join(pct(v) for v in x["A20"]), f(x["score"]),
             ok(p["A24"]), ok(p["A26"]), ok(p["A31"])]
        )  # fmt: skip
    tbl(
        w,
        ["row", "card pick", "jokers/pg", "P(win | most jokers r7)", "snipe", "first-buyer edge", "filler",
         "arch_small win (A13)", "kinds / straights / upper win (A20)", "mirror score", "A24", "A26", "A31"],
        rows,
    )  # fmt: skip

    # ---------------- ablations
    w("## Ablation: drafter barred from a space vs drafter(s) (fair 1/n); cost = fair - win")
    rows = []
    for sp in ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card"):
        row = [sp, "major" if sp in MAJOR else "minor"]
        for n in (2, 4):
            a = rs.a(f"abl/spaces/bar_{sp}/{n}p")
            row += [
                pct(a.mean(f"win|bar_{sp}")) if a else "-",
                pp(ablation_cost(rs, sp, n)) if a else "-",
                "+-" + pct(a.ci(f"win|bar_{sp}")) if a else "-",
            ]
        rows.append(row)
    tbl(w, ["barred space", "class", "2p win", "2p cost", "CI", "4p win", "4p cost", "CI"], rows)

    # ---------------- scorecard
    w("## Scorecard (A28): rows passed per board (pass thresholds as in the plan; mechanical)")
    fams = ["S", "S0", "S2", "J"]
    summary, allrows = [], {}
    for fam in fams:
        per = fam_rows(rs, fam)
        allrows[fam] = per
        if not per:
            continue
        req = sum(1 for n, p in per.items() for k in REQUIRED if p.get(k))
        names = ", ".join(f"{n}p:" + "+".join(k for k, v in p.items() if v) for n, p in per.items())
        summary.append(
            [fam, f"{count_rows(per)}/{total_rows(per)}", f"{req}/{len(per) * len(REQUIRED)}",
             a9b(rs, fam)[1] if fam == "J" else "-", names]
        )  # fmt: skip
    tbl(
        w,
        ["board", "rows passed (2p+4p)", "required rows passed (A13, A18, A19, A21, A31)", "A9b", "passed rows"],
        summary,
    )  # fmt: skip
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
    jres, cj, cs, miss, t9, g9 = j_ge_s(rs)
    w("Q2 rule (J >= S): J (Long Arms x3) passes >= as many rows as S, every required row S passes, and A9b")
    tbl(
        w,
        ["comparison", "J rows", "S rows", "required rows S passes that J misses", "A9b values", "A9b", "result"],
        [["J vs S", cj, cs, ", ".join(f"{n}p:{k}" for n, k in miss) or "none", t9, ok(g9), "J >= S" if jres else "J < S"]],
    )  # fmt: skip
    w("A9b per Long Arms copies (jokers_only drafter mirror)")
    rows = []
    for copies, fam in ((2, "J2"), (3, "J")):
        row = [copies]
        good = True
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            row += [pct(x.get("cons", NAN)), f(x.get("pull13", NAN), 2)]
            good = good and bool(x) and x["cons"] >= 0.15 and x["pull13"] >= 5.8
        rows.append([*row, ok(good)])
    tbl(w, ["long_arms_copies", "2p consumables/card buys", "2p Pull r13", "4p consumables/card buys", "4p Pull r13", "A9b"], rows)
    w("## A34: variant dice re-decided on the new drafter (S0 / S2 vs S)")
    a34r = a34(rs)
    rows = []
    for alt in ("S0", "S2"):
        for n, de, dc, dd, ds, da13, a1b, c in a34r[alt]["rows"]:
            rows.append([f"{alt} vs S", n, f"{de:+.3f}", f"{dc:+.3f}", f"{dd:+.2f}", pp(ds), pp(da13), pct(a1b), ok(c)])
    tbl(
        w,
        ["comparison", "n", "entropy delta (>=-0.02)", "cosine delta vs own jokers=off (<=+0.02)",
         "distinct delta (>=-0.1, 4p)", "all-same delta (<=+2pp)", "|A13 delta| (<=5pp)", "A1b (30-55%)", "all checks"],
        rows,
    )  # fmt: skip
    tbl(
        w,
        ["alt", "checks", "rows alt", "rows S", "rows rule", "pass"],
        [[alt, ok(a34r[alt]["checks"]), a34r[alt]["rows_alt"], a34r[alt]["rows_S"],
          f">= S - {2 if alt == 'S0' else 1}: {ok(a34r[alt]['rows_ok'])}", ok(a34r[alt]["pass"])]
         for alt in ("S0", "S2")],
    )  # fmt: skip
    w(f"A34 decision by the plan rule: **{a34r['decision']}** (cut = plain d6 only; two = d6even + d6odd; keep four).")
    w("")

    # ---------------- baselines
    w("## Baselines (drafter mirror)")
    rows = []
    for key in ("jokers_off", "action_off", "jokers_off_none"):
        for n in (2, 4):
            a = rs.a(f"base/{key}/{n}p")
            if a:
                rows.append(
                    [key, n, f(a.mean(f"score|{D}")), f(a.sd(f"score|{D}")),
                     pct(a.mean("lead7win")), f(a.mean("cos"), 3), pct(a.mean(f"act|{D}")),
                     f(a.mean(f"pulllvl|{D}|{ROUNDS - 1}"), 2), " / ".join(pct(x) for x in rs.winpos(f"base/{key}/{n}p"))]
                )  # fmt: skip
    tbl(w, ["baseline", "n", "score", "sd", "P(leader r7 wins)", "cosine", "action-die rounds", "Pull r13", "win by init seat"], rows)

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

    w("## Side checks (ad-hoc, not in the plan; 2000 games each unless noted, seed 9, chosen core + calibrated V)")
    for line in SIDE_CHECKS:
        w(f"- {line}")
    w("")
    w("## Implementation rulings (provisional; rules text silent or ambiguous)")
    for line in RULINGS:
        w(f"- {line}")
    w("")
    w("## Assumptions (measured vs plan 'Pass if'; mechanical comparison only)")
    for line in assumptions(rs, allrows, a34r, gifts, tm, sd, jres, pc14, pc16):
        w(f"- {line}")
    w("")
    return "\n".join(out)


def orc_budget() -> int:
    from sim.__main__ import BUDGET_S

    return BUDGET_S


SIDE_CHECKS = [
    "drafter vs builder 2p: win 49.5%, score 385.9 vs 387.3 (the combo / denial / lock layer is worth ~0 on the new core).",
    "builder score on the new core vs 003 core, same opponent (scratcher_gift probe, 400 games): 382.0 vs 314.1 (the gift reference moved up by ~68 points; scratching costs a box that is now worth more).",
    "scratcher_gift (keep 3, scratches its lowest-EV box r1-4) vs builder: new core 334.8 vs 382.0 (-47.2); 003 core 338.7 vs 314.1 (+24.6).",
    "Wild Ones gift probe, builder policy: -7.6 (this check, 2000 games); with `plan_hold` blind to wild 1s (patched in the worker only): +1.4; with wild 1s counted only for kind targets: -14.0; keeping 1s as wilds only next to >=2 / never next to natural dice of the face: -5.6 / -5.1. Bot hold logic (`bots/common.py plan_hold`) is unchanged in the run.",
]
RULINGS = [
    "Wild Ones (README): in a kind box every committed 1 scores as the face of the pattern (kinds boxes that sum: 3 / 4 of a Kind, Pair); a kicker 1 also copies; a pattern needs a natural die of the copied face; where one commit fits two patterns the better score is used. Fixed-score kinds, upper boxes, straights, Chance, Low Ball count 1s as 1.",
    "Scrapper applies to every scratch including a forced zero, keeps exactly min(keep, rolled) dice (keeping fewer is dominated; legal lists only that count, apply accepts any subset up to the cap). Bots keep their highest-pip dice. A Scrapper holder with nothing scorable counts as forced (logged as forced) and still keeps its Scrapper dice.",
    "Deep Pockets on loss: when it is discarded (hold limit swap) the Pull drops to the Pull max at that moment (7); gifted Deep Pockets / Long Arms / Upgrade Pull never exceed the player's current Pull max.",
    "Long Arms cannot be placed on once the player's Pull is at its max (Upgrade Pull is closed the same way); its min bid = `pull_min_bid` minus the Deep Pockets discount (`dp_discount`), never negative. Long Arms copies are card ids long_arms_1..n.",
    "Cash in seat picks: occupants pick in bid order (ties keep current order) after Cash in scores; the last open seat is assigned automatically; non-occupants fill the rest in current order.",
    "Declining a card at the hold limit leaves it in the row; if nobody took a card in the round the oldest row card is still discarded (the declined card may be that card).",
    "A12 'legal boxes' = open boxes with at least one legal score option (scratch excluded); 'options' keeps the 002 count (boxes + score options).",
    "Archetype by intent = tag of the highest-V held joker at the end of round 7 using the calibrated V (flex excluded, none if no tagged joker). A21 uses intent labels.",
    "First acquisition = first of Pull (Upgrade Pull, Long Arms), joker or consumable card, Add die, Face chip, Remove die / Trim in log order; resolutions within one Return follow the log.",
    "A22 baselines: jokers=off (dice four) for S, S2, R4, J; jokers=off + dice_set none for S0. A1b / A7 baseline = the single action_phase=off run per n. A43 / R4 uses the same baselines.",
    "Calibration: v_pull = gift_pull delta / 13, clipped 1..12; joker V = gift delta (six-dice jokers / 0.55), clipped 2..60; Scrapper V = max(gift_scrapper, scratcher_gift) at keep 3.",
    "Stages 0a-0d and 0e use the plan 003 calibrated V for the new core (so the control rung = drafter003); only stage 1 uses the 0d recalibration.",
    "0b pick: highest 2p win among top-4 rungs with 4p >= 26%; rungs within 1.5pp of it are compared by number of non-003 weights (k 1, u 0, c 16), then 2p win. A40 passes at 2p >= 55% and 4p >= 27%; otherwise the core stays the 003 weights.",
    "0c pick: best 2p win of addv{0,3,6}; adopted iff >= 51.5%, else ADD_V stays 9.",
    "greedy+ = new core with kappa 0 (no pip value; keeps the upper mode, opportunity cost and action logic). arch_* (new) = new core + tag x2 / gain_pref / rush / remove_variants only.",
    "A34 `two` check uses S2 against the same relative guards with rows >= S - 1; the S2 baseline for cosine is jokers=off with four dice (no two-dice baseline in the plan).",
    "Bots never pick the seat: first open seat. Start draft is dealt from the 19 jokers in seat order (never consumables); gift probes skip the draft for all seats.",
    "Face chip gains 1 chip (`face_chip_gain` closed); the engine holds this as a constant (CHIP_GAIN) because the spec has no numeric key for it.",
]


def assumptions(rs: R, allrows: dict, a34r: dict, gifts: dict, tm: dict, sd: dict, jres: bool, pc14: dict, pc16: dict) -> list:
    L = []
    dec = rs.dec
    c2, c4 = f"core/{D}/2p", f"core/{D}/4p"
    a2, a4 = rs.a(c2), rs.a(c4)
    x2, x4 = fam_metrics(rs, "S", 2), fam_metrics(rs, "S", 4)
    # A40
    parts = []
    for rg, w2, w4 in dec.get("confirm", []):
        parts.append(f"{pl.rung_name(rg)} 2p {pct(w2)} / 4p {pct(w4)}")
    L.append(
        f"A40 chosen rung {pl.rung_name(dec['pick']) if dec.get('pick') else 'none'} vs drafter003: {'; '.join(parts)}; pass 2p >=55% and 4p >=27%: {ok(dec.get('a40'))}"
    )
    # A41
    parts, good = [], True
    for a_ in ("arch_small003", "arch_upper003"):
        for n, lim in ((2, 0.55), (4, 0.30)):
            v = rs.win(f"s1ref/{a_}/{n}p", a_)
            good = good and v <= lim
            parts.append(f"{a_} {n}p {pct(v)}")
    L.append(f"A41 003 archetype bots vs new drafter: {'; '.join(parts)}; pass 2p <=55%, 4p <=30%: {ok(good)}")
    # A42
    ar = dec.get("addv_rows", [])
    add_pick = {n: rs.pick(f"core/{D}/{n}p", D, "add_die") for n in (2, 4)}
    add_cost = {n: ablation_cost(rs, "add_die", n) for n in (2, 4)}
    L.append(
        f"A42 ADD_V ladder 2p win: {', '.join(f'{v} {pct(w2)}' for v, w2, _ in ar)} (4p: {', '.join(f'{v} {pct(w4)}' for v, _, w4 in ar)}); adopted ADD_V {dec.get('core', {}).get('add_v')}; Add die pick 2p {pct(add_pick[2])}, 4p {pct(add_pick[4])} (pass 5-40%: {ok(all(inb(v, 0.05, 0.40) for v in add_pick.values()))}); bar_add_die cost 2p {pp(add_cost[2])}, 4p {pp(add_cost[4])} (pass >= -2pp: {ok(all(v >= -0.02 for v in add_cost.values() if v == v))}); Add die pick < 5%: {ok(any(v < 0.05 for v in add_pick.values()))}"
    )
    # A1
    cid = f"match/{D}-greedy+/2p"
    v = rs.win(cid, D)
    L.append(f"A1 drafter vs greedy+ (kappa 0 core) 2p win = {pct(v)} (+-{pct(rs.ci(cid, D))}); pass 55-75%: {ok(inb(v, 0.55, 0.75))}")
    parts, vals = [], []
    for n, x in ((2, x2), (4, x4)):
        off = rs.a(f"base/action_off/{n}p")
        vals.append(x["A1b"])
        parts.append(f"{n}p = {pct(x['A1b'])} ({f(x['score'])} vs {f(off.mean(f'score|{D}'))})")
    L.append(f"A1b board contribution (on-off)/off drafter mirror: {'; '.join(parts)}; pass 30-55%: {', '.join(ok(inb(v, 0.30, 0.55)) for v in vals)}")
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
                parts.append(f"{fam} {n}p: " + ", ".join(f"{sp} {pct(v, 0)}" for sp, v in x["picks"].items()))
    L.append("A3 pick rates (drafter mirror; each 5-40%, Cash in <=50%): " + "; ".join(parts) + f"; {ok(all(a3_pick_ok(fam_metrics(rs, fm, n)) for fm in ('S', 'J') for n in (2, 4) if fam_metrics(rs, fm, n)))}")
    for n in (2, 4):
        good, parts = a3_ablation(rs, n)
        costs = {sp: ablation_cost(rs, sp, n) for sp in ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull", "card")}
        trap = [sp for sp, c in costs.items() if c == c and c <= -0.02]
        L.append(
            f"A3 ablation {n}p (cost = fair - barred win; major card/Upgrade Pull/Cash in 3-20pp (Upgrade Pull >20 accepted), minor Face chip/Add/Remove >=2pp, none <= -2pp): {', '.join(parts)}; at or below -2pp: {', '.join(trap) or 'none'}; {ok(good)}"
        )
    # A4 / A35
    for label, pc in (("14", pc14), ("16", pc16)):
        if not pc:
            continue
        L.append(
            f"A4 pull_min_bid {label}: "
            + "; ".join(f"{n}p pick {pct(pc[n]['pick'])}, rush win {pct(pc[n]['rushwin'])}" for n in (2, 4))
            + f" (pass pick 5-20%, rush 2p 45-55%, 4p 20-30%): {ok(pc['A4'])}"
        )
        L.append(
            f"A35 pull_min_bid {label}: "
            + "; ".join(f"{n}p first acquisition = Pull {pct(pc[n]['first'])}, at Pull max r13 {pct(pc[n]['max'])}" for n in (2, 4))
            + f" (pass <=50%, <=60%): {ok(pc['A35'])}"
        )
    if not pc16:
        L.append("A4 / A35 contingency (pull_min_bid 16): not run (14 passes)")
    # A5
    w1, w2_ = rs.win(f"match/{D}-random/2p", D), rs.win("match/greedy-random/2p", "greedy")
    L.append(f"A5 drafter vs random win = {pct(w1)}; greedy vs random win = {pct(w2_)}; pass >=95% both: {ok(w1 >= 0.95 and w2_ >= 0.95)}")
    p2, p4 = rs.winpos(c2), rs.winpos(c4)
    L.append(f"A6 drafter mirror win by initial seat: 2p {' / '.join(pct(v) for v in p2)}; 4p {' / '.join(pct(v) for v in p4)}; pass 2p 45-55%, 4p 20-30%: {ok(all(inb(v, 0.45, 0.55) for v in p2) and all(inb(v, 0.20, 0.30) for v in p4))}")
    parts = []
    for n in (2, 4):
        a = rs.a(f"core/{D}/{n}p")
        fe, le = a.mean("firstwin") - 1 / n, a.mean("lastwin") - 1 / n
        parts.append(f"{n}p first {pp(fe)}, last {pp(le)} -> {ok(abs(fe) <= 0.05 and abs(le) <= 0.05)}")
    L.append("A14 seat edges (drafter mirror; pass each <=5pp): " + "; ".join(parts))
    parts, good = [], True
    for n, x in ((2, x2), (4, x4)):
        d = x["lead7"] - x["lead7base"]
        parts.append(f"{n}p {pct(x['lead7'])} vs off {pct(x['lead7base'])} ({pp(d)})")
        good = good and d <= 0.10
    L.append(f"A7 P(leader after r7 wins), mirror vs action_phase=off: {'; '.join(parts)}; pass <= baseline+10pp: {ok(good)}")
    L.append(f"A8 4p placements on exclusive spaces that were bumped = {pct(x4['bump'])}; pass >=10%: {ok(x4['bump'] >= 0.10)}")
    # A9b
    for copies, fam in ((2, "J2"), (3, "J")):
        parts, good = [], True
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            if not x:
                good = False
                continue
            good = good and x["cons"] >= 0.15 and x["pull13"] >= 5.8
            parts.append(f"{n}p consumables/card buys {pct(x['cons'])}, Pull r13 {f(x['pull13'], 2)}")
        L.append(f"A9b long_arms_copies {copies}: {'; '.join(parts)}; pass consumables >=15% and Pull r13 >=5.8: {ok(good)}")
    # A10
    ar_ = max(1, a4.cnt["addres"])
    so = {t: a4.cnt[f"stockout|{t}"] / ar_ for t in DICE if t != "d6"}
    L.append(
        f"A10 4p: dice/player p95 {f(a4.q(f'h:pool|{D}', 0.95), 0)}; stock-outs per variant (% of add_die resolutions) {', '.join(f'{t} {pct(v)}' for t, v in so.items())}; chips in play p95 {f(a4.q('h:chips', 0.95), 0)}; pass <=15, <=10%, <=12: {ok(a4.q(f'h:pool|{D}', 0.95) <= 15 and all(v <= 0.10 for v in so.values()) and a4.q('h:chips', 0.95) <= 12)}"
    )
    # A11
    k_ = scrapper_keep_rule(sd["d3"], sd["d2"])
    L.append(
        f"A11 Scrapper delta max(gift_scrapper, scratcher_gift): keep 3 {sd['d3']:+.1f} (gift {sd['g3']:+.1f}, scratcher {sd['s3']:+.1f}), keep 2 {sd['d2']:+.1f} (gift {sd['g2']:+.1f}, scratcher {sd['s2']:+.1f}); pass keep 3 in +12..+28: {ok(inb(sd['d3'], 12, 28))}; mechanical `scrapper_keep` = {k_}"
    )
    # A12
    parts = []
    for n, x in ((2, x2), (4, x4)):
        parts.append(
            f"{n}p: legal boxes p50 {f(x['boxes'], 0)}, kicker count range {x['kick'][0]}-{x['kick'][1]}, jokers changing a decision p50 {f(x['jchg'], 0)}, Action turns/player-round mean {f(x['pturn'][0], 2)} p90 {f(x['pturn'][1], 0)}, turns/round {f(x['rturn'], 1)}, bump re-joins/round {f(x['rbump'], 2)}"
        )
    p12 = [passes(x)["A12"] for x in (x2, x4)]
    L.append(f"A12 {'; '.join(parts)}; pass boxes<=8, kickers 0-4, jokers<=2, turns<=3/p90<=5, 4p turns/round<=12, re-joins<=2: {ok(all(p12))}")
    # A13
    L.append("A13 arch_small (new definition) vs drafter (pass 2p 40-60%, 4p 17-33%): " + "; ".join(f"{n}p {pct(x['A13'])} -> {ok(inb(x['A13'], x['lo'], x['hi']))}" for n, x in ((2, x2), (4, x4))))
    # A15
    bad = []
    for j, (d, _wn) in gifts.items():
        lo, hi = BANDS[JOKERS[j]["tier"]]
        if not lo <= d <= hi:
            bad.append(f"{j} {JOKERS[j]['tier']} ({d:+.1f})")
    L.append(
        f"A15 gift delta per joker (calibration table); outside tier band (common +5..+20, uncommon +12..+28): {', '.join(bad) or 'none'}; tier means common {f(tm['common'])}, uncommon {f(tm['uncommon'])}; pass each in band and common < uncommon: {ok(not bad and tm['common'] < tm['uncommon'])}"
    )
    dpl, _, _ = rs.gift("gift/pull/2p", "gift_pull")
    L.append(f"A15 gift_pull: delta {dpl:+.1f}, v_pull = {f(dpl / ROUNDS, 2)} per Pull level per remaining round (003: 5.61)")
    # A44
    rows = dp_rows(rs)
    first = next((r_[0] for r_ in rows if r_[7]), None)
    L.append(
        "A44 Deep Pockets by dp_discount: "
        + "; ".join(f"d{d} gift delta {dl:+.1f}, 4p buy {pct(b[2])}, % games {pct(b[3])}, holder win {pct(b[4])} -> {ok(good)}" for d, _g, _m, dl, _c, _w, b, good in rows)
        + f"; pass delta +12..+28 and buy <=85%; default = first passing in order 3, 2, 4: {first if first else 'none passes'}"
    )
    # A45
    dl, _, _ = rs.gift("gift/wild_ones/2p", "gift_wild_ones")
    _, _, pb, _, _, _ = rs.buy(c4, "wild_ones")
    L.append(f"A45 Wild Ones gift delta {dl:+.1f} (003: +1.3); 4p P(bought|revealed) {pct(pb)}; pass delta >= +5 and buy >= 10%: {ok(dl >= 5 and pb >= 0.10)}")
    # A46
    ds_ = rs.gift("gift/scrapper_dp/2p", "gift_scrapper_dp")[0]
    dsc = sd["g3"]
    ddp = rs.gift("gift/deep_pockets/2p", "gift_deep_pockets")[0]
    L.append(f"A46 Scrapper + Deep Pockets delta {ds_:+.1f} vs Scrapper (gift_scrapper keep 3) {dsc:+.1f} + Deep Pockets (d3) {ddp:+.1f} + 10 = {dsc + ddp + 10:+.1f}; pass delta <= sum + 10: {ok(ds_ <= dsc + ddp + 10)}")
    # A16 / A17
    bad = []
    for j in SPEC["jokers"]:
        _, _, pb, pgm, _, _ = rs.buy(c4, j)
        if not (inb(pb, 0.10, 0.85) and pgm >= 0.05):
            bad.append(f"{j} ({pct(pb, 0)}, {pct(pgm, 0)})")
    L.append(f"A16 4p drafter mirror: jokers outside P(bought|revealed) 10-85% or <5% of games bought: {', '.join(bad) or 'none'}; pass none: {ok(not bad)}")
    hw = {j: a4.mean(f"holdwin|{j}") - 0.25 for j in SPEC["jokers"] if a4.n(f"holdwin|{j}")}
    mx = max(hw, key=hw.get)
    L.append(f"A17 4p end-holder win minus 25%: max {mx} {pp(hw[mx])}; min {min(hw, key=hw.get)} {pp(min(hw.values()))}; pass max <= +12pp: {ok(hw[mx] <= 0.12)}")
    for n, x in ((2, x2), (4, x4)):
        sh = x["sh"]
        lo, hi = x["lo"], x["hi"]
        p = passes(x)
        L.append(f"A18 {n}p archetype by intent shares small/kinds/straights/upper/none = {' / '.join(pct(sh[k], 0) for k in (*TAGS, 'none'))}; normalised entropy {f(x['ent'], 3)}; pass entropy>=0.85, each 10-40%, none<=10%: {ok(p['A18'])}")
        L.append(f"A19 {n}p mirror win by intent archetype: {', '.join(f'{k} {pct(v)}' for k, v in rs.tagwin(f'core/{D}/{n}p').items())}; pass {pct(lo, 0)}-{pct(hi, 0)} each: {ok(p['A19'])}")
        L.append(f"A20 {n}p arch bots (new definitions) vs drafter: kinds/straights/upper {' / '.join(pct(v) for v in x['A20'])}; pass {pct(lo, 0)}-{pct(hi, 0)}: {ok(p['A20'])}")
        L.append(f"A21 {n}p distinct archetypes/game {f(x['dist'], 2)}; all share one {pct(x['same'])}; chance rate {pct(x['chance'])}; pass {'>=2.5 and <=2%' if n == 4 else '<= 0.75 x chance'}: {ok(p['A21'])}")
        L.append(f"A22 {n}p mean pairwise cosine {f(x['cos'], 3)} vs jokers=off {f(x['cosbase'], 3)}; pass <= baseline - 0.05: {ok(p['A22'])}")
        L.append(f"A23 {n}p combo incidence {pct(x['combo'])}, holder win edge {pp(x['combo_edge'])}; pass >=40% and +3..+15pp: {ok(p['A23'])}")
        L.append(f"A24 {n}p card pick rate {pct(x['A24pick'])}; jokers acquired/player-game {f(x['A24j'], 2)}; P(win | most jokers by r7) {pct(x['A24w'])}; pass 15-40%, 3-8, {'<=65%' if n == 2 else '<=40%'}: {ok(p['A24'])}")
        L.append(f"A26 {n}p snipe rate {pct(x['snipe'])}; first-buyer win edge {pp(x['fbedge'])}; pass >= {'5%' if n == 2 else '15%'} and edge <= +10pp: {ok(p['A26'])}")
    # A43
    x3, xr = x4, fam_metrics(rs, "R4", 4)
    if xr:
        p3, pr = passes(x3), passes(xr)
        arch3 = [x3["A13"], *x3["A20"]]
        arch4 = [xr["A13"], *xr["A20"]]
        mv = max(abs(a - b) for a, b in zip(arch3, arch4, strict=True))
        adopt = (not p3["A24"]) and pr["A24"] and xr["snipe"] >= 0.10 and pr["A31"] and mv <= 0.03
        L.append(
            f"A43 shop_row_4p 4 vs 3: card pick {pct(xr['A24pick'])} vs {pct(x3['A24pick'])} (A24 {ok(pr['A24'])} vs {ok(p3['A24'])}); snipe {pct(xr['snipe'])} (>=10%); filler {pct(xr['filler'])} (A31 <=20%: {ok(pr['A31'])}); max 4p archetype win move {pp(mv)} (<=3pp); adopt 4 by the rule: {ok(adopt)}"
        )
    # A28
    for fam, per in allrows.items():
        if not per:
            continue
        req = [f"{n}p:" + "+".join(k for k in REQUIRED if p.get(k)) for n, p in per.items()]
        L.append(f"A28 board {fam}: rows passed {count_rows(per)}/{total_rows(per)}; required rows passed {', '.join(req)}")
    _, cj, cs, miss, t9, g9 = j_ge_s(rs)
    L.append(f"A28 Q2 rule J (Long Arms x3) vs S: J rows {cj}, S rows {cs}, required rows missed {', '.join(f'{n}p:{k}' for n, k in miss) or 'none'}, A9b {ok(g9)} -> {'J >= S' if jres else 'J < S'}")
    for n, x in ((2, x2), (4, x4)):
        p = passes(x)
        L.append(f"A29 {n}p stacks/player-round {f(x['stacks'], 2)}, >=2 stacks {pct(x['multi'])}; pass 1.3-2.5, >=30%: {ok(p['A29'])}")
        L.append(f"A30 {n}p dice/stack {f(x['dps'], 2)}, single-die stacks {pct(x['single'])}; pass 1.2-2.5, 30-75%: {ok(p['A30'])}")
        L.append(f"A31 {n}p filler share {pct(x['filler'])}; pass {'<=10%' if n == 2 else '<=20%'}: {ok(p['A31'])}")
        L.append(f"A32 {n}p placement turns with >=2 targets >=50% of top {pct(x['targets2'])}; pass >=75%: {ok(p['A32'])}")
    for fam in ("S0", "S2"):
        for n in (2, 4):
            x = fam_metrics(rs, fam, n)
            if x:
                p = passes(x)
                L.append(f"A31/A32 {fam} {n}p filler {pct(x['filler'])} ({ok(p['A31'])}), >=2 targets {pct(x['targets2'])} ({ok(p['A32'])})")
    # A34
    for alt in ("S0", "S2"):
        det = "; ".join(
            f"{n}p entropy {de:+.3f}, cosine {dc:+.3f}, distinct {dd:+.2f}, all-same {pp(ds)}, |A13 delta| {pp(da)}, A1b {pct(a1b)}"
            for n, de, dc, dd, ds, da, a1b, _ in a34r[alt]["rows"]
        )
        L.append(
            f"A34 {alt} vs S: {det}; rows {a34r[alt]['rows_alt']} vs S {a34r[alt]['rows_S']} (rule >= S - {2 if alt == 'S0' else 1}: {ok(a34r[alt]['rows_ok'])}); pass entropy >= -0.02, cosine <= +0.02, distinct >= -0.1, all-same <= +2pp, |A13 delta| <= 5pp, A1b 30-55%: {ok(a34r[alt]['pass'])}"
        )
    L.append(f"A34 decision by the rule: {a34r['decision']}")
    # A25
    wall = dec.get("runtime")
    L.append(f"A25 full plan wall time = {f(wall / 60 if wall else NAN, 1)} min on {rs.meta['workers']} workers; pass <=45 min: {ok(bool(wall) and wall / 60 <= 45)}")
    return L

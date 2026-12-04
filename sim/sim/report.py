"""Render sim/reports/NNN.md from aggregated results. Numbers only; no interpretation."""

from __future__ import annotations

import math

from engine.game import CATS, DICE, ROUNDS, SPEC

SPACES = list(SPEC["spaces"])
BAND = {"ok": "meets", "no": "misses"}


def f(x, d=1) -> str:
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def pct(x, d=1) -> str:
    return "-" if x is None or math.isnan(x) else f"{100 * x:.{d}f}%"


def inb(x, lo, hi) -> str:
    return BAND["ok"] if lo <= x <= hi else BAND["no"]


class R:
    def __init__(self, results: dict, meta: dict):
        self.r = results  # id -> (cfg, Agg)
        self.meta = meta

    def a(self, cid):
        return self.r[cid][1] if cid in self.r else None

    def win(self, cid, bot):
        a = self.a(cid)
        return a.mean(f"win|{bot}") if a else float("nan")

    def winci(self, cid, bot):
        a = self.a(cid)
        return a.ci(f"win|{bot}") if a else float("nan")

    def pickrate(self, cid, bot, sp):
        a = self.a(cid)
        if not a:
            return float("nan")
        return a.cnt[f"pick|{bot}|{sp}"] / max(1, a.cnt[f"place|{bot}"])

    def kindrate(self, cid, bot, kind):
        a = self.a(cid)
        if not a:
            return float("nan")
        return a.cnt[f"kind|{bot}|{kind}"] / max(1, a.cnt[f"place|{bot}"])

    def winpos(self, cid):
        a = self.a(cid)
        n = self.r[cid][0]["n"]
        return [a.mean(f"winpos|{k}") for k in range(n)]

    def entropy(self, cid, bot):
        a = self.a(cid)
        ks = [t for t in DICE if a.cnt[f"adddie|{bot}|{t}"]]
        tot = sum(a.cnt[f"adddie|{bot}|{t}"] for t in ks)
        if not tot:
            return float("nan")
        h = -sum(
            a.cnt[f"adddie|{bot}|{t}"] / tot * math.log(a.cnt[f"adddie|{bot}|{t}"] / tot)
            for t in ks
        )
        poly = self.r[cid][0]["opts"].get("die_set", "d6") != "d6"
        k = len([t for t, d in DICE.items() if d["set"] == "core" or poly])
        return h / math.log(k)

    def per_game(self, cid, bot, key):
        a = self.a(cid)
        return a.cnt[f"{key}"] / max(1, a.cnt[f"pg|{bot}"])


def render(rs: R) -> str:
    M = rs.meta
    r = rs.r
    out = []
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
    w("| block | configs | games total | games each |\n|---|---|---|---|")
    for b, (nc, ng, gs) in blocks.items():
        w(f"| {b} | {nc} | {ng} | {'/'.join(map(str, sorted(gs)))} |")
    w("")

    # ---------------- core
    w("## Core: builder mirror (default rules)")
    w(
        "| n | games | score mean | sd | 95% CI | win by init seat | acting-first edge (pp) | action-die rounds | box>=30 rounds | upper bonus | chips peak | pool peak mean | pool p95 | scratch/game | lead changes | P(leader r7 wins) |"
    )
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n in (1, 2, 4):
        cid = f"core/mirror/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        wp = " / ".join(pct(x, 1) for x in rs.winpos(cid)) if n > 1 else "-"
        edge = (a.mean("firstwin") - 1 / n) * 100 if n > 1 else float("nan")
        w(
            f"| {n} | {a.games} | {f(a.mean('score|builder'))} | {f(a.sd('score|builder'))} | ±{f(a.ci('score|builder'), 2)} | {wp} | {f(edge, 2)} | {pct(a.mean('act|builder'))} | {pct(a.mean('box30|builder'))} | {pct(a.mean('upperbonus|builder'))} | {f(a.mean('chips|builder'), 2)} | {f(a.mean('pool|builder'), 2)} | {f(a.q('h:pool|builder', 0.95), 0)} | {f(a.cnt['scratch|builder'] / max(1, a.cnt['pg|builder']), 2)} | {f(a.mean('leadchg'), 2)} | {pct(a.mean('lead7win'))} |"
        )
    w("")
    w("Bid (when >=1 Action die): mean / p10 / p50 / p90")
    w(
        "| n | mean | p10 | p50 | p90 | options per scoring decision p50 / p90 / mean |\n|---|---|---|---|---|---|"
    )
    for n in (1, 2, 4):
        a = rs.a(f"core/mirror/{n}p")
        if not a:
            continue
        h = a.hist.get("h:bid|builder", {})
        tot = sum(h.values())
        mean = sum(k * v for k, v in h.items()) / tot if tot else float("nan")
        ho = a.hist.get("h:opts|builder", {})
        to = sum(ho.values())
        mo = sum(k * v for k, v in ho.items()) / to if to else float("nan")
        w(
            f"| {n} | {f(mean)} | {f(a.q('h:bid|builder', 0.1), 0)} | {f(a.q('h:bid|builder', 0.5), 0)} | {f(a.q('h:bid|builder', 0.9), 0)} | {f(a.q('h:opts|builder', 0.5), 0)} / {f(a.q('h:opts|builder', 0.9), 0)} / {f(mo)} |"
        )
    w("")
    for n in (2, 4):
        cid = f"core/mirror/{n}p"
        a = rs.a(cid)
        if not a:
            continue
        w(
            f"Placement ({n}p mirror): pick rate per space, join / bump / blocked-first-choice / pass rates, upgrades bought per player-game"
        )
        w(
            "| "
            + " | ".join(SPACES)
            + " | join | bumped | blocked | pass/decision | pull buys/game | extra boxes/game | levels/game | add_die types (share) |"
        )
        w("|" + "---|" * (len(SPACES) + 8))
        pk = [pct(rs.pickrate(cid, "builder", sp)) for sp in SPACES]
        pl = max(1, a.cnt["pg|builder"])
        boxes = sum(a.cnt[f"box|builder|{c}"] for c in CATS) / pl
        lv = sum(a.cnt[f"level|builder|{c}"] for c in CATS) / pl
        ad = {t: a.cnt[f"adddie|builder|{t}"] for t in DICE if a.cnt[f"adddie|builder|{t}"]}
        tot = sum(ad.values()) or 1
        ads = ", ".join(f"{t} {pct(v / tot, 0)}" for t, v in ad.items())
        dec = a.cnt["place|builder"] + a.cnt["pass|builder"]
        w(
            "| "
            + " | ".join(pk)
            + f" | {pct(rs.kindrate(cid, 'builder', 'join'))} | {pct(a.cnt['bumped|builder'] / max(1, a.cnt['place|builder']))} | {pct(a.mean('blocked|builder'))} | {pct(a.cnt['pass|builder'] / max(1, dec))} | {f(a.cnt['pullbuy|builder'] / pl, 2)} | {f(boxes, 2)} | {f(lv, 2)} | {ads} |"
        )
        w("")
        w(f"Pull level by round ({n}p mirror, builder mean at start of round 1..{ROUNDS})")
        w("| " + " | ".join(str(i + 1) for i in range(ROUNDS)) + " |")
        w("|" + "---|" * ROUNDS)
        w("| " + " | ".join(f(a.mean(f"pulllvl|builder|{i}"), 2) for i in range(ROUNDS)) + " |")
        w("")
    for n in (2, 4):
        a = rs.a(f"core/mirror/{n}p")
        if not a:
            continue
        w(
            f"Per-category ({n}p builder mirror): scored/game, hit rate (pts>0), mean pts per scored box, levels/game, extra boxes/game"
        )
        w("| category | scored/game | hit | mean pts | levels | boxes |\n|---|---|---|---|---|---|")
        pl = max(1, a.cnt["pg|builder"])
        for c in CATS:
            k = a.cnt[f"catn|builder|{c}"]
            w(
                f"| {c} | {f(k / pl, 2)} | {pct(a.cnt[f'cathit|builder|{c}'] / max(1, k))} | {f(a.cnt[f'catpts|builder|{c}'] / max(1, k))} | {f(a.cnt[f'level|builder|{c}'] / pl, 2)} | {f(a.cnt[f'box|builder|{c}'] / pl, 2)} |"
            )
        w("")

    # ---------------- matchups
    w("## Matchups (2p)")
    w("| config | bot0 win | bot1 win | bot0 score | bot1 score |\n|---|---|---|---|---|")
    for _cid, (c, a) in r.items():
        if c["block"] == "match":
            b0, b1 = c["bots"]
            w(
                f"| {cid} | {pct(a.mean(f'win|{b0}'))} ±{pct(a.ci(f'win|{b0}'))} | {pct(a.mean(f'win|{b1}'))} | {f(a.mean(f'score|{b0}'))} ±{f(a.ci(f'score|{b0}'), 2)} | {f(a.mean(f'score|{b1}'))} |"
            )
    w("")

    # ---------------- probes
    w("## Probes vs builder (default rules; fair share = 1/n)")
    w(
        "| probe | n | win | 95% CI | fair | probe score | builder score | box>=30 |\n|---|---|---|---|---|---|---|---|"
    )
    for _cid, (c, a) in r.items():
        if c["block"] == "probe":
            pr = c["bots"][0]
            w(
                f"| {pr} | {c['n']} | {pct(a.mean(f'win|{pr}'))} | ±{pct(a.ci(f'win|{pr}'))} | {pct(1 / c['n'], 0)} | {f(a.mean(f'score|{pr}'))} | {f(a.mean('score|builder'))} | {pct(a.mean(f'box30|{pr}'))} |"
            )
    w("")

    # ---------------- pull cost
    w("## Pull cost sweep (builder mirror for pick rate; rush_pull vs builder for win)")
    w(
        "| pull_cost | pull_max | n | rush win | CI | fair | builder pull pick | pull buys/game (mirror) | final Pull (mirror) | final Pull (rush) | builder score (mirror) | rush score |"
    )
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for pc in SPEC["options"]["pull_cost"]:
        for pm in (6, 7, 8):
            for n in (2, 4):
                m, ru = f"pull/{pc}/{pm}/mirror/{n}p", f"pull/{pc}/{pm}/rush/{n}p"
                if m not in r or ru not in r:
                    continue
                am, ar = r[m][1], r[ru][1]
                w(
                    f"| {pc} | {pm} | {n} | {pct(ar.mean('win|rush_pull'))} | ±{pct(ar.ci('win|rush_pull'))} | {pct(1 / n, 0)} | {pct(rs.pickrate(m, 'builder', 'upgrade_pull'))} | {f(am.cnt['pullbuy|builder'] / max(1, am.cnt['pg|builder']), 2)} | {f(am.mean(f'pulllvl|builder|{ROUNDS - 1}'), 2)} | {f(ar.mean(f'pulllvl|rush_pull|{ROUNDS - 1}'), 2)} | {f(am.mean('score|builder'))} | {f(ar.mean('score|rush_pull'))} |"
                )
    w("")

    # ---------------- placement
    w("## Placement x order (builder mirror; turn-order probe)")
    w(
        "| placement | order | n | win by init seat | acting-first edge pp | join | bumped | blocked | turn_order pick | chain mean | opts p50 | probe win (space_turn_order) | score mean | score sd |"
    )
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for pl_ in SPEC["options"]["placement"]:
        for od in SPEC["options"]["order"]:
            for n in (2, 4):
                m = f"place/{pl_}/{od}/mirror/{n}p"
                if m not in r:
                    continue
                a = r[m][1]
                ch = a.hist.get("h:chain", {})
                cm = (
                    sum(k * v for k, v in ch.items()) / max(1, sum(ch.values()))
                    if ch
                    else float("nan")
                )
                pr = f"place/{pl_}/{od}/turnorder/{n}p"
                pw = pct(rs.win(pr, "space_turn_order")) if pr in r else "-"
                w(
                    f"| {pl_} | {od} | {n} | {' / '.join(pct(x, 1) for x in rs.winpos(m))} | {f((a.mean('firstwin') - 1 / n) * 100, 2)} | {pct(rs.kindrate(m, 'builder', 'join'))} | {pct(a.cnt['bumped|builder'] / max(1, a.cnt['place|builder']))} | {pct(a.mean('blocked|builder'))} | {pct(rs.pickrate(m, 'builder', 'turn_order'))} | {f(cm, 2)} | {f(a.q('h:opts|builder', 0.5), 0)} | {pw} | {f(a.mean('score|builder'))} | {f(a.sd('score|builder'))} |"
                )
    w("")

    # ---------------- weak
    w("## Weak hands vs builder (win; fair share 50% at 2p, 25% at 4p)")
    w(
        "| level_mode | level_scale | n | weak_pair | weak_upper | weak_chance | pair score | upper score | chance score | builder score (vs pair) | pair levels / extra boxes (bought per game) | upper lv / box | chance lv / box |"
    )
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for lm in SPEC["options"]["level_mode"]:
        for ls in SPEC["options"]["level_scale"]:
            for n in (2, 4):
                ids = {
                    wk: f"weak/{lm}/{ls}/{wk}/{n}p"
                    for wk in ("weak_pair", "weak_upper", "weak_chance")
                }
                if not all(i in r for i in ids.values()):
                    continue

                def lvbox(wk, tc, ids=ids):
                    a = r[ids[wk]][1]
                    pgm = max(1, a.cnt[f"pg|{wk}"])
                    cs = tc if isinstance(tc, list) else [tc]
                    return f"{f(sum(a.cnt[f'level|{wk}|{c}'] for c in cs) / pgm, 2)} / {f(sum(a.cnt[f'box|{wk}|{c}'] for c in cs) / pgm, 2)}"

                up = ["ones", "twos", "threes", "fours", "fives", "sixes"]
                ws = {wk: r[ids[wk]][1] for wk in ids}
                w(
                    f"| {lm} | {ls} | {n} | {pct(ws['weak_pair'].mean('win|weak_pair'))} | {pct(ws['weak_upper'].mean('win|weak_upper'))} | {pct(ws['weak_chance'].mean('win|weak_chance'))} | {f(ws['weak_pair'].mean('score|weak_pair'))} | {f(ws['weak_upper'].mean('score|weak_upper'))} | {f(ws['weak_chance'].mean('score|weak_chance'))} | {f(ws['weak_pair'].mean('score|builder'))} | {lvbox('weak_pair', 'pair')} | {lvbox('weak_upper', up)} | {lvbox('weak_chance', 'chance')} |"
                )
    w("")

    # ---------------- dice
    w("## Dice sets (2p; builder mirror and forced-die probes vs builder)")
    w(
        "| die_set | mirror score mean | sd | box>=30 | add-die entropy (norm) | add-die pick share | "
        + " | ".join(f"die_{t}" for t in ("d6hi", "d6mid", "d6even", "d6odd", "d8", "d12"))
        + " |"
    )
    w("|" + "---|" * 12)
    for ds in SPEC["options"]["die_set"]:
        m = f"dice/{ds}/mirror/2p"
        if m not in r:
            continue
        a = r[m][1]
        pg = max(1, a.cnt["pg|builder"])
        share = (a.cnt["pick|builder|add_die"] + a.cnt["pick|builder|remove_die"]) / max(
            1, a.cnt["place|builder"]
        )
        cols = [
            pct(rs.win(f"dice/{ds}/die_{t}/2p", f"die_{t}"))
            if f"dice/{ds}/die_{t}/2p" in r
            else "-"
            for t in ("d6hi", "d6mid", "d6even", "d6odd", "d8", "d12")
        ]
        w(
            f"| {ds} | {f(a.mean('score|builder'))} | {f(a.sd('score|builder'))} | {pct(a.mean('box30|builder'))} | {f(rs.entropy(m, 'builder'), 3)} | {pct(share)} | "
            + " | ".join(cols)
            + " |"
        )
        _ = pg
    w("")

    # ---------------- component load
    w("## Component load (builder mirror, default rules)")
    w("| n | dice/player p95 | " + " | ".join(f"{t} supply p95" for t in DICE if t != "d6") + " |")
    w("|" + "---|" * (2 + len(DICE) - 1))
    for n in (2, 4):
        a = rs.a(f"core/mirror/{n}p")
        if not a:
            continue
        w(
            f"| {n} | {f(a.q('h:pool|builder', 0.95), 0)} | "
            + " | ".join(f(a.q(f"h:supply|{t}", 0.95), 0) for t in DICE if t != "d6")
            + " |"
        )
    w("")

    # ---------------- OAT
    w("## One-at-a-time options (builder mirror)")
    w(
        "| option | n | score mean | sd | win by init seat | acting-first edge pp | P(leader r7 wins) | action-die rounds | pull level r13 |"
    )
    w("|---|---|---|---|---|---|---|---|---|")
    for n in (2, 4):
        for cid in [f"core/mirror/{n}p"] + [
            c for c in r if c.startswith("oat/") and c.endswith(f"/{n}p")
        ]:
            if cid not in r:
                continue
            a = r[cid][1]
            w(
                f"| {cid.split('/')[1] if cid.startswith('oat') else 'default'} | {n} | {f(a.mean('score|builder'))} | {f(a.sd('score|builder'))} | {' / '.join(pct(x, 1) for x in rs.winpos(cid))} | {f((a.mean('firstwin') - 1 / n) * 100, 2)} | {pct(a.mean('lead7win'))} | {pct(a.mean('act|builder'))} | {f(a.mean(f'pulllvl|builder|{ROUNDS - 1}'), 2)} |"
            )
    w("")

    # ---------------- assumptions
    w("## Assumptions (measured vs plan 'Pass if'; mechanical comparison only)")
    for line in assumptions(rs):
        w(f"- {line}")
    w("")
    return "\n".join(out)


def assumptions(rs: R) -> list:
    L = []
    c2, c4 = "core/mirror/2p", "core/mirror/4p"
    # A1
    x = rs.win("match/builder-greedy/2p", "builder")
    L.append(
        f"A1 builder vs greedy 2p win = {pct(x)} (±{pct(rs.winci('match/builder-greedy/2p', 'builder'))}); pass 55-75%: {inb(x, 0.55, 0.75)}"
    )
    # A2
    a2, a4 = rs.a(c2), rs.a(c4)
    x2, x4 = a2.mean("act|builder"), a4.mean("act|builder")
    nm = a2.mean("notmax|builder")
    L.append(
        f"A2 action-die player-rounds 2p = {pct(x2)}, 4p = {pct(x4)}; box != max-points box (2p) = {pct(nm)}; pass 55-85% and >=15%: {inb(x2, 0.55, 0.85)}/{inb(nm, 0.15, 1)}"
    )
    # A3
    parts = []
    for n in (2, 4):
        cid = f"core/mirror/{n}p"
        parts.append(
            f"{n}p picks "
            + ", ".join(f"{sp} {pct(rs.pickrate(cid, 'builder', sp), 0)}" for sp in SPACES)
        )
    pw = ", ".join(f"{sp} {pct(rs.win(f'probe/space_{sp}/2p', f'space_{sp}'), 0)}" for sp in SPACES)
    ok_pick = all(
        0.05 <= rs.pickrate(f"core/mirror/{n}p", "builder", sp) <= 0.40
        for n in (2, 4)
        for sp in SPACES
    )
    ok_win = all(0.40 <= rs.win(f"probe/space_{sp}/2p", f"space_{sp}") <= 0.60 for sp in SPACES)
    L.append(
        f"A3 builder pick rates: {'; '.join(parts)}; forced-space win 2p: {pw}; pass if pick 5-40% each: {BAND['ok'] if ok_pick else BAND['no']}, win 40-60% each: {BAND['ok'] if ok_win else BAND['no']}"
    )
    # A4
    rows = []
    best = []
    for pc in SPEC["options"]["pull_cost"]:
        for pm in (6, 7, 8):
            rr = {n: rs.win(f"pull/{pc}/{pm}/rush/{n}p", "rush_pull") for n in (2, 4)}
            pk = rs.pickrate(f"pull/{pc}/{pm}/mirror/2p", "builder", "upgrade_pull")
            if pm == 7:
                rows.append(f"{pc}: rush 2p {pct(rr[2])} / 4p {pct(rr[4])}, pick {pct(pk)}")
            if 0.45 <= rr[2] <= 0.55:
                best.append(f"{pc}/{pm}")
    de = rs.win("pull/escalate/7/rush/2p", "rush_pull")
    dp = rs.pickrate("pull/escalate/7/mirror/2p", "builder", "upgrade_pull")
    L.append(
        f"A4 (pull_max 7) {'; '.join(rows)}; default escalate/7 rush 2p {pct(de)} (<=55%: {inb(de, 0, 0.55)}), pick {pct(dp)} (5-20%: {inb(dp, 0.05, 0.20)}); configs with rush 2p in 45-55%: {', '.join(best) or 'none'}"
    )
    # A5
    b = rs.win("match/builder-random/2p", "builder")
    gr = rs.win("match/greedy-random/2p", "greedy")
    L.append(
        f"A5 builder vs random = {pct(b)}, greedy vs random = {pct(gr)}; pass >=95% both: {BAND['ok'] if min(b, gr) >= 0.95 else BAND['no']}"
    )
    # A6
    parts = []
    for n, lo, hi in ((2, 0.45, 0.55), (4, 0.20, 0.30)):
        wp = rs.winpos(f"core/mirror/{n}p")
        parts.append(
            f"{n}p by seat {' / '.join(pct(x) for x in wp)} ({BAND['ok'] if all(lo <= x <= hi for x in wp) else BAND['no']})"
        )
    L.append("A6 " + "; ".join(parts))
    # A7
    parts = []
    for n in (2, 4):
        d = rs.a(f"core/mirror/{n}p").mean("lead7win")
        base = rs.a(f"oat/action_phase=off/{n}p").mean("lead7win")
        parts.append(
            f"{n}p leader-r7 wins {pct(d)} vs off-baseline {pct(base)} (diff {f((d - base) * 100)}pp; <=+10pp: {BAND['ok'] if d - base <= 0.10 else BAND['no']})"
        )
    L.append("A7 " + "; ".join(parts))
    # A8
    parts = []
    for pl_ in SPEC["options"]["placement"]:
        cid = f"place/{pl_}/space/mirror/4p"
        a = rs.a(cid)
        parts.append(
            f"{pl_}: join {pct(rs.kindrate(cid, 'builder', 'join'))}, bumped {pct(a.cnt['bumped|builder'] / max(1, a.cnt['place|builder']))}, blocked-first-choice {pct(a.mean('blocked|builder'))}"
        )
    L.append("A8 (4p) " + "; ".join(parts))
    # A9
    parts = []
    for n in (2, 4):
        a = rs.a(f"core/mirror/{n}p")
        parts.append(
            f"{n}p add+remove share {pct((a.cnt['pick|builder|add_die'] + a.cnt['pick|builder|remove_die']) / max(1, a.cnt['place|builder']))}"
        )
    pw = ", ".join(
        f"{t} {pct(rs.win(f'probe/die_{t}/2p', f'die_{t}'), 0)}"
        for t in ("d6hi", "d6mid", "d6even", "d6odd")
    )
    L.append(f"A9 {'; '.join(parts)} (>=15%); forced-die win 2p: {pw} (40-60%)")
    # A10
    p95 = rs.a(c4).q("h:pool|builder", 0.95)
    sup = {t: rs.a(c4).q(f"h:supply|{t}", 0.95) for t in DICE if t != "d6"}
    L.append(
        f"A10 dice/player p95 (4p) = {f(p95, 0)} (<=15: {BAND['ok'] if p95 <= 15 else BAND['no']}); variant supply p95 (4p) = "
        + ", ".join(f"{t} {f(v, 0)}" for t, v in sup.items())
        + f" (<=6: {BAND['ok'] if all(v <= 6 for k, v in sup.items() if k in ('d6hi', 'd6mid', 'd6even', 'd6odd')) else BAND['no']})"
    )
    # A11
    x = rs.win("probe/scratcher/2p", "scratcher")
    L.append(
        f"A11 scratcher vs builder 2p win = {pct(x)} (<=50%: {BAND['ok'] if x <= 0.5 else BAND['no']})"
    )
    # A12
    med = rs.a(c2).q("h:opts|builder", 0.5)
    ch = rs.a("place/bump/space/mirror/4p").hist.get("h:chain", {})
    cm = sum(k * v for k, v in ch.items()) / max(1, sum(ch.values())) if ch else float("nan")
    L.append(
        f"A12 median options per scoring decision (2p) = {f(med, 0)} (<=15: {BAND['ok'] if med <= 15 else BAND['no']}); mean bump chain (4p) = {f(cm, 2)} (<=1.5: {BAND['ok'] if cm <= 1.5 else BAND['no']})"
    )
    # A13
    parts = []
    for n in (2, 4):
        fair = 1 / n
        vals = {
            wk: rs.win(f"weak/per_die/1.0/{wk}/{n}p", wk)
            for wk in ("weak_pair", "weak_upper", "weak_chance")
        }
        bestv = max(vals.values())
        okb = abs(bestv - fair) <= 0.10
        okn = all(v <= fair + 0.10 for v in vals.values())
        parts.append(
            f"{n}p "
            + ", ".join(f"{k} {pct(v)}" for k, v in vals.items())
            + f" (best within fair+-10pp: {BAND['ok'] if okb else BAND['no']}; none > fair+10pp: {BAND['ok'] if okn else BAND['no']})"
        )
    L.append(
        "A13 default per_die/1.0: "
        + "; ".join(parts)
        + ". Full level_mode x level_scale grid in the weak table."
    )
    # A14
    parts = []
    for pl_ in ("share", "exclusive"):
        cid = f"place/{pl_}/space/mirror/4p"
        pk = rs.pickrate(cid, "builder", "turn_order")
        pw = rs.win(f"place/{pl_}/space/turnorder/4p", "space_turn_order")
        e = (rs.a(cid).mean("firstwin") - 0.25) * 100
        parts.append(
            f"{pl_} 4p: pick {pct(pk)} (8-35%: {inb(pk, 0.08, 0.35)}), space_turn_order win {pct(pw)} (40-60% at 2p below), first-actor edge {f(e, 2)}pp (<=+10: {BAND['ok'] if e <= 10 else BAND['no']})"
        )
    p2 = {
        pl_: rs.win(f"place/{pl_}/space/turnorder/2p", "space_turn_order")
        for pl_ in SPEC["options"]["placement"]
    }
    L.append(
        "A14 "
        + "; ".join(parts)
        + "; 2p space_turn_order win: "
        + ", ".join(f"{k} {pct(v)}" for k, v in p2.items())
        + f" (40-60%: {BAND['ok'] if all(0.4 <= v <= 0.6 for v in p2.values()) else BAND['no']})"
    )
    # A15
    d6, po = rs.a("dice/d6/mirror/2p"), rs.a("dice/d6+poly/mirror/2p")
    probes_ok = {}
    for ds in ("d6", "d6+poly"):
        ts = ["d6hi", "d6mid", "d6even", "d6odd"] + (["d8", "d12"] if ds != "d6" else [])
        probes_ok[ds] = [(t, rs.win(f"dice/{ds}/die_{t}/2p", f"die_{t}")) for t in ts]
    e1, e2 = (
        rs.entropy("dice/d6/mirror/2p", "builder"),
        rs.entropy("dice/d6+poly/mirror/2p", "builder"),
    )
    b1, b2 = d6.mean("box30|builder"), po.mean("box30|builder")
    s1, s2 = d6.sd("score|builder"), po.sd("score|builder")

    def rel(x, y):
        return abs(x - y) / y if y else float("nan")

    L.append(
        "A15 balance (die_set d6): "
        + ", ".join(f"{t} {pct(v, 0)}" for t, v in probes_ok["d6"])
        + "; (d6+poly): "
        + ", ".join(f"{t} {pct(v, 0)}" for t, v in probes_ok["d6+poly"])
        + f"; excitement d6 vs poly: box>=30 {pct(b1)} vs {pct(b2)} (rel diff {pct(rel(b1, b2))}), final sd {f(s1)} vs {f(s2)} (rel diff {pct(rel(s1, s2))}), add-die entropy {f(e1, 3)} vs {f(e2, 3)} (d6 >= 0.6: {BAND['ok'] if e1 >= 0.6 else BAND['no']}); within 10% rel: {BAND['ok'] if max(rel(b1, b2), rel(s1, s2)) <= 0.10 else BAND['no']}"
    )
    # A16
    parts = []
    for pl_ in SPEC["options"]["placement"]:
        cid = f"place/{pl_}/space/mirror/4p"
        a = rs.a(cid)
        wp = rs.winpos(cid)
        a6 = all(0.20 <= x <= 0.30 for x in wp)
        join = rs.kindrate(cid, "builder", "join")
        bl = a.mean("blocked|builder")
        bm = a.cnt["bumped|builder"] / max(1, a.cnt["place|builder"])
        if pl_ == "share":
            a8 = join >= 0.20 or bl >= 0.10
        elif pl_ == "exclusive":
            a8 = bl >= 0.20
        else:
            a8 = (
                bl >= 0.10 or bm >= 0.10
            )  # plan gives no bump criterion; share-style test with bumped rate used
        a12 = a.q("h:opts|builder", 0.5) <= 15
        ch = a.hist.get("h:chain", {})
        if pl_ == "bump" and ch:
            a12 = a12 and sum(k * v for k, v in ch.items()) / sum(ch.values()) <= 1.5
        pk = rs.pickrate(cid, "builder", "turn_order")
        pw = rs.win(f"place/{pl_}/space/turnorder/4p", "space_turn_order")
        e = (a.mean("firstwin") - 0.25) * 100
        a14 = (
            0.08 <= pk <= 0.35
            and 0.40 <= rs.win(f"place/{pl_}/space/turnorder/2p", "space_turn_order") <= 0.60
            and e <= 10
        )
        parts.append(
            f"{pl_}: A6 {BAND['ok'] if a6 else BAND['no']}, A8 {BAND['ok'] if a8 else BAND['no']}, A12 {BAND['ok'] if a12 else BAND['no']}, A14 {BAND['ok'] if a14 else BAND['no']}"
        )
        _ = pw
    L.append("A16 (4p, order=space) " + "; ".join(parts))
    return L

"""Play games with bots and collect per-game observations. Pure given (config, seed)."""

from __future__ import annotations

import random
import time
from collections import Counter, defaultdict

from engine import game as g
from engine.bots import BOTS
from engine.bots import scripted as sb
from engine.game import CARDS, CATS, DICE, JOKERS, ROUNDS, SPEC

HEAVY_EVERY = 4  # option-count / max-box stats on every 4th game only (cost)
TAGS = ("small", "kinds", "straights", "upper")
SYNERGY_DICE = {"wild_ones": ("d6odd", 2), "big_family": ("d6even", 3), "kinfolk": ("d6even", 3)}
PULL_KEYS = ("upgrade_pull", *(f"card:{c}" for c in CARDS if c.startswith("long_arms")))


def _zero() -> list:
    return [0, 0.0, 0.0]


class Agg:
    """Mergeable accumulator: obs (n,sum,sumsq), cnt, hist."""

    def __init__(self) -> None:
        self.games = 0
        self.obs: dict = defaultdict(_zero)
        self.cnt: Counter = Counter()
        self.hist: dict = defaultdict(Counter)

    def o(self, key: str, v: float) -> None:
        a = self.obs[key]
        a[0] += 1
        a[1] += v
        a[2] += v * v

    def merge(self, other: Agg) -> None:
        self.games += other.games
        for k, (n, s, ss) in other.obs.items():
            a = self.obs[k]
            a[0] += n
            a[1] += s
            a[2] += ss
        self.cnt.update(other.cnt)
        for k, h in other.hist.items():
            self.hist[k].update(h)

    # read side
    def mean(self, key: str) -> float:
        a = self.obs.get(key)
        return a[1] / a[0] if a and a[0] else float("nan")

    def n(self, key: str) -> int:
        a = self.obs.get(key)
        return a[0] if a else 0

    def sd(self, key: str) -> float:
        a = self.obs.get(key)
        if not a or a[0] < 2:
            return float("nan")
        m = a[1] / a[0]
        return max(0.0, (a[2] / a[0] - m * m) * a[0] / (a[0] - 1)) ** 0.5

    def ci(self, key: str) -> float:
        a = self.obs.get(key)
        if not a or a[0] < 2:
            return float("nan")
        return 1.96 * self.sd(key) / a[0] ** 0.5

    def q(self, key: str, p: float) -> float:
        h = self.hist.get(key)
        if not h:
            return float("nan")
        tot = sum(h.values())
        acc = 0
        for v in sorted(h):
            acc += h[v]
            if acc >= p * tot:
                return v
        return max(h)

    def hmean(self, key: str) -> float:
        h = self.hist.get(key)
        if not h:
            return float("nan")
        return sum(k * v for k, v in h.items()) / sum(h.values())


def _pool(p) -> list:
    return list(p.current + p.nxt + tuple(t for t, _ in p.action))


def _cos(a: list, b: list) -> float:
    na = sum(x * x for x in a) ** 0.5
    nb = sum(x * x for x in b) ** 0.5
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb) if na and nb else 0.0


def play(n: int, names: list, opts: dict, seed: int, heavy: bool, agg: Agg) -> tuple:
    rng = random.Random(seed)
    gifts = {i: sb.GIFTS[nm] for i, nm in enumerate(names) if nm in sb.GIFTS}
    s = g.new_game(n, rng, opts, gifts or None)
    cfg = s.cfg
    bots = [BOTS[nm]() for nm in names]
    last_round = 0
    chips_peak = 0
    pool_peak = [0] * n
    type_peak: dict = defaultdict(int)
    leaders: list = []
    at7 = None
    init_order = s.order
    jk7 = None
    intent: list = []
    while not g.is_over(s):
        seat = g.current(s)
        bot = bots[seat]
        ph = s.phase
        nm = names[seat]
        legal = g.legal(s) if (ph == "pull" or nm == "random") else None
        if heavy and ph == "score" and nm != "random":
            p = s.players[seat]
            f = g.fx(p.jokers)
            vals = [v for _, v in p.hand]
            mx = 0
            nopt = 0
            nbox = 0
            kmax = 0
            for c in CATS:
                if g.open_boxes(p, c) > 0:
                    nopt += 1
                    ops = g.score_options(c, vals, f.wild)
                    nbox += bool(ops)
                    nopt += len(ops)
                    if ops and g.CAT[c]["commit"] == "kickers":
                        ls = [len(k) for k in ops]
                        kmax = max(kmax, max(ls) - min(ls))
                    for commit, base in ops.items():
                        mx = max(mx, g.points(f, c, commit, base, len(vals) - len(commit)))
            a = bot.choose(s, legal, rng)
            if a[0] in ("score", "scratch"):
                pts = g.action_points(s, a)
                agg.o(f"notmax|{nm}", float(pts < mx))
                agg.hist[f"h:opts|{nm}"][nopt] += 1
                agg.hist[f"h:boxes|{nm}"][nbox] += 1
                agg.hist[f"h:kick|{nm}"][kmax] += 1
        else:
            a = bot.choose(s, legal, rng)
        if ph == "place":
            info = getattr(bot, "info", None)
            if info is not None:
                agg.cnt[f"dec|{nm}"] += 1
                agg.cnt[f"targets2|{nm}"] += int(info["targets2"])
                if info["key"]:
                    agg.cnt[f"stk|{nm}"] += 1
                    agg.cnt[f"filler|{nm}"] += int(info["filler"])
                bot.info = None
        evs = getattr(bot, "events", None)
        if evs:
            agg.cnt[f"snipe|{nm}"] += len(evs)
            evs.clear()
        s = g.apply(s, a, rng)
        if s.round != last_round or g.is_over(s):
            last_round = s.round
            sc = g.scores(s)
            top = max(sc)
            leaders.append(sc.index(top) if sc.count(top) == 1 else -1)
            if s.round == 7:
                at7 = leaders[-1]
                cnts = [len(p.jokers) for p in s.players]
                mxj = max(cnts)
                jk7 = cnts.index(mxj) if cnts.count(mxj) == 1 else -1
                intent = [_intent(p) for p in s.players]
            chips_peak = max(chips_peak, sum(p.chips for p in s.players))
            tc: Counter = Counter()
            for i, p in enumerate(s.players):
                pool_peak[i] = max(pool_peak[i], g.pool_size(p))
                tc.update(_pool(p))
            for t, k in tc.items():
                type_peak[t] = max(type_peak[t], k)

    sc = g.scores(s)
    top = max(sc)
    winners = [i for i, x in enumerate(sc) if x == top]
    win = [(1.0 / len(winners) if i in winners else 0.0) for i in range(n)]
    agg.games += 1
    agg.hist["h:chips"][chips_peak] += 1
    tagpts = [Counter() for _ in range(n)]
    srcs = [[0.0] * (len(CATS) + 2) for _ in range(n)]
    scored_j = [set() for _ in range(n)]
    for i in range(n):
        nm = names[i]
        pl = s.players[i]
        agg.o(f"score|{nm}", sc[i])
        agg.o(f"win|{nm}", win[i])
        agg.o(f"winpos|{init_order.index(i)}", win[i])
        agg.o(f"pool|{nm}", pool_peak[i])
        agg.hist[f"h:pool|{nm}"][pool_peak[i]] += 1
        comp = Counter(_pool(pl))
        for t in DICE:
            if t != "d6":
                agg.hist[f"h:ptype|{nm}|{t}"][comp[t]] += 1
        thr, bpts = g.ub_rule(pl)
        bon = bpts if pl.upper >= thr else 0
        agg.o(f"upperbonus|{nm}", float(bon > 0))
        srcs[i][len(CATS)] = bon
        srcs[i][len(CATS) + 1] = pl.bonus
        ld = g.fx(pl.jokers).ladder
        if ld and bon:
            tagpts[i]["upper"] += max(
                0, bon - (SPEC["upper_bonus"]["points"] if pl.upper >= 63 else 0)
            )
        agg.cnt[f"pg|{nm}"] += 1
        agg.cnt[f"cash|{nm}"] += pl.bonus
    for t, k in type_peak.items():
        if t != "d6":
            agg.hist[f"h:supply|{t}"][k] += 1
    if n > 1:
        if at7 is not None and at7 >= 0:
            agg.o("lead7win", win[at7])
        if jk7 is not None and jk7 >= 0:
            agg.o("jk7win", win[jk7])
        seq = [x for x in leaders if x >= 0]
        agg.o("leadchg", sum(1 for a, b in zip(seq, seq[1:], strict=False) if a != b))

    reveal_prev: set = set()
    turns: Counter = Counter()
    stacks: Counter = Counter()
    round_turns: Counter = Counter()
    round_bumps: Counter = Counter()
    first_buyer: dict = {}
    bought_games: set = set()
    acq_round: dict = {}
    first: dict = {}  # seat -> (round, [kinds in log order]) of its first acquisition round
    pull_seen = [False] * n

    def acquired(seat: int, rnd: int, kind: str) -> None:
        f0 = first.get(seat)
        if f0 is None:
            first[seat] = (rnd, [kind])
        elif f0[0] == rnd:
            f0[1].append(kind)

    for ev in s.log:
        k = ev[0]
        if k == "round":
            if n > 1 and ev[1] > 0:
                agg.o("firstwin", win[ev[2][0]])
                agg.o("lastwin", win[ev[2][-1]])
        elif k == "row":
            cur = set(ev[2])
            for j in cur - reveal_prev:
                agg.cnt[f"reveal|{j}"] += 1
            reveal_prev = cur
        elif k == "held":
            for i in range(n):
                agg.o(f"held|{names[i]}|{ev[1]}", ev[2][i])
        elif k == "pull":
            agg.o(f"pulllvl|{names[ev[1]]}|{ev[2]}", ev[4])
            if ev[2] == ROUNDS - 1:
                agg.o(f"pullmax|{names[ev[1]]}", float(ev[5]))
        elif k == "pullup":
            acquired(ev[1], ev[2], "pull")
            agg.cnt[f"pullbuy|{names[ev[1]]}"] += 1
            pull_seen[ev[1]] = True
        elif k == "score":
            _, seat, rnd, cat, pts, ncom, bid, nleft, scr, att = ev
            nm = names[seat]
            agg.cnt[f"catn|{nm}|{cat}"] += 1
            agg.cnt[f"cathit|{nm}|{cat}"] += int(pts > 0)
            agg.cnt[f"catpts|{nm}|{cat}"] += pts
            agg.cnt[f"scratch|{nm}"] += int(scr > 0)
            agg.cnt[f"forced|{nm}"] += int(scr == 2)
            agg.cnt[f"volscratch|{nm}"] += int(scr == 1)
            if scr:
                agg.cnt[f"scrkept|{nm}"] += nleft
                agg.hist[f"h:scrkept|{nm}"][nleft] += 1
            agg.o(f"act|{nm}", float(nleft > 0))
            agg.o(f"box30|{nm}", float(pts >= 30))
            if nleft:
                agg.hist[f"h:bid|{nm}"][bid] += 1
            agg.hist[f"h:jchg|{nm}"][len({j for j, _ in att})] += 1
            srcs[seat][g.CIDX[cat]] += pts
            for jid, d in att:
                scored_j[seat].add(jid)
                if d > 0:
                    tagpts[seat][JOKERS[jid]["tag"]] += d
        elif k == "place":
            _, seat, rnd, key, bid, nd, kind, nst = ev
            nm = names[seat]
            name = g._name(key)
            agg.cnt[f"place|{nm}"] += 1
            agg.cnt[f"pick|{nm}|{name}"] += 1
            agg.cnt[f"kind|{nm}|{kind}"] += 1
            if not g.is_shared(cfg, name):
                agg.cnt[f"excl|{nm}"] += 1
            if key in PULL_KEYS:
                agg.cnt[f"pullplace|{nm}"] += 1
                agg.o(f"pullbid|{nm}", bid)
            agg.hist[f"h:dps|{nm}"][nd] += 1
            turns[(seat, rnd)] += 1
            stacks[(seat, rnd)] += 1
            round_turns[rnd] += 1
        elif k == "pass":
            agg.cnt[f"pass|{names[ev[1]]}"] += 1
            turns[(ev[1], ev[2])] += 1
            round_turns[ev[2]] += 1
        elif k == "bump":
            _, oseat, seat, rnd, key, obid, bid = ev
            agg.cnt[f"bumped|{names[oseat]}"] += 1
            round_bumps[rnd] += 1
            if key in PULL_KEYS:
                agg.cnt[f"pullbump|{names[oseat]}"] += 1
            if key.startswith("card:"):
                agg.cnt[f"cardbump|{names[oseat]}"] += 1
        elif k == "eff":
            nm = names[ev[1]]
            if ev[3] == "cash_in":
                agg.o(f"cashbid|{nm}", ev[4])
            elif ev[3] == "face_chip":
                acquired(ev[1], ev[2], "chip")
        elif k == "seatpick":
            _, seat, rnd, pos, nopen = ev
            nm = names[seat]
            agg.cnt[f"seatpicks|{nm}"] += 1
            agg.cnt[f"seatpos|{nm}|{pos}"] += 1
            if nopen > 1:
                agg.cnt[f"seatfree|{nm}"] += 1
                agg.cnt[f"seatfirst|{nm}"] += int(pos == 0)
        elif k == "res":
            _, seat, rnd, sp, bid, info = ev
            if sp == "add_die":
                agg.cnt[f"adddie|{names[seat]}|{info}"] += 1
                acquired(seat, rnd, "die")
            elif sp == "remove_die":
                agg.cnt[f"remdie|{names[seat]}"] += 1
                acquired(seat, rnd, "remove")
        elif k == "addstock":
            agg.cnt["addres"] += 1
            for t in ev[3]:
                agg.cnt[f"stockout|{t}"] += 1
        elif k == "stockout":
            agg.cnt[f"stockout|{ev[3]}"] += 1
        elif k == "start":
            agg.cnt[f"acqn|{names[ev[1]]}"] += 1
        elif k == "acq":
            _, seat, rnd, cid, via, disc, bid = ev
            nm = names[seat]
            agg.cnt[f"buy|{nm}"] += 1
            agg.cnt[f"buyvia|{nm}|{via}"] += 1
            if cid in CARDS:
                agg.cnt[f"consum|{nm}"] += 1
                eff = CARDS[cid]["effect"]
                ck = "pull" if "pull" in eff else ("die" if "gain_die" in eff else "remove")
                agg.cnt[f"consumkind|{nm}|{ck}"] += 1
                acquired(seat, rnd, ck)
            else:
                acq_round[(seat, cid)] = rnd
                agg.cnt[f"acqn|{nm}"] += 1
                agg.cnt[f"bought|{cid}"] += 1
                bought_games.add(cid)
                acquired(seat, rnd, "card")
            if disc:
                agg.cnt[f"swap|{nm}"] += 1
                if rnd - acq_round.get((seat, disc), -9) <= 1:
                    agg.cnt[f"denial|{nm}"] += 1
            if rnd not in first_buyer:
                first_buyer[rnd] = seat
        elif k == "shopbuy":
            _, seat, rnd, cid, bid, nrow = ev
            nm = names[seat]
            agg.cnt[f"shopbuyers|{nm}"] += 1
            agg.cnt[f"shopnone|{nm}"] += int(not cid)
            agg.cnt[f"shopbuyers_r|{rnd}"] += 1
        elif k == "rowshort":
            agg.cnt["rowshort"] += 1
        elif k == "rotate":
            agg.cnt["rotate"] += 1
    for j in bought_games:
        agg.cnt[f"boughtgame|{j}"] += 1
    agg.cnt["games_total"] += 1
    agg.cnt["rounds_total"] += ROUNDS
    for r_, t_ in round_turns.items():
        agg.o(f"rturns|{n}", t_)
        agg.o(f"rbump|{n}", round_bumps[r_])
    for seat in range(n):
        nm = names[seat]
        for r_ in range(ROUNDS):
            if (seat, r_) in turns:
                agg.o(f"pturns|{nm}", turns[(seat, r_)])
                agg.hist[f"h:pturns|{nm}"][turns[(seat, r_)]] += 1
            if stacks.get((seat, r_), 0) or (seat, r_) in turns:
                agg.o(f"stacks|{nm}", stacks.get((seat, r_), 0))
                agg.o(f"multi|{nm}", float(stacks.get((seat, r_), 0) >= 2))
        f0 = first.get(seat)
        if f0 is None:
            agg.cnt[f"first|{nm}|none"] += 1
        else:
            agg.cnt[f"first|{nm}|{f0[1][0]}"] += 1
            agg.cnt[f"firstround|{nm}|pull"] += int("pull" in f0[1])
            agg.o(f"firstrnd|{nm}", f0[0])
        agg.o(f"pullany|{nm}", float(pull_seen[seat]))
    for seat in first_buyer.values():
        agg.o("firstbuyer", win[seat])
    # jokers at end, archetypes, combos
    arch = []
    for i in range(n):
        nm = names[i]
        pl = s.players[i]
        tp = {t: tagpts[i][t] for t in TAGS}
        top_pts = max(tp.values())
        if top_pts <= 0:
            lab = "none"
        else:
            cands = [t for t in TAGS if tp[t] == top_pts]
            lab = max(cands, key=lambda t: sum(1 for j in pl.jokers if JOKERS[j]["tag"] == t))
        arch.append(lab)
        agg.cnt[f"arch|{nm}|{lab}"] += 1
        agg.o(f"archwin|{nm}|{lab}", win[i])
        il = intent[i] if intent else "none"
        agg.cnt[f"intent|{nm}|{il}"] += 1
        agg.o(f"intentwin|{nm}|{il}", win[i])
        for j in pl.jokers:
            agg.o(f"holdwin|{j}", win[i])
        held = pl.jokers
        combo = any(sb.is_combo(a_, b_) for ai, a_ in enumerate(held) for b_ in held[ai + 1 :])
        agg.o(f"combo|{nm}", float(combo))
        agg.o("combowin" if combo else "nocombowin", win[i])
        comp = Counter(_pool(pl))
        syn = any(
            j in SYNERGY_DICE and comp[SYNERGY_DICE[j][0]] >= SYNERGY_DICE[j][1] for j in held
        )
        syn = syn or (any(j in ("big_family", "kinfolk") for j in held) and comp["d6odd"] >= 3)
        agg.o(f"dsyn|{nm}", float(syn))
        agg.o("dsynwin" if syn else "nodsynwin", win[i])
        agg.o(f"jcount|{nm}", len(pl.jokers))
    if n > 1:
        for tag_, labs_ in (("", intent), ("_p", arch)):
            labs = [a_ for a_ in labs_ if a_ != "none"]
            agg.o(f"distinct{tag_}", len(set(labs)))
            agg.o(f"allsame{tag_}", float(len(labs) == n and len(set(labs)) == 1))
        cs = [_cos(srcs[a_], srcs[b_]) for a_ in range(n) for b_ in range(a_ + 1, n)]
        agg.o("cos", sum(cs) / len(cs))
    return sc, win


def _intent(p) -> str:
    """Archetype by intent: tag of the highest-V held joker (flex excluded), else none."""
    best, bv = "none", -1.0
    for j in p.jokers:
        tg = JOKERS[j]["tag"]
        v = sb.PRIOR.get(j, 0.0)
        if tg != "flex" and v > bv:
            best, bv = tg, v
    return best


def run_chunk(task: tuple) -> tuple:
    """task = (cfg_id, n, names, opts, g0, g1, seed0[, priors[, core]]) -> (cfg_id, Agg, rows).

    priors / core overwrite the new-core joker values and scoring weights (bots/scripted.py) in
    this worker; the frozen 003 bots keep their own tables.
    """
    cid, n, names, opts, g0, g1, seed0 = task[:7]
    if len(task) > 7 and task[7]:
        sb.PRIOR.update(task[7])
    if len(task) > 8 and task[8]:
        sb.CORE.update(task[8])
    agg = Agg()
    rows = []
    t0 = time.time()
    for gi in range(g0, g1):
        rot = gi % n
        nm = names[rot:] + names[:rot]  # seat swap
        sd = seed0 + gi
        sc, win = play(n, nm, opts, sd, gi % HEAVY_EVERY == 0, agg)
        rows.append((cid, gi, sd, "|".join(nm), *sc))
    agg.cnt["ms"] += int(1000 * (time.time() - t0))
    return cid, agg, rows

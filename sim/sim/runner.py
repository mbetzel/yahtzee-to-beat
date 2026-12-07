"""Play games with bots and collect per-game observations. Pure given (config, seed)."""

from __future__ import annotations

import random
import time
from collections import Counter, defaultdict

from engine import game as g
from engine.bots import BOTS
from engine.bots import scripted as sb
from engine.game import CARDS, CATS, ROUNDS

HEAVY_EVERY = 4  # option-count / max-box stats on every 4th game only (cost)
DICE_KEYS = ("gain_die", *(f"card:{c}" for c in CARDS if c.startswith("long_arms")))
DD_CATS = ("two_pair", "low_ball")  # double-duty boxes (to_action)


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


def play(n: int, names: list, opts: dict, seed: int, heavy: bool, agg: Agg) -> tuple:
    rng = random.Random(seed)
    gifts = {i: sb.GIFTS[nm] for i, nm in enumerate(names) if nm in sb.GIFTS}
    s = g.new_game(n, rng, opts, gifts or None)
    cfg = s.cfg
    bots = [BOTS[nm]() for nm in names]
    chips_peak = 0
    last_round = 0
    chips_pl = [0] * n  # per-player chip peak
    dice_pk = [p.dice for p in s.players]
    spent = [0] * n
    spent2 = [0] * n
    ever = [set(p.jokers) for p in s.players]  # jokers held at any time (starting joker, gifts)
    init_order = s.order
    while not g.is_over(s):
        seat = g.current(s)
        bot = bots[seat]
        ph = s.phase
        nm = names[seat]
        legal = g.legal(s) if nm == "random" else None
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
                        mx = max(mx, g.points(f, c, commit, base, g.n_action(c, commit, len(vals))))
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
        if a[0] == "chip":
            spent[seat] += 1
            spent2[seat] += int(abs(a[2]) == 2)
        elif a[0] == "loophole":
            agg.cnt[f"loop|{nm}"] += 1
            agg.o(f"loopround|{nm}", s.round)
            agg.o(f"loopbonus|{nm}", float(a[2] in g.UPPER))
            agg.cnt[f"looprule|{nm}|{a[1]}>{a[2]}"] += 1
            lg = getattr(bot, "loop_gains", None)
            if lg:
                agg.o(f"loopgain|{nm}", lg.pop())
            agg.o(f"looppts|{nm}", float(g.action_points(s, a)))
        s = g.apply(s, a, rng)
        if ph in ("draft", "resolve") or a[0] == "take":
            for i, p in enumerate(s.players):
                ever[i].update(p.jokers)
        if s.round != last_round or g.is_over(s):
            last_round = s.round
            chips_peak = max(chips_peak, sum(p.chips for p in s.players))
            for i, p in enumerate(s.players):
                chips_pl[i] = max(chips_pl[i], p.chips)
                dice_pk[i] = max(dice_pk[i], p.dice)

    sc = g.scores(s)
    top = max(sc)
    winners = [i for i, x in enumerate(sc) if x == top]
    win = [(1.0 / len(winners) if i in winners else 0.0) for i in range(n)]
    agg.games += 1
    agg.hist["h:chips"][chips_peak] += 1
    for i in range(n):
        nm = names[i]
        pl = s.players[i]
        agg.o(f"score|{nm}", sc[i])
        agg.o(f"win|{nm}", win[i])
        agg.o(f"winpos|{init_order.index(i)}", win[i])
        agg.o(f"chipsspent|{nm}", spent[i])
        agg.o(f"chipsgain|{nm}", spent[i] + pl.chips)
        agg.o(f"chips2|{nm}", spent2[i])
        agg.hist[f"h:chipp|{nm}"][chips_pl[i]] += 1
        agg.hist[f"h:dicemax|{nm}"][dice_pk[i]] += 1
        agg.o(f"upperbonus|{nm}", float(pl.upper >= g.ub_rule(pl)[0]))
        agg.o(f"zeros|{nm}", pl.zeros)
        agg.o(f"loopuse|{nm}", pl.loopholed)
        if "silver_lining" in pl.jokers:
            agg.o(f"slbonus|{nm}", g.silver_bonus(pl))
            agg.o(f"slzeros|{nm}", pl.zeros)
        agg.cnt[f"pg|{nm}"] += 1
        agg.cnt[f"cash|{nm}"] += pl.bonus
        for j in ever[i] | set(pl.jokers):
            agg.cnt[f"holdgame|{nm}|{j}"] += 1
            agg.o(f"holdwin|{j}", win[i])
        agg.o(f"jcount|{nm}", len(pl.jokers))
    reveal_prev: set = set()
    turns: Counter = Counter()
    stacks: Counter = Counter()
    round_turns: Counter = Counter()
    round_bumps: Counter = Counter()
    bought_games: set = set()
    for ev in s.log:
        k = ev[0]
        if k == "row":
            cur = set(ev[2])
            for j in cur - reveal_prev:
                agg.cnt[f"reveal|{j}"] += 1
            reveal_prev = cur
        elif k == "dice":
            nm = names[ev[1]]
            agg.o(f"dicelvl|{nm}|{ev[2]}", ev[3])
            if ev[2] == ROUNDS - 1:
                agg.o(f"dice13|{nm}", ev[3])
                agg.o(f"atmax13|{nm}", float(ev[4]))
        elif k == "dieup":
            agg.cnt[f"dieup|{names[ev[1]]}"] += 1
        elif k == "score":
            seat, rnd, cat, pts, ncom, bid, nleft, scr, att, dd = ev[1:]
            nm = names[seat]
            agg.cnt[f"catn|{nm}|{cat}"] += 1
            agg.cnt[f"cathit|{nm}|{cat}"] += int(pts > 0)
            agg.cnt[f"catpts|{nm}|{cat}"] += pts
            agg.cnt[f"scratch|{nm}"] += int(scr > 0)
            agg.cnt[f"forced|{nm}"] += int(scr == 2)
            if scr:
                agg.hist[f"h:scrkept|{nm}"][nleft] += 1
            agg.o(f"act|{nm}", float(nleft > 0))
            if cat in DD_CATS and pts > 0:
                agg.o(f"ddpips|{nm}|{cat}", dd)
            agg.hist[f"h:jchg|{nm}"][len({j for j, _ in att})] += 1
        elif k == "place":
            _, seat, rnd, key, bid, nd, kind, nst = ev
            nm = names[seat]
            name = g._name(key)
            agg.cnt[f"place|{nm}"] += 1
            agg.cnt[f"pick|{nm}|{name}"] += 1
            agg.cnt[f"kind|{nm}|{kind}"] += 1
            if not g.is_shared(cfg, name):
                agg.cnt[f"excl|{nm}"] += 1
            if key in DICE_KEYS:
                agg.cnt[f"diceplace|{nm}"] += 1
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
        elif k == "eff":
            if ev[3] == "cash_in":
                agg.o(f"cashbid|{names[ev[1]]}", ev[4])
        elif k == "start":
            agg.cnt[f"acqn|{names[ev[1]]}"] += 1
        elif k == "acq":
            _, seat, rnd, cid, via, disc, bid = ev
            nm = names[seat]
            agg.cnt[f"buy|{nm}"] += 1
            if cid not in CARDS:
                agg.cnt[f"acqn|{nm}"] += 1
                agg.cnt[f"bought|{cid}"] += 1
                bought_games.add(cid)
    for j in bought_games:
        agg.cnt[f"boughtgame|{j}"] += 1
    agg.cnt["games_total"] += 1
    for r_, t_ in round_turns.items():
        agg.o(f"rturns|{n}", t_)
        agg.o(f"rbump|{n}", round_bumps[r_])
    for seat in range(n):
        nm = names[seat]
        for r_ in range(ROUNDS):
            if (seat, r_) in turns:
                agg.o(f"pturns|{nm}", turns[(seat, r_)])
                agg.hist[f"h:pturns|{nm}"][turns[(seat, r_)]] += 1
    return sc, win


def run_chunk(task: tuple) -> tuple:
    """task = (cfg_id, n, names, opts, g0, g1, seed0[, priors]) -> (cfg_id, Agg, rows).

    priors overwrite the joker values (bots/scripted.py PRIOR) in this worker.
    """
    cid, n, names, opts, g0, g1, seed0 = task[:7]
    if len(task) > 7 and task[7]:
        sb.PRIOR.update(task[7])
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

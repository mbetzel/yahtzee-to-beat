"""Play games with bots and collect per-game observations. Pure given (config, seed)."""

from __future__ import annotations

import random
from collections import Counter, defaultdict

from engine import game as g
from engine.bots import BOTS
from engine.game import CATS, DICE, ROUNDS, SPEC

HEAVY_EVERY = 4  # option-count / max-box stats on every 4th game only (cost)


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


def _pool(p) -> list:
    return list(p.current + p.nxt + tuple(t for t, _ in p.action))


def play(n: int, names: list, opts: dict, seed: int, heavy: bool, agg: Agg) -> tuple:
    rng = random.Random(seed)
    s = g.new_game(n, rng, opts)
    bots = [BOTS[nm]() for nm in names]
    last_round = 0
    chips_peak = [0] * n
    pool_peak = [0] * n
    type_peak: dict = defaultdict(int)
    leaders: list = []
    at7 = None
    init_order = s.order
    while not g.is_over(s):
        seat = g.current(s)
        bot = bots[seat]
        ph = s.phase
        lazy = ph == "hold" and getattr(bot, "lazy_hold", False)
        legal = None if lazy else g.legal(s)
        nm = names[seat]
        if heavy and ph == "score" and nm != "random":
            p = s.players[seat]
            vals = [v for _, v in p.hand]
            mx = 0
            nopt = 0
            for c in CATS:
                if g.open_boxes(p, c) > 0:
                    nopt += 1
                    for commit, base in g.score_options(c, vals).items():
                        nopt += 1
                        mx = max(mx, g.box_points(s.cfg, c, p.levels[g.CIDX[c]], base, len(commit)))
            a = bot.choose(s, legal, rng)
            if a[0] in ("score", "scratch"):
                pts = g.action_points(s, a)
                agg.o(f"notmax|{nm}", float(pts < mx))
                agg.hist[f"h:opts|{nm}"][nopt] += 1
        else:
            a = bot.choose(s, legal, rng)
        if ph == "place" and hasattr(bot, "pref"):
            agg.o(f"blocked|{nm}", float(bot.blocked))
            agg.o(f"pref|{nm}|{bot.pref}", 1.0)
        s = g.apply(s, a, rng)
        if s.round != last_round or g.is_over(s):
            last_round = s.round
            sc = g.scores(s)
            top = max(sc)
            leaders.append(sc.index(top) if sc.count(top) == 1 else -1)
            if s.round == 7:
                at7 = leaders[-1]
            for i, p in enumerate(s.players):
                chips_peak[i] = max(chips_peak[i], p.chips)
                pool_peak[i] = max(pool_peak[i], g.pool_size(p))
            tc: Counter = Counter()
            for p in s.players:
                tc.update(_pool(p))
            for t, k in tc.items():
                type_peak[t] = max(type_peak[t], k)

    sc = g.scores(s)
    top = max(sc)
    winners = [i for i, x in enumerate(sc) if x == top]
    win = [(1.0 / len(winners) if i in winners else 0.0) for i in range(n)]
    agg.games += 1
    for i in range(n):
        nm = names[i]
        agg.o(f"score|{nm}", sc[i])
        agg.o(f"win|{nm}", win[i])
        agg.o(f"winpos|{init_order.index(i)}", win[i])
        agg.o(f"pool|{nm}", pool_peak[i])
        agg.hist[f"h:pool|{nm}"][pool_peak[i]] += 1
        agg.o(f"chips|{nm}", chips_peak[i])
        pl = s.players[i]
        comp = Counter(_pool(pl))
        for t in DICE:
            if t != "d6":
                agg.hist[f"h:ptype|{nm}|{t}"][comp[t]] += 1
        agg.o(f"upperbonus|{nm}", float(pl.upper >= SPEC["upper_bonus"]["threshold"]))
    for t, k in type_peak.items():
        if t != "d6":
            agg.hist[f"h:supply|{t}"][k] += 1
    if n > 1:
        # leader after 7 rounds wins; lead changes
        if at7 is not None and at7 >= 0:
            agg.o("lead7win", win[at7])
        seq = [x for x in leaders if x >= 0]
        agg.o("leadchg", sum(1 for a, b in zip(seq, seq[1:], strict=False) if a != b))
    for ev in s.log:
        k = ev[0]
        if k == "round":
            if n > 1 and ev[1] > 0:
                agg.o("firstwin", win[ev[2][0]])
        elif k == "pull":
            agg.o(f"pulllvl|{names[ev[1]]}|{ev[2]}", ev[4])
        elif k == "score":
            _, seat, rnd, cat, pts, ncom, bid, nleft, scr = ev
            nm = names[seat]
            agg.cnt[f"catn|{nm}|{cat}"] += 1
            agg.cnt[f"cathit|{nm}|{cat}"] += int(pts > 0)
            agg.cnt[f"catpts|{nm}|{cat}"] += pts
            agg.cnt[f"scratch|{nm}"] += int(scr)
            agg.o(f"act|{nm}", float(nleft > 0))
            agg.o(f"box30|{nm}", float(pts >= 30))
            if nleft:
                agg.hist[f"h:bid|{nm}"][bid] += 1
        elif k == "place":
            _, seat, rnd, sp, bid, kind = ev
            nm = names[seat]
            if kind == "pass":
                agg.cnt[f"pass|{nm}"] += 1
            else:
                agg.cnt[f"place|{nm}"] += 1
                agg.cnt[f"pick|{nm}|{sp}"] += 1
                agg.cnt[f"kind|{nm}|{kind}"] += 1
        elif k == "bump":
            for o in ev[2]:
                agg.cnt[f"bumped|{names[o]}"] += 1
        elif k == "chain":
            agg.hist["h:chain"][ev[1]] += 1
        elif k == "res":
            _, seat, rnd, sp, bid, info = ev
            nm = names[seat]
            if sp == "add_die":
                agg.cnt[f"adddie|{nm}|{info}"] += 1
            elif sp == "upgrade_combo":
                kd, cat = info.split(":")
                agg.cnt[f"{kd}|{nm}|{cat}"] += 1
        elif k == "eff":
            if ev[3] == "upgrade_pull":
                agg.cnt[f"pullbuy|{names[ev[1]]}"] += 1
    agg.cnt["player_games|*"] += 0
    for i in range(n):
        agg.cnt[f"pg|{names[i]}"] += 1
    return sc, win


def run_chunk(task: tuple) -> tuple:
    """task = (cfg_id, n, names, opts, g0, g1, seed0). Returns (cfg_id, Agg, rows)."""
    cid, n, names, opts, g0, g1, seed0 = task
    agg = Agg()
    rows = []
    for gi in range(g0, g1):
        rot = gi % n
        nm = names[rot:] + names[:rot]  # seat swap
        sd = seed0 + gi
        sc, win = play(n, nm, opts, sd, gi % HEAVY_EVERY == 0, agg)
        rows.append((cid, gi, sd, "|".join(nm), *sc))
    return cid, agg, rows


_ = ROUNDS

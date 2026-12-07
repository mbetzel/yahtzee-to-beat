"""Shared bot heuristics. Tunables live here, not in spec (they are not rules)."""

from __future__ import annotations

from collections import Counter
from functools import cache
from math import comb

from engine import game as g
from engine.game import CAT, CATS, DICE, ROUNDS, fx

# P(box hit) per targeted attempt by dice rolled (5 / 6 / 7); plan 002 M1 for the new boxes
P_HIT = {
    "three_kind": (0.85, 0.9, 0.95),
    "four_kind": (0.35, 0.5, 0.65),
    "full_house": (0.36, 0.5, 0.6),
    "small_straight": (0.62, 0.75, 0.85),
    "large_straight": (0.26, 0.4, 0.55),
    "yahtzee": (0.047, 0.158, 0.316),
    "two_pair": (0.73, 0.95, 0.99),  # plan 005 M3 (hold-the-pairs MC)
    "low_ball": (0.41, 0.70, 0.86),
    "six_kind": (0.0, 0.021, 0.081),
    "seven_kind": (0.0, 0.0, 0.009),
    "twin_triples": (0.0, 0.162, 0.423),
    "huge_straight": (0.0, 0.197, 0.437),
}
_TYP_BASE = {
    "two_pair": (20.3, 4), "three_kind": (16, 3.5), "four_kind": (18, 4.2), "chance": (21, 4.5)
}  # fmt: skip
UPPER_N = 2.5  # typical matching dice


def p_hit(cat: str, n: int) -> float:
    t = P_HIT.get(cat)
    return 1.0 if t is None else t[min(max(n, 5), 7) - 5]


def typ(cat: str) -> tuple:
    c = CAT[cat]
    if c["section"] == "upper":
        return c["face"] * UPPER_N, UPPER_N
    if cat in _TYP_BASE:
        return _TYP_BASE[cat]
    return float(c["score"]), {"small_straight": 4, "six_kind": 6, "seven_kind": 7}.get(cat, 5)


def adj(f, cat: str, base: float, nd: float, na: int = 2) -> float:
    """Typical box points after jokers (parity jokers fire half the time)."""
    k = max(1, round(nd))
    lo = g.points(f, cat, (2,) * k, int(base), na)
    hi = g.points(f, cat, (3,) * k, int(base), na)
    return (lo + hi) / 2


def est_cat(p, cat: str, n: int) -> float:
    return _est(p.jokers, cat, n)


@cache
def _est(jokers: tuple, cat: str, n: int) -> float:
    base, nd = typ(cat)
    return p_hit(cat, n) * adj(fx(jokers), cat, base, nd)


def weight(rnd: int) -> float:
    return max(0.0, (ROUNDS - 1 - rnd) / (ROUNDS - 1))


def mean_face(t: str) -> float:
    f = DICE[t]["faces"]
    return sum(f) / len(f)


def tail(m: int, n: int, q: float) -> float:
    """P(Binomial(n, q) >= m)."""
    if m <= 0:
        return 1.0
    if m > n:
        return 0.0
    return sum(comb(n, k) * q**k * (1 - q) ** (n - k) for k in range(m, n + 1))


def plan_hold(s, seat: int, lam: float, target_cats=None) -> tuple:
    """Pick dice to keep. Returns canonical hold index tuple."""
    p = s.players[seat]
    f = fx(p.jokers)
    hand = p.hand
    n = len(hand)
    vals = [v for _, v in hand]
    cnt = Counter(vals)
    rr = p.rolls_left
    wild = f.wild
    faces_by_type = [DICE[t]["faces"] for t, _ in hand]

    def pf(v: int) -> float:
        tot = 0.0
        for fc in faces_by_type:
            c = fc.count(v) + (fc.count(1) if wild and v != 1 else 0)
            tot += c / len(fc)
        return tot / n

    def qv(v: int) -> float:
        return 1 - (1 - pf(v)) ** rr

    best = (-1e18, ())
    distinct = sorted(cnt)
    for cat in CATS:
        if g.open_boxes(p, cat) <= 0 or (target_cats is not None and cat not in target_cats):
            continue
        c = CAT[cat]
        opp = lam * est_cat(p, cat, n) * (0.5 if g.open_boxes(p, cat) > 1 else 1.0)
        cands = []
        pat = c.get("pattern")
        x = c.get("x", 1)
        if c["commit"] == "matching":
            fc = c["face"]
            k = cnt[fc]
            e = k + (n - k) * qv(fc)
            cands.append((adj(f, cat, e * fc, e), [fc] * k))
        elif "run" in pat:
            L = pat["run"]
            for st in range(1, 7 - L + 1):
                win = range(st, st + L)
                have = [v for v in win if cnt[v]]
                m = L - len(have)
                free = n - len(have)
                if m > free:
                    continue
                pr = 1.0
                for v in win:
                    if not cnt[v]:
                        pr *= 1 - (1 - pf(v)) ** (free * rr) if rr else 0.0
                cands.append((pr * adj(f, cat, c["score"], L), have))
        elif "any" in pat:
            keep = [v for v in vals if v >= 4]
            e = sum(keep) + (5 - min(5, len(keep))) * (4.2 if rr else 0)
            cands.append((adj(f, cat, e, 5), keep))
        elif "count" in pat:
            lows = sorted(vals)[: pat["count"]]
            if len(lows) == pat["count"] and sum(lows) <= pat["max_sum"]:
                cands.append((adj(f, cat, c["score"], 5), lows))
            else:
                keep = [v for v in vals if v <= 2]
                q = sum(fc.count(1) + fc.count(2) for fc in faces_by_type) / (6 * max(1, n))
                m = pat["count"] - len(keep)
                pr = tail(m, max(0, n - len(keep)), 1 - (1 - q) ** rr) * 0.6
                cands.append((pr * adj(f, cat, c["score"], 5), keep))
        else:
            kind = pat["kind"]
            if len(kind) == 1:
                k0 = kind[0]
                for v in distinct:
                    keep = [v] * cnt[v] + ([1] * cnt[1] if wild and v != 1 else [])
                    k = len(keep)
                    pr = tail(k0 - k, n - k, qv(v))
                    if c["score"] == "sum":
                        base = (v * k0 + (3.5 * (5 - k0) * 0.5 if k0 > 2 else 0)) * x
                    else:
                        base = c["score"]
                    cands.append((pr * adj(f, cat, base, k0), keep))
            else:
                ordered = sorted(distinct, key=lambda v: (-cnt[v], -v))
                a = ordered[0]
                b = ordered[1] if len(ordered) > 1 else None
                ka, kb = kind
                cb = cnt[b] if b else 0
                m = max(0, ka - cnt[a]) + max(0, kb - cb)
                free = n - min(ka, cnt[a]) - min(kb, cb)
                pr = tail(m, free, min(1.0, 2 * (1 - (1 - 1 / 6) ** rr)))
                keep = [a] * min(ka, cnt[a]) + ([b] * min(kb, cb) if b else [])
                sv = c["score"] if isinstance(c["score"], int) else typ(cat)[0]
                cands.append((pr * adj(f, cat, sv, sum(kind)), keep))
        for val, keep in cands:
            val -= opp
            if val > best[0]:
                best = (val, keep)
    keep = best[1]
    want = Counter(keep)
    idxs = []
    for i, v in enumerate(vals):
        if want[v] > 0:
            want[v] -= 1
            idxs.append(i)
    return g.canon_hold(hand, idxs)

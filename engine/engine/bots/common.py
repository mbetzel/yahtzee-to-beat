"""Shared bot heuristics. Tunables live here, not in spec (they are not rules)."""

from __future__ import annotations

from collections import Counter
from math import comb

from engine import game as g
from engine.game import CAT, CATS, CIDX, DICE, ROUNDS

# rough per-category priors (M1/M2 in plan 001): P(hit) and typical (base, committed dice)
P_HIT = {
    "pair": 0.95,
    "two_pair": 0.55,
    "three_kind": 0.85,
    "four_kind": 0.35,
    "full_house": 0.36,
    "small_straight": 0.62,
    "large_straight": 0.26,
    "yahtzee": 0.05,
}
_TYP_BASE = {"pair": (10, 2), "two_pair": (15, 4), "three_kind": (16, 3.5), "four_kind": (18, 4.2)}
_TYP_BASE["chance"] = (21, 4.5)
UPPER_N = 2.5  # typical matching dice


def typ(cat: str) -> tuple:
    c = CAT[cat]
    if c["section"] == "upper":
        return c["face"] * UPPER_N, UPPER_N
    if cat in _TYP_BASE:
        return _TYP_BASE[cat]
    return float(c["score"]), 5 if cat not in ("small_straight",) else 4


def est_cat(cfg, cat: str, level: int) -> float:
    base, n = typ(cat)
    return P_HIT.get(cat, 1.0) * g.box_points_f(cfg, cat, level, base, n)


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
    cfg = s.cfg
    hand = p.hand
    n = len(hand)
    vals = [v for _, v in hand]
    cnt = Counter(vals)
    rr = p.rolls_left
    faces_by_type = [DICE[t]["faces"] for t, _ in hand]

    def pf(v: int) -> float:
        return sum(f.count(v) / len(f) for f in faces_by_type) / n

    def qv(v: int) -> float:
        return 1 - (1 - pf(v)) ** rr

    best = (-1e18, ())
    distinct = sorted(cnt)
    for cat in CATS:
        if g.open_boxes(p, cat) <= 0 or (target_cats is not None and cat not in target_cats):
            continue
        lvl = p.levels[CIDX[cat]]
        c = CAT[cat]
        opp = lam * est_cat(cfg, cat, lvl) * (0.5 if g.open_boxes(p, cat) > 1 else 1.0)
        cands = []  # (value, keep_values list)
        pat = c.get("pattern")
        if c["commit"] == "matching":
            f = c["face"]
            k = cnt[f]
            e = k + (n - k) * qv(f)
            cands.append((g.box_points_f(cfg, cat, lvl, e * f, e), [f] * k))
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
                pts = g.box_points_f(cfg, cat, lvl, c["score"], L)
                cands.append((pr * pts, have))
        elif "any" in pat:
            keep = [v for v in vals if v >= 4]
            e = sum(keep) + (5 - min(5, len(keep))) * (4.2 if rr else 0)
            cands.append((g.box_points_f(cfg, cat, lvl, e, 5), keep))
        else:
            kind = pat["kind"]
            if kind in ([2], [3], [4], [5]):
                k0 = kind[0]
                for v in distinct:
                    k = cnt[v]
                    pr = tail(k0 - k, n - k, qv(v))
                    if c["score"] == "sum":
                        base = v * k0 + (3.5 * (5 - k0) * 0.5 if k0 > 2 else 0)
                    else:
                        base = c["score"]
                    cands.append((pr * g.box_points_f(cfg, cat, lvl, base, k0), [v] * k))
            elif kind == [2, 2]:
                prs = [v for v in distinct if cnt[v] >= 2]
                if len(prs) >= 2:
                    a, b = prs[-1], prs[-2]
                    cands.append((g.box_points_f(cfg, cat, lvl, 2 * (a + b), 4), [a] * 2 + [b] * 2))
                elif prs:
                    a = prs[-1]
                    cands.append((0.35 * g.box_points_f(cfg, cat, lvl, 2 * a + 7, 4), [a] * cnt[a]))
            elif kind == [3, 2]:
                ordered = sorted(distinct, key=lambda v: (-cnt[v], -v))
                a = ordered[0]
                b = ordered[1] if len(ordered) > 1 else None
                kb = cnt[b] if b else 0
                m = max(0, 3 - cnt[a]) + max(0, 2 - kb)
                free = n - min(3, cnt[a]) - min(2, kb)
                pr = tail(m, free, min(1.0, 2 * (1 - (1 - 1 / 6) ** rr)))
                keep = [a] * min(3, cnt[a]) + ([b] * min(2, kb) if b else [])
                cands.append((pr * g.box_points_f(cfg, cat, lvl, c["score"], 5), keep))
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

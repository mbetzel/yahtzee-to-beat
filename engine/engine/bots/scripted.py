"""greedy, greedy+, builder, drafter, archetypes and probes. Deterministic given rng; no I/O."""

from __future__ import annotations

import random
from bisect import bisect_left
from collections import Counter

from engine import game as g
from engine.bots.common import est_cat, mean_face, plan_hold, weight
from engine.game import CATS, CONS, DICE, JOKERS, LIM, ROUNDS, SPEC, fx

PIP_VALUE = 0.4  # points-equivalent of one bid pip left over after scoring (capped)
PIP_CAP = 16
LAM = 0.7  # opportunity cost weight on a box's expected value
LAM_PIP = 0.3  # value of one pip when placing (best alternative use)
LAM_BUY = 0.5  # value of one pip spent on a purchase
ADD_V, CHIP_V, REMOVE_V, PULL_V, TURN_V, KEEP_V, TRIM_V = 9.0, 5.0, 6.0, 22.0, 1.0, 2.0, 4.0
DIE_W = {"d6hi": 2.0, "d6mid": 1.5, "d6even": 1.0, "d6odd": 0.5}
TIER = {"common": 1, "uncommon": 2, "rare": 3}

# M3 priors (plan 002), points per game when held from round 1. Overridden by calibration.
PRIOR: dict = {
    "second_wind": 30, "wild_ones": 25, "topsy": 10, "tinker": 20, "deep_pockets": 20,
    "small_fry": 20, "ladder": 20, "even_steven": 15, "odd_job": 15, "pocket_money": 25,
    "couples": 30, "low_ball": 15, "kinfolk": 20, "big_family": 20, "twin_triples": 20,
    "straight_shooter": 18, "huge_straight": 20, "long_run": 20, "long_arms": 14,
}  # fmt: skip
SIX_DICE = {"big_family", "twin_triples", "huge_straight"}
PAIRS = [
    ("wild_ones", "big_family"), ("wild_ones", "twin_triples"), ("deep_pockets", "big_family"),
    ("deep_pockets", "twin_triples"), ("deep_pockets", "huge_straight"),
    ("second_wind", "big_family"), ("second_wind", "huge_straight"), ("small_fry", "ladder"),
    ("odd_job", "low_ball"), ("pocket_money", "couples"), ("tinker", "huge_straight"),
    ("tinker", "long_run"),
]  # fmt: skip
COMBO_PAIRS = {frozenset(x) for x in PAIRS}


def is_combo(a: str, b: str) -> bool:
    ta, tb = JOKERS[a]["tag"], JOKERS[b]["tag"]
    return (ta == tb and ta != "flex") or frozenset((a, b)) in COMBO_PAIRS


def subset_sums(vals: list) -> dict:
    """{pip sum: (dice count, mask)} keeping the fewest dice per sum."""
    n = len(vals)
    tot = [0] * (1 << n)
    cnt = [0] * (1 << n)
    best: dict = {}
    for m in range(1, 1 << n):
        low = m & -m
        j = low.bit_length() - 1
        pm = m ^ low
        tot[m] = tot[pm] + vals[j]
        cnt[m] = cnt[pm] + 1
        b = best.get(tot[m])
        if b is None or cnt[m] < b[0]:
            best[tot[m]] = (cnt[m], m)
    return best


def mask_idxs(mask: int) -> tuple:
    return tuple(i for i in range(mask.bit_length()) if mask >> i & 1)


def canon(hand: tuple, mask: int) -> tuple:
    """Index tuple for the dice in `mask`, as g.legal() lists it (lowest indices per kind)."""
    return g.canon_hold(hand, mask_idxs(mask))


class Greedy:
    name = "greedy"
    lam = 0.0
    kappa = 0.0
    use_chips = True
    bar: str | None = None
    lazy = True  # harness may pass legal=None except for score/pull

    def __init__(self) -> None:
        self.info: dict | None = None
        self.target = ""
        self.target_round = -1
        self.events: list = []
        self.top = (0.0, "")
        self.top_round = -1

    # ---- helpers
    def _barred(self, key: str) -> bool:
        return self.bar is not None and g._name(key) == self.bar

    def die_pref(self, t: str) -> float:
        return mean_face(t)

    def _pull_pref(self, legal):
        return max(legal, key=lambda a: sum(self.die_pref(t) for t in a[1]))

    def _bias(self, s, p, cat, pts, commit) -> float:
        return 0.0

    def _bid_value(self, s, p, bid: int) -> float:
        return 0.0

    def _opp(self, s, p, cat, n) -> float:
        return self.lam * est_cat(p, cat, n) * (0.5 if g.open_boxes(p, cat) > 1 else 1.0)

    def _eval_hand(self, s, p, hand):
        f = fx(p.jokers)
        vals = [v for _, v in hand]
        tot = sum(vals)
        n = len(vals)
        best, bv = None, -1e18
        w = weight(s.round)
        for c in CATS:
            if g.open_boxes(p, c) <= 0:
                continue
            opp = self._opp(s, p, c, n)
            v = -opp + self.kappa * w * self._bid_value(s, p, tot) + self._bias(s, p, c, 0, ())
            if self._scratch_ok(s, p) and v > bv:
                best, bv = ("scratch", c), v
            for commit, base in g.score_options(c, vals, f.wild).items():
                pts = g.points(f, c, commit, base, n - len(commit))
                v = (
                    pts
                    - opp
                    + self.kappa * w * self._bid_value(s, p, tot - sum(commit))
                    + self._bias(s, p, c, pts, commit)
                )
                if v > bv:
                    best, bv = ("score", c, commit), v
        return best, bv

    def _scratch_ok(self, s, p) -> bool:
        return True

    def _improve(self, s, p, base_val):
        """Best chip / flip action that raises the best score value, or None."""
        best, gain = None, 2.0
        cands = []
        seen = set()
        for i, d in enumerate(p.hand):
            if d in seen:
                continue
            seen.add(d)
            if p.chips > 0 and self.use_chips:
                fc = DICE[d[0]]["faces"]
                for dl in (1, -1):
                    if min(fc) <= d[1] + dl <= max(fc):
                        cands.append((("chip", i, dl), (d[0], d[1] + dl), i))
            if p.flips_left > 0 and g.opposite(*d) != d[1]:
                cands.append((("flip", i), (d[0], g.opposite(*d)), i))
        for act, nd, i in cands:
            hand = p.hand[:i] + (nd,) + p.hand[i + 1 :]
            _, v2 = self._eval_hand(s, p, hand)
            if v2 - base_val > gain:
                best, gain = act, v2 - base_val
        return best

    # ---- decisions
    def choose(self, s, legal, rng: random.Random):
        seat = g.current(s)
        p = s.players[seat]
        ph = s.phase
        if ph == "draft":
            return ("keep", max(p.dealt, key=lambda j: self.jv(s, p, j, 0)))
        if ph == "pull":
            return self._pull_pref(legal or g.legal(s))
        if ph == "hold":
            return ("hold", plan_hold(s, seat, self.lam, self._targets(s, p)))
        if ph == "score":
            best, bv = self._eval_hand(s, p, p.hand)
            if p.chips > 0 or p.flips_left > 0:
                c = self._improve(s, p, bv)
                if c:
                    return c
            return best
        if ph == "place":
            return self._place(s, seat, p)
        return self._resolve(s, seat, p, s.tasks[0])

    def _targets(self, s, p):
        return None

    # ---- joker values (greedy: tier)
    def jv(self, s, p, cid, disc) -> float:
        if cid in CONS:
            return 1.0
        return float(TIER[JOKERS[cid]["tier"]])

    def card_net(self, s, p, cid) -> tuple:
        """(net value, discard id) of acquiring cid now."""
        v = self.jv(s, p, cid, 0)
        if cid in CONS or len(p.jokers) < g.jokers_limit(s.cfg):
            return v, ""
        worst = min(p.jokers, key=lambda j: self.jv(s, p, j, 0))
        return v - self.jv(s, p, worst, 0), worst

    # ---- placement (greedy: fixed rank, minimal dice)
    RANK = ("shop", "card", "upgrade_pull", "add_die", "face_chip", "remove_die", "turn_order")

    def _place(self, s, seat, p):
        vals = [v for _, v in p.action]
        sums = subset_sums(vals)
        keys = sorted(sums)
        spaces = [(k, n) for k, n in g.open_spaces(s, seat) if not self._barred(k)]
        if s.cfg.shop_mode == "purchase" and s.cfg.jokers == "on" and not p.bought:
            if self.bar != "shop":
                b = self._buy(s, p, keys, sums)
                if b:
                    return b
        order = list(self.RANK) + [x for x in ("keep", "cash_in")]
        for nm in order:
            for key, need in spaces:
                if g._name(key) != nm:
                    continue
                if nm == "shop":
                    cid = self._best_affordable(s, p, sum(vals))
                    if not cid:
                        continue
                    need = max(need, g.card_cost(s.cfg, cid))
                elif nm == "card":
                    if self.card_net(s, p, key[5:])[0] <= 0:
                        continue
                elif nm == "remove_die" and not self._want_remove(p):
                    continue
                elif nm == "face_chip" and p.chips >= g.chips_cap(p):
                    continue
                elif nm == "upgrade_pull" and sum(vals) < need:
                    continue
                if nm == "cash_in":
                    return ("place", key, tuple(range(len(vals))))
                i = bisect_left(keys, max(need, 1))
                if i < len(keys):
                    return ("place", key, canon(p.action, sums[keys[i]][1]))
        return ("pass",)

    def _best_affordable(self, s, p, total):
        c = [x for x in s.row if g.card_cost(s.cfg, x) <= total and self.card_net(s, p, x)[0] > 0]
        return max(c, key=lambda x: self.card_net(s, p, x)[0]) if c else None

    def _buy(self, s, p, keys, sums):
        for cid in sorted(s.row, key=lambda x: -self.card_net(s, p, x)[0]):
            net, disc = self.card_net(s, p, cid)
            if net <= 0:
                continue
            cost = g.card_cost(s.cfg, cid)
            if s.cfg.purchase_pay == "all":
                if keys and keys[-1] >= cost:
                    return ("buy", cid, tuple(range(len(p.action))), disc)
                continue
            i = bisect_left(keys, cost)
            if i < len(keys):
                return ("buy", cid, canon(p.action, sums[keys[i]][1]), disc)
        return None

    def _want_remove(self, p) -> bool:
        pool = list(p.current + p.nxt + tuple(t for t, _ in p.action))
        return (
            sum(1 for t in pool if t != "d6") >= 2
            and "d6" in pool
            and len(pool) > LIM["pool_min"] + 1
        )

    # ---- resolve tasks
    def _resolve(self, s, seat, p, t):
        kind = t[0]
        if kind == "keep":
            return ("keepdie", max(range(len(t[2])), key=lambda i: t[2][i][1]))
        if kind == "gain":
            legal = g.task_legal(s)
            if legal[0][0] == "skip":
                return legal[0]
            return ("gain", self._gain(s, p, {a[1] for a in legal}))
        if kind == "drop":
            return self._drop(s, p)
        if kind == "buy":
            best, bn, bd = None, 0.0, ""
            for cid in s.row:
                if g.card_cost(s.cfg, cid) <= t[2]:
                    n, d = self.card_net(s, p, cid)
                    if n > bn:
                        best, bn, bd = cid, n, d
            return ("buy", best, bd) if best else ("skip",)
        if kind == "take":
            n, d = self.card_net(s, p, t[2])
            return ("take", d) if n > 0 else ("skip",)
        if kind == "seat":
            return ("seat", self._seat(s, g.task_legal(s)))
        raise AssertionError(kind)

    def _seat(self, s, legal) -> int:
        return legal[0][1]

    def _gain(self, s, p, avail):
        for t in ("d6hi", "d6mid", "d6even", "d6odd", "d6"):
            if t in avail:
                return t
        return sorted(avail)[0]

    def _drop(self, s, p):
        pool = sorted(set(p.current + p.nxt), key=mean_face)
        return ("drop", pool[0])


class Builder(Greedy):
    name = "builder"
    lam = LAM
    kappa = 1.0
    rush = False
    scratcher = False
    tag: str | None = None  # archetype tag (arch_*)
    tag_mult = 2.0
    kappa_mult = 1.0
    gain_pref: tuple = ()
    upper_bias = 0.0
    remove_variants = False
    combos = False  # drafter extras
    denial = False

    def __init__(self) -> None:
        super().__init__()
        self.rl = 0.0

    # ---- scoring
    def _bid_value(self, s, p, bid: int) -> float:
        return PIP_VALUE * min(bid, PIP_CAP)

    def _bias(self, s, p, cat, pts, commit) -> float:
        b = 0.0
        if self.upper_bias and cat in g.UPPER:
            b += self.upper_bias
        return b

    def _eval_hand(self, s, p, hand):
        if self.scratcher and s.round < 4:
            n = len(hand)
            cs = [c for c in CATS if g.open_boxes(p, c) > 0]
            return ("scratch", min(cs, key=lambda c: est_cat(p, c, n))), 0.0
        k = self.kappa
        self.kappa = k * self.kappa_mult
        try:
            return super()._eval_hand(s, p, hand)
        finally:
            self.kappa = k

    # ---- joker values
    def arch_tag(self, s, p) -> str | None:
        if self.tag:
            return self.tag
        if not self.combos:
            return None
        tv: Counter = Counter()
        for j in p.jokers:
            t = JOKERS[j]["tag"]
            if t != "flex":
                tv[t] += PRIOR.get(j, 10)
        return max(tv, key=tv.get) if tv else None

    def jv(self, s, p, cid, disc) -> float:
        rl = max(0, ROUNDS - 1 - s.round) / ROUNDS
        if cid in CONS:
            eff = CONS[cid]["effect"]
            if "gain_die" in eff:
                t = eff["gain_die"]
                v = ADD_V * (1.3 if t in self.gain_pref[:1] else 1.0)
                return v * rl
            return TRIM_V * rl
        v = PRIOR[cid] * rl * (2.5 if self.rush and cid in ("long_arms", "deep_pockets") else 1.0)
        if cid in SIX_DICE:
            exp = g.pull_eff(p) + (
                0.8 if s.cfg.board == "spaces" and p.pull < LIM["pull_max"] else 0
            )
            v *= 0.25 + 0.75 * min(1.0, max(0.0, (exp - 5) / 2))
        tag = JOKERS[cid]["tag"]
        at = self.arch_tag(s, p)
        if at and tag == at:
            v *= self.tag_mult if self.tag else 1.5
        if self.combos:
            n = sum(1 for h in p.jokers if is_combo(cid, h))
            v *= 1 + 0.5 * n
        return v

    def card_net(self, s, p, cid) -> tuple:
        net, d = super().card_net(s, p, cid)
        if self.denial and s.cfg.n >= 3 and cid not in CONS and net > 0:
            best = 0.0
            for q in s.players:
                if q is not p and len(q.jokers) < g.jokers_limit(s.cfg) + 1:
                    best = max(best, self.jv(s, q, cid, 0))
            net += 0.2 * best
        return net, d

    # ---- weak-hand/archetype hooks
    def _targets(self, s, p):
        return None

    def die_pref(self, t: str) -> float:
        if self.gain_pref and t in self.gain_pref:
            return 10.0 - self.gain_pref.index(t)
        return mean_face(t)

    def _gain(self, s, p, avail):
        pool = Counter(p.current + p.nxt + tuple(t for t, _ in p.action))
        if self.gain_pref:
            for t in self.gain_pref:
                if t in avail and pool[t] < 5:
                    return t
        if self.combos:
            at = self.arch_tag(s, p)
            pref = {"small": ("d6odd",), "kinds": ("d6even", "d6odd"), "straights": ("d6mid",),
                    "upper": ("d6hi",)}.get(at, ())  # fmt: skip
            for t in pref:
                if t in avail and pool[t] < 5:
                    return t
        cands = [t for t in DIE_W if t in avail]
        if not cands:
            return sorted(avail)[0]
        return max(cands, key=lambda x: DIE_W[x] / (1 + pool[x]))

    def _want_remove(self, p) -> bool:
        pool = list(p.current + p.nxt + tuple(t for t, _ in p.action))
        if len(pool) <= LIM["pool_min"] + 1 or "d6" not in pool:
            return self.remove_variants and "d6" in pool and len(pool) > LIM["pool_min"]
        var = sum(1 for t in pool if t != "d6")
        return var >= 2 or (self.remove_variants and var >= 1)

    def _drop(self, s, p):
        types = set(p.current + p.nxt)
        if self.remove_variants:
            order = [t for t in types if t != "d6"]
            if order:
                return ("drop", min(order, key=mean_face))
        for t in ("d6", "d6odd"):
            if t in types:
                return ("drop", t)
        return ("drop", min(types, key=mean_face))

    def _seat(self, s, legal) -> int:
        return legal[0][1]

    # ---- placement core
    def _space_v(self, s, p, key, name, rlf, pool) -> float:
        cfg = s.cfg
        if name == "add_die":
            return ADD_V * rlf * (0.4 if pool >= 14 else 1.0)
        if name == "face_chip":
            return CHIP_V * rlf if p.chips < g.chips_cap(p) else 0.0
        if name == "remove_die":
            return REMOVE_V * rlf if self._want_remove(p) else 0.0
        if name == "upgrade_pull":
            if ROUNDS - 1 - s.round < 3:
                return 0.0
            return PULL_V * rlf * (3.0 if self.rush else 1.0)
        if name == "turn_order":
            return TURN_V + (0.6 if cfg.n >= 3 else 0.0)
        if name == "card":
            return max(0.0, self.card_net(s, p, key[5:])[0])
        return 0.0

    def _shop_val(self, s, seat, p, b: int, exclusive: bool) -> float:
        cfg = s.cfg
        vs = sorted(
            (self.card_net(s, p, c)[0] for c in s.row if g.card_cost(cfg, c) <= b), reverse=True
        )
        vs = [v for v in vs if v > 0]
        if not vs:
            return 0.0
        k = 1.0
        if exclusive:
            return vs[0]
        oi = {x: i for i, x in enumerate(s.order)}
        for sd, d in s.board.get("shop", ()):
            ob = g.dice_bid(d)
            if sd != seat and (ob > b or (ob == b and oi[sd] < oi[seat])):
                k += 1
        if self.combos:
            later = 0
            for o, q in enumerate(s.players):
                if o == seat or q.passed or not q.action:
                    continue
                if any(sd == o for sd, _ in s.board.get("shop", ())):
                    continue
                if g.dice_bid(q.action) > b:
                    later += 1
            k += 0.4 * later
        i = int(k) - 1
        if i >= len(vs):
            return 0.0
        fr = k - int(k)
        nxt = vs[i + 1] if i + 1 < len(vs) else 0.0
        return vs[i] * (1 - fr) + nxt * fr

    def _place(self, s, seat, p):
        cfg = s.cfg
        hand = p.action
        vals = [v for _, v in hand]
        sums = subset_sums(vals)
        keys = sorted(sums)
        tot = sum(vals)
        opp = max(
            [g.dice_bid(q.action) for o, q in enumerate(s.players) if o != seat and not q.passed]
            or [0]
        )
        rlf = max(0, ROUNDS - 1 - s.round) / ROUNDS
        pool = g.pool_size(p) + len(hand)
        if cfg.jokers == "on":
            if self.target_round != s.round:
                self.target_round = s.round
                aff = [c for c in s.row if g.card_cost(cfg, c) <= tot]
                self.target = max(aff, key=lambda c: self.card_net(s, p, c)[0], default="")
            elif (
                cfg.shop_mode == "purchase"
                and self.target
                and not p.bought
                and self.target not in s.row
            ):
                self.events.append(("snipe",))
                self.target = ""
        spaces = g.open_spaces(s, seat)
        has_cash = any(g._name(k) == "cash_in" for k, _ in spaces) and self.bar != "cash_in"
        lam_pip = max(LAM_PIP, 0.5) if has_cash else LAM_PIP  # cash in = outside option per pip
        cands: list = []  # (net, gross, action, key)
        gross_by_key: dict = {}

        def level(need: int):
            i = bisect_left(keys, max(need, 1))
            return keys[i] if i < len(keys) else None

        def pk(shared: bool, b: int) -> float:
            if shared or b > opp:
                return 1.0
            return max(0.35, min(1.0, 0.35 + 0.65 * b / (opp + 1)))

        for key, need in spaces:
            name = g._name(key)
            if self._barred(key) or name == "cash_in":
                continue
            shared = g.is_shared(cfg, name)
            if name == "keep":
                for d in sorted({v for v in vals if v >= need}):
                    b = level(d)
                    if b is None:
                        continue
                    gv = (KEEP_V + 0.7 * (d - 3.5)) * (rlf * 1.5)
                    m = sums[b][1]
                    cands.append(
                        (gv * pk(False, b) - lam_pip * b, gv, ("place", key, canon(hand, m)), key)
                    )
                continue
            bs = []
            if name == "shop":
                for c in s.row:
                    cost = max(g.card_cost(cfg, c), need)
                    b = level(cost)
                    if b is not None and b not in bs:
                        bs.append(b)
            else:
                b = level(need)
                if b is not None:
                    bs.append(b)
                    if not shared and b <= opp:
                        sf = level(opp + 1)
                        if sf is not None and sf != b:
                            bs.append(sf)
            for b in bs:
                if name == "shop":
                    gv = self._shop_val(s, seat, p, b, not shared)
                else:
                    gv = self._space_v(s, p, key, name, rlf, pool)
                if gv <= 0:
                    continue
                if name == "turn_order" and any(c for c in s.row if self.card_net(s, p, c)[0] > 5):
                    gv += 1.0
                net = gv * pk(shared, b) - lam_pip * b
                cands.append((net, gv, ("place", key, canon(hand, sums[b][1])), key))
                gross_by_key[key] = max(gross_by_key.get(key, 0.0), gv)
        buy = None
        if (
            cfg.shop_mode == "purchase"
            and cfg.jokers == "on"
            and not p.bought
            and self.bar != "shop"
        ):
            for c in s.row:
                n, d = self.card_net(s, p, c)
                if n <= 0:
                    continue
                cost = g.card_cost(cfg, c)
                if cfg.purchase_pay == "all":
                    if tot < cost:
                        continue
                    b, idxs = tot, tuple(range(len(hand)))
                else:
                    b = level(cost)
                    if b is None:
                        continue
                    idxs = canon(hand, sums[b][1])
                net = n - LAM_BUY * b
                gross_by_key["buy:" + c] = n
                if buy is None or net > buy[0]:
                    buy = (net, n, ("buy", c, idxs, d), "buy")
        if buy:
            cands.append(buy)
        self.info = None
        if cands:
            top_gross = max(gross_by_key.values()) if gross_by_key else 0.0
            targets = (
                sum(1 for v in gross_by_key.values() if v >= 0.5 * top_gross) if top_gross else 0
            )
            if self.top_round != s.round:
                self.top_round = s.round
                self.top = (
                    top_gross,
                    max(gross_by_key, key=gross_by_key.get) if gross_by_key else "",
                )
            best = max(cands, key=lambda c: c[0])
            if best[0] > 0.2:
                tv, tk = self.top
                held_other = bool(tk) and any(sd != seat for sd, _ in s.board.get(tk, ()))
                self.info = {
                    "filler": best[1] <= 0.25 * tv and held_other and tv > 0,
                    "targets2": targets >= 2,
                    "key": best[3],
                }
                return best[2]
            self.info = {"filler": False, "targets2": targets >= 2, "key": ""}
        for key, _need in g.open_spaces(s, seat):
            if g._name(key) == "cash_in" and not self._barred(key) and hand:
                return ("place", key, tuple(range(len(vals))))
        return ("pass",)

    def _resolve(self, s, seat, p, t):
        if t[0] == "buy":
            best, bn, bd = None, 0.0, ""
            for cid in s.row:
                if g.card_cost(s.cfg, cid) <= t[2]:
                    n, d = self.card_net(s, p, cid)
                    if n > bn:
                        best, bn, bd = cid, n, d
            if self.target and self.target not in s.row:
                self.events.append(("snipe",))
                self.target = ""
            return ("buy", best, bd) if best else ("skip",)
        return super()._resolve(s, seat, p, t)


class GreedyPlus(Builder):
    name = "greedy+"
    lam = 0.0
    kappa = 0.0

    def _bid_value(self, s, p, bid: int) -> float:
        return 0.0


class Drafter(Builder):
    name = "drafter"
    combos = True
    denial = True


def _variant(base: type, nm: str, **attrs) -> type:
    return type(nm, (base,), {"name": nm, **attrs})


ARCH = {
    "arch_small": dict(tag="small", kappa_mult=1.6, gain_pref=("d6odd",)),
    "arch_kinds": dict(tag="kinds", rush=True, gain_pref=("d6even", "d6odd")),
    "arch_straights": dict(tag="straights", rush=True, gain_pref=("d6mid",), remove_variants=True),
    "arch_upper": dict(tag="upper", upper_bias=3.0, gain_pref=("d6hi",)),
}
BUILDERS: dict = {
    "greedy": Greedy,
    "greedy+": GreedyPlus,
    "builder": Builder,
    "drafter": Drafter,
    "rush_pull": _variant(Drafter, "rush_pull", rush=True),
    "scratcher": _variant(Drafter, "scratcher", scratcher=True),
}
for _n, _a in ARCH.items():
    BUILDERS[_n] = _variant(Builder, _n, **_a)
for _sp in [*SPEC["spaces"], "card"]:
    BUILDERS[f"bar_{_sp}"] = _variant(Drafter, f"bar_{_sp}", bar=_sp)
for _d in DICE:
    if _d != "d6":
        BUILDERS[f"die_{_d}"] = _variant(Drafter, f"die_{_d}", gain_pref=(_d,))
for _j in SPEC["jokers"]:
    BUILDERS[f"gift_{_j}"] = _variant(Builder, f"gift_{_j}")

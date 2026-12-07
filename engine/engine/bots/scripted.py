"""greedy, greedy+, builder, drafter and gift probes. Deterministic given rng; no I/O."""

from __future__ import annotations

import random
from bisect import bisect_left
from collections import Counter

from engine import game as g
from engine.bots.common import est_cat, plan_hold, weight
from engine.game import CARDS, CATS, DICE, JOKERS, ROUNDS, SPEC, fx

PIP_VALUE = 0.4  # points-equivalent of one bid pip left over after scoring (capped); x core k
LAM = 0.7  # opportunity cost weight on a box's expected value
LAM_PIP = 0.3  # value of one pip when placing (best alternative use)
CHIP_V = 5.0
LOOP_MIN_GAIN = 10.0  # Loophole: use when the net gain over the best normal action is at least this
# Scoring core (plan 004 chosen rung, kept by plan 005): k = pip value multiplier, u = upper-box
# bias (points), c = pip cap. CORE is shared and mutable (tests / harness may overwrite in place).
CORE: dict = {"k": 2.0, "u": 3.0, "c": 24}
TIER = {"common": 1, "uncommon": 2, "rare": 3}

# Joker values V, points per game when held from round 1. "die" = value of owning one more die per
# remaining round (004 v_pull 3.87). Plan 004 calibrated values; the 5 jokers reworked in 0.5.0
# (loophole, silver_lining, low_ball, couples, tinker) start at the plan 005 model values and are
# overwritten in place by the harness (one calibration pass: V = gift delta, clip 2..60).
PRIOR: dict = {
    "loophole": 12.0, "silver_lining": 6.0, "low_ball": 10.0, "couples": 12.0, "tinker": 15.0,
    "wild_ones": 2.0, "topsy": 2.6, "deep_pockets": 18.2, "small_fry": 12.7, "ladder": 16.8,
    "even_steven": 8.8, "odd_job": 10.8, "pocket_money": 21.0, "kinfolk": 15.4,
    "big_family": 36.4, "twin_triples": 16.3, "straight_shooter": 16.3, "huge_straight": 21.7,
    "long_run": 7.5, "die": 3.87,
}  # fmt: skip
REWORKED = ("loophole", "silver_lining", "low_ball", "couples", "tinker")
# bot name -> joker (or "die") given at setup; used by the harness for gift probes
GIFTS = {f"gift_{j}": j for j in SPEC["jokers"]}
GIFTS["gift_die"] = "die"
SIX_DICE = {"big_family", "twin_triples", "huge_straight"}
PAIRS = [
    ("wild_ones", "big_family"), ("wild_ones", "twin_triples"), ("deep_pockets", "big_family"),
    ("deep_pockets", "twin_triples"), ("deep_pockets", "huge_straight"),
    ("loophole", "big_family"), ("loophole", "huge_straight"), ("small_fry", "ladder"),
    ("odd_job", "low_ball"), ("pocket_money", "couples"), ("tinker", "huge_straight"),
    ("tinker", "long_run"), ("deep_pockets", "long_run"), ("silver_lining", "pocket_money"),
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
    lazy = True  # harness may pass legal=None except for random
    core: dict = CORE  # scoring weights (shared, mutable)
    core_over: dict = {}  # per-bot weight overrides
    prior: dict = PRIOR  # joker values V

    def __init__(self) -> None:
        self.w = {**self.core, **self.core_over}
        self.info: dict | None = None
        self.target = ""
        self.target_round = -1
        self.events: list = []
        self.loop_gains: list = []  # Loophole uses: net value gain over the best normal action
        self.top = (0.0, "")
        self.top_round = -1

    # ---- helpers
    def _bias(self, s, p, cat, pts, commit) -> float:
        return 0.0

    def _bid_value(self, s, p, bid: int) -> float:
        return 0.0

    def _opp(self, s, p, cat, n) -> float:
        return self.lam * est_cat(p, cat, n) * (0.5 if g.open_boxes(p, cat) > 1 else 1.0)

    def _scratch(self, p, hand, c: str, k: int) -> tuple:
        """Scratch action keeping the k highest dice as Action dice."""
        idx = sorted(range(len(hand)), key=lambda i: -hand[i][1])[:k]
        return ("scratch", c, g.canon_hold(hand, idx))

    @staticmethod
    def _left(cat, vals, commit) -> int:
        """Pips left as Action dice after scoring: the uncommitted dice plus to_action dice."""
        return sum(vals) - sum(commit) + sum(g.to_action_dice(cat, commit))

    def _eval_hand(self, s, p, hand):
        f = fx(p.jokers)
        vals = [v for _, v in hand]
        n = len(vals)
        best, bv = None, -1e18
        w = weight(s.round)
        for c in CATS:
            if g.open_boxes(p, c) <= 0:
                continue
            opp = self._opp(s, p, c, n)
            for commit, base in g.score_options(c, vals, f.wild).items():
                pts = g.points(f, c, commit, base, g.n_action(c, commit, n))
                v = (
                    pts
                    - opp
                    + self.kappa * w * self._bid_value(s, p, self._left(c, vals, commit))
                    + self._bias(s, p, c, pts, commit)
                )
                if v > bv:
                    best, bv = ("score", c, commit), v
        cap = g.scratch_cap(s.cfg, p, best is not None)
        if cap is not None:  # forced zero (Silver Lining keeps up to 3 dice)
            k = min(cap, n)
            kept = sum(sorted(vals, reverse=True)[:k])
            for c in CATS:
                if g.open_boxes(p, c) <= 0:
                    continue
                v = (
                    -self._opp(s, p, c, n)
                    + self.kappa * w * self._bid_value(s, p, kept)
                    + self._bias(s, p, c, 0, ())
                )
                if v > bv:
                    best, bv = self._scratch(p, hand, c, k), v
        return best, bv

    def _loophole(self, s, p, best, bv):
        """Loophole policy (plan 005): enumerate (borrowed rule, other open box); an upper target
        is valued net of its upper-bonus loss. Use if the gain over the best normal action is
        >= LOOP_MIN_GAIN, or any gain in the last round or instead of a scratch."""
        opts = g.loophole_options(p)
        if not opts:
            return best
        f = fx(p.jokers)
        vals = [v for _, v in p.hand]
        n = len(vals)
        w = weight(s.round)
        thr, bonus = g.ub_rule(p)
        alive = p.upper < thr
        top, tv = None, -1e18
        for b, t_, commit in opts:
            base = g.score_options(b, vals, f.wild)[commit]
            pts = g.points(f, b, commit, base, g.n_action(b, commit, n))
            v = (
                pts
                - self._opp(s, p, t_, n)
                + self.kappa * w * self._bid_value(s, p, self._left(b, vals, commit))
            )
            if t_ in g.UPPER and alive:
                v -= (bonus / thr) * g.CAT[t_]["face"] * 3  # the box would have fed the bonus
            if v > tv:
                top, tv = ("loophole", b, t_, commit), v
        gain = tv - bv
        last = s.round >= ROUNDS - 1
        if best is None or best[0] == "scratch" or gain >= LOOP_MIN_GAIN or (last and gain > 0):
            self.loop_gains.append(gain)
            return top
        return best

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
                for dl in g.CHIP_STEPS:
                    if abs(dl) <= g.chip_step(p) and min(fc) <= d[1] + dl <= max(fc):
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
        if ph == "hold":
            return ("hold", plan_hold(s, seat, self.lam, None))
        if ph == "score":
            best, bv = self._eval_hand(s, p, p.hand)
            if p.chips > 0 or p.flips_left > 0:
                c = self._improve(s, p, bv)
                if c:
                    return c
            return self._loophole(s, p, best, bv)
        if ph == "place":
            return self._place(s, seat, p)
        return self._resolve(s, seat, p, s.tasks[0])

    # ---- joker values (greedy: tier)
    def jv(self, s, p, cid, disc) -> float:
        if cid in CARDS:
            return 1.0
        return float(TIER[JOKERS[cid]["tier"]])

    def card_net(self, s, p, cid) -> tuple:
        """(net value, discard id) of acquiring cid now."""
        v = self.jv(s, p, cid, 0)
        if cid in CARDS or len(p.jokers) < g.jokers_limit(s.cfg):
            return v, ""
        worst = min(p.jokers, key=lambda j: self.jv(s, p, j, 0))
        return v - self.jv(s, p, worst, 0), worst

    # ---- placement (greedy: fixed rank, minimal dice)
    RANK = ("card", "gain_die", "face_chip")

    def _place(self, s, seat, p):
        vals = [v for _, v in p.action]
        sums = subset_sums(vals)
        keys = sorted(sums)
        spaces = list(g.open_spaces(s, seat))
        order = [*self.RANK, "cash_in"]
        for nm in order:
            for key, need in spaces:
                if g._name(key) != nm:
                    continue
                if nm == "card":
                    if self.card_net(s, p, key[5:])[0] <= 0:
                        continue
                elif nm == "face_chip" and p.chips >= g.chips_cap(p):
                    continue
                elif nm == "gain_die" and sum(vals) < need:
                    continue
                if nm == "cash_in":
                    return ("place", key, tuple(range(len(vals))))
                i = bisect_left(keys, max(need, 1))
                if i < len(keys):
                    return ("place", key, canon(p.action, sums[keys[i]][1]))
        return ("pass",)

    # ---- resolve tasks
    def _resolve(self, s, seat, p, t):
        kind = t[0]
        if kind == "take":
            n, d = self.card_net(s, p, t[2])
            return ("take", d) if n > 0 else ("skip",)
        if kind == "seat":
            return ("seat", self._seat(s, g.task_legal(s)))
        raise AssertionError(kind)

    def _seat(self, s, legal) -> int:
        return legal[0][1]


class Builder(Greedy):
    name = "builder"
    lam = LAM
    kappa = 1.0
    combos = False  # drafter extras
    denial = False

    def __init__(self) -> None:
        super().__init__()
        self.lock: str | None = None  # drafter: archetype locked after its 2nd tagged joker

    def die_v(self, s, p) -> float:
        """Value of owning one more die now: v_die x rounds left after this one (plan 003 M1)."""
        if p.dice >= g.dice_max_for(p):
            return 0.0
        return self.prior["die"] * max(0, ROUNDS - 1 - s.round)

    # ---- scoring
    def _bid_value(self, s, p, bid: int) -> float:
        return PIP_VALUE * self.w["k"] * min(bid, self.w["c"])

    def _bias(self, s, p, cat, pts, commit) -> float:
        if cat not in g.UPPER:
            return 0.0
        u = self.w["u"]
        return self._par_bias(p, cat, pts) if u == "par" else u

    def _par_bias(self, p, cat, pts) -> float:
        """Bonus-aware upper bias beta x (pts - par), while the bonus is unmet and reachable."""
        thr, bonus = g.ub_rule(p)
        if p.upper >= thr:
            return 0.0
        room = sum(5 * g.CAT[c]["face"] for c in g.UPPER if g.open_boxes(p, c) > 0)
        if p.upper + room < thr:
            return 0.0
        return (bonus / thr) * (pts - thr * g.CAT[cat]["face"] / 21)

    # ---- joker values
    def arch_tag(self, s, p) -> str | None:
        if not self.combos:
            return None
        tv: Counter = Counter()
        tagged = 0
        for j in p.jokers:
            t = JOKERS[j]["tag"]
            if t != "flex":
                tv[t] += self.prior.get(j, 10)
                tagged += 1
        if self.lock is None and tagged >= 2:
            self.lock = max(tv, key=tv.get)
        return self.lock or (max(tv, key=tv.get) if tv else None)

    def jv(self, s, p, cid, disc) -> float:
        rl = max(0, ROUNDS - 1 - s.round) / ROUNDS
        if cid in CARDS:
            return self.die_v(s, p)  # Long Arms: gain a die
        v = self.prior[cid] * rl
        if cid in SIX_DICE:
            exp = p.dice + (0.8 if s.cfg.board == "spaces" and p.dice < g.dice_max_for(p) else 0)
            v *= 0.25 + 0.75 * min(1.0, max(0.0, (exp - 5) / 2))
        tag = JOKERS[cid]["tag"]
        at = self.arch_tag(s, p)
        if at and tag == at:
            v *= 1.5
        elif at and self.lock and tag != "flex":
            v *= 0.7
        if self.combos:
            n = sum(1 for h in p.jokers if is_combo(cid, h))
            v *= 1 + 0.5 * n
        return v

    def card_net(self, s, p, cid) -> tuple:
        net, d = super().card_net(s, p, cid)
        if self.denial and s.cfg.n >= 3 and cid not in CARDS and net > 0:
            best = 0.0
            for q in s.players:
                if q is not p and len(q.jokers) < g.jokers_limit(s.cfg) + 1:
                    best = max(best, self.jv(s, q, cid, 0))
            net += 0.2 * best
        return net, d

    # ---- placement core
    def _space_v(self, s, p, key, name, rlf) -> float:
        if name == "face_chip":
            room = g.chips_cap(p) - p.chips
            return CHIP_V * rlf * min(g.FACE_CHIP_GAIN, room) if room > 0 else 0.0
        if name == "gain_die":
            return self.die_v(s, p)
        if name == "card":
            return max(0.0, self.card_net(s, p, key[5:])[0])
        return 0.0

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
        if cfg.jokers == "on":
            if self.target_round != s.round:
                self.target_round = s.round
                aff = [c for c in s.row if g.card_cost(cfg, c, p) <= tot]
                self.target = max(aff, key=lambda c: self.card_net(s, p, c)[0], default="")
        spaces = g.open_spaces(s, seat)
        has_cash = any(g._name(k) == "cash_in" for k, _ in spaces)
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
            if name == "cash_in":
                continue
            shared = g.is_shared(cfg, name)
            bs = []
            b = level(need)
            if b is not None:
                bs.append(b)
                if not shared and b <= opp:
                    sf = level(opp + 1)
                    if sf is not None and sf != b:
                        bs.append(sf)
            for b in bs:
                gv = self._space_v(s, p, key, name, rlf)
                if gv <= 0:
                    continue
                net = gv * pk(shared, b) - lam_pip * b
                cands.append((net, gv, ("place", key, canon(hand, sums[b][1])), key))
                gross_by_key[key] = max(gross_by_key.get(key, 0.0), gv)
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
            if g._name(key) == "cash_in" and hand:
                return ("place", key, tuple(range(len(vals))))
        return ("pass",)


class GreedyPlus(Builder):
    """Builder core with kappa 0 (plan 004 C4): no pip value; keeps upper mode, action logic, V."""

    name = "greedy+"
    kappa = 0.0


class Drafter(Builder):
    name = "drafter"
    combos = True
    denial = True


def _variant(base: type, nm: str, **attrs) -> type:
    return type(nm, (base,), {"name": nm, **attrs})


BUILDERS: dict = {
    "greedy": Greedy,
    "greedy+": GreedyPlus,
    "builder": Builder,
    "drafter": Drafter,
}
for _j in SPEC["jokers"]:
    BUILDERS[f"gift_{_j}"] = _variant(Builder, f"gift_{_j}")
BUILDERS["gift_die"] = _variant(Builder, "gift_die")

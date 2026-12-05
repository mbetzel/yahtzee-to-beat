"""greedy, builder and probe variants. Deterministic given rng; per-game instance state only."""

from __future__ import annotations

import random
from collections import Counter

from engine import game as g
from engine.bots.common import est_cat, mean_face, plan_hold, weight
from engine.game import CAT, CATS, CIDX, DICE, ROUNDS, SPEC, UPPER

PULL_BONUS = 10.0  # points-equivalent of reaching the Pull threshold early
PIP_VALUE = 0.5  # points-equivalent of one bid pip (capped)
PIP_CAP = 16
LAM = 0.7  # opportunity cost weight on a box's expected value
DIE_W = {"d6hi": 2.0, "d6mid": 1.5, "d6even": 1.0, "d6odd": 0.5}
LATE = 8  # weak bots score their target category from this round
T_MIN = 20  # ...or earlier when the target box is worth at least this many points
BUILT_LV = 4  # weak bots stop favouring bids once boxes are maxed and level >= this


class Greedy:
    name = "greedy"
    lam = 0.0
    kappa = 0.0
    use_chips = True
    lazy_hold = True  # hold decisions ignore `legal`; harness may pass None

    def __init__(self) -> None:
        self.pref = ""
        self.blocked = False

    # -- helpers
    def _seat(self, s):
        return g.current(s)

    def _pull_pref(self, legal):
        return max(legal, key=lambda a: sum(mean_face(t) for t in a[1]))

    def _bid_value(self, s, p, bid: int) -> float:
        return 0.0

    def _opp(self, s, p, cat: str) -> float:
        lvl = p.levels[CIDX[cat]]
        return self.lam * est_cat(s.cfg, cat, lvl) * (0.5 if g.open_boxes(p, cat) > 1 else 1.0)

    def _score_value(self, s, p, cat: str, pts: int, bid: int) -> float:
        return (
            pts - self._opp(s, p, cat) + self.kappa * weight(s.round) * self._bid_value(s, p, bid)
        )

    def _best_score(self, s, p, legal):
        total = sum(v for _, v in p.hand)
        best, bv = None, -1e18
        for a in legal:
            if a[0] == "score":
                base = g.score_options(a[1], [v for _, v in p.hand])[a[2]]
                pts = g.box_points(s.cfg, a[1], p.levels[CIDX[a[1]]], base, len(a[2]))
                bid = total - sum(a[2])
            elif a[0] == "scratch":
                pts, bid = 0, total
            else:
                continue
            v = self._score_value(s, p, a[1], pts, bid) + self._bias(s, p, a, pts)
            if v > bv:
                best, bv = a, v
        return best, bv

    def _bias(self, s, p, a, pts) -> float:
        return 0.0

    def _chip(self, s, p, legal, base_val):
        chips = [a for a in legal if a[0] == "chip"]
        best, gain = None, 2.0
        for a in chips:
            t, v = p.hand[a[1]]
            hand = p.hand[: a[1]] + ((t, v + a[2]),) + p.hand[a[1] + 1 :]
            p2 = g.replace(p, hand=hand)
            # recompute options on the modified hand
            opts = []
            for c in CATS:
                if g.open_boxes(p, c) > 0:
                    opts.append(("scratch", c))
                    opts += [("score", c, k) for k in g.score_options(c, [x for _, x in hand])]
            _, v2 = self._best_score(s, p2, opts)
            if v2 - base_val > gain:
                best, gain = a, v2 - base_val
        return best

    # -- decisions
    def choose(self, s, legal, rng: random.Random):
        seat = g.current(s)
        p = s.players[seat]
        ph = s.phase
        if ph == "pull":
            legal = legal or g.legal(s)
            return self._pull_pref(legal)
        if ph == "hold":
            return ("hold", plan_hold(s, seat, self.lam, self._targets(s, p)))
        legal = legal or g.legal(s)
        if ph == "score":
            best, bv = self._best_score(s, p, legal)
            if self.use_chips and p.chips > 0:
                c = self._chip(s, p, legal, bv)
                if c:
                    return c
            return best
        if ph == "place":
            return self._place(s, seat, p, legal)
        return self._resolve(s, seat, p, legal)

    def _targets(self, s, p):
        return None

    # -- placement
    def _rank(self, s, p) -> list:
        return ["upgrade_combo", "upgrade_pull", "add_die", "face_chip", "remove_die", "turn_order"]

    def _place(self, s, seat, p, legal):
        avail = {a[1]: a for a in legal if a[0] == "place"}
        rank = self._rank(s, p)
        self.pref = rank[0] if rank else ""
        self.blocked = self.pref not in avail
        for sp in rank:
            if sp in avail:
                return avail[sp]
        return ("pass",)

    def _resolve(self, s, seat, p, legal):
        sp = p.placed
        if sp == "add_die":
            return self._gain(s, p, legal)
        if sp == "upgrade_combo":
            return self._upgrade(s, p, legal)
        return self._drop(s, p, legal)

    def _gain(self, s, p, legal):
        want = "d6hi"
        for a in legal:
            if a[1] == want:
                return a
        return legal[0]

    def _upgrade(self, s, p, legal):
        cats = [c for c in CATS if g.open_boxes(p, c) > 0] or list(CATS)
        c = max(cats, key=lambda x: est_cat(s.cfg, x, p.levels[CIDX[x]]))
        return ("level", c)

    def _drop(self, s, p, legal):
        return min(legal, key=lambda a: mean_face(a[1]))


class Builder(Greedy):
    name = "builder"
    lam = LAM
    kappa = 1.0
    rush = False
    scratcher = False
    force_space: str | None = None
    force_die: str | None = None
    weak: str | None = None  # "pair" | "chance" | "upper"

    def __init__(self) -> None:
        super().__init__()
        self.blocked_round = -9
        self.face: int | None = None

    # -- bid value: points-equivalent of leftover pips
    def _bid_value(self, s, p, bid: int) -> float:
        v = PIP_VALUE * min(bid, PIP_CAP)
        if p.pull < s.cfg.pull_max:
            lst = SPEC["pull_cost"][s.cfg.pull_cost]["min_bid"]
            need = lst[min(max(p.pull - SPEC["setup"]["pull"], 0), len(lst) - 1)]
            if bid >= need:
                v += PULL_BONUS * (3 if self.rush else 1)
        return v

    # -- weak-hand helpers
    def _tcats(self) -> tuple:
        if self.weak == "upper":
            return (
                (f"{('ones', 'twos', 'threes', 'fours', 'fives', 'sixes')[self.face - 1]}",)
                if self.face
                else ()
            )
        return (self.weak,) if self.weak else ()

    def _built(self, p) -> bool:
        for c in self._tcats():
            i = CIDX[c]
            if p.boxes[i] - CAT[c]["boxes"] < CAT[c]["extra_max"] or p.levels[i] < BUILT_LV:
                return False
        return bool(self._tcats())

    def _targets(self, s, p):
        if self.weak and s.round >= LATE:
            t = [c for c in self._tcats() if g.open_boxes(p, c) > 0]
            return t or None
        return None

    def _bias(self, s, p, a, pts) -> float:
        cat = a[1]
        if self.scratcher and s.round < 4:
            return 0.0
        if self.weak:
            t = self._tcats()
            if cat in t:
                if s.round < LATE and pts < T_MIN:
                    return -1e3
                return 5.0 + self._opp(s, p, cat)  # cancel opportunity cost, small boost
            if a[0] == "scratch":
                return 0.0
        return 0.0

    def _score_value(self, s, p, cat, pts, bid) -> float:
        if self.scratcher and s.round < 4:
            # scratch lowest-EV open box
            if pts == 0 and bid > 0:
                return 1e3 - est_cat(s.cfg, cat, p.levels[CIDX[cat]])
            return -1e3
        k = self.kappa * (1.8 if self.weak and not self._built(p) else 1.0)
        return pts - self._opp(s, p, cat) + k * weight(s.round) * self._bid_value(s, p, bid)

    def choose(self, s, legal, rng):
        if self.weak == "upper" and self.face is None and s.phase == "score" and s.round == 0:
            p = s.players[g.current(s)]
            cnt = Counter(v for _, v in p.hand)
            self.face = max(cnt, key=lambda v: (cnt[v], v))
            self.face = min(self.face, 6)
        return super().choose(s, legal, rng)

    # -- placement ranking
    def _rank(self, s, p) -> list:
        r = s.round
        cfg = s.cfg
        pool = list(p.current + p.nxt + tuple(t for t, _ in p.action))
        variants = sum(1 for t in pool if t != "d6")
        want_remove = variants >= 2 and "d6" in pool and len(pool) > SPEC["limits"]["pool_min"] + 1
        if self.force_space:
            rank = [self.force_space]
        elif self.rush and p.pull < cfg.pull_max:
            rank = ["upgrade_pull"]
        else:
            rank = []
        if self.weak:
            body = ["upgrade_combo", "upgrade_pull", "add_die", "face_chip", "turn_order"]
        elif r <= 4:
            body = ["upgrade_pull", "add_die", "upgrade_combo", "face_chip", "turn_order"]
        elif r <= 8:
            body = ["upgrade_combo", "add_die", "upgrade_pull", "face_chip", "turn_order"]
        else:
            body = ["upgrade_combo", "face_chip", "turn_order"]
        if want_remove:
            body.insert(2, "remove_die")
        if self.blocked_round == r - 1 and cfg.placement != "share":
            body.insert(0, "turn_order")
        if p.chips >= SPEC["limits"]["chips_max"] and "face_chip" in body:
            body.remove("face_chip")
        if cfg.order != "space":
            body = [x for x in body if x != "turn_order"]
        return [x for x in rank + body if not (x == "upgrade_pull" and r >= ROUNDS - 2)]

    def _place(self, s, seat, p, legal):
        a = super()._place(s, seat, p, legal)
        if self.blocked:
            self.blocked_round = s.round
        return a

    def _gain(self, s, p, legal):
        avail = {a[1] for a in legal}
        if self.force_die and self.force_die in avail:
            return ("gain", self.force_die)
        pool = Counter(p.current + p.nxt + tuple(t for t, _ in p.action))
        cands = [t for t in DIE_W if t in avail]
        if not cands:
            return legal[0]
        t = max(cands, key=lambda x: DIE_W[x] / (1 + pool[x]))
        return ("gain", t)

    def _upgrade(self, s, p, legal):
        cfg = s.cfg
        left = ROUNDS - 1 - s.round
        ests = []  # (cat, est) per open box
        for c in CATS:
            for _ in range(max(0, g.open_boxes(p, c))):
                ests.append((c, est_cat(cfg, c, p.levels[CIDX[c]])))

        def top(lst):
            return sum(sorted((e for _, e in lst), reverse=True)[:left])

        if self.weak:
            tc = self._tcats()
            if tc:
                c = tc[0]
                i = CIDX[c]
                if p.boxes[i] - CAT[c]["boxes"] < CAT[c]["extra_max"]:
                    return ("box", c)
                return ("level", c)
        base = top(ests)
        best, bg = ("level", max(CATS, key=lambda x: est_cat(cfg, x, p.levels[CIDX[x]]))), -1e9
        for a in legal:
            c = a[1]
            lvl = p.levels[CIDX[c]]
            if a[0] == "level":
                new = [(x, est_cat(cfg, x, lvl + 1) if x == c else e) for x, e in ests]
            else:
                new = ests + [(c, est_cat(cfg, c, lvl))]
            gain = top(new) - base
            if gain > bg + 1e-9:
                best, bg = a, gain
        return best

    def _drop(self, s, p, legal):
        types = {a[1] for a in legal}
        for t in ("d6", "d6odd"):
            if t in types:
                return ("drop", t)
        return min(legal, key=lambda a: mean_face(a[1]))


def _variant(cls_name: str, **attrs) -> type:
    return type(cls_name, (Builder,), {"name": cls_name, **attrs})


BUILDERS: dict = {
    "greedy": Greedy,
    "builder": Builder,
    "rush_pull": _variant("rush_pull", rush=True),
    "scratcher": _variant("scratcher", scratcher=True),
    "weak_pair": _variant("weak_pair", weak="pair"),
    "weak_upper": _variant("weak_upper", weak="upper"),
    "weak_chance": _variant("weak_chance", weak="chance"),
}
for _sp in SPEC["spaces"]:
    BUILDERS[f"space_{_sp}"] = _variant(f"space_{_sp}", force_space=_sp)
for _d in DICE:
    BUILDERS[f"die_{_d}"] = _variant(f"die_{_d}", force_die=_d)
_ = (UPPER, DIE_W)

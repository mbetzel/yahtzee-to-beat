"""Dieabolical rules (see README + spec/game.yaml). Pure: all randomness via the passed rng.

Phases: pull -> hold -> score (per player, in order) -> place (queue) -> resolve (queue)
-> next round.
Actions are hashable tuples:
  ("pull", types)  ("hold", idxs)  ("chip", i, delta)  ("score", cat, commit_values)
  ("scratch", cat)  ("place", space)  ("pass",)  ("gain", dtype)  ("level", cat)  ("box", cat)
  ("drop", dtype)
"""

from __future__ import annotations

import itertools
import random
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache

from engine.spec import SPEC

CAT = SPEC["categories"]
CATS = tuple(CAT)
CIDX = {c: i for i, c in enumerate(CATS)}
SP = SPEC["spaces"]
SPACES = tuple(SP)
DICE = SPEC["dice"]
UPPER = tuple(c for c in CATS if CAT[c]["section"] == "upper")
ROUNDS = SPEC["rounds"]
OPT_DEFAULT = {k: v[0] for k, v in SPEC["options"].items()}


@dataclass(frozen=True)
class Config:
    n: int
    placement: str
    order: str
    pull_draw: str
    pull_cost: str
    pull_max: int
    space_costs: str
    die_set: str
    level_mode: str
    level_scale: float
    action_phase: str


def make_config(n: int, **ov) -> Config:
    if not SPEC["players"]["min"] <= n <= SPEC["players"]["max"]:
        raise ValueError(f"players {n}")
    o = dict(OPT_DEFAULT)
    for k, v in ov.items():
        if k not in o or v not in SPEC["options"][k]:
            raise ValueError(f"bad option {k}={v}")
        o[k] = v
    return Config(n=n, **o)


@dataclass(frozen=True)
class Player:
    current: tuple = ()
    nxt: tuple = ()
    pull: int = 0
    chips: int = 0
    levels: tuple = ()
    boxes: tuple = ()
    filled: tuple = ()
    upper: int = 0
    lower: int = 0
    pulled: tuple = ()
    need: int = 0
    hand: tuple = ()  # ((dtype, value), ...)
    rolls_left: int = 0
    action: tuple = ()  # ((dtype, value), ...)
    bid: int = 0
    placed: str = ""


@dataclass(frozen=True)
class State:
    cfg: Config
    players: tuple
    round: int
    phase: str  # pull hold score place resolve over
    order: tuple
    pos: int
    queue: tuple
    board: dict
    next_order: tuple
    chain: int
    log: tuple


# ---------------------------------------------------------------- helpers
def _types(counts: dict) -> tuple:
    return tuple(sorted(t for t, n in counts.items() for _ in range(n)))


def pool_size(p: Player) -> int:
    return len(p.current) + len(p.nxt) + len(p.action)


def open_boxes(p: Player, cat: str) -> int:
    i = CIDX[cat]
    return p.boxes[i] - p.filled[i]


def total(p: Player) -> int:
    ub = SPEC["upper_bonus"]
    return p.upper + p.lower + (ub["points"] if p.upper >= ub["threshold"] else 0)


def box_points_f(cfg: Config, cat: str, level: int, base: float, n: float) -> float:
    c = CAT[cat]
    if cfg.level_mode == "per_die":
        return base + level * c["per_die"] * cfg.level_scale * n
    if cfg.level_mode == "mult":
        return base * (1 + level * c["mult_step"] * cfg.level_scale)
    return base + level * SPEC["combo_upgrade"]["flat_bonus"] * cfg.level_scale if base > 0 else 0


def box_points(cfg: Config, cat: str, level: int, base: int, n: int) -> int:
    return int(box_points_f(cfg, cat, level, base, n) + 0.5)


def _submultisets(cnt: dict, lo: int, hi: int):
    """Distinct sub-multisets (as sorted tuples) of cnt with size in [lo, hi]."""
    items = sorted(cnt.items())

    def rec(i, size):
        if i == len(items):
            if size >= lo:
                yield ()
            return
        v, c = items[i]
        for k in range(0, min(c, hi - size) + 1):
            for rest in rec(i + 1, size + k):
                yield (v,) * k + rest

    yield from rec(0, 0)


def score_options(cat: str, vals) -> dict:
    """{commit_values (sorted tuple): base} for `cat` given rolled values. Do not mutate."""
    return _score_options(cat, tuple(sorted(vals)))


@lru_cache(maxsize=200_000)
def _score_options(cat: str, vals: tuple) -> dict:
    c = CAT[cat]
    cnt = Counter(vals)
    out: dict = {}
    pat = c.get("pattern")
    sc = c["score"]
    maxsum = SPEC["limits"]["commit_max_sum"]

    def put(commit, base_sum):
        commit = tuple(sorted(commit))
        base = base_sum if sc in ("sum", "count_x_face") else sc
        out[commit] = base

    if c["commit"] == "matching":
        f = c["face"]
        if cnt[f]:
            put((f,) * cnt[f], f * cnt[f])
        return out
    if "any" in pat:
        for sub in _submultisets(cnt, pat["any"], maxsum):
            put(sub, sum(sub))
        return out
    if "run" in pat:
        L = pat["run"]
        for s in sorted(cnt):
            if all(cnt[s + k] for k in range(L)):
                put(tuple(range(s, s + L)), sum(range(s, s + L)))
        return out
    kind = pat["kind"]
    if kind == [5]:  # 5+ alike, all matching committed
        for v, k in cnt.items():
            if k >= 5:
                put((v,) * k, v * k)
    elif kind == [2]:
        for v, k in cnt.items():
            if k >= 2:
                put((v, v), 2 * v)
    elif kind == [2, 2]:
        pairs = sorted(v for v, k in cnt.items() if k >= 2)
        for a, b in itertools.combinations(pairs, 2):
            put((a, a, b, b), 2 * (a + b))
    elif kind == [3, 2]:
        for a, ka in cnt.items():
            for b, kb in cnt.items():
                if a != b and ka >= 3 and kb >= 2:
                    put((a, a, a, b, b), 3 * a + 2 * b)
    else:  # [3] / [4] + kickers
        k0 = kind[0]
        for v, k in cnt.items():
            if k < k0:
                continue
            rest = dict(cnt)
            rest[v] -= k0
            rest = {x: n for x, n in rest.items() if n}
            for sub in _submultisets(rest, 0, maxsum - k0):
                put((v,) * k0 + sub, v * k0 + sum(sub))
    return out


def holds(hand: tuple):
    """Canonical hold index-tuples: one representative per distinct (type,value) multiset."""
    groups: dict = {}
    for i, d in enumerate(hand):
        groups.setdefault(d, []).append(i)
    glist = list(groups.values())
    for ks in itertools.product(*[range(len(g) + 1) for g in glist]):
        yield tuple(i for g, k in zip(glist, ks, strict=True) for i in g[:k])


def canon_hold(hand: tuple, idxs) -> tuple:
    """Map any index selection to its canonical representative."""
    want = Counter(hand[i] for i in idxs)
    out = []
    for i, d in enumerate(hand):
        if want[d] > 0:
            want[d] -= 1
            out.append(i)
    return tuple(out)


def _pull_options(cur: tuple, need: int):
    cnt = Counter(cur)
    for sub in _submultisets(cnt, need, need):
        yield ("pull", sub)


def _min_bid(s: State, p: Player, sp: str) -> int:
    if sp == "upgrade_pull":
        lst = SPEC["pull_cost"][s.cfg.pull_cost]["min_bid"]
        return lst[min(max(p.pull - SPEC["setup"]["pull"], 0), len(lst) - 1)]
    if s.cfg.space_costs == "base":
        return SP[sp].get("min_bid", 0)
    return 0


def _lose_die(s: State) -> int:
    return SPEC["pull_cost"][s.cfg.pull_cost].get("lose_die", 0)


def place_options(s: State, seat: int) -> list:
    p, cfg = s.players[seat], s.cfg
    out = []
    for sp in SPACES:
        if sp == "turn_order" and cfg.order != "space":
            continue
        occ = s.board.get(sp, ())
        if occ and sp != "turn_order":
            if cfg.placement == "exclusive":
                continue
            if p.bid <= max(s.players[o].bid for o in occ):
                continue
        if p.bid < _min_bid(s, p, sp):
            continue
        if sp == "upgrade_pull" and (
            p.pull >= cfg.pull_max or (_lose_die(s) and pool_size(p) <= SPEC["limits"]["pool_min"])
        ):
            continue
        if sp == "remove_die" and pool_size(p) <= SPEC["limits"]["pool_min"]:
            continue
        out.append(("place", sp))
    out.append(("pass",))
    return out


def addable_dice(s: State, bid: int) -> list:
    out = []
    for t, d in DICE.items():
        if d["set"] != "core" and s.cfg.die_set != "d6+poly":
            continue
        if s.cfg.space_costs == "base" and bid < SP["add_die"]["tiers"].get(t, 0):
            continue
        out.append(t)
    return out


# ---------------------------------------------------------------- contract
def new_game(n_players: int, rng: random.Random, options: dict | None = None) -> State:
    cfg = make_config(n_players, **(options or {}))
    st = SPEC["setup"]
    cur = _types(st["current"])
    nxt = _types(st["next"])
    ncat = len(CATS)
    pl = Player(
        current=cur,
        nxt=nxt,
        pull=st["pull"],
        chips=st["chips"],
        levels=(0,) * ncat,
        boxes=tuple(CAT[c]["boxes"] for c in CATS),
        filled=(0,) * ncat,
    )
    seats = list(range(n_players))
    if cfg.order == "space":
        rng.shuffle(seats)
    else:
        k = rng.randrange(n_players)
        seats = seats[k:] + seats[:k]
    s = State(cfg, (pl,) * n_players, 0, "pull", tuple(seats), 0, (), {}, tuple(seats), 0, ())
    s = replace(s, log=(("round", 0, tuple(seats)),))
    return _begin_player(s, rng)


def current(s: State) -> int:
    if s.phase in ("pull", "hold", "score"):
        return s.order[s.pos]
    if s.phase in ("place", "resolve"):
        return s.queue[0]
    return -1


def is_over(s: State) -> bool:
    return s.phase == "over"


def scores(s: State) -> list:
    return [total(p) for p in s.players]


def legal(s: State) -> list:
    if s.phase == "over":
        return []
    seat = current(s)
    p = s.players[seat]
    if s.phase == "pull":
        return list(_pull_options(p.current, p.need))
    if s.phase == "hold":
        return [("hold", h) for h in holds(p.hand)]
    if s.phase == "score":
        out: list = []
        vals = [v for _, v in p.hand]
        if p.chips > 0:
            seen = set()
            for i, d in enumerate(p.hand):
                if d in seen:
                    continue
                seen.add(d)
                fc = DICE[d[0]]["faces"]
                for dl in (1, -1):
                    if min(fc) <= d[1] + dl <= max(fc):
                        out.append(("chip", i, dl))
        for c in CATS:
            if open_boxes(p, c) <= 0:
                continue
            out.append(("scratch", c))
            for commit in score_options(c, vals):
                out.append(("score", c, commit))
        return out
    if s.phase == "place":
        return place_options(s, seat)
    sp = p.placed
    if sp == "add_die":
        return [("gain", t) for t in addable_dice(s, p.bid)]
    if sp == "upgrade_combo":
        out = [("level", c) for c in CATS]
        out += [
            ("box", c) for c in CATS if p.boxes[CIDX[c]] - CAT[c]["boxes"] < CAT[c]["extra_max"]
        ]
        return out
    if sp == "remove_die":
        return [("drop", t) for t in sorted(set(p.current + p.nxt + tuple(t for t, _ in p.action)))]
    raise AssertionError(sp)


def action_points(s: State, a: tuple) -> int:
    """Points a ("score", cat, commit) action would earn for the acting seat."""
    if a[0] == "scratch":
        return SPEC["scratch"]["score"]
    p = s.players[current(s)]
    cat, commit = a[1], a[2]
    base = score_options(cat, [v for _, v in p.hand])[commit]
    return box_points(s.cfg, cat, p.levels[CIDX[cat]], base, len(commit))


def _set(s: State, seat: int, p: Player, **kw) -> State:
    pl = list(s.players)
    pl[seat] = p
    return replace(s, players=tuple(pl), **kw)


def _log(s: State, *ev) -> State:
    return replace(s, log=s.log + tuple(ev))


def _roll(types, rng) -> tuple:
    return tuple((t, rng.choice(DICE[t]["faces"])) for t in types)


def _begin_player(s: State, rng) -> State:
    seat = s.order[s.pos]
    p = s.players[seat]
    s = _set(s, seat, replace(p, pulled=(), need=p.pull), phase="pull")
    return _advance_pull(s, rng)


def _advance_pull(s: State, rng) -> State:
    seat = s.order[s.pos]
    p = s.players[seat]
    cur, nxt, pulled, need = list(p.current), list(p.nxt), list(p.pulled), p.need
    while need > 0:
        if not cur:
            if not nxt:
                break
            cur, nxt = nxt, []
            continue
        if len(cur) <= need:
            pulled += cur
            need -= len(cur)
            cur = []
            continue
        if s.cfg.pull_draw == "random":
            idx = set(rng.sample(range(len(cur)), need))
            pulled += [cur[i] for i in idx]
            cur = [d for i, d in enumerate(cur) if i not in idx]
            need = 0
            break
        p2 = replace(
            p, current=tuple(sorted(cur)), nxt=tuple(sorted(nxt)), pulled=tuple(pulled), need=need
        )
        return _set(s, seat, p2, phase="pull")
    hand = _roll(pulled, rng)
    rl = SPEC["rolls_per_turn"] - 1
    p2 = replace(
        p,
        current=tuple(sorted(cur)),
        nxt=tuple(sorted(nxt)),
        pulled=(),
        need=0,
        hand=hand,
        rolls_left=rl,
    )
    s = _set(s, seat, p2, phase="hold" if rl > 0 else "score")
    return _log(s, ("pull", seat, s.round, len(hand), p.pull))


def apply(s: State, a: tuple, rng: random.Random) -> State:
    if s.phase == "over":
        raise ValueError("game over")
    seat = current(s)
    p = s.players[seat]
    kind = a[0]
    if s.phase == "pull":
        if kind != "pull" or len(a[1]) != p.need:
            raise ValueError(a)
        cur = list(p.current)
        for t in a[1]:
            cur.remove(t)  # ValueError if not present
        p2 = replace(p, current=tuple(cur), pulled=p.pulled + tuple(a[1]), need=0)
        return _advance_pull(_set(s, seat, p2), rng)
    if s.phase == "hold":
        if kind != "hold":
            raise ValueError(a)
        keep = set(a[1])
        if not keep <= set(range(len(p.hand))):
            raise ValueError(a)
        rl = p.rolls_left - 1
        if len(keep) == len(p.hand):
            rl = 0
            hand = p.hand
        else:
            hand = tuple(d if i in keep else _roll((d[0],), rng)[0] for i, d in enumerate(p.hand))
        return _set(
            s, seat, replace(p, hand=hand, rolls_left=rl), phase="hold" if rl > 0 else "score"
        )
    if s.phase == "score":
        return _apply_score(s, seat, p, a, rng)
    if s.phase == "place":
        return _apply_place(s, seat, p, a, rng)
    return _apply_resolve(s, seat, p, a, rng)


def _apply_score(s, seat, p, a, rng):
    kind = a[0]
    if kind == "chip":
        i, dl = a[1], a[2]
        t, v = p.hand[i]
        fc = DICE[t]["faces"]
        if p.chips <= 0 or dl not in (1, -1) or not min(fc) <= v + dl <= max(fc):
            raise ValueError(a)
        hand = p.hand[:i] + ((t, v + dl),) + p.hand[i + 1 :]
        return _set(s, seat, replace(p, hand=hand, chips=p.chips - 1))
    if kind not in ("score", "scratch"):
        raise ValueError(a)
    cat = a[1]
    ci = CIDX[cat]
    if open_boxes(p, cat) <= 0:
        raise ValueError(a)
    if kind == "scratch":
        commit, pts = (), SPEC["scratch"]["score"]
    else:
        commit = tuple(sorted(a[2]))
        opts = score_options(cat, [v for _, v in p.hand])
        if commit not in opts:
            raise ValueError(a)
        pts = box_points(s.cfg, cat, p.levels[ci], opts[commit], len(commit))
    left = list(p.hand)
    used = []
    for v in commit:
        j = next(i for i, d in enumerate(left) if d[1] == v)
        used.append(left.pop(j)[0])
    filled = p.filled[:ci] + (p.filled[ci] + 1,) + p.filled[ci + 1 :]
    p2 = replace(
        p,
        hand=(),
        action=tuple(left),
        nxt=tuple(sorted(p.nxt + tuple(used))),
        filled=filled,
        upper=p.upper + (pts if cat in UPPER else 0),
        lower=p.lower + (0 if cat in UPPER else pts),
        bid=sum(v for _, v in left),
    )
    s = _set(s, seat, p2)
    s = _log(
        s, ("score", seat, s.round, cat, pts, len(commit), p2.bid, len(left), kind == "scratch")
    )
    pos = s.pos + 1
    if pos < s.cfg.n:
        return _begin_player(replace(s, pos=pos), rng)
    return _start_action(replace(s, pos=pos), rng)


def _start_action(s, rng):
    if s.cfg.action_phase == "off":
        return _finish_round(s, rng)
    q = tuple(x for x in s.order if s.players[x].action)
    if not q:
        return _finish_round(s, rng)
    return replace(s, phase="place", queue=q, board={}, chain=0)


def _apply_place(s, seat, p, a, rng):
    if a[0] == "pass":
        s = _log(s, ("place", seat, s.round, "", p.bid, "pass"))
        if s.chain:
            s = _log(s, ("chain", s.chain))
        s = replace(s, queue=s.queue[1:], chain=0)
        return _after_place(s, rng)
    if a[0] != "place" or a not in place_options(s, seat):
        raise ValueError(a)
    sp = a[1]
    board = dict(s.board)
    occ = board.get(sp, ())
    queue = s.queue[1:]
    chain = 0
    kind = "empty"
    pl = list(s.players)
    if occ and sp != "turn_order" and s.cfg.placement == "bump":
        kind = "bump"
        board[sp] = (seat,)
        queue = occ + queue
        chain = s.chain + 1
        for o in occ:
            pl[o] = replace(pl[o], placed="")
        s = _log(s, ("bump", seat, occ, s.round, chain))
    elif occ:
        kind = "join"
        board[sp] = occ + (seat,)
    else:
        board[sp] = (seat,)
    if s.chain and kind != "bump":
        s = _log(s, ("chain", s.chain))
    pl[seat] = replace(p, placed=sp)
    s = _log(s, ("place", seat, s.round, sp, p.bid, kind))
    s = replace(s, players=tuple(pl), board=board, queue=queue, chain=chain)
    return _after_place(s, rng)


def _after_place(s, rng):
    if s.queue:
        return s
    return _start_resolve(s, rng)


def _start_resolve(s, rng):
    pl = list(s.players)
    need = []
    lose = _lose_die(s)
    for seat in s.order:
        p = pl[seat]
        sp = p.placed
        if not sp:
            continue
        eff = SP[sp]["effect"]
        s = _log(s, ("eff", seat, s.round, sp, p.bid, len(s.board.get(sp, ())), ""))
        if eff == "pull_plus_1":
            act = p.action
            if lose and act:
                j = min(range(len(act)), key=lambda i: act[i][1])
                act = act[:j] + act[j + 1 :]
            pl[seat] = replace(p, pull=min(p.pull + 1, s.cfg.pull_max), action=act)
            pl[seat] = replace(pl[seat], placed="")
        elif eff == "gain_chip":
            pl[seat] = replace(p, chips=min(p.chips + 1, SPEC["limits"]["chips_max"]), placed="")
        elif eff == "set_turn_order":
            pass  # handled in _finish_round
        else:
            need.append(seat)
    s = replace(s, players=tuple(pl))
    if need:
        return replace(s, phase="resolve", queue=tuple(need))
    return _finish_round(s, rng)


def _apply_resolve(s, seat, p, a, rng):
    sp = p.placed
    kind = a[0]
    if sp == "add_die" and kind == "gain" and a[1] in addable_dice(s, p.bid):
        p2 = replace(p, nxt=tuple(sorted(p.nxt + (a[1],))))
        info = a[1]
    elif sp == "upgrade_combo" and kind in ("level", "box") and a[1] in CAT:
        ci = CIDX[a[1]]
        if kind == "level":
            p2 = replace(p, levels=p.levels[:ci] + (p.levels[ci] + 1,) + p.levels[ci + 1 :])
        else:
            if p.boxes[ci] - CAT[a[1]]["boxes"] >= CAT[a[1]]["extra_max"]:
                raise ValueError(a)
            p2 = replace(p, boxes=p.boxes[:ci] + (p.boxes[ci] + 1,) + p.boxes[ci + 1 :])
        info = f"{kind}:{a[1]}"
    elif sp == "remove_die" and kind == "drop" and pool_size(p) > SPEC["limits"]["pool_min"]:
        t = a[1]
        if t in p.nxt:
            lst = list(p.nxt)
            lst.remove(t)
            p2 = replace(p, nxt=tuple(lst))
        elif any(d[0] == t for d in p.action):
            j = next(i for i, d in enumerate(p.action) if d[0] == t)
            p2 = replace(p, action=p.action[:j] + p.action[j + 1 :])
        elif t in p.current:
            lst = list(p.current)
            lst.remove(t)
            p2 = replace(p, current=tuple(lst))
        else:
            raise ValueError(a)
        info = t
    else:
        raise ValueError(a)
    p2 = replace(p2, placed="")
    s = _set(s, seat, p2, queue=s.queue[1:])
    s = _log(s, ("res", seat, s.round, sp, p.bid, info))
    if s.queue:
        return s
    return _finish_round(s, rng)


def _finish_round(s, rng):
    pl = []
    for p in s.players:
        nxt = tuple(sorted(p.nxt + tuple(t for t, _ in p.action)))
        cur = p.current
        if not cur:
            cur, nxt = nxt, ()
        pl.append(replace(p, current=cur, nxt=nxt, action=(), bid=0, placed="", hand=()))
    order = s.order
    if s.cfg.order == "rotate":
        nord = order[1:] + order[:1]
    else:
        occ = s.board.get("turn_order", ())
        first = sorted(occ, key=lambda x: (-s.players[x].bid, order.index(x)))
        nord = tuple(first) + tuple(x for x in order if x not in occ)
    rnd = s.round + 1
    s = replace(s, players=tuple(pl), round=rnd, board={}, queue=(), chain=0, order=nord, pos=0)
    if rnd >= ROUNDS:
        return replace(s, phase="over")
    s = _log(s, ("round", rnd, nord))
    return _begin_player(s, rng)


def to_json(s: State) -> dict:
    def pj(p: Player) -> dict:
        return {
            "current": list(p.current),
            "next": list(p.nxt),
            "pull": p.pull,
            "chips": p.chips,
            "levels": dict(zip(CATS, p.levels, strict=True)),
            "boxes": dict(zip(CATS, p.boxes, strict=True)),
            "filled": dict(zip(CATS, p.filled, strict=True)),
            "hand": [list(d) for d in p.hand],
            "action": [list(d) for d in p.action],
            "bid": p.bid,
            "placed": p.placed,
            "score": total(p),
        }

    return {
        "round": s.round,
        "phase": s.phase,
        "order": list(s.order),
        "current": current(s),
        "players": [pj(p) for p in s.players],
        "board": {k: list(v) for k, v in s.board.items()},
        "options": dict(s.cfg.__dict__),
    }

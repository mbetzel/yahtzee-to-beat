"""Dieabolical rules v0.3.0 (see README + spec/game.yaml). Pure: all randomness via the passed rng.

Round: per player (turn order) pull -> hold -> score; then Action phase (rotation of placement
turns), Return, resolve tasks (choices), shop refill/refresh, next round.
Actions are hashable tuples:
  draft:   ("keep", joker)
  pull:    ("pull", types)
  hold:    ("hold", idxs)  ("flip", i)
  score:   ("score", cat, commit_values)  ("chip", i, delta)  ("flip", i)
           ("scratch", cat, keep_idxs): keep_idxs = hand indices that stay Action dice
  place:   ("place", key, idxs)  ("pass",)
  resolve: ("gain", dtype) ("drop", dtype) ("buy", card, discard) ("take", discard)
           ("seat", pos) ("skip",)
"""

from __future__ import annotations

import itertools
import random
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache, lru_cache

from engine.spec import SPEC

CAT = SPEC["categories"]
CATS = tuple(CAT)
CIDX = {c: i for i, c in enumerate(CATS)}
SP = SPEC["spaces"]
DICE = SPEC["dice"]
DTYPES = tuple(DICE)
UPPER = tuple(c for c in CATS if CAT[c]["section"] == "upper")
ROUNDS = SPEC["rounds"]
LIM = SPEC["limits"]
SHOP = SPEC["shop"]
JO = SPEC["jokers_only"]
CONS = JO["consumables"]
JOKERS = SPEC["jokers"]
SCR = SPEC["scratch_rules"]
BASE_BOXES = tuple(CAT[c]["boxes"] if isinstance(CAT[c]["boxes"], int) else 0 for c in CATS)
OPT_DEFAULT = {k: v[0] for k, v in SPEC["options"].items()}
TASK_PRIO = {"gain": 1, "drop": 1, "buy": 2, "take": 2, "seat": 3}
ALL_DICE = 99  # scratch cap "all"


@dataclass(frozen=True)
class Config:
    n: int
    board: str
    shop_mode: str
    pull_cost: str
    seat_space: str
    face_chip_gain: int
    scratch_rule: str
    scrapper_keep: object
    dice_set: str
    jokers: str
    action_phase: str


def make_config(n: int, **ov) -> Config:
    if not SPEC["players"]["min"] <= n <= SPEC["players"]["max"]:
        raise ValueError(f"players {n}")
    o = dict(OPT_DEFAULT)
    for k, v in ov.items():
        if k not in o or v not in SPEC["options"][k]:
            raise ValueError(f"bad option {k}={v}")
        o[k] = v
    if o["board"] == "jokers_only":
        o["shop_mode"] = "cards"
    return Config(n=n, **o)


def jokers_limit(cfg: Config) -> int:
    return SHOP["jokers_max"][cfg.n]


def row_size(cfg: Config) -> int:
    if cfg.board == "jokers_only":
        return cfg.n + 2  # jokers_only.row = players_plus_2
    return SHOP["row"]


def dice_types(cfg: Config) -> tuple:
    """Die types in play: plain d6 plus the variants of options.dice_set."""
    return ("d6", *SPEC["dice_sets"][cfg.dice_set])


def supply0(cfg: Config) -> tuple:
    sup = SPEC["components"]["supply"]
    on = dice_types(cfg)
    return tuple(sup.get(t, 0) if t in on else 0 for t in DTYPES)


def scrapper_in_deck(cfg: Config) -> bool:
    return SCR[cfg.scratch_rule]["scrapper"] is not None


def deck_cards(cfg: Config) -> list:
    """All cards of the joker deck for this config (before gifts)."""
    if cfg.jokers != "on":
        return []
    deck = [j for j in JOKERS if j != "scrapper" or scrapper_in_deck(cfg)]
    if cfg.board == "jokers_only":
        on = dice_types(cfg)
        for cid, c in CONS.items():
            eff = c["effect"]
            if "gain_die" in eff and eff["gain_die"] not in on:
                continue
            if "remove_die" in eff and cfg.dice_set == "none":
                continue
            deck.append(cid)
    return deck


@dataclass(frozen=True)
class Player:
    current: tuple = ()
    nxt: tuple = ()
    pull: int = 0
    chips: int = 0
    jokers: tuple = ()
    filled: tuple = ()
    upper: int = 0
    lower: int = 0
    bonus: int = 0
    pulled: tuple = ()
    need: int = 0
    hand: tuple = ()  # rolled dice ((dtype, value), ...) during Roll
    rolls_left: int = 0
    flips_left: int = 0
    action: tuple = ()  # Action dice still in hand
    passed: bool = False
    drops: int = 0
    dealt: tuple = ()
    upgrades: int = 0  # Pull upgrades bought (Upgrade Pull space, Long Arms): escalate pricing


@dataclass(frozen=True)
class State:
    cfg: Config
    players: tuple
    round: int
    phase: str  # draft pull hold score place resolve over
    order: tuple
    pos: int
    queue: tuple
    board: dict  # key -> tuple of (seat, dice)
    tasks: tuple
    deck: tuple
    discard: tuple
    row: tuple
    supply: tuple
    picks: tuple  # ((seat, pos), ...) seat choices this round
    bought: bool  # a shop card was taken this round
    log: tuple


# ---------------------------------------------------------------- joker effects
@dataclass(frozen=True)
class Fx:
    rolls: int = 0
    wild: bool = False
    flip: int = 0
    chips_round: int = 0
    chips_cap: int = 0
    pull_discount: int = 0
    pull_over: int = 0
    scrapper: bool = False
    mult: tuple = ()  # (jid, cats, x)
    parity: tuple = ()  # (jid, parity, pts)
    pocket: tuple = ()  # (jid, per, pts)
    kin: tuple = ()  # (jid, cats, pts)
    add: tuple = ()  # (jid, cats, pts)
    boxes: tuple = ()  # (jid, cat, n)
    bx: dict | None = None  # cat -> extra boxes
    ladder: tuple | None = None  # (jid, threshold, points)


@cache
def fx(jokers: tuple) -> Fx:
    d: dict = {
        "rolls": 0,
        "wild": False,
        "flip": 0,
        "chips_round": 0,
        "chips_cap": 0,
        "pull_discount": 0,
        "pull_over": 0,
        "scrapper": False,
        "mult": [],
        "parity": [],
        "pocket": [],
        "kin": [],
        "add": [],
        "boxes": [],
        "ladder": None,
    }
    for jid in jokers:
        e = JOKERS[jid]["effect"]
        d["rolls"] += e.get("rolls", 0)
        d["wild"] = d["wild"] or "wild" in e
        d["flip"] += e.get("flip", 0)
        d["chips_round"] += e.get("chips_per_round", 0)
        d["chips_cap"] += e.get("chips_max", 0)
        d["pull_discount"] += e.get("pull_discount", 0)
        d["pull_over"] += e.get("pull_max", 0)
        d["scrapper"] = d["scrapper"] or "scratch" in e
        if "mult" in e:
            d["mult"].append((jid, tuple(e["mult"]["cats"]), e["mult"]["x"]))
        if "add_if_all" in e:
            d["parity"].append((jid, e["add_if_all"]["parity"], e["add_if_all"]["pts"]))
        if "add_per_action_dice" in e:
            k = e["add_per_action_dice"]
            d["pocket"].append((jid, k["per"], k["pts"]))
        if "add_per_pattern_die" in e:
            k = e["add_per_pattern_die"]
            d["kin"].append((jid, tuple(k["cats"]), k["pts"]))
        if "add" in e:
            d["add"].append((jid, tuple(e["add"]["cats"]), e["add"]["pts"]))
        for cat, k in e.get("boxes", {}).items():
            d["boxes"].append((jid, cat, k))
        if "upper_bonus" in e:
            ub = e["upper_bonus"]
            d["ladder"] = (jid, ub["threshold"], ub["points"])
    bx: dict = {}
    for _, cat, k in d["boxes"]:
        bx[cat] = bx.get(cat, 0) + k
    d["bx"] = bx
    return Fx(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items()})


def pull_max_for(p: Player) -> int:
    return LIM["pull_max"] + fx(p.jokers).pull_over


def pull_eff(p: Player) -> int:
    return min(p.pull, pull_max_for(p))


def chips_cap(p: Player) -> int:
    return LIM["chips_max"] + fx(p.jokers).chips_cap


def joker_rows_used(p: Player) -> int:
    return sum(max(0, p.filled[i] - BASE_BOXES[i]) for i in range(len(CATS)))


def allowed_boxes(p: Player, cat: str) -> int:
    return BASE_BOXES[CIDX[cat]] + fx(p.jokers).bx.get(cat, 0)


def open_boxes(p: Player, cat: str) -> int:
    i = CIDX[cat]
    n = allowed_boxes(p, cat) - p.filled[i]
    if (
        n > 0
        and p.filled[i] >= BASE_BOXES[i]
        and joker_rows_used(p) >= SPEC["score_sheet"]["joker_rows"]
    ):
        return 0
    return max(0, n)


def ub_rule(p: Player) -> tuple:
    ld = fx(p.jokers).ladder
    if ld:
        return ld[1], ld[2]
    ub = SPEC["upper_bonus"]
    return ub["threshold"], ub["points"]


def total(p: Player) -> int:
    thr, pts = ub_rule(p)
    return p.upper + p.lower + p.bonus + (pts if p.upper >= thr else 0)


def pool_size(p: Player) -> int:
    return len(p.current) + len(p.nxt) + len(p.action)


def opposite(dtype: str, v: int) -> int:
    f = DICE[dtype]["faces"]  # opposite faces mirror about the midpoint: faces[i] <-> faces[5-i]
    return min(f) + max(f) - v


# ---------------------------------------------------------------- scoring
def _submultisets(cnt: dict, lo: int, hi: int):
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


def score_options(cat: str, vals, wild: bool = False) -> dict:
    """{commit_values (sorted tuple): base score} for `cat` given rolled values. Do not mutate."""
    return _score_options(cat, tuple(sorted(vals)), wild)


def _groups(cnt: Counter, sizes: tuple, wild: bool):
    """Commit lists for distinct-valued groups of `sizes` (1s wild if `wild`)."""
    vals = [v for v in range(1, 7) if cnt[v]]
    seen = set()
    for assign in itertools.permutations(vals, len(sizes)):
        if len(set(sizes)) == 1 and list(assign) != sorted(assign):
            continue
        commit: list = []
        deficit = 0
        ok = True
        for v, k in zip(assign, sizes, strict=True):
            nat = min(cnt[v], k)
            if v == 1 and nat < k:
                ok = False
                break
            deficit += k - nat
            commit += [v] * nat
        if not ok:
            continue
        pool = cnt[1] - (commit.count(1) if 1 in assign else 0) if wild else 0
        if deficit > pool:
            continue
        commit += [1] * deficit
        t = tuple(sorted(commit))
        if t not in seen:
            seen.add(t)
            yield t


@lru_cache(maxsize=300_000)
def _score_options(cat: str, vals: tuple, wild: bool) -> dict:
    c = CAT[cat]
    cnt = Counter(vals)
    out: dict = {}
    pat = c.get("pattern")
    sc = c["score"]
    x = c.get("x", 1)
    maxsum = LIM["commit_max_sum"]

    def put(commit):
        commit = tuple(sorted(commit))
        out[commit] = sum(commit) * x if sc in ("sum", "count_x_face") else sc

    if c["commit"] == "matching":
        f = c["face"]
        if cnt[f]:
            put((f,) * cnt[f])
        return out
    if "any" in pat:
        for v in sorted(cnt):
            rest = list(vals)
            rest.remove(v)
            rest.sort(reverse=True)
            for k in range(0, min(len(rest), maxsum - 1) + 1):
                put((v, *rest[:k]))
        return out
    if "count" in pat:
        low = vals[: pat["count"]]
        if len(low) == pat["count"] and sum(low) <= pat["max_sum"]:
            put(low)
        return out
    if "run" in pat:
        L = pat["run"]
        for s in sorted(cnt):
            if all(cnt[s + k] for k in range(L)):
                put(tuple(range(s, s + L)))
        return out
    kind = tuple(pat["kind"])
    if len(kind) == 1 and kind[0] >= 5:  # k+ alike, all matching committed
        for v in cnt:
            extra = cnt[1] if (wild and v != 1) else 0
            if cnt[v] + extra >= kind[0]:
                put((v,) * cnt[v] + (1,) * extra)
        return out
    if len(kind) == 1:
        k0 = kind[0]
        for v in cnt:
            nat = min(cnt[v], k0)
            deficit = k0 - nat
            pool = cnt[1] - (nat if v == 1 else 0) if wild else 0
            if deficit and (v == 1 or deficit > pool):
                continue
            pattern = [v] * nat + [1] * deficit
            if c["commit"] == "pattern":
                put(pattern)
                continue
            rest = list(vals)
            for d in pattern:
                rest.remove(d)
            rest.sort(reverse=True)
            for k in range(0, min(len(rest), maxsum - k0) + 1):
                put(pattern + rest[:k])
        return out
    for t in _groups(cnt, kind, wild):
        put(t)
    return out


def pattern_len(cat: str, commit: tuple) -> int:
    kind = CAT[cat].get("pattern", {}).get("kind")
    if not kind:
        return 0
    if len(kind) == 1 and kind[0] in (3, 4):
        return kind[0]
    return len(commit)


def points(f: Fx, cat: str, commit: tuple, base: int, n_action: int, detail: bool = False):
    """Box points after jokers. Order: base (incl. category x) -> mult -> add (only if base > 0)."""
    pts = base
    att: list = []
    for jid, cats, x in f.mult:
        if cat in cats:
            new = pts * x
            att.append((jid, new - pts))
            pts = new
    if base > 0:
        for jid, par, add in f.parity:
            r = 0 if par == "even" else 1
            if commit and all(v % 2 == r for v in commit):
                pts += add
                att.append((jid, add))
        for jid, per, add in f.pocket:
            d = add * (n_action // per)
            pts += d
            if d:
                att.append((jid, d))
        for jid, cats, add in f.kin:
            if cat in cats:
                d = add * pattern_len(cat, commit)
                pts += d
                att.append((jid, d))
        for jid, cats, add in f.add:
            if cat in cats:
                pts += add
                att.append((jid, add))
    return (pts, att) if detail else pts


def scratch_cap(cfg: Config, p: Player, can_score: bool):
    """Rolled dice that may stay Action dice if `p` scratches now (ALL_DICE = all); None = illegal.

    Voluntary scratch per `scratch_rules` (base, or the Scrapper entry for its holder). A
    non-voluntary scratch is a forced zero: only when no open box can score.
    """
    r = SCR[cfg.scratch_rule]
    ent = r["base"]
    if r["scrapper"] is not None and fx(p.jokers).scrapper:
        ent = r["scrapper"]
    if can_score and not ent["voluntary"]:
        return None
    k = ent["action_max"]
    if k == "keep":
        k = cfg.scrapper_keep
    return ALL_DICE if k == "all" else int(k)


def can_score(p: Player) -> bool:
    f = fx(p.jokers)
    vals = [v for _, v in p.hand]
    return any(open_boxes(p, c) > 0 and score_options(c, vals, f.wild) for c in CATS)


def keep_sets(hand: tuple, k: int):
    """Canonical index tuples of exactly min(k, len(hand)) dice that stay Action dice."""
    k = min(k, len(hand))
    if k >= len(hand):
        yield tuple(range(len(hand)))
        return
    for h in holds(hand):
        if len(h) == k:
            yield h


def action_points(s: State, a: tuple) -> int:
    """Points a ("score", cat, commit) action would earn for the acting seat."""
    if a[0] == "scratch":
        return SPEC["scratch"]["score"]
    p = s.players[current(s)]
    f = fx(p.jokers)
    cat, commit = a[1], a[2]
    base = score_options(cat, [v for _, v in p.hand], f.wild)[commit]
    return points(f, cat, commit, base, len(p.hand) - len(commit))


def holds(hand: tuple):
    """Canonical hold index-tuples: one representative per distinct (type,value) multiset."""
    groups: dict = {}
    for i, d in enumerate(hand):
        groups.setdefault(d, []).append(i)
    glist = list(groups.values())
    for ks in itertools.product(*[range(len(g) + 1) for g in glist]):
        yield tuple(sorted(i for g, k in zip(glist, ks, strict=True) for i in g[:k]))


def canon_hold(hand: tuple, idxs) -> tuple:
    want = Counter(hand[i] for i in idxs)
    out = []
    for i, d in enumerate(hand):
        if want[d] > 0:
            want[d] -= 1
            out.append(i)
    return tuple(sorted(out))


def _pull_options(cur: tuple, need: int):
    for sub in _submultisets(Counter(cur), need, need):
        yield ("pull", sub)


# ---------------------------------------------------------------- spaces / row
def _name(key: str) -> str:
    return "card" if key.startswith("card:") else key.split("#")[0]


def _unit(key: str) -> str:
    return key if key.startswith("card:") else key.split("#")[0]


def is_shared(cfg: Config, name: str) -> bool:
    return name in ("turn_order", "cash_in") or (name == "shop" and cfg.shop_mode == "shared")


def _space_on(cfg: Config, name: str) -> bool:
    w = SP[name]["when"]
    return (
        w == "always"
        or (w == "dice" and cfg.dice_set != "none")
        or (w == "seat_separate" and cfg.seat_space == "separate")
    )


@cache
def static_keys(cfg: Config) -> tuple:
    if cfg.board == "jokers_only":
        names = [*JO["spaces"], "turn_order"]
    else:
        names = list(SP)
    keys = []
    for sp in names:
        if not _space_on(cfg, sp):
            continue
        n = SP[sp].get("slots", {}).get(cfg.n, 1)
        keys += [sp if i == 0 else f"{sp}#{i}" for i in range(n)]
    if cfg.board == "spaces" and cfg.jokers == "on" and cfg.shop_mode == "shared":
        keys.append("shop")
    return tuple(keys)


def space_keys(s: State) -> tuple:
    cfg = s.cfg
    if cfg.jokers == "on" and cfg.shop_mode == "cards":
        return static_keys(cfg) + tuple(f"card:{c}" for c in s.row)
    return static_keys(cfg)


def pull_min_bid(cfg: Config, p: Player) -> int:
    c = SPEC["pull_cost"][cfg.pull_cost]
    return max(0, c["min_bid"] + c.get("step", 0) * p.upgrades - fx(p.jokers).pull_discount)


def card_cost(cfg: Config, cid: str, p: Player | None = None) -> int:
    base = JOKERS[cid]["cost"] if cid in JOKERS else CONS[cid]["cost"]
    return pull_min_bid(cfg, p) if base == "pull" else base


def _is_pull_card(cid: str) -> bool:
    return cid in CONS and "pull" in CONS[cid]["effect"]


def open_spaces(s: State, seat: int) -> list:
    """[(key, min bid needed)] the seat may place on now (before checking its dice)."""
    p, cfg = s.players[seat], s.cfg
    held = {_unit(k) for k, st in s.board.items() for x in st if x[0] == seat}
    out = []
    for key in space_keys(s):
        if _unit(key) in held:
            continue
        name = _name(key)
        need = 0
        if name == "shop":
            if not s.row:
                continue
            need = min(card_cost(cfg, c, p) for c in s.row)
        elif name == "card":
            cid = key[5:]
            if _is_pull_card(cid) and p.pull >= pull_max_for(p):
                continue
            need = card_cost(cfg, cid, p)
        elif name == "upgrade_pull":
            if p.pull >= pull_max_for(p):
                continue
            need = pull_min_bid(cfg, p)
        elif name == "remove_die" and pool_size(p) <= LIM["pool_min"]:
            continue
        elif name == "add_die" and not any(s.supply):
            continue
        st = s.board.get(key, ())
        if st and not is_shared(cfg, name):
            need = max(need, sum(v for _, v in st[0][1]) + 1)
        out.append((key, need))
    return out


def dice_bid(dice) -> int:
    return sum(v for _, v in dice)


# ---------------------------------------------------------------- contract
def new_game(
    n_players: int,
    rng: random.Random,
    options: dict | None = None,
    gifts: dict | None = None,
    draft: bool = True,
) -> State:
    """gifts: {seat: joker id | "pull"} given at setup (probes); any gift skips the start draft."""
    cfg = make_config(n_players, **(options or {}))
    st = SPEC["setup"]
    cur = tuple(sorted(t for t, k in st["current"].items() for _ in range(k)))
    nxt = tuple(sorted(t for t, k in st["next"].items() for _ in range(k)))
    pl = Player(current=cur, nxt=nxt, pull=st["pull"], chips=st["chips"], filled=(0,) * len(CATS))
    seats = list(range(n_players))
    rng.shuffle(seats)
    on = cfg.jokers == "on"
    deck = deck_cards(cfg)
    players = [pl] * n_players
    gifts = gifts or {}
    for seat, jid in gifts.items():
        if jid == "pull":
            players[seat] = replace(
                players[seat], pull=min(players[seat].pull + 1, LIM["pull_max"])
            )
            continue
        if jid in deck:
            deck.remove(jid)
        players[seat] = replace(players[seat], jokers=(jid,))
    rng.shuffle(deck)
    s = State(
        cfg,
        tuple(players),
        0,
        "pull",
        tuple(seats),
        0,
        (),
        {},
        (),
        tuple(deck),
        (),
        (),
        supply0(cfg),
        (),
        False,
        (("round", 0, tuple(seats)),),
    )
    if on and draft and not gifts:
        pool = [j for j in s.deck if j in JOKERS]
        dealt = [
            pool[i * SHOP["start_deal"] : (i + 1) * SHOP["start_deal"]] for i in range(n_players)
        ]
        taken = {j for d in dealt for j in d}
        pls = list(s.players)
        for i, seat in enumerate(seats):
            pls[seat] = replace(pls[seat], dealt=tuple(dealt[i]))
        s = replace(
            s, players=tuple(pls), deck=tuple(j for j in s.deck if j not in taken), phase="draft"
        )
        return s
    return _start_game(s, rng)


def _start_game(s: State, rng) -> State:
    s = _refill(s, rng)
    s = _log(s, ("row", 0, s.row), ("held", 0, tuple(len(p.jokers) for p in s.players)))
    return _begin_player(replace(s, pos=0, phase="pull"), rng)


def current(s: State) -> int:
    if s.phase in ("draft", "pull", "hold", "score"):
        return s.order[s.pos]
    if s.phase == "place":
        return s.queue[0]
    if s.phase == "resolve":
        return s.tasks[0][1]
    return -1


def is_over(s: State) -> bool:
    return s.phase == "over"


def scores(s: State) -> list:
    return [total(p) for p in s.players]


def _set(s: State, seat: int, p: Player, **kw) -> State:
    pl = list(s.players)
    pl[seat] = p
    return replace(s, players=tuple(pl), **kw)


def _log(s: State, *ev) -> State:
    return replace(s, log=s.log + tuple(ev))


def _roll(types, rng) -> tuple:
    return tuple((t, rng.choice(DICE[t]["faces"])) for t in types)


# ---------------------------------------------------------------- legal
def discard_options(s: State, p: Player, cid: str) -> list:
    if cid in CONS or len(p.jokers) < jokers_limit(s.cfg):
        return [""]
    return list(p.jokers)


def legal(s: State) -> list:
    if s.phase == "over":
        return []
    seat = current(s)
    p = s.players[seat]
    ph = s.phase
    if ph == "draft":
        return [("keep", j) for j in p.dealt]
    if ph == "pull":
        return list(_pull_options(p.current, p.need))
    if ph in ("hold", "score"):
        out: list = []
        if p.flips_left > 0:
            seen: set = set()
            for i, d in enumerate(p.hand):
                if d not in seen and opposite(*d) != d[1]:
                    out.append(("flip", i))
                seen.add(d)
        if ph == "hold":
            return out + [("hold", h) for h in holds(p.hand)]
        f = fx(p.jokers)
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
        scorable = False
        for c in CATS:
            if open_boxes(p, c) <= 0:
                continue
            for commit in score_options(c, vals, f.wild):
                out.append(("score", c, commit))
                scorable = True
        cap = scratch_cap(s.cfg, p, scorable)
        if cap is not None:
            for c in CATS:
                if open_boxes(p, c) > 0:
                    out += [("scratch", c, k) for k in keep_sets(p.hand, cap)]
        return out
    if ph == "place":
        return place_legal(s, seat)
    return task_legal(s)


def place_legal(s: State, seat: int) -> list:
    p = s.players[seat]
    out: list = [("pass",)]
    subs = [h for h in holds(p.action) if h]
    for key, need in open_spaces(s, seat):
        for h in subs:
            if sum(p.action[i][1] for i in h) >= need:
                out.append(("place", key, h))
    return out


def task_legal(s: State) -> list:
    t = s.tasks[0]
    kind, seat = t[0], t[1]
    p = s.players[seat]
    if kind == "gain":
        out = [("gain", d) for i, d in enumerate(DTYPES) if s.supply[i] > 0]
        return out or [("skip",)]
    if kind == "drop":
        if pool_size(p) <= LIM["pool_min"]:
            return [("skip",)]
        return [("drop", d) for d in sorted(set(p.current + p.nxt))]
    if kind == "buy":
        bid = t[2]
        out = [("skip",)]
        for cid in s.row:
            if card_cost(s.cfg, cid, p) <= bid:
                out += [("buy", cid, d) for d in discard_options(s, p, cid)]
        return out
    if kind == "take":
        cid = t[2]
        return [("take", d) for d in discard_options(s, p, cid)] + [("skip",)]
    if kind == "seat":
        taken = {x[1] for x in s.picks}
        return [("seat", i) for i in range(s.cfg.n) if i not in taken]
    raise AssertionError(kind)


# ---------------------------------------------------------------- roll phase
def _begin_player(s: State, rng) -> State:
    seat = s.order[s.pos]
    p = s.players[seat]
    f = fx(p.jokers)
    chips = min(p.chips + f.chips_round, chips_cap(p)) if f.chips_round else p.chips
    s = _set(
        s,
        seat,
        replace(p, pulled=(), need=pull_eff(p), chips=chips, flips_left=f.flip, hand=()),
        phase="pull",
    )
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
        if len(set(cur)) == 1:
            pulled += cur[:need]
            cur = cur[need:]
            need = 0
            break
        p2 = replace(
            p, current=tuple(sorted(cur)), nxt=tuple(sorted(nxt)), pulled=tuple(pulled), need=need
        )
        return _set(s, seat, p2, phase="pull")
    hand = _roll(pulled, rng)
    rl = SPEC["rolls_per_turn"] + fx(p.jokers).rolls - 1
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
    return _log(s, ("pull", seat, s.round, len(hand), pull_eff(p), p.pull >= pull_max_for(p)))


def apply(s: State, a: tuple, rng: random.Random) -> State:
    if s.phase == "over":
        raise ValueError("game over")
    seat = current(s)
    p = s.players[seat]
    kind = a[0]
    ph = s.phase
    if ph == "draft":
        if kind != "keep" or a[1] not in p.dealt:
            raise ValueError(a)
        back = tuple(j for j in p.dealt if j != a[1])
        s = _set(s, seat, replace(p, jokers=(a[1],), dealt=()), deck=s.deck + back)
        s = _log(s, ("start", seat, a[1], p.dealt))
        if s.pos + 1 < s.cfg.n:
            return replace(s, pos=s.pos + 1)
        deck = list(s.deck)
        rng.shuffle(deck)
        return _start_game(replace(s, deck=tuple(deck)), rng)
    if ph == "pull":
        if kind != "pull" or len(a[1]) != p.need:
            raise ValueError(a)
        cur = list(p.current)
        for t in a[1]:
            cur.remove(t)
        p2 = replace(p, current=tuple(cur), pulled=p.pulled + tuple(a[1]), need=0)
        return _advance_pull(_set(s, seat, p2), rng)
    if kind == "flip" and ph in ("hold", "score"):
        i = a[1]
        if p.flips_left <= 0 or not 0 <= i < len(p.hand):
            raise ValueError(a)
        t, v = p.hand[i]
        hand = p.hand[:i] + ((t, opposite(t, v)),) + p.hand[i + 1 :]
        return _set(s, seat, replace(p, hand=hand, flips_left=p.flips_left - 1))
    if ph == "hold":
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
    if ph == "score":
        return _apply_score(s, seat, p, a, rng)
    if ph == "place":
        return _apply_place(s, seat, p, a, rng)
    return _apply_task(s, seat, p, a, rng)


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
    f = fx(p.jokers)
    att: list = []
    scr = 0  # 0 score, 1 voluntary scratch, 2 forced zero (no open box could score)
    if kind == "scratch":
        scorable = can_score(p)
        cap = scratch_cap(s.cfg, p, scorable)
        keep = tuple(sorted(set(a[2])))
        if cap is None or len(keep) > cap or any(not 0 <= i < len(p.hand) for i in keep):
            raise ValueError(a)
        commit, pts = (), SPEC["scratch"]["score"]
        left = [p.hand[i] for i in keep]
        used = [d[0] for i, d in enumerate(p.hand) if i not in keep]
        scr = 1 if scorable else 2
    else:
        commit = tuple(sorted(a[2]))
        opts = score_options(cat, [v for _, v in p.hand], f.wild)
        if commit not in opts:
            raise ValueError(a)
        pts, att = points(f, cat, commit, opts[commit], len(p.hand) - len(commit), True)
        if p.filled[ci] >= BASE_BOXES[ci]:  # a joker-sourced box: attribute its base score
            owner = next((j for j, c, _ in f.boxes if c == cat), None)
            if owner:
                att.append((owner, opts[commit]))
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
        flips_left=0,
    )
    s = _set(s, seat, p2)
    s = _log(
        s,
        (
            "score",
            seat,
            s.round,
            cat,
            pts,
            len(commit),
            dice_bid(left),
            len(left),
            scr,
            tuple(att),
        ),
    )
    pos = s.pos + 1
    if pos < s.cfg.n:
        return _begin_player(replace(s, pos=pos), rng)
    return _start_action(replace(s, pos=pos), rng)


# ---------------------------------------------------------------- action phase
def _start_action(s: State, rng) -> State:
    s = replace(
        s,
        board={},
        tasks=(),
        picks=(),
        bought=False,
        players=tuple(replace(p, passed=False) for p in s.players),
    )
    if s.cfg.action_phase == "off":
        return _start_resolve(s, rng)
    return _next_lap(s, rng)


def _next_lap(s: State, rng) -> State:
    q = tuple(x for x in s.order if not s.players[x].passed and s.players[x].action)
    if not q:
        return _start_resolve(s, rng)
    return replace(s, phase="place", queue=q)


def _subset_bid(p: Player, idxs) -> tuple:
    idxs = tuple(sorted(set(idxs)))
    if not idxs or idxs[0] < 0 or idxs[-1] >= len(p.action):
        raise ValueError(idxs)
    return idxs, tuple(p.action[i] for i in idxs)


def _apply_place(s, seat, p, a, rng):
    queue = s.queue[1:]
    if a[0] == "pass":
        s = _log(s, ("pass", seat, s.round, dice_bid(p.action)))
        s = _set(s, seat, replace(p, passed=True), queue=queue)
        return _after_turn(s, rng)
    if a[0] != "place":
        raise ValueError(a)
    key = a[1]
    need = dict(open_spaces(s, seat)).get(key)
    if need is None:
        raise ValueError(a)
    idxs, dice = _subset_bid(p, a[2])
    bid = dice_bid(dice)
    if bid < need:
        raise ValueError(a)
    board = dict(s.board)
    stacks = board.get(key, ())
    pl = list(s.players)
    kind = "new"
    if stacks and not is_shared(s.cfg, _name(key)):
        kind = "bump"
        (oseat, odice) = stacks[0]
        board[key] = ((seat, dice),)
        po = pl[oseat]
        pl[oseat] = replace(po, action=po.action + odice, passed=False)
        queue = (oseat,) + tuple(x for x in queue if x != oseat)
        s = _log(s, ("bump", oseat, seat, s.round, key, dice_bid(odice), bid))
    else:
        board[key] = stacks + ((seat, dice),)
    keep = tuple(d for i, d in enumerate(p.action) if i not in idxs)
    pl[seat] = replace(pl[seat], action=keep)
    s = _log(s, ("place", seat, s.round, key, bid, len(dice), kind, len(stacks)))
    s = replace(s, players=tuple(pl), board=board, queue=queue)
    return _after_turn(s, rng)


def _after_turn(s, rng):
    q = tuple(x for x in s.queue if not s.players[x].passed and s.players[x].action)
    if q:
        return replace(s, queue=q)
    return _next_lap(replace(s, queue=()), rng)


# ---------------------------------------------------------------- shop mechanics
def _draw(s: State, rng) -> tuple:
    deck, disc = list(s.deck), list(s.discard)
    if not deck and disc:
        rng.shuffle(disc)
        deck, disc = disc, []
    if not deck:
        return None, s
    c = deck.pop(0)
    return c, replace(s, deck=tuple(deck), discard=tuple(disc))


def _refill(s: State, rng) -> State:
    if s.cfg.jokers != "on":
        return s
    size = row_size(s.cfg)
    row = list(s.row)
    while len(row) < size:
        c, s = _draw(s, rng)
        if c is None:
            s = _log(s, ("rowshort", s.round, len(row), size))
            break
        row.append(c)
    return replace(s, row=tuple(row))


def _acquire(s, seat, cid, disc, via, bid) -> State:
    """Take `cid` from the row: jokers go to the hand, consumables resolve and are discarded."""
    p = s.players[seat]
    row = tuple(c for c in s.row if c != cid)
    discard = list(s.discard)
    s = replace(s, row=row, bought=True)
    if cid in CONS:
        discard.append(cid)
        eff = CONS[cid]["effect"]
        if "gain_die" in eff:
            ti = DTYPES.index(eff["gain_die"])
            if s.supply[ti] > 0:
                sup = list(s.supply)
                sup[ti] -= 1
                p = replace(p, nxt=tuple(sorted(p.nxt + (eff["gain_die"],))))
                s = replace(s, supply=tuple(sup))
                s = _log(s, ("gain", seat, s.round, eff["gain_die"], "card"))
            else:
                s = _log(s, ("stockout", seat, s.round, eff["gain_die"]))
        elif "remove_die" in eff:
            s = replace(s, tasks=(("drop", seat, 1),) + s.tasks)
        elif "pull" in eff:
            p = replace(p, pull=min(p.pull + eff["pull"], pull_max_for(p)), upgrades=p.upgrades + 1)
            s = _log(s, ("pullup", seat, s.round, cid, bid))
    else:
        jk = list(p.jokers)
        if disc:
            jk.remove(disc)
            discard.append(disc)
        jk.append(cid)
        p = replace(p, jokers=tuple(sorted(jk)))
    s = replace(_set(s, seat, p), discard=tuple(discard))
    return _log(s, ("acq", seat, s.round, cid, via, disc, bid))


# ---------------------------------------------------------------- resolve
def _start_resolve(s: State, rng) -> State:
    pl = list(s.players)
    sup = list(s.supply)
    tasks = []
    order = {x: i for i, x in enumerate(s.order)}
    gain = s.cfg.face_chip_gain
    for key, stacks in s.board.items():
        name = _name(key)
        for seat, dice in stacks:
            p = pl[seat]
            bid = dice_bid(dice)
            back = tuple(t for t, _ in dice)
            pl[seat] = p = replace(p, nxt=tuple(sorted(p.nxt + back)))
            s = _log(s, ("eff", seat, s.round, name, bid, len(stacks)))
            if name == "upgrade_pull":
                pl[seat] = replace(
                    p, pull=min(p.pull + 1, pull_max_for(p)), upgrades=p.upgrades + 1
                )
                s = _log(s, ("pullup", seat, s.round, name, bid))
            elif name == "face_chip":
                pl[seat] = replace(p, chips=min(p.chips + gain, chips_cap(p)))
            elif name == "cash_in":
                pl[seat] = replace(p, bonus=p.bonus + bid // 2)
                if s.cfg.seat_space == "merged":
                    tasks.append((3, -bid, order[seat], ("seat", seat, bid)))
            elif name == "add_die":
                tasks.append((1, -bid, order[seat], ("gain", seat)))
                s = _log(
                    s,
                    (
                        "addstock",
                        seat,
                        s.round,
                        tuple(DTYPES[i] for i in range(len(sup)) if sup[i] == 0),
                    ),
                )
            elif name == "remove_die":
                tasks.append((1, -bid, order[seat], ("drop", seat, 1)))
            elif name == "shop":
                tasks.append((2, -bid, order[seat], ("buy", seat, bid)))
            elif name == "card":
                tasks.append((2, s.row.index(key[5:]), 0, ("take", seat, key[5:], bid)))
            elif name == "turn_order":
                tasks.append((3, -bid, order[seat], ("seat", seat, bid)))
    for seat, p in enumerate(pl):
        back = tuple(t for t, _ in p.action)
        pl[seat] = replace(p, nxt=tuple(sorted(p.nxt + back)), action=())
    tasks.sort(key=lambda t: t[:3])
    s = replace(
        s,
        players=tuple(pl),
        supply=tuple(sup),
        tasks=tuple(t[3] for t in tasks),
        phase="resolve",
        picks=(),
    )
    return _run_tasks(s, rng)


def _run_tasks(s: State, rng) -> State:
    while s.tasks:
        t = s.tasks[0]
        kind, seat = t[0], t[1]
        p = s.players[seat]
        if kind == "take" and discard_options(s, p, t[2]) == [""]:
            s = replace(s, tasks=s.tasks[1:])
            s = _acquire(s, seat, t[2], "", "card", t[3])
            continue
        if kind == "drop" and pool_size(p) <= LIM["pool_min"]:
            s = replace(s, tasks=s.tasks[1:])
            continue
        if kind == "gain" and not any(s.supply):
            s = replace(s, tasks=s.tasks[1:])
            continue
        if kind == "buy" and not any(card_cost(s.cfg, c, p) <= t[2] for c in s.row):
            s = replace(s, tasks=s.tasks[1:])
            s = _log(s, ("shopbuy", seat, s.round, "", t[2], len(s.row)))
            continue
        if kind == "seat" and s.cfg.n - len(s.picks) == 1:
            taken = {x[1] for x in s.picks}
            pos = next(i for i in range(s.cfg.n) if i not in taken)
            s = replace(s, tasks=s.tasks[1:], picks=s.picks + ((seat, pos),))
            s = _log(s, ("seatpick", seat, s.round, pos, 1))
            continue
        return replace(s, phase="resolve")
    return _end_step(s, rng)


def _apply_task(s, seat, p, a, rng):
    if a not in task_legal(s):
        raise ValueError(a)
    t = s.tasks[0]
    kind = t[0]
    s = replace(s, tasks=s.tasks[1:])
    if kind == "gain":
        if a[0] == "gain":
            ti = DTYPES.index(a[1])
            sup = list(s.supply)
            sup[ti] -= 1
            s = replace(
                _set(s, seat, replace(p, nxt=tuple(sorted(p.nxt + (a[1],))))), supply=tuple(sup)
            )
            s = _log(s, ("res", seat, s.round, "add_die", 0, a[1]))
    elif kind == "drop":
        if a[0] == "drop":
            ti = DTYPES.index(a[1])
            sup = list(s.supply)
            sup[ti] += 1
            if a[1] in p.nxt:
                lst = list(p.nxt)
                lst.remove(a[1])
                p2 = replace(p, nxt=tuple(lst))
            else:
                lst = list(p.current)
                lst.remove(a[1])
                p2 = replace(p, current=tuple(lst))
            p2 = replace(p2, chips=min(p2.chips + t[2], chips_cap(p2)))
            s = replace(_set(s, seat, p2), supply=tuple(sup))
            s = _log(s, ("res", seat, s.round, "remove_die", 0, a[1]))
    elif kind == "buy":
        if a[0] == "buy":
            nrow = len(s.row)
            s = _acquire(s, seat, a[1], a[2], "shop", t[2])
            s = _log(s, ("shopbuy", seat, s.round, a[1], t[2], nrow))
        else:
            s = _log(s, ("shopbuy", seat, s.round, "", t[2], len(s.row)))
    elif kind == "take":
        if a[0] == "take":
            s = _acquire(s, seat, t[2], a[1], "card", t[3])
    elif kind == "seat":
        nopen = s.cfg.n - len(s.picks)
        s = replace(s, picks=s.picks + ((seat, a[1]),))
        s = _log(s, ("seatpick", seat, s.round, a[1], nopen))
    return _run_tasks(s, rng)


def _end_step(s: State, rng) -> State:
    if s.cfg.jokers == "on":
        s = _refill(s, rng)
        if not s.bought and s.row:
            old, row = s.row[0], s.row[1:]
            s = replace(s, row=row, discard=s.discard + (old,))
            s = _refill(s, rng)
            s = _log(s, ("rotate", s.round, old))
    return _finish_round(s, rng)


def _finish_round(s: State, rng) -> State:
    pl = []
    for p in s.players:
        cur, nxt = p.current, p.nxt
        if not cur:
            cur, nxt = nxt, ()
        pl.append(replace(p, current=cur, nxt=nxt, action=(), hand=(), passed=False))
    order = s.order
    slots: list = [None] * s.cfg.n
    for seat, pos in s.picks:
        slots[pos] = seat
    rest = [x for x in order if x not in {q for q, _ in s.picks}]
    nord = tuple(slots[i] if slots[i] is not None else rest.pop(0) for i in range(s.cfg.n))
    rnd = s.round + 1
    s = replace(
        s, players=tuple(pl), round=rnd, board={}, queue=(), tasks=(), order=nord, pos=0, picks=()
    )
    if rnd >= ROUNDS:
        return replace(s, phase="over")
    s = _log(
        s,
        ("round", rnd, nord),
        ("row", rnd, s.row),
        ("held", rnd, tuple(len(p.jokers) for p in pl)),
    )
    return _begin_player(s, rng)


def to_json(s: State) -> dict:
    def pj(p: Player) -> dict:
        return {
            "current": list(p.current),
            "next": list(p.nxt),
            "pull": pull_eff(p),
            "chips": p.chips,
            "jokers": list(p.jokers),
            "filled": dict(zip(CATS, p.filled, strict=True)),
            "hand": [list(d) for d in p.hand],
            "action": [list(d) for d in p.action],
            "passed": p.passed,
            "score": total(p),
        }

    return {
        "round": s.round,
        "phase": s.phase,
        "order": list(s.order),
        "current": current(s),
        "players": [pj(p) for p in s.players],
        "board": {k: [[x[0], [list(d) for d in x[1]]] for x in v] for k, v in s.board.items()},
        "row": list(s.row),
        "options": dict(s.cfg.__dict__),
    }

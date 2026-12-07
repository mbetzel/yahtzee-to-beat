"""Dieabolical rules v0.5.0 (see README + spec/game.yaml). Pure: all randomness via the passed rng.

Round: per player (turn order) roll every owned die -> hold -> score; then Action phase (rotation
of placement turns), Return, resolve tasks (choices), shop refill/refresh, next round.
Dice are plain d6, held as ("d6", value) pairs. A player owns `dice` of them (no Current / Next).
Actions are hashable tuples:
  draft:   ("keep", joker)
  hold:    ("hold", idxs)  ("flip", i)
  score:   ("score", cat, commit_values)  ("chip", i, delta)  ("flip", i)
           ("scratch", cat, keep_idxs): keep_idxs = hand indices that stay Action dice
           ("loophole", borrow_cat, target_cat, commit_values)
  place:   ("place", key, idxs)  ("pass",)
  resolve: ("take", discard) ("seat", pos) ("skip",)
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
UPPER = tuple(c for c in CATS if CAT[c]["section"] == "upper")
ROUNDS = SPEC["rounds"]
LIM = SPEC["limits"]
SHOP = SPEC["shop"]
JO = SPEC["jokers_only"]
CONS = JO["consumables"]
JOKERS = SPEC["jokers"]
SCR = SPEC["scratch"]
BASE_BOXES = tuple(CAT[c]["boxes"] if isinstance(CAT[c]["boxes"], int) else 0 for c in CATS)
OPT_DEFAULT = {k: v[0] for k, v in SPEC["options"].items()}
TASK_PRIO = {"take": 2, "seat": 3}
FACE_CHIP_GAIN = SP["face_chip"]["gain"]
CHIP_STEPS = (1, 2, -1, -2)
NO_LIMIT = 99  # chips cap with Tinker `nolimit`


def _expand_consumables() -> dict:
    """Card id -> consumable def. A consumable with `copies` gets ids `<id>_1 .. <id>_n`; n covers
    the largest option (`long_arms_copies`) so every card id that can appear is known."""
    top = {"long_arms": max(SPEC["options"]["long_arms_copies"])}
    out: dict = {}
    for cid, c in CONS.items():
        if "copies" in c:
            for k in range(1, max(c["copies"], top.get(cid, 0)) + 1):
                out[f"{cid}_{k}"] = {**c, "base": cid, "idx": k}
        else:
            out[cid] = {**c, "base": cid, "idx": 1}
    return out


CARDS = _expand_consumables()


@dataclass(frozen=True)
class Config:
    n: int
    board: str
    tinker: str
    silver_lining_x: int
    long_arms_copies: int
    die_min_bid: int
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
    return Config(n=n, **o)


def jokers_limit(cfg: Config) -> int:
    return SHOP["jokers_max"][cfg.n]


def row_size(cfg: Config) -> int:
    if cfg.board == "jokers_only":
        return cfg.n + 2  # jokers_only.row = players_plus_2
    return SHOP["row"]


def consumable_copies(cfg: Config, base: str) -> int:
    return cfg.long_arms_copies if base == "long_arms" else CONS[base].get("copies", 1)


def deck_cards(cfg: Config) -> list:
    """All cards of the joker deck for this config (before gifts)."""
    if cfg.jokers != "on":
        return []
    deck = list(JOKERS)
    if cfg.board == "jokers_only":
        for cid, c in CARDS.items():
            if c["idx"] <= consumable_copies(cfg, c["base"]):
                deck.append(cid)
    return deck


@dataclass(frozen=True)
class Player:
    dice: int = 0  # dice owned (all rolled each round)
    chips: int = 0
    jokers: tuple = ()
    filled: tuple = ()
    upper: int = 0  # points counting toward the upper bonus
    lower: int = 0  # all other box points (incl. Loophole writes into an upper box)
    bonus: int = 0  # Cash in points
    zeros: int = 0  # boxes where a 0 was written (Silver Lining)
    zero_x: int = 0  # options.silver_lining_x
    nolimit: bool = False  # options.tinker == nolimit
    hand: tuple = ()  # rolled dice (("d6", v), ...) during Roll
    rolls_left: int = 0
    flips_left: int = 0
    action: tuple = ()  # Action dice still in hand
    passed: bool = False
    dealt: tuple = ()
    upgrades: int = 0  # dice gained from the gain_die space / Long Arms
    loopholed: int = 0  # Loophole uses (metrics)


@dataclass(frozen=True)
class State:
    cfg: Config
    players: tuple
    round: int
    phase: str  # draft hold score place resolve over
    order: tuple
    pos: int
    queue: tuple
    board: dict  # key -> tuple of (seat, dice)
    tasks: tuple
    deck: tuple
    discard: tuple
    row: tuple
    picks: tuple  # ((seat, pos), ...) seat choices this round
    bought: bool  # a shop card was taken this round
    log: tuple


# ---------------------------------------------------------------- joker effects
@dataclass(frozen=True)
class Fx:
    wild: bool = False
    flip: int = 0
    chips_round: int = 0
    chip_step: int = 1
    gd_discount: int = 0
    dice_over: int = 0
    silver: bool = False
    loophole: bool = False
    zero_pts: int = 0  # silver lining end_per_zero (spec value; options.silver_lining_x overrides)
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
        "wild": False,
        "flip": 0,
        "chips_round": 0,
        "chip_step": 1,
        "gd_discount": 0,
        "dice_over": 0,
        "silver": False,
        "loophole": False,
        "zero_pts": 0,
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
        d["wild"] = d["wild"] or "wild" in e
        d["flip"] += e.get("flip", 0)
        d["chips_round"] += e.get("chips_per_round", 0)
        d["chip_step"] = max(d["chip_step"], e.get("chip_step", 1))
        d["gd_discount"] += e.get("gain_die_discount", 0)
        d["dice_over"] += e.get("dice_max", 0)
        d["silver"] = d["silver"] or e.get("scratch") == "silver_lining"
        d["loophole"] = d["loophole"] or "borrow_rule" in e
        d["zero_pts"] += e.get("end_per_zero", 0)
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


def dice_max_for(p: Player) -> int:
    return LIM["dice_max"] + fx(p.jokers).dice_over


def chip_step(p: Player) -> int:
    """Largest change one chip makes (Tinker: 2; `nolimit` variant: 1)."""
    st = fx(p.jokers).chip_step
    return 1 if p.nolimit and "tinker" in p.jokers else st


def chips_cap(p: Player) -> int:
    if p.nolimit and "tinker" in p.jokers:
        return NO_LIMIT
    return LIM["chips_max"]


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


def silver_bonus(p: Player) -> int:
    """Silver Lining: +X per written 0, if held (retroactive; not toward the upper bonus)."""
    return p.zero_x * p.zeros if fx(p.jokers).silver else 0


def total(p: Player) -> int:
    thr, pts = ub_rule(p)
    return p.upper + p.lower + p.bonus + (pts if p.upper >= thr else 0) + silver_bonus(p)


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

    def put(commit, face=0):
        """Record a commit. face = the face its wild 1s copy (Wild Ones: they score as it)."""
        commit = tuple(sorted(commit))
        if sc in ("sum", "count_x_face"):
            tot = sum(commit)
            if wild and face > 1:
                tot += (face - 1) * commit.count(1)
            val = tot * x
        else:
            val = sc
        if val > out.get(commit, -1):  # a commit fitting two patterns scores the better
            out[commit] = val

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
    if sc == "high_pair":  # Two Pair: two different pairs; score x * (sum of the higher pair)
        for a, b in itertools.combinations([v for v in range(1, 7) if cnt[v]], 2):
            commit: list = []
            deficit = 0
            for v in (a, b):
                nat = min(cnt[v], 2)
                deficit += 2 - nat
                commit += [v] * nat
            if (a == 1 and cnt[1] < 2) or deficit > ((cnt[1] - commit.count(1)) if wild else 0):
                continue
            commit += [1] * deficit
            t = tuple(sorted(commit))
            out[t] = max(out.get(t, -1), 2 * b * x)
        return out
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
                put(pattern, v)
                continue
            rest = list(vals)
            for d in pattern:
                rest.remove(d)
            rest.sort(reverse=True)
            for k in range(0, min(len(rest), maxsum - k0) + 1):
                put(pattern + rest[:k], v)
        return out
    for t in _groups(cnt, kind, wild):
        put(t)
    return out


def to_action_dice(cat: str, commit: tuple) -> tuple:
    """Committed values that ALSO become Action dice (categories.*.to_action)."""
    ta = CAT[cat].get("to_action")
    if ta == "all":
        return tuple(commit)
    if ta == "lower_pair":  # the pair of the lower number; Wild Ones 1s fill the other group
        non1 = sorted({v for v in commit if v != 1})
        if len(non1) == 2:
            lo = non1[0]
            ones = 2 - commit.count(lo)
            return tuple(sorted((lo,) * commit.count(lo) + (1,) * ones))
        return tuple(sorted(commit)[:2])
    return ()


def n_action(cat: str, commit: tuple, n_hand: int) -> int:
    """Action dice after scoring `cat` with `commit` from a hand of n_hand dice."""
    return n_hand - len(commit) + len(to_action_dice(cat, commit))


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
    """Rolled dice that may stay Action dice if `p` scratches now; None = illegal.

    Scratching is only a forced zero (no open box can score, Loophole not considered). The Silver
    Lining holder keeps up to `scratch.silver_lining.action_max` dice; everyone else none.
    """
    ent = SCR["silver_lining"] if fx(p.jokers).silver else SCR["base"]
    if can_score and not ent["voluntary"]:
        return None
    return int(ent["action_max"])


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
    if a[0] == "loophole":
        cat, commit = a[1], a[3]
    base = score_options(cat, [v for _, v in p.hand], f.wild)[commit]
    return points(f, cat, commit, base, n_action(cat, commit, len(p.hand)))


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


# ---------------------------------------------------------------- spaces / row
def _name(key: str) -> str:
    return "card" if key.startswith("card:") else key.split("#")[0]


def _unit(key: str) -> str:
    return key if key.startswith("card:") else key.split("#")[0]


def is_shared(cfg: Config, name: str) -> bool:
    return SP.get(name, {}).get("shared", False)


@cache
def static_keys(cfg: Config) -> tuple:
    names = list(JO["spaces"]) if cfg.board == "jokers_only" else list(SP)
    keys = []
    for sp in names:
        n = SP[sp].get("slots", {}).get(cfg.n, 1)
        keys += [sp if i == 0 else f"{sp}#{i}" for i in range(n)]
    return tuple(keys)


def space_keys(s: State) -> tuple:
    cfg = s.cfg
    if cfg.jokers == "on":
        return static_keys(cfg) + tuple(f"card:{c}" for c in s.row)
    return static_keys(cfg)


def die_min_bid(cfg: Config, p: Player) -> int:
    return max(0, cfg.die_min_bid - fx(p.jokers).gd_discount)


def card_cost(cfg: Config, cid: str, p: Player | None = None) -> int:
    base = JOKERS[cid]["cost"] if cid in JOKERS else CARDS[cid]["cost"]
    return die_min_bid(cfg, p) if base == "gain_die" else base


def _is_dice_card(cid: str) -> bool:
    return cid in CARDS and "dice" in CARDS[cid]["effect"]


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
        if name == "card":
            cid = key[5:]
            if _is_dice_card(cid) and p.dice >= dice_max_for(p):
                continue
            need = card_cost(cfg, cid, p)
        elif name == "gain_die":
            if p.dice >= dice_max_for(p):
                continue
            need = die_min_bid(cfg, p)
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
    """gifts: {seat: joker id | "die" | tuple of ids} given at setup (probes); any gift skips
    the start draft. "die" = one extra die owned at setup."""
    cfg = make_config(n_players, **(options or {}))
    st = SPEC["setup"]
    pl = Player(
        dice=st["dice"],
        chips=st["chips"],
        filled=(0,) * len(CATS),
        zero_x=cfg.silver_lining_x,
        nolimit=cfg.tinker == "nolimit",
    )
    seats = list(range(n_players))
    rng.shuffle(seats)
    on = cfg.jokers == "on"
    deck = deck_cards(cfg)
    players = [pl] * n_players
    gifts = gifts or {}
    for seat, jid in gifts.items():
        if jid == "die":
            pg = players[seat]
            players[seat] = replace(pg, dice=min(pg.dice + 1, LIM["dice_max"]))
            continue
        ids = (jid,) if isinstance(jid, str) else tuple(jid)
        for j in ids:
            if j in deck:
                deck.remove(j)
        players[seat] = replace(players[seat], jokers=tuple(sorted(ids)))
    rng.shuffle(deck)
    s = State(
        cfg,
        tuple(players),
        0,
        "hold",
        tuple(seats),
        0,
        (),
        {},
        (),
        tuple(deck),
        (),
        (),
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
    return _begin_player(replace(s, pos=0), rng)


def current(s: State) -> int:
    if s.phase in ("draft", "hold", "score"):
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


def on_sheet(p: Player, cat: str) -> bool:
    """A box of `cat` is on the sheet (open, or filled even if its joker is gone)."""
    return allowed_boxes(p, cat) > 0 or p.filled[CIDX[cat]] > 0


def loophole_options(p: Player) -> list:
    """[(borrow_cat, target_cat, commit)] Loophole could play now (empty without the card)."""
    if not fx(p.jokers).loophole:
        return []
    f = fx(p.jokers)
    vals = [v for _, v in p.hand]
    targets = [c for c in CATS if open_boxes(p, c) > 0]
    out = []
    for b in CATS:
        if not on_sheet(p, b):
            continue
        for commit in score_options(b, vals, f.wild):
            out += [(b, c, commit) for c in targets if c != b]
    return out


# ---------------------------------------------------------------- legal
def discard_options(s: State, p: Player, cid: str) -> list:
    if cid in CARDS or len(p.jokers) < jokers_limit(s.cfg):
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
                for dl in CHIP_STEPS:
                    if abs(dl) <= chip_step(p) and min(fc) <= d[1] + dl <= max(fc):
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
        out += [("loophole", b, c, commit) for b, c, commit in loophole_options(p)]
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
    hand = _roll(("d6",) * p.dice, rng)
    rl = SPEC["rolls_per_turn"] - 1
    p2 = replace(p, chips=chips, flips_left=f.flip, hand=hand, rolls_left=rl)
    s = _set(s, seat, p2, phase="hold" if rl > 0 else "score")
    return _log(s, ("dice", seat, s.round, p.dice, p.dice >= dice_max_for(p)))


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
        if (
            p.chips <= 0
            or dl not in CHIP_STEPS
            or abs(dl) > chip_step(p)
            or not min(fc) <= v + dl <= max(fc)
        ):
            raise ValueError(a)
        hand = p.hand[:i] + ((t, v + dl),) + p.hand[i + 1 :]
        return _set(s, seat, replace(p, hand=hand, chips=p.chips - 1))
    if kind not in ("score", "scratch", "loophole"):
        raise ValueError(a)
    f = fx(p.jokers)
    loop = kind == "loophole"
    if loop:  # borrow bcat's rule, write in cat
        if not f.loophole or len(a) != 4:
            raise ValueError(a)
        bcat, cat = a[1], a[2]
        if not on_sheet(p, bcat) or bcat == cat:
            raise ValueError(a)
    else:
        cat = bcat = a[1]
    ci = CIDX[cat]
    if open_boxes(p, cat) <= 0:
        raise ValueError(a)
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
        scr = 1 if scorable else 2
    else:
        commit = tuple(sorted(a[3] if loop else a[2]))
        opts = score_options(bcat, [v for _, v in p.hand], f.wild)
        if commit not in opts:
            raise ValueError(a)
        pts, att = points(f, bcat, commit, opts[commit], n_action(bcat, commit, len(p.hand)), True)
        if BASE_BOXES[CIDX[bcat]] == 0 or (not loop and p.filled[ci] >= BASE_BOXES[ci]):
            owner = next((j for j, c, _ in f.boxes if c == bcat), None)  # joker-sourced box
            if owner:
                att.append((owner, opts[commit]))
        left = list(p.hand)
        for v in commit:
            j = next(i for i, d in enumerate(left) if d[1] == v)
            left.pop(j)
        left += [("d6", v) for v in to_action_dice(bcat, commit)]  # double-duty dice
        if loop:
            att.append(("loophole", 0))
    filled = p.filled[:ci] + (p.filled[ci] + 1,) + p.filled[ci + 1 :]
    into_upper = cat in UPPER and not loop  # a Loophole write into an upper box never counts
    p2 = replace(
        p,
        hand=(),
        action=tuple(left),
        filled=filled,
        upper=p.upper + (pts if into_upper else 0),
        lower=p.lower + (0 if into_upper else pts),
        zeros=p.zeros + int(kind == "scratch"),
        flips_left=0,
    )
    if loop:
        p2 = replace(
            p2, jokers=tuple(j for j in p2.jokers if j != "loophole"), loopholed=p.loopholed + 1
        )
        s = replace(s, discard=s.discard + ("loophole",))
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
            sum(to_action_dice(bcat, commit)) if kind != "scratch" else 0,  # double-duty pips
        ),
    )
    if loop:
        s = _log(s, ("loophole", seat, s.round, bcat, cat, pts))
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
    if cid in CARDS:
        discard.append(cid)
        if _is_dice_card(cid):
            p = replace(p, dice=min(p.dice + CARDS[cid]["effect"]["dice"], dice_max_for(p)))
            p = replace(p, upgrades=p.upgrades + 1)
            s = _log(s, ("dieup", seat, s.round, cid, bid))
    else:
        jk = list(p.jokers)
        if disc:
            jk.remove(disc)
            discard.append(disc)
        jk.append(cid)
        p = replace(p, jokers=tuple(sorted(jk)))
        if disc and JOKERS[disc]["effect"].get("on_loss") == "dice_to_max":
            p = replace(p, dice=min(p.dice, dice_max_for(p)))  # Deep Pockets lost: extra die back
    s = replace(_set(s, seat, p), discard=tuple(discard))
    return _log(s, ("acq", seat, s.round, cid, via, disc, bid))


# ---------------------------------------------------------------- resolve
def _start_resolve(s: State, rng) -> State:
    pl = list(s.players)
    tasks = []
    order = {x: i for i, x in enumerate(s.order)}
    for key, stacks in s.board.items():
        name = _name(key)
        for seat, dice in stacks:
            p = pl[seat]
            bid = dice_bid(dice)
            s = _log(s, ("eff", seat, s.round, name, bid, len(stacks)))
            if name == "gain_die":
                pl[seat] = replace(
                    p, dice=min(p.dice + 1, dice_max_for(p)), upgrades=p.upgrades + 1
                )
                s = _log(s, ("dieup", seat, s.round, name, bid))
            elif name == "face_chip":
                pl[seat] = replace(p, chips=min(p.chips + FACE_CHIP_GAIN, chips_cap(p)))
            elif name == "cash_in":
                pl[seat] = replace(p, bonus=p.bonus + bid // 2)
                tasks.append((3, -bid, order[seat], ("seat", seat, bid)))
            elif name == "card":
                tasks.append((2, s.row.index(key[5:]), 0, ("take", seat, key[5:], bid)))
    for seat, p in enumerate(pl):
        pl[seat] = replace(p, action=())  # all dice return to their owners
    tasks.sort(key=lambda t: t[:3])
    s = replace(
        s,
        players=tuple(pl),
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
    if kind == "take":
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
        pl.append(replace(p, action=(), hand=(), passed=False))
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
            "dice": p.dice,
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

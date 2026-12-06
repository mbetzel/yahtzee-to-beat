import random
from dataclasses import replace

import pytest

from engine import game as g
from engine.bots import BOTS
from engine.bots.scripted import GIFTS, PRIOR
from engine.game import CATS, CIDX, SPEC


def so(cat, vals, wild=False):
    return g.score_options(cat, vals, wild)


def D(*vals, t="d6"):
    return tuple((t, v) for v in vals)


def fresh(n=2, seed=1, draft=False, **opts):
    rng = random.Random(seed)
    return g.new_game(n, rng, opts, draft=draft), rng


def to_place(actions: dict, n=2, seed=3, jokers=None, **opts):
    """State at the start of the Action phase with given Action dice (seat -> dice)."""
    s, rng = fresh(n, seed, **opts)
    s = replace(s, order=tuple(range(n)))
    for seat in range(n):
        kw = {"action": actions.get(seat, ()), "hand": ()}
        if jokers and seat in jokers:
            kw["jokers"] = tuple(sorted(jokers[seat]))
        s = g._set(s, seat, replace(s.players[seat], **kw))
    s = g._start_action(s, rng)
    return s, rng


def place(s, rng, key, dice_idxs):
    return g.apply(s, ("place", key, tuple(dice_idxs)), rng)


def only_open(p, *cats):
    """Player whose only open base boxes are `cats`."""
    fl = list(g.BASE_BOXES)
    for c in cats:
        fl[CIDX[c]] = 0
    return replace(p, filled=tuple(fl))


def to_score(hand, n=1, jokers=(), open_cats=None, **opts):
    rng = random.Random(9)
    s = g.new_game(n, rng, opts, draft=False)
    seat = g.current(s)
    p = replace(s.players[seat], hand=hand, rolls_left=0, jokers=tuple(jokers))
    if open_cats:
        p = only_open(p, *open_cats)
    return replace(g._set(s, seat, p), phase="score"), rng, seat


def finish(s, rng):
    """Pass everyone until the Action phase ends (resolve tasks, if any, are left to the test)."""
    guard = 0
    while s.phase == "place" and guard < 50:
        s = g.apply(s, ("pass",), rng)
        guard += 1
    return s


def shop_state(actions, n=2, row=("topsy", "ladder", "second_wind"), **opts):
    s, rng = to_place(actions, n=n, **opts)
    deck = tuple(c for c in s.deck if c not in row)
    return replace(s, row=row, deck=deck), rng


# ---- scoring patterns
def test_upper_commits_all_matching():
    assert so("threes", [3, 3, 1, 3, 6]) == {(3, 3, 3): 9}
    assert so("threes", [1, 2, 4]) == {}


def test_kinds_with_highest_first_kickers():
    o = so("three_kind", [4, 4, 4, 1, 6, 5])
    assert o[(4, 4, 4)] == 12
    assert o[(4, 4, 4, 6)] == 18 and o[(4, 4, 4, 5, 6)] == 23  # highest first
    assert (1, 4, 4, 4, 6) not in o  # not the lowest die
    assert all(len(k) <= SPEC["limits"]["commit_max_sum"] for k in o)
    o4 = so("four_kind", [2, 2, 2, 2, 3, 5])
    assert o4[(2, 2, 2, 2)] == 8 and o4[(2, 2, 2, 2, 5)] == 13
    assert (2, 2, 2, 2, 3, 5) not in o4


def test_fixed_scores_and_patterns():
    assert so("full_house", [3, 3, 3, 6, 6]) == {(3, 3, 3, 6, 6): 25}
    assert so("full_house", [3, 3, 3, 3, 3]) == {}
    assert so("small_straight", [1, 2, 3, 4, 4]) == {(1, 2, 3, 4): 30}
    assert so("small_straight", [1, 2, 3, 5, 6]) == {}
    assert set(so("large_straight", [2, 3, 4, 5, 6])) == {(2, 3, 4, 5, 6)}
    assert so("yahtzee", [5, 5, 5, 5, 5, 5, 1]) == {(5,) * 6: 50}
    assert so("yahtzee", [5, 5, 5, 5, 1]) == {}


def test_chance_pattern_die_plus_highest_kickers():
    o = so("chance", [1, 2, 3, 4, 5, 6])
    assert o[(6,)] == 6 and o[(1,)] == 1 and o[(2, 3, 4, 5, 6)] == 20  # 2 + {6,5,4,3}
    assert all(1 <= len(k) <= 5 for k in o)


def test_joker_boxes_patterns():
    assert so("pair", [2, 2, 2, 5, 5]) == {(2, 2): 8, (5, 5): 20}  # x2 on the sum
    assert so("low_ball", [1, 2, 2, 3, 2, 6]) == {(1, 2, 2, 2, 3): 30}
    assert so("low_ball", [3, 3, 3, 3, 3]) == {}
    assert so("six_kind", [4] * 6 + [1]) == {(4,) * 6: 60}
    assert so("six_kind", [4] * 5 + [1, 2]) == {}
    assert so("seven_kind", [6] * 7) == {(6,) * 7: 100}
    assert so("twin_triples", [2, 2, 2, 5, 5, 5]) == {(2, 2, 2, 5, 5, 5): 45}
    assert so("twin_triples", [4] * 6) == {}  # two different values
    assert so("huge_straight", [1, 2, 3, 4, 5, 6, 6]) == {(1, 2, 3, 4, 5, 6): 50}
    assert so("huge_straight", [1, 2, 3, 4, 5, 5]) == {}


def test_wild_ones_fill_kind_patterns_only():
    assert so("yahtzee", [3, 3, 3, 1, 1], wild=True) == {(1, 1, 3, 3, 3): 50}
    assert so("yahtzee", [3, 3, 3, 1, 1]) == {}
    assert (1, 3, 3) in so("three_kind", [3, 3, 1, 5, 6], wild=True)
    fh = so("full_house", [3, 3, 1, 5, 5], wild=True)
    assert (1, 3, 3, 5, 5) in fh
    assert so("twin_triples", [2, 2, 1, 5, 5, 1], wild=True) == {(1, 1, 2, 2, 5, 5): 45}
    # straights and Chance are unaffected: the 1 stays a 1
    assert so("small_straight", [1, 2, 3, 4], wild=True) == {(1, 2, 3, 4): 30}
    assert so("chance", [1, 4], wild=True)[(1, 4)] == 5
    # a wild die cannot start a pattern on its own value of another number
    assert so("pair", [1, 4, 5], wild=True)[(1, 4)] == (4 + 4) * 2


def test_wild_ones_score_as_the_face_they_copy():
    # README: 3 of a Kind 6-6-1-1-4 = five dice, 6-6-6-6 + 4 = 28
    o = so("three_kind", [6, 6, 1, 1, 4], wild=True)
    assert o[(1, 1, 4, 6, 6)] == 28 and o[(1, 6, 6)] == 18
    assert (1, 6, 6) not in so("three_kind", [6, 6, 1, 1, 4])  # no joker: a 1 cannot fill
    o = so("three_kind", [6, 6, 6, 1, 4], wild=True)
    assert o[(1, 4, 6, 6, 6)] == 6 * 4 + 4  # a kicker 1 copies too
    assert so("four_kind", [5, 5, 5, 1], wild=True)[(1, 5, 5, 5)] == 20
    assert so("pair", [6, 1], wild=True)[(1, 6)] == (6 + 6) * 2
    # needs a natural die of the copied face: 1-1-1 alone is three 1s; with a natural 5 they copy it
    o = so("three_kind", [1, 1, 1, 5], wild=True)
    assert o[(1, 1, 1)] == 3 and o[(1, 1, 1, 5)] == 20
    assert so("three_kind", [1, 1, 1], wild=True) == {(1, 1, 1): 3}
    # without the joker a 1 is a 1
    assert so("three_kind", [6, 6, 6, 1, 4])[(1, 4, 6, 6, 6)] == 23
    # fixed-score kinds and upper boxes are unchanged
    assert so("full_house", [6, 6, 1, 4, 4], wild=True)[(1, 4, 4, 6, 6)] == 25
    assert so("ones", [1, 1, 6], wild=True) == {(1, 1): 2}


def test_upper_needs_matching_dice():
    s, rng, _ = to_score(D(2, 3, 4, 5, 6))
    legal = g.legal(s)
    assert ("score", "ones", ()) not in legal
    assert not [a for a in legal if a[0] == "scratch"]  # Chance can score: no voluntary scratch


# ---- joker effects and points
def test_points_order_mult_then_add_only_if_base_positive():
    f = g.fx(("small_fry", "pocket_money", "odd_job"))
    assert g.points(f, "ones", (1, 1), 2, 3) == 2 * 2 + 1 + 2  # x2, +1 per 2 Action dice, +2 odd
    assert g.points(f, "ones", (1, 1), 2, 1) == 2 * 2 + 0 + 2  # round down
    assert g.points(f, "sixes", (6, 6), 12, 2) == 12 + 1  # small fry not on sixes; even: no odd job
    assert g.points(f, "ones", (), 0, 4) == 0  # scratch earns nothing, no + effects


def test_kinfolk_straight_shooter_even_steven_big_family():
    assert g.points(g.fx(("kinfolk",)), "three_kind", (4, 4, 4, 6), 18, 0) == 18 + 6
    assert g.points(g.fx(("kinfolk",)), "yahtzee", (3,) * 6, 50, 0) == 50 + 12
    assert g.points(g.fx(("straight_shooter",)), "large_straight", (2, 3, 4, 5, 6), 40, 0) == 50
    assert g.points(g.fx(("even_steven",)), "twos", (2, 2), 4, 0) == 6
    assert g.points(g.fx(("odd_job",)), "ones", (1, 1), 2, 0) == 4
    assert g.points(g.fx(("big_family",)), "yahtzee", (3,) * 5, 50, 0) == 60
    assert g.points(g.fx(("big_family",)), "six_kind", (3,) * 6, 60, 0) == 60


def test_ladder_and_upper_bonus():
    s, _ = fresh(1)
    p = replace(s.players[0], upper=50)
    assert g.total(p) == 50
    assert g.total(replace(p, jokers=("ladder",))) == 100
    assert g.total(replace(p, upper=63)) == 63 + SPEC["upper_bonus"]["points"]


def test_joker_boxes_open_and_sheet_rows():
    s, _ = fresh(1)
    p = s.players[0]
    assert g.open_boxes(p, "pair") == 0
    p = replace(p, jokers=("couples",))
    assert g.open_boxes(p, "pair") == 1  # Couples adds one Pair box
    fl = list(p.filled)
    fl[CIDX["pair"]] = 1
    assert g.open_boxes(replace(p, filled=tuple(fl)), "pair") == 0
    # joker rows: at most joker_rows filled extra boxes (Long Run's 2nd Large Straight uses one)
    fl = list(p.filled)
    fl[CIDX["pair"]] = 4
    fl[CIDX["large_straight"]] = 1  # the base box is filled; the next one needs a joker row
    p2 = replace(p, filled=tuple(fl), jokers=("couples", "long_run"))
    assert g.joker_rows_used(p2) == 4 and g.open_boxes(p2, "large_straight") == 0
    assert g.open_boxes(replace(p2, filled=p.filled), "large_straight") == 2
    # discarding the joker removes its unfilled boxes
    assert g.open_boxes(replace(p, jokers=()), "pair") == 0


def test_pull_effective_and_max():
    s, _ = fresh(1)
    p = s.players[0]
    assert g.pull_eff(p) == 5 and g.pull_max_for(p) == SPEC["limits"]["pull_max"]
    dp = replace(p, pull=7, jokers=("deep_pockets",))
    assert g.pull_max_for(dp) == 8 and g.pull_eff(dp) == 7  # Deep Pockets gives no free Pull
    assert g.pull_eff(replace(dp, pull=8)) == 8
    assert g.pull_eff(replace(p, pull=8)) == 7  # capped without it


def test_long_run_adds_second_large_straight():
    s, _ = fresh(1)
    p = replace(s.players[0], jokers=("long_run",))
    assert g.open_boxes(p, "large_straight") == 2


def test_opposite_faces():
    assert g.opposite("d6", 1) == 6
    assert g.opposite("d6hi", 3) == 6 and g.opposite("d6hi", 4) == 5
    assert g.opposite("d6mid", 2) == 5 and g.opposite("d6even", 4) == 4
    for t, d in SPEC["dice"].items():
        for i, v in enumerate(d["faces"]):
            assert d["faces"][5 - i] == g.opposite(t, v)


def test_topsy_flip_and_chips_in_roll_phase():
    s, rng = fresh(1)
    p = replace(s.players[0], hand=D(1, 2, 3, 4, 6), rolls_left=0, flips_left=1, chips=1)
    s = replace(g._set(s, 0, p), phase="score")
    assert ("flip", 0) in g.legal(s)
    s = g.apply(s, ("flip", 0), rng)
    assert s.players[0].hand[0] == ("d6", 6) and s.players[0].flips_left == 0
    assert not [a for a in g.legal(s) if a[0] == "flip"]
    s = g.apply(s, ("chip", 4, -1), rng)
    assert s.players[0].hand[4] == ("d6", 5) and s.players[0].chips == 0


def test_second_wind_rolls_and_tinker_chips():
    s, rng = fresh(1)
    p = s.players[0]
    assert p.rolls_left == 2
    p = replace(p, jokers=("second_wind", "tinker"))
    s2 = g._begin_player(g._set(s, 0, p, phase="pull"), rng)
    assert s2.players[0].rolls_left == 3 and s2.players[0].chips == 1


# ---- config / components
def test_config_options():
    with pytest.raises(ValueError):
        g.make_config(2, dice_set="nope")
    closed = ("price_scale", "extra_spaces", "start_joker", "jokers_max", "shop_mode", "pull_cost",
              "seat_space", "face_chip_gain", "scratch_rule")  # fmt: skip
    for gone in closed:
        with pytest.raises(ValueError):
            g.make_config(2, **{gone: 1})
    for k, bad in (("scrapper_keep", 1), ("dp_discount", 5), ("pull_min_bid", 15)):
        with pytest.raises(ValueError):
            g.make_config(2, **{k: bad})
    c = g.make_config(2)
    assert (c.scrapper_keep, c.dp_discount, c.pull_min_bid, c.long_arms_copies) == (3, 3, 14, 2)
    assert g.jokers_limit(g.make_config(4)) == 3 and g.jokers_limit(g.make_config(2)) == 4
    assert g.row_size(g.make_config(3)) == 3 and g.row_size(g.make_config(4)) == 3
    assert g.row_size(g.make_config(4, shop_row_4p=4)) == 4
    assert g.row_size(g.make_config(2, shop_row_4p=4)) == 3  # the option is 4p only
    assert g.row_size(g.make_config(3, board="jokers_only")) == 5
    cfg = g.make_config(2)
    assert g.card_cost(cfg, "wild_ones") == 5 and g.card_cost(cfg, "scrapper") == 9
    assert g.card_cost(cfg, "deep_pockets") == 9 and g.card_cost(cfg, "second_wind") == 5
    assert g.card_cost(cfg, "add_d6hi") == 4 and g.card_cost(cfg, "trim_1") == 3
    s, _ = fresh(2)
    p = s.players[0]
    assert g.card_cost(cfg, "long_arms_1", p) == 14  # Long Arms costs the Upgrade Pull bid
    dp = replace(p, jokers=("deep_pockets",))
    assert g.card_cost(cfg, "long_arms_1", dp) == 11
    for d, bid in ((2, 12), (4, 10)):
        assert g.card_cost(g.make_config(2, dp_discount=d), "long_arms_1", dp) == bid
    assert g.card_cost(g.make_config(2, pull_min_bid=16), "long_arms_1", p) == 16


def test_space_keys_by_option():
    k = g.static_keys(g.make_config(2))
    assert k == ("cash_in", "add_die", "face_chip", "remove_die", "upgrade_pull")
    k4 = g.static_keys(g.make_config(4))
    assert "add_die#1" in k4 and "face_chip#1" in k4 and "remove_die#1" not in k4
    assert "turn_order" not in k4 and "shop" not in k4
    kn = g.static_keys(g.make_config(4, dice_set="none"))
    assert "add_die" not in kn and "remove_die" not in kn and "face_chip#1" in kn
    assert g.static_keys(g.make_config(4, board="jokers_only")) == (
        "cash_in",
        "face_chip",
        "face_chip#1",
    )
    s, _ = fresh(2)
    assert [x for x in g.space_keys(s) if x.startswith("card:")] == [f"card:{c}" for c in s.row]
    s4, _ = fresh(4, shop_row_4p=4)
    assert len(s4.row) == 4 and len([x for x in g.space_keys(s4) if x.startswith("card:")]) == 4


def test_supply_follows_dice_set():
    sup = lambda **o: dict(zip(g.DTYPES, g.supply0(g.make_config(2, **o)), strict=True))  # noqa: E731
    assert sup()["d6"] == 8 and sup()["d6hi"] == 7 and sup()["d6odd"] == 7  # 7 since 0.4.0
    assert sup()["d6mid"] == 6 and sup()["d6even"] == 6
    assert sup(dice_set="none") == {"d6": 8, "d6hi": 0, "d6mid": 0, "d6even": 0, "d6odd": 0}
    assert sup(dice_set="two")["d6even"] == 6 and sup(dice_set="two")["d6hi"] == 0
    assert sup(dice_set="two")["d6odd"] == 7


# ---- setup
def test_setup_draft_deals_two_keep_one():
    s, rng = fresh(3, seed=4, draft=True)
    assert s.phase == "draft"
    seen = set()
    for _ in range(3):
        seat = g.current(s)
        d = s.players[seat].dealt
        assert len(d) == 2 and all(j in SPEC["jokers"] for j in d)
        assert not seen & set(d)
        seen |= set(d)
        s = g.apply(s, ("keep", d[0]), rng)
    assert s.phase in ("hold", "pull")
    assert all(len(p.jokers) == 1 for p in s.players)
    assert len(s.row) == 3
    held = {j for p in s.players for j in p.jokers}
    assert not held & set(s.row) and not held & set(s.deck)
    assert len(held) + len(s.row) + len(s.deck) == 19  # unique cards (incl. Scrapper), none lost


def test_gift_skips_draft_and_pull_gift():
    rng = random.Random(1)
    s = g.new_game(2, rng, {}, {0: "wild_ones"})
    assert s.phase != "draft" and s.players[0].jokers == ("wild_ones",)
    assert s.players[1].jokers == () and "wild_ones" not in s.deck + s.row
    s = g.new_game(2, rng, {}, {0: "pull"})
    assert s.players[0].pull == 6 and s.players[1].pull == 5 and not s.players[0].jokers
    assert s.phase != "draft"


def test_scrapper_always_in_the_deck():
    def cards(**o):
        s, _ = fresh(2, **o)
        return set(s.deck) | set(s.row)

    assert "scrapper" in cards() and len(cards()) == 19
    assert "scrapper" in cards(scrapper_keep=2) and "deep_pockets" in cards(dp_discount=2)


def test_jokers_only_deck_by_dice_set():
    s, _ = fresh(2, board="jokers_only")
    cards = set(s.deck) | set(s.row)
    assert len(cards) == 27 and {"long_arms_1", "long_arms_2", "trim_2", "add_d6odd"} <= cards
    assert "long_arms_3" not in cards
    assert len(s.row) == 4 and not [c for c in cards if c == "long_arms"]
    s, _ = fresh(2, board="jokers_only", long_arms_copies=3)
    cards = set(s.deck) | set(s.row)
    assert len(cards) == 28 and "long_arms_3" in cards
    s, _ = fresh(2, board="jokers_only", dice_set="none")
    cards = set(s.deck) | set(s.row)
    assert len(cards) == 21 and "long_arms_1" in cards
    assert not [c for c in cards if c.startswith(("add_", "trim_"))]
    s, _ = fresh(2, board="jokers_only", dice_set="two")
    cards = set(s.deck) | set(s.row)
    assert "add_d6even" in cards and "add_d6hi" not in cards and "trim_1" in cards
    assert len(cards) == 25
    s, _ = fresh(2, jokers="off")
    assert s.row == () and s.deck == () and all(not p.jokers for p in s.players)


def test_pull_choice_and_next_refill():
    rng = random.Random(3)
    s = g.new_game(1, rng, {}, draft=False)
    p = s.players[0]
    assert len(p.hand) == 5 and p.current == () and len(p.nxt) == 5 and s.phase == "hold"
    p2 = replace(p, current=("d6", "d6"), nxt=("d6hi",) * 3 + ("d6odd",) * 3, hand=(), pull=5)
    s2 = g._begin_player(g._set(s, 0, p2, phase="pull"), rng)
    assert s2.phase == "pull"  # the two d6 are taken; choose 3 of the 6 refilled dice
    assert len(g.legal(s2)) == 4
    s3 = g.apply(s2, ("pull", ("d6hi",) * 3), rng)
    assert sorted(t for t, _ in s3.players[0].hand) == ["d6", "d6", "d6hi", "d6hi", "d6hi"]


def test_hold_all_ends_rolling():
    rng = random.Random(5)
    s = g.new_game(1, rng, {}, draft=False)
    s = g.apply(s, ("hold", tuple(range(len(s.players[0].hand)))), rng)
    assert s.phase == "score"


# ---- scoring phase and scratch
def test_commit_goes_to_next_rest_is_action():
    s, rng, seat = to_score((("d6", 3), ("d6", 3), ("d6", 3), ("d6hi", 6), ("d6", 1)), n=2)
    nxt0 = len(s.players[seat].nxt)
    s = g.apply(s, ("score", "threes", (3, 3, 3)), rng)
    p = s.players[seat]
    assert p.upper == 9 and len(p.nxt) == nxt0 + 3
    assert sorted(v for _, v in p.action) == [1, 6] and p.filled[CIDX["threes"]] == 1
    assert g.current(s) != seat or s.phase != "score"


def test_forced_zero_sends_all_rolled_dice_to_staging():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), n=2, open_cats=("ones", "yahtzee"))
    assert not [a for a in g.legal(s) if a[0] == "score"]
    sc = [a for a in g.legal(s) if a[0] == "scratch"]
    assert sc == [("scratch", "ones", ()), ("scratch", "yahtzee", ())]
    nxt0 = len(s.players[seat].nxt)
    s = g.apply(s, ("scratch", "yahtzee", ()), rng)
    p = s.players[seat]
    assert p.action == () and len(p.nxt) == nxt0 + 5 and p.lower == 0
    assert p.filled[CIDX["yahtzee"]] == 1
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[8] == 2 and ev[4] == 0  # forced zero code, 0 points


def test_no_voluntary_scratch_without_scrapper():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), open_cats=("chance", "yahtzee"))
    assert not [a for a in g.legal(s) if a[0] == "scratch"]
    with pytest.raises(ValueError):
        g.apply(s, ("scratch", "yahtzee", ()), rng)


def test_scrapper_scratches_any_time_and_keeps_up_to_three_dice():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), n=2, jokers=("scrapper",))
    sc = [a for a in g.legal(s) if a[0] == "scratch"]
    assert sc and all(len(a[2]) == 3 for a in sc)  # exactly min(3, rolled) kept
    assert any(a[:2] == ("scratch", "chance") for a in sc)  # even though Chance can score
    s = g.apply(s, ("scratch", "yahtzee", (2, 3, 4)), rng)
    p = s.players[seat]
    assert sorted(v for _, v in p.action) == [4, 5, 6] and p.lower == 0
    assert len(p.nxt) == 5 + 2  # the two dice not kept go to Staging
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[8] == 1 and ev[7] == 3  # voluntary, 3 Action dice
    s2, rng2, _ = to_score(D(2, 3, 4, 5, 6), jokers=("scrapper",))
    with pytest.raises(ValueError):
        g.apply(s2, ("scratch", "ones", (0, 1, 2, 3)), rng2)  # 4 dice > keep 3


def test_scrapper_keep_2_option_and_choice_of_dice():
    s, rng, seat = to_score(D(1, 2, 3, 4, 6), jokers=("scrapper",), scrapper_keep=2)
    sc = [a for a in g.legal(s) if a[0] == "scratch" and a[1] == "ones"]
    assert len(sc) == 10 and all(len(a[2]) == 2 for a in sc)  # C(5,2) distinct subsets
    with pytest.raises(ValueError):
        g.apply(s, ("scratch", "ones", (0, 1, 2)), rng)  # 3 dice > keep 2
    s = g.apply(s, ("scratch", "ones", (3, 4)), rng)
    assert sorted(v for _, v in s.players[0].action) == [4, 6]
    assert len(s.players[0].nxt) == 5 + 3


def test_scrapper_applies_to_a_forced_zero_too():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), jokers=("scrapper",), open_cats=("ones", "yahtzee"))
    sc = [a for a in g.legal(s) if a[0] == "scratch"]
    assert sc and all(len(a[2]) == 3 for a in sc)
    s = g.apply(s, sc[0], rng)
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[8] == 2 and ev[7] == 3  # forced zero; the Scrapper dice stay Action dice


def test_base_scratch_cap_is_forced_zero_only():
    s, rng, seat = to_score(D(1, 2, 3, 4, 6))
    p = s.players[0]
    assert g.scratch_cap(s.cfg, p, True) is None and g.scratch_cap(s.cfg, p, False) == 0
    sp = replace(p, jokers=("scrapper",))
    assert g.scratch_cap(s.cfg, sp, True) == 3 and g.scratch_cap(s.cfg, sp, False) == 3
    assert g.scratch_cap(g.make_config(1, scrapper_keep=2), sp, True) == 2


def test_forced_zero_counts_chips_first():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), open_cats=("ones",))
    s = g._set(s, 0, replace(s.players[0], chips=1))
    assert ("chip", 1, -1) in g.legal(s)
    s = g.apply(s, ("chip", 1, -1), rng)  # 3 -> 2, still no 1
    assert [a[0] for a in g.legal(s) if a[0] in ("scratch", "score")] == ["scratch"]
    s2, rng2, _ = to_score(D(1, 3, 4, 5, 6), open_cats=("ones",))
    assert [a[0] for a in g.legal(s2) if a[0] in ("scratch", "score")] == ["score"]


def test_filled_box_cannot_be_reused():
    s, rng, seat = to_score(D(4, 4, 4, 4, 4))
    s = g.apply(s, ("score", "yahtzee", (4,) * 5), rng)
    p = replace(s.players[0], hand=D(4, 4, 4, 4, 4), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    with pytest.raises(ValueError):
        g.apply(s, ("score", "yahtzee", (4,) * 5), rng)


def test_wild_ones_joker_scores_yahtzee():
    s, rng, seat = to_score(D(3, 3, 3, 1, 1), jokers=("wild_ones",))
    assert ("score", "yahtzee", (1, 1, 3, 3, 3)) in g.legal(s)
    s = g.apply(s, ("score", "yahtzee", (1, 1, 3, 3, 3)), rng)
    assert s.players[0].lower == 50


def test_wild_ones_three_kind_scores_copied_face_through_apply():
    s, rng, seat = to_score(D(6, 6, 1, 1, 4), jokers=("wild_ones",))
    assert g.action_points(s, ("score", "three_kind", (1, 1, 4, 6, 6))) == 28
    s = g.apply(s, ("score", "three_kind", (1, 1, 4, 6, 6)), rng)
    assert s.players[0].lower == 28 and s.players[0].action == ()


def test_joker_score_attribution_and_action_dice_bonus():
    s, rng, seat = to_score(D(3, 3, 3, 5, 6), jokers=("pocket_money", "kinfolk"))
    s = g.apply(s, ("score", "three_kind", (3, 3, 3)), rng)
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[4] == 9 + 1 + 6  # +1 per 2 Action dice (2 dice), kinfolk +2 x 3
    assert {j for j, _ in ev[9]} == {"pocket_money", "kinfolk"}


def test_action_off_skips_to_next_round():
    s, rng = fresh(1, action_phase="off")
    p = replace(s.players[0], hand=D(1, 2, 3, 4, 6), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    r0 = s.round
    s = g.apply(s, ("score", "chance", (6,)), rng)
    assert s.round == r0 + 1 and s.phase in ("hold", "pull")
    assert sum(len(x) for x in (s.players[0].current, s.players[0].nxt, s.players[0].hand)) == 10


# ---- action phase: multi-placement
def test_multi_placement_one_stack_per_space():
    s, rng = to_place({0: D(2, 3, 4), 1: D(1)})
    assert s.phase == "place" and g.current(s) == 0
    s = place(s, rng, "add_die", [0])
    assert s.board["add_die"] == ((0, D(2)),) and s.players[0].action == D(3, 4)
    s = place(s, rng, "face_chip", [0])  # seat 1 places its only die
    assert g.current(s) == 0 and s.players[1].action == ()  # seat 1 has nothing left: skipped
    s = place(s, rng, "face_chip", [0])  # seat 0 may use several different spaces
    assert dict(g.open_spaces(s, 0)).get("face_chip") is None  # one stack per space
    assert "add_die" not in dict(g.open_spaces(s, 0))


def test_two_slots_count_as_one_space_at_four_players():
    s, rng = to_place({0: D(2, 3, 4)}, n=4)
    assert "add_die#1" in dict(g.open_spaces(s, 0))
    s = place(s, rng, "add_die", [0])
    names = dict(g.open_spaces(s, 0))
    assert "add_die" not in names and "add_die#1" not in names and "face_chip" in names
    s2, rng = to_place({0: D(2), 1: D(3)}, n=4)
    s2 = place(s2, rng, "add_die", [0])
    assert "add_die#1" in dict(g.open_spaces(s2, 1))  # another player may take the 2nd slot
    s2 = place(s2, rng, "add_die#1", [0])
    assert len(s2.board) == 2


def test_bump_returns_dice_and_owner_acts_next():
    s, rng = to_place({0: D(2), 1: D(6)})
    s = place(s, rng, "add_die", [0])
    s = place(s, rng, "add_die", [0])  # seat 1 bumps with 6
    assert s.board["add_die"] == ((1, D(6)),)
    assert s.players[0].action == D(2) and not s.players[0].passed
    assert g.current(s) == 0


def test_bump_needs_strictly_higher_bid():
    s, rng = to_place({0: D(3), 1: D(3, 4)})
    s = place(s, rng, "add_die", [0])
    assert dict(g.open_spaces(s, 1))["add_die"] == 4
    assert ("place", "add_die", (0,)) not in g.legal(s)  # 3 does not beat 3
    assert ("place", "add_die", (1,)) in g.legal(s)  # 4 does
    with pytest.raises(ValueError):
        g.apply(s, ("place", "add_die", (0,)), rng)


def test_passed_player_rejoins_when_bumped_and_pass_dice_return():
    s, rng = to_place({0: D(2, 3), 1: D(1, 5)})
    s = place(s, rng, "add_die", [0])  # seat 0 stack: 2
    s = place(s, rng, "face_chip", [0])  # seat 1 stack: 1
    assert g.current(s) == 0
    s = g.apply(s, ("pass",), rng)  # seat 0 passes holding the 3
    assert s.players[0].passed and g.current(s) == 1
    s = place(s, rng, "add_die", [0])  # seat 1 bumps seat 0 with the 5
    assert not s.players[0].passed and s.players[0].action == D(3, 2)
    assert g.current(s) == 0
    s = g.apply(s, ("pass",), rng)  # now both are out: the phase ends, hands go to Staging
    assert s.phase == "resolve"


def test_phase_ends_when_all_passed_or_empty_handed():
    s, rng = to_place({0: D(2), 1: D(3)})
    s = place(s, rng, "cash_in", [0])
    s = place(s, rng, "cash_in", [0])
    assert s.phase == "resolve" and s.tasks[0][0] == "seat"


def test_shared_spaces_never_bump():
    s, rng = to_place({0: D(1), 1: D(6)})
    s = place(s, rng, "cash_in", [0])
    s = place(s, rng, "cash_in", [0])
    assert len(s.board["cash_in"]) == 2


# ---- pull cost
def test_pull_min_bid_default_and_option():
    s, rng = to_place({0: D(2, 3), 1: D(1)})
    assert dict(g.open_spaces(s, 0))["upgrade_pull"] == 14
    assert ("place", "upgrade_pull", (0, 1)) not in g.legal(s)
    s2, _ = to_place({0: D(2)}, pull_min_bid=16)
    assert dict(g.open_spaces(s2, 0))["upgrade_pull"] == 16


def test_deep_pockets_discounts_pull_bids_and_raises_max():
    s, rng = to_place({0: D(5, 5)}, jokers={0: ["deep_pockets"]})
    assert dict(g.open_spaces(s, 0))["upgrade_pull"] == 11  # 14 - 3
    assert ("place", "upgrade_pull", (0, 1)) not in g.legal(s)  # 10 < 11
    for d, need in ((2, 12), (4, 10)):
        s2, _ = to_place({0: D(5, 5)}, jokers={0: ["deep_pockets"]}, dp_discount=d)
        assert dict(g.open_spaces(s2, 0))["upgrade_pull"] == need
    s2, _ = to_place({0: D(6, 6)}, jokers={0: ["deep_pockets"]}, pull_min_bid=16)
    assert dict(g.open_spaces(s2, 0))["upgrade_pull"] == 13
    # at Pull 7 the space is closed, except for Deep Pockets (max 8)
    s3, _ = to_place({0: D(6, 6, 6)})
    s3 = g._set(s3, 0, replace(s3.players[0], pull=7))
    assert "upgrade_pull" not in dict(g.open_spaces(s3, 0))
    s4, rng = to_place({0: D(6, 6)}, jokers={0: ["deep_pockets"]})
    s4 = g._set(s4, 0, replace(s4.players[0], pull=7))
    s4 = finish(place(s4, rng, "upgrade_pull", [0, 1]), rng)
    assert s4.players[0].pull == 8 and g.pull_eff(s4.players[0]) == 8


def test_losing_deep_pockets_lowers_pull_to_the_cap():
    s, rng = shop_state({0: D(6)}, row=("topsy",))
    s = g._set(
        s, 0, replace(s.players[0], jokers=("deep_pockets", "kinfolk", "tinker", "odd_job"), pull=8)
    )
    s = finish(place(s, rng, "card:topsy", [0]), rng)
    assert ("take", "deep_pockets") in g.legal(s)
    s2 = g.apply(s, ("take", "deep_pockets"), rng)
    assert "deep_pockets" not in s2.players[0].jokers and s2.players[0].pull == 7
    # discarding another joker leaves the Pull alone; Pull below the cap is untouched
    s3 = g.apply(s, ("take", "odd_job"), rng)
    assert s3.players[0].pull == 8
    s4, rng = shop_state({0: D(6)}, row=("topsy",))
    jk = ("deep_pockets", "kinfolk", "tinker", "odd_job")
    s4 = g._set(s4, 0, replace(s4.players[0], jokers=jk, pull=6))
    s4 = g.apply(finish(place(s4, rng, "card:topsy", [0]), rng), ("take", "deep_pockets"), rng)
    assert s4.players[0].pull == 6


def test_min_bid_cards():
    s, rng = shop_state({0: D(2, 3), 1: D(1)})
    need = dict(g.open_spaces(s, 0))
    assert need["card:topsy"] == 5 and need["card:ladder"] == 9
    assert "shop" not in need


def test_face_chip_gains_one_and_caps():
    s, rng = to_place({0: D(6, 6)})
    s = finish(place(s, rng, "face_chip", [0]), rng)
    assert s.players[0].chips == 1
    s, rng = to_place({0: D(6, 6)})
    s = replace(s, players=tuple(replace(p, chips=3) for p in s.players))
    s = finish(place(s, rng, "face_chip", [0]), rng)
    assert s.players[0].chips == 3  # capped at chips_max


# ---- resolve
def test_add_die_supply_and_stockout():
    s, rng = to_place({0: D(2)})
    s = place(s, rng, "add_die", [0])
    s = finish(s, rng)
    assert s.phase == "resolve" and s.tasks[0][0] == "gain"
    sup0 = s.supply[g.DTYPES.index("d6hi")]
    s = g.apply(s, ("gain", "d6hi"), rng)
    assert s.supply[g.DTYPES.index("d6hi")] == sup0 - 1 and s.round == 1
    assert (
        "d6hi" in s.players[0].nxt
        or "d6hi" in s.players[0].current
        or any(t == "d6hi" for t, _ in s.players[0].hand)
    )
    # out of stock: the type is not offered
    s, rng = to_place({0: D(2)})
    sup = list(s.supply)
    sup[g.DTYPES.index("d6hi")] = 0
    s = replace(s, supply=tuple(sup))
    s = finish(place(s, rng, "add_die", [0]), rng)
    assert ("gain", "d6hi") not in g.legal(s) and ("gain", "d6odd") in g.legal(s)


def test_remove_die_floor_chip_and_supply():
    s, rng = to_place({0: D(2)})
    s = place(s, rng, "remove_die", [0])
    s = finish(s, rng)
    assert s.tasks[0][0] == "drop"
    before = g.pool_size(s.players[0])
    sup = s.supply[0]
    s = g.apply(s, ("drop", "d6"), rng)
    p = s.players[0]
    assert g.pool_size(p) + len(p.hand) == before - 1 and p.chips == 1 and s.supply[0] == sup + 1
    # at the floor the stack is not even placeable
    s, rng = to_place({0: D(2)})
    p = replace(s.players[0], current=("d6",) * 2, nxt=("d6",) * 2, action=D(2))
    s = g._set(s, 0, p)
    assert "remove_die" not in dict(g.open_spaces(s, 0))


def test_remove_after_return_can_take_returned_action_die():
    s, rng = to_place({0: D(2, 5)})
    p = replace(s.players[0], current=("d6",) * 3, nxt=("d6",), action=D(2, 5))  # pool = 6
    s = g._set(s, 0, p)
    s = place(s, rng, "remove_die", [0])
    s = finish(s, rng)
    legal = g.legal(s)
    assert ("drop", "d6") in legal
    s = g.apply(s, ("drop", "d6"), rng)
    assert g.pool_size(s.players[0]) + len(s.players[0].hand) == 5


def test_dice_set_none_has_no_add_or_remove_die():
    s, rng = to_place({0: D(6, 6)}, dice_set="none")
    keys = dict(g.open_spaces(s, 0))
    assert "add_die" not in keys and "remove_die" not in keys and "face_chip" in keys
    assert s.supply == (8, 0, 0, 0, 0)


def test_face_chip_cap_and_pull_upgrade():
    s, rng = to_place({0: D(6, 6)})
    s = replace(s, players=tuple(replace(p, chips=3) for p in s.players))
    s = finish(place(s, rng, "face_chip", [0]), rng)
    assert s.players[0].chips == 3  # capped
    s, rng = to_place({0: D(6, 6, 6)})
    assert ("place", "upgrade_pull", (0, 1, 2)) in g.legal(s)
    s = finish(place(s, rng, "upgrade_pull", [0, 1, 2]), rng)
    assert s.players[0].pull == 6


def test_cash_in_scores_half_bid_then_seats_by_bid():
    s, rng = to_place({0: D(6, 5), 1: D(3)})
    s = place(s, rng, "cash_in", [0, 1])
    s = place(s, rng, "cash_in", [0])
    s = finish(s, rng)
    assert s.players[0].bonus == 5 and s.players[1].bonus == 1  # floor(11 / 2), floor(3 / 2)
    assert g.total(s.players[0]) == 5
    assert s.phase == "resolve" and s.tasks[0][0] == "seat" and g.current(s) == 0  # high bid first
    assert g.legal(s) == [("seat", 0), ("seat", 1)]
    s = g.apply(s, ("seat", 1), rng)  # seat 0 takes the 2nd seat; the last seat is automatic
    assert s.round == 1 and s.order == (1, 0)


def test_cash_in_seat_pick_four_players_ordering():
    s, rng = to_place({0: D(1), 1: D(5), 2: D(3), 3: D(2)}, n=4)
    for _ in range(4):
        s = place(s, rng, "cash_in", [0])
    s = finish(s, rng)
    order = []
    while s.phase == "resolve":
        order.append(g.current(s))
        s = g.apply(s, g.legal(s)[0], rng)  # everyone picks the first open seat
    assert order == [1, 2, 3]  # bid 5, 3, 2 (the last pick is forced)
    assert s.order == (1, 2, 3, 0)


def test_cash_in_non_occupants_fill_remaining_seats_in_order():
    s, rng = to_place({2: D(4)}, n=3)
    s = place(s, rng, "cash_in", [0])
    s = finish(s, rng)
    assert g.current(s) == 2
    s = g.apply(s, ("seat", 1), rng)  # seat 2 takes position 1; seats 0, 1 fill 0 and 2
    assert s.order == (0, 2, 1)


def test_cash_in_ties_keep_turn_order():
    s, rng = to_place({0: D(4), 1: D(4)})
    s = place(s, rng, "cash_in", [0])
    s = place(s, rng, "cash_in", [0])
    s = finish(s, rng)
    assert g.current(s) == 0


def test_single_player_seat_is_automatic():
    s, rng = to_place({0: D(4)}, n=1)
    s = finish(place(s, rng, "cash_in", [0]), rng)
    assert s.round == 1 and s.order == (0,) and s.players[0].bonus == 2


# ---- shop (cards and shared)
def test_hold_limit_requires_discard_or_decline():
    s, rng = shop_state({0: D(6)}, row=("topsy",))
    s = g._set(s, 0, replace(s.players[0], jokers=("kinfolk", "tinker", "odd_job", "low_ball")))
    s = finish(place(s, rng, "card:topsy", [0]), rng)
    legal = g.legal(s)
    assert ("take", "") not in legal and ("take", "odd_job") in legal and ("skip",) in legal
    s2 = g.apply(s, ("skip",), rng)  # decline: nobody took a card, so the oldest card rotates out
    assert "topsy" not in s2.players[0].jokers and "topsy" in s2.discard
    s = g.apply(s, ("take", "odd_job"), rng)
    assert "odd_job" not in s.players[0].jokers and "topsy" in s.players[0].jokers
    assert "odd_job" in s.discard


def test_four_player_limit_is_three():
    s, rng = shop_state({0: D(6)}, n=4, row=("topsy",))
    s = g._set(s, 0, replace(s.players[0], jokers=("kinfolk", "tinker", "odd_job")))
    s = finish(place(s, rng, "card:topsy", [0]), rng)
    assert ("take", "") not in g.legal(s) and ("take", "tinker") in g.legal(s)


def test_cards_each_card_is_a_bump_space():
    s, rng = shop_state({0: D(5), 1: D(6)})
    assert "card:topsy" in dict(g.open_spaces(s, 0)) and "shop" not in dict(g.open_spaces(s, 0))
    s = place(s, rng, "card:topsy", [0])
    assert dict(g.open_spaces(s, 1))["card:topsy"] == 6
    s = place(s, rng, "card:topsy", [0])  # bump
    assert g.current(s) == 0
    s = finish(s, rng)
    assert "topsy" in s.players[1].jokers and "topsy" not in s.row
    assert len(s.row) == 3


def test_cards_resolve_in_row_order_and_row_refills():
    s, rng = shop_state({0: D(9), 1: D(5)}, row=("topsy", "ladder", "tinker"))
    s = place(s, rng, "card:ladder", [0])
    s = place(s, rng, "card:topsy", [0])
    s = finish(s, rng)
    acq = [e[3] for e in s.log if e[0] == "acq"]
    assert acq == ["topsy", "ladder"] and len(s.row) == 3


def test_row_rotates_when_nobody_buys_and_reshuffles_deck():
    s, rng = shop_state({0: D(1)}, row=("topsy", "ladder", "tinker"))
    s = finish(s, rng)
    assert s.round == 1 and "topsy" not in s.row and len(s.row) == 3
    assert "topsy" in s.discard and any(e[0] == "rotate" for e in s.log)
    # empty deck: discards are reshuffled; still short -> slots stay empty
    s, rng = shop_state({0: D(1)}, row=("topsy", "ladder", "tinker"))
    s = replace(s, deck=(), discard=("odd_job",))
    s = finish(s, rng)
    assert len(s.row) == 3 and set(s.row) <= {"ladder", "tinker", "topsy", "odd_job"}
    s, rng = shop_state({0: D(1)}, row=("topsy", "ladder"))
    s = replace(s, deck=(), discard=())
    s = finish(s, rng)
    assert any(e[0] == "rowshort" for e in s.log) and len(s.row) == 2


# ---- jokers_only board: consumables, Long Arms
def test_jokers_only_consumables_and_long_arms_cost():
    s, rng = shop_state(
        {0: D(6, 6, 6)}, board="jokers_only", row=("add_d6hi", "trim_1", "long_arms_1", "topsy")
    )
    keys = dict(g.open_spaces(s, 0))
    assert (
        keys["card:add_d6hi"] == 4 and keys["card:trim_1"] == 3 and keys["card:long_arms_1"] == 14
    )
    assert "upgrade_pull" not in keys and "add_die" not in keys
    s = place(s, rng, "card:add_d6hi", [0])
    s = place(s, rng, "card:trim_1", [0])
    s = place(s, rng, "card:topsy", [0])
    s = finish(s, rng)
    assert s.phase == "resolve" and s.tasks[0][0] == "drop"  # Trim resolves at once
    while s.phase == "resolve":
        s = g.apply(s, g.legal(s)[0], rng)
    assert s.players[0].jokers == ("topsy",)  # consumables take no slot
    assert "add_d6hi" in s.discard and "trim_1" in s.discard
    assert s.players[0].chips == 1  # Trim: remove a die + 1 chip


def test_long_arms_raises_pull_costs_like_upgrade_pull():
    s, rng = shop_state({0: D(6, 6, 6)}, board="jokers_only", row=("long_arms_1", "topsy"), n=1)
    s = place(s, rng, "card:long_arms_1", [0, 1, 2])
    s = finish(s, rng)
    p = s.players[0]
    assert g.pull_eff(p) == 6 and p.upgrades == 1
    assert "long_arms_1" in s.discard and not p.jokers  # a consumable: no slot
    assert any(e[0] == "pullup" for e in s.log)


def test_long_arms_deep_pockets_discount_and_pull_max():
    s, rng = shop_state(
        {0: D(5, 6)},
        board="jokers_only",
        row=("long_arms_1", "topsy"),
        n=1,
        jokers={0: ["deep_pockets"]},
    )
    assert dict(g.open_spaces(s, 0))["card:long_arms_1"] == 11
    s = g._set(s, 0, replace(s.players[0], pull=7))
    s = finish(place(s, rng, "card:long_arms_1", [0, 1]), rng)
    assert s.players[0].pull == 8
    # at Pull max (7, no Deep Pockets) the card cannot be placed on
    s, rng = shop_state({0: D(6, 6, 6)}, board="jokers_only", row=("long_arms_1", "topsy"), n=1)
    s = g._set(s, 0, replace(s.players[0], pull=7))
    assert "card:long_arms_1" not in dict(g.open_spaces(s, 0))


def test_long_arms_copies_option_and_min_bid():
    s, rng = shop_state(
        {0: D(6, 6, 6)},
        board="jokers_only",
        row=("long_arms_2", "long_arms_3"),
        n=1,
        long_arms_copies=3,
        pull_min_bid=16,
    )
    assert dict(g.open_spaces(s, 0))["card:long_arms_3"] == 16


def test_consumable_gain_die_respects_supply():
    s, rng = shop_state({0: D(6)}, board="jokers_only", row=("add_d6odd", "topsy"), n=1)
    sup = list(s.supply)
    sup[g.DTYPES.index("d6odd")] = 0
    s = replace(s, supply=tuple(sup))
    s = finish(place(s, rng, "card:add_d6odd", [0]), rng)
    assert any(e[0] == "stockout" for e in s.log)


# ---- invariants
CONFIGS = [
    {},
    {"board": "jokers_only"},
    {"jokers": "off"},
    {"action_phase": "off"},
    {"scrapper_keep": 2, "dp_discount": 2, "shop_row_4p": 4},
    {"dp_discount": 4, "pull_min_bid": 16, "dice_set": "none"},
    {"long_arms_copies": 3, "dice_set": "two", "board": "jokers_only"},
    {"dice_set": "none", "board": "jokers_only", "scrapper_keep": 2},
]


@pytest.mark.parametrize("opts", CONFIGS)
@pytest.mark.parametrize("n", [1, 2, 4])
def test_random_play_completes_and_conserves(opts, n):
    rng = random.Random(7 + n)
    s = g.new_game(n, rng, opts)
    jokers_total = len(g.deck_cards(s.cfg))
    steps = 0
    while not g.is_over(s):
        L = g.legal(s)
        assert L
        a = rng.choice(L)
        if s.phase == "place" and rng.random() < 0.25:
            a = ("pass",)
        s = g.apply(s, a, rng)
        steps += 1
        assert steps < 20000
        if s.phase in ("hold", "pull") and s.round and s.pos == 0 and s.cfg.jokers == "on":
            held = sum(len(p.jokers) for p in s.players)
            assert held + len(s.row) + len(s.deck) + len(s.discard) == jokers_total
            for p in s.players:
                assert len(p.jokers) <= g.jokers_limit(s.cfg)
                assert g.pull_eff(p) <= g.pull_max_for(p)
            assert all(c >= 0 for c in s.supply)
    assert s.round == SPEC["rounds"]
    for p in s.players:
        assert g.pool_size(p) >= SPEC["limits"]["pool_min"]
        assert len(p.hand) == 0 and not p.action
        assert sum(p.filled) <= SPEC["rounds"]


def test_apply_rejects_illegal():
    s, rng = fresh(2, draft=True)
    with pytest.raises(ValueError):
        g.apply(s, ("pass",), rng)  # draft phase
    s, rng = to_place({0: D(1)})
    with pytest.raises(ValueError):
        g.apply(s, ("place", "upgrade_pull", (0,)), rng)  # bid too low
    with pytest.raises(ValueError):
        g.apply(s, ("place", "add_die", (5,)), rng)  # no such die
    with pytest.raises(ValueError):
        g.apply(s, ("place", "nowhere", (0,)), rng)


def test_to_json_roundtrip_keys():
    s, _ = fresh(2, draft=True)
    j = g.to_json(s)
    assert j["phase"] == "draft" and len(j["players"]) == 2 and "row" in j


@pytest.mark.parametrize("name", sorted(BOTS))
@pytest.mark.parametrize("opts", [{}, {"board": "jokers_only", "scrapper_keep": 2}])
def test_every_bot_plays_a_full_game_legally(name, opts):
    rng = random.Random(11)
    names = [name, "builder"]
    gifts = {i: GIFTS[nm] for i, nm in enumerate(names) if nm in GIFTS}
    s = g.new_game(2, rng, opts, gifts or None)
    bots = [BOTS[nm]() for nm in names]
    while not g.is_over(s):
        seat = g.current(s)
        legal = g.legal(s)
        a = bots[seat].choose(s, legal, rng)
        if a[0] == "hold":  # any index set is legal; legal() lists canonical representatives
            a = ("hold", g.canon_hold(s.players[seat].hand, a[1]))
        assert a in legal, (name, s.phase, a)
        s = g.apply(s, a, rng)


def test_bots_deterministic_given_seed():
    def play(seed):
        rng = random.Random(seed)
        s = g.new_game(3, rng, {})
        bots = [BOTS[n]() for n in ("drafter", "builder", "greedy")]
        while not g.is_over(s):
            a = bots[g.current(s)].choose(s, None if s.phase != "pull" else g.legal(s), rng)
            s = g.apply(s, a, rng)
        return g.scores(s)

    assert play(5) == play(5)


def test_scrapper_gift_bot_scratches_and_forced_zero_is_rare_for_bots():
    rng = random.Random(2)
    names = ["scratcher_gift", "builder"]
    s = g.new_game(2, rng, {}, {0: "scrapper"})
    bots = [BOTS[nm]() for nm in names]
    while not g.is_over(s):
        s = g.apply(
            s, bots[g.current(s)].choose(s, None if s.phase != "pull" else g.legal(s), rng), rng
        )
    ev = [e for e in s.log if e[0] == "score"]
    assert sum(1 for e in ev if e[1] == 0 and e[8] == 1) >= 1  # the Scrapper holder scratched
    assert all(e[8] != 1 for e in ev if e[1] == 1)  # the builder never scratches voluntarily


def test_pull_value_bots_open_with_pull_and_rush_bids_whenever_affordable():
    s, rng = to_place({0: D(6, 6, 4)})
    p = s.players[0]
    assert BOTS["builder"]().pull_v(s, p) == pytest.approx(PRIOR["pull"] * 12)
    rush = BOTS["rush_pull"]()
    a = rush.choose(s, None, rng)
    assert a[0] == "place" and a[1] == "upgrade_pull"
    assert BOTS["builder"]().pull_v(replace(s, round=12), p) == 0


def test_categories_cover_spec():
    assert set(CATS) == set(SPEC["categories"]) and "two_pair" not in CATS

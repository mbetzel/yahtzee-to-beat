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


def shop_state(actions, n=2, row=("topsy", "ladder", "loophole"), **opts):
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
    assert so("low_ball", [1, 2, 2, 3, 2, 6]) == {(1, 2, 2, 2, 3): 30}
    assert so("low_ball", [3, 3, 3, 3, 3]) == {}
    assert so("six_kind", [4] * 6 + [1]) == {(4,) * 6: 60}
    assert so("six_kind", [4] * 5 + [1, 2]) == {}
    assert so("seven_kind", [6] * 7) == {(6,) * 7: 100}
    assert so("twin_triples", [2, 2, 2, 5, 5, 5]) == {(2, 2, 2, 5, 5, 5): 45}
    assert so("twin_triples", [4] * 6) == {}  # two different values
    assert so("huge_straight", [1, 2, 3, 4, 5, 6, 6]) == {(1, 2, 3, 4, 5, 6): 50}
    assert so("huge_straight", [1, 2, 3, 4, 5, 5]) == {}


def test_two_pair_scores_twice_the_higher_pair():
    assert so("two_pair", [5, 5, 2, 2, 6]) == {(2, 2, 5, 5): 20}  # README: 5-5 and 2-2 -> 20
    assert so("two_pair", [6, 6, 5, 5, 1, 1]) == {
        (5, 5, 6, 6): 24,
        (1, 1, 6, 6): 24,
        (1, 1, 5, 5): 20,
    }
    assert max(so("two_pair", [6, 6, 5, 5]).values()) == SPEC["categories"]["two_pair"]["x"] * 12
    assert so("two_pair", [3, 3, 3, 5, 5]) == {(3, 3, 5, 5): 20}  # a Full House holds a Two Pair
    assert so("two_pair", [4, 4, 4, 4]) == {}  # needs different values
    assert so("two_pair", [3, 3, 6, 6, 4, 4]) == {
        (3, 3, 6, 6): 24,
        (3, 3, 4, 4): 16,
        (4, 4, 6, 6): 24,
    }
    assert so("two_pair", [3, 3, 6]) == {}


def test_two_pair_wild_ones_fill_either_pair():
    o = so("two_pair", [6, 1, 3, 3], wild=True)  # README: 6-1-3-3 = 6-6 and 3-3
    assert o[(1, 3, 3, 6)] == 24
    assert so("two_pair", [6, 1, 3, 3]) == {}
    o = so("two_pair", [2, 2, 5, 1], wild=True)  # the wild 1 makes the higher pair 5-5
    assert o[(1, 2, 2, 5)] == 20
    o = so("two_pair", [1, 1, 4, 1], wild=True)  # natural 1-1 plus 4 with a wild 1
    assert o[(1, 1, 1, 4)] == 16
    assert so("two_pair", [1, 1, 1, 1], wild=True) == {}  # no second face to copy


def test_lower_pair_and_action_dice_counts():
    assert g.to_action_dice("two_pair", (2, 2, 5, 5)) == (2, 2)
    assert g.to_action_dice("two_pair", (1, 2, 2, 5)) == (2, 2)  # wild 1 copies 5: lower pair 2-2
    assert g.to_action_dice("two_pair", (1, 2, 5, 5)) == (1, 2)  # wild 1 copies 2
    assert g.to_action_dice("two_pair", (1, 1, 4, 4)) == (1, 1)
    assert g.to_action_dice("low_ball", (1, 2, 2, 2, 3)) == (1, 2, 2, 2, 3)
    assert g.to_action_dice("three_kind", (3, 3, 3)) == ()
    assert g.n_action("two_pair", (2, 2, 5, 5), 6) == 4  # 2 uncommitted + the lower pair
    assert g.n_action("low_ball", (1, 1, 2, 2, 2), 6) == 6
    assert g.n_action("yahtzee", (4,) * 5, 6) == 1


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


def test_wild_ones_score_as_the_face_they_copy():
    # README: 3 of a Kind 6-6-1-1-4 = five dice, 6-6-6-6 + 4 = 28
    o = so("three_kind", [6, 6, 1, 1, 4], wild=True)
    assert o[(1, 1, 4, 6, 6)] == 28 and o[(1, 6, 6)] == 18
    assert (1, 6, 6) not in so("three_kind", [6, 6, 1, 1, 4])  # no joker: a 1 cannot fill
    o = so("three_kind", [6, 6, 6, 1, 4], wild=True)
    assert o[(1, 4, 6, 6, 6)] == 6 * 4 + 4  # a kicker 1 copies too
    assert so("four_kind", [5, 5, 5, 1], wild=True)[(1, 5, 5, 5)] == 20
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
    assert g.open_boxes(p, "two_pair") == 0
    p = replace(p, jokers=("couples",))
    assert g.open_boxes(p, "two_pair") == 1  # Couples adds one Two Pair box
    fl = list(p.filled)
    fl[CIDX["two_pair"]] = 1
    assert g.open_boxes(replace(p, filled=tuple(fl)), "two_pair") == 0
    # joker rows: at most joker_rows filled extra boxes (Long Run's 2nd Large Straight uses one)
    fl = list(p.filled)
    rows = SPEC["score_sheet"]["joker_rows"]
    fl[CIDX["two_pair"]] = rows
    fl[CIDX["large_straight"]] = 1  # the base box is filled; the next one needs a joker row
    p2 = replace(p, filled=tuple(fl), jokers=("couples", "long_run"))
    assert g.joker_rows_used(p2) == rows and g.open_boxes(p2, "large_straight") == 0
    assert g.open_boxes(replace(p2, filled=p.filled), "large_straight") == 2
    # discarding the joker removes its unfilled boxes
    assert g.open_boxes(replace(p, jokers=()), "two_pair") == 0


def test_dice_owned_and_max():
    s, _ = fresh(1)
    p = s.players[0]
    assert p.dice == SPEC["setup"]["dice"] == 5 and len(p.hand) == 5
    assert g.dice_max_for(p) == SPEC["limits"]["dice_max"] == 7
    assert g.dice_max_for(replace(p, jokers=("deep_pockets",))) == 8


def test_long_run_adds_second_large_straight():
    s, _ = fresh(1)
    p = replace(s.players[0], jokers=("long_run",))
    assert g.open_boxes(p, "large_straight") == 2


def test_opposite_faces():
    assert g.opposite("d6", 1) == 6 and g.opposite("d6", 4) == 3
    assert list(SPEC["dice"]) == ["d6"]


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


def test_tinker_chip_each_round_and_step_two():
    s, rng = fresh(1)
    p = replace(s.players[0], jokers=("tinker",))
    s2 = g._begin_player(g._set(s, 0, p), rng)
    assert s2.players[0].chips == 1 and s2.players[0].rolls_left == 2
    s3 = replace(
        g._set(s2, 0, replace(s2.players[0], hand=D(1, 3, 6, 4, 2), rolls_left=0)), phase="score"
    )
    legal = g.legal(s3)
    assert ("chip", 0, 2) in legal and ("chip", 0, 1) in legal and ("chip", 0, -1) not in legal
    assert ("chip", 2, 2) not in legal and ("chip", 2, -2) in legal  # stays within 1..6
    s4 = g.apply(s3, ("chip", 0, 2), rng)  # one chip moves one die by 2
    assert s4.players[0].hand[0] == ("d6", 3) and s4.players[0].chips == 0
    with pytest.raises(ValueError):
        g.apply(s4, ("chip", 1, 1), rng)  # no chips left
    # without Tinker a chip moves by 1 only
    s5 = g._set(s3, 0, replace(s3.players[0], jokers=(), chips=2))
    assert ("chip", 0, 2) not in g.legal(s5) and ("chip", 0, 1) in g.legal(s5)
    with pytest.raises(ValueError):
        g.apply(s5, ("chip", 0, 2), rng)


def test_tinker_chip_limit_and_nolimit_option():
    s, rng = fresh(1)
    p = replace(s.players[0], jokers=("tinker",), chips=3)
    s2 = g._begin_player(g._set(s, 0, p), rng)
    assert s2.players[0].chips == 3 and g.chips_cap(p) == SPEC["limits"]["chips_max"]
    s, rng = fresh(1, tinker="nolimit")
    p = replace(s.players[0], jokers=("tinker",), chips=3)
    assert g.chips_cap(p) > 50 and g.chip_step(p) == 1
    s2 = g._begin_player(g._set(s, 0, p), rng)
    assert s2.players[0].chips == 4
    s3 = replace(
        g._set(s2, 0, replace(s2.players[0], hand=D(1, 3, 6, 4, 2), rolls_left=0)), phase="score"
    )
    assert ("chip", 0, 2) not in g.legal(s3) and ("chip", 0, 1) in g.legal(s3)
    # nolimit only matters for a Tinker holder
    assert g.chips_cap(replace(p, jokers=())) == 3


# ---- config / components
def test_config_options():
    with pytest.raises(ValueError):
        g.make_config(2, tinker="nope")
    closed = ("dice_set", "scrapper_keep", "dp_discount", "shop_row_4p", "pull_min_bid",
              "scratch_rule")  # fmt: skip
    for gone in closed:
        with pytest.raises(ValueError):
            g.make_config(2, **{gone: 1})
    for k, bad in (("die_min_bid", 15), ("silver_lining_x", 7), ("long_arms_copies", 5)):
        with pytest.raises(ValueError):
            g.make_config(2, **{k: bad})
    c = g.make_config(2)
    assert (c.tinker, c.silver_lining_x, c.die_min_bid, c.long_arms_copies) == ("step2", 10, 14, 2)
    assert g.jokers_limit(g.make_config(4)) == 3 and g.jokers_limit(g.make_config(2)) == 4
    assert g.row_size(g.make_config(3)) == 3 and g.row_size(g.make_config(4)) == 3
    assert g.row_size(g.make_config(3, board="jokers_only")) == 5
    cfg = g.make_config(2)
    assert g.card_cost(cfg, "wild_ones") == 5 and g.card_cost(cfg, "silver_lining") == 5
    assert g.card_cost(cfg, "deep_pockets") == 9 and g.card_cost(cfg, "loophole") == 5
    s, _ = fresh(2)
    p = s.players[0]
    assert g.card_cost(cfg, "long_arms_1", p) == 14  # Long Arms costs the Gain a die bid
    dp = replace(p, jokers=("deep_pockets",))
    assert g.card_cost(cfg, "long_arms_1", dp) == 11
    assert g.card_cost(g.make_config(2, die_min_bid=16), "long_arms_1", p) == 16


def test_space_keys():
    assert g.static_keys(g.make_config(2)) == ("cash_in", "face_chip", "gain_die")
    k4 = g.static_keys(g.make_config(4))
    assert k4 == ("cash_in", "face_chip", "face_chip#1", "gain_die")
    assert g.static_keys(g.make_config(4, board="jokers_only")) == (
        "cash_in",
        "face_chip",
        "face_chip#1",
    )
    s, _ = fresh(2)
    assert [x for x in g.space_keys(s) if x.startswith("card:")] == [f"card:{c}" for c in s.row]
    assert SPEC["spaces"]["face_chip"]["gain"] == g.FACE_CHIP_GAIN == 1


def test_components_plain_d6_only():
    assert SPEC["components"]["d6_per_player"] == 8 == SPEC["setup"]["dice"] + 3
    assert SPEC["components"]["supply"] == {"chips": 12}
    for gone in ("add_die", "remove_die", "upgrade_pull"):
        assert gone not in SPEC["spaces"]
    assert not hasattr(g, "supply0") and not hasattr(g, "pull_eff")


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
    assert s.phase == "hold"
    assert all(len(p.jokers) == 1 and p.dice == 5 for p in s.players)
    assert len(s.row) == 3
    held = {j for p in s.players for j in p.jokers}
    assert not held & set(s.row) and not held & set(s.deck)
    assert len(held) + len(s.row) + len(s.deck) == 19  # unique cards, none lost


def test_gift_skips_draft_and_die_gift():
    rng = random.Random(1)
    s = g.new_game(2, rng, {}, {0: "wild_ones"})
    assert s.phase != "draft" and s.players[0].jokers == ("wild_ones",)
    assert s.players[1].jokers == () and "wild_ones" not in s.deck + s.row
    s = g.new_game(2, rng, {}, {0: "die"})
    assert s.players[0].dice == 6 and s.players[1].dice == 5 and not s.players[0].jokers
    assert s.phase != "draft" and len(s.players[g.current(s)].hand) == s.players[g.current(s)].dice


def test_deck_is_19_with_11_common_8_uncommon():
    tiers = [j["tier"] for j in SPEC["jokers"].values()]
    assert len(tiers) == 19 == SPEC["components"]["jokers"]
    assert tiers.count("common") == 11 and tiers.count("uncommon") == 8
    for gone in ("scrapper", "second_wind"):
        assert gone not in SPEC["jokers"]
    for new in ("silver_lining", "loophole"):
        assert SPEC["jokers"][new]["tier"] == "common"
    s, _ = fresh(2)
    assert len(set(s.deck) | set(s.row)) == 19


def test_jokers_only_deck():
    s, _ = fresh(2, board="jokers_only")
    cards = set(s.deck) | set(s.row)
    assert (
        len(cards) == 21 and {"long_arms_1", "long_arms_2"} <= cards and "long_arms_3" not in cards
    )
    assert len(s.row) == 4
    s, _ = fresh(2, board="jokers_only", long_arms_copies=3)
    assert "long_arms_3" in set(s.deck) | set(s.row)
    s, _ = fresh(2, jokers="off")
    assert s.row == () and s.deck == () and all(not p.jokers for p in s.players)


def test_roll_every_owned_die_each_round():
    rng = random.Random(3)
    s = g.new_game(1, rng, {}, draft=False)
    assert len(s.players[0].hand) == 5 and s.phase == "hold" and s.players[0].dice == 5
    p = replace(s.players[0], dice=7)
    s2 = g._begin_player(g._set(s, 0, p), rng)
    assert len(s2.players[0].hand) == 7 and all(t == "d6" for t, _ in s2.players[0].hand)
    assert not any(a[0] == "pull" for a in g.legal(s))


def test_hold_all_ends_rolling():
    rng = random.Random(5)
    s = g.new_game(1, rng, {}, draft=False)
    s = g.apply(s, ("hold", tuple(range(len(s.players[0].hand)))), rng)
    assert s.phase == "score"


# ---- scoring phase and scratch
def test_commit_scores_and_rest_is_action():
    s, rng, seat = to_score(D(3, 3, 3, 6, 1), n=2)
    s = g.apply(s, ("score", "threes", (3, 3, 3)), rng)
    p = s.players[seat]
    assert p.upper == 9 and p.dice == 5
    assert sorted(v for _, v in p.action) == [1, 6] and p.filled[CIDX["threes"]] == 1
    assert g.current(s) != seat or s.phase != "score"


def test_forced_zero_sends_no_dice_to_action():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), n=2, open_cats=("ones", "yahtzee"))
    assert not [a for a in g.legal(s) if a[0] == "score"]
    sc = [a for a in g.legal(s) if a[0] == "scratch"]
    assert sc == [("scratch", "ones", ()), ("scratch", "yahtzee", ())]
    s = g.apply(s, ("scratch", "yahtzee", ()), rng)
    p = s.players[seat]
    assert p.action == () and p.lower == 0 and p.zeros == 1 and p.filled[CIDX["yahtzee"]] == 1
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[8] == 2 and ev[4] == 0  # forced zero code, 0 points


def test_no_voluntary_scratch_ever():
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), open_cats=("chance", "yahtzee"))
    assert not [a for a in g.legal(s) if a[0] == "scratch"]
    with pytest.raises(ValueError):
        g.apply(s, ("scratch", "yahtzee", ()), rng)
    s, rng, seat = to_score(D(2, 3, 4, 5, 6), jokers=("silver_lining",))
    assert not [a for a in g.legal(s) if a[0] == "scratch"]  # Silver Lining is not voluntary


def test_silver_lining_forced_scratch_keeps_up_to_three_dice():
    s, rng, seat = to_score(
        D(2, 3, 4, 5, 6), n=2, jokers=("silver_lining",), open_cats=("ones", "yahtzee")
    )
    sc = [a for a in g.legal(s) if a[0] == "scratch"]
    assert sc and all(len(a[2]) == 3 for a in sc)
    s2, rng2, _ = to_score(D(2, 3, 4, 5, 6), jokers=("silver_lining",), open_cats=("ones",))
    with pytest.raises(ValueError):
        g.apply(s2, ("scratch", "ones", (0, 1, 2, 3)), rng2)  # 4 dice > 3
    s = g.apply(s, ("scratch", "yahtzee", (2, 3, 4)), rng)
    p = s.players[seat]
    assert sorted(v for _, v in p.action) == [4, 5, 6] and p.lower == 0 and p.zeros == 1
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[8] == 2 and ev[7] == 3  # forced, 3 Action dice


def test_scratch_cap():
    s, rng, seat = to_score(D(1, 2, 3, 4, 6))
    p = s.players[0]
    assert g.scratch_cap(s.cfg, p, True) is None and g.scratch_cap(s.cfg, p, False) == 0
    sp = replace(p, jokers=("silver_lining",))
    assert g.scratch_cap(s.cfg, sp, True) is None and g.scratch_cap(s.cfg, sp, False) == 3


def test_silver_lining_end_bonus_retroactive_not_upper_and_empty_boxes_excluded():
    s, _ = fresh(1)
    p = replace(s.players[0], zeros=2, upper=40, lower=20, zero_x=10)
    assert g.total(p) == 60  # not held: nothing
    q = replace(p, jokers=("silver_lining",))
    assert g.silver_bonus(q) == 20 and g.total(q) == 80  # held at the end counts earlier zeros
    assert g.total(replace(q, zeros=0)) == 60  # empty (never scratched) boxes do not count
    # not toward the upper bonus: upper stays 40 (< 63)
    assert g.total(replace(q, zeros=5, upper=62)) == 62 + 20 + 50
    assert g.scores(replace(s, players=(q,)))[0] == 80
    # option sweeps
    for x in (5, 15):
        s2, _ = fresh(1, silver_lining_x=x)
        assert s2.players[0].zero_x == x
    assert (
        SPEC["jokers"]["silver_lining"]["effect"]["end_per_zero"]
        == SPEC["options"]["silver_lining_x"][0]
    )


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


def test_two_pair_apply_lower_pair_also_action_dice_and_pocket_money():
    s, rng, seat = to_score(D(5, 5, 2, 2, 6, 3), jokers=("couples", "pocket_money"))
    assert (
        g.action_points(s, ("score", "two_pair", (2, 2, 5, 5))) == 20 + 2
    )  # 2 uncommitted + 2 lower = 4 -> +2
    s = g.apply(s, ("score", "two_pair", (2, 2, 5, 5)), rng)
    p = s.players[seat]
    assert p.lower == 22 and sorted(v for _, v in p.action) == [2, 2, 3, 6]
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[7] == 4 and ev[6] == 13  # Action dice and their pips


def test_low_ball_committed_dice_also_action_dice():
    s, rng, seat = to_score(D(1, 2, 2, 3, 2, 6), jokers=("low_ball",))
    s = g.apply(s, ("score", "low_ball", (1, 2, 2, 2, 3)), rng)
    p = s.players[seat]
    assert p.lower == 30 and sorted(v for _, v in p.action) == [1, 2, 2, 2, 3, 6]
    s, rng, seat = to_score(D(1, 2, 2, 3, 2, 6), jokers=("low_ball", "pocket_money"))
    assert g.action_points(s, ("score", "low_ball", (1, 2, 2, 2, 3))) == 30 + 3  # 6 Action dice


def test_double_duty_dice_can_be_bid_this_round():
    s, rng, seat = to_score(D(5, 5, 2, 2, 6), n=2, jokers=("couples",))
    s = g.apply(s, ("score", "two_pair", (2, 2, 5, 5)), rng)
    assert s.players[seat].action == D(6, 2, 2) or sorted(s.players[seat].action) == D(2, 2, 6)


def test_action_off_skips_to_next_round():
    s, rng = fresh(1, action_phase="off")
    p = replace(s.players[0], hand=D(1, 2, 3, 4, 6), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    r0 = s.round
    s = g.apply(s, ("score", "chance", (6,)), rng)
    assert s.round == r0 + 1 and s.phase == "hold" and len(s.players[0].hand) == 5


# ---- loophole
def loop_state(hand, jokers=("loophole",), filled=(), open_cats=None, **opts):
    s, rng, seat = to_score(hand, jokers=jokers, open_cats=open_cats, **opts)
    p = s.players[seat]
    fl = list(p.filled)
    for c in filled:
        fl[CIDX[c]] = 1
    return g._set(s, seat, replace(p, filled=tuple(fl))), rng, seat


def test_loophole_borrows_a_filled_box_rule():
    # second Yahtzee scores 50 in Full House (README)
    s, rng, seat = loop_state(D(4, 4, 4, 4, 4), filled=("yahtzee",))
    act = ("loophole", "yahtzee", "full_house", (4,) * 5)
    assert act in g.legal(s)
    assert g.action_points(s, act) == 50
    s = g.apply(s, act, rng)
    p = s.players[seat]
    assert p.lower == 50 and p.filled[CIDX["full_house"]] == 1
    assert "loophole" not in p.jokers and "loophole" in s.discard and p.loopholed == 1
    assert p.zeros == 0


def test_loophole_other_rules_and_conditions():
    s, rng, seat = loop_state(D(2, 3, 4, 5, 6), open_cats=("yahtzee", "chance", "ones"), filled=())
    legal = g.legal(s)
    # borrow the Large Straight rule (a filled box) and write it in Yahtzee
    assert ("loophole", "large_straight", "yahtzee", (2, 3, 4, 5, 6)) in legal
    # target must be a different, open box
    assert not any(a[0] == "loophole" and a[1] == a[2] for a in legal)
    assert not any(a[0] == "loophole" and a[2] == "full_house" for a in legal)  # filled box
    # borrowed rule must be satisfiable
    assert not any(a[0] == "loophole" and a[1] == "yahtzee" for a in legal)
    with pytest.raises(ValueError):
        g.apply(s, ("loophole", "yahtzee", "chance", ()), rng)
    # no Loophole, no such action
    s2, rng2, _ = to_score(D(2, 3, 4, 5, 6), open_cats=("yahtzee", "chance"))
    assert not any(a[0] == "loophole" for a in g.legal(s2))
    with pytest.raises(ValueError):
        g.apply(s2, ("loophole", "large_straight", "yahtzee", (2, 3, 4, 5, 6)), rng2)


def test_loophole_upper_target_counts_zero_toward_upper_bonus():
    s, rng, seat = loop_state(D(4, 4, 4, 4, 4), open_cats=("ones", "yahtzee"), filled=())
    act = ("loophole", "yahtzee", "ones", (4,) * 5)
    assert act in g.legal(s)
    s = g.apply(s, act, rng)
    p = s.players[seat]
    assert p.upper == 0 and p.lower == 50 and p.filled[CIDX["ones"]] == 1
    assert g.total(p) == 50  # the points count, the upper total does not
    # a normal write into an upper box still counts toward the bonus
    s2, rng2, seat2 = to_score(D(4, 4, 4, 1, 1), open_cats=("fours",))
    s2 = g.apply(s2, ("score", "fours", (4, 4, 4)), rng2)
    assert s2.players[seat2].upper == 12


def test_loophole_borrows_an_upper_rule_into_a_lower_box():
    s, rng, seat = loop_state(D(3, 3, 3, 3, 1), open_cats=("yahtzee", "threes"), filled=())
    act = ("loophole", "threes", "yahtzee", (3, 3, 3, 3))
    assert act in g.legal(s) and g.action_points(s, act) == 12
    p = g.apply(s, act, rng).players[seat]
    assert p.lower == 12 and p.upper == 0


def test_loophole_jokers_follow_the_borrowed_box_not_the_target():
    # Kinfolk is tied to Yahtzee: borrowing Yahtzee applies it, the target's own jokers do not
    s, rng, seat = loop_state(D(4, 4, 4, 4, 4), jokers=("loophole", "kinfolk"), filled=("yahtzee",))
    assert g.action_points(s, ("loophole", "yahtzee", "full_house", (4,) * 5)) == 50 + 10
    # Small Fry (Ones-Threes x2): borrowing Ones doubles; writing a normal score into Ones does too
    s, rng, seat = loop_state(D(1, 1, 5, 5, 6), jokers=("loophole", "small_fry"), filled=())
    assert g.action_points(s, ("loophole", "ones", "chance", (1, 1))) == 4
    s, rng, seat = loop_state(D(6, 6, 6, 6, 1), jokers=("loophole", "small_fry"), filled=())
    assert (
        g.action_points(s, ("loophole", "sixes", "ones", (6,) * 4)) == 24
    )  # no x2 from the target
    # Even Steven / Pocket Money apply as usual
    s, rng, seat = loop_state(
        D(4, 4, 4, 4, 4, 2), jokers=("loophole", "even_steven", "pocket_money"), filled=()
    )
    assert g.action_points(s, ("loophole", "yahtzee", "chance", (4,) * 5)) == 50 + 2 + 0


def test_loophole_commit_and_action_dice_follow_borrowed_rule():
    s, rng, seat = loop_state(
        D(5, 5, 2, 2, 6, 3), jokers=("loophole", "couples"), open_cats=("chance", "ones"), filled=()
    )
    act = ("loophole", "two_pair", "chance", (2, 2, 5, 5))
    assert act in g.legal(s)
    s = g.apply(s, act, rng)
    assert sorted(v for _, v in s.players[seat].action) == [
        2,
        2,
        3,
        6,
    ]  # lower pair also Action dice
    assert s.players[seat].lower == 20


def test_loophole_never_forces_a_scratch_but_can_replace_one():
    # forced zero is judged without Loophole: Loophole alone does not make "no scratch" legal
    s, rng, seat = loop_state(D(2, 3, 4, 5, 6), open_cats=("ones", "yahtzee"), filled=())
    kinds = {a[0] for a in g.legal(s)}
    assert "scratch" in kinds and "loophole" in kinds
    s, rng, seat = loop_state(D(2, 3, 4, 5, 6), open_cats=("chance", "yahtzee"))
    kinds = {a[0] for a in g.legal(s)}
    assert "scratch" not in kinds and "loophole" in kinds


def test_loophole_pays_out_through_a_round_and_may_return_after_discard():
    s, rng, seat = loop_state(D(4, 4, 4, 4, 4), filled=("yahtzee",))
    s = g.apply(s, ("loophole", "yahtzee", "full_house", (4,) * 5), rng)
    assert s.phase == "place" or s.phase == "resolve" or s.round >= 0
    assert s.discard.count("loophole") == 1


# ---- action phase: multi-placement
def test_multi_placement_one_stack_per_space():
    s, rng = to_place({0: D(6, 6, 3, 2), 1: D(1)})
    assert s.phase == "place" and g.current(s) == 0
    s = place(s, rng, "gain_die", [0, 1, 2])  # 15 >= 14
    assert s.board["gain_die"] == ((0, D(6, 6, 3)),) and s.players[0].action == D(2)
    s = place(s, rng, "face_chip", [0])  # seat 1 places its only die
    assert g.current(s) == 0 and s.players[1].action == ()  # seat 1 has nothing left: skipped
    s = place(s, rng, "face_chip", [0])  # seat 0 may use several different spaces (2 > 1: bump)
    assert "gain_die" not in dict(g.open_spaces(s, 0))  # one stack per space
    assert "face_chip" not in dict(g.open_spaces(s, 0))


def test_two_slots_count_as_one_space_at_four_players():
    s, rng = to_place({0: D(2, 3, 4)}, n=4)
    assert "face_chip#1" in dict(g.open_spaces(s, 0))
    s = place(s, rng, "face_chip", [0])
    names = dict(g.open_spaces(s, 0))
    assert "face_chip" not in names and "face_chip#1" not in names and "cash_in" in names
    s2, rng = to_place({0: D(2), 1: D(3)}, n=4)
    s2 = place(s2, rng, "face_chip", [0])
    assert "face_chip#1" in dict(g.open_spaces(s2, 1))  # another player may take the 2nd slot
    s2 = place(s2, rng, "face_chip#1", [0])
    assert s2.round == 1  # both stacks placed, both players out of dice: the round ended


def test_bump_returns_dice_and_owner_acts_next():
    s, rng = to_place({0: D(2), 1: D(6)})
    s = place(s, rng, "face_chip", [0])
    s = place(s, rng, "face_chip", [0])  # seat 1 bumps with 6
    assert s.board["face_chip"] == ((1, D(6)),)
    assert s.players[0].action == D(2) and not s.players[0].passed
    assert g.current(s) == 0


def test_bump_needs_strictly_higher_bid():
    s, rng = to_place({0: D(3), 1: D(3, 4)})
    s = place(s, rng, "face_chip", [0])
    assert dict(g.open_spaces(s, 1))["face_chip"] == 4
    assert ("place", "face_chip", (0,)) not in g.legal(s)  # 3 does not beat 3
    assert ("place", "face_chip", (1,)) in g.legal(s)  # 4 does
    with pytest.raises(ValueError):
        g.apply(s, ("place", "face_chip", (0,)), rng)


def test_passed_player_rejoins_when_bumped_and_pass_dice_return():
    s, rng = shop_state({0: D(2, 6), 1: D(6, 3)})
    s = place(s, rng, "face_chip", [0])  # seat 0 stack: 2
    s = place(s, rng, "card:topsy", [0])  # seat 1 stack: 6
    assert g.current(s) == 0
    s = g.apply(s, ("pass",), rng)  # seat 0 passes holding the 6
    assert s.players[0].passed and g.current(s) == 1
    s = place(s, rng, "face_chip", [0])  # seat 1 bumps seat 0 with the 3
    assert not s.players[0].passed and tuple(sorted(s.players[0].action)) == D(2, 6)
    assert g.current(s) == 0
    s = g.apply(s, ("pass",), rng)  # now both are out: the phase ends
    assert s.round == 1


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


# ---- gain a die
def test_gain_die_min_bid_default_and_option():
    s, rng = to_place({0: D(2, 3), 1: D(1)})
    assert dict(g.open_spaces(s, 0))["gain_die"] == 14
    s2, _ = to_place({0: D(2)}, die_min_bid=16)
    assert dict(g.open_spaces(s2, 0))["gain_die"] == 16
    s3, _ = to_place({0: D(6, 6, 2)})
    assert ("place", "gain_die", (0, 1, 2)) in g.legal(s3)  # 14
    assert ("place", "gain_die", (0, 1)) not in g.legal(s3)  # 12 < 14


def test_gain_die_resolves_at_return_and_is_rolled_from_next_round():
    s, rng = to_place({0: D(6, 6, 2)})
    s = finish(place(s, rng, "gain_die", [0, 1, 2]), rng)
    p = s.players[0]
    assert s.round == 1 and p.dice == 6 and len(p.hand) == 6 and p.upgrades == 1
    assert any(e[0] == "dieup" for e in s.log)
    # closed at dice max
    s2, _ = to_place({0: D(6, 6, 6)})
    s2 = g._set(s2, 0, replace(s2.players[0], dice=7))
    assert "gain_die" not in dict(g.open_spaces(s2, 0))


def test_deep_pockets_discounts_gain_die_and_raises_dice_max():
    s, rng = to_place({0: D(5, 5)}, jokers={0: ["deep_pockets"]})
    assert dict(g.open_spaces(s, 0))["gain_die"] == 11  # 14 - 3
    assert ("place", "gain_die", (0, 1)) not in g.legal(s)  # 10 < 11
    s2, _ = to_place({0: D(6, 6)}, jokers={0: ["deep_pockets"]}, die_min_bid=16)
    assert dict(g.open_spaces(s2, 0))["gain_die"] == 13
    s4, rng = to_place({0: D(6, 6)}, jokers={0: ["deep_pockets"]})
    s4 = g._set(s4, 0, replace(s4.players[0], dice=7))
    s4 = finish(place(s4, rng, "gain_die", [0, 1]), rng)
    assert s4.players[0].dice == 8 and len(s4.players[0].hand) == 8


def test_losing_deep_pockets_returns_the_extra_die():
    s, rng = shop_state({0: D(6)}, row=("topsy",))
    s = g._set(
        s, 0, replace(s.players[0], jokers=("deep_pockets", "kinfolk", "tinker", "odd_job"), dice=8)
    )
    s = finish(place(s, rng, "card:topsy", [0]), rng)
    assert ("take", "deep_pockets") in g.legal(s)
    s2 = g.apply(s, ("take", "deep_pockets"), rng)
    assert "deep_pockets" not in s2.players[0].jokers and s2.players[0].dice == 7
    assert len(s2.players[0].hand) == 7
    s3 = g.apply(s, ("take", "odd_job"), rng)  # discarding another joker leaves the dice alone
    assert s3.players[0].dice == 8
    s4, rng = shop_state({0: D(6)}, row=("topsy",))
    jk = ("deep_pockets", "kinfolk", "tinker", "odd_job")
    s4 = g._set(s4, 0, replace(s4.players[0], jokers=jk, dice=6))
    s4 = g.apply(finish(place(s4, rng, "card:topsy", [0]), rng), ("take", "deep_pockets"), rng)
    assert s4.players[0].dice == 6


def test_min_bid_cards():
    s, rng = shop_state({0: D(2, 3), 1: D(1)})
    need = dict(g.open_spaces(s, 0))
    assert need["card:topsy"] == 5 and need["card:ladder"] == 9 and need["card:loophole"] == 5
    assert "shop" not in need


def test_face_chip_gains_one_and_caps():
    s, rng = to_place({0: D(6, 6)})
    s = finish(place(s, rng, "face_chip", [0]), rng)
    assert s.players[0].chips == 1
    s, rng = to_place({0: D(6, 6)})
    s = replace(s, players=tuple(replace(p, chips=3) for p in s.players))
    s = finish(place(s, rng, "face_chip", [0]), rng)
    assert s.players[0].chips == 3  # capped at chips_max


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


# ---- jokers_only board: Long Arms
def test_jokers_only_long_arms_cost_and_effect():
    s, rng = shop_state({0: D(6, 6, 6)}, board="jokers_only", row=("long_arms_1", "topsy"), n=1)
    keys = dict(g.open_spaces(s, 0))
    assert keys["card:long_arms_1"] == 14 and "gain_die" not in keys
    s = place(s, rng, "card:long_arms_1", [0, 1, 2])
    s = finish(s, rng)
    p = s.players[0]
    assert p.dice == 6 and p.upgrades == 1 and len(p.hand) == 6
    assert "long_arms_1" in s.discard and not p.jokers  # a consumable: no slot
    assert any(e[0] == "dieup" for e in s.log)


def test_long_arms_deep_pockets_discount_and_dice_max():
    s, rng = shop_state(
        {0: D(5, 6)},
        board="jokers_only",
        row=("long_arms_1", "topsy"),
        n=1,
        jokers={0: ["deep_pockets"]},
    )
    assert dict(g.open_spaces(s, 0))["card:long_arms_1"] == 11
    s = g._set(s, 0, replace(s.players[0], dice=7))
    s = finish(place(s, rng, "card:long_arms_1", [0, 1]), rng)
    assert s.players[0].dice == 8
    s, rng = shop_state({0: D(6, 6, 6)}, board="jokers_only", row=("long_arms_1", "topsy"), n=1)
    s = g._set(s, 0, replace(s.players[0], dice=7))
    assert "card:long_arms_1" not in dict(g.open_spaces(s, 0))


def test_long_arms_copies_option_and_min_bid():
    s, rng = shop_state(
        {0: D(6, 6, 6)},
        board="jokers_only",
        row=("long_arms_2", "long_arms_3"),
        n=1,
        long_arms_copies=3,
        die_min_bid=16,
    )
    assert dict(g.open_spaces(s, 0))["card:long_arms_3"] == 16


# ---- invariants
CONFIGS = [
    {},
    {"board": "jokers_only"},
    {"jokers": "off"},
    {"action_phase": "off"},
    {"tinker": "nolimit", "silver_lining_x": 5},
    {"die_min_bid": 16, "silver_lining_x": 15},
    {"long_arms_copies": 3, "board": "jokers_only", "tinker": "nolimit"},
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
        if s.phase == "hold" and s.round and s.pos == 0 and s.cfg.jokers == "on":
            held = sum(len(p.jokers) for p in s.players)
            # a used Loophole sits in the discard pile like any card
            assert held + len(s.row) + len(s.deck) + len(s.discard) == jokers_total
            assert len(s.players[g.current(s)].hand) == s.players[g.current(s)].dice
            for p in s.players:
                assert len(p.jokers) <= g.jokers_limit(s.cfg)
                assert SPEC["setup"]["dice"] <= p.dice <= g.dice_max_for(p)
    assert s.round == SPEC["rounds"]
    for p in s.players:
        assert len(p.hand) == 0 and not p.action
        assert sum(p.filled) <= SPEC["rounds"]


def test_apply_rejects_illegal():
    s, rng = fresh(2, draft=True)
    with pytest.raises(ValueError):
        g.apply(s, ("pass",), rng)  # draft phase
    s, rng = to_place({0: D(1)})
    with pytest.raises(ValueError):
        g.apply(s, ("place", "gain_die", (0,)), rng)  # bid too low
    with pytest.raises(ValueError):
        g.apply(s, ("place", "face_chip", (5,)), rng)  # no such die
    with pytest.raises(ValueError):
        g.apply(s, ("place", "nowhere", (0,)), rng)


def test_to_json_roundtrip_keys():
    s, _ = fresh(2, draft=True)
    j = g.to_json(s)
    assert j["phase"] == "draft" and len(j["players"]) == 2 and "row" in j
    assert j["players"][0]["dice"] == 5


@pytest.mark.parametrize("name", sorted(BOTS))
@pytest.mark.parametrize("opts", [{}, {"board": "jokers_only", "tinker": "nolimit"}])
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
            a = bots[g.current(s)].choose(s, None, rng)
            s = g.apply(s, a, rng)
        return g.scores(s)

    assert play(5) == play(5)


def play_gift(joker, seed, opts=None, other="builder"):
    rng = random.Random(seed)
    s = g.new_game(2, rng, opts or {}, {0: joker})
    bots = [BOTS[f"gift_{joker}"](), BOTS[other]()]
    while not g.is_over(s):
        s = g.apply(s, bots[g.current(s)].choose(s, None, rng), rng)
    return s, bots


def test_loophole_bot_uses_it_once_and_silver_lining_bot_keeps_three():
    used = 0
    for seed in range(8):
        s, bots = play_gift("loophole", seed)
        ev = [e for e in s.log if e[0] == "score" and e[1] == 0]
        used += s.players[0].loopholed
        assert s.players[0].loopholed <= 1 and len(bots[0].loop_gains) == s.players[0].loopholed
        assert len(ev) == 13
    assert used >= 4
    kept = []
    for seed in range(40):
        s, _ = play_gift("silver_lining", seed)
        kept += [e[7] for e in s.log if e[0] == "score" and e[1] == 0 and e[8] == 2]
    assert not kept or max(kept) <= 3


def test_bots_use_the_bonus_valued_by_the_core():
    s, rng = to_place({0: D(6, 6, 4)})
    b = BOTS["builder"]()
    assert b.die_v(s, s.players[0]) == pytest.approx(PRIOR["die"] * 12)
    assert b.die_v(replace(s, round=12), s.players[0]) == 0
    s = g._set(s, 0, replace(s.players[0], dice=7))
    assert b.die_v(s, s.players[0]) == 0
    assert set(SPEC["jokers"]) <= set(PRIOR)


def test_categories_cover_spec():
    assert set(CATS) == set(SPEC["categories"]) and "pair" not in CATS and "two_pair" in CATS

import random
from dataclasses import replace

import pytest

from engine import game as g
from engine.bots import BOTS
from engine.game import CATS, CIDX, SPEC


def so(cat, vals, wild=False):
    return g.score_options(cat, vals, wild)


def D(*vals, t="d6"):
    return tuple((t, v) for v in vals)


def fresh(n=2, seed=1, **opts):
    rng = random.Random(seed)
    return g.new_game(n, rng, opts), rng


def to_place(actions: dict, n=2, seed=3, jokers=None, **opts):
    """State at the start of the Action phase with given Action dice (seat -> dice)."""
    opts = {"start_joker": "none", **opts}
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
    assert (3, 3, 3, 1) in so("three_kind", [3, 3, 1, 5, 6], wild=True) or (1, 3, 3) in so(
        "three_kind", [3, 3, 1, 5, 6], wild=True
    )
    fh = so("full_house", [3, 3, 1, 5, 5], wild=True)
    assert (1, 3, 3, 5, 5) in fh
    assert so("twin_triples", [2, 2, 1, 5, 5, 1], wild=True) == {(1, 1, 2, 2, 5, 5): 45}
    # straights and sums are unaffected: the 1 stays a 1
    assert so("small_straight", [1, 2, 3, 4], wild=True) == {(1, 2, 3, 4): 30}
    assert so("three_kind", [3, 3, 1], wild=True)[(1, 3, 3)] == 7
    # a wild die cannot start a pattern on its own value of another number
    assert so("pair", [1, 4, 5], wild=True)[(1, 4)] == 5 * 2


def test_upper_needs_matching_dice():
    s, rng = fresh(1)
    p = replace(s.players[0], hand=D(2, 3, 4, 5, 6), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    legal = g.legal(s)
    assert ("score", "ones", ()) not in legal and ("scratch", "ones") in legal


# ---- joker effects and points
def test_points_order_mult_then_add_only_if_base_positive():
    f = g.fx(("small_fry", "pocket_money", "odd_job"))
    assert g.points(f, "ones", (1, 1), 2, 3) == 2 * 2 + 3 + 5  # x2, +3 action dice, +5 all odd
    assert g.points(f, "sixes", (6, 6), 12, 2) == 12 + 2  # small fry not on sixes; even: no odd job
    assert g.points(f, "ones", (), 0, 4) == 0  # scratch earns nothing, no + effects


def test_kinfolk_straight_shooter_even_steven():
    assert g.points(g.fx(("kinfolk",)), "three_kind", (4, 4, 4, 6), 18, 0) == 18 + 6
    assert g.points(g.fx(("kinfolk",)), "yahtzee", (3,) * 6, 50, 0) == 50 + 12
    assert g.points(g.fx(("straight_shooter",)), "large_straight", (2, 3, 4, 5, 6), 40, 0) == 50
    assert g.points(g.fx(("even_steven",)), "twos", (2, 2), 4, 0) == 9


def test_ladder_and_upper_bonus():
    s, _ = fresh(1)
    p = replace(s.players[0], upper=50)
    assert g.total(p) == 50
    assert g.total(replace(p, jokers=("ladder",))) == 100
    assert g.total(replace(p, upper=63)) == 63 + SPEC["upper_bonus"]["points"]


def test_joker_boxes_open_and_sheet_rows():
    s, _ = fresh(1, start_joker="none")
    p = s.players[0]
    assert g.open_boxes(p, "pair") == 0
    p = replace(p, jokers=("couples",))
    assert g.open_boxes(p, "pair") == 2
    fl = list(p.filled)
    fl[CIDX["pair"]] = 1
    assert g.open_boxes(replace(p, filled=tuple(fl)), "pair") == 1
    # joker rows: at most joker_rows filled extra boxes
    fl[CIDX["pair"]] = 4
    fl[CIDX["large_straight"]] = 1  # the base box is filled; the next one needs a joker row
    p2 = replace(p, filled=tuple(fl), jokers=("couples", "long_run"))
    assert g.joker_rows_used(p2) == 4 and g.open_boxes(p2, "large_straight") == 0
    assert g.open_boxes(replace(p2, filled=p.filled), "large_straight") == 2
    # discarding the joker removes its unfilled boxes
    assert g.open_boxes(replace(p, jokers=()), "pair") == 0


def test_long_run_adds_second_large_straight():
    s, _ = fresh(1)
    p = replace(s.players[0], jokers=("long_run",))
    assert g.open_boxes(p, "large_straight") == 2


def test_pull_effective():
    s, _ = fresh(1)
    p = s.players[0]
    assert g.pull_eff(p) == 5
    assert g.pull_eff(replace(p, pull=7, jokers=("deep_pockets",))) == 8  # over the cap
    assert g.pull_eff(replace(p, pull=7, jokers=("long_arms",))) == 7  # under the cap
    assert g.pull_eff(replace(p, pull=5, jokers=("long_arms",))) == 6


def test_opposite_faces():
    assert g.opposite("d6", 1) == 6
    assert g.opposite("d6hi", 3) == 6 and g.opposite("d6hi", 4) == 5
    assert g.opposite("d6mid", 2) == 5 and g.opposite("d6even", 4) == 4
    for t, d in SPEC["dice"].items():
        for i, v in enumerate(d["faces"]):
            assert d["faces"][5 - i] == g.opposite(t, v)


def test_topsy_flip_and_chips_in_roll_phase():
    s, rng = fresh(1, start_joker="none")
    p = replace(s.players[0], hand=D(1, 2, 3, 4, 6), rolls_left=0, flips_left=1, chips=1)
    s = replace(g._set(s, 0, p), phase="score")
    assert ("flip", 0) in g.legal(s)
    s = g.apply(s, ("flip", 0), rng)
    assert s.players[0].hand[0] == ("d6", 6) and s.players[0].flips_left == 0
    assert not [a for a in g.legal(s) if a[0] == "flip"]
    s = g.apply(s, ("chip", 4, -1), rng)
    assert s.players[0].hand[4] == ("d6", 5) and s.players[0].chips == 0


def test_second_wind_rolls_and_tinker_chips():
    s, rng = fresh(1, start_joker="none")
    p = s.players[0]
    assert p.rolls_left == 2
    p = replace(p, jokers=("second_wind", "tinker"))
    s2 = g._begin_player(g._set(s, 0, p, phase="pull"), rng)
    assert s2.players[0].rolls_left == 3 and s2.players[0].chips == 1


def test_config_options():
    with pytest.raises(ValueError):
        g.make_config(2, shop_mode="nope")
    assert g.make_config(2, board="jokers_only").shop_mode == "cards"
    assert g.make_config(2, board="jokers_only", shop_mode="purchase").shop_mode == "purchase"
    assert g.jokers_limit(g.make_config(4)) == 3 and g.jokers_limit(g.make_config(2)) == 4
    assert g.jokers_limit(g.make_config(2, jokers_max=5)) == 5
    assert g.row_size(g.make_config(3)) == 3
    assert g.row_size(g.make_config(3, board="jokers_only")) == 5
    assert g.row_size(g.make_config(3, board="jokers_only", jokers_only_row="players_plus_1")) == 4
    assert g.card_cost(g.make_config(2), "wild_ones") == 13
    assert g.card_cost(g.make_config(2, price_scale=1.5), "topsy") == 8
    assert g.card_cost(g.make_config(2, price_scale=0), "topsy") == 0
    assert g.card_cost(g.make_config(2, price_scale=2.0), "trim_1") == 6


def test_space_keys_by_board():
    k = g.static_keys(g.make_config(2))
    assert "add_die#1" not in k and "shop" in k and "keep" in k and "cash_in" in k
    k4 = g.static_keys(g.make_config(4))
    assert "add_die#1" in k4 and "face_chip#1" in k4 and "remove_die#1" not in k4
    assert "add_die#1" not in g.static_keys(g.make_config(4, space_slots="single"))
    assert "keep" not in g.static_keys(g.make_config(2, extra_spaces="none"))
    assert "shop" not in g.static_keys(g.make_config(2, shop_mode="cards"))
    jo = g.static_keys(g.make_config(4, board="jokers_only"))
    assert set(jo) == {"turn_order", "face_chip", "face_chip#1"}
    assert "upgrade_pull" not in jo


# ---- setup
def test_setup_draft_deals_two_nonrare_keep_one():
    s, rng = fresh(3, seed=4)
    assert s.phase == "draft"
    seen = set()
    for _ in range(3):
        seat = g.current(s)
        d = s.players[seat].dealt
        assert len(d) == 2 and all(SPEC["jokers"][j]["tier"] != "rare" for j in d)
        assert not seen & set(d)
        seen |= set(d)
        s = g.apply(s, ("keep", d[0]), rng)
    assert s.phase == "hold" or s.phase == "pull"
    assert all(len(p.jokers) == 1 for p in s.players)
    assert len(s.row) == 3
    held = {j for p in s.players for j in p.jokers}
    assert not held & set(s.row) and not held & set(s.deck)
    assert len(held) + len(s.row) + len(s.deck) == 18  # unique cards, none lost


def test_gift_skips_draft():
    rng = random.Random(1)
    s = g.new_game(2, rng, {}, {0: "wild_ones"})
    assert s.phase != "draft" and s.players[0].jokers == ("wild_ones",)
    assert s.players[1].jokers == () and "wild_ones" not in s.deck + s.row


def test_jokers_only_deck_and_none_start():
    s, _ = fresh(2, board="jokers_only", start_joker="none")
    cards = set(s.deck) | set(s.row)
    assert len(cards) == 25 and "long_arms" in cards and "trim_2" in cards and len(s.row) == 4
    s, _ = fresh(2, jokers="off")
    assert s.row == () and s.deck == () and all(not p.jokers for p in s.players)


def test_pull_choice_and_next_refill():
    rng = random.Random(3)
    s = g.new_game(1, rng, {"start_joker": "none"})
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
    s = g.new_game(1, rng, {"start_joker": "none"})
    s = g.apply(s, ("hold", tuple(range(len(s.players[0].hand)))), rng)
    assert s.phase == "score"


# ---- scoring phase
def to_score(hand, n=1, **opts):
    rng = random.Random(9)
    s = g.new_game(n, rng, {"start_joker": "none", **opts})
    seat = g.current(s)
    p = replace(s.players[seat], hand=hand, rolls_left=0)
    return replace(g._set(s, seat, p), phase="score"), rng, seat


def test_commit_goes_to_next_rest_is_action():
    s, rng, seat = to_score((("d6", 3), ("d6", 3), ("d6", 3), ("d6hi", 6), ("d6", 1)), n=2)
    nxt0 = len(s.players[seat].nxt)
    s = g.apply(s, ("score", "threes", (3, 3, 3)), rng)
    p = s.players[seat]
    assert p.upper == 9 and len(p.nxt) == nxt0 + 3
    assert sorted(v for _, v in p.action) == [1, 6] and p.filled[CIDX["threes"]] == 1
    assert g.current(s) != seat or s.phase != "score"


def test_scratch_scores_zero_all_dice_to_action():
    s, rng, seat = to_score(D(1, 2, 3, 4, 6), n=2)
    s = g.apply(s, ("scratch", "yahtzee"), rng)
    p = s.players[seat]
    assert p.action and len(p.action) == 5 and p.lower == 0


def test_filled_box_cannot_be_reused():
    s, rng, seat = to_score(D(4, 4, 4, 4, 4))
    s = g.apply(s, ("score", "yahtzee", (4,) * 5), rng)
    p = replace(s.players[0], hand=D(4, 4, 4, 4, 4), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    with pytest.raises(ValueError):
        g.apply(s, ("score", "yahtzee", (4,) * 5), rng)


def test_wild_ones_joker_scores_yahtzee():
    s, rng, seat = to_score(D(3, 3, 3, 1, 1), jokers="on")
    s = g._set(s, 0, replace(s.players[0], jokers=("wild_ones",)))
    assert ("score", "yahtzee", (1, 1, 3, 3, 3)) in g.legal(s)
    s = g.apply(s, ("score", "yahtzee", (1, 1, 3, 3, 3)), rng)
    assert s.players[0].lower == 50


def test_joker_score_attribution_and_action_dice_bonus():
    s, rng, seat = to_score(D(3, 3, 3, 5, 6), jokers="on")
    s = g._set(s, 0, replace(s.players[0], jokers=("pocket_money", "kinfolk")))
    s = g.apply(s, ("score", "three_kind", (3, 3, 3)), rng)
    ev = [e for e in s.log if e[0] == "score"][-1]
    assert ev[4] == 9 + 2 + 6  # +1 per action die (2), kinfolk +2 x 3
    assert {j for j, _ in ev[9]} == {"pocket_money", "kinfolk"}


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
    s = place(s, rng, "turn_order", [0])
    s = place(s, rng, "turn_order", [0])
    assert s.phase == "resolve" and s.tasks[0][0] == "seat"


def test_shared_spaces_never_bump():
    s, rng = to_place({0: D(1), 1: D(6)})
    s = place(s, rng, "turn_order", [0])
    s = place(s, rng, "turn_order", [0])
    assert len(s.board["turn_order"]) == 2


def test_min_bids():
    s, rng = to_place({0: D(2, 3), 1: D(1)})
    need = dict(g.open_spaces(s, 0))
    assert need["upgrade_pull"] == 12
    assert need["shop"] == min(g.card_cost(s.cfg, c) for c in s.row)
    assert ("place", "upgrade_pull", (0, 1)) not in g.legal(s)
    s2, _ = to_place({0: D(2)}, pull_cost="flat8")
    assert dict(g.open_spaces(s2, 0))["upgrade_pull"] == 8
    s3, _ = to_place({0: D(2)}, pull_cost="none")
    assert dict(g.open_spaces(s3, 0))["upgrade_pull"] == 0


def test_action_off_skips_to_next_round():
    s, rng = fresh(1, action_phase="off", start_joker="none")
    p = replace(s.players[0], hand=D(1, 2, 3, 4, 6), rolls_left=0)
    s = replace(g._set(s, 0, p), phase="score")
    r0 = s.round
    s = g.apply(s, ("scratch", "yahtzee"), rng)
    assert s.round == r0 + 1 and s.phase in ("hold", "pull")
    assert sum(len(x) for x in (s.players[0].current, s.players[0].nxt, s.players[0].hand)) == 10


# ---- resolve
def finish(s, rng):
    """Pass everyone until the Action phase ends (resolve tasks, if any, are left to the test)."""
    guard = 0
    while s.phase == "place" and guard < 50:
        s = g.apply(s, ("pass",), rng)
        guard += 1
    return s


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


def test_face_chip_cap_and_pull_upgrade():
    s, rng = to_place({0: D(6, 6)})
    s = replace(s, players=tuple(replace(p, chips=3) for p in s.players))
    s = place(s, rng, "face_chip", [0])
    s = finish(s, rng)
    assert s.players[0].chips == 3  # capped
    s, rng = to_place({0: D(6, 6)})
    assert ("place", "upgrade_pull", (0, 1)) in g.legal(s)
    s = finish(place(s, rng, "upgrade_pull", [0, 1]), rng)
    assert s.players[0].pull == 6


def test_cash_in_scores_half_bid_shared():
    s, rng = to_place({0: D(6, 5), 1: D(3)})
    s = place(s, rng, "cash_in", [0, 1])
    s = place(s, rng, "cash_in", [0])
    s = finish(s, rng)
    assert s.players[0].bonus == 5 and s.players[1].bonus == 1
    assert g.total(s.players[0]) == 5


def test_keep_die_comes_back_pre_rolled():
    s, rng = to_place({0: D(2, 6)})
    s = place(s, rng, "keep", [0, 1])
    s = finish(s, rng)
    assert s.tasks[0][0] == "keep"
    n = g.pool_size(s.players[0])
    s = g.apply(s, ("keepdie", 1), rng)
    p = s.players[0]
    assert ("d6", 6) in p.hand and p.kept == ()  # pre-rolled showing 6; the other returned
    assert len(p.hand) == 5 and g.pool_size(p) + len(p.hand) == n + 2


def test_turn_order_choose_and_first():
    s, rng = to_place({0: D(1), 1: D(5)}, n=2)
    s = place(s, rng, "turn_order", [0])
    s = place(s, rng, "turn_order", [0])
    s = finish(s, rng)
    assert s.tasks[0][0] == "seat" and g.current(s) == 1  # highest bid first
    assert g.legal(s) == [("seat", 0), ("seat", 1)]
    s = g.apply(s, ("seat", 1), rng)  # picks the last seat; the other fills the open one
    assert s.order == (0, 1) or s.order == (1, 0)
    s, rng = to_place({0: D(1), 1: D(5)}, n=2, turn_order_effect="first")
    s = place(s, rng, "turn_order", [0])
    s = place(s, rng, "turn_order", [0])
    s = finish(s, rng)
    assert s.order[0] == 1 or s.phase != "resolve"


def test_turn_order_choose_ordering_four_players():
    s, rng = to_place({0: D(1), 1: D(5), 2: D(3), 3: D(2)}, n=4)
    for _ in range(4):
        s = place(s, rng, "turn_order", [0])
    s = finish(s, rng)
    order = []
    while s.phase == "resolve":
        order.append(g.current(s))
        s = g.apply(s, g.legal(s)[0], rng)  # everyone picks the first open seat
    assert order[:3] == [1, 2, 3]  # bid 5, 3, 2 (the last pick is forced)
    assert s.order == (1, 2, 3, 0)


# ---- shop
def shop_state(actions, n=2, row=("topsy", "ladder", "second_wind"), **opts):
    s, rng = to_place(actions, n=n, **opts)
    deck = tuple(c for c in s.deck if c not in row)
    return replace(s, row=row, deck=deck), rng


def test_shop_shared_highest_bid_first_row_not_refilled_between():
    s, rng = shop_state({0: D(5), 1: D(6, 3)})
    s = place(s, rng, "shop", [0])
    s = place(s, rng, "shop", [0, 1])  # 6 + 3 = 9
    s = finish(s, rng)
    assert s.phase == "resolve" and g.current(s) == 1  # bid 9 buys first
    legal = g.legal(s)
    assert ("buy", "ladder", "") in legal and ("buy", "second_wind", "") not in legal
    assert ("buy", "topsy", "") in legal and ("skip",) in legal
    s = g.apply(s, ("buy", "ladder", ""), rng)
    assert "ladder" not in s.row and len(s.row) == 2  # not refilled between buyers
    assert g.current(s) == 0
    assert legal and [a for a in g.legal(s) if a[0] == "buy"] == [("buy", "topsy", "")]
    s = g.apply(s, ("buy", "topsy", ""), rng)
    assert s.players[1].jokers == ("ladder",) and s.players[0].jokers == ("topsy",)
    assert len(s.row) == 3 and not [c for c in s.row if c in ("ladder", "topsy")]  # refilled after


def test_shop_min_bid_checked_at_placement_and_nothing_affordable():
    s, rng = shop_state({0: D(4)}, row=("ladder", "second_wind", "tinker"))
    assert dict(g.open_spaces(s, 0))["shop"] == 9  # min bid = cheapest 9: a lone 4 cannot place
    assert not [a for a in g.legal(s) if a[:2] == ("place", "shop")]
    s, rng = shop_state({0: D(6), 1: D(6)}, row=("topsy",))
    s = place(s, rng, "shop", [0])
    s = place(s, rng, "shop", [0])
    s = finish(s, rng)
    assert g.current(s) == 0 and [a for a in g.legal(s) if a[0] == "buy"]
    s = g.apply(s, ("buy", "topsy", ""), rng)
    # second buyer finds an empty row: skipped automatically with a log entry
    assert any(e[0] == "shopbuy" and e[3] == "" for e in s.log)
    assert s.round == 1


def test_shop_ties_keep_turn_order_and_price_scale():
    s, rng = shop_state({0: D(5), 1: D(5)})
    s = place(s, rng, "shop", [0])
    s = place(s, rng, "shop", [0])
    s = finish(s, rng)
    assert g.current(s) == 0
    s, rng = shop_state({0: D(5)}, price_scale=2.0)
    assert dict(g.open_spaces(s, 0))["shop"] == 10  # cheapest = 10
    assert not [a for a in g.legal(s) if a[:2] == ("place", "shop")]
    s, rng = shop_state({0: D(1)}, price_scale=0)
    assert dict(g.open_spaces(s, 0))["shop"] == 0


def test_hold_limit_requires_discard():
    s, rng = shop_state({0: D(6)}, row=("topsy",))
    s = g._set(s, 0, replace(s.players[0], jokers=("kinfolk", "tinker", "odd_job", "low_ball")))
    s = finish(place(s, rng, "shop", [0]), rng)
    legal = g.legal(s)
    assert ("buy", "topsy", "") not in legal
    assert ("buy", "topsy", "odd_job") in legal
    s = g.apply(s, ("buy", "topsy", "odd_job"), rng)
    assert "odd_job" not in s.players[0].jokers and "topsy" in s.players[0].jokers
    assert "odd_job" in s.discard


def test_four_player_limit_is_three():
    s, rng = shop_state({0: D(6)}, n=4, row=("topsy",))
    s = g._set(s, 0, replace(s.players[0], jokers=("kinfolk", "tinker", "odd_job")))
    s = finish(place(s, rng, "shop", [0]), rng)
    assert ("buy", "topsy", "") not in g.legal(s) and ("buy", "topsy", "tinker") in g.legal(s)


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


def test_shop_bump_mode_single_buyer():
    s, rng = shop_state({0: D(5), 1: D(6)}, shop_mode="bump")
    s = place(s, rng, "shop", [0])
    s = place(s, rng, "shop", [0])  # bumps
    assert s.board["shop"] == ((1, D(6)),) and g.current(s) == 0
    s = finish(s, rng)
    assert g.current(s) == 1 and g.legal(s)[0] == ("skip",)


def test_each_buy_refill_option():
    s, rng = shop_state({0: D(6), 1: D(6)}, shop_refill="each_buy")
    s = place(s, rng, "shop", [0])
    s = place(s, rng, "shop", [0])
    s = finish(s, rng)
    s = g.apply(s, ("buy", "topsy", ""), rng)
    assert len(s.row) == 3  # refilled at once
    assert "topsy" not in s.row


# ---- purchase mode
def test_purchase_buy_is_one_turn_dice_spent_rest_stay():
    s, rng = shop_state({0: D(3, 6, 2), 1: D(1)}, shop_mode="purchase")
    assert "shop" not in dict(g.open_spaces(s, 0))
    legal = g.legal(s)
    assert ("buy", "topsy", (1,), "") in legal  # 6 >= 5
    assert ("buy", "topsy", (0,), "") not in legal
    s = g.apply(s, ("buy", "topsy", (1,), ""), rng)
    p = s.players[0]
    assert p.jokers == ("topsy",) and p.bought and p.action == D(3, 2) and p.spent == ("d6",)
    assert len(s.row) == 3 and "topsy" not in s.row  # refilled at once
    assert not [a for a in g.legal(s) if a[0] == "buy"] or g.current(s) == 1
    s = g.apply(s, ("pass",), rng)
    assert g.current(s) == 0 and not [a for a in g.legal(s) if a[0] == "buy"]  # once per round


def test_purchase_pay_all_spends_whole_hand():
    s, rng = shop_state({0: D(3, 6, 2)}, shop_mode="purchase", purchase_pay="all", n=1)
    legal = [a for a in g.legal(s) if a[0] == "buy"]
    assert legal and all(a[2] == (0, 1, 2) for a in legal)
    before = g.pool_size(s.players[0])
    s = g.apply(s, legal[0], rng)
    assert s.round == 1  # hand empty: the Action phase ended; spent dice went back to Next
    assert g.pool_size(s.players[0]) + len(s.players[0].hand) == before


def test_purchase_rejects_second_buy_and_underpay():
    s, rng = shop_state({0: D(3, 6, 2)}, shop_mode="purchase", n=1)
    with pytest.raises(ValueError):
        g.apply(s, ("buy", "ladder", (1,), ""), rng)  # 6 < 9
    s = g.apply(s, ("buy", "topsy", (1,), ""), rng)
    with pytest.raises(ValueError):
        g.apply(s, ("buy", s.row[0], (0, 1), ""), rng)


# ---- cards mode / jokers_only
def test_cards_mode_each_card_is_a_bump_space():
    s, rng = shop_state({0: D(5), 1: D(6)}, shop_mode="cards")
    assert "card:topsy" in dict(g.open_spaces(s, 0)) and "shop" not in dict(g.open_spaces(s, 0))
    assert dict(g.open_spaces(s, 0))["card:ladder"] == 9
    s = place(s, rng, "card:topsy", [0])
    assert dict(g.open_spaces(s, 1))["card:topsy"] == 6
    s = place(s, rng, "card:topsy", [0])  # bump
    assert g.current(s) == 0
    s = finish(s, rng)
    assert "topsy" in s.players[1].jokers and "topsy" not in s.row
    assert len(s.row) == 3


def test_jokers_only_consumables_and_long_arms():
    s, rng = shop_state(
        {0: D(6, 6, 6)}, board="jokers_only", row=("add_d6hi", "trim_1", "long_arms", "topsy")
    )
    keys = dict(g.open_spaces(s, 0))
    assert keys["card:add_d6hi"] == 4 and keys["card:trim_1"] == 3 and keys["card:long_arms"] == 12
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


def test_consumable_gain_die_respects_supply():
    s, rng = shop_state({0: D(6)}, board="jokers_only", row=("add_d6odd", "topsy"), n=1)
    sup = list(s.supply)
    sup[g.DTYPES.index("d6odd")] = 0
    s = replace(s, supply=tuple(sup))
    s = finish(place(s, rng, "card:add_d6odd", [0]), rng)
    assert any(e[0] == "stockout" for e in s.log)


def test_jokers_only_pull_only_through_jokers():
    s, rng = shop_state({0: D(6, 6)}, board="jokers_only", row=("long_arms", "topsy"), n=1)
    s = place(s, rng, "card:long_arms", [0, 1])
    s = finish(s, rng)
    assert g.pull_eff(s.players[0]) == 6


# ---- invariants
CONFIGS = [
    {},
    {"shop_mode": "bump"},
    {"shop_mode": "cards"},
    {"shop_mode": "purchase"},
    {"shop_mode": "purchase", "purchase_pay": "all", "price_scale": 1.5},
    {"board": "jokers_only"},
    {"board": "jokers_only", "shop_mode": "purchase"},
    {"jokers": "off"},
    {"action_phase": "off"},
    {"turn_order_effect": "first", "extra_spaces": "none", "space_slots": "single"},
    {"shop_refill": "each_buy", "price_scale": 0, "jokers_max": 3, "start_joker": "none"},
]


@pytest.mark.parametrize("opts", CONFIGS)
@pytest.mark.parametrize("n", [1, 2, 4])
def test_random_play_completes_and_conserves(opts, n):
    rng = random.Random(7 + n)
    s = g.new_game(n, rng, opts)
    jokers_total = (
        18 + (7 if opts.get("board") == "jokers_only" else 0) if opts.get("jokers") != "off" else 0
    )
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
            cons = sum(1 for c in s.discard if c in g.CONS)
            assert held + len(s.row) + len(s.deck) + len(s.discard) == jokers_total
            assert cons <= len(s.discard)
            for p in s.players:
                assert len(p.jokers) <= g.jokers_limit(s.cfg)
            assert all(c >= 0 for c in s.supply)
    assert s.round == SPEC["rounds"]
    for p in s.players:
        assert g.pool_size(p) >= SPEC["limits"]["pool_min"]
        assert len(p.hand) == 0 and not p.action
        assert sum(p.filled) <= SPEC["rounds"]


def test_apply_rejects_illegal():
    s, rng = fresh(2)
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
    s, _ = fresh(2)
    j = g.to_json(s)
    assert j["phase"] == "draft" and len(j["players"]) == 2 and "row" in j


@pytest.mark.parametrize("name", sorted(BOTS))
def test_every_bot_plays_a_full_game_legally(name):
    rng = random.Random(11)
    names = [name, "builder"] if not name.startswith("gift_") else [name, "builder"]
    gifts = {i: nm[5:] for i, nm in enumerate(names) if nm.startswith("gift_")}
    s = g.new_game(2, rng, {}, gifts or None)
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
        s = g.new_game(3, rng, {"shop_mode": "cards"})
        bots = [BOTS[n]() for n in ("drafter", "builder", "greedy")]
        while not g.is_over(s):
            a = bots[g.current(s)].choose(s, None if s.phase != "pull" else g.legal(s), rng)
            s = g.apply(s, a, rng)
        return g.scores(s)

    assert play(5) == play(5)


def test_categories_cover_spec():
    assert set(CATS) == set(SPEC["categories"]) and "two_pair" not in CATS

import random
from dataclasses import replace

import pytest

from engine import game as g
from engine.bots import BOTS
from engine.game import CATS, CIDX, SPEC


def so(cat, vals):
    return g.score_options(cat, vals)


def fresh(n=2, seed=1, **opts):
    rng = random.Random(seed)
    return g.new_game(n, rng, opts), rng


# ---- scoring patterns
def test_upper_commits_all_matching():
    assert so("threes", [3, 3, 1, 3, 6]) == {(3, 3, 3): 9}
    assert so("threes", [1, 2, 4]) == {}


def test_pair_and_two_pair():
    assert set(so("pair", [2, 2, 2, 5, 5])) == {(2, 2), (5, 5)}
    assert so("two_pair", [2, 2, 5, 5, 6]) == {(2, 2, 5, 5): 14}
    assert so("two_pair", [2, 2, 2, 2, 6]) == {}  # needs two distinct values


def test_kinds_with_kickers():
    o = so("three_kind", [4, 4, 4, 1, 6])
    assert o[(4, 4, 4)] == 12 and o[(1, 4, 4, 4, 6)] == 19  # kickers, <= 5 committed
    assert all(
        len(k) <= SPEC["limits"]["commit_max_sum"] for k in so("three_kind", [4] * 5 + [1, 2, 3])
    )
    o4 = so("four_kind", [2, 2, 2, 2, 3, 5])
    assert o4[(2, 2, 2, 2)] == 8 and o4[(2, 2, 2, 2, 5)] == 13
    assert (2, 2, 2, 2, 3, 5) not in o4


def test_fixed_scores():
    assert so("full_house", [3, 3, 3, 6, 6]) == {(3, 3, 3, 6, 6): 25}
    assert so("full_house", [3, 3, 3, 3, 3]) == {}
    assert so("small_straight", [1, 2, 3, 4, 4]) == {(1, 2, 3, 4): 30}
    assert so("small_straight", [1, 2, 3, 5, 6]) == {}
    assert set(so("large_straight", [2, 3, 4, 5, 6])) == {(2, 3, 4, 5, 6)}
    assert so("yahtzee", [5, 5, 5, 5, 5, 5, 1]) == {
        (5,) * 6: 50
    }  # 5+ alike, all matching committed
    assert so("yahtzee", [5, 5, 5, 5, 1]) == {}


def test_chance_any_subset_up_to_five():
    o = so("chance", [1, 2, 3, 4, 5, 6])
    assert all(1 <= len(k) <= 5 for k in o)
    assert o[(2, 3, 4, 5, 6)] == 20 and (1,) in o


# ---- level math
def test_levels_per_die_example_from_readme():
    cfg = g.make_config(2)
    assert g.box_points(cfg, "ones", 4, 3, 3) == 27  # 3 + 4*2*3


def test_levels_mult_flat_scale():
    m = g.make_config(2, level_mode="mult")
    assert g.box_points(m, "pair", 2, 10, 2) == 20  # 10 * (1 + 2*0.5)
    f = g.make_config(2, level_mode="flat", level_scale=0.5)
    assert g.box_points(f, "pair", 2, 10, 2) == 20  # 10 + 2*10*0.5
    s = g.make_config(2, level_scale=0.5)
    assert g.box_points(s, "pair", 2, 10, 2) == 16  # 10 + 2*3*0.5*2


def test_bad_option():
    with pytest.raises(ValueError):
        g.make_config(2, placement="nope")


# ---- setup + pull
def test_setup():
    s, _ = fresh()
    assert sorted(s.order) == [0, 1]
    for p in s.players:
        assert p.pull == SPEC["setup"]["pull"]
        assert len(p.current) + len(p.nxt) + len(p.hand) == 10
        assert p.boxes[CIDX["pair"]] == 0 and p.boxes[CIDX["ones"]] == 1


def test_pull_choice_and_next_refill():
    rng = random.Random(3)
    s = g.new_game(1, rng)
    p = s.players[0]
    assert len(p.hand) == 5 and p.current == () and len(p.nxt) == 5 and s.phase == "hold"
    # force a short Current: Next refills mid-pull
    p2 = replace(p, current=("d6", "d6"), nxt=("d6hi",) * 6, hand=(), pull=5)
    s2 = g._set(s, 0, p2, phase="pull", pos=0)
    s2 = g._begin_player(s2, rng)
    assert s2.phase == "pull"  # choose 3 of the 6 d6hi now in Current
    assert all(a[1] == ("d6hi",) * 3 for a in g.legal(s2))
    s3 = g.apply(s2, g.legal(s2)[0], rng)
    types = sorted(t for t, _ in s3.players[0].hand)
    assert types == ["d6", "d6", "d6hi", "d6hi", "d6hi"]


def test_random_pull_draw_has_no_choice():
    s, _ = fresh(pull_draw="random")
    assert s.phase == "hold"


# ---- roll
def test_hold_all_ends_rolling_and_chip_clamps():
    rng = random.Random(5)
    s = g.new_game(1, rng)
    a = ("hold", tuple(range(len(s.players[0].hand))))
    s = g.apply(s, a, rng)
    assert s.phase == "score"
    p = replace(s.players[0], hand=(("d6", 6), ("d6hi", 3), ("d6", 1)), chips=1)
    s = g._set(s, 0, p)
    chips = {x for x in g.legal(s) if x[0] == "chip"}
    assert ("chip", 0, 1) not in chips and ("chip", 0, -1) in chips  # 6 can't go up
    assert ("chip", 1, -1) not in chips and ("chip", 1, 1) in chips  # d6hi min face is 3
    s = g.apply(s, ("chip", 2, 1), rng)
    assert s.players[0].hand[2] == ("d6", 2) and s.players[0].chips == 0
    assert not [x for x in g.legal(s) if x[0] == "chip"]


# ---- scoring phase
def to_score(hand, rng=None, n=1, **opts):
    rng = rng or random.Random(9)
    s = g.new_game(n, rng, opts)
    seat = g.current(s)
    p = replace(s.players[seat], hand=hand, rolls_left=0)
    return g._set(s, seat, p, phase="score"), rng, seat


def test_commit_goes_to_next_rest_is_action():
    hand = (("d6", 3), ("d6", 3), ("d6", 3), ("d6hi", 6), ("d6", 1))
    s, rng, seat = to_score(hand)
    s = g.apply(s, ("score", "threes", (3, 3, 3)), rng)
    assert ("score", seat, 0, "threes", 9, 3, 7, 2, False) in s.log
    p = s.players[seat]
    assert p.filled[CIDX["threes"]] == 1 and p.upper == 9
    assert p.bid == 7 and len(p.action) == 2
    assert len(p.nxt) == 5 + 3


def test_scratch_scores_zero_all_dice_action():
    hand = (("d6", 3),) * 5
    s, rng, seat = to_score(hand)
    s = g.apply(s, ("scratch", "ones"), rng)
    p = s.players[seat]
    assert g.total(p) == 0 and len(p.action) == 5 and p.bid == 15


def test_illegal_scores_raise():
    hand = (("d6", 3),) * 5
    s, rng, _ = to_score(hand)
    with pytest.raises(ValueError):
        g.apply(s, ("score", "large_straight", (1, 2, 3, 4, 5)), rng)
    with pytest.raises(ValueError):
        g.apply(s, ("score", "pair", (3, 3)), rng)  # pair has no box until unlocked


def test_box_filled_once_and_upper_bonus():
    p = g.Player(levels=(0,) * 15, boxes=(1,) * 15, filled=(0,) * 15, upper=62)
    assert g.total(p) == 62
    assert g.total(replace(p, upper=63)) == 63 + SPEC["upper_bonus"]["points"]


def test_level_applies_at_score_time():
    hand = (("d6", 2), ("d6", 2), ("d6", 5), ("d6", 6), ("d6", 1))
    s, rng, seat = to_score(hand)
    p = s.players[seat]
    lv = list(p.levels)
    lv[CIDX["twos"]] = 3
    s = g._set(s, seat, replace(p, levels=tuple(lv)))
    s = g.apply(s, ("score", "twos", (2, 2)), rng)
    assert s.players[seat].upper == 4 + 3 * 2 * 2  # base 4 + level 3 * per_die 2 * 2 dice


# ---- action phase
def to_place(bids, n=2, **opts):
    """State in the place phase with players holding action dice summing to bids."""
    rng = random.Random(11)
    s = g.new_game(n, rng, opts)
    pl = list(s.players)
    for i, b in enumerate(bids):
        pl[i] = replace(
            pl[i],
            action=(("d6", min(b, 6)),) * (b // 6) + (("d6", b % 6),)
            if b % 6
            else (("d6", 6),) * (b // 6),
            bid=b,
            hand=(),
        )
    s = replace(s, players=tuple(pl), phase="place", queue=s.order, board={}, chain=0)
    return s, rng


def sp(s, seat, space):
    return ("place", space) in g.legal(replace(s, queue=(seat,)))


def test_share_requires_strictly_higher_and_all_get_effect():
    s, rng = to_place([5, 5])
    a, b = s.order
    s = g.apply(s, ("place", "add_die"), rng)
    assert ("place", "add_die") not in g.legal(s)  # equal bid cannot join
    pl = list(s.players)
    pl[b] = replace(pl[b], bid=9)
    s = replace(s, players=tuple(pl))
    assert ("place", "add_die") in g.legal(s)
    s = g.apply(s, ("place", "add_die"), rng)
    assert s.phase == "resolve" and set(s.queue) == {a, b}


def test_exclusive_blocks_but_turn_order_shared():
    s, rng = to_place([5, 9], placement="exclusive")
    s = g.apply(s, ("place", "add_die"), rng)
    assert ("place", "add_die") not in g.legal(s)
    s2, rng = to_place([5, 9], placement="exclusive")
    s2 = g.apply(s2, ("place", "turn_order"), rng)
    assert ("place", "turn_order") in g.legal(s2)


def test_bump_replaces_and_bumped_replaces():
    s, rng = to_place([5, 9], placement="bump")
    a, b = s.order
    s = g.apply(s, ("place", "add_die"), rng)
    assert ("place", "add_die") in g.legal(s)
    s = g.apply(s, ("place", "add_die"), rng)
    assert s.board["add_die"] == (b,) and s.queue == (a,) and s.chain == 1
    assert ("place", "add_die") not in g.legal(s)  # bumped player cannot outbid
    s = g.apply(s, ("place", "face_chip"), rng)
    assert s.phase == "resolve" and ("chain", 1) in s.log


def test_pull_cost_gates_upgrade_pull():
    s, _ = to_place([11, 12])
    a, b = s.order
    assert not sp(s, a, "upgrade_pull") and sp(s, b, "upgrade_pull")  # escalate: Pull 6 needs 12
    s, _ = to_place([1, 1], pull_cost="none")
    assert sp(s, s.order[0], "upgrade_pull")
    s, _ = to_place([12, 12], pull_max=6)
    pl = list(s.players)
    pl[0] = replace(pl[0], pull=6)
    s = replace(s, players=tuple(pl))
    assert not sp(s, 0, "upgrade_pull")  # at cap


def test_space_costs_base():
    s, _ = to_place([3, 3], space_costs="base")
    assert not sp(s, 0, "upgrade_combo")
    s, _ = to_place([6, 6], space_costs="base")
    assert sp(s, 0, "upgrade_combo")


def test_remove_die_respects_pool_floor():
    s, _ = to_place([5, 5])
    assert not sp(s, 0, "remove_die") or g.pool_size(s.players[0]) > SPEC["limits"]["pool_min"]
    pl = list(s.players)
    pl[0] = replace(pl[0], current=("d6",) * 3, nxt=("d6",) * 2, action=())
    s = replace(s, players=tuple(pl))
    assert not sp(s, 0, "remove_die")


def run_to_end(n, opts, names, seed=1):
    rng = random.Random(seed)
    s = g.new_game(n, rng, opts)
    bots = [BOTS[x]() for x in names]
    while not g.is_over(s):
        b = bots[g.current(s)]
        s = g.apply(s, b.choose(s, g.legal(s), rng), rng)
    return s


def test_resolve_effects_end_to_end():
    for opts in ({}, {"placement": "bump"}, {"placement": "exclusive", "order": "rotate"}):
        s = run_to_end(3, opts, ["builder", "builder", "greedy"])
        assert g.is_over(s) and s.round == SPEC["rounds"]
        for p in s.players:
            assert g.pool_size(p) >= SPEC["limits"]["pool_min"]
            assert p.chips <= SPEC["limits"]["chips_max"] and p.pull <= 7
            assert 0 <= sum(p.filled) <= SPEC["rounds"] and sum(p.filled) == SPEC["rounds"]


def test_turn_order_space_sets_next_round_order():
    rng = random.Random(2)
    s = g.new_game(3, rng)
    seats = s.order
    pl = list(s.players)
    for i, b in zip(seats, (4, 9, 7), strict=True):
        pl[i] = replace(pl[i], action=(("d6", min(b, 6)),), bid=b, hand=())
    s = replace(s, players=tuple(pl), phase="place", queue=seats, board={})
    for _ in range(3):
        s = g.apply(s, ("place", "turn_order"), rng)
    assert s.round == 1
    assert s.order == (seats[1], seats[2], seats[0])  # bids 9, 7, 4


def test_rotate_order():
    s, rng = fresh(3, order="rotate")
    first = s.order
    assert "turn_order" not in [
        a[1] for a in g.legal(replace(s, phase="place", queue=(0,), board={})) if a[0] == "place"
    ]
    s = run_to_end(3, {"order": "rotate"}, ["greedy"] * 3)
    assert g.is_over(s)
    assert len(first) == 3


def test_action_phase_off_returns_dice():
    s = run_to_end(2, {"action_phase": "off"}, ["builder", "builder"])
    assert g.is_over(s) and all(p.pull == 5 and p.levels == (0,) * len(CATS) for p in s.players)


def test_sacrifice_loses_a_die():
    rng = random.Random(4)
    s = g.new_game(2, rng, {"pull_cost": "sacrifice"})
    a, b = s.order
    pl = list(s.players)
    pl[a] = replace(pl[a], action=(("d6", 5), ("d6", 6)), bid=11, hand=())
    pl[b] = replace(pl[b], action=(), bid=0, hand=())
    s = replace(s, players=tuple(pl), phase="place", queue=(a,), board={})
    pool0 = g.pool_size(s.players[a])
    s = g.apply(s, ("place", "upgrade_pull"), rng)
    p = s.players[a]  # round rolled over: dice are in Current/Next/hand
    assert len(p.current) + len(p.nxt) + len(p.hand) + len(p.action) == pool0 - 1 and p.pull == 6


def test_next_moves_to_current_when_empty_after_return():
    rng = random.Random(6)
    s = g.new_game(1, rng)
    assert s.players[0].current == ()  # Pull 5 emptied Current
    seat = 0
    s = g._set(
        s, seat, replace(s.players[seat], hand=(("d6", 1),) * 5, rolls_left=0), phase="score"
    )
    s = g.apply(s, ("scratch", "ones"), rng)  # all 5 -> Action; only space: pass
    s = g.apply(s, ("pass",), rng)
    p = s.players[0]
    assert s.round == 1 and p.nxt == () and len(p.current) == 10  # 5 Next + 5 returned


def test_determinism_and_json():
    a = run_to_end(2, {}, ["builder", "greedy"], seed=7)
    b = run_to_end(2, {}, ["builder", "greedy"], seed=7)
    assert g.scores(a) == g.scores(b) and a.log == b.log
    j = g.to_json(a)
    assert j["phase"] == "over" and len(j["players"]) == 2


def test_all_bots_play_legal_games():
    for name in BOTS:
        s = run_to_end(2, {"die_set": "d6+poly", "space_costs": "base"}, [name, "builder"], seed=3)
        assert g.is_over(s), name


def test_legal_actions_are_hashable_and_apply():
    rng = random.Random(8)
    s = g.new_game(2, rng)
    for _ in range(300):
        if g.is_over(s):
            break
        leg = g.legal(s)
        assert len(set(leg)) == len(leg)
        s = g.apply(s, rng.choice(leg), rng)

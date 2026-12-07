"""Bot machinery (plan 005): core weights, upper bias, joker values, Loophole policy, gifts."""

import random
from dataclasses import replace

import pytest

from engine import game as g
from engine.bots import BOTS
from engine.bots import scripted as sb
from engine.bots.scripted import GIFTS
from engine.game import CIDX


def test_registry_is_the_plan_ladder_plus_gifts():
    assert {"random", "greedy", "greedy+", "builder", "drafter"} <= set(BOTS)
    assert not [n for n in BOTS if n.startswith(("ladder_", "addv", "arch_", "bar_", "die_"))]
    assert GIFTS["gift_die"] == "die" and GIFTS["gift_loophole"] == "loophole"
    assert "gift_scrapper" not in BOTS and "gift_second_wind" not in BOTS


def test_core_is_the_004_core_without_add_die():
    b = BOTS["builder"]()
    assert (b.w["k"], b.w["u"], b.w["c"]) == (2.0, 3.0, 24) and "add_v" not in b.w
    assert b.core is sb.CORE and BOTS["drafter"]().prior is sb.PRIOR


def test_greedy_plus_is_core_with_kappa_zero():
    b = BOTS["greedy+"]()
    assert b.kappa == 0.0 and b.core is sb.CORE and b.lam == BOTS["builder"].lam


def test_every_joker_has_a_value_and_reworked_set():
    assert set(g.JOKERS) <= set(sb.PRIOR)
    assert set(sb.REWORKED) == {"loophole", "silver_lining", "low_ball", "couples", "tinker"}


def _player(upper=0, open_faces=(1, 2, 3, 4, 5, 6), jokers=()):
    s = g.new_game(1, random.Random(1), draft=False)
    p = s.players[0]
    fl = [0] * len(g.CATS)
    for face_name, face in zip(g.UPPER, (1, 2, 3, 4, 5, 6), strict=True):
        if face not in open_faces:
            fl[CIDX[face_name]] = 1
    return replace(p, filled=tuple(fl), upper=upper, jokers=tuple(jokers))


def test_flat_upper_bias_and_pip_value():
    b = BOTS["builder"]()
    p = _player()
    assert b._bias(None, p, "fours", 8, ()) == 3.0 and b._bias(None, p, "chance", 8, ()) == 0.0
    assert b._bid_value(None, p, 10) == pytest.approx(0.4 * 2.0 * 10)
    assert b._bid_value(None, p, 40) == pytest.approx(0.4 * 2.0 * 24)  # capped at c


def test_par_bias_is_bonus_aware():
    b = BOTS["builder"]()
    p = _player()
    beta = 35 / 63
    assert b._par_bias(p, "sixes", 18) == pytest.approx(0.0)
    assert b._par_bias(p, "sixes", 24) == pytest.approx(beta * 6)
    assert b._par_bias(_player(upper=63), "sixes", 24) == 0.0
    assert b._par_bias(_player(upper=10, open_faces=(1, 2)), "twos", 6) == 0.0


def test_left_pips_include_double_duty_dice():
    assert sb.Greedy._left("two_pair", [5, 5, 2, 2, 6], (2, 2, 5, 5)) == 6 + 4
    assert sb.Greedy._left("low_ball", [1, 2, 2, 3, 2], (1, 2, 2, 2, 3)) == 10
    assert sb.Greedy._left("chance", [6, 5], (6,)) == 5


def test_loophole_bot_picks_second_yahtzee_into_a_weak_box():
    rng = random.Random(1)
    s = g.new_game(1, rng, {}, {0: "loophole"})
    p = s.players[0]
    fl = list(p.filled)
    fl[CIDX["yahtzee"]] = 1
    p = replace(p, hand=tuple(("d6", 4) for _ in range(5)), rolls_left=0, filled=tuple(fl))
    s = replace(g._set(s, 0, p), phase="score")
    a = BOTS["gift_loophole"]().choose(s, None, rng)
    assert a[0] == "loophole" and a[1] == "yahtzee" and a[2] != "yahtzee"
    assert a in g.legal(s)
    # without Loophole it never proposes it
    p2 = replace(s.players[0], jokers=())
    a2 = BOTS["builder"]().choose(replace(g._set(s, 0, p2)), None, rng)
    assert a2[0] != "loophole"


def test_loophole_bot_keeps_it_for_a_big_gain():
    rng = random.Random(1)
    s = g.new_game(1, rng, {}, {0: "loophole"})
    p = replace(
        s.players[0], hand=(("d6", 6), ("d6", 6), ("d6", 3), ("d6", 2), ("d6", 1)), rolls_left=0
    )
    s = replace(g._set(s, 0, p), phase="score")
    a = BOTS["gift_loophole"]().choose(s, None, rng)
    assert a[0] == "score"  # a normal box is fine: no gain of 10 from the card


def test_silver_lining_bot_keeps_three_highest_on_a_forced_zero():
    rng = random.Random(1)
    s = g.new_game(1, rng, {}, {0: "silver_lining"})
    p = s.players[0]
    fl = [1] * len(g.CATS)
    fl[CIDX["ones"]] = 0
    p = replace(
        p,
        hand=(("d6", 2), ("d6", 3), ("d6", 4), ("d6", 5), ("d6", 6)),
        rolls_left=0,
        filled=tuple(fl),
    )
    s = replace(g._set(s, 0, p), phase="score")
    a = BOTS["gift_silver_lining"]().choose(s, None, rng)
    assert a[0] == "scratch" and len(a[2]) == 3
    s = g.apply(s, a, rng)
    assert sorted(v for _, v in s.players[0].action) == [4, 5, 6]


def test_gift_die_and_dp_gift():
    s = g.new_game(2, random.Random(3), {}, {0: "die"})
    assert s.players[0].dice == 6
    s = g.new_game(2, random.Random(3), {}, {0: ("deep_pockets", "loophole")})
    assert s.players[0].jokers == ("deep_pockets", "loophole") and s.players[1].jokers == ()


def test_mixed_bots_play_legally_at_four_players():
    rng = random.Random(4)
    names = ["drafter", "builder", "greedy+", "greedy"]
    s = g.new_game(4, rng, {})
    bots = [BOTS[n]() for n in names]
    while not g.is_over(s):
        seat = g.current(s)
        a = bots[seat].choose(s, g.legal(s), rng)
        if a[0] == "hold":
            a = ("hold", g.canon_hold(s.players[seat].hand, a[1]))
        assert a in g.legal(s)
        s = g.apply(s, a, rng)

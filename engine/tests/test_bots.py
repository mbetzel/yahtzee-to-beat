"""Plan 004 bot calibration machinery: weights, upper mode, frozen 003 bots, gifts."""

import random
from dataclasses import replace

import pytest

from engine import game as g
from engine.bots import BOTS
from engine.bots import scripted as sb
from engine.bots.scripted import GIFTS, ladder_name
from engine.game import CIDX


def test_ladder_has_32_rungs_and_control():
    rungs = [n for n in BOTS if n.startswith("ladder_")]
    assert len(rungs) == 32
    assert ladder_name(1.0, 0.0, 16) == "ladder_k1_u0_c16"
    assert "ladder_k1.6_upar_c24" in BOTS and "ladder_k1.3_u1.5_c16" in BOTS
    b = BOTS["ladder_k1.6_u3_c24"]()
    assert (b.w["k"], b.w["u"], b.w["c"]) == (1.6, 3.0, 24)
    assert b.w["add_v"] == sb.CORE["add_v"]


def test_addv_bots_override_only_add_v():
    for v in (0, 3, 6):
        b = BOTS[f"addv{v}"]()
        assert b.w["add_v"] == v and b.w["k"] == sb.CORE["k"]


def test_frozen_003_bots_keep_their_own_weights_and_values():
    d3 = BOTS["drafter003"]()
    assert (d3.w["k"], d3.w["u"], d3.w["c"], d3.w["add_v"]) == (1.0, 0.0, 16, 9.0)
    assert d3.prior is sb.PRIOR003 and BOTS["drafter"]().prior is sb.PRIOR
    old = dict(sb.CORE)
    try:  # the harness overwrites CORE / PRIOR in place: frozen bots must not move
        sb.CORE.update(k=2.0, u="par", c=24)
        sb.PRIOR["scrapper"] = 99.0
        assert BOTS["drafter"]().w["k"] == 2.0 and BOTS["drafter003"]().w["k"] == 1.0
        assert BOTS["drafter003"]().prior["scrapper"] == 2.0
    finally:
        sb.CORE.update(old)
        sb.PRIOR["scrapper"] = sb.PRIOR003["scrapper"]


def test_new_archetypes_have_no_scoring_deltas_but_003_references_do():
    for nm in ("arch_small", "arch_kinds", "arch_straights", "arch_upper"):
        b = BOTS[nm]()
        assert b.kappa_mult == 1.0 and b.upper_bias == 0.0 and b.core is sb.CORE
    assert BOTS["arch_small003"]().kappa_mult == 1.6
    assert BOTS["arch_upper003"]().upper_bias == 3.0 and BOTS["arch_upper003"]().core is sb.CORE003


def test_greedy_plus_is_new_core_with_kappa_zero():
    b = BOTS["greedy+"]()
    assert b.kappa == 0.0 and b.core is sb.CORE and b.lam == BOTS["builder"].lam


def _state_with_upper(upper=0, open_faces=(1, 2, 3, 4, 5, 6), jokers=()):
    s = g.new_game(1, random.Random(1), draft=False)
    p = s.players[0]
    fl = [0] * len(g.CATS)
    for face_name, face in zip(g.UPPER, (1, 2, 3, 4, 5, 6), strict=True):
        if face not in open_faces:
            fl[CIDX[face_name]] = 1
    return replace(p, filled=tuple(fl), upper=upper, jokers=tuple(jokers))


def test_par_bias_is_bonus_aware():
    b = BOTS["ladder_k1_upar_c16"]()
    p = _state_with_upper()
    beta = 35 / 63
    # par = 3 x face: three sixes are exactly par, four is above
    assert b._par_bias(p, "sixes", 18) == pytest.approx(0.0)
    assert b._par_bias(p, "sixes", 24) == pytest.approx(beta * 6)
    assert b._par_bias(p, "ones", 0) == pytest.approx(beta * -3)  # scratching below par
    # bonus met: no bias
    assert b._par_bias(_state_with_upper(upper=63), "sixes", 24) == 0.0
    # unreachable: 5 x face of the open boxes cannot reach 63
    assert b._par_bias(_state_with_upper(upper=10, open_faces=(1, 2)), "twos", 6) == 0.0
    # reachable only just: 10 + 5 x (1 + 2 + 3 + 4 + 5 + 6) = 115 >= 63
    assert b._par_bias(_state_with_upper(upper=10), "twos", 8) != 0.0
    # Ladder (threshold 50, 50 points): beta 1.0, par = 50 x face / 21
    pl_ = _state_with_upper(jokers=("ladder",))
    assert b._par_bias(pl_, "sixes", 6 * 50 / 21 * 1.0 + 3) == pytest.approx(3.0)
    # only upper boxes are biased
    assert b._bias(None, p, "chance", 20, ()) == 0.0


def test_numeric_u_is_a_flat_upper_bias_and_k_scales_pip_value():
    b = BOTS["ladder_k1.6_u3_c24"]()
    p = _state_with_upper()
    assert b._bias(None, p, "fours", 8, ()) == 3.0 and b._bias(None, p, "chance", 8, ()) == 0.0
    assert b._bid_value(None, p, 10) == pytest.approx(0.4 * 1.6 * 10)
    assert b._bid_value(None, p, 40) == pytest.approx(0.4 * 1.6 * 24)  # capped at c
    assert BOTS["drafter003"]()._bid_value(None, p, 40) == pytest.approx(0.4 * 16)


def test_gift_scrapper_dp_gives_both_jokers():
    assert GIFTS["gift_scrapper_dp"] == ("scrapper", "deep_pockets")
    s = g.new_game(2, random.Random(3), {}, {0: GIFTS["gift_scrapper_dp"]})
    assert s.players[0].jokers == ("deep_pockets", "scrapper") and s.players[1].jokers == ()
    assert "scrapper" not in s.deck + s.row and "deep_pockets" not in s.deck + s.row


def test_mixed_core_and_frozen_bots_play_legally():
    rng = random.Random(4)
    names = ["ladder_k2_upar_c24", "drafter003", "arch_small", "arch_upper003"]
    s = g.new_game(4, rng, {"shop_row_4p": 4})
    bots = [BOTS[n]() for n in names]
    while not g.is_over(s):
        seat = g.current(s)
        a = bots[seat].choose(s, g.legal(s), rng)
        if a[0] == "hold":
            a = ("hold", g.canon_hold(s.players[seat].hand, a[1]))
        assert a in g.legal(s)
        s = g.apply(s, a, rng)

import pytest

from sim.__main__ import parse


def test_parse_bots():
    assert parse(["--bots", "random,random"]).bots == ["random", "random"]


def test_unknown_bot():
    with pytest.raises(SystemExit):
        parse(["--bots", "nope"])


def test_run_chunk_collects_metrics():
    from sim.runner import run_chunk

    cid, agg, rows = run_chunk(("t", 2, ["drafter", "greedy"], {}, 0, 4, 1))
    assert cid == "t" and agg.games == 4 and len(rows) == 4
    assert agg.n("score|drafter") == 4
    assert abs(agg.mean("win|drafter") + agg.mean("win|greedy") - 1.0) < 1e-9
    assert agg.cnt["place|drafter"] > 0 and agg.hist["h:dps|drafter"]


def test_run_chunk_gift_probes_and_metrics():
    from sim.runner import run_chunk

    _, agg, _ = run_chunk(("t", 2, ["gift_loophole", "builder"], {}, 0, 6, 1))
    assert agg.n("score|gift_loophole") == 6 and agg.cnt["holdgame|gift_loophole|loophole"] == 6
    assert agg.cnt["loop|gift_loophole"] <= 6 and agg.n("dice13|builder") == 6
    o = {"silver_lining_x": 5}
    _, agg, _ = run_chunk(("t", 2, ["gift_silver_lining", "builder"], o, 0, 4, 1))
    assert agg.n("slbonus|gift_silver_lining") == 4
    _, agg, _ = run_chunk(("t", 2, ["gift_tinker", "builder"], {"tinker": "nolimit"}, 0, 4, 1))
    assert agg.n("chipsgain|gift_tinker") == 4 and agg.mean("chips2|gift_tinker") == 0
    _, agg, _ = run_chunk(("t", 4, ["drafter"] * 4, {}, 0, 2, 1))
    assert agg.cnt["pick|drafter|card"] > 0 and agg.cnt["ms"] >= 0 and agg.n("dice13|drafter") == 8


def test_plan_005_configs_valid():
    from engine.game import make_config
    from sim import plan as pl

    g, r = pl.gifts(1.0), pl.rest(1.0)
    assert len(g) == 10 and sum(c["games"] for c in g) == 30_000
    assert sum(c["games"] for c in r) == 24_000 and len(r) == 13
    assert sum(c["games"] for c in g + r) == 54_000
    seen: set = set()
    for c in g + r:
        assert c["id"] not in seen
        seen.add(c["id"])
        make_config(c["n"], **c["opts"])
        assert len(c["bots"]) == c["n"]


def test_calibrate_clips_reworked_values():
    from sim import orchestrate as orc
    from sim.runner import Agg

    a = Agg()
    for v in (50.0, 70.0):
        a.o("score|gift_loophole", 100.0 + v)
        a.o("score|builder", 100.0)
    res = {"gift/loophole/2p": ({}, a)}
    assert orc.calibrate(res) == {"loophole": 60.0}

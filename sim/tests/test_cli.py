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


def test_run_chunk_gift_and_cards():
    from sim.runner import run_chunk

    _, agg, _ = run_chunk(("t", 2, ["gift_topsy", "builder"], {}, 0, 2, 1))
    assert agg.n("score|gift_topsy") == 2
    _, agg, _ = run_chunk(("t", 2, ["gift_pull", "scratcher_gift"], {}, 0, 2, 1))
    assert agg.n("score|gift_pull") == 2 and agg.n("score|scratcher_gift") == 2
    _, agg, _ = run_chunk(("t", 4, ["drafter"] * 4, {}, 0, 2, 1))
    assert agg.cnt["pick|drafter|card"] > 0 and agg.cnt["ms"] >= 0
    assert (
        agg.cnt["seatpicks|drafter"] > 0
        and agg.n("intentwin|drafter|none")
        + sum(agg.n(f"intentwin|drafter|{t}") for t in ("small", "kinds", "straights", "upper"))
        == 8
    )


def test_plan_003_configs_valid():
    from engine.game import make_config
    from sim.plan import plan_003, rescale

    cfgs = plan_003(0.01)
    assert len({c["id"] for c in cfgs}) == len(cfgs)
    for c in cfgs:
        make_config(c["n"], **c["opts"])
        assert len(c["bots"]) == c["n"]
    full = plan_003(1.0)
    assert len(full) == 145 and sum(c["games"] for c in full) == 340_000
    assert {c["stage"] for c in full} == {0, 1}
    st1 = [c for c in full if c["stage"] == 1]
    sc = {c["id"]: c["games"] for c in rescale(st1, 0.6)}
    assert sc["abl/spaces/bar_cash_in/2p"] == 4000 and sc["pull/rush/flat14/2p"] == 3000
    assert sc["core/drafter/2p"] == 3000 and sc["abl/spaces/bar_cash_in/4p"] == 2000


def test_calibrate_clips_and_scales():
    from sim.report import calibrate
    from sim.runner import Agg

    a = Agg()
    for _ in range(4):
        a.o("score|gift_topsy", 340.0)
        a.o("score|builder", 330.0)
        a.o("score|gift_big_family", 500.0)
        a.o("score|gift_pull", 330.0 + 13 * 6.0)
    cal = calibrate({"gift/topsy/2p": ({}, a), "gift/pull/2p": ({}, a)})
    assert cal["topsy"] == 10.0 and cal["pull"] == 6.0

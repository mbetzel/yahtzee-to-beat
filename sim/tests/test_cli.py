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


def test_plan_004_configs_valid():
    from engine.game import make_config
    from sim import plan as pl

    top = pl.RUNGS[:4]
    steps = {
        "0a": (pl.step_0a(1.0), 32, 96_000),
        "0b": (pl.step_0b(top, 1.0), 8, 28_000),
        "0c": (pl.step_0c(1.0), 6, 15_000),
        "0de": (pl.step_0de(1.0), 28, 64_000),
        "1": (pl.stage_1(1.0), 78, 188_000),
        "c16": (pl.contingency(1.0), 4, 10_000),
    }
    seen: set = set()
    for name, (cfgs, n_cfg, n_games) in steps.items():
        assert len(cfgs) == n_cfg and sum(c["games"] for c in cfgs) == n_games, name
        for c in cfgs:
            assert c["id"] not in seen
            seen.add(c["id"])
            make_config(c["n"], **c["opts"])
            assert len(c["bots"]) == c["n"]
    assert {c["stage"] for c in steps["0a"][0]} == {0}
    assert {c["stage"] for c in steps["1"][0]} == {1}
    sc = {c["id"]: c["games"] for c in pl.rescale(pl.stage_1(1.0), 0.6)}
    assert sc["abl/spaces/bar_cash_in/2p"] == 4000 and sc["pull/rush/14/2p"] == 3000
    assert sc["core/drafter/2p"] == 3000 and sc["abl/spaces/bar_cash_in/4p"] == 2000


def test_stage0_selection_rules():
    from sim import orchestrate as orc
    from sim import plan as pl
    from sim.runner import Agg

    top = [(1.6, 3.0, 24), (1.0, 3.0, 16), (1.3, 0.0, 16), (2.0, 0.0, 16)]
    res: dict = {}

    def put(cid, bot, w):
        a = Agg()
        for i in range(100):
            a.o(f"win|{bot}", 1.0 if i < w else 0.0)
        res[cid] = ({}, a)

    for rg, w2, w4 in zip(top, (62, 61, 60, 59), (30, 28, 24, 31), strict=True):
        nm = pl.rung_name(rg)
        put(f"conf/{nm}/2p", nm, w2)
        put(f"conf/{nm}/4p", nm, w4)
    pick, _ = orc.choose_confirmed(res, top)
    assert pick == (1.0, 3.0, 16)  # within 1.5pp of the best, fewer non-003 weights (1 vs 2)
    assert pl.n_changed((1.0, 0.0, 16)) == 0 and pl.n_changed((1.6, 3.0, 24)) == 3
    for v, w2 in zip(pl.ADDVS, (50, 53, 51), strict=True):
        put(f"addv/{v}/2p", f"addv{v}", w2)
        put(f"addv/{v}/4p", f"addv{v}", 25)
    assert orc.choose_add_v(res)[0] == 3.0
    for v, w2 in zip(pl.ADDVS, (50, 51, 49), strict=True):
        put(f"addv/{v}/2p", f"addv{v}", w2)
    assert orc.choose_add_v(res)[0] == 9.0  # best < 51.5%: stay at 9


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

import pytest

from sim.__main__ import parse


def test_parse_bots():
    assert parse(["--bots", "random,random"]).bots == ["random", "random"]


def test_unknown_bot():
    with pytest.raises(SystemExit):
        parse(["--bots", "nope"])


def test_run_chunk_collects_metrics():
    from sim.runner import run_chunk

    cid, agg, rows = run_chunk(("t", 2, ["builder", "greedy"], {}, 0, 4, 1))
    assert cid == "t" and agg.games == 4 and len(rows) == 4
    assert agg.n("score|builder") == 4
    assert abs(agg.mean("win|builder") + agg.mean("win|greedy") - 1.0) < 1e-9


def test_plan_001_configs_valid():
    from engine.game import make_config
    from sim.plan import plan_001

    cfgs = plan_001(0.01)
    assert len({c["id"] for c in cfgs}) == len(cfgs)
    for c in cfgs:
        make_config(c["n"], **c["opts"])

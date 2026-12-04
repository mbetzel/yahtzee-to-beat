import pytest

from sim.__main__ import parse


def test_parse_bots():
    assert parse(["--bots", "random,random"]).bots == ["random", "random"]


def test_unknown_bot():
    with pytest.raises(SystemExit):
        parse(["--bots", "nope"])

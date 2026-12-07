import random
import re

from engine import RULES_VERSION, SPEC
from engine.bots import BOTS


def test_spec_loads():
    assert re.fullmatch(r"\d+\.\d+\.\d+", RULES_VERSION)
    assert SPEC["players"]["min"] <= SPEC["players"]["max"]


def test_random_bot_picks_legal():
    bot = BOTS["random"]()
    assert bot.choose(None, ["a", "b"], random.Random(1)) in {"a", "b"}


def test_registry_has_plan_bots():
    need = {"random", "greedy", "greedy+", "builder", "drafter", "gift_die"}
    need |= {f"gift_{j}" for j in SPEC["jokers"]}
    assert need <= set(BOTS)
    assert not {"rush_pull", "scratcher", "drafter003"} & set(BOTS)

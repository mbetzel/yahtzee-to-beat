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
    need = {
        "random",
        "greedy",
        "builder",
        "rush_pull",
        "scratcher",
        "weak_pair",
        "weak_upper",
        "weak_chance",
    }
    need |= {f"space_{s}" for s in SPEC["spaces"]} | {f"die_{d}" for d in SPEC["dice"]}
    assert need <= set(BOTS)

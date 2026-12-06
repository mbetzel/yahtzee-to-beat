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
    need = {"random", "greedy", "greedy+", "builder", "drafter", "rush_pull", "scratcher"}
    need |= {f"arch_{a}" for a in ("small", "kinds", "straights", "upper")}
    need |= {f"bar_{s}" for s in SPEC["spaces"]} | {"bar_card"}
    need |= {f"die_{d}" for d in SPEC["dice"] if d != "d6"}
    need |= {f"gift_{j}" for j in SPEC["jokers"]} | {"gift_pull", "scratcher_gift"}
    assert need <= set(BOTS)

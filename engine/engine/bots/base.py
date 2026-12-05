import random
from typing import Any, Protocol


class Bot(Protocol):
    name: str

    def choose(self, state: Any, legal: list[Any], rng: random.Random) -> Any:
        """Return one element of `legal`. Deterministic given rng; no I/O."""
        ...


class RandomBot:
    name = "random"
    pass_p = 0.2

    def choose(self, state: Any, legal: list[Any], rng: random.Random) -> Any:
        if getattr(state, "phase", None) == "place" and rng.random() < self.pass_p:
            return ("pass",)
        return rng.choice(legal)

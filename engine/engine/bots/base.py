import random
from typing import Any, Protocol


class Bot(Protocol):
    name: str

    def choose(self, state: Any, legal: list[Any], rng: random.Random) -> Any:
        """Return one element of `legal`. Deterministic given rng; no I/O."""
        ...


class RandomBot:
    name = "random"

    def choose(self, state: Any, legal: list[Any], rng: random.Random) -> Any:
        return rng.choice(legal)

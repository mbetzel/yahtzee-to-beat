"""Bot registry. Bots are shared by sim/ and server/."""

from engine.bots.base import Bot, RandomBot

BOTS: dict[str, type[Bot]] = {"random": RandomBot}

__all__ = ["BOTS", "Bot", "RandomBot"]

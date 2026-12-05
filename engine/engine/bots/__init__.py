"""Bot registry. Bots are shared by sim/ and server/."""

from engine.bots.base import Bot, RandomBot
from engine.bots.scripted import BUILDERS

BOTS: dict[str, type] = {"random": RandomBot, **BUILDERS}

__all__ = ["BOTS", "Bot", "RandomBot"]

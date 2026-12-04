"""Monte Carlo runner: `uv run python -m sim -n 10000 --bots random,random --seed 1`."""

import argparse

from engine import RULES_VERSION
from engine.bots import BOTS


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="sim")
    p.add_argument("-n", "--games", type=int, default=1000)
    p.add_argument("--bots", default="random,random", help="comma list, one per seat")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", default="sim/out", help="raw output dir (git-ignored)")
    a = p.parse_args(argv)
    a.bots = a.bots.split(",")
    unknown = set(a.bots) - BOTS.keys()
    if unknown:
        p.error(f"unknown bots: {sorted(unknown)}; have {sorted(BOTS)}")
    return a


def main(argv: list[str] | None = None) -> None:
    a = parse(argv)
    print(f"rules v{RULES_VERSION}: no game implemented yet ({a.games} games, bots={a.bots})")


if __name__ == "__main__":
    main()

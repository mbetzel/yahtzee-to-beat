"""Loads spec/game.yaml — the single source of rules data."""

from pathlib import Path

import yaml

SPEC_PATH = Path(__file__).resolve().parents[2] / "spec" / "game.yaml"
SPEC: dict = yaml.safe_load(SPEC_PATH.read_text())
RULES_VERSION: str = SPEC["version"]

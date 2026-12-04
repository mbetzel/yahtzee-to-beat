"""Assemble dist/tts/<name>.json from template.json + lua/ + spec. `uv run python tts/build.py`."""

import json
import sys
from pathlib import Path

from engine import RULES_VERSION, SPEC

ROOT = Path(__file__).resolve().parents[1]
TTS = ROOT / "tts"
IMG_URL = "https://raw.githubusercontent.com/mbetzel/yahtzee-to-beat/main/dist/img/"


def build() -> dict:
    save = json.loads((TTS / "template.json").read_text())
    lua = (TTS / "lua" / "global.lua").read_text()
    save["LuaScript"] = f'RULES_VERSION = "{RULES_VERSION}"\n{lua}'
    save["Rules"] = (ROOT / "README.md").read_text()
    save["SaveName"] = f"{SPEC['name']} v{RULES_VERSION}"
    return save


def main(out: Path = ROOT / "dist" / "tts" / "yahtzee-to-beat.json") -> None:
    out.write_text(json.dumps(build(), indent=1))
    print(out)


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))

"""Repo consistency. `uv run python tools/check.py [--release]`. Exit 1 on errors.

Always: README / CHANGELOG / spec versions agree and are semver; plan files well-formed.
--release: also every target in spec/targets.yaml implements the current rules version.
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SEMVER = r"\d+\.\d+\.\d+"
STATUSES = {"propose", "approved", "sim", "sim-review", "iterated", "validated",
            "art", "build", "built", "released"}


def _first(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.M)
    return m.group(1) if m else None


def check(root: Path = ROOT, release: bool = False) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    readme = _first(rf"^Rules v({SEMVER})", (root / "README.md").read_text())
    changelog = _first(rf"^## \[?({SEMVER})", (root / "CHANGELOG.md").read_text())
    spec = str(yaml.safe_load((root / "spec/game.yaml").read_text()).get("version"))
    if not readme:
        errs.append("README.md: missing 'Rules vX.Y.Z' header line")
    if not re.fullmatch(SEMVER, spec):
        errs.append(f"spec/game.yaml: version '{spec}' not semver")
    if readme and readme != spec:
        errs.append(f"README v{readme} != spec v{spec}")
    if changelog != spec:
        (errs if release else warns).append(f"CHANGELOG top {changelog} != spec {spec}")

    for t, v in yaml.safe_load((root / "spec/targets.yaml").read_text()).items():
        if str(v) != spec:
            (errs if release else warns).append(f"target {t} implements {v}, rules are {spec}")

    for p in sorted((root / "plans").glob("*.md")):
        if p.name == "_template.md":
            continue
        if not re.fullmatch(r"\d{3}-[a-z0-9-]+\.md", p.name):
            errs.append(f"plans/{p.name}: name must be NNN-slug.md")
        status = _first(r"^Status: ([\w-]+)", p.read_text())
        if status not in STATUSES:
            errs.append(f"plans/{p.name}: bad/missing Status ({status})")
    return errs, warns


if __name__ == "__main__":
    errs, warns = check(release="--release" in sys.argv)
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("ERROR:", e)
    print("ok" if not errs else f"{len(errs)} error(s)")
    sys.exit(1 if errs else 0)

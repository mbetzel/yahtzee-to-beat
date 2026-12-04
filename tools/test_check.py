import shutil
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_s = spec_from_file_location("check", Path(__file__).with_name("check.py"))
check = module_from_spec(_s)
_s.loader.exec_module(check)


def test_repo_consistent():
    errs, _ = check.check()
    assert errs == []


def test_detects_drift(tmp_path):
    for f in ["README.md", "CHANGELOG.md", "spec", "plans"]:
        src = check.ROOT / f
        (shutil.copytree if src.is_dir() else shutil.copy)(src, tmp_path / f)
    (tmp_path / "spec/game.yaml").write_text("version: 9.9.9\n")
    errs, _ = check.check(tmp_path, release=True)
    assert any("README" in e for e in errs)
    assert any("target" in e for e in errs)

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_s = spec_from_file_location("tts_build", Path(__file__).with_name("build.py"))
tts_build = module_from_spec(_s)
_s.loader.exec_module(tts_build)


def _guids(objs):
    for o in objs:
        yield o.get("GUID")
        yield from _guids(o.get("ContainedObjects", []))


def test_build_valid(tmp_path):
    save = tts_build.build()
    json.dumps(save)
    guids = [g for g in _guids(save["ObjectStates"]) if g]
    assert len(guids) == len(set(guids))
    assert "RULES_VERSION" in save["LuaScript"]

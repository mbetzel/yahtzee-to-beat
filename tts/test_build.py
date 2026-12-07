import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

_s = spec_from_file_location("tts_build", Path(__file__).with_name("build.py"))
tts_build = module_from_spec(_s)
_s.loader.exec_module(tts_build)

ROOT = Path(__file__).resolve().parents[1]
SPEC = tts_build.SPEC


def _walk(objs):
    for o in objs:
        yield o
        yield from _walk(o.get("ContainedObjects", []))


def _images(save):
    for o in _walk(save["ObjectStates"]):
        ci = o.get("CustomImage")
        if ci and ci.get("ImageURL"):
            yield ci["ImageURL"]
        for d in (o.get("CustomDeck") or {}).values():
            yield d["FaceURL"]
            yield d["BackURL"]


def test_build_valid(tmp_path):
    out = tmp_path / "x.json"
    tts_build.main(out)
    save = json.loads(out.read_text())
    assert "RULES_VERSION" in save["LuaScript"]
    assert save["SaveName"].endswith(SPEC["version"])


def test_guids_unique():
    save = tts_build.build()
    guids = [o["GUID"] for o in _walk(save["ObjectStates"])]
    assert len(guids) == len(set(guids))


def test_images_exist():
    save = tts_build.build()
    urls = set(_images(save))
    assert urls
    for u in urls:
        assert u.startswith(tts_build.IMG_URL), u
        assert (ROOT / "dist" / "img" / u[len(tts_build.IMG_URL) :]).is_file(), u


def test_components_match_spec():
    save = tts_build.build()
    objs = save["ObjectStates"]
    comp = SPEC["components"]
    by = {}
    for o in objs:
        by.setdefault(o["Name"], []).append(o)
    assert len(by["Die_6"]) == comp["d6_per_player"] * 4
    assert len(by["Bag"][0]["ContainedObjects"]) == comp["supply"]["chips"]
    assert sum(1 for o in objs if o.get("Nickname", "").startswith("Seat ")) == comp["seat_tiles"]
    decks = {o["Nickname"]: o for o in by["Deck"]}
    assert len(decks["Joker deck"]["ContainedObjects"]) == comp["jokers"] == len(SPEC["jokers"])
    la = [d for n, d in decks.items() if n.startswith("Long Arms")][0]
    assert len(la["ContainedObjects"]) == SPEC["jokers_only"]["consumables"]["long_arms"]["copies"]
    ids = [c["CardID"] for d in decks.values() for c in d["ContainedObjects"]]
    assert len(ids) == len(set(ids)) and all(100 <= i < 124 for i in ids)


def test_lua_syntax_and_score_helper():
    lupa = pytest.importorskip("lupa")
    save = tts_build.build()
    rt = lupa.LuaRuntime()
    rt.execute("function _chk(s) local f, e = load(s) if not f then error(e) end end")
    rt.eval("_chk")(save["LuaScript"])
    # smoke: run ui_score against stubbed TTS API
    rt.execute((Path(__file__).with_name("smoke.lua.txt")).read_text().split("-- RUN")[0])
    rt.execute(save["LuaScript"])
    rt.execute((Path(__file__).with_name("smoke.lua.txt")).read_text().split("-- RUN")[1])
    text = "\n".join(str(m) for m in rt.eval("printed").values())
    assert "Full House: 25" in text
    assert "Two Pair [joker box]: 48" not in text  # max 24
    assert "Two Pair [joker box]: 24" in text
    assert "Twin Triples" not in text

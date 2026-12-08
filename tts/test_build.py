import json
import math
import re
import struct
import xml.etree.ElementTree as ET
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path

import pytest

_s = spec_from_file_location("tts_build", Path(__file__).with_name("build.py"))
tts_build = module_from_spec(_s)
_s.loader.exec_module(tts_build)

ROOT = Path(__file__).resolve().parents[1]
SPEC = tts_build.SPEC
SMOKE = Path(__file__).with_name("smoke.lua.txt").read_text()
SEAT_COLORS = ("Red", "Blue", "Green", "Yellow")

# Measured in TTS (not taken from build.py): felt of Table_RPG is about x +-28, z +-18.3
# (asserted with a margin); footprints of a card and the bag.
FELT_X, FELT_Z = 27.5, 17.5
CARD, BAG = (2.2, 3.1), (2.8, 2.4)


def _walk(objs):
    for o in objs:
        yield o
        yield from _walk(o.get("ContainedObjects", []))


def _images(save):
    for o in _walk(save["ObjectStates"]):
        ci = o.get("CustomImage")
        if ci and ci.get("ImageURL"):
            yield ci["ImageURL"]
        cm = o.get("CustomMesh")
        if cm:
            yield cm["MeshURL"]
            yield cm["DiffuseURL"]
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
        assert u.startswith(tts_build.RAW_URL), u
        assert (ROOT / "dist" / u[len(tts_build.RAW_URL) :]).is_file(), u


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


def _png_size(obj):
    name = obj["CustomImage"]["ImageURL"].rsplit("/", 1)[1]
    return struct.unpack(">II", (ROOT / "dist" / "img" / name).read_bytes()[16:24])


def _obj_size(o):
    pts = [
        [float(c) for c in ln.split()[1:]]
        for ln in (ROOT / "dist" / "tts" / tts_build.SHEET_MESH).read_text().splitlines()
        if ln.startswith("v ")
    ]
    return [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]


def _size(o):
    """Unrotated (width, depth). A stretched tile is 2 * aspect * scaleX by 2 * scaleZ."""
    t = o["Transform"]
    if o["Name"] == "Custom_Tile":
        iw, ih = _png_size(o)
        return 2 * iw / ih * t["scaleX"], 2 * t["scaleZ"]
    if o["Name"] == "ScriptingTrigger":
        return t["scaleX"], t["scaleZ"]
    if o["Name"] == "Custom_Model":
        sx, _, sz = _obj_size(o)
        return sx * t["scaleX"], sz * t["scaleZ"]
    return {"Deck": CARD, "Bag": BAG}[o["Name"]]


def _rect(o):
    t = o["Transform"]
    w, d = _size(o)
    if round(t["rotY"]) % 180 == 90:
        w, d = d, w
    return t["posX"] - w / 2, t["posX"] + w / 2, t["posZ"] - d / 2, t["posZ"] + d / 2


def _named():
    return {o.get("Nickname") or o["Name"]: o for o in tts_build.build()["ObjectStates"]}


def test_layout_on_felt_without_overlap():
    # dice sit on boards (checked below); hand zones are beyond the rim on purpose
    skip = ("Die_6", "HandTrigger")
    objs = [o for o in tts_build.build()["ObjectStates"] if o["Name"] not in skip]
    rects = {o["Nickname"]: _rect(o) for o in objs}
    assert len(rects) == len(objs)
    for name, (x0, x1, z0, z1) in rects.items():
        assert -FELT_X <= x0 and x1 <= FELT_X and -FELT_Z <= z0 and z1 <= FELT_Z, name
    homes = [{"Joker deck", "Zone deck"}, {"Long Arms x2 (Jokers-only variant)", "Zone longarms"}]
    for (a, ra), (b, rb) in combinations(rects.items(), 2):
        if {a, b} not in homes:
            apart = ra[1] <= rb[0] or rb[1] <= ra[0] or ra[3] <= rb[2] or rb[3] <= ra[2]
            assert apart, f"{a} overlaps {b}"


def test_sheet_texture_not_mirrored():
    """TTS negates x on OBJ import (seen in game: u = 0 at -x came out mirrored). So the image's
    top-left (u 0, v 1) must sit at the OBJ vertex with +x and far (+z), which TTS shows at the
    far-left corner seen from Red."""
    lines = (ROOT / "dist" / "tts" / tts_build.SHEET_MESH).read_text().splitlines()
    verts = [[float(c) for c in ln.split()[1:]] for ln in lines if ln.startswith("v ")]
    uvs = [[float(c) for c in ln.split()[1:]] for ln in lines if ln.startswith("vt ")]
    top = {}
    for ln in lines:
        if ln.startswith("f "):
            for ref in ln.split()[1:]:
                vi, ti, ni = (int(i) - 1 for i in ref.split("/"))
                if ni == 0:  # the top face (normal +y)
                    top[tuple(verts[vi])] = uvs[ti]
    assert len(top) == 4
    for (x, _, z), (u, v) in top.items():
        assert (u, v) == (1.0 if x < 0 else 0.0, 1.0 if z > 0 else 0.0), (x, z)


def test_tiles_not_distorted_and_sheet_locked():
    objs = _named()
    for o in _walk(objs.values()):
        if o["Name"] == "Custom_Tile":
            assert o["Transform"]["scaleX"] == o["Transform"]["scaleZ"], o["Nickname"]
    widths = {"Action board": 16.0, "Player board Red": 11.0}
    for name, w in widths.items():
        assert _size(objs[name])[0] == pytest.approx(w, abs=0.01), name
    sheet = objs["Score sheet (4 columns; draw on it with the pen / drawing tool)"]
    assert _size(sheet)[0] == pytest.approx(11.15, abs=0.01)
    # pen strokes are stored in the object's local space: any scale other than 1 thickens them
    assert sheet["Name"] == "Custom_Model"
    assert [sheet["Transform"][k] for k in ("scaleX", "scaleY", "scaleZ")] == [1, 1, 1]
    assert (ROOT / "dist" / "tts" / tts_build.SHEET_MESH).read_text() == tts_build.sheet_obj(
        tts_build.SHEET[2], tts_build.SHEET[2] * tts_build.SHEET[1] / tts_build.SHEET[0]
    ), "run make tts: dist/tts/score-sheet.obj is stale"
    assert sheet["Locked"]  # the pen only draws on locked objects


def _image_px(board, die):
    """Board-art pixel under a die. In TTS the image is turned 180 deg at rotY 0."""
    t, d = board["Transform"], die["Transform"]
    a = math.radians(t["rotY"])
    dx, dz = d["posX"] - t["posX"], d["posZ"] - t["posZ"]
    lx, lz = dx * math.cos(a) - dz * math.sin(a), dx * math.sin(a) + dz * math.cos(a)
    (w, depth), (iw, ih) = _size(board), _png_size(board)
    return (0.5 - lx / w) * iw, (0.5 + lz / depth) * ih


def test_art_faces_owner_and_dice_sit_in_slots():
    objs = _named()
    # image top is at -z at rotY 0, so in the world it points along (-sin rotY, -cos rotY)
    for name in ["Action board", *(f"Player board {c}" for c in SEAT_COLORS)]:
        t = objs[name]["Transform"]
        a = math.radians(t["rotY"])
        up = -math.sin(a), -math.cos(a)
        if name == "Action board":
            assert up[1] == pytest.approx(1)  # upright for Red
        else:  # top of the art points from the owner to the table centre
            assert up[0] * -t["posX"] + up[1] * -t["posZ"] > 1, name
    n = SPEC["setup"]["dice"]
    for color in SEAT_COLORS:
        for i in range(SPEC["components"]["d6_per_player"]):
            px = _image_px(objs[f"Player board {color}"], objs[f"{color} d6 #{i + 1}"])
            want = (142 + 140 * i, 271) if i < n else (142 + 154 * (i - n), 543)
            assert px == pytest.approx(want, abs=3), (color, i + 1)


def test_lua_return_dice_matches_saved_layout():
    lupa = pytest.importorskip("lupa")
    save = tts_build.build()
    by_guid = {o["GUID"]: o for o in save["ObjectStates"]}
    placed = {}
    rt = lupa.LuaRuntime()
    rt.execute(SMOKE.split("-- RUN")[0])
    rt.execute(save["LuaScript"])

    def get(guid):
        t = by_guid[guid]["Transform"]
        pos = {"x": t["posX"], "y": t["posY"], "z": t["posZ"]}
        return rt.table_from(
            {
                "getPosition": lambda: rt.table_from(pos),
                "getRotation": lambda: rt.table_from({"y": t["rotY"]}),
                "setPositionSmooth": lambda p, *_: placed.__setitem__(guid, (p["x"], p["z"])),
            }
        )

    rt.globals().getObjectFromGUID = get
    rt.execute("for _, s in ipairs(LAYOUT.seats) do ui_return_dice_for(s) end")
    assert len(placed) == SPEC["components"]["d6_per_player"] * 4
    for g, xz in placed.items():
        t = by_guid[g]["Transform"]
        assert xz == pytest.approx((t["posX"], t["posZ"]), abs=0.01), by_guid[g]["Nickname"]


# ---------- Global menu (XmlUI) ----------
ALL_COLORS = {
    "White", "Brown", "Red", "Orange", "Yellow", "Green", "Teal", "Blue", "Purple", "Pink",
    "Grey", "Black",
}  # fmt: skip


def _ui():
    root = ET.fromstring("<root>" + tts_build.build()["XmlUI"] + "</root>")
    defaults = {e.tag: e.attrib for e in root.find("Defaults")}
    return {p.get("id"): p for p in root.findall("Panel")}, defaults


def _attr(e, key, defaults):
    return e.get(key, defaults.get(e.tag, {}).get(key))


def _text_px(e, defaults):
    # rough width of a label: 0.6 em per character (bold sans); compared with the space it has
    return len((e.text or "").strip()) * 0.6 * float(_attr(e, "fontSize", defaults))


def test_menu_panels_per_player_and_off_toolbars():
    panels, _ = _ui()
    assert set(panels) == {f"menu_{c}" for c in (*SEAT_COLORS, "Other")}
    seen = [c for p in panels.values() for c in p.get("visibility").split("|")]
    assert sorted(seen) == sorted(ALL_COLORS)  # every colour sees exactly one menu
    for p in panels.values():
        assert p.get("allowDragging") == "true"
        assert p.get("returnToOriginalPositionWhenReleased") == "false"
        # not under the TTS toolbars (upper left), chat (lower left) or player list (upper right)
        assert p.get("rectAlignment") in ("MiddleRight", "MiddleLeft")
    assert "top left" not in tts_build.build()["Note"].lower()


def test_menu_content_fits_panel():
    panels, defaults = _ui()
    w, h, h_min = tts_build.MENU_W, tts_build.MENU_H, tts_build.MENU_H_MIN
    for p in panels.values():
        assert int(p.get("width")) == w and int(p.get("height")) == h
        pad = [int(v) for v in p.get("padding").split()]  # left right top bottom
        inner_w, inner_h = w - pad[0] - pad[1], h - pad[2] - pad[3]
        outer = p.find("VerticalLayout")
        head, body = list(outer)
        gap = int(outer.get("spacing"))
        head_h = int(head.get("preferredHeight"))
        body_h = int(body.get("preferredHeight"))
        assert head_h + gap + body_h <= inner_h, "menu taller than its panel"
        assert h_min >= head_h + pad[2] + pad[3], "collapsed height cuts off the header"
        rows = [int(_attr(e, "preferredHeight", defaults)) for e in body]
        assert sum(rows) + int(body.get("spacing")) * (len(rows) - 1) <= body_h
        for e in body:  # every label fits its row (buttons lose ~10 px to their padding)
            assert _text_px(e, defaults) <= inner_w - (10 if e.tag == "Button" else 0), e.text
        text, toggle = list(head)
        room = inner_w - int(toggle.get("preferredWidth")) - int(head.get("spacing"))
        assert len("Round 13/13 jokers-only") * 0.6 * 13 <= room  # longest text, see Lua test
        assert _text_px(toggle, defaults) <= int(toggle.get("preferredWidth")) - 10


def test_every_menu_click_has_a_lua_function():
    panels, _ = _ui()
    lua = tts_build.build()["LuaScript"]
    handlers = {e.get("onClick") for p in panels.values() for e in p.iter() if e.get("onClick")}
    assert len(handlers) >= 12
    for name in handlers:
        assert re.search(rf"^function {name}\(", lua, re.M), name


def test_lua_menu_toggle_and_round_text():
    lupa = pytest.importorskip("lupa")
    save = tts_build.build()
    rt = lupa.LuaRuntime()
    rt.execute(SMOKE.split("-- RUN")[0])
    rt.execute(save["LuaScript"])
    rt.execute(
        """
        calls = {}
        local function rec(...) calls[#calls + 1] = table.concat({...}, "|") end
        UI = {setValue = rec, setAttribute = function(i, k, v) rec(i, k, tostring(v)) end}
        Wait = {time = function(f) f() end}
        local saved = {round = 13, started = true, variant = "jokers_only", owned = {}}
        JSON = {decode = function() return saved end}
        onLoad("x")
        ui_toggle_menu({color = "Red"})
        ui_toggle_menu({color = "Grey"})
        ui_toggle_menu({color = "Red"})
        """
    )
    calls = [str(c) for c in rt.eval("calls").values()]
    ids = [c.split("|")[0] for c in calls if c.startswith("roundText_")]
    assert sorted(ids) == sorted(f"roundText_{i}" for i in (*SEAT_COLORS, "Other"))
    assert "roundText_Red|Round 13/13 jokers-only" in calls
    h, h_min = tts_build.MENU_H, tts_build.MENU_H_MIN
    assert calls[-6:] == [
        "menuBody_Red|active|false",
        f"menu_Red|height|{h_min}",
        "menuBody_Other|active|false",  # a spectator colour has its own panel
        f"menu_Other|height|{h_min}",
        "menuBody_Red|active|true",
        f"menu_Red|height|{h}",
    ]


def test_lua_syntax_and_score_helper():
    lupa = pytest.importorskip("lupa")
    save = tts_build.build()
    rt = lupa.LuaRuntime()
    rt.execute("function _chk(s) local f, e = load(s) if not f then error(e) end end")
    rt.eval("_chk")(save["LuaScript"])
    # smoke: run ui_score against stubbed TTS API
    rt.execute(SMOKE.split("-- RUN")[0])
    rt.execute(save["LuaScript"])
    rt.execute(SMOKE.split("-- RUN")[1])
    text = "\n".join(str(m) for m in rt.eval("printed").values())
    assert "Full House: 25" in text
    assert "Two Pair [joker box]: 48" not in text  # max 24
    assert "Two Pair [joker box]: 24" in text
    assert "Twin Triples" not in text

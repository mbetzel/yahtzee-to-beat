"""Assemble dist/tts/<name>.json from template.json + lua/ + spec. `uv run python tts/build.py`.

Layout units are TTS world units. Measured in TTS: a Custom_Tile with Stretch renders
width = TILE_UNIT * image aspect * scaleX and depth = TILE_UNIT * scaleZ (so scale uniformly),
and its image reads upright from the -z side (Red) at rotY = ART_YAW.
Seat "yaw" below is the direction that player faces (Red = 0).
"""

import hashlib
import json
import math
import re
import sys
from pathlib import Path

from engine import RULES_VERSION, SPEC

ROOT = Path(__file__).resolve().parents[1]
TTS = ROOT / "tts"
IMG_URL = "https://raw.githubusercontent.com/mbetzel/yahtzee-to-beat/main/dist/img/"
TILE_UNIT = 2.0
RAW_URL = "https://raw.githubusercontent.com/mbetzel/yahtzee-to-beat/main/dist/"
SHEET_MESH = "score-sheet.obj"  # hosted in dist/tts/; must be on main before TTS can load it
SHEET_THICK = 0.1
ART_YAW = 180
# Global menu: a draggable, collapsible panel on the right edge (clear of the chat, the player
# list and the left toolbars of stable and beta). One copy per seat colour plus one for the
# other colours, so Hide/Show only affects the player who pressed it.
MENU_W, MENU_H, MENU_H_MIN = 280, 430, 40
OTHER_COLORS = "White|Brown|Orange|Teal|Purple|Pink|Grey|Black"

# image px sizes (dist/img) -> world size in units (width, depth)
ACTION = (1969, 1378, 16.0)
PBOARD = (1465, 914, 11.0)
SHEET = (1122, 1509, 11.15)  # as big as the free felt east of the action board allows
SHOP_PITCH = 2.7
SHOP_Z = ACTION[2] * ACTION[1] / ACTION[0] / 2 + 1.8
DECK_POS = {"x": -11.0, "z": SHOP_Z}
DISCARD_POS = {"x": -14.5, "z": SHOP_Z}
LONGARMS_POS = {"x": -18.0, "z": SHOP_Z}
JOKER_AREA_W = 10.0  # beside each board, to its owner's right: room for 4 cards in a row
JOKER_AREA_GAP = 0.4

# seat colour, board centre (x, z), yaw, hand zone centre (x, z; beyond the rim)
# the felt of Table_RPG is about x +-28, z +-18.3: keep boards inside it
SEATS = [
    ("Red", (0.0, -13.8), 0, (0.0, -25.0)),
    ("Blue", (-23.5, 0.0), 90, (-31.0, 0.0)),
    ("Green", (0.0, 13.8), 180, (0.0, 25.0)),
    ("Yellow", (23.5, 0.0), 270, (31.0, 0.0)),
]
RGB = {
    "Red": (0.86, 0.15, 0.15),
    "Blue": (0.2, 0.4, 0.9),
    "Green": (0.2, 0.7, 0.3),
    "Yellow": (0.95, 0.85, 0.2),
}
PB_SLOT_Y = 271 / 914


def guid(name: str) -> str:
    return hashlib.md5(name.encode()).hexdigest()[:6]


def tf(x=0.0, y=1.0, z=0.0, rot=(0, 0, 0), scale=(1, 1, 1)) -> dict:
    return {
        "posX": x,
        "posY": y,
        "posZ": z,
        "rotX": rot[0],
        "rotY": rot[1],
        "rotZ": rot[2],
        "scaleX": scale[0],
        "scaleY": scale[1],
        "scaleZ": scale[2],
    }


def tile(name, image, x, z, yaw, h, kind=0, thick=0.2, y=1.0, locked=True, nick=None) -> dict:
    """Flat tile `h` units deep (width follows the image aspect), upright for a viewer at `yaw`."""
    s = h / TILE_UNIT
    return {
        "GUID": guid(name),
        "Name": "Custom_Tile",
        "Nickname": nick or name,
        "Locked": locked,
        "Transform": tf(x, y, z, (0, (yaw + ART_YAW) % 360, 0), (s, 1, s)),
        "CustomImage": {
            "ImageURL": IMG_URL + image,
            "ImageSecondaryURL": "",
            "ImageScalar": 1.0,
            "WidthScale": 0.0,
            "CustomTile": {"Type": kind, "Thickness": thick, "Stackable": False, "Stretch": True},
        },
    }


def zone(name, x, z, sx, sz, y=2.5) -> dict:
    return {
        "GUID": guid(name),
        "Name": "ScriptingTrigger",
        "Nickname": name,
        "Locked": True,
        "Transform": tf(x, y, z, (0, 0, 0), (sx, 4, sz)),
    }


def menu_ids() -> dict[str, str]:
    """Menu panel id suffix -> players who see it."""
    return {**{s[0]: s[0] for s in SEATS}, "Other": OTHER_COLORS}


def xml_ui() -> str:
    head, tmpl = (TTS / "lua" / "ui.xml").read_text().split("<!-- TEMPLATE")
    tmpl = tmpl.split("-->", 1)[1].strip()
    sizes = {"@W@": str(MENU_W), "@H@": str(MENU_H)}
    panels = []
    for ident, vis in menu_ids().items():
        p = tmpl.replace("@ID@", ident).replace("@VIS@", vis)
        for k, v in sizes.items():
            p = p.replace(k, v)
        panels.append(p)
    return head + "\n".join(panels) + "\n"


def sheet_obj(w: float, d: float, t: float = SHEET_THICK) -> str:
    """Flat box w x t x d centred on the origin, scale 1. Why not a Custom_Tile: TTS stores a pen
    stroke in the local space of the object it starts on, so a tile scaled by s draws s times
    too thick. Top face carries the art, upright for a viewer at -z (v: up = +z). TTS negates x
    when it imports an OBJ, so u runs right to left in the file (u = 1 at -x) to read left to
    right in the game. Emitted with both windings so either handedness shows it."""
    x, y, z = w / 2, t / 2, d / 2
    v = [
        (-x, y, -z),
        (x, y, -z),
        (x, y, z),
        (-x, y, z),
        (-x, -y, -z),
        (x, -y, -z),
        (x, -y, z),
        (-x, -y, z),
    ]
    out = ["# score sheet, generated by tts/build.py"]
    out += [f"v {a:.4f} {b:.4f} {c:.4f}" for a, b, c in v]
    out += [
        "vt 1 0",
        "vt 0 0",
        "vt 0 1",
        "vt 1 1",
        "vn 0 1 0",
        "vn 0 -1 0",
        "vn 1 0 0",
        "vn -1 0 0",
        "vn 0 0 1",
        "vn 0 0 -1",
    ]
    # (vertex, uv) per face; top = y+ (ccw seen from above), bottom, 4 sides
    top = [(1, 1), (4, 4), (3, 3), (2, 2)]  # -x-z, -x+z, +x+z, +x-z
    faces = [(top, 1), (top[::-1], 1), ([(5, 1), (6, 2), (7, 3), (8, 4)], 2)]
    for a, b, n in ((1, 2, 6), (2, 3, 3), (3, 4, 5), (4, 1, 4)):
        faces.append(([(a, 1), (b, 2), (b + 4, 3), (a + 4, 4)], n))
    out += ["f " + " ".join(f"{vi}/{ti}/{n}" for vi, ti in f) for f, n in faces]
    return "\n".join(out) + "\n"


def sheet_model(name, x, z, w, d, nick) -> dict:
    mesh = RAW_URL + "tts/" + SHEET_MESH
    return {
        "GUID": guid(name),
        "Name": "Custom_Model",
        "Nickname": nick,
        "Locked": True,  # the pen only draws on locked objects
        "Transform": tf(x, 1.0, z, (0, 0, 0), (1, 1, 1)),
        "CustomMesh": {
            "MeshURL": mesh,
            "DiffuseURL": IMG_URL + "score-sheet.png",
            "NormalURL": "",
            "ColliderURL": mesh,
            "Convex": False,
            "MaterialIndex": 3,
            "TypeIndex": 0,
            "CastShadows": False,
        },
    }


def board_point(cx, cz, yaw, fx, fy, w, h) -> tuple[float, float]:
    """World (x, z) of image fraction (fx, fy) on a w x h tile (outside 0..1 = beside it)."""
    lx, lz = (fx - 0.5) * w, (0.5 - fy) * h
    t = math.radians(yaw)
    return cx + lx * math.cos(t) + lz * math.sin(t), cz - lx * math.sin(t) + lz * math.cos(t)


# ---------- cards ----------
def joker_texts() -> dict[str, str]:
    """Card wording = README Jokers table (name -> effect)."""
    out = {}
    for line in (ROOT / "README.md").read_text().splitlines():
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*(common|uncommon)\s*\|\s*(.+?)\s*\|\s*$", line)
        if m:
            out[m.group(1)] = re.sub(r"\*\*?|`", "", m.group(3))
    return out


def sheet_slots() -> dict[int, str]:
    out = {}
    for line in (ROOT / "dist" / "img" / "cards-sheet.txt").read_text().splitlines():
        m = re.match(r"(\d+) (card-\S+)$", line)
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


def custom_deck() -> dict:
    return {
        "1": {
            "FaceURL": IMG_URL + "cards-sheet.png",
            "BackURL": IMG_URL + "card-back.png",
            "NumWidth": 6,
            "NumHeight": 4,
            "BackIsHidden": True,
            "UniqueBack": False,
            "Type": 0,
        }
    }


def card(name, card_id, desc, nick) -> dict:
    return {
        "GUID": guid("card-" + name + str(card_id)),
        "Name": "Card",
        "Nickname": nick,
        "Description": desc,
        "CardID": card_id,
        "SidewaysCard": False,
        "Transform": tf(0, 0, 0, (0, 180, 180)),
        "CustomDeck": custom_deck(),
    }


def decks() -> tuple[dict, dict]:
    texts = joker_texts()
    slots = sheet_slots()
    cards = []
    for i, (jid, j) in enumerate(SPEC["jokers"].items()):
        assert slots[i + 1] == f"card-{jid}", (
            f"sheet slot {i + 1} is {slots[i + 1]}, spec says {jid}"
        )
        nick = f"{j['name']} ({j['tier']}, cost {j['cost']})"
        cards.append(card(jid, 100 + i, texts[j["name"]], nick))
    la = SPEC["jokers_only"]["consumables"]["long_arms"]
    gd = SPEC["spaces"]["gain_die"]["min_bid"]
    dp = gd - SPEC["jokers"]["deep_pockets"]["effect"]["gain_die_discount"]
    la_desc = (
        "Consumable (Jokers-only variant). Gain a die from your reserve. "
        f"Cost = your Gain a die minimum ({gd}; {dp} with Deep Pockets). "
        "Can't place once you own your dice max. Resolves when taken, then discard."
    )
    la_cards = []
    for k in range(la["copies"]):
        assert slots[20 + k] == "card-long_arms"
        c = card(f"long_arms{k}", 119 + k, la_desc, "Long Arms (consumable, variant only)")
        la_cards.append(c)

    def deck(name, nick, cs, pos):
        return {
            "GUID": guid(name),
            "Name": "Deck",
            "Nickname": nick,
            "Locked": False,
            "Transform": tf(pos["x"], 1.5, pos["z"], (0, 180, 180)),
            "DeckIDs": [c["CardID"] for c in cs],
            "CustomDeck": custom_deck(),
            "ContainedObjects": cs,
        }

    return (
        deck("joker-deck", "Joker deck", cards, DECK_POS),
        deck("long-arms", "Long Arms x2 (Jokers-only variant)", la_cards, LONGARMS_POS),
    )


# ---------- lua literals ----------
def lua(v, indent=0) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "nil"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "{" + ", ".join(lua(x) for x in v) + "}"
    if isinstance(v, dict):
        return "{" + ", ".join(f"[{lua(k)}] = {lua(x)}" for k, x in v.items()) + "}"
    raise TypeError(type(v))


def spec_subset() -> dict:
    return {
        "rounds": SPEC["rounds"],
        "setup": SPEC["setup"],
        "limits": SPEC["limits"],
        "shop": SPEC["shop"],
        "categories": SPEC["categories"],
        "upper_bonus": SPEC["upper_bonus"],
        "jokers": {
            k: {"name": j["name"], "tier": j["tier"], "cost": j["cost"]}
            for k, j in SPEC["jokers"].items()
        },
    }


def build() -> dict:
    save = json.loads((TTS / "template.json").read_text())
    objs: list[dict] = []
    pw, ph = PBOARD[2], PBOARD[2] * PBOARD[1] / PBOARD[0]
    ah = ACTION[2] * ACTION[1] / ACTION[0]
    sh = SHEET[2] * SHEET[1] / SHEET[0]
    n_players = SPEC["players"]["max"]
    d6 = SPEC["components"]["d6_per_player"]

    objs.append(tile("Action board", "action-board.png", 0, 0, 0, ah, nick="Action board", y=0.9))
    objs.append(
        sheet_model(
            "Score sheet",
            14.1,
            0,
            SHEET[2],
            sh,
            "Score sheet (4 columns; draw on it with the pen / drawing tool)",
        )
    )

    seats = []
    for color, (cx, cz), yaw, (hx, hz) in SEATS:
        objs.append(
            tile(
                f"Board {color}",
                "player-board.png",
                cx,
                cz,
                yaw,
                ph,
                nick=f"Player board {color}",
                y=0.9,
            )
        )
        fx = 1 + (JOKER_AREA_GAP + JOKER_AREA_W / 2) / pw
        jx, jz = board_point(cx, cz, yaw, fx, 0.5, pw, ph)
        jw, jd = (JOKER_AREA_W, ph) if yaw in (0, 180) else (ph, JOKER_AREA_W)
        objs.append(zone(f"Jokers {color}", jx, jz, jw, jd))
        objs.append(
            {
                "GUID": guid(f"Hand {color}"),
                "Name": "HandTrigger",
                "FromColor": color,
                "Locked": True,
                "Transform": tf(hx, 3.0, hz, (0, yaw, 0), (14, 4, 4)),
            }
        )
        dice_guids = []
        for i in range(d6):
            if i < SPEC["setup"]["dice"]:
                fx, fy = (142 + 140 * i) / PBOARD[0], PB_SLOT_Y
            else:
                fx, fy = (142 + 154 * (i - SPEC["setup"]["dice"])) / PBOARD[0], 543 / PBOARD[1]
            x, z = board_point(cx, cz, yaw, fx, fy, pw, ph)
            g = guid(f"die-{color}-{i + 1}")
            dice_guids.append(g)
            r, gg, b = RGB[color]
            objs.append(
                {
                    "GUID": g,
                    "Name": "Die_6",
                    "Nickname": f"{color} d6 #{i + 1}",
                    "Transform": tf(x, 1.6, z, (0, 0, 0), (0.9, 0.9, 0.9)),
                    "ColorDiffuse": {"r": r, "g": gg, "b": b},
                }
            )
        seats.append(
            {
                "color": color,
                "board": guid(f"Board {color}"),
                "jokers": guid(f"Jokers {color}"),
                "dice": dice_guids,
                "cam": {"x": cx, "z": cz, "yaw": yaw},
            }
        )

    # seat tiles + chip bag (west of the Action board)
    for k in range(SPEC["components"]["seat_tiles"]):
        objs.append(
            tile(
                f"Seat tile {k + 1}",
                f"seat-{k + 1}.png",
                -12.5,
                -3.6 + 2.4 * k,
                0,
                1.6,
                locked=False,
                nick=f"Seat {k + 1}",
                thick=0.15,
            )
        )
    chips = []
    for k in range(SPEC["components"]["supply"]["chips"]):
        c = tile(
            f"Chip {k + 1}",
            "chip.png",
            0,
            0,
            0,
            1.0,
            kind=2,
            thick=0.12,
            locked=False,
            nick="Face chip",
        )
        chips.append(c)
    objs.append(
        {
            "GUID": guid("Chip bag"),
            "Name": "Bag",
            "Nickname": f"Face chips ({len(chips)})",
            "Transform": tf(-12.5, 1.2, -8.2),
            "ContainedObjects": chips,
        }
    )

    deck, la = decks()
    objs += [deck, la]
    objs.append(zone("Zone deck", DECK_POS["x"], DECK_POS["z"], 3.2, 3.8))
    objs.append(zone("Zone discard", DISCARD_POS["x"], DISCARD_POS["z"], 3.2, 3.8))
    objs.append(zone("Zone longarms", LONGARMS_POS["x"], LONGARMS_POS["z"], 3.2, 3.8))
    objs.append(zone("Zone shop", 0, SHOP_Z, SHOP_PITCH * 6 + 0.6, 3.6))
    del n_players

    layout = {
        "art_yaw": ART_YAW,
        "menu": {"ids": list(menu_ids()), "h": MENU_H, "h_min": MENU_H_MIN},
        "board": {"w": pw, "h": ph},
        "seats": seats,
        "zone_deck": guid("Zone deck"),
        "zone_discard": guid("Zone discard"),
        "zone_longarms": guid("Zone longarms"),
        "zone_shop": guid("Zone shop"),
        "shop_pitch": SHOP_PITCH,
        "shop_z": SHOP_Z,
        "deck_pos": DECK_POS,
        "discard_pos": DISCARD_POS,
    }
    save["ObjectStates"] = objs
    header = (
        f'RULES_VERSION = "{RULES_VERSION}"\nSPEC = {lua(spec_subset())}\nLAYOUT = {lua(layout)}\n'
    )
    save["LuaScript"] = header + (TTS / "lua" / "global.lua").read_text()
    save["XmlUI"] = xml_ui()
    save["Rules"] = (ROOT / "README.md").read_text()
    save["SaveName"] = f"{SPEC['name']} v{RULES_VERSION}"
    save["Note"] = (
        "Sit in Red, Blue, Green or Yellow. Menu on the right edge (drag its title; Hide/Show "
        "collapses it): 1 deal starting jokers, keep one, return the other to the deck, "
        "2 Start. Needs dist/img on GitHub main."
    )
    return save


def main(out: Path = ROOT / "dist" / "tts" / "yahtzee-to-beat.json") -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(), indent=1))
    sw, sd = SHEET[2], SHEET[2] * SHEET[1] / SHEET[0]
    (ROOT / "dist" / "tts" / SHEET_MESH).write_text(sheet_obj(sw, sd))
    print(out)


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))

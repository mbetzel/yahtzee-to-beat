"""Generate SVG from spec → art/src/, render PNG → dist/img/.

Run: `uv run --group build python art/render.py` (or `make art`).

Data: spec/game.yaml (numbers, jokers, categories) + README.md (card wording: the Jokers table
and the Long Arms bullet are the canonical card text).
Review renders of print-only sheets → art/out/.
"""

import re
import sys
from pathlib import Path

import cairosvg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from style import BLEED, CARD, DIE_MM, MIN_PT, PT, SECTIONS, TIERS  # noqa: E402
from svg import (  # noqa: E402
    arrow,
    circle,
    die,
    doc,
    fit_size,
    line,
    n,
    path,
    rect,
    rich,
    rich_fit,
    shape,
    text,
    top_round_band,
    tw,
)

from engine import RULES_VERSION, SPEC  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC, IMG, OUT = ROOT / "art" / "src", ROOT / "dist" / "img", ROOT / "art" / "out"
README = (ROOT / "README.md").read_text()
NAME = SPEC["name"]
VER = f"v{RULES_VERSION}"
PAGE = (190.0, 256.0)   # printable content area that fits both Letter and A4 portrait

LABELS = {"three_kind": "3 of a Kind", "four_kind": "4 of a Kind", "six_kind": "Six of a Kind",
          "seven_kind": "Seven of a Kind"}


def label(cat: str) -> str:
    return LABELS.get(cat, cat.replace("_", " ").title())


def pattern_text(cat: str) -> str:
    c = SPEC["categories"][cat]
    p = c.get("pattern")
    if c.get("commit") == "matching":
        return f"every {c['face']}"
    if "kind" in p:
        k = p["kind"]
        if k == [2, 2]:
            return "two different pairs"
        if k == [3, 3]:
            return "two different triples"
        if len(k) == 2:
            return f"{k[0]} + {k[1]} alike"
        return f"{k[0]}{'+' if c['commit'] == 'pattern' else ''} alike"
    if "run" in p:
        return f"{p['run']} in a row"
    if "any" in p:
        return f"any {p['any']} die" if p["any"] == 1 else f"any {p['any']} dice"
    if "count" in p:
        return f"{p['count']} dice totalling ≤ {p['max_sum']}"
    return ""


def score_text(cat: str) -> str:
    c = SPEC["categories"][cat]
    s = c["score"]
    if isinstance(s, int):
        return str(s)
    if s == "count_x_face":
        return f"count × {c['face']}"
    if s == "high_pair":
        return f"{c.get('x', 1)} × higher pair"
    return "sum"


def hint(cat: str) -> str:
    c = SPEC["categories"][cat]
    h = pattern_text(cat)
    if c.get("commit") == "kickers":
        h += f" + kickers (≤ {SPEC['limits']['commit_max_sum']} dice)"
    if c.get("to_action") == "lower_pair":
        h += "; lower pair also Action"
    elif c.get("to_action") == "all":
        h += "; dice also Action"
    return h


def example_dice(cat: str) -> list[int]:
    p = SPEC["categories"][cat]["pattern"]
    if "kind" in p:
        k = p["kind"]
        vals = [6] if len(k) == 1 else [5, 2]
        return [v for v, m in zip(vals, k, strict=False) for _ in range(m)]
    if "run" in p:
        return list(range(7 - p["run"], 7))
    if "count" in p:   # lowest-looking legal set summing to max_sum
        out, left = [], p["max_sum"]
        for i in range(p["count"]):
            v = max(1, min(6, left - (p["count"] - i - 1)))
            v = min(v, left // (p["count"] - i)) or 1
            out.append(v)
            left -= v
        return sorted(out)
    return [6]


def card_text(name: str) -> str:
    """Canonical card wording from README (Jokers table / Long Arms bullet), spec keys stripped."""
    m = re.search(rf"^\| {re.escape(name)} \| \w+ \| (.+?) \|$", README, re.M)
    if m:
        t = m.group(1)
    else:
        m = re.search(rf"\*\*{re.escape(name)}\*\*[^:]*: (.+)$", README, re.M)
        t = m.group(1)
        t = t[0].upper() + t[1:]
    t = re.sub(r"\s*\(`[^`]*`\)", "", t)
    return t.replace("`", "")


# --- outputs ---------------------------------------------------------------------------------
ITEMS: dict[str, dict] = {}   # name -> {trim: (x, y, w, h), bleed: bool, png: dpi | None}


def write(name: str, body: str, w: float, h: float, bleed=False, png: int | None = 200):
    b = BLEED if bleed else 0.0
    SRC.mkdir(parents=True, exist_ok=True)
    (SRC / f"{name}.svg").write_text(doc(body, -b, -b, w + 2 * b, h + 2 * b))
    ITEMS[name] = {"trim": (0.0, 0.0, w, h), "bleed": bleed, "png": png, "body": body}


def png_bytes(body: str, box, px_w: int) -> bytes:
    return cairosvg.svg2png(bytestring=doc(body, *box).encode(), output_width=px_w)


def to_png(name: str, out: Path, dpi: int | None = None, px_w: int | None = None):
    it = ITEMS[name]
    w = it["trim"][2]
    px = px_w or round(w / 25.4 * (dpi or it["png"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png_bytes(it["body"], it["trim"], px))


# --- dice ------------------------------------------------------------------------------------
def dice_faces():
    for v in range(1, 7):
        write(f"d6-{v}", die(0.3, 0.3, DIE_MM - 0.6, v, sw=0.6), DIE_MM, DIE_MM, png=300)


# --- joker art: rows of tokens ---------------------------------------------------------------
# token: int = die | ("die", v, style) style in {hl, ghost} | ("t", str) | ("arrow", label)
#        | ("chip", str) | ("coin", str) | ("ladder",) | ("cloud",) | ("sheet",)
ART = {
    "loophole": [[("sheet",)]],
    "wild_ones": [[6, 6, ("die", 1, "hl"), ("t", "="), 6, 6, 6]],
    "topsy": [[2, ("arrow", "7 − v"), 5]],
    "tinker": [[("chip", "±2"), 3, ("arrow", ""), 5]],
    "deep_pockets": [[4, 4, 4, 4, 4, 4, 4, ("die", 4, "ghost")]],
    "small_fry": [[1, 2, 3, ("t", "×2")]],
    "ladder": [[("ladder",), ("t", "50")]],
    "even_steven": [[2, 4, 6, ("t", "+2")]],
    "odd_job": [[1, 3, 5, ("t", "+2")]],
    "pocket_money": [[("die", 2, "ghost"), ("die", 5, "ghost"), ("arrow", ""), ("coin", "+1")]],
    "kinfolk": [[4, 4, 4, ("t", "+2 each")]],
    "straight_shooter": [[1, 2, 3, 4, 5, ("t", "+10")]],
    "silver_lining": [[("cloud",), ("t", "0"), ("arrow", ""), ("t", "+10")]],
    "long_arms": [[5, 5, 5, 5, 5, ("t", "+"), ("die", 6, "hl")]],
}


CAPTION = {
    "wild_ones": "★ = a wild 1, scores as 6",
    "deep_pockets": "dashed = the extra die you may own",
    "pocket_money": "dashed = Action dice",
    "long_arms": "★ = the die you gain",
}


def art_caption(jid: str, j: dict) -> str:
    if jid in CAPTION:
        return CAPTION[jid]
    for cat in j.get("effect", {}).get("boxes", {}):
        ta = SPEC["categories"][cat].get("to_action")
        if ta:
            return "dashed = also Action dice"
    return ""


def art_rows(jid: str, j: dict) -> list:
    if jid in ART:
        return ART[jid]
    boxes = j.get("effect", {}).get("boxes", {})
    rows = []
    for cat in boxes:
        d = example_dice(cat)
        lo = SPEC["categories"][cat].get("to_action")
        if lo == "lower_pair":
            rows.append([v if v == max(d) else ("die", v, "ghost") for v in d])
        elif lo == "all":
            rows.append([("die", v, "ghost") for v in d])
        else:
            rows.append(d)
    return rows or [[("t", "?")]]


def tok_w(t, s) -> float:
    if isinstance(t, int) or t[0] == "die":
        return s
    k = t[0]
    if k == "t":
        return tw(t[1], s * 0.75, True)
    if k == "arrow":
        return max(s * 0.9, tw(t[1], s * 0.32, True) + s * 0.2)
    return {"chip": 1.1, "coin": 1.0, "ladder": 0.8, "cloud": 1.7, "sheet": 3.2}[k] * s


def draw_tok(t, x, cy, s) -> str:
    y = cy - s / 2
    if isinstance(t, int):
        return die(x, y, s, t)
    k = t[0]
    if k == "die":
        if t[2] == "ghost":
            return die(x, y, s, t[1], fill="paper", stroke="grey", pip="grey", dash="1 0.7")
        return die(x, y, s, t[1], sw=s * 0.12) + text(x + s * 0.88, y + s * 0.1, "★", s * 0.5,
                                                      bold=True, anchor="middle")
    if k == "t":
        return text(x, cy + s * 0.27, t[1], s * 0.75, bold=True)
    if k == "arrow":
        w = tok_w(t, s)
        out = arrow(x + s * 0.05, cy, x + w - s * 0.05, sw=s * 0.07, head=s * 0.25)
        if t[1]:
            out += text(x + w / 2, cy - s * 0.2, t[1], s * 0.32, bold=True, anchor="middle")
        return out
    if k == "chip":
        r = s * 0.55
        return (circle(x + r, cy, r, fill="yellow", stroke="ink", sw=s * 0.06)
                + text(x + r, cy + s * 0.15, t[1], s * 0.42, bold=True, anchor="middle"))
    if k == "coin":
        r = s * 0.5
        return (circle(x + r, cy, r, fill="orange", stroke="ink", sw=s * 0.06)
                + text(x + r, cy + s * 0.15, t[1], s * 0.42, bold=True, anchor="middle"))
    if k == "ladder":
        w, h = s * 0.8, s * 1.25
        out = [line(x + w * 0.15, cy - h / 2, x + w * 0.15, cy + h / 2, sw=s * 0.07),
               line(x + w * 0.85, cy - h / 2, x + w * 0.85, cy + h / 2, sw=s * 0.07)]
        for i in range(4):
            yy = cy - h / 2 + h * (0.15 + 0.23 * i)
            out.append(line(x + w * 0.15, yy, x + w * 0.85, yy, sw=s * 0.06))
        return "".join(out)
    if k == "cloud":
        w = s * 1.7
        d = (f"M{n(x + w * 0.15)} {n(cy + s * 0.3)} "
             f"A{n(s * 0.25)} {n(s * 0.25)} 0 0 1 {n(x + w * 0.2)} {n(cy - s * 0.1)} "
             f"A{n(s * 0.35)} {n(s * 0.35)} 0 0 1 {n(x + w * 0.62)} {n(cy - s * 0.25)} "
             f"A{n(s * 0.3)} {n(s * 0.3)} 0 0 1 {n(x + w * 0.88)} {n(cy + s * 0.3)} Z")
        return (path(d, fill="panel", stroke="ink", sw=s * 0.06)
                + line(x + w * 0.2, cy + s * 0.42, x + w * 0.85, cy + s * 0.42, stroke="grey",
                       sw=s * 0.1))
    if k == "sheet":   # two score cells, rule borrowed from one, written in the other
        cw, ch = s * 1.25, s * 0.62
        out = [rect(x, cy - ch - s * 0.06, cw, ch, fill="paper", stroke="ink", sw=s * 0.05),
               text(x + cw / 2, cy - s * 0.25, "rule", s * 0.3, bold=True, anchor="middle"),
               rect(x + s * 1.95, cy + s * 0.06, cw, ch, fill="paper", stroke="ink", sw=s * 0.05),
               text(x + s * 1.95 + cw / 2, cy + s * 0.5, "write", s * 0.3, bold=True,
                    anchor="middle"),
               path(f"M{n(x + cw)} {n(cy - ch / 2 - s * 0.06)} C{n(x + s * 1.75)} "
                    f"{n(cy - ch / 2)} {n(x + s * 1.5)} {n(cy + ch / 2)} {n(x + s * 1.9)} "
                    f"{n(cy + ch / 2 + s * 0.06)}", sw=s * 0.06),
               path(f"M{n(x + s * 1.72)} {n(cy + ch / 2 - s * 0.1)} L{n(x + s * 1.95)} "
                    f"{n(cy + ch / 2 + s * 0.06)} L{n(x + s * 1.7)} {n(cy + ch / 2 + s * 0.2)}",
                    sw=s * 0.06)]
        return "".join(out)
    return ""


def draw_art(rows, x, y, w, h) -> str:
    gap = 0.18
    unit_w = max(sum(tok_w(t, 1.0) for t in r) + gap * (len(r) - 1) for r in rows)
    s = min(9.0, w * 0.92 / unit_w, h * 0.9 / (len(rows) * 1.3 - 0.3))
    total_h = len(rows) * s * 1.3 - s * 0.3
    out = []
    for i, r in enumerate(rows):
        rw = sum(tok_w(t, s) for t in r) + gap * s * (len(r) - 1)
        cx = x + (w - rw) / 2
        cy = y + (h - total_h) / 2 + s / 2 + i * s * 1.3
        for t in r:
            out.append(draw_tok(t, cx, cy, s))
            cx += tok_w(t, s) + gap * s
    return "".join(out)


# --- cards -----------------------------------------------------------------------------------
CW, CH = CARD
FR = 2.5  # frame inset


def card_frame(tier_colour: str) -> list[str]:
    b = BLEED
    return [rect(-b, -b, CW + 2 * b, CH + 2 * b, fill="paper"),
            rect(FR, FR, CW - 2 * FR, CH - 2 * FR, fill="paper", r=3.0),
            top_round_band(FR, FR, CW - 2 * FR, 11.5, 3.0, tier_colour)]


def card(cid: str, name: str, tier: str, cost: str, body_md: str, rows: list, badges: list[str],
         sub: str, foot: str = "", caption: str = "") -> str:
    t = TIERS[tier]
    out = card_frame(t["colour"])
    # cost coin
    out += [circle(8.6, FR + 5.75, 4.3, fill="paper", stroke="ink", sw=0.35),
            text(8.6, FR + 5.75 + 1.45, cost, fit_size(cost, 6.6, 4.0, True), bold=True,
                 anchor="middle")]
    ns = fit_size(name, CW - 2 * FR - 15, 3.6, True, min_size=2.6)
    out.append(text(14.2, FR + 7.1, name, ns, bold=True))
    # tier row: shape + word
    out += [shape(t["shape"], 6.4, FR + 14.6, 1.15, fill=t["colour"], stroke="ink", sw=0.25),
            text(8.6, FR + 15.45, t["label"], 6.5 * PT, bold=True, spacing="0.15")]
    if sub:
        out.append(text(CW - FR - 2.2, FR + 15.45, sub, 6.5 * PT, anchor="end", fill="grey"))
    # art panel
    ay, ah = FR + 17.8, 25.0
    out.append(rect(FR + 2.0, ay, CW - 2 * FR - 4.0, ah, fill=t["tint"], r=1.6))
    cap = 3.2 if caption else 0.0
    out.append(draw_art(rows, FR + 2.0, ay, CW - 2 * FR - 4.0, ah - cap))
    if caption:
        out.append(text(CW / 2, ay + ah - 1.6, caption, 6.5 * PT, anchor="middle", fill="grey"))
    y = ay + ah + 2.0
    for bd in badges:
        bw = CW - 2 * FR - 4.0
        out += [rect(FR + 2.0, y, bw, 5.2, fill="paper", stroke="ink", sw=0.3, r=0.8),
                text(FR + 3.3, y + 3.6, "BOX", 6 * PT, bold=True, fill="grey", spacing="0.1"),
                text(FR + 10.0, y + 3.65, bd, fit_size(bd, bw - 9.5, 7.5 * PT, True, True),
                     bold=True, cond=True)]
        y += 6.2
    y += 0.6
    bottom = CH - FR - 4.6
    svg_t, size, _ = rich_fit(FR + 2.4, y, body_md, CW - 2 * FR - 4.8, bottom - y, 9.0 * PT,
                              MIN_PT * PT, lh=1.2)
    if size < MIN_PT * PT + 0.01:
        print(f"warn: card {cid} text at minimum size")
    out.append(svg_t)
    out.append(text(FR + 2.4, CH - FR - 1.6, foot or NAME, 5 * PT, fill="grey"))
    out.append(text(CW - FR - 2.4, CH - FR - 1.6, VER, 5 * PT, fill="grey", anchor="end"))
    out.append(rect(FR, FR, CW - 2 * FR, CH - 2 * FR, fill=None, stroke="ink", sw=0.4, r=3.0))
    return "".join(out)


def badge_text(cat: str, joker: str) -> str:
    nm = label(cat)
    if SPEC["categories"][cat].get("boxes") == 1:
        nm = f"2nd {nm}"
    sc = score_text(cat)
    extra = ", max 24" if SPEC["categories"][cat]["score"] == "high_pair" else ""
    return f"{nm} · {sc}{extra}"


def jokers():
    ids = []
    for jid, j in SPEC["jokers"].items():
        boxes = j.get("effect", {}).get("boxes", {})
        badges = [badge_text(c, jid) for c in boxes]
        body = card(jid, j["name"], j["tier"], str(j["cost"]), card_text(j["name"]),
                    art_rows(jid, j), badges, "", caption=art_caption(jid, j))
        write(f"card-{jid}", body, CW, CH, bleed=True, png=200)
        ids.append(f"card-{jid}")
    gd = SPEC["spaces"]["gain_die"]["min_bid"]
    dp = SPEC["jokers"]["deep_pockets"]["effect"]["gain_die_discount"]
    for cid, c in SPEC["jokers_only"]["consumables"].items():
        cost = str(gd) if c["cost"] == "gain_die" else str(c["cost"])
        body = card(cid, c["name"], "consumable", cost, card_text(c["name"]),
                    art_rows(cid, c), [], f"{gd - dp} with Deep Pockets",
                    foot="Jokers-only variant: remove for the standard game",
                    caption=art_caption(cid, c))
        write(f"card-{cid}", body, CW, CH, bleed=True, png=200)
        ids += [f"card-{cid}"] * c["copies"]
    return ids


def blank_card() -> str:
    out = card_frame("panel")
    out += [circle(8.6, FR + 5.75, 4.3, fill="paper", stroke="ink", sw=0.35),
            line(14.2, FR + 8.0, CW - FR - 3, FR + 8.0, stroke="rule", sw=0.3),
            shape("circle", 6.4, FR + 14.6, 1.15, fill="sky", stroke="ink"),
            text(8.6, FR + 15.45, "COMMON", 6.5 * PT, bold=True),
            shape("diamond", 26.0, FR + 14.6, 1.15, fill="orange", stroke="ink"),
            text(28.2, FR + 15.45, "UNCOMMON", 6.5 * PT, bold=True),
            text(CW - FR - 2.2, FR + 15.45, "circle one", 6 * PT, anchor="end", fill="grey"),
            rect(FR + 2.0, FR + 17.8, CW - 2 * FR - 4.0, 25.0, fill=None, stroke="rule", sw=0.3,
                 r=1.6, dash="1 1")]
    for i in range(9):
        y = FR + 49 + i * 3.9
        out.append(line(FR + 2.4, y, CW - FR - 2.4, y, stroke="rule", sw=0.25))
    out += [text(FR + 2.4, CH - FR - 1.6, "Blank joker (playtest)", 5 * PT, fill="grey"),
            text(CW - FR - 2.4, CH - FR - 1.6, VER, 5 * PT, fill="grey", anchor="end"),
            rect(FR, FR, CW - 2 * FR, CH - 2 * FR, fill=None, stroke="ink", sw=0.4, r=3.0)]
    return "".join(out)


def horned_die(cx, cy, s) -> str:
    x, y = cx - s / 2, cy - s / 2
    horn = (f"M{n(x + s * 0.12)} {n(y + s * 0.12)} Q{n(x - s * 0.05)} {n(y - s * 0.3)} "
            f"{n(x + s * 0.05)} {n(y - s * 0.42)} Q{n(x + s * 0.2)} {n(y - s * 0.15)} "
            f"{n(x + s * 0.36)} {n(y + s * 0.02)} Z")
    horn2 = (f"M{n(x + s * 0.88)} {n(y + s * 0.12)} Q{n(x + s * 1.05)} {n(y - s * 0.3)} "
             f"{n(x + s * 0.95)} {n(y - s * 0.42)} Q{n(x + s * 0.8)} {n(y - s * 0.15)} "
             f"{n(x + s * 0.64)} {n(y + s * 0.02)} Z")
    return (path(horn, fill="vermillion", stroke="ink", sw=s * 0.04)
            + path(horn2, fill="vermillion", stroke="ink", sw=s * 0.04)
            + die(x, y, s, 5, sw=s * 0.06))


def card_back() -> str:
    b = BLEED
    out = [rect(-b, -b, CW + 2 * b, CH + 2 * b, fill="paper")]
    for i in range(-1, 9):
        for k in range(-1, 12):
            if (i + k) % 2 == 0:
                out.append(circle(4 + i * 8, 4 + k * 8, 0.9, fill="panel"))
    out += [rect(FR, FR, CW - 2 * FR, CH - 2 * FR, fill=None, stroke="ink", sw=0.4, r=3.0),
            rect(9, 22, CW - 18, CH - 44, fill="paper", stroke="ink", sw=0.35, r=2.5),
            horned_die(CW / 2, 37, 15),
            text(CW / 2, 56.5, NAME.upper(), fit_size(NAME.upper(), CW - 22, 4.6, True), bold=True,
                 anchor="middle", spacing="0.3"),
            text(CW / 2, 62.5, "JOKER", 3.2, bold=True, anchor="middle", fill="grey",
                 spacing="1.2")]
    return "".join(out)


# --- seat tiles + chips ----------------------------------------------------------------------
SEAT = 40.0
CHIP_D = 25.4   # 1" circle punch


def seat(i: int) -> str:
    b = BLEED
    ords = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}
    return "".join([
        rect(-b, -b, SEAT + 2 * b, SEAT + 2 * b, fill="paper"),
        rect(2.5, 2.5, SEAT - 5, SEAT - 5, fill="tint_blue", stroke="ink", sw=0.4, r=3),
        text(SEAT / 2, 8.6, "SEAT", 2.6, bold=True, anchor="middle", spacing="0.6"),
        text(SEAT / 2, 28.5, str(i), 19, bold=True, anchor="middle"),
        text(SEAT / 2, 34.6, f"acts {ords[i]}", 2.6, anchor="middle"),
    ])


def chip() -> str:
    r = CHIP_D / 2
    c = r
    up = f"M{n(c - 2.2)} {n(c - 5.2)} L{n(c)} {n(c - 8.2)} L{n(c + 2.2)} {n(c - 5.2)} Z"
    dn = f"M{n(c - 2.2)} {n(c + 5.2)} L{n(c)} {n(c + 8.2)} L{n(c + 2.2)} {n(c + 5.2)} Z"
    return "".join([
        circle(c, c, r + BLEED, fill="yellow"),
        circle(c, c, r - 1.6, fill=None, stroke="ink", sw=0.35),
        path(up, fill="ink", stroke=None), path(dn, fill="ink", stroke=None),
        text(c, c + 1.75, "±1", 5.0, bold=True, anchor="middle"),
        text(c, c + 4.4, "FACE CHIP", 1.7, bold=True, anchor="middle", spacing="0.1"),
        circle(c, c, r, fill=None, stroke="rule", sw=0.2, dash="0.8 0.8"),
    ])


# --- boards ----------------------------------------------------------------------------------
def panel(x, y, w, h, title, colour, shape_kind=None, tint="panel") -> list[str]:
    out = [rect(x, y, w, h, fill=tint, stroke="ink", sw=0.45, r=2.5),
           top_round_band(x, y, w, 7.5, 2.5, colour),
           rect(x, y, w, h, fill=None, stroke="ink", sw=0.45, r=2.5)]
    tx = x + 3
    if shape_kind:
        out.append(shape(shape_kind, x + 4.5, y + 3.75, 1.5, fill="paper", stroke="ink"))
        tx = x + 8
    out.append(text(tx, y + 5.4, title, fit_size(title, w - (tx - x) - 4, 4.0, True), bold=True,
                    spacing="0.2"))
    return out


def bid_area(x, y, w, h, lbl) -> list[str]:
    return [rect(x, y, w, h, fill="paper", stroke="grey", sw=0.35, r=2, dash="2 1.2"),
            text(x + w / 2, y + h - 2.2, lbl, 8 * PT, anchor="middle", fill="grey", bold=True)]


def action_board() -> str:
    W, H = 250.0, 175.0
    b = BLEED
    sp = SPEC["spaces"]
    gd, dp = sp["gain_die"]["min_bid"], SPEC["jokers"]["deep_pockets"]["effect"]
    dmax = SPEC["limits"]["dice_max"]
    out = [rect(-b, -b, W + 2 * b, H + 2 * b, fill="paper"),
           rect(3, 3, W - 6, H - 6, fill=None, stroke="ink", sw=0.6, r=4)]
    # shop strip (cards lie above this edge)
    out += [rect(7, 7, W - 14, 17, fill="tint_purple", stroke="ink", sw=0.4, r=2),
            text(11, 13.6, "▲ SHOP ROW", 4.2, bold=True),
            text(11, 20.2, f"Lay {SPEC['shop']['row']} jokers above this edge. Each card is its "
                 "own "
                 "space: bid ≥ its cost and > the bid on it.", 9 * PT),
            text(W - 64, 13.6, "oldest", 9 * PT, bold=True, anchor="end"),
            arrow(W - 62, 12.6, W - 30, sw=0.5, head=2.0),
            text(W - 28, 13.6, "newest", 9 * PT, bold=True),
            text(W - 11, 20.2, "new cards enter on the right", 9 * PT, anchor="end", fill="grey")]
    # cash in
    x, y, w, h = 7, 28, 118, 113
    out += panel(x, y, w, h, "CASH IN", "green", "circle", "tint_green")
    lines_ = ["**Shared:** everyone may hold one stack here; nobody is bumped.",
              "**At Return:** score **half your bid** (round down).",
              "**Then seats:** players here pick seats for next round, highest bid first "
              "(ties keep current order). Everyone else fills the remaining seats in current "
              "order."]
    yy = y + 13
    for md in lines_:
        s, hh = rich(x + 4, yy, md, w - 8, 9.5 * PT, cond=False)
        out.append(s)
        yy += hh + 1.5
    out += bid_area(x + 4, yy + 1, w - 8, y + h - yy - 5, "stacks for Cash in (one per player)")
    # face chip
    x, w = 130, 113
    fc = sp["face_chip"]
    out += panel(x, 28, w, 50, "FACE CHIP", "yellow", "square", "panel")
    s, _ = rich(x + 4, 41, f"Gain **{fc['gain']} chip** (hold at most "
                f"{SPEC['limits']['chips_max']}). Min bid 0.", w - 8, 9.5 * PT, cond=False)
    out.append(s)
    two = min(k for k, v in fc["slots"].items() if v == 2)
    out.append(text(x + w - 4, 41, "hold at most one slot", 8 * PT, anchor="end", fill="grey"))
    out += bid_area(x + 4, 46, w / 2 - 6, 28, "slot A")
    out += bid_area(x + w / 2 + 2, 46, w / 2 - 6, 28, f"slot B: {two}–4 players only")
    # gain a die
    out += panel(x, 82, w, 59, "GAIN A DIE", "sky", "diamond", "tint_sky")
    md = (f"**Min bid {gd}** (Deep Pockets: {gd - dp['gain_die_discount']}). Take a die from your "
          f"reserve; you roll it from next round. **Closed** for you at your dice max "
          f"{dmax} ({dmax + dp['dice_max']} with Deep Pockets).")
    s, hh = rich(x + 4, 95, md, w - 8, 9.5 * PT, cond=False)
    out.append(s)
    out += [circle(x + 16, 124.5, 9, fill="paper", stroke="ink", sw=0.5),
            text(x + 16, 127.6, str(gd), 8, bold=True, anchor="middle"),
            text(x + 16, 136.5, "min bid", 7 * PT, anchor="middle", fill="grey")]
    out += bid_area(x + 30, 111, w - 34, 26, "stack for Gain a die")
    # return order
    out += [rect(7, 145, W - 14, 23, fill="paper", stroke="ink", sw=0.4, r=2),
            text(11, 151.5, "RETURN", 4.0, bold=True, spacing="0.2")]
    steps = ["Cash in: points, then seats", "Face chip", "Gain a die", "Shop cards, left to right"]
    sx = 36
    for i, st in enumerate(steps):
        out += [circle(sx + 2.6, 150.2, 2.6, fill="ink"),
                text(sx + 2.6, 151.3, str(i + 1), 3.0, bold=True, anchor="middle", fill="paper"),
                text(sx + 6.6, 151.5, st, 9 * PT)]
        sx += 7.6 + tw(st, 9 * PT) + 5
    s, _ = rich(11, 158.5, "Then all dice go back to their owners. **Shop refresh:** fill empty "
                "slots from the deck; if nobody took a card this round, discard the oldest "
                "(leftmost) card and reveal a new one.", W - 22, 9 * PT, cond=False)
    out.append(s)
    out.append(text(W - 6, H - 4.4, f"{NAME} {VER}", 5 * PT, anchor="end", fill="grey"))
    return "".join(out)


def player_board() -> str:
    W, H = 186.0, 116.0
    b = BLEED
    dmax = SPEC["limits"]["dice_max"]
    start = SPEC["setup"]["dice"]
    per = SPEC["components"]["d6_per_player"]
    jm = SPEC["shop"]["jokers_max"]
    gd = SPEC["spaces"]["gain_die"]["min_bid"]
    out = [rect(-b, -b, W + 2 * b, H + 2 * b, fill="paper"),
           rect(3, 3, W - 6, H - 6, fill=None, stroke="ink", sw=0.6, r=4),
           text(8, 12, "PLAYER BOARD", 4.2, bold=True, spacing="0.3"),
           text(W - 8, 12, f"Jokers: face up beside this board · hold at most {jm[1]} "
                f"({jm[4]} at 4 players)", 9 * PT, anchor="end")]
    # your dice
    out += panel(7, 16, 146, 33, "YOUR DICE · roll every die you own", "sky", "diamond",
                 "tint_sky")
    for i in range(dmax + 1):
        x = 10 + i * 17.8
        ghost = i >= dmax
        out.append(rect(x, 26.5, DIE_MM, DIE_MM, fill="paper", stroke="grey" if ghost else "ink",
                        sw=0.35, r=2.6, dash="1.2 0.8" if ghost else None))
        out.append(text(x + DIE_MM / 2, 35.6, str(i + 1), 3.2, anchor="middle",
                        fill="grey" if i >= start else "ink", bold=i < start))
    out.append(text(10, 46.5, f"Start with {start} (bold). Max {dmax}; slot {dmax + 1} = "
                    "Deep Pockets only.", 7.5 * PT, fill="grey"))
    # reserve
    res = per - start
    out += panel(7, 52, 64, 33, "RESERVE", "purple", "circle", "tint_purple")
    for i in range(res):
        out.append(rect(10 + i * 19.6, 61, DIE_MM, DIE_MM, fill="paper", stroke="ink", sw=0.35,
                        r=2.6))
    out.append(text(10, 82, f"Gain a die (bid {gd}+): take one from here.", 7.5 * PT, fill="grey"))
    # chips
    cmax = SPEC["limits"]["chips_max"]
    out += panel(74, 52, 79, 33, f"CHIPS · max {cmax}", "yellow", "square", "panel")
    for i in range(cmax):
        out.append(circle(88 + i * 25, 71.9, 10.8, fill="paper", stroke="grey", sw=0.35,
                          dash="1.2 0.8"))
    # committed / action column
    out += panel(156, 16, 23, 69, "SCORED", "green", None, "tint_green")
    s, _ = rich(158.5, 29, "Set committed dice here. All other rolled dice are your **Action "
                "dice** (your hand).", 18.5, 7.5 * PT)
    out.append(s)
    # round summary
    out.append(rect(7, 88, W - 14, 22, fill="paper", stroke="ink", sw=0.4, r=2))
    cols = [("1 ROLL · all at once", f"Up to {SPEC['rolls_per_turn']} rolls, hold any. Spend chips "
             "(±1 each). **Score one box**, commit its dice. Scratch only if no box can score."),
            ("2 ACTION · turn order", "Place 1+ hand dice on **one** space (bid = pips) or "
             "**pass**. Beat a bid: strictly higher; outbid dice go back, that player acts next."),
            ("3 RETURN", "Resolve Cash in, Face chip, Gain a die, then shop cards left to right. "
             "All dice come home. Refresh the shop.")]
    cw = (W - 14) / 3
    for i, (hd, md) in enumerate(cols):
        x = 7 + i * cw
        if i:
            out.append(line(x, 90, x, 108, stroke="rule", sw=0.3))
        out.append(text(x + 2.5, 93.2, hd, 8 * PT, bold=True))
        s, _ = rich(x + 2.5, 96.8, md, cw - 5, 7.2 * PT)
        out.append(s)
    out.append(text(W - 6, H - 4.4, f"{NAME} {VER}", 5 * PT, anchor="end", fill="grey"))
    return "".join(out)


# --- score sheet -----------------------------------------------------------------------------
def score_sheet() -> str:
    W, _ = PAGE
    LW, NC = 70.0, 4
    CWD = (W - LW) / NC
    out = [text(0, 6.5, NAME.upper(), 5.6, bold=True, spacing="0.4"),
           text(tw(NAME.upper(), 5.6, True) + 9, 6.5, "Score sheet", 4.2),
           text(W, 3.6, f"Rules {VER}", 7 * PT, anchor="end", fill="grey"),
           text(W, 8.0, "Date ____________   Game # ____", 8 * PT, anchor="end")]
    y = 11.0

    def cells(y, h, tick=False, fill="paper"):
        o = []
        for i in range(NC):
            x = LW + i * CWD
            o.append(rect(x, y, CWD, h, fill=fill, stroke="ink", sw=0.3))
            if tick:
                o += [rect(x + 0.9, y + 0.9, 3.2, 3.2, fill="paper", stroke="grey", sw=0.25),
                      text(x + 2.5, y + 3.35, "L", 2.2, bold=True, anchor="middle", fill="grey")]
        return o

    def lbl(y, h, name, hint_, icon=None, bold=True, size=3.3):
        o = [rect(0, y, LW, h, fill="paper", stroke="ink", sw=0.3)]
        x = 2.0
        if icon:
            o.append(die(1.8, y + (h - 6.2) / 2, 6.2, icon, sw=0.35))
            x = 10.0
        o.append(text(x, y + h / 2 - (0.2 if hint_ else -1.1), name, size, bold=bold))
        if hint_:
            o.append(text(x, y + h / 2 + 3.0, hint_,
                          fit_size(hint_, LW - x - 1.5, 7 * PT, cond=True, min_size=MIN_PT * PT),
                          cond=True, fill="grey"))
        return o

    def section(y, key, title, note):
        c = SECTIONS[key]
        return [rect(0, y, W, 6.4, fill=f"tint_{c}", stroke="ink", sw=0.3),
                rect(0, y, 2.2, 6.4, fill=c),
                text(4.0, y + 4.5, title, 3.2, bold=True, spacing="0.3"),
                text(W - 2, y + 4.4, note, fit_size(note, W - 60, 7.5 * PT, cond=True),
                     anchor="end", cond=True)]

    out += lbl(y, 9, "Player", "", size=3.6)
    out += cells(y, 9)
    y += 9
    out += section(y, "upper", "UPPER", "L = filled with Loophole: in Ones–Sixes that box counts "
                   "0 toward the upper bonus")
    y += 6.4
    RH = 8.6
    cats = SPEC["categories"]
    for cid, c in cats.items():
        if c["section"] == "upper":
            out += lbl(y, RH, label(cid), f"{score_text(cid)} · commit every {c['face']}",
                       icon=c["face"])
            out += cells(y, RH, tick=True)
            y += RH
    ub = SPEC["upper_bonus"]
    lad = SPEC["jokers"]["ladder"]["effect"]["upper_bonus"]
    out += lbl(y, 7.4, "Upper total", "sum of Ones–Sixes", size=3.0)
    out += cells(y, 7.4)
    y += 7.4
    out += lbl(y, 8.6, "Upper bonus", f"+{ub['points']} if total ≥ {ub['threshold']}, not counting "
               f"L boxes · Ladder: ≥ {lad['threshold']} → +{lad['points']}", size=3.0)
    out += cells(y, 8.6)
    y += 8.6
    out += section(y, "lower", "LOWER", "Scratch = write 0, only if no open box can score")
    y += 6.4
    for cid, c in cats.items():
        if c["section"] == "lower":
            out += lbl(y, RH, label(cid), f"{score_text(cid)} · {hint(cid)}")
            out += cells(y, RH, tick=True)
            y += RH
    out += section(y, "joker", "JOKER BOXES", "write the box name; filled boxes stay if you lose "
                   "the joker")
    y += 6.4
    ref = []
    for cid, c in cats.items():
        if c["section"] == "joker":
            ref.append(f"**{label(cid)}** {score_text(cid)}"
                       + (" (max 24)" if c["score"] == "high_pair" else ""))
    ref.append(f"**2nd Large Straight** {score_text('large_straight')} (Long Run)")
    s, hh = rich(2.0, y + 3.0, " · ".join(ref), W - 4, 7.2 * PT)
    out.append(rect(0, y, W, hh + 1.6, fill="paper", stroke="ink", sw=0.3))
    out.append(s)
    y += hh + 1.6
    JH = 10.4
    for i in range(SPEC["score_sheet"]["joker_rows"]):
        out += lbl(y, JH, f"Joker box {i + 1}", "box name above, score below", size=3.0)
        out += cells(y, JH, tick=True)
        for k in range(NC):
            x = LW + k * CWD
            out.append(line(x + 5, y + 4.0, x + CWD - 1.5, y + 4.0, stroke="rule", sw=0.25))
        y += JH
    slx = SPEC["jokers"]["silver_lining"]["effect"]["end_per_zero"]
    out += lbl(y, 8.6, "Silver Lining", f"if held at game end: +{slx} per 0 on your sheet "
               "(not upper)", size=3.0)
    out += cells(y, 8.6)
    for k in range(NC):
        x = LW + k * CWD
        out.append(text(x + CWD - 2, y + 7.4, f"0s ___ × {slx}", 6.5 * PT, anchor="end",
                        fill="grey"))
    y += 8.6
    out += lbl(y, 11, "Cash in points", "half your bid, round down · keep a running total",
               size=3.0)
    out += cells(y, 11)
    y += 11
    out += lbl(y, 10, "TOTAL", "all boxes + upper bonus + Silver Lining + Cash in", size=3.8)
    out += cells(y, 10, fill="panel")
    for k in range(NC):
        out.append(rect(LW + k * CWD, y, CWD, 10, fill=None, stroke="ink", sw=0.8))
    y += 10
    out.append(text(0, y + 4.2, "Highest total wins; ties share the win. Boxes left empty at "
                    "game end score 0 (they are not 0s for Silver Lining).", 7 * PT, fill="grey"))
    return "".join(out), y + 5


# --- playtest log ----------------------------------------------------------------------------
def playtest_log() -> str:
    W, _ = PAGE
    out = [text(0, 6.5, NAME.upper(), 5.6, bold=True, spacing="0.4"),
           text(tw(NAME.upper(), 5.6, True) + 9, 6.5, "Playtest log", 4.2),
           text(W, 3.6, f"Rules {VER} · one sheet per game", 7 * PT, anchor="end", fill="grey")]
    y = 11.0
    fields = ["Date", "Group / place", "Players (count)", "Game #", "Start time", "End time"]
    fw = W / 3
    for i, f in enumerate(fields):
        x, yy = (i % 3) * fw, y + (i // 3) * 8
        out += [text(x, yy + 5, f, 8 * PT, bold=True),
                line(x + tw(f, 8 * PT, True) + 1.5, yy + 5.6, x + fw - 4, yy + 5.6,
                     stroke="rule", sw=0.3)]
    y += 18

    def head(y, title, note=""):
        return [rect(0, y, W, 6.4, fill="panel", stroke="ink", sw=0.3),
                text(2.5, y + 4.5, title, 3.2, bold=True, spacing="0.3"),
                text(W - 2, y + 4.4, note, 7.5 * PT, anchor="end", cond=True, fill="grey")]

    # minutes per round
    out += head(y, "MINUTES PER ROUND", "write the clock time at the end of each round, or minutes")
    y += 6.4
    rw = W / 14
    for i in range(14):
        lab = str(i + 1) if i < 13 else "total"
        out += [rect(i * rw, y, rw, 4.6, fill="panel", stroke="ink", sw=0.3),
                text(i * rw + rw / 2, y + 3.4, lab, 7.5 * PT, bold=True, anchor="middle"),
                rect(i * rw, y + 4.6, rw, 9, fill="paper", stroke="ink", sw=0.3)]
    y += 13.6 + 4
    # per player
    LW, NC = 62.0, 4
    CWD = (W - LW) / NC
    out += head(y, "PER PLAYER", "one column per player")
    y += 6.4
    rows = [
        ("Player", "", 7),
        ("Seat in round 1 · final score", "", 7),
        ("Won?", "", 6),
        ("Scratches (0s written)", "count · rounds", 9),
        ("Silver Lining", "held at end? · round bought · bonus", 9),
        ("Loophole", "round · rule → box · points", 9),
        ("Big Family bought", "round · bid · Six / Seven filled?", 9),
        ("Huge Straight bought", "round · bid · filled?", 9),
        ("Twin Triples bought", "round · bid · filled?", 9),
        ("Two Pair / Low Ball", "boxes filled · points", 9),
        ("Dice owned in round 13", "5–8", 7),
        ("Jokers held at end", "names", 11),
    ]
    for name, h_, h in rows:
        out += [rect(0, y, LW, h, fill="paper", stroke="ink", sw=0.3),
                text(2, y + (h / 2 + 1.1 if not h_ else h / 2 - 0.3), name, 8.5 * PT, bold=True)]
        if h_:
            out.append(text(2, y + h / 2 + 3.0, h_, 7 * PT, cond=True, fill="grey"))
        for k in range(NC):
            out.append(rect(LW + k * CWD, y, CWD, h, fill="paper", stroke="ink", sw=0.3))
        y += h
    y += 4
    # shop watch
    out += head(y, "SHOP WATCH", "cards to watch: when they appear and who takes them")
    y += 6.4
    cols = ["Card", "Round revealed", "Round taken", "Taken by", "Winning bid", "# bids on it"]
    widths = [40, 28, 28, 34, 30, 30]
    x = 0
    for c_, w in zip(cols, widths, strict=True):
        out += [rect(x, y, w, 5.4, fill="panel", stroke="ink", sw=0.3),
                text(x + 1.8, y + 3.9, c_, 7.5 * PT, bold=True)]
        x += w
    y += 5.4
    for card_ in ["Big Family", "Huge Straight", "Twin Triples", "Silver Lining", "Loophole",
                  "Couples (Two Pair)"]:
        x = 0
        for i, w in enumerate(widths):
            out.append(rect(x, y, w, 6.4, fill="paper", stroke="ink", sw=0.3))
            if i == 0:
                out.append(text(x + 1.8, y + 4.4, card_, 8 * PT, bold=True))
            x += w
        y += 6.4
    y += 4
    out += head(y, "NOTES", "rules questions, confusion, slow moments, fun moments")
    y += 6.4
    out.append(rect(0, y, W, PAGE[1] - y, fill="paper", stroke="ink", sw=0.3))
    yy = y + 7
    while yy < PAGE[1] - 2:
        out.append(line(2, yy, W - 2, yy, stroke="rule", sw=0.25))
        yy += 7
    return "".join(out), PAGE[1]


# --- TTS card sheet --------------------------------------------------------------------------
SHEET_COLS, SHEET_ROWS, SHEET_CW = 7, 4, 580


def card_sheet(card_ids: list[str]):
    """TTS deck sheet: 7×4 grid (≤10×7), ≤4096 px; last slot = card back (hidden face)."""
    from io import BytesIO

    from PIL import Image
    ch = round(SHEET_CW * CH / CW)
    sheet = Image.new("RGB", (SHEET_COLS * SHEET_CW, SHEET_ROWS * ch), "white")
    ids = card_ids + ["card-back"]
    assert len(ids) <= SHEET_COLS * SHEET_ROWS
    for i, cid in enumerate(ids):
        it = ITEMS[cid]
        im = Image.open(BytesIO(png_bytes(it["body"], it["trim"], SHEET_CW))).convert("RGB")
        xy = ((i % SHEET_COLS) * SHEET_CW, (i // SHEET_COLS) * ch)
        sheet.paste(im.resize((SHEET_CW, ch)), xy)
    assert max(sheet.size) <= 4096
    sheet.save(IMG / "cards-sheet.png", optimize=True)
    (IMG / "cards-sheet.txt").write_text(
        f"# {NAME} {VER} TTS deck sheet: {SHEET_COLS} cols × {SHEET_ROWS} rows, "
        f"{SHEET_CW}×{ch} px per card; slot {len(ids)} = back\n"
        + "\n".join(f"{i + 1} {c}" for i, c in enumerate(ids)) + "\n")


def main():
    for old in list(SRC.glob("*.svg")) + list(IMG.glob("*.png")):
        old.unlink()
    dice_faces()
    ids = jokers()
    nblank = SHEET_COLS * SHEET_ROWS - 1 - len(ids)
    write("card-blank", blank_card(), CW, CH, bleed=True, png=200)
    write("card-back", card_back(), CW, CH, bleed=True, png=200)
    for i in range(1, SPEC["players"]["max"] + 1):
        write(f"seat-{i}", seat(i), SEAT, SEAT, bleed=True, png=200)
    write("chip", chip(), CHIP_D, CHIP_D, bleed=True, png=300)
    write("action-board", action_board(), 250.0, 175.0, bleed=True, png=200)
    write("player-board", player_board(), 186.0, 116.0, bleed=True, png=200)
    body, h = score_sheet()
    write("score-sheet", body, PAGE[0], h, png=150)
    body, h = playtest_log()
    write("playtest-log", body, PAGE[0], h, png=None)
    # PNGs: web + TTS
    for name, it in ITEMS.items():
        if it["png"]:
            to_png(name, IMG / f"{name}.png")
        to_png(name, OUT / f"{name}.png", dpi=150 if it["trim"][2] > 70 else 300)
    card_sheet(ids + ["card-blank"] * nblank)
    print(f"rules {VER}: {len(ITEMS)} SVG → {SRC.relative_to(ROOT)}, "
          f"{len(list(IMG.glob('*.png')))} PNG → {IMG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

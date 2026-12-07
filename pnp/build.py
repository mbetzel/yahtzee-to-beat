"""Build print-and-play PDFs → dist/pnp/. `uv run --group build python pnp/build.py`.

Sources: art/src/*.svg (from art/render.py). Outputs:
  components-letter.pdf, components-a4.pdf  page 1 = component checklist; cut items carry 3 mm bleed
                                            + crop marks (cards: gutterless grid, bleed on the outer
                                            edge, white card borders hide small miscuts)
  rules.pdf                                 README.md typeset (Letter, wide margins: prints on A4)
Review renders → art/out/pnp-*.png (ignored).
"""

import re
import sys
from io import BytesIO
from pathlib import Path

import cairosvg
import markdown
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "art"))
from style import BLEED, CARD, PT, TIERS  # noqa: E402
from svg import circle, doc, el, line, rect, rich, shape, text, tw  # noqa: E402

from engine import RULES_VERSION, SPEC  # noqa: E402

SRC, OUT = ROOT / "art" / "src", ROOT / "dist" / "pnp"
NAME, VER = SPEC["name"], f"v{RULES_VERSION}"
PAGES = {"letter": (215.9, 279.4), "a4": (210.0, 297.0)}
MARK = 4.5      # crop mark length, mm
MARK_GAP = 1.0  # gap between bleed edge and mark


# --- embedding art/src SVGs ------------------------------------------------------------------
def load(name: str) -> tuple[str, tuple[float, ...]]:
    s = (SRC / f"{name}.svg").read_text()
    vb = tuple(float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split())
    body = s[s.index(">", s.index("<svg")) + 1: s.rindex("</svg>")]
    return body, vb


def trim_of(name: str) -> tuple[float, float, float]:
    """(bleed, trim w, trim h) for an art/src SVG (bleed = -viewBox x)."""
    _, (x, _, w, h) = load(name)
    b = -x
    return b, w - 2 * b, h - 2 * b


def place(name: str, x: float, y: float, bleed=(True, True, True, True)) -> str:
    """Place an item with its trim box at page (x, y). bleed = (left, top, right, bottom) kept."""
    body, _ = load(name)
    b, w, h = trim_of(name)
    bl, bt, br, bb = (b if k else 0.0 for k in bleed)
    vx, vy, vw, vh = -bl, -bt, w + bl + br, h + bt + bb
    return el("svg", body, x=x - bl, y=y - bt, width=vw, height=vh,
              viewBox=f"{vx:.3f} {vy:.3f} {vw:.3f} {vh:.3f}", overflow="hidden")


def crop_marks(xs, ys, x0, y0, x1, y1, b=BLEED) -> str:
    """Marks outside the bleed of block (x0, y0)-(x1, y1): xs = vertical cuts, ys = horizontal."""
    o = []
    for x in xs:
        o.append(line(x, y0 - b - MARK_GAP, x, y0 - b - MARK_GAP - MARK, sw=0.2))
        o.append(line(x, y1 + b + MARK_GAP, x, y1 + b + MARK_GAP + MARK, sw=0.2))
    for y in ys:
        o.append(line(x0 - b - MARK_GAP, y, x0 - b - MARK_GAP - MARK, y, sw=0.2))
        o.append(line(x1 + b + MARK_GAP, y, x1 + b + MARK_GAP + MARK, y, sw=0.2))
    return "".join(o)


def header(pw: float, title: str, note: str = "", x0: float = 10, x1: float | None = None) -> str:
    """Page header; card pages pass x0 / x1 inside the outer crop-mark columns."""
    x1 = pw - 10 if x1 is None else x1
    return (text(x0, 7.5, f"{NAME} {VER} · {title}", 7.5 * PT, bold=True, fill="grey")
            + text(x1, 7.5, note or "print at 100% / actual size", 7 * PT, anchor="end",
                   fill="grey"))


def page(body: str, size: tuple[float, float]) -> bytes:
    w, h = size
    return cairosvg.svg2pdf(bytestring=doc(rect(0, 0, w, h, fill="#ffffff") + body, 0, 0, w, h)
                            .encode())


# --- pages -----------------------------------------------------------------------------------
CARD_COLS, CARD_ROWS = 4, 2  # landscape: fits Letter and A4 with room for crop marks


def card_list() -> list[str]:
    ids = [f"card-{j}" for j in SPEC["jokers"]]
    for cid, c in SPEC["jokers_only"]["consumables"].items():
        ids += [f"card-{cid}"] * c["copies"]
    return ids


def card_pages(size) -> list[tuple[str, tuple]]:
    pw, ph = size[1], size[0]   # landscape
    cw, ch = CARD
    bw, bh = CARD_COLS * cw, CARD_ROWS * ch
    x0, y0 = (pw - bw) / 2, (ph - bh) / 2
    xs = [x0 + i * cw for i in range(CARD_COLS + 1)]
    ys = [y0 + i * ch for i in range(CARD_ROWS + 1)]
    marks = crop_marks(xs, ys, x0, y0, x0 + bw, y0 + bh)
    ids = card_list()
    per = CARD_COLS * CARD_ROWS
    out = []
    npages = -(-len(ids) // per)
    ids = ids + [""] * (npages * per - len(ids))   # empty slots on the last page
    for p in range(npages):
        for back in (False, True):
            o = [header(pw, f"cards {p + 1}/{npages} {'BACKS' if back else 'fronts'}",
                        "100% · duplex, long edge", xs[0] + 2, xs[-1] - 2)]
            sheet = ids[p * per:(p + 1) * per]

            def empty(r, c, sheet=sheet):   # outside the grid or an unused slot
                return not (0 <= r < CARD_ROWS and 0 <= c < CARD_COLS) or \
                    not sheet[r * CARD_COLS + c]
            for i in range(per):
                if not sheet[i]:
                    continue
                r, c = divmod(i, CARD_COLS)
                # keep bleed on every side that faces no neighbouring card
                bl = (empty(r, c - 1), empty(r - 1, c), empty(r, c + 1), empty(r + 1, c))
                if back:
                    c = CARD_COLS - 1 - c   # mirrored for duplex
                    bl = (bl[2], bl[1], bl[0], bl[3])
                o.append(place("card-back" if back else sheet[i], xs[c], ys[r], bl))
            o.append(marks)
            out.append(("".join(o), (pw, ph)))
    return out


def single(name: str, size, landscape=False, title="", note="") -> tuple[str, tuple]:
    pw, ph = (size[1], size[0]) if landscape else size
    b, w, h = trim_of(name)
    x, y = (pw - w) / 2, (ph - h) / 2
    o = [header(pw, title or name, note), place(name, x, y)]
    if b:
        o.append(crop_marks([x, x + w], [y, y + h], x, y, x + w, y + h, b))
    return "".join(o), (pw, ph)


def player_boards(size) -> list[tuple[str, tuple]]:
    pw, ph = size
    b, w, h = trim_of("player-board")
    gap = 2 * b + 2 * MARK_GAP + 4
    x = (pw - w) / 2
    y0 = (ph - (2 * h + gap)) / 2
    out = []
    for p in range(SPEC["components"]["boards"]["player"] // 2):
        o = [header(pw, f"player boards {2 * p + 1}–{2 * p + 2}")]
        for k in range(2):
            y = y0 + k * (h + gap)
            o.append(place("player-board", x, y))
            o.append(crop_marks([x, x + w], [y, y + h], x, y, x + w, y + h, b)
                     if k == 0 else
                     crop_marks([x, x + w], [y, y + h], x, y, x + w, y + h, b))
        out.append(("".join(o), (pw, ph)))
    return out


def tokens_page(size) -> tuple[str, tuple]:
    pw, ph = size
    o = [header(pw, "face chips + seat tiles")]
    n_chips = SPEC["components"]["supply"]["chips"]
    b, cd, _ = trim_of("chip")
    pitch = cd + 2 * b + 3
    cols = 4
    gx = (pw - (cols * pitch - 3)) / 2 + b
    y = 22.0
    o.append(text(pw / 2, y - 6, f"FACE CHIPS ×{n_chips}: cut on the dashed circle "
                  "(a 1-inch / 25 mm circle punch fits)", 8.5 * PT, bold=True, anchor="middle"))
    for i in range(n_chips):
        r, c = divmod(i, cols)
        o.append(place("chip", gx + c * pitch, y + r * pitch))
    y += ((n_chips + cols - 1) // cols) * pitch + 12
    o.append(text(pw / 2, y - 6, f"SEAT TILES ×{SPEC['components']['seat_tiles']}: each player "
                  "holds the tile for their seat "
                  "(turn order); swap them at the Cash in seat pick", 8.5 * PT, bold=True,
                  anchor="middle"))
    b, sw, sh = trim_of("seat-1")
    gap = 2 * b + 2 * MARK_GAP + MARK + 2
    x0 = (pw - (2 * sw + gap)) / 2
    for i in range(SPEC["components"]["seat_tiles"]):
        r, c = divmod(i, 2)
        x, yy = x0 + c * (sw + gap), y + 4 + r * (sh + gap)
        o.append(place(f"seat-{i + 1}", x, yy))
        o.append(crop_marks([x, x + sw], [yy, yy + sh], x, yy, x + sw, yy + sh, b))
    return "".join(o), (pw, ph)


def checklist(size, npages: dict[str, str]) -> tuple[str, tuple]:
    pw, ph = size
    comp = SPEC["components"]
    pmax = SPEC["players"]["max"]
    ncards = len(card_list())
    x0, w = 15.0, pw - 30
    o = [text(x0, 20, NAME.upper(), 7.0, bold=True, spacing="0.5"),
         text(x0, 28, f"Print-and-play · rules {VER} · playtest build", 4.0),
         text(pw - 15, 20, "page 1: component checklist", 8 * PT, anchor="end", fill="grey")]
    md = ("**Print at 100% / actual size** (no fit-to-page). Cut items have 3 mm bleed and crop "
          "marks: cut on the lines the marks point to. Cards are a gutterless grid: cut each full "
          "row and column line across the sheet. Card backs follow each fronts page (duplex, "
          "flip on long edge) or glue them on. Card stock (200–300 gsm) recommended for cards, "
          "boards, chips and seat tiles.")
    s, h = rich(x0, 36, md, w, 9 * PT, cond=False)
    o.append(s)
    y = 36 + h + 4
    tiers = {t: sum(1 for j in SPEC["jokers"].values() if j["tier"] == t)
             for t in ("common", "uncommon")}
    rows = [
        ("Joker cards", f"{len(SPEC['jokers'])}", npages["cards"], "cut",
         f"one of each joker ({tiers['common']} common, {tiers['uncommon']} uncommon)"),
        ("Long Arms cards", f"{comp['consumable_cards']}", npages["cards"], "cut",
         "Jokers-only variant only: leave out of the standard game"),
        ("Card backs", f"{ncards}", npages["cards"], "cut", "duplex or glue"),
        ("Action board", f"{comp['boards']['central']}", npages["action"], "cut",
         "shop row cards lie above its top edge"),
        ("Player boards", f"{comp['boards']['player']}", npages["players"], "cut",
         "one per player"),
        ("Face chips", f"{comp['supply']['chips']}", npages["tokens"], "cut",
         "shared supply, hard cap"),
        ("Seat tiles", f"{comp['seat_tiles']}", npages["tokens"], "cut",
         "1–4: each player holds their seat (turn order)"),
        ("Score sheet", f"{comp['score_pad']}+", npages["score"], "—",
         "one per game, 4 player columns"),
        ("Playtest log", "1+", npages["log"], "—", "one per game (please fill in)"),
        ("Rules", "1", "rules.pdf", "—", "separate PDF"),
    ]
    cols = [("", 7), ("Component", 42), ("Qty", 14), ("Page", 18), ("Cut", 12), ("Notes", 0)]
    cols[-1] = ("Notes", w - sum(c[1] for c in cols))
    o.append(rect(x0, y, w, 7, fill="panel", stroke="ink", sw=0.3))
    cx = x0
    for nm, cw in cols:
        o.append(text(cx + 1.8, y + 4.9, nm, 8.5 * PT, bold=True))
        cx += cw
    y += 7
    for r in rows:
        o.append(rect(x0, y, w, 7.6, fill="paper", stroke="ink", sw=0.3))
        o.append(rect(x0 + 1.8, y + 1.9, 3.8, 3.8, fill="paper", stroke="ink", sw=0.35))
        cx = x0 + cols[0][1]
        for i, v in enumerate(r):
            cw = cols[i + 1][1]
            o.append(text(cx + 1.8, y + 5.2, v, (8.5 if i < 4 else 7.5) * PT, bold=i == 0,
                          cond=i == 4))
            cx += cw
        y += 7.6
    y += 7
    o.append(text(x0, y, "YOU ALSO NEED", 3.4, bold=True, spacing="0.3"))
    y += 2
    d6 = comp["d6_per_player"]
    need = [f"**{d6 * pmax} standard d6** ({d6} per player: {SPEC['setup']['dice']} to start + "
            f"{d6 - SPEC['setup']['dice']} in reserve). Any plain dice; 16 mm fit the board slots.",
            "A pencil per player.",
            "Optional: card sleeves (63.5 × 88.9 mm poker size) and a timer for the playtest log."]
    for md in need:
        s, h = rich(x0 + 4, y + 4, md, w - 4, 9 * PT, cond=False)
        o.append(circle(x0 + 1.4, y + 3.1, 0.7, fill="ink"))
        o.append(s)
        y += h + 1.6
    y += 6
    o.append(text(x0, y, "COLOUR KEY (always with a word and a shape)", 3.4, bold=True,
                  spacing="0.3"))
    y += 7
    cx = x0
    for t in TIERS.values():
        lab = t["label"] if t["label"] != "VARIANT" else "VARIANT (Long Arms)"
        o.append(shape(t["shape"], cx + 2, y - 1.2, 1.5, fill=t["colour"], stroke="ink"))
        o.append(text(cx + 5, y, lab, 8.5 * PT, bold=True))
        cx += 9 + tw(lab, 8.5 * PT, True)
    y += 8
    s, _ = rich(x0, y, "Score sheet sections: **UPPER** (blue band), **LOWER** (green), **JOKER "
                "BOXES** (pink). Board spaces: Cash in (circle), Face chip (square), Gain a die "
                "(diamond).", w, 9 * PT, cond=False)
    o.append(s)
    o.append(text(pw / 2, ph - 12, f"{NAME} {VER} · generated from spec/game.yaml + README.md",
                  7 * PT, anchor="middle", fill="grey"))
    return "".join(o), (pw, ph)


def components(paper: str) -> Path:
    size = PAGES[paper]
    pages: list[tuple[str, tuple]] = []
    cards = card_pages(size)
    n = 2
    idx = {"cards": f"{n}–{n + len(cards) - 1}"}
    n += len(cards)
    idx["action"] = str(n)
    n += 1
    pb = player_boards(size)
    idx["players"] = f"{n}–{n + len(pb) - 1}" if len(pb) > 1 else str(n)
    n += len(pb)
    idx["tokens"], idx["score"], idx["log"] = str(n), str(n + 1), str(n + 2)
    pages.append(checklist(size, idx))
    pages += cards
    pages.append(single("action-board", size, landscape=True, title="Action board"))
    pages += pb
    pages.append(tokens_page(size))
    pages.append(single("score-sheet", size, title="score sheet",
                        note="photocopy: one per game"))
    pages.append(single("playtest-log", size, title="playtest log",
                        note="photocopy: one per game"))
    writer = PdfWriter()
    review = paper == "letter"
    for i, (body, sz) in enumerate(pages):
        writer.append(PdfReader(BytesIO(page(body, sz))))
        if review:
            svg_ = doc(rect(0, 0, *sz, fill="#ffffff") + body, 0, 0, *sz)
            png = cairosvg.svg2png(bytestring=svg_.encode(), output_width=round(sz[0] / 25.4 * 110))
            (ROOT / "art" / "out" / f"pnp-{i + 1:02d}.png").write_bytes(png)
    writer.add_metadata({"/Title": f"{NAME} {VER} components ({paper})"})
    out = OUT / f"components-{paper}.pdf"
    with out.open("wb") as f:
        writer.write(f)
    return out


# --- rules -----------------------------------------------------------------------------------
def _lookup(key: str):
    v = SPEC
    for k in key.split("."):
        if not isinstance(v, dict) or k not in v:
            return None
        v = v[k]
    return v if isinstance(v, (int, float, str)) else None


def box_table() -> str:
    """Scoring table from spec (README points to `categories`)."""
    import render as R
    cats = SPEC["categories"]
    rows = ["| Box | You need | Score |", "|---|---|---|",
            "| Ones–Sixes | every die showing that number (at least one) | count × number |"]
    for cid, c in cats.items():
        if c["section"] == "upper":
            continue
        nm = R.label(cid) + (" *(joker box)*" if c["section"] == "joker" else "")
        rows.append(f"| {nm} | {R.hint(cid)} | {R.score_text(cid)} |")
    return "\n".join(rows)


def rules_md() -> str:
    md = (ROOT / "README.md").read_text()
    md = md.split("\n---\n")[0]                                       # dev footer
    md = re.sub(r"\n## Sim comparisons \(not rules\).*?(?=\n## |\Z)", "\n", md, flags=re.S)
    md = re.sub(r"^(Rules v[\d.]+) — \*.*\*$", r"\1 — playtest draft", md, flags=re.M)
    md = re.sub(r"^- Full list: .*\n", "", md, flags=re.M)
    md = md.replace("Categories: `categories`.", "\n" + box_table() + "\n\n")
    md = md.replace("score per `categories`", "score per the table above")
    md = re.sub(r"\(`[^`\n]+` = [^)]*\)\s*", "", md)                  # (`board` = x; ...)
    md = re.sub(r"`[^`\n]+` (\w+) \((\d+); ", r"\2 \1 (", md)         # `k` jokers (4; -> 4 jokers (
    md = re.sub(r"\(`[^`\n]+`, ", "(", md)                            # (`key`, 4; -> (4;
    md = re.sub(r"`[^`\n]+` \(([^)]+)\)", r"\1", md)                 # `key` (5) -> 5
    md = re.sub(r"\(`[^`\n]+`: ", "(", md)                            # (`key`: x -> (x
    md = re.sub(r"`[^`\n]+`: ", "", md)                               # `key`: 3 -> 3
    md = re.sub(r"\s*\(`[^`\n]+`(?:; [^)]*)?\)", "", md)              # (`key`) -> ''

    def sub(m):
        v = _lookup(m.group(1))
        return str(v) if v is not None else m.group(0)
    md = re.sub(r"`([a-z_][a-z0-9_.]*)`", sub, md)
    # python-markdown: nested lists need 4-space indents and lists need a blank line before
    md = re.sub(r"^  (- )", r"    \1", md, flags=re.M)
    out, prev = [], ""
    for ln in md.split("\n"):
        is_item = re.match(r"^(- |\d+\. )", ln)
        if is_item and prev.strip() and not re.match(r"^(\s*- |\d+\. |\s{2,})", prev):
            out.append("")
        out.append(ln)
        prev = ln
    return "\n".join(out)


CSS = """
@page { size: Letter; margin: 22mm 24mm 20mm 24mm;
  @bottom-center { content: "%(name)s %(ver)s · rules · page " counter(page) " of " counter(pages);
                   font: 8pt "DejaVu Sans"; color: #4d4d4d; } }
body { font: 10pt/1.42 "DejaVu Sans", sans-serif; color: #1a1a1a; }
h1 { font-size: 22pt; letter-spacing: 1pt; margin: 0 0 2mm; }
h1 + p { color: #4d4d4d; margin-top: 0; }
h2 { font-size: 13pt; border-bottom: 1.2pt solid #1a1a1a; padding-bottom: 1mm; margin-top: 7mm;
     break-after: avoid; }
h3 { font-size: 11pt; margin: 4mm 0 1mm; break-after: avoid; }
table { border-collapse: collapse; width: 100%%; margin: 2mm 0 3mm; font-size: 8.6pt; }
th, td { border: 0.5pt solid #9a9488; padding: 1.2mm 1.6mm; vertical-align: top; text-align: left; }
th { background: #f2eee3; } tr { break-inside: avoid; }
code { font: 8.5pt "DejaVu Sans Mono", monospace; color: #4d4d4d; }
pre { background: #f2eee3; padding: 2mm 3mm; font-size: 8.5pt; break-inside: avoid; }
pre code { color: #1a1a1a; }
li { margin: 0.6mm 0; } ul, ol { padding-left: 6mm; }
"""


def rules() -> Path:
    import weasyprint
    html = markdown.markdown(rules_md(), extensions=["tables", "fenced_code", "sane_lists"])
    html = (f"<html><head><meta charset='utf-8'><title>{NAME} {VER} rules</title>"
            f"<style>{CSS % {'name': NAME, 'ver': VER}}</style></head><body>{html}</body></html>")
    out = OUT / "rules.pdf"
    doc_ = weasyprint.HTML(string=html).render()
    doc_.write_pdf(out)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "art" / "out").mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.pdf"):
        f.unlink()
    for p in (components("letter"), components("a4"), rules()):
        print(p.relative_to(ROOT), len(PdfReader(p).pages), "pages")


if __name__ == "__main__":
    main()

"""Tiny SVG toolkit shared by art/render.py and pnp/build.py. Units: mm."""

import re
from functools import lru_cache

from PIL import ImageFont
from style import FONT, FONT_COND, FONT_FILES, PALETTE

C = PALETTE
SLACK = 1.07  # raster hinting renders up to ~6% wider than the TrueType advances


def n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def col(c: str | None) -> str:
    return "none" if c is None else C.get(c, c)


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def el(tag: str, body: str | None = None, **a) -> str:
    parts = []
    for k, v in a.items():
        if v is None:
            continue
        k = k.rstrip("_").replace("_", "-")
        if isinstance(v, float):
            v = n(v)
        parts.append(f'{k}="{v}"')
    attrs = " ".join(parts)
    return f"<{tag} {attrs}/>" if body is None else f"<{tag} {attrs}>{body}</{tag}>"


def doc(body: str, x: float, y: float, w: float, h: float) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(w)}mm" height="{n(h)}mm" '
            f'viewBox="{n(x)} {n(y)} {n(w)} {n(h)}">\n{body}\n</svg>\n')


def rect(x, y, w, h, fill="paper", stroke=None, sw=0.3, r=0.0, dash=None, opacity=None) -> str:
    return el("rect", x=float(x), y=float(y), width=float(w), height=float(h),
              rx=float(r) if r else None, fill=col(fill), stroke=col(stroke),
              stroke_width=float(sw) if stroke else None, stroke_dasharray=dash,
              opacity=opacity)


def line(x1, y1, x2, y2, stroke="ink", sw=0.3, dash=None) -> str:
    return el("line", x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2),
              stroke=col(stroke), stroke_width=float(sw), stroke_dasharray=dash,
              stroke_linecap="round")


def circle(cx, cy, r, fill="paper", stroke=None, sw=0.3, dash=None) -> str:
    return el("circle", cx=float(cx), cy=float(cy), r=float(r), fill=col(fill),
              stroke=col(stroke), stroke_width=float(sw) if stroke else None,
              stroke_dasharray=dash)


def path(d, fill="none", stroke="ink", sw=0.3, dash=None, join="round") -> str:
    return el("path", d=d, fill=col(fill), stroke=col(stroke),
              stroke_width=float(sw) if stroke else None, stroke_dasharray=dash,
              stroke_linejoin=join, stroke_linecap="round")


@lru_cache
def _font(cond: bool, bold: bool):
    return ImageFont.truetype(FONT_FILES[(cond, bold)], 200)


def tw(s: str, size: float, bold=False, cond=False) -> float:
    """Text width in mm for font size `size` mm."""
    return _font(cond, bold).getlength(s) * size / 200


def text(x, y, s, size, bold=False, cond=False, anchor="start", fill="ink", italic=False,
         spacing=None) -> str:
    return el("text", esc(str(s)), x=float(x), y=float(y), font_size=float(size),
              font_family=FONT_COND if cond else FONT,
              font_weight="bold" if bold else None, font_style="italic" if italic else None,
              text_anchor=anchor if anchor != "start" else None, fill=col(fill),
              letter_spacing=spacing)


def fit_size(s, width, size, bold=False, cond=False, min_size=0.0) -> float:
    w = tw(s, size, bold, cond) * SLACK
    return max(min_size, size * width / w) if w > width else size


# --- rich text: **bold** markdown subset, wrapped by measured width -------------------------
def tokens(md: str) -> list[tuple[str, bool, bool]]:
    """[(word, bold, space_before)]."""
    out, space = [], False
    for i, part in enumerate(re.split(r"\*\*", md)):
        bold = i % 2 == 1
        for m in re.finditer(r"(\s*)(\S+)", part):
            out.append((m.group(2), bold, bool(m.group(1)) or (space and m.start() == 0)))
            space = False
        space = part[-1:].isspace() if part else space
    return out


def wrap(md: str, width: float, size: float, cond=True) -> list[list[tuple[str, bool]]]:
    """Lines of (segment, bold); greedy, breaks only at spaces."""
    lines: list[list[list]] = [[]]
    cur = 0.0
    for word, bold, sp in tokens(md):
        w = tw(word, size, bold, cond)
        gap = tw(" ", size, False, cond) if (sp and lines[-1]) else 0.0
        if lines[-1] and sp and cur + gap + w > width:
            lines.append([])
            cur, gap = 0.0, 0.0
        line_ = lines[-1]
        if line_ and line_[-1][1] == bold:
            line_[-1][0] += (" " if gap else "") + word
        else:
            line_.append([(" " if gap else "") + word, bold])
        cur += gap + w
    return [[(s, b) for s, b in ln] for ln in lines if ln]


def rich(x, y, md, width, size, lh=1.22, cond=True, fill="ink",
         anchor="start") -> tuple[str, float]:
    """Render wrapped rich text from baseline y (one <text> per line, bold runs as <tspan>,
    so the renderer spaces the runs). Returns (svg, height used)."""
    out = []
    lines = wrap(md, width / SLACK, size, cond)
    for i, ln in enumerate(lines):
        body = "".join(esc(s) if not b else el("tspan", esc(s), font_weight="bold")
                       for s, b in ln)
        out.append(el("text", body, x=float(x), y=float(y + i * size * lh), font_size=float(size),
                      font_family=FONT_COND if cond else FONT, fill=col(fill),
                      text_anchor=anchor if anchor != "start" else None))
    return "".join(out), len(lines) * size * lh


def rich_fit(x, y, md, width, height, size, min_size, lh=1.22, cond=True, **kw):
    """Shrink until it fits `height`. Returns (svg, size used, height used)."""
    s = size
    while True:
        lines = wrap(md, width / SLACK, s, cond)
        if len(lines) * s * lh <= height or s <= min_size:
            svg, h = rich(x, y + s * 0.8, md, width, s, lh, cond, **kw)
            return svg, s, h
        s -= 0.05


# --- dice + shapes ---------------------------------------------------------------------------
PIPS = {1: [(1, 1)], 2: [(2, 0), (0, 2)], 3: [(2, 0), (1, 1), (0, 2)],
        4: [(0, 0), (2, 0), (0, 2), (2, 2)], 5: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2)],
        6: [(0, 0), (0, 1), (0, 2), (2, 0), (2, 1), (2, 2)]}


def die(x, y, s, v, fill="paper", stroke="ink", pip="ink", sw=None, dash=None) -> str:
    sw = s * 0.06 if sw is None else sw
    out = [rect(x, y, s, s, fill=fill, stroke=stroke, sw=sw, r=s * 0.18, dash=dash)]
    for c, r in PIPS.get(v, []):
        out.append(circle(x + s * (0.25 + 0.25 * c), y + s * (0.25 + 0.25 * r), s * 0.09,
                          fill=pip))
    return "".join(out)


def shape(kind, cx, cy, r, fill="ink", stroke=None, sw=0.25) -> str:
    if kind == "circle":
        return circle(cx, cy, r, fill=fill, stroke=stroke, sw=sw)
    if kind == "diamond":
        k = r * 1.15
        d = f"M{n(cx)} {n(cy - k)} L{n(cx + k)} {n(cy)} L{n(cx)} {n(cy + k)} " \
            f"L{n(cx - r * 1.15)} {n(cy)} Z"
        return path(d, fill=fill, stroke=stroke, sw=sw)
    return rect(cx - r * 0.9, cy - r * 0.9, r * 1.8, r * 1.8, fill=fill, stroke=stroke, sw=sw)


def arrow(x1, y, x2, sw=0.4, stroke="ink", head=1.2) -> str:
    return (line(x1, y, x2 - head * 0.4, y, stroke=stroke, sw=sw)
            + path(f"M{n(x2 - head)} {n(y - head * 0.6)} L{n(x2)} {n(y)} "
                   f"L{n(x2 - head)} {n(y + head * 0.6)} Z", fill=stroke, stroke=stroke,
                   sw=sw * 0.5))


def top_round_band(x, y, w, h, r, fill) -> str:
    d = (f"M{n(x)} {n(y + h)} L{n(x)} {n(y + r)} Q{n(x)} {n(y)} {n(x + r)} {n(y)} "
         f"L{n(x + w - r)} {n(y)} Q{n(x + w)} {n(y)} {n(x + w)} {n(y + r)} "
         f"L{n(x + w)} {n(y + h)} Z")
    return path(d, fill=fill, stroke=None)

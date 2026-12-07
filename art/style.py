"""Shared palette + type. Colour-blind safe (Okabe-Ito); never encode meaning by colour alone.

Every coloured cue is paired with a word and/or a shape (tier: circle / diamond / square).
Units: SVG is authored in mm. 1 pt = PT mm.
"""

PALETTE = {
    "ink": "#1a1a1a", "paper": "#fffdf7",
    "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73", "yellow": "#F0E442",
    "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7",
    # neutrals (not meaning-bearing)
    "grey": "#4d4d4d",      # secondary text, >= 7:1 on paper
    "rule": "#9a9488",      # thin lines, cut guides
    "panel": "#f2eee3",     # panel fills
    "tint_sky": "#dcEEF9", "tint_orange": "#fbecc8", "tint_green": "#cdeee3",
    "tint_purple": "#f5e1ec", "tint_blue": "#d3e5f2",
}
FONT = "DejaVu Sans, Arial, sans-serif"
FONT_COND = "DejaVu Sans Condensed, Arial Narrow, sans-serif"
# TrueType files used to measure text for wrapping (Pillow searches system font dirs).
FONT_FILES = {
    (False, False): "DejaVuSans.ttf", (False, True): "DejaVuSans-Bold.ttf",
    (True, False): "DejaVuSansCondensed.ttf", (True, True): "DejaVuSansCondensed-Bold.ttf",
}
DPI = 300          # print reference
PT = 25.4 / 72     # mm per point
MIN_PT = 6.0       # smallest rules-bearing text at print size
BLEED = 3.0        # mm, cut items
CARD = (63.5, 88.9)  # poker, mm
DIE_MM = 16.0      # physical d6 slot

# Card tiers: colour + shape + word.
TIERS = {
    "common":     {"colour": "sky", "tint": "tint_sky", "shape": "circle", "label": "COMMON"},
    "uncommon":   {"colour": "orange", "tint": "tint_orange", "shape": "diamond",
                   "label": "UNCOMMON"},
    "consumable": {"colour": "green",  "tint": "tint_green",  "shape": "square",
                   "label": "VARIANT"},
}
# Score-sheet sections: colour band + section word.
SECTIONS = {"upper": "blue", "lower": "green", "joker": "purple"}

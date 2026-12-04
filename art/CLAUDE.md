# art — code-generated SVG
- `style.py` palette/fonts/DPI (single source). `render.py` builds SVG into `art/src/` from `spec/game.yaml`, then PNG → `dist/img/` (committed; web + TTS consume).
- Hand-authored SVGs also live in `art/src/`. Scratch renders → `art/out/` (ignored).
- Add render deps (e.g. `cairosvg`, needs system `libcairo2`) to root `pyproject.toml` group `build`.

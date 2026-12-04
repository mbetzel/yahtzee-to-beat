# pnp — print-and-play PDFs
`build.py` → `dist/pnp/`: `rules.pdf` (from README), `components-letter.pdf`, `components-a4.pdf`.
- Sources: PNG/SVG from `dist/img/` + `art/src/`. 3 mm bleed + crop marks on cut items. Page 1 = component checklist.
- Add PDF deps (e.g. `reportlab`) to root `pyproject.toml` group `build`.

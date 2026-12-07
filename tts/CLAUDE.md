# tts — Tabletop Simulator module
- `template.json` base save (table, sky, objects). `lua/global.lua` + `lua/<object>.lua`. `lua/ui.xml` Global XmlUI. `build.py` → `dist/tts/yahtzee-to-beat.json` (committed); `smoke.lua.txt` = Lua stub harness for test_build (needs `lupa`, skipped if absent).
- Images by URL only: `build.IMG_URL + <file>` from `dist/img/` (repo is public; push before testing in TTS).
- User installs: copy JSON to `~/Documents/My Games/Tabletop Simulator/Saves/` (Windows side of WSL: `/mnt/c/Users/<user>/Documents/...`).
- Tests `tts/test_build.py`: valid JSON, unique GUIDs, every image referenced exists in `dist/img/`.

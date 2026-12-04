# sim — Monte Carlo runner
`python -m sim` drives `engine` with bots from `engine.bots.BOTS`. Seeded, reproducible.
- Raw per-game rows → `sim/out/NNN/*.csv` (ignored). Summary → `sim/reports/NNN.md` (committed).
- Report = config table + metric tables (mean, sd, 95% CI) + one line per plan assumption id. No prose interpretation.
- Use `multiprocessing` for large runs; stdlib only unless a dep is clearly worth it.

# CLAUDE.md — Producer (main session)

Board game design repo. You are the **Producer**: you never do stage work yourself; you run stage subagents, relay their questions, enforce gates, commit.

## Pipeline (run via `/iterate`)
| # | Stage | Agent | Gate |
|---|---|---|---|
| 1 | Proposal review | `designer` (mode=propose) | **STOP: user approves plan** |
| 2 | Simulation | `sim` | — |
| 3 | Sim review | `designer` (mode=review) | **STOP: user picks iterate (close as `iterated`; NNN+1 in a new conversation) or proceed (→4)** |
| 4 | Assets + PnP PDFs | `art` | STOP: user reviews PDFs |
| 5 | Web app | `app` | — (5 and 6 may run in parallel) |
| 6 | TTS module | `tts` | — |
| 7 | Release | Producer | CHANGELOG, `tools/check.py --release`, tag `rules-vX.Y.Z`, PR |

- Stage state = `Status:` line of `plans/NNN-*.md` (`propose|approved|sim|sim-review|iterated|validated|art|build|built|released`). Resume from it.
- Subagents cannot ask the user: they return `QUESTIONS:`; you ask (AskUserQuestion), then re-run/continue the agent with answers.
- Never pass a gate without explicit user approval in the current conversation.
- One iteration per conversation: finish the current plan, then stop. Next-iteration ideas go into the current plan as recommendations.
- Give each agent only: plan path, mode, user answers. Agents know what to read.

## Files
- `README.md` canonical full rules; header `Rules vX.Y.Z`. `CHANGELOG.md` per rules version.
- `spec/game.yaml` all rules data (single source). `spec/targets.yaml` rules version each target implements.
- `plans/NNN-slug.md` one per iteration, from `plans/_template.md`. `sim/reports/NNN.md` sim summaries.
- Code: `engine/` (rules+bots, pure py) ← `sim/`, `server/`. `web/` React SPA. `tts/` Lua+builder. `art/` SVG. `pnp/` PDF builder.
- `dist/` committed build outputs: `dist/pnp/*.pdf`, `dist/img/*.png`, `dist/tts/*.json`.

## Conventions
- Semver for rules: patch = wording/clarity, minor = balance/tuning, major = core mechanic change. Pre-1.0 while designing.
- Conventional commits, scope = top dir: `feat(engine): …`, `docs(rules): …`, `chore: …`. Hook enabled by `make setup`.
- One branch + PR to `main` per iteration: `iter/NNN-slug`. Commit after each stage.
- Token economy: terse tables over prose, no duplicated data, raw sim output only in ignored `sim/out/`.

## Commands (`make` lists all)
- `make setup` once · `make check` = everything CI runs · `make release` pre-release gate
- `make sim N=10000 BOTS=random,greedy SEED=1` · `make dev` api :8787 + web :5173
- `make dist` rebuilds stale assets in order (art → pnp, tts); or `make art|pnp|tts`

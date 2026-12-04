# 000 — Project setup
Status: released | Rules: 0.0.0 | Date: 2026-12-03

## Goal
Scaffold repo + agent pipeline so each game idea flows through 6 gated stages. No game logic yet.

## Proposal review — findings
1. **Gates need an orchestrator.** Subagents can't talk to the user or spawn other agents. The main session acts as Producer: runs each stage's subagent, relays its questions, stops at gates. Encoded in `CLAUDE.md`.
2. **"Same bots" ⇒ shared engine.** Rules + bots live in one Python package `engine/`, imported by both `sim/` and `server/`. No duplicate logic.
3. **TTS can't run Python.** TTS module is Lua; rules re-implemented in Lua (or light scripting + manual play). Shared *data* (dice, categories, scoring tables) comes from `spec/game.yaml` so every target is generated from one source.
4. **Asset generation.** Claude produces vector art via code (SVG → PNG/PDF). Raster/illustrative art needs an external tool or you. 
5. **TTS assets need public URLs.** Repo is public → raw.githubusercontent.com URLs work.
6. **Version drift.** Every target records the rules version it implements; `tools/check` fails if any lags `README.md`.
7. **Stage order.** After sim sign-off: Graphic Designer first (assets feed web + TTS), then App + TTS engineers can run in parallel.

## Pipeline (per iteration NNN)
| # | Stage | Agent | Model | Writes | Gate |
|---|---|---|---|---|---|
| 1 | Proposal review | `designer` | opus | `plans/NNN-*.md`, `spec/game.yaml`, README rules draft | **user approves plan** |
| 2 | Simulation | `sim` | sonnet | `engine/`, `sim/`, `sim/reports/NNN.md` | — |
| 3 | Sim review | `designer` | opus | plan §Results | **user: iterate (→1) or proceed (→4)** |
| 4 | Assets | `art` | opus | `art/`, `pnp/` | user reviews PDFs |
| 5 | Web app | `app` | sonnet | `server/`, `web/` | — |
| 6 | TTS module | `tts` | sonnet | `tts/` | — |
Finish: bump rules semver, CHANGELOG, tag `rules-vX.Y.Z`.

Driven by a `/iterate` skill (stage state lives in the plan file's `Status:` line, so a fresh session can resume).

## Layout (short names, one concern per dir)
```
CLAUDE.md          orchestrator rules, conventions (lean, <80 lines)
README.md          canonical full rules; `Rules vX.Y.Z` header
CHANGELOG.md       rules changes by semver
.claude/agents/    designer art sim app tts (.md each)
.claude/skills/    iterate/
plans/             NNN-slug.md, fixed template
spec/game.yaml     machine-readable components/constants
engine/            py pkg: state, rules, bots (pure, no I/O)
sim/               Monte Carlo runner; reports/ committed, out/ ignored
server/            FastAPI, imports engine
web/               React + Vite + TS SPA
tts/               Lua scripts + save-JSON builder
art/               SVG sources + render scripts
pnp/               PDF builder
dist/              build outputs (committed)
tools/             check (version sync), commit-msg hook
```
Per-dir `CLAUDE.md` only where an agent needs local context; agent prompts list exactly which files to read.

## Token rules
- Plans/reports use fixed terse templates; tables over prose.
- Sim reports: summary stats only, raw data in ignored `sim/out/`.
- `.claude/settings.json` denies reads of `node_modules`, `.venv`, `sim/out`, lockfiles (`dist/` stays readable so `art` can review renders).
- Rules data lives once in `spec/game.yaml`; README prose references it, never duplicates tables in code.

## Tooling defaults
Python 3.14 + uv workspace (`engine`, `sim`, `server`), pytest, ruff. Node 26 + npm, Vite, TS, vitest. PDFs via reportlab (or SVG→PDF via cairosvg). GitHub Actions: lint + test + `tools/check`. Conventional commits enforced by a local commit-msg hook (no Node at root); scopes = dir names (`feat(engine): …`, `docs(rules): …`). Rules start at `0.1.0`; `1.0.0` = first rules you call playtest-ready.

## Setup tasks
1. Root files: CLAUDE.md, README skeleton, CHANGELOG, .gitignore, plan template.
2. Agent defs ×5 + `/iterate` skill.
3. uv workspace + empty `engine`/`sim`/`server` packages with smoke tests.
4. Vite React TS scaffold in `web/`.
5. `tts/`, `art/`, `pnp/` stubs with build entry points.
6. `tools/check` + commit-msg hook + CI workflow.
7. Commit (`chore: scaffold …`), push, PR → main.

## Decisions (2026-12-03)
- Q1 Art: code-generated SVG only.
- Q2 Web: local play, humans hot-seat + bots; REST backend.
- Q3 Git: branch + PR to main per iteration.
- Q4 Binaries: committed to `dist/` (TTS loads raw GitHub URLs).

## Build notes
- Stage statuses: `propose|approved|sim|sim-review|iterated|validated|art|build|built|released` (CLAUDE.md, `/iterate`).
- `spec/targets.yaml` tracks per-target rules version; `tools/check.py` warns on drift, `--release` fails.
- Added Makefile (user installed make): `check`, `dev`, stamp-tracked `dist` (art → pnp, tts), `release`. API port 8787 (8000 taken locally).
- Deviations: Web lint = oxlint (Vite default). Test client uses `httpx2` (Starlette deprecation). Python pinned 3.14 via `.python-version`.
- Art/PDF deps (cairosvg/reportlab) deferred to first `art` stage.

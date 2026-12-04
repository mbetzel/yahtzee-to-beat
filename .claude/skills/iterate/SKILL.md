---
name: iterate
description: Run or resume a game-design iteration through the gated pipeline (designer → sim → designer review → art → app + tts → release). Use when the user gives a rules proposal/change or says to continue an iteration.
---
# /iterate [proposal | NNN]

1. **Locate.** Highest `plans/NNN-*.md`. If its Status is `released` (or none exist) and the user gave a proposal: create `plans/NNN+1-slug.md` from `_template.md`, paste the proposal into §Proposal, branch `iter/NNN-slug` from `main`. Else resume from Status.
2. **Dispatch** by Status (each stage = one Agent call, `subagent_type` = agent name; pass plan path + mode + any user answers):

| Status | Run | Then |
|---|---|---|
| new | `designer` mode=propose | Show summary + questions. **Gate**: on approval set `approved`, commit `docs(plans): NNN proposal` |
| approved | `sim` | commit `feat(engine): …` / `feat(sim): …` |
| sim | `designer` mode=review | **Gate**: show Results. Iterate → Status `iterated`, start NNN+1 (same branch) seeded with the recommended changes. Proceed → `validated` |
| validated | `art` (sets `art`) | commit `feat(art): …`. **Gate**: user reviews `dist/pnp/`; on approval set `build` |
| build | `app` and `tts` in parallel (two Agent calls, one message) | commit each scope; set `built` |
| built | Producer release: CHANGELOG entry; README/spec/targets versions all equal plan's, `uv run python tools/check.py --release`, commit `docs(rules): release vX.Y.Z`, push, PR, tag `rules-vX.Y.Z` after merge | Status `released` |

On resume, Status `propose`, `sim-review` or `art` means a gate is pending: re-present it, don't re-run the agent.

3. **Relay questions.** Any `QUESTIONS:` from an agent → AskUserQuestion (≤4 per call, agent's recommendation first) → record answers in plan §Decisions → SendMessage the same agent to continue.
4. **Stop** at every gate; end the turn with the gate question. Never auto-advance past a gate.
5. Keep your own messages terse: stage, result, gate question.

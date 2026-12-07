---
name: iterate
description: Run or resume a game-design iteration through the gated pipeline (designer → sim → designer review → art → app + tts → release). Use when the user gives a rules proposal/change or says to continue an iteration.
---
# /iterate [proposal | NNN]

**One iteration per conversation.** Take a single plan from its current Status to its end (review gate → `iterated`, or `released`), then stop. The next iteration starts only in a new conversation, at the user's request. If next-iteration ideas come up early, record them as recommendations in the current plan (§Results / §Decisions). Never create NNN+1 in the same conversation.

1. **Locate.** Highest `plans/NNN-*.md`.
   - Status `released` or `iterated` (or no plans) and the user asks for a new iteration: create `plans/NNN+1-slug.md` from `_template.md`.
     - Fill §Proposal from the user's proposal and/or the previous plan's recommendations (from §Results, plus anything later in §Decisions).
     - Branch: after `released`, branch `iter/NNN+1-slug` from `main`. After `iterated` with an unmerged branch, continue on the previous plan's branch.
   - Otherwise resume from Status.
2. **Dispatch** by Status (each stage = one Agent call, `subagent_type` = agent name; pass plan path + mode + any user answers):

| Status | Run | Then |
|---|---|---|
| new | `designer` mode=propose | Show summary + questions. **Gate**: on approval set `approved`, commit `docs(plans): NNN proposal` |
| approved | `sim` | commit `feat(engine): …` / `feat(sim): …` |
| sim | `designer` mode=review (Results always end with recommendations for the next iteration) | **Gate**: show Results. Iterate → record the decision and any user changes to the recommendations in §Decisions; Status `iterated`; commit `docs(plans): NNN sim review`; push; **end the conversation**: tell the user to start NNN+1 in a new conversation. Proceed → `validated` |
| validated | `art` (sets `art`) | commit `feat(art): …`. **Gate**: user reviews `dist/pnp/`; on approval set `build` |
| build | `app` and `tts` in parallel (two Agent calls, one message) | commit each scope; set `built` |
| built | Producer release: CHANGELOG entry; README/spec/targets versions all equal plan's, `make release`, commit `docs(rules): release vX.Y.Z`, push, PR, tag `rules-vX.Y.Z` after merge | Status `released` |

On resume, Status `propose`, `sim-review` or `art` means a gate is pending: re-present it, don't re-run the agent.

3. **Relay questions.** Any `QUESTIONS:` from an agent → AskUserQuestion (≤4 per call, agent's recommendation first) → record answers in plan §Decisions → SendMessage the same agent to continue.
4. **Stop** at every gate; end the turn with the gate question. Never auto-advance past a gate. After `iterated` or `released`, the conversation's work is done: summarize, and give the recommendations for the next iteration.
5. Keep your own messages terse: stage, result, gate question.

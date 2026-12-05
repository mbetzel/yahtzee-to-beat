# 002 — Dieabolical: joker shop + 001 fixes
Status: propose | Rules: 0.1.0 → 0.2.0 | Date: 2026-12-04

## Goal
Apply the 001 sim-review fixes. Replace static combo upgrades with a Balatro-style joker shop, so weak-hand builds are viable and players spread across different strategies instead of converging on one.

## Proposal
Base: 0.1.0 (`README.md`, `spec/game.yaml`). Evidence: plan 001 §Results, `sim/reports/001.md`.

**Carried from 001 review (user-approved 2026-12-04)**
1. Placement default = bump + `turn_order` space; drop share and exclusive.
2. Fix the Chance dump: no extra Chance boxes. Extra boxes are only for upper, Pair and Two Pair (if extra boxes survive the joker redesign).
3. Upgrade Pull: `flat12`, `pull_max` 7. Drop the escalate/flat16/sacrifice options; keep `none` as a comparison only.
4. *(replaced by the joker shop below)*
5. Kickers = your highest unused dice; you choose how many (≤ `commit_max_sum`).
6. Drop d8/d12 and `options.die_set`. Supply cap of 6 per d6 variant; track stock-outs. Re-measure d6hi before changing its faces. (ok for now)
7. `remove_die` also gives 1 face chip. (ok for now)
8. Rulings: Remove = owner picks any one of their Staging dice, resolved after Return (pool floor 5). Sacrifice = owner's choice (likely moot with flat12). Write accepted rulings 1, 3, 4, 6 into the README.
9. Sim fixes: replace the forced-space probes with an ablation (builder barred from space X vs builder; pass if barring costs 3–20pp). Add a `greedy+` bot with builder's action logic, plus metric A1b = board contribution (on − off)/off at 30–50%. Relax A2's upper bound to 95%. Redefine A12 = median box options ≤12 + kicker count 0–4. Throughput target stays 200 games/s/core.

**New: joker shop (user, 2026-12-04)**
- The `upgrade_combo` space becomes a **shop**: reveal a few jokers and buy one. Replaces static combo upgrades (levels / extra boxes).
- Jokers can do all sorts of things, for example:
  - modify die rolls;
  - change scoring of Yahtzee categories;
  - unlock new scoring options: 6 of a Kind, 7 of a Kind, two Three of a Kinds (e.g. 222-555, name TBD), a huge straight, or whatever else we come up with.
- Goals: viable weak-hand strategies; asymmetry between players; players hunt for interesting combos; avoid everyone funnelling into the same strategy. The user suspects static upgrades in general cause that funnelling.

**Designer to resolve or ask:** shop mechanics (how many revealed, refresh, whether bid size matters, whether contested buyers share or split); joker deck size and contents; whether levels / extra boxes survive as jokers; how bots evaluate jokers; metrics for strategy diversity and asymmetry; component count.

## Model
| id | Assumption | Target metric | Pass if |
|---|---|---|---|

## Sim plan

## Decisions
- 2026-12-04 user: seeded from 001 review; kickers = highest-first choose count; Pull flat12 / max 7; joker shop replaces combo upgrades.

## Results

## Build notes

# 003 — Dieabolical: joker retune, Pull, board cleanup
Status: propose | Rules: 0.2.0 → 0.3.0 | Date: 2026-12-05

## Goal
Fix the 002 balance problems (overtuned weak-hand jokers, Pull as the master stat, the scratch exploit, dead Turn order and Keep spaces). Settle the default board and shop mode. Decide whether variant dice earn their component cost.

## Proposal
Base: 0.2.0 (`README.md`, `spec/game.yaml`). Evidence: plan 002 §Results, `sim/reports/002.md`.
Seeded from the 002 review recommendation (items 1–8). **User has not yet answered Q1–Q6.** Draft with the recommended options as defaults and keep the alternatives as sweeps or open questions; the user finalizes in another session.

1. **Shop mode (Q1, open):** default spaces × cards; delete shared / bump / purchase from `options`. Alternatives: keep shared as the default, or keep both.
2. **jokers_only (Q2, open):** keep jokers_only × cards as the one variant, with fixes (Long Arms becomes a no-slot card ×2, plus the Turn order + Cash in merge). Alternatives: promote it to the main board, or drop it.
3. **Joker retune:**
   - Tested in 002: Even Steven and Odd Job +2; Couples 1 Pair box; Pocket Money +1 per 2 Action dice.
   - Untested: Straight Shooter → uncommon 9; Second Wind → uncommon 9; Wild Ones → common 5; Big Family also +10 to Yahtzee.
   - **Deep Pockets** → common 5: "your Pull upgrades cost 4 less; Pull max +1".
4. **Scratch (Q3, open):** keep at most 2 Action dice (`scratch.action_max: 2`; tested: scratcher 23.5%). Alternatives: 0 dice, or unchanged.
5. **Turn order + Cash in merge (Q4, open):** one shared space that scores ⌊bid/2⌋ and lets you pick your seat in bid order. Alternatives: Turn order also gives +1 chip, or leave it as is.
6. **Third space (Q5, open):** cut Keep (1% picks) and add **Scout** (exclusive, bump): after the shop resolves, look at the top 3 of the deck, discard any row cards, refill from those first. Alternatives: Reroll token (~1 pt) or Swap (~0pp).
7. **Variant dice (Q6, open):** add a `dice: none` baseline (plain d6 only; Add / Remove die off). Cut the variants if A18 / A21 / A22 hold within 0.02. Alternatives: 4 types as pre-made custom dice, 2 types, or coloured d6 with a face-mapping card. User constraint: no in-play stickering.
8. **Pull:** the drafter values Pull correctly (≈ +6 pts per remaining round). Sweep `pull_cost` {12, 14, 16, escalate 12/16}. Pass = drafter vs rush 45–55%, pick 5–20%, and Pull not in >60% of round-1–3 buys (anti-funnel).
9. **Sim and metric fixes** (from 002 §Results item 8):
   - The drafter locks its archetype after its 2nd joker.
   - A15 = Δ band per tier, no win cap.
   - A18 / A19 label archetypes by intent.
   - A21 at 2p is measured against the chance rate.
   - A12 counts boxes only.
   - A3 passes on ablation.
   - A25 → the full plan runs in ≤45 min on 8 workers.
   - The scorecard is spaces × cards vs jokers_only × cards (+ `dice: none`).
10. Write the accepted 002 rulings (1–7 + "other") into the README.

## Model
| id | Assumption | Target metric | Pass if |
|---|---|---|---|

## Sim plan

## Decisions
- 2026-12-05 user: iterate from 002. Plan to be drafted now and finalized in another session; Q1–Q6 open.

## Results

## Build notes

# 004 — Dieabolical: bot recalibration, Deep Pockets / Wild Ones / Scrapper
Status: propose | Rules: 0.3.0 → 0.4.0 | Date: 2026-12-06

## Goal
Recalibrate the bots' scoring weights so the main drafter is the strongest bot, then re-measure the 0.3.0 board and fix the remaining joker outliers (Deep Pockets must-buy, Wild Ones dead, Scrapper unjudged). Settle the variant dice.

## Proposal
Base: 0.3.0. Evidence: plan 003 §Results (seeded changes 1–10), `sim/reports/003.md`. User answers at the 003 gate (2026-12-06):
- Scratch: `joker` default + **Scrapper keeps ≤3** (sweep keep {2, 3}).
- Wild Ones: **rework**, so wild 1s score as the face they copy; sweep it, and cut it in 005 if Δ < +5.
- Variant dice: **keep four** in 0.4.0; re-decide A34 with the recalibrated drafter.

The other seeds from 003 §Results (all recommended, not yet user-confirmed):
1. Bot calibration stage 0: drafter ladder pip value × upper-box bias × PIP_CAP; adopt the best as the core; price Add die from its ablation.
3. Deep Pockets → uncommon 9, discount 3 (sweep 2/3/4).
4. Second Wind → common 5.
6. If the variant dice stay: supply d6hi / d6odd 7.
7. Sweep a 4-card shop row at 4p.
8. Sweep Long Arms ×3 on jokers_only.
9. README rulings: Deep Pockets discard lowers Pull to your Pull max; no Long Arms at Pull max.
10. Close the decided sweeps (flat16/escalate/flat12, shared shop, seat separate, scratch plus1/plus2/all, face_chip_gain 2).

## Model
| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A1 | | | |

## Sim plan

## Decisions
- 2026-12-06 user: iterate from 003 with Q1 (a), Q2 (a), Q3 (a) (see plan 003 §Decisions).

## Results

## Build notes

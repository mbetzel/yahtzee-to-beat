# 005 — Dieabolical: playtest build (plain dice, joker reworks)
Status: released | Rules: 0.4.0 → 0.5.0 | Date: 2026-12-07

## Goal
Lock an initial game loop and mechanic set for physical playtesting: cut the variant dice, rework the dead or dull jokers to the user's designs, run a quick sanity sim (no balance ladder), then build PnP + TTS. Fine joker balance is deferred to a later iteration.

## Proposal
Base: 0.4.0. Evidence: plan 004 §Results, `sim/reports/004.md`. User direction 2026-12-07: "lock the loop and mechanics first; specific joker balance can come later." Final after the proposal gate (§Decisions); drafted in `README.md` and `spec/game.yaml` 0.5.0.

| # | change | key | source |
|---|---|---|---|
| 1 | **Cut the variant dice**: plain d6 only. Remove Add a die / Remove a die spaces, the supply, Gain-die / Trim consumables, the variant Topsy / chip ruling | `dice`, `spaces`, `jokers_only.consumables`, `components` | user (004 Q1 a); 004 A34 / A3 |
| 1b | **No staging, no Pull track**: you roll every die you own. Start with 5 (`setup.dice`), max 7 (`limits.dice_max`; Deep Pockets +1). **Upgrade Pull → Gain a die** (min bid 14, closed at dice max; the die comes from your reserve and is rolled from next round). Deep Pockets: Gain a die −3, dice max +1, on loss return the extra die. Long Arms (jokers_only): gain a die | `setup`, `limits`, `spaces.gain_die`, `jokers.deep_pockets`, `jokers_only` | user Q6 (own variant) |
| 2 | **Scrapper → Silver Lining** (common 5): whenever you scratch, up to 3 rolled dice become Action dice; at game end, if held, +10 per 0 on your sheet (retroactive; not toward the upper bonus). Scratch stays forced-only | `jokers.silver_lining`, `scratch` | user; Q1 a |
| 3 | **Low Ball**: box unchanged; the committed dice **also** become Action dice | `categories.low_ball.to_action` | user |
| 4 | **Couples → Two Pair box**: commit two different pairs, score **2× the higher pair** (max 24); the lower pair also becomes Action dice | `categories.two_pair` | user; Q4 c |
| 5 | **Tinker**: +1 chip per Roll phase; each chip moves a die by 1 **or 2**; chip limit back to base 3. Sim compares `nolimit` (±1, no limit) | `jokers.tinker`, `options.tinker` | user; Q2 a |
| 6 | **Second Wind → Loophole** (common 5): once, score by any box's rule on your sheet (open or filled), write in a different open box (Ones–Sixes allowed, but then that box counts 0 toward the upper bonus), then discard | `jokers.loophole` | user; Q3 d |
| 7 | **Wild Ones kept** (0.4.0 wording, common 5) until a smarter bot can judge it. Deck stays **19: 11 common / 8 uncommon** | `jokers.wild_ones` | user Q5 b |
| 8 | Housekeeping: `spaces.face_chip.gain` into spec; close `dp_discount` (3), `shop_row_4p` (3), `scrapper_keep`, `dice_set`; `pull_min_bid` → `die_min_bid` | spec | 004 seed 11 |

Out of scope (deferred): bot ladder extension, `mc` bot, fixed-point calibration, Big Family / must-buy retunes, board-weight probe, J Long Arms sweep, web app (this round builds PnP + TTS only).

## Model
Expected Δ = gift Δ, builder (004 core) holding j vs builder, 2p. Bands (004): common +5..+20, uncommon +12..+28. Balance is **not** judged this round; numbers are sanity checks and priors for 006.

**M1 — plain dice, dice owned = old Pull (equivalence).** In 0.4.0 with plain dice (004 S0) you owned 10 d6 and rolled Pull of them (5 → 7, 8 with Deep Pockets); the unrolled dice had no function, and with no Add / Remove die and every die back at Return, Current / Next never changed what you rolled. 0.5.0 maps Pull → dice owned 1:1:
| 0.4.0 (S0) | 0.5.0 | same? |
|---|---|---|
| Pull 5 at setup | 5 dice owned | yes |
| Upgrade Pull: min 14, +1, closed at Pull max 7 (8 DP), resolves at Return, used from next round | Gain a die: same numbers / timing | yes |
| Deep Pockets: −3, Pull max +1, on loss Pull → max | −3, dice max +1, on loss extra die → reserve | yes |
| Long Arms: Pull +1, cost = Pull min | gain a die, cost = Gain a die min | yes |
| roll Pull dice from Current / Next | roll all owned dice | yes (plain dice are interchangeable) |
| gift_pull probe (Pull +1 at setup) | gift_die (6 dice at setup) | yes |
**No rules difference found.** Only names change (spec keys, bot `v_pull`, report label "Pull r13" → "dice r13"). Not identical, outside the rules: components (74 → **32 d6** at 4p; 8 per player = 5 + 3 reserve) and the table picture (dice in front of you = what you roll; no Pull marker). Check: A50 (`jokers=off` mirror must match 004 `jokers_off_none` 341.2 / 326.2). Board: 5 → 3 spaces; Topsy is 7 − v only; chips stay within 1–6.

**M2 — Silver Lining.** Probe (0.4.0 drafter mirror, S0, 2p, 300 games): forced scratches **0.26 per player-game** (0: 76%, 1: 23%, 2: 1%); 94% fall in r12–13. Floor Δ ≈ 0.26 × (10 + v3), v3 = 3 Action dice ≈ 10.5 pips ≈ 6 pts → **+4** (X 5 / 15: +3 / +5) under the current policy. A holder who keeps hard boxes open to the end scratches more (est. 0.5–0.8) → +8..+13: common band. Chase risk: a deliberate scratch beats a box worth < ≈16 only for late Ones / Twos dodges: a 1–2 box salvage, the card's fantasy. Retroactive + buyable in r13 = mild catch-up; no kingmaking path.

**M3 — Two Pair box (Couples), 2× higher pair.** One-turn Monte Carlo (40k, naive hold-the-pairs policy, 3 rolls):
| dice rolled | 5 | 6 | 7 | 8 |
|---|---|---|---|---|
| P(two pair) | .73 | .95 | .99 | 1.00 |
| **EV 2× higher pair (0.5.0)** | 14.8 | 19.0 | 20.4 | 21.3 |
| EV 2× both pairs (rejected, Q4 a) | 22.4 | 29.5 | 33.0 | 36.0 |
| lower-pair pips to Action (given hit) | 5.2 | 5.5 | 6.3 | 7.3 |
A near-certain ≈19–20 pt box (max 24) plus ≈3 pts of Action dice; a policy that chases high pairs gains a few more. Rational Δ ≈ 20 − displaced box (≈8) + 3 ≈ **+12..+16**: low end of the uncommon band (old Pair read +15.2 in 003, −8.0 in 004 = bot policy). With Wild Ones, 1s also fill either pair.

**M4 — Low Ball (dice also to Action).** Same MC (hold dice ≤2): P(hit) .41 / .70 / .86 / .94 at 5 / 6 / 7 / 8 dice; EV 12 / 21 / 26 / 28, plus ≤10 pips (≈+3 pts) to Action. Rational Δ ≈ **+10..+15** (004 read +0.7: bot policy, 004 S2).

**M5 — Tinker.** A ±1 chip reaches 3 faces (incl. stay), a 1-or-2 chip 5: any die within 2 of a straight gap fills it; 4 → 6 for Sixes / kickers. ≈1.6–2× the value per chip; ~8–10 chips spent per game → Δ **+15..+25** (003 old Tinker +13.2). `nolimit` (±1) only helps hoarders: Δ ≈ +8..+13. Limit 3 forces spending.

**M6 — Loophole.** One use. Typical: second Yahtzee → Full House / 4K / Chance box (+50 vs ≈20–25); a straight with LS filled → still-open Yahtzee or joker box (+40 vs ≈10–15 remaining EV); a late forced scratch turned into points; a big roll into a weak upper box (Ones) to save a lower box. Upper targets allowed (Q3 d) but count 0 toward the bonus, so the 40-into-Ones + 35-bonus exploit is closed, at the cost of the bonus if you needed that box. Gain per use ≈ +10..+25, use rate ≈90% → Δ **+10..+18**. Discard after use frees the slot; the bonus exclusion needs a mark on the sheet.

**M7 — deck.** **19 jokers: 11 common / 8 uncommon** (Silver Lining common; Wild Ones kept at 004's −11.5 read, policy-limited). Row 3, exclusive targets unchanged. Risk: strong passive boxes (Big Family, Huge Straight, Twin Triples) remain must-buys; balance deferred.

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A50 | Engine 0.5.0 implements the spec; dice-owned model ≡ 004 S0 Pull model (M1) | tests; `jokers=off` drafter mirror vs 004 `jokers_off_none` (341.2 / 326.2); dice r13 vs 004 Pull r13 (6.55 / 6.36) | tests green; score within ±2 pts, dice r13 within ±0.1 (2p, 4p) |
| A1 | No regression: board vs scoring | drafter–greedy+ 2p | ≤ 004 +3pp (≤95.7%); band 55–75 not judged (board weight deferred) |
| A1b | No regression: board contribution | mirror (on − off) / off | ≤ 004 S0 +5pp (2p ≤83.7%, 4p ≤71.1%) |
| A5 | Skill > luck | drafter vs random; greedy vs random 2p | ≥95% both |
| A6 | Seats fair | mirror win by initial seat | 2p 45–55%, 4p 20–30% |
| A12 | AP / downtime bounded | as 004 | boxes p50 ≤8; kickers 0–4; jokers changing a decision p50 ≤2; turns/pr ≤3 / p90 ≤5; 4p turns/round ≤12; re-joins ≤2 |
| A51 | Silver Lining works | gift Δ per `silver_lining_x` {10, 5, 15}; scratches / holder-game; bonus pts | Δ ≥ 0 at X 10 (pred. +4 floor). X 10 stays unless Δ < 0 |
| A52 | Low Ball alive | gift Δ; fill rate; double-duty pips | Δ ≥ +5 and > 004 +0.7 (pred. +10..+15) |
| A53 | Tinker default | gift Δ per `tinker` {step2, nolimit}; chips spent / game; 2-step uses | step2 stays default unless Δ(step2) < Δ(nolimit); flag if step2 > +28 |
| A54 | Two Pair in band | gift Δ; 4p P(bought \| revealed); fill rate; mean score | Δ +12..+28 (pred. +12..+16), buy 10–85%. Fail → 006 retune, no change now |
| A55 | Loophole used and useful | gift Δ; use rate / holder-game; mean gain per use; top 5 (rule → box) pairs; % into upper boxes | use ≥80%, gain +10..+25, Δ ≥ +5 (pred. +10..+18) |
| A16 | No dead / must-buy joker (report) | 4p mirror P(bought \| revealed), % games bought | report all 19; the 5 reworked jokers each ≥10% bought (others: 004 S2 caveat) |
| A24 | Shop busy | 2p / 4p card pick; jokers / pg | pick ≥ 004 S0 −3pp (17.2 / 14.9%); jokers/pg ≥ 004 −0.3 |
| A10 | Component load | dice owned max; chips peak total (both `tinker`) | ≤8 per player; ≤12 (supply) |
| A25 | Run cost | wall time, 8 workers | ≤10 min |

## Sim plan
**Engine 0.5.0:** implement README + spec 0.5.0. Delete variant dice, supply, Add / Remove die, gain-die / Trim, Current / Next staging, the Pull track (`pull` → dice owned; the engine may keep one internal counter if it is exactly "dice owned"), Scrapper, Second Wind (+1 roll) and closed options (`dice_set`, `scrapper_keep`, `dp_discount`, `shop_row_4p`). Rename `upgrade_pull` → `gain_die`, `pull_max` → `dice_max`, `pull_min_bid` → `die_min_bid`, Deep Pockets / Long Arms keys per spec. New: `categories.*.to_action` (all, lower_pair), `two_pair` (kind [2, 2], score `high_pair` × 2, Wild Ones applies), `scratch.silver_lining` + `end_per_zero` (held at end, counts every written 0, separate from upper), `loophole` (borrow rule, any other open box, upper box counts 0 toward the bonus, discard), Tinker `chip_step` and `options.tinker`, `options.silver_lining_x`, `spaces.face_chip.gain` read from spec (drop `CHIP_GAIN`). Wild Ones unchanged from 0.4.0. Tests per README Clarifications (Loophole: filled-box rule, upper target excluded from bonus, never forces a scratch; Two Pair: different values, full house, three pairs, 2× higher pair, wild 1s; double-duty Pocket Money count; Silver Lining retroactive + empty boxes excluded; Tinker one chip one die; Deep Pockets loss returns a die).

**Bots** (004 core: k 2, u 3, c 24; ADD_V n/a; `v_pull` → value of a die, same number). random, greedy, greedy+, builder, drafter (main). Minimal joker policy, no new bot:
| joker | policy |
|---|---|
| Loophole | at Score enumerate (borrowed rule, other open box); value an upper target net of its bonus loss; use if gain over the best normal action ≥10 (core value), or any gain in r13 or instead of a scratch |
| Tinker step2 | chip search over ±1 / ±2 |
| Two Pair, Low Ball | est value + to_action pips at core pip value; `two_pair` P(hit) / EV from M3 |
| Silver Lining | scratch keeps the 3 highest dice; no deliberate-scratch line |
Drop V / synergies for scrapper and second_wind. Calibration: one pass, V = gift Δ (clip 2..60) for the 5 reworked jokers; others (Wild Ones included) keep 004 V.

| block | configs | n | games |
|---|---|---|---|
| tests | engine + sim | — | — |
| gifts (A51–A55) | vs builder ×3000: loophole, silver_lining X 10 / 5 / 15, low_ball, couples, tinker step2 / nolimit; refs huge_straight, deep_pockets (004 +12.0 / +18.2) | 2 | 30,000 |
| core (A6, A12, A16, A24, A10) | drafter mirror 1p ×1000, 2p ×4000, 4p ×3000 | 1, 2, 4 | 8,000 |
| matchups (A1, A5) | drafter–greedy+ ×3000; drafter–random, greedy–random ×1000 | 2 | 5,000 |
| baselines (A1b, A50) | `action_phase=off`, `jokers=off` mirror ×2000 | 2, 4 | 8,000 |
| tinker (A53, A10) | mirror `tinker=nolimit` ×2000 | 4 | 2,000 |
| jokers_only smoke | mirror ×500 | 2, 4 | 1,000 |
| **total** | | | **54,000 ≈ 3 min** (8 workers, 004 throughput: 2p ≈450 games/s, 4p ≈240); ≤10 min with engine overhead and a 2× slowdown margin for Loophole enumeration |
Budget rule: if the gifts block projects > 6 min, cut gifts to ×2000 (refs ×1000) before touching core / matchups.

**Report metrics:** gift table (Δ, ±CI, 004 Δ beside); 4p buy table for all 19; Loophole (use rate, round, mean gain, top 5 rule → box, % into upper boxes); Silver Lining (scratches / holder-game, bonus pts per X); Tinker (chips gained / spent, 2-step share, chips peak); Two Pair / Low Ball (fill rate, mean score, double-duty pips); dice owned r13; headline lines A1, A1b, A5, A6, A12, A16, A24, A10, A50; runtime. One line per assumption id.

## Open questions
Answered at the proposal gate 2026-12-07 (see §Decisions): Q1 a, Q2 a, Q3 d, Q4 c, Q5 b, Q6 user variant (no Pull track). None open.

## Decisions
- 2026-12-07 user: iterate from 004 as a short playtest-ready iteration; then art → PnP + TTS (skip web app this round). Variant dice: cut. Joker reworks per §Proposal 2–6 (user designs). Second Wind wording: "once per game, borrow a scoring rule" (score by one box's rule, write in a different open box). Couples: Two Pair box, lower pair also to Action.

- 2026-12-07 user (proposal gate): **approved**. Answers: Q1 a (Silver Lining, +10 per 0, common 5, retroactive, not toward upper bonus). Q2 a (Tinker chips ±1 or ±2, limit 3; sim tests no-limit). Q3 d (Loophole rules with Ones–Sixes allowed as the target; points written there don't count toward the upper bonus; discard after use). Q4 c (Two Pair scores 2× the higher pair; lower pair also to Action). Q5 b (**keep Wild Ones** for now, until a smarter bot can judge it). Q6 user variant: **drop Current / Next AND the Pull track: you always roll every die you own; gaining a die (Upgrade Pull → gain a die) means you roll it.** Deep Pockets / dice max / Long Arms reworded onto dice owned.

- 2026-12-07 user (review gate): **proceed** to art (PnP + TTS) on 0.5.0. Q2 a: Silver Lining ships as is and is tracked on the playtest log. Q3 a: must-buy commons ship as is and are tracked on the playtest log. `options.tinker` (step2) and `options.silver_lining_x` (10) are closed by decision; the defaults are what ship. Removing them from spec, engine and sim goes on the 006 housekeeping list. Web app skipped this round.
- 2026-12-07 user (PnP gate): **approved**, build TTS (web app skipped). First apply: `score_sheet.joker_rows` 4 → **6** (spec + README); **keep seat tiles** (add 4 to spec components); **drop the blank write-in jokers** from the PnP and the TTS card sheet.
- 2026-12-07 Producer: `joker_rows` 6 is also the engine cap on open joker boxes, so the 005 sim ran at cap 4. 0.5.0 is unreleased, so the change is part of 0.5.0 (no version bump). No re-sim: 5+ joker boxes are rare; 006 re-measures on cap 6. README patch: Silver Lining bonus goes on its own score-sheet row.
- 2026-12-07 user: open the 005 PR as an **unreleased playtest build**: no CHANGELOG release entry and no `rules-v0.5.0` tag. The formal release waits until server / web catch up (release check fails on them). Merge puts `dist/img` on `main` for TTS.
- 2026-12-08 user: **close 005 as the 0.5.0 playtest build** (CHANGELOG entry + tag `rules-v0.5.0` on main; web app / server skipped, still 0.0.0 in `spec/targets.yaml`) and start 006 from playtest feedback.
## Results
Source: `sim/reports/005.md` (rules 0.5.0, seed 1, 23 configs / 54k games, 2.7 min on 8 workers, scale 1.0). Verdicts are the designer's. Joker balance is out of scope this round (§Goal), so joker misses are judged as "mechanic works / bot can't play it / structurally weak", not as balance fails. † = bot-policy artefact (see S1).

**Per assumption** (2p / 4p)
| id | verdict | numbers | note |
|---|---|---|---|
| A50 | **PASS** (report compared the wrong row) | tests green; jokers-off 341.8 / 326.3 vs 004 341.2 / 326.2; **jokers-off dice r13 6.54 / 6.37 vs 004 `jokers_off_none` 6.55 / 6.36 (−0.01 / +0.01)** | The 004 refs 6.55 / 6.36 are the jokers-off rows (004 report l.465–466). The report set them beside the jokers-**on** mirror (6.66 / 6.42), which includes Deep Pockets / Long Arms buys. Like for like the miss is 0.01, not 0.11, and the jokers-on 6.66 also matches 004's jokers-on Pull r13 6.67. M1 equivalence holds; the 0.01 does not matter |
| A1 | PASS | drafter–greedy+ 93.8% (≤95.7) | Board-heavy as in 004; band not judged (deferred) |
| A1b | PASS | 77.3 / 65.4% (≤83.7 / 71.1; 004 S0 78.7 / 66.1) | |
| A5 | PASS | 100 / 100% | |
| A6 | PASS | 50.0 / 50.0; 23.9–25.8% | |
| A12 | PASS | boxes p50 4; kickers 0–4; jokers changing p50 0; turns/pr 1.38 / 1.43, p90 2; 4.7 turns/round; re-joins 0.12 / 0.57 | Loophole enumeration added no measurable AP for the bot; humans: watch in playtest |
| A51 | PASS (nominal), **structurally weak** | X 10: Δ +1.3 ±2.1; X 5 −2.0, X 15 +1.1; scratches 0.07 / holder-game (pred. 0.26); bonus 0.7 pts | Rule (Δ ≥ 0 at X 10) met → X 10 stays. X makes no difference because the trigger almost never happens (S2). Not a bot artefact beyond M2's "keep hard boxes open" line |
| A52 | PASS | Low Ball Δ +12.8 (004 +0.7); fill 0.83; double-duty 8.4 pips / fill; 4p buy 78% | Rework works; mid common band |
| A53 | PASS | step2 +10.3 > nolimit +5.9; 10.8 chips spent / game, 43% 2-step; no flag (≤ +28); 4p buy 45% | step2 stays default. 1.7 below the uncommon band edge, inside its CI. Close `options.tinker` |
| A54 | FAIL † | Two Pair Δ **−5.6**; fill 0.98, mean 23.2 / fill (max 24), 7.6 pips to Action; 4p buy **0.1%** | An extra box with 14 boxes / 13 rounds is a pure option: Δ < 0 is impossible under rational play. The box itself pays as M3 predicted (≈23 + 3 Action pts); the loss is the hold policy chasing high pairs. Buy 0.1% = V floor 2 (S3). Per plan: no change now |
| A55 | FAIL † (Δ); PASS use / gain | use 99.7%, round **4.0**, bot gain 13.8, writes 33.9; top: SS→Yahtzee ×1075, SS→Ones ×485; 37% into upper; Δ **−3.0** | Pure option: never using it is Δ ≈ 0, so −3.0 is a policy error. The bot's box estimate undervalues an open Yahtzee at 6–7 dice, so it "gains" 13.8 by dumping an early small straight into Yahtzee and loses more later (sim engineer's diagnosis agrees). Rule text plays fine (37% upper use shows the bonus exclusion matters) |
| A16 | FAIL † (3 of 5 reworked) | 4p bought: Loophole 1%, Silver Lining 0.4%, Two Pair 0.2%; Tinker 40%, Low Ball 59% ✓. Others: Wild Ones 11, Topsy 18; must-buy Big Family **95**, Huge Straight 90, Twin Triples 85% | Two of the three dead cards are † + V floor (S3); Silver Lining is S2. Must-buy commons unchanged from 004 (holder win 30–32% vs 25%): deferred balance |
| A24 | PASS | pick 19.4 / 16.9%; jokers/pg 3.81 / 2.88 | Both up on 004 S0; 004's 4p miss is fixed |
| A10 | PASS | dice max 8 per player (32 d6 at 4p); chips total p95 8, max 11 (supply 12) | `nolimit` would need 20 chips (p95 12): another reason for step2 |
| A25 | PASS | 2.7 min | |

**Surprises**
- **S1 The pure-option jokers read negative again (Loophole −3.0, Two Pair −5.6).** Both only add a choice, so rational Δ ≥ 0 (minus a slot). The bot's fixed box estimates are the cause, as in 004 S2: Loophole is burned in r4 (SS → Yahtzee), Two Pair holds pull pairs off better lines. These are not rule findings. Human playtests will give the first real read.
- **S2 Silver Lining hardly ever triggers.** With 13 boxes in 13 rounds plus joker boxes as spares and 6–7 dice by mid-game, the drafter scratches 0.07 / game at 2p and 0.15 at 4p (M2 assumed 0.26 from 004). Expected value ≈ 0.07 × (10 + 3 Action dice) ≈ +1, whatever X is. This is the Scrapper problem (004 S3) in a new form: a scratch-triggered card is weak when scratches are rare. It is a catch-up card for weaker human players at best. Its box spares also work against it: holding Low Ball or Two Pair makes a scratch even less likely.
- S3 V floor is self-fulfilling. Loophole, Silver Lining and Two Pair calibrated to V 2.0 (the clip floor), so the 4p bots almost never buy them (≤1%). Their 4p buy rates tell us nothing about the cards.
- S4 Low Ball's double duty (+12.8, buy 78%) and Tinker's 2-step (+10.3, 2-step on 43% of chips) both work as designed in their first measurement.
- S5 Scores rose a little on 004 (mirror 390 / 364 vs 384 / 359). No sign that cutting the variant dice and the Pull track cost anything: A1b, A6, A12 and A24 are flat or better.

**What worked:** the plain-dice / dice-owned model (M1 confirmed, jokers-off within 0.6 pts and 0.01 dice), the 3-space board, seats, AP / downtime, the shop, component load (8 d6 and ≤12 chips), Low Ball and Tinker reworks, runtime. **What didn't:** the bot can't play Loophole or Two Pair (S1); Silver Lining's trigger is too rare (S2); the 004 must-buy commons and V-floor dead cards remain (deferred).

**Recommendation: proceed → art (PnP + TTS), rules 0.5.0 as drafted.** Every loop and structure check passes (A50, A1, A1b, A5, A6, A12, A24, A10). The joker misses are either bot artefacts (Loophole, Two Pair) or a deferred balance item (Silver Lining, must-buys), which is what this round deferred. Human playtests are the best next data source for the option jokers the bots can't play. Close `options.tinker` (step2) and `options.silver_lining_x` (10). Art notes: the score sheet needs a Joker-box block (Two Pair, Low Ball, Six / Seven of a Kind, Twin Triples, Huge Straight), a Silver Lining row and a per-box "Loophole: no upper bonus" mark. Components: 8 d6 per player, 12 chips.

**Next iteration (006) recommendations**
| # | change | key | measure / pass |
|---|---|---|---|
| 1 | **Playtest log sheet** (with the PnP): per game, scratches, Loophole (round, rule → box), Two Pair / Low Ball fills, jokers bought per reveal, dice r13, minutes per round | `pnp` | Gives a human reference for S1 / S2 before 006 changes any joker |
| 2 | **Option-joker bot policy + `mc` bot** (004 #2, carried). Open-box values from remaining rounds and dice owned (fixes the open-Yahtzee undervalue); Loophole kept for gains ≥ a threshold (2nd Yahtzee, late salvage); Two Pair hold priced against kinds / straights | `engine/bots` | A47: every option joker Δ ≥ −2 under `mc` (Loophole, Two Pair, Wild Ones, Topsy, Tinker) |
| 3 | **Fixed-point calibration** (004 #3, carried), with the V floor applied only after pass 2 | sim | max \|ΔV\| per pass ≤ CI; no reworked card stuck at the floor through policy alone |
| 4 | **Silver Lining trigger** (S2). Candidates: the holder may scratch voluntarily (M2: ≈+8..+13), or the card also triggers on any box scored ≤ 5. Use playtest scratch counts to choose | `jokers.silver_lining`, `scratch` | Δ +5..+20, 4p buy ≥10% |
| 5 | **Must-buy commons**: Big Family → uncommon 9 (004 #7, carried); re-measure Huge Straight (90%) and Twin Triples (85%) | `jokers.*` | A16 ≤85%, holder win 4p ≤29% |
| 6 | Re-judge Wild Ones (11%; 004 cut rule pending) and Topsy (18%) under `mc` | — | Cut Wild Ones if Δ < +5 under `mc` (004 Q3 rule) |
| 7 | Two Pair and Loophole: retune only if `mc` Δ is out of band (Two Pair +12..+28, Loophole +5..+20) | `jokers.couples`, `jokers.loophole` | — |
| 8 | Bot ladder extension and board-weight probe (004 #1 / #9, carried) | `engine/bots`, `options` | Optimum interior; set A1 / A1b bands |
| 9 | J: Long Arms sweep (004 #10, carried) | `jokers_only` | dice r13 ≥5.8 |
| 10 | Report fix: A50-type checks compare jokers-off to jokers-off rows | `sim` | — |

**Review-gate questions** (recommendation first)
- Q1 Next stage: **a proceed to art (PnP + TTS) on 0.5.0 as drafted** · b iterate first (006 bot policy before any playtest)
- Q2 Silver Lining for the playtest: **a ship as is (X 10, forced scratch only) and track it with the playtest log** · b patch before art: the holder may scratch voluntarily (minor → 0.6.0, gift re-sim ≈1 min) · c swap it out of the playtest deck
- Q3 Must-buy commons (Big Family 95%, Huge Straight 90%, Twin Triples 85%): **a ship as is (balance deferred); note them in the playtest log** · b Big Family → uncommon 9 now (004 #7)

## Build notes
**art + pnp (rules 0.5.0), 2026-12-07.** `make art pnp` (deps: `uv` group `build`: cairosvg, weasyprint, markdown, pypdf; Makefile art/pnp run `uv run --group build`). All art is SVG from `art/render.py` (+ `art/svg.py` toolkit, `art/style.py` palette); numbers from spec, card wording from README's Jokers table.
| output | contents |
|---|---|
| `dist/pnp/components-{letter,a4}.pdf` (13 pp) | p1 checklist · p2–7 cards (21: 19 jokers + 2 Long Arms): 4×2 landscape, fronts then mirrored backs (duplex long edge), gutterless grid, 3 mm bleed on every side not facing a card + crop marks · p8 Action board 250×175 · p9–10 4 player boards 186×116 · p11 12 face chips (25.4 mm punch) + 4 seat tiles · p12 score sheet · p13 playtest log |
| `dist/pnp/rules.pdf` (Letter, 24 mm side margins: prints on A4) | README minus dev footer and "Sim comparisons"; spec keys replaced by values; scoring table generated from `categories` |
| `dist/img/` | `card-<id>.png` 200 dpi (19 jokers, long_arms, back), `cards-sheet.png` TTS **6×4, 680×952/card (4080×3808), 21 cards in slots 1–21 (deck order, Long Arms ×2 in 20–21), 22–23 empty, slot 24 = back**; index in `cards-sheet.txt`; `action-board`, `player-board`, `score-sheet`, `chip`, `seat-1..4`, `d6-1..6` |

- Score sheet: 4 player columns; UPPER / LOWER / JOKER BOXES bands; an **L tick** in every box (Loophole; legend: in Ones–Sixes it counts 0 toward the bonus; Upper bonus row says "not counting L boxes"); joker-box reference line; 6 Joker rows (`score_sheet.joker_rows`) with a name line; dedicated **Silver Lining** row ("0s __ × 10"); Cash in running total; TOTAL.
- Playtest log (one per game): minutes per round 1–13; per player: scratches, Silver Lining, Loophole (round, rule → box, points), Big Family / Huge Straight / Twin Triples bought, Two Pair / Low Ball fills, dice in r13, jokers at end; shop watch (revealed / taken / bid / # bids) for 6 cards; notes.
- PnP gate applied: `joker_rows` 4 → 6 (spec + README; sheet rows 8.6 → 7.9 mm to fit), `components.seat_tiles: 4` (spec + README Components), blank write-in jokers removed (PnP + TTS sheet).
- Colour never alone: tiers = colour + word + shape (common circle, uncommon diamond, variant square); board spaces and score-sheet sections = colour + title (+ shape); Action dice shown dashed with a caption.
- Review: all pages viewed rasterised from the PDFs. Fixed: rich text spacing (cairo raster ~6% wider than TrueType advances → `svg.SLACK` 1.07, bold via `<tspan>`), card text 8 → 9 pt, Face chip / player-board overflow, A4 crop marks vs header, nested markdown lists, unresolved `spec` keys in rules.
- Known gaps: card text is README wording (long cards Wild Ones / Long Arms at ≈9 pt fill the card); no round tracker (round = boxes filled).

**tts (rules 0.5.0), 2026-12-07.** `make tts` → `dist/tts/yahtzee-to-beat.json` (SaveName "Dieabolical v0.5.0"); `tts/build.py` + `tts/lua/global.lua` + `tts/lua/ui.xml`; `tts/test_build.py` (JSON loads, unique GUIDs, every image URL exists in `dist/img/`, component counts vs spec, Lua syntax + score-helper smoke when `lupa` is installed: `uv run --with lupa pytest tts`). Images by URL `raw.githubusercontent.com/mbetzel/yahtzee-to-beat/main/dist/img/`, so **push `dist/img` to `main` before loading** (PR branch images are invisible to TTS).
- **Menu:** a panel on the right edge, mid-height (clear of the chat, player list and the stable / beta toolbars): drag it by its title, **Hide/Show** collapses it. One panel per seat colour (+ one for other colours), so collapsing is per player; the position resets on reload.
- **Load:** copy the JSON to `Documents/My Games/Tabletop Simulator/Saves/` (WSL: `/mnt/c/Users/<user>/Documents/...`), then Games > Save & Load > Load. Sit in **Red, Blue, Green or Yellow** (boards, hands and dice are tied to those colours; other colours have no board).
- **Objects:** Action board, shared score sheet (4 columns, locked, 11.15 x 15.0 so the pen can write in the boxes), 4 player boards (+ a joker-area zone to each owner's right, + a hand zone), 8 d6 per player (tinted standard d6; 5 on the board, 3 in reserve), 12 face chips in a bag, 4 seat tiles, 19-joker deck (6x4 sheet, slots 1-19, back = `card-back.png`), 2 Long Arms in their own deck (variant only), zones for deck / discard / shop row. Card text = README Jokers table.
- **Scripted (menu panel, right edge):** deal 2 starting jokers per seated player (standard or Jokers-only setup); Start = shuffle, (variant: add Long Arms), reveal the shop row (3, or players+2 in Jokers-only), round counter; **Roll** (your selected dice, else all dice you own); **Score helper** (lists every box your dice can fill under base rules: score, committed dice, kickers, Action pips; joker boxes flagged); **Gain / Lose a die** (reserve bookkeeping, dice max 7 or 8 with face-up Deep Pockets in your joker zone or hand); **Return dice** to board slots; **End round** = return all dice, shop refresh (compact left, discard oldest if nobody took a card, refill from deck, reshuffle discards when empty), round +1; end-of-game reminder after round 13. Numbers come from `spec/game.yaml` (injected as Lua tables).
- **Manual:** rerolls beyond the button (select dice + button, or R), chips, Topsy, committing dice, bidding and stacks on the Action board (bump, pass), resolving spaces, Cash in points and seat picking, buying (drag the card to your joker area, discard at the limit), all joker effects (the helper ignores them, including Wild Ones), writing scores (pen / drawing tool on the shared score sheet; it must stay locked), Loophole.
- **Layout fix after first TTS load** (stretched tiles, art turned 180°, boards off the felt, sheet locked and overlapping): tiles scaled uniformly (a stretched Custom_Tile is `2 × aspect × scaleX` by `2 × scaleZ`), rotY = seat yaw + 180, boards inside the felt (≈ x ±28, z ±18.3), joker areas moved beside the boards, Long Arms left of the deck; tests assert footprints on the felt with no overlap, dice on their slots, Lua = saved layout.
- **Score sheet = scale-1 Custom_Model** (`dist/tts/score-sheet.obj`, 11.15 x 15.0 x 0.1, built by `build.py`; diffuse `score-sheet.png`). A pen stroke is stored in the local space of the object it starts on, so the scaled Custom_Tile (scale 7.5) drew 7x too thick. The `.obj` must be on `main` like the images. Unverified in TTS: stroke thickness, image not mirrored / rotated (top face has u left to right, v toward +z, both windings), pen drawing on the model collider.
- **Known gaps:** (1) the fixed layout has not been re-loaded in TTS (sizes fitted from the first-load screenshot); hand zones (unchanged, beyond the rim) are unchecked. First TTS test: the pen did not draw on the unlocked sheet and 6 x 8 was too small; now locked at 11.15 x 15.0 (x 14.1), discard moved to x -14.5 and Long Arms to x -18 to make room. (2) Dice are plain tinted d6 (no pip art from `d6-*.png`: TTS custom dice need a face-grid image). (3) No turn / bid tracking, no automatic scoring or total; one shared score sheet. (4) Menu scripts (setup, Start, round text) ran in the beta; the rest not yet confirmed in TTS; menu position, drag, Hide/Show and label widths (fitted by a 0.6 em estimate) are untested. Hide/Show shrinks the panel about its centre, so the header moves; no collapsed state is saved (Lua checked offline with Lua 5.5 only; TTS uses MoonSharp, so watch the in-game chat for script errors). (5) Solo: sit in any of the four colours.
- **Manual test checklist (user):** [ ] save loads, no red script errors in chat; boards upright for their seat, nothing overlapping or off the felt, dice on the numbered slots, score sheet big enough to write numbers in with the smallest pen; hand cards visible; menu on the right edge, every button label whole, drags by its title, Hide/Show collapses it for you only and Help is reachable; [ ] all card faces/back correct (spot-check Loophole, Long Arms, Silver Lining); [ ] 1a deals 2 cards to each seated hand; keep one, drop the other on the deck, press Start: shop reveals 3 face-up, left to right; [ ] Roll button rolls only your 5 dice; with dice selected rerolls only those; [ ] Score helper: roll 6-6-6-5-5 prints Full House 25 and Three of a Kind; a 1-2-3-4-5 roll prints Small and Large Straight; [ ] Gain a die: owned 6, die moves from reserve to the 6th slot; cap at 7; [ ] End round: dice return to board slots, taken card slot refills; take no card: oldest discards; [ ] Jokers-only setup (1b): Long Arms in deck, row = players + 2; [ ] play a full 13-round 2-player game and note time per round and any friction in the playtest log.

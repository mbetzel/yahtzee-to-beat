# 004 — Dieabolical: bot recalibration, Deep Pockets / Wild Ones / Scrapper
Status: approved | Rules: 0.3.0 → 0.4.0 | Date: 2026-12-06

## Goal
Recalibrate the bots' scoring weights so the main drafter is the strongest bot, then re-measure the 0.3.0 board and fix the remaining joker outliers (Deep Pockets must-buy, Wild Ones dead, Scrapper unjudged). Settle the variant dice.

## Proposal
Base: 0.3.0. Evidence: plan 003 §Results (seeded changes 1–10), `sim/reports/003.md`. Drafted in `README.md` and `spec/game.yaml` (0.4.0, minor: balance and tuning, no core mechanic change).

| # | change | 0.4.0 (default) | key | swept | source |
|---|---|---|---|---|---|
| 1 | bot calibration (stage 0, not a rule) | drafter ladder → new core for all builder-family bots; Add die value from its ablation ladder; joker V recalibrated on the new core | `engine/bots` | ladder 32 rungs | seed 1 (rec.) |
| 2 | Scrapper | "Whenever you scratch, **up to 3** of your rolled dice become Action dice." Keep all is closed. Base: no voluntary scratch (`joker` rule) | `scratch.scrapper` | `scrapper_keep` 2 | user Q1 a |
| 3 | Deep Pockets | **uncommon 9, discount 3**, Pull max +1; "if you lose it, lower your Pull to your Pull max" | `jokers.deep_pockets` | `dp_discount` 2 / 4 | seeds 3, 9 (rec.) |
| 4 | Second Wind | **common 5** | `jokers.second_wind` | — | seed 4 (rec.) |
| 5 | Wild Ones | wild 1s **score as the face they copy** (kind boxes only). Cut in 005 if gift Δ < +5 | `jokers.wild_ones` | — | user Q2 a |
| 6 | variant dice | keep four; supply d6hi / d6odd 6 → **7**. A34 re-decided on the new drafter | `components.supply`, `dice_set` | `dice_set` none / two | user Q3 a; seed 6 (rec.) |
| 7 | 4p shop row | stays 3 | `shop.row` | `shop_row_4p` 4 | seed 7 (rec.) |
| 8 | jokers_only | Long Arms ×2 (`copies`) | `jokers_only.consumables.long_arms` | `long_arms_copies` 3 | seed 8 (rec.) |
| 9 | rulings | Upgrade Pull and Long Arms closed at Pull max; Deep Pockets loss; Scrapper on a forced zero; Wild Ones wording | README §Action, §Clarifications | — | seed 9 (rec.) |
| 10 | closed sweeps | removed from `options`/spec: `pull_cost` (flat14 → `spaces.upgrade_pull.min_bid` 14), `shop_mode`/`shop.shared`, `seat_space`/`turn_order` space, `face_chip_gain`, `scratch_rule` plus1/plus2/all (`scratch_rules` → `scratch`) | `options` | `pull_min_bid` 16 = contingency only (A4/A35) | seed 10 (rec.) |
Tier split unchanged: 10 common (Second Wind in, Deep Pockets out), 9 uncommon. Components: +2 variant dice (28 total).

## Critique (designer)
| # | Issue | Type | Handling |
|---|---|---|---|
| C1 | **Winner's curse in the ladder.** Best of 32 rungs at ±1.8pp (3000 games) is biased up ≈ +2–3pp | metric | top 4 re-run at 2p ×5000 + 4p ×2000 (A40); ties → fewer changed weights |
| C2 | **Overfitting to the old drafter.** A rung can beat drafter003 by exploiting one weakness (e.g. its Add die habit) and still be worse in general | metric | A40 needs 4p too; A41 S1 checks vs the 003 fixed bots; new mirror must keep A5/A6 |
| C3 | **Archetype probes inherit the core** (seed 1). If arch_small / arch_upper also keep their 003 scoring deltas (pip ×1.6, +3 upper) on top of a core that already has them, they double-count and lose for the wrong reason | metric | 004 archetype bots = new core weights + archetype joker / die preferences only. The 003 definitions run as S1 references (A41) |
| C4 | **A1 confound.** greedy+ ignores pips (kappa 0) and has no upper awareness; a smarter-scoring drafter widens A1 through scoring, not the board | metric | 004 greedy+ = new core with kappa 0 (keeps the core's upper mode and action logic) |
| C5 | **Stronger pip valuation → higher bids → Pull funnel risk** (003 S2: Pull is held by price) | funnel | A4/A35 re-run at 14; contingency block at 16 only if 14 fails |
| C6 | **Scrapper keep 2 vs 3 is a cliff.** 2 kept dice max 12 pips cannot reach Upgrade Pull (14); 3 dice usually can (mean top-3 ≈ 15). That explains 003 plus2 scratcher −60 vs keep-3 scratcher_gift +24. Keep 2 ≈ dead except with Deep Pockets (11) | dead card / combo | `scrapper_keep` 2 sweep reported; A46 combo probe Scrapper + Deep Pockets |
| C7 | **Wild Ones AP.** Players now choose which 1s copy; but "score as the copied face" makes using every 1 dominant in sum boxes, so the 003 "fewest wilds" ruling disappears. Net rules text ≈ same. "1-1-1 alone" edge case needs a natural die | AP / ambiguity | README ruling (natural die required); A12 jokers-changing-a-decision p50 ≤2 |
| C8 | **Deep Pockets at uncommon 9** might flip from must-buy to dead (cost 9 for a card that pays off only on 11+ bids) | dead card | discount sweep; A16 10–85%; A44 order 3 → 2 → 4 |
| C9 | **Add die trap** (003: most-picked exclusive space, ablation −1 / −2.8pp). Repricing may drop its pick below 5% (A3) → a dead space, which then argues for cutting the dice (A34) | dead space | A42 feeds A34 |
| C10 | **4p row 4** fixes card pick (14.8% < 15) but lowers contest (snipe 14.4% already < 15) | contest | A43 adopts 4 only if it fixes A24 without snipe < 10% or A31 regress |
| C11 | jokers_only Pull starvation: Long Arms ×3 is the only promotion path; 1 card in 28 still depends on row luck | variety | A9b at copies 2 and 3; full scorecard only for copies 3 |
| C12 | Runaway, kingmaking, downtime: unchanged rules surface; risk moves only through stronger bots | — | A7, A12 re-measured |
| C13 | Component cost: +2 dice (supply 7); `long_arms_copies` 3 = +1 card | cost | A10 |

## Model
**M1 — bot ladder.** Weights (not rules; `engine/bots`): pip value multiplier **k** on 0.4 pt/pip (kappa), **upper mode u**, pip cap **c**.
- k ∈ {1, 1.3, 1.6, 2}; c ∈ {16, 24}; u ∈ {0, 1.5, 3, par}. 4 × 2 × 4 = **32 rungs**; (1, 0, 16) = drafter003 (control rung, must read ≈50%).
- **u = par** (new, smarter): bias = β × (pts − par), β = bonus points / threshold, par = threshold × face / 21 (63: 3 × face, β 0.56; Ladder 50: 2.38 × face, β 1.0). Only while the bonus is unmet and still reachable (filled + 5 × face of each open upper box ≥ threshold); else 0.
- Evidence: arch_small (k 1.6) 58.5 / 35.3%; arch_upper (u 3) 66.7 / 44.5%; builder bonus rate 70.7% vs drafter 61.8%. **Expect** best rung ≈ k 1.6, u par or 3, c 24; new vs drafter003 **58–65% (2p)**, 29–34% (4p); A2 box ≠ max 11.6% → **15–20%**; mirror score +8..+20.
- Add die value ADD_V (003: 9 pts × rounds-left factor) ∈ {0, 3, 6, 9}; 0 = the ablation. Expect 3 or 6 to win; Add die pick 29–32% → 8–18%.

**M2 — joker changes, expected gift Δ** (003 builder Δ; bands: common +5..+20, uncommon +12..+28). The new core shifts every Δ (stronger reference builder); bands are judged on the 004 calibration.
| joker | 003 Δ | 0.4.0 | expected Δ | band |
|---|---|---|---|---|
| Second Wind | +10.1 | common 5 | +10 | common ✓ |
| Wild Ones | +1.3 | scores as copied face | **+7..+11** (below) | common (≥ +5 keep) |
| Deep Pockets | +30.3 (d4) | uncommon 9, d3 | d3 **+23** (+19..+27) · d2 +16 · d4 +30 ✗ | uncommon |
| Scrapper | +24.0 (keep 3, crude) / +1.2 (EV) | keep 3 | **+20..+30** (better policy); keep 2 +0..+8 (C6) | uncommon, edge |
| Scrapper + Deep Pockets | — | combo | ≤ single sum + 10 | A46 |

- Wild Ones: one-turn Monte Carlo (hold best face + 1s, 3 rolls) of 3K / 4K box points, 1 = 1 vs 1 = copied face: 5 dice +5.1 / +4.5; 6 dice +3.8 / +4.1; 7 dice +2.5 / +3.1. At the mean Pull ≈ 6: **+8 per game** on 3K + 4K, plus Pair box (Couples) synergy, plus 003's +1.3 → +7..+11.
- Deep Pockets: Δ(d) ≈ a + b × (P(bid ≥ 14 − d) / P(bid ≥ 14) − 1), 003 bids P(≥10 / 11 / 12 / 14) ≈ .35 / .30 / .25 / .17; fit a ≈ 5 (max +1), b ≈ 24. Higher pip value raises all bids: d3 may drift up → d2 fallback.
- Tier means expected ≈ common 10, uncommon 21 (003: 11.2 / 16.9).

**M3 — variant dice re-decision.** 003 diversity deltas S0 vs S were all ≈0 (entropy +0.007, cosine +0.005); the miss was the A13 guard, which S itself failed at 4p, and S0's thinner board (A29 27%, A32 2p 24%; rows 22 vs 28). Expect the new core to keep diversity deltas ≈0 and close the A13 gap on both boards; the real question is board texture vs component cost (28 variant dice, supply, Add/Remove die, pool loop). Exclusive targets (003 M6): S 7 / 9, S0 5 / 6 (ratio 0.91 at 4p).

**M4 — 4p row.** Row 3 at 4p: card pick 14.8%, snipe 14.4%, P(win | most r7) 29%. Row 4 adds 1 exclusive target (9 → 10): expect card pick 17–20%, snipe 10–13%.

**M5 — J Long Arms.** 003 J Pull r13 5.29 / 5.34 with 2 copies in 27 cards. Copies 3 → +50% Pull supply: expect Pull r13 ≈ 5.5–5.7 (A9b ≥5.8 likely still FAIL) → J stays the variant.

**M6 — budget.** 003: 57 games/s/core at 2p, 30 at 4p (calibrate and core blocks). Plan = **391k games ≈ 17.5 min** on 8 workers (2p 285k, 4p 101k, 1p 5k) + contingency 10k (+0.5 min). ≈ 27 min with a 1.5× slowdown margin for bots that keep more Action dice. Stage 0 ≈ 8 min of it, in 5 sequential steps.

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A40 | **New drafter is the strongest bot** | confirm: chosen rung vs drafter003, 2p ×5000; 1 vs 3 drafter003, 4p ×2000 | 2p ≥55%; 4p ≥27%. Fail → keep drafter003 core, report, recommend iterate on bots only |
| A41 | **S1 closed** (bot weights, not lines) | arch_small003, arch_upper003 (old core) vs new drafter | arch003: 2p ≤55%, 4p ≤30% |
| A42 | Add die priced | ADD_V ladder {0, 3, 6} vs 9; then A3 Add die pick and bar_add_die cost | adopt best (2p ≥51.5% else 9); pick 5–40%; cost ≥ −2pp both n. Pick <5% → dead space, feeds A34 |
| A1 | Action phase matters, not swamping scoring | 2p new drafter vs greedy+ (C4 definition) | 55–75% |
| A1b | Board contribution moderate | drafter mirror (on − off)/off | 30–55% (2p, 4p) |
| A2 | Score-vs-act is live | % player-rounds ≥1 Action die; % rounds box ≠ max-points box (2p) | 55–95%; ≥15% |
| A3 | No dominant / dead space | mirror pick per space; ablation bar_X 2p ×5000, 4p ×2000 | pick 5–40% (Cash in ≤50%); major (cards, Upgrade Pull, Cash in) 3–20pp; minor (chip, Add, Remove) ≥2pp; none ≤ −2pp. Upgrade Pull >20pp accepted (003 ratified) |
| A4 / A35 | Pull priced, not everyone's opener | flat14: Pull pick; rush_pull vs drafter; first acquisition = Pull; at max r13 | pick 5–20%; rush 2p 45–55%, 4p 20–30%; ≤50%; ≤60%. Fail at 14 → contingency 16; if 16 passes recommend 16 |
| A5 | Skill > luck | drafter vs random; greedy vs random (2p) | ≥95% both |
| A6 / A14 | Seats fair | mirror win by initial seat; first- and last-seat edge | 2p 45–55%, 4p 20–30%; edges ≤5pp |
| A7 | No snowball | P(leader r7 wins) vs `action_phase=off` | ≤ baseline +10pp (2p, 4p) |
| A8 | Contest matters | 4p % exclusive placements bumped | ≥10% |
| A9b | J Pool / Pull alive | per `long_arms_copies` {2, 3}: consumables / card buys; Pull r13 | ≥15%; ≥5.8 (2p, 4p) |
| A10 | Component load | 4p dice/player p95; stock-out per variant (supply 7 for hi / odd); chips p95 | ≤15; ≤10%; ≤12 |
| A11 | Scrapper in band | Scrapper Δ = max(gift_scrapper EV, scratcher_gift) per `scrapper_keep` {3, 2} | keep 3: +12..+28. Out → keep 2 if in band, else the one nearer +20 (mechanical) |
| A12 | AP / downtime bounded | as 003 (legal boxes p50; kickers; jokers changing a decision p50; turns/pr mean / p90; 4p turns/round; re-joins) | ≤8; 0–4; ≤2; ≤3 / ≤5; ≤12; ≤2 |
| A13 | Weak hands viable | arch_small (C3 definition) vs drafter | 2p 40–60%; 4p 17–33% |
| A15 | Joker power in tier band | gift probe Δ, builder (new core) holding j vs builder, 2p ×2000 (×3000 for the changed jokers) | common +5..+20, uncommon +12..+28; tier mean common < uncommon |
| A44 | **Deep Pockets fixed** | per `dp_discount` {3, 2, 4}: gift Δ; 4p P(bought \| revealed) | Δ +12..+28 and buy ≤85%; default = first passing in order 3 → 2 → 4 |
| A45 | **Wild Ones alive** (Q2 a) | gift Δ; 4p P(bought \| revealed) | Δ ≥ +5 (keep; band +5..+20); buy ≥10%. Δ < +5 → cut in 005 |
| A46 | No Pull super-combo | gift Scrapper (keep 3) + Deep Pockets vs builder | Δ ≤ Δ(Scrapper) + Δ(DP) + 10 |
| A16 | No dead / must-buy joker | 4p mirror P(bought \| revealed); % games bought | each 10–85%; each ≥5% |
| A17 | No dominant joker | 4p end-holder win − 25% | max ≤ +12pp |
| A18 / A19 | Strategy diversity; no dominant strategy | intent-archetype entropy, shares, none; mirror win by intent archetype | ≥0.85, 10–40%, none ≤10%; 2p 40–60%, 4p 17–33% |
| A20 | Fixed archetypes viable | arch_kinds / straights / upper (C3 definition) vs drafter | 2p 40–60%; 4p 17–33% |
| A21 / A22 / A23 | Asymmetry | as 003 (distinct / all-same; cosine vs jokers=off; combo incidence and edge) | as 003 (4p ≥2.5, ≤2%; 2p ≤0.75 × chance; ≤ baseline −0.05; ≥40%, +3..+15pp) |
| A24 / A26 | Shop busy; first pick contested | card pick; jokers/pg; P(win \| most r7); snipe; first-buyer edge | 15–40%; 3–8; 2p ≤65%, 4p ≤40%; 4p ≥15%, 2p ≥5%; ≤ +10pp |
| A43 | **4p row** | `shop_row_4p` 4 vs 3: A24 card pick, A26 snipe, A31, A13/A20 4p | adopt 4 iff it passes A24 where 3 fails, snipe ≥10%, A31 ≤20%, archetype 4p wins move ≤3pp; else keep 3 |
| A28 | Board scorecard | 003 rows for S, S0, S2, J (copies 3); 2p and 4p | report rows. J promotion only if A9b passes and the 003 Q2 rule holds (J ≥ S) |
| A29–A32 | Placement texture | as 003 | 1.3–2.5 and ≥30%; 1.2–2.5 and 30–75%; filler 2p ≤10%, 4p ≤20%; ≥2 good targets ≥75% |
| A34 | **Variant dice re-decided** (Q3 a) | S0 vs S and S2 vs S on the new drafter: Δ entropy, Δ cosine (own jokers=off), Δ 4p distinct / all-same; guards; scorecard rows | **cut** (005: plain d6, no pool loop / supply / Add-Remove) iff entropy Δ ≥ −0.02, cosine Δ ≤ +0.02, distinct Δ ≥ −0.1, all-same Δ ≤ +2pp, \|A13(S0) − A13(S)\| ≤5pp both n, A1b(S0) in band, and S0 rows ≥ S rows − 2. Else **two** if S2 passes the same with rows ≥ S − 1. Else keep four |
| A25 | Run cost | wall time, 8 workers | ≤45 min |
Closed (003, not re-measured): A11 plus1/plus2, A27, A36, A37, A38.

## Sim plan
**Engine 0.4.0:** implement README + `spec/game.yaml` 0.4.0. Spec restructure: `scratch` (base + scrapper, keep 3), `spaces.upgrade_pull.min_bid` 14 + `closed_at`, consumable `copies`, Deep Pockets `on_loss: pull_to_max`, Wild Ones `scores_as: copied`. New `options`: `scrapper_keep`, `dp_discount`, `shop_row_4p`, `long_arms_copies`, `pull_min_bid`. Delete code for closed options (`shop_mode` shared, `seat_space` separate, `face_chip_gain`, `scratch_rule`, `pull_cost` variants and `pull_none` baseline). Seats rotated; turn order random.

**Bots** (`engine/bots/`; all builder-family bots share the core)
| bot | 004 behaviour |
|---|---|
| random | uniform legal; pass p 0.2 |
| greedy | plain Yahtzee scoring; fixed space ranking (003) |
| greedy+ | **new core with kappa 0** (C4) |
| builder | new core (k, u, c, ADD_V; calibrated joker V and v_pull) |
| **drafter** (main, smarter) | builder + combos, denial, archetype lock (003) on the new core |
| drafter003 / arch_small003 / arch_upper003 | frozen 003 bots (k 1, u 0, c 16, ADD_V 9, 003 calibrated V); references only |
| ladder_k{k}_u{u}_c{c} | drafter with those weights (stage 0a) |
| addv{0,3,6} | new drafter with that ADD_V (stage 0c) |
| arch_small / kinds / straights / upper | **new core + archetype joker / die preferences only** (tag ×2, gain_pref, rush, remove_variants; no own pip / upper deltas; C3) |
| rush_pull | drafter that bids Pull whenever affordable |
| gift_&lt;j&gt; ×19, gift_pull, gift_scrapper_dp | builder holding j (or Pull 6, or Scrapper + Deep Pockets) from setup; no start draft |
| scratcher_gift | drafter holding Scrapper, scratches its lowest-EV box r1–4 (003 crude policy) |
| bar_&lt;space&gt; | drafter barred from a space |

**Stage 0 (sequential; each step uses the previous step's winner)**
| step | configs | n | games each | cfgs | games |
|---|---|---|---|---|---|
| 0a ladder | 32 rungs vs drafter003 | 2 | 3000 | 32 | 96,000 |
| 0b confirm | top 4 rungs by 0a win: vs drafter003 2p ×5000, 1 vs 3 4p ×2000. Pick: highest 2p win with 4p ≥26%; within 1.5pp → fewer non-003 weights | 2, 4 | — | 8 | 28,000 |
| 0c Add die | addv{0, 3, 6} vs new drafter: 2p ×3000, 4p ×2000 | 2, 4 | — | 6 | 15,000 |
| 0d calibrate | gift ×19 (wild_ones, deep_pockets, gift_scrapper at 3000) + deep_pockets d2, d4 (3000) + gift_scrapper keep 2 (3000) + scratcher_gift keep 3 / 2 (3000) + gift_scrapper_dp + gift_pull, all vs builder | 2 | 2000/3000 | 26 | 60,000 |
| 0e core0 | drafter mirror (throughput, pass-0 ref) | 2, 4 | 2000 | 2 | 4,000 |
| **stage 0** | | | | **74** | **203,000** |
Calibration rules (003, ratified): joker V = gift Δ (six-dice jokers / 0.55), clip 2..60; Scrapper V = max of gift_scrapper and scratcher_gift at the default keep; v_pull = gift_pull Δ / 13.

**Stage 1 (new core, calibrated V; defaults unless stated)**
| block | configs | n | games | cfgs | games |
|---|---|---|---|---|---|
| core | drafter mirror 1 / 2 / 4p ×5000 | 1, 2, 4 | — | 3 | 15,000 |
| matchups | drafter–greedy+ ×5000; drafter–random, greedy–random ×2000 | 2 | — | 3 | 9,000 |
| S1 refs (A41) | arch_small003, arch_upper003 vs drafter | 2, 4 | 2000 | 4 | 8,000 |
| archetypes | arch ×4 vs drafter | 2, 4 | 2000 | 8 | 16,000 |
| pull (A4) | rush_pull flat14: 2p ×4000, 4p ×2000 | 2, 4 | — | 2 | 6,000 |
| deep pockets (A44) | mirror 4p at `dp_discount` 2, 4 (3 = core) | 4 | 2000 | 2 | 4,000 |
| scrapper (A11/A16) | mirror 4p `scrapper_keep` 2 | 4 | 2000 | 1 | 2,000 |
| row (A43) | `shop_row_4p` 4: mirror + arch ×4 | 4 | 2000 | 5 | 10,000 |
| ablation | bar ×{cash_in, add_die, face_chip, remove_die, upgrade_pull, card}: 2p ×5000, 4p ×2000 | 2, 4 | — | 12 | 42,000 |
| scorecard (A28, A34, A9b) | S0, S2, J (copies 3) × (mirror + arch ×4); J copies 2 mirror | 2, 4 | 2000 | 32 | 64,000 |
| baselines | `jokers=off`, `action_phase=off`, `jokers=off`+`dice_set=none` mirror | 2, 4 | 2000 | 6 | 12,000 |
| **stage 1** | | | | **78** | **188,000** |
| contingency (only if A4/A35 fail at 14) | `pull_min_bid` 16: mirror 2p, 4p ×2000; rush 2p ×4000, 4p ×2000 | 2, 4 | — | 4 | 10,000 |
**Total 391k games (+10k) ≈ 17.5 min** on 8 workers at 003 throughput; ≤27 min at 1.5× slower bots. Budget rule (003): after 0e, if elapsed + projected stage 1 > 42 min, scale stage 1 down to ≥0.6×, floors 4000 (2p ablation) and 3000 (2p rush). Stage 0 is never scaled.

**Report metrics:** ladder table (32 rungs: win, score, A2 box ≠ max, bonus rate, Add die pick); confirm table and chosen weights; ADD_V table; calibration table with 003 Δ beside 004 Δ; all 003 metrics still applicable; Deep Pockets / Scrapper / Wild Ones buy rates and holder wins per sweep value; 4p row 3 vs 4 rows; A9b per Long Arms copies; A34 table with the new rule; runtime per block; one line per assumption id.

## Open questions
Recommendation first. Asked at the proposal gate.
- Q1 Seeds 1, 3, 4, 6–10 (still recommendations): **a confirm all as drafted** · b confirm with exceptions (name the seeds)
- Q2 Deep Pockets: **a uncommon 9, discount 3; sweep 2/3/4; default = first passing in order 3 → 2 → 4** · b stay common 5, lower the discount only · c cut it
- Q3 A34 variant-dice rule: **a cut only if diversity Δ≈0 AND arch_small(S0) within 5pp of S AND S0 passes ≥ S−2 scorecard rows; else two types if S2 passes the same; else keep four** · b diversity deltas only (003 rule) · c keep four permanently
- Q4 Archetype bots: **a drop their scoring tweaks (003 versions kept as reference checks)** · b keep the 003 tweaks on top of the new weights

## Decisions
- 2026-12-06 user: iterate from 003 with Q1 (a), Q2 (a), Q3 (a) (see plan 003 §Decisions).
- 2026-12-06 designer (propose): plan drafted; 0.4.0 drafted in README and spec with the user's answers and the recommended seeds (1, 3, 4, 6–10). Designer additions: ladder upper mode `par`, ADD_V ladder includes 0, A1 greedy+ redefinition, archetype bots without scoring deltas (C3), A41–A46, Scrapper + Deep Pockets combo probe, `pull_min_bid` 16 contingency, A34 decision rule with relative guards and scorecard rows.

- 2026-12-06 user (proposal gate): approved. Q1 a (all seeds as drafted), Q2 a (Deep Pockets uncommon 9, d3; sweep order 3 → 2 → 4), Q3 a (strict A34 rule), Q4 a (archetypes drop scoring tweaks; 003 versions as references).

## Results

## Build notes

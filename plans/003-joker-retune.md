# 003 — Dieabolical: joker retune, Pull, board cleanup
Status: propose | Rules: 0.2.0 → 0.3.0 | Date: 2026-12-05

## Goal
Fix the 002 balance problems: overtuned weak-hand jokers, Pull as the master stat, the scratch exploit, and the dead Turn order and Keep spaces. Settle the default board and shop mode. Decide whether variant dice earn their component cost.

## Proposal
Base: 0.2.0. Evidence: plan 002 §Results, `sim/reports/002.md`. Seeded from the 002 review (items 1–10). The user has **not yet answered Q1–Q8** (see Open questions). 0.3.0 is drafted with the recommended option for each question. Each alternative is a sweep `option` where that is cheap. Drafted in `README.md` and `spec/game.yaml` (0.3.0, minor).

| # | topic | 0.3.0 draft (default) | key | alternatives swept | Q |
|---|---|---|---|---|---|
| 1 | shop mode | **cards**: each row card is its own bump space (bid ≥ cost). Bump, purchase, price scale and shop-refill options deleted | `options.shop_mode`, `shop` | `shop_mode=shared` (0.2.0 default) | Q1 |
| 2 | jokers_only | kept as the one variant. Long Arms is now a **no-slot consumable ×2** costing the same as Upgrade Pull. The merged Cash in (#5) replaces Turn order. Consumables: 4 gain + 2 Trim + 2 Long Arms | `jokers_only` | `board` (in the scorecard) | Q2 |
| 3 | joker retune | Even Steven / Odd Job +5 → **+2** · Couples 2 → **1** Pair box · Pocket Money → **+1 per 2** Action dice · Straight Shooter → **uncommon 9** · Second Wind → **uncommon 9** · Wild Ones → **common 5** · Big Family **+10 to Yahtzee** · Deep Pockets → **common 5, "Upgrade Pull bids need 4 less; Pull max +1"** · *designer addition:* Long Run → **common 5** (gift Δ +12.7, 4p holder win −12pp, bought 11% when seen). No rares remain on the spaces board | `jokers.*` | gift probes re-measure all 18 | — |
| 4 | scratch | when you scratch, keep **≤2** rolled dice as Action dice (your choice); the rest go to Staging | `scratch.action_max` | `scratch_action_max` 0 / all | Q3 |
| 5 | Turn order + Cash in | **merged**: one shared **Cash in** space that scores ⌊bid/2⌋, then lets its occupants pick seats in bid order. Turn order space removed | `spaces.cash_in` | `seat_space` separate (0.2.0) / chip (Turn order also +1 chip) / rotate (no seat pick; first seat passes left) | Q4 |
| 6 | third space | **Keep cut**. Add **Scout** (exclusive, bump, min 0): at Return, after the row refresh, look at the top 3 cards of the deck, replace any row cards with them, and put the rest on the bottom | `spaces.scout` | `third_space=none` | Q5 |
| 7 | variant dice | 4 pre-made types stay the default. Add a plain-d6 baseline: `dice_set=none` removes Add/Remove die and the gain/Trim cards | `dice_sets`, `options.dice_set` | `dice_set` none / two (even + odd) | Q6, Q8 |
| 8 | Pull | **flat12** stays the default (user, 001). Bots now value Pull. Deep Pockets gives −4 | `pull_cost` | flat14 / flat16 / escalate 12→16→20 / `pull_uses_slot=on` | Q7 |
| 9 | face chip | 1 chip (unchanged). 002 ablation ≈ 0 because Cash in is an equal-value substitute (C10) | `face_chip_gain` | 2 | — |
| 10 | 002 rulings 1–7 + other | written into the README: bumped player acts next · ≤4 joker rows (Long Run uses one) · 6+/7+ alike commit all · wild 1s count 1, fewest wilds · decline at limit · Return order · Chance = 1 chosen die + kickers · chip range / Topsy mirror · Tinker at Roll · Ladder replaces bonus · Add die may take plain d6 · last seat auto. Keep and shared-bid rulings are now moot | README §Clarifications, §Return | — | — |
| 11 | closed 0.2.0 sweeps | fixed: slots scaled, seat pick = choose, jokers_only row n+2, jokers_max by n, start draft. Deleted: `extra_spaces`, `space_slots`, `turn_order_effect`, `jokers_only_row`, `purchase_pay`, `shop_refill`, `jokers_max`, `start_joker`, `price_scale`, `shop.purchase` | `options` | — | — |
| 12 | sim/metric fixes | per 002 Results item 8 (see Sim plan, Assumptions) | — | — | — |

## Critique (designer)
| # | Issue | Type | Handling |
|---|---|---|---|
| C1 | **Pull is the engine and its cost does not bind.** +1 Pull ≈ +6.2 pts per remaining round (M1), so a 12-pip Pull beats a 12-pip Cash in (6 pts) until round 12. Cost only gates *how often* you can afford it. Once bots value it, expect everyone to open with Pull: funnelling, the user's main fear | degenerate / funnel | corrected bot valuation; cost sweep; anti-funnel metric A35; structural probe `pull_uses_slot` (each Pull level uses a joker slot, so Pull competes with your build); Q7 |
| C2 | **Pull compounds** (more dice → more pips → more Pull and cards). Runaway risk rises once bots chase Pull | runaway | A7 vs the `action_phase=off` baseline, A24 P(win \| most jokers r7) |
| C3 | **New Deep Pockets may still be must-buy** if Pull stays the master stat: −4 makes a 12 bid an 8 (P(afford) ≈ .25 → .45, M1), and +1 max unlocks an 8th die | must-buy | A15 (common band ≤ +20); if over → uncommon 9 (mechanical, no question) |
| C4 | Kinds is the thin build (7–11%) | variety | Wild Ones common 5, Big Family +10 Yahtzee, Deep Pockets Pull 8 → 6-dice boxes; A18 |
| C5 | **Seat value ≈ 0** (edges ≤2pp), so merging seat pick into Cash in makes it decoration attached to the sink. Fewest rules is to rotate the first player (`seat_space=rotate`), but the user asked for Turn order to stay | rules weight | A14, A36; Q4 option d |
| C6 | **Scout may be another Keep.** The scouted card is public before the next Action phase, so the scouter must still win it in a bump contest. Its value is shaping the row plus denial (M5 ≈ 3–5 pts per use vs ≈1.75 for one die on Cash in) | dead space | A33 (pick ≥5%, ablation ≥2pp); fallback `third_space=none` |
| C7 | Scout targeting: at 3–4p you can discard the leader's combo piece. It hurts the target, not a third party, so kingmaking stays mild. Hidden info is small (3 cards go to the bottom) | kingmaking / memory | report Scout denial share |
| C8 | **With plain d6 only, the Current/Next/Staging loop does nothing** (all dice are identical), so `dice_set=none` passing would let us cut the pool loop, the supply and Add/Remove die. That is a large rules and component saving, a structural change for 004 | rules weight / cost | A34; Q8 |
| C9 | `dice_set=none` removes 2 (4p: 3) exclusive targets; overflow lands on cards and Cash in | filler | A31, A32 on S0 (M7) |
| C10 | **A3 ablation only measures surplus over the sink.** Cash in pays 0.5 pt/pip, a chip ≈ 1.6 pts ≈ one die on Cash in, so barring Face chip costs ≈0 even if it is used well. At 2000 games the 2p CI is ±2.2pp, wider than the effect | metric | 2p ablation 5000 games (±1.4pp); split A3 into major (3–20pp) and minor (≥2pp) spaces; `face_chip_gain=2` sweep |
| C11 | Cards at 4p: 3 row cards vs ~6.6 stacks per round; contest is high (002 snipe 21%) and jokers per player-game 3.19 — fine | contest | A24, A26 |
| C12 | jokers_only Pull supply: 2 Long Arms + Deep Pockets in 26 cards. Consumables recycle through reshuffles, so supply is ongoing, but row luck still gates it | Pull starvation | A9b |
| C13 | Downtime/AP: Scout adds one solo decision at Return (≤3 cards); Cash in seat picks happen only for its occupants | downtime | A12 |
| C14 | Components: −Keep, −Turn order, +Scout on the central board; +1 Long Arms card. Variant dice are pre-made (no stickering); decision in Q6 | cost | A10, A34 |
| C15 | `pull_cost=escalate` was dropped by the user in 001; it is back only as a sweep (002 review item 7) | process | sweep only; Q7 |

## Model
**M1 — Pull** (002 data). Deep Pockets gift (Pull +1 from round 1) = +80.5 → **v_pull ≈ 6.2 pts per Pull level per remaining round**. The free-Pull mirror gives +79 for +1.67 levels.
| buy in round | value of Pull +1 | vs 12 pips on Cash in |
|---|---|---|
| 1 / 4 / 7 / 10 / 12 | +74 / +56 / +37 / +19 / +6 | 6 |

Affordability from 002 bids (given ≥1 Action die: p50 7, p90 16, mean 8.3; 72% of player-rounds have Action dice): P(one stack can reach 12 / 14 / 16) ≈ .25 / .17 / .10; with Deep Pockets (8) ≈ .45. Chances to afford per player-game ≈ 13 × .72 × P: flat12 2.3, flat14 1.6, flat16 0.9. With Pull valued, bots will commit fewer dice to afford it, so the real numbers are higher.
**Prediction:** flat12 → in 2p most players reach Pull 7 by mid-game, so A35 likely FAILS (funnel). flat16 / escalate → about 1 upgrade each and Pull spread by player, so likely pass. `pull_uses_slot` → bimodal: Pull builds vs joker builds (good for A18/A21) if a slot (≈ +15–25) ≈ a Pull level bought in round ~9–10.

**M2 — joker retune, expected gift Δ** († = 002 spot check; bands as in A15)
| joker | 0.2.0 Δ | 0.3.0 | expected Δ | band |
|---|---|---|---|---|
| Even Steven / Odd Job | +52.5 / +48.5 | +2 | +16.5† / +19.2† | common 5–20 ✓ |
| Couples | +49.9 | 1 Pair box | +26.0† | uncommon 12–28 ✓ |
| Pocket Money | +49.1 | +1 per 2 | +23.3† | uncommon ✓ |
| Straight Shooter | +20.9 | uncommon 9 | +21 | uncommon ✓ |
| Second Wind | +12.4 | uncommon 9 | +12 | uncommon (edge) |
| Wild Ones | +6.4 | common 5 | +6 | common ✓ (edge) |
| Big Family | +3.3 | +10 Yahtzee | +3 + 0.89 × .83 × 10 ≈ **+11** | common ✓ |
| Long Run | +12.7 | common 5 | +13 | common ✓ |
| Deep Pockets | +80.5 | −4 cost, max +1 | **+15..+35** (depends on the bot's Pull play) | common — risk C3 |
| others | 0.2.0 values | — | unchanged; Tinker / Small Fry / Ladder +21–25 | uncommon ✓ |
Expected tier means: common ≈ 12, uncommon ≈ 21. Expected drafter mirror score ≈ 335 (002 nerf spot check) + Pull play ≈ +20–50 → **355–385**.

**M3 — scratch.** With ≤2 Action dice, a scratch yields the best 2 dice (≈ 9 pips ≈ 4.5 pts on Cash in) for a lost box (≥5 pts). A normal score keeps ≈2.3 Action dice anyway, so scratching is dominated except to dump a dead box. Spot check: scratcher 23.5% 2p, 3.6% 4p. `0` = no economy at all (1.1%); `all` = the 0.2.0 exploit (67.5%).

**M4 — merged Cash in.** ≈ 0.5 pt/pip plus a seat pick worth ≈0. 002 picks were turn order 14 / 25% and Cash in 24 / 25% (2p / 4p). Expect merged picks 25–45%, the remaining turn-order dice moving to other spaces, and barring Cash in to cost 5–8pp (002: 4.9 / 4.6pp, plus the end of the trap).

**M5 — Scout.** Deck ≈ 13 cards at 2p after setup and row. P(≥1 card of a given tag in the top 3) = .58 (3 tag cards in the deck) to .71 (4). Value per use ≈ P(hit) .6 × P(win it next round) ≈ .6 × ΔV ≈ 10 + denial ≈ **3–5 pts**, vs ≈1.75 for that die on Cash in. Expect pick 5–15% and ablation 1–4pp (noisy). Looking at 5 cards would give .80–.90, but it is not swept (keep it simple).

**M6 — dice_set=none.** 002: barring add/remove cost <1pp, die probes 44–55%, die-synergy incidence 4–5% with no edge. Expect A18 / A21 / A22 within ±0.02 and mirror score −0..−5. Saves 24 variant dice, 8 supply d6 and 2 spaces (and possibly the Current/Next loop, C8). `two` (even + odd) keeps one die family per parity joker and helps kinds (Wild Ones, Big Family).

**M7 — space capacity** (002: 1.55 / 1.64 stacks per player-round → ≈3.1 / 6.6 stacks per round at 2p / 4p)
| board | exclusive targets 2p / 4p | shared | ratio to stacks 2p / 4p |
|---|---|---|---|
| spaces, dice four | 8 / 10 (add, chip, remove, pull, scout, 3 cards; +add and chip slots) | Cash in | 2.6 / 1.5 |
| spaces, dice none | 6 / 7 | Cash in | 1.9 / 1.1 |
| jokers_only | 5 / 8 (n + 2 cards + chip slots) | Cash in | 1.6 / 1.2 |
All ≥0.8 (002 rule of thumb). A32 should improve because Pull, Scout and Cash in now carry value.

**M8 — budget.** 002 throughput: 407k games in 1657 s on 8 workers = 246 games/s. A 45 min cap = 2700 s ≈ 660k games. The plan below is **≈347k games ≈ 24 min**, leaving 1.9× headroom for slower bots (Pull valuation, Scout).

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A1 | Action phase matters but doesn't swamp scoring | 2p drafter vs greedy+ win | 55–75% |
| A1b | Board contribution moderate | drafter mirror (on − off)/off, `action_phase` | 30–55% (2p, 4p); widened from 50 because valued Pull raises scores (M2) |
| A2 | Score-vs-act is live | % player-rounds with ≥1 Action die; % rounds box ≠ max-points box (2p) | 55–95%; ≥15% |
| A3 | No dominant/dead space | drafter mirror pick per space (spaces board, 2p and 4p); ablation: drafter barred from X vs drafter (2p, 5000 games) | pick 5–40% each (Cash in ≤50%); barring costs 3–20pp for major spaces (cards, Upgrade Pull, Cash in) and ≥2pp for minor (Face chip, Scout, Add / Remove die); none ≤ −2pp (trap). Add/Remove misses feed A34, not an iterate on their own |
| A4 | Pull priced right | per `pull_cost` {flat12, 14, 16, escalate} and flat12 + `pull_uses_slot`: Pull pick in drafter mirror; rush_pull vs drafter | pick 5–20%; rush 2p 45–55%, 4p 20–30%. Default = the first passing (with A35) in order flat12 < flat14 < flat16 < escalate < slot |
| A35 | **Pull is not everyone's opener** (anti-funnel) | drafter mirror 2p and 4p: % player-games whose first acquisition after setup is Pull; % players at their Pull max at round 13 | ≤50%; ≤60% |
| A5 | Skill > luck, bots sane | drafter vs random; greedy vs random (2p) | ≥95% both |
| A6 | Seat fairness | drafter mirror win by initial seat | 2p 45–55%; 4p 20–30% each |
| A7 | No snowball beyond baseline | P(leader after r7 wins), mirror vs `action_phase=off` | ≤ baseline +10pp (2p, 4p) |
| A8 | Contest matters | 4p: % exclusive placements bumped | ≥10% |
| A9b | Pool-building alive in jokers_only | consumables / all card buys; Pull at r13 mean | ≥15%; ≥5.8 (2p, 4p) |
| A10 | Component load OK | 4p: dice/player p95; stock-outs per variant (% of add_die); chips in play p95 | ≤15; ≤10%; ≤12 |
| A11 | Scratch not an exploit | `scratcher` vs drafter at `scratch_action_max` 2 (default) | 2p ≤50%, 4p ≤25%; and mirror score at 2 vs all within ±5 pts |
| A12 | AP/downtime bounded | median legal boxes per scoring decision (boxes only, no scratch, no kicker variants); kicker count range; median jokers that change a decision; Action turns per player-round mean / p90; 4p turns per round; bump re-joins per round 4p | ≤8; 0–4; ≤2; ≤3 / ≤5; ≤12; ≤2 |
| A13 | **Weak hands viable** | `arch_small` vs drafter | 2p 40–60%; 4p 17–33% |
| A14 | Seat fair under each seat rule | first- and last-seat edges, drafter mirror, per `seat_space` | each ≤5pp (2p, 4p) |
| A36 | **Merged Cash in fixes the Turn order trap** (Q4) | `seat_space` merged vs separate: barring Cash in (A3); barring turn_order in `separate` (reference 002: −3.8 / −5.3pp); mirror score | merged: Cash in ablation 3–20pp and no space ≤ −2pp; separate still shows the trap (confirms the reason) |
| A15 | Joker power in tier band | gift probe: builder holding j from setup vs builder, 2p, Δ mean score | common +5..+20, uncommon +12..+28 (no win cap); tier mean common < uncommon. `gift_pull` (Pull 6 at setup) reported → v_pull |
| A16 | No dead / must-buy joker | 4p drafter mirror: P(bought \| revealed); % games bought | each 10–85%; each ≥5% |
| A17 | No dominant joker | 4p end-holder win − 25% | max ≤ +12pp |
| A18 | **Strategy diversity** | archetype **by intent** = tag with the highest held joker V at the end of r7 (flex excluded; "none" if no tagged joker); normalised entropy; shares | entropy ≥0.85; each share 10–40%; none ≤10% (2p, 4p) |
| A19 | **No dominant strategy** | drafter mirror win by intent archetype | 2p each 40–60%; 4p each 17–33% |
| A20 | Fixed archetypes viable | `arch_kinds` / `arch_straights` / `arch_upper` vs drafter | 2p 40–60%; 4p 17–33% |
| A21 | **Different builds at one table** | 4p distinct archetypes per game; all-same; 2p all-same vs chance rate Σ share² | 4p ≥2.5 and ≤2%; 2p ≤ 0.75 × chance |
| A22 | **Different point sources** | mean pairwise cosine of points-by-source per game vs `jokers=off` (same `dice_set`) | ≤ baseline − 0.05 |
| A23 | Combo hunting pays, not mandatory | combo incidence; holder win edge (combo list = 002 + deep_pockets+{big_family, twin_triples, huge_straight, long_run}) | ≥40%; +3..+15pp |
| A24 | Shop busy, no joker runaway | card-space pick rate; jokers acquired per player-game; P(win \| most jokers by r7) | 15–40%; 3–8; 2p ≤65%, 4p ≤40% |
| A26 | First pick is a real contest | snipe rate (bumped off a card, or your top-valued affordable card taken first); win edge of the round's first card-taker | 4p ≥15%, 2p ≥5%; edge ≤ +10pp |
| A28 | **Board and shop scorecard** | rows A3, A7, A8, A12, A13, A18–A24, A26, A29–A32, A35 for configs S (default), S-shared, J (jokers_only), S0 (dice none), S2 (dice two), J0 (jokers_only, dice none); 2p and 4p | report rows passed; required rows A13, A18, A19, A21, A31. Q1: cards stays if it passes ≥ rows of S-shared and 4p snipe(cards) > snipe(shared). Q2: promote J only if it passes ≥ rows of S and A9b |
| A29 | Multi-placement used | stacks per player-round; % with ≥2 | 1.3–2.5; ≥30% |
| A30 | Dice per bid sensible | mean dice per stack; % single-die | 1.2–2.5; 30–75% |
| A31 | Little filler | filler stack share (002 definition) | 2p ≤10%; 4p ≤20% |
| A32 | Enough interesting spaces | % placement turns with ≥2 targets worth ≥50% of the placer's top value | ≥75% (2p, 4p); lowered from 80 (002: 63 / 71%) |
| A33 | **Scout earns its slot** (Q5) | Scout pick (2p, 4p); ablation (A3 minor); % Scout uses where the scouter takes a scouted card within 2 rounds; % uses that discard an opponent's top-valued card | pick 5–30%; ablation ≥2pp; ≥30%; denial reported. Miss on 2 of 3 → recommend `third_space=none` |
| A34 | **Variant dice earn their cost** (Q6) | `dice_set` none vs four (S0 vs S, J0 vs J): Δ A18 entropy; Δ A22 cosine (each vs its own jokers=off); Δ A21 4p distinct / all-same; A13 and A1b still pass | if entropy Δ ≥ −0.02, cosine Δ ≤ +0.02, distinct Δ ≥ −0.1 and all-same Δ ≤ +2pp → recommend cutting variants (Q8 decides the pool loop). Else report `two` vs `four` on the same rows |
| A37 | Scratch cap does no collateral damage | mirror score and A2 at `scratch_action_max` 2 vs all | Δ score ≥ −5; A2 still passes |
| A25 | Run cost | full plan wall time on 8 workers | ≤45 min |
A9 (pool building) is folded into A34. A27 (shared row exhaustion) is reported for S-shared only.

## Sim plan
**Engine 0.3.0:** implement README and `spec/game.yaml`; every `options` key is a config override (first value = default). Remove the deleted options and modes; keep `shop_mode=shared` from 0.2.0. New primitives: `pull_discount`, `add_per_action_dice {per, pts}`, `scratch.action_max`, the merged `cash_in` (points + seat), `scout`, `dice_sets`, Long Arms as a consumable with `cost: pull`, `pull_uses_slot`, `face_chip_gain`, `seat_space` modes, escalate cost (12 + 4 × upgrades bought, Long Arms included). Seats rotated; turn order random at start.

**Bots** (`engine/bots/`; all builder-family bots share the core changes)
| bot | 0.3.0 behaviour |
|---|---|
| *core (builder family)* | **Pull value** V(+1) = v_pull × rounds_left (prior 6.2; stage 0 calibrates from `gift_pull`); under `pull_uses_slot` subtract the value of the lowest held joker / an open slot. Scout value = 0.5 × E[max V over 3 unseen cards − min row V]⁺ + 0.3 × best opponent's V of the row card it could discard; on resolve, replace row cards worth less to it than a scouted card, then deny the opponents' top card if its own gain is 0. Scratch keeps its 2 highest dice. Seat pick: first seat |
| random | uniform random legal turn; pass p = 0.2 |
| greedy | plain Yahtzee scoring (max immediate points, all kickers); spaces: highest-tier affordable card > pull > add_die (d6hi) > chip > remove > Cash in |
| greedy+ | greedy scoring + builder action logic (A1) |
| builder | 002 builder + core changes |
| **drafter** (main mirror bot, smarter) | 002 drafter + core changes; **locks its archetype after its 2nd tagged joker** (own tag ×1.5, others ×0.7) |
| arch_small / kinds / straights / upper | 002 definitions + core |
| rush_pull | drafter that bids on Pull (space or Long Arms) whenever it can afford it, until capped |
| scratcher | drafter that scratches its lowest-EV open box in rounds 1–4 |
| bar_&lt;space&gt; | drafter barred from that space (ablation) |
| gift_&lt;joker&gt; ×18, gift_pull | builder holding joker j (or Pull 6) from setup; no start draft for either seat |

**Configs** (stage 0 uses M2 priors and v_pull 6.2; stage 1 uses the calibrated values; probes are 1 probe vs n−1 drafters)
| block | configs | n | games each | cfgs | games |
|---|---|---|---|---|---|
| calibrate (s0) | gift_×18 + gift_pull vs builder | 2 | 2000 | 19 | 38,000 |
| core0 (s0) | drafter mirror | 2, 4 | 2000 | 2 | 4,000 |
| core | drafter mirror 1/2/4p ×5000; builder mirror 2/4p ×2000 | 1, 2, 4 | — | 5 | 19,000 |
| matchups | drafter–greedy+ ×5000; drafter–random, greedy–random ×2000 | 2 | — | 3 | 9,000 |
| archetypes | arch_×4 vs drafter | 2, 4 | 2000 | 8 | 16,000 |
| pull (A4, A35) | {flat12, flat14, flat16, escalate, flat12+`pull_uses_slot`} × (rush 2p ×4000, rush 4p ×2000, mirror 2p and 4p ×2000); the flat12 mirrors = core | 2, 4 | — | 18 | 46,000 |
| scratch (A11, A37) | scratcher × `scratch_action_max` {2, 0, all} 2p ×3000; scratcher 4p (2) ×2000; mirror 2p {0, all} ×2000 | 2, 4 | — | 6 | 15,000 |
| seat (Q4) | `seat_space` {separate, chip, rotate} mirror (+ bar_turn_order 2p ×5000 under separate) | 2, 4 | 2000 | 7 | 17,000 |
| scout off (Q5) | `third_space=none` mirror | 2, 4 | 2000 | 2 | 4,000 |
| shop (Q1) | `shop_mode=shared` × (mirror + arch_×4) | 2, 4 | 2000 | 10 | 20,000 |
| chip | `face_chip_gain=2` mirror | 2, 4 | 2000 | 2 | 4,000 |
| ablation, spaces | bar_× {cash_in, add_die, face_chip, remove_die, upgrade_pull, scout, card}: 2p ×5000, 4p ×2000 | 2, 4 | — | 14 | 49,000 |
| ablation, jokers_only | bar_× {cash_in, face_chip, card}: 2p ×3000, 4p ×2000 | 2, 4 | — | 6 | 15,000 |
| scorecard (A28) | J, S0, S2, J0 × (mirror + arch_×4); S = core + archetypes | 2, 4 | 2000 | 40 | 80,000 |
| baselines | `jokers=off`, `action_phase=off`, `pull_cost=none`, `jokers=off`+`dice_set=none` mirror | 2, 4 | 2000 | 8 | 16,000 |
| **total** | | | | **150** | **≈352,000** |
Budget: ≈24 min at 002 throughput (246 games/s on 8 workers). The sim measures stage-0 throughput; if the projected total exceeds 42 min, scale stage 1 by up to 0.6×, but never below 4000 (2p ablation) or 3000 (2p rush) games. Pull and scorecard runs use flat12. If A4 picks another cost, the review recommends it and 004 confirms it.

**Report metrics:** all 002 metrics that still apply, plus: archetype by intent (r7) and by points (for continuity); chance rate Σ share² (2p); legal boxes per scoring decision; Pull level by round, first-acquisition type, % at Pull max r13, Pull bids and bumps; Scout picks, scouted-card take rate, Scout denial; Cash in picks, points and seat picks; scratch rate and Action dice kept; per-joker gift Δ, buy rate and holder win; Long Arms and consumable buys (jokers_only); runtime per block; one line per assumption id.

## Open questions
Resolve these in the finalizing session. Defaults drafted = **recommended**. All are sweepable in this plan, so the sim can run before they are answered; answers only change the default.

**Q1 — Shop mode.** Evidence (002 A28): cards and shared tie on rows (17/30); cards has the stronger contest (snipe 8.4 / 21.0% vs 6.3 / 15.9% at 2p / 4p) and fewer rules (every card is an ordinary bump space; no buy order or row-exhaustion rule). Purchase had no contest at any price (snipe ≤6.5%); bump was harshest (fewest jokers, re-joins 0.53 per round).
(a) **cards default; delete shared, bump and purchase — recommended** (shared kept as a 003 sweep only) · (b) keep shared as the default · (c) keep both as rules.

**Q2 — jokers_only.** Evidence: the only config with fair fixed archetypes (A20 50–54% / 25–30%), fewest spaces, but Pull-starved (Pull r13 5.35 / 5.26), A1b 4p 24%, Turn order was the 4p dump (46%), score −22.
(a) **keep as the one variant with fixes (Long Arms no-slot ×2, merged Cash in) — recommended** · (b) promote to the main board (only if A28 shows J ≥ S) · (c) drop it.

**Q3 — Scratch.** Evidence: scratcher 67.5% (2p) in 0.2.0. † Spot checks: ≤2 dice kept 23.5% (2p) / 3.6% (4p); ≤0 1.1%; mirror score unchanged.
(a) **keep at most 2 Action dice — recommended** (scratch stays a modest economy move) · (b) keep 0 (scratch = pure dump, simplest) · (c) unchanged.

**Q4 — Turn order.** Evidence: barring Turn order *raises* win rate +3.8 / +5.3pp (a trap); seat edges ≤2pp; Cash in is a needed floor (bar −4.9pp; filler 2–3%).
(a) **merge into Cash in: score ⌊bid/2⌋ + pick seats in bid order — recommended** (keeps the user's Turn order, removes a space) · (b) separate Turn order that also gives +1 chip · (c) leave as in 0.2.0 · (d) *new:* no seat pick at all; the first seat passes left each round (fewest rules; seat is worth ≈0).

**Q5 — Third space.** Evidence: Keep 1% picks, ablation ≈0. Reroll token ≈ 1 pt (an extra roll ≈ 1 pt/round, S6); Swap is pool-shaping ≈ 0pp (S4).
(a) **Scout: look at 3, replace any row cards, rest to the bottom — recommended** · (b) Reroll token · (c) Swap · (d) no third space (`third_space=none`, swept).

**Q6 — Variant dice.** Evidence: barring Add/Remove costs <1pp; die_X probes 44–55%; die synergies ≈5% with no edge; the user rules out in-play stickering.
(a) **keep 4 pre-made types for now; cut them if A34 holds (plain d6 within 0.02) — recommended** · (b) 4 types as pre-made custom dice regardless · (c) 2 types (`two` = even + odd, swept) · (d) coloured standard d6 + face-mapping card.

**Q7 — Pull (new).** Evidence: Pull is the master stat (Deep Pockets gift +80.5; free-Pull mirror +79; rush 56–60% at every cost 8–16). M1 predicts that flat12 funnels once bots value Pull.
(a) keep flat12 (user, 001) · (b) **the first cost passing A4 + A35 in order flat14 / flat16 / escalate — recommended** · (c) `pull_uses_slot`: each Pull level above 5 uses a joker slot (anti-funnel by construction; one more rule) · (d) `pull_max` 6.
Note: escalate was dropped by the user in 001 and is back only as a sweep.

**Q8 — Pool loop if variants go (new, for 004).** If A34 passes, every die is a plain d6 and the Current / Next / Staging loop, the supply and Add/Remove die do nothing.
(a) **cut them: each round roll Pull-many dice (big rules and component saving; structural, so it needs its own iteration) — recommended if A34 passes** · (b) keep 2 variant types so the loop still matters · (c) keep everything.

## Decisions
- 2026-12-05 user: iterate from 002. The plan is drafted now and finalized in another session; Q1–Q6 open.
- 2026-12-05 designer (propose): full plan drafted. 0.3.0 in README and spec uses the recommended options. Alternatives are sweeps. Designer additions: Long Run → common 5, `face_chip_gain` sweep, `seat_space=rotate`, `pull_uses_slot`, A35–A37, Q7, Q8.

## Results

## Build notes

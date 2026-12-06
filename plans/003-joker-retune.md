# 003 — Dieabolical: joker retune, Pull, board cleanup
Status: sim | Rules: 0.2.0 → 0.3.0 | Date: 2026-12-05

## Goal
Fix the 002 balance problems: overtuned weak-hand jokers, Pull as the master stat, the scratch exploit (now a joker ability), and the dead Turn order and Keep spaces. Measure whether jokers_only should become the main board and whether variant dice earn their component cost.

## Proposal
Base: 0.2.0. Evidence: plan 002 §Results, `sim/reports/002.md`. The user answered Q1–Q8 and reopened scratch at the gate (Q9, §Decisions). Drafted in `README.md` and `spec/game.yaml` (0.3.0, minor).

| # | topic | 0.3.0 (default) | key | swept alternatives | Q |
|---|---|---|---|---|---|
| 1 | shop mode | **cards**: each row card is its own bump space (bid ≥ cost). Shared, bump and purchase shops deleted from the rules | `options.shop_mode`, `shop` | `shared` (0.2.0, reference only) | Q1 a |
| 2 | jokers_only | stays a variant in 0.3.0. **Promoted to the main board in 004 if A28 shows J ≥ S.** Long Arms is a **no-slot consumable ×2** costing the same as Upgrade Pull. Merged Cash in (#5). Consumables: 4 gain + 2 Trim + 2 Long Arms | `options.board`, `jokers_only` | scorecard (A28) | Q2 b |
| 3 | joker retune | Even Steven / Odd Job +5 → **+2** · Couples 2 → **1** Pair box · Pocket Money → **+1 per 2** Action dice · Straight Shooter → **uncommon 9** · Second Wind → **uncommon 9** · Wild Ones → **common 5** · Big Family **+10 to Yahtzee** · Deep Pockets → **common 5, "Upgrade Pull bids need 4 less; Pull max +1"** · Long Run → **common 5** (designer) · **new: Scrapper** (uncommon 9, flex; #4). 19 jokers. No rares remain on the spaces board | `jokers.*` | gift probes re-measure all 19 | — |
| 4 | scratch | **scratch is a joker ability** (variant A). Base: no voluntary scratch; you must score a box that can score. Only if none can, write 0 in one open box, commit nothing, all rolled dice go to Staging. **Scrapper** joker: you may scratch any time, and every scratch keeps all rolled dice as Action dice | `scratch_rules`, `jokers.scrapper` | `scratch_rule` plus1 (B: base ≤1, Scrapper ≤2) / plus2 (Q3 a draft, no joker) / all (0.2.0 ref); `scrapper_keep` 3 | Q9 (user: A) |
| 5 | Turn order + Cash in | **merged**: one shared Cash in space scores ⌊bid/2⌋, then its occupants pick seats in bid order. Turn order space removed | `spaces.cash_in` | `seat_space=separate` (0.2.0, A36 reference) | Q4 a |
| 6 | third space | **none**: Keep cut, Scout not added | — | — | Q5 d |
| 7 | variant dice | 4 pre-made types stay. Cut them (and, in 004, the pool loop, supply and Add/Remove die) if A34 holds | `dice_sets`, `options.dice_set` | `dice_set` none / two | Q6 a, Q8 a |
| 8 | Pull | rules draft and all non-pull runs use **flat14**. Final default = first of **flat14 → flat16 → escalate** passing A4 + A35. flat12 (0.2.0) is a reference only and cannot be chosen. Deep Pockets −4 | `pull_cost` | flat16 / escalate / flat12 ref | Q7 b |
| 9 | face chip | 1 chip (unchanged). 002 ablation ≈ 0 because Cash in is an equal-value substitute (C8) | `face_chip_gain` | 2 | — |
| 10 | 002 rulings 1–7 + other | in README: bumped player acts next · ≤4 joker rows (Long Run uses one) · 6+/7+ alike commit all · wild 1s count 1, fewest wilds · decline at limit · Return order · Chance = 1 chosen die + kickers · chip range / Topsy mirror · Tinker at Roll · Ladder replaces bonus · Add die may take plain d6 · last seat auto | README §Clarifications, §Return | — | — |
| 11 | closed sweeps | fixed: slots scaled, seat pick = choose, jokers_only row n+2, jokers_max by n, start draft. Deleted: Keep, `extra_spaces`, `space_slots`, `turn_order_effect`, `jokers_only_row`, `purchase_pay`, `shop_refill`, `jokers_max`, `start_joker`, `price_scale`, `shop.purchase` | `options` | — | — |
| 12 | sim/metric fixes | per 002 Results item 8 (Sim plan, Assumptions) | — | — | — |

## Critique (designer)
| # | Issue | Type | Handling |
|---|---|---|---|
| C1 | **Pull is the engine; cost does not bind.** +1 Pull ≈ +6.2 pts per remaining round (M1), so a 14-pip Pull beats 14 pips on Cash in (7 pts) until round 12. Cost only gates *how often*. Once bots value it, everyone may open with Pull (funnel) | degenerate / funnel | corrected bot valuation; cost sweep; anti-funnel A35 |
| C2 | **Pull compounds** (more dice → more pips → more Pull and cards) | runaway | A7 vs `action_phase=off`; A24 P(win \| most jokers r7) |
| C3 | **Deep Pockets may stay must-buy**: −4 makes a 14 bid a 10 (P(afford) ≈ .17 → ≈.35, M1) and +1 max unlocks an 8th die | must-buy | A15 (common ≤ +20); if over → uncommon 9 (mechanical, no question) |
| C4 | Kinds is the thin build (7–11%) | variety | Wild Ones common 5, Big Family +10 Yahtzee, Deep Pockets; A18 |
| C5 | Seat value ≈ 0 (edges ≤2pp), so the seat pick on Cash in is near-decoration. User keeps it (Q4 a); cost is one Return step | rules weight | A14, A36 |
| C6 | No third space: fewer exclusive targets; S0 at 4p is the tightest board (0.91, M6) | filler | A31, A32 on S0 |
| C7 | **With plain d6 only, the Current/Next/Staging loop does nothing**, so passing A34 lets 004 cut the pool loop, supply and Add/Remove die (Q8 a) | rules weight / cost | A34; 004 matrix (A28) |
| C8 | **A3 ablation only measures surplus over the sink.** Cash in pays 0.5 pt/pip; a chip ≈ 1.6 pts ≈ one die on Cash in, so barring Face chip costs ≈0 even if used well. 2p CI at 2000 games ±2.2pp | metric | 2p ablation 5000 games (±1.4pp); A3 major/minor split; `face_chip_gain=2` sweep |
| C9 | Cards at 4p: 3 row cards vs ~6.6 stacks per round; contest high (002 snipe 21%), jokers 3.19 per player-game — fine | contest | A24, A26 |
| C10 | jokers_only Pull supply: 2 Long Arms + Deep Pockets in 27 cards; recycles on reshuffle, but row luck gates it. Matters more now that J may become the main board | Pull starvation | A9b (required for promotion) |
| C11 | Escalate (dropped in 001) is a default candidate again (Q7 b). Its first upgrade (12) is cheaper than flat14; it binds on the 2nd | process | A4 order |
| C12 | **Variant B's joker is dead.** Capped scratch is ≈0 value (≤2: scratcher 23.5%, mirror score unchanged; M3), so ≤1 → ≤2 changes nothing and the joker would sit in the row | dead card | A15/A16 under plus1; A38 |
| C13 | **Scrapper (keep all) is the 0.2.0 exploit on one player** (scratcher 67.5%, +25 pts). As an asymmetric power in an uncommon slot that is fine if Δ ≤ +28; risk is over-band | must-buy | `scrapper_keep` {all, 3} swept; A15 picks N (mechanical) |
| C14 | **Low legal scores are a partial scratch already** (Ones with one 1 keeps 4–6 Action dice), so Scrapper's edge is zeroing any box and keeping every die | metric | `scratcher_gift` policy probe (A11) |
| C15 | **No voluntary zero breaks a Yahtzee habit** (zero Yahtzee instead of wasting Chance). Familiarity cost; rule text is shorter and one fewer option per scoring decision (A12) | rules weight | A37 collateral; forced-zero rate |
| C16 | Other scratch abilities rejected: scratch + chip (≈ +1.6 pts per use, too small to buy); scratch without losing the box (= skipping a round, which with joker boxes costs only a surplus box: ≈ same as Scrapper, more text) | scope | — |

## Model
**M1 — Pull** (002 data). Deep Pockets gift (Pull +1 from round 1) = +80.5 → **v_pull ≈ 6.2 pts per Pull level per remaining round**.
| buy in round | 1 / 4 / 7 / 10 / 12 |
|---|---|
| value of Pull +1 | +74 / +56 / +37 / +19 / +6 (14 pips on Cash in = 7) |

Affordability from 002 bids (≥1 Action die: p50 7, p90 16, mean 8.3; 72% of player-rounds): P(one stack reaches 12 / 14 / 16) ≈ .25 / .17 / .10; Deep Pockets at flat14 (10) ≈ .35. Chances per player-game ≈ 13 × .72 × P: flat12 2.3, flat14 1.6, flat16 0.9; escalate 2.3 for the first upgrade, then 0.9. Bots that value Pull will commit fewer dice, so real numbers are higher.
**Prediction:** flat12 funnels (A35 FAIL, reference). flat14 borderline. flat16 / escalate ≈ 1 upgrade each, Pull spread by player → likely pass.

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
| Deep Pockets | +80.5 | −4 cost, max +1 | **+15..+35** (depends on bot Pull play) | common — risk C3 |
| Scrapper | new | keep all / 3 | **+20..+40** / +8..+18 (M3) | uncommon — risk C13 |
| others | 0.2.0 values | — | Tinker / Small Fry / Ladder +21–25 | uncommon ✓ |
Tier means: common ≈ 12, uncommon ≈ 21. Drafter mirror score ≈ 335 (002 spot check) + Pull play +20–50 → **355–385**.

**M3 — scratch.** 002 data: scratch keeping all → scratcher 67.5% (365 vs 340 pts, crude r1–4 policy); ≤2 → 23.5% 2p / 3.6% 4p, mirror score unchanged (352.8); ≤0 → 1.1%. Drafters scratch 0.31–0.47 per game, mostly dumps. So capped scratch (≤1, ≤2) is ≈0 value: a scratch yields ≤2 dice (≈9 pips ≈ 4.5 pts on Cash in) for a lost box (≥5), and a normal score keeps ≈2.3 Action dice anyway.
| rule | base | Scrapper | expected Scrapper gift Δ | verdict |
|---|---|---|---|---|
| **A `joker`** (default) | forced zero only, 0 dice kept | voluntary, keep all | +20..+40 (above 0.2.0's +25: the base no longer dumps freely) | uncommon if ≤ +28, else `scrapper_keep` 3 (+8..+18) |
| B `plus1` | voluntary, ≤1 | ≤2 | +0..+3 | dead (C12) |
| `plus2` (Q3 a) | voluntary, ≤2 | not in deck | — | works, but a base rule with ≈0 use |
| `all` (0.2.0) | voluntary, all | not in deck | — | exploit (reference) |
Forced zero (A) needs Chance filled and no legal pattern/upper box: expect ≤0.3 per player-game; displaced voluntary scratches cost the mirror ≈ −0..−3 pts.
**Why A:** shortest base rule (no cap, one fewer option per decision), the dumping economy becomes an asymmetric build piece (the joker design goal), and it is the only variant whose joker carries value. B adds a rule and a dead card; plus2 keeps a rule nobody uses well.

**M4 — merged Cash in.** ≈ 0.5 pt/pip + a seat pick worth ≈0. 002 picks: turn order 14 / 25%, Cash in 24 / 25% (2p / 4p). Expect merged picks 25–45% and barring Cash in to cost 5–8pp (002: 4.9 / 4.6pp, plus the end of the trap).

**M5 — dice_set=none.** 002: barring Add/Remove < 1pp, die probes 44–55%, die-synergy incidence 4–5% with no edge. Expect A18 / A21 / A22 within ±0.02, mirror score −0..−5. Saves 24 variant dice, 8 supply d6, 2 spaces (and in 004 the pool loop, C7). `two` (even + odd) keeps one die family per parity joker.

**M6 — space capacity** (002: ≈3.1 / 6.6 stacks per round at 2p / 4p)
| board | exclusive targets 2p / 4p | shared | ratio 2p / 4p |
|---|---|---|---|
| S (dice four) | 7 / 9 (add, chip, remove, pull, 3 cards; +add and chip slots) | Cash in | 2.3 / 1.4 |
| S0 (dice none) | 5 / 6 | Cash in | 1.6 / 0.91 |
| J, J0 | 5 / 8 (n + 2 cards + chip slots) | Cash in | 1.6 / 1.2 |
All ≥0.8 (002 rule of thumb); S0 4p is the tightest.

**M7 — budget.** 002 throughput 246 games/s on 8 workers; 45 min cap ≈ 660k games. Plan = **340k games ≈ 23 min**, 1.9× headroom for the slower Pull-valuing bots.

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A1 | Action phase matters but doesn't swamp scoring | 2p drafter vs greedy+ win | 55–75% |
| A1b | Board contribution moderate | drafter mirror (on − off)/off, `action_phase` | 30–55% (2p, 4p) |
| A2 | Score-vs-act is live | % player-rounds with ≥1 Action die; % rounds box ≠ max-points box (2p) | 55–95%; ≥15% |
| A3 | No dominant/dead space | drafter mirror pick per space (2p, 4p); ablation: bar_X vs drafter (2p ×5000) | pick 5–40% each (Cash in ≤50%); barring costs 3–20pp for major spaces (cards, Upgrade Pull, Cash in), ≥2pp for minor (Face chip, Add / Remove die); none ≤ −2pp (trap). Add/Remove misses feed A34, not an iterate on their own |
| A4 | Pull priced right | per `pull_cost` {flat14, flat16, escalate; flat12 ref}: Pull pick in drafter mirror; rush_pull vs drafter | pick 5–20%; rush 2p 45–55%, 4p 20–30%. **Default = first of flat14 → flat16 → escalate passing A4 + A35.** None pass → recommend iterate (Q7 c `pull_uses_slot` / d `pull_max` 6 in 004) |
| A35 | **Pull is not everyone's opener** | drafter mirror 2p and 4p: % player-games whose first acquisition after setup is Pull; % players at Pull max at r13 | ≤50%; ≤60% |
| A5 | Skill > luck, bots sane | drafter vs random; greedy vs random (2p) | ≥95% both |
| A6 | Seat fairness | drafter mirror win by initial seat | 2p 45–55%; 4p 20–30% each |
| A7 | No snowball beyond baseline | P(leader after r7 wins), mirror vs `action_phase=off` | ≤ baseline +10pp (2p, 4p) |
| A8 | Contest matters | 4p: % exclusive placements bumped | ≥10% |
| A9b | Pool-building alive in jokers_only | consumables / all card buys; Pull at r13 mean | ≥15%; ≥5.8 (2p, 4p) |
| A10 | Component load OK | 4p: dice/player p95; stock-outs per variant (% of add_die); chips in play p95 | ≤15; ≤10%; ≤12 |
| A11 | Scratch not an exploit | A: `scratcher_gift` (Scrapper from setup, scratches its lowest-EV box r1–4) Δ score vs builder, per `scrapper_keep`; plus1 / plus2: `scratcher` vs drafter | A: Δ ≤ +28; plus1 / plus2: 2p ≤50%, 4p ≤25% |
| A12 | AP/downtime bounded | median legal boxes per scoring decision (no scratch, no kicker variants); kicker count range; median jokers that change a decision; Action turns per player-round mean / p90; 4p turns per round; bump re-joins per round 4p | ≤8; 0–4; ≤2; ≤3 / ≤5; ≤12; ≤2 |
| A13 | **Weak hands viable** | `arch_small` vs drafter | 2p 40–60%; 4p 17–33% |
| A14 | Seat fair under each seat rule | first- and last-seat edges, drafter mirror, `seat_space` merged and separate | each ≤5pp (2p, 4p) |
| A36 | **Merged Cash in fixes the Turn order trap** | merged: bar_cash_in (A3), all spaces; separate: bar_turn_order (002 ref −3.8 / −5.3pp) | merged: Cash in ablation 3–20pp and no space ≤ −2pp; separate still shows the trap |
| A15 | Joker power in tier band | gift probe: builder holding j from setup vs builder, 2p, Δ mean score | common +5..+20, uncommon +12..+28; tier mean common < uncommon. `gift_pull` (Pull 6 at setup) → v_pull. Scrapper: `scrapper_keep` = all if in band, else 3 if in band, else the one nearer +20 (mechanical) |
| A16 | No dead / must-buy joker | 4p drafter mirror: P(bought \| revealed); % games bought | each 10–85%; each ≥5% |
| A17 | No dominant joker | 4p end-holder win − 25% | max ≤ +12pp |
| A18 | **Strategy diversity** | archetype **by intent** = tag of the highest-V held joker at end of r7 (flex excluded; "none" if no tagged joker); normalised entropy; shares | entropy ≥0.85; each share 10–40%; none ≤10% (2p, 4p) |
| A19 | **No dominant strategy** | drafter mirror win by intent archetype | 2p each 40–60%; 4p each 17–33% |
| A20 | Fixed archetypes viable | `arch_kinds` / `arch_straights` / `arch_upper` vs drafter | 2p 40–60%; 4p 17–33% |
| A21 | **Different builds at one table** | 4p distinct archetypes per game; all-same; 2p all-same vs chance rate Σ share² | 4p ≥2.5 and ≤2%; 2p ≤ 0.75 × chance |
| A22 | **Different point sources** | mean pairwise cosine of points-by-source per game vs `jokers=off` (same `dice_set`) | ≤ baseline − 0.05 |
| A23 | Combo hunting pays, not mandatory | combo incidence; holder win edge (002 list + deep_pockets+{big_family, twin_triples, huge_straight, long_run}) | ≥40%; +3..+15pp |
| A24 | Shop busy, no joker runaway | card-space pick rate; jokers per player-game; P(win \| most jokers by r7) | 15–40%; 3–8; 2p ≤65%, 4p ≤40% |
| A26 | First pick is a real contest | snipe rate (bumped off a card, or top-valued affordable card taken first); win edge of the round's first card-taker | 4p ≥15%, 2p ≥5%; edge ≤ +10pp |
| A28 | **Board scorecard → 004 base** | rows A3, A7, A8, A12, A13, A18–A24, A26, A29–A32, A35 for S (default), S-shared (ref), J, S0, S2, J0; 2p and 4p. Required rows: A13, A18, A19, A21, A31 | report rows passed. **Q2 rule: J ≥ S** iff J passes ≥ as many rows (2p+4p) as S, every required row S passes, and A9b. If A34 passes, judge J0 vs S0 the same way. J ≥ S → 004 promotes jokers_only to the main board; else it stays the variant. See matrix below |
| A29 | Multi-placement used | stacks per player-round; % with ≥2 | 1.3–2.5; ≥30% |
| A30 | Dice per bid sensible | mean dice per stack; % single-die | 1.2–2.5; 30–75% |
| A31 | Little filler | filler stack share (002 definition) | 2p ≤10%; 4p ≤20% |
| A32 | Enough interesting spaces | % placement turns with ≥2 targets worth ≥50% of the placer's top value | ≥75% (2p, 4p) |
| A34 | **Variant dice earn their cost** (Q6) | `dice_set` none vs four on the A28 board (S0 vs S or J0 vs J): Δ A18 entropy; Δ A22 cosine (each vs own jokers=off); Δ A21 4p distinct / all-same; A13 and A1b still pass | entropy Δ ≥ −0.02, cosine Δ ≤ +0.02, distinct Δ ≥ −0.1, all-same Δ ≤ +2pp → cut variants (Q8 a: 004 also cuts the pool loop, supply, Add/Remove die). Else report `two` vs `four` |
| A37 | Scratch rule does no collateral damage | drafter mirror 2p, 4p: score and A2 at `joker` vs `plus2`; forced zeros per player-game | Δ score ≥ −5; A2 still passes; ≤0.5 |
| A38 | **Scratch default** (Q9) | A11, A15, A16 (Scrapper), A37 per `scratch_rule` | recommend the first passing in order `joker` → `plus1` → `plus2`; `plus1` needs its Scrapper in A15/A16 band (expected FAIL, C12) |
| A25 | Run cost | full plan wall time on 8 workers | ≤45 min |
A9 is folded into A34. A27 (row exhaustion) is reported for S-shared only.

**004 base (A28 × A34)**
| J ≥ S | A34 | 004 base |
|---|---|---|
| no | fail | spaces board, 4 variant types |
| no | pass | spaces board, plain d6; cut pool loop, supply, Add/Remove die |
| yes | fail | jokers_only board, 4 variant types |
| yes | pass | jokers_only board, plain d6; cut pool loop, supply, gain/Trim consumables |

## Sim plan
**Engine 0.3.0:** implement README and `spec/game.yaml`; every `options` key is a config override (first value = default). Remove deleted options and modes (Keep, purchase/bump shop, `third_space`); keep `shop_mode=shared` and `seat_space=separate` from 0.2.0 code. New primitives: `pull_discount`, `add_per_action_dice {per, pts}`, `scratch_rules` (voluntary flag, keep cap, forced zero; Scrapper override; Scrapper leaves the deck under plus2 / all), merged `cash_in` (points + seat), `dice_sets`, Long Arms consumable with `cost: pull`, `face_chip_gain`, escalate (12 + 4 × upgrades bought, Long Arms included). Default `pull_cost` flat14. Seats rotated; turn order random at start.

**Bots** (`engine/bots/`; builder-family bots share the core changes)
| bot | 0.3.0 behaviour |
|---|---|
| *core (builder family)* | **Pull value** V(+1) = v_pull × rounds_left (prior 6.2; stage 0 calibrates from `gift_pull`). Scratch (when legal) keeps its highest dice up to the cap. Scrapper valued like other jokers (stage 0 calibrates). Seat pick: first seat |
| random | uniform random legal turn; pass p = 0.2 |
| greedy | plain Yahtzee scoring (max immediate points, all kickers); spaces: highest-tier affordable card > pull > add_die (d6hi) > chip > remove > Cash in |
| greedy+ | greedy scoring + builder action logic (A1) |
| builder | 002 builder + core |
| **drafter** (main mirror, smarter) | 002 drafter + core; **locks its archetype after its 2nd tagged joker** (own tag ×1.5, others ×0.7) |
| arch_small / kinds / straights / upper | 002 definitions + core |
| rush_pull | drafter that bids on Pull (space or Long Arms) whenever affordable, until capped |
| scratcher | drafter that scratches its lowest-EV open box in rounds 1–4 whenever voluntary scratch is legal for it |
| scratcher_gift | scratcher holding Scrapper from setup (A); vs builder, like gift probes |
| bar_&lt;space&gt; | drafter barred from that space (ablation) |
| gift_&lt;joker&gt; ×19, gift_pull | builder holding joker j (or Pull 6) from setup; no start draft for either seat |

**Configs** (default pull_cost flat14 everywhere except the pull block; stage 0 uses M2 priors and v_pull 6.2, stage 1 the calibrated values; probes = 1 probe vs n−1 drafters)
| block | configs | n | games each | cfgs | games |
|---|---|---|---|---|---|
| calibrate (s0) | gift_×19 + gift_pull vs builder | 2 | 2000 | 20 | 40,000 |
| core0 (s0) | drafter mirror | 2, 4 | 2000 | 2 | 4,000 |
| core | drafter mirror 1/2/4p ×5000; builder mirror 2/4p ×2000 | 1, 2, 4 | — | 5 | 19,000 |
| matchups | drafter–greedy+ ×5000; drafter–random, greedy–random ×2000 | 2 | — | 3 | 9,000 |
| archetypes | arch_×4 vs drafter | 2, 4 | 2000 | 8 | 16,000 |
| pull (A4, A35) | {flat14, flat16, escalate, flat12 ref} × (rush 2p ×4000, rush 4p ×2000) + mirror 2p, 4p ×2000 for the 3 non-default costs (flat14 mirror = core) | 2, 4 | — | 14 | 36,000 |
| scratch (A11, A37, A38) | joker: gift_scrapper keep 3, scratcher_gift keep {all, 3} 2p ×3000 · plus1: mirror 2p, 4p ×2000, scratcher vs drafter 2p ×3000, gift_scrapper 2p ×3000 · plus2: mirror 2p, 4p ×2000, scratcher vs drafter 2p ×3000, 4p ×2000 · all: mirror 2p ×2000 | 2, 4 | — | 12 | 30,000 |
| seat (A14, A36) | `seat_space=separate` mirror 2p, 4p ×2000; bar_turn_order 2p ×5000 (separate) | 2, 4 | — | 3 | 9,000 |
| shop (ref) | `shop_mode=shared` × (mirror + arch_×4) | 2, 4 | 2000 | 10 | 20,000 |
| chip | `face_chip_gain=2` mirror | 2, 4 | 2000 | 2 | 4,000 |
| ablation, spaces | bar_× {cash_in, add_die, face_chip, remove_die, upgrade_pull, card}: 2p ×5000, 4p ×2000 | 2, 4 | — | 12 | 42,000 |
| ablation, jokers_only | bar_× {cash_in, face_chip, card}: 2p ×3000, 4p ×2000 | 2, 4 | — | 6 | 15,000 |
| scorecard (A28) | J, S0, S2, J0 × (mirror + arch_×4); S = core + archetypes | 2, 4 | 2000 | 40 | 80,000 |
| baselines | `jokers=off`, `action_phase=off`, `pull_cost=none`, `jokers=off`+`dice_set=none` mirror | 2, 4 | 2000 | 8 | 16,000 |
| **total** | | | | **145** | **340,000** |
Budget ≈23 min at 002 throughput (45 min cap ≈ 660k; 1.9× headroom). The sim measures stage-0 throughput; if the projected total exceeds 42 min, scale stage 1 by up to 0.6×, never below 4000 (2p ablation) or 3000 (2p rush). If A4 picks flat16 or escalate, the review says whether any flat14-based row (A28, A3) is near its threshold; 004 re-runs those at the chosen cost.

**Report metrics:** all 002 metrics that still apply, plus: archetype by intent (r7) and by points; chance rate Σ share² (2p); legal boxes per scoring decision; Pull level by round, first-acquisition type, % at Pull max r13, Pull bids and bumps; Cash in picks, points and seat picks; scratch rate, forced zeros and Action dice kept per `scratch_rule`; Scrapper buy rate and holder win; per-joker gift Δ, buy rate, holder win; Long Arms and consumable buys (jokers_only); A28 row counts per config and the 004 matrix cell; runtime per block; one line per assumption id.

## Questions
| Q | answer | effect on 0.3.0 / plan |
|---|---|---|
| Q1 shop | a: cards | shared/bump/purchase out of the rules; shared = reference sweep |
| Q2 jokers_only | b: promote if J ≥ S | variant in 0.3.0; A28 decision rule; 004 matrix |
| Q3 scratch | a: ≤2 Action dice → superseded by Q9 | kept as sweep `plus2` |
| Q4 Turn order | a: merge into Cash in | `seat_space=merged`; only `separate` swept (A36) |
| Q5 third space | d: none | Keep cut, Scout not added and not swept (saves an engine primitive and bot logic; user rejected it) |
| Q6 variant dice | a: keep 4, cut if A34 holds | A34 |
| Q7 Pull | b: first of flat14 / flat16 / escalate passing A4 + A35 | draft and runs use flat14; flat12 reference; `pull_uses_slot` dropped |
| Q8 pool loop | a: cut in 004 if A34 passes | 004 matrix |
| Q9 scratch | **a (user): A `joker` + Scrapper; forced zero → all dice to Staging**; alternatives · B `plus1` · `plus2` (Q3 a) | 0.3.0 drafts A + Scrapper; all swept; A38 gives the sim's recommendation |

## Decisions
- 2026-12-05 user: iterate from 002. The plan is drafted now and finalized in another session; Q1–Q6 open.
- 2026-12-05 designer (propose): full plan drafted. 0.3.0 in README and spec uses the recommended options. Alternatives are sweeps. Designer additions: Long Run → common 5, `face_chip_gain` sweep, `seat_space=rotate`, `pull_uses_slot`, A35–A37, Q7, Q8.
- 2026-12-05 user (revise at gate): explore scratch as a joker ability. Variant A: by default players can't scratch; a joker grants it. Variant B: by default scratch keeps +1 Action die; a joker raises it to +2. Other scratch variants may become joker options.
- 2026-12-05 user: Q1 (a) cards default; delete shared/bump/purchase (shared = 003 sweep only) · Q2 (b) promote jokers_only to main board if A28 shows J ≥ S · Q3 (a) scratch keeps ≤2 Action dice · Q4 (a) merge Turn order into Cash in · Q5 (d) **no third space** (Keep cut, no Scout) · Q6 (a) keep 4 pre-made types; cut if A34 holds · Q7 (b) first cost passing A4 + A35 in order flat14 / flat16 / escalate · Q8 (a) if A34 passes, cut pool loop/supply/Add-Remove die in 004.
- 2026-12-05 user: Q9 (a) scratch = joker ability (variant A, Scrapper uncommon 9); forced zero (no box can score) → all rolled dice to Staging.
- 2026-12-06 user: plan approved (gate 1).
- 2026-12-05 designer (propose, final): plan, README and spec 0.3.0 updated to the answers. Scout, A33, Scout bot logic dropped; `pull_uses_slot` and `seat_space` chip/rotate dropped (unchosen options); flat14 = draft default; budget 352k → 323k games.
- 2026-12-05 designer (propose, scratch revision): variant A drafted (no voluntary scratch; forced zero keeps no dice; new Scrapper joker, uncommon 9, keep all). B, plus2, all swept; `scrapper_keep` 3 swept; C12–C16, M3, A11, A15, A37, A38 updated; budget 323k → 340k games.

## Results
Full report: `sim/reports/003.md` (rules 0.3.0, seed 1, 145 configs / 340,000 games, 17.3 min on 8 workers; budget rule did not scale stage 1). Raw output `sim/out/003/` (ignored). Mechanical comparison against §Model "Pass if"; no interpretation.

| id | measured (2p / 4p unless noted) | pass |
|---|---|---|
| A1 / A1b | drafter vs greedy+ 68.1%; board contribution 40.2% / 37.1% | meets / meets |
| A2 | Action die 66.7% / 66.0%; box != max-points box (2p) 11.6% | meets / misses |
| A3 | pick rates all 5-40% (Cash in 29% / 32%). Ablation 2p spaces: card +11.6, Upgrade Pull +22.6, Cash in +3.1, Face chip +2.2, Add die -1.0, Remove die +1.3pp. jokers_only: card +17.9, Cash in +3.3, Face chip +9.4pp | picks meets; spaces ablation misses (Add, Remove); jokers_only meets |
| A4 / A35 | flat14: Pull pick 9.0% / 8.2%, rush 49.9% / 25.0%; first acquisition = Pull 20.1% / 19.3%; at max r13 19.7% / 18.2%. flat16, escalate, flat12 (ref) also inside every band (report table) | all meet; default by the plan rule = **flat14** |
| A5 / A6 / A7 / A8 | 100% / 100%; seats 50/50 and 25.1/25.6/24.3/24.9%; P(leader r7) 58.4% / 37.1% vs action_off 71.5% / 53.0%; bumped 15.1% (4p) | meets |
| A9b | J: consumables / card buys 38.1% / 41.0%, Pull r13 5.29 / 5.34. J0: 13.8% / 20.9%, 5.35 / 5.48 | misses (Pull r13) |
| A10 | dice p95 14; stock-outs d6hi 9.6, d6mid 4.6, d6even 3.6, d6odd 10.2%; chips p95 8 (4p) | misses (d6odd) |
| A11 | scratcher_gift vs builder: keep all +70.6, keep 3 +24.0; plus1 / plus2 scratcher win 2.5% / 17.7% (2p), 4.8% (plus2 4p) | keep 3 meets (all misses); plus1, plus2 meet |
| A12 | legal boxes p50 3; kickers 0-4; jokers changing a decision p50 0; turns per player-round 1.40 / 1.44, p90 2; 4p turns per round 4.0; re-joins 0.41 | meets |
| A13 | arch_small 58.5% / 35.3% | meets / misses |
| A14 | merged 2p -0.5 / +0.5, 4p -0.2 / -0.3pp; separate 2p -2.0 / +2.0, 4p +1.4 / -0.1pp | meets |
| A36 | merged Cash in ablation +3.1pp, no space <= -2pp; separate bar_turn_order -1.8pp (002: -3.8pp) | meets / trap not shown |
| A15 | gift delta (builder): common mean +11.2, uncommon +16.9. Outside band: second_wind +10.1, wild_ones +1.3, deep_pockets +30.3, odd_job +20.3, low_ball +5.0, twin_triples +4.4, scrapper +0.8. gift_pull +73.0 (v_pull 5.61). Scrapper keep 3 +1.2 (builder), +24.0 (scratcher_gift); `scrapper_keep` by the mechanical rule = 3 | misses |
| A16 | outside 10-85% / 5%: wild_ones (0.2%, 0.2%), deep_pockets (89%, 52%), scrapper (0%, 0%) | misses |
| A17 | max end-holder edge huge_straight +8.9pp | meets |
| A18 / A19 | entropy 0.981 / 0.985, shares 17-30%, none 7% / 8%; win by intent archetype 44-57% (2p), 24-28% (4p) | meets |
| A20 | kinds / straights / upper vs drafter 50.7 / 49.0 / 66.7% (2p), 27.7 / 22.2 / 44.5% (4p) | misses |
| A21 / A22 / A23 | distinct 2.82, all-same 0.1% (4p), 14.5% vs chance 22.9% (2p); cosine 0.794 / 0.812 vs jokers=off 0.882 / 0.877; combo 71.6% / 50.5%, edge +5.8 / +6.1pp | meets |
| A24 | card pick 17.6% / 14.8%; jokers per player-game 3.05 / 2.56; P(win given most jokers r7) 55.5% / 29.0% | 2p meets; 4p misses (pick, jokers) |
| A26 | snipe 4.3% / 14.4%, first-buyer edge +1.8 / +1.8pp | misses |
| A27 (shared, ref) | buyers with nothing 1.7%, rows short 0% | misses (<2%) |
| A28 | rows passed (of 35): S 28, S-shared 27, J 27, S0 22, S2 27, J0 27. J vs S: J 27 < S 28; required rows missed none; A9b misses -> J < S. J0 vs S0: 27 vs 22, A9b misses -> J0 < S0 | J < S |
| A29-A32 | stacks 1.40 / 1.44, >=2 stacks 31.9 / 31.7%; dice per stack 1.59 / 1.65, single 66.0 / 63.2%; filler 0.6 / 1.6%; targets >=2: 69.8% / 79.9% (S0: 24.3% / 67.2%) | A32 2p misses, rest meet |
| A34 | S0 vs S: entropy +0.007 / +0.001, cosine +0.005 / +0.003, distinct +0.01 / 0.00, all-same -0.8 / -0.1pp, but arch_small 64.1% / 43.3% outside A13 -> misses. S2 vs S meets. J0 vs J: all deltas inside, arch_small 4p 37.0% -> misses | misses on the S board |
| A37 | score delta vs plus2: joker -0.2 / -0.6, plus1 -0.2 / -1.3; A2 66-69%; forced zeros per player-game 0.26 / 0.30 (joker) | meets |
| A38 | joker misses (Scrapper A15, A16), plus1 misses, plus2 meets; first passing in order = plus2 | mechanical |
| A25 | 17.3 min on 8 workers | meets |

004 matrix cell (A28 x A34): **spaces board, 4 variant types**.
Notes for the designer (facts): bots rarely use Scrapper voluntarily (0.17 voluntary scratches per game, gift_scrapper Δ +0.8), so its calibrated V sits at the floor (2.0) and drafters never buy it; the same holds for Wild Ones (+1.3). `scratcher_gift` is the only probe that exploits it. Stage-0 to stage-1 mirror scores moved by <= 1.0 point.

## Build notes
- Engine 0.3.0: `engine/engine/game.py` rewritten for the 0.3.0 options (deleted: purchase / bump shop, Keep, `extra_spaces`, `space_slots`, `turn_order_effect`, `jokers_only_row`, `purchase_pay`, `shop_refill`, `jokers_max`, `start_joker`, `price_scale`, rare tier). New: merged Cash in (points, then seat picks), `pull_discount`, `pull_max` (Deep Pockets), `add_per_action_dice`, `scratch_rules` + Scrapper, Long Arms consumable with `cost: pull`, escalate pricing (`Player.upgrades`), `face_chip_gain`, `dice_set`. `new_game(..., draft=False)` skips the start draft; `gifts={seat: joker | "pull"}`.
- Scratch action is `("scratch", box, keep_idxs)`; the web server must send the keep tuple (empty tuple for a forced zero).
- Bots: `engine/engine/bots/scripted.py` (Pull value v_pull x rounds left; drafter archetype lock; `scratcher_gift`, `gift_pull`, `GIFTS` map). Sim: `sim/sim/{plan,runner,report,__main__}.py` (`--plan 003`; stage-1 budget rule; `--report-only`).
- Tests: `engine/tests/test_rules.py` rewritten (200 tests incl. every bot on both boards); `make py-check` passes.
- Implementation rulings listed in `sim/reports/003.md`.

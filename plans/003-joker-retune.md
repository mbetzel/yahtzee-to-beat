# 003 — Dieabolical: joker retune, Pull, board cleanup
Status: iterated | Rules: 0.2.0 → 0.3.0 | Date: 2026-12-05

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
- 2026-12-06 designer (review): iterate recommended; A38 mechanical plus2 overridden pending Q1; rulings ratified except Deep Pockets discard.
- 2026-12-05 designer (propose, scratch revision): variant A drafted (no voluntary scratch; forced zero keeps no dice; new Scrapper joker, uncommon 9, keep all). B, plus2, all swept; `scrapper_keep` 3 swept; C12–C16, M3, A11, A15, A37, A38 updated; budget 323k → 340k games.
- 2026-12-06 user (gate 3): **iterate → 004**. Q1 (a) `joker` + Scrapper keeps ≤3 · Q2 (a) rework Wild Ones (wild 1s score as the face they copy; cut in 005 if Δ < +5) · Q3 (a) keep four variant dice, re-decide in 004 with recalibrated drafter.

## Results
Source: `sim/reports/003.md` (rules 0.3.0, seed 1, 145 configs / 340k games, 17.3 min on 8 workers, stage 1 not scaled). The sim's line-by-line comparison is in the report. The verdicts below are the designer's. ‡ = the miss traces to the bots' scoring weights (see S1), not only to the rules.

**Per assumption** (2p / 4p)
| id | verdict | numbers | note |
|---|---|---|---|
| A1 / A1b | PASS | drafter–greedy+ 68.1%; board +40.2 / +37.1% | |
| A2 | FAIL ‡ | Action die 66.7 / 66.0% ✓; box ≠ max 11.6% (≥15; 002 15.5%) | The base no longer has voluntary scratch, and the bots value a pip at 0.4 pt (capped at 16) |
| A3 | PASS picks / FAIL ablation | picks 7–32%. Ablation 2p (4p): card +11.6 (+8.8), Pull **+22.6** (+17.5), Cash in +3.1 (+4.8), chip +2.2 (+0.9), **Add die −1.0 (−2.8)**, Remove +1.3 (−1.1) | Pull is essential but rationed (A4 / A35 pass), accepted. **Add die is a trap at 4p and the most-picked exclusive space (29–32%)**: the bots overvalue it, and pool growth is worth ≈0 (002 +0.4pp). Feeds A34 |
| A4 / A35 | PASS | flat14: pick 9.0 / 8.2%, rush 49.9 / 25.0%, first = Pull 20 / 19%, at max r13 20 / 18%. flat16 and escalate also pass | **Default flat14 (plan rule). Ratified.** Pull is no longer anyone's opener |
| A5 / A6 / A7 / A8 | PASS | 100 / 100%; seats 50/50, 24.3–25.6%; leader r7 58.4 / 37.1% vs off 71.5 / 53.0%; bumped 15.1% | The board damps snowballing (−13 / −16pp) |
| A9b | FAIL | J Pull r13 5.29 / 5.34 (≥5.8); consumables 38 / 41% ✓ | Pull starvation as C10 predicted, so J stays a variant |
| A10 | FAIL (narrow) | dice p95 14 ✓, chips p95 8 ✓; stock-out d6odd 10.2%, d6hi 9.6% (≤10) | If the variant dice stay: supply d6odd / d6hi 6 → 7 |
| A11 | PASS at keep 3 | scratcher_gift: keep all **+70.6** (87.9% win), keep 3 **+24.0** (64.0%); plus1 / plus2 scratcher 2.5 / 17.7 / 4.8% | Keep all is the 0.2.0 exploit; keep 3 is in band |
| A12 | PASS | legal boxes p50 3; kickers 0–4; jokers that change a decision p50 0; turns/pr 1.40 / 1.44, p90 2; 4p 4.0 turns/round; re-joins 0.41 | 002's A12 metric miss is fixed |
| A13 | PASS 2p / FAIL 4p ‡ | arch_small 58.5 / **35.3%** (≤33) | arch_small = builder with pip value ×1.6 (S1) |
| A14 / A36 | PASS | merged edges ≤0.5pp; Cash in ablation +3.1 / +4.8pp, no space ≤ −2pp except Add die at 4p | Merged Cash in fixes the Turn order trap. The `separate` reference no longer shows a trap (−1.8pp), which does not matter |
| A15 | FAIL (4 cards) | tier means common 11.2 < uncommon 16.9 ✓. Out of band: **Deep Pockets +30.3** (common ≤20), **Wild Ones +1.3**, Second Wind +10.1 (uncommon ≥12), Scrapper +0.8 (builder policy, see below). On the edge: Odd Job +20.3, Low Ball +5.0, Twin Triples +4.4 (each within CI or a combo piece). gift_pull +73.0 → v_pull 5.61 | 12 of 19 jokers in band. Retunes: Even Steven / Odd Job / Couples / Pocket Money / Straight Shooter / Long Run / Big Family all landed on their M2 values ±5 except Couples (+15 vs +26) |
| A16 | FAIL | Deep Pockets 89% bought when revealed (must-buy); Wild Ones 0.2%, Scrapper 0% (dead) | Scrapper 0% is a bot artefact (V = 2.0 floor) |
| A17 | PASS | max end-holder Huge Straight +8.9pp | Deep Pockets 002 +24pp → now within |
| A18 / A19 | PASS | entropy 0.981 / 0.985; shares 17–30%, none 7 / 8%; win by intent 44–57% / 24–28% | **Variety goal met** (002: 0.86, kinds 7%) |
| A20 | FAIL ‡ | kinds 50.7 / 27.7 ✓, straights 49.0 / 22.2 ✓, **upper 66.7 / 44.5%** | arch_upper = builder + 3 pts per upper box. Builder upper bonus 70.7% vs drafter 61.8%: the drafter underweights the bonus. Probably a bot weakness, but it could be a dominant line. Must be settled in 004 |
| A21 / A22 / A23 | PASS | 4p 2.82 distinct, all-same 0.1%; 2p same 14.5% vs chance 22.9%; cosine 0.794 / 0.812 vs 0.882 / 0.877; combo 72 / 51%, edge +5.8 / +6.1pp | **Asymmetry goal met** |
| A24 | PASS 2p / FAIL 4p (narrow) | card pick 17.6 / 14.8%; jokers/pg 3.05 / 2.56; P(win \| most r7) 55.5 / 29.0% | 4p hold limit 3 caps jokers; 4p row of 3 is thin. Sweep a 4p row of 4 |
| A26 | FAIL (narrow) | snipe 4.3 / 14.4% (≥5 / ≥15); first-buyer edge +1.8pp | Contest is real and the stakes are low. Accept unless 004's row sweep moves it |
| A27 | ref only | shared: empty-handed 1.7% | Reference only, closed |
| A28 | mechanical: J < S | S 28 / 35, J 27, S2 27, S0 22, J0 27; A9b fails | 004 base = spaces board (J stays the variant) |
| A29–A31 | PASS | stacks 1.40 / 1.44, ≥2 32%; dice/stack 1.6, single 63–66%; filler 0.6 / 1.6% | |
| A32 | FAIL 2p ‡ | ≥2 good targets 69.8 / 79.9% (002 63 / 71) | Better than 002. Measured with bot values that overprice Add die |
| A34 | FAIL (only on the A13 guard) | S0 vs S: entropy +0.007 / +0.001, cosine +0.005 / +0.003, distinct +0.01, all-same −0.8 / −0.1pp, **all ✓**; guard A13 arch_small 64.1 / 43.3% ✗. S2 vs S passes everything. S0 also loses A29 (27 / 25%), A32 (24 / 67%), A23 2p | **The dice add no diversity** (002 and 003 agree). What they carry is placement texture (the Add / Remove spaces), and part of that is the Add die trap. The A13 guard fails on S at 4p too, so it is not a clean test of the dice → Q3 |
| A37 | PASS | joker vs plus2 −0.2 / −0.6 pts; forced zeros 0.26 / 0.30 per player-game | Removing voluntary scratch costs nothing |
| A38 | mechanical plus2 → **designer: `joker`, keep 3** | see Scrapper verdict | Q1 |
| A25 | PASS | 17.3 min | |

**Scrapper / A38 verdict (sim note 1).** The A15/A16 miss comes from the bot policy, not from the card.
- The builder does consider a voluntary scratch by EV, but it prices kept dice at 0.4 pt/pip (capped at 16 pips, at most 6.4 pts) against a box's expected value. So it scratches 0.17×/game and gains +0.8.
- `scratcher_gift` holds the same card with a crude unconditional r1–4 policy. It gains +24.0 at keep 3 and +70.6 at keep all (3.4–4.0 scratches/game).
- The card's true Δ is therefore **≥ +24 at keep 3**, inside the uncommon band but near its top (28). A conditional policy (scratch only bad rolls) could push it over. **Keep all is an exploit (+70.6) and is rejected for good.**
- A16's 0% buy rate follows from calibrated V = 2.0 (the floor), so the drafter never prices it. The card is not dead.
- Wild Ones is different: the hold logic does use wilds (`common.py` plan_hold). It is weak because kinds are already easy with 5–7 dice (Yahtzee box hit 89%) and wild 1s score as 1 (002 ruling 4). **The card itself is dead (002 +6.4, 003 +1.3).** → Q2

**Rulings ratified / changed** (README wording lands in the 004 draft)
| ruling (report) | verdict |
|---|---|
| Long Arms cannot be taken at Pull max; min bid = your current Upgrade Pull bid | **ratify** (same as Upgrade Pull, and it avoids a buy that does nothing) |
| Escalate counts upgrades resolved earlier; same-round stacks priced before resolving | **ratify** as the sweep ruling. flat14 is the default, so it stays out of the README |
| Deep Pockets: Pull 8 persists if discarded, counts as 7 while gone | **change**: "If you lose Deep Pockets, lower your Pull to your Pull max." Nothing hidden to track; the sim's version restores Pull 8 for free if the card is rebought after a reshuffle |
| Scrapper on a forced zero keeps its dice | ratify (the card says "whenever you scratch") |
| Cash in seat picks in bid order, last seat auto, others fill in order | ratify (already in README) |
| Decline at the limit leaves the card; an untaken row still rotates its oldest card | ratify |
| Metric rulings (A12 legal boxes, archetype by intent, A3/A21/A22 baselines, calibration) | ratify |

**Surprises**
- **S1 The bots' scoring weights are the weak point now.** Three independent signals:
  - arch_small (pip value ×1.6) beats the drafter, 58.5 / 35.3%.
  - arch_upper (+3 per upper box) beats it, 66.7 / 44.5%.
  - scratcher beats the EV builder with the same Scrapper, +24 vs +1.
  
  A2's 11.6% fits the same picture: pips are underpriced, so scores almost always maximise points. In 002 the drafter lost to every fixed bot on joker valuation. That is fixed now: kinds and straights are fair. The remaining gap is in how the bots score.
- S2 Pull is solved by price, not by nerfing. gift_pull +73 (one level from setup), yet rush = 50 / 25% and only 20% open with Pull. Scarcity (1.06 buys per player-game) does the work.
- S3 Big Family (+10 Yahtzee) landed at +9.7 vs prior 11. Couples at 1 box landed at +15 (M2 +26): the 002 spot check overestimated it.
- S4 Add die: picked most, worth least. Two plans in a row now show pool growth is worth ≈0.
- S5 Scores barely move across `scratch_rule` (±1.3 pts), so the scratch rule is purely a texture choice once keep all is gone.

**What worked:** card shop, merged Cash in (Turn order trap gone, seats fair), flat14 Pull (no funnel), the joker retune (diversity 0.98, asymmetry, no snowball), no voluntary scratch in the base (A37), A12 downtime. **What didn't:** Deep Pockets is still must-buy; Wild Ones is dead; Scrapper can't be judged with the current bots; the upper / small fixed bots beat the main bot; the variant-dice question can't be settled while the A13 guard is bot-driven; jokers_only is Pull-starved.

**Recommendation: iterate → 004 (rules 0.4.0, minor).** Seeded changes:
| # | change | key | measure |
|---|---|---|---|
| 1 | **Bot calibration first (stage 0).** Drafter ladder: pip value ×{1, 1.3, 1.6, 2} × upper-box bias {0, 1.5, 3} × PIP_CAP {16, 24}, each vs the 003 drafter (2p ×2000). Adopt the best as the new core for all builder-family bots. Price Add die from its ablation, not from a prior. Then re-run everything on the new drafter | bots | new drafter vs old ≥55%; then A2, A13, A20, A32 |
| 2 | Scratch: `joker` + **Scrapper keeps ≤3** (Q1). README: "Whenever you scratch, up to 3 of your rolled dice become Action dice." Scrapper V calibrated from the better of the EV builder and `scratcher_gift`; sweep keep {2, 3} | `scrapper_keep` [3, 2]; drop `all` | A15 +12..+28 on the better policy; A16 |
| 3 | Deep Pockets → **uncommon 9, discount 3** (C3 mechanical retier; cost alone does not move the gift Δ) | `jokers.deep_pockets`; sweep discount {2, 3, 4} | A15 ≤ +28, A16 ≤85% |
| 4 | Second Wind → **common 5** (Δ +10.1 fits the common band) | `jokers.second_wind` | A15 |
| 5 | Wild Ones (Q2): wild 1s score as the face they copy; cut in 005 if still Δ < +5 | `jokers.wild_ones` | A15, A16 |
| 6 | Variant dice (Q3): keep four in 0.4.0 and re-run A34 (S vs S0 vs S2) on the new drafter. If kept: supply d6hi / d6odd 7 | `dice_set`, `components.supply` | A34, A10 |
| 7 | 4p shop row 4 sweep | `shop.row` by n | A24, A26 |
| 8 | J: Long Arms ×3 sweep (only path to promotion) | `jokers_only.consumables` | A9b |
| 9 | Deep Pockets discard ruling (above); Long Arms at max ruling in README | README | — |
| 10 | Close the decided sweeps: flat16 / escalate / flat12, shared shop, seat `separate`, scratch plus1 / plus2 / all, `face_chip_gain` 2. Budget goes to stage 0 + re-measure | `options` | A25 |
| — | Watch, unchanged: Odd Job +20.3 (CI covers 20), Low Ball +5.0, Twin Triples +4.4 (combo piece, holder win 61 / 34%) | | |

**Questions** (recommendation first)
- Q1 Scratch default (the A38 mechanical rule says plus2): **a `joker` + Scrapper keep ≤3** (the user's Q9 choice; card in band by `scratcher_gift`, miss is a bot artefact) · b `plus2`, Scrapper cut (mechanical; base rule used 0.12×/game) · c `joker`, no Scrapper (18 jokers, shortest rules)
- Q2 Wild Ones (dead two plans running): **a rework, "wild 1s score as the face they copy" (sweep; cut in 005 if Δ < +5)** · b cut now (18 jokers; kinds keeps Kinfolk, Big Family, Twin Triples) · c leave as is
- Q3 Variant dice (A34 failed only on its A13 guard; the diversity deltas are all ≈0): **a keep four in 0.4.0, re-decide in 004 with the recalibrated drafter** · b cut now (plain d6, no pool loop / supply / Add-Remove; accept the thinner board: A29 27%, A32 2p 24%) · c two types now (S2 passes A34; halves variant dice, keeps the pool-loop rules)

## Build notes
- Engine 0.3.0: `engine/engine/game.py` rewritten for the 0.3.0 options (deleted: purchase / bump shop, Keep, `extra_spaces`, `space_slots`, `turn_order_effect`, `jokers_only_row`, `purchase_pay`, `shop_refill`, `jokers_max`, `start_joker`, `price_scale`, rare tier). New: merged Cash in (points, then seat picks), `pull_discount`, `pull_max` (Deep Pockets), `add_per_action_dice`, `scratch_rules` + Scrapper, Long Arms consumable with `cost: pull`, escalate pricing (`Player.upgrades`), `face_chip_gain`, `dice_set`. `new_game(..., draft=False)` skips the start draft; `gifts={seat: joker | "pull"}`.
- Scratch action is `("scratch", box, keep_idxs)`; the web server must send the keep tuple (empty tuple for a forced zero).
- Bots: `engine/engine/bots/scripted.py` (Pull value v_pull x rounds left; drafter archetype lock; `scratcher_gift`, `gift_pull`, `GIFTS` map). Sim: `sim/sim/{plan,runner,report,__main__}.py` (`--plan 003`; stage-1 budget rule; `--report-only`).
- Tests: `engine/tests/test_rules.py` rewritten (200 tests incl. every bot on both boards); `make py-check` passes.
- Implementation rulings listed in `sim/reports/003.md`.

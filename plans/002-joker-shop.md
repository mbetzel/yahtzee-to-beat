# 002 — Dieabolical: joker shop + 001 fixes
Status: iterated | Rules: 0.1.0 → 0.2.0 | Date: 2026-12-04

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

**Designer resolution → drafted as 0.2.0** (README + `spec/game.yaml`)
| topic | 0.2.0 draft | key | sweep |
|---|---|---|---|
| placement | **multi-space, all modes** (user 2026-12-04): laps in turn order; a turn = place 1+ dice from hand on one space, buy (purchase mode, max 1/round) or pass. Any number of different spaces, **one stack per space** (no adding to or doubling your own stack; one copy of a multi-slot space). Bumped dice return to the owner's hand and the owner re-joins (even after passing). Pass = out unless bumped. Ends when all passed or empty-handed | `placement` | — |
| space supply | base 6 are enough at 2p, not at 4p (M7). Drafted: Add die and Face chip get 2 slots at 3–4p; extras Keep, Cash in (user-approved; Forge rejected). Was: **provisional extras** Keep, Forge, Cash in (QUESTION) | `spaces.*.slots`, `spaces.*.set` | `space_slots` scaled / single; `extra_spaces` all / none |
| board | **variant `jokers_only`** (user): board = shop row + Turn order + Face chip (user: these two always exist apart from jokers). Each row card is its own bump space (`shop_mode=cards`); row = players + 2. Add die / Remove die become **consumables** (resolve at once, no slot); Upgrade Pull becomes **Long Arms** (+1 Pull joker, cost 12, takes a slot). Deck 18 + 6 consumables + Long Arms = 25 | `jokers_only` | `board` spaces / jokers_only; `jokers_only_row` n+1/2/3 |
| shop space | replaces `upgrade_combo`; **shared, never bumps** (user Q3): one stack per player; buyers resolve highest bid first, ties keep turn order | `spaces.shop`, `shop.buy_order` | `shop_mode` shared / bump / purchase / cards |
| purchase mode | user alternative (`shop_mode` = purchase): no shop space. Buying is one turn in the rotation (max 1/round): spend chosen dice from hand, pips ≥ cost; the rest stay in hand. Row refilled after each buy; spent dice → Staging at Return | `shop.purchase` | `purchase_pay` subset / all; `price_scale` 1 / 1.5 / 2 |
| cards mode | each shop-row card is a bump space (bid ≥ cost); after placement each card goes to its holder. Default in `jokers_only`; also swept on the spaces board | `options.shop_mode` | — |
| row | 3 face-up, public all round. **Not refilled between buyers**: later buyers may find nothing affordable and get nothing. Refill after the shop step. No buy this round → discard oldest, reveal 1 (conveyor) | `shop.row`, `shop.refill`, `shop.refresh` | `shop_refill` end_of_step / each_buy |
| min bid | to place: bid ≥ cheapest price in the row at placement time. Resolution may still leave you nothing | `spaces.shop.min_bid` | — |
| cost | **per joker, printed on the card** (`jokers.*.cost`); starts at tier price common 5 / uncommon 9 / rare 13 (≈ 1 / 2 / 3 dice in one stack), tuned per joker from A15 gift Δ. Split bids leave these unchanged: prices were already per stack | `jokers.*.cost` | `price_scale` 1 / 0 / 1.5 / 2 |
| contested | contest = pick order and row exhaustion, not access. A higher bid gets first pick and reaches higher tiers | `shop.buy_order` | — |
| hold limit | 4 (1–3p), **3 at 4p** so ≥6 of 18 jokers stay in circulation; discard one to buy at the limit; discarded joker boxes lost if unfilled | `shop.jokers_max` | default / 3 / 5 (2p) |
| start | draft: deal 2 non-rare, keep 1 (asymmetry from round 1) | `shop.start` | `start_joker` draft/none |
| deck | 18 unique jokers: 8 common, 8 uncommon, 2 rare; tags small 4 / kinds 4 / straights 4 / upper 3 / flex 3 | `jokers` | — |
| levels / extra boxes | **gone as static upgrades.** Survive only inside specific jokers (Couples = 2 Pair boxes, Long Run = 2nd Large Straight). No extra Chance ever. Two Pair dropped. | `categories` | — |
| joker boxes | new categories exist only while you hold the joker; still 13 rounds, so each one displaces a box | `categories.*.boxes: joker` | — |
| scoring order | base (incl. category ×) → × jokers → + jokers; + only if base > 0 (no scratch farming) | `jokers` comment | — |
| Topsy on variants | faces listed so `faces[i]` is opposite `faces[5−i]`; sticker layout must follow | `dice` | — |
| baselines | `jokers: off` (no shop), `action_phase: off` | `options` | — |

## Critique (designer)
| # | Issue | Type | Handling |
|---|---|---|---|
| C1 | Unique jokers + random row give asymmetry by construction; risk is row luck deciding games | asymmetry / luck | starting draft, public row, conveyor refresh; A6, A17, A24 |
| C2 | Shop throughput: with multi-placement a joker is one stack among several, so expect more buys than single-space (M5, M7). Players reach the hold limit by mid-game, after which buys are swaps. At 4p, limit 4 would leave 2 of 18 jokers in circulation, so the 4p limit is 3 (jokers_only: consumables don't use slots) | throughput / deck | A24, A27; sweep `jokers_max`, `shop_refill` |
| C3 | Low-commit players bid highest. They now get **first pick**, not the only buy, which is much less runaway-prone than bump. The new risk is the shop becoming the default move for everyone and joker power inflating scores | runaway → shop dominance | A3 shop pick ≤40%, A1b, A24, A7 |
| C3b | **Is first pick enough contest?** In 2p with ≤2 buyers and a 3-card row, both buyers always get something; only the best card is fought over. In 4p, row exhaustion adds real stakes | low interaction (2p) | A26 snipe rate, A27 exhaustion; `shop_mode=bump` comparison |
| C3c | **Purchase mode** = a joker as one stack-like turn, paid from hand. Under multi-placement it is close to shared/cards, but priority is turn order, not bid. Cost is the only brake: expect the most buys and score inflation. Low-commit players buy a rare and still place (helps A13, runaway risk) | inflation / runaway | A1b, A13 upper bound, A24, A26; `price_scale` 1.5 / 2; `purchase_pay=all` |
| C4 | Power outliers: Wild Ones + d6odd (Yahtzee 5% → 90%/try, M2); Small Fry pushes upper bonus | degenerate combo | Small Fry cut to ×2 in draft; A15 band, A17 must-buy cap |
| C5 | 6-dice boxes (Big Family, Twin Triples, Huge Straight) are dead at Pull 5 → value depends on Pull / Deep Pockets | dead cards / combo hook | bot feasibility factor; A16 buy rate |
| C6 | Joker boxes = new "extra boxes". The 001 Chance dump came from extra boxes on an easy category; joker boxes are hard patterns or weak sums | degenerate | A15, per-box score report |
| C7 | Hate-drafting: an earlier buyer (higher bid under shared, earlier seat under purchase) can take the card a later buyer wants. Cheap, because you still buy something useful, and it only shifts pick order. It hurts the denied player, not a third party, so kingmaking stays low | kingmaking | allowed; report denial buys (bought, then discarded unscored) and snipes (A26) |
| C8 | AP: read row of 3 + own ≤4 jokers; scoring adds × and + steps | AP | fixed order rule; A12 adds jokers consulted per decision |
| C9 | Downtime: shop choice inside the sequential Action phase | downtime | row is public during the simultaneous Roll phase, so players plan ahead; see C14 |
| C10 | Components: +18 cards (+7 jokers_only), 3–6 row slots, 4 joker rows on the pad. **Variant d6 risk:** they were drafted as blank d6 + stickers; the user dislikes stickering. Pre-made variant dice are a manufacturing cost question, not an in-play rule | cost | OK for this sim; see For 003 |
| C11 | Scratch + Pocket Money / Odd / Even farming | exploit | + effects need base > 0; A11 |
| C12 | **Multi-placement splits bids.** Single dice become bids, so one 6 holds a space against any single die, and bumps get cheap (a 6 beats a 5). Pull at 12 (≈3 dice in one stack) now also costs the other spaces those dice could take, so expect fewer Pull buys | balance | `pull_cost` flat12 / 10 / 8 sweep; A4 |
| C13 | **Space count vs players** (user's catch). ~1.5–2 stacks per player-round → 2p ≈ 3–4, 4p ≈ 6–8 placements per round vs 3 useful exclusive base spaces (Pull rarely affordable). 4p overflow lands on filler (M7) | filler / dull turns | slots at 3–4p + extras (QUESTION); A31, A32 |
| C14 | **Downtime/AP.** Turns per round rise from n to ~2n–3n plus bump re-joins. Each turn is small (pick dice + space). Hand size ≤4 dice and ≤10 spaces bounds options; bump re-joins can extend a round | downtime | A12 revised: turns/player-round ≤3 (p90 ≤5), 4p ≤12 per round |
| C15 | **Turn order matters more, both ways.** Acting first claims the best exclusive spaces. Acting last sees every bid and can bump with the last word. "Act first" may not be the better seat | seat / turn-order value | report first- and last-seat edges; `turn_order_effect` first / choose (QUESTION) |
| C16 | **Jokers-only board.** All upgrades (dice, Pull, scoring) come through one random, contested row. Pros: fewest spaces; every bid target is a different card, so spaces are interesting by construction; row scales with players (n + 2), which solves C13; more variety and asymmetry. Cons: pool-building and Pull depend on row luck (6 consumables + 2 Pull jokers in 25 cards); Pull jokers compete with build jokers for slots; the player with the most pips can sweep several cards per round (runaway) | trade-off | A28 scorecard incl. A9b, A24; `jokers_only_row` sweep |

## Model
**M1 — new boxes, hit odds per targeted attempt** (d6, 3 rolls, simple holds, MC 100k; `uv run`)
| dice | Yahtzee | 6oak | 7oak | Twin Triples | Huge Straight | Low Ball (5 dice ≤10) |
|---|---|---|---|---|---|---|
| 5 | .047 | — | — | — | — | .41 |
| 6 | .158 | .021 | — | .162 | .197 | .70 |
| 7 | .316 | .081 | .009 | .423 | .437 | .86 |
Scores set so a ~20–40% box over ~3 tries is worth 45–50 and lotteries pay 60/100.

**M2 — combos (the hunt)**
| combo | effect (per try) |
|---|---|
| Wild Ones + 5 d6odd / 3 d6odd + 2 d6 | Yahtzee .047 → .90 / .52 |
| Wild Ones + Big Family + Deep Pockets (7 d6) | 6oak .08 → .55; 7oak .009 → .17 |
| Big Family + 6 d6even | 6oak .021 → .22 |
| Second Wind (4 rolls, 5 d6) | Yahtzee .047 → .10; LS .25 → .36; 4oak .29 → .45 |
| Small Fry + Ladder | E[upper] 44 → 57 (5 dice) vs threshold 50 → bonus 50 near-certain |
| Couples / Pocket Money / Odd Job / Low Ball | commit 2 → 3–5 Action dice → +3–5/box and first pick at the shop |
| Deep Pockets / Pull + any 6-dice box | turns a dead box live (M1 row 5 → 6) |
| Straight Shooter + Long Run + Huge Straight + Topsy | 3 straight boxes at +10, Topsy rescues one die |

**M3 — joker value priors** (Δ pts/game, held from round 1, builder; calibrated by gift probes, A15)
| joker | prior | basis |
|---|---|---|
| Second Wind | +30 | M2 odds lift across all patterns |
| Wild Ones | +25 (+60 with d6odd) | Yahtzee / 4oak / FH lift |
| Topsy | +10 | 1 die fix per turn |
| Tinker | +20 | 13 chips × ~1.5 pts |
| Deep Pockets | +20 | 001 Pull +1 ≈ neutral-to-+; unlocks 6-dice boxes |
| Small Fry | +20 | upper +12.6, bonus likelier |
| Ladder | +20 | bonus 50 at ~50% plain, ~100% with Small Fry |
| Even Steven / Odd Job | +15 each | 3 upper boxes always qualify, plus some kinds |
| Pocket Money | +25 | ~2.5 Action dice × ~10 scored rounds |
| Couples | +30 | 2 × (E[2×pair] 20 − displaced ~5) |
| Low Ball | +15 | 30 × ~.7 over tries − displaced ~5 |
| Kinfolk | +20 | ~11 pattern dice × 2 |
| Big Family | +5 (Pull 5) / +20 (Pull 7) | M1 |
| Twin Triples | +5 / +20 | M1 |
| Straight Shooter | +18 | ~1.8 straights × 10 |
| Huge Straight | +5 / +20 | M1 |
| Long Run | +20 | 40 × ~.6 − displaced |
Target bands: common +5..+20, uncommon +15..+30, rare +25..+40.

**M5 — shop throughput (shared, end-of-step refill).** 001: the combo space took 39–49% of picks. Assume 35–45% of player-rounds with Action dice go to the shop: 2p ≈ 0.8 buyers/round → ~10 buys/game (~5 each + start), 4p ≈ 1.6/round (capped at 3) → ~20/game (~5 each + start, of which ~2 are swaps at limit 3). P(a 4p buyer gets nothing) ≈ P(≥4 buyers) + unaffordable leftovers ≈ 5–15%. Prices matter more now: they are the only gate. A common needs a 5+ bid, which is one die showing 5–6 (P ≈ .55 per best-of-3 die), so commons stay cheap. Rares at 13 need ~3 free dice.

**M6 — purchase mode (buy = one turn, pay with some dice).** 001 bids given ≥1 Action die: p10 2, p50 6, p90 16. The best Action die is ≥5 in roughly half of player-rounds, so a common costs **one die** and leaves the rest to bid (at 001 sizes, about −5 bid pips). Uncommon (9) ≈ 2 dice, rare (13) ≈ 3 dice. Cost is pips you would otherwise bid, not a lost placement, so buys are cheap. Expect ≈ 0.5–0.7 buys/player-round when a wanted card is showing → ~6–9 buys/player/game. With a hold limit of 3–4, most later buys are swaps, and score inflation exceeds shared (A1b). `price_scale` 1.5 (8 / 14 / 20: common ≈ 2 dice) and 2 (10 / 18 / 26) are the brakes. Pick the lowest scale that passes A1b and A24. `purchase_pay=all` (buying uses your whole Action phase) is the comparison that isolates the joker-on-top effect. Rotation: ≤2 turns per player plus bump re-turns.

**M7 — placement capacity** (001: bid mean 7.4 pips, ≈ 2 Action dice per player-round at Pull 5, ≈ 3 at Pull 7; stacks ≈ 1.3–1.5 dice → ≈ 1.5–2 stacks per player-round).
| board | placements/round 2p / 4p | useful exclusive targets 2p / 4p | shared (overflow) | verdict |
|---|---|---|---|---|
| spaces, base 6 | 3–4 / 6–8 | 3 / 3 (+Pull, rarely affordable) | turn order, shop | 2p OK; **4p short**, ~40% filler |
| + 2 slots (add, chip) at 3–4p | 3–4 / 6–8 | 3 / 5 | same | 4p borderline |
| + Keep | 3–4 / 6–8 | 4 / 6 | + Cash in | 4p borderline-OK (0.75–1 × placements); 2p loose; Cash in absorbs overflow |
| jokers_only | 3–4 / 6–8 | 4 cards + chip / 6 cards + 2 chip slots | turn order | count OK at both; cards need bid ≥ cost, so 1–2 pip dice go to chip / turn order |
Rule of thumb: useful exclusive targets ≥ 0.8 × placements per round keeps contest without filler.

**M8 — jokers_only economy.** Row n + 2 with per-card bump. 2p: 4 cards for ~3.5 stacks, so ~1.5 buys/player-round when affordable. Expect ~10+ cards per player per game, most of them consumables or swaps. Gain-die cards (4) appear ~1.5× each per game; Pull needs Long Arms or Deep Pockets (2 cards). Pull growth is slower than the spaces board, which starves 6-dice boxes (C5). Watch A9b and the 6-dice joker buy rate.

**M4 — score scale.** 001 builder 337.6 included ~99 from extra Chance boxes. Expect 002 builder mirror ≈ 250–300 before jokers, +50–110 from 3–4 held jokers (more jokers than under bump; A1b watches inflation).

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A1 | Action phase matters but doesn't swamp scoring | 2p drafter vs greedy+ win | 55–75% |
| A1b | Board contribution moderate | drafter mirror score (on − off)/off, `action_phase` | 30–50% |
| A2 | Score-vs-act is live | % player-rounds with ≥1 Action die; % rounds box ≠ max-points box (2p mirror) | 55–95%; ≥15% |
| A3 | No dominant/dead space | pick rate per space (incl. slots, extras) per board, 2p and 4p mirror; ablation: drafter barred from X vs drafter, 2p | each 5–40%; barring each costs 3–20pp |
| A4 | Pull priced right under split bids | spaces board, `pull_cost` flat12 / 10 / 8: pull pick rate; `rush_pull` vs drafter 2p | default = highest cost with pick 5–20% and rush 45–55% |
| A5 | Skill > luck, bots sane | drafter vs random; greedy vs random (2p) | ≥95% both |
| A6 | Seat fairness | drafter mirror win by initial seat | 2p 45–55%; 4p 20–30% each |
| A7 | No snowball beyond baseline | P(leader after r7 wins), mirror vs `action_phase=off` | ≤ baseline +10pp (2p, 4p) |
| A8 | Contest matters | 4p: % placements bumped (non-shop spaces) | ≥10% |
| A9 | Pool-building viable | add+remove share of picks; die_X (always adds X) vs drafter 2p, X ∈ 4 variants | ≥15%; each 40–60% |
| A9b | Pool-building alive in jokers_only | consumable buys / all buys; Pull at r13 mean | ≥15%; ≥5.8 |
| A10 | Component load OK | 4p: dice/player p95; stock-outs per variant (% of add_die resolutions); chips in play p95 | ≤15; ≤10%; ≤12 |
| A11 | Scratch not an exploit | `scratcher` vs drafter 2p | ≤50% |
| A12 | AP/downtime bounded | median (box, kicker count) options per scoring decision; kicker count range; median jokers that change a scoring decision; Action turns per player-round mean / p90; 4p Action turns per round mean; bump re-joins per round 4p | ≤12; 0–4; ≤2; ≤3 / ≤5; ≤12; ≤2 |
| A13 | **Weak hands viable** | `arch_small` vs drafter, 2p and 4p (1 vs 3) | 2p 40–60%; 4p 17–33% |
| A14 | Turn order is a real choice | 4p turn_order pick rate; acting-first edge and acting-last edge (per `turn_order_effect`) | 8–35%; both ≤10pp |
| A15 | Joker power in band | gift probe: builder given joker j at setup vs builder, 2p, Δ mean score and win | each Δ +3..+40 and win ≤65%; tier mean Δ common < uncommon < rare |
| A16 | No dead jokers | drafter mirror 4p: P(bought \| revealed) per joker; % games each joker is bought | each 10–85%; each ≥5% |
| A17 | No must-buy joker | drafter mirror 4p: win rate of end-holders of j minus fair (25%) | max ≤ +12pp |
| A18 | **Strategy diversity** | drafter mirror 4p: build archetype per player-game = tag with most joker-sourced points (flex excluded; tie → most jokers of tag; "none" if 0) over {small, kinds, straights, upper} | normalised entropy ≥0.85; each share 10–40%; "none" ≤10% |
| A19 | **No dominant strategy** | drafter mirror win rate by build archetype | 4p each 17–33%; 2p each 40–60% |
| A20 | Fixed archetypes viable | `arch_kinds`, `arch_straights`, `arch_upper` vs drafter, 2p and 4p (1 vs 3) | 2p 40–60%; 4p 17–33% |
| A21 | **Asymmetry: different builds at one table** | drafter mirror 4p: mean distinct build archetypes per game; % games where all 4 share one | ≥2.5; ≤2% |
| A22 | **Asymmetry: different point sources** | mean pairwise cosine similarity of per-player points-by-source vectors (each box category, joker add-ons, bonus) within a game, drafter mirror 4p, vs `jokers=off` | ≤ baseline − 0.05 |
| A23 | **Combo hunting pays, but isn't mandatory** | drafter mirror 4p: % player-games ending with ≥1 combo (list below); win edge of combo holders vs non-holders | ≥40%; +3..+15pp |
| A24 | Shop busy, not mandatory; no joker runaway | shop pick rate (2p, 4p); jokers acquired per player-game incl. start and swaps; P(win \| most jokers by r7) | 15–40%; 3–8; 2p ≤65%, 4p ≤40% |
| A26 | First pick is a real contest (per `shop_mode`) | snipe = a card you valued most (and could afford) at your turn went to someone else: higher bid (shared), earlier seat (purchase), bump (cards/bump); win edge of the round's first buyer | 4p ≥15%, 2p ≥5%; edge ≤ +10pp |
| A27 | Row exhaustion bounded (shared only) | 4p: % shop buyers who get nothing (empty row or nothing affordable); % rounds the row can't fill (deck + discards short) | 2–15%; ≤2% |
| A28 | **Pick the board and shop mode on the user goals** | scorecard, 2p and 4p, drafter mirror + arch_×4 vs drafter, configs: spaces×{shared, bump, cards, purchase@1/1.5/2, purchase pay=all}, spaces×shared×`extra_spaces`=none, jokers_only×{cards, purchase}. Rows: variety A18, A19 · asymmetry A21, A22 · weak hands A13 · contest A8, A14, A26 · runaway/inflation A7, A24, A1b · AP A12 · spaces A29–A32 | ≥1 config passes A13, A18, A19, A21, A31. Default = config passing the most rows; ties → fewer rules: jokers_only×cards < spaces×cards < spaces×shared < spaces×purchase < spaces×bump |
| A29 | Multi-placement is used | stacks per player-round (mean); % player-rounds with ≥2 stacks | 1.3–2.5; ≥30% |
| A30 | Dice per bid sensible | mean dice per stack; % single-die stacks | 1.2–2.5; 30–75% |
| A31 | **Little filler** | filler = a stack whose placer-value is ≤25% of that player's top space value at the start of its Action phase, while that top space was held by another player | 2p ≤10%; 4p ≤20% |
| A32 | Enough interesting spaces | % placement turns with ≥2 targets worth ≥50% of the placer's top value (open, or bumpable with its hand) | ≥80% (2p and 4p) |
| A25 | Throughput | drafter mirror 4p games/s/core | ≥200 |

**Combos for A23 / bot synergy:** any 2 jokers with the same non-flex tag; plus wild_ones+{big_family, twin_triples}, deep_pockets+{big_family, twin_triples, huge_straight}, second_wind+{big_family, huge_straight}, small_fry+ladder, odd_job+low_ball, pocket_money+couples, tinker+{huge_straight, long_run}. Report die-joker synergies separately (wild_ones with ≥2 d6odd; big_family/kinfolk with ≥3 d6even or d6odd).

## Sim plan
Engine: implement 0.2.0 per README + `spec/game.yaml`; every `options` key is a config override; first value = default. Joker effects as the primitives in `jokers.*.effect`. Seats rotated; turn order random at start.

**Bots** (`engine/bots/`), fast heuristics, ≥200 g/s/core:
| bot | behaviour |
|---|---|
| *all bots* | **multi-placement core**: each turn, score each (space, smallest dice subset reaching min bid / bump +1 / a "safe" bid above the largest stack an opponent could still form) as V(space) × P(keep) − λ·pips, where λ = value of the best alternative use of those pips. Take the best; pass when no option beats λ. Shared spaces are safe and go late; contested exclusives go early. Card spaces (cards / jokers_only): V = joker V or consumable value |
| random | uniform random legal turn: random space, random non-empty dice subset meeting the minimum; pass with p = 0.2 |
| greedy | plain Yahtzee scoring (max immediate points, all kickers); shop: highest-tier affordable; spaces: shop > pull > add_die (d6hi) > chip > remove > turn_order |
| greedy+ | greedy scoring + builder action logic (A1) |
| builder | 001 builder updated: value = points + w(round)·V(bid); joker value V(j) = Δ_j (M3 priors, then calibrated by gift probes) × rounds_left/13 × feasibility (6-dice boxes × P(Pull ≥6 by mid-game)); discards lowest-V joker at limit if new V is higher; scoring considers joker boxes and effects |
| arch_small / arch_kinds / arch_straights / arch_upper | builder with own-tag jokers ×2 and a fixed tilt. small: commit ≤2 dice when possible, add d6odd. kinds: hold most-common value, add d6even/d6odd, Pull up. straights: keep plain d6, remove variants, Pull up. upper: target upper boxes, track bonus, add d6hi |
| **drafter** (main mirror bot) | Shared: shop value = V of its k-th best affordable card, k = 1 + higher shop bids already placed (+ expected later higher bids from bid history); 4p: 0 if k > cards left. Purchase: on its first turn, buy the best affordable card if V(card) > the loss in space value from the spent pips; pay with the lowest-pip subset that reaches the cost; then place the rest. Values turn_order higher when a wanted card is in the row. Builder that picks its archetype: start joker's tag, then argmax tag of held joker value; V(j) += 50% per held joker that forms a combo (list above) + own-tag ×1.5; die adds follow its tag; 4p denial: +0.3 × best opponent's V(j) if that opponent can afford it next round |
| rush_pull | drafter that buys Pull (space or Long Arms) whenever affordable until capped |
| scratcher | drafter that scratches its lowest-EV open box in rounds 1–4 |
| bar_&lt;space&gt; | drafter barred from that space (ablation), each space of the board under test |
| die_&lt;type&gt; ×4 | drafter that always adds that variant |
| gift_&lt;joker&gt; ×18 | builder given joker j at setup (no start draft for either seat) |

**Configs** (2000 games each unless noted; 2p and 4p probes are 1 probe vs 1 or 3 drafters):
| block | configs | n | games |
|---|---|---|---|
| calibrate | gift_×18 vs builder (pass 0 uses M3 priors; pass 1 re-runs core with calibrated V) | 2 | 2000 each |
| core | drafter mirror; builder mirror | 1, 2, 4 | 5000 |
| matchups | drafter–greedy+, drafter–random, greedy–random | 2 | 5000 |
| archetypes | arch_×4 vs drafter | 2, 4 | 2000 |
| probes | rush_pull × `pull_cost` {flat12, 10, 8}, scratcher, die_×4 | 2 | 2000 |
| ablation | bar_× each space, spaces board (default extras) and jokers_only | 2, 4 | 2000 |
| scorecard (A28) | 10 configs listed in A28 × (drafter mirror + arch_×4 vs drafter); report every A28 row + A29–A32 | 2, 4 | 2000 |
| space sweep | `space_slots` single, `extra_spaces` none, `turn_order_effect` choose, `jokers_only_row` n+1 / n+3, drafter mirror | 2, 4 | 2000 |
| start sweep | `start_joker` none, for spaces×shared and jokers_only×cards, drafter mirror | 2, 4 | 2000 |
| limit sweep | `jokers_max` {default, 3, 5 (2p only)}, drafter mirror | 2, 4 | 2000 |
| OAT | `price_scale`=0, `pull_cost`=none, `jokers`=off, `action_phase`=off, drafter mirror | 2, 4 | 2000 |
Total ≈ 400k games (the A28 scorecard is ~200k).

**Report metrics:** all 001 metrics that still apply (scores, seat, bids, placement, pool, flow, options per decision), plus: per-joker reveals / buys / buy rate / holder win rate / gift Δ; jokers per player by round; build-archetype distribution and win rate; distinct archetypes per table; pairwise cosine of points-by-source; combo incidence and win edge; per-category scored/game and mean pts incl. joker boxes; shop: buyers per step, snipes, empty-handed buyers, swaps at limit, row-short rounds; denial buys (bought then discarded unscored); stock-outs; placement: stacks per player-round, dice per stack, filler share, targets ≥50% value per turn, Action turns per player-round and per round, bump re-joins, first- and last-seat edges; jokers_only: consumable share, Pull by round; one line per A1–A32.

## Decisions
- 2026-12-04 user: seeded from 001 review; kickers = highest-first choose count; Pull flat12 / max 7; joker shop replaces combo upgrades.
- 2026-12-04 designer: Small Fry ×2, Ladder 50/50 (cut from ×3 / 45 after M3).
- 2026-12-04 user: Q1 starting joker = deal 2 non-rare, keep 1 · Q2 name = **Twin Triples** · Q3 shop = **shared: everyone on the shop buys, highest bid first, ties keep turn order; no bumping on the shop** (other spaces keep bump) · Q4 Two Pair dropped.
- 2026-12-04 designer, following Q3: row not refilled between buyers (later buyers can get nothing) · min bid checked at placement · 4p joker limit 3 (deck circulation) · old single-buyer bump shop kept as the `shop_mode=bump` comparison (A28) because first pick alone may be weak contest in 2p (C3b).
- 2026-12-04 user: add an alternative shop where you buy a joker directly, spending dice whose pips ≥ its cost, instead of bidding on a space → `shop_mode` = purchase (an option, not a replacement). Each joker has a cost.
- 2026-12-04 designer, following the purchase request (first reading, **superseded** below): buying replaced the whole placement; `purchase_split` sweep.
- 2026-12-04 user clarification: "players go around in turn order bidding on spaces until bidding is done. Instead of placing a bid, you purchase a joker, limited to one purchase per round. When it comes back around to you, if you still have dice you can bid on something."
- 2026-12-04 designer, per clarification: `shop_mode=purchase` = buying is one turn in the placement rotation, paid with chosen Action dice (pips ≥ cost), rest kept in hand · rotation repeats until all placed or passed · max 1 buy per player per round (the 1-space limit was superseded below) · a bumped player takes another turn at once (may buy if not yet bought) · spent dice → Staging at Return · row refilled after each buy · cost per joker (`jokers.*.cost`) · `purchase_split` dropped; `purchase_pay=all` kept as comparison · `price_scale` 2 added. Default stays **shared** pending the A28 scorecard.
- 2026-12-04 user: **players may place on several spaces per round, in every mode** ("…more interesting choices with your dice. The catch is that you need enough interesting spaces to bid on.").
- 2026-12-04 user: alternative board — "everything is about buying jokers. Forget the rest of the upgrades. Jokers can give you new dice … upgrade your scoring … increase your pull." → `board=jokers_only` variant.
- 2026-12-04 user: "turn order and face chips should always be available separate from the jokers." → jokers_only board = shop row + Turn order + Face chip.
- 2026-12-04 designer, multi-placement: one stack per space, any number of spaces · bumped dice → owner's hand, owner re-joins · pass final unless bumped · Add die / Face chip 2 slots at 3–4p · provisional extras Keep / Forge / Cash in (QUESTION) · `pull_cost` flat10 / flat8 swept · prices unchanged (already per stack) · `turn_order_effect` choose swept (QUESTION) · new `shop_mode=cards` (each row card a bump space) · A12 turn cap revised · A29–A32 added.
- 2026-12-04 designer, jokers_only: row n + 2, card bidding; consumables Gain High/Mid/Even/Odd Die ×1 each (cost 4) and Trim ×2 (remove + chip, cost 3) use no slot; Long Arms (+1 Pull, cost 12) is a slotted joker; hold limits unchanged (swept); compared in the A28 scorecard. Default stays spaces×shared pending the scorecard.

- 2026-12-04 user: **plan approved.** Q1: Forge removed (no stickering in play); keep 2 slots at 3–4p + **Keep** + **Cash in** ("a good fall back"); sim still compares `extra_spaces=none`; a third space to be designed in 003. Q2: turn order space = **pick your seat**, highest bid first (`turn_order_effect=choose` default; act-first still swept). Variant d6 stay as drafted for this sim.

- 2026-12-05 user, sim review → **iterate to 003**: "Write the implementation plan for 003. We'll revise and finalize in another chat." Q1–Q6 still open; carried into 003.
**For 003**
- Third space ideas (no stickers): **Scout**: discard the shop row and reveal fresh cards, then buy nothing (helps combo hunting) · **Reroll token**: gain a one-use token for an extra roll next round · **Swap**: trade one of your Staging dice for a supply die of another type (pool shaping without add/remove).
- Component risk: variant d6 as blank + stickers conflicts with the user's dislike of stickering. Options: pre-made custom dice (cost), coloured standard d6 with a face-mapping card, or fewer variant types.

## Results
Source: `sim/reports/002.md` (407k games, 190 configs, seed 1). Bots are heuristics. The drafter is beaten by every fixed-archetype bot (A20), by `rush_pull` and by `scratcher`, so it under-invests early and its mirror results are a floor, not optimal play. Where marked †, the designer ran spot-check probes with temporary monkeypatches (2000 games, 2p unless noted, calibrated values, the sim's own runner; no repo code changed; throwaway scripts, not committed).

**Per assumption** (default = spaces × shared; 2p / 4p)
| id | verdict | numbers | note |
|---|---|---|---|
| A1 | PASS | drafter–greedy+ 61.3% | |
| A1b | PASS | +38.6% / +31.9% | jokers=off 311 / 300; jokers add ≈ +44 |
| A2 | PASS | action-die rounds 72% / 71%; box ≠ max 15.5% | |
| A3 | FAIL | picks: keep 1%, pull 2–3%. Ablation 2p: shop 11.6, pull 8.6, cash_in 4.9pp; add/chip/remove/keep −1.4…+1.3pp; **turn_order −3.8 / −5.3pp** (barred bot wins more) | Only 3 spaces carry value. Add die is picked 26% but worth 0.4pp. Turn order is a trap. |
| A4 | FAIL | rush 60.0 / 59.3 / 58.3% at 12 / 10 / 8; pick 2.3 / 4.3 / 7.3%. † flat14 59.5%, flat16 56.2%, pull_max 6 59.3%, 4p rush 36.2% (fair 25) | **Pull is the engine and the drafter undervalues it.** Cost barely moves rush. |
| A5 | PASS | 100% / 100% | |
| A6 | PASS | 49.9/50.1; 4p 24.1–26.8 | |
| A7 | PASS | 66.4 vs off 71.5; 4p 46.8 vs 55.4 | The board damps snowballing. |
| A8 | PASS | 4p bumped 13.8% | |
| A9 | PASS (hollow) | add+remove 32.6%; die_X 44.0–54.5% | Within band, but ablation ≈ 0pp and die-synergy incidence 4–5% with edge ≈ 0. **Variant dice barely matter.** |
| A9b | FAIL | jokers_only: consumables 31% ✓; Pull r13 5.35 / 5.26 (≥5.8) | Pull-starved |
| A10 | PASS | 4p dice p95 14; stock-outs d6hi 6.7%, d6odd 7.1%; chips p95 7 | |
| A11 | **FAIL** | scratcher 67.5% (001: 13.6%). † scratch keeps ≤2 Action dice: 23.5%; ≤0: 1.1%; mirror score unchanged (352.8) | Scratching Ones (≈5 pts) gives ~17 pips → early joker/Pull + Cash in. Real exploit. |
| A12 | FAIL (metric) | options p50 15 / 14 (≤12); kickers 0–4 ✓; jokers changing a decision p50 0 ✓; turns/pr 1.55–1.64, p90 3 ✓; 4p 4.7 turns/round ✓; re-joins 0.08 / 0.23 ✓ | Counts box × kicker variants; humans pick the box first. Downtime is fine. |
| A13 | PASS | arch_small 55.9% / 32.8% | Weak hands are viable, in fact the most popular build (S2) |
| A14 | PASS (hollow) | pick 24.7%; edges −0.1 / +0.8pp; `first` similar | Seat is worth ~0, so the pick is wasted dice (A3 ablation) |
| A15 | FAIL | out of band / win >65%: deep_pockets +80.5, even_steven +52.5, odd_job +48.5, pocket_money +49.1, couples +49.9; tinker/small_fry/ladder in Δ band but 66–68% win. Tier means common 19.7 < uncommon 35.3 > rare 9.4 | Criterion is self-contradictory: with sd ≈ 42, Δ +22 ≈ 65% win, so Δ +40 can never pass. |
| A16 | FAIL | 4p dead: second_wind 1%, wild_ones 0%; must-buy (>85%): deep_pockets, even_steven, odd_job, pocket_money, couples, straight_shooter | |
| A17 | FAIL | deep_pockets end-holder +24.3pp | |
| A18 | FAIL | 2p small 46%, kinds 7% (entropy .857); 4p kinds 9% (entropy .905) | Small is overtuned (S2) |
| A19 | FAIL | kinds wins 63% / 39% | Partly a labelling artefact: archetype = tag with most joker *points*, so "kinds" mostly means "hit a big kind". |
| A20 | FAIL (upward) | arch_kinds 64.4 / 39.2, straights 59.9 / 34.9, upper 64.2 / 37.7 | Bot quality: committing beats the drafter's adaptive play. Viability met. |
| A21 | PASS 4p / n.a. 2p | 4p 2.68 distinct, all-same 0.1%; 2p all-same 17.6% | 2p ≤2% is unreachable; random pairing gives 32%, so 17.6% shows players diverge |
| A22 | PASS | cosine .766 / .778 vs off .891 / .875 | |
| A23 | PASS | combo 80.3% / 58.4%, edge +10.2 / +3.8pp | |
| A24 | FAIL (narrow) | shop pick 20.3 / 14.6% (4p <15); jokers/pg 3.92 / 3.13 ✓; P(win \| most jokers r7) 68.9% (≤65) / 41.7% (≤40) | Follows A15 overtuning |
| A25 | FAIL | 26 g/s/core | Full plan ran in 28 min on 8 workers; the target is irrelevant |
| A26 | PASS | snipe 6.3 / 15.9%; first-buyer edge +4.3 / +2.7pp | |
| A27 | PASS | 4p empty-handed 3.5%; rows short 0 | |
| A28 | **FAIL** | no config passes all required rows at both n (best 6/10: purchase1). Most rows: shared 17/30 = cards 17/30 | Required-row failures (A18, A19, A21-2p) are joker balance and metric issues that are **the same in every mode**; mode choice rests on contest + rules weight (below) |
| A29 | PASS | 1.55 / 1.64 stacks; ≥2 stacks 43 / 50% | Multi-placement is used |
| A30 | PASS | 1.50 / 1.47 dice; single 70 / 72% | |
| A31 | PASS | filler 2.2 / 3.2% | Cash in absorbs overflow |
| A32 | FAIL | ≥2 good targets 63 / 71% (≥80) | Follows A3: 3 valuable spaces |

**A28 scorecard verdict: default = spaces × cards.**
| config | rows | snipe 2p / 4p | jokers/pg 2p / 4p | rules weight | verdict |
|---|---|---|---|---|---|
| spaces × **cards** | 17/30 | 8.4 / 21.0% | 4.07 / 3.19 | every card is an ordinary bump space; no shop exceptions | **viable, recommend default**: ties shared on rows, wins the fewer-rules tie-break, stronger contest, same mechanic as jokers_only |
| spaces × shared | 17/30 | 6.3 / 15.9% | 3.92 / 3.13 | special shared space + buy order + row exhaustion rule | viable; weaker contest, more rules. Drop. |
| spaces × bump | 16/30 | 14.7 / 32.3% | 3.72 / 2.87 | one buyer per round | viable but harsh (fewest jokers, most re-joins 0.53/round). Drop. |
| spaces × purchase @1 / 1.5 / 2, pay=all | 11–13/30 | 0.8–1.9 / 3.6–6.5% | 1.8–4.0 | extra turn type | **not viable for contest.** Higher prices only add "none" builds (13–19%). Drop. |
| spaces × shared, no extras | 14/30 | 6.8 / 16.1% | 4.12 / 3.25 | fewer spaces | worse: A1b 4p 27%, turn order 36% pick; extras earn their place (Cash in) |
| jokers_only × cards | 14/30 | 7.9 / 17.9% | 3.94 / 3.28 | fewest spaces | **promising, not ready**: only config with fixed archetypes fair (A20 50–54% / 25–30%), but Pull-starved (A9b), A1b 4p 24%, turn order is the 4p dump (46%), score −22 |
| jokers_only × purchase | 9/30 | 0.8 / 3.0% | 3.44 / 3.04 | | not viable (no contest) |

**User goals**
| goal | status | evidence |
|---|---|---|
| viable weak hands | **met, overshot** | arch_small 55.9 / 32.8%; small is the top build (46%) because Odd Job, Pocket Money and Couples are overtuned. † After the nerfs below, arch_small is still 53.6% |
| variety | **close, fixable** | entropy .86 / .91. † With 4 joker nerfs: 2p shares small 32 / upper 32 / straights 20 / kinds 11 / none 5 (entropy .95), all in band. Kinds is still the thin build (11–12%) |
| asymmetry | **met** | 4p 2.68 builds per table, cosine −0.12 vs no jokers, 2p players diverge (17.6% same vs 32% by chance) |
| contest | **met at 4p, thin at 2p** | bumped 13.8%, snipe 21% (cards 4p); 2p snipe 8%. Turn order choice is fake (seat worth ~0) |
| no runaway / kingmaking | met | A7 below baseline; denial buys 0.03–0.05 per player-game |
| downtime / AP | met | ≤3 turns per player-round p90; jokers rarely change a scoring decision |

**Surprises**
- S1 **Pull is the master stat.** Deep Pockets gift +80.5 (Pull +1 from round 1); free Pull mirror 434 vs 355; rush wins 56–60% at every cost 8–16 and 36% at 4p. The drafter just doesn't buy it (0.34 Pull/game). Fixing the bot will likely make "rush Pull" everyone's opener, which is the funnelling the user wants to avoid.
- S2 **Flat +5 parity jokers fire on almost every box**: kicker choice lets you commit only even (or odd) dice, so Even Steven / Odd Job hit ~10 boxes. Couples' 2 Pair boxes average 24 each with 3 spare Action dice.
- S3 **Scratch flipped from trap (001) to exploit.** Multi-placement, Cash in and early jokers turn a cheap scratch into a strong economy turn.
- S4 **Variant dice are near-neutral.** Barring add/remove costs <1pp, die probes 44–55%, die synergies ~5% with no edge. Pool-building is busywork at present, which matters for the manufacturing question.
- S5 **Turn order has negative value** (barring it +3.8 / +5.3pp); seat edges ≤2pp under multi-placement.
- S6 Rares are dead at 13: Second Wind +12.4, Wild Ones +6.4 measured vs priors +30 / +25. An extra roll is worth ≈ 1 pt/round.
- S7 Six-dice boxes stay Pull-starved (6oak scored 0.01/game, Twin Triples / Huge 0.10), as C5 feared.

**Designer spot-checks †** (gift Δ = gift_j vs builder, 2p)
| change | measured |
|---|---|
| Even Steven +5 → +2 | Δ +16.5, win 61% |
| Odd Job +5 → +2 | Δ +19.2, win 63% |
| Couples 2 → 1 Pair box | Δ +26.0, win 67.5% |
| Pocket Money ×½ (≈ +1 per 2 Action dice) | Δ +23.3, win 65% |
| Deep Pockets counting under pull_max | Δ +79.3 (no change; the +1 Pull is the problem) |
| scratch keeps ≤2 Action dice | scratcher 23.5% (2p), 3.6% (4p) |
| all 4 nerfs, drafter mirror | score 335 / 324; arch_kinds 63.9%, arch_upper 62.7% (bot quality, unchanged) |

**Provisional rulings**
| # | ruling | verdict |
|---|---|---|
| 1 | Bumped owner acts next, even after passing | accept (immediate answer; re-joins ≤0.53/round) |
| 2 | ≤4 joker-sheet boxes; Long Run's 2nd LS uses a row | accept (score-pad size) |
| 3 | Six / Seven of a Kind = 6+ / 7+ alike, commit all matching | accept (same as Yahtzee) |
| 4 | Wild 1s count 1 in sums; kicker boxes use the fewest wilds | accept (README already says 1s score as 1) |
| 5 | Cards mode: at the hold limit, discard a joker or decline (card stays) | accept |
| 6 | Long Arms under pull_max; Deep Pockets may exceed it | accept for 0.2.0; moot if Deep Pockets is redesigned (003 change 2) |
| 7 | Row refill, then rotate oldest if no buy | accept |
| other | Chance = 1 chosen die + highest kickers; chips bounded by printed min/max (Topsy mirrors); Tinker chip at Roll start; Ladder replaces the bonus; shared bid not spent; Keep pre-rolled die | accept all; write into README in 003. Keep ruling moot if Keep is cut |

**Viable:** spaces × cards (default) · jokers_only × cards (with fixes) · multi-placement (A29–A31) · Cash in as a floor · joker shop as the variety/asymmetry engine (A21–A23) · weak-hand builds.
**Not viable:** purchase mode (no contest at any price) · shared / bump as separate modes (no gain over cards) · Keep (1%) · Turn order as-is (negative value) · the free-Pull Deep Pockets · rares at 13 · uncapped scratch.
**Unclear:** whether variant dice earn their cost (S4) · what Pull should cost once the bot values it (S1).

**Recommendation: iterate → 003** (rules 0.3.0, minor). Q = user decision, see QUESTIONS.
1. **Shop mode** (Q1): default spaces × cards; delete shared / bump / purchase from `options`. Keep jokers_only × cards as the one variant (Q2).
2. **Joker retune** (tested † where marked): Even Steven / Odd Job +2 † · Couples 1 Pair box † · Pocket Money +1 per 2 Action dice † · Straight Shooter → uncommon 9 · Second Wind → uncommon 9 · Wild Ones → common 5 · Big Family adds +10 to Yahtzee (kinds buff) · **Deep Pockets** → common 5: "your Pull upgrades cost 4 less; Pull max +1" (combo hook, no free die; needs a new primitive). Rare tier is then only Long Arms.
3. **Scratch** (Q3): when you scratch, keep at most 2 Action dice (your choice); the rest go to Staging. Key `scratch.action_max: 2`.
4. **Turn order + Cash in merge** (Q4): one shared space: score ⌊bid/2⌋ and pick your seat in bid order. Removes a space and gives Turn order value. Also on the jokers_only board (gives it the missing points sink).
5. **Third space** (Q5): cut Keep and add **Scout** (exclusive, bump): after the shop resolves, look at the top 3 of the deck, discard any row cards, refill from those first. It shapes next round's row (combo hunting + denial). Of the other "For 003" ideas, Reroll token ≈ 1 pt (S6) and Swap is pool-shaping ≈ 0pp (S4): too weak.
6. **Variant dice** (Q6): add a `dice: none` baseline (plain d6 only; Add / Remove die off) and cut the variants if A18 / A21 / A22 hold within 0.02. Otherwise keep 2 types as pre-made dice.
7. **Pull**: the drafter values Pull from the gift / rush data (≈ +6 pts per remaining round); then sweep `pull_cost` {12, 14, 16, escalate 12/16}. Pass = corrected drafter vs rush 45–55%, pick 5–20%, and Pull not in >60% of round-1–3 buys (anti-funnel). jokers_only: Long Arms becomes a no-slot card, 2 copies (A9b).
8. **Sim and metric fixes**: drafter locks its archetype after its 2nd joker (A20) · A15 = Δ band per tier, no win cap: common +5..+20, uncommon +12..+28, rare +20..+35 · A18 / A19 label archetypes by joker value held at r7 (intent), not by joker points · A21 2p: all-same ≤ 0.75 × chance rate · A12 counts boxes only · A3 passes on ablation (3–20pp; negative = fail) · A25 → full plan ≤45 min on 8 workers · scorecard shrinks to spaces × cards vs jokers_only × cards (+ `dice: none`).

## Build notes

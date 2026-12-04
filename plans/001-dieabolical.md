# 001 — Dieabolical: node-and-spoke Yahtzee prototype
Status: approved | Rules: 0.0.0 → 0.1.0 | Date: 2026-12-03

## Goal
Model the core node-and-spoke loop statistically; find which parts of the open design space are viable. Not a full solution to every open area.

## Proposal
Source: user brief + framework diagram `plans/img/001-framework.webp` (transcribed below).

**Name:** Dieabolical. **Pitch:** competitive Yahtzee where players upgrade dice, scoring combos and modify dice faces. Inspirations: Balatro, Hell of a Deal, Yahtzee, Era (Leacock).

**Primary innovation — node & spoke:** Nodes = areas where you take actions. Spokes = transitions moving resources (dice) node→node, with actions/effects that can be modified over the game. Same resource behaves differently in different nodes; variability arises as resources transition.

**Nodes**
- **Rolls** (scoring): roll pulled dice Yahtzee-style; score per chart; must fill one box per round (like Yahtzee). Upgrades may allow scoring same box multiple times.
  - Examples: `1,3,4,4,4` → 3-of-a-kind; 1,3 → Action, 4,4,4 → Staging. `2,2,5,5,5` → full house; none → Action. `1,1,2,3,4` → sm straight; one 1 → Action, 1,2,3,4 → Staging.
- **Action — Central Board** (worker placement): spaces = Add a new die · Gain a face modifier chip · Remove a die from your bag · Upgrade a Yahtzee scoring combo · Upgrade Pull limit. No reroll here — you use the pips you rolled.
- **Staging — Player Board**: two columns, Current and Next.

**Spokes**
- Rolls → Staging: dice used in the scoring combo ("used dice go straight in the bag").
- Rolls → Action: unused dice go to worker placement.
- Action → Staging: workers return after resolution.
- Staging → Rolls: pull up to Pull limit.

**Placement areas (detail)**
- Add die: d8/d12/d20 variants; maybe restricted-range dice (e.g. d6 with only 3–6). Component cost concern; higher-faced dice might not use full range (think Formula D dice).
- Remove a die: remove any one die (likely a d6).
- Face modifier chip: +1/−1 to a die face.
- Upgrade scoring combo: unlock scoring one combo multiple times, or increase points for a category.
- Upgrade Refresh limit: more dice on Refresh. Upgrade Pull limit: more dice on Pull.
- Want enough spaces that all players get something, even if not their first choice.
- Open Q: do areas have a "base cost" (e.g. min pip value to place)? Could balance spaces.

**Setup:** each player 5d6 in Current, 5d6 in Next. Refresh = 5. Pull = 5.

**Sequence (per round)**
1. Simultaneously: (a) move dice Current → Rolls up to Pull limit (if Current empties, Next → Current, finish Pull); (b) roll Yahtzee-style; (c) dice used for the scored combo → Staging; (d) unused dice → Action.
2. In turn order: (a) place dice on a single worker space; (b) may place where others are if your placed dice total is higher than current; all players on the space get the benefit. (Alt: bumped player must place elsewhere or outbid.)
3. Simultaneously: Action dice → Staging per staging rules: Current empty → go to Current; Current has dice → go to Next; any time Current empty, Next → Current.

**Scoring:** like Yahtzee. Combo upgrades either make one worth more or allow scoring it again. Need extra categories since players may roll >5 dice (Super Yahtzee?). Not bound to Yahtzee's set — whatever balances best.

**End:** 13 rounds. Not required to fill each combo (depends on upgrades bought).

**Known ambiguities (designer to resolve or ask):** "bag" vs Current/Next columns; Refresh vs Pull semantics; scoring-box fill obligation vs multi-score upgrades; worker bid tie-break; whether bumping exists.

**Drafted as 0.1.0:** full rules in `README.md`. All data in `spec/game.yaml` is new: `categories` (+ unlockable `pair`/`two_pair`, per-category growth), `spaces` (+ `turn_order`), `pull_cost`, `dice` (d6 variants core; d8/d12 probe only; no d20), `combo_upgrade`, `options` (sweepable variants).

## Critique (designer)
| # | Issue | Type | Resolution in 0.1.0 |
|---|---|---|---|
| C1 | "Bag" vs Current/Next | ambiguity | bag = Staging. One return rule: dice go to Next; whenever Current is empty, Next moves to Current (same as brief 3.i–iii). Draw = choose (Q2); random draw swept. |
| C2 | Refresh undefined | ambiguity | Dropped (Q1). |
| C3 | Classic 3oak/4oak/Chance score all dice, so leftovers double-dip | degenerate | **Kicker rule** (Q4): pips are either points or bid. |
| C4 | **Pull runs away.** Hit odds jump per die (M1), and Pull +1 also adds Action dice. Compounding. | runaway | User: make it expensive. Default `pull_cost.escalate` (bid ≥12 for Pull 6, ≥16 for Pull 7), cap 7. Sweep 5 cost levels × `pull_max` (M5). |
| C5 | Share-on-higher: an empty space always exists, so bids only matter to join | low interaction | `turn_order` space + `exclusive` placement (only turn_order shared) gives first pick real value. Sweep share / bump / exclusive × order space / rotate (A8, A14, A16). |
| C6 | Pool-building only matters if dice differ | weak core loop | Partly fixed: d6 variants have different shapes (M4), so add/remove now change the pool's odds. Verify (A9). |
| C7 | Big dice inflate bids: E[best of 3 tries] d6 4.7, d8 6.1, d12 8.8, d20 14.4. d7+ faces are dead in upper. | balance / cost | User: lean to d6 variants. d20 dropped. d8/d12 are probes only (`die_set=d6+poly`). Bids now capped at 6 pips per die. |
| C8 | 0-leftover boxes (FH, LS, Y, 5-die Chance) skip Action | tension (good) | Keep (A2). |
| C9 | Scratch = 0 pts, full bid | exploit? | Probe `scratcher` (A11). Escalating Pull cost makes scratch→Pull the main thing to watch. |
| C10 | Seat bias | fairness | Random start, then the turn_order space decides. `rotate` kept as a comparison (A6, A14). |
| C11 | Flat levels used once per box are weak, and weak hands had no build path | design goal | User: Balatro path. **Levels scale per committed die** (`per_die`, weak categories highest); weak categories get more extra boxes; Pair and Two Pair can be unlocked. Low commit → more Action dice → more upgrades, which reinforces itself (M6). Sweep `level_mode` per_die/mult/flat × `level_scale` (A13). |
| C12 | **Weak hand + Pull synergy.** Committing 2 dice leaves big bids, which pay for the expensive Pull, which leaves bigger bids. | runaway risk | Weak probes keep builder Pull logic; A4 and A13 both cap >60%. |
| C13 | Variant dice skew odds hard: an all-variant roll has Yahtzee 25–30% and LS 0% (M4) | excitement vs balance | Mixed pools damp this. Measure per-die probes and excitement (A15). `remove_die` lets players concentrate variants, so watch it. |
| C14 | Downtime / AP | UX | Roll phase simultaneous. Placement is sequential with ≤4 short turns. Bump chains, the turn_order tie order, and per-die level math add load → A12. |
| C15 | Kingmaking | interaction | Low; joining, bumping, exclusive blocking and turn order are the only touch points. |
| C16 | Components | cost | 40 d6 + ~24 variant d6 (blank + stickers) + chips. No polyhedrals in core. Sizes from A10. |

## Model
**M1 — hit odds, d6, 3 rolls, best holds for that single target** (`uv run` DP):
| dice rolled | 3oak | 4oak | FH | SS | LS | Yahtzee |
|---|---|---|---|---|---|---|
| 5 | .743 | .291 | .363 | .615 | .261 | .046 |
| 6 | .889 | .501 | .761 | .787 | .518 | .157 |
| 7 | — | — | .944 | — | .707 | .317 |

**M2 — action economy (Pull 5).** Leftover dice: upper ≈ 5 − matches (~2–3), Pair 3, Two Pair 1, 3oak ≤2, 4oak ≤1, SS 1, FH/LS/Y 0, Chance 0–4, scratch 5. A free die's best of 3 tries = 4.67 pips. ~9–10 of 13 rounds have Action dice; typical bid 4–14.

**M3 — score scale.** Classic Yahtzee: best play averages 254.6 (sd ~60); simple greedy ~200. Pass criteria are relative.

**M4 — d6 variants, 5 identical dice, 3 rolls** (P for Y/4k/SS/LS; best E[pts] for pair/chance):
| die | faces | Y | 4k | SS | LS | E[pair] | E[chance] |
|---|---|---|---|---|---|---|---|
| d6 | 1–6 | .046 | .291 | .615 | .261 | 10.6 | 23.3 |
| d6hi | 3,3,4,5,6,6 | .250 | .689 | .652 | 0 | 11.9 | 26.9 |
| d6mid | 2,3,3,4,4,5 | .250 | .689 | .652 | 0 | 9.2 | 20.6 |
| d6even | 2,2,4,4,6,6 | .299 | .756 | 0 | 0 | 11.8 | 25.6 |
Fewer distinct faces → more kinds, no long straights. Real pools mix 1–3 variants with d6, so the effect is milder. Excitement comes from variants pushing Yahtzee odds up; balance comes from them costing straights.

**M5 — Pull cost.** Pull 6 at `escalate` needs bid ≥12 ≈ 3 free d6 (3 × 4.67 = 14). That means committing ≤2 dice: Pair, a weak upper box, or a scratch, roughly −10 pts that round. Pull 7 needs ≥16 ≈ 4 free dice at Pull 6. Gain per M1: FH/LS odds roughly double, Y ×3, plus +1 Action die each round. Rough value +3–5 pts/round over ~9 rounds ≈ +30–45. Expect `none` to be dominant and `escalate`/`flat16` near break-even. The sweep finds the level where `rush_pull` sits at 45–55%.

**M6 — weak-hand build (per_die).** Value ≈ k·(b + per_die·n·L̄): k boxes, base b, n committed dice, average level when scored L̄. Pair: b≈10.6, n=2, per_die 3 → +6/level. Committing 2 leaves 3 Action dice, so the player gets an upgrade almost every round. Example: 4 Pair boxes scored late at L̄≈6 gives 4×(10.6+36) ≈ 186, plus ~9 other boxes × ~15 ≈ 135, total ≈ 320. That is near the expected builder range, so 40–60% is plausible; `level_scale` 0.5/1.5 brackets it. Ones at L4 with three 1s = 27, so faces stop mattering at high level.

| id | Assumption | Target metric | Pass if |
|---|---|---|---|
| A1 | Action phase matters but doesn't swamp scoring | 2p win rate builder vs greedy | 55–75% |
| A2 | Score-vs-act is live | % player-rounds with ≥1 Action die (builder mirror 2p); % rounds builder's box ≠ max-points box | 55–85%; ≥15% |
| A3 | No dominant/dead space | builder pick rate per space (6); forced-space probes vs builder 2p | each 5–40%; each 40–60% |
| A4 | Pull expensive enough | per `pull_cost` level: `rush_pull` vs builder win rate (2p, 4p fair share) + builder upgrade_pull pick rate | default `escalate`: rush_pull ≤55% (2p), pick 5–20%; ≥1 level in 45–55% |
| A5 | Skill > luck, bots sane | builder vs random; greedy vs random (2p) | ≥95% both |
| A6 | Seat fairness | win rate by initial seat, builder mirror | 2p 45–55%; 4p 20–30% |
| A7 | No snowball beyond Yahtzee baseline | P(leader after r7 wins), mirror, vs `action_phase=off` | ≤ baseline +10pp |
| A8 | Bids/contest matter | 4p: % placements joining/blocked/bumped (by placement mode) | share: join ≥20% or blocked ≥10%; exclusive: blocked-from-first-choice ≥20% |
| A9 | Pool-building & die types viable | add+remove share of picks; forced-die probes (d6hi, d6mid, d6even, d6odd) vs builder 2p | ≥15%; each 40–60% |
| A10 | Component load OK | dice/player p95; supply per variant type p95 (4p table) | ≤15; ≤6 |
| A11 | Scratch not an exploit | `scratcher` vs builder 2p | ≤50% |
| A12 | AP/downtime bounded | median (box, commit) options per scoring decision; mean bump chain (bump, 4p) | ≤15; ≤1.5 |
| A13 | Weak hands can be built into winners | `weak_pair`, `weak_upper`, `weak_chance` vs builder, 2p and 4p (fair share 50%/25%), per `level_mode` × `level_scale` | default config: best weak probe within fair share ±10pp, none above fair share +10pp |
| A14 | Turn order space is a real choice | turn_order pick rate (4p, share & exclusive); `space_turn_order` vs builder; win-rate edge of acting first | 8–35%; 40–60%; ≤ +10pp |
| A15 | d6 variants alone are enough | `die_set=d6` vs `d6+poly`: balance = A9 probes in band (d8/d12 probes too under poly); excitement = % player-rounds with a box ≥30, add-die pick entropy (normalised), final-score sd | d6 set passes balance; its excitement metrics within 10% (relative) of poly, entropy ≥0.6 |
| A16 | A placement mode works | A6 + A8 + A12 + A14 for share, bump, exclusive (4p) | ≥1 mode passes all; it becomes the default |

## Sim plan
Engine: implement 0.1.0 per README + `spec/game.yaml`. Every `options` key is a config override; the first listed value is the default.
**Bots** (`engine/bots/`), all fast heuristics (no deep MC), target ≥200 games/s/core:
| bot | behaviour |
|---|---|
| random | uniform random legal action at every decision |
| greedy | plain Yahtzee: holds toward the highest immediate box value; scores the max-points box, commits all kickers; space order: combo (level on best open box) > pull (if affordable) > add_die (d6hi) > chip > remove (worst die) > turn_order |
| builder | value = points + w(round)·V(bid), w → 0 by the last round; keeps off-pattern high dice as bid when that reaches a better space or a Pull threshold; phase priorities (early pull/add, mid boxes, late levels); levels the categories it is likely to score; chips to complete patterns; removes plain d6 once the pool has variants; takes turn_order when its first choice was blocked last round (exclusive/bump) |
| rush_pull | builder that bids for upgrade_pull whenever it can afford it, until capped |
| scratcher | builder that scratches its lowest-EV open box in rounds 1–4 to bid all dice |
| weak_pair / weak_upper / weak_chance | builder that commits to one weak category: buys its boxes (≤ extra_max) then levels; scores it only late at high level; otherwise commits few dice to keep bids high. weak_upper picks its face after round 1. |
| space_&lt;id&gt; ×6 | builder with that space forced as first choice |
| die_&lt;type&gt; ×4 (+d8, d12 under poly) | builder that always adds that die type |

**Configs** (seeded; seats swapped evenly; mirrors = all builder):
| block | configs | players | games each |
|---|---|---|---|
| core | builder mirror | 1, 2, 4 | 5000 |
| matchups | builder–greedy, builder–random, greedy–random | 2 | 5000 |
| probes | scratcher, space_×6, die_×4 vs builder(s) | 2, 4 | 2000 |
| pull cost | `pull_cost` ∈ {escalate, none, flat12, flat16, sacrifice} × `pull_max` ∈ {6, 7, 8}: builder mirror (pick rate) + rush_pull vs builder (win rate) | 2, 4 | 2000 |
| placement | `placement` ∈ {share, bump, exclusive} × `order` ∈ {space, rotate}: mirror + space_turn_order probe | 2, 4 | 2000 |
| weak hands | `level_mode` ∈ {per_die, mult, flat} × `level_scale` ∈ {0.5, 1, 1.5}: weak_pair, weak_upper, weak_chance vs builder | 2, 4 | 2000 |
| dice | `die_set` ∈ {d6, d6+poly}: mirror + die_ probes | 2 | 2000 |
| OAT other | pull_draw=random, space_costs=base, action_phase=off | 2, 4 | 2000 |
**Report metrics:**
- scores: final score mean/sd/95% CI; win rate by bot and by initial seat; acting-first edge
- scoring: per-category hit rate + mean box score; % player-rounds with a box ≥30
- action economy: % rounds with Action dice; bid distribution (mean, p10/p50/p90)
- placement: per-space pick/join/blocked/bump rates; Pull level by round; pull purchases per cost level
- pool: size + composition (mean, p95); add-die pick entropy; chips held peak
- weak hands: levels and boxes bought per category
- flow: P(leader at r7 wins); lead changes; option counts per decision; bump chain length
- one line per A1–A16

## Decisions
- 2026-12-03 designer provisional defaults (user may override via QUESTIONS): bag = Staging, single return rule (C1) · Refresh dropped (Q1) · pull = choose (Q2) · chips one-shot ±1, clamp to die range, max 3 held (Q3) · kicker rule for 3oak/4oak/Chance, commit ≤5 (Q4) · upper commits all matching dice · Yahtzee = 5+ alike, flat 50, no joker/bonus · combo upgrade = +1 level (+10) or +1 extra box (≤2/category) · share-on-strictly-higher, bump as sweep · no Action dice → skip; may pass · added dice → Next · pool floor 5 · rotate first player · upper bonus 35 @ 63 (incl. level bonuses) · ties share.
- 2026-12-03 user: Q1 Refresh dropped · Q2 pull = choose openly (random still swept) · Q3 chips = one-use ±1 token · Q4 kicker rule. All match designer defaults; draft unchanged.
- 2026-12-03 user changes:
  - (1) Add a Turn order space, shared, sorted by bid high→low. Model "exclusive" placement (one player per space except turn order) alongside share and bump → `spaces.turn_order`, `options.placement`/`order`, A14/A16.
  - (2) Upgrade Pull must be expensive; sweep cost levels and report win rate + pick rate per level → `pull_cost` (default escalate 12/16), A4.
  - (3) Rework die set toward d6 variants, d8/d12 as probes only, drop d20; model excitement vs balance → `dice`, `options.die_set`, M4, A15.
  - (4) Balatro path for weak hands → per-die level growth weighted to weak categories, unlockable Pair/Two Pair, more extra boxes for weak categories, weak_* probes → M6, A13.
- 2026-12-03 user: placement default = share, sim (A16) decides · turn-order space affects next round only · turn-order space gives nothing else. All match designer defaults.
- 2026-12-03 user: plan approved → sim.

## Results

## Build notes

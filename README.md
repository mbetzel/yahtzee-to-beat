# Dieabolical
Rules v0.1.0 — *prototype draft (plan 001). Numbers live in `spec/game.yaml`; this text references its keys.*

## Overview
Competitive Yahtzee where every die you roll has one of two jobs. Dice you **commit** to a scoring box score points. Dice you **don't** commit become workers that you bid on a shared Action board. There you upgrade your dice pool, your scoring categories, how many dice you roll, and turn order. Any category can be built into an engine, even "weak" ones like Pairs or Ones. Most points after 13 rounds wins.

```
 Staging (your board: Current | Next) --pull--> Rolls --committed dice--> Staging
          ^                                        |
          +---------- after resolving -- Action <--+ uncommitted dice
```

## Components
- Per player: 10 d6 (`components.d6_per_player`), player board (Current and Next columns, Pull track, category level/box tracks), score sheet column.
- Shared: central Action board with 6 spaces (`spaces`), supply of variant d6 (`dice` with `set: core`: high, mid, even, odd faces; blank d6 + stickers) and face chips.

## Setup
Each player: 5 d6 in **Current**, 5 d6 in **Next**, Pull marker at `setup.pull`. Random turn order.

## Round (×`rounds`)
### 1. Roll — all players at once
1. **Pull.** Take dice from your Current up to your Pull limit; you choose which. If Current empties before you finish, move all of Next into Current and keep pulling. If you run out of dice, roll what you have.
2. **Roll** Yahtzee-style: up to `rolls_per_turn` rolls, holding any dice between rolls.
3. **Chips (optional).** Spend any face chips: each changes one die's value by +1 or −1, never outside that die's printed range.
4. **Score.** Fill exactly one open box (see Scoring) and commit the dice it uses. Committed dice go to Staging. All other rolled dice are your **Action dice**. You may instead **scratch** any open box: score 0, commit nothing; all dice become Action dice.

### 2. Action — in turn order
- Put **all** your Action dice on **one** space. Your **bid** = their pip total. No Action dice → you skip this phase. You may pass.
- **Empty space:** place freely (subject to any minimum bid).
- **Occupied space** (`options.placement` = share): your bid must be **strictly higher** than the highest bid already there. You join, and **everyone on the space gets its effect**.
- **Turn order** space: anyone may place there, at any bid.

| Space | Effect |
|---|---|
| Turn order | Next round, players here act first, highest bid to lowest (ties keep current order). Everyone else follows in current order. |
| Add a die | Take one die type from the supply (`dice`, `set: core`); put it in your Next. |
| Face chip | Gain 1 chip (hold at most `limits.chips_max`). |
| Remove a die | Return one of your dice (anywhere) to the supply. You must keep at least `limits.pool_min` dice. |
| Upgrade a category | Pick a category: **+1 level** (see Levels) **or +1 box** of it (up to `categories.*.extra_max`). Pair and Two Pair start with no box; buying a box unlocks them. |
| Upgrade Pull | Pull limit +1 (max `limits.pull_max`). **Expensive:** needs a bid of at least `pull_cost.escalate.min_bid` for the level you are buying (12 for Pull 6, 16 for Pull 7). |

### 3. Return
Resolve all spaces, then every player's Action dice go to Staging.
**Staging rule (all returning dice):** put them in **Next**. Whenever Current is empty, move all of Next into Current.

## Scoring
Categories: `categories`. Each round, fill one open box. Boxes left empty at game end score 0.
- **Upper (Ones–Sixes):** commit every die showing that number; score count × number.
- **Pair, Two Pair** (unlock only): commit exactly the pattern dice; score their sum.
- **3 / 4 of a Kind, Chance:** commit the pattern (Chance: any 1 die) plus any **kickers** you choose, up to `limits.commit_max_sum` dice; score their sum. Kickers you don't commit become Action dice, so pips are either points or bid.
- **Full House (3+2), Small Straight (4 in a row), Large Straight (5 in a row), Yahtzee (5+ alike):** commit exactly the pattern dice (Yahtzee: all matching); fixed score.
- **Levels** (`options.level_mode` = per_die): a box scores base + level × `per_die` × committed dice. Weak categories (upper, Pair, Two Pair) grow fastest and allow the most extra boxes. Example: Ones at level 4 with three 1s = 3 + 4×2×3 = 27.
- **Upper bonus:** upper total ≥ `upper_bonus.threshold` → +`upper_bonus.points`.

## End of game
After round `rounds`, total all boxes + bonus. Highest total wins; ties share the win.

## Solo
Same rules, no contest on the Action board. Beat your best score.

## Open variants (sim sweeps, not yet rules)
See `options` in `spec/game.yaml`:
- placement: bump, or exclusive (one player per space, except Turn order)
- turn order: rotate the first player instead of using the Turn order space
- drawing: blind draw from Current
- Pull: costs `pull_cost.*` and cap `limits.pull_max`
- other spaces: minimum bids (`space_costs`)
- dice: add d8/d12 (`die_set`)
- levels: `level_mode` mult or flat, and `level_scale`

---
**Play:** print-and-play `dist/pnp/` · web playtest (see `CLAUDE.md` › Commands) · Tabletop Simulator `dist/tts/`.
**Dev:** design process and repo layout in `CLAUDE.md`; iteration plans in `plans/`; rules history in `CHANGELOG.md`.

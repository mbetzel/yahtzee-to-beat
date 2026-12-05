# Dieabolical
Rules v0.2.0 — *prototype draft (plan 002). Numbers live in `spec/game.yaml`; this text references its keys.*

## Overview
Competitive Yahtzee where every die you roll has one of two jobs. Dice you **commit** to a scoring box score points. Dice you **don't** commit become workers that you bid on a shared Action board. There you grow your dice pool, roll more dice, set turn order, and buy **jokers**: unique cards that bend the rules for you alone. A joker might change a die, change how a box scores, or add a brand-new box such as Six of a Kind. Hunt for jokers that work together. Most points after 13 rounds wins.

```
 Staging (your board: Current | Next) --pull--> Rolls --committed dice--> Staging
          ^                                        |
          +---------- after resolving -- Action <--+ uncommitted dice
```

## Components
- Per player: 10 d6 (`components.d6_per_player`), player board (Current and Next columns, Pull track, joker area), score sheet column.
- Shared: central Action board (`spaces`; 6 base spaces, 2-slot spaces at 3–4 players, extra spaces Keep and Cash in) and a shop row of 3 card slots (`shop.row`); 18 joker cards (`jokers`); supply of variant d6 (`dice`: high, mid, even, odd faces; blank d6 + stickers, `components.supply`); face chips.

## Setup
1. Each player: 5 d6 in **Current**, 5 d6 in **Next**, Pull marker at `setup.pull`. Random turn order.
2. **Starting joker** (`shop.start`): remove the rare jokers, shuffle the rest and deal each player `shop.start_deal` (2). Keep 1 and discard the other. Shuffle the rare jokers and all discards back in to form the joker deck.
3. Reveal `shop.row` (3) jokers into the shop row.

## Round (×`rounds`)
### 1. Roll — all players at once
1. **Pull.** Take dice from your Current up to your Pull limit; you choose which. If Current empties before you finish, move all of Next into Current and keep pulling. If you run out of dice, roll what you have.
2. **Roll** Yahtzee-style: up to `rolls_per_turn` rolls, holding any dice between rolls.
3. **Chips (optional).** Spend any face chips: each changes one die's value by +1 or −1, never outside that die's printed range.
4. **Score.** Fill exactly one open box (see Scoring) and commit the dice it uses. Committed dice go to Staging. All other rolled dice are your **Action dice**. You may instead **scratch** any open box: score 0, commit nothing; all dice become Action dice.

### 2. Action — in turn order, several laps
Your Action dice start in your hand. Go around in turn order. On your turn, do **one**:
- **Place** one or more of your dice from hand on **one** space. Your **bid** there = their pip total. It must meet the space's minimum.
- **Pass:** you are out for this round; dice still in hand go to Staging at Return.
Players who have passed or have no dice in hand are skipped. The phase ends when every player has passed or has no dice in hand.
- **Several spaces:** you may hold any number of different spaces in a round, but only **one stack per space** (you can't place on a space you already hold or add dice to it).
- **Occupied space** (`placement.mode` = bump): your bid must be **strictly higher** than the bid there. The outbid dice go back to their owner's hand. That player re-joins the rotation (even after passing) and places them on a later turn or passes.
- **Turn order** and **Shop** (`shop_mode` = shared) are shared: everyone may hold one stack there; nobody is bumped from them.
- `spaces.*.slots`: at 3–4 players, some spaces have 2 slots. Each slot is a separate space, and you may hold only one slot of the same space.

| Space | Effect |
|---|---|
| Turn order | Highest bid first (ties keep current order), each player here picks an open seat for next round. Everyone else fills the remaining seats in current order. |
| Add a die | Take one die type from the supply (`dice`); put it in your Next. A type is gone when its supply runs out. |
| Face chip | Gain 1 chip (hold at most `limits.chips_max`). |
| Remove a die | After Return, remove any one of your Staging dice (Current or Next) to the supply, then gain 1 chip. You must keep at least `limits.pool_min` dice. |
| **Shop** | Everyone here buys, highest bid first (ties keep turn order). When it is your turn to buy, take one joker from the row whose cost is ≤ your bid, or take nothing. To place here, your bid must be at least the cheapest cost in the row at that moment. The row is **not** refilled between buyers: if it is empty or nothing left is affordable, you get nothing. Refill the row after all buyers are done. |
| Upgrade Pull | Pull limit +1 (max `limits.pull_max`). Needs a bid of at least `pull_cost.flat12` (12). |

*Extra spaces (`options.extra_spaces`):*

| Space | Effect |
|---|---|
| Keep | Exclusive. Pick one die in your stack here and leave it on your board showing its face. Next round it counts as one of your pulled dice and starts your roll already showing that face; you may hold or reroll it. Other dice in the stack return normally. |
| Cash in | Shared, never bumped. Score half your bid here (rounded down) as bonus points. |

### 3. Return
Resolve all spaces, then every player's Action dice go to Staging.
**Staging rule (all returning dice):** put them in **Next**. Whenever Current is empty, move all of Next into Current. (Next only moves to Current during a Pull or right after Return.)
**Shop refresh:** if nobody bought from the shop this round, discard the oldest joker in the row and reveal a new one. If the deck is empty, shuffle the discards to form a new deck. If there are still not enough jokers, leave the slots empty.

## Jokers
- Every joker is unique (one copy). Jokers you hold are face up; their effects apply only to you.
- You may hold at most `shop.jokers_max` jokers (4; 3 in a 4-player game). To buy at the limit, first discard one of yours.
- **Cost:** printed on each joker (`jokers.*.cost`; for now common 5, uncommon 9, rare 13). Rares are never dealt at setup.
- **Joker boxes.** Some jokers add boxes. They are open boxes like any other, but there are still only 13 rounds, so each one you fill leaves some other box empty. Record a joker box on a blank Joker row of your score sheet. If you discard the joker, you lose its unfilled boxes; filled ones stay.
- Full list: `jokers` in `spec/game.yaml`.

| Joker | Tier | Effect |
|---|---|---|
| Second Wind | rare | You get 4 rolls per turn. |
| Wild Ones | rare | Your dice showing 1 are wild for "of a kind" patterns (Pair, 3/4 of a Kind, Full House, Yahtzee, Six/Seven of a Kind, Twin Triples). They still count as 1 for sums, upper boxes and straights. |
| Topsy | common | Once per turn, after any roll, turn one die to its opposite face (d6: 7 − value; variants: see `dice`). |
| Tinker | uncommon | Gain 1 chip at the start of each round. Your chip limit is +2. |
| Deep Pockets | uncommon | Your Pull limit is +1, and may exceed `limits.pull_max`. |
| Small Fry | uncommon | Your Ones, Twos and Threes boxes score ×2. |
| Ladder | uncommon | Your upper bonus needs 50 (not 63) and is worth 50. |
| Even Steven | common | +5 to a box whose committed dice are all even. |
| Odd Job | common | +5 to a box whose committed dice are all odd. |
| Pocket Money | uncommon | +1 per Action die when you score a box. |
| Couples | uncommon | Adds 2 **Pair** boxes: commit exactly a pair; score twice its sum. |
| Low Ball | common | Adds a **Low Ball** box: commit 5 dice totalling 10 or less; score 30. |
| Kinfolk | uncommon | +2 per pattern die in 3/4 of a Kind, Yahtzee, Six/Seven of a Kind, Twin Triples. |
| Big Family | common | Adds **Six of a Kind** (60) and **Seven of a Kind** (100) boxes. |
| Twin Triples | common | Adds a **Twin Triples** box: two different Three of a Kinds, e.g. 222-555; score 45. |
| Straight Shooter | common | +10 to Small, Large and Huge Straight. |
| Huge Straight | common | Adds a **Huge Straight** box: 1-2-3-4-5-6; score 50. |
| Long Run | uncommon | Adds a second Large Straight box. |

## Scoring
Categories: `categories`. Each round, fill one open box. Boxes left empty at game end score 0.
- **Upper (Ones–Sixes):** commit every die showing that number; score count × number. If you have no matching dice, you must scratch instead.
- **3 / 4 of a Kind, Chance:** commit the pattern (Chance: any 1 die) plus **kickers**: your highest other dice. You choose how many kickers, up to `limits.commit_max_sum` dice in total. Score the sum of committed dice. Kickers you don't commit become Action dice, so each pip is either points or bid.
- **Full House (3+2), Small Straight (4 in a row), Large Straight (5 in a row), Yahtzee (5+ alike), joker boxes:** commit exactly the pattern dice (Yahtzee: all matching); score per `categories`.
- **Twin Triples** needs two different values: 2-2-2-5-5-5 counts, 4-4-4-4-4-4 does not. A roll of 6 alike may fill Yahtzee or Six of a Kind (your choice).
- **Joker order:** start from the box's score, apply × jokers, then + jokers. + jokers only apply if the box scores more than 0 before jokers.
- **Upper bonus:** the total of your six upper boxes (after jokers) ≥ `upper_bonus.threshold` → +`upper_bonus.points`.

## End of game
After round `rounds`, total all boxes + bonus. Highest total wins; ties share the win.

## Solo
Same rules, no contest on the Action board. Beat your best score.

## Open variants (sim sweeps, not yet rules)
**Direct purchase** (`shop_mode` = purchase; there is no Shop space). Buying is a third kind of Action turn:
- **Buy** (once per round): pick a joker from the row and spend dice from your hand whose pip total is ≥ its cost. Spent dice go to Staging at Return like other Action dice. Refill the row at once. Your other dice stay in hand for later turns.
Comparison variant `purchase_pay` = all: buying spends all dice in your hand.

**Card bidding** (`shop_mode` = cards): no Shop space; each card in the shop row is its own space. Place a stack on a card (bid ≥ its cost; bump as usual). After placement, each card goes to the player holding it.

**Jokers-only board** (`board` = jokers_only; user variant). The board is the shop row plus the Turn order and Face chip spaces. Add a die, Remove a die and Upgrade Pull become cards in the joker deck (`jokers_only`). The shop row has players + 2 cards, bid on by card bidding. **Consumables** (Gain High/Mid/Even/Odd Die, Trim = remove a die + 1 chip) resolve at once and are discarded, so they never use a joker slot. **Long Arms** (+1 Pull, cost 12) is a normal joker and takes a slot.

See `options` in `spec/game.yaml`: a single-buyer shop with bumping (`shop_mode` = bump), refilling the row after each buyer (`shop_refill`), different joker limits, no starting joker, price-free shop, free Pull, and baselines without the shop or the Action board.

---
**Play:** print-and-play `dist/pnp/` · web playtest (see `CLAUDE.md` › Commands) · Tabletop Simulator `dist/tts/`.
**Dev:** design process and repo layout in `CLAUDE.md`; iteration plans in `plans/`; rules history in `CHANGELOG.md`.

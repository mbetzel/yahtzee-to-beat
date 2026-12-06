# Dieabolical
Rules v0.4.0 — *prototype draft (plan 004). Numbers live in `spec/game.yaml`; this text references its keys.*

## Overview
Competitive Yahtzee where every die you roll has one of two jobs. Dice you **commit** to a scoring box score points. Dice you **don't** commit become workers that you bid on a shared Action board. There you grow your dice pool, roll more dice, cash in for points, pick your seat and buy **jokers**: unique cards that bend the rules for you alone. A joker might change a die, change how a box scores, or add a brand-new box such as Six of a Kind. Hunt for jokers that work together. Most points after 13 rounds wins.

```
 Staging (your board: Current | Next) --pull--> Rolls --committed dice--> Staging
          ^                                        |
          +---------- after resolving -- Action <--+ uncommitted dice
```

## Components
- Per player: 10 d6 (`components.d6_per_player`), player board (Current and Next columns, Pull track, joker area), score sheet column.
- Shared: central Action board with 5 spaces (Cash in, Add a die, Face chip, Remove a die, Upgrade Pull; Add a die and Face chip have a second slot at 3–4 players) and a shop row of 3 card slots (`shop.row`); 19 joker cards (`jokers`); supply of pre-made variant d6 (`dice`: high, mid, even, odd faces; `components.supply`); face chips.

## Setup
1. Each player: 5 d6 in **Current**, 5 d6 in **Next**, Pull marker at `setup.pull` (5). Random seat order.
2. **Starting joker** (`shop.start`): shuffle the jokers and deal each player `shop.start_deal` (2). Keep 1 and return the other. Shuffle all returned jokers into the deck.
3. Reveal `shop.row` (3) jokers into the shop row, left to right. The row is ordered by age: the leftmost card is the oldest, and new cards always enter at the right end.

## Round (×`rounds`)
### 1. Roll — all players at once
1. **Pull.** Take dice from your Current up to your Pull limit; you choose which. If Current empties before you finish, move all of Next into Current and keep pulling. If you run out of dice, roll what you have.
2. **Roll** Yahtzee-style: up to `rolls_per_turn` rolls, holding any dice between rolls.
3. **Chips (optional).** Spend any face chips: each changes one die's value by +1 or −1, never outside that die's printed range (lowest to highest face).
4. **Score.** Fill exactly one open box that your dice can score (see Scoring) and commit the dice it uses. Committed dice go to Staging. All other rolled dice are your **Action dice**.
   **Scratch** (write 0 in an open box, commit nothing) only if no open box can score. Then all your rolled dice go to Staging: you have no Action dice this round. The **Scrapper** joker changes this (`scratch`).

### 2. Action — in turn order, several laps
Your Action dice start in your hand. Go around in turn order. On your turn, do **one**:
- **Place** one or more of your dice from hand on **one** space. Your **bid** there = their pip total. It must meet the space's minimum.
- **Pass:** you are out for this round; dice still in hand go to Staging at Return.
Players who have passed or have no dice in hand are skipped. The phase ends when every player has passed or has no dice in hand.
- **Several spaces:** you may hold any number of different spaces in a round, but only **one stack per space** (you can't place on a space you already hold or add dice to it). Each slot of a 2-slot space is a separate space; you may hold only one of them.
- **Occupied space:** your bid must be **strictly higher** than the bid there. The outbid dice go back to their owner's hand; that player takes the next turn (even after passing) and may place them or pass.
- **Cash in** is shared: everyone may hold one stack there and nobody is bumped from it.

| Space | Effect |
|---|---|
| **Cash in** | Shared. Score half your bid here (rounded down) as bonus points. Then the players here pick their seats for next round, highest bid first (ties keep current order). Everyone else fills the remaining seats in current order. |
| Add a die | Take one die type from the supply (plain d6 or a variant in `dice`); put it in your Next. A type is gone when its supply runs out. |
| Face chip | Gain 1 chip (hold at most `limits.chips_max`). |
| Remove a die | After Return, remove any one of your Staging dice (Current or Next) to the supply, then gain 1 chip. You must keep at least `limits.pool_min` dice. |
| Upgrade Pull | Pull limit +1. Needs a bid of at least `spaces.upgrade_pull.min_bid` (14). You can't place here once your Pull is at your Pull max (`limits.pull_max`: 7; 8 with Deep Pockets). |
| **Shop row cards** | Each face-up joker in the row is its own space. To place on a card, your bid must be at least its cost (and higher than any bid already there). |

### 3. Return
1. **Resolve spaces:** Cash in (points, then seats); Add a die; Face chip; Upgrade Pull; then each shop card goes to the player holding it, left to right (see Jokers).
2. Every player's Action dice go to Staging. Then resolve Remove a die.
   **Staging rule (all returning dice):** put them in **Next**. Whenever Current is empty, move all of Next into Current. (Next only moves to Current during a Pull or right after Return.)
3. **Shop refresh:** fill empty row slots from the deck. If nobody took a card this round, discard the oldest (leftmost) card and reveal a new one. If the deck is empty, shuffle the discards to form a new deck; if there are still not enough cards, leave the slots empty.

## Jokers
- Every joker is unique (one copy). Jokers you hold are face up; their effects apply only to you.
- You may hold at most `shop.jokers_max` jokers (4; 3 in a 4-player game). When you take a card at the limit, first discard one of yours, or decline it (it stays in the row).
- **Cost:** printed on each joker (`jokers.*.cost`; common 5, uncommon 9).
- **Joker boxes.** Some jokers add boxes. They are open boxes like any other, but there are still only 13 rounds, so each one you fill leaves some other box empty. Record a joker box on a blank Joker row of your score sheet (`score_sheet.joker_rows`, 4; a second Large Straight uses one too). If you discard the joker, you lose its unfilled boxes; filled ones stay.
- Full list: `jokers` in `spec/game.yaml`.

| Joker | Tier | Effect |
|---|---|---|
| Second Wind | common | You get 4 rolls per turn. |
| Wild Ones | common | Your dice showing 1 are wild in "of a kind" boxes (Pair, 3/4 of a Kind, Full House, Yahtzee, Six/Seven of a Kind, Twin Triples): each copies a face of the pattern and **scores as that face**. Everywhere else they are 1s. |
| Topsy | common | Once per turn, after any roll, turn one die to its opposite face (d6: 7 − value; variants: see `dice`). |
| Tinker | uncommon | Gain 1 chip at the start of each Roll phase. Your chip limit is +2. |
| Deep Pockets | uncommon | Your Upgrade Pull bids need 3 less. Your Pull max is +1. If you lose this card, lower your Pull to your Pull max. |
| Small Fry | uncommon | Your Ones, Twos and Threes boxes score ×2. |
| Ladder | uncommon | Your upper bonus needs 50 (not 63) and is worth 50 (replaces the normal bonus). |
| Even Steven | common | +2 to a box whose committed dice are all even. |
| Odd Job | common | +2 to a box whose committed dice are all odd. |
| Pocket Money | uncommon | When you score a box: +1 per 2 Action dice (round down). |
| Couples | uncommon | Adds a **Pair** box: commit exactly a pair; score twice its sum. |
| Low Ball | common | Adds a **Low Ball** box: commit 5 dice totalling 10 or less; score 30. |
| Kinfolk | uncommon | +2 per pattern die in 3/4 of a Kind, Yahtzee, Six/Seven of a Kind, Twin Triples. |
| Big Family | common | Adds **Six of a Kind** (60) and **Seven of a Kind** (100) boxes. Your Yahtzee scores +10. |
| Twin Triples | common | Adds a **Twin Triples** box: two different Three of a Kinds, e.g. 222-555; score 45. |
| Straight Shooter | uncommon | +10 to Small, Large and Huge Straight. |
| Huge Straight | common | Adds a **Huge Straight** box: 1-2-3-4-5-6; score 50. |
| Long Run | common | Adds a second Large Straight box. |
| Scrapper | uncommon | You may scratch even when a box could score. Whenever you scratch, up to 3 of your rolled dice (your choice) become Action dice; the rest go to Staging. |

## Scoring
Categories: `categories`. Each round, fill one open box. Boxes left empty at game end score 0.
- **Upper (Ones–Sixes):** commit every die showing that number; score count × number. If you have no matching dice, you can't choose that box.
- **3 / 4 of a Kind, Chance:** commit the pattern (Chance: any 1 die of your choice) plus **kickers**: your highest other dice. You choose how many kickers, up to `limits.commit_max_sum` dice in total. Score the sum of committed dice. Kickers you don't commit become Action dice, so each pip is either points or bid.
- **Full House (3+2), Small Straight (4 in a row), Large Straight (5 in a row), Yahtzee (5+ alike), joker boxes:** commit exactly the pattern dice (Yahtzee, Six and Seven of a Kind: all matching dice); score per `categories`.
- **Six / Seven of a Kind** = 6+ / 7+ alike. **Twin Triples** needs two different values: 2-2-2-5-5-5 counts, 4-4-4-4-4-4 does not. A roll of 6 alike may fill Yahtzee or Six of a Kind (your choice).
- **Joker order:** start from the box's score, apply × jokers, then + jokers. + jokers only apply if the box scores more than 0 before jokers.
- **Upper bonus:** the total of your six upper boxes (after jokers) ≥ `upper_bonus.threshold` → +`upper_bonus.points`.

## Clarifications
- **Wild Ones:** in a kind box, any committed 1 may copy a face that at least one committed non-1 die shows in the pattern, and then scores as that face (3 of a Kind 6-6-1-1-4 = five dice: 6-6-6-6 + 4 = 28). A pattern needs at least one natural die of the copied face; 1-1-1 alone is three 1s. Wild 1s are pattern dice (Kinfolk counts them; 5+/6+/7+ alike commit every 1). Upper boxes, straights, Chance and Low Ball count 1s as 1.
- **Deep Pockets:** if you discard or lose it while your Pull is above your Pull max, lower your Pull to your Pull max.
- **Scrapper:** applies to every scratch, including a forced zero. The dice you keep are your Action dice for the round.
- **Chips and Topsy on variant dice:** a chip may move a die to a value not printed on it (within its lowest–highest face). Topsy on such a die flips it to the mirror value about the midpoint of its faces.
- **Tinker** gives its chip at the start of your Roll phase.
- **Add a die** may take a plain d6 from the supply as well as a variant. **Remove a die** returns the die to the supply.
- **Seat pick:** when only one seat is left, it is assigned automatically.

## End of game
After round `rounds`, total all boxes + bonus. Highest total wins; ties share the win.

## Solo
Same rules, no contest on the Action board. Beat your best score.

## Variant: Jokers-only board
(`board` = jokers_only; user variant.) The board is the shop row plus Cash in and Face chip. There are no Add a die, Remove a die or Upgrade Pull spaces; those effects come from cards (`jokers_only`).
- The shop row has players + 2 cards (`jokers_only.row`). Each card is its own space, as above.
- **Consumables** are shuffled into the deck: Gain High / Mid / Even / Odd Die, Trim ×2 (remove one of your dice, gain 1 chip) and **Long Arms** ×2 (Pull +1; its cost is your Upgrade Pull minimum, 14, or 11 with Deep Pockets). You can't place on Long Arms once your Pull is at its max. A consumable resolves when you take it and is then discarded, so it never uses a joker slot and can come back after a reshuffle.

## Sim comparisons (not rules)
`options` in `spec/game.yaml` lists what plan 004 simulates: Scrapper keeping ≤2 (`scrapper_keep`), Deep Pockets discount 2 or 4 (`dp_discount`), a 4-card shop row at 4 players (`shop_row_4p`), 3 Long Arms on the Jokers-only board (`long_arms_copies`), plain d6 only or two variant types (`dice_set`), an Upgrade Pull minimum of 16 (`pull_min_bid`, only if 14 lets Pull become everyone's opener), and baselines without jokers or without the Action board. Plan 004 also re-decides whether the variant dice stay.

---
**Play:** print-and-play `dist/pnp/` · web playtest (see `CLAUDE.md` › Commands) · Tabletop Simulator `dist/tts/`.
**Dev:** design process and repo layout in `CLAUDE.md`; iteration plans in `plans/`; rules history in `CHANGELOG.md`.

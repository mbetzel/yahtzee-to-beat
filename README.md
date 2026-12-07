# Dieabolical
Rules v0.5.0 — *playtest draft (plan 005). Numbers live in `spec/game.yaml`; this text references its keys.*

## Overview
Competitive Yahtzee where every die you roll has one of two jobs. Dice you **commit** to a scoring box score points. Dice you **don't** commit become workers that you bid on a shared Action board. There you gain more dice, cash in for points, pick your seat and buy **jokers**: unique cards that bend the rules for you alone. A joker might change a die, change how a box scores, or add a brand-new box such as Six of a Kind. Hunt for jokers that work together. Most points after 13 rounds wins.

```
 Roll all your dice --committed dice--> score a box
        ^                |
        |                +--uncommitted dice--> Action board (bid)
        +---------- all dice come back at Return
```

## Components
- Per player: 8 d6 (`components.d6_per_player`: 5 to start + 3 in reserve), player board (dice reserve, joker area), score sheet column.
- Shared: central Action board with 3 spaces (Cash in, Face chip, Gain a die; Face chip has a second slot at 3–4 players) and a shop row of 3 card slots (`shop.row`); 19 joker cards (`jokers`); 12 face chips (`components.supply.chips`); 4 seat tiles (`components.seat_tiles`, 1–4: turn order).

## Setup
1. Each player: `setup.dice` (5) d6 in front of you, the other 3 in your reserve. Random seat order.
2. **Starting joker** (`shop.start`): shuffle the jokers and deal each player `shop.start_deal` (2). Keep 1 and return the other. Shuffle all returned jokers into the deck.
3. Reveal `shop.row` (3) jokers into the shop row, left to right. The row is ordered by age: the leftmost card is the oldest, and new cards always enter at the right end.

## Round (×`rounds`)
### 1. Roll — all players at once
1. **Roll** every die you own, Yahtzee-style: up to `rolls_per_turn` (3) rolls, holding any dice between rolls.
2. **Chips (optional).** Spend any face chips: each changes one die's value by +1 or −1 (never below 1 or above 6).
3. **Score.** Fill exactly one open box that your dice can score (see Scoring) and commit the dice it uses. Committed dice are set aside. All other rolled dice are your **Action dice**.
   **Scratch** (write 0 in an open box, commit nothing) only if no open box can score. Then you have no Action dice this round. **Silver Lining** changes this.

### 2. Action — in turn order, several laps
Your Action dice start in your hand. Go around in turn order. On your turn, do **one**:
- **Place** one or more of your dice from hand on **one** space. Your **bid** there = their pip total. It must meet the space's minimum.
- **Pass:** you are out for this round; dice still in hand come back at Return.
Players who have passed or have no dice in hand are skipped. The phase ends when every player has passed or has no dice in hand.
- **Several spaces:** you may hold any number of different spaces in a round, but only **one stack per space** (you can't place on a space you already hold or add dice to it). Each slot of a 2-slot space is a separate space; you may hold only one of them.
- **Occupied space:** your bid must be **strictly higher** than the bid there. The outbid dice go back to their owner's hand; that player takes the next turn (even after passing) and may place them or pass.
- **Cash in** is shared: everyone may hold one stack there and nobody is bumped from it.

| Space | Effect |
|---|---|
| **Cash in** | Shared. Score half your bid here (rounded down) as bonus points. Then the players here pick their seats for next round, highest bid first (ties keep current order). Everyone else fills the remaining seats in current order. |
| Face chip | Gain `spaces.face_chip.gain` (1) chip (hold at most `limits.chips_max`: 3). |
| Gain a die | Take a die from your reserve; you roll it from next round on. Needs a bid of at least `spaces.gain_die.min_bid` (14). You can't place here once you own your dice max (`limits.dice_max`: 7; 8 with Deep Pockets). |
| **Shop row cards** | Each face-up joker in the row is its own space. To place on a card, your bid must be at least its cost (and higher than any bid already there). |

### 3. Return
1. **Resolve spaces:** Cash in (points, then seats); Face chip; Gain a die; then each shop card goes to the player holding it, left to right (see Jokers).
2. All dice come back to their owners.
3. **Shop refresh:** fill empty row slots from the deck. If nobody took a card this round, discard the oldest (leftmost) card and reveal a new one. If the deck is empty, shuffle the discards to form a new deck; if there are still not enough cards, leave the slots empty.

## Jokers
- Every joker is unique (one copy). Jokers you hold are face up; their effects apply only to you.
- You may hold at most `shop.jokers_max` jokers (4; 3 in a 4-player game). When you take a card at the limit, first discard one of yours, or decline it (it stays in the row).
- **Cost:** printed on each joker (`jokers.*.cost`; common 5, uncommon 9).
- **Joker boxes.** Some jokers add boxes. They are open boxes like any other, but there are still only 13 rounds, so each one you fill leaves some other box empty. Record a joker box on a blank Joker row of your score sheet (`score_sheet.joker_rows`, 6; a second Large Straight uses one too). If you discard the joker, you lose its unfilled boxes; filled ones stay.
- **Double-duty dice.** Two Pair and Low Ball send some committed dice to the Action board too: those dice score the box **and** are Action dice this round.
- Full list: `jokers` in `spec/game.yaml`.

| Joker | Tier | Effect |
|---|---|---|
| Loophole | common | **Once:** when you score, you may score your dice by the rule of any box on your sheet (open or filled) and write the result in a **different** open box. Then discard Loophole. |
| Wild Ones | common | Your dice showing 1 are wild in "of a kind" boxes (3/4 of a Kind, Full House, Yahtzee, Two Pair, Six/Seven of a Kind, Twin Triples): each copies a face of the pattern and **scores as that face**. Everywhere else they are 1s. |
| Topsy | common | Once per turn, after any roll, turn one die to its opposite face (7 − value). |
| Tinker | uncommon | Gain 1 chip at the start of each Roll phase. Each chip you spend changes one die by 1 **or 2**, up or down (still 1–6). |
| Deep Pockets | uncommon | Your Gain a die bids need 3 less. Your dice max is +1. If you lose this card, return dice above your dice max to your reserve. |
| Small Fry | uncommon | Your Ones, Twos and Threes boxes score ×2. |
| Ladder | uncommon | Your upper bonus needs 50 (not 63) and is worth 50 (replaces the normal bonus). |
| Even Steven | common | +2 to a box whose committed dice are all even. |
| Odd Job | common | +2 to a box whose committed dice are all odd. |
| Pocket Money | uncommon | When you score a box: +1 per 2 Action dice (round down). |
| Couples | uncommon | Adds a **Two Pair** box: commit two pairs of different numbers; score twice the higher pair. The lower pair also becomes Action dice. |
| Low Ball | common | Adds a **Low Ball** box: commit 5 dice totalling 10 or less; score 30. The committed dice also become Action dice. |
| Kinfolk | uncommon | +2 per pattern die in 3/4 of a Kind, Yahtzee, Six/Seven of a Kind, Twin Triples. |
| Big Family | common | Adds **Six of a Kind** (60) and **Seven of a Kind** (100) boxes. Your Yahtzee scores +10. |
| Twin Triples | common | Adds a **Twin Triples** box: two different Three of a Kinds, e.g. 222-555; score 45. |
| Straight Shooter | uncommon | +10 to Small, Large and Huge Straight. |
| Huge Straight | common | Adds a **Huge Straight** box: 1-2-3-4-5-6; score 50. |
| Long Run | common | Adds a second Large Straight box. |
| Silver Lining | common | Whenever you scratch, up to 3 of your rolled dice (your choice) become Action dice. At game end, if you hold this card, score +10 (`jokers.silver_lining.effect.end_per_zero`) for each 0 on your score sheet. |

## Scoring
Categories: `categories`. Each round, fill one open box. Boxes left empty at game end score 0.
- **Upper (Ones–Sixes):** commit every die showing that number; score count × number. If you have no matching dice, you can't choose that box.
- **3 / 4 of a Kind, Chance:** commit the pattern (Chance: any 1 die of your choice) plus **kickers**: your highest other dice. You choose how many kickers, up to `limits.commit_max_sum` dice in total. Score the sum of committed dice. Kickers you don't commit become Action dice, so each pip is either points or bid.
- **Full House (3+2), Small Straight (4 in a row), Large Straight (5 in a row), Yahtzee (5+ alike), joker boxes:** commit exactly the pattern dice (Yahtzee, Six and Seven of a Kind: all matching dice); score per `categories`.
- **Six / Seven of a Kind** = 6+ / 7+ alike. **Twin Triples** and **Two Pair** need different values: 2-2-2-5-5-5 is Twin Triples and 3-3-6-6 is Two Pair; 4-4-4-4-4-4 is neither. A roll of 6 alike may fill Yahtzee or Six of a Kind (your choice).
- **Joker order:** start from the box's score, apply × jokers, then + jokers. + jokers only apply if the box scores more than 0 before jokers.
- **Upper bonus:** the total of your six upper boxes (after jokers) ≥ `upper_bonus.threshold` → +`upper_bonus.points`. An upper box filled with Loophole counts 0 toward it.

## Clarifications
- **Loophole:**
  - *Borrowed rule:* any box on your sheet, including boxes from jokers you hold, open or filled (e.g. a second Yahtzee scores 50 in your Full House box).
  - *Where it goes:* any different open box, joker boxes included. If you write it in Ones–Sixes, that box counts 0 toward the upper bonus (mark it).
  - *Score:* exactly as if you filled the borrowed box. Jokers tied to that box apply (Straight Shooter, Kinfolk, Small Fry, Big Family's +10); Even Steven, Odd Job and Pocket Money apply as usual. Jokers tied to the box you write in do not. Committed and Action dice follow the borrowed rule (borrowing Two Pair still sends its lower pair to the Action board).
  - *Never required:* whether you must scratch is judged without Loophole, but you may use Loophole instead of scratching. Discarded Loophole goes to the discard pile like any card and may come back.
- **Wild Ones:** in a kind box, any committed 1 may copy a face that at least one committed non-1 die shows in the pattern, and then scores as that face (3 of a Kind 6-6-1-1-4 = five dice: 6-6-6-6 + 4 = 28; Two Pair 6-1-3-3 = 6-6 and 3-3). A pattern needs at least one natural die of the copied face; 1-1-1 alone is three 1s. Wild 1s are pattern dice (Kinfolk counts them; 5+/6+/7+ alike commit every 1). Upper boxes, straights, Chance and Low Ball count 1s as 1.
- **Silver Lining:** "each 0" means each box where you wrote 0 (a scratch), including ones from before you got the card. Empty boxes do not count. The bonus goes on the Silver Lining row of your score sheet; it never counts toward the upper bonus.
- **Tinker:** gives its chip at the start of your Roll phase. One chip moves one die by 1 or 2; it can't be split between dice.
- **Two Pair:** score = 2 × the higher pair's total (5-5 and 2-2 → 20; max 24). With three pairs, commit any two of them. A Full House holds a Two Pair (3-3-3-5-5 → commit 3-3-5-5 → 20). "Lower pair" = the pair of the lower number; it is committed (Even Steven / Odd Job see it) and then also becomes Action dice.
- **Double-duty dice** count as Action dice for everything, including Pocket Money.
- **Deep Pockets:** if you discard or lose it while you own more dice than your dice max, return the extra die to your reserve.
- **Seat pick:** when only one seat is left, it is assigned automatically.

## End of game
After round `rounds`, total all boxes + bonuses (upper bonus, Cash in points, Silver Lining). Highest total wins; ties share the win.

## Solo
Same rules, no contest on the Action board. Beat your best score.

## Variant: Jokers-only board
(`board` = jokers_only; user variant.) The board is the shop row plus Cash in and Face chip. There is no Gain a die space; extra dice come from cards (`jokers_only`).
- The shop row has players + 2 cards (`jokers_only.row`). Each card is its own space, as above.
- **Long Arms** ×2 (a consumable, shuffled into the deck): gain a die from your reserve; its cost is your Gain a die minimum, 14, or 11 with Deep Pockets. You can't place on Long Arms once you own your dice max. It resolves when you take it and is then discarded, so it never uses a joker slot and can come back after a reshuffle.

## Sim comparisons (not rules)
`options` in `spec/game.yaml` lists what plan 005 simulates: Tinker with no chip limit instead of the 2-step chip (`tinker`), Silver Lining at 5 or 15 per 0 (`silver_lining_x`), and baselines without jokers or without the Action board. `long_arms_copies` and `die_min_bid` 16 stay listed for later probes.

---
**Play:** print-and-play `dist/pnp/` · web playtest (see `CLAUDE.md` › Commands) · Tabletop Simulator `dist/tts/`.
**Dev:** design process and repo layout in `CLAUDE.md`; iteration plans in `plans/`; rules history in `CHANGELOG.md`.

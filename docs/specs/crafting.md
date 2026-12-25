# Crafting worth using (MF12.S5)

- **Status:** Approved (owner, 2026-12-25, round `spec-approval-crafting-1`: every recommendation, no veto, no change).
- **Planned in:** D-237 (10); evidence F24, F68 and F104 in `docs/playtests/2026-12-25-blind-numbers.md`. **Decisions:** D-238.
- Every number is a first guess (Assumed). MF9.S5 has rebalanced the fights since, and the table under Measured held; the build takes the ladders and damage as they stand then.
- **Spoilers:** the owner is shown no item names. The two new items are named here only.
- **Words:** a *step* is one of the ten better weapons and armours of D-230, five in each *ladder*; a character's *place* is how many steps their best weapon or armour equals or beats (`gear._place`). A *deed* pays a step: an elite beaten or settled, a rift floor cleared, a bounty paid. The *four gear trades* are smith, leatherworker, tailor and enchanter. A *finder* is anyone else.

## Problem

"Smith for 126 turns and I still have not made a thing" (F104). In 215 turns the smith never used `craft`. Why, from the code and the save:

1. **No materials.** Only the four gathering professions can gather. Common materials may be bought (`world/economy.md`), but only if the narrator thinks of it, three a turn, and nothing tells the player.
2. **Nothing worth making.** A smith's first recipe is the weapon every character starts with. The better sword needs smith level 5: 500 profession XP, nine pieces at 60 each. By then one has been found.
3. **No way to improve a piece.** So the narrator used a plain check and swapped the item by hand. One such try failed and destroyed the material they had fought for (F68).
4. **Beasts leave junk.** Four materials (two of them common drops) say "No profession uses it yet" (F24), and only foes with a kind in `foes.yaml` leave any material at all.

## Goals

- A crafter in a town with coin can always make something, from the first session.
- The four gear trades make their own steps: a little sooner than others find them, on the piece they choose, never above the best of their tier.
- What beaten foes leave is used by six of the eight crafting professions. The jeweller and the scribe can only sell it.
- A failed improvement costs time and common materials, never the rare part or the piece.

## Non-goals

- New recipes, new gear names, Tier 3 gear, weapons found in other shapes (D-230 (7)), profession evolutions, gathering for crafters, a crafting screen or button.
- What the 4 gatherers and 3 service professions do. They find finished gear as now.
- Taking a rare part to somebody else's forge.

## Design

### Buying as you work (S5b)

- In a board town (`jobs.town_of`), `craft` buys what the pack lacks, at list price, in one `currency_changed` before the roll, and says so ("bought 2 iron ore, 1 sp"). No limit a day.
- **What a town has:** a new list `town_materials` in `crafts.yaml`: `healing_herbs`, `iron_ore`, `silver_ore`, `raw_hide`, `game_meat`, `fresh_fish`, `linen`, `ink_vellum`, and `stairglass`, without which an enchanter has no first recipe (Assumed: the Tallyhouse lists it). S5c adds `salvage`. Anything else must be in the pack, a recipe's sword or shirt too.
- Too little coin, or something no town has: refused before the roll, naming what is missing and the price. Away from a board town: from the pack, as today.
- `professions.recipe_for` is what refuses today, for `craft` and for a week (D-178). It learns to count what can be bought. A week's price (`Choice.cost`) includes its first try's materials, and the week's own pay may cover them; its second try buys again, or is skipped if the purse is short.
- **A failure loses the cheapest materials first.** Today it takes them in the recipe's order, so a failed enchanting can destroy the sword itself. What a success at a cost wastes is likewise the cheapest material, never a weapon or armour.
- **Traders pay half the list price** for goods and materials. Shards already work so; for items no rule says it. It is a line in the price list the narrator gets, and on the card of a material no recipe uses, in place of "No profession uses it yet".

### Salvage and rare parts (S5c)

| Id | Name | Comes from | For |
|---|---|---|---|
| `salvage` | Salvage | a beaten foe's hide, shell, bone or metal; 1 sp in a town | improving gear, and fine tonics and meals |
| `rare_part` | Rare part | a deed, when a step is due, for the four gear trades | improving gear; one part, one step |

The narrator says what the thing is (a claw, a buckled plate). Both are kind `material`, Tier 1. `salvage` is common, 100 cp. `rare_part` is rare, 0 cp, so `_adjust_inventory` never hands one out. A Reckoning, which takes what is carried, leaves it: its step is already spent.

**Salvage** comes after a won fight, to the eight crafting professions only, so nobody else's loot moves. For each foe brought down (not talked round, not a companion's extra foe) one roll at `foe_drop_percent` (50) pays the foe's tier in salvage, at least 1. `victory_loot` rolls it after everything else it rolls. The two drops no recipe uses count as 1 salvage each and are spent first (`counts_as_salvage: [rat_pelt, crawler_plate]` in `crafts.yaml`).

**Rare parts take the place of finds.** There is one clock, the one gear has (`gear_step`):

- `trades.<id>.works` in `crafts.yaml` says what a trade improves: smith and enchanter weapon and armour, leatherworker and tailor armour.
- When a deed comes, `gear.find` first asks whether a part is due: the character holds none, 2 levels have passed since the last step (`part_every_levels: 2`; the first is at Level 2), and a kind the trade works has a step left for their tier. Then the deed pays a `rare_part` and sets `gear_step`.
- Otherwise it asks for a finished find as now, 3 levels after the last step. For the four gear trades it is never of a kind their parts pay for, also not while they hold one.
- A character who loses something by wearing armour (`gear._no_armour`) gets no parts for armour. A smith like that gets parts for weapon steps, and finds armour only when no weapon step is left, as now; a leatherworker or tailor like that finds everything as now.
- **Only one part is held at a time.** While it waits, no other comes, so at most one can be carried into Tier 2, where it works on a Tier 2 step.
- Using a part does not move the clock again. Buying a step, or making one by a recipe, still does (D-230).
- `gear.told` tells the narrator of a part too.

This amends D-230: for the four gear trades a step comes every two levels, as a part.

### Improving a piece (S5c)

`craft` takes two more ids, `improve_weapon` and `improve_armour`. They stand beside the recipes in `_trade_view`, a week's trade list ("Improve your Hand axe") and the refusals.

- **Costs:** 1 `rare_part`, 3 salvage for a Tier 1 step or 6 for a Tier 2 step (a town sells what is missing), and 8 hours. No profession level is needed.
- **The step** is `gear._above(state, data, kind)`: the next one above the best the character owns, never below their tier's first nor above their tier. None left: refused before anything is spent.
- **The piece** is the one in use, else the best one carried. It becomes the step's own item and keeps its name: the old item leaves, the step's item comes, in use if the old one was. `GameState.own_names: dict[str, str]` (item id to name) holds the name. So a hand axe that becomes the first step has the sword's numbers and is still called "Hand axe". The player may give it a new name as they work (`name` in `craft`, up to 40 characters, the player's words only).
- An Oath's weapon or shield is never the piece. With no other of that kind, or with none at all, the step's item is made new, into the pack.
- One named copy an item id. A recipe that uses up a weapon or armour never takes the named copy. Selling or losing one takes a copy without a name first; the name goes with the last.
- **The roll:** the trade's check, Routine, at the step's tier, with everything a recipe's check gets.

| Result | What happens |
|---|---|
| Triumph | The piece is improved, and no salvage is used up |
| Success | The piece is improved |
| Success at a cost | The piece is improved, and 1 more salvage goes if there is one |
| Failure | Nothing is made. Half the salvage (rounded down) and the 8 hours are lost. The rare part and the piece are safe |

- **Pays** 40 + 20 x the step's number in its ladder (1 to 5) profession XP; a third on a failure.
- The Talent Sure Hands (`no_waste`) saves the salvage on a failure. With Master for a Day the call is refused, because it would add nothing.

### Fine tonics and meals (S5c)

With `salvage: true` in the call, a recipe for a **consumable** takes 2 salvage more, and a Success makes the fine version, as a Triumph does. Success at a cost makes the plain one. A Triumph gives the 2 back; a failure loses 1 of them besides what the recipe loses. Refused where the fine version is rare, and with Master for a Day, which already does this. Charms, weapons and armour stay out: a fine charm sells for many times what it costs.

### What the player sees

Words only: no new control on the page, so no mock-up.

- Finding a rare part says what it can do now: "Rare part. With it you can improve your Hand axe (damage 5 to 10) or your Hide vest (each attack does 2 HP less, not 1)." With one kind to improve, or no piece, it names that one, or what would be made.
- The card of the profession, of salvage and of a rare part says how to use them, what is in the pack and what a town charges for the rest.
- The narrator's brief gets one line while something can be improved now; one suggested action may offer it. The tool text and the play skill say that making or improving is always `craft`, never `request_check` with the pack changed by hand.

## Measured

`/mnt/project-files/pantheon-plan/tools/crafting/` (throwaway, output in `walk-400.txt`), rules of `main` on 2026-12-25. Run again after MF9.S5 (`walk-400-after-s5.txt`, rules 2026.12.162): every win rate in this table came out the same. 400 fights a row, standard error up to 2.5 points: two standard foes and a minion of the character's tier. "Crafter" makes every step the level it is due, always on the lower ladder (a tie to armour); "armour first" and "weapon first" spend every part on that kind while a step is left. Wins in %:

| Level | Finder | Crafter | Armour first | Weapon first |
|---|---|---|---|---|
| 2 | 55.5 | 55.5 | 55.5 | 50.5 |
| 4 | 67.8 | 71.5 | 80.0 | 63.8 |
| 6 | 94.5 | 96.5 | 96.5 | 95.0 |
| 8 | 98.2 | 98.2 | 98.2 | 98.2 |
| 11 | 66.0 | 73.5 | 73.5 | 66.0 |
| 13 | 73.0 | 83.2 | 87.5 | 74.8 |
| 15 | 88.0 | 90.5 | 91.8 | 81.5 |
| 17 | 93.2 | 93.2 | 95.5 | 96.5 |
| 20 | 98.5 | 99.2 | 99.2 | 98.5 |

- **Steps by Level 20:** a finder has 7, a crafter 9 of the 10. The most a crafter leads by is 14.5 points, at Level 13. By Levels 8 and 20 the two are level. The best gear of a tier is the same for both.
- **The choice is real:** weapon first wins less against a group early on, but fells one elite sooner: at Level 2, 96.5 % in 3.6 turns against 85.8 % in 5.7.
- **The roll:** with the stats of a Level 2 smith (38, profession level 1) the piece is made 77 times in 100. A Hard check would be 57.
- **Salvage:** the three blind playtests brought down 13, 39 and 35 foes by Level 11, so about 6, 19 and 17 salvage at 50 % (one a foe). Four Tier 1 steps ask 12. A talker buys the rest, 6 sp at most.
- **Deeds are rare early:** in those runs the first deed that pays a step came at Level 3 to 5, so real steps come later than this table for both.
- **Not measured:** how Tier 2 feels with real foes, other affinities, and a player who also buys gear.
- **Money, calculated:** at half the list price and with a character of average stats, no recipe a town can supply earns more than 9.8 sp a try, and that one takes 6 hours (`profit.py`). One recipe with rift materials earns 16.3. A Tier 1 bounty pays 5 to 30.

**A real case.** The numbers player's smith (deeds from their save): Level 3, a deed pays a rare part. In town they improve the axe: 3 salvage (2 from crawlers, 1 bought), the roll, damage 5 to 10, and it is still that axe. The next part is due at Level 5; the deed comes at Level 6. **Worst case:** the roll fails. They lose 1 salvage and a day's work, keep the part and the axe, buy 1 more salvage and try again next turn.

## Alternatives rejected

- **Parts on top of finds:** finished gear still turns up beside them. The Tier 1 steps are all there by about Level 5 (estimate), and every other profession is a mistake.
- **Same pace as finds, only the choice:** safest for balance, but a crafter would pay time, coin and a roll for what others get free.
- **Better recipes only:** they still need profession levels nobody reaches, and the piece the player cares about is replaced, not improved.
- **Crafters gather too:** it takes the gatherers' one trick, and costs a turn each time.
- **New numbers on the old item:** 11 modules read a weapon's or armour's numbers, and each would have to ask twice. Swapping the item and keeping the name leaves them alone.
- **Linings against one kind of foe:** a good use for beast parts, but a new fight rule in the middle of a rebalance. Worth another look later.

## Risks

- **Making and selling in a loop.** Up to 9.8 sp a try, a turn and 6 hours each time, below the middle of a bounty and with no experience for the character. Accepted; the play after S5b shows whether it happens.
- **A place that shows the step's name instead of the player's** → one helper for an item's shown name, and a test that searches the page, the cards, the Ledger and the brief for the old name.
- **A later change moves the ladders** (MF9.S5 did not) → the build reads them as data and measures again. If a crafter's best plan leads a finder by more than 15 points at any level, `part_every_levels` goes back to 3 and the owner is told.
- **The narrator is generous with prices** → the half-price rule is a line in its brief, not a check. The eval scene looks at it.
- **A character already playing** who has a gear trade gets parts from the next due step on. Nothing they own changes.

## Journeys and checks

- **J1** A Level 1 smith in a board town with coin and no ore makes a recipe: ore is bought, coin goes, the piece is made. With too little coin it is refused with the price. **Check:** engine tests, one for each of the eight crafting professions' first recipe, and one for a week.
- **J2** A failed enchanting of a sword loses glass, not the sword. **Check:** an engine test with a fixed roll.
- **J3** No material's card says "No profession uses it yet". **Check:** a test over every material.
- **J4** A smith 2 levels after their last step beats, or settles, an elite: a rare part, no finished gear. The next deed pays nothing while they hold it. **Check:** engine tests.
- **J5** Walks from Level 1 to 20, every step paid and made at once. Smith: 2, 4, 6, 8, 11, 13, 15, 17, 19. Leatherworker: armour at 2 and 4, weapons found at 7 and 10, armour at 12, 14 and 16, a weapon found at 19. Hunter: unchanged. **Check:** one test a walk.
- **J6** A hand axe improved at Level 2 is still called a hand axe and does the sword's damage on the card, in the preview and in the fight, also after a save and a load. **Check:** one test through all of them.
- **J7** A failed improvement keeps the part and the piece. **Check:** an engine test with a fixed roll.
- **J8** An alchemist with 2 salvage makes the fine tonic on a Success. **Check:** an engine test.
- **J9** The player types "I work the claw into my axe": the narrator calls `craft` with `improve_weapon`, no plain check. **Check:** one eval scene, read by a judge.
- Each slice also loads and plays a save made on the commit before it.

## Slices

### MF12.S5b Make something in any town
- **Built** 2026-12-25 (D-238 "S5b as built").
- **Tries:** make something in a town with an empty pack.
- **Covers:** "Buying as you work", the profession and material cards, the tool text and play skill for it. A `canon:` commit for `crafts.yaml` and the half price in `economy.md`. **Checks:** J1 to J3. **Waits on:** nothing.

### MF12.S5c Rare parts and improving a piece
- **Tries:** as a smith, beat or settle an elite and improve the weapon you carry.
- **Built** 2026-12-25 (D-238 "S5c as built").
- **Covers:** the rest. A `canon:` commit for the two items. **Checks:** J4 to J9, and the crafter's walk as rows of `scripts/balance_growth.py`, made from `walk.py`, held to the 15 points under Risks. **Waits on:** S5b.

Each moves `RULES_VERSION` and times the full test run (90 s).

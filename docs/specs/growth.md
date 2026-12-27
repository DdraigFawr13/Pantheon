# Growth: feeling stronger (MF9)

- **Status:** Approved 2026-12-25 (owner, in the project chat: "Do all as you recommend please", and round `questions-growth-1` with every recommendation picked and nothing vetoed).
- **Decisions:** D-222. Numbers marked (guess) are first guesses, tuned in S5.

## Problem

The owner, 2026-12-24: "One thing that alarms me is not feeling stronger throughout that time. Maybe we need to be giving more per level or maybe there isn't really much gear improvement to help feel stronger. Maybe it's also we need to move to monster hp instead of hits so we can scale spells and damage with levels and stats better".

Why ten levels feel like nothing today:

1. **Foe attacks grow with the character.** `combat.yaml` sets them as a percent of the character's own max HP (strike 15, heavy 30), so more max HP is worth nothing in a fight.
2. **Damage never grows.** A success lands 1 hit and a triumph 2, at every level. A foe has 1, 2 or 3 hits at every tier.
3. **Odds barely move.** Five stat points are 1 more chance in 100 (`stat_edge`).
4. **Gear works, but is not found.** Every item is Tier 1. A standard foe drops a dagger at 8 % a roll, an elite a sword at 8 % and a chain shirt at 4 %; no other foe, cache or rift table holds a weapon or armour, and a foe settled by talk leaves no body.

In the blind playtest (254 turns, Level 1 to 11) Presence went from 33 to 57 and max HP from 58 to 162. The tester never wore anything better than the starting dagger, and wore no armour.

## Measured

400 simulated fights a row (standard error up to 2.5 points); one Song attack skill, guard on heavy blows, a dagger, the tester's own stats. Scripts: `/mnt/project-files/pantheon-plan/tools/growth/grow.py` and `g2.py` (throwaway). "S1" is this spec's S1 alone, "S3" is S1 and S3, with the numbers below. Wins in %, turns in brackets:

| Fight | Level | Today | S1 | S3 |
|---|---|---|---|---|
| Standard + 2 minions, Tier 1 | 1 | 55.8 (7.0) | 55.8 (7.0) | 55.8 (7.0) |
| | 5 | 61.2 | 84.0 (8.8) | 84.0 (8.8) |
| | 10 | 65.5 (7.2) | 96.5 (9.4) | 98.2 (7.1) |
| The same, Tier 2 | 11 | 60.8 | 60.8 | 60.8 |
| | 15 | 64.0 | 74.8 | 74.8 |
| | 20 | 67.8 | 88.2 | 88.2 |
| Elite, Tier 1 | 1 | 76.5 | 76.5 (5.5) | 76.5 (5.5) |
| | 5 | 80.8 | 96.2 (5.9) | 98.5 (4.0) |
| | 10 | 85.2 | 99.8 (5.5) | 99.8 (3.8) |
| One Tier 2 standard foe | 5 | 89.0 (3.7) | 83.0 (3.5) | 68.8 (4.9) |
| | 10 | 92.5 (3.6) | 96.2 (3.6) | 96.2 (3.6) |

- Most of the extra wins come from S1. S3 shortens fights, shows growth and lets stats, spells and weapons scale.
- The try shown on the form (38 HP a hit, blows sized on 66 HP) had elites harder at Level 1 (76.5 to 63.2). The smaller sizes below remove that: Level 1 plays as today.
- Gear today, Level 10, standard + 2 minions: dagger 65.5, sword 69.8, sword and chain shirt 88.2.
- **Known weakness:** blows come in steps. Against a foe of 64 HP, damage 40 and 60 both take two blows. The foe's bar still shows the difference, and what is left over helps a companion or a burn finish it. S5 checks it.

## Goals

- The same Tier 1 fight goes from about 56 % wins at Level 1 to at least 90 % at Level 10, and Tier 2 starts hard again.
- Level 1 plays as today (within 3 points) for the measured character, who has 60 max HP. From now on Vigor counts from the start: with 46 HP a strike takes 9, not 7; with 80 HP it takes 9, not 12.
- Every level-up shows max HP and damage going up, and what a strike takes, which stays the same within a tier.
- A real gear step about every three levels, also for a player who talks.

## Non-goals

- What else a level gives, deeds paying experience, and wrong or unclear cards: the playtest's fixes, a separate milestone (**MF8**, D-223, `docs/roadmap.md`). Here "MF8's deed experience" is MF8.S7, its "card fixes" MF8.S6 and its "level gift" MF8.S9.
- The chance on a roll, healing as a share of max HP, Trials, and harm outside exchanges (hazards, backlash, what a skill costs its user): all stay as they are.
- Foes with a Level. They show a Tier, as now.

## Alternatives rejected

- **Only the player's HP counts:** most of the wins for little work, but attacks never grow.
- **Hits stay, odds rise more:** rolls soon succeed nearly every time, and then nothing is left to grow.
- **Foes rise with the character:** bigger numbers, the same fights.
- **Every effect rewritten in damage:** 380 effect lines rewritten by hand. A size for one hit gives the same result with the data left as it is.

## Design

### Your HP counts (S1)

- `combat.yaml` gains `blow_hp: {0: 50, 1: 60, 2: 160, 3: 260}` by tier (guess; Tier 0 is a character before the first level or Renown step), 100 more for each tier after. `tier_gap_damage_percent` goes: the foe's tier carries that now.
- **Points stay points.** Every rule that cuts, adds to, shares or stores a blow (armour, walls, brace, block, curses, conditions, Late Wounds, wards) works on points as today, and same-tier points are the same numbers as today. Only three places change:
  1. `blow_percent` starts from `intent points x blow_hp[foe's tier] / blow_hp[character's tier]`, multiplies by the threat's `damage_percent`, then rounds once to the nearest point. The cap below comes next, and the cuts then follow as now.
  2. Where points become HP, `blow_hp` of the **character's** tier takes the place of `max_hp`: in `_hurt`, in `legend_fights.owed_now`, and in the cards that quote a blow (`ui/cli/cards.py` `hp`, for blows and cuts to blows only). `own.cap` still caps at a share of max HP.
  3. The kin rule (`rare_story.takes_for_kin`), which compares a blow's points with the character's HP, turns them into HP the same way.
- **Cap:** one blow from a foe above the character's tier takes at most 60 % of the character's max HP. That is the most any blow takes today (a Tier 3 elite's heavy blow). Without it a Tier 2 elite's heavy blow, 72 HP, would drop a Level 1 character at once. The cap is set in points, before the cuts, on each foe's own blow; several blows together, All or Nothing and Late Wounds may still add up to more, as now.
- What the character pays or heals stays a share of their own max HP, so `hp` in `cards.py` stays for those.
- **The level-up card** (the page and the terminal line) adds: "Max HP 60 to 72. A plain strike from a Tier 1 foe takes 9." The foe is a standard one of the character's own tier. S3 adds "Your attack does 40 to 44 damage."

### Monster HP (S3)

- **One hit has a size.** Skills, Talents and effects go on counting in hits; one helper, `land(foe, hits, size)`, turns hits into damage and emits `foe_hit`. No effect number in the data changes.
- **The character's hit** = the stat of the roll + the weapon's `damage` + 2 for each level (or Renown step, for a character with no level). With no roll behind it (a burn, a trap, a retaliation, a Talent's own hit), the highest of the five stats takes the stat's place. A carried, stray or extra-target hit has the size of the attack it came from. It holds for spells and weapons alike.
- **Foe HP** = the threat's hits today (1, 2, 3, plus the extra hits of a foe back with a grudge, doubled where a companion fight makes foes `tougher`) x `hit_hp` for its tier: `{1: 32, 2: 72, 3: 112}`, 40 more a tier after (guess). So Tier 1: minion 32, standard 64, elite 96. Tier 2: 72, 144, 216.
- **`Foe`** stores `hp`, `max_hp` and `hit_hp`. `hits_left` becomes a property, `ceil(hp / hit_hp)`, for thresholds only. Each reader of `hits_left` is one of these, and the builder settles every one:
  - *Is it standing?* `hp > 0`.
  - *Is it weak enough?* (Execute at 2 or fewer, "last hit") `hits_left`, worded in HP on the card: "at 64 HP or less".
  - *Take it out whole* (Execute, a settle-all, a sweep): a helper `fell(foe)` that takes all its HP, whatever a hit's size.
  - *Never the last* (Touch of the Grave, All or Nothing's refusal): leaves at least 1 HP; it is refused at `hits_left` 1.
  - *Unhurt:* `hp == max_hp`.
  - *How many hits will do, or were left over* (a planned bonus, a triumph's carry of D-080 (3), the sim's overkill): in the character's hits, `ceil(hp / size)`.
- **Events:** `foe_hit` and `foe_settled` keep `hits` and gain `damage`. The helper does the one clamp, at the foe's HP. The `min(hits, hits_left)` clamps at the emitters go: they would cut a weak hit short.
- **Talking a foe down:** a passed roll takes the stat rolled + 2 for each level, but never less than the foe's `hit_hp`, so it is never slower than today; a triumph takes twice that. `foe_settled` records `hits` 1 or 2, and its line says how much HP the foe has left to be talked round, not how many rolls. This amends D-189, whose "one hit a pass" it replaces.
- **A companion's hit** = `hit_hp` of its own tier + 2 for each level the character has above the first of that tier (guess). A companion's own hits stay hits. A foe turned on its friends hits for `hit_hp` of its own tier.
- **Guard, weak, resist** change the count of hits, as now, before the size.
- **Old saves:** an old `foe_hit` has no `damage`, and an old foe no `hit_hp`. The reader then takes `hit_hp` 1, `hp` and `max_hp` = its `hits_left`, `damage` = `hits`, so old turns replay to the same state. A fight in progress is converted by one event, `foes_grown`, emitted by the engine as the first event of the next turn of any kind, before anything can touch a foe (a preview converts its own copy): for each foe, `hp = hits_left x hit_hp` and `max_hp` = the larger of that and its threat's hits x `hit_hp` (a foe keeps no count of its first hits, so a grudge foe already hurt may show a slightly fuller bar). A new save opened by older code is refused as now.
- **Worked case:** Level 1, Presence 33, dagger 5: 33 + 5 + 2 = 40. A standard foe (64) falls to two clean hits, a minion (32) to one. At Level 10, 55 + 5 + 20 = 80: the standard foe falls to one. **Worst case:** Level 1 with an off stat of 18 and no weapon does 20: a minion takes two, an elite five. It is a poor choice by design, and the odds card shows the damage before the player commits.

### Gear (S2)

- **The ladder** is one ordered list for weapons and one for armour. S2a writes both, and says which of today's items are steps. A character's place in a list is the best step they own.
- **When:** a step is due once Level 2, 5, 8 and so on is reached, whenever the last one came (D-256 "S6a"; Renown steps count as levels for a character with no level). For the four trades that improve gear a find is due three levels after the last step (`crafting.md`). The next of these pays it: an elite beaten **or settled**, a rift floor cleared, a bounty paid. A fight fled or a foe felled for no experience does not count. Nothing is lost by waiting: it stays due.
- **What:** the next step in the list where the character stands lower; a tie goes to armour. Buying or making a step counts as the last one. The new item goes in the pack with a card that compares it with what is worn; it is not put on by itself.
- **To buy:** there is no shop screen. A trader in a town can sell the steps up to the character's tier through the item and coin tools the narrator has now; S2a sets prices. Today's random drops stay.
- **State:** the level of the last step. A save from before has one due at once.
- **Tier 2** gets its own weapons and armour. The owner sees the whole list, with numbers and prices, on a form before it is built (a default they kept).
- A weapon gets a `damage` number beside its chance bonus. S2a sets both (Tier 1: the same number, as measured above); `damage` counts from S3.

### The list (S2a)

**Status: Approved 2026-12-25** (D-230; owner, in the project chat: "Go with all as recommended", to a post that named round `spec-approval-gear-1`; nothing filled in or vetoed there). Swords for everyone now, fitting weapons later if missed. The numbers are first guesses, measured below and tuned in S5. The owner prefers not to be spoiled on items: the form shows the steps by number and folds the names.

**The ladder.** "Now" marks an item the game already has, unchanged. Chance is `attack_bonus`, block is `block_percent`. The price is the list price, in `world/economy.md` and as `value_cp`.

| Weapon step | Item | Tier | Rarity | Chance | Damage | Price |
|---|---|---|---|---|---|---|
| (start) | Dagger, hand axe, spear (now) | 1 | common | 5 | 5 | 3, 4 and 6 sp |
| W1 | Sword (now) | 1 | common | 10 | 10 | 15 sp |
| W2 | Keen sword (now) | 1 | uncommon | 12 | 12 | 40 sp |
| W3 | Longsword | 2 | common | 14 | 20 | 150 sp |
| W4 | Rune sword | 2 | uncommon | 15 | 30 | 300 sp |
| W5 | Core glass sword | 2 | uncommon | 16 | 40 | 500 sp |

| Armour step | Item | Tier | Rarity | Block | HP off each attack | Price |
|---|---|---|---|---|---|---|
| (start) | None, or a hide vest (2, now) | 1 | common | 0 or 2 | 0 or 1 | 6 sp |
| A1 | Padded jerkin (now) | 1 | common | 3 | 2 | 20 sp |
| A2 | Chain shirt (now) | 1 | common | 5 | 3; 8 in Tier 2 | 60 sp |
| A3 | Breastplate | 2 | common | 7 | 11 | 200 sp |
| A4 | Plate armour | 2 | uncommon | 9 | 14 | 400 sp |
| A5 | Rune plate | 2 | uncommon | 10 | 16 | 600 sp |

- **Ids for the new ones:** `longsword`, `rune_sword`, `core_glass_sword`, `breastplate`, `plate_armour`, `rune_plate`. None is rare: `_adjust_inventory` refuses to hand over a rare item, so a rare step could not be bought.
- **`damage` for every other weapon** is its chance bonus: 5 for Kaul's Blade, 7 for a fine dagger or hand axe, 12 for a fine sword, 14 for a fine keen sword. An Oath's growth adds to both.
- **HP off** is block x `blow_hp` of the character's tier, before what else cuts the attack: 60 in Tier 1, 160 in Tier 2.

**Which step is paid.** This makes "the next step in the list where the character stands lower" exact:

1. A place counts every step whose number (damage for weapons, block for armour) the best item owned equals or beats. So items off the ladder count: a fine sword stands at W2, a warded chain shirt (7) at A3, Kaul's Shield (10) at A5.
2. The next step is the one after that place, but never below the first step of the character's tier. From Tier 2 on, no find is a Tier 1 item.
3. A step above the character's tier is not paid. If the lower ladder has no step left, the other one pays. If neither has, the step stays due until the next tier.
4. A tie goes to armour, as above. **Exception:** a character who loses something by wearing armour (a trait with `defence_stats`, or the skill Iron Body, `x_fistsworn_iron_body`) gets weapon steps first, and armour only when no weapon step is left.

Walked by script, with every step paid when due:

| Player | Level 2 | 5 | 8 | 11 | 14 | 17 | 20 |
|---|---|---|---|---|---|---|---|
| Buys nothing | A1 | W1 | A2 | W3 | A3 | A4 | W4 |
| Unarmoured | W1 | W2 | A1 | W3 | W4 | W5 | A3 |
| Kaul's Shield | W1 | W2 | none left | W3 | W4 | W5 | none left |

A player who buys nothing is paid seven steps. W2, W5 and A5 are for those who buy or make some, so coin has a use. A step is paid by an event, so in play each comes a little after it is due, and a slow one moves the later ones back.

**Where they turn up.** Found: an elite beaten or settled, a rift floor cleared, a bounty paid. Bought: from a trader in a town, up to the character's tier. The new six have no recipe yet; crafters keep the recipes they have. Today's random drops stay.

**Prices.** The Tier 2 playtest earned 59 sp in all by Level 10 (measured; one player, who mostly talked). So in Tier 1 a sword is an early buy and a chain shirt takes all of it. `tier_scale` pays 2.89 times as much coin in Tier 2, over about 1.5 times the play, so about 250 sp (estimate): one step bought, not a set. Each new step costs more than the crafted item it beats (a fine keen sword is 120 sp, a fine warded chain shirt 360).

**Measured.** 400 fights a row (standard error up to 2.5 points), the character and rules of "Measured" above with S1 and S3 on, two standard foes and a minion of the character's tier. Scripts: `/mnt/project-files/pantheon-plan/tools/gear-list/` (throwaway).

| Level | Step found | Wins before | Wins after | HP left before | HP left after |
|---|---|---|---|---|---|
| 2 | A1 | 46.2 | 56.0 | 19.4 | 26.6 |
| 5 | W1 | 79.5 | 82.5 | 42.6 | 45.5 |
| 8 | A2 | 97.2 | 98.2 | 71.8 | 76.9 |
| 11 | W3 | 63.0 | 66.0 | 33.2 | 35.0 |
| 14 | A3 | 78.0 | 86.0 | 43.9 | 52.2 |
| 17 | A4 | 91.2 | 94.2 | 60.6 | 65.6 |
| 20 | W4 | 96.2 | 99.0 | 71.3 | 82.2 |

- **Weapons shorten fights more than they win them.** At Level 20, W4 takes the fight from 9.8 to 6.2 turns, because one hit then fells a standard foe (79 + 30 + 40 = 149 of 144 HP). W3 is felt two levels late: at Level 13 a Tier 2 elite falls in 3.1 turns, not 5.1.
- **For S5:** with the steps, Tier 2 starts easier than the table under "Measured" says, because Tier 1 armour goes on working: a standard foe and 2 minions at Level 11 go from 60.8 (dagger only) to 86.8 with A2 and W3. Two standard foes and a minion (66.0) or an elite with two minions (43.8) are the real fights there. S5 should judge "Tier 2 starts hard again" with the gear a player has by then.
- **Until S3** a weapon step gives only its chance: at Level 5, W1 moves the wins of a standard foe and 2 minions from 92.2 to 93.2.
- **Not measured:** other affinities and classes, companions, crafted gear, and a player who buys.

**What S2b builds from this:** the six rows in `items.yaml` and `economy.md` (`canon:` commit), a `damage` field on weapons, the two ladders as data, the rule above with a test for each numbered point and for the walks in the table, and the card that compares the find with what is worn.

## What it touches

625 of 1,196 skill cards and 380 of 1,204 skills' effect lines mention hits, and 225 lines of `src/pantheon` read `hits_left`. 112 test files mention hits. Nine `scripts/balance*.py` and their reports run again.

## Journeys and checks

- **J1** A Level 1 and a Level 10 character take the same strike from a Tier 1 standard foe: both lose 9 HP. **Check:** `test_a_blow_costs_the_same_hp_at_every_level`.
- **J2** A level-up shows HP before and after and a strike's cost. **Check:** a card test.
- **J2b** A Tier 2 elite's heavy blow leaves a full-HP Level 1 character standing. **Check:** an engine test.
- **J3** A player who settles every elite and pays bounties from Level 1 to 10 is paid three gear steps (Levels 2, 5 and 8). **Check:** a simulated run that counts only the steps that were due.
- **J4** The same attack does 42 at Level 1 and 100 at Level 10 (40 and 80 before S5). **Check:** `test_a_hit_grows_with_stat_weapon_and_level`.
- **J5** A save made before S3 in the middle of a fight loads, replays and goes on, with each foe's share of HP kept. **Check:** a fixture save made on the commit before S3.
- **J6** From Level 5 up, S1's wins are within 5 points of its column above, and Level 1 stays within 3 of today. For S3 the turns tell: one standard Tier 1 foe takes at most 2.0 turns at Level 10 (today 2.5), an elite at most 4.3 (today and S1 5.5). **Check:** `scripts/balance_growth.py`, made in S1 from `g2.py` and `grow.py` with their setup, and its report in `docs/playtests/`. It also reports a Tier 2 elite against Levels 1, 5 and 10.
- **J7** Execute fells a foe with 2 hits left when the character's hit is small, and Touch of the Grave never fells one when it is large. **Check:** engine tests.

## Slices

One PR each, each with a new `RULES_VERSION`. Every slice that adds tests times the full run (90 s).

### MF9.S1 Your HP counts
- **Built** 2026-12-25 (D-222 "S1 as built"; `docs/playtests/growth-2026-12-25.md`).
- **Tries:** level up and see that a strike takes a smaller part of your HP.
- **Checks:** J1, J2, J2b, J6. **Waits on:** nothing.
- **Files:** `combat.yaml`, `world/schemas.py`, `engine/combat.py`, `engine/legend_fights.py`, `ui/cli/cards.py` and every card that quotes a blow or a cut to one (`fight_cards.py`, `class_cards.py`, `glossary.py`, `skill_cards.py`, `own_lines.py`, `item_cards.py`, `sheet_cards.py`, `oath_cards.py`, `talent_cards_more.py`, `path_cards.py`), `engine/rare_story.py`, the level-up card, and the balance script.

### MF9.S2a The gear list (a form, no code)
- Up to twelve Tier 1 and Tier 2 steps with numbers, prices and where they turn up, on the form inbox, measured with the scripts above, which already hold S1's and S3's rules. It also writes the ladder order into this spec. Names by `docs/names.md`. **Waits on:** nothing; can run beside S1.

### MF9.S2b Better gear turns up
- **Built** 2026-12-25 (D-230 "S2b as built"; `docs/playtests/gear-2026-12-25.md`).
- **Tries:** from Level 2, win or settle an elite, clear a rift floor or finish a bounty, and get the first step.
- **Checks:** J3. **Waits on:** S1, S2a's answers, and MF8's deed experience (it sets how fast levels come). `canon:` commit for the new items.

### MF9.S3a The fight page with HP (a mock-up, no code)
- A foe's HP bar and number, damage in the odds and after a blow, on a phone. **Waits on:** nothing; can run beside S1 and S2a. The owner approves it.
- **Mock-up approved** (owner, 2026-12-25): `mockups/fight-hp.html`, https://claude.ai/artifact/GaxtdbJox1aUTMPHx1P3gf, round `mockup-approval-fight-hp-1`. S3 builds it as drawn, on the page and card words of its day. It adds two things to this note, both approved: a beaten foe stays one turn with an empty bar, and each foe's intent says how much HP the character would lose.

### MF9.S3 Monster HP
- **Built** 2026-12-25 (D-222 "S3 as built"; measured in `docs/playtests/growth-2026-12-25-s3.md`).
- **Tries:** a fight on the page: bars go down by your damage.
- **Checks:** J4 to J7. **Waits on:** S1, S2b, S3a's approval, and MF8's card fixes (the same files).
- **Covers:** the engine, the page, the play skill's wording, and all text the game builds from the rules. Hand-written text keeps the word "hit" until S4, and the word's pop-up says what one of your hits does now.

### MF9.S4 Hand-written text
- **Built** 2026-12-25 (D-222 "S4 as built"; the standard is in `docs/specs/ability-text.md` "HP, not hits").
- Skill, Talent and class text that still says hits, in the words of `docs/specs/ability-text.md`; a test over the shown cards that finds no "N hit(s)" counted against a foe. **Waits on:** S3.

### MF9.S5 Rebalance
- **Built** 2026-12-25 (D-222 "S5 as built"; `docs/playtests/steps-2026-12-25.md`). Its numbers replace the first guesses above: `hit_hp` 35, 98 and 182, and 4, 7 or 10 a level by tier.
- Every kit, Talent and rare skill run again at Levels 1, 5, 10, 15 and 20, by the lines the balance reports use now, and the outliers tuned. **Check:** of the three fights in the table, at least one takes 0.3 turns less than three levels before, at every third level from 4 to 19; where none does, tune `hit_hp`, the 2 a level, or both.
- **Waits on:** S2b, S3 and MF8's level gift; can run beside S4.

## Risks

- A Tier 2 foe is more dangerous to a low level (68.8 % at Level 5 against one, today 89.0). S1 alone gives 83.0. That is what a tier should mean, and the fight screen shows each blow in HP.
- Healing and shells are a share of the character's max HP, so they grow against fixed blows. S5 looks at them first. Of the balance benches, the kit one now plays at Level 2 (S1), and the defence fights of the kit and role benches meet a Tier 3 foe, whose blows are capped, so their bars need setting again.
- Two playtests run on today's rules. They stay on their own checkout until they finish; updating in the middle would mix two sets of numbers in one report.

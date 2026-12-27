---
id: power_tiers
type: rules
visibility: public
tags: [system, tiers, levels, stats, checks, classes, affinities, skills, shards, rifts, oaths, professions, titles, rules]
---

# The System

The Ledger is the System: the private status screen every Oathbearer can read in their own mind. All numbers are initial balance values. The engine is the source of truth; tune them under test.

## Checks (d100)

The engine works out a chance and rolls d100. A roll at or under the chance succeeds.

```
chance = difficulty + stat_edge + 5 * skill_rank + 20 * tier_gap
stat_edge = floor((stat - par(actor_tier)) / 5)
outside fights and Trials, above par: stat_edge = floor((stat - par(actor_tier)) / 2), at most 30, never less than the line above
par(tier) = 20 + 15 * tier
tier_gap = actor_tier - challenge_tier
```

Difficulty: **Routine 60, Hard 40, Severe 20, Heroic 0.**

**What the player reads** is the same sum on a d20, and never the chance: `d20 + modifier >= needed`.

```
d20 = 21 - ceil(roll / 5)
modifier = round((stat_edge + 5 * skill_rank + bonuses) / 5) + 4 * actor_tier
needed = 9 Routine, 13 Hard, 17 Severe, 21 Heroic, + 4 * challenge_tier
```

The modifier is rounded once, on the total, and the chance uses the rounded total, so both sums agree on every roll. A plan's help is part of the modifier and never changes what is needed.

| Roll | Outcome |
|---|---|
| Under the chance by 30 or more | Triumph |
| At or under the chance | Success |
| Over the chance by 10 or less | Success at cost |
| Over the chance by more than 10 | Failure |

A roll of 01 to 05 always succeeds and upgrades the outcome one step. A roll of 96 to 00 adds a complication to any outcome.

**Tier gap rules:**

- `tier_gap >= 3`: the action succeeds without a roll.
- **Basic tasks never roll**, for anyone: what most grown people manage with a little care.
- Outside fights, a Routine check on a thing of a lower tier succeeds without a roll for someone good at it (a stat at par or above, or training that applies), and is a Success at cost at worst for anyone else, and for a spell or a craft. Not in a Trial, a job, a vow, a grudge, a search for a companion or a study, and not when a person is asked for something.
- `tier_gap <= -3` on a direct-force action: automatic failure, unless an **Overcome Condition** is met.

**Overcome Conditions** (any one lifts the automatic failure; the roll proceeds with `tier_gap` raised to -2): **Oath** (a gift that applies), **Artifact** (an item of the challenge's tier or higher), **Terrain** (a prepared battlefield or rift feature), **Ally** (a character of sufficient tier committed to the action), **Divine Favor** (Standing 60 or higher with a god whose affinities apply).

## Levels and tiers

Levels run 1 to 70; each tier spans 10 levels: `tier = ceil(level / 10)`. Level 0 is Tier 0 (**Unwritten**); an Unwritten character's tier rises by Crossings instead (see The Unwritten). Tier 8 belongs to the gods (the Hands).

- `xp_to_next(level) = round(100 * level ** 1.5)`, and 250 more at each of Levels 1 to 10
- At a level that is a multiple of 10, XP may fill, but the next level requires an **Ascension Trial**, which is also the class **evolution**.
- XP rewards scale with the character's tier so that Tier 1 to Tier 2 takes about 11 hours of play, Tier 2 about 14, and each later tier about 1.5 times the last.

| Tier | Name | Levels | Approx. count | Stats (typical range) |
|---|---|---|---|---|
| 0 | Unwritten | 0 | about 37,003,000 | 15 to 35 |
| 1 | Inscribed | 1 to 10 | 900,000 | 25 to 45 |
| 2 | Bound | 11 to 20 | 85,000 | 40 to 60 |
| 3 | Vaunted | 21 to 30 | 11,000 | 55 to 75 |
| 4 | Hallowed | 31 to 40 | 900 | 70 to 95 |
| 5 | Exalted | 41 to 50 | 70 | 85 to 110 |
| 6 | Sovereign | 51 to 60 | 9 | 100 to 125 |
| 7 | Heir | 61 to 70 | 3 | 115 to 140 |
| 8 | Hand | n/a | 7 (the gods) | above 140; no ceiling |

Population basis: 38,000,000. Gods cannot act directly in the mortal realm (the Vessel clause); tier gaps make them unbeatable by force.

## Stats and pools

Five stats: **Vigor**, **Agility**, **Intellect**, **Resolve**, **Presence**. Each level the class adds fixed gains to its primary and secondary stats (more at higher tiers), and the character places **1 free point**. Each evolution adds +5 to the new class's primary stat.

- `MaxHP = 2 * Vigor + 10 * level`
- `MaxMana = 2 * Intellect + 5 * level`
- `MaxStamina = 2 * Agility + 5 * level`

Spells cost mana; martial skills cost stamina. Pools refill fully after a rest. In a fight, a pool gets 10 % of its maximum back in each exchange that spends nothing from it, and nothing in one that does.

**Rest.** A **full rest** is a night's sleep somewhere safe (an inn bed, a guarded camp, a shrine). It ends the next morning, whatever the hour it began. It refills HP, mana and stamina and clears cooldowns. Nobody rests inside a rift or on hostile ground. A **short rest** is about 1 hour anywhere not hostile: it recovers 25 % of maximum mana and stamina and 10 % of maximum HP, at most twice between full rests. Only a full rest counts as "a rest" for anything that lasts until the next rest or is counted between rests; a short rest ends none of them.

**Shrines.** Every town has a shrine to the Hands; Greywater Shrine is the Ford Reaches' great shrine. A character returns at the last shrine where they rested or prayed; Cinder Ford's shrine counts from the start. The shrines are in Cinder Ford, Halewick, Kaulgard, Saltmere, Halcyr and Sorrowfield, and Greywater Shrine itself.

**Overspending:** a character may spend up to 50 % of a pool's maximum below zero. Afterwards the body pays: the engine rolls once for **backlash**, and a roll within the Injury chance gives a permanent **Injury**: the chance is 2 % for each 1 % of the pool overspent. A roll just above that chance costs something lighter, also physical: lost HP (never below 1), **strain** (-5 to the stat the move used, to at most -15) or **exhaustion** (no pool regeneration in fights); strain and exhaustion last until the next full rest. Above that band, nothing happens (the numbers are in `backlash.yaml`). An Injury is a lasting penalty (-10 to one stat, or -1 rank to one skill) curable by a Rare or better Life skill or high-grade alchemy, or by a shrine priest or a Tallyhouse physician for 1 gp and 3 days' rest.

## Classes

At awakening (Level 1, at creation) the character takes a **base class**. A class gives stat gains per level, the skills it offers, one **signature trait** and, for most classes, one affinity opened at rank 1 when the class is chosen (`world/data/classes.yaml`; the Elementalist's attunement opens its element).

| Base class | Primary / secondary | Signature trait |
|---|---|---|
| Sellsword | Vigor / Agility | **Momentum:** each successful exchange in a fight adds +5 to the next attack, up to +15 |
| Reaver | Vigor / Resolve | **Blood Up:** below half HP, +10 on attacks and -10 on defence until the fight ends |
| Warden | Resolve / Vigor | **Bulwark:** may take a blow aimed at an ally within reach |
| Oathknight | Vigor / Presence | **Sworn Edge:** +10 on checks that honour an Oath's Burden; may spend mana to heal an ally by touch |
| Marshal | Presence / Vigor | **Rally:** allies who can hear get +5 on checks; once per fight, one ally acts again |
| Fistsworn | Agility / Resolve | **Still Centre:** unarmoured, defends with Agility and Resolve; stamina skills cost 20 % less |
| Spellblade | Vigor / Intellect | **Edgecasting:** casts a spell through a weapon strike in the same exchange |
| Cutpurse | Agility / Intellect | **Opening:** +10 and double damage on the first strike against an unaware foe |
| Wayfinder | Agility / Vigor | **Pathsense:** never lost; acts before enemy intents resolve in the first exchange |
| Inquisitor | Intellect / Presence | **Studied Mark:** after one exchange or scene observing a target, +10 on all checks against it |
| Riftwalker | Agility / Presence | **Fold Step:** once per fight, step through space to any point in sight; senses a rift's core within a floor |
| Arcanist | Intellect / Resolve | **Spellbook:** one extra skill offered at each skill pick |
| Elementalist | Intellect / Vigor | **Attuned:** choose Flame, Frost, Storm, Stone, Wind or Water at awakening; spells of that element cost 20 % less mana and get +5 |
| Wildblood | Presence / Vigor | **Surge:** may spend HP instead of mana to cast |
| Cantor | Presence / Intellect | **Carrying Voice:** Song skills cost 20 % less mana and reach everyone who can hear |
| Seer | Presence / Intellect | **Glimpse:** once per scene, before a check is rolled, learn whether it would succeed and choose whether to go on |
| Votary | Resolve / Presence | **Channel:** healing and warding skills cost 20 % less; Divine Favor opens at Standing 50, not 60 |
| Hexer | Presence / Resolve | **Malediction:** once per fight, curse one foe: -10 on all its checks |
| Gravewalker | Resolve / Intellect | **Ancestral Voice:** may question the spirits of the dead; Death and Spirit skills cost 20 % less |
| Wildkin | Presence / Agility | **Bonded Beast:** a beast companion that levels with the character |
| Greenwarden | Resolve / Agility | **Old Growth:** +10 on checks in the wild; Growth and Life skills cost 20 % less |
| Skinchanger | Vigor / Agility | **Beast Form:** once per fight, take a beast shape: +10 on physical checks, no spells or speech until it ends |
| Hearthwright | Intellect / Resolve | **Kitcraft:** +10 on crafting checks; fuses shards from 2 fragments instead of 3 |
| Runesmith | Vigor / Intellect | **Rune-Etch:** once a day, inscribe a rune on an item: +5 on checks that use it until the next rest |
| Gearwright | Intellect / Agility | **Contraption:** prepare one device per rest (trap, flare, lockbreaker, grapple); a placed device counts as a Terrain Overcome Condition |

**Skill picks:** at levels 1, 3, 5, 7 and 9 of each tier the class offers 3 skills and the player picks 1.

**Evolution:** at level 10, 20, 30 and so on the character passes an Ascension Trial and chooses an evolved class from 2 to 4 options. Options unlock from affinities, skills, titles, Oaths and deeds (for example, Sellsword at 10: Emberblade needs Flame 2; Shieldwarden needs the Held Line Oath; Swordmaster needs Agility 40). Two affinities can unlock a hybrid class. The evolution tree is data (`world/data/evolutions.yaml`).

At level 10 each base class offers one **open** option behind a stat most characters reach, one **hybrid** behind a second affinity and one **Oath** option, opened by swearing that Oath; an Oath's Chosen gift opens a later class of its god. An evolved class keeps its base class's paths and skill offers and its favouring gods. Its trait is the base trait with one number grown or one bonus added.

| Evolved class (Level 10) | From | Primary / secondary | Unlock | Trait |
|---|---|---|---|---|
| Swordmaster | Sellsword | Agility / Vigor | Agility 40 | **Perfect Momentum:** Momentum builds to +25 |
| Emberblade | Sellsword | Vigor / Intellect | Flame 2 | **Kindled Momentum:** Momentum; spells cost 20 % less mana |
| Shieldwarden | Sellsword | Vigor / Resolve | Held Line Oath | **Hold Fast:** Momentum; below half HP, +10 on defence |
| Cutthroat | Cutpurse | Agility / Vigor | Agility 45 | **Killing Opening:** Opening does triple damage |
| Windthief | Cutpurse | Agility / Presence | Wind 2 | **Light Feet:** Opening; +10 on Athletics |
| Fixer | Cutpurse | Presence / Agility | Fair Wager Oath | **Knows a Man:** Opening; +10 on Streetwise |
| Archcaller | Elementalist | Intellect / Resolve | Intellect 45 | **Deep Attunement:** attuned spells cost 30 % less mana |
| Stormbrand | Elementalist | Intellect / Vigor | Flame 1 and Storm 1 | **Twin Fury:** attuned spells get +10 |
| Rimecaller | Elementalist | Intellect / Resolve | Water 1 and Frost 1 | **Ebbing Guard:** Attuned; below half HP, +10 on defence |
| Dustcaller | Elementalist | Intellect / Vigor | Stone 1 and Wind 1 | **Stone Skin:** Attuned; unarmoured, defends with Intellect or Vigor |
| Celebrant | Votary | Resolve / Presence | Resolve 45 | **Mending Hands:** Channel; +10 on Medicine |
| Dawnpriest | Votary | Resolve / Vigor | Light 2 | **Dawn's Wrath:** Channel; below half HP, +10 on attacks |
| Shroudpriest | Votary | Resolve / Intellect | Last Rest Oath | **Rites of Rest:** Channel; +10 on Ritual |
| Banewright | Hexer | Presence / Resolve | Presence 45 | **Deep Malediction:** the cursed foe takes -15 on all its checks |
| Duskbinder | Hexer | Presence / Agility | Shadow 2 | **Gloam Curse:** Malediction; the cursed foe's blows land 10 % softer |
| Debtcaller | Hexer | Presence / Intellect | Fair Wager Oath | **Called Debt:** Malediction; +10 on Persuasion |
| Stonewall | Warden | Resolve / Vigor | Resolve 45 | **Unbroken:** Bulwark; below half HP, +10 on defence |
| Ironwall | Warden | Vigor / Resolve | Iron 2 | **Iron Bulwark:** Bulwark; stamina skills cost 20 % less |
| Vowshield | Warden | Resolve / Presence | Held Line Oath | **Hold the Line:** Bulwark; below half HP, +10 on attacks |
| Ravager | Reaver | Vigor / Resolve | Vigor 45 | **Red Tide:** below half HP, +15 on attacks and -10 on defence until the fight ends |
| Mauler | Reaver | Vigor / Agility | Beast 2 | **Feral Blood:** Blood Up; stamina skills cost 20 % less |
| Bloodsworn | Reaver | Resolve / Vigor | Long Hunt Oath | **Measured Fury:** below half HP, +10 on attacks and only -5 on defence |
| Farseeker | Wayfinder | Agility / Vigor | Agility 45 | **Keen Sight:** Pathsense; +10 on Perception |
| Galeshot | Wayfinder | Agility / Intellect | Storm 2 | **Read the Wind:** Pathsense; from the second exchange of a fight, +10 on attacks |
| Wanderer | Wayfinder | Agility / Resolve | Turning Tide Oath | **Long Road:** Pathsense; +10 on Survival |
| Virtuoso | Cantor | Presence / Intellect | Presence 45 | **Perfect Pitch:** Carrying Voice; +10 on Persuasion |
| Mindsinger | Cantor | Presence / Intellect | Mind 2 | **Haunting Refrain:** Carrying Voice; once per fight, sing at one foe: -10 on all its checks |
| Truthsinger | Cantor | Presence / Resolve | Open Hand Oath | **Ear for Lies:** Carrying Voice; +10 on Perception |
| Magister | Arcanist | Intellect / Resolve | Intellect 45 | **Deep Study:** Spellbook; spells cost 20 % less mana |
| Boltcaster | Arcanist | Intellect / Agility | Light 2 | **Arcane Volley:** Spellbook; each attack or bolt that lands adds +5 to the next one, up to +15 |
| Spellshield | Arcanist | Intellect / Resolve | Kept Light Oath | **Arcane Barrier:** Spellbook; unarmoured, defends with Intellect or Resolve |
| Spellbrand | Spellblade | Vigor / Intellect | Vigor 45 | **Mana Edge:** Edgecasting; spells cost 20 % less mana |
| Brightblade | Spellblade | Vigor / Intellect | Light 2 | **Revealing Edge:** Edgecasting; from the second exchange of a fight, +10 on attacks |
| Wardblade | Spellblade | Vigor / Resolve | Kept Light Oath | **Ward Edge:** Edgecasting; below half HP, +10 on defence |
| Surgeborn | Wildblood | Presence / Vigor | Presence 45 | **Deep Surge:** Surge; spells cost 20 % less mana |
| Riptide | Wildblood | Presence / Vigor | Water 2 | **Undertow:** Surge; below half HP, +10 on attacks |
| Stillwater | Wildblood | Resolve / Presence | Turning Tide Oath | **Ebb and Flow:** Surge; below half HP, +10 on defence |
| Augur | Seer | Presence / Intellect | Presence 45 | **Read the Omens:** Glimpse; +10 on Lore |
| Starseer | Seer | Presence / Intellect | Light 2 | **Seen Coming:** Glimpse; unarmoured, defends with Presence or Intellect |
| Harbinger | Seer | Presence / Resolve | Kept Light Oath | **Warning Sight:** Glimpse; +10 on Perception |
| Arbiter | Inquisitor | Intellect / Presence | Intellect 45 | **Final Mark:** after one exchange or scene observing a target, +15 on all checks against it |
| Confessor | Inquisitor | Intellect / Presence | Mind 2 | **Drawn Truth:** Studied Mark; +10 on Persuasion |
| Lawsworn | Inquisitor | Intellect / Resolve | Open Hand Oath | **Swift Judgement:** Studied Mark, from the first exchange |
| Grandmaster | Fistsworn | Agility / Resolve | Agility 45 | **Empty Centre:** unarmoured, defends with Agility and Resolve; stamina skills cost 30 % less |
| Sagefist | Fistsworn | Agility / Resolve | Mind 2 | **Read the Foe:** Still Centre; from the second exchange of a fight, +10 on attacks |
| Truefist | Fistsworn | Resolve / Agility | Open Hand Oath | **Unbroken Word:** Still Centre; below half HP, +10 on defence |
| Paragon | Oathknight | Vigor / Presence | Vigor 45 | **Gathering Light:** Sworn Edge; each successful exchange in a fight adds +5 to the next attack, up to +15 |
| Chainbearer | Oathknight | Vigor / Presence | Binding 2 | **Binding Vow:** Sworn Edge; once per fight, bind one foe in light: -10 on all its checks |
| Sentinel | Oathknight | Vigor / Resolve | Open Hand Oath | **Never Yield:** Sworn Edge; below half HP, +10 on defence |
| Strategos | Marshal | Presence / Vigor | Presence 45 | **Voice of Command:** Rally; +10 on Persuasion |
| Torchbearer | Marshal | Presence / Vigor | Flame 2 | **Kindle the Line:** Rally; below half HP, +10 on attacks |
| Castellan | Marshal | Presence / Resolve | Held Line Oath | **Long Siege:** Rally; stamina skills cost 20 % less |
| Phantom | Riftwalker | Agility / Presence | Agility 45 | **Out of the Fold:** Fold Step; +10 and double damage on the first strike against an unaware foe |
| Mirage | Riftwalker | Agility / Presence | Light 2 | **Bent Light:** Fold Step; unarmoured, defends with Agility or Presence |
| Lodestar | Riftwalker | Agility / Resolve | Kept Light Oath | **True North:** Fold Step; +10 on Survival |
| Deathspeaker | Gravewalker | Resolve / Intellect | Resolve 45 | **Many Voices:** Ancestral Voice; +10 on Lore |
| Ossuarch | Gravewalker | Resolve / Vigor | Stone 2 | **Bones of Stone:** Ancestral Voice; below half HP, +10 on defence |
| Lychwarden | Gravewalker | Resolve / Presence | Last Rest Oath | **Last Rites:** Ancestral Voice; +10 on Ritual |
| Archdruid | Greenwarden | Resolve / Agility | Resolve 45 | **Deep Roots:** Old Growth; spells cost 20 % less mana |
| Witherthorn | Greenwarden | Resolve / Intellect | Death 2 | **Creeping Rot:** Old Growth; once per fight, rot one foe: -10 on all its checks |
| Briarheart | Greenwarden | Resolve / Agility | Long Hunt Oath | **Bark Skin:** Old Growth; unarmoured, defends with Resolve or Agility |
| Beastlord | Wildkin | Presence / Agility | Presence 45 | **Pack Hunt:** Bonded Beast; each successful exchange in a fight adds +5 to the next attack, up to +15 |
| Sylvan | Wildkin | Presence / Resolve | Growth 2 | **Green Kin:** Bonded Beast; +10 on Survival |
| Huntsman | Wildkin | Agility / Presence | Long Hunt Oath | **Sworn Quarry:** Bonded Beast; +10 and double damage on the first strike against an unaware foe |
| Primal | Skinchanger | Vigor / Agility | Vigor 45 | **Greater Form:** once per fight, take a beast shape: +15 on physical checks, no spells or speech until it ends |
| Thornback | Skinchanger | Vigor / Resolve | Growth 2 | **Thornhide:** Beast Form; below half HP, +10 on defence |
| Bloodfang | Skinchanger | Vigor / Agility | Long Hunt Oath | **Cornered Beast:** Beast Form; below half HP, +10 on attacks |
| Artisan | Hearthwright | Intellect / Resolve | Intellect 45 | **Masterwork:** +15 on crafting checks; fuses shards from 2 fragments instead of 3 |
| Alchemist | Hearthwright | Intellect / Resolve | Life 2 | **Living Draughts:** Kitcraft; +10 on Medicine |
| Seneschal | Hearthwright | Resolve / Presence | Turning Tide Oath | **Keeper of the Hearth:** Kitcraft; +10 on Persuasion |
| Forgemaster | Runesmith | Vigor / Intellect | Vigor 45 | **Hammer Rhythm:** Rune-Etch; each successful exchange in a fight adds +5 to the next attack, up to +15 |
| Emberscribe | Runesmith | Intellect / Vigor | Flame 2 | **Burning Script:** Rune-Etch; spells cost 20 % less mana |
| Anvilguard | Runesmith | Vigor / Resolve | Held Line Oath | **Tempered:** Rune-Etch; below half HP, +10 on defence |
| Mechanist | Gearwright | Intellect / Agility | Intellect 45 | **Sprung Trap:** Contraption; once per fight, snare one foe: -10 on all its checks |
| Saboteur | Gearwright | Agility / Intellect | Shadow 2 | **Hidden Works:** Contraption; +10 and double damage on the first strike against an unaware foe |
| Mastermind | Gearwright | Intellect / Presence | Fair Wager Oath | **Calculated Odds:** Contraption; from the second exchange of a fight, +10 on attacks |

**Ascension Trial:** a challenge set at the next tier, tied to the character's class, Oaths or history, with a **Witness** (a god, a Sovereign, or the rift itself). Outcomes: **Ascend** (evolve), **Setback** (lose a quarter of the current level's XP; what was won counts at the next try), **Breaking** (lose the same quarter, and an Injury). After either, retry after recovery, once the level's XP is full.

## Affinities

Twenty-eight magic types: **18 basic** and **10 rare**.

- **Basic:** Flame, Frost, Water, Storm, Wind, Stone, Iron, Growth, Beast, Light, Shadow, Life, Death, Mind, Song, Force, Poison, Sand.
- **Rare:** Binding, Space, Blood, Spirit, Arcane, Illusion, Conjuring, Summoning, Time, and one rare affinity the Ledger does not name.

Affinity rank runs 0 to 5. **A skill's rank can never exceed the rank of its affinity.** Affinity rank is capped at `tier + 1` (the Unwritten: 3, see The Unwritten). A character awakens with rank 1 in one or two affinities (from their people and their class). Ranks rise through affinity shards, evolutions and rare deeds. At Tier 2 a character picks a **branch**, a sub-affinity of their main affinity (for example Storm into Thunder) that strengthens one form of its skills (`world/data/branches.yaml`). The Unwritten never take a branch.

## Skills

Every skill has an affinity (or none, for mundane skills), a **rarity** and a **rank**.

**Everyday skills** are the mundane skills, and the same ten names are the check categories that traits, gifts and perks refer to: **Athletics** (climb, swim, run, balance, sail), **Stealth** (hide and sneak, in town or wild), **Perception** (search and notice), **Survival** (wilds, tracking, foraging, weather), **Lore** (history, gods, law, the Ledger), **Streetwise** (cities, fences, rumours), **Ritual** (rites, shrines, wards, the dead), **Persuasion** (talk, bargain, deceive, command), **Craft** (make and mend) and **Medicine** (wounds, poison, sickness). "Wilds checks" are Survival; "crafting checks" are Craft; balance, swimming and sailing are Athletics.

- **Rarity** sets the size of the effect: **Common, Uncommon, Rare, Epic, Legendary, Mythic** (Tier 6 and above), **Divine** (Tier 8 only). The same ladder grades items and shards.
- **Rank** (0 to 5) adds 5 per rank to checks. Rank is capped by tier (Tier 1: 2, Tier 2: 3, Tier 3: 4, Tier 4 and above: 5) and by the skill's affinity rank.
- Skills come from class picks, skill shards, and hidden deeds.
- A rank-5 skill plus a matching skill shard can **evolve** to the next rarity.
- At level 5 a character picks one of their class's three **paths**, for life; each path adds two skills to the class's offers, and a path survives evolution. A skill grows with use: after enough successful uses the player chooses one of three **ways to grow**, drawn from how the skill was used (D-258). Each everyday category has **specialities** (48 in all) that add to its checks. New skills may also be invented in play from existing forms and effects, checked by the engine (D-099; D-098).

## Shards and rifts

- A **skill shard** teaches one named skill of its rarity (the character needs rank 1 in its affinity), or upgrades a matching skill.
- An **affinity shard** raises one affinity by 1, up to its cap.
- Three **fragments** of a kind fuse into one shard. Fragments come as affinity or skill fragments of an element; fused skill fragments offer three of that element's skills and the character picks one. Shards can be sold, traded and stolen.
- A skill shard can teach any skill of its element and rarity from any class's list, except path skills. About half the fragments found in rifts are skill fragments, a quarter of those found outside. The Tallyhouse sells Common skill shards of any element, never affinity shards. Uncommon shards turn up at Tier 1 only where a rift's core is destroyed or, rarely, on a fallen elite.

**Rifts** are tears in ground, ruin or open air leading down to sealed, shifting dungeons. Each rift has a tier (sometimes rising with depth) and usually an affinity: a Flame rift drops Flame shards. Clearing floors gives XP, loot and shards. Destroying a rift's **core** closes it permanently and earns a title. Unclosed rifts grow; a rift that breaks open spills monsters into the land (an **Overflow**). Rifters register at a Tallyhouse, and the Ledger records their kills and clears.

## Oaths

An Oath binds a mortal to a god and grants **gifts**. A god offers its Oath only once it has **noticed** the character: Standing 20 or more with the god, and a witnessed deed for the god or one of its factions. Only the character swears or refuses; an offer left unanswered lapses. An Oath has three levels, **Sworn**, **Favoured** and **Chosen**, and each level gives a different kind of gift: an item, a sense, a skill, a standing in the god's faction. The first Oath sworn is the **main Oath**, and only it rises: to Favoured by the god's favour at Standing 60, to Chosen by a Trial at Standing 80 and Tier 2 or more. A character may also swear to a second god, whose Oath stays Sworn. Each Oath carries one **Burden**, and the god tests it. Breaking it is a **Breach**: the gifts are suspended and Standing with the god drops 20 until the character atones (a task the god sets). Any class can swear any Oath; if the class is one the god favours, checks using that god's affinities get +5.

| Oath | God | Sworn gift | Burden |
|---|---|---|---|
| Open Hand | Veshra | You know when a speaker knowingly lies | Shall not knowingly lie or break a sworn word |
| Held Line | Kaul | Kaul's forged boon: a blade (+5 on attacks) or a shield (blows 10 points softer), bound to your Oath | Shall not abandon a charge or yield a held position unordered |
| Turning Tide | Ysmere | At each exchange's end, above 0 HP, recover 5 % of max HP | Shall not remain in one place longer than 30 days |
| Last Rest | Maru-Ghen | You can speak with the recently dead | Shall not raise or bind the dead; shall see the dying properly buried |
| Kept Light | Ilvane | +10 on one search check a turn; you see in darkness | Shall not conceal a danger one has foreseen |
| Fair Wager | Drovash | Once a day, out of fights, reroll a failed check | Shall honor any wager accepted; shall not cheat the unaware |
| Long Hunt | Hurrow | +10 on one wilds check a turn; you can track any quarry | Shall not hunt for sport; shall not enclose the wild |

**Oath conflict:** when two Burdens cannot both be honoured in a situation, the narrator declares it and the player chooses which Oath to honour; the other is breached. Each god offers one Oath.

## Professions

One profession at awakening (the Unwritten: at creation, as a learned trade), a second at Tier 3. Professions level separately (levels 1 to 70, evolving at 10 and 20 like classes), with their own small skill lists. They never raise tier. Recipes are data; output quality uses the rarity ladder.

- **Gathering:** Herbalist, Miner, Hunter, Fisher.
- **Crafting:** Alchemist, Smith, Leatherworker, Tailor, Jeweller, Enchanter, Scribe (runes), Cook.
- **Service:** Physician, Tamer, Merchant.

Crafters work recipes (`world/data/crafts.yaml`): one check with the profession's level behind it; a triumph makes a fine version one rarity up, a costly success wastes a material, a failure loses half of them. What beaten foes leave (hide, shell, bone, metal) is salvage to a crafter; it goes into better gear and finer tonics and meals. A smith, leatherworker, tailor or enchanter who does a great deed may come away with a rare part, and with it can improve a weapon or armour they already carry. Gatherers find materials where they are; common materials can also be bought in town and rift foes drop some. Each profession has one signature perk from level 1, more come with its evolutions. Besides weapons, armour and tonics, crafters make draughts and meals that restore mana or stamina, and charms that help one kind of check while worn (one at a time).

## Titles

Earned for firsts and feats: the first clear of a rift, defeating a foe a tier above, a famous deed. Each gives a small bonus (+2 to a stat, or +5 on one kind of check) and some unlock evolution options. Titles and Standing for public deeds need a **witness**: a person present, evidence carried away, or a Tallyhouse record.

Most titles are hidden until earned: the Ledger watches what a character does and names the deed when it is done. It is its own witness for these. Hidden titles together help any one stat by at most +2 and any one kind of check by at most +5; past that a title is a name and a story. A few rare ones give more: +4 to a stat, or +10 on one kind of check.

## Experience

XP comes from defeating foes (more for foes above the character's tier, very little for those below), clearing rift floors and closing cores, bounties, and story milestones. Profession XP comes from gathering, crafting and trade. The narrator names the kind of reward; the engine sets the amount.

## Standing

Standing is a value from -100 to +100, tracked per god, per faction and per notable person.

| Range | Meaning |
|---|---|
| -100 to -60 | Enemy of |
| -59 to -20 | Disfavored |
| -19 to 19 | Neutral |
| 20 to 59 | Favored |
| 60 to 100 | Beloved (Divine Favor available for gods) |

## Combat

Fights resolve in **exchanges** (usually 1 to 4). Each exchange the narrator shows what each foe intends, the player acts, and the engine rolls. Skills cost mana or stamina and may have cooldowns counted in exchanges.

## The Unwritten

Characters created as Unwritten have no class, no level and no blessing. A player chooses this at creation: in the Awakening the Ledger opens and the character closes it. It is the harder road. They can still absorb shards: they grow through affinities, skills, gear, allies and reputation. Their skill rank cap is their highest affinity rank (minimum 1), and their affinity cap is 3 at every tier.

- **No Ledger.** The Unwritten know their skills and affinities by practice and feel, not by reading them. The narrator names them in the character's own terms, never as Ledger lines.
- **Start.** In place of a class, someone from their origin's story teaches them one Common skill of their people's affinity, picked from three. They take a profession at creation as a learned trade, with the same list, recipes and profession levels, and a second at Tier 3 like anyone.
- **Renown.** The Unwritten earn XP like anyone, into **Renown** steps instead of levels: Renown 1 costs `xp_to_next(1)`, and each step after costs `xp_to_next` of the step it reaches. Each step adds 10 HP, 5 mana and 5 stamina, as a level does, and 1 free stat point, but no class gains and no class skills.
- **Crossings.** An Unwritten character's tier rises only by a **Crossing**, their Ascension Trial, witnessed by people, not a god: a challenge at the next tier, with the outcomes and prices of an Ascension Trial (Ascend, Setback, Breaking). The first Crossing, from Tier 0 to Tier 1, is open from Renown 1. Renown stops at 10 at Tier 0 and Tier 1, at 20 at Tier 2, and so on; the next step waits for the next Crossing, as a level does at an Ascension Trial. They never take a branch. Their Talent gains a facet each tier, like anyone's.
- **A later Oath.** A god may notice an Unwritten character like anyone. Only the character can choose to swear. Swearing ends the Unwritten path: the Ledger opens, their Renown step becomes their level (at least 1), they take a base class and its skill offer comes at once, and past class stat gains are not back-paid. They keep everything they learned.

## Death

At 0 HP a character is **Downed**. Each hostile exchange while Downed adds a **Last Breath** mark; three marks is death. With `permadeath = false` (default), death brings a **Reckoning**: the character returns at the last shrine. Each Reckoning costs more:

1. Lose the current level's XP progress.
2. Also lose all carried gear except equipped items.
3. Also lose one level and gain an Injury.
4. The fourth death is final.

With `permadeath = true`, death ends the timeline; the player may fork from an earlier turn.

The dead do not come back, with one exception: the Legendary skill One More Day gives someone dead one more day, until the next dawn, once ever for each person.

## Age

Age is recorded on the sheet (starting 16 to 30) and matters in story only. No rule spends it.

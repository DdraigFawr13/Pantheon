# Growth that stays true to each skill (MF23)

- **Status:** Approved 2027-01-02 (MF22.S16, D-325, form round `questions-true-growth-1`): every recommendation picked, no default vetoed, and "Yes, this is what I meant" to the examples.
- **Read with it:** D-317 (the rule, and Mana Blade's five ways), D-258 and `skill-growth.md` (how growth works), `affinity-growth.md` (the 27 affinity ways), D-117 (Level 10 evolutions).
- **The rule** (owner, 2027-01-02): "Stick to what it is meant to do or change it in more clever ways that make it adjacent or reminiscent of its core purposes", and "that should be true for all skill evolutions just to be clear".

- **S1 is built** (2027-01-02, D-325 "S1 as built"). Changed in the build: Sleeping Vine lets go after the fight's first turn unless Feeding Vine hits in it, since a vine that simply stays was worth about 30 points (`docs/playtests/true-growth-2027-01-02.md`). A trade shows all of the skill's own ways.

## Answer

A skill grows only in ways written for it. Its five ways are written soon after a character learns it, so they are there when it first grows. The shared ways are no longer offered. If a skill is ready to grow before its ways are written, the choice waits and nothing is lost.

## What was found

Counted on 2027-01-02 from the saves and the game's tables.

- **Skills held:** the six games in play hold 19 that can grow (D-317 counted 16 before three were learned in `Stair`). Mana Blade has its own ways; so has Conjure Weapon since MF22.S11. That leaves 17.
- **Close to growing:** Feeding Vine (`MainG`) needs 1 more successful use. Every other one needs 3 or more.
- **Time between learning and growing:** Mana Blade was learned on turn 1 and grew on turn 69. Feeding Vine has 4 of its 5 uses after 15 turns. One thread wrote, built and tested Mana Blade's five in about 35 minutes, the framework included.
- **Writing all of them first is out of reach.** D-317 took over "about 22 builds" from `skill-growth.md`, but that counted one way a skill. Five each for 663 skills are 3,315 ways. The largest build of ways so far made 27 (S7e), so that is about 123 builds (estimate).
- **A line for each skill that filters the shared ways (D-317's step 2) doesn't solve it.** What is left is still a shared way: Split It on Feeding Vine hits two foes, but says nothing about the vine.
- **The affinity's own ways are caught by the rule too.** They are true to the affinity, not to the skill, and D-317 already takes them from a skill with ways of its own. But the owner asked for growth that only an affinity's skills have (D-258). So one of a skill's five is its affinity's idea, done the way this skill would do it.
- **Level 10 evolutions belong to classes, not to skills.** Of the 76, 13 make the class's own trait stronger or change it. 63 keep the trait and add a separate bonus, and 51 of those bonuses are one of 13 that several evolutions share ("below half HP, +10 on defence" is on ten). They miss the rule as the shared ways do. One game in play has a class (`main`, an Elementalist at Level 4).
- **A character with affinities gets no evolution at Level 10.** It was left for later (`affinity-magic.md`, phase B) and no slice on the roadmap has it. `Stair` is at Level 5.
- **A skill that climbs to the next rarity** (five ranks and a shard) only gets bigger numbers. That is true to the skill, so it stays.

## Examples

Ideas, not yet played in fights; the builds set the numbers. Three of each skill's five.

| Skill | What it is for | Can be offered today | Instead |
|---|---|---|---|
| Feeding Vine | A vine on a foe that feeds you | Split It, Carry Through, After a Block, Bear Fruit | **Ripe Vine:** When the foe with your vine falls, the vine leaves you a fruit to eat later. **Sleeping Vine:** You may plant the vine before a fight, on somebody who doesn't notice. It wakes at full strength when the fight starts. **Feed a Friend:** You may let the vine feed your companion instead of you. Once in a fight, that gives them 1 hit back. |
| Tie Together | What moves one tugs the other | Split It, Half Price, Stop Short, Tie Two Skills | **Yank the Rope:** Once in a fight, you pull. The two foes crash into each other, and neither can block next turn. **Tied to Me:** You may tie one foe to yourself. Each time that foe hurts you, it loses HP too. But neither of you can run away. **Same Stumble:** When something keeps one of the two from attacking, the other's attack does less damage. |
| Mana Shield | Your mana takes part of the hurt for you | Strike Back, Half Price, Last All Day, Rewrite It | **Not Wasted:** After the shield has spent mana for you, your next Arcane skill costs less. **Shield Burst:** When the shield uses up your last mana, it bursts, and the foe that hit you loses HP. **Magic Feeds It:** When magic hits you, the part that the shield takes gives you mana instead of costing it. |
| Ice Bridge | A way across where there was none | Unseen, Last All Day, Stronger, Leave Ice | **No Way Back:** The bridge melts behind you, so nobody can follow. **Thin Ice:** The bridge holds your friends and breaks under anyone you name. **Ice Slide:** The bridge slopes the way you want. You cross in a moment, and can slide something heavy over. |

Ripe Vine is the Growth affinity's idea (Bear Fruit) done the vine's way, and Magic Feeds It is close to what Arcane is about.

**An evolution:** Rimecaller, for an Elementalist with Water and Frost ("Slows the field, freezes it, and is hardest to finish off"). Today it adds "below half HP, +10 on defence". Instead, **Freeze the Water:** once in each fight, when you hit a foe with Water, your next Frost spell freezes that water, and that foe can't attack next turn.

A fresh reviewer read the first draft; five ideas that copied another skill or a shared way, or were too strong, were replaced.

## Design

1. **Only own ways.** `skill_growth.fitting` returns a skill's own rows (`skill:`), and nothing for a skill without five. The shared and affinity rows stay in the table for growth already taken. An offer that stands open with shared ways when the rules change is withdrawn and made again. Own ways get a `did` each, so that two of the three offered still come from what the player did with the skill (D-258); Mana Blade's five have none yet and are drawn.
2. **Waiting.** An offer already waits while too few ways fit, and uses go on counting. New: the page says "ready to grow, its ways are being written", and the count of uses stays on the card (`progress` shows nothing today when too few ways fit). A trade of old Insight waits the same way.
3. **Nobody forgets one.** When a character learns a skill without ways of its own, `session finish` says so once, and the play thread tells the coordinator, who starts a build. A script lists every skill held in a save without ways.
4. **Writing five ways.** Say in one line what the skill is for. Each way serves that line or plays on it. One is the affinity's idea done this skill's way. Each opens a choice or a moment; a plain bonus is the last resort. A skill for outside fights needs texts the narrator follows, and no fight rule.
5. **Strength.** Alone, a way adds less than 5 points to the share of hard fights won (D-258). New: the best two of a skill's five are measured together too, as ways built on one core add up more than shared ones do (Mana Blade's were measured alone only, so its pairs are measured in S1). A usual hand stays under 85 % at Level 9 (D-251).
6. **What was chosen before.** No growth is taken away. A shared or affinity way already taken may be traded once for one of the skill's own, when those exist. In the games in play that is one skill: Mana Blade with Rewrite It in `Stair`. A skill that has Rewrite It and no ways of its own yet goes on choosing among the shared ones until it has.

## Builds

| Slice | What | New ways |
|---|---|---|
| MF23.S1 | The rules above; Feeding Vine, Hearthward and Grow Food (`MainG`); Mana Blade's pairs measured | 15 |
| MF23.S2 | Swear an Oath, Tie Together, Mana Shield and Held Edge (`Stair`) | 20 |
| MF23.S3, S4 | The ten skills of the other games, each game when it is played again | 50 |
| After that | A small build when a character learns new skills | 5 a skill |
| MF23.S5 | The design of evolutions for characters with affinities, growing out of the skills they use most, with a form of its own; before `Stair` reaches Level 10. Docs only | |
| MF23.S6 | Their build, after that form | |
| Later | The 76 class evolutions, when a character with a class gets close to Level 10 | |

Each build lists its new ways for a veto afterwards, as in MF16. S1 and S2 change the same files, so they run one after the other.

## What could go wrong

- It is steady work: whoever plays many new characters needs many builds. Writing for held skills only keeps it small, but a new character starts with skills that may have none yet.
- If the owner plays a lot while no thread builds, a growth may wait for some turns.
- Feeding Vine may grow before S1 is built. It would then be offered the shared ways, and can trade the one taken.

## Rejected

- **All 663 skills first:** about 123 builds (above), most for skills nobody will pick up.
- **Shared ways filtered by a line a skill:** cheaper (a few builds, estimate), but it gives the kind of choice the owner turned down.
- **The narrator makes up a way during play:** the engine owns every number and rule (ENG-01), so a way made up in a scene would do nothing.

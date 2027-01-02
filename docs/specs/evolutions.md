# Level 10 evolutions for characters with affinities (MF23.S5)

- **Status:** Approved 2027-01-02 (D-327, form round `questions-evolutions-1`, closed): the owner took every recommendation, said the examples are what they meant, and vetoed nothing. **Built 2027-01-02** (MF23.S6, D-327 "S6 as built"): the whole choice, and the four for Mana Blade and Conjure Weapon. Their texts and numbers as they are now: `world/data/skill_evolutions.yaml`; the section "Changed in the build" says what differs from here.
- **Read with it:** D-317 and D-325 (the rule), `true-growth.md` (five ways a skill), `skill-growth.md`, D-136 (affinity magic, phase B), D-117 (class evolutions).
- **The rule** (owner, 2027-01-02): "Stick to what it is meant to do or change it in more clever ways that make it adjacent or reminiscent of its core purposes", and "that should be true for all skill evolutions just to be clear".
- **Answered before** (owner, 2026-12-13, round `questions-affinity-1`): evolutions come "At each tier's Ascension Trial, offering 2 to 4 options built from your affinities".

## Answer

At the Level 10 Trial one skill evolves. At Level 8 the player picks two of their three most used skills. After the Trial they choose one of four evolutions: two for the first skill, one for the second, and one that joins both. Each is written for that character's skills, between Level 8 and the Trial.

## Today

- A character with affinities who passes the Level 10 Trial rises to Tier 2 and Level 11. Skills that have grown twice may grow a third time, and another affinity may wake. There is no choice to make (`trials._end` asks `evolution_options`, which lists rows for a class only).
- A character with a class chooses an evolved class and gets +5 to its main stat (`progression._EVOLUTION_BONUS`).
- `Stair` is the closest game: Level 5 on turn 75. Its most used skills are Mana Blade (6 successful uses), Conjure Weapon (2) and Swear an Oath (1), read from its save on 2027-01-02.

## How it differs from growth

| | A way to grow | An evolution |
|---|---|---|
| When | after 5, 15 and 30 successful uses | once a Tier, after the Trial |
| Which skills | every skill that is used | one of the two the player picked, or both joined |
| What it changes | a side of the skill: its price, its aim, what it leaves | how the skill is played: each one brings a new choice or a new thing to use it on |
| Name | the player's, after two growths | a name of its own, which stands beside the skill's (built so: the skill keeps its name, so there is nothing to turn down) |

## Rules

1. **Picking two.** At Level 8 the page shows the three skills with the most successful uses (`skill_clean_uses`; a tie goes to the one learned first). Only skills that can grow count. If fewer than three have been used, other skills that can grow fill the places. The player picks a first and a second; that is when writing starts, so the picks then stand. If none are picked when the Trial is passed, the game asks then.
2. **Four choices.** First skill: one evolution that takes its purpose further, and one that turns the same purpose on something new. Second skill: one. Joined: one that gives a reason to use both, in the same fight, or in the same scene if either is only for outside fights. A character with one skill that can grow has its two; one with none has no choice to make, and is asked once it learns one.
3. **Reading them early.** They stand on the Character page as soon as they are written, so the owner can say if one misses.
4. **Choosing.** After a passed Trial, between turns, never in a fight. The choice is for good. A Setback or a Breaking changes nothing.
5. **Nothing is lost.** The skill keeps its rule, rank, rarity, uses and growth, and goes on growing. The evolution is added. A joined one is added to both skills, and both stay.
6. **The stat.** +5 to the stat that the evolved skill rolls, as a class evolution gives. For a skill that can roll either of two, and for a joined one whose skills differ, the player chooses.
7. **If the evolutions aren't written yet,** the choice waits until all of them are, as with growth (D-325), and the page says so. The Trial doesn't wait.
8. **Every Tier brings one more.** The next may go to the same skill or another. What Level 20 offers is designed when a character gets near.
9. **A class character** keeps class evolutions; those are redone when one gets close to Level 10 (D-325).

## Writing an evolution

1. Say in one line what the skill is for: the line its five ways were written from.
2. Each evolution serves that line or plays on it. Test: with its name covered, can you tell which skill it belongs to?
3. It brings a choice, or something new to use the skill on. A plain bonus is not an evolution.
4. It repeats none of the skill's five ways, its late trick, or another skill.
5. It has a side for fights and one for outside them. For a skill that is only for outside fights, one side is enough, told so that the narrator can follow it.
6. It is played in test fights, alone and on top of two growths.

## Examples

Written for skills the owner's characters hold. Numbers are first guesses. The first four are what `Stair` would be offered if it picked Mana Blade and Conjure Weapon. For Feeding Vine and Ice Bridge one is shown; as a first skill each would have two.

| Skill | What it is for | Evolution | In a fight | Outside a fight | One clever use |
|---|---|---|---|---|---|
| Mana Blade | A blade that passes through blocks and siphons mana | **Stealing Blade** (further) | Besides mana, the blade siphons what the foe is doing, and keeps it until you use it. Hit a foe that is about to make a heavy attack: that attack does half its damage, and your next weapon attack that hits does 50 % more. Hit a foe that is blocking: you keep its block, and once, when you choose, it stops half the damage you take in a turn. You can keep one thing at a time. | The blade can lift a spell off one thing and keep it for an hour. Touch another thing with it, and the spell is on that one. | Move the alarm spell from the gate to the guard's own boots. |
| Mana Blade | the same | **Bloodless Blade** (something new) | Once for each foe, you may let the blade pass through the foe as it passes through a block. It loses no HP. Instead you siphon everything it has: up to 16 more mana, it can't attack this turn or next turn, and talking it into giving up gets +2. | The blade can pass through a person without a scratch and cut only the magic in them, such as a curse or a charm. | Win against somebody you don't want to hurt. |
| Conjure Weapon | The weapon that the moment needs, and another right after | **Copy Weapon** | A new shape: a copy of what the foe uses, its claws too. It answers what that foe does this turn. Heavy attack: yours does 50 % more damage, and its attack does half. Plain attack: its attack does half. Block: yours gets through. As with any shape, never twice running. | You can copy any weapon you see. Nobody can tell the two apart by looking. The copy lasts for an hour. | Leave the copy in the captain's rack and walk off with the real one. |
| Both joined | | **Weapon-Eater** | If you hit with Mana Blade while you hold a weapon you made, the blade may swallow it. You get up to 10 mana back, and until it swallows another, Mana Blade also does what that weapon does, at about a third of its strength. Its edge goes on the next weapon you make. | The blade can swallow anything you conjured. You get the mana back, and the blade can take that thing's shape once. | Eat your rope, and later let the blade be a rope. |
| Feeding Vine | A vine on a foe that feeds you | **Hungry Vine** | Each turn, you choose what the vine drinks for you. Blood: you heal, as now. Mana: you get up to 5 mana back instead. Strength: your next attack does 15 % more damage instead. The vine grows and weakens the foe's attacks as before. | Plant it on something and choose what it drinks out of it: the water, the colour or the heat. | Let it drink the heat out of a forge, and walk through. |
| Ice Bridge | A way across where there was none | **One Bridge** | Nothing. | All the bridges you make are one bridge. Once a day, you may step onto one and off at another that you made the same day and that hasn't melted. | Make one at the back gate before you go in at the front. |

**Held apart from what exists.** Interrupt, Heavy Parry and Notch stop a heavy attack; Stealing Blade keeps it for you. Break a Spell ends a spell; Stealing Blade moves it. Calm also keeps a foe from attacking; Bloodless Blade is Mana Blade's siphon taken whole, and works once on a foe. Swallow a Weapon weakens a foe for good; Copy Weapon answers one move. Every Weapon and Let It Fly use your own shapes. One More Swing repeats a shape once, without the blade.

**Turned down while writing:** Mana Blade through one foe into the next (Split It and Carry Through again, which the owner turned down); Mana Blade that takes a foe's strength for good (Drain Strength made longer, and without blocks the blade has nothing to pass through); a blade that swallows a made weapon for 50 % more damage (a plain bonus); Conjure Weapon with two shapes in one (Every Weapon does it); a vine that passes your burns to the foe (foes put no such thing on a character). A fresh reviewer read the first draft, and three of these went out on its findings.

## Changed in the build

- **A foe that you hit cleanly doesn't attack you that turn** (the game's own rule, `combat._LANDED`), so "its attack does half damage" on a hit did nothing. Stealing Blade now also takes a heavy attack when the hit comes at a cost, and only then is that attack weaker. Copy Weapon and the swallowed spear work hit or miss, as the real spear does.
- **Bloodless Blade** works at a cost too, and the foe can't attack for three turns after that one, not one. Otherwise it lost more fights than it won.
- **Every number went up**: `world/data/skill_evolutions.yaml`, measured in `docs/playtests/evolutions-2027-01-02.md`.

## Measured in the design


Played 2027-01-02 in the game's own engine with a scratch copy of each rule: a Level 15 character whose Mana Blade and Conjure Weapon have both grown twice, against four kinds of hard fight, 150 fights of each (600 a row).

| Evolution | Hard fights won in 100 | Change |
|---|---|---|
| none | 42.3 | |
| Stealing Blade | 45.0 | +2.7 |
| Bloodless Blade | 40.5 | -1.8 |
| Copy Weapon | 45.5 | +3.2 |
| Weapon-Eater | 45.5 | +3.2 |

- With 600 fights a row, a gap of up to about 5 points can be chance (estimate), so this shows that none of them is far too strong and does not rank them. S6 plays many more fights.
- Left out of these fights: the block that Stealing Blade keeps, Bloodless Blade's +2 on talking a foe down, and what Weapon-Eater does with a thin sword or a hammer.
- Bloodless Blade costs a turn of damage, so it wins fewer fights. It is for winning without blood; S6 makes sure that it is worth its turn.
- All of them stay far below the 10 points allowed below, and the owner wants an evolution clearly stronger. So S6 raises their numbers, without changing what they do.

Not tried: Hungry Vine and One Bridge, and any of them in a told scene.

## Strength

An evolution comes once in ten levels, so it may do more than a way to grow: alone it may add up to 10 points to the share of hard fights won at Tier 2, where a way stays under 5 (the owner's answer: "Clearly stronger: up to 10 more hard fights won in 100"). No hand passes the 85 % line (D-251).

## Affinities

Phase B of affinity magic named three things (D-136): upgrade, wake and fuse. Upgrade becomes one skill evolving, fuse becomes the joined evolution, and wake needs nothing new: another affinity may wake with each Tier already.

## For the build (MF23.S6)

- **S6:** the picks at Level 8, the choice after the Trial, the card on the Character page, the waiting line, +5, and the script of D-325 (3) also lists a character who picked and has no evolutions written. With it, the four for `Stair` if it has picked by then; else they come in a small build of their own at its Level 8. A test character proves the rules until then.
- Afterwards, a small build of four for each character that reaches Level 8.
- An evolution is a row with its skill or two skills, a text for fights and one for outside, and a rule in the same shape as `engine/own/skill_ways.py`. It is no growth: it takes no place in `skill_growth` and doesn't count toward a third one. Rewrite It never gives one.
- New events keep the picks and the evolution; old saves load with none. No affinity character in the saves is past the Trial.
- `trial_resolved` already carries `evolution_due`; for a character with affinities, whether the choice is open is worked out from the state instead: Trial passed, no evolution taken this Tier, and every one offered is written. So writing them later opens it between turns.

## What could go wrong

- **Writing in time.** Four evolutions must be written and tested between Level 8 and the Trial. If the owner plays both levels in one sitting, the choice waits.
- **The picks narrow the surprise.** The player knows from Level 8 which skills may evolve. That is the price of having all four written for them.
- **Strong pairs.** Two of Mana Blade's ways and an evolution add up. S6 measures the evolution on top of its skill's best two ways.

## Rejected

- **An evolved role from the two strongest affinities, like a class:** it gives the character a bonus that belongs to no skill, which is what 63 of the 76 class evolutions do and what the rule is against. The owner left classes because they make characters "feel less unique". It was a choice on the form; not taken.
- **A stronger form of an affinity:** one rule for every skill of that affinity can't be true to each of them. It was a choice on the form, because phase B named it; not taken.
- **Evolutions for every skill first:** more than two for each of 663 skills, most for skills nobody picks up (the reason in D-325).
- **All of a character's skills evolve at once:** nothing to choose, and as many builds as skills.

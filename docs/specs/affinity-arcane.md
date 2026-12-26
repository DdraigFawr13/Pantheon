# Arcane: its skills and two paths (MF15.S3)

- **Status:** Proposed (2026-12-26). Waits on round `review-arcane-1` on the form inbox. The owner approved only the idea, "your mana is the weapon, and each spell in a row hits harder and costs more" (D-247). Nothing is built, and no build starts before the owner has read the report on all skills (owner, 2026-12-26: skills should be "varied and interesting" and usable "in clever ways").
- **Read with it:** `affinity-own.md` (terms, path rules, the strength band), `ability-text.md` (the writing standard), `docs/names.md`.

**Arcane is only mana.** Other affinities spend mana to make something; Arcane makes the spending a choice each turn. Counterspell and Turn Back Time stay Space's.

**Defaults on the form:** Intellect; a rare affinity; 22 skills, 5 joined skills, 1 Epic; no row in `elements.yaml`, as the other rare ones.

## Paths

| Skill | Kind | What the player reads |
|---|---|---|
| Gather Power | Common block | Block. Your power goes up by 2 instead of 1. |
| Release Power | Uncommon attack, needs power | 1 hit, and 1 more for each power. It uses all your power. |
| Mana Shield | Common block | Block. For the rest of the fight, half the HP an attack would cost you comes out of your mana instead, while you have any. |
| Arcane Storm | Uncommon attack | 1 hit. If you pour any mana in, every other foe loses 1 hit too. |

**Spells in a Row (`in_a_row`, order 1).** Stock `power`, 3 at most.
- A turn in which you use a skill that costs mana, of any affinity, hit or miss: `power` +1. Gather Power adds 2 instead. Release Power adds none.
- Each `power`: +4 on attack spells, and every skill that costs mana costs 2 more.
- At 3 `power`, a clean attack spell does +1 hit.
- A turn without a spell: `power` goes to 0.
- Release Power: +1 hit for each `power`, all spent.

**Mana You Pour In (`pour`, order 2).** The player's choice on an Arcane attack: 0 to 3 measures of 6 mana, +1 hit each. A miss loses the mana.
- Mana Shield: for the fight, half the HP a blow costs is paid from mana (1 mana for 1 HP) while there is any.
- Arcane Storm: with 1 measure or more, every other foe within reach loses 1.

**With both:** a turn with mana poured in adds 1 more `power`.

**D-199's test:** each is what Arcane is at heart (mana as the weapon), gives a choice every turn (go on, stop or release; how much to risk), and can be guessed from its name.

## Measured

A throwaway prototype on the real engine, rules added in memory; `balance_kits.measure`, `BALANCE_LEVEL=1`, scripted moves, 1,000 seeds. Wins in percent. The last column is the share that wins three elites in a row with HP given back and no rest for mana, and the mean mana left of about 60.

| Kit | One foe | Three minions | Elite | Offense | Defense | Three elites, mana left |
|---|---|---|---|---|---|---|
| Arcane Bolt and Arcane Ward, no path | 99.9 | 99.7 | 82.6 | 0.68 | 7.4 | 57, 45 |
| Spells in a Row | 100 | 87.1 | 92.9 | 1.29 | 5.7 | 63, 13 |
| the same, Common skills only | 100 | 87.1 | 89.1 | 1.00 | 5.7 | 52, 9 |
| Mana You Pour In | 100 | 98.2 | 92.4 | 1.65 | 9.6 | 65, 10 |
| the same, Common skills only | 100 | 93.6 | 92.4 | 1.24 | 9.6 | 65, 10 |
| Both | 100 | 95.9 | 94.3 | 1.90 | 8.7 | 66, 10 |

- **Every path kit is inside the band with its first numbers.** Knobs, if a build moves them: 4 attack, 2 mana, 6 mana a measure, half the HP.
- **`power` falling by 1 instead of to 0** (200 seeds): elite 92.5 against 92.0, so it is the owner's choice by feel.
- **The row fed by nine other affinities' attack spells** (200 seeds): 88.5 to 94.0 against an elite, 80.5 to 88.5 against minions.
- **A weak spot** (200 seeds): without Mana Shield, pouring in everything every time wins as much against an elite (86.5) as choosing, and more against minions (99.5 against 86.5). Choosing only leaves more mana (43 against 29 after one fight).
- **Turned:** Seeking Bolt with 3 turns between uses won 98.0 against an elite (200 seeds). With 5 turns 95.8, once a fight 92.5 (400 seeds), so it is once a fight.
- **Single skills** (200 seeds): Spells in a Row with Draw In Mana 93.5 and with Arcane Beam 89.5 against an elite.
- **Not measured:** Mana Step, Shape a Spell, Burst Magic, Drain Magic, Mana to Health, Spell in a Bottle, the joined skills and the Epic. The build measures them; Shape a Spell and Two Spells at Once are the likeliest to need smaller numbers.

Prototype and generators for this file and the form: `pantheon-plan/tools/arcane/` in the project files.

## Skills for fights

| Skill | Kind | What the player reads |
|---|---|---|
| Arcane Bolt | Common attack, your starting skill | 1 hit. Your next attack has 10 more chances in 100 to hit. |
| Arcane Ward | Common block | Block. You have 10 more defence for 2 turns. |
| Mana Blade | Common weapon attack | 1 hit, and you get 4 mana back. It costs stamina and no mana, so it isn't a spell. |
| Draw In Mana | Common block, 3 turns between uses | Block, and get back 15% of your mana. Outside a fight, draw the mana out of a magic thing you touch: a lock, a trap or a lamp stops working until tomorrow. |
| Mana Step | Common move, 3 turns between uses | No attack lands on you this turn. Outside a fight, take up to 5 steps on thin air. |
| Shape a Spell | Uncommon block, 3 turns between uses | Block, and choose what your next attack spell does, from any affinity: it also hits a second foe, or it goes through a block, or it costs no mana. |
| Burst Magic | Uncommon attack | 1 hit. If one of your skills has left something on the foe, such as burning or frost, that ends and this does 1 more hit. |
| Arcane Beam | Uncommon attack | 1 hit, and 1 more if you also hit this foe with it last turn. |
| Drain Magic | Uncommon attack | 1 hit. The foe's attacks do less damage for 2 turns, and you get back 10% of your mana. |
| Seeking Bolt | Uncommon attack, once a fight | 1 hit. It needs no roll, can't miss and goes through a block. |
| Mana to Health | Uncommon heal, 2 turns between uses | Heal about 10% of your HP, or of a friend's. |

- Mana Blade and Draw In Mana cost stamina, so a turn of either ends the row.
- Shape a Spell costs mana, so it keeps the row going while you block.
- Burst Magic ends one condition that a skill of yours put on the foe, the player's choice if there are more.

## Skills for outside fights

| Skill | Kind | What the player reads |
|---|---|---|
| Find Magic | Comes free | Tell which things around you are magic. |
| Magic Mark | Comes free | Leave a mark that only people you choose can see. You feel it when somebody touches it. |
| Magic Trail | Cheap to learn | See the trail a spell left behind, and follow it to whoever cast it. |
| Feed Magic | Cheap to learn | Put mana into a magic thing that has run dry, and it works once more. |
| Study an Item | Common | Learn what a magic item does before you use it. |
| Break a Spell | Uncommon | End a ward, a magic lock or a curse on a thing. A roll decides. |
| Spell in a Bottle | Uncommon, one bottle at a time | Put one of your Common spells in a bottle and pay its mana now. Later you, or anyone you give it to, can throw it once for no mana. |

- Spell in a Bottle: throwing it is a turn's attack at no mana. It counts as a spell in a row, and no mana can be poured into it. A bottle holds until it is thrown.

## Joined skills and the Epic

| Skill | Kind | What the player reads |
|---|---|---|
| Spellfire | Arcane + Flame | 1 hit, and the foe burns for 2 turns, or 3 if your power is 3. |
| Charged Blade | Arcane + Iron | 1 weapon hit. It costs stamina, but it still counts as a spell in a row. |
| Cool Head | Arcane + Mind | Block. For 3 turns your spells don't cost more as your power grows. |
| Two Spells at Once | Arcane + Song | Once a fight. Next turn you cast two Common spells and pay for both. |
| Blood for Mana | Arcane + Blood | Lose 8% of your HP and get back 20% of your mana. |
| Boundless Mana | Epic, once every two days | Your mana fills up completely, in a fight or outside one. |

## Mix names (for S0, which holds all 180; the owner sees these on this round)

Flame: Fireworks Mage, Frost: Winter Wizard, Water: Wishing Well Mage, Storm: Bottled Storm Mage, Wind: Flying Carpet Mage, Stone: Stone Circle Mage, Iron: Wizard Knight, Growth: Fairy Ring Mage, Beast: Griffin, Light: Lighthouse Mage, Shadow: Warlock, Life: Unicorn, Death: Lich, Mind: Library Sage, Song: Choirmaster, Binding: Rune Binder, Space: Stargazer, Blood: Blood Sorcerer, Spirit: Tarot Mage, Force: Battle Mage, Poison: Cauldron Mage. Alone: Arcane Mage. As a further affinity: "of Wonders". Sand, Illusion and Time name their pair with Arcane in their own forms, and Conjuring and Summoning may do the same.

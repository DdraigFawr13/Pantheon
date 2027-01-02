# Work on gear, and weapons made by magic

What the game does with upgraded gear (D-307), made weapons and the edge (D-306, D-308), as built in MF21.S3 (D-309). Each number lives in data: `world/data/crafts.yaml` `work`, and the `weapon` field of the two skills in `world/data/affinities/arcane.yaml` and `conjuring.yaml`. What was measured: `docs/playtests/weapon-magic-and-gear-2027-01-01.md`.

## Work on a piece

Any weapon, armour or charm that is not a keepsake or Oath gear can be improved outside a fight, while the character is on their feet. It takes no turn. On the page: the Character tab, the gear list, "Improve this piece". Each copy of an item keeps its own work, through a switch, a save, a replay and a smith's improvement.

| Work | Opens | Costs | Does |
| --- | --- | --- | --- |
| A star, up to 5 | one each at Levels 2, 4, 6, 8 and 10 | 1, 2, 3, 4, then 5 salvage, each times the piece's tier | see below |
| One tier more | at 3 stars, up to the character's own tier and Tier 8 | the piece's tier in stairglass, and the salvage its stars would have cost more at the new tier | see below |
| A rune, one a piece | Level 5 | the piece's tier in stairglass | see below. A new rune takes the old one's place, with all its uses |

An Unwritten character counts Renown steps in place of Levels. What counts as salvage for a crafter, such as plates and pelts, pays here too.

| Kind | Each star | Each tier above its own |
| --- | --- | --- |
| Weapon | 1 more damage for each tier of the piece | 6 more damage |
| Armour | 1 block point for the first star; the others add none, but a rune gets one more use from each | 2 block points |
| Charm | +1 on its check | +1 on its check |

Work on armour never takes the last 3 points off an attack.

**Runes.** A stat rune gives +1 on rolls with that stat. Two runes for the same stat give no more than one. A mana or stamina rune gives back up to 2 and the piece's tier: on a weapon when a weapon attack hits (once an attack, and never for a spell), on armour when an attack takes HP from you, on a charm when you roll its check. It has 2 uses and one more for each star, and they all come back with a full rest. A use is spent only when it gives something back.

**Which copy.** The first copy is the one in use. Each button names the copy as the page showed it, so a second tap, or one from an old page, is refused and costs nothing. When copies differ and the story takes some away, the engine refuses until the narrator names the copy. A sale or a recipe takes plain copies first, and a recipe never takes one with work on it.

**Found with work on it.** A rewards row can give an item `stars`, a `rune` and `scale_tier: true` (the character's own tier). A found piece never has more than the character could have put on it at that Level.

## A made weapon and the edge

A skill with a `weapon` field makes a weapon (`makes`) or gives the weapon in hand an edge (`attacks`). Today one skill does each.

- **Made:** +1 to hit and 6 more damage. It stays in hand after the attack and covers the character's own weapon, whose stars and rune rest meanwhile. It ends when the player dismisses it, switches weapon, goes down or has a full rest. It is not an item: it can't be sold, given or improved.
- **The shapes** (D-319): an axe, a hammer, a spear, a thin sword and a round shield, for everybody who has the skill, and a staff with Walking Staff. What each does to the attack that makes it is in the path The Right Weapon; any word for a shape will do (rapier, buckler).
- **The other hand** (`GameState.other_hand`): a round shield goes there, beside a made weapon or the character's own, and takes `cover` percent off every attack for as long as it is held. A second weapon goes there only when two are made at once, and adds `second` percent of its damage to weapon attacks, never to spells. One or the other: a new one takes the old one's place. A new main weapon leaves the other hand as it is.
- **When they end:** the other hand empties whenever the made weapon would end. If the made weapon alone leaves the hand, the second weapon is then the one in hand, and a shield stays.
- **The edge:** 3 more damage on each hit of the next 2 weapon attacks. A miss uses one up; a block does not. It counts for weapon attacks only: a spell neither gets it nor uses it up. A second edge starts the count again and never adds to the first. Without a weapon in hand, sharpening is refused before it costs anything.
- **Both grow:** 1 more damage at 35 Intellect, and 1 more for every 15 after that, at most 8.
- **The stat rolled** for these two attacks is Vigor for a strong one or Agility for a quick one. When the call names another stat, the better of the two counts, and Vigor when they are equal.

Saves from ChatGPT's version don't say which skill made a weapon. They load, and the one skill that could have made it counts.

## A weapon that leaves the hand (D-316)

- **Who says so:** the scene, with `weapon_in_hand` before the choices: `dropped` or `thrown` (the character can pick it up again), `given` or `taken` (the story gives it back), `gone` (a made one ends), `back`, or `kept` when the scene only seemed to let go. In a fight it leaves the hand only when the player's own move says so; no foe takes it.
- **While it is out of the hand:** its numbers don't count, and a skill that puts an edge on a weapon or is listed in `world/data/weapon_skills.yaml` is neither offered nor accepted. No choice may use it by name. Other Strikes, spells and bare hands still work. When a made weapon leaves the hand, the character's own is in use again.
- **Getting one back in a fight:** a guard with `take_up`, `it` for the one on the ground or the id of another weapon they carry. The turn is a block, and the weapon is in hand at its end whatever is rolled. With an empty hand and a weapon within reach, the menu must offer it.
- **Getting it back otherwise:** after a fight that is won or settled the character picks it up by themselves. Outside a fight, `back` or "Equip" on the page does it. A made one ends as before.
- **Which weapons:** any. No rule tells a blade from a hammer, and the cards of these skills say so and name what is in hand.

## Check it

    uv run pytest tests/engine/test_equipment.py tests/engine/test_weapon_magic.py tests/engine/test_two_hands_d319.py tests/engine/test_gear_and_magic_faults_d309.py
    uv run pytest tests/test_session.py -k equipment
    uv run pytest -n auto -m kit_fights
    uv run python scripts/balance_gear.py

The page: open the gear list at 360 and 390 px, pick each kind of work, read the cost and what the piece becomes, tap once, and see that the story's turn has not moved on and the buttons work again.

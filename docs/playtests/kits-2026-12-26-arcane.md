# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.181: 1000 seeds a row, a level-2 character on the affinity ruleset, no armour, rank 1 skills.

Only 23 of 433 kits: arcane.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Arcane today | 0.85 | 7.3 | 0.00 | 0.27 | 100% | 88% | 94% | baseline |
| Arcane Ward, only when needed | 0.85 | 7.3 | 0.00 | 0.27 | 100% | 88% | 87% | to compare |
| Spells in a row | 1.03 | 6.3 | 0.00 | 0.11 | 100% | 90% | 94% | yes |
| Spells in a row, Common | 1.00 | 6.3 | 0.00 | 0.11 | 100% | 90% | 94% | yes |
| Mana you pour in | 1.43 | 7.3 | 0.00 | 0.15 | 100% | 94% | 97% | yes |
| Mana you pour in, Common | 1.54 | 7.3 | 0.00 | 0.15 | 100% | 91% | 97% | yes |
| Mana you pour in, never | 0.85 | 7.3 | 0.00 | 0.15 | 100% | 91% | 93% | to compare |
| Mana you pour in, all of it each time | 1.55 | 7.3 | 0.00 | 0.15 | 100% | 94% | 96% | to compare |
| Spells in a row and mana you pour in | 1.70 | 8.6 | 0.00 | 0.30 | 100% | 94% | 97% | wins 97.2% of elite, over 97.0% |
| Spells in a row and mana you pour in, apart | 1.58 | 8.6 | 0.00 | 0.30 | 100% | 94% | 97% | to compare |
| Mana Blade | 0.85 | 7.3 | 0.00 | 0.27 | 100% | 88% | 94% | to compare |
| Draw In Mana | 0.85 | 7.3 | 0.00 | 0.27 | 100% | 88% | 94% | to compare |
| Mana Step | 0.85 | 9.8 | 0.27 | 0.62 | 100% | 93% | 92% | to compare |
| Shape a Spell | 0.85 | 7.0 | 0.00 | 0.23 | 100% | 94% | 90% | to compare |
| Burst Magic | 0.77 | 7.3 | 0.14 | 0.27 | 100% | 88% | 92% | to compare |
| Arcane Beam | 0.76 | 7.3 | 0.00 | 0.27 | 100% | 88% | 91% | to compare |
| Drain Magic | 0.71 | 7.3 | 0.15 | 0.27 | 100% | 88% | 92% | to compare |
| Seeking Bolt | 0.87 | 7.3 | 0.00 | 0.27 | 100% | 88% | 96% | to compare |
| Spells in a row with Spellfire | 1.21 | 6.3 | 0.00 | 0.11 | 100% | 90% | 95% | yes |
| Spells in a row with Charged Blade | 1.18 | 6.3 | 0.00 | 0.11 | 100% | 90% | 94% | yes |
| Spells in a row with Cool Head | 0.99 | 6.3 | 0.00 | 0.13 | 100% | 90% | 94% | yes |
| Spells in a row with Two Spells at Once | 1.13 | 6.7 | 0.00 | 0.13 | 100% | 96% | 94% | yes |
| Mana you pour in with Blood for Mana | 1.43 | 7.3 | 0.00 | 0.15 | 100% | 94% | 96% | beats the same kit without its joined skill in nothing |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it works only once a foe has fallen:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Arcane today: Arcane Bolt over and over, and Arcane Ward for a heavy attack or while no foe attacks.
- Arcane Ward, only when needed: Arcane Bolt over and over, and Arcane Ward once a heavy attack shows.
- Spells in a row: Gather Power to begin on a tough foe and for a heavy attack, Release Power when it finishes the foe or at 3 power, or else Arcane Bolt.
- Spells in a row, Common: Gather Power to begin on a tough foe and for a heavy attack, and Arcane Bolt.
- Mana you pour in: Arcane Storm with 6 mana into a crowd, Arcane Bolt with as much mana as the foe has hits for, and Mana Shield or a plain block for a heavy attack.
- Mana you pour in, Common: Arcane Bolt with as much mana as the foe has hits for, and Mana Shield or a plain block for a heavy attack.
- Mana you pour in, never: The same with no mana poured in.
- Mana you pour in, all of it each time: As much mana as there is in every Arcane Bolt.
- Spells in a row and mana you pour in: Both of the above.
- Spells in a row and mana you pour in, apart: The same; the paths never meet.
- Mana Blade: Mana Blade under two thirds of the mana, then as Arcane today.
- Draw In Mana: Draw In Mana as the block, then as Arcane today.
- Mana Step: Mana Step as the block, then as Arcane today.
- Shape a Spell: Shape a Spell as the block, then as Arcane today.
- Burst Magic: Drain Magic, then Burst Magic, then as Arcane today.
- Arcane Beam: Arcane Beam on a tough foe, then as Arcane today.
- Drain Magic: Drain Magic on a tough foe, then as Arcane today.
- Seeking Bolt: Seeking Bolt on a tough foe, then as Arcane today.
- Spells in a row with Spellfire: Spellfire on a tough foe, then as Spells in a row.
- Spells in a row with Charged Blade: Charged Blade on a tough foe, then as Spells in a row.
- Spells in a row with Cool Head: Cool Head as the block, then as Spells in a row.
- Spells in a row with Two Spells at Once: Two Spells at Once as the block, then as Spells in a row.
- Mana you pour in with Blood for Mana: Blood for Mana as the block under two thirds of the mana, then as Mana you pour in.

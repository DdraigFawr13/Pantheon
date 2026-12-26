# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.178: 1000 seeds a row, a level-1 character on the affinity ruleset, no armour, rank 1 skills.

Only 17 of 410 kits: poison.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Poison today | 0.73 | 7.4 | 1.16 | 0.16 | 100% | 100% | 92% | baseline |
| Doses that add up | 0.93 | 7.4 | 1.17 | 0.16 | 100% | 100% | 96% | yes |
| A poisoned weapon | 0.95 | 7.4 | 1.13 | 0.16 | 100% | 100% | 97% | yes |
| The poison in you | 1.26 | 7.2 | 0.31 | 2.87 | 100% | 96% | 95% | yes |
| Doses and poison in you | 0.93 | 9.1 | 0.38 | 3.14 | 100% | 100% | 96% | yes |
| Doses and poison in you, apart | 0.93 | 7.2 | 0.61 | 2.87 | 100% | 96% | 94% | to compare |
| Venomous Bite | 1.03 | 7.4 | 1.13 | 0.16 | 100% | 100% | 97% | yes |
| Poison Thorns | 0.92 | 15.1 | 0.41 | 1.58 | 100% | 100% | 97% | yes |
| Toxic Wind | 1.08 | 7.4 | 1.17 | 0.16 | 100% | 100% | 96% | yes |
| Kill or Cure | 0.93 | 7.4 | 1.15 | 0.16 | 100% | 100% | 96% | yes |
| Bad Blood | 1.43 | 7.2 | 0.30 | 2.87 | 100% | 96% | 96% | yes |
| Delayed Poison | 1.01 | 7.4 | 0.99 | 0.16 | 100% | 100% | 97% | to compare |
| Burnt and poisoned skin | 1.52 | 7.4 | 1.16 | 0.16 | 100% | 100% | 99% | to compare |
| Bad Reaction | 1.68 | 7.4 | 1.16 | 0.16 | 100% | 100% | 99% | to compare |
| Poison Fog, burnt | 1.02 | 7.4 | 1.14 | 0.16 | 100% | 100% | 99% | to compare |
| Sleep Dart | 0.73 | 7.4 | 0.61 | 0.16 | 100% | 100% | 90% | to compare |
| Acid | 0.72 | 7.4 | 1.10 | 0.16 | 100% | 100% | 93% | to compare |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it works only once a foe has fallen:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Poison today: Poison Dart, and Toxic Skin for a heavy blow.
- Doses that add up: Heavy Dose on a foe that needs more than a hit, Poison Dart otherwise, Paralyse for a heavy blow.
- A poisoned weapon: Poison Your Weapon first, then Heavy Dose and Poison Dart, and Paralyse for a heavy blow.
- The poison in you: Drink Poison for a heavy blow, Pass It On whenever it carries some, Bitter Medicine when hurt, Poison Dart otherwise.
- Doses and poison in you: Drink Poison for a heavy blow, then Paralyse; Pass It On and Heavy Dose on a foe that needs more than a hit, Bitter Medicine when hurt, Poison Dart otherwise.
- Doses and poison in you, apart: Drink Poison for a heavy blow, then Paralyse; Pass It On and Heavy Dose on a foe that needs more than a hit, Bitter Medicine when hurt, Poison Dart otherwise; the paths never meet.
- Venomous Bite: Venomous Bite whenever it is ready, then as Doses that add up.
- Poison Thorns: Poison Thorns in a crowd or for a heavy blow, then as Doses that add up.
- Toxic Wind: Toxic Wind in a crowd once one foe has a dose, then as Doses that add up.
- Kill or Cure: Kill or Cure for a heavy blow when hurt, then as Doses that add up.
- Bad Blood: Bad Blood whenever it carries little, then as The poison in you.
- Delayed Poison: Delayed Poison on a foe that blocks, then as Doses that add up.
- Burnt and poisoned skin: Tinderline, and Toxic Skin for a heavy blow.
- Bad Reaction: Tinderline, Bad Reaction while it burns, and Toxic Skin for a heavy blow.
- Poison Fog, burnt: Poison Fog for a heavy blow, Tinderline to burn it.
- Sleep Dart: Poison Dart, and Sleep Dart for a heavy blow.
- Acid: Acid, and Toxic Skin for a heavy blow.

**Over twice a class bar** (listed, not failed):

- Poison today: control 1.16, over twice the class bar of 0.22
- Doses that add up: control 1.17, over twice the class bar of 0.22
- A poisoned weapon: control 1.13, over twice the class bar of 0.22
- Doses and poison in you, apart: control 0.61, over twice the class bar of 0.22
- Venomous Bite: control 1.13, over twice the class bar of 0.22
- Toxic Wind: control 1.17, over twice the class bar of 0.22
- Kill or Cure: control 1.15, over twice the class bar of 0.22
- Delayed Poison: control 0.99, over twice the class bar of 0.22
- Burnt and poisoned skin: control 1.16, over twice the class bar of 0.22
- Bad Reaction: control 1.16, over twice the class bar of 0.22
- Poison Fog, burnt: control 1.14, over twice the class bar of 0.22
- Sleep Dart: control 0.61, over twice the class bar of 0.22
- Acid: control 1.10, over twice the class bar of 0.22

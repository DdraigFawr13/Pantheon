# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.187 (before MF16.S7b merged; eight kits played again with rules 2026.12.188 win the same): 1000 seeds a row, a level-1 character on the affinity ruleset, no armour, rank 1 skills.

Only 22 of 510 kits: summoning.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Summoning today | 0.88 | 7.4 | 0.12 | 0.19 | 100% | 98% | 82% | baseline |
| Your Creature, giant | 0.85 | 13.1 | 0.29 | 1.08 | 100% | 100% | 96% | yes |
| Your Creature, giant, Common | 0.85 | 10.9 | 0.11 | 0.78 | 100% | 98% | 90% | yes |
| Your Creature, hunter | 0.87 | 11.3 | 0.22 | 0.78 | 100% | 99% | 94% | yes |
| Your Creature, hunter, Common | 0.86 | 9.8 | 0.11 | 0.56 | 100% | 97% | 89% | yes |
| On Its Way, dragon | 0.93 | 7.0 | 0.11 | 0.16 | 100% | 100% | 95% | wins 95.2% of elite, far from today's, and leads by a tenth in nothing |
| On Its Way, charger | 0.88 | 8.2 | 0.31 | 0.30 | 100% | 100% | 94% | yes |
| On Its Way, imp | 0.88 | 7.3 | 0.07 | 0.17 | 100% | 100% | 95% | wins 95.2% of elite, far from today's, and leads by a tenth in nothing |
| Your Creature and On Its Way | 0.88 | 14.5 | 0.34 | 1.41 | 100% | 100% | 97% | yes |
| Your Creature and On Its Way, apart | 0.88 | 15.5 | 0.33 | 1.47 | 100% | 100% | 97% | to compare |
| Burrowing Worm, under you | 0.62 | 7.4 | 0.25 | 0.19 | 100% | 99% | 87% | to compare |
| Rust Eater, weapon | 0.68 | 7.4 | 0.39 | 0.19 | 100% | 98% | 88% | to compare |
| Rust Eater, armour | 0.72 | 7.4 | 0.15 | 0.19 | 100% | 98% | 82% | to compare |
| Open Call | 0.96 | 6.6 | 0.24 | 0.57 | 100% | 97% | 81% | to compare |
| Distant Roar | 0.70 | 9.6 | 0.34 | 0.46 | 100% | 98% | 87% | to compare |
| Trampling Herd | 1.28 | 7.4 | 0.32 | 0.19 | 100% | 100% | 86% | to compare |
| Winged Guardian, you | 0.73 | 9.6 | 0.39 | 0.46 | 100% | 99% | 92% | to compare |
| Winged Guardian, a foe | 0.88 | 8.9 | 0.36 | 0.35 | 100% | 100% | 97% | to compare |
| Burning Creature | 0.89 | 10.9 | 0.07 | 0.78 | 100% | 99% | 93% | yes |
| Trade Wounds | 0.69 | 10.5 | 0.07 | 1.20 | 100% | 96% | 89% | yes |
| Signed Contract | 0.61 | 14.4 | 0.08 | 1.36 | 100% | 96% | 90% | yes |
| Arrive Now | 1.01 | 7.0 | 0.05 | 0.16 | 100% | 100% | 94% | yes |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it needs several foes or a fallen one:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Summoning today: Bat Swarm over and over, and Burrowing Worm under a foe for a heavy blow.
- Your Creature, giant: Summon Giant whenever none is there; it attacks in each turn it can and protects in the others; Send It Forward for a heavy blow, Fight as One.
- Your Creature, giant, Common: Summon Giant; it attacks in each turn it can and protects in the others.
- Your Creature, hunter: The same with Summon Hunter.
- Your Creature, hunter, Common: Summon Hunter; it attacks in each turn it can and protects in the others.
- On Its Way, dragon: While the foes have more than 2 hits left, Distant Dragon, then Call It Closer.
- On Its Way, charger: While the foes have more than 2 hits left, Horned Charger.
- On Its Way, imp: While the foes have more than 2 hits left, Quick Imp.
- Your Creature and On Its Way: The giant's kit, with Horned Charger on its way.
- Your Creature and On Its Way, apart: The same; the paths never meet.
- Burrowing Worm, under you: Burrowing Worm under you whenever it is ready, then as Summoning today.
- Rust Eater, weapon: Rust Eater, not Bat Swarm, on the weapon, then as Summoning today.
- Rust Eater, armour: The same, on the armour, then as Summoning today.
- Open Call: Open Call whenever it is ready, then as Summoning today.
- Distant Roar: Distant Roar for a heavy blow, then as Summoning today.
- Trampling Herd: Trampling Herd on a crowd or a foe with hits left, then as Summoning today.
- Winged Guardian, you: Winged Guardian on you for the first heavy blow, then as Summoning today.
- Winged Guardian, a foe: Winged Guardian on a foe for the first heavy blow, then as Summoning today.
- Burning Creature: Burning Creature whenever it is ready, then as the giant.
- Trade Wounds: Trade Wounds for a heavy blow, then as the giant.
- Signed Contract: Signed Contract for a heavy blow, then as the giant.
- Arrive Now: Arrive Now while the dragon is 2 turns away or more, then as the dragon.

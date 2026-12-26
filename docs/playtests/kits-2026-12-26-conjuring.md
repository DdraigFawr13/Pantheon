# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.185: 1000 seeds a row, a level-2 character on the affinity ruleset, no armour, rank 1 skills.

Only 18 of 470 kits: conjuring.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Conjuring today | 0.90 | 6.3 | 0.12 | 0.13 | 100% | 96% | 94% | baseline |
| Things That Stand | 0.90 | 11.5 | 0.27 | 0.84 | 100% | 100% | 97% | yes |
| Things That Stand, Common | 0.90 | 11.5 | 0.30 | 0.84 | 100% | 100% | 96% | yes |
| Things That Stand, three swords | 0.90 | 7.9 | 0.09 | 0.30 | 100% | 98% | 95% | to compare |
| The Right Weapon | 1.09 | 6.3 | 0.00 | 0.13 | 100% | 96% | 96% | yes |
| The Right Weapon, Common | 1.02 | 6.3 | 0.00 | 0.13 | 100% | 96% | 94% | yes |
| Things That Stand and The Right Weapon | 1.15 | 11.5 | 0.18 | 0.84 | 100% | 100% | 98% | wins 98.5% of elite, over 97.0% |
| Things That Stand and The Right Weapon, apart | 1.09 | 11.5 | 0.17 | 0.84 | 100% | 100% | 98% | to compare |
| Lead Armour | 0.31 | 10.9 | 0.14 | 0.73 | 100% | 97% | 96% | to compare |
| Lead Armour, worn | 0.29 | 8.4 | 0.13 | 0.36 | 100% | 100% | 94% | to compare |
| Drop a Cage | 0.69 | 10.4 | 0.14 | 0.62 | 100% | 100% | 96% | to compare |
| Wall From Nothing | 0.69 | 6.3 | 0.12 | 0.13 | 100% | 100% | 94% | to compare |
| Rain of Swords | 0.95 | 6.3 | 0.14 | 0.13 | 100% | 96% | 94% | to compare |
| Standing Ballista | 0.74 | 6.3 | 0.09 | 0.13 | 100% | 99% | 96% | to compare |
| Spare Heart | 0.69 | 8.5 | 0.09 | 0.14 | 100% | 96% | 97% | yes |
| Burning Sword | 0.74 | 10.2 | 0.26 | 0.64 | 100% | 98% | 97% | yes |
| Sudden Chains | 0.90 | 11.5 | 0.28 | 0.84 | 100% | 100% | 96% | beats the same kit without its joined skill in nothing |
| Turn to Statues | 0.90 | 21.8 | 0.28 | 2.83 | 100% | 98% | 96% | yes |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it needs several foes or a fallen one:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Conjuring today: Falling Anvil over and over, and Scatter Spikes for a heavy blow.
- Things That Stand: Two swords early, the net and the shield for heavy blows, and all swords strike.
- Things That Stand, Common: Two swords early, the net and the shield for heavy blows.
- Things That Stand, three swords: Three swords and never a net.
- The Right Weapon: Every Weapon when it is ready, else the hammer through a block and the axe otherwise.
- The Right Weapon, Common: The hammer through a block, the axe otherwise, and the spear between them.
- Things That Stand and The Right Weapon: One sword more than the weapons leave, and a new weapon each turn.
- Things That Stand and The Right Weapon, apart: The same; the paths never meet.
- Lead Armour: Lead Armour on the foe with the heavy blow, then as Conjuring today.
- Lead Armour, worn: Lead Armour on yourself for a heavy blow, then as Conjuring today.
- Drop a Cage: Drop a Cage on the foe with the heavy blow, then as Conjuring today.
- Wall From Nothing: Wall From Nothing for a heavy blow in a crowd, then as Conjuring today.
- Rain of Swords: Rain of Swords into a crowd, then as Conjuring today.
- Standing Ballista: Standing Ballista first, fired when wound twice, then as Conjuring today.
- Spare Heart: Spare Heart first, then as Conjuring today.
- Burning Sword: One Burning Sword early, then as Things That Stand, Common.
- Sudden Chains: Sudden Chains on a foe that isn't chained, then as Things That Stand, Common.
- Turn to Statues: Turn to Statues for a heavy blow, with two things up, then as Things That Stand, Common.

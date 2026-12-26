# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.176: 1000 seeds a row, a level-1 character on the affinity ruleset, no armour, rank 1 skills.

Only 15 of 393 kits: force. Force opens with rules 2026.12.177, with the numbers played here (D-247 "S2b as built"). `BALANCE_LEVEL=1`.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Force today | 0.68 | 9.7 | 0.00 | 0.42 | 100% | 96% | 94% | baseline |
| Stored force | 0.93 | 8.0 | 0.00 | 0.30 | 100% | 95% | 96% | yes |
| Stored force, Common | 0.95 | 8.0 | 0.00 | 0.30 | 100% | 93% | 96% | yes |
| Stored force, no wall | 0.93 | 9.7 | 0.00 | 0.42 | 100% | 97% | 96% | yes |
| Recoil | 1.59 | 12.5 | 0.31 | 1.02 | 100% | 98% | 96% | yes |
| Recoil, Common | 0.99 | 12.5 | 0.30 | 1.02 | 100% | 98% | 95% | yes |
| Recoil, also to finish a foe | 1.59 | 12.5 | 0.31 | 1.02 | 100% | 98% | 94% | to compare |
| Recoil, always all out | 1.59 | 12.5 | 0.33 | 1.02 | 100% | 98% | 93% | to compare |
| Recoil, never all out | 0.68 | 12.5 | 0.29 | 1.02 | 100% | 98% | 94% | to compare |
| Stored force and recoil | 1.55 | 10.9 | 0.26 | 0.67 | 100% | 96% | 96% | yes |
| Stored force and recoil, apart | 1.56 | 10.9 | 0.26 | 0.67 | 100% | 96% | 97% | to compare |
| Throw a Boulder | 0.81 | 9.7 | 0.00 | 0.42 | 100% | 99% | 94% | yes |
| Healing Force | 0.48 | 9.5 | 0.00 | 0.78 | 100% | 98% | 90% | yes |
| Thunder Punch | 0.72 | 9.7 | 0.00 | 0.42 | 100% | 96% | 93% | yes |
| Blow Them Away | 0.48 | 10.7 | 0.00 | 0.63 | 100% | 97% | 92% | yes |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it works only once a foe has fallen:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Force today: Force Bolt over and over, and Soften the Blow for a heavy blow.
- Stored force: Shockwave into a crowd, Release Force into a foe with more than 1 hit left, and Force Wall from 2 stored force or else Soften the Blow for a heavy blow.
- Stored force, Common: Release Force into a foe with more than 1 hit left, and Force Wall from 2 stored force or else Soften the Blow for a heavy blow.
- Stored force, no wall: Shockwave into a crowd, Release Force into a foe with more than 1 hit left, and Soften the Blow for a heavy blow.
- Recoil: Full Swing or Force Bolt, all out when nobody attacks or after Ride the Recoil, and Ride the Recoil or else Soften the Blow for a heavy blow.
- Recoil, Common: Force Bolt, all out when nobody attacks or after Ride the Recoil, and Ride the Recoil or else Soften the Blow for a heavy blow.
- Recoil, also to finish a foe: All out also to finish a foe while one plain attack comes.
- Recoil, always all out: All out every time the foe has more than 1 hit left.
- Recoil, never all out: Never all out.
- Stored force and recoil: Shockwave into a crowd, Release Force into a foe with more than 1 hit left, all out when nobody attacks or after Ride the Recoil, and Force Wall, Ride the Recoil or else Soften the Blow for a heavy blow.
- Stored force and recoil, apart: The same; the paths never meet.
- Throw a Boulder: Throw a Boulder into a crowd, then as Force today.
- Healing Force: Healing Force for a heavy blow, then as Force today.
- Thunder Punch: Thunder Punch on a foe with more than 1 hit left, then as Force today.
- Blow Them Away: Blow Them Away for a heavy blow, then as Force today.

**Stop Anything** (the Epic, once a day), by `scripts/balance_rare_foes.py`: 400 seeds a fight, Level 2, used once in every fight, on top of the first move that the worst foe attacks in. Wins over four fights, without and with it. The line for an Epic is 11.8 points.

| Kit | Without | With | Added | 1 elite |
|---|---|---|---|---|
| Mind | 69.3% | 74.1% | +4.7 | 80% to 89% |
| Mind, never guards | 84.4% | 91.0% | +6.6 | 89% to 98% |
| Death | 88.0% | 90.8% | +2.7 | 92% to 96% |
| Death, never guards | 84.9% | 91.9% | +6.9 | 89% to 98% |

# Affinity play types, 2026-12-26

Written by `scripts/balance_sim.py --kits` (MP, D-180), rules 2026.12.183: 1000 seeds a row, a level-1 character on the affinity ruleset, no armour, rank 1 skills.

Only 18 of 471 kits: illusion. Illusion opens with rules 2026.12.185 and the numbers played here (D-247 "S6b as built, Illusion"). `BALANCE_LEVEL=1`.

**The three kits near the line of 97 %**, against one elite over 4,000 seeds, where 1,000 are too few to tell: Which One Is You 95.4 %, both paths together 96.8 %, Hide Among Doubles 96.2 %. So none is over it.

| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |
|---|---|---|---|---|---|---|---|---|
| Illusion today | 0.68 | 9.2 | 0.30 | 0.57 | 100% | 92% | 89% | baseline |
| False Pit | 0.82 | 9.2 | 0.31 | 0.57 | 100% | 92% | 85% | to compare |
| False Pit, back | 0.71 | 9.2 | 0.31 | 0.57 | 100% | 92% | 85% | to compare |
| Which One Is You | 0.68 | 12.2 | 0.38 | 1.07 | 100% | 95% | 97% | wins 97.3% of elite, over 97.0% |
| Which One Is You, Common | 0.68 | 12.2 | 0.35 | 1.07 | 100% | 95% | 94% | yes |
| Real or False | 0.96 | 11.0 | 0.29 | 0.83 | 100% | 92% | 96% | yes |
| Real or False, Common | 0.83 | 11.0 | 0.29 | 0.83 | 100% | 92% | 96% | yes |
| Which One Is You and Real or False | 0.80 | 12.2 | 0.40 | 1.07 | 100% | 95% | 97% | wins 97.1% of elite, over 97.0% |
| Which One Is You and Real or False, apart | 0.80 | 12.2 | 0.39 | 1.07 | 100% | 95% | 96% | to compare |
| Play Dead | 0.70 | 10.1 | 0.43 | 0.66 | 100% | 94% | 93% | to compare |
| False Arrows | 0.68 | 9.2 | 0.13 | 0.57 | 100% | 99% | 89% | to compare |
| Wrong Face | 0.55 | 9.2 | 0.27 | 0.57 | 100% | 98% | 89% | to compare |
| False Crowd | 0.56 | 9.2 | 0.06 | 0.52 | 100% | 100% | 90% | to compare |
| Nothing Is Real | 0.82 | 10.4 | 0.29 | 0.80 | 100% | 100% | 90% | to compare |
| See and Believe | 0.78 | 9.2 | 0.32 | 0.57 | 100% | 92% | 90% | yes |
| Bend the Light | 0.72 | 12.2 | 0.31 | 1.09 | 100% | 100% | 91% | yes |
| False Fire | 0.83 | 9.2 | 0.19 | 0.57 | 100% | 99% | 89% | yes |
| Hide Among Doubles | 0.71 | 13.8 | 0.53 | 1.42 | 100% | 96% | 97% | control 0.53, over twice the class bar of 0.22, which today is not |

A kit holds if it wins at least 75% of each fight and beats its affinity's today row in at least one column, or against four minions if it works only once a foe has fallen:


A path's kit (MP3, D-199) also wins at most 97% against the elite, or its today row if that is higher; is within 5 points of today or leads by a tenth in offense, defense or sustain; and passes twice a class bar only where today does or where that is the path's point. With both paths it loses at most 2 points in any fight to the same kit with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, which already wins them all, and Blood's against Bleeding Cuts, which wins more than Blood Lash. A joined skill's kit is held to the same band, and beats the same kit without it in at least one column.

**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense fight.

- Illusion today: False Blade over and over, and Shimmer for a heavy blow or while the only foe blocks.
- False Pit: False Pit in place of False Blade, always toward you, then as Illusion today.
- False Pit, back: The same, and back while another foe is about, then as Illusion today.
- Which One Is You: Make Doubles for a heavy blow, or when there are none, and Strike Together when that fells a foe.
- Which One Is You, Common: Make Doubles for a heavy blow, or when there are none.
- Real or False: False Attack on a foe about to hit hard, and twice on one with many hits left, and Fool Them All into a crowd.
- Real or False, Common: False Attack on a foe about to hit hard, and twice on one with many hits left.
- Which One Is You and Real or False: Make Doubles for a heavy blow, or when there are none, Strike Together when that fells a foe, and False Attack once on a foe with many hits left.
- Which One Is You and Real or False, apart: The same; the paths never meet.
- Play Dead: Play Dead for the first heavy blow, then as Illusion today.
- False Arrows: False Arrows into a crowd, then as Illusion today.
- Wrong Face: Wrong Face whenever another foe is about to attack, then as Illusion today.
- False Crowd: False Crowd for the first heavy blow, then as Illusion today.
- Nothing Is Real: Nothing Is Real for the first heavy blow, then as Illusion today.
- See and Believe: See and Believe on a foe with more than 1 hit left, then as Illusion today.
- Bend the Light: Bend the Light for a heavy blow, then as Illusion today.
- False Fire: False Fire into a crowd, then as Illusion today.
- Hide Among Doubles: Hide Among Doubles for a heavy blow, then as Which One Is You.

**Over twice a class bar** (listed, not failed):

- Hide Among Doubles: control 0.53, over twice the class bar of 0.22

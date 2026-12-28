# Do fights hurt at Levels 4 to 7? 2026-12-28

MF20.S1 (D-266), rules 2026.12.233 against the rules before it. The growth playtest lost no HP after its first fight, but that was six fights. Here 7 characters from playtest saves, each with a unique Talent and the feats they hold, fight the same groups at every level, 150 seeds a group: 27 characters and levels in all. How each is best played is searched for first, so they play about as a careful player does.

`S` is a standard foe, `E` an elite, `M` a minion; `1` is the character's own Tier and `2` one Tier up. `2S1+M1` is two standard foes and a minion. HP lost is in % of max HP. The numbers come from `scripts/balance_lone.py`, `scripts/balance_sim.py --kits` and `scripts/balance_danger.py`.

## What it says

1. **Foes that stand alone were the fault.** Before, a lone foe cost nothing in 33 to 70 of 100 fights. With two minions beside it the same foe cost nothing in 0 to 7, and with one in 6 to 33. Its strength was not the matter: a character who can stop one foe a turn stops all of a lone foe's turns.
2. **The portal was the other half, for those who have it.** It opened on a failed roll too, so it never missed. Now a failed roll opens none. For the playtest's character the strongest lone foe costs 42 % of the HP, up from 23 %.
3. **The fights the game asks for now cost HP nearly every time.** At Levels 5 to 7 they cost nothing in 3 to 8 of 100, down from 17 to 24. The average cost moved less: 35 to 36 % at Levels 5 and 7, 23 % at Level 6. Level 4 had no advice at all and now has.
4. **Characters still win** 91 to 98 of 100, and levels come at the same pace (within 3 %).
5. **Mana matters more with company, but not much.** It falls under half in 3 to 26 of 100 of the fights asked for, mostly for those who live on spells. Prices stay as they are.
6. **Fall Upward decides a fight, once every two days.** At Level 7 the one character who has it won every group for 19 % of the HP or less on the old rules. Now a lone foe or one with minions still costs 12 % or less, and three minions a Tier up cost 44 %. It is an Epic, and works for one fight in two days, so it stays.

## Foes alone and with company, Levels 4 to 7

Fights that cost no HP, HP lost and wins, before and after the change to the portal.

| Foes | Cost nothing, before | after | HP lost, before | after | Wins, before | after |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 70 % | 71 % | 3.3 % | 3.5 % | 100.0 % | 100.0 % |
| S1+M1 | 33 % | 29 % | 8.2 % | 9.1 % | 100.0 % | 100.0 % |
| S1+2M1 | 7 % | 5 % | 16.5 % | 18.0 % | 99.5 % | 99.4 % |
| 2S1 | 28 % | 25 % | 15.2 % | 16.9 % | 99.5 % | 99.3 % |
| 2S1+M1 | 5 % | 4 % | 24.7 % | 27.3 % | 98.1 % | 97.7 % |
| E1 | 47 % | 45 % | 13.1 % | 14.8 % | 99.3 % | 98.9 % |
| E1+M1 | 15 % | 13 % | 22.1 % | 24.2 % | 97.4 % | 96.8 % |
| E1+2M1 | 3 % | 3 % | 33.0 % | 35.4 % | 93.9 % | 92.6 % |
| S2 | 33 % | 30 % | 31.5 % | 36.4 % | 92.5 % | 89.4 % |
| S2+M1 | 6 % | 6 % | 42.8 % | 47.1 % | 86.4 % | 82.1 % |
| S2+2M1 | 0 % | 0 % | 53.2 % | 57.1 % | 78.6 % | 73.6 % |
| 2M2 | 7 % | 6 % | 40.0 % | 44.8 % | 92.0 % | 88.7 % |
| S2+M2 | 3 % | 3 % | 60.5 % | 65.5 % | 73.1 % | 65.4 % |
| 3M2 | 0 % | 0 % | 72.0 % | 76.3 % | 65.3 % | 56.8 % |

Five of the seven characters have no portal, or their best play does not use it: their fights are the same to the last digit before and after, 300 rows of 300. The two others carry the whole difference:

| Character | Foes | Cost nothing, before | after | HP lost, before | after | Wins, before | after |
| --- | --- | --- | --- | --- | --- | --- | --- |
| the growth playtest's | E1 | 46 % | 35 % | 7.9 % | 15.9 % | 100.0 % | 99.2 % |
| the growth playtest's | S2 | 30 % | 15 % | 22.5 % | 41.6 % | 99.3 % | 89.2 % |
| the growth playtest's | E1+M1 | 17 % | 8 % | 13.0 % | 23.7 % | 99.8 % | 98.0 % |
| the growth playtest's | S2+M1 | 2 % | 3 % | 31.9 % | 52.0 % | 98.2 % | 81.0 % |
| the rule bender's | E1 | 56 % | 55 % | 8.8 % | 13.6 % | 100.0 % | 97.6 % |
| the rule bender's | S2 | 40 % | 32 % | 21.8 % | 40.3 % | 98.4 % | 84.2 % |
| the rule bender's | E1+M1 | 28 % | 21 % | 19.9 % | 25.0 % | 99.3 % | 96.7 % |
| the rule bender's | S2+M1 | 12 % | 10 % | 41.7 % | 53.9 % | 90.9 % | 74.4 % |

## The fights the game asks for

Out of ten fights 3 are light, 5 usual and 2 hard. The advice goes to the narrator, who may choose otherwise; written stories and small rifts have foes of their own.

| Level | Before | Now |
| --- | --- | --- |
| 4 | none | light S1+M1; usual S1+2M1 or 2S1; hard E1+M1 |
| 5, 6 | light 2S1 or E1; usual S2 or E1+2M1; hard 2M2 or S2+2M1 | light S1+2M1 or E1+M1; usual E1+2M1 or 2S1+M1; hard 2M2 or S2+M1 |
| 7, 8 | light 2S1 or E1; usual S2, S2+2M1 or 2M2; hard 3M2 or S2+M2 | light E1+M1 or E1+2M1; usual S2+M1, S2+2M1 or 2M2; hard 3M2 or S2+M2 |
| 9, 10 | light 2S1 or E1; usual S2+M2 or 3M2; hard 2S2 or E2 | light E1+2M1 or S2+M1; usual S2+M2 or 3M2; hard 2S2 or E2 |

| Level | Wins, before | now | HP lost, before | now | Cost nothing, before | now | Mana under half, before | now | XP a fight, before | now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | no advice | 97.3 % | | 26.5 % | | 9 % | | 3 % | | 603 |
| 5 | 90.6 % | 92.7 % | 34.9 % | 35.1 % | 17 % | 3 % | 22 % | 26 % | 781 | 779 |
| 6 | 96.7 % | 97.7 % | 23.1 % | 23.3 % | 24 % | 8 % | 15 % | 16 % | 781 | 779 |
| 7 | 93.7 % | 91.1 % | 30.6 % | 36.4 % | 23 % | 6 % | 17 % | 20 % | 711 | 809 |

`E2` alone, at Levels 9 and 10, keeps no company: at Levels 7 to 10 it costs 59 to 73 % of the HP and is won 52 to 71 times in 100.

## The pace of Levels 6 to 10 (an estimate)

Four characters who reached Level 10, 100 or 150 seeds a group, with the story turns and story XP of their own saves.

| Character | Turns, before | now | HP lost, before | now | Wins, before | now | Cost nothing, before | now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| smith | 198 | 203 (+3 %) | 23.2 % | 25.2 % | 96.3 % | 96.5 % | 22 % | 12 % |
| fated | 112 | 114 (+2 %) | 25.8 % | 27.8 % | 96.9 % | 96.9 % | 24 % | 8 % |
| ordinary | 119 | 116 (-2 %) | 26.0 % | 27.6 % | 94.8 % | 95.1 % | 24 % | 10 % |
| talker | 168 | 167 (-1 %) | 41.1 % | 45.8 % | 87.3 % | 87.3 % | 20 % | 4 % |

## The kits with a portal

200 seeds a fight, Level 2. The kit "Portals, near and far, apart" plays as the one without "apart". The other 12 Space kits did not change, and every kit holds.

| Kit | One elite, before | now (at least 75 %) | Two elites, before | now (at most 85 %) |
| --- | --- | --- | --- | --- |
| Portals | 100 % | 98 % | 68 % | 55 % |
| Portals, near and far | 100 % | 98 % | 78 % | 62 % |
| Everywhere at Once | 100 % | 99 % | 76 % | 69 % |

## Not measured

- Tonics, held spells, companions, and foes with an affinity. Every fight starts whole, so a second fight without a rest costs more than this.
- Whether a narrator brings the whole group. MF20.S7's eval run should look.
- Level 11 and up.
- Small rifts: their groups are as before, because their floors are fought with no rest between.

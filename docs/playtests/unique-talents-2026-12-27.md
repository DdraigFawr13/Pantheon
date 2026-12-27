# Built Talents in simulated fights (MF18.S11a)

2026-12-27, for D-261 and `docs/specs/unique-talents.md`. A throwaway bench plays the balance kits in the game's engine (rules 2026.12.212) with 13 sample Talents as patches: a moment and a change each, no gift. No gear, rank 1 skills, no companion, and a policy that never plans for the Talent. Points are wins in 100 added; ± is one standard error.

Fights: Level 1, two elites. Level 6, a standard foe one tier up with two minions, and two minions one tier up. Level 9, an elite one tier up, and two standard foes one tier up.

## Alone, up to 10 kits of the affinities, 30 fights each

| Moment, change | Level 1 | Level 6 | Level 9 |
|---|---|---|---|
| Growth: no skill this turn. Life: HP lost comes back | +4.7 ±1.2 | +3.7 ±0.8 | +0.8 ±0.4 |
| Life: heal. Growth: a copy of the last skill | +7.0 ±1.5 | +9.7 ±1.2 | +7.7 ±1.1 |
| Storm: attack after a block. Water: move marks (played as 60 % of a plain attack) | +3.3 ±1.0 | +3.2 ±0.7 | +2.8 ±0.7 |
| Water: mana under a quarter. Storm: a second move (played as a plain attack) | +3.7 ±1.1 | +0.8 ±0.4 | +1.2 ±0.4 |
| Storm: first attack. Frost: every foe repeats its move | +2.7 ±1.6 | -0.3 ±1.0 | +0.5 ±0.8 |
| Storm: attack after a block. Frost: every foe repeats | -1.0 ±1.1 | +2.7 ±1.0 | +0.3 ±0.7 |
| Water: attacked, no HP lost. Life: HP lost comes back | +9.0 ±1.7 | +7.2 ±1.1 | +5.8 ±1.0 |
| Life: heal. Water: move marks | +1.3 ±0.7 | +9.2 ±1.2 | +3.7 ±0.8 |
| Iron: block a heavy attack. Growth: a copy | +9.3 ±1.7 | +6.0 ±1.0 | +6.0 ±1.0 |
| Death: a foe falls. Shadow: unseen | +1.7 ±0.7 | 0.0 | +1.3 ±0.5 |
| Iron: block a heavy attack. Death: a shade | +7.7 ±1.5 | +4.3 ±0.8 | +4.8 ±0.9 |
| Growth: a skill's second use. Iron: a block's damage comes back | +1.7 ±0.7 | +0.8 ±0.6 | +3.0 ±0.7 |
| Frost: two blocks in a row. Shadow: unseen | +5.0 ±1.3 | +4.3 ±0.8 | +3.2 ±0.7 |

10 of 13 add 3 points or more somewhere, none over 10. At half the size, most fell under 5. "Every foe repeats" and "a foe falls, unseen" are too weak as played.

## With feats, 50 kits, 12 fights a cell (1,200 fights a row)

One feat and one growth at Level 6, two feats and one growth at Level 9. The Talent is any of the 13, whatever the kit's affinity.

| What the character has | Level 6 | Level 9 |
|---|---|---|
| Nothing | 64.9 | 40.1 |
| Grown skills only | 73.2 | 43.5 |
| The Talent | 68.6 | 44.2 |
| The Talent and feats, any pick | 70.3 | 47.8 |
| The Talent and feats, the strongest pick | 72.7 | 55.2 |
| The same, with grown skills | **80.7** | **59.2** |

Today's rhythm, on other kits and seeds, had 82.0 and 59.0 for the last row (`talent-offers-2026-12-27.md`), so the two can't be compared to the point.

## Not measured

The gifts, a Talent of the kit's own mix in the second table, S3c's 18 feats, Legendary Talents, real play.

Script: `own_talent_bench.py` in the project's files, `pantheon-plan/tools/unique-talents/` (run with `BIG=1`).

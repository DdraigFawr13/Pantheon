# The 18 new Talents of MF18.S3c, in the game's own engine

2026-12-27, for D-257, rules 2026.12.215. The balance kits play real fights with the built rules. No gear, rank 1 skills. A fixed policy calls on each Talent by a simple rule, not by the best plan. "Points" are wins in 100; each line compares the same kits and seeds with and without. ± is one standard error.

Fights: Level 9, an elite one tier up, and two standard foes one tier up. Level 6, a standard foe one tier up with two minions, and two minions one tier up.

## Each Talent alone

20 to 24 kits, 800 to 1,440 fights a line. The line is 10 points for a Talent and 5 for a way.

| Talent | Level 9 | Level 6 | Way 1 | Way 2 |
|---|---|---|---|---|
| Pay Double | +5.8 ±1.2 | +8.9 ±1.4 | -2.4 | +0.3 |
| All My Mana | +6.5 ±1.0 | +7.7 ±1.3 | -1.2 | +0.8 |
| Keep Guarding | +7.4 ±0.8 | +6.2 ±0.9 | +0.6 | needs a companion |
| Learn the Blow | +6.6 ±0.9, +5.3 ±0.8 | +7.9 ±0.9 | needs a companion | +3.8 ±1.1 with every foe known |
| Talk While You Fight | +6.9 ±1.4, +5.3 ±1.2 | +7.6 ±1.3 | +2.8, +3.5 ±0.9 | +0.2, +2.0 |
| Set Up First | +5.8 ±1.3, +8.2 ±1.1 | +6.4 ±1.4 | +3.1, +1.1 | -0.2, +0.5 |
| Parting Sting | +5.9 ±0.8, +5.6 ±0.6 | +2.8 ±0.5 | +0.3, +1.0 | +0.0, +0.1 |
| One for All | +1.6 ±0.4 | +2.4 ±0.5 | -1.6 | +1.5 |
| Quick Drink, one tonic each | +2.4 ±0.6 | | needs a companion | not played |
| Skip the Wait | +0.7 ±0.3 | | not reached | +0.1 |
| Magic Weapon, for a character who only makes plain attacks | +1.4 ±0.4 | | | |
| Mix Your Magic, with a second affinity's attack | +0.4 ±0.2 | | | |
| Mana from Pain (240 fights) | +0.4 ±0.4 | | | |
| Reclaim Power (240 fights) | +0.0 | | | |

Two numbers are two draws of seeds. A way below zero is the script using it badly: it spends the one use on a guard, too early, or on the wrong mark.

## Beside another Talent, Level 9

20 kits, 600 fights a line; points over the partner alone.

| With | Most | Others |
|---|---|---|
| Follow the Trick | Cutting Words +8.2 ±1.6 | Second Thoughts +6.5 ±1.7 |
| Save a Talent, as if every fight before was won without the partner | Talk While You Fight +8.8 ±1.7 | Pay Double +8.3, Stare Down +4.8, Keep Guarding +2.7, Take the Hit +2.5 |
| Talent and Spell | Pay Double +0.5 ±0.4 | -0.3 to +0.2; with both ways -1.3 to +1.3 |

## Several together

60 kits, 20 fights each (1,200 fights a cell).

| What the character has | Level 9 | Level 6 |
|---|---|---|
| No Talent | 41.2 | 67.3 |
| Its own offers, any pick, any way to grow | 49.0 | 73.3 |
| Its own offers, the strongest pick each time | 57.9 | 77.5 |
| The same, with grown skills | **63.5** | **84.6** |
| Keep Guarding, Pay Double, Learn the Blow, and at Level 9 Talk While You Fight, grown skills | 75.1 | 91.2 |
| Take the Hit, Learn the Blow, Stubborn Heart, and at Level 9 All My Mana, grown skills | 77.6 | 88.3 |
| Take the Hit, Stubborn Heart, Save a Talent, and at Level 9 Talk While You Fight, grown skills | 79.4 | 86.1 |
| S3b's best set, grown skills | 84.6 | 90.0 |
| S3b's set with Loose Magic, grown skills | 88.6 | 88.3 |

- On another draw of seeds, played with the code before and after this slice, the usual character with grown skills won 70.3 % and then 66.7 % at Level 9, and 88.3 % and then 86.9 % at Level 6. **The new Talents don't make a usual character stronger:** the strongest old ones are offered less often now.
- That draw is over 85 % at Level 6 with both codes, so it is not this slice's doing. S3b's report has 82.0 for its own draw. S9 is where Level 6 is looked at as a whole.
- No set tried with new Talents beats the old best sets at Level 9.

**Turned down:** nothing.

## Not measured

- The bench has no companion, so every way for a companion is tested by rule only.
- Tricks with the place cost the script nearly every fight (7.7 % won), so Follow the Trick is measured beside Talents that trick.
- Borrowed Talent: it is as strong as what it borrows.
- Skip the Wait 1 and Magic Weapon 1: the kits have one affinity at work.
- Real play. S9 has a blind player to Level 6.

Script: `s3c_bench.py` in the project's files, `pantheon-plan/tools/new-talents-build/`.

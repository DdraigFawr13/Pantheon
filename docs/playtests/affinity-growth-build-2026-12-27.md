# Each affinity's own way to grow, in the game's own engine (MF18.S7e)

2026-12-27, for D-258, rules 2026.12.213. The design's fights (`affinity-growth-2026-12-27.md`) used a bench on older code; these play the built rules. No gear, rank 1 skills. Points of wins added, on the same seeds with and without the way. Fights as in `skill-growth-build-2026-12-27.md`. A simple fixed policy plays each way, so a player who thinks may do better. The scripts are in the project's files, not in the repo.

## One way alone

Up to 8 kits an affinity, 80 fights a kit. A: the first attack has the way. B: the first block has it. With one affinity's few kits, noise is about 3 points (as in the design).

| Way | Level 6, A | Level 6, B | Level 9, A | Level 9, B |
|---|---|---|---|---|
| Burning Ground (Flame) | 0.0 | 0.0 | +3.1 | +1.4 |
| Leave Ice (Frost) | +1.7 | +2.8 | +2.3 | +2.3 |
| Find a Way (Water) | +1.6 | +1.1 | +3.1 | +2.7 |
| Tallest First (Storm) | +1.1 | +1.2 | +0.9 | +1.4 |
| Carried Along (Wind) | +1.8 | +1.0 | +1.5 | +1.0 |
| Gather Weight (Stone) | +3.8 | +2.3 | +3.9 | +2.2 |
| Until It Breaks (Iron) | +1.6 | +3.8 | +0.6 | +2.8 |
| Bear Fruit (Growth) | +1.7 | +3.6 | +0.8 | +1.9 |
| Choose Your Prey (Beast) | +4.1 | +4.5 | 0.0 | +3.0 |
| Show Me (Light) | 0.0 | 0.0 | 0.0 | -0.2 |
| Take Its Shadow (Shadow) | +0.9 | +1.4 | +1.1 | +1.4 |
| Give a Little Life (Life) | +4.5 | +1.9 | +1.7 | +0.8 |
| Dead Hands (Death) | +0.8 | 0.0 | +1.1 | +0.2 |
| Make It Forget (Mind) | +4.5 | +0.2 | +2.5 | +0.2 |
| On the Beat (Song) | +0.8 | +0.8 | +0.9 | +1.1 |
| Hard or Soft (Force) | +2.0 | -0.2 | +1.6 | +2.7 |
| Choose the Sickness (Poison) | +0.2 | +0.6 | +0.5 | +0.3 |
| Grain by Grain (Sand) | 0.0 | +0.2 | +1.1 | +0.6 |
| Tie Two Skills (Binding) | +1.7 | +2.2 | +3.6 | +4.2 |
| Trade Places (Space) | +3.4 | +1.9 | +2.0 | +0.6 |
| Learn Its Blood (Blood), at 15 | +2.7 | +3.1 | **+5.8** | +3.6 |
| Leave a Ghost (Spirit) | +1.2 | +0.8 | +1.4 | +1.4 |
| Rewrite It (Arcane) | +3.6 | +4.1 | -0.2 | **+5.0** |
| Pretend It Failed (Illusion) | +2.3 | +0.8 | +2.8 | +2.8 |
| One Small Thing (Conjuring) | 0.0 | 0.0 | 0.0 | 0.0 |
| Ask It to Stay (Summoning) | +1.1 | +0.8 | +2.5 | +1.2 |
| Already Done (Time), no cut | **+7.8** | +0.3 | **+7.0** | +2.5 |
| All kits (without: 64.0 and 36.1) | +2.0 | +1.4 | +1.9 | +1.7 |

- **Already Done** on an attack, played again on fresh seeds, twice at each cut: +7.3 and +8.6 with no cut. With 50 % less damage +3.6 and +4.1 at Level 9, but +6.9 and +4.7 at Level 6. With 70 % less, +4.5, +3.0, +0.2 and -2.8 at Level 6 and +3.9 and +4.4 at Level 9. **70 % it is.** The bench uses it in every fight, and it works once a day, so these are upper bounds.
- **Learn Its Blood** on an attack at Level 9: 15 chances +5.4 to +5.8, 12 chances +5.4 and +4.4, 10 chances +5.2, +4.0, +4.2 and +5.6 on four sets, 4.75 on average. **10 it is.** Two of the four sets stand over 5, inside the noise, so this is the way closest to the line. The bench takes half of all foes for a kind the skill knows.
- **Rewrite It** on a block is Strike Back itself, a shared way that S7b left as it is: on the same kits Strike Back adds as much.
- One Small Thing helps tricks and Show Me tells things, so neither adds wins here. Neither was weighed.

## Together

54 kits, each a usual character with its own Talents, 16 fights a kit. Wins in 100; in brackets the kits over 85 %.

| Grown | Level 6 | Level 9 |
|---|---|---|
| Nothing | 73.0 (11) | 58.8 |
| Split It, Strike Back | 78.9 (18) | 62.7 |
| Own way on the attack, Strike Back | 77.0 (12) | 61.3 |
| Own way on both | 75.9 (12) | 59.4 |
| After a Block, Split It, Strike Back | 79.3 (18) | 63.1 |
| After a Block, own way on both | 76.4 (12) | 60.1 |

At Level 9 the average stays under 85 % in every row. In every pair the affinities' ways are no stronger than the shared ones in their place.

**Own way on every attack and block of a kit**, with the final numbers (5 kits an affinity, 40 fights each):

| | Without | With | Kits over 85 %, of 135 | The largest |
|---|---|---|---|---|
| Level 6 | 67.7 | 70.4 | 20, then 21 | Life +9.0, Beast +7.0 |
| Level 9 | 40.8 | 44.3 | 2, then 4 | Beast +10.5, Water +9.0, Summoning +8.5, Frost +8.0 |

This takes a growth on every skill, far more than a character of these Levels has. Already Done loses up to 3.5 points when every skill uses it at any time, most likely because it spends the mana early (a guess).

## Saves

Copies of all 11 saves (17 timelines) load on the new code, and each replays to the same state. The one difference from the code before is the new empty list `way_asks`.

## Not tested

Every outside side in a scene with the narrator, the choices about talking, and whether the ways are fun: that is for the owner's play.

# The affinities' own ways in simulated fights (MF18.S7d)

2026-12-27, for D-258 "S7d" and `docs/specs/affinity-growth.md`. A throwaway bench plays the balance kits at D-256's prices, with the ways as patches, on the code before S1 (cbe64dc). No gear, rank 1 skills. The policy makes simple choices (the weakest other foe, the strongest attack to cut) and does not plan a fight around a way. Wins in %; differences of about 3 points are noise.

Fights: Level 1, two elites. Level 6, a standard foe one tier up with two minions, and two minions one tier up. Level 9, an elite one tier up, and two standard foes one tier up.

## One way alone

Points added by the way on the kit's first attack or first block. Up to 8 kits an affinity; 80 fights each at Level 9 and 60 at Level 6, final numbers 80. An asterisk marks a cell played with a slightly stronger number than the final one, given in the note.

| Affinity | Way | Level 6 attack | Level 6 block | Level 9 attack | Level 9 block |
|---|---|---|---|---|---|
| Flame | Burning Ground | 0.0 | 0.0 | +3.6 | +1.7 |
| Frost | Leave Ice | +1.9 | +3.5 | +2.0 | +2.0 |
| Water | Find a Way | +1.5 | +0.6 | +3.0 | +2.8 |
| Storm | Tallest First | -0.2 | +1.2 | +0.9 | +1.2 |
| Wind | Carried Along | +1.3 | +0.3 | +0.8 | +1.0 |
| Stone | Gather Weight | +4.2 | +1.9 | +3.8 | +1.9 |
| Iron | Until It Breaks | +1.7 | +4.0 | +3.4 | +3.0 |
| Growth | Bear Fruit | +1.7 | +4.4 | +1.1 | +1.9 |
| Beast | Choose Your Prey | +4.4 | +4.8 | 0.0 | +1.9 |
| Shadow | Take Its Shadow | +0.8 | +1.9 | +1.2 | +2.8 |
| Life | Give a Little Life (healing) | +3.8 | +2.3 | +1.2 | +0.6 |
| Death | Dead Hands | +0.2 | 0.0 | 0.0 | +0.2 |
| Mind | Make It Forget (heavy attack) | +3.1 | +0.2 | +2.5 | +0.2 |
| Song | On the Beat | +0.8 | +1.7 | +0.6 | +0.9 |
| Force | Hard or Soft, chosen by the odds | +2.0 | +3.4 | +1.6 | +2.5 |
| Poison | Choose the Sickness | 0.0 | +0.4 | +0.5 | +0.2 |
| Sand | Grain by Grain | 0.0 | +0.2 | +1.1 | +0.3 |
| Binding | Tie Two Skills | +1.9 | +1.9 | +3.4 | +3.4 |
| Space | Trade Places | +4.5 | +1.9 | +2.7 | +0.3 |
| Blood | Learn Its Blood | +1.0 | +2.5 | +4.4 | +3.0 |
| Spirit | Leave a Ghost | +1.2 | +1.0 | +1.4 | +1.6 |
| Illusion | Pretend It Failed | +1.5 | +0.6 | +3.0 | +1.7 |
| Summoning | Ask It to Stay | +1.2 | +1.0 | +1.9 | +0.8 |
| Time | Already Done, once every fight | +1.7 | +0.4 | +1.7 | +2.8 |

Light, Conjuring and Arcane were not played alone; the spec says why.

**Turned down after a first pass:** Find a Way (the cut to an attack 50 to 25 %, the damage 50 to 35 %), Until It Breaks (attack +75 to +50 %, a failed block stops half, not all), Gather Weight (10 to 7 % a turn; 8 % gave +5.0 at Level 6), Bear Fruit (5 to 4 % HP; 5 % gave +5.4), Trade Places (60 to 35 %; 60 % gave +7.1), Pretend It Failed (chance 15 to 10, risk 20 to 30 %).

**Always hard, always soft** (Force): hard lost 2.2 and 4.2 points on attacks at Levels 9 and 6; soft added 1.1 and 4.6. So it is a choice before the roll.

**A policy that plans for the way** (waits with a skill for its weight, keeps the beat, aims at the tallest or the prey; 60 fights at Level 9) did no better: Stone -4.0, Song 0.0, Storm +0.6, Beast 0.0. Holding a strong skill back costs more than the weight gives, so Gather Weight pays for a skill kept for later anyway.

## Several growths at once

"A" is the first attack, "G" the first block. "Shared" is After a Block and Split It on A, and Strike Back on G; "own for Split It" puts the affinity's way in Split It's place; "own on both" puts it on G too. Arcane played Split It or Carry Through.

| Level 9 | Nothing grown | Shared | Own for Split It | Own on both |
|---|---|---|---|---|
| No Talents, 81 kits | 45.2 | 53.5 | 53.2 | 50.7 |
| Kits over 85 % (new ones) | 3 | 7 (4) | 6 (3) | 4 (1) |
| Four Talents, some care, 54 kits | 62.3 | 70.3 | 69.5 | 67.8 |
| Kits over 85 % (new ones) | 7 | 11 (4) | 8 (1) | 8 (1) |
| The best four Talents, 54 kits | 77.8 | 89.3 | 88.1 | 84.8 |
| Kits over 85 % (new ones) | 25 | 37 (12) | 38 (13) | 31 (6) |

24 fights a kit, so a single kit's number can be 10 points off or more. The best four Talents are too strong before anything grows; that is S3a's finding, and its fix (Take the Hit turned down) is not in this bench.

| Level 6, three Talents, some care, 54 kits | Wins | Kits over 85 % (new ones) |
|---|---|---|
| Nothing grown | 81.4 | 21 |
| After a Block on A | 83.5 | 25 (4) |
| Own on A | 82.4 | 23 (2) |
| Both on A | 84.6 | 26 (5) |

**Level 1 against two elites** (108 kits, 40 fights each): 28.0 without, 28.9 with the way on the attack, 29.2 on the block. No kit is over 85 %.

## Left out

- 12 fights with Talents in which the bench stops with an error because Loose Magic had just beaten the last foe or a skill's target. It happens without a way too. The spec's build list has it.
- Real saves, gear, companions, rank 2 and up, and fights of more than three foes.

## How often a skill grows in real play

Successful uses in the last saves of the six blind playtests (Levels 5 to 12): skills with 15 or more were 1, 0, 1, 0, 0 and 0; with 5 or more, 1, 5, 4, 0, 0 and 1.

Scripts: `pantheon-plan/tools/affinity-growth/` in the project's files (`own_bench.py`, `together.py`; texts in `design.py`).

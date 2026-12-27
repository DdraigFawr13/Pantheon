# Grown skills in simulated fights (MF18.S7a)

2026-12-27, for D-258. A throwaway bench plays the balance kits at D-256's prices, with the ways as patches. No gear, rank 1 skills, a fixed policy that does not try to make the most of a way. Only the first attack and the first block of a kit grow, unless the row says all. Wins in %; differences of 2 to 3 points are noise.

Fights: Level 1, two elites. Level 6, a standard foe one tier up with two minions, and two minions one tier up. Level 9, an elite one tier up, and two standard foes one tier up.

## One way alone

60 kits, 40 fights each; points added.

| Way | Level 1 (27.8 without) | Level 6 (71.3) | Level 9 (42.3) |
|---|---|---|---|
| Split It | +4.9 | +3.9 | +2.7 |
| After a Block | +2.5 | +2.7 | +3.0 |
| Carry Through | +0.8 | +0.5 | +1.4 |
| Quick Trick, as a pinned foe | +3.4 | +1.1 | +1.6 |
| Strike Back at 50 % | +3.8 | +3.7 | +6.1 |
| Half Price, on a block | +0.3 | -0.3 | -0.1 |
| Stronger, on the attack | +0.8 | +0.1 | +0.6 |
| Stronger, on the block | +0.1 | 0.0 | +0.1 |

**Strike Back is turned down to 35 %:** then +3.1 at Level 9 (60 kits, 30 fights each, 38.9 without).

**Sooner**, on all attacks and blocks of 40 kits that hold a skill with a wait (30 fights each): -1.0 at Level 1 and +0.9 at Level 9. One hand, Bramblehide, went from 73 to 87.

**Mix In**, Level 9, 30 kits, 30 fights each, every foe with a random affinity: 40.2 without, 40.2 to 44.2 with one of four affinities.

## Together

Level 9, 60 kits, 30 fights each, Strike Back at 35 %:

| Grown | Wins | Kits over 85 % |
|---|---|---|
| Nothing | 38.9 | 0 |
| Attack twice (After a Block, Split It), block once (Strike Back) | 46.2 | 1 (90, was 77) |
| The same, and Quick Trick | 49.1 | 2 |

With Talents, 30 kits, 30 fights each. "Some care" is the stronger of two at each pick, "best" the best found in `new-talents-2026-12-27.md`; Take the Hit is turned down in both.

| | Nothing grown | After a Block | and Strike Back | and Split It |
|---|---|---|---|---|
| Level 6, three with some care | 78.4 | 80.9 | 83.4 | 86.2 |
| Level 9, four with some care | 59.3 | 61.3 | 64.2 | 67.0 |
| Level 9, best four | 80.8 | 82.9 | 85.3 | 89.7 |

By Level 6 a character has one growth, at most two, so 80.9 and 83.4 are the columns that count there.

## How many uses

Successful uses in the six blind playtests' saves, at the old prices. Growths by Level 10, four testers who got there; the other two stopped at Levels 5 and 6:

| Pace | Growths by Level 10 | Level of the first |
|---|---|---|
| 3 and 10 | 3, 9, 8, 2 | 5, 3, 3, 3 |
| **5 and 15** | 2, 5, 5, 1 | 6, 8, 4, 4 |
| 10 and 30 (today's Insight) | 1, 1, 2, 1 | 7, 10, 6, 10 |

## A slip it found

Ghost Form (`thin`, `engine/own/varied_s13.py`, `cast`) stops with an error (`StopIteration`) when Loose Magic has just beaten the foe it is aimed at. The same slip as Summoning's in `new-talents-2026-12-27.md`. Seen twice in the bench with several Talents held, not tried in the game; S2 or S3b should repair both with a test.

Scripts: `/mnt/project-files/pantheon-plan/tools/skill-growth/` (`grow_bench.py`, `run2.py`, `run3.py`, `fit.py`; `design.py` holds the texts, `form.py` makes the round).

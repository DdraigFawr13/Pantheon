# Several Talents and how they grow, in the game's own engine (MF18.S3b)

2026-12-27, for D-257, rules 2026.12.207. The balance kits play real fights with the built rules. No gear, rank 1 skills. A fixed policy calls on each Talent by a simple rule, not by the best plan. "Points" are wins in 100; each line compares the same kits and seeds with and without. ± is one standard error.

Fights: Level 9, an elite one tier up, and two standard foes one tier up. Level 6, a standard foe one tier up with two minions, and two minions one tier up.

## Several together

60 kits, 20 fights each, on seeds no search had seen (1,200 fights a cell).

| What the character has | Level 9 | Level 6 |
|---|---|---|
| No Talent | 37.9 | 60.2 |
| No Talent, first attack and first block grown (Split It, Strike Back) | 42.8 | 69.7 |
| Its own offers, any pick, any way to grow | 44.6 | 67.0 |
| Its own offers, the strongest pick each time | 54.8 | 76.7 |
| The same, with grown skills | **59.0** | **82.0** |
| Take the Hit, Spell in Hand, Stubborn Heart, and at Level 9 Cornered Wolf | 71.2 | 82.2 |
| The same, with grown skills | 74.9 | 89.1 |
| With Loose Magic in place of Cornered Wolf (Level 9) or Take the Hit (Level 6) | 74.5 | 82.6 |
| The same, with grown skills | **79.3** | **88.1** |

- A character holds 4 Talents and two ways at Level 9, 3 Talents and one way at Level 6. The offers are the game's own draws.
- **A usual character stays under the 85 % line** at both levels. Only a chosen set passes it, at Level 6, which D-257 (6) allows. On another draw of 30 kits the best set won 90 % at Level 9; single kits reach 100.
- The design's bench had 68 to 71 % for a careful four at Level 9 on eight stronger kits; 59 is over 60 kits drawn at random.

## Each way alone, Level 9

Every built way that touches a fight, 12 to 24 kits, 280 to 860 fights a line. The line for a way is 5 points (D-257).

| Way | Added first | On fresh seeds |
|---|---|---|
| Loose Magic 1 (the bad result goes to a foe) | +3.5 | **+7.4 ±0.9**, turned down: **+4.1 ±0.7** |
| Battle Medic 1 (on top of another move) | +6.2 | **+6.5 ±1.1**, turned down: **+4.4 ±1.0** |
| Second Thoughts 2 (the foe hits another foe) | +6.2 | +4.4 ±0.7 |
| Follow Through 2 (the bonus lasts into the next fight) | | +5.4 ±0.9 if every fight started with the full bonus, which none can |
| Water Thrift and Sap Thrift 2 (the price comes back as HP) | +5.7 | +3.3 ±0.7, +3.5 ±0.8 |
| Spell in Hand 1 (the held attack leaves its mark) | +5.2 | +2.8 ±0.7 |
| Make a Weakness 1, all foes of one kind | | +3.6 ±0.8 |
| Wrong Way Round 1 | +3.9 | +2.9 ±0.6 |
| Repeat Combination 2 | +3.8 | |
| Learn from Misses 1 and 2 | +3.5, +2.8 | |
| Spare Motion 1, Shared Power 2, Take the Hit 1, a fork's mark, Empty Reserves 1 | +2.3 to +2.8 | |
| Every other one | -0.6 to +2.1 | |

**Turned down:**

- **Loose Magic 1:** the foe took a whole hit. It now loses what the character would have lost, 15 % of the character's full HP.
- **Battle Medic 1:** it healed half as much on top of another move. It now heals a third as much, and the text says so.

## Not measured

- The bench has no companion, so every way for a companion is tested by rule only.
- Never reached by the bench: Three in a Row (needs three affinities), Thief of Weather's two ways, a chosen pair of Two Rivers, the ways of Open Hand and Quiet Exit, the second flaw, Push Your Luck 1.
- Read too low, because the script uses them badly: Push Your Luck 2 and Cornered Wolf 2.
- Real play. S9 has a blind player to Level 6.

Script: `way_bench.py` in the project's files, `pantheon-plan/tools/talent-offers/`.

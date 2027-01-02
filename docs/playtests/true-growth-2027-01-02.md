# The first skills' own ways, measured (MF23.S1, D-325)

Fights by the game's own engine, 2027-01-02, with characters of Level 6 and Level 9. Four fights each: a standard foe a tier up with two minions ("crowd"), two standard foes a tier up, elites of the same tier (2 at Level 6, 3 at Level 9), and one elite a tier up. Numbers are points added to the share of these fights won, with the standard error. A way alone may add less than 5 (D-258). The tool is `pantheon-plan/tools/true-growth/ways_bench.py` in the project's files.

Without any growth the kits win: Feeding Vine's 40.7 % at Level 6 and 47.5 % at Level 9, Hearthward's 20.2 % and 19.3 %, Mana Blade's 29.2 % and 34.2 %. So no pair comes near the 85 % line of D-251.

## Each way alone (150 fights a cell)

| Way | Level 6 | Level 9 | Played with |
| --- | --- | --- | --- |
| Ripe Vine | 0 | +0.3 | no fruit at the start |
| **Ripe Vine, 5 %, at most 2** | +3.7 ±0.8 | +4.5 ±0.8 | both fruits brought along |
| Ripe Vine, 6 %, at most 3 | +5.8 | +7.5 | all fruits brought along |
| Ripe Vine, 4 %, at most 3 | +4.2 | +5.2 | all fruits brought along |
| Sleeping Vine, awake for good | +30.8 | +32.3 | asleep on a foe of every fight |
| Sleeping Vine, 2 turns unless Feeding Vine hits (80 fights a cell) | +9.1 | +6.9 | the same |
| **Sleeping Vine, 1 turn unless Feeding Vine hits** | +4.3 ±1.1 | +3.0 ±1.0 | the same |
| Tug the Vine | +1.2 | +2.3 | tugs at heavy attacks and blocks |
| Pick Your Meal | -1.0 | -0.7 | mana when under half |
| Let It Wait | -0.2 | +0.5 | above half HP |
| Tend the Warmth | +1.7 | +1.8 | |
| Take the Worst | -0.3 | +0.5 | against heavy attacks |
| Take It with You | +2.5 | +3.2 | a warmth of 4 turns brought along |

Sleeping Vine is the surprise: a vine that is simply there when the fight starts saves the whole turn that planting it costs, and healing from turn 1 on is worth 30 points in these fights. Even at the lowest strength it added 24. So it lets go after the first turn, unless the player spends a turn on Feeding Vine after all.

Pick Your Meal and Let It Wait win no more fights here. They are there for low mana and for long fights.

## Two together (100 fights a cell)

| Feeding Vine | Level 6 | Level 9 |
| --- | --- | --- |
| Ripe Vine and Tug the Vine | +4.2 ±1.1 | **+7.5** ±1.4 |
| Ripe Vine and Sleeping Vine | **+6.8** ±1.5 | +6.0 ±1.5 |
| Sleeping Vine and Tug the Vine | +4.8 ±1.4 | +4.0 ±1.4 |
| Ripe Vine and Pick Your Meal | +2.0 ±1.1 | +3.0 ±1.3 |

| Hearthward | Level 6 | Level 9 |
| --- | --- | --- |
| Take It with You and Tend the Warmth | **+2.0** ±0.9 | **+5.0** ±1.1 |
| Take It with You and Take the Worst | +1.8 ±1.0 | +3.8 ±1.2 |
| Take It with You and Let It Wait | +0.5 ±1.1 | +3.2 ±1.3 |
| Let It Wait and Tend the Warmth | +1.0 ±1.0 | +2.8 ±1.2 |
| Tend the Warmth and Take the Worst | -0.5 ±0.7 | +0.5 ±1.0 |
| Let It Wait and Take the Worst | -1.2 ±1.1 | +0.8 ±1.2 |

Mana Blade (its five ways are from D-317, and were measured alone only). The player opens with the blade, uses its edge with the weapon and blocks heavy attacks under 60 % HP:

| Mana Blade | Level 6 | Level 9 |
| --- | --- | --- |
| Drink the Block alone | +1.5 ±0.6 | 0 |
| Piercing Edge alone | -0.2 ±0.2 | -0.8 ±0.4 |
| Thirsty Edge alone | -0.8 ±0.4 | -0.8 ±0.4 |
| Drain Strength alone | +1.8 ±0.7 | +0.5 ±0.5 |
| Full Blade alone | +2.8 ±0.8 | +1.0 ±0.5 |
| Drain Strength and Full Blade | **+4.8** ±1.1 | +1.5 ±0.7 |
| Drink the Block and Full Blade | +3.2 ±0.9 | **+1.8** ±0.7 |
| Drink the Block and Drain Strength | +3.5 ±0.9 | +0.5 ±0.5 |
| the other seven pairs | -0.5 to +2.5 | -1.5 to +0.2 |

D-317 found +4.5 at Level 9 for Drink the Block and for Full Blade, in other fights and played for that way. A first run here used the blade only when low on mana, as the kit `Mana Blade` does. It showed zeros, because the blade hardly came up, and isn't counted.

Two ways together add up to about the sum of the two; none makes the other stronger than that. Feeding Vine's numbers are for a player who comes into every fight with both fruits or the vine asleep on the right foe, so they are the most it can be.

## Not measured

- Feed a Friend and Pass It On, which need a companion or a talk: no fight here has either.
- Grow Food's five ways. They work outside fights, and the narrator follows their texts.
- A live narrator with any of them.

# ChatGPT's late techniques, in the game's own fights (MF21.S7e)

**Answer:** none of them is too strong, so every number stays as on ChatGPT's version. No way adds more than 2.2 points to the wins when it is on one skill, and the limit is 5. They help a little when mana and stamina are low, and hardly at all when they are full.

Made with `scripts/balance_kits.py`'s kits in the engine itself. Each skill of a kit had grown twice before. A kit met four fights of its own Tier: two elites; one elite a Tier up; two standard foes a Tier up; one standard foe a Tier up with two minions. "Low" starts the fight with 30 % of both pools.

## The three ways, Level 15, 48 kits, 20 seeds a fight

Points of wins against the same kits without the way (42.8 % full, 38.3 % low), on average over the four fights. In brackets the fight where it did most.

| Way, and where | Full pools | Low pools |
|---|---|---|
| Catch Your Breath, on one attack | +0.1 (+0.2) | +0.3 (+0.5) |
| Catch Your Breath, on one block | 0.0 (+0.1) | +0.3 (+0.6) |
| Catch Your Breath, on every skill | +0.1 (+0.2) | +1.0 (+2.0) |
| Last Reserve, on one attack | 0.0 (+0.2) | +1.8 (+2.2) |
| Last Reserve, on one block | -0.1 (0.0) | +0.3 (+1.0) |
| Last Reserve, on every skill | +0.1 (+0.1) | +3.5 (+6.4) |
| To compare: Carry Through, on one attack | +0.9 (+1.8) | +0.8 (+1.7) |

- "Every skill" takes a third growth in each skill, so 30 successful uses of each. It is there to show the most that can happen.
- At Level 11, with full pools, 40 kits and 15 seeds a fight, none did more than +0.8 in any fight.
- Field Practice works only outside fights, so it has no fights to measure.

## The five tricks, 44 kits that have one of the skills

The same kit with the trick off and on. The player in these fights uses a plain attack on a foe that blocks while a bolt circles, and a staff at a quarter of the stamina or less.

| Level, pools, seeds | Off | On | Most for one kit |
|---|---|---|---|
| 11, full, 60 | 18.4 % | 18.8 % | +2.5 |
| 15, full, 40 | 37.4 % | 37.9 % | +3.8 |
| 15, low, 40 | 28.1 % | 28.8 % | +3.8 |

- **Crossfire** does all of that. It came up in most fights of an Arcane kit.
- **Aftershock** came up 8 to 18 times in a whole run, **Recall** 25 to 50 times and **Deep Draw** 29 times, in the low run only. They won no fights on their own.
- **Walking Staff** was never used: no kit that conjures weapons ran that low on stamina. What it does is tested, its worth in a fight is not measured.
- A gain for one kit rests on 160 to 240 fights, so 3 points can be luck.

## Other runs

- `scripts/skill_lab.py` on the five skills finds nothing that breaks. It says of Conjure Weapon and Held Edge that they are hardly worth a turn at Level 1. That was so before: the trick is off at Level 1.
- The kit fights (`pytest -m kit_fights`) all pass.

## Not tried

A real game at Tier 2. No game has reached it.

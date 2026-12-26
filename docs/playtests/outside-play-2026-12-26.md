# What a clever plan should add, and what spells should cost outside fights, 2026-12-26

Measured by `scripts/outside_play.py` (MF14.S2a, D-242) on the saves of the last six blind playtests: 859 turns with 331 rolls outside fights, read with rules 2026.12.171. Nothing was played or changed. The bonus and the cost are for MF14.S2 to build.

## What it says

1. **A plan adds 10 in 100 to a Routine roll, and never lifts it past 85.** Even a player with a plan for every single Routine roll still fails 1 in 5 of them (19.8 in 100, today 29.7).
2. **Why the 85.** Without it, a roll that stands at 80 or more can't fail once there is a plan, and an ordinary task can still fail "now and then" (D-239). Today it changes almost nothing (7 of 236 rolls stand above 75), but the strongest stat gets there from about Level 15.
3. **A spell costs its mana, with or without a roll.** The six players used 71 spells for free. Had they paid, no spell would ever have been too dear, and the least left in any bar was 28 of 73.
4. **Neither number speaks against what was recommended,** so no form went out.

## The numbers for MF14.S2

| What | Number |
|---|---|
| A plan on a Routine roll, where it did not already make the task easier | +10 in 100 |
| The most that bonus can lift a chance to | 85. From 76 to 84 it adds what is left; at 85 or more it adds nothing, and never lowers the chance |
| A plan that moves the task a step, such as Hard to Routine | What it does today (+20), and not the 10 as well |
| Trials, jobs, vows, grudges | No plan, as today |
| A spell used outside a fight | Its own price, discounts and Talents included (`_cast_price`), once a use |
| A spell dearer than the mana left | Refused, as `cast` does already |

**For S2 to settle, not measured as a question:**

- **Skills that cost stamina have the same gap:** 5 rolls named one and paid nothing. I would charge them the same way, since their cards name a price too.
- **When the plan adds nothing** (85 or more), the card must not credit it (S1's rule).
- **Asking first:** S1 asks before every roll below 50. A plan that lifts a 40 to 50 also takes that question away.

## The plan's bonus

**How.** Every roll outside a fight was read from the saves with its recorded die, and its odds worked out as the rules stand today (four of the saves are older than D-239, which made high stats count for more). Left out: 19 rolls on turns where a Trial, job, vow or grudge moved, 7 Routine ones on things below the character's Tier, which can't fail, and one that never rolled. That leaves 304, of which 236 are Routine. *Fails*, *At a cost* and *Clean* are exact, over all faces of the die. *Same dice* replays the die that fell. *Can't fail* counts rolls whose chance is 90 or more: a miss by up to 10 is a success at a cost.

**Read the first table as the upper limit:** it gives every Routine roll a plan. In the last two playtests, 26 of 66 rolls had one credited.

**Every Routine roll, as if each had a plan** (236 rolls)

| Bonus | Mean odds | Fails | At a cost | Clean | Same dice: failed | Can't fail |
|---|---|---|---|---|---|---|
| none, as now | 60.3 | 29.7 | 10.0 | 60.3 | 60 | 0 |
| 5 | 65.3 | 24.7 | 10.0 | 65.3 | 51 | 1 |
| 10 | 70.3 | 19.8 | 10.0 | 70.3 | 42 | 2 |
| 10, not past 80 | 69.7 | 20.3 | 10.0 | 69.7 | 43 | 0 |
| 10, not past 85 | 70.2 | 19.8 | 10.0 | 70.2 | 42 | 0 |
| 15 | 75.3 | 14.8 | 9.9 | 75.3 | 30 | 13 |

**Routine rolls that had a plan credited** (33 rolls)

| Bonus | Mean odds | Fails | At a cost | Clean | Same dice: failed | Can't fail |
|---|---|---|---|---|---|---|
| none, as now | 55.7 | 34.3 | 10.0 | 55.7 | 10 | 0 |
| 5 | 60.7 | 29.3 | 10.0 | 60.7 | 9 | 0 |
| 10 | 65.7 | 24.3 | 10.0 | 65.7 | 8 | 0 |
| 10, not past 80 | 65.5 | 24.5 | 10.0 | 65.5 | 8 | 0 |
| 10, not past 85 | 65.7 | 24.3 | 10.0 | 65.7 | 8 | 0 |
| 15 | 70.7 | 19.3 | 10.0 | 70.7 | 6 | 1 |

**Routine, on the best stat, Levels 8 to 11** (62 rolls)

| Bonus | Mean odds | Fails | At a cost | Clean | Same dice: failed | Can't fail |
|---|---|---|---|---|---|---|
| none, as now | 67.5 | 22.5 | 10.0 | 67.5 | 13 | 0 |
| 5 | 72.5 | 17.5 | 10.0 | 72.5 | 12 | 0 |
| 10 | 77.5 | 12.5 | 10.0 | 77.5 | 8 | 1 |
| 10, not past 80 | 75.6 | 14.4 | 10.0 | 75.6 | 9 | 0 |
| 10, not past 85 | 77.3 | 12.7 | 10.0 | 77.3 | 8 | 0 |
| 15 | 82.5 | 7.7 | 9.8 | 82.5 | 6 | 11 |

**What it does to the pace** is small, and an estimate: with the same dice, a roll that turns clean earns what clean rolls earned beyond the others at those levels. The rule bender's 10 % is the most, from few rolls, and again for a plan every time. Talkers level slowly today (55 and 50 XP a turn against 132), so that is no harm.

| XP, if every roll had a plan (estimate) | 5 | 10 | 10, not past 80 | 10, not past 85 | 15 |
|---|---|---|---|---|---|
| tier2 | +4.1 % | +4.8 % | +4.1 % | +4.8 % | +6.1 % |
| fighter | +0.0 % | +0.8 % | +0.0 % | +0.8 % | +0.8 % |
| numbers | +0.8 % | +1.6 % | +1.3 % | +1.6 % | +3.2 % |
| ordinary | +0.1 % | +0.7 % | +0.7 % | +0.7 % | +0.9 % |
| rulebender | +5.5 % | +10.0 % | +10.0 % | +10.0 % | +10.0 % |
| phone | +0.0 % | +0.0 % | +0.0 % | +0.0 % | +2.9 % |

**By the odds before the plan:** the new odds, then how often it fails in 100.

| Odds without a plan | none, as now: fails | 5: fails | 10: fails | 10, not past 80: fails | 10, not past 85: fails | 15: fails |
|---|---|---|---|---|---|---|
| 35 | 35: 55 | 40: 50 | 45: 45 | 45: 45 | 45: 45 | 50: 40 |
| 40 | 40: 50 | 45: 45 | 50: 40 | 50: 40 | 50: 40 | 55: 35 |
| 50 | 50: 40 | 55: 35 | 60: 30 | 60: 30 | 60: 30 | 65: 25 |
| 60 | 60: 30 | 65: 25 | 70: 20 | 70: 20 | 70: 20 | 75: 15 |
| 65 | 65: 25 | 70: 20 | 75: 15 | 75: 15 | 75: 15 | 80: 10 |
| 70 | 70: 20 | 75: 15 | 80: 10 | 80: 10 | 80: 10 | 85: 5 |
| 75 | 75: 15 | 80: 10 | 85: 5 | 80: 10 | 85: 5 | 90: 0 |
| 80 | 80: 10 | 85: 5 | 90: 0 | 80: 10 | 85: 5 | 95: 0 |
| 85 | 85: 5 | 90: 0 | 95: 0 | 85: 5 | 85: 5 | 100: 0 |
| 90 | 90: 0 | 95: 0 | 100: 0 | 90: 0 | 90: 0 | 100: 0 |

At Levels 15 and 20 the smith's best stat should stand at 79 and 88 for a Routine task of its own Tier (estimates in `docs/specs/outside-odds.md`). A flat 10 would leave it failing 1 in 100 and never; with the 85, both fail 5 and 2 in 100.

## Mana

**How.** Each save's bar was replayed event by event in three ways. **no:** as it was saved. **named:** a spell named in a roll that paid nothing now pays its price, and so does a spell used with no roll. **every:** the hardest case, where every other roll outside a fight is a 5 mana spell too. What comes back at the end of an exchange and on a short rest was worked out again for the emptier bar. *Too dear* counts spells that cost more than was left.

| Save | Charge | Uses charged | Most between two full bars | Full again | Least left | Too dear | Fights begun, mean bar |
|---|---|---|---|---|---|---|---|
| tier2 | no | 0 | 0 | 8 | 72 of 82 (turn 22) | 0 | 100 % |
| tier2 | named | 33 | 8 | 15 | 58 of 103 (turn 92) | 0 | 97 % |
| tier2 | every | 122 | 20 | 16 | 18 of 103 (turn 94) | 0 | 82 % |
| fighter | no | 0 | 0 | 2 | 82 of 90 (turn 104) | 0 | 100 % |
| fighter | named | 0 | 0 | 2 | 82 of 90 (turn 104) | 0 | 100 % |
| fighter | every | 36 | 7 | 20 | 55 of 85 (turn 76) | 0 | 92 % |
| numbers | no | 0 | 0 | 22 | 42 of 55 (turn 10) | 0 | 99 % |
| numbers | named | 18 | 4 | 21 | 47 of 70 (turn 46) | 0 | 94 % |
| numbers | every | 68 | 17 | 9 | 0 of 70 (turn 51) | 0 | 73 % |
| ordinary | no | 0 | 0 | 12 | 64 of 97 (turn 80) | 0 | 94 % |
| ordinary | named | 3 | 2 | 11 | 64 of 97 (turn 80) | 0 | 93 % |
| ordinary | every | 36 | 9 | 7 | 31 of 83 (turn 59) | 0 | 81 % |
| rulebender | no | 0 | 0 | 1 | 40 of 45 (turn 4) | 0 | 100 % |
| rulebender | named | 11 | 9 | 2 | 28 of 73 (turn 38) | 0 | 100 % |
| rulebender | every | 29 | 15 | 1 | 0 of 66 (turn 21) | 16 | 78 % |
| phone | no | 0 | 0 | 3 | 48 of 55 (turn 17) | 0 | 99 % |
| phone | named | 6 | 4 | 3 | 35 of 50 (turn 6) | 0 | 82 % |
| phone | every | 16 | 16 | 1 | 2 of 65 (turn 35) | 8 | 28 % |

- **Paying is felt, and it doesn't stop anybody.** The rule bender would have gone 9 uses on one bar and been down to 28 of 73 on turn 38, with no rest since the start.
- **Casting at every roll does run dry,** for the two who hardly slept: 16 of the rule bender's 45 uses and 8 of the phone player's 24 would have been refused. That is the choice D-242 wants. A short rest gives back a quarter of the bar, twice between nights; in these runs the phone player took one and the rule bender none.
- **Fights start a little emptier:** with the named spells paid, the mean bar at the start of a fight is 82 % at worst (the phone player), and 93 % or more for the others.
- **Prices:** most Common spells cost 5, Uncommon 8, Rare 12. The six started with a bar of 45 to 59 and ended with 65 to 131.

| Rarity | What its mana spells cost: how many |
|---|---|
| common | 3: 38, 5: 369 |
| uncommon | 8: 352 |
| rare | 12: 234 |

## Limits

- A spell used with no roll leaves nothing in the save. I found nine by reading: every move of the rule bender and the phone player, and in the other four the turns whose text names a spell. A few may be missing.
- Players who pay would play differently. This shows what they could afford, not what they would do.
- Six testers, all at Tier 1 but for the last turns. Nothing at Level 12 and up was measured.
- MF14.S1 will take a spell's rank off rolls that are not the spell, 5 in 100 a rank. The odds above still have it.

## Run it again

The saves are in the project files, `playtest-<name>/pantheon.db`, copied to `<name>.db`:

```
uv run python scripts/outside_play.py tier2.db fighter.db numbers.db ordinary.db rulebender.db phone.db \
  --unrolled tier2:87:y_echo tier2:164:y_echo numbers:27:x_runesmith_rune_of_edge \
  numbers:34:x_runesmith_rune_of_edge numbers:54:iron_skin numbers:210:iron_skin \
  rulebender:32:mending_tide rulebender:38:y_sleight_of_space phone:18:y_cold_hands
```

It first checks itself: today's rules give every recorded outcome outside fights again from its die, and every return of mana, in all six saves.

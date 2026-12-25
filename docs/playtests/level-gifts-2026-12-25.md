# A Common skill at Levels 3, 5, 7 and 9: wins by level, 2026-12-25

MF8.S9 (D-223), rules 2026.12.152 with the new offers off and on, so nothing else differs. 40 real starts on the affinity rules, the same 40 in every row, 24 scored fights each. Free points go to the main stat. A character picks an attack first, then a guard, a heal and a bind, else another attack, and plays the best of its own ways to fight, chosen on other seeds. Each cell reads without → with, in % of fights won. The standard error of a cell is at most 3.7 points; both sides are the same characters, so their difference is steadier than that, but it was not measured apart.

## With the starting skills alone

| Level | Fight skills | Standard and 2 minions, Tier 1 | Elite, Tier 1 | Standard, Tier 2 | Elite, Tier 2 |
|---|---|---|---|---|---|
| 1 | 1.9 → 1.9 | 66.4 → 66.4 % | 81.2 → 81.2 % | 71.6 → 71.6 % | 19.9 → 19.9 % |
| 3 | 1.9 → 2.8 | 82.7 → 85.9 % | 91.1 → 91.4 % | 80.2 → 83.1 % | 31.8 → 34.1 % |
| 5 | 1.9 → 3.6 | 92.5 → 94.7 % | 97.5 → 97.8 % | 89.0 → 91.2 % | 37.2 → 41.0 % |
| 7 | 1.9 → 4.4 | 96.7 → 97.6 % | 100.0 → 99.7 % | 91.8 → 92.4 % | 41.7 → 49.8 % |
| 9 | 1.9 → 5.2 | 99.4 → 99.9 % | 100.0 → 100.0 % | 95.9 → 96.5 % | 47.3 → 58.0 % |

## With one full rest's offers and two town lessons as well

| Level | Fight skills | Standard and 2 minions, Tier 1 | Elite, Tier 1 | Standard, Tier 2 | Elite, Tier 2 |
|---|---|---|---|---|---|
| 1 | 5.2 → 5.2 | 74.3 → 74.3 % | 83.3 → 83.3 % | 70.6 → 70.6 % | 25.0 → 25.0 % |
| 3 | 5.2 → 5.9 | 85.9 → 86.2 % | 89.4 → 89.4 % | 81.4 → 82.2 % | 31.4 → 34.3 % |
| 5 | 5.2 → 6.7 | 93.6 → 94.2 % | 97.3 → 97.8 % | 88.2 → 89.2 % | 40.4 → 42.6 % |
| 7 | 5.2 → 7.6 | 99.0 → 99.4 % | 99.8 → 99.8 % | 92.0 → 93.1 % | 48.0 → 52.1 % |
| 9 | 5.2 → 8.3 | 99.9 → 99.9 % | 100.0 → 100.0 % | 96.2 → 96.4 % | 55.7 → 59.9 % |

## What it says

- The skills help most in the hard fight: a Tier 2 elite at Level 9 goes from 47.3 to 58.0 % with the starting skills alone, and from 55.7 to 59.9 % for a character who also rested and took lessons.
- Fights of the character's own Tier were nearly always won at Level 7 already, and still are. The new skills add at most 3.2 points there (Level 3).
- Every level of the eight in two Tiers offered three skills to each of 200 new characters; none ran out. The rows of `growth-2026-12-25.md` play one fixed skill, so they do not see this change.

**Not measured:** steps and skills used outside fights, which are about a third of the skills offered (1,612 of 4,800).
**For MF9.S5:** measure with the offers on. Script: project files, `pantheon-plan/tools/level-gift/gifts.py`.

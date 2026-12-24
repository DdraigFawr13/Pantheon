# Research: casting times (2026-12-24)

## Question and depth

The owner wants "a sort of action economy similarish to pathfinder in that some more powerful spells simly take more time". Depth: Quick, chosen by me, one session. Pages were read through a summarising fetch tool, so quotes are as it returned them. Status: Proposed.

## Pathfinder's rules

| Rule | Quote | Source | Here |
|---|---|---|---|
| Spells differ in how many actions they take | "Spells can vary in how many actions they take, as shown in the spell's stat block." | [2nd edition, Casting Spells](https://roll20.net/compendium/pf2/Rules:Casting%20Spells) | a skill can have a long version |
| One spell, more time, another effect: Heal is touch for one action, 30 feet for two, everyone around for three | "You disperse vital energy in a 30-foot emanation." | [Heal](https://roll20.net/compendium/pf2/Spells:Heal) | the model for "now, or longer" |
| Some take minutes or hours, never in a fight | "you can't cast them in an encounter"; "If combat breaks out while you're casting one, your spell is disrupted." | Casting Spells, as above | hours outside fights |
| 1st edition: a long cast can be lost | "If you lose concentration before the casting is complete, you lose the spell." | [1st edition rules](https://www.aonprd.com/Rules.aspx?ID=226) | a heavy blow breaks it |

Only the ideas are used; names and wording are ours.

## Measured

Throwaway scripts on the real engine, 400 fights a row: level 5, Cinder Shot, Ember Mantle and Detonate. The slow spell is faked: a casting turn is a turn with no effect, and it lands as one attack that also takes hits off every foe. "1+2 all, 2 turns" is 1 hit on the first foe and 2 more on every foe, on the second turn. "Cover" is how much of the blows the casting turn stops. Each cell is wins, turns, and HP left. The policy guards on a heavy blow and keeps the spell.

### One slow spell at the start

| Way of playing | 1 standard | 3 minions | 1 elite | 2 standard | 3 standard | elite+2 standard | 2 elites | elite 1 tier up |
|---|---|---|---|---|---|---|---|---|
| no slow spell | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 98 %, 3.0, 73 % | 100 %, 3.0, 71 % | 95 %, 3.3, 53 % | 82 %, 3.7, 40 % | 72 %, 4.2, 35 % | 81 %, 3.6, 42 % |
| 2 turns, 1+1 all, cover 0 | 100 %, 1.7, 92 % | 100 %, 1.8, 84 % | 96 %, 3.9, 59 % | 98 %, 3.2, 59 % | 92 %, 3.2, 46 % | 74 %, 3.8, 33 % | 60 %, 4.1, 24 % | 69 %, 4.1, 29 % |
| 2 turns, 1+1 all, cover 50 | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 97 %, 4.0, 64 % | 99 %, 3.2, 66 % | 94 %, 3.2, 54 % | 80 %, 3.9, 40 % | 73 %, 4.4, 31 % | 76 %, 4.3, 34 % |
| 2 turns, 1+1 all, cover 100 | 100 %, 1.7, 92 % | 100 %, 1.8, 90 % | 97 %, 4.0, 71 % | 100 %, 3.2, 72 % | 97 %, 3.3, 62 % | 86 %, 4.0, 48 % | 78 %, 4.5, 40 % | 81 %, 4.5, 39 % |
| 2 turns, 1+2 all, cover 0 | 100 %, 1.7, 92 % | 100 %, 1.8, 84 % | 96 %, 3.6, 62 % | 98 %, 3.0, 60 % | 92 %, 3.1, 47 % | 76 %, 3.7, 34 % | 64 %, 3.9, 26 % | 72 %, 3.9, 33 % |
| 2 turns, 1+2 all, cover 50 | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 97 %, 3.7, 68 % | 99 %, 3.1, 66 % | 94 %, 3.1, 55 % | 82 %, 3.9, 41 % | 76 %, 4.2, 34 % | 78 %, 4.0, 39 % |
| 2 turns, 1+2 all, cover 100 | 100 %, 1.7, 92 % | 100 %, 1.8, 90 % | 98 %, 3.7, 74 % | 100 %, 3.1, 73 % | 97 %, 3.2, 63 % | 86 %, 4.0, 49 % | 80 %, 4.3, 43 % | 83 %, 4.1, 45 % |
| 3 turns, 1+2 all, cover 0 | 100 %, 1.7, 92 % | 100 %, 1.9, 82 % | 90 %, 4.4, 49 % | 95 %, 3.5, 53 % | 86 %, 3.3, 43 % | 68 %, 4.0, 29 % | 50 %, 4.2, 19 % | 61 %, 4.3, 22 % |
| 3 turns, 1+2 all, cover 50 | 100 %, 1.7, 92 % | 100 %, 1.9, 87 % | 96 %, 4.5, 59 % | 99 %, 3.5, 62 % | 94 %, 3.4, 52 % | 76 %, 4.2, 38 % | 72 %, 4.7, 28 % | 73 %, 4.7, 31 % |
| 3 turns, 1+2 all, cover 100 | 100 %, 1.7, 92 % | 100 %, 1.9, 91 % | 98 %, 4.6, 71 % | 100 %, 3.5, 73 % | 97 %, 3.5, 63 % | 86 %, 4.5, 50 % | 81 %, 4.9, 44 % | 83 %, 4.9, 42 % |
| 3 turns, 1+3 all, cover 0 | 100 %, 1.7, 92 % | 100 %, 1.9, 82 % | 90 %, 4.4, 49 % | 95 %, 3.5, 53 % | 86 %, 3.3, 43 % | 68 %, 4.0, 29 % | 53 %, 4.2, 19 % | 61 %, 4.3, 22 % |
| 3 turns, 1+3 all, cover 50 | 100 %, 1.7, 92 % | 100 %, 1.9, 87 % | 96 %, 4.5, 59 % | 99 %, 3.5, 62 % | 94 %, 3.4, 52 % | 76 %, 4.2, 38 % | 72 %, 4.7, 29 % | 73 %, 4.7, 31 % |
| 3 turns, 1+3 all, cover 100 | 100 %, 1.7, 92 % | 100 %, 1.9, 91 % | 98 %, 4.5, 71 % | 100 %, 3.5, 73 % | 97 %, 3.5, 63 % | 86 %, 4.5, 50 % | 81 %, 4.9, 44 % | 83 %, 4.9, 42 % |
| 2 turns, 1+2 all, ready at start | 100 %, 1.7, 92 % | 100 %, 1.4, 89 % | 98 %, 2.6, 78 % | 100 %, 2.0, 76 % | 97 %, 2.2, 64 % | 87 %, 2.9, 50 % | 83 %, 3.2, 46 % | 84 %, 3.1, 52 % |
| 1 turn, 1+1 all | 100 %, 1.7, 92 % | 100 %, 1.4, 89 % | 98 %, 3.0, 73 % | 100 %, 2.6, 73 % | 97 %, 2.7, 59 % | 86 %, 3.3, 44 % | 77 %, 3.8, 38 % | 81 %, 3.6, 42 % |

### The first foe rushes the caster (its next blow is a heavy one)

"Guard" holds the spell behind a guard on a heavy blow, "finish" lands it on the last turn all the same, "ignore" never guards, and a heavy blow then loses the spell on a turn before the last.

| Way of playing | 1 standard | 3 minions | 1 elite | 2 standard | 3 standard | elite+2 standard | 2 elites | elite 1 tier up |
|---|---|---|---|---|---|---|---|---|
| no slow spell | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 98 %, 3.0, 73 % | 100 %, 3.0, 71 % | 95 %, 3.3, 53 % | 82 %, 3.7, 40 % | 72 %, 4.2, 35 % | 81 %, 3.6, 42 % |
| 2 turns, 1+2 all, cover 50, rush, guard | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 98 %, 4.0, 63 % | 100 %, 3.2, 65 % | 94 %, 3.2, 54 % | 80 %, 3.9, 40 % | 74 %, 4.1, 33 % | 77 %, 4.2, 33 % |
| 2 turns, 1+2 all, cover 50, rush, finish | 100 %, 1.7, 92 % | 100 %, 1.9, 77 % | 88 %, 2.8, 63 % | 96 %, 2.5, 61 % | 91 %, 2.6, 44 % | 70 %, 2.9, 32 % | 57 %, 3.2, 26 % | 70 %, 3.2, 39 % |
| 2 turns, 1+2 all, cover 50, rush, ignore | 100 %, 1.7, 92 % | 100 %, 1.9, 77 % | 88 %, 2.8, 63 % | 96 %, 2.5, 61 % | 91 %, 2.6, 44 % | 70 %, 2.9, 32 % | 57 %, 3.2, 26 % | 70 %, 3.2, 39 % |
| 2 turns, 1+2 all, cover 100, rush, guard | 100 %, 1.7, 92 % | 100 %, 1.8, 90 % | 98 %, 4.0, 69 % | 100 %, 3.2, 71 % | 96 %, 3.2, 62 % | 86 %, 4.0, 48 % | 79 %, 4.2, 42 % | 83 %, 4.3, 39 % |
| 2 turns, 1+2 all, cover 100, rush, finish | 100 %, 1.7, 92 % | 100 %, 1.9, 81 % | 94 %, 2.9, 69 % | 98 %, 2.5, 67 % | 93 %, 2.6, 50 % | 76 %, 3.0, 38 % | 67 %, 3.5, 33 % | 70 %, 3.2, 45 % |
| 2 turns, 1+2 all, cover 100, rush, ignore | 100 %, 1.7, 92 % | 100 %, 1.9, 81 % | 94 %, 2.9, 69 % | 98 %, 2.5, 67 % | 93 %, 2.6, 50 % | 76 %, 3.0, 38 % | 67 %, 3.5, 33 % | 70 %, 3.2, 45 % |
| 3 turns, 1+3 all, cover 50, rush, guard | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 96 %, 4.7, 53 % | 99 %, 3.4, 62 % | 94 %, 3.3, 53 % | 75 %, 4.0, 38 % | 70 %, 4.6, 30 % | 75 %, 4.6, 26 % |
| 3 turns, 1+3 all, cover 50, rush, finish | 100 %, 1.7, 92 % | 100 %, 1.8, 87 % | 83 %, 4.4, 50 % | 96 %, 3.5, 57 % | 92 %, 3.3, 50 % | 71 %, 4.0, 34 % | 58 %, 4.3, 24 % | 56 %, 4.3, 24 % |
| 3 turns, 1+3 all, cover 50, rush, ignore | 100 %, 1.7, 92 % | 100 %, 2.3, 79 % | 94 %, 4.7, 46 % | 97 %, 3.9, 50 % | 80 %, 3.7, 38 % | 64 %, 4.1, 26 % | 48 %, 4.7, 16 % | 60 %, 4.6, 21 % |
| 3 turns, 1+3 all, cover 100, rush, guard | 100 %, 1.7, 92 % | 100 %, 1.8, 90 % | 98 %, 4.8, 65 % | 100 %, 3.4, 71 % | 98 %, 3.4, 62 % | 86 %, 4.3, 49 % | 82 %, 4.9, 44 % | 90 %, 4.9, 37 % |
| 3 turns, 1+3 all, cover 100, rush, finish | 100 %, 1.7, 92 % | 100 %, 1.8, 90 % | 90 %, 4.5, 60 % | 98 %, 3.5, 66 % | 95 %, 3.4, 58 % | 82 %, 4.3, 43 % | 70 %, 4.6, 34 % | 70 %, 4.7, 31 % |
| 3 turns, 1+3 all, cover 100, rush, ignore | 100 %, 1.7, 92 % | 100 %, 2.3, 90 % | 98 %, 4.8, 68 % | 100 %, 3.9, 70 % | 98 %, 4.0, 60 % | 84 %, 4.7, 47 % | 75 %, 5.5, 38 % | 83 %, 5.2, 38 % |

- One kit and one stand-in spell, so these show the shape, not the strength of any real skill.
- A share of 400 wins can be off by about 5 points either way (estimate, 95 %).

## Counted

Common and Uncommon skills whose text says "every foe" or "every other foe", cut ones left out: 45 (`world/data/skills.yaml`).

## Not searched

Other games' charge-up systems, Pathfinder's variant rules, and how players feel about long casts. No live save was read.

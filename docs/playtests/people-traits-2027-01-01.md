# The peoples' traits, measured

2027-01-01, for D-309 "S6b as built", rules 2026.12.249. Scripted fights, so they say nothing of how the story reads. Each kit fights two elites at Level 1, where the line for too strong is set (85 in 100, D-251).

## As if they counted in fights

`uv run python scripts/balance_peoples.py --fights 100 --every 45` plays this again in about a minute: 100 fights a kit with the trait and 100 without. "Strongest" are the 12 kits that won most of 30 fights in a run of all 544 kits (mean 31.1 %); "others" are 12 spread over the rest.

| Trait, as if in fights | Kits | Wins without | Wins with | Best kit without | Best kit with | Over the line without | With |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rift-sense, +2 on every roll | strongest | 76.4 | 88.4 | 86 | 97 | 1 | 9 |
| Rift-sense | others | 27.8 | 47.2 | 64 | 80 | 0 | 0 |
| Kiln-hands, +2 on a block against Flame elites | strongest | 76.2 | 82.3 | 85 | 92 | 0 | 8 |
| Kiln-hands | others | 29.6 | 33.5 | 64 | 70 | 0 | 0 |

**So no trait counts in a fight.** Both push strong kits past the line, and Rift-sense would be worth 12 to 19 wins in 100. With the traits outside fights only, no kit's fights change. The one kit over the line without a trait (86 in 100) is there on `main` too, within what 100 fights can tell.

## Versatile

800 new Humans on the affinity rules against two elites, played by a plain habit that is not tuned to their skills: 12.2 in 100 with the starting picks alone, 16.1 with the extra one. A new character is far from the line either way. The extra skill is one that the affinity could teach anyone, and the kits judge those.

## Not measured

- Deepsight against poison in a fight. It would be the same kind of rule as Kiln-hands, so it stays outside fights with it.
- Lamp-eyes against `blinded`: that state only ever falls on foes, so there is nothing to stop.
- How often a narrator marks a check with `people_trait`.

# The rival as a companion, measured

2027-01-01, for D-309 "S4 as built", rules 2026.12.248. Scripted fights, so they say nothing of how the story reads or how often the narrator brings the rival along. Wins are out of 100 fights.

## Left alone, and given one order

`uv run python scripts/companion_sim.py --runs 8 --jobs 4` plays this again: 75 class and path loadouts at Level 5, six groups of foes, 8 seeds, so 3,600 fights a row. The order is kept for the whole fight. The band is 0 to 15 above fighting alone (D-170).

| Beside | All six fights | Against alone |
| --- | --- | --- |
| nobody | 81.8 | |
| a blade | 85.5 | +3.7 |
| a shield | 88.0 | +6.2 |
| a mender | 87.3 | +5.5 |
| Stone and Life, unasked (strikes) | 83.8 | +2.0 |
| Stone and Life, covers | 72.1 | -9.7 |
| Stone and Life, heals | 81.3 | -0.5 |
| Stone and Life, both (Trusted) | 76.3 | -5.5 |
| Wind and Growth, unasked (strikes) | 85.5 | +3.7 |
| Wind and Growth, heals | 81.3 | -0.5 |
| Wind and Growth, both (Trusted) | 84.9 | +3.2 |
| Iron and Light, unasked (strikes) | 88.0 | +6.2 |
| Iron and Light, covers | 78.0 | -3.8 |
| Iron and Light, both (Trusted) | 84.0 | +2.2 |

- **Changed by this:** Stone and Life and Iron and Light covered unasked on ChatGPT's numbers, and so left the character worse off than alone. They strike unasked now.
- **Iron and Light's strike** was a blade's (80 to hit) on a shield's 6 hits, with no risk. With a blade's risk it still led alone by 8.3, more than any older style. It has a shield's numbers now (65 to hit, 30 to draw a blow).
- **To cover or heal for a whole fight is weak,** because fights grow for a companion who then deals no harm. They are orders for a turn or two. Stone and Life gains least from orders; look at it again after play.

## The line for too strong

`uv run python scripts/companion_sim.py --line --every 5 --runs 20 --jobs 4`: 109 kits at Level 1 against two elites, 20 fights each, beside someone Trusted. The line is 85 (D-251). It was set for kits alone, and this slice changes nothing there.

| Beside | Mean | Kits over the line |
| --- | --- | --- |
| nobody | 32.5 | 1 |
| a blade | 54.7 | 5 |
| a shield | 65.1 | 10 |
| a mender | 70.3 | 17 |
| Stone and Life | 50.7 | 2 |
| Wind and Growth | 54.7 | 5 |
| Iron and Light | 62.0 | 2 |
| Stone and Life, both | 19.1 | 1 |
| Wind and Growth, both | 49.7 | 3 |
| Iron and Light, both | 44.1 | 1 |

With 20 fights a kit, one kit more or less is luck. The older styles already take some kits past the line; the rival takes no more past it than the older style they are nearest to.

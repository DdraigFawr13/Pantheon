# Weapon magic, worked gear and the double cast, measured

2027-01-01, for D-309 "S3 as built", rules 2026.12.246. The kits of `scripts/balance_kits.py` fight elites of Tier 1, with rank 1 skills and no companion. Wins are out of 100 fights.

## Worked gear

`uv run python scripts/balance_gear.py` plays this again. 28 kits (every 20th), 40 fights each, 60 at Levels 4, 5 and 20. A dagger, a chain shirt and a silver ring: plain, and then with every star that the Level has opened and a rune of the kit's own stat on all three. The lead has a standard error of about 2 points. The last column counts kits that win over 85.

| Level | Elites | Work | Plain | Worked | Lead | Over 85, plain and worked |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | none is open | | | 0 | |
| 2 | 2 | 1 star | 39.5 | 41.6 | +2 | 1 and 2 |
| 4 | 3 | 2 stars | 26.7 | 33.6 | +7 | 1 and 1 |
| 5 | 3 | 2 stars, rune | 37.4 | 49.0 | +12 | 1 and 2 |
| 6 | 4 | 3 stars, rune | 11.0 | 16.3 | +5 | 0 and 1 |
| 8 | 4 | 4 stars, rune | 16.0 | 22.3 | +6 | 1 and 1 |
| 10 | 4 | 5 stars, rune | 20.7 | 31.0 | +10 | 1 and 2 |
| 12 | 2 | 5 stars, rune | 32.2 | 43.9 | +12 | 2 and 2 |
| 20 | 3 | 5 stars, rune | 32.5 | 48.5 | +16 | 1 and 2 |
| 22 | 2 | 5 stars, rune | 31.8 | 43.4 | +12 | 2 and 2 |

- **Before the cut** (ChatGPT's numbers, all five stars and the rune): +22 at Level 1 and +24 at Level 12.
- **What is strong:** the stat rune, about 10 points. A mana or stamina rune with all five stars adds 3 to 4, a weapon's stars about 1. Armour's stars were the strong ones, so they now add 1 block point in all.
- **Runes first opened at Level 3.** They led by 14 points there and by 16 at Level 4, so they moved to Level 5.
- **Level 1:** the strongest kits win 81 to 86 there in plain starting gear (100 fights each), the same as before this work. So no work is open at Level 1.
- **Kit fights:** `test_worked_gear_leads_plain_gear_by_little` holds the lead at Levels 4, 6 and 12 under 20 points, 15 and 5 for luck. With armour stars of 1 to 5 and a rune of +2 it fails at 34.

## The double cast

`uv run python scripts/balance_double_cast.py` plays this again. 18 kits with two skills or more, 40 fights each, cast as early as it can be.

| Level | Elites | Without | An attack second | Another skill second |
| --- | --- | --- | --- | --- |
| 1 | 2 | 27.1 | 41.2 | 35.7 |
| 6 | 3 | 42.2 | 55.8 | 50.7 |
| 9 | 4 | 21.9 | 37.2 | 30.8 |

It adds 14 to 15 points with an attack second and 8 to 9 with another skill. D-261 deals no pair that adds more than 10. The strongest kits at Level 1 go from 53 to 86 without it to 61 to 91 with it (8 kits, 100 fights each), and four of them then win over 85. The owner saw the 14 and the 91 on a card on 2027-01-01 and kept it as it is.

## Not measured

A piece raised a tier; foes of Tier 2 and up; a made weapon with an edge, held through a whole fight by every kit that has both skills.

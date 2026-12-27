# New Talents and stacks in simulated fights (MF18.S3a)

2026-12-27, for D-257. Everything here was measured with a throwaway bench that lets a character hold several Talents and pay D-256's prices (double, nothing back in a turn that spends, 10 % otherwise). The engine on `main` still holds one. Characters have rank 1 skills and no gear, so real ones are stronger. "Up" is a foe one tier above.

## Stacks

Eight kits, 208 fights a cell, share of fights won in %. Take the Hit is already turned down. "Stronger of two" is a player who picks the stronger of two Talents each time.

| Level 9 | standard and minion up | 3 minions up | **elite up** | **2 standard up** | elite up, 2 minions | 3 standard up |
|---|---|---|---|---|---|---|
| No Talent | 75 | 68 | 50 | 52 | 37 | 17 |
| One at random | 79 | 69 | 49 | 54 | 41 | 20 |
| Four at random | 88 | 75 | 59 | 61 | 46 | 25 |
| Four, stronger of two | 92 | 83 | 68 | 71 | 54 | 32 |
| Best four found | 96 | 87 | 91 | 86 | 77 | 36 |

| Level 6 | elite, 2 minions | **standard up, 2 minions** | **2 minions up** | standard and minion up | 3 minions up | elite up |
|---|---|---|---|---|---|---|
| No Talent | 94 | 71 | 86 | 59 | 53 | 32 |
| One at random | 94 | 69 | 86 | 62 | 56 | 31 |
| Three at random | 98 | 76 | 91 | 66 | 60 | 39 |
| Three, stronger of two | 98 | 77 | 94 | 76 | 67 | 48 |
| Best three found | 98 | 88 | 98 | 85 | 76 | 64 |

Bold: the game's own hard fights for that level (`turns_up` in `world/data/combat.yaml`). The two on the right are harder than it makes there today. The best stacks came from adding the strongest Talent one at a time and from all pairs of 18, not from every set of four, so a better one may exist. Best four: Take the Hit, Spell in Hand, Stubborn Heart, Cornered Wolf; best three: the first three.

## Take the Hit

Level 9 in the two hard fights, 200 fights a row:

| | As a triumph (today) | As a success (proposed) |
|---|---|---|
| Alone (no Talent: 53) | 73.5 | 62.5 |
| The best four | 95.0 | 88.8 |

At Level 1 against two elites (312 fights; no Talent 38.5): 54.5 and 43.6.

## A second use as growth

Same fights, Take the Hit still a triumph, wins alone with one use and with two: Take the Hit 73.5 and 86.2, Cornered Wolf 63.2 and 73.8, Stubborn Heart 59.8 and 69.5, Spell in Hand 63.0 and 63.0. So growth does not hand out second uses of the first three.

## New Talents alone

Points added in Level 9's hard fights, 8 to 12 kits, about 2 to 3 points of noise:

| Added | Talents |
|---|---|
| About 10 | All My Mana |
| 3 to 6 | Pay Double, Learn the Blow, Keep Guarding, Skip the Wait, Set Up First |
| Not run alone at its final number | Parting Sting (9.9 at half a hit, now 35 %) |
| About 1 or none | Magic Weapon, One for All, Mana from Pain, Reclaim Power, Mix Your Magic |

The last group pays off over a day, not in one fight: after four fights without a rest a character had 41 % of their mana left, 76 % with Mana from Pain, 58 % with Magic Weapon and 47 % with Reclaim Power.

**Why price Talents do little in one fight:** at the new prices a fight still ends with about half the mana. Talents that turn spare mana into something do more.

## Limits of the bench

It plays by a fixed policy, not like a person. Not simulated: Follow the Trick, Talk While You Fight, Quick Drink, Borrowed Talent, the Talents for outside fights, and every way to grow except a second use.

**A slip it found:** a Summoning skill that rushes a foe stops with an error when Loose Magic has just beaten that foe (`engine/own/summoning.py`, `after_cast`). Seen in the bench with two Talents held; the line is the game's own, so S2 or S3b should repair it with a test.

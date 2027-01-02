# The first evolutions, measured (MF23.S6, D-327)

Hard fights by the game's own engine with the built rules, 2027-01-02. One character: Mana Blade, Conjure Weapon, Falling Anvil and Scatter Spikes, half of the fights with Intellect and half with Agility. Four kinds of fight, in equal parts: two elites; one elite a Tier up; a standard foe a Tier up with two minions; an elite and a standard foe. "Grown" means two ways each: Drink the Block and Drain Strength, Same Again and Let It Fly. An evolution may add up to 10 points alone (D-327), and no hand may pass 85 % (D-251). The tool is `pantheon-plan/tools/evolutions/evo_real.py` in the project's files.

## Fights won in 100, with the numbers as built

| Evolution | Level 15, grown | Level 15, no growth | Level 11, grown |
| --- | --- | --- | --- |
| none | 36.4 | 29.5 | 11.5 |
| Stealing Blade | 42.6 (+6.2) | 37.2 (+7.7) | 16.0 (+4.5) |
| Bloodless Blade, then attacks | 43.1 (+6.7) | 36.8 (+7.3) | 16.2 (+4.7) |
| Bloodless Blade, then talks that foe down | 42.9 (+6.5) | 38.0 (+8.5) | 21.8 (+10.3) |
| Copy Weapon | 41.8 (+5.4) | 35.8 (+6.3) | 16.5 (+5.0) |
| Weapon-Eater | 42.5 (+6.1) | 35.2 (+5.7) | 12.8 (+1.3) |
| fights a row | 1,200 | 400 | 400 |

- Chance alone moves a row by up to about 3 points with 1,200 fights and 5 with 400 (95 %, one row by itself).
- The best share for any one kind of fight was 69.7 %, so none comes near 85 %.
- +10.3 is over the line by less than chance moves it. Only the 400 fights at Level 11 show it.
- **A part of it is how the hand is played.** With Stealing Blade and Copy Weapon the bench also attacks a lone foe's heavy attack instead of guarding. Played so without the evolution, 360 fights gave +1.1 and +2.5. So those two are worth about 3 to 5 points by themselves (estimate).

## What changed on the way

| | Design | Built |
| --- | --- | --- |
| Stealing Blade | 50 % more, 50 % less, block 50 % | 100 % more, 60 % less, block 70 % |
| Bloodless Blade | 16 mana, stopped this turn and the next, +2 to talk | 40 mana, stopped this turn and the three after it, +2 to talk |
| Copy Weapon | 50 % more, 50 % less | 75 % more, 60 % less |
| Weapon-Eater | 10 mana, about a third of the weapon | 16 mana, about half of it |

- **A foe that is hit cleanly doesn't attack that turn.** So "its attack does half damage" on a hit did nothing, and the design's bench didn't show it. Both blades now work on a hit at a cost; the copy and the swallowed spear work hit or miss.
- **Bloodless Blade lost 12.5 points** (400 fights) with the design's two turns, as the turn it costs was worth more than what it gave. A part of that was the bench, which still guarded against a foe that couldn't attack.

## Not measured

What the blade does after it swallowed a thin sword, a staff or a copy; Stealing Blade's outside use and every other one; any of them in a told scene; and whether they are fun.

# Growth: feeling stronger

Status: Proposed (D-222). Waits on form round `questions-growth-1` (2026-12-24). Nothing here is built. After the answers, `write-spec` turns this into the build spec.

The ask (owner, 2026-12-24): "One thing that alarms me is not feeling stronger throughout that time. Maybe we need to be giving more per level or maybe there isn't really much gear improvement to help feel stronger. Maybe it's also we need to move to monster hp instead of hits so we can scale spells and damage with levels and stats better".

## Why ten levels feel like nothing

1. **Foe attacks grow with the character.** `combat.yaml` sets them as a percent of the character's own max HP (strike 15, heavy 30), so max HP from Vigor and levels gives nothing in a fight.
2. **Damage never grows.** A success lands 1 hit and a triumph 2, at every level and stat. A foe has 1, 2 or 3 hits at every tier.
3. **Odds barely move.** Five stat points are 1 more chance in 100 (`stat_edge`).
4. **Gear works, but is not found.** Weapons add 5 to 14 to the chance, armour takes 2 to 8 points off each blow. Every item is Tier 1. A standard foe drops a dagger at 8 % a roll, an elite a sword at 8 % and a chain shirt at 4 %; no other foe, cache or rift table holds a weapon or armour, and a foe settled by talk leaves no body.

In the blind playtest's save (254 turns, Level 1 to 11) Presence went from 33 to 57 and max HP from 58 to 162. The tester wore the starting dagger throughout, wore no armour, and nearly every blow landed was 1 hit.

## Measured

400 simulated fights a row (standard error up to 2.5 points); one Song attack skill, guard on heavy blows, a dagger, the tester's own stats. Script: `/mnt/project-files/pantheon-plan/tools/growth/grow.py` (throwaway). Wins in %:

| Fight | Level | Today | Only your HP counts | HP and damage on both sides |
|---|---|---|---|---|
| Standard + 2 minions, Tier 1 | 1 | 55.8 | 54.2 | 54.2 |
| | 5 | 61.2 | 81.5 | 81.5 |
| | 10 | 65.5 | 94.8 | 97.8 |
| The same, Tier 2 | 11 | 60.8 | 59.0 | 59.0 |
| | 20 | 67.8 | 86.0 | 86.0 |
| Elite, Tier 1 | 1 | 76.5 | 63.2 | 63.2 |
| | 10 | 85.2 | 99.5 | 99.8 |

- Gear today, Level 10, standard + 2 minions: dagger 65.5, sword 69.8, sword and chain shirt 88.2.
- Turns to beat one standard foe, Level 1 to 10: today 2.7 to 2.5; with damage 2.7 to 1.7.
- Most of the extra wins come from the player's HP counting. Monster HP shortens fights, shows growth and lets stats, spells and weapons scale.
- **Known problem:** an elite at Level 1 gets harder (76.5 to 63.2) and needs tuning. Foe HP against damage moves in steps (one blow fewer at a threshold), which the build spec must smooth.

## Proposed

- Damage of one old hit = the stat attacked with + the weapon's bonus + 2 per level. A triumph doubles it; an effect of N hits does N times as much.
- Foe HP is 38 (Tier 1) or 84 (Tier 2) for each old hit. Foe attacks are the same percents of a fixed 66 HP (Tier 1) or 172 (Tier 2).
- Tier 1 foes stay as they are while the character grows; Tier 2 foes and elites take their place.
- A real gear upgrade about every three levels, also for players who talk; Tier 2 gear.
- All numbers are first guesses. The other defaults are on the form's veto list.

Example: a Level 1 character does 33 + 5 + 2 = 40 to a standard foe's 76 HP; at Level 10 it does 55 + 5 + 20 = 80. The foe's strike costs 10 HP of about 60, then 10 of about 150.

## What monster HP touches

- 625 of 1,196 skill cards mention hits, 380 of 1,204 skills' effect lines, and 1,023 lines of `world/data`.
- 112 test files; `effects.py`, `combat.py` and `companion.py` most in the engine; settling by talk (`settle.py`) removes hits.
- Rules that count single hits: `legend_fights.py`, `own/adapted_s9.py`, `rare_field.py`, `companion.py`.
- Every balance script and report runs again (nine `scripts/balance*.py`).
- The fight page's pips and "hits left", and the play skill's wording.
- Saves: characters keep everything; old events hold `hits`, so replay stays versioned and a fight in progress is converted (GAME-05).

## Likely slices, if the recommendations stand

1. The player's HP counts, and the level-up card shows it.
2. The gear ladder, with its list approved by the owner first (Tier 2 gear is new content).
3. Monster HP in the engine, cards and fight page.
4. Rebalance every skill and the elites.

## Not decided here

Round `review-playtest-tier2-1` asks what else a level gives (`level-gift`) and how deeds pay experience (`deed-xp`). Both stand with any answer here.

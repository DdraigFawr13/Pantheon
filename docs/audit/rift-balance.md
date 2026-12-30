# Rift combat • matched follow-up

**Keep the encounter unchanged pending a comparison with campaign characters.** Specialization helped, especially in Frost and Iron. Several other builds struggled. Difficulty peaked at level 9. A blanket reduction could leave the strongest builds with too little to do.

The design aim is roughly 80% wins with half the starting HP gone. Each row below uses the same 1,800 combinations of build family, level and combat seed. HP loss includes defeats. An exchange is a round of combat. No fight ended in one exchange or reached the 40-exchange cutoff.

| Loadout | Won | Win rate | Mean HP lost | Median exchanges | Under three |
|---|---:|---:|---:|---:|---:|
| Starting skills | 320 | 17.8% | 93.3% | 6 | 0 |
| Same skills, allocated points and gear | 765 | 42.5% | 80.3% | 7 | 9 |
| Specialist skills, allocated points and gear | 1194 | 66.3% | 64.2% | 6 | 30 |

## Where the gap opens

| Level | Starting | Geared | Specialist | Specialist HP lost |
|---|---:|---:|---:|---:|
| 6 | 27.0% | 49.3% | 74.7% | 55.7% |
| 7 | 25.0% | 43.0% | 69.3% | 57.7% |
| 8 | 22.0% | 39.0% | 67.0% | 64.9% |
| 9 | 11.3% | 38.0% | 56.0% | 72.4% |
| 10 | 12.3% | 42.0% | 60.0% | 70.1% |
| 11 | 9.0% | 43.7% | 71.0% | 64.4% |

## Win rates by build

| Family | Starting | Geared | Specialist | Specialist win rate |
|---|---:|---:|---|---:|
| Frost | 17.3% | 43.0% | Icebreaker | 81.0% |
| Iron | 17.0% | 41.0% | Arms-breaker | 78.3% |
| Life | 8.0% | 26.0% | Field Healer | 50.3% |
| Death | 23.3% | 51.0% | Reaper | 58.7% |
| Arcane | 13.0% | 38.0% | Spells in a row | 61.3% |
| Conjuring | 28.0% | 56.0% | Things That Stand | 68.3% |

## What the sample can tell us

These are synthetic loadouts. Each specialist changes the skills and the move policy together. The sample does not measure a twin-affinity character. In particular, the Arcane and Conjuring percentages cannot be combined to predict Ddraig’s odds. The earlier D-264 study used characters from campaign saves and a different decision policy. The original saves were unavailable here.

The fixed creation seed directs some automatic gains to a different stat. The check below found only a small overall effect. Next compare skill growth and gear at levels 9 and 10. For a player-facing improvement, let a trainer demonstrate a useful combination when a character first has both skills. Give the player a chance to try it before the next major encounter.

## Method

Rules 2026.12.244. Use the six “today” kits in the table and their named specialist counterparts from balance_kits.build, creation seed 1, at levels 6–11. For the two equipped groups allocate all unused points to the kit stat with allocate_point, then equip balance_growth.found_by. Skills remain rank one. Reset to full resources with balance_danger.rested for combat seeds 1–50 per kit and level. Use the D-264 fixture strength at the character’s steps and tier, with its creature type, outside the narrative loop. Try the kit policy followed by balance_sim's id-order fallback. End at defeat, fight closure or 40 exchanges. Count wins using balance_sim.WON.

## Sensitivity to the main stat

For each specialist I swapped the highest stat with the kit’s main stat before assigning free points. Total points stayed fixed. This is a diagnostic change to synthetic characters. It does not assume a player can redistribute points in game. The three builds already using their highest stat reproduce the earlier results exactly.

| Build | Original wins | Aligned wins | Mean HP lost after swap |
|---|---:|---:|---:|
| Icebreaker | 81.0% | 81.0% | 53.4% |
| Arms-breaker | 78.3% | 86.3% | 49.0% |
| Field Healer | 50.3% | 49.3% | 66.3% |
| Reaper | 58.7% | 58.7% | 72.6% |
| Spells in a row | 61.3% | 61.3% | 67.8% |
| Things That Stand | 68.3% | 68.3% | 68.0% |
| All | 66.3% | 67.5% | 62.8% |

The additional 1,800 trials changed overall wins by 1.2 percentage points. Iron benefited most. Field Healer still lost roughly half its fights. Test how the healer spends turns under pressure before adjusting damage across every build.

## Ending checks

243 automated checks passed across the two stories and their supporting rules. In two separate scripted final encounters I forced the downed state and let the engine resolve Last Breath. Each loss replayed to the same state and appeared once in the journal. After explicitly recording the objective as failed, both branches reached their expected endings. This verifies the mechanics. A fresh narrator still needs to show that it recognizes the failed objective and resolves it unprompted.

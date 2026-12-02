# Role grading 2026-12-02-fixed

Level 5 characters, 200 runs per measure (seeds 1 to 200), policy `path-first`, rules version `2026.12.13`. Every number comes from the engine's own tools (D-110). Percentiles (p) rank a loadout among the 75 graded; top third is p67 or more. The proposed roles are Claude's proposal from each blurb and style text (`docs/playtests/role-proposals.yaml`), for the owner to approve. The report only flags; no number changes by itself.

**Measures.** Offense: foe hits removed per exchange over 6 exchanges against two elite foes that cannot kill the character (HP reset each exchange). Defense: exchanges survived defending against one standard foe two tiers up, cap 30. Control: foe blows stopped or cut per exchange across the standard fights (held, strays, half-blow, slowed, weakened, slipped). Sustain: HP healed per exchange in the Defense fight plus HP left after 12 exchanges divided by 12. Utility: out-of-fight purposes the skills can serve plus story signatures; no simulation.

## Paths

| Class | Path | Offense | Defense | Control | Sustain | Utility | Proposed | Measured best | Primary p | Balanced | Win % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sellsword | duelist | 1.20 (p84) | 6.64 (p49) | 0.00 (p31) | 0.06 (p54) | 1.00 (p11) | offense / defense | offense | 84 | pass | 92 |
| sellsword | bladestorm | 1.20 (p84) | 6.22 (p37) | 0.00 (p31) | 0.04 (p39) | 1.00 (p11) | offense / control | offense | 84 | pass | 89 |
| sellsword | bodyguard | 0.85 (p30) | 6.64 (p49) | 0.00 (p31) | 0.06 (p54) | 3.00 (p83) | defense / sustain | utility | 49 | FAIL | 86 |
| reaver | bloodrager | 1.60 (p97) | 5.89 (p29) | 0.00 (p31) | 0.02 (p28) | 1.00 (p11) | offense / sustain | offense | 97 | pass | 91 |
| reaver | headtaker | 1.15 (p61) | 5.89 (p29) | 0.00 (p31) | 0.02 (p28) | 1.00 (p11) | offense / control | offense | 61 | FAIL | 90 |
| reaver | ironhide | 0.80 (p23) | 6.20 (p34) | 0.00 (p31) | 0.03 (p33) | 1.00 (p11) | defense / sustain | defense | 34 | FAIL | 91 |
| warden | stoneshield | 0.63 (p3) | 26.04 (p87) | 0.00 (p31) | 9.33 (p97) | 1.00 (p11) | defense / sustain | sustain | 87 | pass | 89 |
| warden | guardian | 1.15 (p61) | 13.25 (p74) | 0.00 (p31) | 1.44 (p65) | 1.00 (p11) | defense / sustain | defense | 74 | pass | 99 |
| warden | bastion | 1.15 (p61) | 22.27 (p81) | 0.38 (p77) | 5.66 (p78) | 2.00 (p47) | control / defense | defense | 77 | pass | 99 |
| oathknight | shield_of_the_faith | 0.71 (p7) | 22.34 (p83) | 0.27 (p73) | 7.88 (p82) | 2.00 (p47) | defense / sustain | defense | 83 | pass | 92 |
| oathknight | avenger | 1.15 (p61) | 6.22 (p37) | 0.00 (p31) | 0.04 (p39) | 2.00 (p47) | offense / control | offense | 61 | FAIL | 89 |
| oathknight | pilgrim | 0.71 (p7) | 6.22 (p37) | 0.28 (p74) | 0.04 (p39) | 4.00 (p96) | sustain / defense | utility | 39 | FAIL | 79 |
| marshal | vanguard | 1.18 (p75) | 9.23 (p66) | 0.00 (p31) | 0.59 (p63) | 2.00 (p47) | offense / defense | offense | 75 | pass | 96 |
| marshal | tactician | 0.82 (p27) | 6.32 (p45) | 0.00 (p31) | 0.04 (p42) | 4.00 (p96) | control / utility | utility | 31 | FAIL | 80 |
| marshal | quartermaster | 0.82 (p27) | 17.82 (p79) | 0.00 (p31) | 3.16 (p73) | 2.00 (p47) | sustain / defense | defense | 73 | pass | 98 |
| fistsworn | open_hand | 1.18 (p75) | 6.75 (p57) | 0.00 (p31) | 0.06 (p49) | 1.00 (p11) | defense / control | offense | 57 | FAIL | 91 |
| fistsworn | storm_fist | 1.18 (p75) | 6.29 (p41) | 0.00 (p31) | 0.04 (p35) | 2.00 (p47) | offense / control | offense | 75 | pass | 89 |
| fistsworn | still_mountain | 1.18 (p75) | 26.48 (p89) | 0.00 (p31) | 8.17 (p90) | 1.00 (p11) | defense / control | sustain | 89 | pass | 98 |
| spellblade | flamedancer | 1.57 (p93) | 4.93 (p5) | 0.00 (p31) | 0.01 (p20) | 2.00 (p47) | offense / control | offense | 93 | pass | 95 |
| spellblade | runeblade | 1.15 (p61) | 4.93 (p5) | 0.00 (p31) | 0.01 (p20) | 2.00 (p47) | offense / utility | offense | 61 | FAIL | 91 |
| spellblade | arcane_knight | 1.15 (p61) | 12.76 (p71) | 0.00 (p31) | 1.46 (p66) | 1.00 (p11) | defense / offense | defense | 71 | pass | 96 |
| cutpurse | knife | 1.18 (p75) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | offense / utility | offense | 75 | pass | 92 |
| cutpurse | grifter | 0.82 (p27) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 4.00 (p96) | utility / control | utility | 96 | pass | 86 |
| cutpurse | roofrunner | 1.18 (p75) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | utility / defense | offense | 47 | FAIL | 92 |
| wayfinder | sharpshooter | 1.18 (p75) | 5.00 (p18) | 0.00 (p31) | 0.01 (p20) | 3.00 (p83) | offense / utility | utility | 75 | pass | 92 |
| wayfinder | windrunner | 0.72 (p12) | 5.00 (p18) | 0.25 (p71) | 0.01 (p20) | 2.00 (p47) | defense / offense | control | 18 | FAIL | 81 |
| wayfinder | scout | 0.72 (p12) | 5.00 (p18) | 0.25 (p71) | 0.01 (p20) | 4.00 (p96) | utility / offense | utility | 96 | pass | 81 |
| inquisitor | witchhunter | 1.33 (p87) | 4.93 (p5) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | offense / control | offense | 87 | pass | 96 |
| inquisitor | investigator | 1.33 (p87) | 4.93 (p5) | 0.00 (p31) | 0.01 (p7) | 3.00 (p83) | utility / offense | offense | 83 | pass | 96 |
| inquisitor | zealot | 1.20 (p81) | 7.94 (p62) | 0.44 (p87) | 0.20 (p58) | 1.00 (p11) | offense / control | control | 81 | pass | 96 |
| riftwalker | phase_blade | 1.18 (p75) | 30.00 (p95) | 0.54 (p90) | 8.17 (p90) | 2.00 (p47) | offense / defense | defense | 75 | pass | 100 |
| riftwalker | riftcaller | 1.05 (p39) | 5.00 (p18) | 0.25 (p69) | 0.01 (p7) | 2.00 (p47) | control / offense | control | 69 | pass | 81 |
| riftwalker | pathmaker | 0.82 (p27) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | utility / defense | utility | 47 | FAIL | 86 |
| arcanist | wardwright | 0.63 (p3) | 14.39 (p75) | 0.13 (p65) | 1.76 (p67) | 2.00 (p47) | defense / control | defense | 75 | pass | 85 |
| arcanist | illusionist | 0.63 (p3) | 30.00 (p95) | 0.55 (p93) | 8.17 (p90) | 2.00 (p47) | control / utility | defense | 93 | pass | 97 |
| arcanist | foldwright | 1.11 (p52) | 8.45 (p63) | 0.09 (p62) | 0.26 (p59) | 2.00 (p47) | control / offense | defense | 62 | FAIL | 87 |
| elementalist | pyre | 1.51 (p91) | 4.93 (p5) | 0.00 (p31) | 0.01 (p20) | 1.00 (p11) | offense / control | offense | 91 | pass | 96 |
| elementalist | tidecaller | 1.20 (p82) | 16.37 (p78) | 0.52 (p89) | 2.78 (p70) | 3.00 (p83) | control / sustain | control | 89 | pass | 98 |
| elementalist | earthshaper | 1.03 (p34) | 30.00 (p95) | 0.65 (p99) | 9.33 (p97) | 2.00 (p47) | control / defense | control | 99 | pass | 100 |
| wildblood | stormborn | 1.05 (p39) | 5.00 (p18) | 0.23 (p66) | 0.01 (p20) | 2.00 (p47) | offense / control | control | 39 | FAIL | 82 |
| wildblood | chaos_heart | 1.60 (p95) | 5.00 (p18) | 0.00 (p31) | 0.01 (p20) | 2.00 (p47) | offense / utility | offense | 95 | pass | 93 |
| wildblood | tamed_blood | 1.60 (p95) | 6.75 (p57) | 0.00 (p31) | 0.06 (p57) | 1.00 (p11) | offense / defense | offense | 95 | pass | 94 |
| cantor | warsinger | 1.07 (p43) | 6.75 (p57) | 0.00 (p31) | 0.06 (p49) | 1.00 (p11) | sustain / offense | defense | 49 | FAIL | 88 |
| cantor | dirgekeeper | 0.72 (p12) | 6.29 (p41) | 0.00 (p31) | 0.04 (p35) | 3.00 (p83) | control / sustain | utility | 31 | FAIL | 84 |
| cantor | silvertongue | 0.72 (p12) | 6.29 (p41) | 0.00 (p31) | 0.04 (p35) | 4.00 (p96) | utility / control | utility | 96 | pass | 84 |
| seer | oracle | 0.76 (p17) | 30.00 (p95) | 0.43 (p81) | 8.17 (p90) | 3.00 (p83) | utility / control | defense | 83 | pass | 95 |
| seer | dreamwalker | 1.07 (p43) | 30.00 (p95) | 0.61 (p97) | 8.17 (p90) | 2.00 (p47) | utility / control | control | 47 | FAIL | 96 |
| seer | truthseer | 0.76 (p17) | 30.00 (p95) | 0.43 (p81) | 8.17 (p90) | 3.00 (p83) | utility / control | defense | 83 | pass | 95 |
| votary | healer | 0.63 (p3) | 10.75 (p70) | 0.00 (p31) | 9.35 (p99) | 1.00 (p11) | sustain / defense | sustain | 99 | pass | 60 |
| votary | warpriest | 1.15 (p61) | 12.78 (p73) | 0.00 (p31) | 7.92 (p83) | 3.00 (p83) | offense / defense | sustain | 61 | FAIL | 95 |
| votary | exorcist | 1.03 (p34) | 7.50 (p61) | 0.00 (p31) | 5.56 (p77) | 2.00 (p47) | offense / control | sustain | 34 | FAIL | 66 |
| hexer | malefic | 1.11 (p52) | 5.00 (p18) | 0.61 (p98) | 0.01 (p7) | 2.00 (p47) | control / offense | control | 98 | pass | 87 |
| hexer | pactkeeper | 0.76 (p20) | 6.75 (p57) | 0.54 (p91) | 0.06 (p49) | 3.00 (p83) | offense / utility | control | 20 | FAIL | 81 |
| hexer | threadbinder | 0.76 (p20) | 6.75 (p57) | 0.35 (p75) | 0.06 (p49) | 3.00 (p83) | control / defense | utility | 75 | pass | 100 |
| gravewalker | ancestor_speaker | 0.74 (p15) | 29.98 (p90) | 0.61 (p95) | 8.17 (p90) | 3.00 (p83) | defense / sustain | control | 90 | pass | 95 |
| gravewalker | bonecaller | 1.03 (p34) | 6.19 (p32) | 0.43 (p79) | 0.03 (p31) | 2.00 (p47) | offense / control | control | 34 | FAIL | 74 |
| gravewalker | reaper | 1.15 (p61) | 6.19 (p32) | 0.44 (p86) | 0.03 (p31) | 2.00 (p47) | offense / sustain | control | 61 | FAIL | 90 |
| wildkin | packmaster | 1.65 (p99) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | offense / control | offense | 99 | pass | 96 |
| wildkin | beastheart | 1.18 (p69) | 24.70 (p85) | 0.43 (p85) | 8.17 (p90) | 4.00 (p96) | defense / offense | utility | 85 | pass | 98 |
| wildkin | wildheart | 1.65 (p99) | 5.00 (p18) | 0.00 (p31) | 0.01 (p7) | 2.00 (p47) | offense / sustain | offense | 99 | pass | 96 |
| greenwarden | thornguard | 1.08 (p47) | 6.64 (p49) | 0.00 (p31) | 0.05 (p45) | 2.00 (p47) | defense / control | defense | 49 | FAIL | 99 |
| greenwarden | weathercaller | 1.08 (p47) | 30.00 (p95) | 0.43 (p83) | 8.17 (p90) | 2.00 (p47) | control / offense | defense | 83 | pass | 100 |
| greenwarden | lifebloom | 1.08 (p47) | 6.30 (p43) | 0.00 (p31) | 5.45 (p75) | 3.00 (p83) | sustain / defense | utility | 75 | pass | 83 |
| skinchanger | wolfskin | 1.03 (p34) | 4.93 (p5) | 0.00 (p31) | 0.01 (p20) | 2.00 (p47) | offense / utility | utility | 34 | FAIL | 80 |
| skinchanger | bearskin | 1.15 (p55) | 9.78 (p69) | 0.00 (p31) | 0.51 (p62) | 3.00 (p83) | defense / offense | utility | 69 | pass | 96 |
| skinchanger | ravenskin | 1.03 (p34) | 4.93 (p5) | 0.24 (p67) | 0.01 (p20) | 2.00 (p47) | utility / offense | control | 47 | FAIL | 80 |
| hearthwright | brewer | 1.40 (p90) | 5.13 (p27) | 0.00 (p31) | 1.99 (p69) | 2.00 (p47) | utility / offense | offense | 47 | FAIL | 93 |
| hearthwright | smith | 1.08 (p47) | 6.64 (p49) | 0.00 (p31) | 0.05 (p45) | 2.00 (p47) | utility / defense | defense | 47 | FAIL | 94 |
| hearthwright | hearthkeeper | 1.08 (p47) | 14.89 (p77) | 0.00 (p31) | 7.69 (p81) | 2.00 (p47) | sustain / utility | sustain | 81 | pass | 97 |
| runesmith | battlesmith | 1.16 (p67) | 6.64 (p49) | 0.00 (p31) | 0.06 (p54) | 1.00 (p11) | offense / defense | offense | 67 | pass | 96 |
| runesmith | runecarver | 1.06 (p41) | 25.63 (p86) | 0.39 (p78) | 6.39 (p79) | 2.00 (p47) | utility / offense | defense | 47 | FAIL | 98 |
| runesmith | armourer | 0.80 (p23) | 9.64 (p67) | 0.00 (p31) | 2.85 (p71) | 3.00 (p83) | defense / utility | utility | 67 | pass | 84 |
| gearwright | trapper | 0.71 (p7) | 9.10 (p65) | 0.11 (p63) | 0.49 (p61) | 2.00 (p47) | control / offense | defense | 63 | FAIL | 85 |
| gearwright | artificer | 1.39 (p89) | 6.64 (p49) | 0.00 (p31) | 0.05 (p45) | 2.00 (p47) | utility / defense | offense | 47 | FAIL | 96 |
| gearwright | sparkwright | 1.12 (p54) | 22.30 (p82) | 0.55 (p94) | 4.03 (p74) | 2.00 (p47) | offense / control | control | 54 | FAIL | 97 |

## Classes

Class score is the mean of its paths' scores; its primary percentile is the mean of its paths' percentiles in the class's proposed primary role.

| Class | Offense | Defense | Control | Sustain | Utility | Proposed | Measured best | Primary p | Balanced | Win % | Floor | Worst scenario |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sellsword | 1.08 | 6.50 | 0.00 | 0.05 | 1.67 | offense / defense | offense | 66 | FAIL | 89 | pass | elite 88 % |
| reaver | 1.19 | 6.00 | 0.00 | 0.02 | 1.00 | offense / defense | offense | 60 | FAIL | 91 | pass | minions 84 % |
| warden | 0.98 | 20.52 | 0.13 | 5.48 | 1.33 | defense / control | defense | 81 | pass | 96 | pass | elite 95 % |
| oathknight | 0.86 | 11.59 | 0.18 | 2.65 | 2.67 | offense / sustain | utility | 25 | FAIL | 87 | pass | elite-light 80 % |
| marshal | 0.94 | 11.12 | 0.00 | 1.26 | 2.67 | control / sustain | utility | 31 | FAIL | 91 | pass | elite-iron 88 % |
| fistsworn | 1.18 | 13.17 | 0.00 | 2.75 | 1.33 | offense / defense | offense | 75 | pass | 93 | pass | elite-wind 89 % |
| spellblade | 1.29 | 7.54 | 0.00 | 0.49 | 1.67 | offense / control | offense | 72 | pass | 94 | pass | elite-flame 90 % |
| cutpurse | 1.06 | 5.00 | 0.00 | 0.01 | 2.67 | offense / utility | utility | 59 | FAIL | 90 | pass | elite 88 % |
| wayfinder | 0.88 | 5.00 | 0.16 | 0.01 | 3.00 | offense / utility | utility | 33 | FAIL | 85 | pass | elite-wind 80 % |
| inquisitor | 1.29 | 5.93 | 0.15 | 0.07 | 2.00 | offense / utility | offense | 85 | pass | 96 | pass | elite-light 94 % |
| riftwalker | 1.02 | 13.33 | 0.26 | 2.73 | 2.00 | control / utility | control | 63 | FAIL | 89 | pass | elite 88 % |
| arcanist | 0.79 | 17.61 | 0.26 | 3.40 | 2.00 | control / defense | defense | 73 | pass | 90 | pass | elite 88 % |
| elementalist | 1.25 | 17.10 | 0.39 | 4.04 | 2.00 | offense / control | defense | 69 | pass | 98 | pass | elite-stone 98 % |
| wildblood | 1.41 | 5.58 | 0.08 | 0.03 | 1.67 | offense / control | offense | 76 | pass | 90 | pass | elite-storm 87 % |
| cantor | 0.84 | 6.44 | 0.00 | 0.04 | 2.67 | control / sustain | utility | 31 | FAIL | 86 | pass | elite-song 76 % |
| seer | 0.86 | 30.00 | 0.49 | 8.17 | 2.67 | utility / control | defense | 71 | pass | 96 | pass | elite-mind 92 % |
| votary | 0.94 | 10.35 | 0.00 | 7.61 | 2.00 | sustain / defense | sustain | 86 | pass | 74 | FAIL | elite-light 68 % |
| hexer | 0.88 | 6.17 | 0.50 | 0.04 | 2.67 | control / offense | control | 88 | pass | 89 | pass | elite 88 % |
| gravewalker | 0.97 | 14.12 | 0.49 | 2.74 | 2.33 | control / utility | control | 87 | pass | 86 | pass | elite-death 79 % |
| wildkin | 1.49 | 11.56 | 0.14 | 2.73 | 2.67 | offense / defense | offense | 89 | pass | 96 | pass | elite-beast 96 % |
| greenwarden | 1.08 | 14.31 | 0.14 | 4.55 | 2.33 | sustain / control | sustain | 70 | pass | 94 | pass | elite-growth 91 % |
| skinchanger | 1.07 | 6.54 | 0.08 | 0.17 | 2.33 | offense / defense | utility | 41 | FAIL | 85 | pass | elite-beast 80 % |
| hearthwright | 1.19 | 8.89 | 0.00 | 3.24 | 2.00 | utility / sustain | offense | 47 | FAIL | 95 | pass | elite-flame 93 % |
| runesmith | 1.01 | 13.97 | 0.13 | 3.10 | 2.00 | utility / defense | defense | 47 | FAIL | 93 | pass | elite-iron 91 % |
| gearwright | 1.07 | 12.68 | 0.22 | 1.52 | 2.00 | control / utility | control | 63 | FAIL | 93 | pass | elite-storm 89 % |

## Flags

- votary: win rate 74 % is under the 75 % floor (worst: elite-light at 68 %).
- sellsword/bodyguard: proposed defense is only p49 (measured best: utility).
- reaver/headtaker: proposed offense is only p61 (measured best: offense).
- reaver/ironhide: proposed defense is only p34 (measured best: defense).
- oathknight/avenger: proposed offense is only p61 (measured best: offense).
- oathknight/pilgrim: proposed sustain is only p39 (measured best: utility).
- marshal/tactician: proposed control is only p31 (measured best: utility).
- fistsworn/open_hand: proposed defense is only p57 (measured best: offense).
- spellblade/runeblade: proposed offense is only p61 (measured best: offense).
- cutpurse/roofrunner: proposed utility is only p47 (measured best: offense).
- wayfinder/windrunner: proposed defense is only p18 (measured best: control).
- riftwalker/pathmaker: proposed utility is only p47 (measured best: utility).
- arcanist/foldwright: proposed control is only p62 (measured best: defense).
- wildblood/stormborn: proposed offense is only p39 (measured best: control).
- cantor/warsinger: proposed sustain is only p49 (measured best: defense).
- cantor/dirgekeeper: proposed control is only p31 (measured best: utility).
- seer/dreamwalker: proposed utility is only p47 (measured best: control).
- votary/warpriest: proposed offense is only p61 (measured best: sustain).
- votary/exorcist: proposed offense is only p34 (measured best: sustain).
- hexer/pactkeeper: proposed offense is only p20 (measured best: control).
- gravewalker/bonecaller: proposed offense is only p34 (measured best: control).
- gravewalker/reaper: proposed offense is only p61 (measured best: control).
- greenwarden/thornguard: proposed defense is only p49 (measured best: defense).
- skinchanger/wolfskin: proposed offense is only p34 (measured best: utility).
- skinchanger/ravenskin: proposed utility is only p47 (measured best: control).
- hearthwright/brewer: proposed utility is only p47 (measured best: offense).
- hearthwright/smith: proposed utility is only p47 (measured best: defense).
- runesmith/runecarver: proposed utility is only p47 (measured best: defense).
- gearwright/trapper: proposed control is only p63 (measured best: defense).
- gearwright/artificer: proposed utility is only p47 (measured best: offense).
- gearwright/sparkwright: proposed offense is only p54 (measured best: control).
- offense leader: wildkin.
- defense leader: seer.
- control leader: hexer.
- sustain leader: seer.
- utility leader: wayfinder.

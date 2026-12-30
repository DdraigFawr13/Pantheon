# When a skill gets a chance

The original skill lab sent a solo character against people with no affinity. In those fights Counterspell, Take Its Shape and Call Them Back had no way to work. Changing those inputs made the first two skills available frequently. The main obstacle to bringing a companion back was the cost late in a fight.

## What the engine allowed

Each row covers 100 simulated encounters. A fight counts once if the move was available at any decision. The last column includes fights where accepting the risk of overspending made it possible. An accepted move can still fail its roll.

| Skill and encounter | Prerequisite met | Normal payment | Including overspend |
|---|---:|---:|---:|
| Counterspell against ordinary guards | 0 | 0 | 0 |
| Counterspell with one Flame foe | 100 | 100 | 100 |
| Take Its Shape against people only | 0 | 0 | 0 |
| Take Its Shape with alternating hunts | 80 | 80 | 80 |
| Call Them Back while alone | 0 | 0 | 0 |
| Call Them Back with a blade | 23 | 3 | 23 |
| Call Them Back with a shield | 23 | 0 | 22 |
| Call Them Back with a mender | 20 | 1 | 18 |

## What changed for play

When a companion is down to their last hit, the companion row shows the current ordinary price of Call Them Back. It also warns when the spell requires overspending or would exceed the limit. The player still chooses how to pay. The spell keeps its weekly limit and Exhaustion. A player can hold mana in reserve or spend it on a move that could end the fight before the companion falls.

The revival figures are especially sensitive to how freely the simulated character spends mana. Across the three companion styles, 66 fights gave the player a decision with a fallen ally. Four allowed normal payment, 59 more allowed only overspending at their best opportunity, and three never allowed either. This is a reason to make the price visible early. It does not establish that the cost should change.

## How to repeat it

Run `.venv/bin/python scripts/skill_opportunities.py --runs 20` in the project root. Each of 20 seed groups plays a standard, three minions, two standards, an elite and two elites in order. The hunting group encounters hounds in fights one, three and five. Only bestiary history carries across fights. All other resources, including weekly uses, reset. No companion is forced down. The simulation checks every player decision on a copy, tries every standing target for Counterspell and tries overspending on another copy only after ordinary payment fails. No fight hit the exchange cap.

These controlled encounters measure opportunities under a fixed plan. They cannot establish how often a player's campaign includes magical opponents or companions, or how often a human would choose to take the risk. The next comparison should give the same builds a plan that saves enough mana for a rescue and measure both victories and rescues.

## Saving mana for a rescue

The follow-up used 300 matched pairs, or 600 additional fights. Both plans try Call Them Back at the first affordable opportunity. The reserve plan skips mana skills that would dip into the rescue price while the companion is standing. Neither plan overspends. Each pair begins with a copy of the same character, opponents and dice state. Different moves can consume different rolls.

| Companion | Rescues, ordinary | Rescues, reserve | Wins, ordinary | Wins, reserve |
|---|---:|---:|---:|---:|
| Blade | 2 | 14 | 84 | 82 |
| Shield | 0 | 13 | 83 | 86 |
| Mender | 1 | 7 | 86 | 89 |
| **Total** | **3** | **34** | **253** | **257** |

Saving mana made it possible to attempt 60 rescues instead of four. A rescue counts when the companion actually got back up. It does not guarantee they survived the remaining exchanges. Only 14 pairs changed winner. The reserve plan won nine of those and lost five. This is weak evidence for an overall advantage, especially since the same seeds and opponents are reused across styles. Keep the decision with the player. Preserve the spell price.

Reproduce with `.venv/bin/python scripts/skill_opportunities.py --rescue --runs 20`.

# Force: its skills and two paths (MF15.S2)

- **Status:** Approved as recommended, no cuts (owner, 2026-12-26, in chat: "I approve all these paths and skills as recommended and they should all go through whatever we come up with for the other skills"). Round `review-force-1` was closed with no answer saved on it.
- **Better rules (MF16.S5, D-251, 2026-12-26):** Force Bolt, Soften the Blow, Flooring Punch, Press Down and Crushing Grip have a rule of their own now; the tables below hold the new texts. Exact rules, clever uses, card lines, fights and what the build needs: [`varied-skills/s5.md`](varied-skills/s5.md) and `s5.yaml`. The owner vetoes after the build. The fights measured below were played with the old rules.
- **Built (S2b, 2026-12-26, rules 2026.12.177):** D-247 "S2b as built". Three numbers changed so that no way of playing passes 97 % against an elite: Soften the Blow takes 40 % (was half), Force Wall 20 % for each stored force (was 10 %), and Ride the Recoil needs 4 turns between uses (was 3). The tables hold the numbers as built. The final fights: `docs/playtests/kits-2026-12-26-force.md`.
- **Read with it:** `affinity-own.md` (terms, path rules, the strength band), `ability-text.md` (the writing standard), `docs/names.md`.

**Force is what a hit is made of.** You keep the force of attacks on you and give it back, or put too much into your own attack and pay for it. Wind pushes foes away, Stone stands still and takes it, Force hits back.

**Approved with it:** Vigor; a common affinity; a foe made of force takes less from Force and more from Stone (`elements.yaml`). Force Bolt is the starting skill.

## Paths

| Skill | Kind | What the player reads |
|---|---|---|
| Release Force | Common attack | 1 hit, and 1 more for each stored force. It uses only as much as the foe needs. |
| Force Wall | Common block | Block, and use all your stored force. For the next 2 turns attacks on you do 20% less damage for each one you used. |
| Shockwave | Uncommon attack, needs 2 stored force | 1 hit, and every other foe loses 1 hit. With 3 stored force, every other foe also falls. It uses all of it. |
| Ride the Recoil | Common move, 4 turns between uses | No attack lands on you this turn. If you go all out next turn, attacks on you don't do double damage. |
| Full Swing | Uncommon attack | 3 hits instead of 1. Attacks on you do double damage this turn and next turn. |

**Stored Force (`stored_force`, order 1).** Stock `force`, 3 at most, kept until used or the fight ends.
- A turn you block stores 1 for each attack on you. A turn you don't block stores 1 if any foe attacked you. A heavy attack counts as one: storing 2 for it added almost nothing.
- Release Force spends only what the foe needs. Force Wall and Shockwave spend all of it. Force Wall is refused with none stored.

**Recoil (`recoil`, order 2).** An order, `all_out`, on any Force attack: +1 hit, and foes' attacks do double damage that turn. What each foe is about to do is on screen before the choice.
- Full Swing: +2 hits, and the double damage lasts this turn and next.
- Ride the Recoil: the turn after it, going all out costs nothing.

**With both:** going all out also stores 1 force.

## Measured before the build

These are the design's numbers, with the old rules of five skills. A throwaway prototype in a scratch copy; `balance_kits`, `BALANCE_LEVEL=1`, 1,000 seeds, wins in percent. The kits hold Force Bolt, a block that gives 10 defence for 2 turns, and the path's skills.

| Kit | Three minions | Two standard foes | Elite | Two elites | Turns, one elite |
|---|---|---|---|---|---|
| No path | 100 | 96.8 | 92.1 | 23.5 | 6.3 |
| Stored Force | 99.0 | 97.5 | 96.8 | 43.4 | 5.1 |
| Recoil, choosing the moment | 99.9 | 97.6 | 95.0 | 47.4 | 4.2 |
| Recoil, always all out | not run | 96.1 | 93.2 | 56.8 | 2.7 |
| Recoil, only when no attack comes | not run | not run | 96.9 | not run | 4.5 |
| Recoil, never all out | not run | not run | 95.5 | 30.0 | 6.3 |
| Both | 99.0 | 97.0 | 97.5 | 54.7 | 3.9 |

- **Over the line:** both paths together win 97.5 % against an elite, over the 97 % line. S2b turns a number down. Triple damage was not tried; at 2.5 times, both together won 96.9 %.
- **Turned (the build turned it back, as the skills around it changed):** Force Wall gives 10 % for each stored force, not 20 % (Stored Force won 98.2 % at 20). Recoil doubles attacks, not half again as much: at 150 % always going all out was as good as choosing.
- **Weak spot:** against two elites, always going all out still beats choosing. Against one elite, Recoil wins faster, not more often.
- **What meeting adds:** no wins (97.5 against 97.8 % with the paths apart).
- **Not measured:** every skill outside the two paths but Force Bolt and the block, the joined skills and the Epic. The build measures them.
- **Tried and dropped:** Sliding Foes (a pushed foe speeds up each turn it is left alone, and the next hit stops it for up to 3 more). Fights end before the speed builds: stopping at once and waiting gave the same results (200 seeds), and it won 89.0 % against an elite, less than no path.

Prototype, results and form generator: `pantheon-plan/tools/force/` in the project files.

## Skills for fights

| Skill | Kind | What the player reads |
|---|---|---|
| Force Bolt | Common attack, your starting skill | 1 hit, and you choose where the foe is pushed. Into another foe: that foe's attack this turn does half damage. Off balance: if this foe attacks next turn, it does a quarter less damage. |
| Soften the Blow | Common block | Block, and leave a cushion of force around you. It waits until a turn in which attacks get through to you, and takes 40% of that turn's damage. The force stays in it: after that, your next attack that hits does 1 more hit. You can have one cushion at a time. |
| Flooring Punch | Common attack | 1 hit. The foe's own swing throws it. If it was about to attack, it falls: its attacks do half damage this turn and the next. If that was a heavy attack, it also can't attack next turn. If it was blocking, it stays on its feet. |
| Throw Back | Common block, 2 turns between uses | Block. The first foe that attacks you this turn falls. |
| Burst Forward | Common move, 3 turns between uses | Force throws you across the ground. No attack lands on you this turn, and your next attack that hits does 1 more hit. |
| Press Down | Uncommon attack | 1 hit, and the foe is heavy for 3 turns, this one included. The first time it falls in those turns, whatever made it fall, it loses 2 more hits. |
| Battering Ram | Uncommon attack | 1 hit, and 1 more if the foe is blocking. Its block doesn't help it. |
| Crushing Grip | Uncommon attack, 4 turns between uses | 1 hit, and force closes around the foe. On each later turn, with any move, you choose. Hold on: you pay 6 mana and it can't attack this turn, for 2 turns at most. Crush it: it loses 1 hit at the end of the turn and is free. |
| Force Bubble | Uncommon block | Block. A shell takes the next damage you would lose, up to 12% of your HP. When it breaks, every foe that attacked you that turn falls. |
| Give It All Back | Rare attack, once a fight | One foe loses as much HP as attacks have cost you over the last 2 turns, up to 3 hits. |
| Hold Everything Still | Rare block, once a fight | This turn and next turn no foe can attack, and neither can you. |

## Skills for outside fights

| Skill | Kind | What the player reads |
|---|---|---|
| Nudge | Comes free | Push a light thing, such as a cup, a key or a latch, from where you stand. |
| Read the Impact | Comes free | Touch something broken and know what hit it, how hard, and from which side. |
| Soft Landing | Cheap to learn | You, or someone you can see, takes no damage from one fall. |
| Stop the Shaking | Cheap to learn | A bridge, a cart or a shelf stops shaking for 10 minutes. |
| Burst the Door | Common | Break open a locked or barred door with one push. Everyone near hears it. |
| Heavy Lift | Common | Lift and move a thing as heavy as a loaded cart for 1 minute. |
| Feel the Strain | Common | Touch a wall, a floor or a rope and know whether it will hold, and where it breaks first. |
| Invisible Wall | Uncommon | Close a doorway or a narrow path for 10 minutes. You can see through it, and nobody can walk through it. |

## Joined skills and the Epic

| Skill | Kind | What the player reads |
|---|---|---|
| Throw a Boulder | Force + Stone | 1 hit, and the boulder rolls on: another foe loses 1 hit too. |
| Healing Force | Force + Life | Block. You heal 5% of your HP for each attack you block this turn. |
| Thunder Punch | Force + Storm | 1 hit, and 1 more if a foe attacked you last turn. |
| Blow Them Away | Force + Wind | Block. Every foe is pushed back, and its next attack does half damage. |
| Stop Anything | Epic, once a day | One moving thing stops, whatever its size: a falling tower, a charging giant, a ship. It stays still until your next turn ends. |

## Mix names (for S0, which holds all 180)

Flame: Blast Mage, Frost: Icebreaker, Water: Great Wave Mage, Storm: Thunderclap Mage, Wind: Cyclone Mage, Stone: Earthquake Mage, Iron: Hammer Knight, Growth: Timber Mage, Beast: Charging Bull, Light: Flash Mage, Shadow: Unseen Hand, Life: Pulse Mage, Death: Grave Breaker, Mind: Telekinetic, Song: War Drummer, Binding: Catapult Mage, Space: Orbit Mage, Blood: Berserker, Spirit: Poltergeist. Pairs with the other new affinities are named in their forms.

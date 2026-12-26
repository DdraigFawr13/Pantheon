# Illusion: its skills and two paths (MF15.S6)

- **Status:** Approved (owner, 2026-12-26, D-248): both paths and every skill as recommended, nothing cut, and a foe guesses which one is you. The review "Make skills varied and clever" they had to go through first is done (D-251): see the next line. **Built 2026-12-26** (S6b, D-247 "S6b as built, Illusion"): what the build turned is marked "as built" below; the exact words and numbers are in `world/data/affinities/illusion.yaml`, the fights in `docs/playtests/kits-2026-12-26-illusion.md`.
- **Better rules (MF16.S5, D-251, 2026-12-26):** False Blade, False Pit and Shimmer have a rule of their own now; the tables below hold the new texts. Exact rules, clever uses, card lines, fights and what the build needs: [`varied-skills/s5.md`](varied-skills/s5.md) and `s5.yaml`. The owner vetoes after the build. The fights measured below were played with the old rules.
- **Read with it:** `affinity-own.md` (terms, path rules, the strength band), `ability-text.md` (the writing standard), `docs/names.md`.

**Illusion tricks the eyes, Mind works in the head.** Illusion changes what a foe sees, so a foe attacks the wrong thing; a blinded foe can't be fooled by a double or a false attack. Mind changes what a foe thinks and feels, and keeps Mirror Images. Shadow keeps being unseen and changing your face; Illusion changes only how things, clothes and places look.

**Defaults, approved with the form:** Presence; a rare affinity; 20 skills, 4 joined skills, 1 Epic; no conditions on a plain hit and no row in `elements.yaml`, as the other rare ones.

## Paths

| Skill | Kind | What the player reads |
|---|---|---|
| Make Doubles | Common block, 3 turns between uses (as built; it was 2) | Block. As built: your two doubles stand beside you at the end of the turn, and you can't use it while one still stands. No foe knows which one is you. |
| Strike Together | Uncommon attack | 1 hit, and 1 more for each double. The doubles are gone. |
| False Attack | Common | The foe wastes its turn on an attack that isn't there. No roll, no damage. It works twice, then you have to hit it for real. |
| Fool Them All | Uncommon, 3 turns between uses | A false attack on every foe at once. Only the foe you choose loses its turn. |

**Which One Is You (`doubles`, order 1).** Stock `double`, 2 at most.
- Make Doubles fills it to 2, whatever the roll, and takes `knows` off every foe. Waits 3 (as built), and is refused while a double stands (as built).
- A clean hit that does damage puts `knows` on its foe. A foe with it aims at you with its next blow, which takes `knows` off.
- Any other blow above 0 % goes at one of the doubles and you, each as likely (`Path.strays`, `world` stream). If a double is picked, the blow and the double are gone. As built, the foe is not `open` for a hit more: with both paths it is fooled instead.
- Strike Together: +1 hit for each double, all spent.

**Real or False (`real_or_false`, order 2).** `fooled` on a foe, 2 at most.
- False Attack does no hit, needs no roll (`Path.sure`) and counts as clean, so its foe does not attack that turn; `fooled` +1. Refused on a foe at 2.
- The next clean hit on that foe that is no false attack does +1 at 1 and +3 at 2, and `fooled` goes to 0. A miss keeps it.
- Fool Them All: the same on the target, and `fooled` +1 on every other foe within reach, which still attacks. Waits 3.

**With both:** a foe that attacks a double also gets `fooled` +1.

**D-199's test:** each is what illusion is at heart (which is real?), gives a choice every turn (be seen, hide or spend; hit now or fool once more), and can be guessed from its name.

## Measured

A throwaway prototype in a scratch copy, standing in Mind's place with Intellect 1:1 for Presence; `balance_kits.measure`, `BALANCE_LEVEL=1`, 1,000 seeds. Wins in percent; False Blade is played as a hit that ignores guard.

| Kit | One foe | Three minions | Elite | Offense | Defense | Sustain |
|---|---|---|---|---|---|---|
| False Blade alone | 100 | 99.1 | 82.8 | 0.76 | 4.9 | 0.03 |
| Which One Is You | 100 | 98.9 | 96.7 | 0.87 | 12.9 | 1.09 |
| the same, Common skills only | 100 | 98.9 | 95.1 | 0.62 | 12.9 | 1.09 |
| Real or False | 100 | 99.1 | 94.7 | 1.04 | 6.9 | 0.07 |
| the same, Common skills only | 100 | 99.1 | 94.7 | 0.89 | 6.9 | 0.07 |
| Both | 100 | 98.9 | 97.0 | 0.99 | 12.9 | 1.09 |

- **Turned:** three doubles with no wait won every elite fight (100 seeds), so there are 2 and a wait of 2. A false attack that had to roll won 57 to 60 % against an elite (40 seeds, a weaker plan too), so it needs no roll.
- **At the line:** doubles and both paths stand at the 97 % line. Next knob: Make Doubles waits 3.
- **What meeting adds** (400 seeds): offense 0.99 against 0.77 with the paths apart, and no wins (97 against 98 %).
- **Not measured:** the other 16 skills, the joined skills, the Epic, and the rule that a blinded foe isn't fooled. The build measured the fight and joined skills.

Prototype and form generator: `pantheon-plan/tools/affinity-illusion/` in the project files.

## Skills for fights

| Skill | Kind | What the player reads |
|---|---|---|
| False Blade | Common attack | 1 hit, and the foe waits for a second blade that never comes: next turn it blocks and doesn't attack. As built: it blocks the wrong blade, so the block doesn't help it against you. A heavy attack follows, as after any block. Used again on that next turn, it is only a hit. |
| False Pit | Common attack | 1 hit, and a hole that isn't there opens beside the foe. Choose where it jumps. Back, if there is another foe: next turn it can't attack you, and your attacks can't reach it. Toward you: next turn its attack does half damage (as built; it was whole), your attack on it does 1 more hit, and a block doesn't help it. |
| Shimmer | Common block | Block. You are a blur for 3 turns, this one included: each attack on you misses 1 time in 3. A foe that you hit sees you clearly again. An attack that does no damage, such as False Attack, doesn't show you. As built: the blur does nothing while you have doubles. |
| Play Dead | Common move, once a fight | No attack lands on you this turn. Your next attack that hits does 1 more hit. Outside a fight, anyone who only looks at you thinks you are dead. |
| False Arrows | Uncommon attack | 1 hit. Every other foe ducks from arrows that aren't there: its attack this turn does half damage. |
| Wrong Face | Uncommon attack, needs two foes | One foe looks like you this turn. Every other foe attacks it instead of you, for 1 hit each. |
| False Crowd | Uncommon block, once a fight | Block. Your foes see a dozen fighters running to help you. Each foe with 1 hit left runs away. The others make no heavy attack for 3 turns. |
| Nothing Is Real | Rare block, once a day | Block. For 3 turns each attack on you misses 1 time in 2. One that misses does 1 hit to another foe, if there is one. |

## Skills for outside fights

| Skill | Kind | What the player reads |
|---|---|---|
| Small Picture | Comes free | Make a still picture in the air, no bigger than a door. It lasts 10 minutes and makes no sound. |
| New Colour | Comes free | One thing you touch looks another colour, or looks new, for a day. |
| Spot a Fake | Cheap to learn | Look at a coin, a paper, a jewel or a painting and know if it is a fake. |
| Show What I Saw | Cheap to learn | Show other people something you have seen, as a silent picture. It shows only what you really saw. |
| Dress the Part | Common | Your clothes and gear look like someone else's for an hour: a guard's, a beggar's, a lord's. Your face stays your own. |
| Hide a Door | Common | A door or a gap looks like plain wall for a day, or until someone touches it. |
| False Trail | Common | Your tracks seem to lead another way for a day. |
| Nobody There | Uncommon | You and up to 3 others look like part of the place for 10 minutes, as long as you all stay still. |

## Joined skills and the Epic

| Skill | Kind | What the player reads |
|---|---|---|
| See and Believe | Illusion + Mind | 1 hit. The foe sees a wound that isn't there, and believes in it: it loses 1 more hit at the end of each of the next 2 turns. |
| Hide Among Doubles | Illusion + Shadow | No attack lands on you this turn. You are hidden, and your two doubles stand beside you. As built: from the end of the turn, if none stands, and once a fight. |
| Bend the Light | Illusion + Light | Block. The first attack on you this turn hits another foe instead, for 1 hit. If there is no other foe, it misses. |
| False Fire | Illusion + Flame | 1 hit, and the foe burns for 2 turns. Every other foe backs away from fire that isn't there and can't attack this turn. |
| False Place | Epic, once a week | A whole place, such as a camp, a house or a ship, looks like another one until dawn. Everyone who comes near sees it. |

Hide Among Doubles leans on `doubles`; without it, only the first part and Shadow's hiding work.

## Mix names (for S0, which holds all 180; the owner saw these on the round)

Flame: Heat Haze Mage, Frost: Snowblind Mage, Water: Reflection Mage, Storm: Flicker Mage, Wind: Veil Dancer, Stone: Opal Mage, Iron: Fool's Gold Mage, Growth: Orchid Mage, Beast: Chameleon, Light: Prism Mage, Shadow: Masked Mage, Life: Butterfly Mage, Death: Waxwork Mage, Mind: Dream Weaver, Song: Stage Magician, Binding: Marionette Mage, Space: Labyrinth Mage, Blood: Red Mask Mage, Spirit: Will-o'-the-Wisp, Force: Phantom Fist, Arcane: Grand Illusionist, Poison: Toadstool Mage, Sand: Mirage Mage. Alone: Illusion Mage. As a further affinity: "of Masks". Conjuring, Summoning and Time name their pair with Illusion in their own forms.

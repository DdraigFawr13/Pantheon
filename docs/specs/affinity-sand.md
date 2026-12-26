# Sand: skills and two paths (MF15.S5)

- **Status:** Accepted (owner, 2026-12-26, in chat: "I approve all these paths and skills as recommended and they should all go through whatever we come up with for the other skills"). The review of varied and clever skills it had to go through first is done (D-251): see the next line. **Built 2026-12-26** (MF15.S5b, rules 2026.12.181). What the build turned is marked "as built" below; what is assumed and measured: D-247 "S5b as built".
- **Better rules (MF16.S5, D-251, 2026-12-26):** Sand Spray, Grit Strike, Dust Cloak and Shifting Step have a rule of their own now; the tables below hold the new texts. Exact rules, clever uses, card lines, fights and what the build needs: [`varied-skills/s5.md`](varied-skills/s5.md) and `s5.yaml`. The owner vetoes after the build. The fights measured below were played with the old rules.
- **Answers:** no answer was saved on the round `spec-approval-sand-1`, so every recommendation stands: Worn Away is the second path, both paths together may win 99 of 100 elite fights, Buried in Sand stays, no skill is cut and no default is vetoed. The round is closed.
- **Read with it:** D-247, D-199, `docs/specs/affinity-own.md` ("The rules, exactly" holds here), `docs/specs/ability-text.md`. 

## What Sand is

Foes defeat themselves: they sink a little each time they attack you, until they are buried and can't act. **Apart from Stone:** Stone stands still and pays you for turns spent blocking; Sand works on the foes that come at you, a little at a time. Stone keeps walls, armour, the golem, rockslides, broken ground and knocking foes down; Sand gets none of them.

## Path 1: Sinking (`sinking`)

Each turn a foe attacks you, hit or miss, it sinks 1 step into the sand. Each step makes its attacks do a little less damage. 3 steps is the most. A foe at 3 steps when the turn ends is buried: on the next turn it can't attack or block. Then it digs itself out and is back at 0.

| Skill | Rarity | Form | Cost | Wait or limit | What the player reads |
|---|---|---|---|---|---|
| Quicksand | Common | Ward | 5 mana |  | Block. Each foe that attacks you this turn sinks 2 steps instead of 1. |
| Drag Down | Common | Bolt | 5 mana |  | A hit, and 1 extra hit for each step the foe has sunk. After that it is back at 0 steps. |
| Sinkhole | Uncommon | Bolt | 8 mana |  | A hit, and every foe sinks 1 step, the one you hit too. |

**Exactly.** `sunk` on a foe, 3 at most. At End, each foe whose blow was above 0 %, landed or not (`Turn.hitters`), gains 1, or 2 under Quicksand. Its blows −2 points for each (as built; the design had −3). In `after_tick`, a foe at 3 goes to 0 and is `buried`, 1 (the condition Buried in Sand uses, `no_blow`), under the rule against locking; one that can't be stopped yet stays at 3 until it can. Drag Down takes all steps, as extra hits under the cap of 3. A buried foe takes no steps.

**The choice each turn:** Drag Down now, or wait for the burial. As built, never dragging wins 94.1 % against an elite, dragging at once 95.0 %, so neither is a trap.

## Path 2: Worn Away (`worn`)

Your Sand skills wear a foe down, and what is worn stays worn for the whole fight. Every Sand skill does this, also the ones further down. An attack that hits wears away the foe's guard: it can't block any more. A block dulls the weapon of each foe that attacks you that turn: its attacks do a tenth less damage. A move loosens the footing of each foe that attacks you that turn: your attacks on it have 5 more chances in 100 to succeed. When all three are worn away, each of your attacks that hits that foe does 1 extra hit.

| Skill | Rarity | Form | Cost | Wait or limit | What the player reads |
|---|---|---|---|---|---|
| Scour | Common | Bolt | 5 mana |  | A hit, and you choose what it wears away: the foe's guard, weapon or footing. |
| Grind Down | Uncommon | Strike | 8 stamina | wait 2 turns | A hit, and 1 extra hit for each of the three things already worn away on that foe. |

**Exactly.** Three marks on a foe, for the fight. Guard: every attack at that foe ignores its guard. Weapon: its blow × 90 %. Footing: +5 on attacks at it. All three: +1 hit on a clean attack, free, under the cap of 3. A Sand skill counts whether or not it is the path's. A block or a move wears the foes in `Turn.hitters`. Scour asks its choice before the roll. The hit that wears the last part does not get the extra hit itself.

**With both paths:** When a foe is buried, the sand also wears away one thing it still has: its guard first, then its weapon, then its footing.

## Other skills for fights

| Skill | Rarity | Form | Cost | Wait or limit | What the player reads |
|---|---|---|---|---|---|
| Sand Spray | Common | Bolt | 5 mana |  | 1 hit, and sand stays in the foe's eyes: its attacks do less damage, and your rolls against it have 10 more chances in 100 to succeed. It stays until the foe next blocks. It uses that block to wipe its eyes, so the block doesn't help it. |
| Grit Strike | Common | Strike | 5 stamina |  | 1 hit, and grit gets into the foe's joints for the rest of the fight. Each time it makes a heavy attack, it loses 1 hit. |
| Dust Cloak | Common | Ward | 5 mana |  | Block. Each foe that attacks you this turn kicks up dust. Next turn the dust hides you: every attack on you does 30 % less damage for each of them, 90 % less at most (as built; the design had 20 and 60). |
| Shifting Step | Common | Move | 5 mana | wait 4 turns | No attack hits you this turn. Choose one foe: the sand carries you behind it. Next turn it stands between you and all the others, so only that foe can attack you. |
| Whirling Sand | Uncommon | Bolt | 8 mana |  | A hit. At the end of each of the next 2 turns (as built; the design had 1) the whirl does 1 hit to another foe, or to the same one if it is alone. |
| Storm of Grit | Uncommon | Ward | 8 mana | wait 4 turns | Block. A sandstorm blows for 3 turns, this one included. Every foe's attacks do less damage while it blows, and when it ends every foe takes 1 hit. |
| Desert Floor | Rare | Ward | 12 mana | once a fight | Block. For 4 turns the ground is deep sand: every foe sinks 1 step at the end of each turn, even if it didn't attack, and, with the Sinking path, attacking still sinks it 1 more. It also works without that path. |
| Body of Sand | Rare | Ward | 12 mana | once a fight | Your body turns to sand for 3 turns, this one included: every attack that hits you does half damage. You can still attack. |
| Swallow a Weapon | Rare | Bolt | 12 mana | once a day | A hit, and the sand takes the foe's weapon: its attacks do half damage for the rest of the fight. After the fight you can dig the weapon up. |

Sand Spray's mark has the numbers of `winded` (−10 points, +10 on rolls), by a mark of its own that lasts until the foe next blocks (`varied-skills/s5.md`).

## Skills outside fights

| Skill | Rarity | Form | Cost | Wait or limit | What the player reads |
|---|---|---|---|---|---|
| Shape Sand | Common | Shape | 5 mana | free when Sand wakes | Make sand or dust stand up in any simple shape no bigger than you: a step, a bowl, a model of a house. It falls apart when you let go. |
| Footprints | Common | Sense | 5 mana | free when Sand wakes | Every footprint of the last day in this place shows again in the dust. You see how many people walked here and which way they went. |
| Hide Tracks | Common | Shape | 3 mana | cheap, from a teacher | For an hour you and those with you leave no footprints. |
| Smother Flames | Common | Shape | 3 mana | cheap, from a teacher | Sand puts out one fire no bigger than a campfire at once, and leaves no smoke. |
| Sand Map | Common | Sense | 5 mana |  | Pour out a handful of sand. It takes the shape of the land or the building around you, as far as you could shout. |
| Wear Through | Common | Shape | 5 mana |  | Sand grinds through a rope, a bar or a lock in ten minutes, with no more noise than a whisper. |
| Catching Sand (as built; Force has Soft Landing) | Common | Shape | 5 mana |  | Sand piles up in one place for ten minutes. Whatever falls or is thrown there lands unhurt, unbroken and without a sound. |
| Bury It | Common | Shape | 5 mana |  | Sink one thing you could carry into the ground. Only you can find the place, and it comes up when you call it. |
| Sink Through | Uncommon | Move | 8 mana | outside fights | Sink into sand, soil or a dirt floor and come up again within twenty steps, on the far side of a wall if you like. |
| Uncover the Past | Epic |  |  | once a week | The ground pours away from what it has covered: an old road, a cellar door, a grave, a whole lost house. You learn what was here before, and you can walk in. |

## Joined skills

Uncommon, cost 8, wait 3. Pairs with the other new affinities are S10's.

| With | Skill | Form | What the player reads |
|---|---|---|---|
| Flame | Glass Shards | Bolt | A hit. The sand melts and bursts into glass: every foe bleeds for 2 turns. |
| Water | Wet Sand | Ward | Block. For 3 turns, this one included, each foe that attacks you sinks 1 step more than it would. It needs the Sinking path. |
| Wind | Sandblast | Bolt | A hit, and for 3 turns a block helps no foe; as built, each foe that tries to block also loses 1 hit. |
| Beast | Bite from Below | Bolt (as built) | You come up out of the ground: 1 hit, even if the foe is blocking, and no attack hits you this turn. As built, on a Failure attacks do half damage to you instead. |
| Death | Shallow Grave | Bolt | A hit, and 2 extra hits if the foe is buried or can't act for any other reason. |

**Buried in Sand** (Wind and Stone, D-216) already does nearly what Sinking does. It stays as it is (owner, 2026-12-26).

## Test fights of the design (2026-12-26)

The fights of the built game, `docs/playtests/kits-2026-12-26-sand.md`, replace these.

A prototype of both paths on the real engine, at the main of 2026-12-26, with Wind standing in for Sand (same stat, no rule of Wind's running). Level 1 (`BALANCE_LEVEL=1`), rank 1 skills. Wins in percent; the first seven columns are 200 seeds, the last two 1,000.

| Kit | Offense | Defense | Control | Sustain | 1 standard | 3 minions | 1 elite | Elite, 1,000 | Buried at least once |
|---|---|---|---|---|---|---|---|---|---|
| Sand Spray and Dust Cloak, no path | 0.76 | 7.5 | 0.17 | 0.19 | 100.0 | 100.0 | 82.0 | 86.9 | 0.0 % |
| Sinking, Common skills | 1.00 | 8.4 | 0.59 | 0.32 | 100.0 | 98.0 | 91.0 | 92.8 | 63.0 % |
| Sinking, with Sinkhole | 1.14 | 8.4 | 0.58 | 0.32 | 100.0 | 99.0 | 91.0 | 92.8 | 63.0 % |
| Sinking, never Drag Down | 0.78 | 8.4 | 0.62 | 0.32 | 100.0 | 98.0 | 89.0 | 90.1 | 77.0 % |
| Worn Away, Common skills | 0.71 | 10.4 | 0.29 | 0.64 | 100.0 | 100.0 | 95.0 | 95.3 | 0.0 % |
| Worn Away, with Grind Down | 0.84 | 10.4 | 0.32 | 0.64 | 100.0 | 100.0 | 97.5 | 97.0 | 0.0 % |
| Both paths | 1.26 | 12.6 | 0.78 | 0.89 | 100.0 | 100.0 | 98.5 | 99.2 | 46.0 % |
| Both, without what they do together | 1.20 | 12.6 | 0.77 | 0.89 | 100.0 | 100.0 | 98.0 | 99.2 | 46.0 % |
| Stone today | 0.89 | 7.7 | 0.00 | 0.23 | 100.0 | 100.0 | 93.0 | - | - |
| Stone's Rooted | 0.89 | 14.6 | 0.00 | 1.34 | 100.0 | 100.0 | 97.5 | - | - |
| Buried in Sand (Wind and Stone) | 0.64 | 12.2 | 0.72 | 0.89 | 100.0 | 100.0 | 95.5 | - | - |

- **Turned down while testing:** a step from −5 to −3 points, a worn weapon from 25 to 10 %, loose footing from +10 to +5, a burial wears one part and not all three, Shifting Step waits 4 and not 3, Grind Down waits 2. Before, Worn Away won 99.5 % and both paths 100 % (200 seeds).
- **Over the line:** both paths together, over 97 %. That may stand (owner, 2026-12-26), as it does for Space, Spirit and Binding.
- **Sinking's control** is over twice the class bar; that is the path's point (band rule 4), so its kits name it.
- **What both do together** adds only offense in the endless measure, and no wins.
- **Not tested:** the other fight skills, the Rares, the joined skills, and other partners. S5b tests each.
- **Prototype, kits, output and the form's generator:** `pantheon-plan/tools/sand/` in the project files.

## For the build (S5b)

- Take the four rows of `varied-skills/s5.yaml` first (Status above).
- Defaults from the form's veto list, none vetoed: common; Agility; sand creatures are weak to Water and Wind (`sand: weak_to [tide, wind], resists [sand]`), and fire creatures are weak to Sand; steps end with the fight.
- Core kit: Shape Sand, Footprints. Basics: Hide Tracks, Smother Flames.
- Backlash: "Grit fills the mouth and will not spit out." Word for names of three: Dunes.
- Mix names, for S0's list if it wants them: Flame Glassblower; Frost Cold Desert Mage; Water Shoreline Mage; Storm Dust Storm Mage; Wind Dune Rider; Stone Sandstone Mage; Iron Dust Knight; Growth Cactus Mage; Beast Scorpion; Light Golden Dune Mage; Shadow Desert Night Mage; Life Desert Bloom Mage; Death Pyramid Mage; Mind Desert Sage; Song Singing Sands Mage; Binding Quicksand Mage; Space Endless Desert Mage; Blood Red Desert Mage; Spirit Dust Spirit; Force Sandblast Mage; Arcane Desert Wizard; Poison Rattlesnake Mage. Sandstorm Mage is taken by Wind and Stone.
- Names already in the game, so not used: Sandstorm and Dust Devil (Wind), Dry Out (Flame), Crumble (Death).

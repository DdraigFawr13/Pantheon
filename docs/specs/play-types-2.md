# MP2 Play types: the other 16 affinities

- **Status:** Approved (owner, 2026-12-23, round `spec-approval-play-types-2`: every recommended answer, no default vetoed). Part A is new skills on rules approved in `docs/specs/play-types.md` (D-180); "Ok just do all the rest please" (owner, 2026-12-23) lifts that spec's wait. Part B adds eight new rules. Built: S1 to S12, all merged by 2026-12-23; closed the same day. The names below are the ones approved here; `docs/names.md` lists the new ones (D-200).
- **Planned in:** `docs/research/2026-12-22-affinity-play-types.md` (the 114 drafts). **Decisions:** D-198. **Builds on:** `docs/specs/play-types.md`; its Terms (play type, kit, count, stance, lasting spell, clean hit, exchange, hit) hold here.
- Every number is a first guess that the slice's own report may change.

## Problem

The owner wants "a large list of potential play types for each affinity", with "options" and "unique and different play styles", and asked on 2026-12-23 "what happened with the new spells from pathfinder and DND?". Only Spirit, Water and Frost have them. The owner is playing Garin (run `newtest`), who has Shadow at 23 and Wind at 13 and so has none.

## Goals

- **Part A:** 62 play types from 111 new skills (78 Common, 33 Uncommon) for 16 affinities, on rules that exist. Shadow and Wind come first.
- **Part B:** 34 more from 62 skills (37 Common, 25 Uncommon): 31 for the 16, 2 for Frost and 1 for Water. Eight new rules, one or two a slice.
- Every kit wins at least 75 % of each simulated fight and beats its affinity's *today* row in at least one measure. No class bar moves. Skills in the game today change in a fight only through the fear fix (below).
- A character who already has one of the 16 affinities awake gets one offer of its new Common skills at the next full rest.

## Non-goals

- Rare skills. A Rare needs a value of 50 and Tier 1 stops at 49, and seven effect kinds stay Rare-only (D-128). Drafts that used one were rebuilt from other kinds.
- The four copying play types (Second Shadow, Round-singer, Skin-thief, Memory-wearer): the owner left them out.
- Talents (D-197) and how many affinities a character starts with (D-194).
- New rules for foes or companions.

## Part A: skills on the rules that exist

C is Common (cost 5), U is Uncommon (cost 8). Strikes and Guards cost stamina, the rest mana. Wait is exchanges between uses. The exact rows, with every effect and number, are what `play-types-2/gen.py` writes (Data, below).

**Reading a line.** "Hit" is a normal hit, which is 2 for an Uncommon Strike (`combat.py`, magic S1) and passes a guard for any Strike; "+1 hit" comes on top. "N turns" is the number the tag shows, counting the turn of the cast, as in `play-types.md`: a foe frightened for 2 turns by your hit loses that turn's blow, which a clean hit stops anyway, and the next. A foe felled by the hit passes nothing on to "1 more" or "every foe", as Spreading Chill does today; left alone.

**Shadow** (S1)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Backstabber | Vanish | move | C | 3 | Vanish: for 1 turn no blow lands on you, and your next attack gets +20 |
| Backstabber | Clean Cut | strike | U | 2 | Hit, and +1 hit |
| Terror | Sudden Fright | bolt | C | 2 | Hit; the foe is too frightened to strike, 2 turns |
| Terror | Prey on Fear | strike | C |  | Hit; +1 hit on a frightened foe |
| Terror | Wave of Fear | bolt | U | 3 | Hit; every foe is too frightened to strike, 2 turns |
| Strength-thief | Steal Strength | ward | C |  | Guard; whoever strikes you hits weaker, 2 turns, and you get +10 attack, 2 turns |
| Faceless | Change Face | shape | C |  | Outside fights: look like someone you have seen |
| Faceless | Shadow Window | shape | C |  | Outside fights: put your head through one shadow and look out of another |

**Wind** (S1)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Skirmisher | Wind Dash | move | C | 3 | For 1 turn no blow lands on you, and you take a second move |
| Arrow-turner | Wind Shield | ward | C | 3 | Guard; for 1 turn no blow lands on you, and your next attack gets +10 |
| Arrow-turner | Rebound | ward | U | 2 | Guard; for 2 turns whoever strikes you takes 1 hit back; whoever strikes you this turn is thrown down, 2 turns |
| Breath-taker | Steal Breath | bolt | C |  | Hit; the foe is winded and strikes weaker, 3 turns |
| Breath-taker | Breathless Strike | strike | U |  | Hit; +1 hit on a winded foe |
| Skydancer | Take Flight | ward | C |  | Guard, and take to the air: +15 defence, −5 attack, a sure escape, and guarding does not cost you momentum (MP3.S1; first built with height) |
| Skydancer | Dive Strike | strike | C |  | Drop on a foe: hit, +1 hit for each momentum you need (MP3.S1) |
| Whisper-runner | Wind's Memory | sense | C |  | Outside fights: ask the wind what was said here today |

**Storm** (S2)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Forklight | Forked Shock | bolt | C | 2 | Hit; the foe and 1 more are held by the shock, 2 turns |
| Forklight | Grounding Strike | strike | C |  | Hit; +1 hit on a held foe |
| Stormcell | Build Charge | move | C | 2 | Gain 1 charge (up to 3) for Release Charge, and take a second move |
| Stormcell | Release Charge | bolt | C |  | Hit, +1 hit for each charge you need |
| First Strike | Lightning Speed | move | U | 3 | Take a second move; attacks get +20 this turn and next |
| First Strike | Piercing Bolt | bolt | C |  | Hit through any guard |
| Weatherhand | Weather Shield | shape | C |  | Outside fights: turn aside one kind of weather until you rest |

**Stone** (S2)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Bastion | Dig In | guard | C |  | Guard; +15 defence, 2 turns |
| Bastion | Stand Fast | ward | U | 3 | Guard; +10 defence, 3 turns, and once a fight a blow that would Down you leaves 1 HP |
| Statue-maker | Stone Feet | strike | C | 2 | Hit; the foe's feet turn to stone: held, 2 turns |
| Statue-maker | Statue Breaker | strike | U |  | Hit; +2 hits on a held foe |
| Delver | Stone Peephole | shape | C |  | Outside fights: part a stone wall a finger wide and look through |

**Iron** (S2)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Arms-breaker | Break Guard | strike | C |  | Hit; its guard does nothing, 3 turns |
| Arms-breaker | Scrap Strike | strike | U |  | Hit; +1 hit on a foe whose guard you broke, with what fell off it |
| Rack of Arms | Switch Weapon | guard | C |  | Guard, and change your weapon: Long is +20 defence; Heavy is +20 attack, no guarding |
| Bladecaller | Floating Blade | ward | C |  | Guard, and hang a blade in the air (up to 3) for Launch Blades |
| Bladecaller | Launch Blades | bolt | U |  | Hit, +1 hit for each blade you need; the foe bleeds, 1 turn |
| Lodestone | Magnet Pull | bolt | C |  | Hit; the foe is dragged down and its blows are halved, 2 turns |
| Lodestone | Magnet Crash | bolt | U |  | Hit; the foe falls, 2 turns; jumps to 2 more foes that already suffer something |
| Field Smith | Metal Memory | sense | C |  | Outside fights: strike metal and hear who carried it last |

**Growth** (S2)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Bramblehide | Sharp Thorns | ward | U | 2 | Guard; whoever strikes you takes 2 hits back, 2 turns |
| Bramblehide | Healing Bark | guard | C |  | Guard; +10 defence and heal a little each turn, 3 turns |
| Spore-farmer | Poison Spores | bolt | C |  | Hit; the foe and 1 more are poisoned, 3 turns |
| Spore-farmer | Dizzying Spores | bolt | U | 2 | Hit; every foe is confused and may lose its blow, 3 turns |
| Green-tongue | Ask a Tree | sense | C |  | Outside fights: ask an old tree what has passed this way |
| Green-tongue | Grow Food | shape | C |  | Outside fights: grow enough that hunger cannot hurt you until you rest |

**Beast** (S3)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Quarry-hunter | Blood Scent | move | C | 3 | Take a second move; attacks get +10 this turn and next |
| Quarry-hunter | Hunt the Wounded | strike | C |  | Hit; +1 hit on a bleeding foe, such as after Rending Claws |
| Many-shapes | Shapeshift | ward | C |  | Guard, and change shape: the Boar is +20 defence; the Wolf is +15 attack, +5 defence and a sure escape. No other skill that costs mana |
| Red Mist | Go Feral | ward | C |  | Guard, and let go: +20 attack, no guarding |
| Red Mist | Reckless Bite | strike | U |  | Paid in HP: hit, +1 hit, and the foe bleeds, 1 turn |
| Beast-speaker | Scout Bird | sense | C |  | Outside fights: send a bird ahead to look |
| Beast-speaker | Ask an Animal | sense | C |  | Outside fights: ask an animal what it saw |

**Light** (S3)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Judge | Blinding Flash | bolt | U | 2 | Hit; every foe is blinded, 2 turns |
| Judge | Strike the Blind | strike | C |  | Hit; +1 hit on a blinded foe |
| Mirror-smith | Split Beam | bolt | U |  | Hit; the foe is blinded, 2 turns; jumps to 2 more foes that already suffer something |
| Mirror-smith | Blinding Shield | ward | C | 2 | Guard; whoever strikes you takes 1 hit back, and is blinded, 2 turns |
| Dawnkeeper | Gather Light | ward | C |  | Guard, and gather a measure of light (up to 3) for Sunburst |
| Dawnkeeper | Sunburst | bolt | U |  | Hit, +1 hit for each light you need; the foe is blinded, 2 turns |
| Truth-seer | Plain Speech | sense | C |  | Outside fights: one person speaks plainly to you for a minute |

**Life** (S3)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Field Healer | Steady Healing | ward | C | 2 | Guard, and heal each turn, 4 turns |
| Field Healer | Cleansing Heal | mend | U | 2 | A strong heal that ends 2 backlash costs, and +20 defence, 1 turn |
| Battle-mender | Healing Strike | strike | C |  | Hit; heal a little for each hit you deal |
| Battle-mender | Healing Bolt | bolt | U |  | Hit; heal more for each hit you deal; through any guard |
| Won't Stay Down | Refuse to Fall | guard | C | 3 | Guard; once a fight a blow that would Down you leaves 1 HP |
| Won't Stay Down | Fast Recovery | ward | U | 3 | Guard, and heal well each turn, 3 turns |
| Physician | Diagnose | sense | C |  | Outside fights: read what ails someone, and what would cure it |
| Physician | Immunity | shape | C |  | Outside fights: one sickness or poison cannot hurt you until you rest |

**Death** (S3)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Reaper | Drain the Withered | strike | C |  | Hit; heal for each hit you deal to a withered foe, such as after Witherhand Blow |
| Reaper | Reaping Strike | strike | U |  | Hit; +1 hit on a withered foe, and heal a little for each hit |
| Witherer | Withering Touch | bolt | C |  | Hit; the foe and 1 more wither, 4 turns |
| Witherer | Rapid Decay | bolt | U | 2 | Hit; +2 hits on a withered foe |
| Gravespeaker | Question the Dead | sense | C |  | Outside fights: sit with the dead and ask |
| Gravespeaker | Eyes of the Dead | sense | C |  | Outside fights: look through dead eyes at a place ahead |

**Flame** (S4)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Slow Burner | Spreading Flame | bolt | C |  | Hit; the foe and 1 more burn, 2 turns |
| Slow Burner | Fan the Flames | bolt | U | 2 | Hit; +2 hits on a burning foe |
| Furnace | Build Heat | ward | C |  | Guard, and bank 2 heat (up to 3) for Release Heat; whoever strikes you burns, 1 turn |
| Furnace | Release Heat | bolt | C |  | Hit, +1 hit for each heat you need; the foe burns, 1 turn |
| Smelter | Red-Hot Hilt | bolt | C |  | Hit; the foe drops its weapon and its blows are halved, 2 turns |
| Smelter | Melt Armour | strike | U |  | Hit; its guard does nothing for the fight, and it burns, 1 turn |
| Hearth-reader | Read the Ashes | sense | C |  | Outside fights: watch the last hour around a dead fire |

**Mind** (S4)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Puppeteer | Confuse | bolt | C |  | Hit; the foe is confused and may lose its blow, 2 turns |
| Puppeteer | Drop Your Weapons | bolt | U | 2 | Hit; every foe drops its weapon and its blows are halved, 3 turns |
| Illusionist | Mirror Images | ward | U | 3 | Guard; for 2 turns every blow hits a false you |
| Illusionist | Confusing Aura | ward | C |  | Guard; whoever strikes you is confused and may lose its next blow, 2 turns |
| Nightmare-weaver | Build Dread | ward | C |  | Guard, and feed its fear (up to 3 dread) for Unleash Dread |
| Nightmare-weaver | Unleash Dread | bolt | C |  | Hit, +1 hit for each dread you need |
| Dreamwalker | Surface Thoughts | sense | C |  | Outside fights: hear what someone is trying not to say |

**Song** (S4)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Versemaker | Sing a Verse | ward | C |  | Guard, and sing a verse (up to 3) for Sing the Chorus; your next attack gets +10 |
| Versemaker | Sing the Chorus | bolt | C |  | The chorus: hit, +1 hit for each verse you need |
| Lullabist | Sleep Song | bolt | C | 2 | Hit; the foe sleeps until it is hit, 3 turns |
| Lullabist | Mass Slumber | bolt | U | 3 | Hit; every foe sleeps until it is hit, 3 turns |
| Bellringer | Strike the Bell | strike | C |  | Hit; the foe is shaken and its guard does nothing, 3 turns |
| Bellringer | Piercing Note | bolt | C |  | Hit; +1 hit on a shaken foe |
| Crowd-mover | Hold the Crowd | shape | C |  | Outside fights: hold a crowd so nobody looks where you do not want them to |
| Crowd-mover | Gossip Tune | sense | C |  | Outside fights: loose a tune, and hear the gossip it brings back |

**Binding** (S5)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Jinx-layer | Twin Curse | bolt | C |  | Hit; the foe and 1 more are cursed for the fight |
| Jinx-layer | Punish the Cursed | bolt | U | 2 | Hit; +2 hits on a cursed foe |
| Same Rope | Shared Pain | strike | C |  | Hit, and tie it to you: when you are hurt it loses 1 hit |
| Same Rope | Tripping Rope | guard | U | 2 | Guard; whoever strikes you takes 1 hit back and is pulled down, 2 turns |
| Seal-setter | Binding Seal | wall | C | 3 | Guard; whoever strikes you steps on a seal and is held, 2 turns |
| Seal-setter | Cursed Circle | wall | U | 3 | Guard; +15 defence for 3 turns, and whoever strikes you is cursed |
| Deal-maker | Trade Answers | sense | C |  | Outside fights: ask one question at a price both sides must honour |

**Space** (S5)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Blink-fighter | Phase Out | move | C | 3 | For 1 turn no blow lands on you, and whoever tried is confused, 2 turns |
| Blink-fighter | Strike from Behind | strike | U |  | Hit, and knock the foe flat: its blows are halved, 2 turns |
| Doorkeeper | Portal Guard | ward | C |  | Guard; this turn, whoever strikes you takes 1 hit back |
| Doorkeeper | Maze of Doors | wall | U | 3 | Guard; whoever comes at you is lost in the doors: held, 3 turns |
| Wayfarer | Spy Door | shape | C |  | Outside fights: open a door a finger wide on the place ahead |
| Wayfarer | Hidden Pocket | shape | C |  | Outside fights: hide a thing where no search will find it |

**Blood** (S5)

| Play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|
| Bleeder | Bleeding Cuts | bolt | C |  | Hit; the foe and 1 more bleed, 2 turns |
| Bleeder | Tear the Wound | strike | U | 2 | Hit; +2 hits on a bleeding foe |
| Blood-payer | Costly Strike | strike | C | 2 | Paid in HP: hit, +2 hits |
| Feaster | Drink Blood | strike | C |  | Hit; heal for each hit you deal to a bleeding foe |
| Feaster | Blood Renewal | ward | U | 3 | Guard; whoever strikes you bleeds, 1 turn, and you heal each turn, 3 turns |
| Kin-tracker | Track by Blood | sense | C |  | Outside fights: see where the one who bled this went |


### What the drafts became

Of the 96 drafts for these affinities, 62 are here. Where a draft leaned on a Rare-only kind it keeps its idea and changes its tool: the Reaper heals from withered foes instead of finishing them, and the Bladecaller stores blades as a count instead of having them strike alone. **They are not all equally different.** Seven affinities now have a count, and Icicle Rack, Bladecaller, Dawnkeeper, Versemaker, Nightmare-weaver, Stormcell and Furnace share its rhythm. What differs is how each is filled (a guard, a free step, two at a time, by flying) and what the throw adds. Part B is where the affinities part ways most.

### Simulated fights

The columns and the bars are those of `play-types.md`. 200 seeds, a Level 5 character with no armour and rank 1 skills, on a scratch copy of the engine with the fear fix. The policies are hand-written, so this is a first look. "Common" rows hold only the Common skills.

| Kit | Offense | Defense | Control | Sustain | Standard | 3 minions | Elite | Holds |
|---|---|---|---|---|---|---|---|---|
| *SHADOW today* | 0.71 | 9.0 | 0.06 | 0.26 | 100% | 99% | 78% | baseline |
| shadow: Backstabber | 1.10 | 7.1 | 0.41 | 0.03 | 100% | 100% | 94% | yes |
| shadow: Backstabber, Common | 0.71 | 7.1 | 0.44 | 0.03 | 100% | 100% | 90% | yes |
| shadow: Terror | 0.94 | 4.9 | 0.26 | 0.00 | 100% | 100% | 88% | yes |
| shadow: Terror, Common | 0.83 | 4.9 | 0.17 | 0.00 | 100% | 100% | 86% | yes |
| shadow: Strength-thief | 0.71 | 9.0 | 1.08 | 0.26 | 100% | 100% | 92% | yes |
| *WIND today* | 0.71 | 4.9 | 0.14 | 0.00 | 100% | 99% | 77% | baseline |
| wind: Skirmisher | 0.71 | 7.1 | 0.47 | 0.06 | 100% | 100% | 90% | yes |
| wind: Arrow-turner | 0.71 | 12.9 | 0.75 | 1.34 | 100% | 100% | 98% | yes |
| wind: Arrow-turner, Common | 0.71 | 7.1 | 0.44 | 0.06 | 100% | 100% | 88% | yes |
| wind: Breath-taker | 1.20 | 4.9 | 0.32 | 0.00 | 100% | 100% | 88% | yes |
| wind: Skydancer | 0.51 | 9.7 | 0.05 | 0.33 | 100% | 99% | 80% | yes |
| wind: Skydancer, Dive Strike | 0.81 | 9.7 | 0.02 | 0.33 | 100% | 100% | 97% | yes |
| *STORM today* | 0.71 | 16.1 | 0.58 | 2.59 | 100% | 94% | 84% | baseline |
| storm: Forklight | 0.92 | 4.9 | 0.18 | 0.00 | 100% | 100% | 86% | yes |
| storm: Stormcell | 1.17 | 4.9 | 0.00 | 0.00 | 100% | 99% | 90% | yes |
| storm: First Strike | 1.06 | 4.9 | 0.00 | 0.00 | 100% | 100% | 93% | yes |
| storm: First Strike, Common | 0.80 | 4.9 | 0.00 | 0.00 | 100% | 100% | 82% | yes |
| *STONE today* | 0.89 | 8.9 | 0.00 | 0.27 | 100% | 100% | 89% | baseline |
| stone: Bastion | 0.89 | 23.0 | 0.00 | 3.58 | 100% | 100% | 96% | yes |
| stone: Bastion, Common | 0.89 | 11.6 | 0.00 | 0.97 | 100% | 100% | 92% | yes |
| stone: Statue-maker | 1.05 | 4.8 | 0.16 | 0.00 | 100% | 100% | 88% | yes |
| *IRON today* | 0.80 | 11.6 | 0.00 | 0.97 | 100% | 100% | 91% | baseline |
| iron: Arms-breaker | 1.14 | 4.8 | 0.00 | 0.00 | 100% | 100% | 84% | yes |
| iron: Arms-breaker, Common | 0.80 | 4.8 | 0.00 | 0.00 | 100% | 100% | 83% | yes |
| iron: Rack of Arms | 0.79 | 13.8 | 0.00 | 1.75 | 100% | 98% | 96% | yes |
| iron: Bladecaller | 0.98 | 6.1 | 0.00 | 0.03 | 100% | 88% | 90% | yes |
| iron: Lodestone | 0.79 | 4.8 | 0.30 | 0.00 | 100% | 100% | 82% | yes |
| iron: Lodestone, Common | 0.70 | 4.8 | 0.30 | 0.00 | 100% | 100% | 82% | yes |
| *GROWTH today* | 1.08 | 6.1 | 0.00 | 0.03 | 100% | 100% | 98% | baseline |
| growth: Bramblehide | 1.08 | 7.0 | 0.00 | 0.52 | 100% | 100% | 100% | yes |
| growth: Bramblehide, Common | 1.08 | 11.5 | 0.00 | 3.74 | 100% | 100% | 96% | yes |
| growth: Spore-farmer | 0.87 | 4.9 | 0.23 | 0.00 | 100% | 100% | 85% | yes |
| growth: Spore-farmer, Common | 0.80 | 4.9 | 0.37 | 0.00 | 100% | 100% | 86% | yes |
| *BEAST today* | 1.15 | 7.1 | 0.00 | 0.08 | 100% | 96% | 91% | baseline |
| beast: Quarry-hunter | 1.33 | 4.8 | 0.00 | 0.00 | 100% | 100% | 94% | yes |
| beast: Many-shapes | 0.59 | 13.8 | 0.00 | 1.75 | 100% | 100% | 90% | yes |
| beast: Red Mist | 1.78 | 6.7 | 0.00 | 0.16 | 100% | 100% | 94% | yes |
| beast: Red Mist, Common | 1.21 | 6.7 | 0.00 | 0.16 | 100% | 100% | 97% | yes |
| *LIGHT today* | 0.70 | 12.5 | 1.14 | 1.10 | 100% | 96% | 89% | baseline |
| light: Judge | 0.96 | 4.8 | 0.31 | 0.00 | 100% | 100% | 83% | yes |
| light: Judge, Common | 0.86 | 4.8 | 0.28 | 0.00 | 100% | 100% | 83% | yes |
| light: Mirror-smith | 0.79 | 7.8 | 0.72 | 0.13 | 100% | 100% | 98% | yes |
| light: Mirror-smith, Common | 0.70 | 7.8 | 0.72 | 0.13 | 100% | 100% | 98% | yes |
| light: Dawnkeeper | 0.96 | 6.1 | 0.04 | 0.03 | 100% | 84% | 91% | yes |
| *LIFE today* | 0.70 | 7.5 | 0.00 | 3.48 | 100% | 89% | 76% | baseline |
| life: Field Healer | 0.70 | 9.8 | 0.00 | 7.86 | 100% | 98% | 84% | yes |
| life: Field Healer, Common | 0.70 | 7.1 | 0.00 | 4.95 | 100% | 98% | 80% | yes |
| life: Battle-mender | 1.12 | 4.8 | 0.00 | 0.00 | 100% | 100% | 82% | yes |
| life: Battle-mender, Common | 0.80 | 4.8 | 0.00 | 0.00 | 100% | 100% | 82% | yes |
| life: Won't Stay Down | 0.70 | 9.3 | 0.00 | 4.88 | 100% | 99% | 88% | yes |
| life: Won't Stay Down, Common | 0.70 | 6.8 | 0.00 | 0.01 | 100% | 98% | 84% | yes |
| *DEATH today* | 0.73 | 7.1 | 0.52 | 0.06 | 100% | 98% | 84% | baseline |
| death: Reaper | 1.04 | 4.8 | 0.29 | 0.00 | 100% | 100% | 81% | yes |
| death: Reaper, Common | 0.75 | 4.8 | 0.28 | 0.00 | 100% | 100% | 78% | yes |
| death: Witherer | 1.06 | 4.8 | 0.38 | 0.00 | 100% | 100% | 82% | yes |
| death: Witherer, Common | 0.74 | 4.8 | 0.40 | 0.00 | 100% | 100% | 82% | yes |
| *MIND today* | 0.76 | 16.8 | 0.00 | 2.61 | 100% | 99% | 82% | baseline |
| mind: Puppeteer | 0.84 | 5.0 | 0.25 | 0.01 | 100% | 100% | 88% | yes |
| mind: Puppeteer, Common | 0.72 | 5.0 | 0.04 | 0.01 | 100% | 100% | 86% | yes |
| mind: Illusionist | 0.76 | 18.7 | 0.69 | 3.03 | 100% | 98% | 91% | yes |
| mind: Illusionist, Common | 0.76 | 8.4 | 0.20 | 0.31 | 100% | 89% | 77% | yes |
| mind: Nightmare-weaver | 0.79 | 6.2 | 0.00 | 0.03 | 100% | 80% | 92% | yes |
| *FLAME today* | 1.11 | 6.2 | 0.00 | 0.03 | 100% | 100% | 98% | baseline |
| flame: Slow Burner | 1.85 | 5.0 | 0.00 | 0.01 | 100% | 100% | 94% | yes |
| flame: Slow Burner, Common | 1.58 | 5.0 | 0.00 | 0.01 | 100% | 100% | 94% | yes |
| flame: Furnace | 1.24 | 6.2 | 0.00 | 0.03 | 100% | 100% | 99% | yes |
| flame: Smelter | 0.89 | 5.0 | 0.29 | 0.01 | 100% | 100% | 86% | yes |
| flame: Smelter, Common | 0.72 | 5.0 | 0.30 | 0.01 | 100% | 100% | 84% | yes |
| *SONG today* | 0.71 | 6.1 | 0.00 | 0.03 | 100% | 83% | 79% | baseline |
| song: Versemaker | 0.87 | 6.1 | 0.00 | 0.03 | 100% | 83% | 94% | yes |
| song: Lullabist | 0.84 | 4.9 | 0.30 | 0.00 | 100% | 99% | 88% | yes |
| song: Lullabist, Common | 0.72 | 4.9 | 0.19 | 0.00 | 100% | 99% | 83% | yes |
| song: Bellringer | 0.98 | 4.9 | 0.00 | 0.00 | 100% | 100% | 84% | yes |
| *BINDING today* | 0.77 | 6.2 | 0.28 | 0.03 | 100% | 100% | 98% | baseline |
| binding: Jinx-layer | 1.16 | 5.0 | 0.38 | 0.01 | 100% | 100% | 86% | yes |
| binding: Jinx-layer, Common | 0.78 | 5.0 | 0.41 | 0.01 | 100% | 100% | 85% | yes |
| binding: Same Rope | 1.08 | 8.6 | 0.61 | 0.20 | 100% | 100% | 100% | yes |
| binding: Same Rope, Common | 1.08 | 5.0 | 0.00 | 0.01 | 100% | 100% | 94% | yes |
| binding: Seal-setter | 0.77 | 23.7 | 0.70 | 4.10 | 100% | 100% | 100% | yes |
| binding: Seal-setter, Common | 0.77 | 10.1 | 0.67 | 0.55 | 100% | 100% | 96% | yes |
| *SPACE today* | 0.80 | 8.3 | 0.20 | 0.28 | 100% | 92% | 82% | baseline |
| space: Blink-fighter | 1.30 | 8.2 | 0.52 | 0.19 | 100% | 100% | 96% | yes |
| space: Blink-fighter, Common | 0.80 | 8.2 | 0.40 | 0.19 | 100% | 100% | 90% | yes |
| space: Doorkeeper | 0.80 | 20.6 | 0.44 | 3.72 | 100% | 100% | 98% | yes |
| space: Doorkeeper, Common | 0.80 | 6.1 | 0.00 | 0.03 | 100% | 100% | 98% | yes |
| *BLOOD today* | 1.46 | 7.1 | 0.00 | 0.08 | 100% | 96% | 90% | baseline |
| blood: Bleeder | 1.89 | 4.8 | 0.00 | 0.00 | 100% | 100% | 93% | yes |
| blood: Bleeder, Common | 1.55 | 4.8 | 0.00 | 0.00 | 100% | 100% | 93% | yes |
| blood: Blood-payer | 1.49 | 4.8 | 0.00 | 0.00 | 100% | 98% | 92% | yes |
| blood: Feaster | 1.25 | 6.5 | 0.00 | 3.25 | 100% | 100% | 94% | yes |
| blood: Feaster, Common | 1.25 | 4.8 | 0.00 | 0.00 | 100% | 100% | 94% | yes |

All 76 kit rows hold. The thinnest win 77 % against an elite (Illusionist with Common skills only) and 78 % (Reaper, the same); the lowest score against three minions is 80 %. **Listed for the owner, over twice a class bar:** control for Strength-thief, Arrow-turner, Mirror-smith, Illusionist, Same Rope and Seal-setter; defense for Bastion and Seal-setter; sustain for Field Healer, Won't Stay Down and Seal-setter. **Over the offense bar (1.325), not twice it:** Bleeder 1.89, Slow Burner 1.85, Red Mist 1.78, Blood-payer 1.49.

Changed after a first run: Aloft and the two weapon stances were too weak, Burn and Bleed ended before the skill that feeds on them could act, a healing spell that cost a turn lost a third of elite fights (so Steady Healing guards), and a step that promised a sure escape ended the fight each time (Phase Out confuses instead).

## Part B: eight new rules

The skills. "Shell", "waiting", "tied", "body" and "ground" are the rules below. Built kinds means the skill needs no new rule.

| Slice | Affinity: play type | Skill | Form | | Wait | What it does |
|---|---|---|---|---|---|---|
| S6 | Flame: Living Torch | Living Torch | ward | C |  | Lit: +10 attack; whoever strikes you burns, 1 turn; you lose 3 % HP a turn |
| S6 | Flame: Living Torch | Ring of Fire | bolt | U | 2 | Hit; every foe burns, 1 turn (built kinds) |
| S6 | Light: Sunbearer | Raise the Lamp | ward | C |  | Lamp: +10 defence, −5 attack, heal 2 % a turn. Unblinking: +10 attack, whoever strikes you is blinded, 2 turns, no guarding |
| S6 | Death: Cold One | Deathly Cold | ward | C |  | Cold: +25 defence, −5 attack, and nothing heals you |
| S6 | Song: Ballad-keeper | Rising Song | ward | C |  | March: attack +5, and 5 more each turn, to 15. Refrain: the same for defence, to 20. Turning keeps the climb |
| S6 | Space: Weightless | Shift Weight | ward | C |  | Light: +15 defence, −10 attack, a sure escape. Heavy: +5 attack, whoever strikes you falls, 2 turns |
| S7 | Frost: Cold Shell | Ice Armour | ward | C | 3 | Shell of 12 % HP; when it breaks, whoever struck you is chilled, 2 turns |
| S7 | Frost: Cold Shell | Shatter Ice | bolt | U |  | Hit, +2 hits if you break your shell for it; chilled, 2 turns |
| S7 | Iron: Plate-shedder | Armour Up | guard | C |  | Guard; shell of 8 % HP, and 8 % more each use, to 24 % |
| S7 | Iron: Plate-shedder | Burst Armour | bolt | U |  | Hit, +2 hits if you throw off your shell |
| S7 | Growth: Barkwarden | Bark Shell | ward | C | 3 | Shell of 10 % HP that grows back 3 % a turn until it breaks |
| S7 | Life: Brimming | Overheal | mend | U | 2 | Heal; what is past full becomes a shell, to 20 % HP |
| S7 | Death: Bone-wearer | Gather Bones | ward | C |  | Shell of 8 % HP, and 8 % more for each foe that falls, to 24 % |
| S7 | Death: Bone-wearer | Throw Bones | bolt | U |  | Hit, +2 hits if you throw your shell |
| S8 | Storm: Circuit-breaker | Interrupt | bolt | C |  | Hit; a foe about to land a heavy blow is held, 2 turns |
| S8 | Storm: Circuit-breaker | Counter Shock | strike | U |  | Hit; +2 hits on a foe about to land a heavy blow |
| S8 | Light: Champion | Heavy Parry | guard | C |  | Guard; a heavy blow lands on nothing, and the foe loses 1 hit |
| S8 | Light: Champion | Perfect Parry | ward | U | 2 | Guard; the first blow of any kind lands on nothing, and that foe loses 2 hits |
| S8 | Mind: Chess-player | Read the Guard | bolt | C |  | Hit through its guard; +1 hit on a foe that is guarding |
| S8 | Mind: Chess-player | Think Ahead | ward | C | 3 | Guard, and see each foe's next two moves |
| S8 | Binding: Knot-maker | Tie Together | bolt | C |  | Hit; ties the foe to the next one: a clean hit on either costs the other 1 hit |
| S8 | Binding: Knot-maker | Tie Them All | bolt | U |  | The same, tying up to 3 foes |
| S8 | Mind: Hive | Link Minds | bolt | C |  | Hit; ties the foe to the next one: what you put on one goes on both |
| S8 | Mind: Hive | Link All Minds | bolt | U | 2 | Ties up to 3 foes the same way; the foe is shaken, 2 turns |
| S8 | Blood: Blood-twin | Blood Link | strike | C |  | Hit; ties the foe to the next one, and it bleeds, 2 turns: when one bleeds, both do |
| S8 | Blood: Blood-twin | Strike the Link | strike | U |  | Hit; +1 hit on a tied foe |
| S9 | Flame: Fuse-layer | Delayed Blast | ward | C |  | Guard; in 2 turns the first foe loses 3 hits (approved as 3 turns, 2 hits; changed by S9's grading) |
| S9 | Flame: Fuse-layer | Detonate | bolt | C |  | Hit, and what you have waiting lands now |
| S9 | Stone: Slow Avalanche | Start a Rockslide | ward | C |  | Guard; in 3 turns the first foe loses 1 hit, and 1 more for each guard until then, to 4 |
| S9 | Stone: Slow Avalanche | Avalanche | ward | U | 4 | Guard; in 3 turns every foe loses 2 hits |
| S9 | Growth: Seed-sower | Healing Seed | ward | C |  | Guard; in 3 turns you heal 15 % HP |
| S9 | Growth: Seed-sower | Early Harvest | ward | U | 2 | Guard; what you have waiting comes now, and heal 3 % a turn, 3 turns |
| S9 | Binding: Borrower | Borrow Strength | ward | C | 3 | Guard; +25 attack, 4 turns (approved as 3; changed by S9's grading); in 3 turns you pay 10 % HP, never your last |
| S9 | Binding: Borrower | Pass the Debt | bolt | U |  | Hit; a debt you have waiting is the foe's: +2 hits, and you pay nothing |
| S9 | Space: Exiler | Exile | bind | U | 4 | The foe is out of the world, 2 turns: it cannot act or be hit; it comes back on its back, 2 turns |
| S9 | Space: Exiler | Strike the Fallen | strike | C |  | Hit; +1 hit on a foe that is down (built kinds) |
| S10 | Space: Rewinder | Spread the Pain | ward | C | 3 | Guard; the harm of this turn comes off over the next 3 |
| S10 | Space: Rewinder | Turn Back Time | ward | U | 4 | Guard, and get back the HP the last turn cost you |
| S10 | Life: Burden-bearer | Take Their Pain | ward | C | 2 | Guard; your companion's harm this turn is yours instead, and all of it comes off over 3 turns |
| S10 | Life: Burden-bearer | Ease the Pain | guard | U | 2 | Guard; half of the harm still held is gone |
| S10 | Blood: Scarred | Gather Scars | ward | C |  | Guard; for the fight, each turn you lose HP adds a scar (to 3) |
| S10 | Blood: Scarred | Avenge Scars | strike | C |  | Hit, +1 hit for each scar you need |
| S11 | Storm: Rodsetter | Lightning Rod | ward | C | 3 | A rod that takes 2 blows and strikes every second turn |
| S11 | Storm: Rodsetter | Blow Up the Rod | bolt | U |  | Hit, +2 hits if you blow up your rod |
| S11 | Stone: Golem-maker | Stone Golem | ward | C | 3 | A stone body that takes 3 blows |
| S11 | Stone: Golem-maker | Repair Golem | guard | C |  | Guard; your stone body can take 1 more blow, to 3 |
| S11 | Beast: Pack-leader | Call a Wolf | ward | C | 3 | A wolf that takes 2 blows and bites every second turn |
| S11 | Beast: Pack-leader | Hunt Together | strike | U |  | Hit; +1 hit while your wolf stands |
| S11 | Death: Raiser | Raise the Dead | ward | C | 2 | Once a foe has fallen: it stands for you, takes 2 blows and strikes every second turn |
| S11 | Death: Raiser | Corpse Burst | bolt | U |  | Hit; if you spend your dead, every other foe loses 1 hit too |
| S12 | Frost: Rink-maker | Sheet Ice | ward | C |  | Guard, and the ground is icy |
| S12 | Frost: Rink-maker | Thin Ice | strike | U |  | Hit; +2 hits on icy ground, which breaks |
| S12 | Water: Rain-caller | Cloudburst | ward | C |  | Guard, and the ground is wet |
| S12 | Water: Rain-caller | Standing Water | bolt | U |  | Hit; on wet ground every foe falls, 2 turns |
| S12 | Stone: Ground-shaper | Raise a Ridge | ward | C |  | Guard, and the ground is broken |
| S12 | Stone: Ground-shaper | Open a Pit | ward | U | 2 | Guard; on broken ground whoever strikes you is held, 2 turns |
| S12 | Growth: Overgrower | Creeping Green | ward | C |  | Guard, and the ground is overgrown |
| S12 | Growth: Overgrower | Swallowed Path | bolt | U | 2 | Hit; on overgrown ground every foe is held, 2 turns |
| S12 | Shadow: Nightfall | Snuff | ward | C |  | Guard, and the ground is dark |
| S12 | Shadow: Nightfall | Full Dark | strike | U |  | Hit; +2 hits in the dark |
| S12 | Wind: Herder | Hard Push | bolt | C |  | Hit; the ground does its worst to the foe; on plain ground it falls, 2 turns |
| S12 | Wind: Herder | Two Birds | bolt | U | 2 | Hit, and the foe is thrown into the next one, which loses 1 hit |

### The rules

Seven are listed here and the eighth, the ground, below them. Each is one or two new effect kinds or keys in `engine/effects.py`, shown by the tags and chips the fight panel already has, so no screen changes. All end with the fight.

1. **Stances that do more (S6).** `StanceSide` gains `strikers {condition, exchanges}` (put on each foe whose blow was above 0, where `retaliate` runs; blinded and prone go on for 2 exchanges, so the next blow is halved, and burning for 1, which costs its hit at once), `pays` and `heals` (percent of max HP at each exchange's end; `pays` stops at 1 HP), `no_heal` (no HP comes back from any source, an Oath's regen in `exchange_ended` too, and a Mend is refused before its cost) and `climbs {stat, by, to}` (counts exchanges since the stance was first taken, so turning to the other side keeps the count and gives it to that side's stat). Still one stance at a time, and none lowers defence.
2. **Spare health (S7).** Kinds `shell {percent, to?, regrow?, fallen?, overheal?, burst?}` and `shed {hits}`. One shell at a time, kept as `Fight.shell {effect, hp, max}`; the same skill adds to it, another replaces it. `_hurt` takes damage off it after block, slip and the companion's share, and before every rule that saves from a Down (Unfallen, Sustain, triggers). Damage the shell takes is not HP lost: a Tether does not fire. `burst` puts its condition on this exchange's strikers when the shell reaches 0. `shed` ends the shell for its hits on a clean hit; it keeps the shell when there is none to spend on, because the guard stopped the hit or the hit alone fells the foe. `fallen` adds only while the shell stands. Overheal may be cast with no wounds, as an ally's mend may (D-181 (9)).
3. **Answering a move (S8).** Foes show their intent already. A `when` may test `foe_intent: heavy`, read before the hit. Kind `answer {intent: heavy | any, hits}` on a Guard or Ward: the first foe in fight order whose blow this exchange matches lands nothing and loses the hits. Kind `foresee {intents}` fills `intent_queue` through `intents_scouted`, as a scouted fight does, and draws only the moves not already shown.
4. **Tied foes (S8).** Kind `tie {foes, shares: hits | conditions | bleeding}` ties the target and the next standing foes in fight order for the fight. One tie at a time. `hits`: a clean hit by the character on a tied foe costs each other tied foe 1 hit, once an exchange, also when it fells its target, and that hit passes nothing further. `conditions`: a condition the character's skill puts on one goes on the others for the same span. With one foe standing the skill is a plain hit, and its preview says so. A `when` may test `target_tied`.
5. **Now or later (S9).** Kind `later {turns, does: hits | heal | pay, amount, all?, per_guard?, to?}` waits as a `SelfEffect` and lands in `_end_exchange` after `retaliate`, on the first standing foe, at the end of the exchange `turns` after the one it was cast in (three; two for Delayed Blast since S9's grading). A `pay` still waiting when the fight ends is paid then, never below 1 HP; waiting hits and heals are lost. One waiting effect for each skill; a second use while it waits is refused. `hasten` lands every waiting `hits` and `heal` now and never a `pay`. `pass_debt {hits}` ends a waiting `pay` for its hits. A Bind may carry `away`, which takes the place of `held`: no blow, no target, no hits. When it ends the foe is prone for 2 exchanges. If every standing foe is away the exchange still runs.
6. **Holding harm (S10).** Kind `hold {turns, companion?}`: this exchange's damage is not taken; it is split over the next exchanges' ends, rounded up, and a character it would bring to 0 is Downed by the usual rules. A part coming off fires no Tether and adds no scar. What is held when a fight ends is taken at once, to no lower than 1 HP. `ease {percent}` cuts what is held. `undo` heals the HP lost in the exchange before, once a fight; what is still held stays. `charge` gains `on: hurt`: a blow that costs HP builds the count, HP paid does not.
7. **A body beside you (S11).** Kind `body {blows, every}`: it takes the first blow each exchange, after `slip` and before the companion, until it has taken its number, and strikes the first foe for 1 hit every `every` exchanges (0: never). One body at a time. It is a thing in this fight only: it has no name, takes no companion's place (D-181), and pays no XP. A Talent's shade that takes one blow (D-197) goes first, as a `slip` does, so before the body and before the companion. **It is close to `summon`, which D-128 keeps for Rare skills**; it differs by standing in the way, by falling, and by striking only every second turn, and the owner approved it so. Raise the Dead is refused, before its cost, until a foe has fallen. `mend_body` and `spend_body {hits}` serve the second skills; a `when` may test `body_stands`.

**The ground changes (S12)** is the largest and comes last. `world/data/grounds.yaml` holds five rows and `Fight.ground` names one; a new one replaces the old. Kinds `ground {to}`, `worst` (Hard Push: the foe falls, 2 turns, on plain, icy, wet or broken ground; is blinded, 2 turns, in the dark; is held, 2 turns, when it is overgrown) and `throw {hits}` (Two Birds: the next standing foe loses them). A `when` may test `ground`. How each rule was read where this is silent: D-198 "Built, MP2.S12".

| Ground | On foes | For you | Ended by |
|---|---|---|---|
| Icy | Each blow has a 1 in 4 chance to miss as the foe slips | Fleeing is 10 harder | A clean Flame hit |
| Wet | A clean Storm hit does 1 more hit; burning never starts | A clean Frost hit chills | Nothing but another ground |
| Dark | Each blow has a 1 in 4 chance to miss | Shadow skills +10 | A clean Light hit |
| Overgrown | Every third exchange from when it was laid, each foe is held for the next one | Guards heal 1 % HP | A clean Flame hit, which burns every foe |
| Broken | A foe that strikes while you guard falls, and its next blow is halved | Guards +5 defence | Nothing but another ground |

The misses are rolled on the `world` stream, as `strays` is.

## Journeys and checks

New tests are in `tests/engine/test_play_types_2.py` unless named otherwise.

### J0 Fear and sleep work (S1)
- **Found while checking this spec:** `conditions.yaml` says a frightened or lulled foe makes no blow, but `combat._blow_percent` asks only whether it is *held*, so about 20 skills in the game, such as Snarl, Calm and Whisper in the Dark, promise a stop that never comes. **Given** a frightened or lulled foe about to strike, **then** it does no damage. **Check:** `test_a_frightened_or_sleeping_foe_does_not_strike`.
- Seven skills would then stop every foe and could be cast again before they end, so nothing would ever land. Each gets a wait: 3 for Grave Shroud, Barrow Wall and Spirit Ward, which last one turn, as the other full dodges have; and, for the four Tier 2 Rares that fill the field, two more than they last, 5 for Mantle of Dusk and Dead Calm and 4 for Knell and Cradlesong. **Check:** `test_no_skill_stops_every_foe_without_a_wait`, which reads every skill on the character's side that puts a `no_blow` condition on all strikers or on the field.
- The first two waits are measured (below). S1 measured the other five and graded the classes before and after; no wait changed (D-198, Built, MP2.S1).
- The turn's summary names a frightened or sleeping foe as it does a held one: "{foe} is too frightened to strike.", "{foe} sleeps and does not strike."

### J1 Garin's new skills (S1)
- **Given** a copy of the `newtest` save, **when** it takes a full rest, **then** there are two offers, one of 3 Common Shadow skills and one of 3 Common Wind skills, once ever. **Check:** `test_an_older_character_gets_one_offer_for_each`, and the builder pastes the same run on a copy of the save in the PR.
- **Given** Change Face, **when** it is cast with purpose `pass`, **then** any outcome but failure leaves a lasting spell, and one later `request_check` with `uses: pass` gets +15. **Check:** `test_pass_helps_one_check`.
- **Given** the fight skills of S1, **then** each does what its line says. **Check:** `test_shadow_and_wind_skills`, one row for each skill, on a clean hit or a cast.

### J2 Each later batch (S2 to S5)
- The same table test with that batch's skills, the offer rows in `style_offer`, and the kits in `balance_kits.py`. **Check:** `test_<affinity>_skills`; `tests/test_balance_kits.py::test_one_kit_for_each_affinity`.

### J3 Each new rule (S6 to S12)
- For each rule: the usual case, the worst case named under Trace, and (a guard) a save made mid-fight before the slice still folds. **Check:** `test_<rule>_*` in `tests/engine/test_<rule>.py`, each seen failing with its rule removed; `test_old_payloads_have_none`.

## What it means for balance

- **The fear fix moves little.** Graded before and after with the waits on Grave Shroud and Barrow Wall (Gravewalker and Seer, the classes whose Level 5 builds hold such skills; 40 seeds): every path and class that passes today still passes, and the two Gravewalker paths under their offense bar by a hair at 40 seeds are there before and after with the same scores (1.32 and 1.26 against 1.325). Bonecaller and Reaper last a little longer (defense 6.0 to 7.2) and win more (77 to 93 %, 92 to 96 %). Their control score falls (0.47 to 0.24, 0.59 to 0.43) as the shroud waits; the wait on Barrow Wall changed no score. Ancestor-speaker survives the whole 30 exchanges both ways.
- **No bar moves.** All new skills have `classes: []`, and no graded build holds one. S1 adds `pass` to `purposes.yaml`, which the graders' utility score reads, so its full `--grade` report must show the same utility for all 75 builds.
- **The check on every push stays small.** Playing every kit at 20 seeds would cost about 70 CPU-seconds (estimate, from the 30-seed run). The push check plays one kit for each affinity, 16 rows, about 14 CPU-seconds (estimate): the one with the fewest elite wins in the 200-seed report that also holds at seeds 1 to 20, named in the test. S1 writes the test for its two and each slice adds its own; each PR runs the whole report at 200 seeds and commits it as `docs/playtests/kits-<date>.md`.
- A Part B kit that fails may have its numbers, wait or cost changed by its slice. A rule that has to change goes back to the owner.

## What happens to saved characters

Read from the `saves` branch on 2026-12-23. Nothing they hold changes.

| Character | Awake | Gets |
|---|---|---|
| Garin (`newtest`) | Shadow 23, Wind 13 | Two offers after S1. The Uncommon Shadow skills open at 25 |
| Sarina (`ashes`) | Storm 20, Frost 13 | A Storm offer after S2 (the Frost offer is MP's) |
| The third (`fresh`) | Growth 28, Wind 17 | A Wind offer after S1, a Growth offer after S2; Uncommon Growth skills at once from shards and teachers |
| Ddraig (`main`) | Class rules | The new skills can come from skill shards; no offer |

Part B's Common skills come as one more offer for each affinity that has any. The last approved Part B slice builds it, whichever that is: `affinity_rules.second_offer: {<affinity>: [skills]}`, checked by the loader as `style_offer` is, made by `offer_styles` after the first and kept in `style_offered` as `<affinity>:2`. Creation marks it made for the affinities the rite wakes.

## Decisions

Recorded as D-198.

1. Both parts are approved: Part A by D-098 and the owner's message, Part B on the form.
2. One new outside use, `pass` (go by unseen or as someone else), with the same +15 on one roll as `speak`. Assumed: the size and the way it is spent are the approved ones.
3. One new condition, `winded` (blows cut by 10, checks against it +10), the numbers `poisoned` has. Assumed.
4. A count begins the fight at 1 for a character with both its skills, as icicles do (D-180), but not Height, which a stance builds.
5. Blood, Space and Binding join Spirit in `choosable_second`. D-194 separately lets the dice wake one at creation.
6. A frightened or sleeping foe stops striking, and seven skills that would then stop everything get a wait (J0).
7. Copying is left out: the owner turned down an echo effect on 2026-12-04 (D-128), and learning moves from foes needs a system of its own.

## Alternatives rejected

- **Wait until the owner has played the first three:** the owner has lifted this.
- **One slice for each affinity:** 16 PRs, each with the same tests and report; four at a time cost one CI run instead of four.
- **Part B first, since it is the most different:** Garin would wait for rules nobody has tried.
- **Open the Rare-only kinds to Uncommon skills:** more variety at once, but the owner chose that line so that Rares feel different (D-128).

## Risks

- **Too much to read.** 173 skills is a lot, but a character sees only their own affinities, 5 to 8 skills each in Part A.
- **Sameness**, above. After S1 the owner can say whether Shadow and Wind feel different before S2 to S5 are played.
- **A pair skill drawn alone.** Prey on Fear needs a frightened foe, and a count needs both halves. A skill that builds a count names the one that spends it, a teacher sells the other half, and every hit is still a hit without its partner.
- **Rules that meet.** Eight rules in one exchange can meet in ways no kit plays. Each slice from S7 on tests its rule against every earlier Part B rule once, in the order below.
- **Ties do nothing alone.** Against one foe they are plain hits.

## Design

### Trace

**Order in an exchange, with everything up:** the character's move and its hits, ties, then `stray`, holds and ground misses; `answer`; `slip`; `body`; the companion; block; `hold`; `shell`; the saves from a Down. At the end: `retaliate` and strikers' conditions, Tether, `later`, held harm coming off, the body's strike, the companion, counts, regrow and stance costs, conditions tick, then the victory test.

**A usual fight, Garin at Shadow 23, one elite (3 hits).** Exchange 1: Sudden Fright lands: 1 hit, frightened, 1 exchange left after the tick. Exchange 2: Prey on Fear: 2 hits, and it falls. **The worst case.** The elite guards: the bolt's hit is taken off, but the hit was clean, so it is frightened and its guard is gone; Prey on Fear then does 2. If the bolt misses, it strikes, and Sudden Fright waits 2 exchanges; Vanish covers the heavy blow that follows a guard, once in 4 exchanges.

**Worst cases to test in Part B.** A shell of 1 HP and a heavy blow (the rest reaches HP; it bursts once). Held harm that would Down the character on the turn the last foe falls (taken to 1 HP). A `later` hit that fells the last foe (victory in that exchange). Exile on the only foe while a body strikes (no target, no hit). Deathly Cold with Steady Healing up (heals 0).

### Data (`canon:` commits)

`docs/specs/play-types-2/gen.py` writes the exact Part A rows into a scratch copy of `world/data/{skills,effects,conditions,counts,purposes}.yaml`; `partb.py` holds the Part B list and `kits2.py` the policies. A slice takes its affinities' rows from there, in the files' own style. Effects are `own_<skill>` (and `_2`), so no weave can add them. No name clashes with a skill, Talent or item in `world/data/`. `purposes.yaml` gains `{id: pass, difficulty: hard, skills: [borrow_a_face]}` in S1 (Hold the Crowd joins in S4, Hidden Pocket in S5), and `speak`, `scout` and `endure` gain the skills of the same slice only. `style_offer` gains a row for each affinity with all its new Common skills. `choosable_second` gains the three in S5.

### Code in Part A (S1 only)

`schemas.Purpose.id`, `state.LASTING_PURPOSES`, `RequestCheck.uses`, `lasting.py`'s words (`leave`, `offers`, `rows`, `lines`), the `Cast` and `RequestCheck` descriptions, and `prompts/narrator.md` and `narrator/loop.py` (`REFEREE_PROMPT`) where they name the uses. A `pass` cast's target is who or what to get past ("the gate guards"). Words: the pick says "go by unseen or as someone else, and one roll to do it gets +15"; the sheet, "You can get past {target}. One roll to do it gets +15."; the brief, "one check to get past gets +15 (`uses: pass`)"; what `leave` tells the narrator, "{name} holds: {target} does not see the character for who they are, or at all. One later request_check to get past takes uses: pass." `combat._blow_percent` reads `no_blow` (J0). The scene decides what counts as getting by; the narrator asks for a check as today. S2 to S5 are data, kits and tests.

## Slices

One draft PR each, each in a fresh thread. Each moves `RULES_VERSION`, updates HANDOFF and runs the 200-seed report.

| Slice | What | Play types | Skills | Waits on |
|---|---|---|---|---|
| **MP2.S1** | Shadow and Wind, `pass`, their offers, the fear fix | 9 | 16 | nothing |
| **MP2.S2** | Storm, Stone, Iron, Growth | 15 | 26 | S1 |
| **MP2.S3** | Beast, Light, Life, Death | 15 | 28 | S1 |
| **MP2.S4** | Flame, Mind, Song | 12 | 22 | S1 |
| **MP2.S5** | Binding, Space, Blood, and choosing them | 11 | 19 | S1 |
| **MP2.S6** | Stances that do more | 5 | 6 | S5 |
| **MP2.S7** | Spare health | 5 | 8 | S6 |
| **MP2.S8** | Answering a move, tied foes | 6 | 12 | S7 |
| **MP2.S9** | Now or later | 5 | 10 | S8 |
| **MP2.S10** | Holding harm | 3 | 6 | S9 |
| **MP2.S11** | A body beside you | 4 | 8 | S10, D-197 |
| **MP2.S12** | The ground changes | 6 | 12 | S11, MP3.S11 (D-199) |

S2 to S5 touch the same data files in different places, so two may build at once. S6 to S12 all change `effects.py` and `combat.py`, so they build one at a time.

- **The owner tries:** S1, a full rest with Garin, then a fight and a Change Face. S2, a full rest with Sarina or the third character. S3 to S5, a new character with one of those affinities. From S6, a teacher or a shard for the named skills.
- **Files, S1:** `world/data/{skills,effects,conditions,counts,purposes,affinity_rules}.yaml`, the code above, `scripts/balance_kits.py`, `tests/`, `docs/playtests/`. S2 to S5: the same data files, `balance_kits.py`, tests. S6 to S12: also `src/pantheon/world/{schemas,loader}.py`, `engine/{effects,combat,state,version}.py`, `ui/cli/app.py` for the Ledger lines, `engine/{progression,commands}.py` in the last one for the second offers, and `world/data/grounds.yaml` in S12.

## Verification

- Every push: the local checks in AGENTS.md. Each slice: `balance_sim.py --kits` at 200 seeds; S1 also the full `--grade` report, before and after: every path that passes today still passes. Each Part B slice also `--grade --classes seer`, with the same result as before it.
- End to end: a scripted `pantheon session` that plays one fight and one outside use with the slice's skills.

## Open questions

None. The owner's answers: all eight rules, smallest first; Blood, Space and Binding are chosen as the second affinity, as Spirit is; no copying.

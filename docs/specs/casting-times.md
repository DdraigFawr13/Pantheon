# Casting times: big spells take more than one turn (MF5)

- **Status:** Draft, Proposed. Nothing is built. Form round `spec-approval-casting-1` on the form inbox. Decision: D-210.
- **Asked** (owner, 2026-12-24): "I want to have a sort of action economy similarish to pathfinder in that some more powerful spells simly take more time and that can cause a narrative difference. Like I can't cast eventually some sort of cataclysm spell in an instant you know? [...] Maybe it's too much for now I just want to help abilities be more varied and interesting".
- **Sources:** `docs/research/2026-12-24-casting-times.md` (Pathfinder's rules, and our own measurements).

**Terms.** *Turn*: one exchange. *Short version*: the skill as it is today, in one turn. *Long version*: the same skill cast over two turns, with a different effect. *Casting*: the turns before it lands.

## Problem

- Every skill takes one turn. 45 Common and Uncommon skills already touch every foe in that one turn, so a big spell has no way to feel big.
- `later` (Delayed Blast, Avalanche) is the nearest thing: you guard, go on with other moves, and it lands by itself. Nothing is at stake while it waits.

## What was measured

400 simulated fights a row, level 5, one Flame kit, one slow spell at the start of a fight (a stand-in, not a real skill). Tables in the research note.

1. **Fights are short:** 1.7 to 4.2 turns on average, by the foes met.
2. **An empty casting turn makes a big spell worse than a small one.** Against two elites the kit wins 72 % with no slow spell, 64 % with one that hits a foe for 3 and the rest for 2 after a wasted turn, and 53 % after two wasted turns for 4 and 3.
3. **If the casting turn also halves the blows, it comes out about even** (76 %). If it stops them all, 80 %.
4. **Begun before the foes notice, the same spell wins 83 %.**
5. **When a foe rushes the caster, holding the spell behind a guard until the heavy blow has passed wins 74 %, pressing on wins 57 %** (casting turn halves the blows; a held spell is never lost). So the choice matters.

So the rule below: every turn of casting does something of its own.

## The rule (first version)

1. **Now, or longer.** A skill with a long version offers both. The short version does not change. The long one costs the same, paid when casting begins, and can be cast **once a fight**.
2. **Two turns.** On the first turn the *while you cast* effect happens, then the foes strike. On the second the check rolls and the spell lands, before the foes strike.
3. **They see it.** When casting begins, the first foe within reach that can act rushes you: the next blow it shows is a heavy one. A foe that is held, far off or away does not, and only one ever does. Finish at once and the spell lands first, but whoever is still able to strike does, and the rush is a heavy blow on someone with no guard up.
4. **On each later turn you choose one:**
   - **Finish it:** the check rolls and it lands. Its target is chosen now.
   - **Hold it:** guard this turn, with any guard. Nothing breaks a spell held behind a guard, however the guard turns out. The *while you cast* effect does not repeat. At most 2 turns of holding.
   - **Cut it short:** the short version, now, for no more mana. It follows the short version's own rules and cooldown.
   - **Any other move drops it.** The page says so before the tap.
5. **What breaks it:** a heavy blow that costs you HP on a turn you did not guard. In a two-turn cast that means a heavy blow already on show when you begin, or one that follows a failed check. Plain blows never break it.
6. **A failed check:** the spell does not land and the foes strike. If no heavy blow gets through you still have it, and may try again; the turn counts as one of the 2 of holding.
7. **Lost, dropped or out of holding turns:** half of what it cost comes back, and the long version is spent for this fight. If the fight ends first, in any way, the same half comes back.
8. **If they have not seen you:** on the first turn of a fight begun with `ambush`, a long version lands at once, in that one turn. It uses up the ambush.
9. **Elites shake it off:** a long version that stops a foe from striking stops an elite only for the turn it lands.
10. **Extra moves** (Surge, Second Wind, Two at Once and the like) never shorten casting: it lands on a later turn than it began.
11. **Details:** a long version of a guard or wall also guards you on the turn it lands. One whose short version spends something saved up (blades, water, light, momentum) spends none. Bloodbind is paid in HP as today, and half of that comes back too. With no foe within reach at the moment of finishing, only holding, cutting short or dropping is offered.
12. **The companion** and summoned bodies act as usual while you cast. A blow they take is not a blow on you.

The engine owns all of it (ENG-01). The narrator gets the casting state and what the foe does about it, and shows the spell building in the scene.

## The 19 long versions

One Uncommon skill for each affinity. Effects are first guesses, tuned before each is switched on.

<!-- list -->
| Skill | Affinity | Today, in one turn | While you cast | When it lands | Can build on |
|---|---|---|---|---|---|
| Ring of Fire (`gutter`) | Flame | A hit, and every foe burns for a turn. | Whoever strikes you catches fire. | The ring closes: every foe burns for 3 turns. | burning |
| Cold Wave (`cold_wave`) | Frost | A hit, and a little cold on every other foe. | The ground freezes over, and some blows slip and miss. | Every foe is hit and freezes: no blow this turn or the next. | `ground` icy, held |
| Release the Flood (`floodmark`) | Water | One strong hit. | The water rises round their legs, and their blows get weaker. The ground is wet. | The wave hits every foe and knocks them all down. | `ground` wet, dismayed, prone |
| Rolling Thunder (`rolling_thunder`) | Storm | A hit, and thunder follows it. | The thunder shakes every foe, and their blows get weaker. | Lightning hits every foe twice. | dismayed, hits on all |
| Crashing Winds (`crashing_winds`) | Wind | A hit that spends your momentum and knocks every foe over. | The wind turns the first blow aside. | Every foe is hit and blown far off. They need a turn to get back. | `slip`, `Foe.far` |
| Earthen Rampart (`earthen_rampart`) | Stone | A bank that shields you for the fight. | The rising earth takes half of each blow. | A ring wall: for 3 turns only one foe at a time can reach you, and its blow is halved. | `slip`, one new rule |
| Launch Blades (`send_them_all`) | Iron | One strong hit. | The blades circle you and catch one blow. | A blade for every foe, through any guard. They all bleed. | `slip`, hits on all, bleeding |
| Grasping Roots (`grasping_roots`) | Growth | Holds one foe. | The ground grows over with thorn and root. | The roots hold every foe, this turn and the next. The overgrown ground stays. | `ground` overgrown, held |
| Circling Pack (`circling_pack`) | Beast | Whoever comes close is bitten, for one turn. | The first beasts arrive. Whoever strikes you is bitten. | The whole pack stays 3 turns and pulls at a foe each turn. | `retaliate`, `summon` |
| Sunburst (`noonfall`) | Light | One strong hit that blinds. | You are too bright to look at: blows at you lose half their force. | The light bursts: every foe is hit and blinded for 3 turns. | blinded, hits on all |
| Wave of Fear (`lights_going_out`) | Shadow | A hit, and every foe is too scared to strike for 2 turns. | It goes dark, and some blows miss you. | The weakest foe runs for good. The rest are too scared to strike or guard, this turn and the next. | `ground` dark, `settle`, frightened, shaken |
| Sanctuary (`sanctuary`) | Life | Once in the fight, a blow cannot bring you down. | No blow can bring you down while you cast. | The same promise as today, and the holy ground heals you and your companion for 3 turns. | `sustain`, `regrow` |
| Hands of the Dead (`hands_of_the_dead`) | Death | Holds one foe. | Hands grab the foe that rushes you, and it loses its blow. | Hands hold every foe, this turn and the next, and they wither. | held, withered |
| Waking Dream (`waking_dream`) | Mind | Holds one foe and confuses it. | The nearest foe starts to see things and may miss its blow. | Every foe shares the nightmare for 3 turns, and their blows may land on each other. | confused, one new rule |
| Mass Slumber (`everybody_down`) | Song | A hit, and every foe sleeps until it is hit. | They grow drowsy, and their blows get softer. | Every foe sleeps, this turn and the next, and the first hit does not wake them. | dismayed, lulled, one new rule |
| Cursed Circle (`written_ring`) | Binding | A guard that curses whoever strikes you. | Whoever strikes you is cursed. | For 3 turns, any foe that hurts you takes a hit itself. | cursed, `retaliate` |
| Maze of Doors (`maze_of_doors`) | Space | A guard that holds whoever comes at you. | One blow goes through a door and comes out somewhere else. | For 2 turns, every blow meant for you comes out of a door beside a foe and hits it instead. | `slip`, one new rule |
| Bloodbind (`bloodbind`) | Blood | Holds one foe and costs you HP. | You pay a little HP, and the foe that rushes you is held. | Every foe bleeds for 3 turns, and you heal as they do. | `blood_price`, held, bleeding, `drain` |
| Spirit Breaker (`name_the_guest`) | Spirit | A hit through any guard, and the foe cannot guard. | A spirit steps in front of you and takes one blow. | Spirits pass through every foe: a hit each, and no foe can guard for 2 turns. | `body`, hits on all, shaken |
<!-- /list -->

## What it does to balance

- **Target:** a kit that opens with its long version when that is worth it stays within 5 points of the same kit without it, in every fight of the report. It may win by more only from an ambush.
- Once a fight, and elites shake holds off sooner, so no kit can keep every foe from striking all fight.
- Short versions do not change, so no saved character gets weaker.
- Nothing here is a plain bonus.

## Which rarer abilities (D-208) should take time afterwards

Their build is not touched. Once they are merged and played:

| Ability | Casting time | Why |
|---|---|---|
| Sweep Away, Fall Upward, Longest Night | 2 turns | they change the whole field at once |
| Wake the Giant | 2 turns | something huge takes a moment to get up |
| Bottle a Foe | ten minutes, after the fight | the foe is beaten already |
| Choose the Weather, Blood Kin, Call a Miracle | an hour | a rite, not a blow |
| One More Day | a night | the biggest thing on the list |
| Falling Star, Gathering Storm | none | they already take 3 and 4 turns to arrive |
| Frozen Sleep | none | it must be able to save a dying friend mid-fight |
| Stop Time, Pocket Embers, Spell Trigger, and the rest | none | being instant is the point |

## The fuller version

- **Quick moves:** once a turn, a small thing on top of your move: use an item, study a foe, or change stance. Each costs a whole turn today. Never an attack.
- **Foes cast too:** some elites and rift guardians begin something big in plain sight, and you have two turns to break it, brace or get out. The same rule, turned round.
- **Hours outside fights:** a spell may take an hour to reach a whole place instead of one person or door: every hurt person in the house, everyone's thoughts in the tavern, a way across for a whole caravan. Time really passes, clocks move, and if you are disturbed it is lost.
- **Rarer abilities** take the times in the table above.

## Alternatives rejected

- **Pathfinder's three actions a turn:** each turn is one scene, at about 25 turns an hour (measured in the fight playtest, HANDOFF). Three choices a turn means three times the taps for the same story, and every number in the game is balanced on one move a turn.
- **Three-turn spells in the first version:** most fights are over by then.
- **Slower and simply stronger:** measured, and worse than casting something small twice.
- **A roll to keep the spell each time you are hurt** (Pathfinder's way): one more roll for a result the player can't plan for. A heavy blow is shown a turn ahead.
- **Making today's instant skills slow:** weakens characters in play.

## Risks

- One more thing to follow on a phone → one line on the fight card, and never more than four choices.
- The long version is always, or never, right → the report plays both, and against each fight size.
- The narrator forgets the spell is building → the state is in every fight prompt, and one test scene covers it (OPS-06).

## Slices

| Slice | What | The owner tries |
|---|---|---|
| MF5.S1 | The rule, the choices, the line on the fight card, the ambush start, the report rows, and 6 skills: Cold Wave, Rolling Thunder, Crashing Winds, Grasping Roots, Circling Pack, Sunburst (the ones that need no new effect rule) | cast one over two turns, hold it behind a guard, lose one |
| MF5.S2 | The other 13 | the one for their own affinity |
| MF5.S3 | Quick moves (fuller) | drink and strike in one turn |
| MF5.S4 | Foes cast too (fuller) | break a guardian's spell |
| MF5.S5 | Hours outside fights (fuller) | an hour's spell in a town |
| MF5.S6 | Casting times on the rarer abilities (fuller) | one of them |

- S1 starts after MF4.S2 and S3 merge: they share `combat.py`, `state.py` and `tools.py`.
- Files for S1: a new `engine/casting.py`; `Skill.long` and its check in `world/schemas.py` and `loader.py`; `Fight.casting` in `state.py`; `FightMove` in `tools.py`; a call or two in `combat.py`; `magic.py` for the cost and cooldown; the fight card in the page and `ui/cli/words.py`; the narrator prompt and the play skill; `scripts/balance_kits.py`.
- The journeys and their failing checks are written into this file once the owner has answered, before S1 starts.

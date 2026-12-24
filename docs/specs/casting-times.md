# Casting times: big spells take more than one turn (MF5)

- **Status:** Approved (owner, 2026-12-24, form round `spec-approval-casting-1`: "Approved, start building"; the small version first; only a heavy blow on an unguarded caster breaks it; no default vetoed). S1 and S2 are approved. S3 to S6 wait until the owner has played, foes that cast first. S1 and S2 are built (2026-12-24); their tuned numbers and assumptions: D-210 "S1 as built" and "S2 as built". Decision: D-210.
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
3. **They see it.** When casting begins, the first foe within reach that can act rushes you: the next blow it shows is a heavy one, in place of the first one foreseen, if any was. A foe that is held, far off or away does not, and only one ever does. Finish at once and the spell lands first, but whoever is still able to strike does, and the rush is a heavy blow on someone with no guard up.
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

One Uncommon skill for each affinity. Effects are first guesses, tuned before each was switched on: `world/data/skills.yaml` (`long`) holds what each does now.

<!-- list -->
| Skill | Affinity | Today, in one turn | While you cast | When it lands | Can build on |
|---|---|---|---|---|---|
| Ring of Fire (`gutter`) | Flame | A hit, and every foe burns for a turn. | Whoever strikes you catches fire. | The ring closes: every foe burns for 3 turns. | burning |
| Cold Wave (`cold_wave`) | Frost | A hit, and a little cold on every other foe. | The ground freezes over, and some blows slip and miss. | Every foe is hit, the one aimed at twice, and freezes: no blow this turn or the next two. | `ground` icy, held |
| Release the Flood (`floodmark`) | Water | One strong hit. | The water rises round their legs, and their blows get weaker. The ground is wet. | The wave hits every foe and knocks them all down. | `ground` wet, dismayed, prone |
| Rolling Thunder (`rolling_thunder`) | Storm | A hit, and thunder follows it. | The thunder shakes every foe, and their blows get weaker. | Lightning hits every foe, the one aimed at twice, and they stay shaken for the turn. | dismayed, hits on all |
| Crashing Winds (`crashing_winds`) | Wind | A hit that spends your momentum and knocks every foe over. | The wind turns the first blow aside. | The foe aimed at is hit, and every foe is blown far off. They need a turn to get back. | `slip`, `Foe.far` |
| Earthen Rampart (`earthen_rampart`) | Stone | A bank that shields you for the fight. | The rising earth takes half of each blow. | A ring wall: for 3 turns only one foe at a time can reach you, and its blow is halved. | `slip`, one new rule |
| Launch Blades (`send_them_all`) | Iron | One strong hit. | The blades circle you and catch one blow. | A blade for every foe, through any guard. They all bleed. | `slip`, hits on all, bleeding |
| Grasping Roots (`grasping_roots`) | Growth | Holds one foe. | The ground grows over with thorn and root. | The roots hit every foe and hold them, this turn and the next. The overgrown ground stays. | `ground` overgrown, held |
| Circling Pack (`circling_pack`) | Beast | Whoever comes close is bitten, for one turn. | The first beasts arrive and get in the way: blows at you lose half their force. | The whole pack stays 3 turns and pulls at a foe each turn. | blows halved, `summon` |
| Sunburst (`noonfall`) | Light | One strong hit that blinds. | You are too bright to look at: no blow hurts you. | The light bursts: every foe is hit and blinded for 3 turns. | blinded, hits on all |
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

## Journeys and checks

New tests in `tests/engine/test_casting.py` unless another file is named. All fail today: there is no `Skill.long` and no casting state. Dice are fixed in each test.

### J1 Cast it over two turns (S1)

- **Given** two standard foes f1 and f2, both showing `strike`, and a character who knows Cold Wave
- **When** the player begins the long version, then finishes it with a Success
- **Then** on turn 1 the mana is spent once, the ground is icy, nobody is hit and no check rolls; f1 shows `heavy` next. On turn 2 f1 loses 2 hits and f2 loses 1, both are held, neither strikes, and the casting state is gone. A second long Cold Wave in the same fight is refused; the short one is not. **Check:** `test_d210_long_version_lands_on_the_second_turn`

### J2 Hold it behind a guard (S1)

- **Given** J1 after turn 1, f1 showing `heavy`
- **When** the player guards and the guard fails
- **Then** the blow costs HP, the spell is kept, no other foe rushes, and one turn of holding is used. After two such turns only finishing, cutting short or dropping is offered. **Check:** `test_d210_a_guarded_turn_never_breaks_the_spell`

### J3 Lose it (S1)

- **Given** a foe showing `heavy` when casting begins, or J1 where the finishing check fails while f1 shows `heavy`
- **When** that blow costs HP
- **Then** the casting ends, half the mana comes back (rounded down) and the long version is spent for the fight. A plain blow, or a heavy one that costs no HP, keeps it. **Check:** `test_d210_only_a_heavy_blow_that_hurts_breaks_it`

### J4 Cut it short, drop it, or run out of fight (S1)

- **When**, in separate tests: the player cuts it short; makes another attack; flees; the companion fells the last foe during casting
- **Then** the short version rolls for no more mana; or the spell is dropped and half the mana comes back; the same half comes back in the last two. **Check:** `test_d210_ways_a_casting_ends`

### J5 They have not seen you (S1)

- **Given** a fight begun with `ambush: true`
- **When** the first move is a long version
- **Then** its check rolls and it lands that turn, no foe rushes, and the ambush is used up. **Check:** `test_d210_an_ambush_lands_it_at_once`

### J6 Elites, extra moves, saves (S1)

- **Then** an elite held by a long version strikes again on the next turn, a standard foe does not; a Surge on the turn casting begins can't finish it; a save made mid-cast loads and finishes the same way, and one from before this loads. **Check:** `test_d210_elites_shake_off_holds`, `test_d210_extra_moves_do_not_shorten_casting`, `test_d210_saves_keep_a_casting`

### J7 The player sees it (S1)

- **Then** the fight card and the CLI name the spell, when it lands and what breaks it; the choices offered while casting are finish, hold, cut short and one other move, each with its odds or its price; the narrator's prompt holds the same facts and no effect number (NAR-04). Shown as a phone screenshot at 390 px, both themes, in the PR. **Check:** `test_d210_choices_and_prompt_while_casting`

### J8 Every long version does what its row says (S1, S2)

- **Then** each row's two effects happen, one test for each skill, and the report holds the balance target below. **Check:** `test_d210_long_versions[<skill>]`; a report in `docs/playtests/`

### A real case, turn by turn

Two elites (3 hits each), long Rolling Thunder. Turn 1: 8 mana, both foes weakened, both strike; the first now shows a heavy blow. Turn 2, finish: the one aimed at loses 2 and keeps 1, the other loses 1 and keeps 2, then both strike, weakened, one of them heavily, at someone with no guard. Turn 2, hold instead: the guard meets the heavy blow; turn 3 lands the same 2 and 1 against plain blows. Worst case: three failed finishes in a row use up the holding, and half the mana comes back.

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
- S2 waits on S1. Its skills need three new effect rules (one foe at a time can reach you, blows meant for you hit a foe, sleep that survives the first hit); each is one row's rule, with a test of its own.
- S1 and S2 each raise `RULES_VERSION`, update the play skill, the Table page if its card changes, and the balance report.

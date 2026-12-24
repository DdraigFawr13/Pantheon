# Pathfinder's ideas in our game (MF7)

- **Status:** Accepted, all of it (owner, 2026-12-24: "Go with all you come up with as recommended and work on building it all through the next 8 hours"; D-216). The owner may still take out any swap on the page; each can be put back on its own.
- **Asked** (owner, 2026-12-24): "Like each spell could be roughly mapped to rarity and one of our attributes or a required combination of attributes", "make sure to adapt everything to be our own", then "skills and talents and all that jazz [...] Try not to have too much overlap either so replace or update current ones when you come across one with heavy overlap". And: "I really just want to play with interesting characters and maybe even have multiple strong affinities".
- **Reading (Assumed):** "attributes" are our affinities first, then a stat where no affinity fits; "ai classes" is "all classes".
- **Page to browse and veto:** https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK. It draws the game's own cards (D-211), so an ability needs its card before it can be listed. **Sources and rights:** `docs/research/2026-12-24-pathfinder-map.md`.

## Problem

- Pathfinder fed four earlier batches (classes D-042, play types D-180 and D-198, rarer abilities D-208, casting times D-210), never the base skill list or the Talents, and nobody had gone through it as a whole.
- Many of our skills differ only by name. 10 Common weapon strikes have one rule between them, as do 9 Common moves and 9 Uncommon strikes. The 100 Rares that belong to an affinity and to no path or evolution repeat seven patterns (D-128). 7 Talents are exact copies of another.
- Few mixes of affinities have anything of their own: 39 of 171 pairs have a joined skill.
- 5 attack skills have a hold or a fright that does nothing (Measured, below).

## What this does

792 ideas are mapped in `docs/specs/pathfinder/map.yaml`: 458 we already have in some form, 97 feed the first 111 abilities here, 10 feed the second batch of 9, 203 are good ideas for later, and 24 do not fit. The first 111 are 89 new and 22 that change a skill of the same name. 75 old ones stop being offered.

What matters most is that a mix plays differently. With S6 and S7, 70 of 171 pairs have a joined skill (76 with S12). A character with two random affinities has one to find 41 % of the time instead of 23 %; with three, 82 % instead of 57 % (simulated, 200,000 draws, every affinity equally likely).

## The map

Columns of `map.yaml`: `from` the source's name for it (never shown in the game), `kind`, `edition`, `level`, `affinities` (two: a required pair), `stat` (the affinity's own, or the one a weapon skill leans on), `rarity`, `verdict` (have, first batch, pairs, rares, second batch, later, skip), `ours` (our ids) and `idea`, in our words.

A spell's level gives its rarity: 0 to 1 Common, 2 to 3 Uncommon, 4 to 6 Rare, 7 to 8 Epic, 9 Legendary. The rarity gates stand (Common 10, Uncommon 25, Rare 50, Epic 25 and Legendary 40 found in play). Where our game needed another rarity, `abilities.yaml` has the last word. Tier stays 1 for all, as a Rare's gate already keeps it for later.

## Rules for every ability

1. `what` in `abilities.yaml` is the rule. A slice may turn numbers and limits to stay inside the balance line, not the idea; it records what it turned in D-216.
2. Affinity rules only (`affinity_only`). Nothing changes for a class character.
3. Joined skills follow D-199: a wait of 3 turns, offered at a full rest to someone with both affinities awake, no `leans`.
4. Costs: Common 5, Uncommon 8, Rare 12. Strikes and moves cost stamina, the rest mana. "Block" is a guard of the skill's rarity.
5. "Can't attack" is a condition with `no_blow` that lasts through the next turn, so 2 on the engine's count. A 1 there does nothing.
6. Every Common here is taught in towns by D-214, as every other Common is. A slice does not add them to the first pick, except where S1 swaps one.
7. Player text follows `docs/specs/ability-text.md`, casting times D-210. None of these takes two turns.
8. Every one has a use outside fights or says plainly that it has none.

## Swaps

- A **change** keeps the id. A character on the affinity rules who holds it gets the new rule at the next turn, and is told once.
- A **retired** one is never offered, taught, sold, drawn or found again on the affinity rules. Whoever holds it keeps it, as it was, at its rank.
- Each swap has its own switch in the data. Off: the old one is offered again and the new one is not; a character who already learned the new one keeps it.
- Nothing is taken out of `skills.yaml` or `talents.yaml`, so old saves, class characters and the balance tests still find every row.
- A replaced skill goes only when its replacement is live.
- Speak with Plants and Blood Trail are in the first pick of Growth and Blood (`affinity_kits.yaml`). S1 puts Ask a Tree and Track by Blood there (a kit can't hold Forage or Bloodread, which are cheap basics). Dragged Down has a row in `ally_skills.yaml`, which stays.
- **Kept on purpose:** a pattern where it suits the affinity best (Wildfire, Discharge, Sporefall), and pairs that differ in kind of move, such as Icicle and Frostbite Cut.

The owner's saves on 2026-12-24 hold four that this touches: Speak with Plants and Blood Trail (kept as they are), Death Rattle and Snowball (changed for the better).

## Slices

| Slice | What | Abilities | Retires | When |
|---|---|---|---|---|
| MF7.S1 | Groundwork and repairs | 5 | 35 | alone, first |
| MF7.S2 | New plays: Flame, Frost, Water, Storm, Wind, Stone, Iron, Growth, Beast | 10 | 4 | after S1, any order |
| MF7.S3 | New plays: the other ten affinities | 12 | 8 | after S1, any order |
| MF7.S4 | Weapon moves that differ | 15 | 0 | after S1, any order |
| MF7.S5 | Talents | 12 | 7 | after S1, any order |
| MF7.S6 | Joined skills, the first ten | 10 | 0 | after S1, any order |
| MF7.S7 | Joined skills, the other 21 | 21 | 0 | after S1, any order |
| MF7.S8 | Rares, first half | 14 | 13 | after S2 to S7 |
| MF7.S9 | Rares, second half | 12 | 8 | after S2 to S7 |
| MF7.S11 | Plays for a mix | 3 | 0 | after S5 and S7; needs marks to know their affinity |
| MF7.S12 | Joined skills, six more pairs | 6 | 0 | after S7, beside S11 |
| MF7.S10 | One balance report over all of them, and over kits of two and three affinities | 0 | 0 | last, after S11 and S12 |

S2 to S7 run side by side. To keep them out of each other's files, **S1 builds:**

- `world/data/adapted/<slice>.yaml`: that slice's skills, effects and swaps, read by the loader into the same lists as `skills.yaml` and `effects.yaml`, with a `changes` block for the skills it changes on the affinity rules.
- `engine/own/adapted_<slice>.py`: that slice's rules, found by a table in `engine/own/__init__.py`, which S1 fills with a line for each slice so that nobody edits it later. The hooks of `engine/own/` (start, hit, block, end, land, won) should carry most of these; which are missing is for S1 to find out.
- the swap switches, and the refusal in `affinity.closed_to` for a retired one. That reaches offers, draws, shops, shards, teachers and lessons; Talents need the same in `talent_draw`.
- `tests/engine/test_adapted_<slice>.py` for each.
- the 5 repairs, as the first real use, and the 35 plain retirements.

Shared files a slice still touches: `version.py`, `DECISIONS.md` and `HANDOFF.md`, last, after merging `main`.

**Acceptance for each slice:** every ability is played through the engine once for each result; its rule text matches what happened; a save made before the slice loads and plays; each fight ability is measured in `scripts/balance_kits.py`'s fights and none lifts its kit past the 97 % line or its Talent past +11.8 points, or the note says so; the local checks pass.

## Adding one

A slice works in three files of its own, which S1 made or which it makes: `world/data/adapted/<slice>.yaml`, `src/pantheon/engine/own/adapted_<slice>.py` and `tests/engine/test_adapted_<slice>.py`. `s1.yaml`, `adapted_s1.py` and `test_adapted_s1.py` are worked examples. The loader checks what is said here and names the row that breaks it.

**1. The data.** `slice: s2`, then any of these, each optional:

| Key | Holds |
|---|---|
| `effects` | Rows as in `effects.yaml`. The id begins with `own_mf7_`. |
| `skills` | Rows as in `skills.yaml`. New ones are `affinity_only: true`. |
| `talents` | Rows as in `talents.yaml`. A new kind also needs its card's writer (`ui/cli/talent_cards.py`), its text in `talents.rule`, its params in `schemas.TALENT_PARAMS` and, if it needs a sort of skill, a line in `talent_draw.works`. S5's are in `engine/adapted_talents.py`. |
| `conditions`, `counts`, `grounds` | Rows as in the tables of the same name. |
| `martial_affinities` | A weapon skill's id and the affinities it suits. |
| `purposes` | A purpose's id and the skills that serve it outside a fight (`uses.yaml`). |
| `changes` | `{id, to: {...}, on: true}`: a skill that keeps its id. `to` may set `name`, `form`, `pool`, `cost`, `cooldown`, `limit`, `blurb`, `fx` and `effects`. A holder gets it at the next turn and is told `fx` once. |
| `swaps` | `{old, new, why, on: true}`: `old` is no longer offered and `new` is. Leave `new` out for a plain retirement. Works for skills and Talents. |

`on: false` puts a swap or a change back on its own. A skill in a first pick, a path or another skill's `needs` can't be retired until that names another.

**2. The rule.** First look for an effect that exists: a condition, a ground, a count, a use outside a fight (`uses.yaml`). Many need no code. For a rule of its own, give the skill an effect `{kind: own, params: {does: rule, says: "...", ...}}` with its numbers in `params`, write a class on `Joined`, and put it in the slice's `RULES` under the skill's id. Every hook gets `row`, whose `params` are those numbers. The hooks are in `own/parts.py`; the ones S1 added:

| Hook | For |
|---|---|
| `check_bonus` | A bonus to one roll, by what is done and to whom, in a fight or out of it. `attack_bonus` is for every attack. |
| `blow` | One foe's blow, in percent, after everything else: a half, none, a quarter more. |
| `no_use`, `use` | A use outside a fight with no roll: `cast` with the purpose `use`. `no_use` returns `None` when it can be done. |
| `rested` | The end of a full rest. |
| `not_on` | Why it can't be used on this foe, refused before anything is paid: "needs a burning foe". |
| `on_top = True` | Its `use` also works in a fight, on top of the turn's move (`cast` with the purpose `use`, before `fight_move`). `no_use` says when not. |
| `lasts` | What it keeps between fights, for the sheet and the narrator's brief. |
| `blow.best` | In `hit` and `after_hit`: the roll was the best result. |
| `luck`, `lucky` | A second roll for this check: `TWICE` rolls two and the better counts, `AGAIN` rolls again after a failure (not after a success at a cost). `lucky` is told when it was used. The odds shown count it, and the notice names the skill. |
| `sure` | This move of a fight needs no roll: an attack is a Success, a flight a Triumph. |
| `rolled` | Told of every roll made, in a fight or out of it. |
| `hands_over` | An item used in a fight leaves the turn's move. |
| `no_hit: 1` in the effect's `params` | An attack that does no hit of its own, only its rule. |
| `needs: <what>` in the effect's `params` | It does nothing without what another skill leaves, such as a bleeding foe, so Morning Gift never lends it. |
| `lets_strike: 1` in the effect's `params` | An attack that never stops its target's blow this turn, whatever the roll. |
| `strays` | A foe's attack that misses by this rule, asked before a guard, a shade or a body meets it (S6). |
| `bars` | Why a move can't be made this turn, with any skill or none (S6). |
| `bars_skill` | Why a skill, whichever it is, can't be used now, in a fight or out of it: no strikes while the weapon is in the air (S7). |
| `quick`, or `quick: 1` in the effect's `params` | The skill leaves the turn's move, whatever the roll (D-218). |
| `short_rest`, `short_rested` | More back from the next short rest, and the end of one (D-218). |
| `brought_down` | An attack with the skill, clean or not, took a foe's last hit (S4). |
| `keeps_off` | A hazard outside fights that never hurts the holder (S4). |
| `asks` | A choice the player makes once the roll is clean: "one", "every". The turn waits for it (`engine/answers.py`), and `chosen(state, <skill>)` reads it in the other hooks (S8). |
| `asks_of` | The same, when the choices depend on the fight or on the foe the skill was used on: "attack f2". It gives `asks` unless written (S9). |
| `heard` | A foe behind a wall can still be talked to (S9). |
| `options` | What can be chosen as the skill is used, when it depends on the fight; `choices` is the fixed list (S8). |
| `orders` | What can be chosen with any move while the rule is at work: what the trees do this turn. `acted` gets it as `act.choice` (S8). |
| `ordered` | Which of its `orders` came with the turn's first move, told before that move is played, or `None` when none did: a season that opens a guard must be there before the attack (S12). |
| `leads_astray` | The foe the character's own attack goes at instead of the one chosen (S8). |
| `one_foe: 1` in the effect's `params` | A bolt whose rarity gives it no second foe, as its rule says who is hit (S8). |
| `before = "<path>"` | Run ahead of that path, when the order matters. |
| `remember(sim, row, tag, ...)` | Keep something between fights, in `state.skill_notes[<skill>]`. In a fight use `note`. |

`limit: fight`, `foe`, `day` or `week` on the skill's row is the whole of a limit: it is checked before anything is paid and counted on a miss too.

**3. Turns.** A condition a hit puts on ticks at the end of the same turn, so "can't attack next turn" is 2 there. One that `after_tick` returns as `Later` starts after the tick, so 1 is the whole of the next turn. A foe that can't guard is `sundered`. An attack skill that does no hit, only its rule, has `no_hit: 1` in that effect's `params`; `hit` then runs on a clean roll with `blow.hits` 0. Put on a condition that stops a foe with `put`, which keeps one foe from being held for ever.

**4. The words.** `fx` says literally what happens, in the player's turns and chances in 100 (`docs/specs/ability-text.md`). It is what a holder is told when a skill changes. The card at the picks and on the page is written from the row and its effects, the adapted ones too ("S2 as built" there says what a new kind, condition, count or ground needs). A skill with an `own` effect needs a row in `ui/cli/own_lines.py` or a whole card: a function from `Use` to `Card` in `ui/cli/adapted_cards_<slice>.py`, by the skill's id in `WRITTEN`, merged in `skill_cards.whole_cards()`. `attack_card` and `block_card` take the rule's own lines as `own`. A fight choice shows the same card. Every number comes from `params`, and the slice's tests play the words. Until it has them the skill shows its `fx`. `limit` shows by itself.

**5. The tests.** Play each ability once for each result, set its switch off once if it replaces something, and see each test fail before the rule is written.

**Not built by S1**, since only one slice needs each: rolling twice or again (built by S3: `luck` above), new kinds of Talent (S5), an ability that asks for a choice after the roll (built by S8: `asks` above; its fight choice needs its words in `ANSWERS`, `ui/cli/adapted_cards_s8.py`, or in `answer_words`, `ui/cli/adapted_cards_s9.py`), and which skill left a mark on a foe (built by S11: `Foe.left_by`, below).

**Whose doing it is** (S11). `sim.by` is the skill at work, and every event that marks a foe, lays a ground or starts an effect carries it as `by`. A skill's own hooks run as that skill already. Code that acts for another skill, or for none, says so: `with sim.done_by(<skill or None>):`. Read it with `left_on(state, data, foe)` in `engine/own/adapted_s11.py`.

**A play for any mix.** A skill with `mix: 2` has no affinity of its own; a full rest offers it once that many awake affinities each have a learned skill that leaves a mark. A Talent of this sort has `mix` in its `params` and its rule in `engine/mix_talents.py`.

## Second batch (S11 and S12)

Asked by the coordinator on 2026-12-24, after the rest of the wizard's spells and the newer edition's class feats were read: only what gives an affinity, a pair or a trio a play it still lacks after S2 to S9. Built under the owner's same words ("Go with all you come up with as recommended"); the owner may veto any on the page.

- **Single affinities: none.** Every one has at least two paths and a new play from S2 or S3.
- **Trios: nothing in the game asks for three affinities.** Three in a Row does. Set Them Off and Moving Spark work for any two or more, so they also serve the pairs with no joined skill. One rule for all mixes does more here than writing 969 trios.
- **Pairs: 6 more, 76 of 171.** Only where the idea is one no other skill has. The chance of a joined skill goes to 44 % with two affinities and 86 % with three.
- **Left out** for repeating a play we have: Flame + Storm (a fuse you light: Delayed Blast), Frost + Binding (a foe shut in ice: Exile), Water + Wind (a gale that grows while you wait: Waiting Strike).
- **Needs from the engine:** S11 needs every mark to know which skill, and so which affinity, left it. S1 to S7 need not wait for it. A mark with no skill behind it counts for nothing.
- **Likeliest to be too strong** (a guess): Three in a Row, Four Seasons, Half Light.

## Measured

- **Skills whose hold does nothing** (`docs/specs/ability-text.md`, Found on the way, listed 12). All 12 played through the engine on 2026-12-24 against one and two foes, with a success and then a failed attack, beside a plain attack. **Five** changed nothing on either turn: Static Dart, Seed Pod, Snarl, Death Rattle, Thunderclap Kick. The other seven stopped the foe's next attack: Uncommon and Rare skills hold a turn longer than their row says.
- **Strength** was first measured slice by slice, then all together in S10 (`docs/playtests/adapted-s10-2026-12-24.md`). The guess before that, for the likeliest to be too strong: Do No Harm, Unseen by One, Lend Luck, Tornado, Siren Song, Touch of the Grave.

## Close to something that exists

| New | Existing | Difference to keep |
|---|---|---|
| Lift and Drop | Fall Upward (Epic) | one foe, no danger to you |
| Water Ball | Undertow | goes round, never the same foe twice running |
| Take Control | Borrow a Body (Epic) | the foe acts by itself to the end of the fight |
| Nothing Gets Through | Split the Field (Epic) | stops everything both ways, briefly |
| Know the Outcome | Saved Luck (Legendary) | shows the roll, does not keep it |
| Second Target | Forked Path | works on a miss, not on a hit |
| Call an Ancestor | Spirit Circle | you choose one, and it stays |
| Fire Dance | the Life heartbeat | three different moves, then one burst |
| Set Them Off | Thaw, Repeat Combination | ends every mark on every foe, and counts affinities, not marks |
| Three in a Row | Never Twice (Legendary) | asks for three affinities in order, once, and pays once |
| Four Seasons | Gathering Storm (Epic) | you choose the order |
| Rust Rain | Break the Cold Blade | on every foe, and grows with each attack they make |
| Same Thought | Bonded Beast, Hunt Together | the companion copies your move, a guard or a heal too |
| Night Hunter | Shadow's Hidden path | hides you only when a foe falls; works with the path, not in place of it |

## The abilities

`pathfinder/abilities.yaml` holds each one as built, S10's changes included.

### MF7.S1 Groundwork and repairs

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Static Dart | Storm | Common bolt | 1 hit. The foe is jolted: your next attack on it, this turn or the next two, has 10 more chances in 100 to succeed. |  | Shocking Grasp | changes the skill of this name |
| Seed Pod | Growth | Common bolt | 1 hit. Roots come up: the ground is overgrown for the rest of the fight, as with Tangled Ground, but without the guard. |  | Entangle | changes the skill of this name |
| Snarl | Beast | Common bolt | 1 hit. If the foe now has 1 hit left and is not an elite, it runs away: it is out of the fight, alive, and counts as beaten. |  | Cause Fear | changes the skill of this name |
| Death Rattle | Death | Common bolt | 1 hit. For 3 turns, each time a foe falls, every other foe is too frightened to attack on the next turn. |  | Doom | changes the skill of this name |
| Thunderclap Kick | Storm | Common strike | 1 hit, and the foe falls: its attack next turn does half damage. |  | Improved Trip | changes the skill of this name |

### MF7.S2 New plays: Flame, Frost, Water, Storm, Wind, Stone, Iron, Growth, Beast

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Smoke Burst | Flame | Uncommon bolt | Choose a burning foe. Its fire goes out, and every foe is blinded for 2 turns: their attacks do half damage. | needs a burning foe | Pyrotechnics | Kiss of the Forge |
| Slow Down | Frost | Uncommon bolt | 1 hit. For 4 turns the foe can attack only on every second turn, starting with no attack on the next turn. An elite shakes it off after 2 turns. | wait 4 turns | Slow |  |
| Snowball | Frost | Common bolt | No damage. The foe gets it in the face: its attack this turn misses you, whatever your roll. Thrown at someone outside a fight, it makes them laugh or makes them angry. | once for each foe in a fight | Snowball | changes the skill of this name |
| Water Ball | Water | Uncommon bolt | 1 hit. A ball of water rolls through the fight for 3 turns. Each turn it picks up one foe, which can't attack that turn. It never takes the same foe twice in a row. | wait 4 turns | Aqueous Orb |  |
| Call Lightning | Storm | Uncommon move | A storm cloud stays for 4 turns. The second and the fourth each end with lightning, 1 hit to a foe you choose, if you did not attack that turn. No block on the turn it is called. | once a fight | Call Lightning | Ratchet |
| Lift and Drop | Wind | Uncommon bolt | The foe goes up into the air. It can't attack on the next turn. Then it falls: 1 hit, and it is on the ground. | wait 3 turns | Levitate |  |
| Step into Stone | Stone | Uncommon move | Step into rock or earth. Nothing can reach you while you are inside, for 1 or 2 turns, and you do nothing else. When you come out, your next attack does 1 more hit. Outside a fight you can hide there for an hour. | once a fight | Meld into Stone | Mire |
| Razor Edge | Iron | Uncommon ward | For the rest of the fight, your best result on an attack does 1 more hit. | once a fight | Keen Edge | Inscribe |
| Healing Berries | Growth | Common shape | At a full rest you grow 3 berries. Anyone can eat one, also in a fight and on top of a move: it heals 6 % of full HP. They spoil at your next full rest. | 3 a full rest, 1 a turn | Goodberry |  |
| Animal Gift | Beast | Common shape | At a full rest, choose an animal. Until the next one you have its gift, 10 more chances in 100 on one kind of roll: the cat for sneaking, the hawk for noticing, the goat for climbing, the dog for tracking. | one animal at a time | Aspect of the Bear, Hunter |  |

### MF7.S3 New plays: the other ten affinities

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Mark with Light | Light | Common bolt | 1 hit. The foe glows for the next 3 turns: your attacks on it have 10 more chances in 100 to succeed, and it can't hide. |  | Faerie Fire | Dazzle |
| Unseen by One | Shadow | Uncommon move | Choose one foe. For 3 turns it can't see you and doesn't attack you. It ends when you attack that foe. Your first attack on it does 1 more hit. | once for each foe in a fight | Invisibility | Whisper in the Dark |
| Do No Harm | Life | Uncommon ward | From now on each attack on you fails 1 time in 2. It ends for the fight when you hurt anyone. While it lasts, talking a foe down has 10 more chances in 100. | once a fight | Sanctuary | Hush |
| Final Mercy | Death | Uncommon bolt | Choose a foe with 1 hit left. It falls, with no roll, and you heal 8 % of full HP. An elite falls only if a roll succeeds. | wait 3 turns | Death Knell | Wither |
| Move by Thought | Mind | Common ward | Move something you can see, up to the weight of a chair, without touching it. In a fight, block, and take one loose thing from a foe or throw one at it: its attack this turn does half damage, whatever the roll. | in a fight, wait 2 turns | Mage Hand | Daydream |
| Marching Song | Song | Common move | In a fight, a second move this turn, as before. Outside a fight, a day's walk takes half the time and nobody arrives tired. In a fight, running away as that second move always works. | once a day outside a fight | Triple Time | changes the skill of this name |
| Big Finish | Song | Uncommon ward | Block, and get ready. The next time one of your rolls fails while a song, a verse or a note of yours is running, the song ends and you roll again. | once a fight | Saving Finale | Counter-Melody |
| Lend Luck | Binding | Uncommon ward | Block. For your next 2 rolls you roll twice and keep the better one. | once a fight | Fortune hex |  |
| Hidden Room | Space | Uncommon shape | Open a small room nobody else can see or find, for up to four people. A short or full rest in it can't be interrupted. It closes at dawn. | once a day | Rope Trick | Vertigo |
| Boil the Blood | Blood | Uncommon bolt | A bleeding foe goes wild for 3 turns: its attacks do a quarter more damage, and each attack it makes costs it 1 hit. The skill does no hit of its own and does not stop the foe's attack this turn. | needs a bleeding foe | Boiling Blood | Hot Blood |
| Spirit Helper | Spirit | Common shape | A small spirit helps you for a day. It fetches, carries, opens doors and keeps watch, and you can't be surprised in your sleep. In a fight it can hand you one thing on top of your move. | one at a time | Unseen Servant |  |
| Host a Teacher | Spirit | Uncommon shape | Let a dead expert sit with you: a climber, a healer, a thief, a scholar. Until your next full rest you have 15 more chances in 100 on that kind of roll. It asks to see one such roll made before then. If it sees none, it won't come again for a week. | one at a time | Medium |  |

### MF7.S4 Weapon moves that differ

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Heavy Cut | Vigor | Common strike | 10 fewer chances in 100 to succeed, and 1 more hit if you do. |  | Power Attack | changes the skill of this name |
| Cleave | Vigor | Common strike | 1 hit. If the foe falls, the next foe takes 1 hit too. |  | Cleave | changes the skill of this name |
| Aimed Shot | Agility | Common strike | 1 hit. If you did not attack last turn, 1 more. |  | Deadly Aim | changes the skill of this name |
| Shield Bash | Vigor | Common strike | 1 hit, and that foe's attack this turn does a third less damage, whatever your roll. |  | Improved Shield Bash | changes the skill of this name |
| Wild Swing | Vigor | Common strike | 1 more hit if you succeed. Attacks on you this turn do a quarter more damage, whatever your roll. |  | Reckless Abandon | changes the skill of this name |
| Pommel Strike | Presence | Common strike | 1 hit. A foe it brings down is knocked out, not dead: you can question it, tie it up or let it go. |  | Merciful blows | changes the skill of this name |
| Palm Strike | Agility | Common strike | 1 hit. On your best result the foe also can't attack on the next turn. |  | Stunning Fist | changes the skill of this name |
| Opening Blow | Agility | Common strike | 1 hit. On the first turn of a fight, 1 more. |  | Quick Draw | changes the skill of this name |
| Side by Side | Presence | Common strike | 1 hit. If your companion or a beast, body or spirit of yours stands with you, 10 more chances in 100 to succeed, and it attacks the same foe. |  | Precise Strike | changes the skill of this name |
| Quick Knife | Agility | Common strike | 1 hit. On a foe that is blinded, on the ground, held, asleep or confused, 1 more. |  | Sneak Attack | changes the skill of this name |
| Sidestep | Agility | Common move | Choose one foe: its attack this turn misses you. | a wait of 2 turns | Nimble Dodge | changes the skill of this name |
| Give Ground | Intellect | Common move | Step back: attacks on you this turn do half damage. A foe that attacks you can't guard on the next turn, and your attack on it then does 1 more hit. |  | Defensive Withdrawal | changes the skill of this name |
| Headlong Rush | Vigor | Common move | Your attack next turn does 2 more hits. Attacks on you this turn do a quarter more damage. |  | Charge | changes the skill of this name |
| Rolling Fall | Agility | Common move | Attacks on you this turn do a quarter of their damage. Outside a fight, a fall never hurts you. |  | Cat Fall | changes the skill of this name |
| Take the High Ground | Agility | Common move | For the rest of the fight, your attacks have 15 more chances in 100 to succeed. | once a fight | Mobility | changes the skill of this name |

### MF7.S5 Talents

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Half Right | Intellect | Uncommon talent | When you fail a roll to know or find out something, you still learn two things: one is true and one is false. You are not told which. |  | Dubious Knowledge |  |
| Win the Room | Presence | Uncommon talent | When you persuade one person, everyone else in the room who was listening takes it the same way. | once a day | Group Impression |  |
| Knows Someone | Presence | Rare talent | In any town, you know someone. Say who they are and how you met: they can get you one meeting, one piece of news or one hiding place. | once a week | Connections, Hobnobber |  |
| Battle Medic | Intellect | Uncommon talent | In a fight, heal yourself or your companion for 25 % of full HP as your move, with no roll and no mana. | once a fight | Battle Medicine |  |
| Cutting Words | Presence | Uncommon talent | On top of your move, insult a foe that understands you. On the next turn it can't guard, and it attacks you and nobody else. | once a fight | Bon Mot |  |
| Second Target | Any | Uncommon talent | When an attack skill fails on its foe, it does 1 hit to another foe instead. | once a fight, needs two foes | Bouncing Spell |  |
| Push Your Luck | Resolve | Uncommon talent | Use a skill you would have to wait for. 1 time in 4 it burns out: you can't use it again until a full rest. |  | Inventor |  |
| Know the Outcome | Intellect | Rare talent | Before you choose your move, see what your next roll will be. Then choose what to use it on. | once a fight | Investigator | Hard Breath |
| Make a Weakness | Intellect | Rare talent | Name one of your affinities and a foe. For this fight the foe is weak to it. | once a fight | Thaumaturge | Borrowed Skin |
| Distrust Magic | Resolve | Rare talent | Attacks made with an affinity do a quarter less damage to you. Healing skills heal you a quarter less, your own too. |  | Superstition | Blood Price |
| A Useful Curse | Any | Rare talent | Choose one flaw for good, and get what comes with it. Limp: running away is harder by 20 in 100, and the ground can never knock you over or hold you. Pale eyes: you can't read in daylight, and nothing hides from you in the dark. Loud blood: you can't sneak, and every fight starts with your foes frightened for a turn. |  | Oracle | Unbowed |
| Small Companion | Any | Uncommon talent | A small animal goes with you. It carries one message or looks at one place a day, and it holds one of your Common skills: it can use that skill once a fight on top of your move. | once a fight | Witch | Spite |

### MF7.S6 Joined skills, the first ten

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Blizzard | Frost + Wind | Uncommon ward | For 3 turns each foe's attack misses you 1 time in 2, and a foe that misses can't attack on the next turn. Your own attacks have 15 fewer chances in 100 to succeed while it lasts. | wait 3 turns | Ice Storm |  |
| Scalding Steam | Flame + Water | Uncommon bolt | Every burning foe loses 2 hits, and its fire goes out. Every other foe is blinded for 2 turns. | wait 3 turns | Fog and fire |  |
| Shared Life | Life + Binding | Uncommon bolt | Tie yourself to a foe for 3 turns. Each turn in which you heal, it loses 1 hit. | wait 3 turns | Shield Other |  |
| Carry a Voice | Wind + Song | Uncommon move | In a fight, a foe hears its own name behind it: it turns round and can't attack or guard this turn. Then you take your move as usual. Outside one, talk for a minute with anyone you have met, wherever they are, once a day. | wait 3 turns | Sending |  |
| Peace to the Dead | Light + Death | Uncommon bolt | 1 hit, and 1 more for each foe that has fallen in this fight, up to 2 more. The dead and spirits take 1 more. | wait 3 turns | Undeath to Death |  |
| Wake the Stone | Stone + Life | Uncommon ward | A stone guardian stands up and takes the next attack that gets past your block. If it still stands when you win the fight, you heal 10 % of full HP. Outside a fight, ask a statue one question. | once a fight | Stone to Flesh |  |
| Tornado | Storm + Wind | Uncommon bolt | 1 hit. Everyone is lifted. No foe attacks this turn. On the next, no foe can guard and their attacks do half damage; you can't guard on that turn either. | wait 3 turns | Whirlwind |  |
| Pillar of Fire | Flame + Light | Uncommon bolt | 2 hits that no guard and no resistance can lower. | wait 3 turns | Flame Strike |  |
| Hidden Order | Mind + Binding | Uncommon bolt | 1 hit, and an order the foe does not know it has: its next attack goes at another foe, or at itself if it is alone. Outside a fight, someone does one small, harmless thing when they hear a word you choose. | wait 3 turns | Suggestion |  |
| Black Fire | Flame + Shadow | Uncommon bolt | The foe burns for 3 turns with a fire that gives no light. While it burns, its attacks miss you 1 time in 2. | wait 3 turns | Shadow Evocation |  |

### MF7.S7 Joined skills, the other 21

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Spread the Bleeding | Water + Blood | Uncommon bolt | 1 hit. If the foe was already bleeding, every foe bleeds for 2 turns, this one included, and you heal 3 % of your full HP for each foe that bleeds. | wait 3 turns | Control Blood |  |
| Tie Its Shadow | Binding + Shadow | Uncommon bolt | 1 hit. For the next 3 turns, each turn in which that foe attacks you and attacks cost you HP, it loses 1 hit. | wait 3 turns | Shadow Anchor |  |
| Iron Heart | Iron + Life | Uncommon ward | Block. For 5 turns, this one included, each time you heal, you get as much armour too, 20 % of your full HP at most. A healing spell counts even with no wounds. Armour takes damage before you do. | wait 3 turns | Iron Body |  |
| Ringing Steel | Iron + Song | Uncommon strike | 2 hits, and the blade rings. If you hit with any attack next turn, it does 1 more hit; if you hit again on the turn after, it does 1 more too. A turn with no hit ends it. | wait 3 turns | Skald |  |
| Returning Blade | Iron + Space | Uncommon strike | 2 hits with your thrown weapon. At the end of the next turn it comes back through the foe you choose on that turn: 1 hit. Until then you can't use strikes. | wait 3 turns | Returning Weapon |  |
| Heavy World | Stone + Space | Uncommon ward | Block. For 3 turns, this one included, everything weighs twice as much: no foe can make a heavy attack, and you can't run or use a move. | wait 3 turns | Increased Gravity |  |
| Thunder Underground | Stone + Storm | Uncommon bolt | 1 hit now. At the end of the next turn the ground jumps: every foe that did not guard on that turn is on the ground for the 2 turns after it, and its attacks do half damage. | wait 3 turns | Earthquake |  |
| Grow from the Dead | Growth + Death | Uncommon ward | Block. Heal 8 % of your full HP for each foe that has fallen in this fight. Each counts once. It needs a fallen foe. | needs a fallen foe; wait 3 turns | Plant Growth, Death Knell |  |
| Blood Rose | Growth + Blood | Uncommon bolt | 1 hit. For the next 3 turns, each time that foe attacks you, it loses 1 hit and you heal 4 % of your full HP. | wait 3 turns | Bloodroot |  |
| Dream Pollen | Growth + Mind | Uncommon bolt | 1 hit. Every foe forgets what it was about to do: none attacks or guards this turn, and none makes a heavy attack on the next. | once a fight | Memory Lapse |  |
| Night Hunter | Beast + Shadow | Uncommon strike | 2 hits. If the foe falls, you are hidden at once: foes' attacks do less damage to you until your next hit, and that hit does 1 more. | wait 3 turns | Slayer |  |
| Sun Lion | Beast + Light | Uncommon ward | A lion of light stands in the middle of the fight for 2 turns, this one included, or until it has taken 4 attacks. Every foe attacks it and not you, and each foe that does is blinded on the next turn. | once a fight | Summon Monster |  |
| Pack from Everywhere | Beast + Space | Uncommon ward | Block. Your companion, or a wolf if you have none, comes at the foes from behind: no foe can guard this turn or the next, and at the end of the next turn the foe you choose loses 1 hit. | wait 3 turns | Hunter |  |
| Siren Song | Water + Song | Uncommon bolt | No damage. Every foe that has lost no hit in this fight walks towards you for 3 turns, this one included, and does nothing else. Hurting one wakes that one. | wait 3 turns | Siren's call |  |
| Frozen Blood | Frost + Blood | Uncommon bolt | No damage. It needs a bleeding foe. The bleeding stops, and the foe is held this turn and one more turn for each turn of bleeding it had left, 3 at most. | needs a bleeding foe; wait 3 turns | Boiling Blood, turned round |  |
| Break the Cold Blade | Frost + Iron | Uncommon strike | 2 hits. If the foe was already chilled or held, its weapon breaks: its attacks do a quarter less damage for the rest of the fight. | wait 3 turns | Shatter |  |
| Strike Twice | Storm + Space | Uncommon bolt | 1 hit. The same bolt comes again at the end of the next turn, for 1 hit on the foe you choose on that turn. | wait 3 turns | Lightning Bolt, Blink |  |
| Family Ghost | Blood + Spirit | Uncommon ward | Block. One of your own dead stands with you and takes the next attack that gets past your block. It tells you what the foe that made it is weak to. If nothing is, your next hit on that foe does 1 more. | wait 3 turns | Bloodline, Phantom |  |
| Haunt | Mind + Spirit | Uncommon bolt | No damage at once. For 4 turns, this one included, the foe hears voices: on each turn in which it does not attack you, it loses 1 hit. | wait 3 turns | Haunts |  |
| Fire Dance | Flame + Song | Uncommon move | Dance for 5 turns, this one included. Once you have moved, attacked and guarded, in any order and one a turn, every foe loses 2 hits and the dance ends. This move counts as moving. You stay in the fight. While you dance, attacks on you do 20 % more damage. | wait 3 turns | Irresistible Dance |  |
| Voices in the Wind | Wind + Spirit | Uncommon ward | Block, and the dead tell you what every foe will do on the next 2 turns: attacks on you do 30 % less damage on those turns. Outside a fight, once a day, hear what was said where you stand in the last day. | wait 3 turns | Whispering Wind |  |

### MF7.S8 Rares, first half

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Breathe Fire | Flame | Rare bolt | Roll first. Then choose: 3 hits on one foe, or 1 hit on every foe and each burns for 2 turns. | wait 4 turns | Dragon's Breath | Tinder |
| Body of Fire | Flame | Rare ward | For 3 turns you are fire: whoever attacks you burns, and so does each foe you hit. After the first turn you can't guard, and nothing heals you. Outside a fight, nothing can hold you for a minute. | once a fight | Elemental Body | Salamander |
| Whiteout | Frost | Rare ward | For 3 turns nobody can see. Each foe's attack goes at you or another foe by chance, and a foe hit this way loses 1 hit; a foe alone misses 1 time in 2. Yours go at a foe chosen by chance. | once a fight | Ice Storm | Rime Wall |
| Pull Them Under | Water | Rare bolt | For 3 turns, one more foe a turn is pulled in. A foe inside can't attack and can't be hurt. When it ends, each foe inside loses 2 hits. | once a fight | Vortex |  |
| Ride the Lightning | Storm | Rare move | You become the bolt and pass through every foe, with no roll: each that isn't guarding loses 1 hit. No attack reaches you this turn. | once a fight | Lightning Arc | Blood Lightning |
| Wandering Lightning | Storm | Rare bolt | Three balls of lightning float in the fight. At the end of each turn each does 1 hit to a foe chosen by chance and is gone 1 time in 2. | once a fight | Ball Lightning | Spark Imp |
| Take the Air | Wind | Rare bolt | The foe can't breathe for 3 turns. First its attacks are weaker, then it is on the ground, then it loses 3 hits. If it hurts you on a turn you don't guard, it can breathe again. | once a fight | Suffocation | Stolen Footing |
| Turn to Stone | Stone | Rare bolt | 1 hit. The foe turns to stone over 3 turns: it can't run, then can't guard, then its attacks do half damage, and then it is a statue and out of the fight. Life can turn it back. An elite stops at half damage. | once a day | Flesh to Stone | Menhir |
| Arm the Room | Iron | Rare ward | For the fight, the weapon of every foe that fell or was disarmed gets up and fights for you: 1 hit a turn, however many there are, and each takes one attack for you, once. | once a fight | Animate Objects | Levy |
| Wall of Blades | Iron | Rare ward | For 3 turns, blades turn between you and them. Each foe that attacks loses 1 hit, but not on a later turn in which you guard. Each attack of yours costs you 8 % of full HP. | once a fight | Blade Barrier | Glyph |
| Wake the Trees | Growth | Rare ward | Outdoors only. For 3 turns the trees take your side. Each turn you choose what they do: hold one foe, take one attack, or do 1 hit, never the same twice in a row. | once a day | Animate Plants | Briarling |
| Cage of Thorns | Growth | Rare bolt | 1 hit. The foe is in a cage for 4 turns. Each turn it means to attack, it waits instead 1 time in 2, and you see it first. Each attack costs it 2 hits. | once a fight | Liveoak, Wall of Thorns | Bloodroot |
| Trample | Beast | Rare strike | Run through them all: every foe that is not guarding loses 1 hit and is on the ground, and a guarding foe can't guard on the next turn. | wait 5 turns | Strong Jaw, Stampede | Gnaw |
| Take Its Shape | Beast | Rare ward | Become something you have beaten, for one fight or one hour. Foes of an affinity it resists do half damage to you, those of one it is weak to a quarter more, and its own kind leaves you alone until you attack one. | once a day | Monstrous Physique | Wear Its Face |

### MF7.S9 Rares, second half

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| See All | Light | Rare sense | For an hour you see through every lie, disguise, illusion and hidden door near you. For that hour you can't tell a lie yourself. In a fight it reads every foe, and you still make your move. | once a day | True Seeing | Witness |
| End All Curses | Light | Rare mend | Everything bad that magic put on you or on someone you touch ends, and you learn who put it there. In a fight it is for you, ends Exhausted and Strained, and heals too. | once a day | Break Enchantment | Inquest |
| Its Worst Fear | Shadow | Rare bolt | The foe fights something only it can see for 3 turns, and not you. Each turn it loses 1 hit, or 1 time in 3 it sees that nothing is there and is free. | once a fight | Phantasmal Killer |  |
| Call Them Back | Life | Rare mend | Someone who died in the last minute lives, with an injury of 7 days. You are Exhausted. In a fight it is for a companion who is down: they get up with 1 hit. | once a week | Breath of Life |  |
| Touch of the Grave | Death | Rare bolt | The foe is left with 1 hit. An elite loses half the hits it has left, rounded up. It never kills. | once a fight | Harm | Open Earth |
| Take Control | Mind | Rare bolt | A foe that is not an elite fights on your side until the fight ends: 1 hit a turn. Then it runs, and it may come back for you. An elite makes one attack at whom you choose, for 2 hits. | once a day | Dominate Person | Thousand Futures |
| Turn Them on Each Other | Song | Rare bolt | For 3 turns each foe that attacks goes at the foe next to it 1 time in 2, for 1 hit. One that is alone does nothing 1 time in 2. | once a fight | Song of Discord | Second Voice |
| Set a Task | Binding | Rare bind | Someone you have beaten today, or who agrees, must do one thing you name, within a week. While they put it off they grow weak. They know it was you. In a fight it only holds. | one at a time; wait 4 turns | Geas | Witch's Ring |
| Nothing Gets Through | Space | Rare wall | For 2 turns nothing passes between you and your foes, either way. Heal, talk, or leave with no roll. | once a fight | Wall of Force | Tear |
| Pull the Strings | Blood | Rare bolt | A bleeding foe attacks whom you choose, itself too, for 2 hits, or falls. It costs you 10 % of full HP when it works. | wait 3 turns | Boneshaker | Crimson Spear |
| Call an Ancestor | Spirit | Rare ward | One of your dead comes for the fight. Choose who: the soldier does 1 hit every third turn, the healer heals you 4 % a turn, the liar makes 1 attack in 4 miss. | once a fight | Spiritual Ally |  |
| Send It Home | Spirit | Rare bolt | A foe of Death or Spirit leaves at once; an elite loses half its hits. A living foe loses 1 hit and its spirit steps out: it can't act on the next turn. | once a fight | Dismissal |  |

### MF7.S11 Plays for a mix

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Set Them Off | Any | Uncommon bolt | 1 hit. Then every mark your skills have left on every foe goes off and is gone: each foe loses 1 hit for each different affinity among its marks, up to 3. | needs two affinities; wait 4 turns | Runesmith |  |
| Moving Spark | Any | Uncommon talent | A spark sits in one of your affinities. While it is there, you can use one skill of that affinity that you would have to wait for. Then the spark moves to another of your affinities, and you choose which. | needs two affinities; three times a fight | Exemplar |  |
| Three in a Row | Any | Rare talent | Use a skill of a different affinity on each of three turns in a row. The third one gets its best result, with no roll. | needs three affinities; once a fight | Kineticist |  |

### MF7.S12 Joined skills, six more pairs

| Name | Of | Kind | What it does | Limit | Idea from | Replaces |
|---|---|---|---|---|---|---|
| Rust Rain | Iron + Water | Uncommon bolt | 1 hit, and it rains rust for 3 turns, this one included. No foe can guard, and on each of those turns in which a foe attacks you, its attacks do 10 % less damage for the rest of the fight, 50 % at most. | wait 3 turns | Rain of Rust |  |
| Buried in Sand | Wind + Stone | Uncommon ward | Block. For 4 turns, this one included, each turn a foe attacks you it is covered in more sand. The second time, it is buried: it can't attack for 2 turns. | wait 3 turns | Desert Wind, Shifting Sand |  |
| Same Thought | Beast + Mind | Uncommon ward | Block. For the next 2 turns your companion, or a wolf if you have none, does what you do. If your attack makes a foe lose a hit, that foe loses 1 more. If you guard, it takes one attack for you. If you heal, you heal 4 % more. | wait 3 turns | Act Together |  |
| Four Seasons | Growth + Spirit | Uncommon ward | Block. For 4 turns, this one included, choose a season each turn, each one once. Spring: heal 6 % of full HP. Summer: one foe loses 1 hit. Autumn: no foe can guard. Winter: no foe attacks. With none chosen, the first one left comes. | once a fight | Turn the Wheel of Seasons |  |
| Circling Crows | Beast + Death | Uncommon bolt | 1 hit. Crows circle for 3 turns, this one included. At the end of each turn, the foe with the fewest hits left loses 1 hit. Each foe that falls keeps them there 1 turn longer. | wait 3 turns | Mosquito Swarm |  |
| Half Light | Light + Shadow | Uncommon ward | Block. The next 4 turns are light and dark by turns, light first. In a light turn your attack does 1 more hit. In a dark turn no attack reaches you, and you can't attack. | once a fight | Touch of the Moon |  |

## No longer offered on the affinity rules

| Name | Why | Slice |
|---|---|---|
| Speak with Beasts | Ask an Animal does it, with a roll and rules | S1 |
| Beast Speech | Ask an Animal does it, with a roll and rules | S1 |
| Speak with the Dead | Question the Dead does it, with a roll and rules | S1 |
| Last Words | Question the Dead does it, with a roll and rules | S1 |
| Sense Sickness | Diagnose does it, with a roll and rules | S1 |
| Blood Trail | Track by Blood does it, with a roll and rules | S1 |
| Thick Pelt | the same rule as Hackles, in the same affinity | S1 |
| Vigil | the same rule as Conviction, in the same affinity | S1 |
| Lamp Oil | only burns a foe, as Cinder Shot does | S1 |
| Flashpoint | the same rule as Wildfire | S1 |
| Smoke Out | Smoke Burst blinds everyone, and can be learned much earlier | S1 |
| Ember Cloak | Ember Mantle burns whoever strikes, already at Common | S1 |
| Crown of Sparks | Static Skin shocks whoever strikes, already at Common | S1 |
| Snap | the same rule as Discharge | S1 |
| Arc Flash | the same rule as Skyfall | S1 |
| Ball Bearings | Groundswell does it, and throwing everyone down is Stone's | S1 |
| Skyhunter | a helper that does 1 hit a turn, one of 13 | S1 |
| Wind Twin | a helper that does 1 hit a turn, one of 13 | S1 |
| Rockfall | Falls on the first to strike, as four others do | S1 |
| Breach | the same rule as Split, on another condition | S1 |
| Iron Ring | Volley fills Iron's place for a lasting field | S1 |
| Breaking Word | only a longer Wrench, paid in HP | S1 |
| Forlorn Hope | only a bigger number, paid in HP | S1 |
| Halo | a bigger number, and Blinding Shield burns whoever strikes already at Common | S1 |
| Verdict | the same rule as Lance of Dawn | S1 |
| Penance | the same rule as Lance of Dawn, on another condition | S1 |
| Herald | a helper that does 1 hit a turn, one of 13 | S1 |
| Kindred | Call a Wolf does it better, already at Common | S1 |
| Dragged Down | falls on the first to strike, as four others do | S1 |
| Cave In | the same rule as Singularity | S1 |
| Kaleidoscope | the same rule as Labyrinth | S1 |
| Blood Echo | a helper that does 1 hit a turn, one of 13 | S1 |
| Speak with Plants | Ask a Tree does it, with a roll and rules | S1 |
| Bird's Eye | Scout Bird does it, with a roll and rules | S1 |
| Hex Bolt | the same curse as Hex | S1 |
| Kiss of the Forge | replaced by Smoke Burst | S2 |
| Ratchet | replaced by Call Lightning | S2 |
| Mire | replaced by Step into Stone | S2 |
| Inscribe | replaced by Razor Edge | S2 |
| Dazzle | replaced by Mark with Light | S3 |
| Whisper in the Dark | replaced by Unseen by One | S3 |
| Hush | replaced by Do No Harm | S3 |
| Wither | replaced by Final Mercy | S3 |
| Daydream | replaced by Move by Thought | S3 |
| Counter-Melody | replaced by Big Finish | S3 |
| Vertigo | replaced by Hidden Room | S3 |
| Hot Blood | replaced by Boil the Blood | S3 |
| Hard Breath | replaced by Know the Outcome | S5 |
| Borrowed Skin | replaced by Make a Weakness | S5 |
| Blood Price | replaced by Distrust Magic | S5 |
| Unbowed | replaced by A Useful Curse | S5 |
| Spite | replaced by Small Companion | S5 |
| Ready Hands | same rule as Opening Spark | S5 |
| Lasting Mark | same rule as Long Hold | S5 |
| Tinder | replaced by Breathe Fire | S8 |
| Salamander | replaced by Body of Fire | S8 |
| Rime Wall | replaced by Whiteout | S8 |
| Blood Lightning | replaced by Ride the Lightning | S8 |
| Spark Imp | replaced by Wandering Lightning | S8 |
| Stolen Footing | replaced by Take the Air | S8 |
| Menhir | replaced by Turn to Stone | S8 |
| Levy | replaced by Arm the Room | S8 |
| Glyph | replaced by Wall of Blades | S8 |
| Briarling | replaced by Wake the Trees | S8 |
| Bloodroot | replaced by Cage of Thorns | S8 |
| Gnaw | replaced by Trample | S8 |
| Wear Its Face | replaced by Take Its Shape | S8 |
| Witness | replaced by See All | S9 |
| Inquest | replaced by End All Curses | S9 |
| Open Earth | replaced by Touch of the Grave | S9 |
| Thousand Futures | replaced by Take Control | S9 |
| Second Voice | replaced by Turn Them on Each Other | S9 |
| Witch's Ring | replaced by Set a Task | S9 |
| Tear | replaced by Nothing Gets Through | S9 |
| Crimson Spear | replaced by Pull the Strings | S9 |

## Later

The 203 ideas marked `later` in the map are the pool for the next batch, among them the Commander's orders, the Summoner's shared life and the skill feats of the highest levels.

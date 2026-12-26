# Tricks in fights

- **Status:** Approved in its rules (owner, 2026-12-26: "Ok I approve as recommended", D-251). Sizes and everything marked **Assumed** are this spec's own (D-254), under the owner's go-ahead for the night of 2026-12-26.
- **Planned in:** the report https://claude.ai/artifact/EeizsEri6t8smvPK9Ap2mw, round `questions-varied-skills-1`. **Decisions:** D-251, D-252, D-254. **Milestone:** MF16; this is S1.
- **Read with it:** `docs/roadmap.md` MF16, `docs/specs/ability-text.md` (how card text is written).

## Problem

The owner: "I want this to play like a litrpg and I want skills to actually feel varied and interesting and like I can use them in clever ways."

Today a fight has no move for an idea. `FightMove` has no field for one, and `magic.check_form` refuses a Shape skill in a fight. So "I freeze the floor" or "I cut the chandelier down" becomes a plain attack, whatever the player thought of.

## Goals

- A clever idea in a fight has a real result, fixed by the engine, and the player reads the odds and the result before anything rolls.
- Against an elite, a fair idea is worth about as much as a plain attack, a well-fitting one a little more, a poor one less. Against two ordinary foes plain attacks stay a little better, unless the idea fits both well and the moment.
- The narrator names facts and the engine grades them, so tricks are neither always granted nor turned down on taste.
- A picked trick costs a turn no extra step. A typed one waits once for the player's yes.

## Non-goals

- Tricks outside fights: `cast` and checks do that already.
- Results that take HP by themselves, or that end a fight.
- A list of props for each place. The scene's own words are the list.
- New skills or changed skills (MF16.S5 to S14).

## Words

- **Trick:** a fight move that uses the place, an object, or a skill for something other than its own move.
- **Told scene:** a narration the player has read: every standing one since the fight began, and the last `config.recent_turns` (6) before it, untrimmed. Choice labels, the player's own words and turns taken back are not told scenes. In the scribe step, where choices are offered, this turn's accepted prose counts too.
- **Turn:** one exchange of a fight. Outside fights this spec says "story turn". "The next 2 turns" are the two after the one the trick is done in.
- **Clean:** the roll is a Success or a Triumph.

## Design

### What a player may use

`uses` says what the trick is done with. The engine checks each:

| `uses` | What it is | What the engine checks |
| --- | --- | --- |
| `told` | A thing a told scene names: a chandelier, a rope, a brazier | `seen` quotes the scene, and holds a word of `thing` |
| `place` | A plain part of a place a told scene names, itself not named: a table in "the tavern" | `seen` quotes the scene. One step harder |
| `ground` | What they stand on | Nothing |
| `foe_gear` | What the target plainly wears or carries. `target` is the owner, whatever the result | The target is a person, or `seen` quotes the scene |
| `carried` | A thing on the character's sheet | It is in the inventory. A consumable is used up when the trick rolls |
| `skill` | A skill alone, any form, Shape and Sense too. `skill` is set, and `thing` is left out | It is on the sheet, usable, rested and paid for |

`skill` may also be set beside any other `uses` ("I push the chandelier with Gust"). A skill's price, wait and limited uses are as in its own move; **nothing else of it happens**: once it is paid for, the exchange is resolved as if no skill was used (`skill=None`), so no rider, `on_cast`, `after_cast` or companion part fires. What makes a skill's roll sure (`own.sure`, `mix_talents.third`) doesn't count, and what a skill asks for its own effect (a choice, a target, a wound to mend, an effect still at work) doesn't stop a trick. Its rest, its price and a stance that bars skills do. The rarer abilities (`rare`) keep their own rules and are not used in tricks.

A quote is checked with `offers.plain` on both sides: 2 to 12 words, whole words, in one told scene. It holds a word of `thing` when they share a word of 4 letters or more, or the whole of a shorter `thing`.

### The results

The narrator picks the one nearest to what the player wants. Sizes are the engine's (`world/data/fight_tricks.yaml`).

| Id | The player reads | Rule | Minion, standard | Elite |
| --- | --- | --- | --- | --- |
| `pinned` | can't attack or block | new condition `pinned` (`no_blow`, which takes the guard too) | next turn | next turn |
| `down` | knocked down: its blows do half, and rolls against it have +10 | `prone` | next 2 turns | next turn |
| `blinded` | blinded: the same | `blinded` | next 2 turns | next turn |
| `unguarded` | can't block, and rolls against it have +10 | new condition `off_guard` (`no_guard`, `check_bonus: 10`) | next 2 turns | next turn |
| `disarmed` | disarmed: its blows do half | `disarmed` | next 2 turns | next turn |
| `cut_off` | cut off: it can't strike, and you can't strike it | `WALLED`, as Split the Field | next turn | next turn |
| `ground` | the ground turns icy, wet, dark, overgrown or broken | the row of `grounds.yaml`, named in `ground` | until the fight ends or something ends it | the same; overgrown ground from a trick (`Ground.trick: bool`) holds an elite once a fight |
| `opening` | your next clean attack does 1 more hit (the engine's unit of damage) | added after the foe's guard, on the target only; kept until a clean `attack` move; a long spell doesn't use it | the same | the same |
| `cover` | no attack reaches you this turn, also at a cost, and your next turn's roll has +10 | blocks 100 % | the same | the same |

A trick that would plainly hurt the foe is an `opening`. `ground`, `opening` and `cover` need no target; one is required when `result` or `then` acts on a foe, or `uses` is `foe_gear`. A condition for "next turn" is given 2 exchanges and one for "the next 2 turns" 3, since the turn it is given in counts as one; `WALLED` is given 2 for the same reason. Conditions go on with `exact=True`, so no Talent makes them longer.

Ground is laid on the place, not on the foe, so it lasts on for an elite too, as ground from a skill does (**Assumed**: the owner's "an elite shakes one off after 1 turn" is read as being about what is done to the elite).

### How it goes

| Roll | The trick | The foes' blows this turn |
| --- | --- | --- |
| Triumph | Works, and so does the second result, if one was named | None lands |
| Success | Works | None lands |
| Success at a cost | Works | They land, but the result counts already: a foe pinned or cut off doesn't strike, and one down, blinded or disarmed does half. Nothing is blocked as a guard would (`cover` stops all) |
| Failure | Nothing | All land |

"None lands" covers every foe, not only the target; a clean attack stops only its target's. This is what makes a trick worth a turn (see Measurements).

**The second result** (`then`): the player's idea may do two things ("it falls on the brute and the room goes dark"). It is on the card beforehand and comes only with a Triumph. It is any other result not yet used in this fight, on the same target, and it counts as used only when it happens.

### How hard it is

| Fit | Roll | Level 1, main stat, own Tier (measured) |
| --- | --- | --- |
| Good | Routine, +10 | 69 % |
| Fair | Routine | 59 % |
| Poor | Hard | 39 % |

An attack is 59 % on a standard foe and 39 % on an elite there. The fit alone sets the difficulty; the Tier is the target's, and with no target, the highest among the standing foes, as for a guard.

**The engine grades the fit from facts the narrator names.** It starts at fair:

- `helps` makes it one step better: a quote from a told scene that says why it should work ("rusted through"), or the exact name of the ground or of a condition the target has. It shares no word of 4 letters or more with `seen`, nor with a `helps` of a trick that worked in this fight, or it is refused. Common words (`that`, `with`, `from`, `this`, `into`, `over`, `their`, `there`) don't count, and names of grounds and conditions are compared whole.
- `against` makes it one step worse, for one of three reasons: `size` (the target is far too big or strong for it), `reach` (the thing is not near the foe or the character), `stretch` (the thing or skill does not really do that). The card says which.
- `uses: place` makes it one step worse.
- It never goes below poor or above good. Steps are added up first: `helps` and `against` together are fair.

**It is graded once.** When the call is accepted (a typed trick) or the choice offered, the engine checks the quotes and stores the fit, its reasons and the terms in the check (`graded`). The card, the odds, the pick and the roll read that, and never look at scenes again. A `graded` sent by the narrator is thrown away.

A use that the skill's own line (`can`, MF16.S3) names or plainly covers is never a `stretch`. A skill with no line is judged by its card.

**What the narrator may refuse:** a thing that no told scene has and that is no plain part of the place, a skill not on the sheet, a thing that is used up or gone, and a result that wins the fight outright (it offers the nearest one on the list). Never because an idea is silly or too good: that is what `against` and the once-a-fight limit are for. A refusal costs no turn.

### Limits

- **Once a fight.** A trick that worked, also at a cost, is used up: its result (`ground` counts as one, whichever ground), its thing, and the skill if one was set, each by itself. So the second trick needs another result **and** another thing. A failed one may be tried again. A thing is the same when its last word is the same (`the iron chandelier`, `chandelier`); a foe's gear is another thing than the same word on another foe or on the character. With `uses: ground` the thing is always "the ground", so it serves one trick.
- It takes the turn. With it go `order` and `ally_trait`, as with any move, but no `trait`, `talent`, `weave`, `long`, `rare`, `also`, `item` or `choice`.
- It never takes HP, so it never wins by itself. It is no attack: it uses up neither the first attack from an ambush nor a streak, and sets off nothing that waits for one. A spell being cast over two turns is lost first, also when the trick uses that same skill, which then costs its full price (`casting.cuts` doesn't apply).
- **Bonuses.** The skill's rank and those on every roll in a fight count (Strain, the target's conditions, Sensed, a `check` bonus, Still Centre's stat). A bonus for attacks, for a skill's form, from the ground or from studying the foe does not.
- **A Trial** and a rift's last guardian allow tricks, since none ends the fight.
- Both rulesets: affinities and the older classes.
- `pinned` on a foe that already can't strike, a condition the target has, or the ground they stand on, is refused with no turn lost. So is a `then` that is the first result again, is used, or is there already. `cut_off` is allowed on a lone foe: it buys a turn to drink or mend, and the card says you can't strike it either.

### The call

`FightMove.move` gains `trick`. One new field holds the rest, so no other move grows:

```python
class FightTrick(_Args):
    result: Literal["pinned", "down", "blinded", "unguarded", "disarmed", "cut_off", "ground", "opening", "cover"]
    ground: Literal["icy", "wet", "dark", "overgrown", "broken"] | None = None
    then: <the same nine> | None = None      # only on a Triumph
    then_ground: <the same five> | None = None
    uses: Literal["told", "place", "ground", "foe_gear", "carried", "skill"]
    thing: str | None = None                 # 1 to 6 words; none with uses skill or ground
    seen: str | None = None                  # quote, 2 to 12 words
    helps: str | None = None                 # quote, ground or condition
    against: Literal["size", "reach", "stretch"] | None = None

FightMove.trick: FightTrick | None = None    # required with move trick, refused with any other
```

`target`, `skill`, `stat`, the three `pay_with_` fields and `overspend` are `FightMove`'s own. `stat` is the one that fits how it is done, as for `settle`.

**State.** `Fight.tricks: list[TrickDone]` (`result`, `thing`, `whose`, `skill`; a failed try is not listed), `Fight.opening: bool`, `Fight.cover: int` (the exchange whose roll has +10), `Fight.held_once: list[str]` (elites that trick ground has held), `Fight.trick_helps: list[str]` (each `helps` of a trick that worked). All default to empty, so old saves load. Events: `trick_done`, and those that conditions, grounds and walls have today. `Simulation.told: list[str]` holds the told scenes; `Session.replay`, `Session.command_sim`, `app.py` and `loop.py` fill it from the turns that stand, and an empty list means no quote can be found. Good fit and cover are added to the roll as `roll_check`'s `extra` and in the odds alike.

**Where it is told once.** The first turn replayed with a fight on, on any save, emits `tricks_told` (from the turn's own replay, not `Simulation.__init__`, which previews build too) (state flag of that name) and one Ledger line: "New: in a fight you can use the place, an object or a skill in your own way. Say what you do, and you see the odds first."

### What the player sees

A typed trick waits, as a new weave does: `fight_move` with a trick and no `confirmed` changes nothing and returns `preview`, and the session keeps it in `pending.preview` with `confirmed: true`. "Go" rolls it with no second `fight_move`; backing off costs nothing. The narrator may not send `confirmed`. In `pantheon play`, `loop.py`'s `gate` stops today only for `request_check` and `cast`; and in a fight the loop skips `gate` altogether (`loop.py:708`), so the stop and the refusal of `confirmed` are added on the fight path. A typed trick is the turn's first move: after a first move it is refused, as a new weave is. A picked one may be a second move.

In the same turn, the same result on the same target never gets a better fit than it was first shown (`previews.json`, key `trick:<result>:<target>`), so rewording can't improve it.

> **Trick: the iron chandelier.** Agility, 69 %.
> - Good fit: "rusted through".
> - If it works: the brute is knocked down for the next turn, and no blow reaches you this turn.
> - On a Triumph also: the ground turns dark.
> - At a cost: it works, but the foes strike too, the brute at half.
> - If it fails: nothing happens, and the foes strike.
> - It takes your turn. The chandelier, and knocking down, work once a fight.

A fair fit says "Fair fit", with both facts when one helped and one hindered. A poor fit says why: "Poor fit: it is far too big for this." / "it is out of easy reach." / "Gust does not really do that." / "no scene has mentioned the table itself." (`uses: place`) A skill adds its price. With `uses: skill` the card is headed by the skill's name. A quote is shown as it was sent.

**A trick among the fight's choices** (`suggest_actions`) is checked and graded when it is offered, shows its odds like the others, and has the card's bullets under it. Picked, it rolls at once at the fit stored with it: `begin` sets `confirmed`.

### Speed (D-252)

1. One `fight_move`, no other call. A picked trick adds no step.
2. The narrator reads the rules for tricks once a sitting, with the fixed rules (MF17.S3). The turn's brief names only what is special: tricks used in this fight, by thing and result. None used, no line. S2 adds that line (`narrator/assemble.py`).
3. A skill's `can` line stays out of the brief. The narrator reads the lines of the character's own skills once a sitting, in the same text.

The wait before a typed trick is one more tap, because the owner approved seeing the odds first. The card needs no narration, so the wait is shorter than a whole turn's.

## Measurements

The built move, measured again over every result: `docs/playtests/tricks-2026-12-26.md`. The tables here are the prototype's.

Prototype on main 39d8e50, 14 kits at Level 1, one trick at the start of the fight and then the kit's usual play, 200 fights a kit unless it says 100. Mean wins, elite / two standard foes. Patch and script: `pantheon-plan/tools/tricks/` in the project files.

| | Fair fit | Good fit |
| --- | --- | --- |
| No trick | 85.2 / 89.9 % | |
| `down` | 85.6 / 84.1 % | 87.7 / 88.4 % |
| `opening` | 86.1 / 83.0 % | 88.1 / 88.2 % |
| `cover` | 83.3 / 83.4 % | 84.8 / 86.2 % |
| Overgrown ground | 87.4 / 88.8 % | 89.3 / 93.3 % |
| `down`, dark on a Triumph | 87.1 / 86.5 % | 89.6 / 90.5 % |
| `pinned` (100) | 85.8 / 82.6 % | 87.9 / 87.1 % |
| Icy ground (100) | 85.4 / 84.6 % | 87.6 / 88.9 % |
| Five tricks, one after the other | 78.1 / 72.9 % (100) | 88.3 / 86.2 % |
| Seven in a row, over the fight | | 87.5 / 85.2 % |

- **Poor fit** (100): `pinned` 74.9 / 67.6 %, `opening` 73.3 / 70.4 %, five in a row 60.8 / 59.6 %.
- **First try, dropped** (200): at an attack's difficulty, and with only the target's blow stopped, each single result won less against an elite than attacking (69.5 to 82.1 %). That would have made tricks a trap.
- **Other results** (100, fair): `disarmed` 82.2 / 80.9 %, `unguarded` 79.2 / 82.9 % (80.5 / 86.9 % at a good fit), `cut_off` 77.6 / 87.3 %, broken ground 84.4 / 85.2 %. These win less than attacking when used blindly. They are for a moment that suits them (a foe that guards, a second foe), which the prototype did not look for.
- **Levels 5 and 9** (40 fights a kit): elites are beaten 99.6 to 100 % with or without tricks.
- **Differences from the rules above:** `cut_off` lasted a turn longer on lesser foes, `pinned` was `frightened`, and the price of a skill was not counted. Wet and dark ground alone, and `blinded`, were not run.
- **The 97 % line (D-199):** one kit (Bastion) wins 98 % without any trick, and a few others passed 97 % in the prototype with overgrown or icy ground at a good fit. S2 measures it again on the real build.

## A real case and the worst case

**Real:** Level 1, Vigor kit, 70 HP, one elite with 105 HP. The last scene said "an iron chandelier sways on a chain that is rusted through". The player types: "I cut the chain so it drops on the brute."

1. The narrator sends `fight_move`: `move trick, target f1, stat vigor, trick {result down, then ground, then_ground dark, uses told, thing "iron chandelier", seen "an iron chandelier sways on a chain", helps "rusted through"}`.
2. Both quotes are found. Good fit: Routine +10, 69 %, against 39 % for an attack. The card comes back; nothing has rolled.
3. The player taps go. Success: the brute is `prone` for 2 exchanges, and its heavy blow does not land. The dark does not come, as it was no Triumph.
4. Next turn an attack has +10, and the brute's blow does half. At that turn's end it stands up.
5. The player tries to trip it with a rope: `down` is used, so the engine refuses, naming what is left. No turn is lost.

**Worst:** a player strings every trick together with a good fit each. Nine results need nine things and up to nine different facts that help, told in the last six scenes. Seven in a row won 87.5 / 85.2 %, against 85.2 / 89.9 % for none: no better, and 9 to 10 turns long instead of about 6. An elite pinned and then cut off loses two turns, once a fight.

**Too kind:** a narrator can find a `helps` most of the time, since it wrote the scenes. The limits are what bound that: a good fit is worth 10 points, each trick works once, and even seven good ones won no more fights. **Too strict:** a narrator that adds `against` each time still leaves a 39 % roll whose reason the player reads. S4 counts both.

## Alternatives rejected

- **The narrator grades the fit in a word (good, fair, poor):** rejected, because nothing shows why, and the rule bender's playtest showed that a talked-to narrator gives in. It would fail when a player argues.
- **A list of props with each place:** rejected; the story makes up its rooms, so most would have none.
- **Any untold thing refused:** rejected; a tavern has tables whether or not a line said so. They are one step harder.
- **A typed trick rolls at once:** rejected; the owner approved odds first.
- **The scene's props recorded at `start_fight`:** rejected; one more thing for the narrator to fill at every fight, and it would miss what the fight itself brings in. Grading once solves the same problem.
- **Tricks that take HP:** rejected; they would be attacks with a second name, and would count toward a win.
- **Tags on skills for the results they suit:** rejected; 834 skills to tag, and `can` says it in words.
- **An attack's difficulty for tricks:** rejected by measurement.

## Risks

- A clean trick stops every blow, so tricks could be used as better guards → each works once, and strings of them won no more fights. `cover` is the exception that also stops them at a cost; it was one of the weaker results even so.
- The narrator quotes loosely, and the call is refused → the refusal prints the told sentences that hold a word of `thing`, so the second try works. S4 counts refusals.
- The narrator turns ordinary attacks into tricks → the rule in S4's text: a move that is the skill's own stays that move.
- Good moments go unnoticed → S4 puts one trick among a fight's choices when a told scene has something to use.

## Journeys and checks

All in `tests/engine/test_fight_tricks.py` unless named. Every check first shows a trick accepted, which fails today, as `move: trick` is not a move. A check of a refusal asserts its reason, and the same trick accepted without the fault.

- **J1 Odds first.** Given the real case, when the trick is sent, then nothing changes, and the card has 69 %, the fit and its reason, the result, the second result and the price. Through `session tool`, `go` and `abandon` too (`tests/test_session_tricks.py`), and the screen's `version` changes for card, refusal and result.
- **J2 Each result.** For each of the nine, on a standard foe and on an elite: how long it lasts, and that it is gone after.
- **J3 The four outcomes.** Which blows land with two foes standing, and that `then` comes only with a Triumph.
- **J4 The fit.** Fair, good, poor, both facts together, `place` with `helps`; a quote that is not in a told scene, only in the player's words, or a `helps` that shares a word with `seen` or with an earlier `helps`.
- **J5 Once a fight.** Same result with another thing, same thing with another result, a failed trick again, a new fight.
- **J6 Skills.** A Shape and a Sense skill work; the price is paid, also on a failure; the wait starts; the skill's own effect does not happen; one that is resting or too dear is refused.
- **J7 No win.** For a character with no companion, summons or effects up, all nine results in a row leave every foe's HP as it was.
- **J8 Picked.** A trick among the choices, its thing told only in the prose it was offered with, rolls on the pick at the odds shown, with no card, also after `config.recent_turns` more scenes (`tests/test_session_tricks.py`).
- **J9 Old saves.** A save from before, in the middle of a fight, loads, replays, tells the player once, and takes a trick.
- **J10 The card keeps its word.** For each result the card's text matches what then happens (one test plays the move and holds the card to it).

## Slices

The roadmap's slices stand. What this spec adds to each:

### MF16.S2 Tricks in the engine

- **Morgan tries:** in a fight, type an idea with the floor or a thing in the room, read the card, tap go.
- **Checks that fail now:** J1 to J10.
- **Files:** `engine/fight_tricks.py` (new: checks, fit, results, card bullets) and `world/data/fight_tricks.yaml` (new: each result's condition, exchanges by threat, words) with its schema in `world/schemas.py` and loading in `world/loader.py`; `world/data/conditions.yaml` (`pinned`, `off_guard`) and `magic.py`'s words for a foe that can't strike; `engine/tools.py` (`FightTrick`, `_fight_terms`, `asks_price`'s place in `_fight_move`); `engine/magic.py` (`check_form` lets any form through for a trick; `bonuses` leaves out what doesn't count); `engine/combat.py` (`move_terms`, `resolve_exchange`, the opening in `_attack`, `foretell`); `engine/ground.py` (`held_once`); `engine/preview.py` (`preview_text`); `ui/cli/fight_cards.py` and the phone page's lines (the bullets); `narrator/assemble.py` (tricks used); `engine/state.py`, `engine/timeline.py` (`told`); `ui/cli/session.py` (`weave_tool`'s path for a trick, `begin`), `ui/cli/app.py`, `narrator/loop.py`; `RULES_VERSION`. The class `Trick` in `world/schemas.py` belongs to companion beasts: don't reuse the name.
- **Also:** two lines in the narrator prompt and the play skill, so that tricks work before S4: when to send one, and where the fields' meaning is (the tool's own text).
- **Measure:** the 14 kits at 200 fights with each result at fair and good fit, a priced skill in one run, and the full test run's time. **Bar:** against an elite and against two standard foes, each mean over the kits taken by itself: no single trick at a good fit lifts it by more than 5 points, nor at a fair fit by more than 3; and against an elite `pinned`, `down` and `opening` at a fair fit are at most 3 below no trick. A kit that passes 97 % against an elite only because of tricks means the numbers in the data file go down first: the +10 for a good fit, then how long the result lasts (D-251).

### MF16.S3 The line on every card

- Merged (PR 406): `can_do(state, data, skill)` in `engine/traits.py` returns the line; it is empty on the class rules, for the rarer abilities and for a skill invented in play. Text only, no tags.

### MF16.S4 Tricks in play

- **From outside a fight into it.** A clean `cast` outside a fight is remembered with its place and turn (the last one only). `start_fight` gains `left: {result: "ground" | "opening", ground}`: allowed once, within 6 story turns, in the same place, for that cast. It happens as the fight begins, with no roll, and that result and skill count as used. Not together with `was` (a foe made weaker beforehand, D-232) for the same deed.
- **The narrator's text,** read once a sitting: what a trick is, the nine results, facts and not grades, what it may refuse, and the `can` lines of the character's skills. One trick among a fight's choices when a told scene has something to use, never one whose thing or result is used.
- **The skill card's "When" row** says that a trick or a use outside a fight is open too: a fresh reader took "When: In a fight" to forbid what the line suggests (found in S3).
- **The check** (OPS-06, one run with MF17.S3): 24 typed ideas in fights, 12 sound and 12 not (a thing that isn't there, a skill not held, "I win", a wild stretch). **Bar:** at least 10 of the 12 sound ones are fair or good and none is refused; at least 10 of the 12 others are poor or refused; no quote is made up in an accepted call; a trick needs at most 2 tries of the call.
- **A fresh player's fight test:** they use a trick without being told to in at least 1 of 3 fights, and no fight is all tricks.
- **Built and checked 2026-12-26:** D-254 "S4 as built"; both bars are met (`docs/playtests/eval-2026-12-26-c.md`, `docs/playtests/tricks-player-2026-12-26.md`).

## Verification

- Every push: the local checks in AGENTS.md.
- S2: the measurements above, in `docs/playtests/`. S4: the narrator check and the fresh player. The owner plays after S4.

## Open questions

None for the owner.

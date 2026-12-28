# Written stories: how one starts, holds its place and ends (MF11.S1)

- **Status:** Approved in what D-234 settles (owner, 2026-12-25, round `review-adventures-1`). What this file adds is marked **(assumed)** and follows from it. Built: S2, S3 and the first story on them, S4 (D-236 "S2 as built", "S3 as built", "S4 as built"). S5a changed R2, R3, R6, R12, R14 and R16 after a playtest (D-236 "S5a as built"); the lines here say how it is now. S5d changed R6 and R12 and added `foes` after the second playtest (D-236 "S5d as built"). S6 changed R12 and added `since.<step>` (D-236 "S6 as built"). S7 is two stories more and changed no rule (D-236 "S7 as built"). S8b added stories with several meetings, in a spec of their own (D-263 "S8b as built"). S8c is the first of them (D-263 "S8c as built").
- **Decision:** D-236. **Why these rules:** D-234 and `docs/research/2026-12-25-adventure-ideas.md`. **Extends:** `docs/specs/branching.md`. **Amends:** D-135 (2) and (4), D-144 (2) and (4), D-145 (1), D-148 and D-225 (1), as D-236 lists.
- Safe for the owner to read: no story is told here. Numbers are first guesses, kept in data.

**Terms.** A **story** is one file in `world/arcs/` (an arc). A **step** is one of its beats. A **way** is one of the choices that close a step (`ways` in the file). The **sheet** is the hidden truth of a story: who did what, who knows it. A **truth** is one thing the character can find out, and a **clue** one of the three things that show it. An **ending** is how it closes. A story is **near** when it may start, **running** once the player says yes, then **ended** or **left** (the player let it go). A step is **open** when it can be played now. A thread **rests** when three menus in a row offered it in vain (D-225).

## Problem

There is one written story, and no tester could finish it.

- **It waits for dates.** Its steps open from day 2 to day 22. The three testers' saves now stand at day 7, 15 and 19, after 132, 254 and 215 turns.
- **It asks nobody.** It simply comes due, over whatever the player is doing: "like the game tugging my sleeve about homework at the best bit".
- **The narrator sees one line of it at a time,** so it makes up its own culprit.
- **A step needs a passed roll or a won fight,** though talking and looking never roll. A choice alone counts for nothing.
- **It looks finished when it isn't, and pays nothing.** After step 2 of 6 one tester read "Story done": "nothing in my hand".

## Goals

- A story starts from a place, a level or a deed, and only when the player says yes. No is free.
- A player who follows it can finish it, with no fight and no date to wait for. Every way of playing it, failure too, comes to an ending.
- While one runs, no other written story asks for attention.
- The narrator knows the truth from the first turn, and the player never sees it before the story shows it.
- The end pays, and something in the world has visibly changed.
- Saves that hold the toll story go on from where they are.

## Non-goals

- The stories themselves, and the narrator's new voice (D-235).
- Anything only a later story needs: see "Room left".
- Other kinds of threads: hooks, jobs, vows, grudges and companions keep their rules.

## How it plays

1. **Near.** The engine sees that a story may start here. The narrator lets somebody bring it up in a scene, once.
2. **The question.** A card, in the box that offers of company use: the story's name, one line on what is asked, how long it is, and that it can be let go at any time. **Take it up** or **Not now**. Playing on without answering is "not now".
3. **Running.** One or more steps are open. The player does what they like; when their choice settles a step, it closes and the next opens at once. Truths they find stand in the Journal.
4. **Left alone.** Its thread is offered on three menus, then rests, as today. After 40 turns in which the story did not move, the same box asks: **Go on** or **Let it go**. Playing on without answering is "go on", and it asks again only after another 40. It never ends behind the player's back. The player can also say at any time that they are done with it, and gets the same box.
5. **The end.** When no step is open, the story ends. The next scene tells how, and below it stands a card with what the character did, what it paid and what changed (S5a).

## Rules

### Starting
- **R1** Near needs all of these: the start's condition holds; a yes would open at least one step; no story runs, nor waits for its end to be told; turn 15 or later; 15 turns since the last story ended or was let go. It never comes in a fight, a rift, a Trial, while Downed, or while another offer or an Oath waits for an answer.
- **R2** If several fit, the engine takes the first that was never refused, in the order the files load, then the one refused longest ago. A refused story, also the only one, comes back after 60 turns at the soonest; one that ended or was let go never does. No dice **(assumed)**. A story stays the one near while its condition holds. When the character leaves, it is no longer near; that is no refusal, and it can be near again on their return. The turns it was near before count on then (S5a).
- **R3** A near story presses nobody. If its card has not been opened 8 turns after it came near, it becomes the way back, before hooks and clocks. Passed over on three menus (D-225), it counts as refused, so it never blocks another story **(assumed)**.
- **R4** Only the player answers, on the card. A card left unanswered lapses after their next turn: the first question as "not now", the later one as "go on". Nothing is ever let go by silence. A refused story changes nothing: no Standing, no clock, no rumour **(assumed; amends D-135 (2) and (4) and D-148)**.

### Holding its place
- **R5** One story runs at a time. One with several meetings steps aside between them, so that others may run then (S8b, `docs/specs/woven-stories.md`).
- **R6** While it runs and does not rest, these wait: word of a written person or a past character, a rival scene, the next step of a companion's story, the next step of a hunt. The story rests as a whole, not step by step, and a step that closes or a truth that is found wakes it. It never rests while the character is in its place: one that its endings change, or a place inside it, but not the town where it is asked for (S5a). Until the character has reached its place once, or found or settled anything in it, it takes eight menus, not three, before it rests: they are on the road to it (S5d). Threads that are already open stay as they are, and a rival scene already being played can still be recorded. Turn counts go on, so what waited comes soon after.
- **R7** An open step leads the way back, as a due beat does today.

### Closing a step
- **R8** Every step says in `proof` what closes it as done:
  - `choice` (the usual): a check that did not fail this turn, a won fight, **or the player's own words**. For the last, the narrator quotes in `chosen` the piece of the player's move that settled it, and the engine finds it there word for word, capitals and punctuation aside. At least three words, or the whole move if it is shorter. A picked approach counts, since its label is the move; an engine line in brackets never does. Which way the words mean is the narrator's judgement, as it is today with a roll.
  - `roll`: a check that did not fail or a won fight, as today.
  - `happens`: the narrator records it once the scene took place. It has no ways, needs no proof and cannot fail.
  - Only `choice` takes `chosen`; `roll` refuses it, and with `happens` it is ignored (S13).
- **R9** Words don't undo a failed roll: if every check this turn failed, `chosen` is refused, unless the narrator says in `other_roll` that the roll was about something else than this step (S13).
- **R10** One step a turn, done or failed, and never on the turn it opened. The turn that narrates the yes only opens the first. A failed step needs no proof, as today.
- **R11** A step pays no XP by itself, with a roll or without: its rolls and fights already pay. The ending does pay, and a story can reach it on choices alone; that is the point (a clever or peaceful way counts). What bounds it: the player's own words, one step a turn, a story once in a run, 15 turns between two **(accepted; J13 measures it)**.

### Ending
- **R12** After each close the engine opens every step whose condition now holds. If then none is open, and none is only waiting for turns to pass (S6), the story ends, with the first ending in the file whose condition holds. The last ending has no condition. So a story cannot get stuck, whatever failed. The next scene tells the end: it is not told in a fight, a Trial, while Downed, or by a scene the engine wrote, and until then the story still stands in the Journal and R6 still holds (S5a). A story with a later meeting left steps aside instead of ending (S8b, `docs/specs/woven-stories.md` W1). When the scene that tells the end comes to a moment the player gave their word to be at, it may stop there once (`hold_end`): the player plays that moment, and the next scene tells the end and pays (S5d). An ending reads a clock itself, never the flag a full clock sets, because that flag comes later in the same turn.
- **A step can come by itself (S6).** Its `when` may read `since.<step>`: the turns since that step of the same story closed. While a step only waits for turns the story does not end, keeps its hold (R6) and can still be let go; the narrator is told which step comes and in how many scenes, and nothing else is offered as the way back.
- **One evening (S13).** With `one_evening: true` in the file, and the character at the story's place, sleep and passing days wait for the steps that come by themselves: the next one comes on at once, a `happens` step is played first, and no time passes. Never for a choice.
- An open step expires only if it says so. Otherwise a running story waits for the player, where D-135 (4) let every ignored step happen without them **(assumed)**.
- **R13** "Let it go" ends it with its `left` effects. They change the world; they pay nothing. A player who says they are done is heard at any time: in a fight, while Downed or while another card is open the word is kept, the Ledger says so, and the card opens as soon as it can (S12). Letting go has a short card of its own.
- **R14** An ending pays once, with the scene that tells it, on top of what a roll paid; neither that turn nor the one in which the story ended pays thread XP (D-226, S5a). That scene is given every line of the card below it and agrees with them (S12). Each ending names its own pay in data; the engine knows no good or bad. The guide for the writer: a good ending pays a milestone and a thing or a title, a bad one a major alone; in a one-sitting story a major with the thing, and a minor **(assumed; sized again after MF9.S5)**. Today a minor is 69 XP, a major 161 and a milestone 403 at Tier 1. A title already held is left out.
- **R15** An ending changes a place for good: one line that the narrator is given whenever the character is in that town. With several, the newest three.

### The sheet
- **R16** The narrator has the whole sheet from the moment the story is near until its end is told. At most 450 words with its people **(assumed)**, about 700 tokens (estimate).
- **R17** What play has already told wins over the sheet. The narrator bends the sheet to fit, never the past.
- **R18** The player may read these keys only: `name`, `length`, `offer`, a truth's `shown`, a way's `after`, an ending's `shown` and `place`, and what a `rumour` or `hook` effect says, as today. No other text of a story reaches the page, the Ledger, the save, a log, an error message or a test's output; ids do. The narrator writes summaries, people's roles and hooks from what the character knows, because the player reads those.

### Truths
- **R19** Each truth lists three clues. The narrator records the truth when the character has seen or heard it in a scene, with one of them or in another way, in a fight too, from the yes until the end. What earlier play already showed may be recorded without playing it again. It never waits for a roll. One is recorded once, two a turn at most.
- **R20** The Journal shows the truth in one written line. It shows no count and no blanks, so nobody can tell how many are left **(assumed)**.
- **R21** A way can need truths: "name the culprit" needs to know who. The engine refuses it until then, and tells the narrator the truth's id only.

## What a story writes

```yaml
id: test_mill
name: The Test Mill            # The player reads it on the card.
region: ford_reaches
length: about one sitting      # On the card, in words.
offer: The miller wants to know who stops the wheel at night.   # On the card: what is asked, no spoiler.
start:
  when: town == "cinder_ford" and steps >= 3
  asks: The miller's girl looks for somebody who isn't afraid of the dark.   # For the narrator: who asks, and how.
sheet: The miller stops the wheel himself, so that his brother can cross the race unseen.
people:                        # Seven at most, no two names alike. A name from regions.yaml means that person.
  - {name: Test Miller, role: miller, knows: all of it, wants: to keep his brother free, voice: short and gruff}
foes:                          # Those the story itself brings to a fight (S5d). They count towards the sheet's words.
  - called: [brakeman, mill hand]   # A foe whose name or creature holds one of these is one of them.
    who: the miller's two mill hands
    fights: whoever stops the wheel
    won: You beat the mill hands.                      # S16: for the card at the end, once the first of them fell
    lost: You lost a fight against the mill hands.     # or once the character lost to them
    # creature: hound          # What it is; left out for people.
    strength:                  # From this level on: all that come together, the strongest first.
      1: {elite: 1, minion: 1}
      6: {standard_up: 1, minion: 1}   # `_up` is one Tier above the character.
truths:
  - id: who
    shown: The miller stops the wheel himself.                # The Journal's line.
    clues: [flour on the brake, the girl saw him, he says so if asked kindly]
beats:
  - id: test_wheel
    when: ""                   # Empty: open from the start.
    brief: The wheel stops again, and someone runs.
    proof: choice
    ways:
      - {id: tell, text: tell the girl the truth, needs: [who], after: You told her what her father does.}
      - {id: hush, text: say it was the river, after: You blamed the river.}
endings:
  - id: told
    when: way.test_wheel == "tell"
    effects: {flags: {story.test_told: true}}
    shown: The girl runs the wheel now.
    place: {id: cinder_ford, text: The mill runs at night with a girl at the brake.}
    pays: {xp: major, item: healing_tonic}                    # xp, and an item or a title, or neither.
  - id: hushed
    effects: {flags: {story.test_hushed: true}}
    shown: The wheel still stops some nights.
    place: {id: cinder_ford, text: The mill wheel stops some nights and nobody asks.}
    pays: {xp: minor}
left:
  effects: {flags: {story.test_left: true}, rumour: The mill at Cinder Ford has shut.}
```

`on_done`, `on_failed`, `on_missed`, `expires` and a way's `effects` stay as they are. S2's loader reads and checks every key above, so a file is written once; the engine starts to act on `truths`, `needs`, `place` and `pays` in S3.

**What the loader refuses:** `day` in a start or a step; a `when` in a step or an ending that reads anything but these: this story's own beats, ways and truths, a flag that this file itself sets, a clock, a Standing, and in a step `since.<step>`, only as `>= 1` to `>= 10` and never under a `not` (S6), so that every wait ends; no `start`, `sheet`, `left` or bare last ending; a bare ending that is not last; an unknown truth, item, title or place; a truth without three clues; a way without `after`; a way with `needs` on a step where every way has one; `proof: happens` with ways; a sheet with its people and foes over 450 words; foes called like others in the story, with no strength for level 1, or more than a fight holds; more than seven people, or a new one with a name the game already uses. Errors name ids, never text.

**What the writer promises, and the reviewer agent checks** (the rest of the eleven rules in the research note): every step has a way without a fight, and a fight for who wants one; no truth is behind a roll; whoever the story would have fight stands under `foes`, strong enough to be a danger (measured, D-236 "S5d measured"); failure goes somewhere; the endings differ by what the player did; each names a place that changed; **a line the card shows (a way's `after`, a foe's `won` and `lost`, an ending's `shown` and `place`) names only what that way or ending itself settles, never a detail the player could have settled otherwise in play, and never a truth they may not have found (S12)**; a slot for the character's own debt, flaw or origin; no lost parent, clerk with a ledger or forged letter; warm and funny, with real losses. `expires` is only for a day that somebody in the story tells the character.

**What the engine does with it:** decides when it may start, asks, opens and closes steps, keeps the truths, picks the ending, pays. **What the narrator does:** plays the people, says when a truth was shown or a choice was made, and nothing about pay.

## Design

- **Data:** `Arc` gains the keys above (`Start`, `StoryPerson`, `Ending`, `Left`; `Truth` in S3), `Beat` gains `proof`, `BeatWay` gains `after` and `needs` (S3). All arcs must have a `start`: the dated kind goes away, and `tests/fixtures/arcs/` changes with it. The tests in `test_m4_arcs.py` and `test_m4_first_arc.py` that pin dates and the ignored story are rewritten to these rules, one for one, since D-236 changes what they pin; none is only deleted. Numbers in `world/data/stories.yaml`: `first_turn: 15, gap_turns: 15, again_turns: 60, unasked_turns: 8, quiet_turns: 40`.
- **The condition language** gains `town`: the board town the character is in or inside of, also before any travel (`jobs.town_of`), because `place` is empty until the first journey. It also gains `steps`, the engine's own count of Levels or, for the Unwritten, Renown steps (`GameState.steps`); `level` stays 0 for them, so a story must not ask for it. In S3 `truth.<id>`, true once found. `engine/due.py` and `world/arcs.py` each keep a list of allowed paths; both new paths go in both.
- **State:** `GameState.story: StoryRun | None` (`id`, `turn`, `moved` the turn it last moved, `opened` {step: turn}, `closed` {step: turn} (S6), `truths`), `story_near` (`id`, `turn`, `waits`, `waited`), `story_waited: dict[str, int]` (turns near before it passed), `story_offer` (`id`, `turn`, `leave: bool`), `stories: dict[str, StoryPast]` (`result` refused, ended or left, `ending`, empty when an old save was already over, `turn`, `paid`, and `truths` until it is paid). In S3 `place_changes: dict[str, list[str]]`, as `<story>.<ending>` ids, never text. All default empty, so old saves load.
- **Events:** `story_near`, `story_waits` (it becomes the way back), `story_passed {story, waited}` (no longer near), `story_offered {story, leave}`, `story_refused {story, reason: refused | lapsed}`, `story_begun {story, adopted}`, `story_kept` (the player chose to go on), `story_ended {story, ending, left}`; S3 adds `truth_found {story, truth, way}` and `story_paid`, S5a `way_woken {thread}`. Steps keep `beat_due` and `beat_recorded`; `beat_due` gains `turn`, which fills `opened`, and is written again for a step that an old save had due. A step is open when it is in `opened` and not in `beats`.
- **`engine/stories.py`** (new) holds starting, offering, `holds`, ending and the narrator's lines. `arcs.py` keeps steps and effects.
  - `stories.settle(sim, story=True)` runs just before `threads.settle` in both loops (`narrator/loop.py`, `Session.commit`), and in `commit_commands` with `story=False`. In order: adopt an old save; lapse an old offer; open steps (this moves `mark_beats_due` out of `due.mark_due`); end the story if none is open; look for a near one; ask about a quiet one, if no other offer waits. `pantheon play` has its own `_commit_commands` (`ui/cli/app.py`), which calls it too. With `story=False` only the first and the third: a week that lets the last step expire leaves the end to the next turn, so an ending always comes with a scene. "Let it go" is the one end outside a turn, and pays nothing. Nothing happens in a fight, while Downed or after death.
  - `moved` is set by yes, a closed step, a found truth, "go on", and `way_taken` on its thread.
  - The thread's id is `story:<id>`, for the near and the running story alike, in place of `beat:<id>`; `wayback._home` gives it the story's region. `story_near` and a closed step clear its rest. An old menu's `beat:` thread is simply no longer due.
  - `holds(state)`, for R6, is asked in `written._hear`, `past.settle`, the assembler's list of rival scenes (not `rival.due_scene`), `own_story.go_on` and before `rare_finds._open_step`. Not in `written._first_steps`: that step follows a meeting that already took place.
  - `arcs.due_beats` lists the running story's open steps only. `weeks.warnings` walks `data.arcs` itself today and must use `due_beats`.
- **An open card** stays answerable until it lapses, also when the character has left or a fight has begun: yes counts, and `story_passed` waits for it. When a story ends, an open `leave` card goes with it.
- **Tools:** `offer_story {story, leave: bool = false}`: for the near story once somebody has asked, or with `leave` when the player says they are done, in a fight too (S12). It opens the card and is refused while another offer, an Oath offer or a clash waits; `beasts.offer`, `vows`, `companion.offer` and `home.offer` each list the offers that block them and gain this one. `record_beat` gains `chosen`. S3 adds `find_truth {truth, clue}`, where `clue` is 1 to 3, or 0 for another way to it; the number is kept only so that a playtest can count. A Trial's list of allowed tools (`trials.OPEN_TOOLS`) stays as it is, so all of these are refused during one.
- **The card:** choices `story:yes` and `story:no` through `offer_choices`, `offer_terms`, `settle_offer` and `_offer_command`, and the step `session story yes|no`; `pantheon play` gets it from the same list. With `leave`, yes means go on and no means let go. Yes returns the line for the next turn: "[I take up <name>. Narrate the moment.]", and letting go "[I let <name> go. Narrate the moment.]". "Not now" and "go on" spend no turn. The Table page draws these rows already; its filter in `choices` (`companion|housemate|beast`) gains `story`.
- **What the narrator reads** is in the due material, not in the prompt, so this work and the new voice (D-235) hardly touch the same text. On a `leave` card nothing changes in it. When no step is open any more, it says that the scene after this one tells the end. Once it has ended, and until it is paid, it names the ending, its `shown` line and the thing or title it gives, so the next scene tells them. While the character is in the story's place or has found a truth, an open `happens` step says that its scene has most likely been played (S5a). Near: the story's name, `asks`, the sheet and "bring it up once; then `offer_story`; never answer for the player". Running: the sheet, the steps closed and how, the open steps with their ways and proof, R17, R18, and in S3 the truths with their clues, found and not. The prompt, the play skill and the scribe step get the tool names and one line: a step closes when the player has chosen, not when the scene leans that way.
- **Ledger lines:** "Story begun: <name>", "<name> moves on" for a done step, "<name> takes a bad turn" for a failed one, "Story over: <name>." with the ending's `shown` line. A story let go says "You let <name> go", in the Ledger and under the finished threads, and has no end card. "Story done" goes away.
- **Journal (S3):** the running story at the top of the threads: its name, its `offer` line and the truths found. "Where you left off" lists it first. After the end the truths go, and the name with the ending's `shown` line stays under the finished threads.
- **End card (S3):** the name; the `after` line of each way taken, in order; the ending's `shown` line; the pay; the place that changed. It waits below the last scene, like the Trial's, until the player's next move; `pantheon play` prints the same lines. A failed step adds no line.
- **Pay (S3):** `stories.settle` pays through `gain_xp` and the pack or the titles' own queue. On the first turn after S3's update, a past story with an `ending` and `paid` false is paid, gets its place change and shows its card, also one adopted from an old save. One with an empty `ending` never is.
- `RULES_VERSION` goes up in each slice.

## The toll story's repair

- **Start:** `town == "cinder_ford" and steps >= 3`, in place of day 2. The owner asked for "early" (D-148). The testers were Level 3 at turns 5 to 15.
- **Steps:** the first is open from the start, and each other opens when the one before it closes, however it closed. No dates, no `expires`. One keeps the clock condition it has today.
- **Endings and `left`:** their conditions and effects would give the story away, so they stand in `docs/research/spoilers/toll-story-repair.md`, kept from the owner like the story itself. S2 writes them and the sheet as a `canon:` change; a reviewer agent checks it. S3 adds the truths, where a step turns on one.
- **Saying no** changes nothing. Before, a player who ignored it brought the war closer (D-135 (2)). The Toll War's clock still moves with the seasons and by the player's deeds.

### Old saves

The first row that fits counts, once, on the first commit after the update:

| The save has | Then |
|---|---|
| nothing of the story | nothing to do |
| a step closed, missed or come due, and no step that could open now or is still due | the story is over: no ending, no pay, no question |
| a step closed as done or failed | it is running (`adopted`), with no question, from the first step that can open |
| steps only come due or missed | it has not started and is asked like any other; what was missed stays missed |

**Checked with a throwaway probe** (`/mnt/project-files/pantheon-plan/tools/story-groundwork/probe.py`, on `main` at fdb0d64), using the real condition code:

| Save | Day | Steps closed | Open today | Open after the repair |
|---|---|---|---|---|
| To Tier 2 | 15 | 1, 2, 3 | none until day 16 | step 4 |
| Fighter | 7 | 1 | step 2 | step 2 |
| Numbers | 19 | 1, 2 done, 3 missed | step 4 | step 4 |
| The owner's `main` | 0 (turn 22, Level 4) | none | none | asked in its next turns |

None of the owner's four games on the `saves` branch holds a step yet; all are on day 0. The probe also walked every order of outcomes through the repaired toll chain and through three made-up shapes (three steps in a row, two at once and then one, a single step): each path ended.

**Worst case, traced:** the story is taken up and every step fails. A step may then never open; the story still ends, with an ending that fits, in the same turn. The step-by-step trace is in the same spoiler file.

**Why 40 quiet turns:** from due to closed, the testers' steps took 3, 5, 17, 17, 22 and 36 turns, so 40 is beyond every step that was still being played. At about 17 a step the toll story is some 100 turns long (estimate), and its card says it is a long one.

## Room left

| Later story | What this already gives | What its slice adds |
|---|---|---|
| Mystery (S4) | sheet, truths, ways that need them, a choice of endings | nothing planned |
| Evening (S6) | several steps open at once, `happens` for what the evening brings | **built:** `since.<step>` in place of the planned `story.turns`, and R12 waits for a step that only waits for turns |
| Short stories (S7) | one to three steps, `length`, smaller pay | nothing planned |
| Villain (S8) | endings, `holds`, conditions on level and place | **the rules are built (S8b)**, `docs/specs/woven-stories.md` (D-263): between its meetings other stories may run, and R12 waits. So is the story (S8c) |
| Strange rift (S9) | sheet, truths, a choice of endings | **built** (S9b the rules, S9c the story), and kept from the owner (D-264) |
| Heist (S10) | ways that need truths | what MF2.S5 and S6 build |
| Own past (later) | the start condition | paths for origin, debt and flaw |

## Journeys and checks

Tests use made-up stories from `tests/fixtures/arcs/`, never the real text. Each "nothing happens" is tested beside the case where it does happen, so it can fail.

**S2**
- **J1** At a place and level the story is near with no day passed; after `offer_story` the card shows; yes opens the first step, no changes nothing but `stories`. `test_d236_starts_from_a_place_and_only_with_a_yes`, `test_d236_no_costs_nothing`.
- **J2** With two stories in reach only one is near; while one runs, none of R6's five opens anything new; when it rests or ends, they do. `test_d236_one_story_at_a_time`, `test_d236_what_waits_while_a_story_runs`.
- **J3** A step closes on the player's own words; not on words they didn't type, on an engine line in brackets, or after only a failed roll, or on the turn the step opened; `happens` closes with no proof. Guard: `roll` closes as today. `test_d236_a_choice_closes_a_step`, `test_d236_words_do_not_undo_a_failed_roll`.
- **J4** Every path through every story in `world/arcs/` and the fixtures ends, with no day passed: a walk over all outcomes, each clock and Standing taken both ways. The walk drives `stories.settle` itself, not a copy of its rules. `test_d236_every_path_ends`. It must stay under 1 second; the probe's plain walk repeats paths, so this one remembers states it has seen.
- **J5** Left alone, it asks at 40 turns, an unanswered card means "go on" and it asks again 40 later; "let it go" runs `left`. `test_d236_a_quiet_story_asks`.
- **J6** The table's four rows, and one whose last step can no longer open, built from events, go on as it says. The builder also loads copies of the three testers' saves and the owner's by hand: each must open what the table's last column says, or a later step if that save has been played on. The output goes in the PR. `test_d236_old_saves`.
- **J7** A planted secret in a fixture's sheet, steps and ways is in the narrator's material, and in no page data, Ledger line, save, log or error. `test_d236_the_sheet_stays_hidden`.
- **J8** The answer to the card changes the screen's `version`, for yes and no, both kinds of card. `test_d236_the_card_unlocks_the_page`.
- **J9** (by the `eval` skill, before the merge, not in CI) A new test scene in `evals/` with a made-up story, five turns: somebody asks and the narrator doesn't answer for the player; a step closes on a choice with no roll, and not before the choice; the secret is in no prose, summary, hook or person's role. The scene format gains a `story` key.

**S3**
- **J10** A truth is recorded with no roll, once, and stands in the Journal; a way that needs it is refused before and allowed after. `test_d236_truths`.
- **J11** Each ending pays what it says, once, also in a turn with a paid roll and with no thread XP; `left` and an old finished story pay nothing; one that ended before S3 is paid once. `test_d236_an_ending_pays_once`.
- **J12** The place that changed is in the material there and nowhere else, also after a save and load. `test_d236_a_place_stays_changed`.
- **J13** The Journal and the end card, on a phone screen, beside the approved mock-up. `scripts/pacing_sim.py` with one story every 100 turns moves the end of Level 10 by less than 5 % (first guess). The densest case, a one-sitting story every 25 turns closed on choices alone, is measured too, and its pay is cut if it beats the same turns spent on fights.

## Slices

### MF11.S2 Stories start, hold and end
- **The owner tries:** the toll story, asked for the first time, in any run at Cinder Ford from Level 3.
- **Does:** R1 to R13, R16 to R18; the toll story's repair without its truths. An ending shows its line in the Ledger; its pay follows in S3. J1 to J9.
- **Files:** `engine/stories.py` (new), `arcs.py`, `due.py`, `wayback.py`, `state.py`, `tools.py`, `weeks.py`, `written.py`, `past.py`, `rival.py`, `own_story.py`, `rare_finds.py`, `beasts.py`, `vows.py`, `companion.py`, `home.py`; `world/arcs.py`, `world/schemas.py`, `world/data/stories.yaml`, `world/arcs/`; `narrator/assemble.py`, `narrator/loop.py`, the prompt and the play skill; `ui/cli/app.py`, `session.py`, the Table page's filter; `scripts/adventure_ideas/probe_arcs.py` goes, since its findings no longer hold.
- **Waits on:** MF8.S10a (PR 326), which changes the same tools, state, loop, prompt and page. The table thread then republishes the page, and play threads restart.

### MF11.S3 Truths, and an ending that pays
- **The owner tries:** the toll story's Journal lines, and its end.
- **Does:** R14, R15, R19 to R21, and the rest of the toll story. J10 to J13.
- **Waits on:** S2; MF9.S5 for the sizes; and an approved mock-up of the Journal's story lines and the end card (`ui-mockups`), which is slice S3a in the roadmap and can be made while S2 is being built.

## Alternatives rejected

- **Yes and no in the story's own words, recorded by the narrator:** no card, but a narrator that answers for the player has happened (LESSONS, narrator: `resolve_dual_offer`).
- **Keep dates, only sooner:** days pass at anything from 5 in 120 turns to 7 in one week card, so any date is too early for one player and too late for another.
- **A step closes when the narrator says so:** simplest, but then nothing ties a lasting change to what the player did.
- **Steps that name the next step:** a dead end is then a writing mistake that shows only in play. R12 cannot have one.
- **End a quiet story by itself:** the engine can't tell a player who is busy inside a story from one who has left it.
- **Send the sheet a piece at a time:** cheaper, and it is how the narrator came to make up its own culprit.

## Risks

- The narrator gives the secret away → R18, J7 for the engine, J9 for the prose, and the mystery's blind playtest (S5).
- It closes a step too early on a stray word → one a turn, the quoted words, and no pay for it; J9 and S5 count how often.
- It never brings the story up → R3, then the way back.
- A card feels like a form in the middle of a story → it is the box that company already uses, once a story. S5 asks the tester nothing, but reads for it.
- "Not now" for long stretches leaves the slot empty → fine: the narrator's own small stories were what testers loved most.

## Running beside other work

- **MF8.S10a (PR 326):** S2 starts after it merges.
- **MF8.S10b, MF9.S5:** touch fights and numbers. S2 can run beside MF9.S5. It shares `tools.py` and `state.py` with S10b, in other places: merge one at a time.
- **The voice (D-235):** both add to `prompts/narrator.md`, the play skill and `evals/`. Don't run its build beside S2; whichever is second runs its own narrator check on the merged prompt.

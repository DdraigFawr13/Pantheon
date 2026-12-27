# SPOILERS: the strange rift's rules (MF11.S9a)

**Kept from the owner, like `world/arcs/` (D-135).** Morgan: please don't read on; the rule itself is the first surprise. It stands here and not in `docs/specs/` for that reason. The story is in `2026-12-27-rift-story.md`.

- **Status:** Approved (owner, 2026-12-27, round `spec-approval-rift-1`), as written: the rule stays hidden, a nudge after a stuck pass (L20), a limit that is told (L21), and no ending where all is well. **S9b, the rules, is built** (2026-12-27), and so is S9c, the story. A fresh reader checked L25 and L26 first and found 12 things; what changed is marked *(S9b)* at L5, L9, L20, L21, L22, L25 and L26. **Decision:** D-264. **Follows:** D-234. **Extends:** `docs/specs/written-stories.md`; R1 to R21 hold unless a rule here says otherwise.
- Until the story is played, nothing the owner reads names the rule: no chat, form, commit, PR title, HANDOFF, roadmap, DECISIONS or LESSONS line.

**Terms.** A **loop story** is a written story that plays inside a rift where the same few hours come again and again. One run through them is a **pass**. The **guests** are the people first introduced inside. The **last stretch** is the end of a pass, its last two scenes. A pass is **over** when its scenes are used up or the character is out of the rift. The passes are **done** when the story says so (`done_when`), or when the last one is over. The **keeper** is the one person inside who remembers. **Guests** never means the keeper.

## Problem

Idea 9 (D-234) is a rift about people. Its hours repeat, only the character remembers, and each time they know more. Nothing in the engine resets people, a story's steps close once, and "two passes without progress will kill your game".

## Goals

- The same hours can be played up to four times. What the character has learned, and what they have suffered, stays; the guests forget.
- No pass is a repeat: each starts somewhere new, skips what is known, or helps a player who is stuck.
- It can't run for ever and can't get stuck: every way of playing it comes to an ending.
- It can be finished without a fight.
- Other rifts, other stories and old saves play exactly as before.

## Non-goals

- Loops anywhere but in a written story. Two loop stories at once. A loop story that is also woven (`woven-stories.md`, D-263).
- Explaining what a rift is. The reason for the loop is a person, never the rift (see the story).
- A new page, card or counter for the player.

## How it plays

1. It is asked for and taken up like any story. The character walks to its place and goes in.
2. The first pass: six scenes. It ends badly as a rule, and then the same hours begin again.
3. From then on the player knows. They use what they learned, try things, and may say "let's wait for the evening" or "let it start again".
4. Someone in there remembers too, and it can be seen that this can't go on for ever.
5. When the player finds a way through the evening, the hours stop repeating. What is left of the story plays without a count, and it ends and pays as usual.
6. If the last pass goes by, the story ends too, with an ending for that.

## Rules

### In and out
- **L1** The rift is part of the story's file. `enter_rift` takes it while that story runs, also once `done_when` holds, and not after it ended. It is named to nobody before the yes: not in the list of rifts a wrong id prints, nor in the lines about rifts near by.
- **L2** Inside, all that holds in a rift today holds: no rest, no travel, no week, no hunt, no word of others. A visit (`trust.py`, `visitor`) is still offered in a rift today; it is refused here. `clear_floor`, `descend` and `close_core` are refused. It has no core and no rift pay; rolls pay XP as usual, fights as in L24. It never counts as a closed rift: `rifts_closed`, `closed_rifts`, vows, jobs and core XP stay untouched.
- **L3** The character can leave at any time outside a fight. A Reckoning takes them out as it does today. If the story is let go while they are inside, they come out with it: `answer` works between turns, so it settles the rift and the guests itself. Once `done_when` holds, letting go ends the story with the first ending that fits, not with `left`: what was achieved stands. When the story ends inside, they come out with the scene that tells the end (`_pay`), or, if a fight broke out in it, when that fight is over.

### Passes
- **L4** Going in begins a pass. A pass has `turns` scenes, counted at the end of each turn with a scene, if the character is inside. Not counted: the turn that enters, and one in which a fight runs or ended. `left` is always the number of scenes after this one. When none is left, the pass is over. If they are still inside, and passes remain, the next begins at once.
- **L5** Leaving the rift ends the pass (the `rift_left` event does, so also when they turn round in the same turn), and coming back begins the next one. Days outside cost nothing. While the character is Downed, in a fight or in a Trial, nothing ends or begins; it is settled after. *(S9b)* Turning round in one turn uses one up, as each way through the door is taken in order. Leaving takes effect at the end of the turn, after `done_when`.
- **L6** The last pass is number `passes`, or the current one from the moment `last_when` holds. It then has at least two scenes left, so that the player can still act. If the character is outside at that moment, the next pass is the last.
- **L7** The passes are done in one of two ways, by one routine, `end_passes`, which closes an open `happens` step as done and records every other open step as missed (an exception to "an open step expires only if it says so"):
  - `done_when` holds. It is looked at before the scene is counted. No scene is counted any more, no pass begins, the guests are free (L12), and the steps whose `when` holds now open. The character may stay, leave and come back until the story ends.
  - The last pass is over. Nothing opens after that, so the story ends in the same turn (R12), and the rift takes nobody in again.
- **L8** `skip_hours {to: evening | again, chosen}`, a tool of the scribe step: the player says they want to skip. After `evening` two scenes are left, the last stretch; `again` lets this pass be over after this scene. `chosen` quotes the player's own words, as R8 does. It takes the place of that turn's count. It is refused in a fight, in the first pass, once the passes are done, and `again` in the last pass. `evening` is refused with two scenes or fewer left.

### What stays and what goes
- **L9** When a pass begins, each guest is again as they were first introduced: their entry is made anew from that event, with the same id and way of talking, and their id leaves every list that remembers what was done with them (persuaded, settled, spared, taken). The keeper is left alone, and so is whoever came in with the character or was known before. Who fell in a fight is there again. *(S9b)* Their current name stays too. Somebody only heard of outside while the story runs is a guest all the same; a person of canon or a written companion is not.
- **L10** HP, mana, stamina, Injuries, conditions, cooldowns, items used, XP, truths and closed steps stay.
- **L11** Nothing goes home from in there but by the ending: inside, no tool call gives an item, coin, story thing or teacher, no thread or vow is opened, no guest is offered as companion, housemate or anything else that lasts. The story's own effects are not touched. This ends when the passes are done. The narrator is told why in one line: it would be gone at the next beginning. What the character uses up, gives away or pays is gone.
- **L12** Until `done_when` holds, a guest is out of reach while the character is outside, as someone `gone` is, but called "still in there"; the keeper too. Every ending, and `left`, says what becomes of them all, the keeper included (`guests: live` or `lost`), and an ending may name one who fares otherwise (`but: {<name>: live}`). Those who live stay in the People list as the last pass left them, in the region of the story's place. The ending's place line says where they are.
- **L13** No foe met inside ever holds a grudge, and nobody takes it in their place.

### Steps
- **L14** Steps close once, as ever, and stay closed in later passes. A plan that fails in a pass is **not** a failed step: the narrator records nothing, and the next pass is the answer. `record_beat` with `failed` is refused in a loop story until the passes are done, but for a step that says `can_fail: true`.
- **L15** Conditions of steps and endings may read `pass`: the number of the current or latest pass, 0 before the first. It is written `pass >= N` or `pass <= N`, N from 1 to `passes`, never under a `not`.
- **L16** The story doesn't end (R12) while its passes are not done, though no step is open. When the first pass is over, however it ended, an open `happens` step closes as done (an exception to R8: the character was there).
- **L17** A beginning pass counts as the story moving (the 40 quiet turns), and as having reached its place (R6).

### Keeping it fresh
- **L18** The brief says which pass it is, how many scenes are left, and what hour it is in there (`hours`), in place of the hour outside. Once the passes are done it is the hour at which they ended, and the narrator moves on from it. At two scenes left it says: the evening comes in this scene; stop where the player must act. At one: play out what they do; it is over after this scene.
- **L19** From the second pass on it says: the guests don't know the character. Tell what the player has already seen in one sentence at most; begin where the player's move begins; never play a scene again unless something in it is new.
- **L20** A pass in which no truth was found and no step closed by the player is a **stuck** one. The first brief of the pass after it carries the first `nudges` line not given yet whose condition holds, and asks the narrator to let it happen in that scene. The first pass counts too, as nobody knows the rule in it. If none is left, there is none. *(S9b)* A `happens` step that closes gets nobody anywhere, so it doesn't count.
- **L21** In the last pass the brief says so, and asks the narrator to let the character know plainly, in its first scene or in the scene after `last_when` came true, that there is no other. While the passes are not done, the first `leave_rift` in the last pass is refused once, with the line that the player must hear this first. *(S9b)* The refusal is over as soon as one scene of the last pass has been told, and there is none once `done_when` holds.

### Fights
- **L22** Inside, `start_fight` takes the story's own foes at their strength (`check_foes` in `stories.py`) and persons. Any other creature, any `kind`, and a foe out of a grudge or a fight left behind, is refused. So is the keeper: they turn the blow back before it lands, and the scene says so. Nobody can kill or carry off the one who holds the story together. A fight that ends does not mark the floor as won. *(S9b)* Nor is a beaten foe there one that a rare skill can keep, raise or befriend later.
- **L23** Nobody in there is a rift's last guardian, so each can be talked down, spared or driven off.
- **L24** Fights can be had again and again, so they pay once. A guest never pays XP or leaves loot. A foe of the story's own pays the first time it falls, and nothing after.

### What settles the evening
- **L25** A way of a `choice` step may carry `at: inside` (recorded only while the character is in there) or `at: evening` (only in the last stretch, in there), and `fell: <foe>` (only once that foe of the story's own has died in this pass; driven off, talked down or fled doesn't count). `record_beat` is refused otherwise, with the reason. So a plan told at noon settles nothing. A foe of the story's own may carry `at: evening` too: `start_fight` takes it only then. *(S9b)* `fell` names a foe by its own `key`, and a loop story has no lead foe. It died when the strongest of that row has 0 HP and was not settled, spared, swept away or a companion's extra foe. The engine closes the open step by that way itself, however the fight ended, so nobody must remember it; such a way needs no truth. Where the character is, and whether it is evening (two scenes left or fewer), is judged as the turn began. Both are only for a step that `done_when` reads.
- **L26** A person of the story may carry `as`: the name they are introduced under while their own is a secret. The engine knows them by either name, for `remembers`, `guests`, `but`, L9 and L22, and the People list shows `as`. `introduce_npc` under the true name is refused until a truth named in `until` is found; from then on the entry is renamed, with the same id. *(S9b)* `as` is only for the one who remembers. The engine knows a story's people by their place in the file, looked at before any other name. Part of the true name is refused as well. Until the truth, sheet, refusals and pages say `as`; `find_truth` renames the entry, and its id stays the one made from `as`. The refusal ends with the story.

## What a story writes

```yaml
loop:
  rift: {name: The Test Stair, text: Steps go down to a yard in the sun., tier: 1}  # Entered at `place`.
  place: open_road
  turns: 6            # 4 to 8.
  passes: 4           # 3 or 4.
  hours: [noon, one o'clock, two o'clock, three o'clock, dusk, nightfall]   # One for each scene.
  again: The clock in the yard strikes noon again.     # The player reads it in the Ledger when a pass begins again.
  done_when: beat.test_dusk == "done"
  last_when: way.test_clock == "smash"                 # May be left out.
  nudges:
    - {when: not truth.who, text: The baker drops the same tray, and the old man picks it up before it falls.}
    - {text: The old man asks what the character would do with one more noon.}
people:
  - {name: Test Oldman, as: the clock man, until: who, remembers: true, ...}   # The keeper; exactly one.
steps:
  - id: test_dusk
    ways:
      - {id: fight, at: evening, fell: test_shade, ...}
endings:
  - {id: out, guests: live, ...}                       # Each ending says it, and so does `left`.
```

**The loader refuses:** `loop` beside `meetings`; numbers outside those ranges; `hours` of another length; no person or two who remember; a `done_when`, `last_when` or nudge that reads anything but the story's own steps, ways, truths, flags and `pass`; a bare nudge that is not the last; `pass` in a story without `loop`; an ending or a `left` without `guests`; `but` with somebody who isn't in `people`; `can_fail`, `remembers`, `guests`, `but`, `at` or `fell` without `loop`; `fell` that names no foe of the story; `as` without `until`, or an `until` that is no truth; a place that no ending changes; `expires` on a step. The text of nudges and hours counts towards the sheet's 450 words.

**The writer promises,** beside the list in `written-stories.md`: a player who learned everything in the first two passes can finish in the next; each truth can be found in any pass; the evening can be met without a fight; `last_when` and the last pass can be seen coming.

## Design

- **The rift** is built from the file as a `Rift` with one floor, no foes and no core, whose id is the story's. `rifts._rift_of` finds it. `state.rift` is set as for any rift, so the readers that keep things out of rifts work as they are.
- **State:** `StoryRun.loop: LoopRun | None`, with `n` (0 before the first), `left`, `done`, `stuck`, `found` (truths and steps in this pass), `nudged: list[int]`, `last: bool`, `felled: list[str]` (own foes dead in this pass), `warned: bool`, `fallen: list[str]` (own foes that have paid) and `guests: dict[str, dict]` (person id to the payload they were introduced with). `Npc.kept_in: str` is the story's id while they are held (L12), and `Npc.away` is new: `gone`, or held while the character is outside. `StoryPast` keeps the loop until the end is paid, since the closing scene still plays inside. All default, so old saves load.
- **Events:** `pass_begun {story, n, left, turn}` resets the guests in the reducer; `pass_counted {story, left}`; `pass_over {story, n, stuck, done}`; `pass_skipped {story, left}`; `guest_met {story, npc}`; `passes_done {story, missed}`; `guests_settled {story, live, but}`.
- **`engine/story_loop.py`** (new) holds the engine side of L1 to L26. `stories.settle` calls it, with a scene only, after `_pay` and before `_open_steps`. In order: note what was found or closed; `last_when` (L6); `done_when` (L7); count the scene; is the pass over; close the `happens` step (L16) or end the passes (L7); begin the next. The view that conditions read is then made anew, since steps and `pass` have changed: `_open_steps`, `to_come` and the choice of the ending all read the new one. R12 is asked last, and not while passes remain.
- **R12's other readers:** `_running_lines` ("No step is open any more") and `offer` ("it ends with this turn anyway") ask the same new question, `story_loop.goes_on(state, data)`.
- **`pass`** joins the paths of the story's own conditions (`stories.settle`'s view, `world/arcs.py`). It is not a path for hooks (`due.py`).
- **The last guardian (L23).** Today the last floor of any rift holds one, worked out in four places: `settle.last_guardian`, `own/shared.py`, `own/adapted_s8.py`, `own/adapted_s9.py`. All use `settle.last_guardian`'s test after this, which is false in a loop story's rift.
- **Also touched:** `rifts.py` (`enter`, `lines`, `check_foes`, `clear_floor`, `descend`), the `fight_ended` reducer (L22), `combat.py` and `loot.py` (L24, with `xp_paid` as for a companion's extra foe), `grudges._form` and `hold`, `trust.known`, `trust.visitor` and `Npc.fate` ("still in there"), every reader of `Npc.gone` that asks whether somebody can be reached (some 25 lines; `grep '\.gone'`), which reads `away` from now on, the item, coin, thread, vow, thing, teacher and offer tools (L11: one helper, `story_loop.nothing_lasts(sim, what)`), `narrator/assemble.py` (the hour, the rift view without tier, floor and foe kinds), `advance_time`'s answer (the hour), `rifts.lines` (no heading when there is no row), `narrator/loop.py` (`skip_hours` offered from the second pass on), `ui/cli/app.py` (the `again` line in the Ledger), the play skill (one line on `skip_hours`).
- **Amends** D-116 (only a floor's kinds fight in a rift) and D-189 (the last floor's foe can't be talked down), for a story's rift only. D-264 says so.
- `RULES_VERSION` goes up.

### Beside the villain (D-263, approved, built first)

- Neither needs the other. Both change `stories.py`, `state.py`, `world/arcs.py` and `due.py`, so they are built one after the other: S8b goes first, so S9b adds the line and test named below.
- While the villain's story is apart, a loop story may run. He can't come back inside a rift (W2). What he does meanwhile (W8) must wait until the character is out: whoever is built second adds that line and its test.
- A foe's `eased` strength (W14) isn't used here.

### Checked on today's engine

A throwaway probe put a one-floor rift with no foes into a new game (`/mnt/project-files/pantheon-plan/tools/story-rift/probe2.py`):

| Asked | Today | So |
|---|---|---|
| rest, travel | refused in a rift | L2 needs nothing new |
| fight a person | refused: not one of the floor's foes | L22 |
| talk a foe down | never: the only floor is the last one | L23 |
| `clear_floor` after a won fight | pays 161 XP and 1,420 cp | L2 refuses it |
| a wrong rift id | the error lists every rift | L1 |
| five hours pass | "about eleven in the morning" is what the narrator reads | L18 |

**When it would be asked** (`probe.py`, eight testers' saves, first free turn in one of the two towns): Level 6 at turn 32 to 75 in the six saves that had one. Two ended before it. Other stories come first, so later in real play.

### Traced: a usual run

| Turn | Scene | Count |
|---|---|---|
| 1, 2 | yes; the walk; down the steps | pass 1, 6 left |
| 3 to 8 | six scenes, evening, it begins again; a truth or two | pass 1 over, pass 2 |
| 9 to 13 | finds the one who remembers, tries something, it fails | `skip_hours` saves one |
| 14 to 17 | knows enough, gathers people, the evening is met | `done_when`, no count |
| 18, 19 | the last step, then the end is told and paid | out |

About 19 turns, two sittings.

### Traced: the worst case

Never finds anything, fights each evening, never skips: 2 + 4 × 6 scenes, and about 4 turns for each of four fights, is 42 turns, then the end. Each stuck pass is followed by a nudge while there are any; the real story has four. HP does not come back inside. Someone who falls comes out at the shrine, and that pass is over. In pass 4 a fall ends the passes: open steps are missed, the story ends outside, the next free scene tells it.

Three edges, traced after the first check. **A fight begins in the last scene of the last pass:** nothing is counted while it runs, nor in the turn it is won, so there is one more scene in which the step can be recorded. **The step that sets `done_when` closes in the scene that uses up the pass:** `done_when` is asked first, so nothing is lost. **`last_when` comes true in the last scene:** two more scenes are left. Someone who leaves in pass 2 and never returns is asked after 40 turns whether to go on, as in any story.

## Journeys and checks

With made-up stories built in the tests as `tests/test_stories_d236.py` does, never the real text, at a real place. Each fails on `main` today only because the loader refuses `loop`, which proves little: so each arm is also seen to fail with its rule taken out (VER-10). Test names stay plain, without the rule in them.

- **J1** Not entered or named before the yes, entered after it, also once `done_when` holds, not after the end; `descend`, `clear_floor` and `close_core` refuse with this rift's own reason. `test_d264_the_way_in`.
- **J2** Six scenes, then the next pass; the turn of entering and turns in a fight aren't counted; leaving, a Reckoning and coming back; days outside cost none; out and in again within one turn. A quiet count that starts again with each pass (L17). `test_d264_the_count`.
- **J3** A guest won over and warm today, one betrayed and one felled are as first met, and can be won over again the same day; the keeper and a companion are not reset; HP, an Injury, a used item and a truth stay. `test_d264_what_stays`.
- **J4** Each thing in L11 is refused inside and allowed outside. `test_d264_nothing_goes_home`.
- **J5** `failed` is refused before the passes are done; `done_when` stops the count, misses what is open and opens what follows; the last pass misses open steps, opens nothing, and an ending follows. The three edges traced above. Let go inside, and ended inside: the character is out and the guests are settled. The one refusal of `leave_rift`. `test_d264_the_last_one`.
- **J6** A stuck pass gives a nudge and one with a truth found gives none; none comes twice. `test_d264_stuck`.
- **J7** `skip_hours` both ways, with and without the player's words, and each refusal. `test_d264_skip`.
- **J8** A person is fought and talked down in there; a creature that isn't the story's is refused; no grudge and no pay for the floor. The keeper can't be fought. A guest felled twice pays nothing, the story's foe once. Beside it, the Stair's last guardian still can't be talked down. `test_d264_fights`.
- **J9** Guests outside: one with a deed, who would visit anybody else, does not; no feat, week or offer names them; after `live` they can be met, after `lost` never. `test_d264_guests_outside`.
- **J10** The walk over every path (J4 of `written-stories.md`) plays loop stories too: each pass used up, left, or done, each truth found or not. It ends every time and stays under 1 second.
- **J11** The narrator's hour is the one in there; the last stretch and the last pass are said. A planted secret in nudges, hours and `loop` reaches no page, Ledger line, log or error. `test_d264_the_brief`.
- **J13** A way with `at` or `fell` is refused at noon, outside, and after a foe was only driven off, and taken when it is true; letting go after `done_when` gives the ending that fits. A person with `as` is the keeper under that name, can't be fought, and gets their own name, with the same id, once the truth is found; the true name reaches no page before it. `test_d264_the_evening`, `test_d264_two_names`.
- **J12** By hand, in the PR: copies of every live and deleted save load the same on old and new code. The states are dumped and compared, new default fields aside. In a test: a save taken inside a pass loads and goes on.

## Slices

### MF11.S9b The rules
**Built 2026-12-27.** The code is right where it differs from "Design" (names of fields and events: `LoopRun` in `engine/state.py`). L1 to L26 and J1 to J13, with made-up stories only. The owner sees nothing new. A fresh narrator plays a throwaway loop story for two passes, as an eval scene with its own `story` (D-236 S3). **Waits on:** S8b.

### MF11.S9c The story
From `2026-12-27-rift-story.md`: its text, its foe measured to what the owner chose for the villain (round `spec-approval-villain-1`): won about 8 times in 10, for about half the HP, a reviewer agent against secret and sealed canon, and fresh narrators for a whole run each, one kindly, one out for trouble, with each count of passes seen at least once. **Waits on:** S9b.

## Alternatives rejected

- **Drop `skip_hours`:** simpler, but then a player who knows what to do must sit through what they know.
- **Steps that open again in each pass:** the engine reads a step's outcome everywhere as final. With L14 no step ever needs it.
- **Only tell the narrator that it repeats:** it forgets who knows what, and would play the same scene again; nothing would end it.
- **Its own state instead of `state.rift`:** some 25 readers keep things out of rifts, and each would need a second test.
- **No limit on passes:** the ending would wait for the player to tire of it.
- **Count hours instead of scenes:** the narrator sets the hours, so it would set the limit.

## Risks

- Repeats bore → L8, L18 to L20, and S9c's plays read for it: no more than one sentence told twice.
- The narrator lets a guest remember → L9's reset empties their entry, and L19 says it each time.
- Four scenes are too few for a slow player → the count is data; S9c's plays measure it.
- A player feels robbed at the last pass → L21 says it twice.

## If the owner chooses otherwise

Not needed: the owner took every recommended answer. Kept for a later change of mind.

- **Wants to know the rule:** tell it in chat in three sentences, then build as written.
- **No time limit:** `passes` may be left out; L6 then needs `last_when`, and the story's price for turning back goes from its text.
- **Help when stuck:** *never* drops L20. *Sooner* gives a nudge in the middle of a pass with nothing found, too.
- **An ending where all is well:** one ending more, in the story file.

# Woven stories: a villain you meet several times (MF11.S8)

- **Status:** Approved (owner, 2026-12-27, round `spec-approval-villain-1`), as recommended and with no veto. **S8b, the rules, is built** (D-263 "S8b as built"), and so is S8c, the story (D-263 "S8c as built").
- **Decision:** D-263. **Follows:** D-234 (a villain met several times, approved 2026-12-25). **Extends:** `docs/specs/written-stories.md`, whose rules (R1 to R21) all hold unless a rule here says otherwise.
- Safe for the owner to read: no story is told here. Its outline is in `docs/research/spoilers/2026-12-27-villain-design.md`, kept from the owner.

**Terms**, beside those of `written-stories.md`. A **woven** story is one with several **meetings**. A meeting is a group of steps played close together. Between two meetings the story is **apart**: under way, but holding nothing back. The **lead foe** is the one person a woven story is about and may end up fighting.

## Problem

The narrator rarely makes a villain worth hating, and the one a tester waited for "went down in one throw and never got a turn" (`docs/research/2026-12-25-adventure-ideas.md`). A villain grows by coming back. Today a written story runs in one piece and holds every other one off until it ends, so it can't come back.

## Goals

- The same villain is met several times over many sittings, with other adventures in between.
- He acts while the character is elsewhere, and what the character did in one meeting shows in the next.
- The last meeting can be won with a fight or without one, and is easier by what was done before.
- Nothing is a cutscene: every meeting holds a choice, and attacking him early is allowed and has its own end.
- The stories already written, and saves in the middle of one, play exactly as before.

## Non-goals

- Two woven stories at once.
- A villain with rules of his own in a fight. He uses the foes' ordinary rules.
- Fighting inside a rift's floors as part of the story. Rifts keep their own foes and rules.
- Changing the rival, grudges or companions.

## How it plays

1. It is asked for and taken up like any other story, once, on the same card.
2. The first meeting plays. The story steps aside when its last step closes, and once that scene is over the Ledger says "<name> goes on later, in <place>." (MF11.S16): other stories, companions and hunts may open again.
3. Some turns later the player hears what he has been up to, as a rumour.
4. When enough turns have passed and the character is in the right town, the next meeting opens by itself: "<name> goes on." There is no new question.
5. After the last meeting the story ends and pays like any other.

If the time has come and the character is somewhere else, the Ledger says once that it is time, and where (MF11.S16).

The Journal keeps it under Threads all the time, with what the character has found out and where it goes on.

## Rules

### Parting and coming back
- **W1** When no step of a running story is open and none only waits for turns, the engine asks whether a later meeting is left. If so, the story goes apart, with the next meeting by number ahead of it. If not, or if its lead foe has fallen (W12), it ends (R12). Parting also takes away an open "go on or let go" card.
- **W2** The story comes back when all of these hold: `apart_turns` have passed since it parted; the meeting's own `when` holds (a place, a level); no other story runs or waits for its end to be told; `back_turns` have passed since the last story ended or was let go; no card or offer waits for an answer; and there is no fight, rift, Trial or Downed character. Only now are the meeting's steps looked at. Those whose `when` holds open, to be closed from the next turn on. If the meeting has none, it is passed over, and the story goes on waiting for the next one's own `when`, with no new `apart_turns`; when none is left, the story ends. A step of an earlier meeting that never opened may still open in a later one.
- **W3** Coming back goes before a new story. One that was only near steps back without being refused, and its turns are kept (`story_passed`, R2).
- **W4** A story that is apart is under way but not running. It can't come near or be offered again. It holds nothing back (R6), is never the way back, never rests and never asks whether to go on. It waits as long as it takes. When it comes back it counts as having just moved, and as on the road to its place, so it takes eight menus before it rests.
- **W5** Other stories may come near, start and run while it is apart, from `back_turns` after the parting. A second woven one may not come near.
- **W6** The player can let it go while it is apart, on the same card, though it has no open step then. That runs `left`, also while another story runs. No answer means go on, as before. Both answers act on the story that the card names, never on the other one.
- **W7** Of the stories that were never refused, a woven one comes near first, because it needs the time. A refused one waits its turn as today (R2).

### What he does meanwhile
- **W8** Each later meeting may list what happens on the way to it. Half of `apart_turns` after the parting, rounded down, the first row whose condition holds takes effect: a rumour, and flags, Standing or a clock if it says so, never a hook. It counts as something the character did not see. It happens with a scene, never between turns. If no row holds then, this gap has none.
- **W9** Steps, endings and those rows may read the ways, truths and outcomes of every earlier meeting, as steps do today, and the flags a row set.

### Looking into him between meetings
- **W10** While the story is apart and no other is near, running or being ended, the narrator still holds its sheet and its truths. The brief says that the villain is away, and that a player who looks for traces finds them. While another story is there, the brief leaves the sheet out and keeps one line (its name, its people, that he is away) and the truths not found yet with their clues. `find_truth` works in both cases.
- **W11** He can't be fought while the story is apart, because he is not there: `start_fight` refuses the lead foe, and a return to a fight the character left if he was in it, since those people have gone with him. Nobody else is refused.

### Fighting him early
- **W12** In a meeting he can always be attacked. He has the strength the story gives him.
  - **He falls** when a blow takes his last HP. That stands however the fight then ends, also if the character flees or falls too. He is out of the story for good: `start_fight` refuses him, no later meeting comes, and what is left of this one plays to its end. At the end of that turn every open step whose `when` no longer holds is taken back, as if it had never opened, so the writer puts `not beaten.<id>` on each step that needs him. A step that reads `beaten.<id>` can open then and tell what follows. The ending that fits is the writer's.
  - **He gives in, is spared, or is swept out of the fight:** he lives and stays in the story, and the scene decides what he does.
  - **The character loses or runs:** the story goes on with him in it. A step that this settles is recorded failed, as today; the writer uses `on_failed` for it.
- **W13** The lead foe never holds a grudge (D-171), and nobody takes it in his place: the story already brings him back.

### The last fight
- **W14** A foe's strength may differ by what the character did before (`eased`), in any meeting. The first row whose condition holds replaces the ordinary table, for the brief and for `start_fight` alike, in a fight with him. Those who are with him, met without him (elsewhere or after his fall), have what the ordinary table leaves once its first foe is taken out; if that is nothing, they are not checked.
- **W15** Once, in the last meeting only, on the first turn that leaves the lead foe at half his HP or less and still standing, the next brief gives the narrator the written moment (`turn`), and that scene gets the longer length of D-260. It changes no number. If the fight is over by then, it is skipped.

## What a story writes

New keys, beside those of `written-stories.md`. A story without `meetings` is as before.

```yaml
meetings:                       # The second meeting, then the third, and so on. The first needs no row.
  - when: town == "cinder_ford"           # What a start may read: place, town, region, tier, steps.
    meanwhile:                            # The first row that holds; the last may be bare.
      - {when: way.test_wheel == "tell", effects: {rumour: The miller has sold his mule.}}
      - {effects: {rumour: The miller was seen buying rope.}}
beats:
  - {id: test_rope, meeting: 2, when: "not beaten.miller", proof: happens, brief: ...}   # `meeting` is 1 if left out.
foes:
  - id: miller                  # Only a lead foe has an id.
    lead: [Test Miller, miller]  # What the person himself may be called; the others in `called` are with him.
    called: [Test Miller, miller, mill hand]
    who: the miller and his mill hand
    fights: whoever bars his way
    strength: {1: {elite: 1, minion: 1}}   # The lead foe first.
    eased:
      - {when: truth.who, strength: {1: {elite: 1}}}
    turn: He throws the brake lever, and the wheel starts to turn behind him.
```

`beaten.<foe id>` is true once that lead foe fell (W12). A foe is the lead when its whole name, articles aside, is one of `lead`: "the miller" is, "the miller's hand" is not. The brief tells the narrator which name to use. A step, an ending, a `meanwhile` row and an `eased` row may read it, as they read `beat`, `way` and `truth`.

**What the loader refuses:** a `meeting` below 1 or above the number of rows plus 1; a meeting without a step; a second lead foe; `lead`, `eased` or `turn` without `id`, or an `id` without `lead`; a `lead` name that is not in `called`; a meeting without a `when`, or one that reads more than a start may; an `eased` strength that breaks a rule of `strength`; `beaten` of an unknown foe; `meanwhile` rows after a bare one, or one with a hook; a truth id of a woven story that another story also uses. An `eased` or `meanwhile` condition may read the story's own beats, ways, truths, flags and `beaten`, a clock and a Standing, never `since`. `turn` counts towards the sheet's 450 words.

**What the writer promises**, beside the list in `written-stories.md`: each meeting holds a real choice; something in the first meeting reads differently after the last; an early fall and a loss each have an ending; no step that needs him stays open once he has fallen; the villain has no excuse and never repents.

## Design

- **Numbers**, in `world/data/stories.yaml`: `apart_turns: 25`, `back_turns: 5` **(assumed)**. The owner chose the first.
- **State:** `GameState.story_apart: StoryRun | None`. `StoryRun` gains `meeting: int = 1` (the current one; while apart, the one ahead), `apart: int | None` (the turn it parted), `meanwhile: bool` (this gap's row was settled), `beaten: list[str]` and `turned: int | None` (the turn). `StoryPast` keeps `beaten` beside `truths` until the end is told, since the closing scene can hold a fight. All default, so old saves load. The running story stays the only one in `state.story`, so every reader of that field stays as it is but for the ones named below.
- **Events:** `story_parted {story, name, meeting, turn, quiet}` (`quiet` since S16: the Ledger waits for `story_set_aside {story, name, where, turn}`) moves `story` to `story_apart`; `story_meanwhile {story, row, turn}` (`row` null when none held); `story_returned {story, name, meeting, turn}` moves it back, with the meeting it opens, sets `moved`, clears `apart`, `meanwhile` and `reached`, and wakes its thread; `story_called {story, name, where, turn}`, the wait is over and the character is elsewhere, once a wait (S16); `story_fought {story, foe, won, after}`, a fight with its own foes and how many steps had closed before it (S16); `story_foe_beaten {story, foe}`; `story_steps_dropped {story, steps}` (W12), which clears them from `opened` and `beats_due`; `story_turned {story, turn}`; `story_meeting_passed {story, meeting, turn}`, added in the build: a meeting with nothing to open is behind (W2). `story_ended`, `story_kept` and `truth_found` act on the story they name, running or apart; today they take the running one without looking.
- **`engine/stories.py`:** `_ready` leaves out steps of meetings after the current one. `_adopt` and `_look_near` skip the apart story: `_adopt` would take it for one from an old save and end it. `offer` and `_lapse` find the story by id, and `offer` asks for no open step when it is apart. In `settle`, only with a scene: where the story would end, W1 decides; then `meanwhile` and the return are settled before `_look_near`. The conditions of an apart story read its own truths and `beaten`, as `_since` lays its turns over the view. `check_foes` covers W11, W12 and W14 for both stories, and looks for the lead foe before it leaves out foes with a `kind`; `come_back` asks it too. A small helper gives the strength table in force, and `_strength`, `_foe_lines` and `check_foes` all use it.
- **`beaten`** is set wherever `fight_ended` is written (a win, a flight, a Reckoning, `end_fight`), when the lead foe is at 0 HP and was neither settled, spared nor swept away. The steps are dropped in `settle`, after the turn's own calls, so a won fight can still close the step it was fought in. **`turned`** is set in `settle`'s fight branch, which returns early today.
- **Other readers:** `engine/due.py` (`beaten`, for the running story), `world/arcs.py`, `world/schemas.py`, `engine/grudges.py` (W13: `_form` and `hold`), `narrator/assemble.py` and `narrator/loop.py` (`offer_story` and `find_truth` are offered while a story is apart too), `narrator/lengths.py` (W15).
- **What the player reads:** the two Ledger lines, the rumour, and in the Journal the apart story as a second row of the same kind as the running one (`story_apart` beside `story_now` in the screen data, drawn by the same code in the Table page), after it when both are there. "Where you left off" names it only when no other story is there. No new layout, so no mock-up **(assumed)**.
- `RULES_VERSION` goes up.

### Checked on real saves

A throwaway probe (`/mnt/project-files/pantheon-plan/tools/story-villain/timing.py`) walked six testers' saves turn by turn: when would three meetings come, if each needs a free turn in one of the Ford Reaches' two towns, lasts about 5 turns, and the story is first asked for from Level 5? Turn numbers, with the level reached in brackets:

| Save | 15 turns apart | 25 turns apart | 40 turns apart |
|---|---|---|---|
| Tier 2 run, 254 turns | 41, 61, 109 (8) | 41, 109, 139 (9) | 41, 109, 154 (9) |
| Fighter, 132 turns | 32, 55, 75 (9) | 32, 62, 93 (10) | 32, 80, 132 (11) |
| Numbers, 215 turns | 26, 46, 67 (7) | 26, 67, 133 (9) | 26, 71, 133 (9) |
| Ordinary, 142 turns | 37, 61, 83 (9) | 37, 71, 102 (10) | 37, 83, 128 (10) |
| Mystery 1, 77 turns | 49, 75, none | 49, none | 49, none |
| Mystery 2, 77 turns | 49, 70, none | 49, none | 49, none |

So at 25 turns the last meeting falls at Level 9 or 10, before the Trial, in each run long enough to reach it. At 40 one falls after Level 10. **Worst case:** the longest stretch without a free turn in either town was 60 turns; the story then simply waits (W4). These saves were played before levels became slower (D-256), and no other story ran in between, so real play will lie later in turns and lower in level.

**How hard the last fight is** comes from S5d's bench (`docs/DECISIONS.md` D-236 and `/mnt/project-files/pantheon-plan/tools/story-foes/`; 12 fights for each of the three testers' characters that have a save at Levels 8 and 9):

| The last fight, Levels 8 and 9 | Wins | Turns | HP lost |
|---|---|---|---|
| one strong foe and two weak ones | 92 to 97 % | 3.4 | 24 to 28 % |
| two strong foes | 81 to 86 % | 4.2 to 4.4 | 54 to 60 % |
| one very strong foe | 67 to 75 % | 4.0 to 4.7 | 49 to 58 % |

That is few fights on few characters, before feats came in, so S8c measures its own.

## Journeys and checks

With made-up stories in `tests/fixtures/arcs/`, never the real text. Each fails on `main` today: the loader refuses the new keys.

- **J1** After the first meeting the story parts; another story comes near, runs and ends; the second meeting opens after `apart_turns` in the right town, and not one turn sooner, elsewhere, or while the other story runs. A meeting with nothing to open is passed over. An old-save check (`_adopt`) leaves the apart story alone. `test_d263_parts_and_comes_back`.
- **J2** While it is apart, each of R6's five opens; while a meeting plays, none does. `test_d263_apart_holds_nothing`.
- **J3** The `meanwhile` row that fits happens once, halfway; the other does not. `test_d263_he_acts_meanwhile`.
- **J4** A truth is found while it is apart, with and without another story running, and stands in the Journal; his fight is refused then. `test_d263_looking_into_him`.
- **J5** He is felled in the first meeting: the story goes on without him and ends. It is the same when the character flees after he fell. An open step that needs him goes and does not open again, one that reads his fall opens, and no later meeting comes; his hand can still be fought alone, and he can't. He gives in, or the character runs from him: he can be fought in the next meeting, and no grudge forms, though one does for an ordinary foe in the same place. `test_d263_fought_early`.
- **J6** The strength asked for follows `eased`; the written moment comes in one brief only, at half HP, in the last meeting and not in the first, and that scene is asked for at the longer length. `test_d263_the_last_fight`.
- **J7** Let go while apart, with another story running: that one goes on untouched. `test_d263_let_go_while_apart`.
- **J8** Every path through every story ends (J4 of `written-stories.md`), its walk now passing turns and entering the town while a story is apart, and taking each meeting with the lead foe standing and fallen.
- **J9** By hand, output in the PR: copies of every live and deleted save load the same on old and new code, new empty fields aside. In a test: a save taken while the story is apart loads and comes back. `test_d263_saved_while_apart`.
- **J10** The sheet stays hidden while it is apart (J7 of `written-stories.md`, with a planted secret). The Journal row is looked at in a browser at 390 px.

## Slices

### MF11.S8b Stories that part and come back
- **Does:** W1 to W15, J1 to J10, with made-up stories only.
- **The owner tries:** nothing new to see yet; the older stories go on as before. Kept apart from S8c so that each fits one session and the story's writer finds the rules settled.
- **Files:** the ones under Design, `world/data/stories.yaml`, `ui/cli/story_cards.py`, `ui/cli/session.py`, `ui/cli/app.py` (the Ledger lines), `engine/leftoff.py`, the Table page, the play skill (one line on W10), `docs/specs/written-stories.md` (R5, R12 and "Room left" point here).
- **Waits on:** nothing.

### MF11.S8c The villain
- **Does:** the story from its outline, its foes measured on testers' saves to the owner's choice of difficulty (300 fights a row), with the share that ends in fewer than 3 turns. If that is over 1 in 10, the table changes to more HP on his side (company, or a higher threat) within 5 points of the wins the owner chose; if no table does both, the owner's wins count and the PR says so. A reviewer agent checks it against secret and sealed canon. Fresh narrators play each meeting, once helpful and once out for trouble, and the scene that tells an ending.
- **The owner tries:** a new story, asked for from Level 5 in the Ford Reaches' two towns.
- **Waits on:** S8b. S7's names and places are on `main`; keep clear of them.

A blind playtest of it joins the next round of playtests.

## Alternatives rejected

- **Four separate stories, each starting where the last ended:** no new engine, but each would ask again on a card, count as refused on its own, pay on its own, and lose the truths found. The first "not now" would cut the villain off for good.
- **Keep him in the one running slot between meetings:** nothing else could start for some 60 turns. That is what D-234 set out to end.
- **Use the grudge rules:** a grudge returns to fight, by the calendar, twice at most, and knows nothing of what was said.
- **Two full stories running at once:** every reader of `state.story` would need to choose between them, and two sheets of secrets side by side invite the narrator to mix them up.
- **Make the last fight impossible to end early:** a floor under his HP would take a good blow away from the player. Strength and company do it honestly, and are measured.

## Risks

- The narrator brings him in between meetings, because the player asks for him → W10's line and W11; S8c's narrators try it.
- The player has forgotten him by the next meeting → the rumour halfway, the Journal row, and "So far" in the brief, which lists what was done.
- The player sees through him at once → fine, and planned for: nobody else believes it yet.
- The gap grows long when other stories run in between → W3 puts him first, and `back_turns` is short. A story the player leaves lying keeps him away until they let it go or finish it, as it keeps every other story away today; the card asks every 40 turns.

## If the owner chooses otherwise

The owner chose the recommended answer each time, so none of this is built. Kept for a later change of mind.

- **Attacked early.** *He always gets away until the last meeting:* W12 changes to "a won fight before the last meeting ends with him escaping", through the existing `end_fight` with `got_away`, no `beaten`, and XP as `end_fight` pays it. *The game doesn't let the fight start:* `start_fight` refuses him before the last meeting, as it does the rival.
- **Who may be in danger.** *Somebody the character knows:* the engine names, once, at the second meeting, the most trusted living person of the character's region who is friendly or trusted and is not a companion, a housemate, the rival, or a person canon names. The brief then uses them in place of the story's own person; if there is none, the story's own stays. With *can always be saved*, a lost crew never includes them.
- **The gap and the difficulty** are numbers.

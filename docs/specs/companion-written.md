# MF.S6d Written companions

- **Status:** Approved (owner, 2026-12-22, form round `questions-written-1`: every recommendation, no veto, nothing added). Built in PR #177.
- **Extends:** `docs/specs/companion.md` (D-170, slice D). Its rules hold here unless this file says otherwise. **Decision:** D-184.
- **(form)** marks what the owner decided.
- **Kept from the owner:** who these people are and what happens to them. This file, the PR and the form say only the shape.

## Problem

Anyone won over can come along, with a story of three steps that has to fit anybody (S6b). The owner asked for "Both: anyone, plus a few written ones with bigger stories" (`spec-approval-companion-1`): people whose past, voice and trouble were written together.

## Goals

- A few people the player meets, wins over and travels with by the same rules as anyone.
- A story of their own that is longer than a dealt one and that the player's choices bend.
- The player meets one without looking for them, and is never pushed to follow.

## Non-goals

- Extra strength, gear or a second companion place. Romance (D-170, default kept).
- Replacing or changing anyone the character already knows.
- Threads into the arcs, the sealed canon or the gods' plans.

## Terms

- **Written person:** one of the people in `world/companions/people.yaml`. **Unmet:** not yet in the People list.
- **Word:** the open thread that says such a person is near. **Dealt story:** one of S6b's 16.
- **Step:** one part of a story, closed by `resolve_hook` with `kept`, as in S6b. **Turning:** the one step with two **branches**, `a` and `b`; the one taken decides which steps follow. S6b's `way` still means how a step ends well.
- **Ending:** what the last step leaves: `stays`, `goes` (alive, and never a companion again) or `dies`.

## Journeys and checks

Tests are in `tests/engine/test_written_companions.py`, on made-up people put into a copy of the game data, never the real ones. All fail at the starting commit except guards.

### J1 Word comes
- **(form)** **Given** a town (`jobs.town_of`), no fight, rift, Downed state or open Oath offer, at least one unmet person no more than one Tier above the character, and no word yet and 20 turns played, or 40 turns since the last word closed, **when** a story turn commits **then** the engine picks one at random and opens one thread: their name, what they do, and the town. It is never due, never leads the way back, and one is open at a time. **Check:** `test_word_comes_by_turns`, `test_one_word_at_a_time`, `test_word_never_presses`.
- Only meeting them closes the thread: `resolve_hook` refuses it, as it does word of a past character. **Check:** `test_the_narrator_cannot_close_word`.
- **Given** 40 turns pass unmet **then** the thread closes and they may be heard of again, after the others. **Check:** `test_word_lapses_and_returns_last`.

### J2 They are met
- **Given** open word and the character in that town **when** the narrator calls `introduce_npc` with their name **then** the engine records the written card at Neutral (role, tier, style, both values, story) and closes the thread. The narrator has their voice and what they want from the moment word is open, and nothing before. **Check:** `test_meeting_uses_the_written_card`, `test_nothing_in_the_brief_before_word`.
- **Given** no open word, or the character in another town, **then** the name is refused, without saying whose it is. Part of the name counts, as for a past character (`_introduce_npc`), and `start_fight` refuses it for a foe. **Given** a game where someone in the People list, the character or the past character has the name **then** the written person is never picked. **Check:** `test_unmet_names_are_reserved`, `test_a_taken_name_is_skipped`.
- **(form)** Once met, their People entry has one more row, "Their story: longer than most". **Check:** `test_the_mark_shows_only_after_meeting`.

### J3 They join, fight and part like anyone
- **Given** a met written person **then** every rule of S6a and S6b holds for them. `offer_companion` uses the card's style and values and ignores the narrator's. **Check:** `test_written_person_follows_the_companion_rules` (joining, refusal, a fight, hurt, search, Wary).

### J4 Their story
- **(form)** Five steps. The first opens at the end of the turn they are met, so it can close from the next turn on, before they join and whoever else is the companion. After 40 turns it closes unsettled and opens again if they join. The rest need them as the companion. **Check:** `test_first_step_follows_the_meeting`, `test_first_step_lapses_and_reopens`, `test_later_steps_need_the_road`.
- **(form)** A step opens 15 turns after the last one closed (10 after they join or come back), the last only when they are Trusted. **Check:** `test_steps_pace_by_turns`, `test_last_step_needs_trust`.
- A written step that ends well is a help, outside the limit of one warming a day, unless the turn already holds a warm deed of theirs; one that ends badly is a slight, as in S6b. Dealt steps still move no trust when they end well (D-170 (16)). **Check:** `test_a_step_ended_well_warms`, `test_it_never_adds_to_a_deed_of_that_turn`.
- **(form)** The third step is the turning: `resolve_hook` needs `branch` as well as `kept`, and steps 4 and 5 follow that branch even if it ended badly. **Check:** `test_turning_needs_a_branch`, `test_the_branch_decides_the_rest`.
- **(form)** The last step gives one of two endings on each branch: one if `kept`, one if not. Where either could be `goes` or `dies`, the thread the player sees says, in the engine's own words, that what happens next may be final. The rule that no thread closes on the turn it opens then gives the player at least one turn after reading it. **Check:** `test_the_player_is_warned_before_a_loss`, `test_endings`.
- `stays` with `kept` gives the bond of S6b; `stays` without it gives none. `goes` parts them and refuses a later offer with a reason. `dies` parts them and shows "Died" in the People list, with their deeds kept. Either one also ends their living in the character's home, and no slight follows. **Check:** `test_goes_is_final`, `test_dies_stays_in_the_people_list`, `test_a_housemate_who_goes_leaves_the_home`.

### J5 Dealt stories move with play too
- **(form)** **Given** any companion **then** their dealt story comes after 10 turns on the road and each step 15 turns after the last, in place of 3 and 5 days. Two steps can now open on one date, and a repeated thread text is refused (`hooks.add_hook`), so a step's visible text says which part it is. **Check:** S6b's `test_mf_s6_story_deals_and_paces`, changed to turns, and `test_two_steps_on_one_day`.

### J6 Nothing leaks, and old saves load
- No voice, wants or step text is ever in the page, the Ledger, the save, an error message, a log or a test's output, and the name of someone unmet is in none of them before word. Each check first asserts that the narrator's material does hold the text, so it cannot pass on an empty feature. **Check:** `test_written_text_never_on_the_page`, `test_loader_errors_show_no_words`.
- Each save on the `saves` branch as of the build loads and can hear word. **Check:** `test_old_payloads_have_no_written_people`, and the builder loads copies by hand.

## Measured

In run `main`, 22 turns moved the calendar 735 minutes, about 33 a turn (sum of `time_advanced` in a read-only copy of the save, 2026-12-22). At that pace a day takes about 43 turns, or 1.7 hours of play at the measured 25 turns an hour. The other two runs have 1 and 5 turns, too few to count. One run's opening is thin evidence, and rests, roads and MF.S10 will speed the calendar up. Still:

- A dealt story (3 days, then 5, then 5) needs 13 days, about 560 turns at that pace. It would hardly ever finish. So J5 counts turns.
- Warming once a day, Trusted takes at least 6 days, about 260 turns. So a step that ends well warms outside the daily limit. Four good steps give 40 of the 60 that Trusted needs; two helps outside the story give the rest.
- Five steps with 15 turns between them are 60 turns, about 2.4 hours; meeting, joining and trust add to that.

## Design

- **Data:** `world/companions/people.yaml`, loaded by `world/companions.py`, whose file model gains `people` (it refuses unknown keys today), with the same silent errors: `people: [{id, name, role, tier, style, cares, cannot_stand, voice, wants, word, steps}]`. `word` is the public line of the thread, the only text the page may show. `steps` is `[1, 2, 3]` plus `after: {a: [4, 5], b: [4, 5]}`. Every step has S6b's `hook` and `way`; step 3 adds `branches: {a, b}`, one line each on what the character chose; step 5 adds `kept: <ending>` and `failed: <ending>`.
- **Loader checks:** names are unique against each other, `regions.yaml` notables, the rival and the gods; tier 0 to 2; no digits; every style at least once; each person has at least one ending that `stays`; no text names a place, an arc or a secret (the last by the reviewer, not the loader).
- **Numbers** go in `world/data/companions.yaml` under `written:` (`first_word_turn`, `word_gap_turns`, `word_lasts_turns`, `first_step_lasts_turns`), and `story_after_turns` and `step_gap_turns` replace the two day counts for both kinds of story. Those files change in a `canon:` commit; the owner's form is the approval.
- **State:** `Npc.written: str = ""` (their id) and `Npc.gone`, which now covers every way of being out of reach (`Npc.fate`: `lost`, `goes` or `dies`), `OwnStory.closed_turn`, `branch` and `ending: "" | "stays" | "goes" | "dies"`; `GameState.written_heard: list[str]` for the order and `word_closed_turn` for the gap; the hook gains `written: <id>` and `town`. A save holds an id only once word is out, and the card's public fields only once they are met. Ids say nothing about the story. `OwnStory.bond` is `len(ended) == 3` for a dealt story (one with no `branch`) and `ending == "stays"` with the last `ended` true for a written one. `Companion.since_turn` joins `since_day`. A save from before this build has neither turn, so the first `settle` records the current one with `companion_clock_set`.
- **Events:** `written_word {person}`, `written_word_closed {turn}` (met or lapsed), `companion_clock_set {turn}`; `companion_step_closed` gains `turn`, `branch` and `ending`. `npc_introduced` gains the card's fields. Old payloads fold unchanged.
- **Code:** a new `engine/written.py` (word, the card, when step 1 opens and lapses); a companion's story moved out of `companion.py` into `engine/own_story.py` (steps, branches, endings). `companion.settle` and `companion.lines` return early with nobody along, so both call it before that. `check_step` refuses for a search only when the thread's own person is the one left behind. `own_story.tale_of` returns the written steps for a written person, and a written step has its own five "You let them down" and "You stood by them" lines. Random picks use the `companion` stream.
- **`goes` counts as out of reach**, like `dies`: the form said "take them away for good", so nothing asks for, visits or is remembered by them again, not even the last step, and every open thread of theirs closes.
- **Skipped as a visitor** (`trust.visitor`) while a step of theirs is open; everything that skips `gone` skips `dies`.
- **Prompt and play skill:** three lines: word is news, not a summons; the first step may be the meeting itself; a final step's warning belongs in the scene too.

## Alternatives rejected

- **More dealt stories, with no written people:** cheapest, but a text that must fit anyone cannot use who they are.
- **Building them as arcs** (`world/arcs/`): an arc runs on its own clock and has no person who can be away, hurt or lost.
- **Fixed homes in far towns:** every run so far is at Cinder Ford, so nobody would be met.

## Risks

- **They outshine the people the player already likes.** Same strength, same rules, and one thread at a time.
- **The narrator closes a step too early or gives the ending away.** Not measured. The shared narrator suite run covers the prompt lines, never the real people.
- **The owner reads a spoiler.** Text goes only in `world/companions/`; a reviewer agent reads every line outside it before a push.
- **Two games meet the same person.** The order is each game's own, but there are few of them, so it will happen.

- **The narrator judges `kept`**, so it decides which ending comes. The engine guarantees only the warning and the turn after it.

## Slices

One build, one PR: J1 to J6. S6c is merged (D-181): when a written person joins, a beast waits, as for anyone.

- **The owner tries:** following word of someone, and the first step with them.
- **Content:** **(form)** four people, one for each style and one more, all adults, from more than one of canon's peoples, written by Claude and read by a reviewer agent for quality, content limits (D-016) and conflicts with secret, sealed and arc text.

## Verification

The local checks and `companion_sim.py --check` (unchanged: nobody here is stronger). A scripted `pantheon session` run with a made-up person hears word, meets, joins, takes both ways and reaches each ending. The full narrator suite is not run.

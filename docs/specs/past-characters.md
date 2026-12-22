# MF.S11 Past characters live on

- **Status:** Approved (owner, 2026-12-22: every recommended answer on `questions-past-1`, no default vetoed, no notes, and "Approve" on `mockup-approval-past-1`). Built in PR #173 (D-179); where the build settled a detail, D-179 (7) says so.
- **Mock-up:** https://claude.ai/artifact/BT5edFGeUnBiU8EGQJXyJ2 (`mockups/past.html`).
- **Planned in:** D-161 (feature 11); evidence in `docs/research/2026-12-22-features-worth-adding.md` (no strong outside evidence was found for it, and its named risk is that it pays off late). **Decision:** D-179.
- **(form)** marks the owner's answers; **(default)** was on the form's veto list and stands; the rest is a first guess, to record as Assumed in the build.

## Problem

Runs are separate (D-149), so a finished character leaves nothing behind. Two facts shape the design:

- Every run opens on 1 Seedtide 1,140 AS (`START_YEAR` and `START_DAY_OF_YEAR` in `engine/calendar.py`) with the fall of the Sunken Stair (`world/protagonist_seed.md`). A past character's own opening is the new character's opening, so their game cannot simply be the new game's past.
- No run has ended. On copies of the saves of 2026-12-22, `main` is Level 4 (turn 22), `ashes` Level 1 (turn 5) and `fresh` Level 1 (turn 1), none dead. The only ending today is a final death (`died`, ENG-12), so this feature needs a second one.

## Neither save changes by surprise

1. A new run **copies** a short record of one ended character into its own events at creation (`past_character_set`). From then on it reads only its own save, so replay (ENG-06) needs no other file.
2. The old save is only read. The code path opens a temporary copy built from the `saves` branch, never the file or the branch for writing.
3. The old character's later play, or a fork of it, changes nothing in a run that already holds the record. Nothing that happens in the new run goes back.
4. Runs that already exist get no past character (default).

## Who can appear (form)

A character counts when their newest timeline is `dead`, or `retired`. A save can hold several characters (`create --fresh` starts another beside the first), so the scan reads each root timeline with its forks, not only the live one; `create --fresh` over a retired character says first that `undo` will no longer reach them. **Retiring** is a player command between turns (`session retire`, then `yes`), never a narrator tool, refused with a turn open or in a fight. It emits `retired`. The run then refuses turns until `session retire undo` emits `unretired`, so a retired game can be picked up again (default). A character still in play is never listed. A finally dead character whose owner forks back to an earlier turn is in play again.

## When they lived (form)

About 20 years before the new game. The record holds no dates, no places' one-off events, no clocks, closed rifts, bounties or people met: those belong to a world that opens in 1,140 AS and would contradict the new one. A retired character is their age plus 20.

## The record

Name, people, class, evolution and path (or affinities on that ruleset), level or Renown, tier, retired or dead, titles earned, vows kept, flaw, the town they owned a home in or were last in, and their best everyday skill. Never: hidden titles not earned, `released` secret lore, sealed or arc text, a companion's story, free text from hooks. The engine builds it from a fixed list of fields; a test checks nothing else gets in (NAR-02, WLD-04).

## In the new game

- The player picks one ended character, or nobody, on the new-character form (form). Nobody is the default, and one a game is the limit.
- Word of them comes as one thread, 10 turns in or later, never in a fight (default). It never sets `due`, so ignoring it costs nothing (D-145).
- **Retired:** a person in the People list, starting Neutral, with trust like anyone (D-167). They never fight beside the character or become a companion or housemate (default). They can die in the new game, which changes only the new game.
- **Dead:** a grave in that town, told as a thread, not a person.
- **Same name** as the new character: people say the new one was named after them, and the narrator's line says which is which (default).
- **How widely known** (default): Tier 1 in their town, Tier 2 in their region, Tier 3 or more everywhere.
- The narrator gets one line, only in the turns where the thread or person matters.

## What they leave (form)

One thing, once, sized to be worth looking for and no more:

- **Retired: a lesson.** One rank in their best everyday skill, within the new character's own cap (Tier 1: 2). That equals 3 days of `train` from nothing, or 6 more for rank 2 (D-065), and gives +5 on that kind of check. At the cap, the lesson waits.
- **Dead: a keepsake.** A charm with +5 on checks of that skill, like the charms of D-123. It takes the charm slot, has no sale value, and counts outside fights only: a fight move may name an everyday skill (`_category` in `engine/tools.py`), and a worn charm of that kind would then add to it.
- Below Level 5 (or Renown 5) they leave only a name and a story (default), so quick throwaway games pay nothing.

The lesson is an ordinary rank, so like any trained rank it adds +5 to a fight move that names that skill. `balance_sim.py` never names one, so it can't measure this; the build adds a small probe with one everyday skill at rank 1 and rank 2 and reports the difference.

## State, commands and page

`GameState` gains `retired: bool = False` and `past: PastCharacter | None = None`, so older saves load unchanged. Numbers go in `world/data/past.yaml`, rules in `engine/past.py`. `scripts/saves.sh pull` of a new run writes the ended characters to `data/past.json`, and every `pull` removes the old file first, so a stale list is never offered; the page's form offers them (`past=<run>` in `Pantheon create`). Page changes: mock-up `mockups/past.html`. `RULES_VERSION` goes up.

## Checks (in `tests/engine/test_past.py`, each seen failing first)

- `test_the_old_save_is_byte_identical_after_a_new_game_reads_it`, `test_a_later_turn_in_the_old_game_changes_nothing_in_the_new_one`.
- `test_a_game_still_going_is_never_offered`, `test_retired_refuses_turns_until_undone`, `test_only_the_player_retires`.
- `test_the_record_holds_only_listed_fields`, with a state full of secrets.
- `test_the_gift_comes_once`, `test_at_the_cap_the_lesson_waits`, `test_below_level_five_leaves_a_name`.
- `test_old_saves_load_unchanged`, `test_nobody_changes_nothing` (same seed, same events as before), and one determinism test.
- The page against the mock-up at 412 px.

## Alternatives rejected

- **Live link between saves:** a turn in one game could change another, and replay would need two files.
- **The new game opens 20 years later in the changed world:** every town, person, faction and clock in `world/` would need a second version.
- **Everything the old character owned:** the second character would start ahead of the pacing and balance measures.

## Slices

One build session: engine and record, commands and `saves.sh`, page, prompts.

# M3 Memory: the narrator remembers the story

- **Status:** Draft (questions on form `mem1`, https://claude.ai/artifact/TBD)
- **Planned in:** roadmap M3 and SPEC MEM-01 to MEM-04, NAR-02 (approved scope); the owner's choices below come from form `mem1`. **Decisions:** D-086 (reserved).

## Problem

Today the narrator forgets. A Claude Code play session sees only the last 2 turns in each brief (`_RECENT_SHOWN = 2`, `src/pantheon/ui/cli/session.py:123`) plus the open hooks and the last 12 people and places (`narrator/assemble.py` `due_material`). A new play session, or a `/compact`, loses everything older. `pantheon play` sends 6 to 11 recent turns and nothing older; the chronicle layer prints "(not kept in this build)" (`assemble.py`). The `summary` table exists in the save and is empty (measured on the owner's save, 2026-12-02: 21 turns, 0 summaries). Every turn also sends all four public lore files (peoples, geography, factions, economy: 10,642 bytes), whether or not they matter.

Measured on the owner's save: a turn's prose averages 1,587 characters (21 turns, 33,333 characters). At that rate 60 turns are about 95,000 characters, about 24,000 tokens (estimate at 4 characters per token), more than the 20,000-token turn budget (MEM-04) on its own.

## Goals

- At turn 55 of a 60-turn run, the narrator's input holds a fact first written at turn 3 (roadmap M3 acceptance).
- Every turn's input, without the cached canon prefix, stays at or under `max_input_tokens_per_turn` (20,000, `config.example.toml`) through a 60-turn run, on both play paths.
- No unreleased `world/secret/` or any `world/sealed/` text appears in any assembled prompt or brief in that run (NAR-02).
- A new Claude Code play session picks up the story from the stored summaries with no chat history.

## Non-goals

- Embeddings (MEM-03 rules them out until a measured retrieval failure).
- Writing or changing canon. Summaries are play records, not canon.
- New player-facing mechanics. Memory changes what the narrator knows, not the rules.
- The M3.5 content that most reveal gates wait for (rifts closed, Tier 3+). S4 builds and tests the gate machinery on built states.

## Journeys and checks

### J1 A scene ends and is remembered
- **Given** a turn in which the character arrives at a new place (`arrived`), a fight ends (`fight_ended`), a rest is taken, or time jumps 4 hours or more
- **When** the turn commits
- **Then** the engine marks a scene boundary and asks the narrator for a scene summary (2 to 4 sentences, at most 80 words), stored once in `summary` with its turn span and never regenerated. **Check:** `test_mem02_scene_boundary_asks_summary`, `test_mem02_summary_stored_once`.

### J2 A refused or dropped summary still leaves a record
- **Given** the summary is refused 3 times (numbers the engine did not return, NAR-04; or too long)
- **Then** the engine stores its template summary built from the span's events (GAME-03). **Check:** `test_mem02_template_fallback`.

### J3 Chapters
- **Given** 10 stored scene summaries since the last chapter (`scenes_per_chapter`)
- **Then** the narrator is asked for a chapter summary (at most 150 words) from those 10. **Check:** `test_mem02_chapter_after_ten_scenes`.

### J4 Recall at turn 55
- **Given** a scripted 60-turn `MockClient` run where turn 3 introduces "Marrow the ferryman owes the character a crossing"
- **Then** the assembled input at turn 55 contains "Marrow" and "crossing" (from the chronicle or Marrow's dossier). **Check:** `test_mem_recall_turn3_at_55`.

### J5 Budget
- **Then** in the same run no turn's input (layers 3 to 8) exceeds 20,000 estimated tokens, and each turn logs its estimate (session play) or its measured tokens (API path). **Check:** `test_mem04_sixty_turns_in_budget`, `test_mem04_trim_order`.

### J6 Lore by relevance
- **Given** the character is at Cinder Ford and the player names the Tallyhouse
- **Then** the retrieved lore holds the public sections that mention them, and not the whole of `economy.md`. **Check:** `test_mem03_lore_by_place_and_name`.

### J7 Secrets
- **Given** a state where `secret_foreshadow_rifts`'s gate is true
- **Then** the commit emits `secret_released` once, the secret's text becomes retrievable, it stays released after a fork, and before that no prompt or brief contains any line of it; no sealed text ever appears. **Check:** `test_nar02_release_on_gate`, `test_nar02_no_unreleased_text_in_sixty_turns`.

### J8 The owner's save
- **Given** the owner's existing timeline (21 turns, no summaries)
- **Then** it loads unchanged, and the backfill the owner picks on the form runs once. **Check:** `test_mem_old_save_backfill`.

## Decisions (proposed until the form is answered)

- Who writes summaries: the narrator, in the scribe step, with the engine's template as fallback (form `writer`).
- What ends a scene: engine rules, plus a cap of 8 turns (form `boundary`).
- The owner's 21 turns: backfilled once by the narrator at the start of the next session (form `backfill`).
- Where the owner sees it: a "Story so far" card on the Journal tab (form `show`; needs a mock-up first if yes).
- A released secret: woven into the story by the narrator, no notice (form `secret`).
- Trimming order when over budget (roadmap M3): recent turns first (down to 2), then retrieved lore, then the oldest scene summaries of chapters already summarised. Chapter summaries and the sheet are never trimmed.
- Token counts in session play are estimates (characters / 4), labelled as such in the log; the API path logs the provider's counts (MEM-04).

## Alternatives rejected

- **Summaries by a second model call** (architecture section 10's cheaper summariser): costs API money in `pantheon play` and is impossible in session play without an API key (D-041). It would fail on the owner's main play path.
- **Engine-only summaries** (offered on the form): free and exact, but lists of events lose who said what and why; it would fail J4 when the turn-3 fact is a promise in dialogue, not an event.
- **Regenerating summaries on load:** breaks MEM-02 ("stored, not regenerated") and replays differ.
- **Embeddings:** MEM-03 forbids them until FTS5 misses something measurable.
- **Keep sending all four lore files:** 10,642 bytes a turn now, and it grows with every M3.5 batch.

## Risks

- The narrator's summary states a number or a secret → the same validators as prose (NAR-04, the secret scan) run on it.
- FTS5 is missing from the owner's Windows Python → assumption: CPython's Windows build ships SQLite with FTS5 (checked here: SQLite 3.53.1 on Linux creates an fts5 table). S2's first test fails loudly if it is missing, and the Windows CI job (D-023) runs it once.
- A scene boundary every turn in a fight-heavy run → fights end a scene only at `fight_ended`; one exchange is never a scene.

## Design

- **New module `src/pantheon/memory/`** (the placeholder package): `scenes.py` (boundary rule, template summary), `lore.py` (FTS5 index and query), `budget.py` (estimate and trim), `reveal.py` (gate evaluation over state, using `world/gates.py`). `engine/` stays free of `narrator`, `llm`, `ui`; `memory/` may import `engine` and `world`.
- **Scene boundary** after commit: any of `arrived`, `fight_ended`, `short_rested`, a full rest (`advance_time` span `rest`), or `time_advanced` of 240 minutes or more in the turn; or 8 turns since the last boundary. Stored as the next span `[last span_end + 1, this turn]`.
- **Tools:** scribe tools `summarize_scene {text}` and `summarize_chapter {text}`, offered only when the engine has asked (like `suggest_actions`). Session play: the commit prints "Scene ended: write `summarize_scene`" and the next `session begin` refuses until it is given or dropped (3 tries). Rows go in `summary` (already copied by forks, `storage/db.py` `_FORK_COPIES`).
- **Chronicle layer (4):** all chapter summaries, then the scene summaries since the last chapter, at most 3,000 tokens (architecture section 4). Session play prints it once per play session from `session prompt` and again in the brief after a boundary.
- **Lore layer (5):** a `lore` FTS5 table rebuilt in memory at start from public `world/*.md`, one row per `##` section, plus one dossier row per known person and place (engine facts and every scene summary that names them). Query: the place, region, the names in the player input and last scene, and open hook text; top results up to 4,000 tokens. Replaces the fixed `_LORE` list; the opening keeps `protagonist_seed`.
- **Reveal:** at commit, each secret whose gate is now true and has no `secret_released` event emits one (payload: secret id). Released secret bodies join the lore index. Sealed files never enter it.
- **Budget:** `budget.estimate(text) = ceil(len / 4)`; `assemble()` and the session brief both trim in the order above to `max_input_tokens_per_turn`.

## Slices

### S1 Scene and chapter summaries (J1, J2, J3, J8)
- **Morgan tries:** play until the character arrives somewhere new; the next brief shows the scene summary, and a new play session starts with "Story so far".
- **Checks that fail now:** the J1, J2, J3, J8 tests.
- **Files:** `memory/scenes.py`; `engine/tools.py` (two scribe tools); `narrator/loop.py` and `ui/cli/session.py` (ask, store, print); `narrator/assemble.py` (chronicle layer); `prompts/narrator.md` and the play skill (how to write one).
- **Waits on:** the form.

### S2 Lore and dossiers by FTS5 (J4, J6)
- **Morgan tries:** mention a person from an early scene; the narrator knows them.
- **Files:** `memory/lore.py`; `narrator/assemble.py`; `ui/cli/session.py` brief.
- **Waits on:** S1 (dossiers use summaries).

### S3 Budget and trimming (J5)
- **Morgan tries:** nothing visible; the run log shows each turn's estimate.
- **Files:** `memory/budget.py`; `narrator/assemble.py`; `ui/cli/session.py`; a 60-turn mock playtest in `tests/`.
- **Waits on:** S1, S2.

### S4 Reveal gates and secret release (J7)
- **Files:** `memory/reveal.py`; commit path; lore index; the 60-turn scan test.
- **Waits on:** S2. Can run beside S3.

S5 (only if the form says yes to "Story so far"): a Journal card on the Table page, with a mock-up first.

## Verification

Each slice: its checks seen failing first, then `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`, under the 60 s pytest budget. After S3, the 60-turn run's per-turn token log goes into `docs/playtests/`. Then the owner's long phone session (BUILD_PLAN M3 "You test").

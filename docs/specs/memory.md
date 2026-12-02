# M3 Memory: the narrator remembers the story

- **Status:** Draft (questions on form `mem1`: https://claude.ai/artifact/KFtadUJwGy8CnJBQdhvhF8)
- **Planned in:** roadmap M3 and SPEC MEM-01 to MEM-04, NAR-02 (approved scope); the owner's choices come from form `mem1`. **Decisions:** D-086 (reserved).

## Problem

Today the narrator forgets. A Claude Code play session sees only the last 2 turns in each brief (`_RECENT_SHOWN = 2`, `src/pantheon/ui/cli/session.py:123`) plus the open hooks and the last 12 people and places (`narrator/assemble.py` `due_material`, `_MAX_HOOKS_SHOWN`). A new play session, or a `/compact`, loses everything older. `pantheon play` sends 6 to 11 recent turns and nothing older; the chronicle slot prints "(not kept in this build; recent turns follow as messages)" (`assemble.py`). The `summary` table exists and is empty (owner's save, measured 2026-12-02: 21 turns, 0 summaries). Every turn also sends all four public lore files (peoples, geography, factions, economy: 10,642 bytes) whether or not they matter.

## Goals

- At turn 55 of a 60-turn run, the narrator's input holds a fact first written at turn 3 (roadmap M3).
- Every turn's input, without the cached prefix, stays at or under `max_input_tokens_per_turn` (20,000) through that run, on both play paths: session play (Claude Code narrates, D-041) and `pantheon play` (API).
- No unreleased `world/secret/` or any `world/sealed/` text appears in any prompt, brief or stored summary in that run (NAR-02).
- A new play session picks up the story from stored summaries with no chat history.
- The API path's cache keeps working: memory adds no extra model call per turn and no per-turn change above the recent turns (D-031).

## Non-goals

- Embeddings (MEM-03). Canon changes. New player mechanics.
- The M3.5 content most reveal gates wait for (`rifts_closed` has no setter yet). S4 tests the machinery on built states.

## Terms

- **Scribe step:** the turn's last narrator step, after the prose, where it calls `grant_xp`, `register_hook`, `suggest_actions` and the rest (D-031; `SCRIBE_PROMPT` in session play).
- **Boundary turn:** a committed turn that ends a scene (rule below). **Open scene:** the turns after the last stored scene's `span_end`.

## Journeys and checks

All test names are new; each must fail at the starting commit.

### J1 A scene ends and is summarised in the next turn
- **Given** turn N is a boundary turn
- **When** turn N+1 reaches its scribe step
- **Then** `summarize_scene` is offered with the span (`span_start` = last scene's `span_end` + 1, `span_end` = N), and the accepted text is stored once. **Check:** `test_mem02_boundary_rules`, `test_mem02_summary_offered_next_scribe`, `test_mem02_summary_stored_once` (a second insert for the same span is refused by the save).

### J2 Refused three times
- **Given** the summary is refused 3 times in that scribe step
- **Then** the engine stores its template summary for the span (GAME-03) and the turn commits. **Check:** `test_mem02_template_fallback`.

### J3 Chapters
- **Given** `scenes_per_chapter` (10) scenes since the last chapter's `span_end`
- **Then** the next scribe step offers `summarize_chapter` over them (template fallback the same way). **Check:** `test_mem02_chapter_after_ten_scenes`.

### J4 Recall at turn 55
- **Given** a scripted 60-turn `MockClient` run (`tests/narrator/test_memory_run.py`) where turn 3's prose and summary say "Marrow the ferryman owes Wren a crossing"
- **Then** the assembled input at turn 55 contains "Marrow" and "crossing". **Check:** `test_mem_recall_turn3_at_55`.

### J5 Budget
- **Then** in that run every turn's estimate is at or under 20,000, the estimate is stored in the turn row's `tokens_in` on session play and the brief prints `Input estimate: N tokens (estimate)`, and trimming follows the order below. **Check:** `test_mem04_sixty_turns_in_budget`, `test_mem04_trim_order`.

### J6 Lore by relevance, with a floor
- **Given** the character is at Cinder Ford and the player names the Tallyhouse
- **Then** retrieved lore holds the sections that match, every lore file's opening section is still there, and sections that match nothing are absent. **Check:** `test_mem03_lore_by_place_and_name`, `test_mem03_core_digest_always_sent`.

### J7 Secrets
- **Given** a built state where `secret_foreshadow_rifts`'s gate is true
- **Then** the commit emits `secret_released` once, it folds into `state.released`, the body becomes retrievable, the release survives a fork and a replay, and before it no prompt, brief or stored summary in the 60-turn run holds a 40-character line of it. **Check:** `test_nar02_release_on_gate`, `test_nar02_release_replays_and_forks`, `test_nar02_sixty_turns_no_unreleased_text`.

### J8 The owner's save
- **Given** the owner's timeline (21 turns, no summaries)
- **Then** it opens (schema upgrade 2 to 3) and the backfill picked on the form runs once: with "narrator", `session backfill` lists the spans by the boundary rule over stored events and takes one `summarize_scene` per span; with "engine", templates are stored on upgrade. **Check:** `test_mem_old_save_upgrades`, `test_mem_backfill_spans`.

## Decisions (proposed until the form is answered)

- Summaries are written by the narrator in the next turn's scribe step, template as fallback (form `writer`). No extra model call (critic: a separate call costs a full re-read).
- Scene boundary rule (form `boundary`): the turn has `arrived`, `fight_ended`, `short_rested`, a `time_advanced` with span `rest`, or `time_advanced` minutes summing to 240 or more; or 8 turns since the last boundary (from turn 0 at first), deferred while a fight is on.
- Length: scene at most 80 words, chapter at most 150 (form `length`).
- A summary may use any number that appears in its span's stored prose or engine events, or in the current sheet; other numbers are refused (NAR-04 via `prose_problems`, `narrator/validators.py:69`). It also runs the secret line scan.
- Backfill (form `backfill`); Story so far card (form `show`, its own slice S5 with a mock-up); secret release visibility (form `secret`).
- Layers 4 and 5 move from the system block into the latest message, after the recent turns, with the sheet and due material (D-031 extended). The system blocks stay fixed, so the API cache covers rules, canon and history.
- Lore keeps a floor: each public lore file's text before its first `##` heading is always sent (the core digest); retrieval adds `##` sections on top.
- Chronicle cap 3,000 estimated tokens: newest chapter summaries and the open chapter's scenes first; older chapters drop from the layer and stay reachable through retrieval (they are indexed).
- Trim order when over budget: recent turns down to 2, then retrieved sections (lowest rank first), then the open chapter's oldest scenes. Never the sheet, the due material, the core digest or the newest chapter. Still over: send it and log `over_budget` in the brief.
- Token counts: `ceil(characters / 4)`, an estimate, on session play; the provider's counts on the API path (MEM-04).
- `lore` is an in-memory FTS5 table rebuilt per process from `world/` (a change to architecture section 5, which lists it as a save table; it was never written by play). S2 measures the rebuild time and records it.

## Alternatives rejected

- **A separate summariser call** (architecture section 10): costs a full context read per scene on the API path and needs an API key in session play (D-041).
- **Engine-only summaries:** offered on the form; free and exact, but it loses promises made in talk, so J4 fails when the fact is dialogue.
- **Raise the 12-person cap and add a note field to people** (critic): fixes people but not places, lore or the story's order, and MEM-03 requires FTS5 for lore and dossier retrieval.
- **Block `session begin` until the summary arrives:** stalls a phone session on one narrator slip; the next scribe step asks instead, and the ask is derived from the save, so a crash or `/compact` loses nothing.
- **Keep sending all lore every turn:** 10,642 bytes now and growing with each M3.5 batch.
- **Dynamic lore in the system block:** breaks the cached history every turn (architecture section 4, D-031).

## Risks

- A summary paraphrases a secret → the narrator never sees unreleased text (the play guard, `tests/test_play_guard.py`; the prompt test), so it has nothing to paraphrase. The line scan catches verbatim copies only; stated, not solved.
- FTS5 missing on the owner's Windows Python → assumption: CPython's Windows SQLite has FTS5. Checked here: SQLite 3.53.1 on Linux. S2's first test fails loudly; one manual Windows CI run (D-023) when S2 merges.
- Chapter summaries grow without end → only the cap's newest fit; the rest are retrievable.

## Design

- **`src/pantheon/memory/`** (placeholder now): `scenes.py` (boundary rule, open scene, template summary), `lore.py` (index, query), `budget.py` (estimate, trim). It may import `engine` and `world`; `engine/` imports none of it.
- **Reveal in the engine:** `engine/reveal.py` evaluates gates with `world/gates.py` over `{tier, level, standing.<id>, flags.<id>}` from `GameState` at the end of every commit's simulation and emits `secret_released {"id"}`; `state.py` folds it into `released: list[str]`; the Ledger shows nothing unless the form says so.
- **Save:** schema 3 adds `CREATE UNIQUE INDEX summary_span ON summary(timeline_id, level, span_start)`. `Database` gains `add_summary`, `summaries(tid)`. A fork mid-scene drops that scene's row (copies filter on `span_end`); the open scene then starts after the last kept row, so it is re-summarised whole.
- **Tools:** `summarize_scene {span_start, span_end, text}` and `summarize_chapter {span_start, span_end, text}`, scribe tools offered only when owed (as `turn_tools` offers `grant_xp` only after a check, `narrator/loop.py:385`); refusals count in the turn's normal retry counters (`_Turn.rejections`, `Pending.rejections`).
- **Config:** `config.py` reads `scenes_per_chapter` and `max_input_tokens_per_turn` (both in `config.example.toml`, neither read today).
- **Lore index:** one row per `##` section of public `world/*.md` (heading, body, entry tags), one per known person and place (engine fields plus the text of every summary containing the name, case-insensitive), one per chapter summary, one per released secret. Tokenizer `unicode61`; query = the place and region names, known names found in the player input and last scene, and open hook words, each quoted, joined by OR, ranked by `bm25`; top results up to 4,000 tokens. Replaces `_LORE`; the opening still sends `protagonist_seed`.
- **Both paths** use one function, `memory.context(state, world, db, tid, player_input) -> str`, for layers 4 and 5; `assemble()` and the session brief both call it, so session play gets layers 4 and 5 every turn; `session prompt` keeps only layers 1 and 2 (today it prints the lore once, `session.py:1463`).

## Builder notes (from the last zero-decision check)

- **Owed:** `memory.scenes.owed(db, tid) -> Owed | None` is computed by the caller from the save and stored events, and passed to `assemble`, `turn_tools` and `Session.offered` as a new argument. A scene and a chapter owed together: the scene first; the chapter is owed from the next turn.
- **Spans:** the first scene starts at turn 1. A boundary deferred by a fight falls on the turn with `fight_ended`. The 8-turn cap counts committed turns since the last boundary.
- **Storing:** an accepted summary is kept on the `Simulation` (`sim.summaries`), not as an event, and `commit_turn` writes it in the turn's transaction (OPS-03). Summary text never enters `event`.
- **Numbers check:** allowed numbers are every integer in the span's stored prose and in its events' payloads (walking lists and strings, a new extractor beside `numbers_in`), plus the current sheet's.
- **Retries:** a summary counts toward the scribe step's usual retries and rounds. Still owed at commit after 3 refusals: the engine stores the template and logs `tool_call_dropped` as for any dropped tool. Template: "Turns A to B: " then one clause per event in the span from a fixed list (`arrived`: "reached <name>", `fight_ended`: "a fight ended (<result>)", `npc_introduced`: "met <name>", `hook_registered`: "<description>", rests and `level_up`), kept in `memory/scenes.py`.
- **Schema 3:** the unique index goes in `_SCHEMA` and in `_upgrade_2_to_3`; `SCHEMA_VERSION` becomes 3. An engine backfill (if picked) runs from `session backfill --engine`, not inside the upgrade.
- **Config:** add `scenes_per_chapter` and `max_input_tokens_per_turn` to `Config`; the unused `summarizer` key stays unused.
- **Lore budget:** the 4,000 tokens include the core digest.
- **Budget scope:** per model call, counting layers 3 to 8 as text; tool definitions and layers 1 and 2 are fixed and cached and not counted. Both paths trim before the call using estimates; `assemble` drops the oldest of the `recent` turns it is given.
- **Gates:** `Rules` gains the secret ids and gates from `World` at load (`secret_gates`); `engine/reveal.py` runs at the end of both `commit_turn` and `commit_commands` paths. The scan is the existing rule: any line of 40 or more characters found verbatim (`tests/narrator/test_loop.py:415`).

## Slices

Build in order; each leaves play working and inside budget for its own layers.

### S1 Scene and chapter summaries (J1, J2, J3, J8)
- **Morgan tries:** play until the character arrives somewhere new; the next turn's brief shows "Story so far" with that scene.
- **Files:** `memory/scenes.py`, `memory/budget.py` (estimate and the chronicle cap only); `storage/db.py` (schema 3, methods); `engine/tools.py` (two tools); `narrator/loop.py`, `ui/cli/session.py` (offer, store, `backfill`), `narrator/assemble.py` (chronicle into the latest message); `config.py`; `prompts/narrator.md` and the play skill.

### S2 Lore and dossiers by FTS5 (J4, J6)
- **Morgan tries:** mention someone from an early scene; the narrator knows them.
- **Files:** `memory/lore.py`, `memory/__init__.py` (`context`); `tests/narrator/test_memory_run.py` (the 60-turn harness, for J4); `GameState.released: list[str]` (empty until S4); `narrator/assemble.py`; `ui/cli/session.py`; `docs/architecture.md` sections 4 and 5.

### S3 Budget and the 60-turn run (J5)
- **Morgan tries:** nothing visible; the brief's token line.
- **Files:** `memory/budget.py` (trim); extends `tests/narrator/test_memory_run.py`; session commit stores the estimate; a run log in `docs/playtests/`.

### S4 Secret release (J7)
- **Files:** `engine/reveal.py`, `engine/state.py`, the commit path in `narrator/loop.py` and `ui/cli/session.py`, `memory/lore.py`. Waits on S3 (shares `assemble.py` and the brief; serial avoids conflicts).

### S5 Story so far on the Journal (only if form `show` is yes)
- A mock-up first (`ui-mockups`), then the Table page card.

## Verification

Each slice: its checks seen failing first, then `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`, under the 60 s pytest budget. After S3, the run's token log goes into `docs/playtests/`. Then the owner's long phone session.

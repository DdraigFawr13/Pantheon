# M4 Branching structure: the story has a shape

- **Status:** Approved 2026-12-14 (form round `questions-m4-1`, inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT: every decision as recommended, no default vetoed).
- **Planned in:** roadmap M4 (approved scope) and `docs/architecture.md` section 1 (option C, the hybrid: authored beats with preconditions, the narrator improvises between them). **Decisions:** D-135.

## Problem

Today the story has no spine. The narrator invents everything; the engine keeps score. What exists (read 2026-12-11 on `main` cb0f341):

- Hooks are free text. `Hook.due_condition` is a string the narrator wrote (`engine/state.py` `Hook`), and `narrator/assemble.py` `due_material` lists the last open hooks with it. Nothing in the engine knows when a hook is due.
- D-048 asks the narrator, by prompt rule only, to offer one way back to a due hook or moved clock (`prompts/narrator.md`, Choice design).
- Five global clocks (`world/data/clocks.yaml`) tick once a season, faster when neglected (`engine/calendar.py`), and move by story only through `advance_clock` with a listed cause. A filled clock prints its line to the narrator (`assemble.py`) and nothing else happens.
- Beats exist only as bounties (`record_beat`, D-082/M2d) and the one sealed trace beat (D-120). No arc format, no scheduler.
- `pantheon fork N` branches a timeline (ENG-08, `ui/cli/app.py` `_fork`); session play always continues the latest timeline and has no fork step.
- Canon defines Oath conflicts (`world/power_tiers.md` Oaths: "the narrator declares it and the player chooses which Oath to honour; the other is breached"); the engine has no conflict event (D-052 (6) left it for later). A character may hold two Oaths (`terms.max_oaths`).

## Goals (roadmap M4 acceptance)

- After five turns spent off the planned threads, each turn still offers one way back to the most urgent due beat or hook.
- Two forks from the same turn with different choices diverge in clock state and available beats.
- An unresolved hook from turn 5 produces a due-hook entry when its condition holds.
- An Oath conflict produces a forced choice: keep one Oath and breach the other.

## Non-goals

- Web UI and a timeline picker (M5). The eval harness (M6).
- More than the first arc's content (question 2 on the form).
- New combat, magic or skill rules.

## Design (proposals; the form decides the marked ones)

### D1 Arcs and beats as data
- `world/arcs/` (D-135 (1): kept from the owner like sealed canon; the owner sees only an outline): an arc has `id`, `name`, `region`, `beats`. A beat has `id`, `when` (a precondition in the reveal-gate language, `world/gates.py`, widened with `clock.<id>`, `day`, `place`, `hook.<id>.resolved`, `beat.<id>`), `expires` (days after it becomes due, or never), `on_done` and `on_missed` effects (flags, Standing, clock moves, rumours, a hook), and a one-line `brief` for the narrator.
- A beat never forces a scene. It is offered; the player may walk away.

### D2 The scheduler
- After every commit, the engine checks each unfired beat's `when`; a beat that holds becomes **due** (`beat_due` event, dated). The narrator's due material lists due beats, most urgent first (nearest expiry, then arc order).
- `record_beat` (today bounties only) closes any due beat: `done` or `failed`, with the same evidence rules as bounties.
- A due beat past `expires` is **missed** (`beat_missed` in `pass_time`): its `on_missed` effects run off-screen and the world moves on.

### D3 Hooks the engine can read
- `register_hook` gains an optional structured `due` in the same precondition language (for example `day >= 1150.40` or `place == cinder_ford`). The free-text `due_condition` stays as the narrator's words.
- When `due` holds, the hook is marked due (`hook_due` event) and leads the hook list. Old hooks and hooks without `due` behave as today.

### D4 One way back every turn
- The engine picks the most urgent due thread (beat first, then hook, then a filled or moving clock) and puts it in the turn's material as `Way back: <thread>`. `suggest_actions` is accepted only if one action carries `leads_to: <thread id>` while something is due (NAR-07 retry, then the fallback turn adds a template action). This replaces D-048's prompt rule with an engine check. Never labelled "main quest". Since D-225 a thread passed over on three menus in a row rests until the player is back in its region.

### D5 Clocks that matter
- A clock that fills runs its `on_filled` effects from data and records `clock_filled`; it then stays full (D-135 (3)). A beat's effects may move a clock (`clock_moved` with cause `beat:<id>`), which joins today's causes.
- The seasonal tick stays as it is (D-038).

### D6 Oath conflicts
- Applies to both rulesets (D-136).
- New tool `raise_oath_conflict {kept_a, kept_b, situation}`: both Oaths sworn and not breached, at most once a turn. The engine records `oath_conflict_raised` and the turn's options become a forced choice: honour one, the other is breached (`oath_conflict_resolved`, then today's `oath_breached {by: "conflict"}` path with its Standing loss and atonement hook). Canon as written; no third way.

### D7 Forks in session play
- `pantheon session fork N` branches from turn N of the current timeline and makes it the one session play continues; `session timelines` lists them. The phone page shows which timeline is live. Uses `Database.fork` as is.

## Slices (each one session, estimate)

- **S1** Hooks the engine can read (D3) and the widened precondition language. Check: `test_m4_hook_due_from_turn5`. Built (D-143).
- **S2** Arc format, scheduler, due and missed beats, `record_beat` for arcs (D1, D2), with a test arc in `tests/fixtures/`. Built (D-144).
- **S3** One way back every turn (D4). Check: `test_m4_turns_off_thread_still_offer_way_back`. Built (D-145, amended by D-225).
- **S4** Clocks that matter (D5) and session forks (D7). Check: `test_m4_forks_diverge_in_clocks_and_beats`. Built (D-146).
- **S5** Oath conflicts (D6), with a mock-up of the forced-choice menu for the owner first (VER-06). Built (D-147).
- **S6** The first arc: a spoiler-free outline on a form for the owner, then the beats in `world/arcs/` as a `canon:` change checked by a reviewer agent (one short arc in the Ford Reaches, 5 to 8 beats; each beat has at least two ways through with different lasting effects, and at least one beat moves the world whether or not the player engages, D-135 (2)). Built (D-148).

## Answered (form round `questions-m4-1`, D-135)

1. Claude writes the arcs; the owner approves a spoiler-free outline only, and a reviewer checks the rest.
2. One short arc in the starting region, 5 to 8 beats.
3. A filled clock runs written effects and stays full.

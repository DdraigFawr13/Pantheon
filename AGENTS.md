# Agent instructions

Pantheon: a single-player, text-based LitRPG narrated by an LLM over a deterministic Python engine. One owner, local play, 20 to 40 minute sessions.

Shared rules come from AI-Master-Instructions and load through CLAUDE.md (`.claude/master/RULES.md`). This file holds only what is specific to this project. Keep it under 80 lines.

## Read first

1. `docs/HANDOFF.md`: current state and next step.
2. `docs/DECISIONS.md`: settled rules. Don't reopen them.
3. `docs/LESSONS.md`: entries for the area you are about to work in.
4. `docs/SPEC.md`: requirement IDs (section 2) and working agreements (section 5). Then `docs/roadmap.md` and `docs/BUILD_PLAN.md` for the current milestone, and only the `docs/architecture.md` sections it needs.
5. `world/`: open a file only when the task needs its content; the loader and tests need only frontmatter.

## Local checks (run before pushing)

- Every push: `node .claude/master/sync.mjs --check`.
- From M0 on: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -n auto --cov --cov-report= --cov-fail-under=90` (`--cov-report=` skips the table, not the 90 % gate; drop it to see the table).
- Kit fights: the simulated fights of the balance kits (tests marked `kit_fights`) are not in that run (owner, 2026-12-26, D-251). When a change touches fight rules, skills or kits, also run `uv run pytest -n auto -m kit_fights` before the push (about 80 s). `pytest -m ""` runs every test.
- Time budget: the every-push pytest run stays under 90 s on a cloud container, on Python 3.14 as CI has it (containers differ by half, so time old and new code in turn on one machine; GitHub's machines differ as much, so CI runs the tests in two halves, each under 90 s; move a file across in `ci.yml` when one half grows past the other; far slower on 3.13; D-219, D-229, D-241, D-310). `uv sync --python 3.14` once in a fresh container. `-n auto` runs one process a core (D-186); leave it off for a single test file. A slice that adds tests times the full run before it merges and says the time in its PR (LESSONS checks ×2); find the slow ones with `--durations=10`. A test of simulated fights takes the `uncounted` fixture, so coverage does not slow it on Python 3.13 (3.14 counts it at almost no cost). Read canon with `yamlio.read_yaml`, never `yaml.safe_load`, so a run parses it once (LESSONS speed ×2).

## What CI runs

- **CI** (`ci.yml`): on every PR update and `main` push, four Linux jobs: `lint` (drift check, ruff, mypy), `tests 1` and `tests 2` (half of the tests each, side by side, D-251 "S20 as built") and `check`, the gate: green only when the others are and both halves together cover 90 %. Changes only to `docs/**` or `README.md` skip it, but not the Table page (`docs/play/pantheon-table.html`, D-262); `world/` changes do not (the loader validates canon). A Windows test job runs only from "Run workflow" (D-023).
- **Kit fights** (`kit-fights.yml`): the simulated kit fights, on a ready PR and on `main` when `src/pantheon/engine/`, `src/pantheon/world/`, `world/`, `scripts/` or the kits' tests change. Where it starts, it must be green before the merge, as CI must. At a milestone's end start it with "Run workflow".
- **Delete merged PR branches** (`prune-merged-branches.yml`): on PR close.
- No deploys.

## Project rules

- The engine owns every number; the narrator proposes changes through typed tool calls and the engine accepts or rejects them (ENG-01, ENG-02). Narrator prose never states a number the engine did not return that turn (NAR-04).
- `src/pantheon/engine/` never imports `narrator`, `llm` or `ui`; a test enforces it (SPEC section 4).
- `world/` is canon and read-only. Edit it only when asked, with a `canon:` commit prefix (WLD-03). List gaps in `docs/canon_gaps.md`; never fill them silently.
- Skills are the exception (owner, 2026-12-02, D-098): Claude may invent a new skill when the story needs one or a gap shows up, built from existing forms and effects, without asking. Record each one where D-098 says.
- Pantheon plays like a LitRPG, and skills feel varied and interesting and can be used in clever ways, as in Path of Ascension (owner, D-251). A new or changed skill does something no other skill does, or opens a real choice; a simple boost is fine now and then, a renamed copy with other numbers is not. Say one clever use of it when you propose it.
- Design skills, new or reworked, by `docs/specs/skill-design.md` (D-253): one brief, one design file, everything else made from it. Test each by `docs/skill-testing.md` (D-255): `scripts/skill_lab.py --draft` before a game file changes, `--changed` before the PR.
- A skill's growth, evolutions included, stays true to what the skill is for (owner, D-317).
- Name new skills, Talents, items and the like by `docs/names.md` (owner, D-200): one to three plain words that say what it does; rarer ones may sound grander or run a little longer.
- Text from `world/secret/` and `world/sealed/` never appears in a prompt, log line or fixture except a test of the reveal gate (NAR-02).
- Sealed canon (`world/sealed/`, `src/pantheon/sealed/`) is not shown to the owner: describe it only by file name and outline item; a reviewer agent checks every change (WLD-04).
- Arc beats (`world/arcs/`) are kept from the owner the same way: show only the spoiler-free outline (arc name, beat count, region, gods and factions); a reviewer agent checks every change (owner, 2026-12-14, D-135).
- Hidden titles (`world/feats/`, `tests/engine/test_feats_canon.py`) are kept from the owner too: give only their count; a reviewer agent checks changes (D-163).
- Job and small rift pieces (`world/jobs/`) are kept from the owner too: give only counts and ranks; no test names one; a reviewer agent checks changes (D-166).
- Companion stories (`world/companions/`) are kept from the owner too: give only their count; no test names one; a reviewer agent checks changes (D-170).
- The deeds and hunts that lead to rarer abilities (`world/hunts/`, `tests/engine/test_hunts_canon.py`) are kept from the owner too: give only their count; a reviewer agent checks changes (D-208).
- Adventure designs in `docs/research/spoilers/` are kept from the owner too: tell an adventure only by its shape, mood and length (D-234).
- No model identifier or API key in source; they come from `config.toml` or the environment (OPS-02).
- Write the failing test first for every ENG requirement and put the requirement ID in the test name and commit message.
- `docs/SPEC.md` and `docs/roadmap.md` are approved scope: build them without asking, and record each assumption in `docs/DECISIONS.md` with Status "Assumed". Anything outside them follows WS-02.
- Dependencies named in SPEC section 3 are approved. Ask before any other (SAFE-01) and record it in DECISIONS.
- Whenever `docs/BUILD_PLAN.md` or `docs/roadmap.md` changes, render it with `python3 scripts/render_plan.py <file>.html`, republish it to the plan artifact (https://claude.ai/artifact/HkerL2UNT7oeQcFPW2dZmy; from another session pass that URL as `url`) and give the owner the link in the same reply (D-018).
- One play-session thread owns a run at a time; no other thread plays that run (owner, 2026-12-02). Several runs may play at once, each with its own save and page (`scripts/saves.sh --run`, owner, 2026-12-15, D-149).
- The owner's other coordination rules are in the shared rules: GIT-07, GIT-08, WS-02, CI-07, DEL-01, CTX-03 and the `ledger` skill.
- Run at most three threads at once. More than three at once waits for the owner's go-ahead, given each time; an earlier go-ahead does not carry over (owner, 2026-12-26). Two threads that change the same files or rules run one after the other.
- While it works, a thread posts one short plain line in its own thread as it starts each step or finds something worth knowing (owner, 2027-01-01): easy to follow on a phone, no story spoilers, even when the owner has nothing to do and beside the checklist.
- A finished track leaves the progress page's Building tab at once; it stands under Done only (owner, 2026-12-25).
- On the progress page, every track heading starts with its milestone number and every row with its slice number (`MF16`, `MF16.S7b`), whatever the higher level is called (M, MF, MP, MA, MV or a later one). Take the numbers from `docs/roadmap.md`; work that has none says "no number" (owner, 2026-12-26).
- The project instructions pasted on claude.ai live in `docs/CLAUDE-PROJECT.md` (D-104 in the master); edit there first, then paste again.
- Every way a turn hands control back to the player (done, preview, pick, refusal, dropped turn) changes the screen's `version`, or the page stays locked on "Sent"; test each (LESSONS ui ×2).
- Before adding a function or a `const` to the Table page's script, grep its name: a second one stops the whole page, or quietly replaces the first (LESSONS ui ×2; `tests/test_unique_page_d261.py` looks for them).
- A second checkout gets a `.venv` of its own (`uv sync` in it), never a link to the first one's: `uv sync` and `uv run` there point the shared package at the second (LESSONS tooling ×2).
- Before you hold back or refuse an act, grep every caller of the function that does it: a rest has two tools that give it (`advance_time`, `apply_effect`), and both must refuse (LESSONS story ×2).
- When `Hook` or `Npc` gains a kind or a state, grep every reader of `state.hooks` or `state.npcs` and settle each one (LESSONS engine ×2).
- A test that needs just any skill of some kind takes one that `docs/specs/varied-skills/` says stays as it is, never one due a new rule (LESSONS tests ×2).
- A test that compares fights, or holds one to a line, first measures the gap over many seeds and plays enough of them to show it (LESSONS spec ×2).
- Fixed text that the page shows about a story names only what the rules settled, never how the player usually gets there: test each line against every way that can show it (LESSONS story ×2).
- After each milestone, report requirements satisfied, deferred and known defects, and save a playtest transcript to `docs/playtests/` if it touched the narrator loop.

## Overrides

Master rules this project deliberately changes. Each line names the rule id and the reason; the same entry is in `.ai-master.json` "overrides".

- None.

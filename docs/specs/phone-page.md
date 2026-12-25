# M2.5 Phone page

- **Status:** Approved 2026-12-01 (form https://claude.ai/artifact/VPbDZofQJm1BGX6mDrvoe1, every recommendation).
- **Planned in:** M2.5 form (link in HANDOFF "Design forms"). **Decisions:** D-069; background D-015, D-021, D-032, D-033, D-036, D-041, D-051.

**Terms.** *Table page*: the claude.ai artifact https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b, source `docs/play/pantheon-table.html` (D-041). *Screen doc*: the JSON `pantheon session screen` writes (`SessionRunner.screen`, `src/pantheon/ui/cli/session.py:812`), stored in the page's database as collection `game`, doc `screen`. *Roll moment*: the page's short reveal of a check's roll.

## Problem

The roadmap's M2.5 (`docs/roadmap.md:49`) was written on 2026-10-30, before D-041: a FastAPI page on the Windows PC (D-021), narrated through the Anthropic API (D-032). Since D-041 the owner plays in Claude Code at no API cost, and the Table page already does most of M2.5 on a phone: the story, the Ledger lines, status bars, five tabs (Story, Character, Journal, Gear, Codex), move buttons in fights, a typed action box, the preview's Go and Back off, character creation and the Oath offer box (`docs/play/pantheon-table.html:182-221`). What the owner still lacks on the phone: the page shows only the latest turn (`session.py:820`, `recent_turns(tid, 1)`), the sheet graphic promised for M2.5 (D-033) and the roll moment promised for M2.5 (D-036) were never built. In the owner's words: "Honestly just a nicer and simpler and easier UI would be cool. As long as it still integrates my subscription of course and doesn't use API pricing".

## Goals

- The Table page is the phone page: M2.5's acceptance becomes "the opening plays end to end on Morgan's phone from the Table page, with a Claude Code session narrating".
- The page shows the last 3 turns before the current one (player words and prose), folded, with the Chronicle link for anything older.
- A check at Hard or harder (the ones that stop at the preview, D-051) shows its chance, then reveals the roll and the result after about 1 s; reduced motion shows it at once.
- On a level-up, a class choice or a sworn Oath, the page opens the Character tab once, with the stat and pool bars drawn (D-033's "real graphic"). Amended by D-240: its card stands below the scene, and a button there opens the tab.
- A nicer, simpler page: the mock-up proposes what to fold, merge or drop (for example fewer visible sections on the Story tab) and Morgan approves it before code.
- No new dependency and no API cost.

## Non-goals

- No local web server, no FastAPI, uvicorn, Jinja2 or HTMX, no Tailscale or firewall setup (the form's alternative path; see Alternatives).
- No change to the engine's rules or to what the narrator may say (GAME-02, GAME-03): the page still renders the screen doc and decides nothing.
- No streaming prose (cut in D-052) and no images.
- `pantheon play` (the Haiku path) and `start.bat` stay as they are.

## Journeys and checks

Each check fails at the branch's starting commit `198cd7b`: the screen doc has no `earlier`, `roll` or `moment` keys (searched `grep -n '"earlier"\|"roll"\|"moment"' src/pantheon/ui/cli/session.py`: no hits).

### J1 Scroll back on the phone

- **Given** a timeline with 5 committed turns
- **When** `pantheon session screen` runs
- **Then** the screen doc's `earlier` holds turns 2 to 4 in order, each `{"turn", "said", "prose": [lines]}`, and the current turn's `prose` is unchanged. **Check:** `test_m25_screen_earlier_turns` in `tests/test_play.py`. With fewer than 4 turns, `earlier` holds what exists (0 for a new timeline).

### J2 A Hard check's roll moment

- **Given** a previewed Hard check
- **When** the owner taps Go and the turn commits
- **Then** the screen doc's `roll` is `{"label", "chance", "rolled", "result"}` copied from the turn's `check_resolved` event (the same numbers as the Ledger line), and the page shows the chance first and the roll after about 1 s. A Routine check gives `roll: null`. **Check:** `test_m25_screen_roll_for_hard_checks_only`; a Playwright screenshot of the page with a saved screen doc, light and dark, at 390 px wide (VER-06).

### J3 The sheet opens on a big moment

- **Given** a turn whose events include a level-up, a class choice or an Oath sworn
- **When** the page loads that screen doc
- **Then** `moment` names it (`"level"`, `"class"` or `"oath"`), and the page shows its card below the scene, whose button opens the Character tab with drawn bars (D-240; before, the tab opened by itself). **Check:** `test_m25_screen_moment`; screenshot as J2.

### J4 The opening on the phone

- **Given** no character
- **When** Morgan creates one on the Table page and plays the opening with a Claude Code session narrating
- **Then** the opening plays end to end. **Check:** Morgan's note on the form or in chat (VER-07: a device check counts only with the owner's evidence).

## Decisions

- M2.5 is met by the Table page, not a local server (D-069 (1)).
- Earlier turns: 3; roll moment: Hard or harder only; sheet moments: level, class, Oath; mock-up first (D-069 (2)).
- FastAPI, uvicorn, Jinja2 and HTMX are "Not needed now" in BUILD_PLAN's dependency table, kept for a later local page.
- G-44 and G-45 (D-069 (3), (4)) are built in their own small engine slice, not in S1.

## Alternatives rejected

- **Build the local page as planned, narrated by Haiku (D-021, D-032):** costs about $0.005 a turn, about $0.13 to $0.16 a 30-turn session (estimate: measured prompts of 49,660 to 61,707 characters with 0 to 7 earlier turns, at 4 characters a token, 3 calls a turn (D-031), 1,500 output tokens, D-032's recorded price of $0.10 and $0.50 per million; caching would lower it), needs an API key, a firewall rule and Tailscale, and narrates with Haiku instead of the Claude Code narrator the owner has been playing with. It fails when the owner wants no API cost (D-041).
- **A local page that runs Claude Code headless on the PC for each turn:** no API cost, but unproven: each turn would start a fresh Claude Code run (slow, and the play guard and skill must load each time), and it needs the PC on. It fails when a turn takes over a minute; it would need a spike first.
- **Defer M2.5 until after M3.5:** costs nothing now, but leaves the scroll-back, roll moment and sheet graphic undone while the owner playtests.

## Risks

- The page needs a Claude Code session open to narrate (cloud or the PC). → Already true today; the page says so when no session can take a move (`pantheon-table.html:413`).
- A larger screen doc (3 earlier turns of 200 to 400 words) → about 7 KB more per write (estimate); the doc is one `ArtifactData set` per turn either way.

## Design

- `SessionRunner.screen` adds three keys: `earlier` (from `Database.recent_turns(tid, 4)` minus the current turn), `roll` (from this turn's `check_resolved` payload when its difficulty is not `routine`, else `null`) and `moment` (from this turn's events: level-up, class chosen, Oath sworn; the first in that order, else `null`). Event names in the code today: `check_resolved` (`engine/state.py:290`), `level_up` (`engine/progression.py:178`) and `leveled_up` (`engine/tools.py:518`; the builder checks which one a level-up commits, or both), `class_chosen` (`engine/commands.py:106`), `oath_sworn` (`engine/oaths.py:96`).
- The Table page renders `earlier` as a folded "Earlier" block above the story, `roll` as a reveal inside the Ledger list, and `moment` by calling its existing tab switch (`showTab("character")`) once per `version`, remembered in `sessionStorage`.
- The play skill's screen step is unchanged: the same `session screen` then `ArtifactData set`.

## Slices

### S1 Scroll-back, roll moment and sheet moment (one session)

- **Morgan tries:** play three turns on the phone, unfold "Earlier", preview a Hard check and tap Go, level up once.
- **Starts with:** a `ui-mockups` mock-up of the three changes on the Table page, approved by Morgan (it changes the page's layout).
- **Checks that fail now:** J1 to J3 tests.
- **Files:** `src/pantheon/ui/cli/session.py`: the three keys. `tests/test_play.py`: J1 to J3. `docs/play/pantheon-table.html`: render them and the approved simplifications. (`docs/roadmap.md` and `docs/BUILD_PLAN.md` were rewritten with the spec.) `.claude/skills/play/SKILL.md`: one line on the new keys if the narrator must know them (it should not need to).
- **Waits on:** nothing in the engine. Safe beside Oath S3 except `session.py`, which both may touch; merge main before pushing.

## Verification

- Every push: `node .claude/master/sync.mjs --check && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`.
- End to end: J4, by Morgan on a phone.

## Open questions

- None beyond the form.

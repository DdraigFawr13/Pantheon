# M5 Web app: play in a browser, narrated on the owner's plan

- **Status:** Draft 2026-12-15, waiting on form round `questions-web-1` (inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT). Nothing here is built before the owner approves it (WS-02).
- **Planned in:** roadmap M5 (approved scope: "FastAPI app, server-sent event streaming, HTMX status panel, Ledger view, Journal view, timeline picker with fork"; acceptance "playable on a phone browser on the local network; a session resumes after a server restart at the exact turn"). **Background:** D-021 (the game runs on the owner's Windows PC; home Wi-Fi first, Tailscale for away), D-032 (Haiku narrator for `pantheon play`), D-041 (Claude Code narrates session play on the subscription), D-052 (streaming prose cut), D-069 (the Table page is the phone page), D-149 (named runs).

## Problem

The owner asked (2026-12-15): "let's work on getting some web interface of some kind if possible", and earlier: "as long as it still integrates my subscription of course and doesn't use API pricing".

Today every turn goes: Table page button, a comment to a cloud Claude Code thread, the thread runs `pantheon session`, then writes the screen back to the page's database. It costs nothing per turn, but each run needs its own thread and its own copy of the page (D-149), and a turn waits on a cloud thread waking up. Roadmap M5 planned a local FastAPI app, but narrated by the Anthropic API, which the owner does not want.

## The finding that makes M5 work on the plan

`claude -p` (Claude Code's non-interactive mode) signed in with the owner's own plan is allowed for personal use and draws plan limits (code.claude.com legal page, read 2026-12-15, recorded in project memory). The headless docs (https://code.claude.com/docs/en/headless, read 2026-12-15) give what a local app needs:

- "`--resume` with a session ID to continue a specific conversation", and `--output-format json` returns "structured JSON with result, session ID, and metadata". So one Claude Code conversation per run can carry the narrator from turn to turn.
- Without `--bare`, "`claude -p` discovers and loads them as an interactive session would", hooks and skills included, so the `/play` skill and the play guard (NAR-02) still load. `--bare` is not an option: "bare mode doesn't use your subscription login".
- Permissions: a `-p` run starts in Manual mode, and "a call that needs approval is denied unless something approves it", so the app passes `--allowedTools` for exactly the play guard's commands.

Unmeasured: how long one turn takes this way. The 2026-12-01 phone-page spec rejected this route as "unproven ... it would need a spike first". Slice S1 is that spike.

## Proposal (the form decides the marked choices)

**Shape (form: route).** A local web app on the Windows PC, `pantheon web`, started by `start.bat`. FastAPI and Jinja2 (SPEC section 3, already approved); no new dependency. The phone opens it over home Wi-Fi (form: access).

**One turn.** The page posts the owner's move. The server runs `claude -p "<move as the Table page's comment text>" --resume <run's session id> --output-format json --allowedTools <play guard's list>` in the repo folder, waits, then reads `pantheon session screen` and returns the new screen. The narrator follows the same `/play` steps as in the cloud; only the channel changes (a prompt instead of a page comment). The engine still owns every number (ENG-01); the page renders the screen doc and decides nothing (GAME-02). While a turn runs, the page shows "The narrator is writing" and blocks a second move.

**Pages.** The existing Table page's look and tabs, served locally from the same screen doc instead of the artifact database, plus one new page: **Runs** (D-149's runs with their last save, Play, and New run). That page answers "how do I start another run" without a thread.

**Saves (form: saves).** Each run keeps its own local database (`data/runs/<run>.db`; today one `data/pantheon.db` per container, D-149's assumption, which a PC does not meet). Default: after each committed turn the app pushes the run's save to the `saves` branch as cloud threads do, so a run can move between the PC and a cloud thread.

**Turn wait (form: wait).** D-052 cut streaming prose because NAR-04 must see the whole reply first. Default: keep that; the page waits for the whole turn.

**Fallback.** If `claude` is missing, signed out or over its plan limit, the page says so in one line and nothing is saved (the pending turn stays pending, OPS-03). No silent switch to the API.

## Slices (each its own branch and draft PR)

- **S1 Spike (no page).** `scripts/web_spike.py`: plays 5 turns of a throwaway run through `claude -p --resume` on the owner's PC and prints each turn's wall time and whether the play guard held. Pass: the owner's run shows a median turn under 60 s (a bar to confirm on the form). Run on the PC by the owner or a Remote Control session. If it fails, stop and come back with the numbers.
- **S2 Local app, one run.** `pantheon web`: serve the Table page from the screen doc, post a move, run the turn, show the result; resumes at the exact turn after a restart (roadmap acceptance). Per-run database path.
- **S3 Runs page.** List, Play and New run; saves pushed per run.
- **S4 Away from home (only if the form picks it).** Tailscale steps for the owner, no code beyond binding to the right address.
- Later in M5 as the roadmap lists: Journal view (the chronicle), timeline picker with fork.

## Non-goals

- No hosted app and no public address. A hosted app would need an API key (the plan login is for the owner's own use) and a first-deploy security check (SAFE-01).
- No API narrator by default; `pantheon play` (Haiku) stays as it is.
- No change to rules, canon or what the narrator may say.
- The cloud Table page keeps working; nothing removes it.

## Risks

- **Turn time.** Each turn starts a Claude Code process and loads the repo's skills and hooks. If S1 shows over a minute a turn, the route fails; the fallback is the cloud Table page as today.
- **Plan limits.** Local turns draw the same plan limits as cloud threads. Not measured.
- **PC must be on** and signed in to Claude Code.
- **Security.** On home Wi-Fi the page has no login (D-021 accepted this). Anyone on that network could send moves. The app binds to the local network only, never the internet.
- **Windows.** Subprocess and paths must work on Windows; CI's manual Windows job (D-023) covers S2's tests.

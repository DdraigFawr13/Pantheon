# M5 Web interface: one Table page for every run

- **Status:** Approved 2026-12-15 (D-151): rounds `questions-web-1`, `questions-web-2`, then "Approved, start building" on `spec-approval-web-1` (inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT).
- **Planned in:** roadmap M5 ("Web UI"). **Research:** `docs/research/2026-12-15-web-play.md`. **Background:** D-041 (Claude Code narrates on the plan), D-069 (the Table page is the phone page), D-149 (named runs, one page per run).

## What the owner said (round `questions-web-1`)

- **Route:** "Keep the cloud Table page, add a Runs page to it (no PC app)", with the note: "Unless the previous needs cannot be met by the form then I guess we have to do the pc app but I'd really like to have something better".
- **What bothers them today:** "No ability to like change games easily and the interface could just be better and cleaner. I also don't really know where the game is and it can get lost in older forms. Also it is not full screen".
- Access: home Wi-Fi first. Saves: keep the `saves` branch. Wait: 30 to 60 s a turn is fine if the page shows it is working. No default vetoed. Asked for more research (done, see the note).

Round `questions-web-2` (2026-12-15): every recommendation. Switching: "One page for every run, with a switcher (one thread plays them in turn)". Phone: "Android", so S2 builds the Full screen button. Look: "Mock-up first: I propose what to cut, merge or move, you approve". No default vetoed.

So M5 changes from roadmap's local FastAPI app to the cloud Table page. The PC app (an earlier draft of this spec, PR #138's first commit) stays a later option if this falls short.

## Problem, one need at a time

| Need | Today | Proposal |
|---|---|---|
| Change games easily | One page and one thread per run (D-149); switching means finding another link | **One page for every run** with a run switcher and New run (form: pages) |
| Know where the game is | The page is one artifact among dozens of forms | Done 2026-12-15: both Table pages (`main`, `fresh`) pinned to the owner's claude.ai sidebar (`pin_artifact`); the link also goes at the top of the progress page |
| Full screen | The page sits inside claude.ai's frame | A Full screen button (the frame allows fullscreen from a tap); iPhone support unverified (form: phone) |
| Better, cleaner look | D-085's page, five tabs | A mock-up first (`ui-mockups`), then the owner approves before code (form: look) |
| Show a turn is working | The page waits silently | A "The narrator is writing" line from the moment a move is sent until the screen doc changes |

## Proposal

**One page, many runs.** `main`'s page (https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b) becomes the one Table page, so the owner's link stays. Its database gains collection `runs` (one doc per run: name, character, last turn, last played) and the screen doc moves to `game/<run>`. A run switcher at the top lists them; "New run" asks for a name. A tap sends a comment (`Pantheon run: <name>` or `Pantheon new run: <name>`), as moves are sent today.

**One table thread.** A page's comments wake the thread that published it (project memory; not in the artifact docs, so an assumption to confirm in S1). So one thread, the table thread, plays every run, one at a time: on a switch it pushes the current run's save and pulls the other (`scripts/saves.sh push`, then `pull --run <name>`). Still one thread per run at a time (AGENTS.md), since only the table thread plays. A run can still be played from its own thread instead, for a playtest, as now. The run `fresh` page (https://claude.ai/artifact/KJd4JjMFmXSQFCpQ6F9FtP) keeps working until the owner moves to the one page.

**Nothing in the engine changes.** The page renders the screen doc and decides nothing (GAME-02); no rule, canon or narrator change; no new dependency; no API cost.

## Slices

- **S1 One page for every run.** Run switcher and New run on the Table page; `runs` collection and `game/<run>` screen docs; the play skill's switch steps; link at the top of the progress page; the "writing" line. Check: switch from `main` to `fresh` and back on the page, and each shows its own last turn.
- **S2 Full screen.** A Full screen button (the owner plays on Android). Check: on the owner's phone, one tap fills the screen and Back leaves it (owner's evidence, VER-07).
- **S3 Cleaner look.** Mock-up first on the inbox, then the build. Approved 2026-12-15 (D-157): https://claude.ai/artifact/Sk5Q3HhHmSnPEB9p3Bse43, plus a light/dark toggle.

## Non-goals

- No PC app, local server or hosted app now (owner's choice; kept as a later option).
- No streaming prose (D-052).

## Risks

- **Turn time** stays a cloud thread waking up; not measured on this page. The "writing" line makes the wait visible, not shorter.
- **One long-lived thread.** The table thread's context grows over many sessions. If it ends, a new thread republishes the page to the same link; whether comments then wake the new thread is the S1 assumption to confirm.
- **iPhone fullscreen** may not work (research note, Not searched).

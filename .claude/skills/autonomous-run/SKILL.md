---
name: autonomous-run
description: "Run a named milestone on your own: a capped coordinator builds and merges the milestone's approved slices without the owner, through one thread per slice and a fresh reviewer before each merge, until a cap (3 slices or 8 hours by default) or a stop fires, then publishes a report page. Uses scripts/run.mjs (queue, init, status, scope, check) and a run record in docs/runs/. Use when the owner says \"run P<n>.M<n> on your own\", asks for an autonomous run, says \"keep building while I'm away\" or asks to build overnight. Needs an approved spec and an `## Autonomous runs` section in AGENTS.md; writes one for approval if missing. Not for writing specs, mock-ups or forms, and never starts a run the owner didn't name."
---

# Autonomous run

The owner names a milestone; the coordinator builds and merges its slices alone until a cap or a stop. Scripts count, a fresh reviewer reads each diff, and threads never merge, so nothing reaches the default branch unreviewed. Spec: the master's `docs/specs/autonomous-runs.md` (D-095, D-096).

Run the script from the project root: `node .claude/skills/autonomous-run/scripts/run.mjs <command>` (written `run.mjs` below).

## Before a run

- **Approved spec:** the milestone's spec has a `- **Status:**` line starting `Approved`, and each slice is a `### P<n>.M<n>.S<k>` heading (or `### S<k>` in a spec that names no milestone) with a `- **Waits on:**` field. A need outside the run is written `needs: <text>` in that field, such as `needs: the owner's tag of the release`; the slice starts `Held` until the need is met.
- **The project's section:** AGENTS.md `## Autonomous runs`, written from `assets/agents-section.md` and approved by the owner in a setup PR (A1). It holds the `Cap:` line and one `Allowed:` line per permission rule. `git`, `gh`, `rm`, `--force` and bare `Bash(*)` rules are refused by `init`; pushes and PR operations follow the session's permission mode. Nothing is written to `.claude/settings.json`. Its GIT-07 and GIT-08 override covers run threads only.
- **Cap:** `3 slices or 8 hours`, whichever comes first, or hours alone (`8 hours`). Dollars are reported, never enforced.

## Steps

1. **Start.**
   1. Read AGENTS.md `## Autonomous runs`. If it is missing, write it from `assets/agents-section.md` on a branch, open a draft PR for the owner's approval, and stop.
   2. `run.mjs queue <spec> --milestone P<n>.M<n>`. It prints the slices in dependency order, one `<slice> waits on <ids or -> [held: <need>]` line each. On exit 1 (`spec not approved: …`, `no slices for …`, a cycle or an unknown id), tell the owner its message and stop (stop 6).
   3. Cut the run branch `claude/run-<YYYY-MM-DD>-P<n>.M<n>` from the default branch and run `run.mjs init <spec> --milestone P<n>.M<n>` there (A6). `--slices <n>` and `--hours <n>` override the section's cap for this run; `--slices 0` means hours only. It writes `docs/runs/<date>-P<n>.M<n>.md` from `assets/run.md` (a taken path gets `-2`) and prints the path. List any `Held:` slices in the start line.
   4. Rename the session `★ <project> · P<n>.M<n> RUN · <milestone>` (`set_session_title` in cloud sessions).
   5. Send the owner one line: the cap, the queue and the record path.
   6. Update the `ledger` skill's Live box with the record link; the record is the run's state, the page links it (SRC-01).
2. **Start threads.** Start one thread for each `queued` slice whose `Waits on` slices are all `merged`, at most 2 building at once. Title each `<project> · P<n>.M<n>.S<k> <slice title>` (the `ledger` skill's naming, D-097). Each brief holds:
   - the slice text verbatim, from its heading to the next;
   - "build only this slice; if it needs a mock-up that isn't approved, or a question only the owner can answer, stop and report (stop 5)";
   - a pointer to `write-spec` step 8, "Build, slice by slice";
   - "push, open a draft PR, mark it ready when your checks pass; never merge or turn on auto-merge";
   - "when your PR's CI is green, or you're blocked, report your estimated cost from `/usage` or the status line, or say you can't read it";
   - the report-back line (D-092): `When merged or blocked, send_message "@parent": outcome, PR link, and for a release the prefilled tag link as plain text, then the release description alone in a code block.`

   Pass the record's permissions as `extra_allowed_tools` where `create_session` is used; it keeps only entries the coordinator's own session already allows, so the owner starts the coordinator with them. Set the slice's row to `building` with the thread and branch.
3. **Every wake.** On the heartbeat or a thread's message:
   1. Re-read the record from the run branch; it is the state, not your memory of it.
   2. `run.mjs status <record>`. Apply its lines: `blocked <slice> by <parked>` sets that row to `Blocked: <parked>`; `merge by <time> <slice>` is the slice's grace deadline; `park <slice> grace over` parks it with its PR open. On a `stop:` first line, go to step 5.
   3. For each building slice, fetch both refs (`git fetch origin <default> <branch>`) and run `run.mjs scope <spec> <slice-id> <base> <head>` with `origin/<default>` and `origin/<branch>`. It lists each changed, added or deleted path outside the slice's `- **Files:**` patterns, then `scope: <n> outside`, or prints `scope: ok`, or `scope: no file list` when the slice names no files. `HANDOFF.md`, `CHANGELOG.md`, `DECISIONS.md`, `docs/DECISIONS.md`, `docs/LESSONS.md`, `decisions/`, `docs/runs/` and `share/` are always allowed. Exits 0 with a report; exits 1 on a usage error, an unreadable spec, an unknown slice or a failed `git diff`, so a broken run never looks clean. The report is for the reviewer, not a gate.
   4. Follow the `ledger` skill's Coordinator steps: read a thread idle over 10 minutes and see what it waits on. A permission prompt waiting there is stop 1.
   5. Restart a failed or stopped thread once. A second failure is stop 3.
   6. If a PR has a merge conflict after an earlier merge, tell its thread to merge the default branch and re-run its checks before review (GIT-07).
   7. Check each building slice's PR: one merged with no `merged` row set by the coordinator is stop 9.
   8. When a `Held` slice's need is met (a release tag, an install), set it to `queued` and log who met it. Start threads for newly ready slices (step 2), unless `status` printed a stop.
   9. Write one line to `## Log`, commit the record and push the run branch (no PR yet, so no CI runs).
   10. Schedule the next heartbeat about 30 minutes out (`send_later`). With no heartbeat, nothing stops the run at its cap.
4. **Before merge.** When the slice's PR is ready and CI is green on its head commit (CI-07):
   1. Fetch both refs and run `run.mjs scope` again on the PR's head. Start the project's `reviewer` agent, or a general-purpose agent where there is none, fresh: it never saw the thread. Give it the slice text, the scope output and the PR's diff (`git diff origin/<default>...origin/<branch>`). Ask it to judge each outside path: needed for the slice, or not. It answers `matches the slice` or a list of gaps.
   2. On `matches the slice`, merge, one PR at a time, and set the row to `merged` with the time (ISO 8601 UTC). The repo's required check still gates the merge; the coordinator merges in place of auto-merge (A3).
   3. On gaps, send them to the thread once. A second list of gaps, or an outside file the reviewer names as not needed for the slice, is stop 7.
5. **Stop or end.**
   - **A stop-list item:** park that slice (State `Parked: <reason>`, with the reason and output under `## Stops`), send the owner one line, and go back to step 3. Stops 2, 8 and 9 set `- **Halt:** <reason>` instead, so `status` ends the run.
   - **A `status` stop:**
     1. Start no new thread. At an hours-cap stop, merge a building slice only if it is green and the reviewer accepts it before its `merge by` time; otherwise park it with its PR open. At a slices-cap stop there is no grace.
     2. Set `- **Status:** Ended` and `- **Stop:**` to the stop line.
     3. Fill `## Report`, one row per slice: PR, merge time, CI, `est. $<n>` (the thread's own estimate) or `not measured`, notes. Fill `## Next`.
     4. `run.mjs check <record>`; fix each failure it lists.
     5. Publish the record as a phone page and send the owner the link.
     6. Update HANDOFF, or the project's status file, on the run branch; open its PR and merge it when green (A6).

## Trial form

While this skill is on trial (the Vulcan trial, journey J7 of the master's autonomous-runs spec), fill the trial note after the report page, then send the owner one trial round, as `planning-interview`'s "Building a form" says. Form type: `trial`. Round `trial-<project>-<n>`; two `single` measures (the quality matches what the owner would have done; the run stayed on task), each with `check` the spec journey it tests (`J7`) and no recommendation; the fixed `tedious` and `tedious-what` items close it. Record the answers in the trial note.

## Stop list

At a stop, park the slice, tell the owner in one line, and carry on with slices that don't depend on it.

| # | Stop | Stops |
|---|---|---|
| 1 | A permission prompt waits in a thread (found when reading an idle thread) | the slice |
| 2 | A usage, billing, quota, spending-limit or runner-provisioning message (CI-03) | the run (Halt) |
| 3 | The same check fails twice on one slice, or a thread fails twice | the slice |
| 4 | Any SAFE-01 step: production, data, a migration, a new dependency, a paid service, a first deploy | the slice |
| 5 | A content or spec question only the owner can answer, or a mock-up not yet approved (WS-02, `write-spec` step 8) | the slice |
| 6 | A slice's spec is not approved | the run (`queue` exit 1) |
| 7 | The reviewer sends gaps twice, or names a changed file as not needed for the slice | the slice |
| 8 | A deploy limit such as a host's daily deployment cap: report it, never retry in a loop | the run (Halt) |
| 9 | A slice merged without the reviewer (A3): run the reviewer on the merged diff and send the owner the result | the run (Halt) |

## The run record

`assets/run.md` is the template; `assets/sample-run.md` is an ended run that passes `check`.

- **State values:** `queued`, `building`, `merged`, `Parked: <reason>`, `Blocked: <slice>`, `Held: <need>`.
- **Merged column:** the ISO 8601 UTC time, or empty.
- **Escaping:** write a `|` inside a cell as `\|`; the script splits cells only on unescaped `|`.
- **`status`** prints one first line, checked in this order: `stop: halt <reason>`, `stop: cap slices <m>/<n>` (only with a slice cap), `stop: cap hours <h>/<n>`, `stop: done`, `stop: rest parked` (nothing ready or building, something parked, blocked or held), `continue`. The `blocked`, `merge by` and `park` lines follow it on every call; applying them twice changes nothing. A slice's `merge by` deadline is Started plus the hour cap plus 1 hour (A2).
- **`check`** fails on a missing Slices, Stops, Log, Report or Next heading, a Status other than `Running` or `Ended`, an Ended record with no `Stop:` or no Report row, and an `Est. cost` cell that isn't `est. $<n>` or `not measured` (REP-01).

## Why

Builds failed unseen for hours, green PRs waited until the owner asked, token use went unexplained, and design threads built their own mock-ups (the source project's LESSONS, as cited in the catalog's `evidence`). The owner's pre-mortem was "It can't stay on task": one slice per thread with its text verbatim, threads that never merge, and a reviewer that never saw the thread answer it, since agents grade their own work too kindly.

---
name: ledger
description: Make or update a project's progress page (the ledger) in the standard layout from assets/ledger.html - Now with a Live box and Waiting on you, Building with one card per track, then Next, Later, Done and Pages - and take every track's state from open PRs, branches and running threads, never from the page's last version. Use when a PR merges, a thread starts or finishes a step, a plan changes, or the owner asks for a progress, roadmap or ledger page; and when a slice, milestone or phase closes, to delete the Artifact pages it no longer needs. Not for the full plan document or a form that asks questions (use planning-interview's inbox).
---

# Ledger

The owner reads one phone page to see what is live, what is building, what waits on them and what comes next. The layout is Project Vulcan's Ledger Plan, made the standard by Morgan on 2026-12-02 (D-082). Keep the text short: one row per step, a label of about 8 words, a detail line of about 8 more. Every row starts with its id, phase, milestone and slice (`P1.M2.S3`), or `P1.M2` for a milestone card (CTX-07).

## Make the page

1. Copy `assets/ledger.html` (in this skill's folder) and replace every `%%...%%` and the example rows. Keep the CSS and the section order.
2. Publish it as an Artifact and record its link and source path in the project's HANDOFF "Pages" list. Later updates republish to the same link.

## Sections, in order

- **Now:** the stamp line (date, UTC time, main sha, last merged PR); the Live box (the version that is live, a Play or Open button to the live app, two or three sentences on what just landed and what is building); the Waiting on you box, one line per thing only the owner can do, each with one link. A release tag is not a row here: its prefilled link and its description go together in one chat message (D-027). Drop the Play button if nothing is live.
- **Building:** one card per open track (a phase, milestone or spec). Each card has one bar segment and one row per step still to do. Finished steps are deleted from the card and counted as "N done earlier, hidden". Chips and segment classes: `building` (a thread or PR is on it), `spec` (spec or mock-up being written), `form` (a form is out, or the step is the owner's), `next`, `later`.
- **Next:** the ordered plan in a few lines, then "How work runs": the owner's standing rules for the project, one line each.
- **Later:** one card per future milestone or phase, one line each.
- **Done:** newest first, chip = merge date as MM-DD, PR and decision links. Keep 6 rows visible and fold the rest into "Earlier".
- **Pages:** links grouped by kind (play, plan, specs, answered forms, repo).

## Who updates it

With parallel threads, the coordinator owns the whole page (CTX-03, D-086). It edits the page itself when a thread starts (its row moves to `building`), when a form goes out or is answered or a thread waits on the owner (the Waiting on you box), and when a PR merges, and reads the whole page after each. A thread adds only its own Done row and updates HANDOFF. Without a coordinator, the session doing the work owns the page.

When a coordinator starts, it renames its own session `★ <project> · P<n>.M<n> COORDINATOR · <milestone>`, such as `★ <project> · P2.M3 COORDINATOR · <milestone>` (`set_session_title` in cloud sessions), so Morgan can find it on a phone. Every session a coordinator starts is titled `<project> · P<n>.M<n>.S<n> <slice title>`, such as `<project> · P2.M3.S1 <slice title>`. `<project>` is the short name of the repo the session works in, first because several projects share the same ids; a coordinator's star goes before it (D-097). Every brief a coordinator sends a thread ends with this report-back line (D-092; the `coord.brief` guard denies a brief without it): `When merged or blocked, send_message "@parent": outcome, PR link, and for a release the prefilled tag link as plain text, then the release description alone in a code block.` After starting a thread, the coordinator schedules its own check on it (`send_later`, about 20-30 minutes; `gate.coord` blocks a stop without one); the thread's message is the main signal, the check is the backstop. A coordinator that hands off is done; its successor owns every follow-up, and a report to the parent is information, not a hand-back.

## Coordinator steps

DEL-01 points here (D-093 Q1). A coordinator of parallel threads checks every thread's state at each result and catch-up, resolves finished threads left open, and nudges or restarts one idle on a step for over 10 minutes. When the owner answers a form or step in a thread, the coordinator posts a short main-chat update at once: what was answered, what builds now, what still waits. A thread can't push, mark ready, merge or write a decision on an approval the coordinator only relays (the permission classifier refuses it), so the coordinator records the owner's decisions itself and marks ready and merges under the owner's standing approval (Project-Minerva LESSONS:134; Project-Cladis HANDOFF 2026-12-05).

A coordinator in a claude.ai project's conversation loads no repository or skill, so this skill never reaches it: the project's instructions carry its steps in full (`docs/CLAUDE-PROJECT.md` item 5, D-107). Change both together; `tests/claude-project.test.mjs` fails when item 5 drops one of these steps.

## Every update

1. **Take the live state from the source, not the page.** Before editing, list open PRs (`gh api repos/{owner}/{repo}/pulls?state=open`; on GitLab, open MRs through the GitLab connector or `glab mr list`) and remote branches, and in a project, the running threads (`list_threads`). A step with an open PR or a thread working on it is `building`, with its PR linked. The page's last version is only a starting point: it was wrong the first time this layout shipped (Pantheon, 2026-12-02: slice S1 had an open PR, #78, and the page showed it as Next).
2. Re-read the source file just before editing; other threads edit it too.
3. On a merge: delete the step's row and bar segment, bump "done earlier", add a Done row at the top, and update the stamp and the Live box. If the merge ends a milestone, run Close a milestone below. If it closes a slice, milestone or phase, run Closing pages below.
4. When an owner's item is answered, delete it from Waiting on you and from its card.
5. Republish to the same link and give the owner the link in the same reply.
6. If HANDOFF and the page disagree, HANDOFF wins (SRC-02); fix the page.

## Close a milestone

A milestone (`P1.M2`) closes when its last slice merges and the owner has answered two questions (D-089).

1. Send a close-out round on the project's inbox, as `planning-interview`'s "Building a form" says (WS-03), never in chat. Form type: `milestone-close`. Its `walkthrough` section's `info` cards say what the milestone added, how to try each slice (a link or tap per slice, by id), and what is still open. Its `close` section holds the fixed items word for word from `form-types.json`:
   - `tedious` "Did this make developing ideas more tedious?" (no recommendation) and `tedious-what`, the text box for what;
   - `audit-when` "Run the audit now or at phase end?", "At phase end" recommended. In Prototype, which drops VER-09, set `prototype: true` and leave it out, so no phase-end audit is offered.
2. Put the round in Waiting on you. The milestone stays open on the ledger until the answers are in.
3. Record the answers in HANDOFF (and a LESSONS line for a "yes" to the first). On "now", offer the `audit` skill; otherwise it comes at phase end (VER-09).
4. Move the milestone's card to Done and run Closing pages.

## Closing pages

Artifact pages run into an account limit (the owner hit one; its size is not known): one owner had 500 pages in 33 days; their titles named 47 reviews, 40 rounds and 26 mock-ups (2026-12-04, D-088). Close out the pages a step no longer needs when it ends, in the same turn as its ledger update. Forms are rounds on the inbox, not pages (D-099); a form page already out before the inbox (a per-round page) is closed here like a review page.

| When | Delete | Keep |
| --- | --- | --- |
| A slice's PR merges | Its review pages and walkthroughs, once their answers are in the repo | Its mock-ups |
| A milestone closes | Leftover reviews of its slices | Mock-ups |
| A phase closes, after its audit (VER-09) | Its mock-ups, style boards and spec review pages | The approved spec and style docs as repo files |

Never delete: the progress page, the form inbox (its rounds close, the page stays), a pinned page, a page with the live app, a page the owner marked keep, a page not in this project's Pages list, or one whose answers you haven't checked.

1. **List candidates** from HANDOFF's Pages list and the ledger's Pages section, only for the step that closed.
2. **Check the data is captured.** A form's answers live in the page's saved data and are lost on delete. Read them, and for each answer name the repo file and line that records it (DECISIONS, the spec, HANDOFF, a brief). Record any that is missing, commit, then go on. A page whose answers you can't read stays.
3. **Delete without asking.** Once step 2 holds for every page on the list, call `delete_artifact` for each; the owner gave standing permission for this closeout, so it needs no yes first (D-088). If anything is in doubt, keep the page. In the same reply, tell the owner what was deleted: title, and where its data now lives. Without that tool, put the list in Waiting on you for them to delete by hand.
4. **Fix the links.** In HANDOFF, the ledger and any spec, replace each deleted link with the repo path that holds its data, and add one line to the Done row: "N pages closed".

## Check before publishing

- At 390 px wide the page has no sideways scroll (`document.documentElement.scrollWidth` is 390), in light and dark mode.
- Every `building` row names a PR or a running thread, and every open PR for planned work appears on a card.
- No `%%` is left in the file.
- After a closeout, the Pages list holds no form or review page of a merged slice, and no mock-up of a closed phase.

---
name: ledger
description: Make or update a project's progress page (the ledger) in the standard layout from assets/ledger.html - Now with a Live box and Waiting on you, Building with one card per track, then Next, Later, Done and Pages - and take every track's state from open PRs, branches and running threads, never from the page's last version. Use when a PR merges, a thread starts or finishes a step, a plan changes, or the owner asks for a progress, roadmap or ledger page. Not for the full plan document or a form that asks questions (use planning-interview's form).
---

# Ledger

The owner reads one phone page to see what is live, what is building, what waits on them and what comes next. The layout is Project Vulcan's Ledger Plan, made the standard by Morgan on 2026-12-02 (D-082). Keep the text short: one row per step, a label of about 8 words, a detail line of about 8 more.

## Make the page

1. Copy `assets/ledger.html` (in this skill's folder) and replace every `%%...%%` and the example rows. Keep the CSS and the section order.
2. Publish it as an Artifact and record its link and source path in the project's HANDOFF "Pages" list. Later updates republish to the same link.

## Sections, in order

- **Now:** the stamp line (date, UTC time, main sha, last merged PR); the Live box (the version that is live, a Play or Open button to the live app, two or three sentences on what just landed and what is building); the Waiting on you box, one line per thing only the owner can do, each with one link. Drop the Play button if nothing is live.
- **Building:** one card per open track (a phase, milestone or spec). Each card has one bar segment and one row per step still to do. Finished steps are deleted from the card and counted as "N done earlier, hidden". Chips and segment classes: `building` (a thread or PR is on it), `spec` (spec or mock-up being written), `form` (a form is out, or the step is the owner's), `next`, `later`.
- **Next:** the ordered plan in a few lines, then "How work runs": the owner's standing rules for the project, one line each.
- **Later:** one card per future milestone or phase, one line each.
- **Done:** newest first, chip = merge date as MM-DD, PR and decision links. Keep 6 rows visible and fold the rest into "Earlier".
- **Pages:** links grouped by kind (play, plan, specs, answered forms, repo).

## Who updates it

With parallel threads, the coordinator owns the whole page (CTX-03, D-086). It edits the page itself when a thread starts (its row moves to `building`), when a form goes out or is answered (the Waiting on you box), and when a PR merges, and reads the whole page after each. A thread adds only its own Done row and updates HANDOFF. Without a coordinator, the session doing the work owns the page.

## Every update

1. **Take the live state from the source, not the page.** Before editing, list open PRs (`gh api repos/{owner}/{repo}/pulls?state=open`) and remote branches, and in a project, the running threads (`list_threads`). A step with an open PR or a thread working on it is `building`, with its PR linked. The page's last version is only a starting point: it was wrong the first time this layout shipped (Pantheon, 2026-12-02: slice S1 had an open PR, #78, and the page showed it as Next).
2. Re-read the source file just before editing; other threads edit it too.
3. On a merge: delete the step's row and bar segment, bump "done earlier", add a Done row at the top, and update the stamp and the Live box.
4. When an owner's item is answered, delete it from Waiting on you and from its card.
5. Republish to the same link and give the owner the link in the same reply.
6. If HANDOFF and the page disagree, HANDOFF wins (SRC-02); fix the page.

## Check before publishing

- At 390 px wide the page has no sideways scroll (`document.documentElement.scrollWidth` is 390), in light and dark mode.
- Every `building` row names a PR or a running thread, and every open PR for planned work appears on a card.
- No `%%` is left in the file.

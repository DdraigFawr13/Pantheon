---
name: change-mode
description: "Describe the three project modes (Rapid, Prototype, Full) and move a project between them in one session: sets the mode in .ai-master.json, swaps the mode's rule override, carries lessons and starter files across, and syncs, in one draft PR. Use when starting a new project (to explain the modes before asking which), when Morgan says to change a project's mode, or when a Rapid project reaches its first public deploy or a second milestone."
---

# Change mode

Every project runs in one of three modes, recorded as `profile` in `.ai-master.json` (missing means Full). The safety floor (SAFE-01, SAFE-02, SAFE-05, GIT-03, VER-01, CI-03) and the guard hooks stay in every mode.

## The modes

Ask with these lines and a marked recommendation (WS-09). Read the project's own files first; never ask what they answer.

- **Rapid**: brainstorm, research, then build at once, one commit per ask. Core rules only, the guards, `NOTES.md` in place of HANDOFF, DECISIONS and LESSONS; no specs, agents or workflows. For a tool, a one-off site or an idea to try today.
- **Prototype**: something to look at or play with soon, with little process. One one-page spec (`docs/specs/first.md`); once Morgan approves it, each ask is built in the same session. Every layer and skill; five process rules dropped. For a game or app idea that needs a first playable.
- **Full**: phases, milestones and slices, a spec per milestone, tests designed with `test-design`, audits and reviews. For a project that will run for months or go public.

Recommend from what Morgan said: Rapid when they want to try something today; Prototype when there is something to see or play; Full when it ships to others or has a multi-session plan.

## Moving a project

1. Work on a branch (GIT-01). Read `.ai-master.json` for the current mode.
2. Run `node .claude/master/sync.mjs --mode <rapid|prototype|full>`. It fetches the pinned master, moves the project and syncs. Read its output: it lists each layer and override it dropped.
3. What it does:
   - Every move replaces the WS-02 override whose reason starts with `mode:` (in the manifest and its AGENTS.md "Overrides" line) with the new mode's; Full has none. A project's own overrides stay, except overrides of rules the new mode lacks, which it removes and lists.
   - Up from Rapid: removes the move-up block from AGENTS.md, copies NOTES.md `## Lessons` lines to `docs/LESSONS.md`, and writes the new mode's missing starter files; to Prototype, `docs/specs/first.md` from the one-page template.
   - Down to Rapid: cuts `layers` to `["core"]` and writes `NOTES.md` if missing.
   - Existing files are kept. Test files and the local check command are never touched.
4. Fill the `<...>` parts of any new starter file from the repo. To Prototype, write the one-page spec with Morgan and ask for Approve or Change on the project's inbox, as `planning-interview`'s "Building a form" says. Form type: `spec-approval` (with `onePage: true`).
5. To Full: offer the `audit` skill, and a spec for the current milestone with `write-spec`.
6. Run the project's local checks and `node .claude/master/sync.mjs --check`, then open one draft PR titled `Mode: <from> → <to>`, listing what was dropped.

The `--mode` flag exists from master v6.2.0. On an older pin, bump `version` in `.ai-master.json` and sync first.

---
name: research
description: "Research a choice before committing to it: ask Morgan the depth (quick, standard or deep) with its cost first, work through a fixed source checklist, and write a dated research note with quotes, links and a Not searched list. Use before a brainstorm, before writing a spec, and before choosing a library, framework, service or provider (WS-10); also when Morgan says research, compare options or find out what exists. Not for reading this repo's own code to answer a question about it."
---

# Research

WS-10: before a brainstorm, a spec or a library or service choice, research first, and ask the depth and cost before searching. The note this skill writes is what the brainstorm, spec or choice cites.

## Depth

Ask Morgan one question first, with the three depths, each cost and your recommendation marked. Recommend the cheapest depth that can settle the choice; a choice that is hard to undo (a backend, a paid service, a licence) earns standard or deep.

- **Quick**: you alone, in this session, a few searches and pages. Cost as an inline task: median $0.07-0.74 per task (measured, the master's routing table, [routing pilot](https://github.com/DdraigFawr13/AI-Master-Instructions/blob/9f3387e/decisions/benchmarks/evals/2026-11-02-routing-pilot.md)).
- **Standard**: a repo-only sweep runs on one `reader` agent and you check its cited lines: whole run $0.15-0.21 (measured, same table and source). The `reader` has no web tools, so a sweep that searches the web runs on a general-purpose agent at the session's model: web sweep $1.54 (measured, P1.M2, Opus, 31 tool calls, `decisions/research/2026-12-04-security-m2-research.md`). Quote the web-sweep cost when the checklist needs the web, which it usually does. A project with no `.claude/agents/reader.md` (Rapid has no agents) gives a repo-only sweep to the general-purpose agent too; that cost is not measured, so say so.
- **Deep**: several parallel searches, one per group of checklist sources, then one synthesis, in the style of Claude's deep-research skill. Web sweeps run on general-purpose agents: about $1.28 for three Sonnet web sweeps (2026-12-18; $1.60 of Sonnet cost in that session split by token share, estimate; `decisions/research/2026-12-18-efficiency-monitoring.md`), plus the synthesis in this session. On Opus, about $1.54 per sweep (estimate from the Standard figure). Say it is an estimate, and record the real cost in the note.

Say what the depth will not cover. If Morgan gives no depth, use your recommendation and say which.

When it is the only question, ask it in chat (WS-03). When it goes on a form, send it on the project's inbox as `planning-interview`'s "Building a form" says. Form type: `research-depth`. The fixed item `depth` has exactly three options starting `Quick`, `Standard` and `Deep`, each with its `$` cost, and your recommendation marked.

## Source checklist

Work through every source, in this order. A source you skip goes on the note's Not searched list with the reason.

1. **Official docs and changelogs**: the current docs page, the latest release notes, and the version each fact applies to.
2. **The provider's terms and pricing**: licence, usage limits, free-tier limits, data handling, the price page with its date.
3. **GitHub issues and discussions**: open bugs, maintainer replies, how recent the last release and commit are.
4. **Papers**: when the choice rests on a method or a measured claim.
5. **Comparable skills and tools**: what others built for the same job, and why they chose as they did.
6. **Morgan's other repos and their LESSONS**: search `docs/LESSONS.md` and `decisions/` in the repos this session can read (`mcp__claude-code-remote__list_repos`) for the same library, service or problem.
7. **Recent posts, with dates**: blog posts, forum threads and release write-ups; give each its date and prefer the last 12 months.

Copy names, versions and prices from the source, never from memory (WS-06). A fact with no source is an assumption; label it one.

### When the choice is a data source or API

One project logged 8 lessons in 4 days from trusting a source's description over its output. Before recommending one, on real records:

- Make one short call and read the reply; a docs table said a model had no gusts, and one call returned them (cladis:33).
- Cost free-tier calls by the provider's own weighting rule; one long archive call counted as about 261, so the free daily limit lasted about 38 clicks (cladis:29).
- Measure location precision: count shared coordinates, read accuracy fields, and where a record has both a coordinate and a text place, count how often they disagree (cladis:15, :16).
- Take name forms and abbreviations from the source's own data, not memory (cladis:17).
- Compare a server's convenience format with its native one before trusting it; a GeoJSON converter turned holes into polygons (cladis:38).
- Check coverage over every area and zoom the project serves; a tile service answered gaps with blank tiles and HTTP 200 (cladis:41).
- When a stored copy and a recorded answer disagree, ask the source's current service before calling either wrong (cladis:27).

## Note

Write one dated note, `YYYY-MM-DD-<topic>.md`, in the folder the project's AGENTS.md names for research, else `docs/research/`. Commit it with the work it informs.

- **Question and depth**: the question as Morgan asked it, the depth chosen, and the cost (measured or estimated, labelled; REP-01).
- **Answer**: the recommendation first, then the options compared, each with its main risk.
- **Findings**: each with a short verbatim quote and its link (WS-01). Mark inference as inference.
- **Inputs**: every case the note scores or measures, with what reproduces it (coordinates, ids, dates), and the committed path of any script behind a number it quotes. Hand-picked spots and a scratch calibration script lived only in a session, so later work couldn't rerun them (cladis:40, :43).
- **Not searched**: the last section, always present. Each checklist source or question not covered, with why (out of depth, no access, no time). Write "nothing" only when every source was searched.

Then link the note from the brainstorm, spec or decision it informs, and give Morgan its link with the answer.

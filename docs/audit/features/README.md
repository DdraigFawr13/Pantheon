# Pantheon feature proposals and build order

**27 December 2026 · 20 design proposals · No gameplay changes.** Companion to the [feature audit](../2026-12-27-design.md) and [playtest record](../../playtests/2026-12-27-feature-perspectives.md). Design baseline [main at 40d995e](https://github.com/DdraigFawr13/Pantheon/tree/40d995e028b66d31893ed5cfe9f413372a9abce8). The audit branch deliberately retains an older game. Start implementation from current main and check for changes since this baseline.

**Recommendation.** Upgrade the existing Journal → Rumours list first. A player finishes a job, travels, then recognizes a local report and can tell how reliable it is. That one journey tests memory, geography, narration and player agency with existing rewards. A personal goal is the next independent prototype. Save region-wide simulation for after players show they care about these consequences.

These briefs flesh out the ranked ideas. They are proposals for review, outside the approved roadmap. Examples, limits, event names and interfaces are suggested defaults. They create no new canon. Use the linked audit's F1–F5 as regression cases, checking which have already been fixed on main.

## Ranking

Both scores run from 1 to 10. Value estimates benefit across play styles, frequency and depth. Effort includes UI, rules, balance, migrations and tests. A 2–3 usually means a small view or isolated interaction, 4–6 a feature spanning several systems, 7–10 a new subsystem or simulation. Rank preserves the original design judgment, including long-term potential. It is not a calculated ratio or a measured player rating. Scores describe the proposed entry point. A full simulation may cost substantially more.

| Rank | Open build brief | Value | Effort | Phase | Key dependency or constraint |
| --- | --- | ---: | ---: | --- | --- |
| 01 | [World news and rumors](social.md#01-world-news-and-rumors) | 9.5 | 3 | A | Public job and place facts |
| 02 | [Personal ambitions](character.md#02-personal-ambitions) | 9.5 | 3 | B | Home preview F5 |
| 03 | [NPC correspondence](social.md#03-npc-correspondence) | 9 | 3 | A | Known senders, F1 for invitations |
| 04 | [Equipment history](character.md#04-equipment-history) | 8 | 2 | B | Unambiguous equipment identity |
| 05 | [Regional exploration map](trade.md#05-regional-exploration-map) | 9 | 4 | C | Observed travel |
| 06 | [Companion conversations](social.md#06-companion-conversations) | 9.5 | 4 | B | Witness evidence, F1 and F2 |
| 07 | [Custom crafting commissions](trade.md#07-custom-crafting-commissions) | 8.5 | 4 | C | Weekly quote F4 |
| 08 | [Reputation-based recognition](social.md#08-reputation-based-recognition) | 9 | 4 | A | 01 for remote news |
| 09 | [Training grounds](character.md#09-training-grounds) | 8 | 3 | C | Isolated combat state |
| 10 | [Dynamic world events](world.md#10-dynamic-world-events) | 10 | 6 | D | Calendar and clocks |
| 11 | [Skill experimentation](character.md#11-skill-experimentation) | 9.5 | 6 | C | 09 for drills, D-258 |
| 12 | [Personal journal and bookmarks](character.md#12-personal-journal-and-bookmarks) | 7.5 | 2 | B | Timeline ancestry |
| 13 | [NPC personal ambitions](social.md#13-npc-personal-ambitions) | 9.5 | 6 | D | 10 for scheduled steps |
| 14 | [Persistent dungeon changes](world.md#14-persistent-dungeon-changes) | 9 | 6 | D | Existing floor lifecycle |
| 15 | [Equipment sets and loadouts](character.md#15-equipment-sets-and-loadouts) | 7 | 3 | B | 04 for named pieces |
| 16 | [Faction career progression](trade.md#16-faction-career-progression) | 9 | 7 | E | 07 for assignment reuse |
| 17 | [Player-owned businesses](trade.md#17-player-owned-businesses) | 8.5 | 7 | E | 07 plus scope decision |
| 18 | [Autonomous rival adventurers](world.md#18-autonomous-rival-adventurers) | 9.5 | 8 | E | 10, 13 and contestable jobs |
| 19 | [Dynamic regional economy](trade.md#19-dynamic-regional-economy) | 8 | 8 | E | 10 and common material quotes |
| 20 | [Generational world simulation](world.md#20-generational-world-simulation) | 8 | 10 | E | D-179 and approved durable outcomes |

## Suggested release sequence

| Phase | Build order | What earns another round |
| --- | --- | --- |
| A · Living world I | 01 → 03 → 08 | A player can name a consequence, who reported it and why that person could know. No repeated delivery. |
| B · Personal identity | 02, 12, 06, then 04 → 15 | A returning player can find a goal, a saved moment and a changed relationship. Named gear survives an improvement. |
| C · Exploration and trade | 05, 07, then 09 → 11 | A player can find a service, quote a job and repeat a practiced combination without risking the live save. |
| D · Living world II | 10 → 13, with 14 independent | Two branches produce explainable differences after the same interval. A returning player recognizes a changed place. |
| E · Longer-term options | 16 and 17 after 07, 18 after 13, 19 after 10, 20 last | Revisit only when the relevant prototype has evidence of demand and a balance or migration plan. |

These are suggested groupings, independent of existing milestone numbers. Within each phase, ship and assess one small change at a time. A dependency such as F4 refers to the required behavior, even if another branch has already delivered it.

## First implementation handoff

**Goal.** Make a completed local job visible later without adding a second reward or inventing knowledge. Read current AGENTS.md, docs/HANDOFF.md, docs/DECISIONS.md, docs/LESSONS.md, docs/SPEC.md and docs/roadmap.md. Check D-124, D-166, D-167, D-259 and D-262. Keep the first pull request read-only with respect to gameplay.

1. **Public projection.** Start with a failing test beside tests/engine/test_jobs.py. Commit a completed job in a synthetic town, an unrelated job elsewhere and an undisclosed record. Only the completed local public fact may appear. In src/pantheon/engine/jobs.py, _close already emits beat_recorded and then rumour_recorded. Consume the latter once. If the event lacks safe display fields, omit it until a purpose-built public projection is reviewed. Never pass raw event payloads to the model.
2. **Session and Table.** Keep the existing rumours string list in Session.screen in src/pantheon/ui/cli/session.py. Add optional structured details for the existing rows. Each entry needs a public key, settlement label, dated statement and confidence label. Update the existing Rumours card in renderJournal in docs/play/pantheon-table.html and the text interface. Anchor to the same public record on refresh. Older screens without the list must still render. Start with a passive list, so viewing cannot advance the campaign.
3. **Narration.** Only after the projection works, provide one eligible public sentence through src/pantheon/narrator/assemble.py at a safe arrival. Do not issue a second model call. Let the narrator skip it. Store delivery only on commit. A structured correction supersedes the old entry. The narrator cannot award pay again or mark a rumor true.
4. **Playtest.** Ask a fresh tester to finish a local task, leave and return. Keep the expected change out of the brief. After the sitting ask what changed, where they learned it, and what they wanted to do next. If the news repeats the immediately preceding scene, suppress it until a later arrival. If no one can identify its source, improve the attribution before adding more events.

**Example player view**

> **Heard nearby · Market square**
>
> The carrier says the carts are moving again. He took the first one through yesterday.
>
> *Source — carrier at the board · Firsthand*

Use this text only in a synthetic fixture where every claim is supported. If the only verified fact is that a shipment arrived, say just that. Do not infer a road reopening from a single successful trip.

## Shared implementation rules

- **Engine ownership.** Paths in the briefs point to existing integration points on the baseline. Proposed record names are illustrative. Validate typed intent, compute the preview and commit with the same rules. The engine owns money, outcomes and all numbers. Use existing currency formatters and modifier displays. Preserve the private trust scale and current policy on odds.
- **Durability.** Prefer projections from existing committed events. Where new state is essential, add typed events and reducers, version the rules, give missing fields neutral defaults, and replay pre-feature fixtures. Record stable references instead of using names or repeated prose as identity. A fork sees only its ancestors. Preserve outcomes already accepted when a feature is switched off.
- **Turn safety.** Check eligibility again on commit. Scope commands to run, timeline, actor, expected screen version and an action identity. Duplicate requests return the existing result or refresh without repeating cost. A refusal, preview, cancellation and successful move must each return control through the existing Table version protocol. Honor pending choices and the active run lock.
- **Information boundaries.** Keep world truth, what a person witnessed and what the player has learned separate. Filter before a record enters a prompt, page, export or debug message. Do not hide undisclosed data in a collapsed panel. Treat journal text, equipment names and correspondence as data. Never let them issue tools or change authoritative state.
- **Pacing and cost.** Prefer one optional interruption per quiet scene. Mandatory choices and existing story beats win. Defer ambient material instead of stacking it. Bound lists and use targeted projections rather than scanning an entire campaign every turn. Compare prompt length, page bytes and turn latency on the same save before and after. Report the measurements.
- **Rollback.** Disable creation of new obligations before disabling a feature. Let accepted commitments resolve under their recorded terms. Preserve existing histories and tolerate unknown optional presentation fields. Rehearse on disposable saves, including a save made mid-choice. Do not write to the owner's campaign or the saves branch.

## Verification for each build

1. Translate the named check in each brief into a failing test. Include one positive path, one refusal and one duplicate or rollback case. Compare feature-off results to the same seed. Add CLI and Table checks for any new action. Confirm no immediate second click can spend twice.
2. Test a fresh save, an older fixture, replay, undo, a divergent fork and resumption after interruption. For phone changes inspect 412, 1100 and 1440 px layouts, keyboard focus, long text, offline state and pending moves.
3. Follow the current branch's pre-push rules. At this baseline those include the checks below. For skill work also follow docs/skill-testing.md and D-255. For changes to narrator instructions run the repository's separate narrator evaluation. Never infer enjoyment from automated checks.

```sh
node .claude/master/sync.mjs --check
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest -n auto --cov --cov-report= --cov-fail-under=90
# When combat, skills or kits change
uv run pytest -n auto -m kit_fights
```

4. Record the tested revision, seed or scenario, actual moves, user-visible changes and unresolved questions. D-243 asks whether growth was felt, fights were too easy, anything confused the player and the player would return. Mark unobserved answers unknown. Use a fresh tester for the affected play style and the full planned group for phase closure. Distinguish model runs from owner feedback.

## Decisions to reserve for review

| Before building | Recommended boundary | What would justify expansion |
| --- | --- | --- |
| 04 and 15 | Unique, unambiguous equipment only | Players need to tell identical copies apart enough to justify an inventory migration |
| 07 and 17 | Paid work requires explicit delivery | A measured earnings comparison and an explicit change to D-176 if home income is wanted |
| 09 and 11 | Practice is disposable, new mechanical techniques follow skill review | Isolation tests pass and repeated player behavior warrants a new technique |
| 10 and 18 | Independent events affect optional opportunities only | Players understand why a change occurred and still have meaningful alternatives |
| 16 and 19 | One faction or one material at a time | Approved terms, balance targets and stable settlement across save versions |
| 20 | Explicit, bounded import from an earlier character | Public history survives multiple handoffs without revealing private facts or increasing starting power |

# Pantheon testing guide

Use this guide from the repository root on `codex/chatgpt-table`. The [build plan](audit/build-plan-d294.md) tracks open work and the [development tracker](COORDINATION.md) gives the latest handoff. This guide covers the ChatGPT build and its shared engine, Table and narrator checks. Historical reports describe the revision at which they ran.

## Protect the campaign

Use temporary directories and fresh characters. The scripts below use disposable simulations or temporary files. Never aim test tools at an open Table, a live database, its pending receipt, the player's browser or a save branch. Leave the voice-log branch alone. Keep raw logs private. Report counts and ranks for jobs and hidden material. Use synthetic facts for disclosure checks. Do not post private feedback, credentials, backstory secrets or full generated traces.

## Before a change

Use Python 3.14, uv, Git and Node. Record the branch and exact revision. Fetching updates remote references without changing the checkout. Inspect differences before integrating another writer's work.

```bash
git status -sb
git fetch origin codex/chatgpt-table main
git rev-parse HEAD
git rev-list --left-right --count HEAD...origin/codex/chatgpt-table
git rev-list --left-right --count HEAD...origin/main
uv sync --locked --python 3.14
uv run python -V
```

Each pair gives local-only commits first and remote-only commits second. A feature branch can be ahead of main. Keep work on the assigned branch. A clean clone needs the dependency sync once. In an existing environment use `uv lock --check --offline` and the matching virtual environment. The commands below use Linux paths.

Reproduce the issue first. Write a regression that fails for the observed reason, including a nearby case that must keep working. Run that file again after the change. A controlled roll can isolate an edge case. Record it as controlled and use unforced rolls for balance estimates.

## Before every push

```bash
node .claude/master/sync.mjs --check
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
git diff --check
.venv/bin/python -m pytest -n 3 --cov --cov-report= --cov-fail-under=90 --tb=short --durations=6 -rs
git diff --cached --check
```

Require zero exit status for each command. Investigate failures, warnings and skipped tests. Keep the names of skipped checks with the result. Use `-n auto` on a suitably sized runner per [AGENTS.md](../AGENTS.md). Three workers are used on this CPU-limited workspace. The project targets 90 seconds on its reference runner and 90% coverage. Record actual runtime even when the reference target is missed. Coverage excludes the separate combat simulations by default.

For changes to fight rules, skills or kits, also run the following.

```bash
.venv/bin/python -m pytest -n 3 -m kit_fights --tb=short -rs
```

See [skill testing](skill-testing.md) for drafts, comparison kits and win thresholds. The [main workflow](../.github/workflows/ci.yml) and [kit workflow](../.github/workflows/kit-fights.yml) have different triggers. Script changes can trigger the kit workflow on a ready PR. Verify required jobs before merging. A pushed feature branch alone does not establish CI status.

## Focused regressions

Run the rows relevant to the change. A single file can run without workers. The suites overlap, so never sum their pass counts. If an edit lands during a full run, identify it and rerun affected tests on the final files. Repeat the full run before claiming full coverage of that revision.

```bash
# Interruptions, stale writers, duplicate moves, retry, reload and local restore
.venv/bin/python -m pytest tests/test_turn_recovery_d294.py tests/test_cloud_table.py tests/test_chatgpt_table.py tests/storage tests/test_saves_script.py
# Rulings and synthetic disclosure controls
.venv/bin/python -m pytest tests/test_paired_rulings_d294.py tests/test_disclosure_d295.py
# Companions, rival, combat outcomes, cover and repeat encounters
.venv/bin/python -m pytest tests/engine/test_companion_affinity_d296.py tests/engine/test_affinity_orders_d297.py tests/engine/test_rival_d293.py tests/engine/test_settle.py tests/narrator/test_outcomes_d299.py tests/narrator/test_cover_d289.py tests/narrator/test_rematch_d302.py
# Opening, voice, choices, feedback and page behavior
.venv/bin/python -m pytest tests/test_workday_d292.py tests/test_scene_focus_d290.py tests/narrator/test_hybrid_d281.py tests/test_story_notes_d291.py tests/test_session.py tests/test_table_page.py tests/test_table_wait_s17.py tests/test_table_metrics_d304.py tests/test_table_interrupt_d305.py tests/test_do_this_d240.py
# Progression, memory, paid work and the fallback summaries
.venv/bin/python -m pytest tests/test_tier_playtest_d283.py tests/test_memory_s*.py tests/narrator/test_memory_run.py tests/narrator/test_changed_recall_d301.py tests/engine/test_jobs.py tests/test_finished_jobs_d266.py tests/narrator/test_job_memory_d303.py
```

The D-294 recovery test pairs each roll, reward, wound and rejection with five interruptions around saving the pending command, committing the turn, writing events, cleaning up and completing the write. The separate restore test copies a database backup into a fresh directory, reopens it and plays the same next check in both copies. The save branch tests use a throwaway remote and stubbed import and export. The session suite tests actual export and import.

Check interrupted commits against a clean run for event order, dice, state, displayed text, receipts and the next choices. A retry must not reroll or pay twice. Check synthetic leaks both before and after release, with benign controls. Review paraphrases independently because lexical checks can miss them. Test backups by restoring into a second empty location, reopening and comparing state, RNG, summaries and the next accepted move. Never rehearse a restore over the source.

## Repeatable experiments

Run each module with `.venv/bin/python -m scripts.NAME`, replacing NAME with the first column. Run one at a time. Inspect the printed results as well as the exit code. These are separate from pytest.

| Module | Method and interpretation |
|---|---|
| `tabletop_review`, `tabletop_audit` | Check legal build combinations and disposable encounters. Compare with the [tabletop review](audit/tabletop-d288.md). |
| `tier_playtest` | Uses compressed milestones. Compare the same earned loadout at gates, on recovery and on replay. See [first Tier](audit/first-tier-d283.md). |
| `cover_audit`, `companion_trials` | Compare two exchanges with cover, then orders across the three pairs. Check costs, wounds and remaining agency. See [cover](audit/cover-d289.md) and [orders](playtests/paired-orders-d297.md). |
| `road_trials` | Fork the same post-fight state and dice for every rest path. Compare gross XP, net copper, wounds, elapsed time and remaining resource costs. See [consecutive fights](playtests/road-d299.md). |
| `long_recall` | At turns 60, 100 and 150 require one copy of the turn 3 promise, a dossier and evidence of trimming. The budget is 20,000 estimated message tokens excluding tools and system text. |
| `campaign_recall` | Run [four 260-turn histories](playtests/campaign-recall-d302.md). Reopen every 19 turns, after Trials and at the end. Check full replay, RNG, the right promise outcome in both summary levels, and recall before and after forced trimming. |
| `paid_routes` | Use [100 fresh boards](playtests/paid-routes-d303.md). Check proof, failure, payout, refused duplicate claims, summaries and replay. |
| `table_timing` | Exercise the CLI in a temporary database. Record subprocess timings and response size. These are local diagnostics. See [Table delivery](audit/table-d284.md). |

## Interrupted move at phone width

The two D-305 Node tests exercise the page and adapter directly. They simulate a stalled read, advance the timeout, and require a fresh read with no previous validator. The warning must remain visible during reconnection. A pending move under review must never prompt the player to continue it or submit another move.

The optional browser check uses Chromium on PATH and a Python interpreter with Playwright installed. It also needs the project's normal Linux virtual environment. No connection to a live game is required. Run from the repository root.

```bash
python -m scripts.table_recovery_smoke
```

The script builds an opening in a temporary folder, then uses the resulting screen in a fresh 375 × 667 touch context. It intercepts requests, serves the local Table and adapter, and blocks external resources. After review, send one typed move. Check the ordinary chat prompt, interrupt the pending move, reload, show a preview and lift the hold. Require one move POST, no browser exceptions and two working preview buttons after review. A refused opening attempt before the talent pick is expected. This is a simulated display check. It cannot validate a deployed server, an actual review decision, or Android latency.

## Android timing procedure

Record one device, app build, network and play path per file. Use a fresh test session. Keep raw observations outside Git. Use a monotonic clock or timestamps from a recording. Start a tap when a choice is released and stop when the new state or pending acknowledgement appears. For a story move, start at submission and stop when the resulting prose and choices are usable. If the move needs a second message to continue, record that handoff separately from automatic submissions. Count disconnections and timeouts as failures. Record a manual retry as a new attempt, and check that a pending move was committed only once.

The local timing report accepts exactly three columns. Use whole milliseconds. A failure may have an empty elapsed time. Never add names, URLs, notes, prompts, identifiers or tokens. The following is a synthetic smoke test.

```bash
printf 'kind,status,elapsed_ms\ntap,ok,900\nmove,ok,12500\nmove,failed,\n' | .venv/bin/python -m scripts.table_metrics
```

For a real sample, redirect the private CSV to `.venv/bin/python -m scripts.table_metrics` on standard input. The report counts failures separately, omits their durations from percentiles and prints the additional successful observations needed. An empty group has null percentiles. The smoke test needs 29 more taps and 49 more moves. Report sample sizes alongside timing. The script does not contact the phone or capture traffic.

The separate `table_timing` script runs a scripted opening. One early `begin` refusal is expected while a talent choice is pending. The test confirms the reason, completes that choice, then requires a successful opening, screen write and tap. Avoid running other benchmarks at the same time when comparing performance.

## Live checks still required

1. Play three fresh 100–300 turn campaigns on unmodified rules, with distinct builds and at least one Tier 2 transition. Record the revision, path, model and settings, turn spans, genuine choices, XP, purchases, resource costs, retries, provider usage and cost where available. Leave unavailable values unknown. Compare recorded outcomes to both summaries and later behavior after a reload.
2. Review the [voice guide](CHATGPT.md) and [opening branches](playtests/mill-branches-d298.md). Try leaving, delaying and helping. At a choice, describe who is speaking, where everyone stands, what changed and what can be tried. Flag unclear machinery, forced hooks, dialogue without context, actions chosen for the player and stale consequences. Check whether a reader can follow a fight without seeing the rules. Use private notes only in the authorized workspace.
3. On disposable ChatGPT and Claude sessions, submit a suggested move and a freeform move. Check notes stay separate, save and resume, and interrupt before and after recording. Confirm one consequence, accurate writing or waiting text and no silent retry. For a live Android sample, record 30 taps and 50 story moves separately. Measure from input to visible response, logging network, generation, commit and display phases when available. Record failures separately. Sort each successful sample and report median and nearest-rank p90, comparing the provisional 5-second tap and 35-second move targets. Keep device and network details with the sample.
4. Verify real access boundaries with disposable identities on an authorized test deployment. Confirm another identity cannot read or write the first save. Handle production restore exercises separately with explicit scope and rollback. Scripted tests cannot certify these checks.

## Record and verify

Write the revision tested, commands, fixture or seed, assumptions, baseline, changed result, failures, skips, limitations and next check in the run report. Update the [build plan](audit/build-plan-d294.md), [tracker](COORDINATION.md) and relevant [decisions](DECISIONS.md). Check local Markdown links. Inspect staged files and keep logs and databases out of Git. After the authorized push, compare the exact remote SHA and confirm a clean checkout.

```bash
git status -sb
git rev-parse HEAD
git ls-remote origin refs/heads/codex/chatgpt-table
```

# Pantheon build plan after the two audits

Work in order, one build at a time. Use disposable campaigns. Keep the existing consolidation queue and carry its unfinished work into the relevant checks below. Preserve the hybrid voice, the player's control of their character and the ability to enter any move.

| Build | Player outcome | Work and completion check |
|---|---|---|
| 1. Interrupted turns | A failed response cannot invent a reward or erase a roll. | Start with the automatic narrator. Preserve accepted events and show a factual fallback if recording fails. Then inject 20 interruptions across recording, commit and reload in the Table. Compare the displayed turn, saved events, state and next choices with a clean run. Require one copy of each accepted consequence and no rerolls. |
| 2. Fair rulings and reliable saves | A clever plan survives paraphrasing and reopening the game. | Try 50 paired moves across builds. Explain any change in checks, costs or difficulty. Test rejected consequences, missing records, duplicate input, a stale writer, backup restore and access boundaries. Test 30 varied synthetic disclosures with release times and benign controls. |
| 3. Companions with affinities | Sorrel can contribute, decline and grow without taking the player's turn. | Give Stone and Life distinct legal actions, costs, limits and a visible growth choice using the existing skill process. Test trust, invitation, refusal, departure, injury and later rival scenes. Check other affinity pairs and older saves before extending the pattern. |
| 4. Encounters and openings | The first decision changes the scene. A serious fight gives time to see danger and react. | Play through leaving the mill, helping and delaying. In combat compare single and mixed threats, surrender, retreat and alternate objectives. Track meaningful choices, wounds, recovery, XP and spending for novice and optimized play through Tier 2. Keep quick wins possible. |
| 5. Long campaigns and memory | People remember specific promises, injuries and choices. | Run three unmodified campaigns of 100–300 turns with different builds, including a Tier 2 transition. Compare recalls after trimming, summaries against actual outcomes and voice against player notes. Record real input limits, retries and cost when available. |
| 6. Table performance and release | Players know when to wait and when to send a message. | Collect phase timings throughout. Verify 30 taps and 50 story moves on Android. Report median and 90th percentile, compare provisional 5 and 35 second targets, and check recovery after disconnects. Run release checks on both supported play paths. |

Return to the remaining consolidation work, then peoples, optional ancestry feats and additional backstories in the agreed order. The optional art pilot uses one sheet split into three WebPs under docs/play/assets. Keep the watermill, unnamed porter and brass lantern independent of gameplay. No further batch is scheduled.

## Evidence

Record verified results separately from outstanding live checks. A scripted rehearsal cannot establish narrative quality or real phone timing.

### Build 1 passed in local scripted tests

The automatic narrator now withholds the draft on a scribe outage. Tests cover an unrecorded coin, a partially recorded injury and XP award, and a hook that must stay private. A missing provider response no longer lets a draft stand. A successful response that omits an effect remains a Build 2 risk.

The Table matched a clean replay in all 20 cases. Each of a roll, reward, wound and rejected grant was interrupted before saving the menu, before commit, inside the event transaction, before cleanup and during cleanup. State, random streams, event order, stored narration, displayed prose, odds and next options agreed after commit and after status reload.

### Build 2 started

A disposable database backup restored the state and dice, then produced the same next turn as the source. The local sync tests include a second writer trying to push over newer turns. Remote permissions, production restore and real phones remain unchecked.

Verification included 335 passing narrator, session and Table tests and a separate 56-test recovery and save run. The runs overlap. Package type checks and lint on the edited Python files passed. No deployment or live campaign edits.

Build 2 paired checks passed locally for ten offered actions across five stat scores. After a stat drop, the direct selection and its explicitly linked paraphrase agreed on preview timing, modifier and odds. D-259 allows an additional warning on a typed move. This tests the engine once the action is identified. Independent narrator interpretation across different builds remains open.

Build 2 disclosure checks passed for ten synthetic facts across narration, nested hook data and summaries. Exact copies fail, substantial reordered wording prompts review, permitted uses and unrelated controls pass. Tests include release timing and report redaction. This is a lexical check. Keep independent semantic review, remote access controls and a real restore exercise open.

Build 3 began with the [Stone and Life rehearsal](../playtests/stone-life-d296.md). Check the remaining pairs and progression before making a general claim about affinity companions. A combined style has one active order. Injured and missing companions keep their status when rival scenes come due.

### Branch verification

The full local run reached 95.10% coverage and identified three outdated test setups. The Table test now supplies the pending message and checks the note acknowledgement. The opening attack supplies a combat menu and the returning hook carries its required action. All 27 tests in those files passed after correction. A combined 342-test selection, including those files, passed. All 93 separate combat kit tests passed. Subsequent full runs passed. See the [testing guide](../TESTING.md) and the verification entries below.

Build 3 now covers all three starting rival pairs and the Trusted order. [The 650-fight trial](../playtests/paired-orders-d297.md) also starts the Build 4 comparison. Test live order changes and later relationship scenes before treating campaign pacing as verified.

Build 4 opening check — [three routes](../playtests/mill-branches-d298.md) survived a reload and a second move. This is a scripted check. Freeform departures, relationship changes and pacing still need live observation.

Build 4 continued with [525 paired follow-ups](../playtests/road-d299.md) covering recovery, retreat, negotiation and two attack routines through early Tier 2. The shared narrator now distinguishes a chance to act from a completed objective. Optimized play, purchases and live pacing remain open.

Build 5 baseline. Run `python -m scripts.long_recall` to exercise 150 disposable turns with deliberately long prose. At turns 60, 100 and 150 a question naming Marrow and the rope brought up his dossier and exactly one copy of the turn 3 promise. The recent conversation contained no answer. The run trimmed 119 turns and peaked at 19,107 estimated message tokens, excluding system text and tools. Scripted answers and summaries isolate the memory system. This leaves all three live campaigns, changing obligations, voice, provider usage and cost open.

The main suite rerun during D-299 passed 10,441 tests with one skip and 95.53% coverage. Later additions were checked separately in a 59-test selection, followed by five combat checks after the final wording adjustment. The 150-turn baseline also passed separately.

Build 5 continued with [two 150-turn histories](../playtests/changed-recall-d301.md). A crowded dossier lost the promise outcome. The fallback lost the outcome and healing, and collapsing duplicate injuries could reverse the apparent result. Regression tests cover the fixes, reloading and keeping a fork independent. These scripted histories do not count toward the three live campaigns.

The original 150-turn baseline still retained the promise exactly once at turns 60, 100 and 150 after the reminder changed. It peaked at 19,143 estimated message tokens, with 119 turns trimmed. The focused memory, session, narrator and trust selection passed 180 tests. All five new checks passed together after adding the partial return.

Build 5 [progression checks](../playtests/campaign-recall-d302.md) used three scripted 260-turn histories, earned XP, normal Trials and two purchases. All 47 reloads and 44 post-resolution recall comparisons passed. The NPC naming guidance addresses a repeated settlement control. A fourth Wayfinder route with eight weeks of work and training added 14 reloads and 13 recall comparisons. Paid jobs are checked separately below. The automatic summaries and synthetic input pressure leave live voice, retries and cost unmeasured.

### Builds 5 and 6 · D-303 and D-304

The [paid route check](../playtests/paid-routes-d303.md) covers 100 fresh boards, replay, premature and duplicate claims and fallback job summaries. Four cases reproduced missing outcome text before the fix. The five job memory cases include an additional check for two simultaneous jobs. The 50-test selection passed.

The [testing guide](../TESTING.md) now collects setup, automated checks, manual procedures and the remaining release checks. The local timing smoke run reached a committed screen and a pending tap, with an expected refusal before the talent selection. The tap took 3,028.8 ms on a shared worker during the coverage run. This is a functional check only. It excludes phone rendering, the network and narration. The offline timing report has synthetic coverage. Android sample sizes, actual provider use, independent voice review and remote restore checks remain outstanding.

Reproduction starts at `fcfea34` with the D-303 changes applied. The pre-change main run passed 10,450 tests with one skip at 95.87% coverage in 399.02 seconds. The focused run of Table timing, waiting, Cloud delivery, finished jobs and job summaries passed 57 tests. Reproduce it with the following selection.

```bash
.venv/bin/python -m pytest -o addopts='' -q tests/test_table_metrics_d304.py tests/test_table_wait_s17.py tests/test_cloud_table.py tests/test_finished_jobs_d266.py tests/narrator/test_job_memory_d303.py --tb=short
```

The main suite rerun with D-303 passed 10,455 tests with one skip at 95.94% coverage in 366.52 seconds on the two-CPU worker. This exceeds the 90-second reference target. The missing-effect case in `tests/engine/test_magic_branches.py` skipped because Shaken is live. The D-304 timing utility was added after collection. All 15 new cases passed separately with `.venv/bin/python -m pytest -o addopts='' -q tests/test_table_metrics_d304.py tests/narrator/test_job_memory_d303.py --tb=short`. Lint, format, package type checks and master sync passed. Sync warned of oversized onboarding text and unavailable upstream release tags. No kit rules changed. Hosted CI and the separate kit suite were not run here.

### Build 6 · D-305

[Interrupted move recovery](../playtests/table-recovery-d305.md) started from `e0b8c76`. An initial full run during editing used a stale selector assertion and a Node fixture missing a Claude helper. Both were corrected. The 90 focused checks and disposable Chromium run passed. A fresh main run passed 10,467 tests with one expected skip for the already active Shaken effect. Coverage was 95.94% in 328.83 seconds on this worker, above the reference time target. Ruff, format, package types, Node syntax and master sync passed. Sync still reports oversized startup instructions and unavailable upstream release tags. Hosted CI, separate kit simulations, real Android performance and live cross-platform handoffs were outside this run.

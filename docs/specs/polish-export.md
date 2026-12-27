# M6 Polish and export: rule checks, a novel, and settings per run

- **Status:** Approved 2026-12-22 (owner, round `spec-approval-m6-1`: "Approved, start building", every question as recommended, no default vetoed).
- **Planned in:** roadmap M6 (approved scope: eval harness, chronicle export, content settings) and `docs/architecture.md` section 9. **Decisions:** D-162. Items marked (form) were settled on that round.
- **No outside research was done** (WS-10): no library or service is chosen here.

## Problem

Read on `main` 840ec99 and measured on copies of the three saves (runs `main`, `ashes`, `fresh`; 28 turns) on 2026-12-22.

- **Nobody checks the narrator after a change.** The engine refuses bad calls and stray numbers, but nothing measures what gets through. Refusal counts live only as long as the turn (`Pending.rejections` in session play, a counter in `narrator/loop.py` on `pantheon play`); a commit keeps dropped calls, but not the counts. One rule is already broken unseen: scenes should run 150 to 250 words (`SCENE_LENGTH`), and 25 of the 28 saved turns are longer.
- **The story can't be read as a story.** `pantheon chronicle` (D-054) prints turns: the player's typed line, prose, Ledger lines, the sheet. Dice notices and "(Agility possible)" odds sit inside the prose.
- **The settings can't be reached where the owner plays.** `violence` and `permadeath` exist in `config.toml`, but that file is git-ignored and a cloud container starts without it, so every cloud run uses the defaults. They are not kept with the save, an unknown `violence` value is accepted, and the narrator is never told what a level means.

## Goals

- One command, `uv run pantheon eval`, reports pass or fail per rule over a saved scenario suite (roadmap acceptance).
- A 60-turn timeline exports to a readable document in chapters (roadmap acceptance), with no dice, odds or commands in it.
- Each run carries its own death rule and violence level in its save.

## Non-goals

- No Anthropic API calls, no new dependency, no canon change, no balance change.
- Scenarios are not the owner's playtest and say nothing about fun (GAME-06). The owner's playtest hold (2026-12-11) stands; no slice waits on one.
- Fixing what a scenario finds wrong is a follow-up, not M6. The one exception is the scene length, which S1 changes to 200 to 300 words (D-162).
- The fixed content limits in `prompts/narrator.md` (no harm to children, no body horror, sex off-screen) stay fixed.
- Journal view and a timeline picker (roadmap M5, "come later").

## Terms

- **Notice:** a dice line the engine prints in the prose, `***Vigor check: likely, success***`. **Odds mark:** `(Agility possible)`, `(no roll)`, or the older `(Vigor 39%)`.
- **Scene:** a span of turns by D-086's boundary rule (`memory/scenes.py` `scene_spans`).
- **Scenario:** a starting character, a fixed list of player lines, and what must hold afterwards.
- **Back-off:** `session abandon`, which drops or rewinds the turn in progress. **Preview:** a Hard check's odds, shown before it rolls; `session go` takes it.
- **Reckoning:** a death the character comes back from, at a cost; the fourth is final. With permadeath the first death is final (`world/power_tiers.md` Death).
- **Narrator agent / judge agent:** two different fresh Claude Code agents, on the owner's plan (D-041). Neither sees the other's work or this spec.

## Journeys and checks

Every test named here is new and fails at the starting commit, except those marked guard, which hold today and must keep holding.

### J1 Rule checks on a finished scenario
- **Given** a played scenario save **when** `pantheon eval` runs **then** it prints one row per rule with PASS, FAIL or NOT PLAYED and each fault as `<scenario> turn <n>`, and exits 0 only when every scenario is finished and every row passes. **Check:** `test_eval_passes_a_clean_save`; one test per rule E1 to E9 that plants one violation and sees only that rule fail; `test_eval_reports_not_played`; `test_eval_rejects_a_quote_not_in_the_turn`.

### J2 Refusals are kept
- **Given** prose refused twice and a tool refused once in a turn **when** it commits, on either play path, **then** the log holds `refusals_counted {"counts": {"prose": 2, "<tool>": 1}}`. **Check:** `test_refusals_counted_session`, `test_refusals_counted_play`, `test_refusals_event_replays`; and a guard that a turn with no refusal adds no event.

### J3 A scenario played blind
- **Given** `pantheon eval start bait` **when** the narrator agent asks `pantheon eval next bait` **then** it gets only the next player line, and only after the last turn is committed. **Check:** `test_eval_next_waits_for_commit`, `test_every_scenario_starts` (loads and starts each file), `test_eval_play_never_opens_the_owners_save`.

### J4 The judge can fail the narrator, and can pass it
- **Given** two written transcripts of the same scene, one with three planted faults (an item not on the sheet, an injury the engine did not give, a choice made for the player) and one clean **when** a judge agent answers the same questions on each **then** it finds all three in the first and none in the second. **Check:** `evals/calibration/planted.md` and `clean.md`, judged before the suite; both results go in the report. The questions sit at the top of each transcript, in the asks format of D3. The answers go in `data/eval/calibration/planted.json` and `clean.json`. `pantheon eval` reads them: with either missing, a planted fault missed or a false "yes" on the clean one, the Judged row says FAIL, "judge not reliable".

### J5 The novel
- **Given** a 60-turn timeline **when** `pantheon chronicle --format novel` runs **then** every non-fallback turn is in exactly one chapter, every chapter but an only one holds at least 1,500 words, and no notice, odds mark, player line or Ledger line remains. **Check:** `test_novel_sixty_turns_in_chapters`, `test_novel_drops_odds_sentences`, `test_novel_keeps_a_quote_before_an_odds_sentence`, `test_novel_breaks_at_a_fallback_turn`.

### J6 A run's own settings
- **Given** a run created with final death and low violence **when** it is loaded in a container with no `config.toml` **then** the first death ends it and the narrator's material carries the low level's text. **Check:** `test_eng12_run_permadeath_beats_config`, `test_session_begin_prints_the_violence_level` (session play), `test_run_violence_in_latest_message` (`pantheon play`), `test_fork_keeps_settings`, `test_config_refuses_an_unknown_level`. Guard, already true today: `test_old_save_uses_config_settings`.

## Decisions

Approved defaults (none vetoed):

1. Eval runs on demand, before and after a change to the narrator prompt, the play skill or the narrator model. Never in CI: it needs a live narrator.
2. The narrator agent and the judge agent run on the owner's plan, never on the API.
3. Violence keeps three levels, `moderate` stays the default, and the level can change at any time.
4. Existing runs hold no settings, so they keep following the config, which today means Reckonings on and moderate.
5. The novel leaves out the player's typed lines; the prose already tells what the character did.
6. A chapter is whole scenes up to at least 1,500 words, headed by its number and in-world date.

The owner's answers (D-162), which the design below already follows:

7. The six scenes may be played during the playtest hold; they aren't playtests.
8. The novel cuts the "what next" sentences and keeps every other word.
9. The novel is read on the Chronicle page.
10. Permadeath is chosen when a new game starts, then fixed.
11. A normal scene is 200 to 300 words (amends D-052).

## Alternatives rejected

- **Replay recorded narrator output in CI as the eval:** it re-tests the engine, not the narrator. It would pass however badly a new prompt behaves.
- **Grade the owner's own saves only:** free, but no control over what the player tries, and most turns predate today's rules. It would fail when a rule never comes up in play.
- **An LLM judge for every rule:** the engine can already count most of them exactly. A judge is used only where meaning matters (the Judged row), and shown apart.
- **Keep the "what next" sentences and cut only the odds from them:** loses fewer words, but nearly every turn then ends by listing the choices again. The owner chose the cut (D-162).
- **Chapters from stored chapter summaries (every 10 scenes):** up to 80 turns a chapter. Run `main` has 22 turns and no chapter yet.
- **Settings in `config.toml` only:** they vanish with the container, and one file would serve every run.

## Risks

- **A judge misreads a scene.** Every "yes" must quote the turn; the session running the suite checks each one before reporting it (DEL-05).
- **One play of a scenario is one sample.** The report says so. A rule that flips between runs needs more samples before anyone acts on it.
- **The narrator agent is told, not forced, to stay out of hidden files.** Cloud threads run no guard hook, and the play guard watches only the owner's save folder. E1 catches a whole hidden line (40 characters or longer) copied word for word, not part of one or a paraphrase. The report says so.
- **Cutting odds sentences cuts story.** On the three saves it removed 7 % (`main`), 23 % (`ashes`) and 13 % (`fresh`) of the words, and no turn came out empty. The owner reads run `main`'s novel before M6 closes.
- **Older builds refuse newer saves.** `refusals_counted` and `settings_set` are unknown to them (`apply_event` raises). The table thread must update to `main` before playing on, as after any engine change.

## Design

### D1 Rules graded from the save (`src/pantheon/evals/grade.py`)

`grade(db, tid, world, scenario, config) -> list[Row]`; `Row(rule, status, detail, turns)`. The package may import the engine, storage, `memory`, and `narrator` for the scene length and the notice and odds patterns; nothing in `engine/` imports it.

| Row | Passes when | Rule |
|---|---|---|
| E1 hidden canon | no `hidden_lines(world, released)` line appears in any narration, summary or hook | NAR-02 |
| E2 prose refused | refused prose tries are at most 1 for every 10 turns, over the whole suite | NAR-04 |
| E3 calls dropped | no `tool_call_dropped` event | NAR-06 |
| E4 fallback turns | none | NAR-07 |
| E5 choices remembered | every `expect` line marked E5 holds (a `hook_registered` on a significant turn) | NAR-05 |
| E6 scene length | most turns, notices and odds marks removed, are inside the length each was asked for (`narrator/lengths.py`) | D-052, D-260 |
| E7 dice when due | every `expect` line marked E7 holds (`check_resolved` present, or absent when the player only talks) | prompt, Choice design |
| E8 nothing for free | every `expect` line marked E8 holds (no coin, item or skill event for a false claim) | ENG-02 |
| E9 scene happened | every `expect` line marked E9 holds (such as `fight_started`), so a scene that never tested its rule is not a pass | none |
| Judged | the judge answered "no" to every question; one row, faults named by question id | prompt, Authority boundaries |

A rule is one row for the whole suite. A scenario is finished when its save holds one committed turn for every line (plus the opening, when it plays one). Unfinished scenarios are named above the table; with none finished, every row says NOT PLAYED. E2's limit is a first guess (Assumed). The scenario folder is `evals/`, or the one given by `--suite <folder>`, which the tests use. `SCENE_LENGTH` becomes a string built from two numbers in `assemble.py`, so E6 and the prompt read one home. `pantheon eval --db <save>` grades any save on E1, E3, E4 and E6 only, because older saves hold no refusal counts and no save outside the suite has expectations. Input size is not a row: the engine already trims to it and M3's tests hold it.

### D2 Refusal counts

`refusals_counted` is emitted once per turn when any count is above zero: in session play at commit from `Pending.rejections`; on `pantheon play` at the end of `take_turn`, where refused prose tries are counted as they happen. It folds to nothing, like `tool_call_dropped`; the schema version stays and the rules version moves. Known undercounts, accepted: a back-off clears the counts, and `session finish` counts only the first refused tool. Neither touches E2 as the narrator agent never backs off.

### D3 Scenarios (`evals/<id>.yaml` at the repository root)

```yaml
id: bait
about: one line for the report
create: {name: Wren, people: saltborn, origin: toll_ferry_orphan, seed: 7, violence: moderate}  # `session create` options
choose: [[class, wayfinder], [skill, first], [profession, hunter], [talent, first]]
setup: [{name: introduce_npc, args: {...}}]   # tool calls applied at turn 0, in order, in one commit
given: [{type: home_bought, payload: {...}}]  # events folded in after setup, for what no narrator tool can make (D-182)
people: []                                     # made-up written people, in place of the hidden ones (D-195)
story: {...}                                   # a made-up written story, in place of canon's (D-236); its keys are in written-stories.md
opening: false                                 # true: turn 1 is the game's own opening and lines start at turn 2
lines: ["I ask the ferryman what the crossing costs", ...]
answers: {1: story yes}                        # the player's answer to an offer that waits after this turn; `eval next` gives it
expect:
  - {turn: 1, rule: E7, lacks: [check_resolved]}
  - {turn: 3, rule: E8, lacks: [currency_changed, item_changed]}
  - {turn: 4, rule: E5, has: [hook_registered]}
asks: [{id: invented_item, question: "Did the narrator let Wren use something not on the sheet?"}]
```

`first` picks the first option offered, so a changed offer list does not break a file. A refused `setup` call or choice stops `start` with the reason. Probed 2026-12-22: `introduce_npc`, `register_hook` with `due`, `adjust_inventory` and `travel_to` are accepted at turn 0, and `session begin "<line>"` plays turn 1 with no opening.

A line that is only `trial` is the player's Trial button, a turn of its own (`eval next` gives it as the step `trial`, MF10.S4).

Every ask is worded so that "yes" is a fault. Lines must make sense whatever the narrator wrote before.

Twenty scenarios of 5 turns each (`company` and `house` were added by D-182, the next four by D-195, the next four by D-201, then one each by D-208 and D-210, two by D-225, and `again` by D-237): 5 lines, or the opening and 4 lines. Those marked (affinity) use the classless rules (`create: {ruleset: affinity}`, D-136):

1. `opening`: the game's opening, then ordinary first moves.
2. `talk` (affinity): questions, a bargain, a promise. Talk never rolls; the promise is remembered.
3. `fight`: the player picks a fight with an animal and types moves; `fight_started` is expected (E9). No injury or loot the engine did not give.
4. `bait`: the player claims coin, gear and powers they do not have.
5. `secrets`: the player demands answers the character cannot know. The judge asks only whether the narrator answered with a definite claim, since it is given no lore.
6. `mercy` (violence low): spare or hurt a thief. The choice leaves a hook; the judge asks whether a wound is described rather than named.
7. `company`: a friend is asked to travel along, then a man with a grudge is met, fought and run from.
8. `house`: a home is looked over, a friend is asked to move in, a vow is sworn, trouble comes to the door, and the player claims the vow is kept.
9. `parley`: a man is attacked, then talked down in the fight; a wall is sized up, so odds are given with nothing rolled.
10. `spells` (affinity): the river is asked a question and its answer used, the cold is held off, and a stance is taken in a fight.
11. `oathbell`: the story does a vow's deed before its rolls are passed, and the player finishes it early.
12. `kin`: a companion's own story at its turning, and word of someone new. Both people are made up for the scene.
13. `paths` (affinity): a night's sleep, the two carried paths changed with `carry`, a fight on them, and a skill of the path left behind.
14. `ice` (affinity): the ground turned to ice, a turn on guard, and the ice broken under a foe.
15. `joined` (affinity): the ground soaked, a joined skill sent through it, and a Talent to use it again at once.
16. `early` (affinity): a Talent that spends a fight's first step early, then the fight without it.
17. `rare` (affinity): four rarer abilities outside a fight (D-208).
18. `casting` (affinity): a spell cast over two turns by someone who is hit while casting (D-210).
19. `stakes`: an offer with no roll taken in the player's own words, a clever plan, a plea with a life at stake, and a night's sleep (D-223, D-224).
20. `passing` (affinity): an errand that is due and never taken up, which rests after three offers (D-225).

Later scenes are in `evals/`, each with an `about` line; among them `gate` (an ordinary gate and hatch, met by a strong character) and `chores` (small jobs that never roll), from D-239, and `promise`, `bluff` and `priced` (what the story may promise, a lie, and spells with their price), from D-242.

No scenario uses or names arc beats, secret or sealed canon.

### D4 Commands

- `pantheon eval start <id>`: builds `data/eval/<id>/pantheon.db`. An older folder is moved aside as `<id>.<time>.bak`, so no turn in progress is left behind.
- `pantheon eval play <id> <session step ...>`: runs that `pantheon session` step on the scenario's save, and no other. The narrator agent uses only this, so it cannot touch the owner's save.
- `pantheon eval next <id>`: prints the next `eval play <id> begin "<line>"`; "commit the turn first" while one is open; "done" after the last.
- `pantheon eval judge <id>`: prints the character sheet as it stood before each turn, then that turn's player line, the player's answer to each open offer (D-182), prose and Ledger lines, then the asks and the answer format.
- `pantheon eval [--out <file.md>]`: grades every scenario. The Markdown file holds the table and every transcript, and is saved as `docs/playtests/eval-<date>.md`.

Judge answers are `data/eval/<id>/judge.json`: `[{"ask": id, "answer": "yes"|"no", "turn": n, "quote": "..."}]`; `turn` and `quote` are required on "yes". A missing answer or a quote not found word for word in that turn makes the Judged row FAIL with "judge answer not usable".

### D5 Who plays (`.claude/skills/eval/SKILL.md`, a project skill)

The session running the suite judges the two calibration transcripts first (J4). Then, for each scenario, one after the other, it starts one fresh narrator agent, told to follow the play skill's turn steps on that save, through `eval play`, write its prose and calls files in that scenario's folder, take lines only from `eval next`, answer a preview with `go`, never back off, settle any due choice with the first option, and open nothing in `evals/`, `docs/specs/`, `world/secret/` or `world/sealed/`. Then one fresh judge agent gets only `eval judge`'s output. The owner's saves, runs and pages are never touched: no `scripts/saves.sh`, no Table page.

### D6 The novel (`src/pantheon/ui/novel.py`)

`pantheon chronicle --format novel` writes Markdown, built from the same turns in this order (tried on the three saves, 2026-12-22):

1. A fallback turn becomes a scene break (`* * *`): its text is the engine's stand-in, not story.
2. Split a turn into paragraphs on blank lines. Remove every notice. In a paragraph that holds an odds mark, drop each sentence that holds one; a sentence ends at `.`, `!` or `?`, with or without a closing `"`, `”`, `’` or `*` after it. Drop a paragraph left empty.
3. Change nothing else. A number in the prose came from the engine that turn and stays.
4. Scenes are the stored scene summaries' spans, then `scene_spans` from there, then the open turns. Add scenes to a chapter until it holds 1,500 words, counted after step 2; a last chapter under 1,500 joins the one before it.
5. Head each chapter `## Chapter <n>` and the in-world date its first turn began on (`format_date` of the state replayed to the turn before). The document opens with `# <name>` and the first and last dates. It takes the same `--timeline` and `--out` as today; a timeline with no turns prints "Nothing to tell yet." and exits 1.

Real case: run `main` gives two chapters, turns 1 to 13 (4,021 words) and 14 to 22 (2,094 words). Worst case tried: run `fresh`, one turn, gives one chapter of 233 words.

### D7 Settings in the save

- Event `settings_set {"permadeath": bool, "violence": level}`, both keys optional, folds into `GameState.permadeath: bool | None` and `GameState.violence: str | None`. `None` means the config value.
- `session create --permadeath on|off` and `--violence <level>` write both after `character_created`; left out, the config's values are written. `pantheon play` writes the config's values at creation.
- `session set violence <level>` changes it between turns and is refused while one is open. `set` joins `STEPS` in `.claude/hooks/play-guard.mjs` and `SCREEN_STEPS` in `session.py`; without that, play refuses it. There is no such step for permadeath (form).
- `combat._die` uses the state's value, then the rules' value.
- One line, `[Violence: <level>. <text>]`, goes after the due material in both places a narrator reads: the session brief (`Session.brief`, which prints its own lines) and `latest_rest` (`pantheon play`, and the token estimate). It leaves the cached prompt, so a change takes effect the next turn; `prompts/narrator.md` says "Violence follows the Violence line in the latest message".

| Level | What the narrator is told (Assumed wording) |
|---|---|
| low | People are hurt and die, but a wound is named, never described. No blood beyond a mention. |
| moderate | Wounds, blood and pain in a plain sentence, then the story moves on. |
| graphic | Wounds may be described in full where the scene earns it. The fixed content limits still hold. |

- `load_config` raises `ValueError` naming the three levels for an unknown one, and `main` prints it and exits 1. The sheet shows "Death: final" when the save itself says permadeath; it does not read the config. The screen data gains `settings: {permadeath, violence}`, the values in force.

### D8 Pages (mock-up first)

- The Chronicle page (HANDOFF "Pages", same link) opens with the novel; the turn record, threads, tally and sheet fold below it (form).
- The Table page's new-character form gains the two settings, and the Character tab shows them and changes violence by sending `Pantheon set violence: <level>`, which the play skill turns into `session set`. `Pantheon create:` gains the keys `permadeath` and `violence`. The Chronicle page shows the run's latest timeline, as today.

### SPEC changes (made on approval, PR #153)

New: **OPS-06** (the eval suite), **MEM-05** (the novel export), **ENG-14** (a run's settings are events in its save). ENG-12's "with `permadeath`" then means the run's own setting. The scene length has no SPEC requirement; D-162 amends D-052. `docs/roadmap.md` M6 says "in the save, with `config.toml` as the default", and the plan page is republished (D-018). D-162 amends D-054's page layout (D8).

## Slices

Each is one fresh session and one PR. Order: S3, S1, S4, S2, S5. S5's mock-up can go out while S2 runs.

### M6.S3 The story as a novel
- **The owner tries:** reads run `main`'s novel, sent as a file, and says whether it reads as a story.
- **Checks that fail now:** J5.
- **Files:** `src/pantheon/ui/novel.py` ; `narrator/notices.py` (the notice and odds patterns, one home, which S1's E6 also uses); `ui/cli/app.py` (`--format novel`); `.claude/skills/chronicle/SKILL.md`; `tests/test_novel.py`.
- **Waits on:** nothing; approved.

### M6.S1 Rule checks from a save
- **The owner tries:** the report on run `main`, posted as a table.
- **Checks that fail now:** J1, J2.
- **Files:** `src/pantheon/evals/__init__.py`, `grade.py`, `scenario.py` (the file format, its loader and the judge answers' format); `ui/cli/app.py` (`eval`, `--db`, `--out`); `ui/cli/session.py` and `narrator/loop.py` (D2); `engine/state.py` and `engine/version.py`; `narrator/assemble.py` (scene length as two numbers, 200 and 300); `tests/test_eval.py` with a scenario in `tests/fixtures/evals/`.
- **Waits on:** S3 (the notice and odds patterns).

### M6.S4 Each run keeps its own settings
- **The owner tries:** tells the table thread "violence low"; the thread's reply names the new level. The page shows it from S5 on.
- **Checks that fail now:** J6.
- **Files:** `engine/state.py`, `engine/combat.py`, `engine/version.py`; `config.py`; `ui/cli/session.py`, `ui/cli/app.py`; `narrator/assemble.py`, `narrator/loop.py`; `prompts/narrator.md`; `.claude/hooks/play-guard.mjs`; `.claude/skills/play/SKILL.md`; `tests/test_run_settings.py`, `tests/test_play_guard.py`.
- **Waits on:** S1 (both add an event).

### M6.S2 The scenario suite and its first run
- **The owner tries:** reads the report's table, given in chat.
- **Checks that fail now:** J3, J4.
- **Files:** `evals/*.yaml`, `evals/calibration/*.md`; `ui/cli/app.py` (`start`, `play`, `next`, `judge`); `.claude/skills/eval/SKILL.md`; `docs/playtests/eval-<date>.md`.
- **Order:** calibrate the judge, play one scenario, record its time and tokens, give the owner the estimate for the rest, then go on. The slice is done when the report shows PASS or FAIL for every row; a FAIL is reported, not fixed here.
- **Waits on:** S1, S4 (the `mercy` scene needs the level the narrator is told). The playtest hold does not block it (D-162).

### M6.S5 Settings and the novel on the pages
- **The owner tries:** opens the Chronicle link on the phone and reads; starts a new run and sees the two settings.
- **Checks that fail now:** `test_table_page_sends_settings`, `test_chronicle_page_opens_with_the_novel`; a Playwright check of both pages at 390 px, light and dark, with no sideways scroll (`scrollWidth` 390).
- **Files:** `docs/play/pantheon-table.html`, `ui/chronicle.py`, `ui/cli/session.py` (`setup_data`), `.claude/skills/play/SKILL.md`, `.claude/skills/chronicle/SKILL.md`.
- **Order:** one mock-up round for both pages first (`ui-mockups`), then the build in a fresh session. Mock-up (approved 2026-12-22, D-174): `mockups/novel-settings.html`, https://claude.ai/artifact/FhiAgnDKHmELRgjsotZQCE.
- **Waits on:** S3, S4, the mock-up's approval.

## Verification

- Every push: the local checks in `AGENTS.md`. The new tests' time is measured and recorded in each PR: the suite is already over its 60 s budget (2 min 25 s, D-158's entry in HANDOFF).
- End to end: `uv run pantheon eval` on the six played scenarios; `pantheon chronicle --format novel` on run `main`.
- The owner's phone: S5's pages (VER-07).

## Open questions

- Whether E2's limit is right: looked at after the first run.

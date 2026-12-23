# MF.S9 Your own vows: goals the player sets, with progress and a payoff

- **Status:** Approved (owner, 2026-12-22: every recommended answer on `questions-vows-1`, no default vetoed, and "Approve" on `mockup-approval-vows-1`). Built in PR #168.
- **Planned in:** D-161 (feature 6 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md`. **Decisions:** D-177.
- Items marked **(form)** are the owner's answers; items marked **(default)** were on the form's veto list and stand. The rest are first guesses, recorded as Assumed in D-177.

## Problem

Every goal in the game comes from the narrator or the engine: hooks, petitions, jobs, arcs. The player can want something, but the game cannot hold it, count it or answer when it is done. The research note's reference (Ironsworn) makes kept vows the way a character grows; its named risk here is XP farming.

## A vow is not an Oath, a promise or a job

| | Who sets it | Who judges it | What it gives | Ends |
|---|---|---|---|---|
| Oath (D-059) | a god offers it | the god, through Burden tests | lasting gifts and Standing, for a Burden | never, unless breached |
| Promise (D-167) | the narrator notes the character's word | the narrator's `kept` | that person's trust | when kept or its day passes |
| Job (D-166) | the Tallyhouse posts it | the engine counts proof | coin, XP, Standing | by its deadline |
| **Vow** | **the player, in their own words** | **the engine counts proof** | **XP, and the trust of one person who heard it** | **when kept, broken or given up** |

No god hears a vow, and it never moves Standing. "Oath" stays the word for gods; the page and prompts say "vow" only for this.

## What proves a vow (form)

The narrator matches the player's words to one row. The engine checks that the match is possible, shows the terms, and from then on counts alone.

| Kind | Proof, ordinary | Proof, great | What the engine reads |
|---|---|---|---|
| `foes` | 3 foes of one named creature, or one named foe that holds a grudge | 6 foes, or 2 elites | creatures at 0 hits, counted where `jobs.fallen` counts, before `learned` is set; a grudge foe by `Foe.grudge`, since it may be a person, who has no `creature` |
| `rift` | close 1 small rift | close a rift from `rifts.yaml` | `rift_closed` |
| `jobs` | 2 jobs done | 4 jobs done | `beat_recorded` with a job and outcome `done` |
| `rule` | hold a rule through 3 fights | through 6 fights | `fight_ended`, the drink move itself (a Reckoning also emits `item_changed`), people at 0 hits |
| `rolls` | 3 passed rolls made for the vow, then a last one | 5, then a last one at Severe | `check_resolved`, after any reroll |

- **Tier:** fixed at swearing, to the character's tier then. Foes, jobs, rifts and rolls count at that tier or above, so growing never makes an open vow harder. A fight counts for a rule only with a standard or elite foe at that tier.
- **Rules** (a fixed list): never run (`fled` breaks it), no tonic or draught in a fight, bring down no person. A fight counts only when it is won and the rule was tried in it: for running or tonics, the character started it at half HP or more and fell below half; for people, one of them was worn down to half their hits and the fight then ended in the story with nobody brought down, since a won fight leaves no one standing. Someone a companion brings down breaks that rule too. A fight that did not try the rule counts for nothing and breaks nothing.
- **Rolls:** `request_check` takes an optional `vow: <id>`, Hard or tougher, at the character's tier or above. At least 3 turns pass between two that count, so an ordinary vow takes 10 turns or more. Any outcome but a failure passes, as for jobs. Failing the last roll takes one step back, and the last roll can be tried again. One can end early: see "Finishing early".
- No vow is weighed or sworn in the middle of a fight, so nothing already done in it counts.
- **Refused:** what would come anyway: a level, a tier, a skill rank, days passing, coin held (default). The narrator says so in the story and offers a nearby goal.
- Only what happens after swearing counts (default).
- **Impossible vows:** when the engine sees that a vow can no longer be kept (its grudge ended by peace or a closed rift, or no rift or job of its tier or above can appear), it releases it: no payoff, no cost, and the place is free.

## Flow

1. The player types a vow ("I vow to...") as their move. In that turn the narrator may call `propose_vow {words, kind, target, size, heard_by, against_oath}`. The engine refuses it unless `words` is one unbroken piece of the player's typed move that starts at the vow phrase. So the narrator can neither invent a vow nor drop a word from one. (The simulation does not hold the typed move today; the build passes it in.)
2. The engine emits `vow_offered` with the terms in words and numbers. The page shows the card from the mock-up; `session choose vow swear|leave` answers it. An offer left open closes when the next story turn commits. One card at a time: while an Oath offer or clash waits for an answer, the vow card waits behind it and does not close.
   `against_oath` names a sworn Oath whose Burden the vow would break. The card then says "This goes against your <Oath>" (default). Swearing is not a Breach; doing the deed still is, by the usual Oath rules. Walking away is free (default).
3. `vow_sworn` stores it in `GameState.vows`. `heard_by` must be a person in the People list who is in the scene, by the narrator's word; one at most. A vow may have no listener: then it pays XP only, and the card says nobody heard.
4. `vow_progressed`, `vow_kept`, `vow_broken` come from the engine at commit, after rerolls settle (as `jobs.settle`), never from a tool. A vow kept in a fight pays when the fight ends.
5. The player types that they give a vow up; the play session runs `session vow drop <n>`, which prints the cost and changes nothing, and `yes` does it once the player confirms. Only the player can.

## Payoff (form)

- An ordinary vow pays the `major` reward (161 XP at Tier 1), a great one the `milestone` reward (403), scaled by tier as every reward is (D-134). One great vow open at a time (default). `grant_xp` is refused once a vow is kept in the turn, as for a paid job; XP the story granted earlier in the same turn, for something else, stands.
- The person who heard it remembers: kept counts as a help (+10), broken as a harm (-10), through `trust.remember`, the same sizes as a promise, and under the same limit: a person warms by one deed's worth a day (D-167).
- It is recorded in the Chronicle and the novel. No title, stat or lasting bonus: hidden titles hold that slot under a ceiling (D-163).

## Finishing early (MF2.S3, D-190)

A vow settled by rolls can end before its count is full (owner, round `questions-vow-early-1`, 2026-12-23: both recommended answers, no default vetoed). Every other kind is still counted in full.

1. **The story does the deed.** The narrator calls `offer_vow_end {vow, reason}`, on its own judgement or because the player's move says so. It keeps nothing. It is offered as a tool only while such a vow is open, and never in a fight.
2. **The player decides.** With at least one step passed, the page asks on the vow card: "Finish it now" or "Carry on", with both pays. Carrying on is free. It can be changed later by typing it (`session vow finish <n>`, `session vow carry <n>`), and the card asks again once a step moves.
3. **One last roll.** Their next move that serves the vow makes it, as hard as that size's last roll always is, without the wait between two rolls that count. It cannot settle a job, a grudge or a Trial as well.
   - **Passed:** the vow is kept, and pays (steps passed + 1) of its steps: 80 of 161 XP at 1 of 4, 134 of 403 at 1 of 6. Whoever heard it trusts the character as for any kept vow, and the waits after a kept vow are the same.
   - **Failed:** a step back, as for any last roll. The player is asked again while a step is left.

**Pace** (`scripts/pacing_sim.py` copied with rolls vows played step by step, 1,000 runs a line; the play pattern, how often a turn serves a vow and how often an end comes early are estimates). Median turns to the end of Level 10: 188 against 187 without early ends in likely play with an ordinary vow. A player who only farms vows, with a narrator who always agrees, gains about 1 turn at most over three seeds (173, 174 and 173 against 173, 175 and 174). Full pay would have given 160 against 173.

Tests: `tests/engine/test_vow_early.py`.

## Breaking one (form)

Giving it up, or breaking its rule: no XP, the person who heard it trusts the character less, and the vow's place stays shut until the next level (or Renown step). Giving up a vow against a kind of creature the character has never fought is free: it may not exist, or be people, whom no fight counts. Two places in all (default). After a kept vow, the same counted goal (kind and target) can't be sworn again until the next level, and no other `rolls` vow can either, whatever its words. A level gained in the turn the vow is kept does not count, since its own pay may have brought it.

## The story tests it (form)

At most one test at a time, the first at least 8 turns after swearing and 8 turns between them. Turns, not days: run `main` was on day 0 after 22 turns. The narrator's due material names the vow; `register_hook` takes `tests_vow: <id>`, and the hook shows under Threads like any other. A test is a chance to move the vow on or a temptation to break it. Turning it down costs nothing. It never sets `due`, so it never becomes the required way back (D-145).

## State and saves

`GameState` gains `vows`, `vow_offer`, `vows_made`, `vow_shut` (the level at which each shut place was lost) and `vows_kept` (kind, target, level), all with empty defaults, so older saves load unchanged. Numbers live in `world/data/vows.yaml`. New module `engine/vows.py`; `RULES_VERSION` goes up. A Reckoning leaves vows open.

## Checks (in `tests/engine/test_vows.py`, each seen failing first)

- `test_only_the_players_words_make_a_vow`: words not in the typed move are refused; no tool emits `vow_sworn`, `vow_progressed`, `vow_kept` or `vow_broken`.
- One proof test a row, with a near miss for each: a lower-tier foe, a grudge foe who is a person, a failed roll, two rolls within 3 turns, a job lapsed, a fight against minions only, a fight that never tried the rule.
- `test_an_impossible_vow_is_released`, `test_an_oath_offer_goes_first`, `test_no_listener_pays_xp_only`.
- `test_a_reroll_replaces_the_roll`, `test_nothing_before_swearing_counts`, `test_goals_that_come_anyway_are_refused`.
- `test_kept_pays_once`, `test_broken_shuts_the_place_until_the_next_level`, `test_the_one_who_heard_remembers`.
- `test_a_test_can_be_turned_down`, `test_old_saves_have_no_vows`, and a determinism test at one seed.
- The page: the offer card, the Journal card and the Ledger line, compared with the mock-up at 412 px.

## Pace

Simulated with a copy of `scripts/pacing_sim.py` (1,000 runs; the play pattern and the vow rate are estimates). Turns to the end of Level 10, median:

| Vow pay | One kept every 15 turns | Every 30 turns |
|---|---|---|
| none (today) | 191.5 | 191.5 |
| 161 each | 171 | 181 |
| 403 each | 147 | 166 |
| 806 each | 120 | 148 |

The planned mix (every third vow great): 169 turns at one every 20 turns, 177 at every 30, 180 at every 40. The build kept these numbers and repeated the run: 169, 177 and 180 again.

## Alternatives rejected

- **Counted goals only:** nothing can be farmed, but "find out who betrayed me" could not be sworn, and those are the vows a story wants.
- **The narrator says when it is kept:** the research note's RPG OS finding (goals that stayed open after they were done) and ENG-01 rule it out.
- **A hook with a flag:** hooks have no progress, and `resolve_hook` lets the narrator close them.
- **Deadlines in days:** days barely pass in play.

## Slices

One build session: engine, tools, session commands, page, prompts. No arc, companion (S6) or home (S8) is needed.

# MF.S10 Time between adventures: choose how to spend a week while the world moves

- **Status:** Approved (2026-12-22): the owner took every recommendation on `questions-downtime-1`, vetoed nothing and approved the mock-up on `mockup-approval-downtime-1`. Mock-up https://claude.ai/artifact/8WkChf454bUb1UNxUwAw4M (`mockups/week.html`, `mockups/week-table.html`). Built in PR #172.
- **Planned in:** D-161 (feature 7 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md` (Blades in the Dark's downtime). **Decisions:** D-178.
- **(form)** marks an answer the owner chose. **(default)** marks a default the owner did not veto. The rest are first guesses (assumed).

## Problem

Training, crafting and rest are separate actions, and nothing makes a player spend time. Run `main` is still on day 0 after 22 turns. So what hangs on days (the board's new jobs, small rifts, visits, grudges, clocks) hardly ever happens. The research note names the main risk: a menu feel.

## What it is

A **week** is one player command in a town with a job board. The player picks two different things to do. The engine passes the days, settles both and says what they brought. The narrator then tells it as a scene, in the same turn. It adds no new random events: a week makes the systems that already wait on days happen.

## When (form)

- In a board town (`jobs.town_of`), from Level 1 (or Unwritten), outside a fight and a rift, not Downed, with no turn, choice or preview open, and with no foe with a grudge already arrived (deal with them first; a week would make them lose the trail).
- At least 10 turns after the last one (the turn of `GameState.week`), about one session. The first is open from turn 10.

## The six things

Two different ones a week (default). Each fills the week beside the other, so each counts all 7 days.

| Pick | What the engine does | Refused when |
|---|---|---|
| Train a skill | 7 days of `train` (D-065): 7 points, plus the yard's at home. A teacher on the affinity rules is paid for 7 days | the skill is at its cap, or the fee is short |
| Work for pay | 1 sp a day, times `tier_scale`, no roll: 7 sp at Tier 1 | never |
| Work at your trade | two tries at one recipe, or two gathers, each rolled and paid as today (D-121), with the workshop's bonus | no profession, or no materials |
| Spend time with someone | applied on the last day: `trust.remember` with kind `help` (+10), worded with the date the week began, so no two are alike: "You spent the week of 7 Seedtide with them in Cinder Ford." (cut short: "You spent a few days with them in Cinder Ford, from 7 Seedtide."). Its limits stand: one deed's worth a day, never past Friendly over a betrayal | they are lost, left behind, Hostile, the rival, hold a grudge, or were met in another region (`Npc.region`, new, set when they are introduced; empty in old saves, which counts as here) |
| Follow up a thread | one Routine check at the character's tier, on the character's best stat with no skill, so there is nothing to optimise. Any result but a failure sets `Hook.lead`: the narrator must tell one true new thing about that thread, and the next `request_check` with `follows: <hook>` gets +10 once | no thread shown in the Journal is open |
| Have an Injury healed | the healer's cure (D-069, D-176), same places and prices | no Injury, no healer in reach, or the coin is short |

**Pay.** D-176 puts an ordinary worker at about 2 sp a day (an estimate). Half of each day goes to the other pick, so 1 sp.

## What it costs (form)

- **Bed and board:** 7 sp, the canon price of an inn bed for 7 nights (`world/economy.md`). Nothing in the town where the character owns a home (`home.at_home`; never the start town as such).
- With less than that in the purse, Work for pay must be one of the two, and its pay covers the bed. So no one is ever locked out.
- **Order:** the whole sum is checked before anything happens: purse, plus pay for the days that will be spent, less bed, less a teacher's fee, less the healer. If it falls short, the week is refused with the missing amount.
- **The time itself.** 13 weeks are about a season, and at each season's end every world clock moves a segment, or two if nobody touched its threads.

## What it gives besides

- One `minor` XP reward for the whole week, as a `train` call pays today (default). `_train`'s own award is not paid as well.
- A full rest at the end. At home it counts as one rest there: the Rested bonus, and the herb bed's tonic (two with a housemate running it, never past 3 carried).

## The world moves

- `pass_time` runs once for the days spent (`_train`, `_craft`, `_healer_cure` and `_sleep` each pass time themselves, so the build splits that out of them), then the usual commit steps (`due.mark_due`) do the rest. Nothing new is rolled.
- **Cut short (form):** when a foe with a grudge that the character has heard of arrives in those days, the week ends that day. Such a foe is heard of at most 3 days before it arrives (`grudges._warn`), so a cut week is 1 to 3 days, and the card says so before the player commits. Training, pay, bed and a teacher's fee count the days spent; the trade gets one try, not two; time with someone counts as a kindness (+5); the thread is rolled as usual; healing needs its 3 days and is closed for a shorter week.
- **Warned first (form):** the card names each deadline the player can already see that the week would miss: jobs, bounties, petitions, promises, Oath offers and tests, and a companion left behind. When a hidden story beat would run out, it says only "Something in the story will not wait a week." Taking the week anyway is allowed.

## How it is told (form)

- `session week "<pick> [target]; <pick> [target]"` settles and saves everything first, as `session trial` does (D-037), and prints the `session begin` line for the scene.
- One turn, in the usual length: a moment from each pick, then what the week changed, ending on something the player can act on. The narrator reads a `Week:` line with the results. In that turn the engine refuses `train`, `craft`, `gather`, `grant_xp`, whole days of `advance_time`, and a warm `remember_deed` for the person the week was spent with, so nothing is paid twice.
- The page: a "Spend a week" row under the choices when one is open, which opens the card in the mock-up. It sends `Pantheon week: ...`. Two taps from the story, and it closes with "Not now". Typing it works too.

## Training outside a week (default)

`train` allows 30 days in one call, one call a turn (D-065 (8)). A week would then be the worse way to learn. The limit drops to 3 days a call, which amends D-065. No training event exists in any of the three saved runs.

## Other defaults (default)

Only the player takes a week. The two picks differ within a week; the next week may repeat them. A companion stays along and does nothing extra. A week never moves a vow: its roll carries no `vow`. Never in a rift, a fight or on the road. Running games can take one from now on.

## Measured

`/mnt/project-files/pantheon-plan/tools/downtime/pace.py`: `jobs_sim.py`'s play (1,000 runs, seed 1, jobs and small rifts on; the play pattern is an estimate) with a week added every so many turns. Medians.

| A week every | XP a week | Net coin a week | Level 10 done at turn | Coin a session |
|---|---|---|---|---|
| never (today) | | | 191 | 13.1 sp |
| 10 turns | 69 | 0 | 195 | 13.1 sp |
| 20 turns | 69 | 0 | 192 | 13.3 sp |
| 20 turns | 0 | 0 | 200 | 13.2 sp |
| 20 turns | 161 | 0 | 179 | 13.3 sp |
| 20 turns | 69 | +7 sp (working, own home) | 192 | 16.1 sp |
| 10 turns | 69 | +7 sp (the most possible) | 195 | 18.0 sp |
| 20 turns | 69 | -7 sp (inn, no work) | 192 | 10.5 sp |

So 69 XP keeps the pace where it is. Work at an inn breaks even. A home pays for itself slowly: 7 sp a week against a price of 200.

**Clocks.** Left alone every season, the two fastest fill after 180 days, about 26 weeks; the others after 270. A median Tier 1 with a week every 20 turns takes 8 weeks in all, so 56 days: no clock fills from weeks alone in Tier 1.

## Traced

Run `main` at turn 22 (a copy; not played on): Ddraig, Level 4, in Cinder Ford, 13 sp 33 cp, Lore at rank 1. Training Lore gives 7 points: 6 buy rank 2, its cap for now, and 1 is left. An inn takes 7 sp. No Injury, no materials for an Enchanter, and only the rival in the People list, so three of the six are open. That is thin, and it is the worst case: the narrator has to introduce people (D-167) before "spend time with someone" opens.

## State and saves

`GameState.week: Week | None = None` (`turn, day, town, days, cut_by, npc, lines`); `Npc.region: str | None = None`; `Hook.lead: bool = False`. Events: `week_spent {turn, day, town, days, picks, cut_by, npc, lines}`, `lead_found {hook_id}`, `lead_spent {hook_id}`; everything else uses today's events. Old saves load unchanged. Numbers in `world/data/weeks.yaml`. New module `engine/weeks.py`. `RULES_VERSION` goes up.

## Checks (`tests/engine/test_weeks.py`, each seen failing first)

- `test_a_week_needs_a_town_and_ten_turns`, `test_two_different_picks`.
- One test a pick, with its refusals; `test_a_lead_counts_once_in_odds_and_roll`.
- `test_bed_and_board`, `test_free_at_home`, `test_short_of_coin_must_work`.
- `test_the_whole_sum_is_checked_first`; `test_the_scene_pays_nothing_twice`; `test_no_week_while_a_grudge_waits`.
- `test_one_minor_reward_a_week`; `test_a_grudge_cuts_it_short`; `test_warnings_name_no_hidden_beat`.
- `test_only_the_player_takes_a_week`: the command emits `week_spent`, no narrator tool can.
- `test_old_saves_load`, determinism at one seed, and the page's strings in `tests/test_table_page.py`; the look at 412 px is a screenshot beside the mock-up, not a pytest check.
- `scripts/jobs_sim.py` gains a week option so the table can be measured again. Fights do not change.

## Settled by the fresh checks (2026-12-22, assumed)

Three fresh reviewers read this spec. What they left open is settled here, so a builder decides nothing.

**Picks and targets.** Ids and what may follow, exactly as the page sends them; the target is optional when only one fits.

| Id | Target | On the card |
|---|---|---|
| `train` | `<skill id>`, or `<skill id>@<npc id>` with a teacher (affinity rules) | held skills and specialities below their cap, each teacher's skills, then everyday skills not yet held. Typed, it takes whatever the `train` tool takes |
| `work` | none | |
| `trade` | `<recipe id>`; none for a gathering profession | recipes whose materials are in the pack for one try at least |
| `person` | `<npc id>` or the exact name | those not refused; the companion and the housemate count |
| `thread` | `<hook id>` | see below |
| `heal` | `<injury index>:shrine_priest` or `<injury index>:physician` | each pair that can happen here. The character's own healing skill needs no week |

**Order.** Validate everything; pay bed, fee and healer, take the pay; the trade's tries and the thread's roll; pass the days (`pass_time` of the days less one full rest, then the full rest itself, so the total is exact); then training, trust, the cure, the XP; then `week_spent` and the usual commit steps.

- **Trade:** the second try is skipped when the materials ran out. Profession XP is paid a try, as today. The hours are inside the week.
- **Grudges:** only those with `rift is None` and a hook. `comes_on <= day` refuses the week; `comes_on < day + 7` cuts it to `comes_on - day` days. One not heard of yet does not cut it: it is heard of afterwards, as today.
- **A cut week** keeps the whole XP reward and the full rest. The 10 turns still count, so there is nothing to farm.
- **Threads that count:** open hooks from the story. Never a god's, a bounty, a job, a grudge, a companion's own story (its words are kept from the player), or one already led. The tier is `max(1, tier)`; a tie on best stat takes the sheet's order; no home bonus is spent.
- **The lead:** `request_check` gains `follows: int | None`. Refused with `trial_hook`, `job` or `grudge`, or when the hook is closed or has no lead. It is spent when the roll is made, not by a preview. It shows as a named bonus on the Ledger line. It does not expire.
- **Warnings:** a deadline is missed when `deadline < day + days`: jobs, bounties, petitions, promises, Oath offers and tests, atonement, a companion left behind, and a clock the page already shows that would fill. A due arc beat, or anything else the page does not show, gives only the one plain line.
- **Typed weeks:** `session week` with a warning or a cut in store prints it and stops, changing nothing; `--go` goes ahead. The page's button is `--go`, since its card has already said it.
- **A choice that opens** (a level, a trial) comes first, as today; the results wait on `GameState.week` and reach the brief whenever `week.turn` is the turn being played.
- **The scene turn** (`week.turn == sim.turn`) refuses: `train`, `craft`, `gather`, `grant_xp`, `cure_injury`, `rest`, `short_rest`, `day` and `days` of `advance_time`, `apply_effect` from `rest`, a positive `adjust_currency`, and a `remember_deed` of kind help, kindness or amends for that person.
- **Prompt only, not checked by the engine:** a moment from each pick, one true new thing about a led thread, an ending to act on.
- **Contested:** training 3 days every turn gives more days than one week. A turn is what it costs, and a week gives 7 days and a second thing for one turn.

**`screen.week`** is `{label, hint, title, cost, warns[], picks[{id, name, gives, off, ask, targets[{id, name}]}]}` or null, with the strings of `mockups/week-table.html`. The play skill maps `Pantheon week: <picks>` to `session week "<picks>" --go`.

## Alternatives rejected

- **Several turns, one a pick:** more story, but a quarter of a session goes to one week. The owner chose one turn.
- **A table of random events:** visits, grudges, boards and rifts already come by the day, and would crowd it.
- **A long project on its own clock** (as in Blades in the Dark): vows (S9) already hold a goal the player sets, with progress.
- **Weeks at any time, back to back:** turns training, trust and pay into a farm.
- **The narrator offers or takes the week:** choices that belong to the player are player commands (`docs/LESSONS.md` "narrator").

## Risks

- **A menu feel.** Two picks and one scene hold it down; the scene must end on something to do.
- **Thin early on.** See Traced.
- **Weeks lapse things.** Petitions last 7 days and small jobs less, so the warning has to be right.

## Slices

One build session: engine, command, page, prompts. It needs no other open slice.

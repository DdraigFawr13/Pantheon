# MF.S10 Time between adventures: choose how to spend a week while the world moves

- **Status:** Draft. Waits for the owner's answers on `questions-downtime-1` and `mockup-approval-downtime-1` (form inbox). Mock-up https://claude.ai/artifact/8WkChf454bUb1UNxUwAw4M (`mockups/week.html`). Checked by one fresh reviewer (12 findings, all fixed), not the three passes of `write-spec`; those run once the answers are in. Nothing is built before them.
- **Planned in:** D-161 (feature 7 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md` (Blades in the Dark's downtime). **Decisions:** D-178 (Proposed).
- **(form)** marks a question to the owner, written here as recommended. **(default)** marks an item on the form's veto list. The rest are first guesses (assumed).

## Problem

Training, crafting and rest are separate actions, and nothing makes a player spend time. Run `main` is still on day 0 after 22 turns. So what hangs on days (the board's new jobs, small rifts, visits, grudges, clocks) hardly ever happens. The research note names the main risk: a menu feel.

## What it is

A **week** is one player command in a town with a job board. The player picks two different things to do. The engine passes the days, settles both and says what they brought. The narrator then tells it as a scene, in the same turn. It adds no new random events: a week makes the systems that already wait on days happen.

## When (form)

- In a board town (`jobs.town_of`), from Level 1 (or Unwritten), outside a fight and a rift, not Downed, with no turn, choice or preview open, and with no foe with a grudge already arrived (deal with them first; a week would make them lose the trail).
- At least 10 turns after the last one (`GameState.week_turn`), about one session. The first is open from turn 10.

## The six things

Two different ones a week (default). Each fills the week beside the other, so each counts all 7 days.

| Pick | What the engine does | Refused when |
|---|---|---|
| Train a skill | 7 days of `train` (D-065): 7 points, plus the yard's at home. A teacher on the affinity rules is paid for 7 days | the skill is at its cap, or the fee is short |
| Work for pay | 1 sp a day, times `tier_scale`, no roll: 7 sp at Tier 1 | never |
| Work at your trade | two tries at one recipe, or two gathers, each rolled and paid as today (D-121), with the workshop's bonus | no profession, or no materials |
| Spend time with someone | applied on the last day: `trust.remember` with kind `help` (+10), "You spent a week with them in <town>." ("another week" when that is already remembered). Its limits stand: one deed's worth a day, never past Friendly over a betrayal | they are lost, left behind, Hostile, the rival, hold a grudge, or were met in another region (`Npc.region`, new, set when they are introduced; empty in old saves, which counts as here) |
| Follow up a thread | one Routine check at the character's tier, on the character's best stat with no skill, so there is nothing to optimise. Any result but a failure sets `Hook.lead`: the narrator must tell one true new thing about that thread, and the next `request_check` with `follows: <hook>` gets +10 once | no thread shown in the Journal is open |
| Have an Injury healed | the healer's cure (D-069, D-176), same places and prices | no Injury, no healer in reach, or the coin is short |

**Pay.** D-176 puts an ordinary worker at about 2 sp a day (an estimate). Half of each day goes to the other pick, so 1 sp.

## What it costs (form)

- **Bed and board:** 7 sp, the canon price of an inn bed for 7 nights (`world/economy.md`). Nothing when the town is the character's home town.
- With less than that in the purse, Work for pay must be one of the two, and its pay covers the bed. So no one is ever locked out.
- **Order:** the whole sum is checked before anything happens: purse, plus pay for the days that will be spent, less bed, less a teacher's fee, less the healer. If it falls short, the week is refused with the missing amount.
- **The time itself.** 13 weeks are about a season, when every clock moves (two segments if left alone).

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

## Also on the veto list (default)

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

**Clocks.** Left alone every season, the two fastest fill after 180 days, about 26 weeks; the others after 270. A median Tier 1 with a week every 20 turns holds 8 weeks, or 56 days.

## Traced

Run `main` at turn 22 (a copy; not played on): Ddraig, Level 4, in Cinder Ford, 13 sp 33 cp, Lore at rank 1. Training Lore gives 7 points: 6 buy rank 2, its cap for now, and 1 is left. An inn takes 7 sp. No Injury, no materials for an Enchanter, and only the rival in the People list, so three of the six are open. That is thin, and it is the worst case: the narrator has to introduce people (D-167) before "spend time with someone" opens.

## State and saves

`GameState.week_turn: int = 0`; `Npc.region: str | None = None`; `Hook.lead: bool = False`. Events: `week_spent {town, days, picks, cut_by}`, `lead_found {hook_id}`, `lead_spent {hook_id}`; everything else uses today's events. Old saves load unchanged. Numbers in `world/data/weeks.yaml`. New module `engine/weeks.py`. `RULES_VERSION` goes up.

## Checks (`tests/engine/test_weeks.py`, each seen failing first)

- `test_a_week_needs_a_town_and_ten_turns`, `test_two_different_picks`.
- One test a pick, with its refusals; `test_a_lead_counts_once_in_odds_and_roll`.
- `test_bed_and_board`, `test_free_at_home`, `test_short_of_coin_must_work`.
- `test_the_whole_sum_is_checked_first`; `test_the_scene_pays_nothing_twice`; `test_no_week_while_a_grudge_waits`.
- `test_one_minor_reward_a_week`; `test_a_grudge_cuts_it_short`; `test_warnings_name_no_hidden_beat`.
- `test_only_the_player_takes_a_week`: no narrator tool emits `week_spent`.
- `test_old_saves_load`, determinism at one seed, and the page against the mock-up at 412 px.
- `scripts/jobs_sim.py` gains a week option so the table can be measured again. Fights do not change.

## Alternatives rejected

- **Several turns, one a pick:** more story, but a quarter of a session goes to one week. On the form.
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

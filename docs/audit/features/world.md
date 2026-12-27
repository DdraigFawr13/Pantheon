# Living world II — change over time

[Rankings and shared rules](README.md) · Draft proposals. Paths are relative to src/pantheon. Use invented test fixtures before requesting any new canon.

## 10 Dynamic world events

**Player value 10 · Effort 6.** Return to a road the player chose to ignore and discover what others did about it. The first test should work even when the character never accepts a quest.

**Build 1.** Use engine/calendar.py pass_time and existing engine/clocks.py fill_clocks as integration points. D-135 clocks already run written effects once. Reuse that mechanism for a single authored transition where possible. For a multi-step episode add a small state record with instance ID, approved template version, region, stage, entered day, next due day, outcome, source and disclosed facts. Start with one episode in one region. Author a short acyclic graph and validate that every route terminates. Reject zero-day cycles and conflicting ownership of an existing story clock.

**Example fixture.** Day numbers below are relative game days. Each row runs only while its source stage is current.

| Stage | Trigger | Next state | First visible effect |
| --- | --- | --- | --- |
| Open road | Approved disruption at day 0 | Delayed | A carrier reports a delay |
| Delayed | Verified player remedy by end of day 2 | Reopened | Carrier acknowledges help |
| Delayed | Start of day 3 without remedy | Detour | A public board note changes |
| Detour | Verified aid before day 6 | Reopened | The detour ends early |
| Detour | Start of day 6 | Locals resolved it | New arrivals hear who helped |

**Build 2.** Process committed events in game-day order. Settle verified actions before moving past their inclusive deadline. For jumps, process each crossed boundary in order, tie-breaking by stable instance ID. A late action cannot retroactively change a finished stage. Identify each transition by instance, prior stage and trigger. Emit its effect once through the ordinary event path. Once the game has recorded the consequence, 01 may report it at a safe stop. Suppress narration during a fight without pausing the recorded clock.

**Check W10.** Fork before the deadline and play intervention, inaction and late intervention. Compare a seven-day jump with seven daily steps. Reopen, replay and submit a duplicate transition. Already accepted work remains completable under the agreed terms. An uninformed player gets no source ID or hidden outcome in the page. The pilot changes a board description only. Gate route restrictions, price changes and extra active regions on a successful playtest.

## 14 Persistent dungeon changes

**Player value 9 · Effort 6.** On returning to a rift floor, a chalk mark or repaired crossing shows what the player changed on their last visit.

**Build 1.** D-116 and D-237 already preserve floor clearance and defeated guardians until refill. Read engine/rifts.py is_clear, clear_floor and close_core. Add one approved landmark choice on one previously reached floor. Store rift instance ID, floor, landmark ID, change kind, source turn, refill generation and duration policy. Use the saved instance in engine/small_rifts.py. Never regenerate an existing layout from newer data.

**Build 2.** On entering the same floor, render one visible change from the record. A temporary mark expires at refill. An approved permanent repair can persist for that instance until core closure. The first prototype changes description only. A later mechanical shortcut may skip repeated prose, while ordinary entry requirements, awards and guardian checks still run. Exclude supply caches until storage and loss consequences have been decided.

**Check D14.** Leave and return before refill, exactly at refill, after refill and after closing the core. The mark expires as specified, and the repair never appears in a second instance sharing the theme. Verify no duplicate floor loot or bypass of mandatory encounters. Compare the original and extended rift tests under identical seeds.

## 18 Autonomous rival adventurers

**Player value 9.5 · Effort 8.** A competing team takes an unclaimed board opportunity. Later the player learns how it went and can decide whether to cooperate.

**Build 1.** D-124 already owns one special rival, their level, encounters, protections and rumors. Leave engine/rival.py in charge of that character. Prototype one separate competitor using 13 and one expressly contestable posting. Store competitor ID, public name, current town, objective, posting ID, reservation day, next decision day and last outcome. No individual combat simulation, inventory or hidden knowledge. Use a reviewed deterministic rule such as taking the oldest eligible posting at the next scheduled day.

**Build 2.** Use engine/jobs.py take and refresh as the ownership boundary. Recheck availability at settlement. A player-accepted posting is protected. If the player already took it, the competitor selects another eligible posting or waits. An unavailable stale board action refreshes without spending anything. Provide a public reason for removal. Leave at least one suitable opportunity to the player and never take authored, mandatory or unique work. Resolve the competitor's outcome on the scheduler from 10. Publish once through 01.

**Check V18.** Race a player claim and competitor decision on adjacent turns. Only one actor may own a posting. With a single remaining suitable offer, the competitor waits. Repeat across refresh, save, fork and rollover. Compare the existing special rival's cadence and protection for identical inputs. Measure lost opportunities and idle stretches before permitting more actors.

## 20 Generational world simulation

**Player value 8 · Effort 10.** A later character may encounter the rebuilt landmark their predecessor helped restore, even when the earlier save is unavailable.

**Build 1.** D-179 and engine/past.py already support explicit selection of an earlier character and a copied record. Retain that boundary. Add an optional versioned legacy summary containing up to three approved, public, durable outcomes. Suggested fields are outcome key, stable place, public description key, relative age and rules version. Exclude private journals, undisclosed events, open commitments, live inventory, active rivals, property ownership and prior RNG state. No implied family tie.

**Build 2.** At character creation show the eligible effects and let the player omit them. Validate each against current public data, apply current canon first and import valid entries in stable order as initial events. Skip unsupported entries with a plain explanation. Never query the predecessor after creation. For a second handoff, carry only still-valid summaries, deduplicate by place and outcome, and preserve the existing gift limit. No compounding wealth or XP. This is a small inheritance prototype. Full population turnover and historical simulation require a separate time model and a content budget.

**Check Y20.** Create a successor, move the older database away in a temporary test directory, and continue. Compare the untouched and moved-source cases. Test an old save without the extension, an obsolete place, conflicting outcomes, a declined import and three successive generations. An ordinary fresh start remains identical. Gate expansion on a tester recognizing the earlier consequence without receiving spoilers or needing to read the former save.

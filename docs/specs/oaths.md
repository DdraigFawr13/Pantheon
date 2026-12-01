# Oaths as earned blessings

- **Status:** Approved (2026-12-01, spec form https://claude.ai/artifact/PxBrcbqQp1EbadVBt2YjvH). S1 built 2026-12-01 (D-062). S2 merged 2026-12-01 as PR #38 (D-066; mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, approved on https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87). S3 merged as PR #41 (D-067). S4 merged 2026-12-01 as PR #43 (D-068; mock-up https://claude.ai/artifact/Svo87pimxQJTfndiwBjT9w, approved on https://claude.ai/artifact/Nvmkw9Nxz8tqhLN13hyFxN).
- **Planned in:** Oath round 1 https://claude.ai/artifact/RbMcZNsWk8x6KKEkyunjw7, round 2 https://claude.ai/artifact/CtPKTDpKjTjKdFVBw9vXB1, gifts https://claude.ai/artifact/BAT9cyeDapfY3eb8bymjiu, final plan (approved 2026-12-01) https://claude.ai/artifact/SRmHscWjv5hDxyfDUNzxqR. **Decisions:** D-057, D-059; assumptions D-060.
- **Replaces:** M2c S2 (`docs/specs/m2c-story-tools.md` S2, never built). Its `offer_oath`, `swear`/`refuse`, `test_burden`, Breach and atonement design is reused below where it still fits; where they differ, this spec wins.

**Terms.** *Sworn, Favoured, Chosen*: an Oath's three levels. *Main Oath*: the first Oath sworn; only it rises past Sworn. *Notice*: the engine's record that a god will offer its Oath. *Gift*: an Oath's reward at a level. *Privilege*: a gift that is a standing in the god's faction, shown on the sheet and in the narrator's prompt, with no number. *Scribe step*: the third step of a turn, where the narrator records consequences through tools (D-031).

## Problem

In the owner's words: Oaths "feel a little out of place", every Oath gives the same kind of thing (+1 rank and a perk), Burdens "feel like rules" rather than story, and Oaths come too early or too easily: the first one is handed out in the opening. Swearing "should feel like binding your fate to a god and or faction and gaining related power"; it "should take the notice of gods"; Oaths should be "like the primal hunter blessings from gods. Like there are levels to them and they are relatively rare", and "each oath [should] also have some variety in what they receive as well so it's not all the same".

Today `resolve_offer` (`src/pantheon/engine/tools.py:994`) swears the first Oath at the opening and that Oath sets Level 1; perks are prose only (`world/data/oaths.yaml`, `Oath.perk: str`).

## Goals

- A new character starts with a Ledger at Level 1 and no Oath, and is not Unwritten; no god appears at the opening.
- A god offers its Oath only after the character earns notice: Standing with the god at 20 or more and a witnessed deed for that god in the same turn. Only the player swears or refuses.
- One main Oath rises Sworn → Favoured → Chosen; each level gives a different kind of reward, per the ladders in Design. A second god's Oath stops at Sworn.
- Every gift the engine can run has a rule and a test; gifts with no number are privileges or story permissions shown on the sheet and in the prompt.
- Burdens become story: the god schedules a test scene, and an option that breaks a Burden shows its price before the player picks it.
- Old saves keep their opening Oath as a Sworn main Oath; nothing played is lost.

## Non-goals

- No fourth level (Tier 5 and up), no second or third Oath per god, no Oath conflicts (D-052 (6)).
- No rival content beyond a hook, and no Unwritten rules: both wait for M3.5 (owner, round 2). An Unwritten character is one created explicitly as Unwritten; its rules wait for M3.5.
- No beast companion mechanics: Hurrow's Chosen companion is recorded and shown, and fights with it wait for allies (D-015).
- No skill-line content and no evolved class content here: the slices add the data fields and engine hooks; the skills come with the magic slices' canon batches and the evolutions with M3.5.
- No affinity ranks or stat bonuses from Oaths sworn under this spec. Old saves keep the rank their opening Oath already gave.
- No engine-checked Burdens (the narrator judges, as `docs/architecture.md` section 6 says).

## Journeys and checks

Each check is a new test named with D-059, in `tests/engine/test_oaths.py` unless another file is named. Every check fails at commit `0ec577b`: the opening still offers two Oaths (`engine/commands.py:89`), and there is no `notice`, Oath level, gift rule, `breaks` field or scheduled Burden test (searched `grep -rniE "notice|oath_level|favoured|chosen|breaks" src/pantheon/engine/`: no hits for these as Oath terms).

### J1 A new character starts without an Oath (S1)

- **Given** a new timeline
- **When** the character is created (`pantheon new`, then character creation)
- **Then** no `opening_gods_drawn` or `oath_offered` event is recorded; `awakened` `{level: 1}` is recorded at creation; `state.level == 1`, `state.oaths == []`; `choose class` is due at once; the narrator's opening instruction no longer mentions the Dual Offer; `resolve_offer` is rejected ("there is no Dual Offer"); `flags.unwritten_path` is unset. **Check:** `test_d059_new_character_starts_level_one_without_an_oath`
- **Given** a save whose events include `opening_gods_drawn` and an `oath_sworn` from the Dual Offer
- **When** it is loaded
- **Then** it folds as before, and the opening Oath reads as the main Oath at Sworn. **Check:** `test_d059_old_opening_oath_is_a_sworn_main_oath` (`tests/engine/test_replay.py`)

### J2 Earning notice, the offer, and swearing (S2)

- **Given** a Level 3 character with no Oath, Standing with Kaul 18
- **When** the scribe calls `adjust_standing` `{entity: kaul, kind: notable, direction: "+", witness: "npc:Captain Orrin"}` (+5, so 23)
- **Then** the engine itself records `god_noticed` `{god: kaul, day}` and `oath_offered` `{god: kaul, oath: held_line, day}` right after `standing_changed`; the Ledger reads "Kaul has noticed you. Kaul offers the Held Line"; `session swear held_line weapon` records `oath_sworn` `{oath: held_line, god: kaul, oath_level: "sworn", main: true, choice: "weapon"}` with no `level` and no affinity change; then `gift_gained` for each Sworn gift. No notice when: the gain is `slight`; `witness` is `none`; Standing stays below 20; the god is already sworn or already noticed with an offer open; another offer is open (the notice waits for the next qualifying gain). A witnessed `notable` or `grave` gain with one of the god's factions (`gods.yaml` `factions`) also raises the god's Standing by 2 (A9) and counts the same once Standing with the god is 20 or more. `swear held_line` without `weapon` or `shield` is rejected; swearing in a fight is rejected. **Check:** `test_d059_notice_offer_and_swear`
- **Given** a character sworn to Kaul (main)
- **When** the same steps happen for Ysmere
- **Then** the Ysmere Oath is sworn with `main: false`; it never rises past Sworn; a third god is never noticed (no `god_noticed` while two Oaths are sworn). **Check:** `test_d059_second_god_stops_at_sworn`

### J3 Rising to Favoured and Chosen (S4)

- **Given** a main Oath to Ilvane at Sworn, Standing 60
- **When** the scribe calls `send_petition` `{god: ilvane, oath_request: "favour"}` in a turn that also has a witnessed `notable` or `grave` gain with Ilvane, and a later turn calls `resolve_petition` with `granted: true`
- **Then** `oath_level_raised` `{oath: kept_light, oath_level: "favoured"}` and the Favoured gifts' `gift_gained` events are recorded. Rejected: a favour petition below Standing 60, for a second Oath, while breached, fewer than 14 days after swearing, or with no witnessed gain with the god that turn. **Check:** `test_d059_favour_petition_raises_to_favoured`, `test_d059_favour_and_trial_rejections`
- **Given** Favoured, Standing 80, Tier 2
- **When** the scribe calls `send_petition` `{god: ilvane, oath_request: "trial"}`; in a later turn the player passes a check at `challenge_tier` = tier + 1 linked to that hook (`request_check.trial_hook`), and the same turn calls `resolve_petition` `granted: true`
- **Then** `oath_level_raised` `{oath: kept_light, oath_level: "chosen"}` and the Chosen gifts follow. `granted: true` with no passed linked check that turn is rejected. A failed trial is closed with `granted: false`, with no Standing loss, and the next trial can be sent 30 days later (`GameState.trial_after`). **Check:** `test_d059_trial_raises_to_chosen`

### J4 Gifts the engine runs (S3 for Sworn, S4 for later levels)

One test per gift with a number, in a fight or a check as the gift says; the table in Design lists each rule. Examples: Turning Tide Sworn heals 5 % max HP (rounded up) at each exchange's end while above 0 HP; Fair Wager Sworn lets `session reroll` re-roll a Failure out of fights once per `state.day`, recording `check_rerolled`; Kept Light Sworn adds +10 to checks with `search: true`; Long Hunt Favoured doubles the hits of the first clean attack on a foe in a fight started with `tracked: true`. **Check:** the gift tests named in Build rules (S3 and S4).

### J5 Burdens: a scheduled test and a temptation with a price (S5)

- **Given** a character sworn to Kaul on day 10
- **When** `pass_time` reaches day 40
- **Then** a hook "Kaul tests your Held Line" is registered from `oaths.yaml` `tests` (drawn with `rng.roll("world", 3)`), with `burden_test: held_line`; the prompt shows it as due; the next is due 90 days after this one was registered.
- **Given** a turn whose suggested actions include one with `breaks: held_line`
- **When** the menu is shown, and the player picks that action
- **Then** the option reads "Breaks the Held Line: gifts suspended, Standing with Kaul −20"; picking it records `oath_breached` `{oath, god, by: "choice"}` and `standing_changed` −20 at commit, without a `test_burden` call; the atonement hook follows (Build rules). Rejected: `breaks` naming an Oath not sworn or already breached. **Check:** `test_d059_burden_test_scheduled_and_price_shown` (`tests/engine/test_oaths.py`), `test_d059_breaking_option_breaches_on_go` (`tests/test_session.py`)

### J6 A Breach suspends gifts, not the Burden (S2 for the Breach; the check lands in S3, which builds `regen`)

- **Given** a Sworn Oath to Ysmere
- **When** `test_burden` `kept: false` is recorded
- **Then** every Turning Tide gift is suspended (no heal at exchange end), the sheet shows "suspended", the Burden still binds (a second `test_burden` is accepted), and an atonement petition is registered; granting it records `oath_restored` and the gifts work again. **Check:** `test_d059_breach_suspends_gifts`

## Decisions

- Start without an Oath; Level 1 at creation; no Dual Offer (D-059 (1)).
- Notice: Standing ≥ 20 plus a witnessed Standing gain for the god in the same turn (D-059 (2), mark A1).
- Three levels; one main Oath; a second god at Sworn only (D-059 (3), (5)).
- Each Oath's ladder as in Design (D-059 (4)).
- Burden tests scheduled from data; breaking options show their price and breach on pick (D-059 (6)).
- A Breach as today: gifts suspended, Standing −20, atonement a story task (D-059 (6)).

## Alternatives rejected

- **Keep the opening and give a god's Mark instead of an Oath**: the owner chose no god at the opening (round 2).
- **Notice by Standing alone**: the owner chose Standing plus a deed; Standing alone would let a long string of small favours unlock an Oath with no moment. It would fail when Standing drifts up from petitions alone.
- **Notice as the narrator's free call**: breaks ENG-02; the narrator could hand out Oaths in the first scene, which the owner called "too early or too easily".
- **A new `record_deed` tool for the deed**: a witnessed `adjust_standing` already is a deed the engine records (D-013 (2)); a second tool would duplicate it.
- **Breach on pick needing the narrator's `test_burden`**: picking the option is the player's explicit choice, shown with its price; asking the narrator to confirm adds a step the narrator can forget.
- **Affinity ranks or stat bonuses at levels**: removed in round 2.
- **Several Oaths that all grow**: the owner chose one main Oath that grows.

## Risks

- The opening rewrite touches play the owner has already tested → old saves fold unchanged (J1); the opening prompt and `pantheon play` menu are rewritten in S1 with a scripted run in `docs/playtests/`.
- Story gifts (truth, the dead, privileges) are prose the narrator could overstate → each is a sheet line and one prompt line with a fixed wording in `oaths.yaml`; NAR-04 still bans numbers the engine didn't return.
- Notice too slow or too fast for "most players earn one in Tier 1" → A1 and the witnessed rule are data; `scripts/pacing_sim.py` gains an "first Oath by" estimate in S2.

## Design

**Data** (`world/data/oaths.yaml`, `canon:` commits; the owner's approval of this spec covers the starter text below).

- `Oath` gains: `gifts: {sworn: [Gift], favoured: [Gift], chosen: [Gift]}`, `tests: [str]` (3 short test situations), `line: str | None` (the god's skill-line id, filled by the magic canon batches). `perk` stays for old saves and is no longer shown.
- `Gift`: `id`, `name`, `kind` (`regen`, `reroll`, `check_bonus`, `intent_sight`, `harvest`, `first_strike`, `item`, `mend_boost`, `story`, `privilege`, `skill_line`, `class_option`, `companion`), `params: dict[str, int | str | bool]`, `text` (the one line shown on the sheet and in the prompt).
- `rewards.yaml` gains `oath: {notice_standing: 20, favoured_standing: 60, chosen_standing: 80, chosen_min_tier: 2, breach_standing: 20, atonement_days: 90, offer_days: 30, trial_retry_days: 30, request_days: 30, favour_min_days: 14, test_first_days: 30, test_every_days: 90, test_days: 30, refusal_days: 30}` (A1 to A4, A8, A9; 20 from `world/power_tiers.md:141`, 90 and 30 from M2c S2's A3 and A9).

**The ladders** (gift ids in brackets; S3 builds Sworn, S4 Favoured and Chosen):

| Oath | Sworn | Favoured | Chosen |
|---|---|---|---|
| Held Line (Kaul) | `forged_boon` item: a weapon or shield, chosen at swearing (`attack_bonus` 5 or `block_percent` 10) | `skill_line`; the boon's bonus +5 (attack 10, block 15) | the boon's bonus +5 more (attack 15, block 20); `privilege` "The Ironmarch treats you as an officer"; `class_option` |
| Turning Tide (Ysmere) | `regen` 5 % max HP at each exchange's end | `skill_line`; `privilege` "Passage on any League ship" | `mend_boost` ×2 (needs magic S1; until then shown, not run); `class_option` |
| Open Hand (Veshra) | `story` "You know when a speaker knowingly lies" | `skill_line`; `privilege` "Your sworn testimony counts as witnessed before an Assize" | `story` "You know how much of a statement is false"; `class_option` |
| Last Rest (Maru-Ghen) | `story` "You can speak with the recently dead" | `skill_line`; `harvest` 5 % max HP when a foe you hit drops to 0 hits | `story` "You can speak briefly with the dead at their graves"; `harvest` also restores 5 % max mana and max stamina; `class_option` |
| Kept Light (Ilvane) | `check_bonus` +10 on checks with `search: true`; `story` "You see in darkness" | `skill_line`; `intent_sight` once a fight, a foe's next 2 intents | `story` "You see through illusion"; `intent_sight` 3; `class_option` |
| Fair Wager (Drovash) | `reroll` once per day, out of fights | `skill_line`; `privilege` "Traders offer you better prices and rare goods" | `reroll` twice per day; `class_option` |
| Long Hunt (Hurrow) | `check_bonus` +10 on checks with `wilds: true`; `story` "You can track any quarry" | `skill_line`; `first_strike` ×2 hits on the first clean attack on a foe in a fight started with `tracked: true` | `companion` (recorded and shown; no fight rules yet); `class_option` |

A gift is a Ledger line; it can be suspended while its Burden binds, and no gift makes its user immune to, or overrides, another system's effects on Ledger lines.

**Engine.**

- `engine/oaths.py` (new): `can_notice`, `offer`, `swear`, `refuse`, `raise_level`, `gifts_of(state, data) -> list[Gift]` (active gifts: sworn Oaths, level reached, not breached), `schedule_tests`, `apply_breaking_choice`.
- Events: `awakened {level}`, `god_noticed {god, day}`, `oath_offered {god, oath, day}` (existing name, new `day`), `oath_sworn {oath, god, oath_level, main, choice}` (`choice`: `weapon`/`shield` for Held Line, else absent; old payloads carry `level` (int) and `affinity` and still fold as today; the fold reads `level` and `affinity` only when present), `oath_refused {oath, god, reason}`, `oath_level_raised {oath, oath_level}`, `gift_gained {oath, gift}`, `burden_tested {oath, situation, kept}`, `oath_breached {oath, god, by}` (`by`: `test` or `choice`), `oath_restored {oath, god}`, `check_rerolled {check_id, outcome, roll}`, `hook_closed {hook_id, reason}`, `intents_foreseen {foe, intents}`.
- `GameState` gains `oath_levels: dict[str, str]`, `main_oath: str | None`, `breached: list[str]`, `noticed: list[str]`, `offered_on: dict[str, int]`, `sworn_day: dict[str, int]`, `trial_after: int | None`, `tracked_on: int | None`, `awakened: bool`, `rerolls_on: dict[int, int]` (day → count), `boon_choice: str | None`, `test_due_day: dict[str, int]`. Old saves: an `oath_sworn` without `oath_level` folds as `sworn` and, if it is the first, as the main Oath.
- New characters: `character_created` is followed by `awakened {level: 1}`. The Ledger exists from creation; an Oath adds lines to it and never creates, replaces or gates it or the levels. `opening_gods` stays in the state model for old saves; `draw_opening_gods`, `_dual_offer_choices` and the Dual Offer branch in `narrator/assemble.py` are no longer reached for new timelines. `offer_resolved` returns true when `awakened` was recorded or the old flag is set, so the "nothing rolls before the Dual Offer" guards (`tools.py:951`, `:965`) open at once.
- Rival: on the first `oath_sworn`, a hook "A rival who survived the fall has caught another god's eye" is registered, its god drawn on the `rival` stream from the gods other than the sworn one.
- No `offer_oath` tool: the engine offers on notice (Build rules). `test_burden {oath_id, situation, kept}` as M2c S2 J5. `send_petition` gains `oath_request: favour | trial` and `atones`. `request_check` gains `search: bool`, `wilds: bool`, `trial_hook: int | None`. `start_fight` gains `tracked: bool`. `suggest_actions`' `SuggestedAction` gains `breaks: str | None`.
- Player commands (`ui/cli/session.py` `choose`, and the `pantheon play` menu): `swear <oath> [weapon|shield]`, `refuse <oath>`, `reroll`, `foresee <foe>` (in a fight, Kept Light Favoured+).
- Gifts in play: `regen` and `harvest` in `engine/combat.py` `_end_exchange` (after burning, before the victory test, as D-058's order allows); `check_bonus` in `traits.bonuses` beside the magic bonuses; `first_strike` in the hit order right after the ambush multiplier; `item`: `forged_boon` is an `items.yaml` entry per choice whose bonus the engine reads from the Oath level, granted equipped; `reroll`: `session reroll` is accepted after a Failure in the check step and before the prose, out of fights, and replaces that check's outcome; `intent_sight` pre-draws the foe's next intents on the `combat` stream into `Foe.intent_queue`, which `_next_intents` uses first.
- Breaking options: the session and `pantheon play` menus print the price line for an action with `breaks`; when the player picks it, the turn's commit emits `oath_breached` `{by: "choice"}`, `standing_changed` and the atonement petition.
- Tests of Burdens: `pass_time` registers a hook with `burden_test` when `state.day >= test_due_day[oath]`, drawing one of the Oath's `tests`; the next due day is set from `test_every_days`.
- Sheet, `session screen`, the Table page and the chronicle show each Oath with its level, its active gifts' `text` and "suspended" when breached. S2 and S4 start with a `ui-mockups` mock-up the owner approves.
- Prompt (`prompts/narrator.md`, `SCRIBE_PROMPT`): the new opening (survive the fall; no god); notice and the engine's offer; gifts as lines the narrator honours; `breaks` on actions; Burden test hooks.

**Assumptions** (D-060):

- A1 Notice at Standing 20 (canon's Favored band) plus a witnessed gain for that god in the same turn; Favoured at 60 (Beloved); Chosen at 80 and Tier 2 or more.
- A2 The Chosen Trial is one check at `challenge_tier` = tier + 1, Hard, on the stat the narrator names; a failure closes the petition ungranted and it can be sent again after 30 days.
- A3 Gift numbers in the ladder table (5 %, +10, ×2, 1 and 2 rerolls, 2 and 3 intents, boon 5/10/15 attack or 10/15/20 block): first guesses, tuned in play.
- A4 Burden tests: first after 30 days sworn, then every 90; one open test per Oath.
- A5 Old saves: the opening Oath is the main Oath at Sworn; its affinity rank stays; its Sworn gifts apply as soon as the save loads (gifts are derived from state); an old Held Line save picks its boon with `choose boon weapon|shield`.
- A6 Swearing is rejected in a fight; an offer lapses after 30 days unanswered (M2c S2 A9).
- A7 Notice is recorded once per god; a refused or lapsed Oath can be offered again after the next witnessed gain, at most once per 30 days.
- A8 Favoured needs a witnessed `notable` or `grave` gain with the god in the turn the favour petition is sent, and at least 14 days since swearing.
- A9 A witnessed `notable` or `grave` gain with a god's faction also raises that god's Standing by `slight` (2), so faction work is a road to the god.
- A10 The Sworn-gift bonus on `search` or `wilds` checks applies to one check per turn; a `tracked` fight can be started once per day.

**Starter canon** (`oaths.yaml` `tests`, three per Oath, approved with this spec):

- Held Line: ordered to hold a gate while a friend is in danger elsewhere; a superior abandons a post and orders you along; a charge asks to be left behind.
- Turning Tide: a sick friend needs nursing past your thirty days; a good post asks you to stay a season; a flood cuts the road out.
- Open Hand: a lie would save an innocent; an old promise binds you to an enemy; a patron asks you to swear to something half true.
- Last Rest: a dead friend's body is needed as proof far away; a necromancer offers help against a worse threat; a dying stranger in a place you must leave.
- Kept Light: a vision of danger would panic a town; a patron asks you to keep a foreseen death quiet; telling a warning would reveal your source.
- Fair Wager: a wager made drunk comes due; a mark who doesn't know the game asks to play; a deal turns out worse than you thought.
- Long Hunt: a lord's hunt for sport needs a guide; a village wants a wild wood fenced; a trophy beast is easy to kill.

## Slices

### S1 The new opening

- **Morgan tries:** start a new character: the Stair falls, no god appears, the Ledger opens at Level 1 and the class choice comes first.
- **Checks that fail now:** J1.
- **Files:** `engine/commands.py` (no `oath_offered`; emit `awakened`); `engine/state.py` (`awakened`, `offer_resolved`); `engine/tools.py` (`resolve_offer` rejected for new timelines); `ui/cli/app.py` (`pantheon new` stops drawing gods; opening instruction and menu); `ui/cli/session.py`; `narrator/assemble.py`; `prompts/narrator.md`; `canon:` edits: `world/00_overview.md` Ledger line becomes "Every character who awakens has a **Ledger**: a private, inward record visible to the mind on request. Oaths, once sworn, are lines in it." (the Unwritten sentence unchanged); `world/protagonist_seed.md`: the Level 0 line and the Dual Offer paragraph become "Level 1 at the Awakening; the Ledger opens then; the player picks a base class and profession. No god appears at the opening. Oaths are earned later.", and the sentence on refusing both is deleted with nothing in its place; tests; a scripted opening in `docs/playtests/`.
- **Waits on:** M2d merged (D-057).

### S2 Notice, offers, swearing, Burdens and Breaches

- **Morgan tries:** court Kaul through the Ironmarch until Kaul notices and offers; swear; break the Burden in a test and atone.
- **Checks that fail now:** J2, J6.
- **Files:** `world/schemas.py` (`Oath` fields, `Gift`); `world/data/oaths.yaml` (`gifts`, `tests`, `canon:`); `world/data/rewards.yaml` (`oath`); `engine/oaths.py`; `engine/tools.py` (notice inside `_adjust_standing`, `test_burden`, `send_petition atones`); `world/data/gods.yaml` `factions` (`canon:`); `engine/state.py`; session and play commands `swear`, `refuse`; sheet (mock-up first); `world/power_tiers.md` (`canon:`): the Oaths section describes notice, the three levels and gifts only, and "The Unwritten" changes only to read "a character created as Unwritten"; `scripts/pacing_sim.py`; tests.
- **Waits on:** S1.

### S3 Sworn gifts in play

- **Morgan tries:** a fight sworn to Ysmere heals each exchange; a Drovash reroll after a failed check; Kaul's forged boon on the sheet.
- **Checks that fail now:** J4 (Sworn gifts).
- **Files:** `engine/oaths.py` `gifts_of`; `engine/combat.py` (`regen`); `engine/traits.py` (`check_bonus`); `engine/tools.py` (`request_check` `search`, `wilds`; reroll); `world/data/items.yaml` (forged boon entries, `canon:`); `ui/cli/session.py` `reroll`; tests.
- **Waits on:** S2.

### S4 Favoured and Chosen

- **Morgan tries:** a scripted character rises to Favoured through a god's favour petition and to Chosen through a Trial.
- **Checks that fail now:** J3, J4 (later-level gifts).
- **Files:** `engine/oaths.py` `raise_level`; `engine/tools.py` (`send_petition favour`, `trial`; `request_check trial_hook`; `start_fight tracked`); `engine/combat.py` (`harvest`, `first_strike`, `intent_queue`); `ui/cli/session.py` `foresee`; sheet; tests. `skill_line` and `class_option` gifts record and show only; `mend_boost` runs once magic S1 has merged.
- **Waits on:** S3.

### S5 Burden tests and temptation

- **Morgan tries:** wait a month sworn and see Kaul's test arrive; see a breaking option with its price, and pick it.
- **Checks that fail now:** J5.
- **Files:** `engine/oaths.py` `schedule_tests`, `apply_breaking_choice`; `engine/calendar.py` `pass_time` (the hook); `engine/tools.py` (`SuggestedAction.breaks`); `ui/cli/session.py` and `ui/cli/app.py` menus and commit; prompt lines; tests.
- **Waits on:** S2.

## Verification

- Every push: `node .claude/master/sync.mjs --check && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`.
- End to end: after S2, a scripted session-play run from a new character to a sworn Oath, saved to `docs/playtests/`; then the owner's playtest.

## Open questions

- Order against the magic slices: proposed M2c S3 → M2d → Oath S1 to S5 → magic S1 to S7, because magic S2's Talent offer and the opening both change the first minutes of play and are simpler to build on the new opening. The skill lines and `mend_boost` then fill in during the magic slices.

## Build rules (settled after the checks)

These settle the choices the checks listed. Where they differ from text above, these win. Nothing here depends on M2c S2's text: what this spec takes from it is written out below.

**Opening (S1).**

- `apply_command` for character creation emits `character_created`, then `awakened {level: 1}`, then the existing creation hooks. Fold: `state.level = max(state.level, payload["level"])`.
- `pantheon new` no longer draws gods: no `opening_gods_drawn`, `opening_gods` stays empty. `Config.opening_gods` and the `[gameplay] opening_gods` key are removed; a config file that still has the key is ignored.
- `offer_resolved` is true when `awakened` was recorded or the old flag is set. `resolve_offer` first rejects with "there is no Dual Offer" when `opening_gods` is empty, so the test asserts that exact text.
- Old saves keep every Dual Offer path: a save with `opening_gods` and no resolution still resolves through `resolve_offer` as today (`test_d059_old_save_mid_offer_still_resolves`, `tests/engine/test_replay.py`), and an old Unwritten save keeps its flag.
- The opening instruction (`ui/cli/app.py:53`) and `narrator/assemble.py:81` lose the Dual Offer text; the test asserts that "Dual Offer" is absent from the assembled opening prompt for a new timeline.
- No rival hook is registered in S1; S2 registers it on the first `oath_sworn` (the gap between S1 and S2 is intended).

**Notice and offers (S2).**

- Notice runs inside `_adjust_standing` after `standing_changed`: when the entity is a god (or one of a god's factions, `gods.yaml` `factions`: veshra [hale], kaul [ironmarch], ysmere [harbors], maru_ghen [convent], ilvane [lantern], drovash [harbors, underlanes], hurrow [wilds]; a faction gain counts for each god listing it), `kind` is `notable` or `grave`, `direction` is `+`, `witness` is not `none`, the god's Standing is 20 or more after the change, the character has fewer than two Oaths, no offer is open, the god is not sworn, and the god's `refused_on` day is unset or 30 or more days ago. Then the engine emits `god_noticed {god, day}` (first time only) and `oath_offered {god, oath, day}`, where `oath` is the god's `first_oath`.
- State: `offers: list[str]` (exists), `offered_on: dict[str, int]` (oath → day, from `oath_offered.day`), `noticed: list[str]`, `refused_on: dict[str, int]` (god → day). `swear` removes the offer; `refuse` emits `oath_refused {oath, god, reason: "refused"}` and sets `refused_on`. `calendar.pass_time` lapses an offer 30 days old with `oath_refused {reason: "left unanswered"}` beside `_lapse_petitions`.
- The Ledger line for `god_noticed` and `oath_offered` together: "<God> has noticed you. <God> offers the <Oath>" (`ui/cli/app.py` `ledger_lines`).
- On the first `oath_sworn` the engine registers the rival hook (description "A rival who survived the fall has caught <God>'s eye", due "when the player next deals with Rifters or that god's people"), the god drawn by `rng.roll("rival", n)` over the other gods in id order.

**Burdens and Breaches (S2).**

- `test_burden {oath_id, situation (10 to 300 chars), kept}`: a scribe-step tool. Rejected: Oath not sworn; the same Oath tested twice this turn; `kept: false` while breached. `kept: true` emits `burden_tested`. `kept: false` emits `burden_tested`, `oath_breached {oath, god, by: "test"}`, `standing_changed` (−`breach_standing`) and an atonement petition hook. A test hook for that Oath (S5) is resolved by either outcome.
- `Hook` gains `atones: str | None`, `burden_test: str | None`, `oath_request: Literal["favour", "trial"] | None`. The atonement petition: `petition_god` the god, `atones` the Oath, deadline `day + atonement_days`, exempt from the one-open-petition rule. Granting it (`resolve_petition granted: true`) emits `oath_restored {oath, god}`; letting it lapse leaves the Breach, and `send_petition atones` can send it again.
- `GameState.breached: list[str]`; `gifts_of` skips breached Oaths; the Overcome Condition `oath` counts only unbreached Oaths (`tools.py:288`).

**Gifts (S3, S4).**

- `forged_boon`: `items.yaml` gains `kauls_blade` (weapon, `attack_bonus: 5`) and `kauls_shield` (armour, `block_percent: 10`), `value_cp: 0`, `oath_item: true`. Swearing Held Line emits `item_changed {item, quantity: 1}` and `item_equipped {slot, item}`. The engine adds +5 per level above Sworn when it reads the item's bonus (`item_of` callers in `traits.bonuses` and `combat._blow_percent`). An `oath_item` cannot be sold or dropped.
- `regen` and `harvest` are computed in `_end_exchange` and carried in `exchange_ended` as `oath_regen: {hp, mana, stamina}` (amounts, `ceil(max × percent / 100)`, HP capped at wounds); the fold applies them. `harvest` counts foes that reached 0 hits in this exchange from the player's attack. When magic S3 has merged, they run after burning; the victory test does not read them.
- `check_bonus`: `traits.bonuses` adds the Oath's name and amount when `RequestCheck.search` or `.wilds` is true and the gift is active.
- `reroll`: `session reroll` and the `pantheon play` menu offer it only while the turn is at its check step (after `check_resolved`, before prose is submitted), the check was a Failure, there is no fight, and `rerolls_on[state.day]` is below the gift's count. It rolls again on the `checks` stream and emits `check_rerolled {check_id, outcome, roll}`; the outcome replaces the first for the rest of the turn. One reroll per turn.
- `intent_sight`: `session foresee <foe>` once per fight (`Fight.foreseen: bool`): draws the foe's next N intents on the `combat` stream now and emits `intents_foreseen {foe, intents}`; the fold sets `Foe.intent_queue: list[str]`; `_end_exchange`, where it draws intents (`combat.py:124`), pops the queue first. Saves fold events, so old fights replay unchanged.
- `first_strike`: `StartFight.tracked: bool` sets `Fight.tracked`; the first clean attack on any foe in that fight doubles its hits right after the ambush multiplier (`Fight.struck: bool`).
- `story`, `privilege`, `skill_line`, `class_option`, `companion`: recorded by `gift_gained` and shown; one test checks that each text reaches the sheet and the prompt (`test_d059_story_gifts_show_on_sheet_and_prompt`).
- Gift tests: S3 `test_d059_forged_boon_weapon_and_shield`, `test_d059_turning_tide_regen`, `test_d059_fair_wager_reroll_once_a_day`, `test_d059_kept_light_search_bonus`, `test_d059_long_hunt_wilds_bonus`, `test_d059_breach_suspends_gifts` (J6); S4 `test_d059_forged_boon_grows`, `test_d059_quiet_harvest`, `test_d059_omens_foresee`, `test_d059_fair_wager_two_rerolls`, `test_d059_long_hunt_first_strike`.

**Levels (S4).** `send_petition` gains `oath_request: favour | trial`. Favour: accepted only for the main Oath at Sworn, unbreached, Standing ≥ 60. Trial: main Oath at Favoured, unbreached, Standing ≥ 80, tier ≥ 2. `request_check.trial_hook: int` names an open trial hook; the check must be Hard at `challenge_tier = tier + 1` on the class's primary stat. `resolve_petition granted: true` on a favour hook, or on a trial hook whose linked check this turn was a Triumph or Success, emits `oath_level_raised {oath, oath_level}` and the level's `gift_gained` events. A trial hook resolved ungranted costs no Standing; another trial can be sent 30 days later.

**Burden tests and breaking options (S5).**

- `pass_time` registers a test hook when `state.day >= test_due_day[oath]` and no test hook for that Oath is open: the situation is drawn with `rng.roll("world", 3)` from the Oath's `tests`; `test_due_day` is set to that day + 90. A test hook lapses after 30 days unanswered with no penalty.
- `SuggestedAction.breaks: str | None`: rejected for an Oath not sworn or breached, and more than one breaking action per menu. The menu line adds "Breaks the <Oath>: gifts suspended, Standing with <God> −20". Picking it always goes through the preview step (D-050's `session go` / back off), even with no check; on `go` the commit emits `oath_breached {by: "choice"}`, `standing_changed` and the atonement hook, in that order.

**Other.** `scripts/pacing_sim.py` prints "days to first Oath" for the default run; the target is within Tier 1 (A1). Old-save Oaths show the new ladder's gifts, never `perk`.

**Second-pass rules (2026-12-01).** These settle the second checks' findings and win over all text above.

- *Version.* S1 sets `RULES_VERSION` to `"2026.12.0"` (`engine/version.py`). The version is stored per timeline at creation (`storage/db.py:208`) and not checked on load; old timelines fold their events unchanged, so no `UPGRADES` step is needed.
- *Opening state.* The `awakened` fold sets `GameState.awakened: bool = True`; `offer_resolved` reads it.
- *Unwritten flag.* The new opening never sets `flags.unwritten_path`; only the old refuse-both branch (`tools.py:1008`, old saves) and M3.5's Unwritten creation set it. S1 changes its `when` in `world/data/flags.yaml` (`canon:`) to "set by the engine only for a character created as Unwritten, or by an old save's refused Dual Offer". `test_d059_new_character_starts_level_one_without_an_oath` asserts it is unset after creation and after 30 days with no Oath.
- *Oath hooks.* A hook with `atones`, `oath_request` or `burden_test` is an Oath hook. `_resolve_petition` and `_lapse_petitions` change Standing only for plain petitions; an Oath hook never gains +`granted` or loses −`ignored`, and its resolution does not call `count_call`. Oath hooks are exempt from the one-open-petition rule. Deadlines: favour and trial `day + 30` (`rewards.oath.request_days: 30`), atonement `day + 90`, Burden test `day + 30`. `ask` and `due_condition` stay required on `send_petition` (the narrator writes what the god asks).
- *Favour and trial.* A favour petition is rejected unless that turn already has a witnessed `notable` or `grave` `+` gain with the god and the Oath was sworn 14 or more days ago (A8). A trial is closed in a turn after it arrives (`tools.py:534`), in the same turn as its linked check: `granted: true` is rejected unless a check with `trial_hook` equal to that hook resolved as Triumph or Success this turn; `granted: false` closes it. An ungranted close or a lapse sets `GameState.trial_after = day + trial_retry_days`; a trial sent before that day is rejected. A lapsed favour petition costs nothing and can be sent again.
- *Engine Standing changes.* The breach (−20), a breaking choice and A9's faction-to-god gain are emitted by the engine and do not count against `MAX_STANDING_PER_TURN` (`tools.py:475`).
- *Notice ties.* When one faction gain qualifies two gods (`harbors`: ysmere, drovash), only one offer is made: the god with the higher Standing, then the first by id. The A9 gain is applied before the notice test.
- *Refusal.* `oath_refused` with either reason sets `refused_on[god]` in the fold.
- *Rival.* `rng.roll("rival", n)` returns 1 to n; the god is `others[roll - 1]`, `others` sorted by id.
- *Schema.* `God` gains `factions: tuple[str, ...] = ()` (`world/schemas.py`); `Item` gains `oath_item: bool = False`.
- *Gift params*, by kind: `regen {percent}`; `harvest {percent, restores_pools: bool}`; `check_bonus {amount, flag: "search" | "wilds"}`; `reroll {count}`; `intent_sight {intents}`; `first_strike {multiplier}`; `item {weapon_bonus, shield_bonus, step}`; `mend_boost {multiplier}`; `story`, `privilege`, `skill_line`, `class_option`, `companion`: no params, `text` only.
- *Gifts are derived.* `gifts_of` reads `oath_levels`, `breached` and `oaths.yaml`; it never reads `gift_gained`, which only records the Ledger line. Old saves therefore get their Sworn gifts on load.
- *Forged boon.* `kauls_shield` is an `armour`-slot item: choosing it moves worn armour back to the pack. An old Held Line save with no `boon_choice` lists "Kaul's forged boon: weapon or shield" in `choices_due`; `choose boon weapon|shield` emits `item_changed`, `item_equipped` and `boon_chosen {choice}`. Selling or dropping an `oath_item` is rejected with "<item> is bound to your Oath".
- *Caps on narrator flags (A10).* The `check_bonus` applies to the first check this turn with its flag; later flagged checks get no bonus. `start_fight tracked: true` is rejected if a tracked fight already started on `state.day` (`GameState.tracked_on: int | None`).
- *Reroll.* `reroll` is a pending-turn step recorded in the pending file and replayed in order. It is accepted only when the last call in the pending turn is the `request_check` that failed (no later tool has read `sim.checks`), with no fight, and `rerolls_on[state.day]` below `count`. It rolls on the `checks` stream against the same target and modifiers as the stored check, sets `sim.checks[check_id]` to the new outcome and emits `check_rerolled {check_id, outcome, roll}`. The new outcome binds; it cannot be worse than Failure. `checks_made` is unchanged; the fold adds 1 to `rerolls_on[state.day]`.
- *Clean attack.* A clean attack is a player attack whose outcome is Triumph or Success (not in `combat._LANDED`). `Fight.struck` is set by the first clean attack only; a miss leaves it unset.
- *Harvest.* `_end_exchange` gains `dropped: int` (foes brought to 0 hits by the player's attack this exchange). No harvest on `fled`, or when the player is at 0 HP.
- *Intent sight.* `foresee` replaces any queue; the queued intents are the foe's next N draws, starting with the next exchange. It prints "<Foe> will: <intent>, <intent>".
- *Burden test hooks.* `hook_registered` gains optional `atones`, `burden_test`, `oath_request`. A test hook's description is "<God> tests your <Oath>: <situation>". `test_burden` closes an open test hook for that Oath with `hook_closed {hook_id, reason: "tested"}`; `pass_time` closes one 30 days old with `hook_closed {reason: "left unanswered"}`, no penalty. The `oath_sworn` fold sets `test_due_day[oath] = state.day + test_first_days` (this runs for old saves too, as their events fold); the `hook_registered` fold with `burden_test` sets it to `state.day + test_every_days`. No test is registered while the Oath is breached; its due day waits.
- *Pacing check.* `scripts/pacing_sim.py` prints "days to first Oath" and "days to Tier 2"; the S2 test asserts the first is smaller.

**Final-pass rules (2026-12-01).** These settle the last check's findings and win over all text above.

- *Hooks the engine registers.* `_add_hook` moves to `engine/hooks.py` (new), imported by `tools`, `calendar` and `oaths`, so `calendar` needs no import from `tools`. The atonement, Burden test and rival hooks are registered with `sim.exempt_from_limits = True` around the call, as the Dual Offer does (`tools.py:1021`), and their description ends with " (day N)", so a second breach or a repeated test situation is a new hook. Favour and trial hooks come from the narrator's `send_petition` and count as today.
- *Petitions.* Favour and trial hooks set `petition_god` too. `_send_petition`'s one-open-petition rule counts plain petitions only; for Oath hooks, one open hook per kind (`atones`, `oath_request`) per Oath. A deadline passes when `state.day > deadline_day`, as `_lapse_petitions` does today; "30 days" means `deadline_day = day + 30`. The `petition_resolved` fold sets `trial_after = state.day + trial_retry_days` for an ungranted trial hook, by either close or lapse.
- *Deed and sworn day.* `Simulation.witnessed_gains: set[str]` holds the gods with a direct witnessed `notable` or `grave` `+` gain this turn (a faction gain does not count for favour). `GameState.sworn_day: dict[str, int]` is set by the `oath_sworn` fold to `state.day`; A8's 14 days read it.
- *Slices for the boon.* `kauls_blade`, `kauls_shield` (`world/data/items.yaml`) and `Item.oath_item` (`world/schemas.py`) are S2 files, so swearing Held Line in S2 grants the item at its Sworn bonus. S4 adds the +5 per level.
- *Reroll.* `_request_check` also stores its arguments in `Simulation.check_requests: dict[str, RequestCheck]`; the reroll rolls against those. The pending file gains `rerolled: list[str]` (check ids); replay runs a reroll right after the check it names, whether that check came from `pending.chosen_check` or `pending.calls`, and accepts it only if no later call has run. Readers of a check's outcome use `final_outcome(events, check_id)` (new, `engine/checks.py`), which returns the `check_rerolled` outcome when there is one: `narrator/fallback.py`, `ui/chronicle.py`, `narrator/notices.py`, `ui/cli/app.py` and `ui/cli/session.py` are S3 files.
- *Narrator flags (replaces A10's first-check rule).* A second `request_check` with `search` or `wilds` true in one turn is rejected ("one search or wilds check a turn"), so the bonus applies to every accepted flagged check and the odds preview stays exact (D-036). `traits.bonuses` gains `flags: frozenset[str] = frozenset()`, passed by `check_preview` and `_request_check`.
- *Intent queue and first strike.* `exchange_ended` gains `foreseen_used: list[str]` (foe ids whose intent came from the queue); its fold pops one from each. A player attack with outcome Triumph or Success in a tracked fight, before `struck`, is the first strike whatever its hits after the guard; `exchange_ended` gains `struck: bool`, and its fold sets `Fight.struck`. `foresee` takes the foe id shown on the fight screen.
- *Breaking actions.* `state.Action` gains `breaks: str | None`, and `_settled_action` keeps it in both branches (`tools.py:940`). A breaking action with a check breaches on `go` whatever the check's outcome: the choice was the breach.
- *Small rules.* `refuse` removes the offer from `offers`. `rewards.yaml` gains the whole `oath:` block (it has none yet) with `refusal_days: 30`; A9's gain reads `rewards.standing.slight`, so `faction_god_gain` is dropped. `test_burden kept: true` while breached is accepted, closes the test hook and restores nothing.
- *Architecture doc.* S1 updates `docs/architecture.md:102`: a timeline keeps the `rules_version` it was created under; old timelines replay their recorded events, and an upgrader is needed only when a change alters how an existing event folds. This change adds events and fields and alters no existing fold.

**Findings sorted (2026-12-01).** Paraphrase: accurate; missing terms added to Build rules. Critic (10): fixed 1, 2 (the engine offers on notice; no `offer_oath` tool), 4, 5, 6, 7 (one breaking option per menu, always previewed), 8 (no Standing loss on a failed trial; class primary stat), 9; contested 6's replay claim (saves are folded events, never re-rolled, `engine/state.py` `apply_event`); escalated 3 and 10: Favoured and Chosen show some text-only gifts until the skill-line and class content arrive. Zero-decision (14): all fixed above. Hidden-canon check: wording applied. Second pass: critic (8) fixed 1 and 3 to 8, and 2 by placing the reroll before any consequence; its claim that damage is already emitted is contested (damage is a later `apply_effect` keyed to `sim.checks`, `tools.py:377-380`); the reroll rule above keeps it so. Zero-decision (16): all fixed in Second-pass rules. Final zero-decision check (11): all fixed in Final-pass rules; the Dual Offer's limit exemption (`tools.py:1021`) is reused.

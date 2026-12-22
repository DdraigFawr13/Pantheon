# MF.S8 A place of your own: a home that grows and uses your coin

- **Status:** Approved 2026-12-22 with the owner's changes; both slices built (S8a on PR #166, then S8b)
- **Planned in:** D-161 (feature 10 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md`. Answers: rounds `spec-approval-home-1` and `mockup-approval-home-1`. **Decisions:** D-176.
- Items marked **(form)** are the owner's answers. Items marked **(assumed)** are first guesses.

## Problem

The owner picked "a home that grows and uses your coin". Coin has little to do today: `docs/research/2026-12-22-features-worth-adding.md` found no coin sink, and jobs and small rifts (D-166) raised simulated income from 4.4 to 13.1 sp a session. The same note names the risk: a home is "hollow" without people and time between adventures. People exist now (D-167). Time between adventures (S10) does not, so nothing here may need it.

## Goals

- The character can own one home, name it and add rooms to it with coin. The engine owns the home, every price and everything it gives.
- Each room helps with something the character already does (rest, craft, train, heal), so coming home is worth a turn.
- Someone the character has won over can live there and make one room better.
- Fights do not change: no room gives a bonus in a fight, so the role bars (D-113, the win rates each class must reach in simulated fights) stay as they are.

## Non-goals

- Income, rent, upkeep, taxes, servants or a shop. Upkeep by the week would hardly ever fall due: run `main` was still on day 0 after 22 turns.
- XP from the home. Storage for now (assumed, on the form's veto list): a chest would keep gear from the second Reckoning, which takes all carried gear that is not equipped (`world/power_tiers.md`, Death). That softens a cost canon sets on purpose, and needs its own commands and screen.
- A second home, land or a stronghold. Room upgrades: they wait until Tier 2 income is measured in play.
- Time between adventures (S10) and vows (S9); slice numbers are D-161's. The companion (S6) and grudges (S7) are not needed; "Seams" says where they may join.

## Terms

- **Home town:** the board town (`world/data/jobs.yaml` `towns`, seven of them) the home stands in. **At home:** `jobs.town_of(state, data)` is the home town, so an inn or a street inside the town counts. The narrator does not have to move the character to the door.
- **Room:** an entry in `world/data/home.yaml`. **Built:** paid for. **Shut:** harmed and giving nothing until repaired.
- **Rest at home:** a full rest (`span: rest`) that ends while at home. **Rested:** the bonus it leaves: 5 points added to a check's chance, like other `bonuses`.
- **Training point:** what a day of `train` gives (D-065). **Failed check:** a check whose outcome is `failure` after any reroll; a success at a cost has not failed.
- **Trust word:** `Npc.disposition`, Hostile to Trusted. **Betrayal not made right:** `Npc.betrayed`.
- **Housemate:** the one person living there. **Runs a room:** the room the housemate looks after, which then uses its `kept` number.

## Journeys and checks

New tests are in `tests/engine/test_home.py` unless named otherwise, and fail at the starting commit except guards.

### J1 Buy it (slice A)
- **Given** a character in a board town with the town's price in coin, outside a fight and a rift, not Downed, with no turn open, **when** the player says `session home buy`, **then** the coin is gone, the home stands in that town and the Ledger says so. Without the coin, outside a board town, or with a home already, it is refused with the reason and nothing changes. **Check:** `test_buy_a_home`, `test_buy_refusals`.
- **When** `session home name "<words>"` is given **then** the home has that name (trimmed, 1 to 40 characters, no line break; allowed anywhere); before that it is "Your home in <town>". **Check:** `test_name_the_home`.

### J2 It grows (slice A)
- **Given** a home, the character at home and the coin, **when** `session home build <room>` **then** the room is built at once at its price. Refused: an unknown or built room, too little coin, away from home, or the J1 states. **Check:** `test_build_a_room`, `test_build_refusals`.
- **Only the player spends on it.** No narrator tool buys, builds or sells. **Check (guard):** `test_only_the_player_spends`: every call in `home.py` that emits `home_bought`, `home_built`, `home_sold` or `home_repaired` is reached from the player commands and from nothing in `_TOOLS`.

### J3 It gives something back (slice A)
- **Rested:** the first rest at home on a game day gives +5 on the next `request_check` outside a fight, in the odds and in the roll, then it is spent. It does not add up, and it waits until used. Casts, crafting, gathering, fight moves and Trial checks neither get nor spend it. **Check:** `test_rested_counts_once_in_odds_and_roll`, `test_rested_leaves_other_rolls_alone`.
- **Workshop:** `craft` and `gather` at home get +5. **Check:** `test_workshop_bonus_only_at_home`.
- **Herb bed:** a rest at home gives 1 healing tonic, once a game day, and never fills the pack past 3 (`healing_tonic` only; a fine one is not counted). **Check:** `test_herb_bed_once_a_day_and_never_past_three`.
- **Practice yard:** `train` at home gives 1 more training point for every 3 full days in that one call. **Check:** `test_yard_adds_points`.
- **Sickroom:** `cure_injury` with either `healer` works at home, shrine or not, for 50 sp instead of 100; the 3 days stay. This amends D-069's rule on where healers cure. **Check:** `test_sickroom_cure_at_home`.
- **Guard:** a character with no home gets the same events as before at a fixed seed. **Check:** `test_no_home_changes_nothing`, against an event list recorded at the starting commit.

### J4 Let it go (slice A)
- **Given** a home **when** the player says `session home sell` **then** it prints what comes back (half of what the place and rooms cost, rounded down to the copper; repairs are not counted, and a shut room counts in full) and changes nothing; `session home sell yes` does it, from anywhere outside the J1 states. A new one can then be bought. **Check:** `test_sell_asks_then_pays_half`.

### J5 Someone lives there (slice B) (form)
- **Given** a guest room and a Friendly or Trusted person in the People list **when** the narrator calls `offer_housemate {npc, room}` **then** the player sees an offer naming the person and the built room they would run, and only `session home welcome yes` moves them in; `no`, or the commit of the next story turn, closes it (`housemate_declined`). `yes` checks the refusals below again, except the open offer. **Check:** `test_offer_housemate`, `test_only_the_player_welcomes`.
- **Refused:** no guest room or a shut one; the room is not built, or is the guest room; someone below Friendly or holding a betrayal not made right; the rival; more than one Tier above the character; a housemate or an open offer already. **Check:** `test_offer_housemate_refusals`.
- **Then** the room they run uses its `kept` number. **Check:** `test_a_kept_room_gives_more`, one case for each room.
- **When** at commit their trust word is Wary or Hostile, a betrayal is remembered, or the player says `session home part`, **then** they move out, stay in the People list, and the Ledger says why. Selling the home also moves them out. **Check:** `test_housemate_moves_out`.

### J6 Trouble at the door (slice B) (form)
- **Given** a `trouble` visit (D-167) registered while the character was at home (`Hook.at_home`, new, set by `_hook_person`) **when** the narrator closes that hook with `home_harmed: true` in a turn where a `request_check` or a `cast` outside a fight failed **then** the engine shuts one open room, picked by the `home` RNG stream, and the Ledger names it and the repair price. **Check:** `test_trouble_shuts_a_room`.
- **Refused:** without a failed check this turn, on any other hook, or while a room is already shut. The visit can still close without harm. **Check:** `test_harm_needs_a_failed_check`.
- **When** `session home repair` is given at home, outside the J1 states, **then** a quarter of that room's price is paid, rounded up, and it opens. A home with no open room cannot be harmed, and the home itself is never lost. **Check:** `test_repair_opens_the_room`.
- A shut guest room keeps its housemate, but no room uses its `kept` number until it is repaired.

### J7 Old saves (slice A)
- **Given** each save on the `saves` branch as of the build **when** loaded **then** it folds with no home and plays on. **Check:** `test_old_payloads_have_no_home`; the builder also loads copies of the saves by hand.

## Decisions

Recorded as D-176.

1. **(form)** Rooms help outside fights only.
2. **(form)** The player picks which room comes next. There is no fixed order.
3. **(form)** Rooms cost 70 to 90 sp, the dearest of the three offers. The place costs a sum someone would really pay on local wages (owner's note on the mock-up), so its price differs by town (assumed: double in Halewick, Kaulgard and Saltmere, the two capitals and the largest port). The figure for Cinder Ford is the open question.
4. **(form)** One person can live there, and runs one room. The owner's note: "Potentially more to open up." Read as: one now, with room for more later, so housemates are stored as a list with a limit in data (1).
5. **(form)** Trouble can shut a room until it is repaired. The home is never lost.
6. One home, in any of the seven board towns. Selling returns half.
7. A room is ready at once. Days pass too slowly in play for building time to mean anything.
8. Buying, building, repairing and selling are player commands with no turn, like gear.
9. The home gives no XP and no coin.
10. Games already running can buy one from now on.

## Alternatives rejected

- **Fixed stages (den, house, hall):** simpler to draw, but every character's home would be the same, and a stage that helps crafters is wasted on someone who never crafts.
- **Weekly upkeep or income:** both hang on days passing, and they barely do. It also adds bookkeeping to short sessions.
- **An edge in fights after resting there:** would make the home matter most, and force every balance bar (D-113) to be measured again. On the form as an option.
- **A home given by the story:** cannot be planned for, and does nothing with coin.
- **The narrator buys and builds:** `docs/LESSONS.md` "narrator" records a tool that made the player's choice; choices that belong to the player are player commands.
- **A housemate who brings news:** the narrator already gets jobs, small rifts and rumours each turn, so it would repeat them.

## Risks

- **Still hollow.** Without S10 there is little reason to linger. The rooms therefore pay on things done anyway, and S10 can add home activities later.
- **Trouble at the door will be rare.** It needs someone Wary or Hostile with a deed from an earlier day, and visits are a week apart. The form says so.
- **Never used away from the home town.** The character can sell and buy elsewhere at a loss of half. If play moves between regions often, that loss is too high; ask the owner after play.
- **The rooms may feel dear for what they give.** A herb bed at 70 sp grows a 2 sp tonic. The owner chose this price; ask after play.
- **Income in real play is lower than simulated.** Run `main` earned 2.33 sp in 22 turns, before jobs existed. The simulated 13.1 sp a session rests on an estimated play pattern. Prices are data, so they can be tuned.
- **Tonics from the herb bed make fights easier.** The cap of 3 carried and once a day holds it down. Not measured.
- **The narrator invents rooms or harm.** The `Home:` line lists what is there, and the prompt says nothing else about the home is the narrator's to change.

## Design

### Measured

`scripts/jobs_sim.py` (1,000 runs, seed 1, 10 turns a session, 2026-12-22; it prints this for the price in `home.yaml`). Starting coin 12 sp counts in full. Each cell is the median session, among runs that get there in Tier 1, in which the running total is reached, with the share of runs that get there. Tier 1 lasts about 19 sessions and earns a median 251 sp with jobs and small rifts, 85 sp without.

| Place, then rooms at 70, 70, 90, 90 | Share of coin earned that goes to it | Place | 1st room | 2nd | 3rd |
|---|---|---|---|---|---|
| 60 | half | 8.2 (100 %) | 16.7 (62 %) | 21.9 (1 %) | not in Tier 1 |
| 60 | all | 4.6 (100 %) | 9.7 (100 %) | 14.5 (92 %) | 18.2 (29 %) |
| 120 | half | 16.0 (78 %) | 20.6 (2 %) | not in Tier 1 | |
| 120 | all | 8.9 (100 %) | 14.0 (95 %) | 17.2 (52 %) | 20.6 (4 %) |
| 200 | half | 21.9 (1 %) | not in Tier 1 | | |
| 200 | all | 14.5 (92 %) | 17.8 (44 %) | 20.0 (5 %) | 21.2 (under 1 %) |
| 60, no jobs or rifts taken | all | 11.4 (96 %) | 17.6 (8 %) | not in Tier 1 | |

The owner chose 200 (2026-12-22). So a home is a Tier 2 project: a character who puts half their coin toward it almost never gets one in Tier 1. Job pay before other effects is about 2.9 times higher there (`loot.tier_scale`), which this simulation does not play out.

**Wages.** Canon names no wage. Nearest prices: a teacher of a Common skill 2 sp a day (`affinity_rules.yaml`), a Tier 0 job 1 to 4 sp (`jobs.yaml`), an inn bed 1 sp and a hot meal 50 cp (`world/economy.md`). An ordinary worker's 2 sp a day is an estimate from these (assumed), so 60, 120 and 200 sp are about 30, 60 and 100 days' pay.

### Data: `world/data/home.yaml` (`canon:` commit; first guesses)

```yaml
place_cp: 20000         # owner, 2026-12-22 (offered 6000, 12000 or 20000)
place_percent: {halewick: 200, kaulgard: 200, saltmere: 200}  # any other town 100 (assumed)
max_housemates: 1       # slice B adds it; more may open later
sell_percent: 50
repair_percent: 25      # slice B adds it
rested_bonus: 5
tonic_item: healing_tonic
tonic_hold: 3           # a rest gives min(value, this - carried), never below 0
rooms:                  # value: the room alone; kept: with the housemate running it (kept is added in slice B)
  - {id: workshop,  name: Workshop,      cost_cp: 7000, gives: work_bonus,    value: 5,    kept: 10}    # on craft and gather
  - {id: herb_bed,  name: Herb bed,      cost_cp: 7000, gives: tonics,        value: 1,    kept: 2}     # a rest at home, once a day
  - {id: yard,      name: Practice yard, cost_cp: 9000, gives: training_days, value: 3,    kept: 2}     # days for one more point
  - {id: sickroom,  name: Sickroom,      cost_cp: 9000, gives: cure_cost_cp,  value: 5000, kept: 2500}  # canon price is 10000
  - {id: guest_room, name: Guest room,   cost_cp: 7000, gives: housemate}                                # slice B
```

`gives` is a closed list in the schema, with one reader each in `engine/home.py` (GAME-04). The loader checks that `tonic_item` is an item and room ids are unique. Slice A ships the first four rooms; slice B adds the guest room. `world/economy.md` gains the price rows in the same commit.

### State and events (`engine/home.py`, `engine/state.py`)

- `GameState.home: Home | None` = `{town, name, rooms: list[str], spent_cp, rested_day: int | None, tonic_day: int | None}`; `GameState.rested: bool = False`. Slice B adds `shut: str | None`, `housemates: list[Housemate]` (`{npc, room}`) to `Home`, and `housemate_offer` to the state.
- Events: `home_bought {town, name, cost_cp}` (`name` is the town's), `home_named {name}`, `home_built {room, name, cost_cp}`, `home_sold {name, back_cp}`, `home_rested {day}` (sets `rested` and `rested_day`; only on the day's first rest), `home_tonic {day}` (sets `tonic_day`, only when a tonic was given), `rested_spent`. Slice B: `housemate_offered`, `housemate_joined`, `housemate_declined`, `housemate_left {reason}` (`choice`, `trust`, `betrayal`, `sold`, `lost`), `home_harmed {room}`, `home_repaired {cost_cp}`. Coin moves only through `currency_changed` and tonics through `item_changed`, as everywhere. `spent_cp` counts the place and rooms.
- `home.after_rest(sim)` runs from `tools._sleep`, which both ways to rest fully (`_advance_time` and `_apply_effect` with `source: rest`) go through. `calendar.py` cannot import `home.py`: `jobs` and `small_rifts` import the calendar. Only a rest counts, not days that pass.
- `home.rested_bonus(state, data, trial_hook)` gives `[("Rested at home", 5)]` or nothing. It gives nothing for a check with a `trial_hook`, or in a fight. Both `_request_check` and the last branch of `check_preview` pass its result as `extra`, so odds and roll agree (GAME-02). `_request_check` emits `rested_spent` after the roll. A reroll keeps the first roll's terms, as today.
- Workshop: another entry in `_work_check`'s `extra`. Yard: added to `progress` in `_train`, where `args.days` is added; XP and fees do not change. Sickroom: `_healer_cure` skips the place check at home and uses the room's price; the player's own skill cure is unchanged. The `CureInjury` description says a healer comes to a home with a sickroom.
- `RULES_VERSION` moves in each slice.

### Commands and tools

- `session home` prints the home and what each room gives and costs. `session home buy | name "<words>" | build <room> | sell [yes]`; slice B: `welcome yes|no | repair | part`. All but the bare form refuse while a turn is open (`no_pending`) and commit through `commit_commands`. `home` joins `SCREEN_STEPS`. The same choices are in `pantheon play`.
- Page messages follow the gear pattern: `Pantheon home: build workshop` runs `session home build workshop`. The others are `buy`, `repair` and `welcome yes|no`. Naming, selling and parting are rare and hard to take back by a wrong tap, so they have no button: the owner types them in the chat. The play skill lists them. In `pantheon play` the words after `session` are typed as they are.
- Slice B's tool `offer_housemate` is offered in the narrator's step after checks, and `resolve_hook` gains `home_harmed`. The prompt asks for the offer only when the player has asked the person to move in.
- The narrator reads one `Home:` line when there is a home: its name, town, rooms with what each gives now (the sickroom's price too) and whether the character is there. Slice B adds the shut room and the housemate. **Check:** `test_home_line`. Two prompt sentences: a night at home costs no inn bed; nothing about the home changes except through the engine.

### The page

As in the mock-up (`mockups/home.html`): a "Your home" card on the Character tab between Purse and Carried. It lists the rooms with what each gives, then the rooms that can be added with their price and a Build button. The screen data `home` is null outside a board town with no home; `{pitch, buy, off}` in a board town with no home; else `{name, sub, rooms: [{name, pill, gives, repair, off}], next: [{id, name, gives, price, off}]}`. All are ready-made strings; `off` is the reason the button is disabled, empty when it is not, and the page shows it under the button's room. Slice B's offer uses the existing offer card. Buttons are at least 44 px tall. `off` covers short coin and being away from home; an open turn disables every button, as elsewhere on the page.

### Seams

- S6: a companion may be the housemate; both read the same `Npc`. S6 decides nothing here.
- S7: a grudge that comes for the character at home may reuse `home_harmed`. That needs its own line in S7's or a later spec.
- S10: rooms are where its activities could happen.

## Slices

### MF.S8a The home and its rooms

- **The owner tries:** buying a place, building the workshop or herb bed, resting there and seeing the +5 on the next roll.
- **Checks that fail now:** J1 to J4, J7, and `tests/test_table_page.py::test_home_card`.
- **Files:** `world/data/home.yaml`, `world/economy.md`: prices; `src/pantheon/world/schemas.py`, `loader.py`: the schema; `src/pantheon/engine/home.py`: the rules; `engine/state.py`, `calendar.py`, `tools.py`, `version.py`; `narrator/assemble.py`: the line; `ui/cli/session.py`, `app.py`: commands, Ledger lines, screen data; `docs/play/pantheon-table.html`; `prompts/narrator.md`; the play skill; `docs/architecture.md`.
- **Also:** `scripts/jobs_sim.py` gains a line for when each room is reached, so the table above can be measured again.
- **Built** 2026-12-22 on PR #166. **Merge waits on:** the price of the place (one number in `home.yaml` and its row in `world/economy.md`).

### MF.S8b Someone living there, and trouble at the door

- **The owner tries:** asking a Friendly person to move in, and seeing the room they run give more.
- **Checks that fail now:** J5, J6, and `tests/test_table_page.py::test_housemate_on_home_card`.
- **Files:** as S8a without the simulation; also `engine/rng.py` (stream `home`), `engine/trust.py` (moving out when the word falls) and `narrator/loop.py` (the tool).
- **Built** 2026-12-22; what it assumed is in D-176.

## Verification

- Every push: the local checks in AGENTS.md. S8a also runs `balance_sim.py --grade` (results unchanged).
- End to end: a scripted `pantheon session` run on a new character that buys, builds, rests, rolls and sells. The owner's playtests are on hold, so no slice waits on one.

## Open questions

- None. The owner set the place's price in Cinder Ford on 2026-12-22: 200 sp.

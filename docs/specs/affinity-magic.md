# Affinity magic, phase A: the classless prototype (experimental)

- **Status:** Approved 2026-12-13
- **Planned in:** form inbox (https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT) rounds `questions-affinity-1` and `review-affinity-1`, 2026-12-13. **Decisions:** D-136.
- **Milestone id:** `MA` (experimental, outside `docs/roadmap.md`). Slices `MA.S1` to `MA.S6`.

## Terms

Game terms (Ledger, tier, Trial, Talent, Oath, the Unwritten, shard, rift, branch, backlash, people) are defined in `world/power_tiers.md` and `world/peoples.md`. Here: an affinity is **awake** at a value of 10 or more and **hidden** below it; a **rank** (0 to 5) is the band a value sits in (Design, Bands); **aptitude** is the growth multiplier from the rite's starting value; a **weave** is one cast of a skill with extra element signatures added; the **cast-weave list** is the character's list of weaves already cast. Round answer ids (`coexist`, `f1` and so on) are the item ids on the two form rounds, readable in the inbox's database.

## Problem

Morgan, in their own words: classes give too little "versatility and adaptability", and "locking in a class also makes each character or NPC feel less unique". The idea: no classes; everyone has affinity values revealed by a rite that differs by people; a high start means better aptitude; skills need an affinity value plus a shard or a teacher; spells are weaves that can be modified; evolutions add or upgrade affinities and branch. The failure to avoid (pre-mortem): "Not interesting enough uses of abilities and skills."

Today a character takes one of 25 classes at awakening; the class sets stat gains, skill offers, a trait and usually one affinity (`world/power_tiers.md`, Classes). 76 evolutions in `world/data/evolutions.yaml` hang on classes.

## Goals

- A new character can be made on the **affinity ruleset** at creation, beside the class ruleset, and played to Level 10 with no class (MA.S1 to MA.S5).
- A typed weave change resolves to element signatures from a fixed list; the same ids give the same result every time (ENG-01, ENG-02).
- Saves and characters on the class ruleset play exactly as before: every existing test passes unchanged (VER-01).
- A scripted run reaches Level 10 on the affinity ruleset in turns within 25 % of a class character's, measured by the playtest bot (MA.S6, when Morgan lifts the 2026-12-11 hold on playtests).

## Non-goals

- Phase B: Trial evolutions (upgrade, wake, fuse), weaving styles from the Talent, named signature weaves, higher-tier affinity forms, fusion spells, starter archetypes. A character on the affinity ruleset passes its Level 10 Trial and gets no evolution until phase B.
- Phase C (after Morgan plays the affinity ruleset to Tier 2 and says it plays well): retiring classes, the save upgrade, re-homing class skills, folding in the Unwritten.
- Full rite scenes per people. Phase A has one short Ledger line per people (S1).
- An Unwritten character on the affinity ruleset: creation refuses the pair in phase A.
- New effect kinds. Weaves use the 82 element signatures that exist (`world/data/effects.yaml`, rows whose id does not start with `own_`).

## Journeys and checks

Test files below are new unless named; `tests/engine/` is in the pytest run (`pyproject.toml` testpaths).

### J1 The rite on the affinity ruleset (MA.S1)

- **Given** a new game, **when** the player creates a character with `ruleset: affinity`, **then** the engine records a value 0 to 100 for each of the 19 named affinities (15 basic, 4 rare; never the sealed slot), the people's innate affinity awake at 18 to 30 and one other basic affinity awake at 10 to 17, every other value below 10; no class is due; the player picks one of 3 Common skills of each awake affinity. **Check:** `tests/engine/test_affinity_rite.py::test_mas1_rite_wakes_two_affinities`, `::test_mas1_no_class_due`, `::test_mas1_unwritten_refused` (affinity plus Unwritten is refused), `::test_mas1_ranks_follow_values` (after every fold, `affinities[a] == band(value)` for each awake affinity and absent for each hidden one).
- **Given** the same seed and choices twice, **then** the rite's values match. **Check:** `tests/engine/test_affinity_rite.py::test_mas1_rite_same_seed_same_values` (GAME-06: one test, not a battery).
- **Given** a class-ruleset character, **then** nothing changes. This is a guard, not a failing check: the existing suite must stay green unchanged.

### J2 Only awake affinities are seen (MA.S1)

- **Given** an affinity character, **then** the narrator's sheet, the Ledger lines, `session status` and the screen JSON list only awake affinities, with their values. Hidden values live only in the `affinity_values_set` event and the folded state; that event's Ledger line names awake affinities only. **Check:** `test_affinity_rite.py::test_mas1_hidden_values_not_shown`, seeded so at least 17 affinities are hidden: it asserts on the structured data, not prose (the sheet dict in `narrator/assemble.py` around line 131, `Session.screen()`'s affinity list, and the Ledger line for `affinity_values_set`), that their affinity keys equal the awake set.

### J3 Learning by shard (MA.S2)

- **Given** Flame at 18, **when** the player absorbs an Uncommon Flame skill shard, **then** it is refused ("needs Flame 25"); at 25 it is learned. **Check:** `tests/engine/test_affinity_learning.py::test_mas2_shard_needs_value`.

### J4 Learning from a teacher (MA.S2)

- **Given** an introduced NPC named as a teacher of a Common Flame skill, **when** the narrator calls `train` with that teacher for 3 days, **then** the skill is on the sheet at rank 1 and the coin falls by 3 days of the fee. A skill the teacher doesn't know, or an affinity under the gate, is refused. **Check:** `test_affinity_learning.py::test_mas2_teacher_teaches_known_skill`, `::test_mas2_teacher_refuses_unknown`.

### J5 Martial skills on every affinity (MA.S3)

- **Given** the affinity ruleset, **then** every one of the 19 named affinities has at least 3 Common Strike, Guard or Move skills that are not `cut`, `path` or `evolution` skills (own affinity or mapped), and a martial skill with no affinity of its own is gated by the affinities `martial_affinities.yaml` gives it. **Check:** `tests/world/test_martial_affinities.py::test_mas3_every_affinity_has_three_martial`, `tests/engine/test_affinity_learning.py::test_mas3_martial_gate`.

### J6 A weave (MA.S4)

- **Given** a Flame Bolt skill whose own `effects` do not include `flame_spread`, and Flame at 25 (rank 2), **when** the narrator calls `fight_move` with `weave: ["flame_spread"]` and no `confirmed`, **then** nothing rolls, nothing is emitted, the turn's move budget is untouched and the tool result is `{"preview": ...}` with cost, odds and risk; **when** it calls again with `confirmed: true`, **then** the move costs the base cost plus 50 % (rounded up), `flame_spread` acts on the move, one weave risk roll is recorded, and the pair (skill, `[flame_spread]`) joins the character's cast-weave list. **Check:** `tests/engine/test_weaves.py::test_mas4_weave_preview_then_cast`, `::test_mas4_woven_effect_is_the_only_source` (a skill with no `effects` gains `flame_burn` only from the weave, and the foe burns).
- **Then** a Frost signature on a Flame skill, an `own_` effect, a repeat of the skill's own effect, more changes than the affinity's rank, two `bonus`-kind signatures, or any weave from a class-ruleset character are refused. **Check:** `test_weaves.py::test_mas4_weave_refusals`.
- **Given** a weave on the cast-weave list, **then** the phone page offers it as one tap, already priced. **Check:** `tests/test_session.py::test_mas4_known_weaves_in_screen` (a new test in the existing file); the screenshot beside the approved mock-up is VER-06 evidence, not a CI check.

### J7 Growth by use (MA.S5)

- **Given** Flame at 18 (start 18), **when** a Flame skill resolves clean in a fight, **then** Flame gains floor(10 x 1.36) = 13 tenths; growth stops at 30 tenths per affinity per in-game day, so the third clean use gains 4 tenths and the fourth none; no affinity passes its tier cap (Tier 1: 49). **Check:** `tests/engine/test_affinity_growth.py::test_mas5_growth_by_use`, `::test_mas5_daily_cap`.

### J8 A latent affinity wakes (MA.S2, MA.S5)

- **Given** a hidden affinity at 3 and 2 awake affinities, **when** the player absorbs that affinity's shard, **then** its value is 13, it wakes, and a Ledger line names it; with 3 already awake it stays hidden until there is room. **Check:** `tests/engine/test_affinity_learning.py::test_mas2_affinity_shard_wakes_hidden` (MA.S2) and `tests/engine/test_affinity_growth.py::test_mas5_wake_waits_for_room` (MA.S5: a fourth wakes only after the tier rises).

### J9 To Level 10 (MA.S6)

- **When** the playtest bot runs 6 affinity characters and 6 class characters on one-foe fights, **then** a report in `docs/playtests/` gives turns to Level 10 for each. **Check:** the report's pass line: affinity median turns within 25 % of the class median. A fail stops the slice: the data change goes to Morgan on a tuning form.

## Decisions

All from the two rounds unless marked Assumed; the reasons go into D-136 when this is approved.

- Classes go for good after Morgan plays the affinity ruleset to Tier 2 and says it plays well; until then both rulesets run side by side, chosen at creation (round 1 `coexist`, review `f2`, `gate`).
- High starting values grow faster; anyone can reach any value (`aptitude`).
- Every character has a hidden value in every affinity; the rite shows the usable ones; others can wake later (`spread`).
- Awake affinities are capped at the tier plus 2: 3 at Tier 1 (`breadth`).
- A weave change is per cast; the player types it, the narrator picks signature ids from the engine's list, the engine prices it and previews it; the save keeps ids, never words; each weave cast is listed for one-tap reuse (`weave`, its note, `persist`, `f3`).
- A weave change costs extra mana and a small backlash risk; the number of changes rises with the affinity's value (`cost`).
- Weave changes come from each affinity's own signatures, with at most one `bonus`-kind signature per weave (`f1`).
- Martial skills exist for every affinity and are a viable path for the affinities they fit (review note on `k_martial`).
- The Ledger stays; levels, XP, tiers and Trials stay; stat gains come from the top affinities; learning needs the value plus a shard or a teacher; the engine owns every value (round 1 defaults, none vetoed).
- Talents, Oaths, professions, shards, rifts, branches and backlash carry over (round 1 default). The Talent offer's tags use people, origin and awake affinities, as the Unwritten's do today (D-076 (4)).
- Phase C would supersede D-042 (the 25-class roster), D-087 and D-090 to D-097 (Tier 1 class skills), D-117, D-122, D-125 to D-127 (evolutions) and D-128 to D-132 (Tier 2 class skills). Phase A supersedes nothing.
- Assumed: the numbers in Design, Bands and gates. They live in data so play can tune them.

## Alternatives rejected

- **Replace classes at once:** rejected because Morgan's live game and 25 classes would break before the new rules are played. It would fail the first time the prototype plays worse than classes.
- **A menu of changes as the only weave input:** rejected (round 1 `weave`): it reads as a list, not your own magic. The cast-weave list keeps repeats to one tap.
- **Fully freeform weaves:** rejected: the narrator would invent numbers (ENG-01). It fails the first time the same words give two results.
- **Plain size boosts as weave changes:** rejected (`f1`): players find the best stack and stop experimenting, the pre-mortem.
- **Class-style skill offers at Levels 1, 3, 5, 7, 9 on the affinity ruleset:** rejected: Morgan's concept learns only from shards and teachers. It fails if learning is too slow; MA.S6 measures that, and the fix is data (teacher fees and days, shard drop rates), not offers.
- **A "freeform class" in the class ruleset (no trait, skills from any awake affinity):** rejected: far less code, but it has no rite, no hidden values, no aptitude and no weaves, so it meets "versatility" and misses the rest of Morgan's concept. It fails as soon as Morgan asks for a latent affinity to wake.
- **A separate rank scale beside values:** rejected: ranks derive from values (Design, Bands), so the existing rank caps, rarity gates and 773 skills keep working.

## Risks

- Progress too slow without level offers → MA.S6 measures turns to Level 10; the knobs are in `affinity_rules.yaml` and `rewards.yaml`, and `ledger_offers: false` there is a switch that, set true, offers one Common skill of an awake affinity at Levels 3, 5, 7 and 9 (built in MA.S2; on since 2026-12-25, D-223).
- The narrator maps words to signatures badly → the tool description lists the skill's signatures by id, name and `fx`; the engine refuses anything else; the narrator says plainly when nothing fits.
- Hidden values leak → they sit only in `affinity_values_set` and state; the narrator sees state through `assemble`'s sheet, not raw events, and J2 asserts on that sheet, the screen and the Ledger line.
- Weave preview adds a turn per cast on the phone → one-tap reuse from the cast-weave list is shown already priced and sent with `confirmed: true`.
- Two rulesets drift → engine rules branch through `affinity.on(state)`; `ruleset ==` appears only in `engine/affinity.py` and `GameState.needs_class` (a grep in MA.S1's review). MA.S1 also lists every reader of `class_id` (`grep -n class_id src/pantheon`) and states for each what it does with `None` on the affinity ruleset; `talents.py` offer tags are one.
- Values and ranks fall out of step → one event, `affinity_value_changed`, carries both the value and the engine-computed rank, and its fold writes both; `test_mas1_ranks_follow_values` checks the invariant.

## Design

### Parts

- **New module** `src/pantheon/engine/affinity.py`: `on(state)`, `band(rules, value) -> int`, `rite(sim, innate)`, `awake(state) -> dict[str, int]`, `raise_value(sim, affinity, tenths, reason)`, `maybe_wake(sim)`, `grow(sim, skill)`, `stat_gains(state, data) -> dict[str, int]`, `weave_check(state, data, skill, ids) -> list[Effect]`, `weave_price(state, data, skill, ids) -> WeavePrice`. It imports no `narrator`, `llm` or `ui` (SPEC section 4).
- **State** (`engine/state.py`, `GameState`): `ruleset: Literal["classes", "affinity"] = "classes"`; `affinity_values: dict[str, int]` (19 named affinities); `affinity_start: dict[str, int]` (the rite's values); `affinity_tenths: dict[str, int]` (growth below one point); `affinity_grown: dict[str, int]` (tenths grown today) with `affinity_day: int`; `teachers: dict[str, list[str]]` (NPC id to skill ids); `known_weaves: list[KnownWeave]` (`skill: str`, `effects: list[str]`, ids sorted), at most 12 for the whole character, oldest dropped, no duplicates. `Fight` gains `weave_skill: str | None` and `weave: list[str]` for the exchange in progress. Old saves load with the defaults, on the class ruleset (GAME-05).
- **Events and folds** (`state.py`): `affinity_values_set {values, start}` (the rite; folds values and start); `affinity_value_changed {affinity, value, tenths, rank, reason}` (reason `use`, `shard`, `rift`; folds the value, the tenths and, when `rank` is not null, `affinities[affinity] = rank`); `affinity_woke {affinity, value, rank}` (folds `affinities[affinity] = rank`); `teacher_named {npc, skills}`; `weave_cast {skill, effects, cost, risk, roll, row}` (folds `Fight.weave_skill`, `Fight.weave` and `known_weaves`; `_end_exchange` clears the fight's two fields). The engine computes `rank` before emitting, so `state.py` never imports `affinity.py`.
- `GameState.affinities` stays the rank map every existing rule reads (`progression.py`, `magic.py`, `talents.py`, `branches.py`, `tools.py`). On the affinity ruleset it holds a rank for awake affinities only, so `skill_rank_cap`, `_absorb_skill`'s rank-1 check, branches and `invent_skill` keep working.
- `GameState.needs_class` returns false when `self.ruleset == "affinity"`. On that ruleset `offer_skills`, `offer_paths`, `open_class_affinity` and evolution offers return at once (phase B adds evolutions); the Level 10 Trial still raises the tier.

### Bands and gates (`world/data/affinity_rules.yaml`, new canon, Assumed numbers)

```yaml
bands: [10, 25, 50, 75, 100]          # value where rank 1..5 starts; rank = count of bands at or below value
rarity_gate: {common: 10, uncommon: 25, rare: 50}   # Epic and above: not learnable in phase A
awake_at: 10
awake_cap: {base: 2, per_tier: 1}     # tier + 2: 3 at Tier 1
value_cap_by_tier: [49, 74, 99, 100]  # index = tier - 1; tier 4 and above 100 (rank cap tier + 1, as today)
rite: {innate: [18, 30], second: [10, 17], hidden_basic: [0, 9], hidden_rare: [0, 4]}
aptitude_percent_per_start_point: 2   # growth x (1 + start x 2 %): start 30 gives x1.6, start 5 x1.1
growth: {tenths_per_clean_use: 10, daily_cap_tenths: 30}
shard_points: 10
rift_floor_points: 2
ledger_offers: false                  # true: one Common skill offer of an awake affinity at Levels 3, 5, 7, 9
stat_of: {stone: vigor, iron: vigor, beast: vigor, blood: vigor,
          wind: agility, storm: agility, shadow: agility, space: agility,
          flame: intellect, frost: intellect, tide: intellect, mind: intellect, binding: intellect,
          life: resolve, death: resolve, light: resolve, spirit: resolve,
          song: presence, growth: presence}
weave: {cost_percent_per_change: 50, risk_percent_per_change: 5, max_bonus_kind: 1, cast_bonus_per_change: 5}
teacher: {fee_silver_per_day: {common: 2, uncommon: 6, rare: 20}, max_skills: 3,
          max_rarity_by_npc_tier: [common, uncommon, rare]}   # index = NPC tier - 1; Tier 3 and above: rare
```

Schema: `AffinityRules` in `world/schemas.py`, loaded by `world/loader.py` as a required table; the loader checks `stat_of` has exactly the 19 named affinities and every stat is in `STATS`. The value cap stays beside the rank cap on purpose: without it, growth would pile up silently past the rank a tier allows.

### The rite (MA.S1)

- `CharacterChoices` gains `ruleset: Literal["classes", "affinity"] = "classes"`. With `unwritten: true` it is refused ("the affinity ruleset has no Unwritten road yet").
- Order on the affinity ruleset: `character_created` (with `ruleset` and `affinities: {}`), `awakened` as today, then `affinity.rite(sim, innate)`, then the taught-skill offers, then the Talent offer as today.
- `rite` rolls on the `world` stream, in `affinities.yaml` order: the innate affinity (today's innate choice; every people's options are basic) in `rite.innate`; one other basic, drawn from the remaining 14, in `rite.second`; the other 13 basics in `hidden_basic`; the 4 rares in `hidden_rare`. The sealed slot gets no value. It emits `affinity_values_set`, then `affinity_woke` for the two awake ones. Amended by D-194: `rite.extra` in the table holds the odds of a third and a fourth, and a wild rite always wakes more than two, over the Tier 1 awake cap.
- Offers: one `skill_offered` per awake affinity with `taught: true`, from `offer_taught_skill`'s pool (Common, has a pool, not `cut`, not a `path` skill); a pool under 3 offers what it has; an empty pool offers none.
- Ledger line: `peoples.yaml` gains `rite:` (one sentence per people, spoiler-light, `canon:`), and `world/peoples.md` gains the same sentence under each people; the Ledger line for `affinity_values_set` is that sentence plus the awake affinities and values (`ui/cli/app.py`, where Ledger lines are written).
- Talent tags on this ruleset: people, origin and awake affinities (`talents.py` offer tags, which read `class_id` today).
- Stat gains: `level_up` uses `affinity.stat_gains`: `level_gains.primary` to `stat_of` of the highest awake value, `secondary` to the second (ties: lower id; both to one stat if they share it), plus the free point as today.
- Creation UI: `ui/cli/app.py` and the Table page's creation step ask "Rules: classes, or affinities (experimental)"; default classes.
- `RULES_VERSION`: the next `2026.12.<n>` on `main` when the slice is built.

### Learning (MA.S2, MA.S3)

- Gate (affinity ruleset only): learning a skill with an affinity needs `affinity_values[affinity] >= rarity_gate[rarity]`; Epic and above are refused. It applies to learning only; raising a held skill's rank keeps today's `skill_rank_cap`. Skills' `classes` lists are ignored on this ruleset; `cut`, `path` and `evolution` skills are not learnable. Everyday skills and specialities keep today's rules.
- Shards: drop as today. A skill shard checks the gate. An affinity shard calls `raise_value(affinity, shard_points x 10 tenths, "shard")` on any of the 19, awake or hidden, instead of `+1 rank`; refused only when the value is at its tier cap.
- `raise_value` adds tenths, moves whole points to the value up to the tier cap, emits `affinity_value_changed` (with the new rank if the affinity is awake), then calls `maybe_wake`. `maybe_wake`: every hidden value at `awake_at` or more wakes, lowest id first, while the awake count is under the cap; the rest wait. Built in MA.S2; MA.S5 adds the other callers.
- Teachers: the narrator tool `name_teacher(npc, skills, reason)`, added to `_TOOLS` in `engine/tools.py` and to `SCRIBE_TOOLS` in `narrator/loop.py`. Once per NPC (a second call is refused); 1 to `max_skills` ids; each a learnable skill (above) of rarity at most `max_rarity_by_npc_tier[npc.tier]`; the NPC must be in `state.npcs`. The engine checks every id (ENG-02).
- `Train` gains `teacher: str | None`. With a teacher who knows the skill, the skill may start from nothing if the gate is met; each day charges `fee_silver_per_day[rarity]`, all days paid up front, refused if the coin is short (coin is silver plus copper, as `adjust_currency` keeps it). Rank progress uses today's `points_per_rank` rule.
- `ledger_offers`: when true, `offer_skills` on the affinity ruleset offers 3 Common skills of awake affinities at Levels 3, 5, 7 and 9. On since 2026-12-25; what it draws from is in D-223 "S9 as built".
- Martial (MA.S3): `world/data/martial_affinities.yaml` is `{skill_id: [affinity, affinity?]}` for the 121 Strike, Guard and Move skills with no affinity (counted 2026-12-13, excluding `cut`). The loader checks every key is such a skill and every value a named affinity. On the affinity ruleset a mapped skill passes the gate on any mapped affinity, its rank cap uses the highest mapped awake rank, and its growth (MA.S5) goes to the highest mapped awake affinity. Affinities left with fewer than 3 Common martial skills get new rows in `skills.yaml` built as `invent_skill` builds them (`tools.py` `_invent_skill`: forms, signatures, pool and cost rules), with `classes: []`; names and mapping go to Morgan on a spoiler-light content form first.

### Weaves (MA.S4)

- Affinity ruleset only. `FightMove` and `Cast` gain `weave: list[str] = []` and `confirmed: bool = False`.
- `affinity.weave_check`: ids are rows of `data.effects` with `affinity == skill.affinity`, not `own_`, not already in `skill.effects`, no repeats; count at most `affinities[skill.affinity]`; at most `max_bonus_kind` of kind `bonus`; any kind on any form, as `invent_skill` allows (D-107). A skill with no affinity takes no weave.
- Unconfirmed: the tool returns `{"preview": "Flame Bolt + Spread: 9 mana, Intellect 62 %, weave risk 5 %"}` with no event, no roll and no move budget used. The odds come from `check_preview` (`engine/tools.py`), the same calculation as the roll (D-036).
- Confirmed: cost = cost after discounts, plus `cost_percent_per_change` of it per change, rounded up. `weave_cast` is emitted before the move resolves. `traits.skill_data` returns `skill.model_copy(update={"effects": skill.effects + weave})` while `Fight.weave_skill` names that skill, so every reader of a skill's `effects` sees the weave through the one lookup it already uses. Woven signatures are sized like the skill's own (the skill's rarity and insight).
- Risk: one d100 on the `combat` stream. At or below `risk_percent_per_change` times the change count, a lesser backlash row lands: the row at `1 + (roll - 1) x lesser_band // risk` in `backlash.yaml`. `roll_backlash`'s row effects move into a helper both paths call; the weave path emits `backlash_rolled` with `percent: 0`, `chance: 0` and `source: "weave"`. Never an Injury from the weave alone.
- Out of fights, `cast` with a weave gets +`cast_bonus_per_change` per change to its check, shown as a "Woven" line in the check's bonuses (`magic.bonuses`), and `weave_cast` names the changes for the narrator.
- Narrator sheet: each awake affinity's signatures as `id: name (fx)`. Screen JSON: `known_weaves`, each with its priced preview line. The Table page shows them as choices; a tap sends `session weave <n>`, which calls `fight_move` (or `cast`) with that weave and `confirmed: true`. A screen change: MA.S4 starts with a `ui-mockups` mock-up Morgan approves.

### Growth and waking (MA.S5)

- `count_use` already emits `skill_resolved` for skills with a pool and a form (`magic.py` `count_use`), in fights and in out-of-fight casts. On the affinity ruleset a clean one calls `affinity.grow(sim, skill)`: floor(`tenths_per_clean_use` x aptitude) tenths through `raise_value(..., "use")`, to the skill's affinity (or the highest mapped awake one). Use growth stops at `daily_cap_tenths` per affinity per in-game day (`state.day`).
- Rift floors: on `rift_floor_cleared` for a rift with an affinity, `raise_value(rift affinity, rift_floor_points x 10, "rift")`, counted toward the same daily cap.
- At a tier rise, `level_up` calls `maybe_wake` once more, since the awake cap grew.

### Traced case and worst case (VER-11)

- **Real case:** a Saltborn takes Water (id `tide`, D-088) as innate; the rite rolls Water 24, Storm 12, all else under 10. Both are rank 1. The player picks a Common Water and a Common Storm skill. Aptitude for Water is 1 + 24 x 2 % = 1.48, so each clean Water use gives floor(14.8) = 14 tenths. The first clean use moves Water to 25 (rank 2, the Uncommon gate), with 4 tenths left; the day's cap of 30 tenths is reached on the third use (14, 14, 2). A second change in a Water weave is now allowed. Tier 1 stops Water at 49: about 8 more days of three clean uses (estimate).
- **Worst case:** a Human with Life innate at 18: aptitude 1.36, 13 tenths a use, 3 points a day at most, so 25 on day 3 and 49 about 8 days later (estimates). Three awake at Tier 1 leaves no room: an affinity shard that lifts a hidden value to 10 waits until Tier 2. A 2-change weave risks a lesser backlash row 10 % of casts.

### Build rules (from the last check)

- **`class_id` readers on the affinity ruleset** (all see `None`): Reckoning 3's `level_lost` (`combat.py` near line 740) takes back `stat_gains` instead of class gains; `rival.py`, `paths.py`, `traits.py` (no trait), `tools.py` readers and `ui/chronicle.py` treat `None` as "no class" as they already do for the Unwritten. MA.S1 adds a test per reader that changes behaviour.
- **Other rank writers**, on the affinity ruleset: `open_class_affinity` and `choose_attunement` never run (no class); an Oath's `affinity_rank` fold and `branches.py` read ranks only. Any future rank grant goes through `raise_value`.
- **Folds:** `character_created` sets `ruleset` from its payload. `affinity_value_changed` also carries `day` and `grown` (tenths grown today after this change); the fold sets `affinity_day` and `affinity_grown[affinity]`, resetting the map when `day` changes. Only reason `use` and `rift` count toward the daily cap; shards don't. Gains clamped at the tier cap still count.
- **Integer math:** aptitude tenths = `tenths_per_clean_use * (100 + start * 2) // 100`. Weave cost = `base + ceil(base * 50 % * changes)`.
- **Schemas:** `People` gains `rite: str`; `AffinityRules` as above; `KnownWeave(BaseModel)`.
- **Ledger lines** (`ui/cli/app.py`): rite: "<rite sentence> The Ledger reads: Water 24, Storm 12." Woke: "<Affinity> wakes in you: <value>." Value change: none for `use` (shown on the sheet), "<Affinity> rises to <value>." for `shard` and `rift`. Teacher: "<NPC> will teach <skills>." Weave: "Woven: <skill> + <names>."
- **Sheet and screen:** the narrator sheet's `affinities` holds awake ranks (as today) and a new `affinity_values` holds awake values; `Session.screen()` gains `affinity_values` with the same awake-only map.
- **Learning before MA.S3:** a martial skill with no affinity and no mapping is learnable by anyone on the affinity ruleset, Common rarity only; MA.S3's mapping then gates it.
- **Teachers:** `npc` and `teacher` take the NPC's name, matched as `_known_npc` matches today (`tools.py`). `_train` with a teacher skips its "not on the sheet" refusal for that teacher's skills; the fee (12 copper a silver, as `loot.py`) is checked after the once-a-turn count and paid up front; a teacher can train a held skill on toward its rank cap at the same fee. Refusals name the gate: "needs Flame 25", "Flame is at its Tier 1 cap of 49".
- **Weaves:** `weave_cast` is emitted before the skill's cost is spent (`_spend_skill` in `tools.py`), with the weave's full cost. Its fold sets the `Fight` fields only in a fight; out of fights a weave is the check bonus only. The preview's check is built the way `fight_move` builds its check today, then passed to `check_preview`. `backlash_rolled` from a weave carries every key today's fold reads (`skill`, `pool`, `stat`, `percent`, `chance`, `roll`, `row`, `amount`, `strain` when it applies) plus `source`. A repeat weave moves to the newest place in `known_weaves`. `session weave <n>` counts from 1 and uses the last target and stat the player chose for that skill, or the first foe and the skill's form's usual stat.
- **Mapped skills with no awake mapped affinity:** not learnable; a held one keeps rank cap 1. `cut` skills never count toward J5's three.

## Slices

### MA.S1 The rite and the affinity ruleset

- **Morgan tries:** start a new character on the affinity rules, read the rite's Ledger line, pick two skills, play a fight.
- **Checks that fail now:** J1, J2.
- **Files:** `world/data/affinity_rules.yaml` (new, `canon:`); `world/data/peoples.yaml` and `world/peoples.md`: the rite line (`canon:`); `world/schemas.py`, `world/loader.py`: `AffinityRules`; `engine/affinity.py` (new: `on`, `band`, `rite`, `awake`, `stat_gains`); `engine/state.py`: fields, events, folds, `needs_class`; `engine/commands.py`: `ruleset`, refusal, order; `engine/progression.py`: class offers, paths and evolution offers return early, stat gains; `engine/talents.py`: tags; every other `class_id` reader listed and handled; `narrator/assemble.py`, `ui/cli/session.py`, `ui/cli/app.py`, `docs/play/pantheon-table.html`: awake values only, the rules choice; `engine/version.py`; tests.
- **Waits on:** this spec's approval (given 2026-12-13).

### MA.S2 Learning by shard and teacher

- **Morgan tries:** absorb a shard; meet someone and ask them to teach.
- **Checks that fail now:** J3, J4, and `test_affinity_learning.py::test_mas2_affinity_shard_wakes_hidden` (the shard half of J8).
- **Files:** `engine/affinity.py`: `raise_value`, `maybe_wake`, the gate; `engine/progression.py`: shard gates, affinity shards, `ledger_offers`; `engine/tools.py`: `NameTeacher`, `Train.teacher`; `narrator/loop.py`: `SCRIBE_TOOLS`; `engine/state.py`: `teachers`; `ui/cli/app.py`: Ledger lines; tests.
- **Waits on:** MA.S1.

### MA.S3 Martial skills on every affinity

- **Morgan tries:** a Song or Frost character learns a Strike skill from a teacher.
- **Checks that fail now:** J5.
- **Files:** a content form on the inbox first (mapping and new skill names, spoiler-light); then `world/data/martial_affinities.yaml` (new, `canon:`), new rows in `world/data/skills.yaml`, the loader check, `engine/affinity.py` and `engine/progression.py`: mapped gates and rank caps; tests. Built after Morgan's answers (WS-02).
- **Waits on:** MA.S2.

### MA.S4 Weaves

- **Morgan tries:** in a fight, type "make the fire spread", see the preview, cast it, then reuse it with one tap.
- **Checks that fail now:** J6.
- **Files:** the cast-weave list mock-up (`ui-mockups`) first; `engine/affinity.py`: `weave_check`, `weave_price`; `engine/tools.py`: `weave`, `confirmed`, the preview; `engine/traits.py`: `skill_data`'s woven copy; `engine/magic.py`: the shared backlash row helper, the "Woven" bonus; `engine/combat.py`: clear the fight's weave in `_end_exchange`; `engine/state.py`: `known_weaves`, `Fight` fields; `narrator/assemble.py`: signature lists; `ui/cli/session.py`, `ui/cli/app.py`, `docs/play/pantheon-table.html`: the list and `session weave <n>`; tests.
- **Waits on:** MA.S1 (independent of S2 and S3).
- **Mock-up (approved 2026-12-14):** https://claude.ai/artifact/BEfeHuHrTBZNGKzrvNwwyw. Built as D-139: the tap is `session begin "weave <n>"` (the page sends `Pantheon move: weave <n>`), not a new `session weave` command.

### MA.S5 Growth by use and rift floors

- **Morgan tries:** fight for a few days and watch an affinity climb; clear a rift floor.
- **Checks that fail now:** J7, J8's waiting case, `test_affinity_growth.py::test_mas5_rift_floor_points`.
- **Files:** `engine/affinity.py`: `grow`; `engine/magic.py`: the call from `count_use`; `engine/rifts.py`: floor points; `engine/progression.py`: `maybe_wake` at a tier rise; reads `martial_affinities.yaml` for mapped skills; tests.
- **Waits on:** MA.S2 and MA.S3.

### MA.S6 Scripted run to Level 10

- **Morgan tries:** nothing to play; read the report.
- **Checks that fail now:** J9.
- **Files:** `scripts/affinity_bot.py`, ported from the project-files bot `pantheon-plan/tools/tier2-playtest-bot.py` with an affinity mode (shards and silver from play as the class bot gets them; it takes the Level 10 Trial like the class bot); `scripts/` is linted by ruff (mypy covers only `src/pantheon`, `pyproject.toml`); `docs/playtests/<date>-affinity-bot.md`.
- **Waits on:** MA.S1 to MA.S5, and Morgan lifting the 2026-12-11 hold on playtests.

## Verification

- Every push: `node .claude/master/sync.mjs --check`, then `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`.
- End to end: MA.S1 to MA.S5 each add a scripted `pantheon play` test on the affinity ruleset; MA.S6's bot report. Morgan's own play to Tier 2 decides phase C.

## Open questions

- None. Settled on the approval form: phase B items stay in phase B; the weave price stands; no default vetoed (D-136).

# Magic: element + form skills, Talents, discovered skills, backlash

- **Status:** Approved (2026-11-30, owner's spec form https://claude.ai/artifact/WrEmUa9VA62Kcv6RPieiPV: all 7 slices, starter content as first guesses, Attuned stays separate from Talents). Checked in three passes; findings sorted at the end.
- **Planned in:** round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final plan (approved 2026-11-30) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14. **Decisions:** D-056 (this design), D-057 (build order), D-008 (mana stays), D-009 and D-015 (amended by D-056), D-045 (class traits; foes do not roll), D-050 and D-051 (odds and previews). Assumptions A1 to A12 below become D-058 on approval.

**Terms.**
- *Form*: what a skill does. Spell forms: Bolt, Ward, Wall, Sense, Mend, Bind, Shape. Martial forms: Strike, Guard, Move.
- *Size*: how big a form's effect is, read from `sizes.yaml` by the skill's rarity, plus a per-tier step.
- *Talent*: one rule per character that changes how their skills work, picked from three at awakening.
- *Discovery*: a skill offered after the character's own repeated, successful use of a shape of skill.
- *Branch*: a personal sub-affinity picked when the character reaches Tier 2.
- *Clean outcome*: a Triumph or a Success on the move's check. Not to be confused with `_LANDED` in `engine/combat.py:21`, which names the outcomes after which the target foe's blow still lands.
- *Condition*: a state on a foe (`held`, `burning`, `blinded`, `shaken`) that changes what its shown intent does.
- *Backlash*: the bodily cost of overspending a pool.
- *Awakening*: the first Oath sworn in the opening's Dual Offer (`resolve_offer`, `engine/tools.py:994`), or refusing both and staying Unwritten.
- *Check step* and *scribe step*: the second and third steps of a turn (D-031). Check-step tools roll; scribe-step tools record consequences after the prose.
- *Player command*: `uv run pantheon session choose <kind> <choice>` (`ui/cli/session.py:719`); `pantheon play` offers the same choices from its menu.

## Problem

The owner's words: magic has "nothing unique or special about any individual", and "I'd love for it to just have impact ... Spells should feel like they are actually doing something." A Talent should be "unique to the person and change how they use spells and abilities".

Today a skill is a name, a pool cost and +5 per rank on a check (`world/power_tiers.md`, Skills; `engine/tools.py` `_skill_cost`, `_check_request`). In a fight a skill only changes the attack roll (`engine/combat.py` `resolve_exchange`). Two characters of one class differ only in stats. No skill data exists (`world/loader.py:181`, skills arrive in M3.5), so every skill costs nothing in play today.

## Goals

- Every skill has a form and a size, and its effect is something the engine applies and the player sees on the sheet, the fight panel or the Ledger: a second foe hit, a block that holds even on a failed roll, healing, a foe's blow cancelled, a lasting bonus against a studied foe, a door opened. No skill is only +5 on a roll.
- Every character has a Talent picked from three the engine offers, named by the player, with a new facet at each tier from Tier 2.
- Foes can have an element: weak foes take one more hit, resistant ones one fewer (never below one on a clean hit), and two listed pairs add a hit.
- Four conditions act on foe intents and show beside them on the fight panel.
- Overspending rolls one backlash table whose injury band keeps D-009's odds exactly, and adds lighter bodily costs in a band above it.
- Five out-of-fight purposes (open, mend, find, cross, persuade) roll checks at set difficulties; mend and persuade change state.
- A character discovers at most one skill per tier and picks a branch of their main affinity at Tier 2.
- The engine owns every amount (ENG-01, ENG-02). The narrator passes ids, a target, a stat and the existing check inputs (difficulty and challenge tier); it never passes an effect amount (NAR-04, GAME-03).

## Non-goals

- No push levels, no changed ground as Terrain, no rituals, no full spell composition, no Ledger debt (D-056: after the first version).
- No skill content beyond the starter batch: the M3.5 batches write the 200 to 250 Tier 1 skills (`docs/BUILD_PLAN.md:212`) in this shape, each batch approved by the owner.
- No Oath changes (D-057). No allies or positions in fights (D-015).
- The Ledger never offers, chooses or writes anything. Offers come from the engine's data tables and are framed as the class's offer, the character's own discovery or the character's own growth.
- No out-of-fight spell hides a deed from a record, disguises a tier or switches off another person's skills. Persuasion moves a disposition; it never forces an Oath, consent or a sworn word (D-056 (7)).
- No branches for the Unwritten: they have no level and so no Tier 2 (G-38).

## Journeys and checks

Each check is a new test named with its decision id, in `tests/engine/test_magic.py` unless another file is named. Tests use fixture skills, Talents, discoveries and branches built in `tests/conftest.py` (not canon), so they run before the starter batch exists. Every check fails at commit `863ce45`: there is no `form` on `Skill`, no `cast` move, no condition, element, Talent, discovery, branch or backlash code (searched `grep -rniE "talent|backlash|\bforms?\b|condition" src/pantheon/engine/`: the only hits are Overcome Conditions, hooks' `due_condition` and Beast Form's `Fight.form`; that name stays, and the new skill field is `Skill.form`).

### J1 A Bolt that reaches a second foe (S1)

- **Given** a Tier 1 character with fixture skill `chain_lightning` (Storm, Bolt, Uncommon, mana 8) at rank 1, in a fight with two standard foes f1 and f2, both with intent `strike`
- **When** the player attacks f1 with `skill: chain_lightning` and the check is a Success
- **Then** `foe_hit` records 1 hit on f1, a second `foe_hit` records 1 hit on f2 with `source: bolt`, and `form_applied` records `{form: bolt, skill: chain_lightning, size: "uncommon", extra: ["f2"]}`; `condition_applied` `{foe: "f1", condition: "held", exchanges: 1}` (Storm, on the target only); the fight summary names both foes. With a Common Bolt, no second hit. With f2 guarding, f2's extra hit is 0. **Check:** `test_d056_bolt_extra_target`

### J2 Ward, Wall, Mend, Sense and Bind change the exchange (S1)

- **Given** a fight with one standard foe f1, intent `heavy`
- **When**, in separate tests: the player guards with a Common Ward and the check is a Failure; guards with a Common Wall and the check is a Success at cost, then attacks next exchange; casts a Common Mend; casts a Common Sense on f1, then attacks f1; casts a Common Bind on f1
- **Then** Ward: `block_percent` is 0 + `ward_bonus` (10) instead of 0. Wall: `block_percent` is 100 instead of 50 this exchange, and next exchange f1's heavy blow is cut by `ward_bonus` (30 − 10 = 20 %) though the player attacked (`form_applied` `{form: wall, block_percent: 100, standing: 10}`). Mend: `effect_applied` heal of `mend_percent` (10 %) of max HP, f1 still strikes, no Momentum is gained and an ambush is not spent. Sense: `form_applied` `{form: sense, foe: "f1"}`, and the next attack check on f1 carries +`sense_bonus` (5) for the rest of the fight. Bind: `condition_applied` `{foe: "f1", condition: "held", exchanges: 1}` and f1 deals no damage this exchange. **Check:** `test_d056_ward_wall_mend_sense_bind`

### J3 A Talent of one's own (S2)

- **Given** a fixture `talents.yaml` with 9 Talents, and a new character just past the Dual Offer (sworn, then `choose class`), or one who refused both gods
- **When** the next `session turn` or `pantheon play` turn starts after the class is set (or the Unwritten resolution)
- **Then** `talent_offered` lists three distinct Talent ids (A3); `session choose talent <id>` records `talent_chosen`; `session choose talent_name "Tally of the Storm"` records `talent_named`; the sheet shows "Talent: Tally of the Storm (Uncommon)" and the rule in words. A `discount` Talent of 20 % for Bolt makes an 8-mana Bolt's `skill_spent` cost 7 (rounding as `traits.skill_cost` does today). At level 11 (Tier 2) `talent_facet_gained` records the Tier 2 facet. Rejected: a Talent not on offer, a second Talent, a name with digits or outside 2 to 40 characters, a name before a Talent is chosen. **Check:** `test_d056_talent_offer_pick_name_and_facet`
- **Given** a save whose events predate Talents (the `saves` branch timeline)
- **When** the next session turn or `pantheon play` turn starts
- **Then** `talent_offered` is recorded once, and not again while an offer is open. **Check:** `test_d056_old_save_gets_one_talent_offer` (`tests/engine/test_replay.py`)

### J4 Conditions act on intents (S1 `held`; S3 the rest)

- **Given** a foe f1 with intent `heavy`, at 2 hits left
- **When** a condition is applied (separate tests)
- **Then** `held` (from Bind or a Frost, Storm or Binding skill's clean hit): f1 deals no blow and its guard intent does not reduce hits, for the condition's exchanges. `burning` (Flame): at each exchange's end, before the victory test, f1 loses 1 hit (`foe_hit` `source: burning`). `blinded` (Light): f1's blow percent is halved, rounded down, after Malediction and armour. `shaken` (Mind): f1's guard intent no longer takes a hit off attacks. Each emits `condition_applied` and, at the end, `condition_ended`; re-applying sets the longer duration; the fight panel shows each condition beside the intent. A foe brought to 0 hits by `burning` counts toward victory that exchange. **Check:** `test_d056_conditions_change_intents`; `test_d056_burning_kill_ends_the_fight`

### J5 Weak, resistant and paired (S3)

- **When** f1 takes a clean Frost Bolt worth 1 hit, a clean Flame Bolt worth 1 hit, and a clean Frost Bolt while it is `burning`
- **When** a clean Frost Bolt for 1 hit, a clean Flame Bolt for 1 hit, and a clean Frost Bolt on f1 while it is `burning`
- **Then** Frost: 2 hits (`element: weak`). Flame: 1 hit (`element: resists`, never below 1 on a clean hit; a Triumph's 2 becomes 1). Frost on burning: 2 + 1 = 3 hits capped at hits left, `pair: shatter`, and `burning` ends. **Check:** `test_d056_weakness_resistance_and_pairs`

### J6 Backlash on overspending (S4)

- **Given** a character overspending a mana skill by 20 % (chance 40, D-009's 2 per 1 %)
- **When** the skill is used, with the d100 roll fixed in separate tests at 30, 55 and 90
- **Then** `backlash_rolled` records `{skill, pool, percent, chance, roll, row}`. Roll 30: row `injury`, and the existing `injure` runs (D-009 unchanged). Roll 55 (within chance + 40): row by `roll - chance` = 15 → `hp_loss`, 10 % of max HP, never below 1 HP. Roll 90: row `none`. Stamina overspending rolls the same table. `overspend_rolled` is no longer emitted, and old `overspend_rolled` events still fold. A rest clears `strain` and `exhausted`. **Check:** `test_d056_backlash_bands_keep_d009_injury_odds`; `test_d009_old_overspend_events_still_fold` (`tests/engine/test_replay.py`)

### J7 Magic outside fights (S5)

- **Given** no fight; a known NPC Tam who is `wary`; a character with fixture skill `quiet_word` (Mind, Sense, Common, mana 5)
- **When** the narrator calls `cast` in the check step with `skill: quiet_word`, `purpose: persuade`, `target: "Tam"`, `stat: presence`, `challenge_tier: 1`
- **Then** mana is spent; a check rolls at the purpose's difficulty from `purposes.yaml` (persuade: Hard), so D-051's preview applies; on Success `disposition_changed` `{npc: "Tam", from: "wary", to: "neutral"}` is recorded and the NPC list in the next prompt shows it. A second persuade of Tam that day is rejected. Mend heals `mend_percent` (once per skill per day out of fights). `open`, `find` and `cross` record `spell_worked` `{purpose, target, outcome}` for the narrator to describe. Rejected: a form `purposes.yaml` doesn't allow for the purpose, a persuade target not in `state.npcs`, an unknown purpose, a cast during a fight. **Check:** `test_d056_cast_outside_fights`

### J8 A skill discovered by use (S6)

- **Given** fixture `discoveries.yaml` entry `cordon` (Storm, Wall, Uncommon) needing 5 clean uses of a Storm Wall skill
- **When** the fifth clean use is recorded
- **Then** `discovery_offered` `{skill: "cordon"}` is recorded at once; `session choose discovery cordon` records `skill_gained` with `from_discovery: true`; `session choose discovery decline` records `discovery_declined`. Either way no second discovery is offered in the same tier. Failed uses and skills with no pool cost do not count. **Check:** `test_d056_discovery_after_clean_uses_once_per_tier`

### J9 A branch at Tier 2 (S7)

- **Given** a fixture character at level 10 with Storm rank 2, Flame rank 1, more clean Storm Bolt uses than Storm Wall uses, passing the Ascension Trial and reaching level 11
- **When** `level_up` sets level 11
- **Then** `branch_offered` lists Storm's branches from `branches.yaml`, the one favouring Bolt first; `session choose branch thunder` records `branch_chosen`; Thunder's modifier (Bolt skills of Storm read their size one rarity row up) shows on the next Storm Bolt's `form_applied`. **Check:** `test_d056_branch_offer_order_and_effect`

### J10 No effect amount comes from the narrator (S1, extended by each slice)

- **Given** `tool_definitions()` after each slice
- **Then** `FightMove`, `StartFight` and `Cast` take ids, a target, a stat, a challenge tier and (`FightMove`, `StartFight` only) a difficulty, and no field for damage, healing, hits, duration, bonus or cost. **Check:** `test_d056_magic_tools_take_no_effect_amounts` (`tests/engine/test_tools.py`); it fails now because `FightMove.move` has no `cast` and `StartFight` foes have no `affinity`.

## Decisions

- Magic is tuned, not rebuilt: affinities, skills and mana stay (D-056, D-008).
- Overspending rolls one backlash table whose injury band keeps D-009's odds (D-056 amends D-009).
- Sub-affinities enter the first version as Tier 2 branches (D-056 amends D-015).
- Built after M2c S3 and M2d, before M3.5 (D-057).

## Alternatives rejected

- **Live spell composition now**: the owner chose the light version now and full composition later; now it would fail because the narrator would propose spells the player never learned, each needing a price.
- **Favor per god instead of mana, vows, rift-glass fuel, rewriting the Ledger**: rated "Not for me" in round 1.
- **A body toll for the Unwritten's casting**: replaced by paying mana or stamina within their caps (D-056 (9)).
- **Twenty backlash tables**: one table with affinity flavour text has the same feel at a twentieth of the content.
- **The Ledger offering discoveries**: offers come from engine data as the character's own discovery (D-056 (3)).
- **Conditions as plain bonuses**: foes do not roll (D-045), so a bonus would be the flat +X the owner dislikes; conditions act on intents instead.
- **Sense revealing the next intent**: intents are already drawn and shown at the end of every exchange (`engine/combat.py` `_end_exchange`, `_next_intents`); drawing them a turn early would shift the seeded stream and break replay. Sense gives a lasting bonus against the studied foe instead.
- **Non-attack forms riding the attack move**: `resolve_exchange`'s attack branch spends the ambush, feeds Momentum and, on a Triumph or Success, stops the target foe's blow; a separate `cast` move avoids all three.
- **Foe affinity drawn by the engine**: no foe tables exist yet (G-33), and a salamander's element is a story fact. The narrator names it from the affinity list in `start_fight`; resisted clean hits never drop below 1, and the M3.5 foe tables will carry affinities that `start_fight` then reads.
- **A smaller first version (forms and two conditions only)** (critic, 2026-11-30): the owner kept Talents, discoveries and branches in the first version on the review form (https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3); slices let each land on its own.

## Risks

- Content volume for M3.5 grows → starter batches are small (A2); tests use fixtures; M3.5 writes the rest.
- Extra hits and conditions shorten fights (median 6 exchanges by the pacing sim, HANDOFF 2026-11-06) → S3 adds forms and conditions to `scripts/pacing_sim.py` and reports the new median; the owner's fight playtest decides any retune.
- Talent discounts stack with class discounts (Attuned, Still Centre, Channel and others at 20 %) → total discount caps at 50 % (A5).
- The narrator picks a foe element to suit itself → it is a story fact with no number; resists never zero a clean hit; foe tables replace it in M3.5.
- Mend makes healing free out of fights → once per skill per day out of fights, and Mend in fights costs the exchange.

## Design

**Data.** New files are canon under `world/data/` and land with `canon:` commits; the owner's approval of this spec covers the starter batches in A2.

- `skills.yaml` entries gain `form`. `Skill` (`world/schemas.py:54`) gains `form: Form`, where `Form` is a `Literal` of the ten form ids.
- `forms.yaml`: per form, `move` (`attack` for bolt and strike; `guard` for ward, wall and guard; `flee` for move; `cast` for sense, mend and bind; `none` for shape, which works only outside fights) and `purposes` it allows outside fights (A7).
- `sizes.yaml`: one row per rarity, Common to Divine: `extra_targets`, `ward_bonus`, `move_bonus`, `mend_percent`, `sense_bonus`, `condition_exchanges`; and `tier_step`: added per tier above 1 to `ward_bonus`, `move_bonus`, `mend_percent` and `sense_bonus` (A1).
- `conditions.yaml`: the four conditions with their effect kind, and `applied_by`: which affinities apply which condition on a clean hit or a clean Bind (`flame: burning`, `frost: held`, `storm: held`, `binding: held`, `light: blinded`, `mind: shaken`). Bind applies `held` whatever its affinity.
- `elements.yaml`: per affinity, `weak_to` and `resists` lists; `pairs`: `shatter` (burning + a frost hit: +1 hit, burning ends) and `conduct` (held + a storm hit: +1 hit).
- `backlash.yaml`: `lesser_band: 40`; rows by `roll - chance` in that band: 1 to 15 `hp_loss` (10 % max HP, never below 1 HP), 16 to 30 `strain` (-5 to the move's stat until rest), 31 to 40 `exhausted` (no pool regen in exchanges until rest); `flavour` text per affinity for the Ledger line. Every row is physical.
- `purposes.yaml`: `open` (Hard; Shape, Bolt, Strike), `mend` (Routine; Mend), `find` (Hard; Sense), `cross` (Hard; Shape, Move, Wall), `persuade` (Hard; Sense, Bind).
- `talents.yaml`: `id`, `name` (a suggestion), `rarity`, `kind`, `params`, `tags` (affinities, peoples, classes, origins), `facets` keyed by tier 2 to 7 (each sets `params` keys or adds a second `kind` with its params). Kinds (A4): `discount {form or affinity, percent}`, `extra_target {forms}`, `lingering {exchanges}`, `wounded_power {bonus}`, `first_cast_free {}`, `purpose_bonus {purpose, bonus}`.
- `discoveries.yaml`: `skill` (an id in `skills.yaml`), `needs: {affinity, form, uses}`, `uses` at least 5.
- `branches.yaml`: per named affinity, 2 to 3 branches: `id`, `name`, `favours` (a form), `modifier`: `size_up` (that form's skills of the affinity read sizes one rarity row up) or `adds_condition` (a condition its clean hits apply).

**Engine.**

- `engine/magic.py` (new): `form_effect`, `apply_condition`, `tick_conditions`, `hits_after_modifiers`, `roll_backlash`, `offer_talents`, `ensure_talent_offer`, `choose_talent`, `name_talent`, `talent_effects`, `count_use`, `maybe_offer_discovery`, `choose_discovery`, `offer_branches`, `choose_branch`.
- Hits on a foe, in order: `attack_hits` for the outcome → Opening's ambush multiplier (existing) → guard intent −1 unless the foe is `held` or `shaken` → element (weak +1; resists −1, never below 1 when the hit was at least 1 before it) → pair +1 → clamp to `hits_left`. The Bolt's extra target is the standing foe with the lowest id other than the target; it takes 1 hit on a clean outcome before guard, element and pair, then clamps.
- `FightMove.move` gains `cast`. A cast rolls `_fight_terms` like an attack on the target foe (Mend: Routine at the character's own tier, no target), spends no ambush, gains no Momentum, and every standing foe strikes; on a clean outcome it applies its form. `check_preview` reads the same terms, so odds and roll agree.
- `_end_exchange` runs `tick_conditions` (burning hits, then durations count down) before it computes `result`. A condition applied in an exchange affects that exchange's foe action, since foes act after the player.
- `_spend_skill` replaces its overspend roll with `roll_backlash` on the same `combat` stream and one d100 roll. `skill_spent` gains `affinity`, `form` and `move` (or `purpose`), and `clean` is recorded by the check that follows; `count_use` keys `affinity:form` on clean uses only.
- `Foe` gains `affinity: str | None`, `conditions: dict[str, int]` and `sense_bonus: int = 0`. `FoeArg` gains optional `affinity` (an id from `affinities.yaml`).
- `GameState` gains `talent`, `talent_name`, `talent_offers`, `talent_facets: list[int]`, `skill_uses: dict[str, int]`, `discovered_tiers: list[int]`, `discovery_offer: str | None`, `branch`, `branch_offers`, `strains: dict[str, int]`, `exhausted: bool`, `mends_on: dict[str, int]`, `persuaded_on: dict[str, int]`. Old saves fold to defaults. The SQLite schema (`storage/db.py`, `SCHEMA_VERSION`) is unchanged: events and model-JSON snapshots carry the new fields with defaults, and GAME-05 is met by the folds and J3's old-save test.
- `traits.bonuses` and `traits.skill_cost` add `talent_effects`, which work with no class trait (the Unwritten).
- New check-step tool `Cast` (`skill`, `purpose`, `target` 1 to 80 characters, `stat`, `challenge_tier`) outside fights. New event `disposition_changed`, ladder `hostile < wary < neutral < friendly`, one step up on a clean persuade.
- Player commands in `ui/cli/session.py` `choose`: `talent`, `talent_name` (one quoted argument), `discovery`, `branch`. `pantheon play` lists the same offers in its menu. `ensure_talent_offer` runs at the start of each session and `pantheon play` turn.
- Ledger lines, `session screen` and the Table page: Talent on the Character tab; conditions and foe element on the fight panel; discoveries, branches and backlash as Ledger lines. S2 and S3 start with a `ui-mockups` mock-up the owner approves.
- Prompt (`prompts/narrator.md` and `SCRIBE_PROMPT`): one sentence each on forms and the `cast` move, the `Cast` purposes, naming a foe's element in `start_fight`, and suggesting a Talent name in prose when a Talent is chosen.

**Assumptions** (become D-058 on approval; first guesses to tune in play):

- A1 Sizes. Common: extra 0, ward 10, move 10, mend 10, sense 5, conditions 1. Uncommon: extra 1, ward 15, move 15, mend 15, sense 10, conditions 2. Rare: extra 1, ward 20, move 20, mend 20, sense 10, conditions 2. Epic: extra 1, ward 25, move 25, mend 25, sense 15, conditions 3. Legendary to Divine: extra 2, ward 30, move 30, mend 30, sense 15, conditions 3. `tier_step` +5. Percent bonuses cap so `block_percent` never passes 100.
- A2 Starter canon batch, approved with this spec: 8 skills (Spark Bolt, Chain Lightning, Tideward, Mending Tide, Ember Brand (Flame Strike), Iron Guard, Quiet Word (Mind Sense), Binding Thread (Binding Bind)); 9 Talents covering the six kinds; 3 discoveries; branches for the six Attuned elements (Flame, Frost, Storm, Stone, Wind, Tide). The ids and numbers are in "Starter batch" below.
- A3 Talent offers: weight 1 + the number of tags shared with the character (the Unwritten: people and origin only), three distinct draws on the `world` stream; a Talent whose kind duplicates the class trait's effect (`excludes_trait`) is not offered.
- A4 Six Talent kinds, defined above. `foresight`, `convert` and `echo` from the first draft are cut: the first overlaps Studied Mark, the other two have no clean rule.
- A5 Discounts from class traits and Talents add up, capped at 50 %, rounded as `traits.skill_cost` rounds today (`engine/traits.py:34`).
- A6 A discovery needs at least 5 clean uses; counts never reset; one offer per tier, declined or not.
- A7 Out-of-fight purposes, difficulties and allowed forms as in `purposes.yaml` above; persuade once per NPC per day; Mend once per skill per day.
- A8 Backlash's lesser band is the 40 points above the injury chance; above 30 % overspent the band is cut short by 100, and at 50 % every roll is injury, as D-009 already implies.
- A9 Branch order: by summed clean uses of the branch's favoured form in that affinity, ties by branch id. The main affinity is the highest-ranked named affinity, ties by most clean uses, then id.
- A10 Facets: one per tier reached, Tier 2 to 7, recorded when `level_up` crosses into the tier. The Unwritten keep their base Talent: they have no level (G-38).
- A11 Talent names: 2 to 40 characters, letters, spaces, apostrophes and hyphens; not unique.
- A12 The Unwritten use shard skills by paying mana or stamina from the pools they have (`MaxMana = 2 × Intellect` at level 0), within their caps (D-056 (9)).

## Slices

### S1 Forms and sizes in fights, with `held`

- **Morgan tries:** a fight in session play with the starter skills: Chain Lightning hits a second foe, Tideward blocks on a failed roll, Binding Thread stops a blow.
- **Checks that fail now:** J1, J2, J4 (`held` only), J10.
- **Files:** `world/schemas.py`: `Form`, `Skill.form`, `FormRule`, `SizeRow`, condition schema; `world/loader.py`: move `skills` out of `_LATER_TABLES`, load `forms`, `sizes`, `conditions` (only `held` used yet), reference checks for form and affinity ids; `world/data/forms.yaml`, `sizes.yaml`, `conditions.yaml`, `skills.yaml` (starter 8, `canon:`); `engine/magic.py`: `form_effect`, `apply_condition`, `tick_conditions`, `hits_after_modifiers` (guard and Bolt only); `engine/tools.py`: `cast` move, `_fight_move` calls `form_effect`; `engine/combat.py`: `held` in `_blow_percent` and guard, tick before the victory test, summary words; `engine/state.py`: fold `form_applied`, `condition_applied`, `condition_ended`, `Foe.sense_bonus`; `tests/conftest.py` fixtures; tests.
- **Waits on:** M2d merged (D-057).

### S2 Talents

- **Mock-up:** https://claude.ai/artifact/BK28ksyKR21KiwxHwYWo6R (approval form https://claude.ai/artifact/Ra5Rw6WwnPptHH9U8RvTnR). Built 2026-12-01 (D-076).

- **Morgan tries:** a new character is offered three Talents, picks and names one; Ddraig's save gets an offer at the next turn.
- **Checks that fail now:** J3.
- **Files:** `world/data/talents.yaml` (starter 9, `canon:`); schema; `engine/magic.py` offers, choice, naming, facets, `talent_effects`; `engine/traits.py`: Talent effects in `bonuses` and `skill_cost`; `engine/progression.py`: facet in `level_up`; `engine/commands.py` and `engine/tools.py` `resolve_offer`: offer after class or Unwritten resolution; `ui/cli/session.py` and the `pantheon play` menu in `ui/cli/app.py`; screen JSON and the Character tab (mock-up first); tests.
- **Waits on:** S1.

### S3 Conditions and foe elements

- **Morgan tries:** a burning foe loses hits, a Frost Bolt shatters it, a blinded foe hits softer.
- **Checks that fail now:** J4 (burning, blinded, shaken), J5.
- **Files:** `conditions.yaml` (the other three), `elements.yaml`; `Foe.affinity`, `FoeArg.affinity`; `engine/magic.py` the full modifier order; `engine/combat.py` `_blow_percent`; fight panel (mock-up first); `scripts/pacing_sim.py`; tests.
- **Waits on:** S1.
- **Built 2026-12-01 (D-078):** mock-up https://claude.ai/artifact/EGuJ9cDuymXokq6hwczJHf, owner's form https://claude.ai/artifact/Mavg1523SJwtxXKsWikSKq (approved as recommended). A clean hit's condition lasts `hit_exchanges` (`conditions.yaml`; 2 for held, blinded and shaken, 1 for burning), which replaces "for 1 exchange" in the third-pass rule "Conditions from hits". Shatter needs burning still on at the next move (Long Hold or later content). Tests: `tests/engine/test_magic_conditions.py`.

### S4 Backlash

- **Morgan tries:** overspend a skill and read the backlash line.
- **Checks that fail now:** J6.
- **Files:** `backlash.yaml`; `engine/magic.py` `roll_backlash`; `engine/tools.py` `_spend_skill`; `engine/state.py` `strains`, `exhausted`, cleared on rest; `engine/combat.py` regen skips when exhausted; `world/power_tiers.md` Stats and pools, Overspending paragraph (`canon:`); tests.
- **Waits on:** S1.

### S5 Magic outside fights

- **Morgan tries:** persuade a wary NPC with Quiet Word; mend a wound between fights.
- **Checks that fail now:** J7.
- **Files:** `purposes.yaml`; `engine/tools.py` `Cast`, `_cast`; `engine/state.py` `disposition_changed`, `mends_on`, `persuaded_on` (keyed by `state.day`); prompt line; tests.
- **Waits on:** S1.

### S6 Discoveries

- **Morgan tries:** a scripted fight series where five clean Storm Walls bring the Cordon offer.
- **Checks that fail now:** J8.
- **Files:** `discoveries.yaml` (starter 3, `canon:`); `engine/magic.py` `count_use`, `maybe_offer_discovery`, `choose_discovery`; `engine/tools.py` `skill_resolved` after each skill's check; `ui/cli/session.py` `choose discovery`; tests.
- **Waits on:** S1.

### S7 Branches at Tier 2

- **Morgan tries:** a scripted character reaches level 11 and picks Thunder.
- **Checks that fail now:** J9.
- **Files:** `branches.yaml` (six elements, `canon:`); `engine/magic.py` branches; `engine/progression.py` `level_up` hook at level 11; `ui/cli/session.py` `choose branch`; `world/power_tiers.md` Affinities line on sub-affinities (`canon:`); tests.
- **Waits on:** S1 and S6 (it reads `skill_uses`).

## Verification

- Every push: `node .claude/master/sync.mjs --check && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`.
- End to end: after S3, a scripted session-play fight with the starter skills saved to `docs/playtests/` (the narrator loop changes), then the owner's own fight playtest.

## Open questions

- Do the A1 sizes and A2 starter names suit the owner, or should a short content form set them first? Decided (owner, 2026-11-30): first guesses; play tunes them. The owner wants a much wider variety later.
- Should the Elementalist's attunement stay separate from its Talent? Decided (owner, 2026-11-30): separate; an Elementalist is not offered elemental `discount` Talents.

## Findings from the checks (2026-11-30)

Paraphrase (about 20 unclear terms), critic (10 problems, 3 high) and zero-decision (open choices in every slice, 4 checks unobservable, 5 cross-slice needs). Outcomes:

- **Fixed:** Sense revealed nothing (now a lasting bonus); non-attack forms rode the attack move (new `cast` move); backlash always cost something and lacked state (miss band kept, `strains` and `exhausted` added, rest clears them); burning ticked after the victory test (now before); modifier order undefined (listed); resists could zero a hit (floor of 1); facets "level 11" against "each tier" (A10); six of nine Talent kinds undefined (six kinds, each with a rule); disposition had no event (`disposition_changed`); D-050/D-051 silent for `cast` (preview applies); J10 contradicted `challenge_tier` (reworded); discovery key and example mismatched, grindable (landed uses, 5 minimum, key `affinity:form`); `skill_spent` lacked form and move (payload extended); sizes only to Rare and rank-gated (all rarities, no rank gate); extra target hits undefined (1 hit, then modifiers); Ward pointless on Success (now acts on a failed roll); Wall, Shape and Move undefined (defined); `held` needed by S1's Bind but in S3 (moved to S1); S6 needlessly waited on S5 and S7 on evolutions (fixed; S7 hooks `level_up`); tests had no skills (fixtures in `tests/conftest.py`); Unwritten trait `None` (Talent effects work without a trait); terms undefined (Terms list); stacking discounts (A5).
- **Contested:** "no schema version change sits uneasily with GAME-05": saves are events plus model-JSON snapshots that take defaults (`engine/state.py` folds), and J3 tests the old save; the SQLite schema does not change.
- **Escalated to the owner:** the critic's simpler first version (forms and two conditions only); the owner's review answers kept Talents, discoveries and branches, so this spec keeps them unless the owner says otherwise.
- **Declined:** "no other character in the same save" in Goals was vacuous in single-player; removed.

## Build rules (settled after the second checks)

These settle every choice the second zero-decision and critic passes listed. Where they differ from text above, these win.

**Fights (S1 unless marked).**

- Every skill's `form` fixes its move: Bolt and Strike `attack`; Ward, Guard and Wall `guard`; Move `flee`; Sense, Mend and Bind `cast`; Shape is rejected in fights. A skill used with another move is rejected: "<skill> is a <form>; use <move>".
- Size row: `sizes.yaml` row for the character's current rarity of that skill (`state.skill_rarity`, else `Skill.rarity`), plus `tier_step` × (`state.tier` − 1). Caps: `block_percent` 100, `mend_percent` 50, `move_bonus` and `sense_bonus` 30.
- Bolt: on a clean outcome, `extra_targets` other standing foes in id order (lowest first) each take 1 hit, then guard, element and pair, then the clamp.
- Strike: on a clean outcome the target's guard intent does not reduce hits; from Uncommon, +1 hit, added after the ambush multiplier, clean outcomes only.
- Ward and Guard: `block_percent` becomes `min(100, table value + ward_bonus)` on every outcome; on Triumph and Success it is already 100.
- Wall: as Ward, and Success at cost blocks 100 like Success. On a clean outcome the wall stands one more exchange: `Fight.wall = ward_bonus`, and next exchange every blow's percent is cut by it after armour (floor 0), whatever the player's move; the following `exchange_ended` clears it (payload `wall: 0`).
- Move: `magic.bonuses` adds `move_bonus` to a flee check made with a Move skill.
- Sense: on a clean outcome `form_applied` carries `sense_bonus` and the fold sets `Foe.sense_bonus = max(current, it)` for the rest of the fight; `magic.bonuses` adds it to every check with that foe as target, casts included. A failed Sense does nothing.
- Mend: the check is Routine at the character's own tier; Triumph or Success heals `mend_percent`, Success at cost half of it, rounded down; rejected when HP is full.
- Bind: on a clean outcome applies `held` for the size row's `condition_exchanges`.
- `cast` and class traits: in `traits.bonuses` only Blood Up's low-HP bonus treats `cast` as an attack; the weapon bonus, Momentum, Opening, Studied Mark and the curse stay attack-only. `defence_stat` does not swap for `cast`. `_fight_terms` uses `Approach.OTHER` for `cast`. A trait activation (`trait: true`) with `cast` is rejected; Beast Form blocks it as it blocks any skill (`engine/tools.py:712`). `engine/combat.py` `move_terms` gains a `cast` branch: the target foe's threat difficulty and tier, or Routine at own tier for Mend. S1's files include `move_terms`.
- New `engine/magic.py` `bonuses(state, data, stat, skill, move, target)` returns Sense, Move, Talent and strain modifiers as (label, amount); `_check_request` adds it beside `traits.bonuses`, so `check_preview` shows it. S1 builds it with Sense; S2 adds Talents; S4 adds strain.
- Hit order: `attack_hits` → ambush multiplier → guard −1 floor 0 (skipped if Strike, `held` or `shaken`) → if hits ≥ 1: weak +1 or resists −1 floor 1 (S3) → if hits ≥ 1: pair +1 (S3) → clamp to `hits_left`. Pairs read the foe's conditions before this hit's conditions apply.
- Conditions: duration counts foe actions, starting with this exchange's (foes act after the player); `_end_exchange` first applies `burning` hits (S3), then counts every condition down, then tests for victory. The counts after the tick go in `exchange_ended`'s payload as `conditions: {foe_id: {condition: left}}`, and the fold sets them; a condition at 0 emits `condition_ended`. A foe that was `held` in the previous exchange cannot be held this exchange (no stun-lock). Re-applying any other condition keeps the longer count. In S1, `conditions.yaml` holds only `held` with `applied_by: {frost, storm, binding}`; S3 adds the rest.
- `foe_hit` gains optional `source` (`bolt` for an extra target, `burning`), `element` (`weak`, `resists` or absent) and `pair` (a pair id or absent); the fold ignores them. A pair's +1 is part of the same `foe_hit`, not a second event.
- `form_applied` payload: `form`, `skill`, `size` (the rarity row used, after any branch `size_up`), and per form `foe`, `extra`, `cancelled`, `block_percent`, `heal`.
- After each skill's check, a new event `skill_resolved` `{skill, affinity, form, move, clean}` (out of fights `move` is the purpose) is recorded; `count_use` folds clean ones into `skill_uses["affinity:form"]`. Skills whose data cost is 0 never count; a Surge-paid skill counts. `skill_resolved` is emitted after `resolve_exchange` (fights) or after the check (`Cast`), and the same function then calls `maybe_offer_discovery`. Martial skills (`affinity: None`) key as `martial:form`.
- `Skill.form` is optional in the schema so existing fixtures load; the loader rejects a canon skill without a form.
- Starter batch (A2) numbers: Common skills cost 5, Uncommon 8, in their pool; Mend and Bind have cooldown 2, the rest 0; ids are the names in snake case. The owner sees the list in S1's `canon:` commit.

**Talents (S2).** `Talent` schema: `id`, `name`, `rarity`, `kind`, `params: dict[str, str | int]`, `tags: list[str]`, `facets: dict[int, dict[str, str | int]]` (a facet sets params or adds `kind2` with its params), `excludes_trait: str | None`. The three-way weighted draw repeats `rng.roll("world", total weight)`, walking the weights in id order and removing each pick. An offer is open while `talent_offers` is non-empty; `ensure_talent_offer` runs at the start of `session turn` and of each `pantheon play` turn. `choose talent_name` takes the quoted name as its one `choice` argument. The `session screen` JSON gains `character.talent` `{name, rarity, rule}` and `fight.foes[].conditions`; J3 and J4 assert on those keys. The old-save test replays a fixture event list with no Talent events (`tests/fixtures/pre_talent_events.json`).

**Backlash (S4).** `backlash.yaml`: `lesser_band: 40`, `rows: [{id, from, to, ...}]` by `roll − chance`, `flavour: {affinity: text}`, `default_flavour`. `hp_loss` emits `effect_applied` damage `source: backlash`, never below 1 HP (it never Downs). `strain`: `strains[stat] -= 5`, applied by `magic.bonuses`, floor −15, cleared by a rest. `exhausted`: `exchange_ended` records 0 regen while it holds; a rest clears it.

**Outside fights (S5).** `purposes.yaml` holds the purpose list, each with a `Difficulty` name and allowed forms (`forms.yaml` holds no purposes). Persuade finds the NPC by exact name, ignoring case; a `friendly` NPC is rejected ("already friendly"). Daily limits key on `state.day`. The check's stakes read "<purpose>: <target>". `open`, `find` and `cross` only record `spell_worked`.

**Discoveries (S6).** "Once per tier" keys on `state.tier` at the offer. The skill is gained at rank 1 and needs rank 1 in its affinity, which the uses guarantee; class does not matter.

**Branches (S7).** The hook is `level_up` reaching level 11, which runs only after the Tier 2 Trial passes. `size_up` from Divine stays Divine. `adds_condition` lasts the size row's `condition_exchanges`. With no counted uses, branches are ordered by id. S7 needs S1 and S6 only.

**Second-pass outcomes.** Fixed: "landed" renamed *clean* and defined; Strike, Guard, Move effects; Sense as a stored bonus; trait mapping for `cast`; condition timing and stun-lock; hit order with guard; `skill_resolved` for counting; A8 wording; Unwritten facets; every builder choice listed by the zero-decision pass. Contested: none. Escalated: none new.

## Build rules, third pass (settled after the final zero-decision check)

Where these differ from text above, these win.

- **Conditions from hits.** A clean Bolt or Strike applies its affinity's condition from `applied_by` to the target only (not extra targets) for 1 exchange; Bind uses the size row's `condition_exchanges`. Ward, Guard, Wall, Sense and Mend apply none. `Fight` gains `held_last: list[str]`, set from `exchange_ended`'s payload `held_ended` (foes whose `held` reached 0 that exchange). Applying `held` to a foe in `held_last` does nothing and `form_applied` or the hit's `condition_applied` is replaced by `condition_resisted` `{foe, condition}`; the move's result says "f1 shakes off the hold". `held_last` resets at each `exchange_ended`.
- **Wall state.** `Fight` gains `wall: int = 0`, set by `form_applied` `{form: wall, standing}` and reset by `exchange_ended` `wall: 0` one exchange later.
- **Backlash events.** `backlash_rolled` `{skill, pool, stat, percent, chance, roll, row, amount}`: `stat` is the move's stat; `amount` is the HP lost for `hp_loss` (`ceil(max_hp × 10 / 100)`, capped at `hp − 1`), else 0. The fold applies `strain` (`strains[stat] −= 5`, floor −15) and `exhausted` from `row`; `hp_loss` also emits `effect_applied` damage `source: backlash`. Mend: Success at cost uses half the percent, rounded down; the heal is `ceil(max_hp × percent / 100)`, as items heal.
- **Talent kinds** (params, rule):
  - `discount {target, percent}`: `target` is a form id or an affinity id; matching skills cost less (A5).
  - `extra_target {forms, count}`: clean outcomes of these forms reach `count` more foes by the Bolt rule (for Bind, `held` also goes on them). Stacks with a Bolt's `extra_targets`.
  - `lingering {exchanges}`: every condition you apply lasts that many more exchanges.
  - `wounded_power {bonus}`: while HP is below half of max HP, +`bonus` to every check that uses a skill.
  - `first_cast_free {casts}`: the first `casts` skill uses of each fight cost 0 and cannot overspend. Not outside fights.
  - `purpose_bonus {purpose, bonus}`: +`bonus` to `Cast` checks with that purpose.
  - Params schema: `dict[str, str | int | list[str]]`. `excludes_trait` names a class id.
- **Talent growth.** A facet per tier 2 to 7 comes from a per-kind table in `talents.yaml` `growth`, not per Talent: `discount` percent +5 each tier; `wounded_power` and `purpose_bonus` bonus +5 each tier; `extra_target` count +1 at Tiers 2 and 4, and `check_bonus` +5 on its forms at Tiers 3, 5, 6, 7; `lingering` exchanges +1 at Tiers 2, 4, 6, and `check_bonus` +5 on Bind at Tiers 3, 5, 7; `first_cast_free` casts +1 at Tiers 2, 4, 6, and `check_bonus` +5 on free casts at Tiers 3, 5, 7. `check_bonus` goes through `magic.bonuses`. `talent_facet_gained` `{tier, params}` carries the params after the step.
- **Talent offer timing.** One rule: `ensure_talent_offer` runs at the start of each `session turn` and `pantheon play` turn, and offers when the character has a class or the `unwritten_path` flag, no Talent and no open offer. The class's skill offer (level 1, in the class command) draws on the `world` stream first; the Talent draw comes at the next turn. The old-save test needs no fixture file: it plays a new character to `choose class` with the J3 helpers, drops every `talent_*` event, and replays the rest.
- **Cast outside fights.** `Cast` has no difficulty field: the purpose sets it. Overspending is rejected outside fights. Out-of-fight casts set no cooldown; the daily limits replace it. Mend's `target` must be "self". A failed persuade or Mend still uses the day's attempt. The state fields are `persuaded_on: dict[str, int]` (NPC id → `state.day`) and `mends_on: dict[str, int]` (skill id → `state.day`), replacing `persuaded_today` and `mends_today`; an attempt is allowed when the stored day differs from `state.day`.
- **Skill offers start.** The starter skills carry `classes`, so `offer_skills` starts drawing from the `world` stream at levels 1, 3 and 5. Saves are events and do not change. A replay or seeded test whose expected values shift for that reason only is re-recorded in S1's commit, which names each one; no assertion is loosened.
- **Branches with no data.** If the main affinity has no branches, the next named affinity by A9's order that has branches is used; if none has, no offer. `adds_condition` takes `condition: <id>`.
- **Naming.** "NPC list" means the people in the prompt; `Cast` is the tool and `cast` the fight move.

## Starter batch (A2, approved with this spec)

**Skills** (`skills.yaml`; mana skills unless noted; ranks need the affinity at rank 1):

| id | affinity, form, rarity | cost, cooldown | classes |
|---|---|---|---|
| spark_bolt | Storm Bolt, Common | 5, 0 | elementalist, spellblade, wildblood |
| chain_lightning | Storm Bolt, Uncommon | 8, 0 | elementalist, wildblood |
| tideward | Tide Ward, Common | 5, 0 | elementalist, arcanist, cantor |
| mending_tide | Tide Mend, Common | 5, 2 | elementalist, wildblood, cantor |
| ember_brand | Flame Strike, Common | 5, 0 | spellblade, elementalist |
| iron_guard | none (martial) Guard, Common | stamina 5, 0 | sellsword, warden, fistsworn, reaver |
| quiet_word | Mind Sense, Common | 5, 0 | arcanist, cantor, seer, inquisitor |
| binding_thread | Binding Bind, Common | 5, 2 | arcanist, hexer |
| cordon | Storm Wall, Uncommon | 8, 0 | none (discovery only) |
| tidal_step | Tide Move, Uncommon | 8, 0 | none (discovery only) |
| searing_mark | Flame Sense, Uncommon | 8, 0 | none (discovery only) |

**Discoveries:** cordon needs `storm:bolt` 8 clean uses; tidal_step needs `tide:ward` 6; searing_mark needs `flame:strike` 6.

**Talents** (name is the suggestion; tags in brackets):

- ember_thrift, Ember Thrift, Common: `discount {target: flame, percent: 20}` [flame, humans, spellblade]; excludes elementalist.
- tide_thrift, Tide Thrift, Common: `discount {target: tide, percent: 20}` [tide, saltborn, cantor]; excludes elementalist.
- spare_motion, Spare Motion, Common: `discount {target: guard, percent: 20}` [stone, sellsword, warden, stonekin]; excludes fistsworn.
- forked_path, Forked Path, Uncommon: `extra_target {forms: [bolt], count: 1}` [storm, elementalist, ledger_clerk].
- long_hold, Long Hold, Uncommon: `lingering {exchanges: 1}` [binding, frost, arcanist, hexer].
- cornered_wolf, Cornered Wolf, Uncommon: `wounded_power {bonus: 10}` [beast, fenfolk, wildblood, reaver]; excludes reaver.
- opening_spark, Opening Spark, Uncommon: `first_cast_free {casts: 1}` [cutpurse, spellblade, toll_ferry_orphan].
- honest_tongue, Honest Tongue, Common: `purpose_bonus {purpose: persuade, bonus: 10}` [mind, cantor, humans, shrine_sweeper].
- far_eye, Far Eye, Common: `purpose_bonus {purpose: find, bonus: 10}` [wind, wayfinder, seer, ledger_clerk].

**Branches** (`favours`, modifier):

- Flame: wildfire (bolt, size_up); brand (strike, size_up).
- Frost: rime (bolt, size_up); glacier (ward, size_up).
- Storm: thunder (bolt, size_up); static (wall, size_up).
- Stone: quake (strike, adds_condition shaken); bulwark (ward, size_up).
- Wind: gale (move, size_up); squall (bolt, adds_condition blinded).
- Tide: undertow (bolt, adds_condition held); current (mend, size_up).

**Third-pass outcomes.** Fixed: all 17 findings of the final zero-decision check (Wall now lingers instead of repeating a clean guard; Talent kinds, growth and starter content written out; Sense and Move plumbing; trait mapping for `cast`; stun-lock state; conditions from hits; element and pair payloads; skill offer stream shift; `skill_resolved` timing; martial key; `Cast` limits and day keys; backlash payload and rounding; one Talent offer rule; Strike order; branch fallback; naming). Contested: none. Escalated: none.

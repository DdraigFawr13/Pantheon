# Magic: element + form skills, Talents, discovered skills, backlash

- **Status:** Draft
- **Planned in:** round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final plan (approved 2026-11-30) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14. **Decisions:** D-056 (this design), D-057 (build order), D-008 (mana stays), D-009 and D-015 (amended by D-056), D-045 (class traits), D-050 and D-051 (odds and previews).

**Terms.** *Form*: what a skill does (Bolt, Ward, Wall, Sense, Mend, Bind, Shape for spells; Strike, Guard, Move for martial skills). *Size*: how big the effect is, from the skill's rarity, scaled by tier. *Talent*: one rule per character that changes how their skills work. *Discovery*: a skill the character works out from their own use of skills. *Branch*: a personal sub-affinity chosen at Tier 2. *Condition*: a state on a foe that changes its shown intent. *Backlash*: the body's price for overspending a pool. *Scribe step* and *player command*: as in `docs/specs/m2c-story-tools.md`.

## Problem

The owner's words: magic has "nothing unique or special about any individual", and "I'd love for it to just have impact ... Spells should feel like they are actually doing something." Today a skill is a name, a pool cost and +5 per rank on a check (`world/power_tiers.md`, Skills; `engine/tools.py` `_skill_cost`, `_check_request`). The only thing a spell changes in a fight is the attack roll; nothing differs between two characters of the same class except stats, and no skill data exists yet (`world/loader.py:181`, skills arrive in M3.5), so every skill costs nothing in play. The owner wants a Talent that is "unique to the person and change[s] how they use spells and abilities".

## Goals

- Every skill has a form and a size, and its effect is something the engine applies and the player sees: an extra foe hit, a stronger block, healing, a foe's intent cancelled, a foe's next intent shown, a door opened. No skill is only +5 on a roll.
- Every character has a Talent no other character in the same save could have unless they picked the same one from the same three; it is picked from three the engine offers at awakening, named by the player, and gains a facet at each tier.
- Foes have elements: a weak foe takes one more hit, a resistant one one fewer, and two listed pairs combine.
- Four conditions act on foe intents, shown on the fight panel.
- Overspending rolls one backlash table; the permanent Injury keeps exactly D-009's odds.
- Spells work outside fights for five purposes with set difficulties and real state changes where the engine has state.
- A character discovers at most one skill per tier from their own use, and picks a branch of their main affinity at Tier 2.
- The engine owns every number (ENG-01, ENG-02); the narrator only names forms, purposes and targets in typed calls and describes results (NAR-04, GAME-03).

## Non-goals

- No push levels (cast levels 1 to 3), no changed ground as Terrain, no rituals, no full spell composition, no Ledger debt (D-056: after the first version).
- No skill content beyond the starter batch in S1: the M3.5 batches write the 200 to 250 Tier 1 skills (`docs/BUILD_PLAN.md:212`) in this shape.
- No Oath changes: Oaths wait for their own round (D-057).
- No allies or positions in fights (D-015): Ward and Wall act on the character and on foe intents only.
- The Ledger never offers, chooses or writes anything: offers come from the engine's data tables and are framed as the character's own discovery or the class's offer.
- No out-of-fight spell hides a deed from a record, disguises a tier or switches off another person's skills; persuasion never forces an Oath, consent or a sworn word (D-056 (7)).

## Journeys and checks

Each check is a new test named with its requirement or decision id, in `tests/engine/test_magic.py` unless another file is named. Every one fails at commit `863ce45`: no form, condition, talent, discovery, branch or backlash data or code exists (searched `grep -rniE "talent|backlash|\bforms?\b|condition" src/pantheon/engine/`: the only hits are Overcome Conditions, hooks' `due_condition` and Beast Form's `Fight.form`, which is unrelated; keep that name and call the new skill field `Skill.form`).

### J1 A Bolt that does more than roll (S1)

- **Given** a Tier 1 character with the starter skill `spark_bolt` (Storm, Bolt, Common) at rank 1, in a fight with two standard foes
- **When** the player attacks f1 with `skill: spark_bolt` and the roll is a Triumph
- **Then** `skill_spent` records mana, `foe_hit` records the hits from `attack_hits`, and `form_applied` records `{form: bolt, extra: []}`; with the Uncommon `chain_lightning` at rank 3 instead, a Success also records `foe_hit` for f2 (1 hit) with `{form: bolt, extra: ["f2"]}`. The fight summary names both foes. **Check:** `test_d056_bolt_extra_target_by_size`

### J2 Ward, Mend, Sense and Bind change the exchange (S1)

- **Given** a fight with one standard foe whose intent is "heavy"
- **When** the player guards with a Ward skill; heals with a Mend skill; uses a Sense skill; uses a Bind skill (each in its own test)
- **Then** Ward raises the guard's `block_percent` by the size's `ward_bonus`; Mend emits `effect_applied` heal of `mend_percent` of max HP; Sense emits `intent_revealed` with the foe's intent for the next exchange (drawn now, kept) and the Sense bonus applies to the next attack on that foe; Bind on a Success applies the `held` condition (J4). **Check:** `test_d056_ward_mend_sense_bind_effects`

### J3 A Talent of one's own (S2)

- **Given** a character who has just chosen a class after swearing (or resolved the Dual Offer as Unwritten), with `talents.yaml` holding at least 9 Talents
- **When** the turn ends
- **Then** `talent_offered` lists three distinct Talent ids, drawn on the `world` stream, weighted by tag matches with the character's named affinities, people, class and origin (the Unwritten: origin and people only); `session choose talent <id>` records `talent_chosen`; `session choose talent_name "<name>"` (2 to 40 characters, no digits) records `talent_named`; the sheet shows "Talent: <name> (<rarity>)" and its rule in plain words; a Talent whose rule is `discount` makes the matching skill cost less in `skill_spent`. An old save with no Talent gets the offer on load. At level 11, 21 and so on, `talent_facet_gained` adds the next facet. Rejected: picking a Talent not on offer, a second Talent, a name with digits. **Check:** `test_d056_talent_offer_pick_name_and_facet`; `test_d056_old_save_gets_a_talent_offer` (`tests/engine/test_replay.py`)

### J4 Conditions act on intents (S3)

- **Given** a foe with intent "heavy"
- **When** the character applies `held`, `burning`, `blinded` or `shaken` (each in its own test)
- **Then** `held`: the foe's next intent is skipped (no blow), then the condition ends; `burning`: at the end of each exchange for 2 exchanges the foe loses 1 hit (`foe_hit` with `source: burning`); `blinded`: the foe's blows deal half for 2 exchanges; `shaken`: the foe's guard intent no longer takes a hit off attacks for 2 exchanges. Each is a `condition_applied` and `condition_ended` event, and the fight panel shows the condition beside the foe's intent. **Check:** `test_d056_conditions_change_intents`

### J5 Weak, resistant and paired (S3)

- **Given** `start_fight` with a foe given `affinity: flame`, and `elements.yaml` listing flame weak to frost and tide, resistant to flame
- **When** a Frost Bolt hits it for 1, then a Flame Bolt hits it for 1
- **Then** the Frost hit counts 2 (`element: weak`), the Flame hit counts 0 (`element: resists`); a Frost hit on a `burning` foe triggers the pair `shatter`: +1 hit and `burning` ends. **Check:** `test_d056_weakness_resistance_and_pairs`

### J6 Backlash on overspending (S4)

- **Given** a character overspending a skill by 20 % of mana
- **When** the skill is used
- **Then** `backlash_rolled` records the d100 roll and the row; a roll at or under 40 (2 × 20, D-009's chance) gives the `injury` row and the existing `injure`; higher rolls give the lighter rows in `backlash.yaml` (HP loss, a stat penalty until rest, exhaustion until rest); the Ledger line uses the affinity's flavour text. Stamina overspending rolls the same table. `overspend_rolled` is no longer emitted for new events; old events still fold. **Check:** `test_d056_backlash_keeps_d009_injury_odds`; `test_d009_old_overspend_events_still_fold` (`tests/engine/test_replay.py`)

### J7 Magic outside fights (S5)

- **Given** no fight, a known NPC Tam who is `wary`, and a Mind skill of form Sense with purpose `persuade`
- **When** the narrator calls `cast` with `skill`, `purpose: persuade`, `target: "Tam"`, `challenge_tier: 1`
- **Then** the cost is spent, a check rolls at the difficulty `purposes.yaml` sets for that purpose, and on success `spell_worked` shifts Tam's disposition one step (wary to neutral); `mend` heals `mend_percent`; `open`, `find` and `cross` record `spell_worked` with the target for the narrator to describe. Rejected: a skill whose form `purposes.yaml` doesn't allow for the purpose, a target NPC not in `state.npcs` for persuade, a purpose not in the list. **Check:** `test_d056_cast_outside_fights`

### J8 A skill discovered by use (S6)

- **Given** `discoveries.yaml` has `cordon` needing three uses of Storm with form Wall or Bolt on a move `flee` blocked or an attack on a fleeing foe (A6 gives the shape)
- **When** the third matching `skill_spent` lands
- **Then** at the end of the turn `discovery_offered` lists `cordon`; `session choose discovery cordon` records `skill_gained` with `from_discovery: true`; a second discovery offer in the same tier is not made. Uses of skills with no pool cost never count. **Check:** `test_d056_discovery_after_repeated_use_once_per_tier`

### J9 A branch at Tier 2 (S7)

- **Given** a character who passes the Tier 2 Ascension Trial with Storm as their highest named affinity
- **When** the evolution is chosen
- **Then** `branch_offered` lists Storm's branches from `branches.yaml` (Thunder, Static, Gale), ordered by the forms the character used most; `session choose branch <id>` records `branch_chosen`; the branch's modifier applies to that affinity's skills. **Check:** `test_d056_branch_offer_and_effect`

### J10 The narrator never sets a magic number (all slices)

- **Given** the narrator's prompt and tools
- **Then** no tool takes a number for a magic effect: forms, purposes, conditions, Talents and branches are ids, and every amount comes from data. **Check:** `test_d056_magic_tools_take_no_effect_numbers` (`tests/narrator/`)

## Decisions

- Magic is tuned, not rebuilt: affinities, skills and mana stay (D-056, D-008).
- Overspending rolls one backlash table whose injury row keeps D-009's odds (D-056 amends D-009).
- Sub-affinities enter the first version as Tier 2 branches (D-056 amends D-015).
- Built after M2 S3 and M2d, before M3.5 (D-057).

## Alternatives rejected

- **Live spell composition from parts now**: the owner chose the light version now and full composition at higher tiers later; it would fail now because the narrator would propose spells the player never learned and every combination needs a price.
- **Favor per god in place of mana, vows, rift-glass fuel, rewriting the Ledger**: the owner rated them "Not for me" (round 1).
- **A body toll for the Unwritten's casting**: replaced by paying mana or stamina within their existing caps after the hidden-canon review (D-056 (9)).
- **Twenty backlash tables**: one table with affinity flavour text gives the same feel at one twentieth of the content.
- **The Ledger offering discoveries**: the offer comes from the engine's data and is the character's own discovery (D-056 (3)).
- **Conditions as plain bonuses**: foes do not roll (D-045), so a bonus would feel like the flat +X the owner dislikes; conditions act on shown intents instead.

## Risks

- Content volume for M3.5 grows: every skill needs a form, and Talents, discoveries and branches need tables → the slices ship with small starter sets (A2); M3.5 batches write the rest, each approved by the owner.
- Conditions and extra hits shorten fights (median 6 exchanges today, D-049) → `scripts/pacing_sim.py` gains forms and conditions in S3 and reports the new median; the owner's fight playtest decides any retune.
- A Talent of kind `foresight` overlaps the Inquisitor's Studied Mark → the offer excludes a Talent whose kind duplicates the class trait (A4).
- A narrator picks the wrong purpose to get an effect → purposes are checked against the skill's form in data; a wrong pair is rejected with the allowed list.

## Design

**Data (all new files are canon under `world/data/`, added with `canon:` commits; the owner's approval of this spec covers the starter batches listed in A2).**

- `skills.yaml` entries gain `form` (one of the ten forms) and keep `affinity`, `rarity`, `pool`, `cost`, `cooldown`. `Skill` in `world/schemas.py` gains `form: Form`.
- `forms.yaml`: per form, the move it rides (`bolt`, `strike`: attack; `ward`, `guard`: guard; `move`: flee; `wall`: guard that also cancels one foe's intent on a Success; `sense`, `mend`, `bind`, `shape`: an action exchange with its own check), and the purposes it allows outside fights.
- `sizes.yaml`: per rarity, `extra_targets` (Bolt), `ward_bonus` (percentage points), `mend_percent`, `sense_bonus`, `condition_exchanges`; per tier, a `tier_scale` adding to `mend_percent` and `condition_exchanges` (A1 has the numbers).
- `conditions.yaml`: `held`, `burning`, `blinded`, `shaken` with duration and effect kind; which affinities apply which condition on a Success (`flame: burning`, `frost: held`, `storm: held`, `light: blinded`, `mind: shaken`, `binding: held`, others none until M3.5).
- `elements.yaml`: per affinity `weak_to` and `resists`; `pairs`: `{condition, affinity, effect}` (`shatter`: burning + frost: +1 hit, burning ends; `conduct`: held + storm: +1 hit).
- `backlash.yaml`: rows in d100 order above the injury band: `hp_loss` (10 % max HP), `strain` (-5 to the skill's stat until rest), `exhausted` (no pool regen until rest); `flavour` per affinity; every row is physical.
- `purposes.yaml`: `open`, `mend`, `find`, `cross`, `persuade`, each with a difficulty and the forms allowed.
- `talents.yaml`: id, name suggestion, rarity, `kind` (`discount`, `extra_target`, `foresight`, `convert`, `lingering`, `wounded_power`, `first_cast_free`, `echo`, `purpose_bonus`), parameters, `tags` (affinities, peoples, classes, origins), `facets` by tier (each a parameter change or a second kind), `excludes_trait` (a class trait id it duplicates).
- `discoveries.yaml`: skill id, `needs`: `{affinity, forms, move or purpose, count}`.
- `branches.yaml`: per named affinity, 2 to 3 branches, each with a modifier (`form` it favours: +1 size step for that form, or a condition it adds).

**Engine.**

- `engine/magic.py` (new): `form_effect(sim, skill, move, target, outcome)` applies the size's effect after `resolve_exchange` resolves the hit, emitting `form_applied`; `apply_condition`, `tick_conditions` (called from `_end_exchange`); `element_factor(foe, affinity)`; `roll_backlash(sim, skill, percent)` replacing the body of `_spend_skill`'s overspend branch; `talent_rule(state, data)` read by `traits.bonuses` and `traits.skill_cost`; `offer_talents`, `choose_talent`, `name_talent`, `count_use`, `offer_discovery`, `offer_branches`, `choose_branch`.
- `Foe` gains `affinity: str | None` and `conditions: dict[str, int]` (exchanges left); `FoeArg` gains `affinity` (an id from `affinities.yaml`, optional).
- `GameState` gains `talent: str | None`, `talent_name: str | None`, `talent_offers: list[str]`, `skill_uses: dict[str, int]` (key `affinity:form:move`), `discovered_tiers: list[int]`, `discovery_offers: list[str]`, `branch: str | None`, `branch_offers: list[str]`. Old saves fold to defaults; no schema version change (snapshots are model JSON with defaults).
- Tools: `FightMove.skill` now applies the form; a new action move `cast_in_fight` is not needed: Sense, Mend, Bind and Shape ride `move: attack` with no hits when the form is not an attack form (A5). New scribe-or-check tool `cast` (outside fights only): `skill`, `purpose`, `target` (1 to 80 chars), `challenge_tier`. Player commands in `ui/cli/session.py` `choose`: `talent`, `talent_name`, `discovery`, `branch`.
- Ledger lines (`ledger_lines`) and `session screen`: Talent on the Character tab; conditions and foe element on the fight panel; discoveries and branches as Ledger lines. The Table page shows them (a mock-up first, `ui-mockups`, for S2 and S3).
- Prompt (`prompts/narrator.md`, `SCRIBE_PROMPT`): one sentence each on forms, purposes, foe affinity in `start_fight`, and that the narrator suggests a Talent name in prose when one is chosen.

**Assumptions** (become D-058 on approval):

- A1 Sizes: Common `extra_targets 0, ward_bonus 10, mend_percent 10, sense_bonus 5, condition_exchanges 1`; Uncommon at rank 3 or more `extra_targets 1`, `ward_bonus 15`, `mend_percent 15`, `sense_bonus 10`, `condition_exchanges 2`; Rare adds +5 to each percent and +1 exchange; `tier_scale`: +5 `mend_percent` and +1 `condition_exchanges` per tier above 1. First guesses to tune.
- A2 Starter batches (canon, owner-approved with this spec): 8 skills (one per spell form plus Strike and Guard) in Storm, Tide, Flame and Iron; 9 Talents (one per kind); 3 discoveries; branches for the six Attuned elements (Flame, Frost, Storm, Stone, Wind, Tide). M3.5 writes the rest.
- A3 Talent offers weight each Talent 1 + the number of tags it shares with the character; ties broken by the seeded draw.
- A4 A Talent with `excludes_trait` equal to the character's class trait is never offered.
- A5 Non-attack forms in a fight use the attack move's check (stat and skill bonus) against the target foe; on a Success they apply their effect instead of hits.
- A6 Discovery counting keys on `affinity:form:move` from `skill_spent` plus the move; out-of-fight casts key on `affinity:form:<purpose>`.
- A7 The Unwritten pay mana or stamina for shard skills like anyone else, limited by their caps (affinity rank 3, `world/power_tiers.md`, The Unwritten).

## Slices

### S1 Forms and sizes in fights

- **Morgan tries:** a fight in session play where Chain Lightning hits a second foe and a Ward blocks more.
- **Checks that fail now:** J1, J2, J10.
- **Files:** `world/schemas.py`: `Form`, `Skill.form`, `FormRule`, `SizeRow`; `world/data/forms.yaml`, `sizes.yaml`, `skills.yaml` (starter 8, `canon:`); `world/loader.py`: load `skills` (drop it from `_LATER_TABLES`), forms, sizes; `engine/magic.py`: `form_effect`; `engine/tools.py`: `_fight_move` calls it; `engine/combat.py`: summary words; `engine/state.py`: fold `form_applied`, `intent_revealed`; tests.
- **Waits on:** M2d merged (D-057).

### S2 Talents

- **Morgan tries:** a new character is offered three Talents, picks one and names it; Ddraig's save gets an offer on load.
- **Checks that fail now:** J3.
- **Files:** `world/data/talents.yaml` (starter 9); schema; `engine/magic.py` offer, choose, name, facet; `engine/traits.py`: Talent rules in `bonuses` and `skill_cost`; `engine/progression.py`: facet at level-up past a tier; `ui/cli/session.py`: `choose talent`, `choose talent_name`; screen JSON and the Table page's Character tab (mock-up first); tests.
- **Waits on:** S1.

### S3 Conditions and foe elements

- **Morgan tries:** a burning foe loses hits; a held foe skips its blow; a Frost Bolt shatters a burning foe.
- **Checks that fail now:** J4, J5.
- **Files:** `conditions.yaml`, `elements.yaml`; `Foe.affinity`, `Foe.conditions`, `FoeArg.affinity`; `engine/magic.py` conditions and elements; `engine/combat.py` `_blow_percent`, `_end_exchange`; fight panel (mock-up first); `scripts/pacing_sim.py`; tests.
- **Waits on:** S1.

### S4 Backlash

- **Morgan tries:** overspend a skill and see the backlash line.
- **Checks that fail now:** J6.
- **Files:** `backlash.yaml`; `engine/magic.py` `roll_backlash`; `engine/tools.py` `_spend_skill`; `world/power_tiers.md` Stats and pools paragraph (`canon:`); tests.
- **Waits on:** S1.

### S5 Magic outside fights

- **Morgan tries:** persuade a wary NPC with a Mind spell; mend a wound.
- **Checks that fail now:** J7.
- **Files:** `purposes.yaml`; `engine/tools.py` `Cast` and `_cast`; `engine/state.py` disposition fold; prompt line; tests.
- **Waits on:** S1.

### S6 Discoveries

- **Morgan tries:** use Storm walls three times and choose Cordon.
- **Checks that fail now:** J8.
- **Files:** `discoveries.yaml`; `engine/magic.py` `count_use`, `offer_discovery`; `ui/cli/session.py` `choose discovery`; tests.
- **Waits on:** S1, S5.

### S7 Branches at Tier 2

- **Morgan tries:** a scripted character passes the Tier 2 Trial and picks Thunder.
- **Checks that fail now:** J9.
- **Files:** `branches.yaml`; `engine/magic.py` branches; `engine/progression.py` `choose_evolution` hook; `ui/cli/session.py` `choose branch`; `world/power_tiers.md` Affinities line on sub-affinities (`canon:`); tests.
- **Waits on:** S1, S6.

## Verification

- Every push: `node .claude/master/sync.mjs --check && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov --cov-fail-under=90`.
- End to end: a scripted session-play fight with the starter skills, saved to `docs/playtests/` (narrator loop touched), and the owner's own fight playtest after S3.

## Open questions

- Do the A1 sizes and A2 starter batches suit the owner, or should a content form set them first?
- Should the existing Elementalist attunement (`choose attunement`) become the Talent for Elementalists, or stay separate? Proposed: separate.

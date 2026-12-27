# Skills rework: the workshop list, element effects, paths, insight, everyday skills, invented skills

> Insight (S5) was replaced on 2026-12-27 by skills that grow the way they are used: `docs/specs/skill-growth.md`, D-258.

- **Status:** Approved 2026-12-02 (form `skillspecok`, https://claude.ai/artifact/4yGiUsU5GaTZsXEuMwKyPw: "Approved, start building"; the owner agreed with all three calls: insight may pass rarity numbers under the engine's safety caps, a path survives evolution, up to 30 fight skills may stay story-only)
- **Planned in:** the skills workshop (https://claude.ai/artifact/NLfTThXo6mH5kQncMaPzK3, collection `skillws1`, three rounds, approved 2026-12-02 15:46Z) and the build form `skillspec1` (https://claude.ai/artifact/XcUdsheGnCEQUziV4yNkXu, answered 2026-12-02 15:58Z: every recommendation taken, paths tried first). **Decisions:** D-098; D-099.

**Terms.** Words this spec takes from the magic spec (`docs/specs/magic.md`, Terms) keep their meaning there: *form*, *size*, *clean outcome*, *condition*, *exchange*, *player command*, *check step* and *scribe step*. New ones:
- *Signature*: one of an element's three effects in `docs/specs/skills-rework/elements.yaml` (Burn, Chill, Slip...).
- *Effect kind*: one engine rule a signature is built from (list in Design). A kind is code; a signature is data.
- *Path*: one of a class's three sub-paths (`paths.yaml`), picked at level 5.
- *Insight*: a per-skill level (0 and up) earned from that skill's clean uses; it raises the skill's effect numbers.
- *Speciality*: one of the 48 everyday skills, under one of the 10 categories in `world/data/everyday_skills.yaml`.
- *Invented skill*: a skill the narrator makes during play from existing forms and signatures, checked by the engine and saved with the character.

## Problem

The owner's words: "all the elements had similar skills like 10 block or 10 heal or 10 flee ... Make the elements more unique like what would this affinity do actually. Also classes should have class unique skills ... Classes should have at least 3 sort of sub paths that guide the direction of their specific style." And from `skillspec1`: "Picking skills and classes and sub classes should make the game feel different and more like what I am looking for." Skills should also "grow stronger as someone uses them more and gains insight into how they work so I don't want these numbers to be a hard limit."

Today a skill is an element, a form and a size by rarity (`world/data/skills.yaml`, `world/data/sizes.yaml`, `engine/magic.py` `size_of`). Two Ward skills of different elements block the same way; only four conditions differ by element (`world/data/conditions.yaml`). Classes share most skills, there are no sub-paths, and a skill's numbers never change except by rank (+5 a rank on checks) and rarity.

## Goals

- The workshop's 466 Tier 1 skills are canon in `world/data/skills.yaml` with their approved names, classes, forms and effect text; Chorus Wall is cut (kept by anyone who has it, offered to nobody).
- At level 5 a character picks one of their class's three paths; from then on, its two skills can appear in their skill offers and no other path's can.
- Every element skill's fight effect is built from its element's signatures, so the 19 elements play differently: Water slips past blows, Stone holds ground, a Flame Ward burns the attacker.
- Each skill earns insight from its own clean uses, and each insight level makes its effect larger in its element's way (Burn 1 to Burn 2, a Chill one exchange longer, one more target).
- The 48 everyday skills exist as specialities: trainable, shown on the sheet, adding +5 a rank to checks they fit.
- The narrator can invent a skill in play from an element's forms and signatures; the engine checks it and offers it to the player like a discovery, and it is listed for a later `canon:` PR.
- A balance script runs every class through set fights and prints win rate, exchanges and resources left, so skill numbers can be tuned.

## Non-goals

- Skills above Uncommon. Rare and higher skills, with bigger effects, come with each tier's skill lists (BUILD_PLAN M3.5 item 10), from shards and from rank-5 evolution; this spec only makes sure effect kinds and insight scale with rarity and tier.
- Changing rank, its tier caps or training costs (`world/power_tiers.md` Skills; D-065 (8)). Insight is separate from rank.
- New screens. Choices use the existing choice groups (`session status`, the `pantheon play` menu, the Table page), as branches and discoveries do.
- Retuning foes, XP or loot. The balance script reports; changes to numbers go to the owner on a form.
- Replacing the 10 everyday categories. Traits, Origins, titles and gifts keep naming them.

## Journeys and checks

### J1 The renamed list on the sheet

- **Given** a save whose character holds `tideward` and `chorus_wall`
- **When** it loads after S1
- **Then** the sheet shows "Ebb" with its new effect text (`fx`) and "Chorus Wall", and no new skill offer ever lists `chorus_wall`. **Check:** `tests/test_skills_rework_s1.py::test_j1_renamed_and_cut`.

### J2 Picking a path

- **Given** a Hexer at level 4 with enough XP to level
- **When** they level to 5
- **Then** a path offer lists Threadbinder and the Hexer's other two paths; after `session choose path threadbinder`, the next skill offer may hold Poppet or Return to Sender and never another path's skill. A save already past level 5 gets the offer at its next turn's start. **Check:** `tests/test_skills_rework_s2.py::test_j2_path_offer_and_gated_picks`, `test_j2_old_save_offered`.

### J3 Elements play differently

- **Given** a fight against one standard foe, same seed, same roll results
- **When** the character casts a Common Flame Ward (`ember_mantle`), then in a second run the Common Water Move Ebb (`tideward`)
- **Then** Ember Mantle's skill row has `effects: [flame_burn]` and the foe whose blow lands gets `burning`; Ebb has `effects: [tide_slip]` and the next 2 blows are blocked in full. The fight panel and the Ledger name the effect. (Assumption for the test: the S3 mapping gives these skills these signatures; their approved `fx` says so.) **Check:** `tests/test_skills_rework_s3.py::test_j3_flame_ward_vs_water_ward`.

### J4 Insight grows a skill

- **Given** a character with `ember_brand` at insight 0
- **When** they make 10 clean uses of it
- **Then** a Ledger line says Ember Brand reached insight 1, the sheet shows it, and its clean hits now put `burning` on the target for 2 exchanges, not 1. **Check:** `tests/test_skills_rework_s5.py::test_j4_insight_raises_burn`.

### J5 Everyday skills count

- **Given** a character with rank 1 Fishing (a Survival speciality)
- **When** the narrator requests a Survival check with `speciality: fishing`
- **Then** the chance is 5 higher than the same check without `speciality` (Survival's own rank counts either way), and the check event records the speciality. **Check:** `tests/test_skills_rework_s6.py::test_j5_speciality_bonus`.

### J6 An invented skill

- **Given** a Gravewalker in a story moment with no fitting skill
- **When** the narrator calls `invent_skill` with a Spirit Ward skill built from `spirit_ancestor`
- **Then** the engine accepts it, the player sees it offered like a discovery, taking it gives rank 1, and `pantheon session invented` lists it with its full definition for a `canon:` PR. An invented skill with another element's signature, with 3 effects, for an affinity the character lacks, or with a duplicate name is rejected. **Check:** `tests/test_skills_rework_s7.py::test_j6_invent_offer_take`, `test_j6_rejections`.

### J7 Balance report

- **Given** the merged rework
- **When** `uv run python scripts/balance_sim.py --runs 200`
- **Then** it prints one row per class per scenario (win rate, mean exchanges, mean HP, mana and stamina left) and writes the same as Markdown to `docs/playtests/balance-<date>.md`. **Check:** `tests/test_balance_sim.py::test_j7_report_rows` (runs 2 seeds, 1 class, 1 scenario).

## Decisions

- Each element's 3 signatures are engine rules built from a closed list of effect kinds; every element skill uses its element's signatures (`skillspec1` effects).
- A path is picked at level 5 from the class's three; its skills join later offers (`skillspec1` path_when).
- The 48 everyday skills are specialities under the 10 categories, +5 a rank on checks they fit (`skillspec1` everyday).
- Invented skills: in play from existing forms and signatures, engine-checked, saved with the character, later added in a `canon:` PR (`skillspec1` invent; D-098 (2)).
- A cut skill stays on sheets that hold it; nobody new gets it (`skillspec1` cut_owned).
- Skills grow by insight from clean uses; the starting numbers are a floor (`skillspec1` grow; owner, 2026-12-02 15:48Z).
- Build order puts paths second, after the canon list (`skillspec1` first_try).

## Alternatives rejected

- **Effects as story text only**: rejected in `skillspec1`. Fights would still play the same, the owner's first complaint.
- **A custom rule per skill**: rejected in `skillspec1`; 466 special cases break GAME-04 (content is data).
- **Paths at level 1**: rejected; too much to choose at creation. **Paths at level 10 instead of evolution**: rejected; it would need the evolution tree redone (`world/power_tiers.md` Evolution).
- **Paths as a fourth kind of branch**: rejected. Branches are per affinity at level 11 and change size rows (`engine/branches.py`); paths are per class and gate offers. Merging them would change D-077.
- **Replacing the 10 categories with 48**: rejected; every trait, Origin skill, title and gift that names a category would need remapping (D-064, D-065 (2)).
- **Uses raise rank**: rejected in `skillspec1`; rank is tied to tier caps and training (D-065 (8)), which set the pace to Tier 2 (D-014).
- **Narrator grants invented skills directly**: rejected; it would let prose hand out power (ENG-01, GAME-03). The player takes or declines, as with discoveries (D-075).

## Risks

- **Effect text that fits no kind.** Shape and Sense skills have no fight effect by design; some fight-form `fx` lines will not match a signature. → S4 lists them in `story-only.md` (at most 30) for the owner; they keep the old `applied_by` rule.
- **Balance.** 57 signatures and insight on top of sizes may make some skills far stronger. → First-guess numbers, the J7 report before the owner's next playtest, numbers in data only.
- **Test time.** The full pytest run is near 60 s (AGENTS.md). → New tests use the smallest fights; the balance sim is not in pytest beyond J7's tiny run.
- **Old saves.** Renames keep ids, so saves stay valid. Removing a skill would break them, so nothing is removed: the cut is a flag.
- **Narrator overreach with invented skills.** → The engine checks form, element, rarity and signature; one open invented offer at a time; the owner sees every one in the list.

## Design

### Data (all in `world/data/`, loaded by `src/pantheon/world/schemas.py` and the loader)

- `skills.yaml`, `Skill` gains:
  - `effects: tuple[str, ...] = ()`: 0 to 2 signature ids from `effects.yaml`, all of the skill's own affinity. Martial skills (no affinity) may take one own effect whose affinity is `martial` (D-112; until then they took none).
  - A Move skill with effects and no `sure_flee` is a step (D-112): it needs no roll, the character stays in the fight, and its effects fire.
  - `fx: str = ""`: the approved effect text, shown on the sheet and to the narrator. `blurb` stays as flavour.
  - `path: str | None = None`: a path id from `classes.yaml`; such a skill is offered only to a character on that path.
  - `cut: bool = False`: never offered, never taught by a shard or a discovery; kept if held.
  The loader rejects: an `effects` id of another affinity; an unknown `path`; a `path` skill whose `classes` is not exactly `[that path's class]`; a path with other than 2 skills; a cut skill in `discoveries.yaml`.
- `classes.yaml`: each base class gains `paths: [{id, name, style}]`, exactly 3, from `docs/specs/skills-rework/paths.yaml`. An evolution uses its base class's paths, and the character keeps the path they chose (assumption).
- `effects.yaml` (new): `docs/specs/skills-rework/effects.yaml` as drafted: 57 rows `{id, affinity, name, kind, params, grows}`.
- `conditions.yaml`: new rows (no `applied_by`; only signatures apply them):
  - `chilled`, new effect `slowed`: its blow percent is cut by 5, and checks against it get +10.
  - `prone`, effect `half_blow`.
  - `bleeding`, effect `lose_hit`.
  - `frightened`, effect `no_blow`.
  - `confused`, new effect `strays`: 1 in 2 its blow is lost, rolled on the `world` stream.
  - `cursed` and `withered`, new effect `weakened`: its blow percent is cut by 5, and checks against it get +5.
  - `lulled`, effect `no_blow`; it ends when the foe takes a hit.
  - `sundered`, effect `no_guard`.
  - `disarmed`, effect `half_blow`.
- `Condition.effect` in `world/schemas.py:162` gains `slowed`, `strays` and `weakened`. Two `half_blow` conditions halve the blow once: `_blow_percent` already tests whether the foe has the effect at all. Every `held`, whatever applies it, respects `held_last` (`magic.py:185`). Foes strike only the character, so no effect redirects a blow between foes.
- `insight.yaml` (new): `first: 10` and `step: 10`. Insight level n needs 10 × n × (n + 1) / 2 clean uses in total: 10, 30, 60, 100. `cap_per_tier: 2` sets the highest level at tier + 2 (Tier 1: 3, Tier 2: 4).
- `specialities.yaml` (new): the 48 rows of `docs/specs/skills-rework/specialities.yaml` `{id, name, group, category, covers}`. The loader rejects a category not in `everyday_skills.yaml`, and an id that clashes with a skill, a category or another speciality.

### Sizing

A signature's `params` are for a Common skill. Each rarity row above Common (`Rarity` order in `world/schemas.py`) adds its `grows` once, and so does each insight level. An Uncommon skill at insight 1 therefore adds `grows` twice. `exchanges: fight` lasts the fight, and `exchanges: scene` lasts until the scene ends. The engine's existing hard caps stay: block 100 %, mend 50 %, move and sense 30 (`engine/magic.py` `_CAPS`). Otherwise insight may take a skill past its rarity's numbers. The owner said the starting numbers are a floor, not a limit.

### Effect kinds (`src/pantheon/engine/effects.py`, new)

`effects.py` holds one function per kind. They are called from the places magic already hooks into fights: where `engine/combat.py` calls `hit_conditions` (`combat.py:425`) and `rider_effect` (`combat.py:519`), the block step, the exchange-end tick (`magic.tick_conditions`), and the preview in `ui/cli/words.py` (`words.py:78`, `:125`), which must show the same result (GAME-02).

- **The old rule retires.** A skill with `effects` no longer puts its affinity's `applied_by` condition on hits (`magic.hit_conditions`, `magic.py:209`): its signatures replace that rule. A skill with no `effects` keeps the old rule. Branch `adds_condition` (D-077) and Talents that borrow an element (`second_element`, `turncoat`, D-079) keep working as today, on top of the skill's own signatures. Signatures come only from the skill's own `effects`, never from a borrowed element.
- **When signatures fire.**
  - Bolt and Strike: on a clean hit, on the target.
  - Ward, Guard and Wall: when cast, on the character, for their `exchanges` or their next blows. `retaliate` acts when a foe's blow lands on the character.
  - Move: when cast.
  - Mend: when it heals.
  - Bind: on its target when it holds.
  - Sense and Shape: no fight effect. Out of fights they work as today (`purposes.yaml`, D-073).
- **New state.** `Fight` keeps `self_effects: list[{effect, left}]` for timed effects on the character (slip blows left, bonus exchanges left, regrow, retaliate, tether) and a `sustain_used` flag (separate from `stands_used`, D-084: an Unfallen save is tried first, then `sustain`). Foe conditions use the existing per-foe condition map.

| Kind | Does | Params |
|---|---|---|
| `condition` | puts `condition` on the target (or on the striking foe, from a Ward) for `exchanges`; skipped unless `when` holds | `condition`, `exchanges`, `when` |
| `extra_hit` | +`hits` hits on a clean hit when `when` holds (`{}`: always), added in `hits_after_modifiers` after the element steps | `hits`, `when` |
| `ignore_guard` | this attack ignores the foe's guard intent, as a Strike already does (`combat.py:399`, `words.py:68`) | none |
| `slip` | the blows of the next `blows` exchanges are blocked in full (the engine sums all foes' blows into one each exchange, `combat.py:525`) | `blows` |
| `retaliate` | for `exchanges`, each foe whose blow percent was above 0 after every cut loses `hits` hits at the exchange's end | `hits`, `exchanges` |
| `drain` | heal `percent` % of max HP for each hit dealt, when `when` holds | `percent`, `when` |
| `regrow` | heal `percent` % of max HP at each exchange's end for `exchanges` | `percent`, `exchanges` |
| `sustain` | once a fight, a blow that would Down the character leaves 1 HP | none |
| `cleanse` | end `count` backlash costs now: one stat's strain, or exhaustion (`state.py:208`) | `count` |
| `bonus` | for `exchanges`: `attack` adds `amount` to the character's attack checks; `defence` cuts each blow's percent by `amount` (after armour, like a Wall); `mend` adds `amount` to Mend percent; `check` adds `amount` to narrator checks (`exchanges: scene` lasts until the next `advance_time`); an `attack` or `check` bonus of 1 exchange lasts through the next exchange, since this one's roll is already made (D-159) | `stat`, `amount`, `exchanges` |
| `extra_move` | the character takes a second move this exchange, before the foes' blows; it costs and rolls as a normal move | none |
| `spread` | if the target has `condition`, `foes` more foes get it for the same length | `condition`, `foes` |
| `chain` | the hit also lands on `foes` more foes that have any condition | `foes` |
| `tether` | for the fight, each exchange in which the character loses HP, the target loses `hits` hits | `hits` |
| `blood_price` | the cost is paid in HP (the same number) instead of mana, rejected unless HP is above the cost; +`hits` hits on a clean hit | `hits` |
| `sure_flee` | a Move with this signature flees without a check (in the flee move in `combat.py`) | none |
| `story` | no fight rule | none |

A `condition` from a Ward, Guard or Wall goes on every foe whose blow percent was above 0 that exchange. `extra_hit` acts on the primary target only, not Bolt extras or carried hits. The check bonus of `slowed` and `weakened` is computed from the foe's conditions when a check is made (not stored in `sense_bonus`), adds to it, shows as its own line, and ends with the condition. `extra_move`: after the first move resolves, `Fight.extra_move` is set and the exchange's blows wait; the next `fight_move` call is the second move, then blows resolve. `sure_flee`: the flee move skips its roll and resolves as a Triumph. `cleanse` ends exhaustion first, then the largest strain. `self_effects` tick down at each exchange's end; `scene` bonuses end at the next `_advance_time` (`tools.py:743`). `spread` and `chain` pick standing foes in fight order, skipping the target. `when` tests: `target_has: <condition>`, `target_guarding: true`, `foe_element: [...]` (foe elements, D-078). Every effect writes one Ledger line and one fight-panel tag, such as "Burn (1) on the bandit" or "Slip: 2 blows".

### Paths (`src/pantheon/engine/paths.py`, new; shaped like `engine/branches.py`)

- `offer_paths(sim)`: runs when `level_up` sets level 5 (exactly 5, once in a life; called before `offer_skills`, `progression.py:244`), and from `offer_missed_picks` for saves at level 5 or higher. It acts only when `state.path is None`, no path offer is open, and the class has paths. It emits `path_offered {class, options}` with the 3 ids in `classes.yaml` order. If a skill offer comes at the same level, the path offer comes first, so the level-5 skill offer can already hold path skills.
- `choose_path(sim, choice)`: the player command `session choose path <id>`. It emits `path_chosen {path}`. The choice is for life, with no decline (as D-077 (2)). The rejection text is `choose a or b or c`, as in `choose_branch`.
- `progression._offer_class_skills` (`progression.py:92`): its class test (`state.class_id in s.classes`, `progression.py:97`) changes to `_class_ids(state, data) & set(s.classes)`, matching `missed_skill_offers` (`progression.py:65`), so an evolved character still gets their base class's and path's skills. A skill with a `path` is in the pool only when that path is `state.path`. A `cut` skill never is. S1 adds the `cut` filter and a "no path skill until S2" filter, so J1 holds before paths exist.
- `GameState` gains `path: str | None = None` and `path_offers: list[str]`. The fold sets `path_offers` on `path_offered` and clears it on `path_chosen`. Old saves load with no path and get the offer through `offer_missed_picks`.

### Insight (`engine/magic.py` `count_use`, `engine/state.py`)

- `GameState` gains `insight: dict[str, int]` and `skill_clean_uses: dict[str, int]`, both by skill id. The existing `skill_uses` by affinity:form stays for discoveries.
- What counts is what `count_use` already counts (`magic.py:346`): a fight move or an out-of-fight cast of a skill with a pool and a form. A narrator `request_check` naming a skill does not count (D-075 (2)). The fold adds 1 to `skill_clean_uses[skill]` on a clean `skill_resolved`.
- After that, `count_use` emits `insight_gained {skill, level}` while the count has reached the next level's total and the level is under the tier cap. Uses keep counting while the level is capped. The first clean use after a tier rise grants every level the count already reached.
- Effects read insight through Sizing. A skill with no fight effect (Sense, Shape, or `effects: []`) adds +5 × insight to its out-of-fight cast checks, in `magic.bonuses` (`magic.py:56`).
- The sheet shows "Insight N".

### Specialities (`engine/tools.py` `_check_request` and `_train`)

- `GameState` gains `specialities: dict[str, int]` (id to rank). Specialities are not `Skill` rows and never appear in class offers.
- `request_check` gains an optional field `speciality` (the same key in the check event). It must belong to the check's `category`, or the check is rejected; it may be named when the category's own rank is 0. The chance adds 5 × the speciality's rank on top of the category's own rank: the owner chose "adds +5 a rank on checks it fits". The check event records the speciality.
- The rank cap is the tier cap for skills (`progression.skill_rank_cap` with no affinity). `_train` (`tools.py:1085`) gets a third branch after held skills and everyday categories (`tools.py:1094`): it accepts a speciality id with D-065 (8) costs unchanged. It goes from nothing to rank 1 like an everyday skill.
- The narrator prompt lists the character's specialities with their category. The sheet groups them under their category.

### Invented skills (`engine/tools.py`, `engine/magic.py`)

- The scribe-step tool `invent_skill {name, affinity, form, effects, fx, blurb}`. The engine checks:
  - the character has the affinity at rank 1 or more;
  - the form is one of the 10;
  - there are 1 or 2 effects, all of that affinity;
  - the name and the derived id (snake case of the name) are unique against `data.skills` and `state.invented`;
  - no other invented or discovery offer is open.
  The engine sets the rarity: Common at Tier 1, Uncommon from Tier 2 on, until higher-tier lists set their own cap. Its `classes` is empty. It also sets the pool (stamina for Strike, Guard and Move; else mana), the cost (Common 5, Uncommon 8) and the cooldown (2 for Mend and Bind), from the rules in the `skills.yaml` header.
- When the tool is accepted, the engine emits `skill_invented {skill: <full Skill fields>}`. The fold stores it in `state.invented: dict[str, Skill]`, so the save carries the whole definition (GAME-05). The engine then emits `discovery_offered` for it (it uses the discovery slot, `state.discovery_offer`, but does not count as a discovery), and the player takes or declines it with `session choose discovery`. A declined invented skill stays in `state.invented`, listed in `state.invented_declined`, and is never offered again. The discovery offer, `skill_gained` and `_train` resolve it through the same lookup.
- One lookup, `skill_data` (`engine/traits.py:32`), gains a `state` argument and resolves an id from `data.skills`, then from `state.invented`. Every place that reads a held skill's data goes through it: cost, `size_of`, effects, offers, the sheet and the prompt. When a later `canon:` PR adds an invented skill to `skills.yaml` under the same id, the data row wins on load, and the invented entry is ignored.
- `pantheon session invented` prints each invented skill as one `skills.yaml` line, with the turn it was invented in, for the `canon:` PR.

### Balance script (`scripts/balance_sim.py`, new)

- For each base class and each of its 3 paths, the script builds a fresh level-5 character with these loadouts:
  - the class affinity at rank 1 (the Elementalist attunes Flame);
  - the class's 2 own skills (`classes: [that class]`, no path);
  - that path's 2 skills.
  Each loadout runs each scenario `--runs` times, with seeds 1 to N, through the engine's own fight functions (GAME-02).
- Moves follow a fixed policy. Under 40 % HP, use a Mend if one is held and the pool allows. When the foe shows the `heavy` intent, use a Ward, Guard or Wall if held. Otherwise, use the first attack-form skill (Bolt or Strike) in id order that the pool allows. Otherwise, make a plain attack. The policy is printed at the top of the report.
- Scenarios:
  - one `standard` foe;
  - three `minion` foes;
  - one `elite` foe;
  - one `elite` foe of each of the 6 basic elements (`world/data/elements.yaml`).
  Threats come from `world/data/combat.yaml`.
- The report prints, per class, path and scenario: win rate, mean exchanges, and mean HP, mana and stamina left. It writes the same as Markdown to `docs/playtests/balance-<YYYY-MM-DD>.md`, with the date passed as `--date` (the script reads no clock, GAME-01). It is not in CI; run it on demand.

## Slices

Every slice that changes rules or state bumps `RULES_VERSION` (`engine/version.py:3`) to the next `2026.12.N` and records its assumptions in DECISIONS as "Assumed". S2, S5, S6 and S7 all add `GameState` fields (`engine/state.py`), so run them one after another, not in parallel.

### S1 The approved list in canon

- **Morgan tries:** open the Table page's sheet; see the new names and effect text on your character's skills.
- **Checks that fail now:**
  - J1;
  - `test_s1_every_workshop_skill_loaded`: the 466 ids, with names, forms, classes, `path` and `cut` as in `docs/specs/skills-rework/skills.yaml`;
  - `test_s1_paths_three_per_class_two_skills_each`;
  - `test_s1_no_path_skill_offered_before_paths`.
- **Files:**
  - `world/data/skills.yaml` (`canon:`): every row of the export, mapped as `name`, `affinity`, `form`, `rarity`, `classes`, `path`, `fx`, `cut`, and `blurb` where present; `was` and `new` are not copied. Existing rows keep their id, pool, cost and cooldown. New rows take them from the header rules: Martial skills use stamina, the rest mana; Common costs 5 and Uncommon 8; Mend and Bind cool down for 2. A Martial row's form (Strike, Guard or Move) keeps stamina, whatever its class.
  - `world/data/classes.yaml` (`canon:`): `paths`.
  - `world/schemas.py` and the loader: the new fields and checks.
  - `engine/progression.py`: the `cut` filter, the `_class_ids` fix, and the pre-S2 path filter.
  - Screen data and `session status`: show `fx` under each skill.
  - `world/power_tiers.md` (`canon:`): one paragraph in Skills on paths, insight, specialities and invented skills.
- **Waits on:** none.

### S2 Paths

- **Morgan tries:** with a character at level 4, level up, pick a path on the Table page, and see your next skill offer.
- **Checks that fail now:** J2; `test_s2_evolved_character_keeps_path_skills`.
- **Files:**
  - `engine/paths.py`;
  - `engine/progression.py`: the path filter replaces S1's;
  - `engine/state.py`;
  - `engine/version.py`;
  - `ui/cli/session.py`: `choose path`;
  - the choice group in screen data, beside branch offers;
  - `prompts/narrator.md`: one line naming the path and its style.
- **Waits on:** S1.

### S3 Effect kinds, part 1, and the six basic elements

- **Morgan tries:** a fight with a Flame skill and a Water skill; the Ledger says what each did.
- **Checks that fail now:**
  - J3;
  - `tests/test_effects.py`: one test each for `condition`, `extra_hit`, `ignore_guard`, `slip`, `retaliate`, `bonus`, `spread`, `chain`, `extra_move` and `story`;
  - `test_s3_effects_replace_applied_by`;
  - `test_s3_preview_matches_commit`.
- **Files:**
  - `world/schemas.py`: an `Effect` model, `Skill.effects`, the new `Condition.effect` values; the loader rejects an unknown `effects` id;
  - `engine/state.py`: `Fight.self_effects`, `sustain_used`;
  - `engine/version.py`;
  - `engine/effects.py`: these 10 kinds;
  - the call sites listed in Design, `ui/cli/words.py` included;
  - `world/data/effects.yaml`: all 57 rows, taken from the draft;
  - `world/data/conditions.yaml`: the new conditions and effects;
  - `skills.yaml` (`canon:`): `effects` for the flame, frost, tide, storm, wind and stone skills, chosen by matching each skill's `fx` to its element's signature names;
  - fight panel and Ledger lines.
- **Waits on:** S1.

### S4 Effect kinds, part 2, and the other thirteen elements

- **Morgan tries:** a fight with a Shadow, Life or Blood skill.
- **Checks that fail now:**
  - `tests/test_effects.py`: one test each for `drain`, `regrow`, `sustain`, `cleanse`, `tether`, `blood_price` and `sure_flee`;
  - `test_s4_every_fight_form_skill_has_effects_or_is_listed`: every element skill of a fight form (Bolt, Strike, Ward, Guard, Wall, Move, Mend, Bind) has `effects`, or is in `docs/specs/skills-rework/story-only.md` (one line per skill: id and why). The list holds at most 30 skills, and the PR description shows it to the owner.
- **Files:** `engine/effects.py`: the 7 kinds; `skills.yaml` (`canon:`): `effects` for the other 13 affinities; `story-only.md`.
- **Waits on:** S3.

### S5 Insight

- **Morgan tries:** use one skill cleanly 10 times; see "Insight 1" on the sheet and its effect grow.
- **Checks that fail now:**
  - J4;
  - `test_s5_insight_capped_by_tier`;
  - `test_s5_levels_granted_after_tier_rise`;
  - `test_s5_story_skill_insight_adds_to_cast`.
- **Files:** `world/data/insight.yaml`, `engine/magic.py` (`count_use`, `bonuses`), `engine/state.py`, `engine/effects.py` (Sizing), `engine/version.py`, and the sheet line.
- **Waits on:** S3.

### S6 Everyday specialities

- **Morgan tries:** train Fishing for 3 days; make a fishing check and see its +5.
- **Checks that fail now:** J5; `test_s6_speciality_wrong_category_rejected`; `test_s6_train_speciality`.
- **Files:**
  - `world/data/specialities.yaml` (`canon:`);
  - `world/schemas.py` and the loader;
  - `engine/state.py`;
  - `engine/tools.py`: `_check_request` and `_train`;
  - `engine/version.py`;
  - the narrator prompt list;
  - sheet grouping.
- **Waits on:** S1.

### S7 Invented skills

- **Morgan tries:** in play, ask for something no skill covers; see the skill offered, take it, then read `session invented`.
- **Checks that fail now:** J6.
- **Files:**
  - `engine/tools.py`: `invent_skill`;
  - `engine/magic.py`: the lookup and the offer;
  - `engine/progression.py`: lookups;
  - `engine/traits.py`: `skill_data` gains `state`; every caller (`magic.py`, `tools.py`, `traits.py`, `ui/cli/words.py`) passes it;
  - `engine/state.py`;
  - `engine/version.py`;
  - `ui/cli/session.py`: `invented`;
  - `prompts/narrator.md`: when to invent. Invent when the story needs a skill or a gap shows; never to win a fight in progress.
- **Waits on:** S4 (every effect kind exists).

### S8 Balance script

- **Morgan tries:** read the first balance report in `docs/playtests/`.
- **Checks that fail now:** J7.
- **Files:** `scripts/balance_sim.py`, `tests/test_balance_sim.py`, and the first report.
- **Waits on:** S2 and S4. S5 makes its numbers fuller but is not needed.

Order: S1, then S2 (the owner wants to try paths first), then S3, S4, S5, S6, S7 and S8 as their waits allow. Only S3 and S6 may run in parallel. Both touch `engine/state.py` and `version.py`, so the second to merge takes the next version string and merges the state fields.

## Verification

- Every push: AGENTS.md "Local checks".
- End to end: J1 to J6 as named tests; J7 by running `scripts/balance_sim.py --runs 200` and reading the report; the owner's next playtest records how paths and element effects feel (GAME-06).

## Open questions

- None from the owner. Assumptions are labelled in Design (paths survive evolution; invented rarity; Sizing; the effects draft's numbers; the balance policy); each build slice records them in DECISIONS as "Assumed".

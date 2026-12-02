# Skills rework: the workshop list, element effects, paths, insight, everyday skills, invented skills

- **Status:** Draft
- **Planned in:** the skills workshop (https://claude.ai/artifact/NLfTThXo6mH5kQncMaPzK3, collection `skillws1`, three rounds, approved 2026-12-02 15:46Z) and the build form `skillspec1` (https://claude.ai/artifact/XcUdsheGnCEQUziV4yNkXu, answered 2026-12-02 15:58Z: every recommendation taken, paths tried first). **Decisions:** D-098; this spec's choices go into D-099 on approval.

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
- Every element skill's fight effect is built from its element's signatures, so the 19 elements play differently: a Water Ward slips blows, a Stone Ward holds ground, a Flame Ward burns the attacker.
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
- **When** the character casts a Common Flame Ward (`ember_mantle`), then in a second run a Common Water Ward (`tideward`)
- **Then** with Ember Mantle the foe that strikes the character gets `burning`; with Ebb the next 2 blows are blocked in full. The fight panel and the Ledger name the effect. **Check:** `tests/test_skills_rework_s3.py::test_j3_flame_ward_vs_water_ward`.

### J4 Insight grows a skill

- **Given** a character with `ember_brand` at insight 0
- **When** they make 10 clean uses of it
- **Then** a Ledger line says Ember Brand reached insight 1, the sheet shows it, and its hits now put Burn 2 (not 1) on the target. **Check:** `tests/test_skills_rework_s5.py::test_j4_insight_raises_burn`.

### J5 Everyday skills count

- **Given** a character with rank 1 Fishing (a Survival speciality)
- **When** the narrator requests a Survival check with `speciality: fishing`
- **Then** the chance includes +5 for Fishing as well as any Survival rank, and the check event records the speciality. **Check:** `tests/test_skills_rework_s6.py::test_j5_speciality_bonus`.

### J6 An invented skill

- **Given** a Gravewalker in a story moment with no fitting skill
- **When** the narrator calls `invent_skill` with a Spirit Sense skill built from the Ancestor signature
- **Then** the engine accepts it, the player sees it offered like a discovery, taking it gives rank 1, and `pantheon session invented` lists it with its full definition for a `canon:` PR. An invented skill above the tier's highest rarity, with another element's signature, or with a duplicate name is rejected. **Check:** `tests/test_skills_rework_s7.py::test_j6_invent_offer_take`, `test_j6_rejections`.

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

- **Effect text that fits no kind.** Some approved `fx` lines are story-only (Shape and many Sense skills). → Those get `effects: []` and keep `fx` as their out-of-fight text, resolved through `purposes.yaml` as today (D-073). S3 and S4 list every fight-form skill left without effects in their PR for the owner.
- **Balance.** 57 signatures and insight on top of sizes may make some skills far stronger. → First-guess numbers, the J7 report before the owner's next playtest, numbers in data only.
- **Test time.** The full pytest run is near 60 s (AGENTS.md). → New tests use the smallest fights; the balance sim is not in pytest beyond J7's tiny run.
- **Old saves.** Renames keep ids, so saves stay valid. Removing a skill would break them, so nothing is removed: the cut is a flag.
- **Narrator overreach with invented skills.** → The engine checks form, element, rarity and signature; one open invented offer at a time; the owner sees every one in the list.

## Design

### Data (all in `world/data/`, loaded by `src/pantheon/world/schemas.py` and the loader)

- `skills.yaml`, `Skill` gains:
  - `effects: tuple[str, ...] = ()`: signature ids from `effects.yaml`, all of the skill's own affinity. Martial skills (no affinity) may name signatures of the class's affinity (`classes.yaml` `affinity`) or none.
  - `fx: str = ""`: the approved effect text, shown on the sheet and to the narrator. `blurb` stays as flavour.
  - `path: str | None = None`: a path id from `classes.yaml`; such a skill is offered only to that path.
  - `cut: bool = False`: never offered, never taught by a shard; kept if held.
  The loader rejects an `effects` id of another affinity, an unknown `path`, a `path` on a skill whose `classes` is not exactly that path's class, and a cut skill in `discoveries.yaml`.
- `classes.yaml`, each base class gains `paths: [{id, name, style}]`, exactly 3 (the loader rejects other counts for classes with skills). Evolutions inherit their base class's paths (assumption: a path survives evolution).
- `effects.yaml` (new): one row per signature: `{id, affinity, name, kind, params, grows}`. `kind` is an effect kind (below); `params` its first-guess numbers; `grows` names the one param insight raises and by how much per level. 57 rows: 19 affinities × 3, ids `<affinity>_<snake name>` (for example `flame_burn`, `tide_slip`).
- `conditions.yaml` gains the conditions the signatures need: `chilled` (new effect `slowed`: acts after the character and −10 on its attack), `prone` (`half_blow`), `bleeding` (`lose_hit`), `frightened` (new effect `cowers`: its next shown intent is `guard`, so it makes no blow), `confused` (new effect `strays`: 1 in 2 its blow goes to another foe if there is one, else lost), `cursed` (new effect `weakened`: −10 to its attack and defence), `lulled` (`no_blow`, ends when it takes a hit), `sundered` (`no_guard`, lasts the fight). `applied_by` stays as today for the four existing ones.
- `insight.yaml` (new): `thresholds: [10, 25, 50]` clean uses for insight 1, 2, 3 (first guess), and `cap: {base: 3, per_tier: 1}`: highest insight is 3 at Tier 1 and one more each tier, so growth continues as the character rises (the owner: not a hard limit).
- `specialities.yaml` (new): the 48 rows of `docs/specs/skills-rework/specialities.yaml` `{id, name, group, category, covers}`; the loader rejects a category not in `everyday_skills.yaml` and an id that clashes with a skill or category.

### Effect kinds (`src/pantheon/engine/effects.py`, new; called from `engine/combat.py` where `rider_effect` and `hit_conditions` are called today)

A closed list; each takes its signature's `params`, sized by the skill's rarity row (`sizes.yaml`) and raised by its insight. The signature → kind table is S3's data work; the kinds:

| Kind | Does | Params | Example signatures |
|---|---|---|---|
| `condition` | puts a named condition on the target for N exchanges on a clean hit, or on a foe that strikes you (Ward) | `condition`, `exchanges` | Burn, Chill, Freeze, Blind, Fear, Entangle, Bleed, Confuse, Curse, Lull, Knockdown |
| `extra_hit` | +N hits when a test holds (target has a condition, target guarding, target's element) | `hits`, `when` | Crush, Smite, Brittle, Pack |
| `ignore_guard` | the attack ignores the foe's guard and block | none | Melt, Fold, Sunder (as `sundered`) |
| `slip` | the next N blows at you are blocked in full | `blows` | Slip, Deflect (`only: ranged`), Phantom |
| `retaliate` | a foe whose blow lands on you loses N hits or gets a condition | `hits` or `condition` | Thorns, Ember Mantle |
| `drain` | heal a share of the hits you deal, as HP | `percent` | Drain, Feed |
| `regrow` | heal N % of max HP at each exchange's end for M exchanges | `percent`, `exchanges` | Regrow |
| `sustain` | once a fight, a blow that would Down you leaves 1 HP | none | Sustain |
| `cleanse` | end one condition or Injury-free effect on you | none | Cleanse |
| `bonus` | +N to your attack, defence or a check category for M exchanges or a scene | `stat`, `amount`, `exchanges` | Temper, Inspire, Foresee, Ancestor, Bulwark |
| `extra_move` | a second move this exchange; you act first | none | Surge, Frenzy |
| `spread` | when the target has a condition, the next foe gets it too | `condition` | Spread, Arc |
| `tether` | the target takes the same hits you take this fight, up to N | `hits` | Tether, Debt |
| `blood_price` | pay the cost in HP instead of mana; +1 hit | `hp_percent` | Bloodprice |
| `sure_flee` | Move form: flee succeeds | none | Blink |
| `story` | no fight rule; the `fx` text and `purposes.yaml` decide out of fights | none | Reveal, Carry, Earthwork, Pocket, Possess, Banish, Scent, Overflow, Dead hands, Wither (until foes heal), Disarm, Vanish (until ambush rules cover casts) |

Numbers are first guesses for the J7 report and the owner's play (D-080 pattern). Which signature takes which kind and params is fixed in S3's `effects.yaml` from this table and `elements.yaml`'s text; a signature listed under two kinds above uses the first.

### Paths (`src/pantheon/engine/paths.py`, new; shaped like `engine/branches.py`)

- `offer_paths(sim)`: when `level_up` sets level 5 and `state.path is None` and no offer is open, emit `path_offered {class, options: [3 ids in classes.yaml order]}`. `offer_missed_picks` also calls it for saves at level ≥ 5 with no path (J2).
- `choose_path(sim, choice)`: player command `session choose path <id>`; emits `path_chosen {path}`. For life; no decline (as D-077 (2)).
- `progression._offer_class_skills` filters: a skill with `path` is in the pool only when it equals `state.path`; a `cut` skill never is.
- `GameState` gains `path: str | None`, `path_offers: list[str]`; the fold handles both events. `RULES_VERSION` bumps.

### Insight (`engine/magic.py` `count_use`, `engine/state.py`)

- `GameState` gains `insight: dict[str, int]` and `skill_clean_uses: dict[str, int]` (per skill id; the existing `skill_uses` per affinity:form stays for discoveries).
- On a clean `skill_resolved`, the fold adds 1 to `skill_clean_uses[skill]`; `count_use` then emits `insight_gained {skill, level}` when the count reaches the next threshold and the level is under the cap for the current tier. A level held back by the cap is granted when the tier rises (at the next `skill_resolved` of that skill).
- `effects.py` reads `insight.get(skill_id, 0)` and adds `grows` × level to the named param. The sheet shows "Insight N".
- Invented and path skills grow the same way. Skills with `effects: []` still record insight; it adds +5 × level to their out-of-fight purpose checks (assumption: so story-only skills also grow).

### Specialities (`engine/tools.py` `_check_request` and `_train`)

- `request_check` gains optional `speciality`; it must belong to the check's `category` (rejected otherwise). The chance adds 5 × the speciality's rank; the check event records it.
- `state.skills` holds specialities by id like other skills (rarity `common`, no affinity, rank cap by tier as everyday skills). `train` accepts a speciality id (D-065 (8) costs).
- The narrator prompt lists the character's specialities with their category; the sheet groups them under their category.

### Invented skills (`engine/tools.py`, `engine/magic.py` discovery path)

- Scribe-step tool `invent_skill {name, affinity, form, effects, fx, blurb}`. Engine checks: affinity at rank ≥ 1 on the character; form valid for the affinity's forms in use (any of the 10 except none); every effect id of that affinity; 1 or 2 effects; name unique against skills and invented skills; rarity is set by the engine to Common (Tier 1) or one row below the tier's highest (assumption: invented skills never exceed what a skill offer would give at that tier); cost and cooldown from the rarity rules in the `skills.yaml` header.
- Accepted: event `skill_invented {definition}`; the fold stores it in `state.invented: dict[str, Skill]`, and the engine resolves skill ids from data and `state.invented`. It is then offered through the discovery offer (`discovery_offered` with `invented: true`), one open at a time, taken with `session choose discovery <id>` or declined.
- `pantheon session invented` prints every invented skill as `skills.yaml` lines with the turn it came from; a later `canon:` PR adds them to `world/data/skills.yaml` (D-098 (2)).

### Balance script (`scripts/balance_sim.py`, new)

- For each base class: a fresh level-5 character (its class affinity at rank 1, three class skills chosen in id order, the first path), run each scenario `--runs` times with seeds 1..N through the engine's own fight functions (GAME-02), choosing moves by a fixed simple policy (attack with the highest-hit skill the pool allows; Mend under 40 % HP; Ward when the foe shows a heavy blow).
- Scenarios: one standard foe; three minions; one elite; a long fight (an elite with double hits). Foes from `world/data/combat.yaml` threats, no element.
- Prints and writes the table in J7. Not in CI; run on demand.

## Slices

### S1 The approved list in canon

- **Morgan tries:** open the Table page's sheet; see the new names and effect text on your character's skills.
- **Checks that fail now:** J1; `test_s1_every_workshop_skill_loaded` (466 ids, names, forms, classes, path, cut as in `docs/specs/skills-rework/skills.yaml`); `test_s1_paths_three_per_class`.
- **Files:** `world/data/skills.yaml` (`canon:`): every row of the workshop export, `fx`, `path`, `cut`; existing rows keep their id, pool, cost and cooldown; new rows take pool and cost from the header rules (Martial: stamina; else mana; Common 5, Uncommon 8; Mend and Bind cooldown 2). `world/data/classes.yaml` (`canon:`): `paths`. `world/schemas.py`, loader: the new fields and checks. Sheet (screen data and `session status`): show `fx` under each skill. `world/power_tiers.md` (`canon:`): one paragraph on paths and insight in Skills.
- **Waits on:** none.

### S2 Paths

- **Morgan tries:** a character at level 4: level up, pick a path on the Table page, see your next skill offer.
- **Checks that fail now:** J2.
- **Files:** `engine/paths.py`, `engine/progression.py` (offer filter, level 5 hook, missed offer), `engine/state.py` (fields, fold), `engine/version.py`, `ui/cli/session.py` (`choose path`), the choice group in screen data, `prompts/narrator.md` line naming the path.
- **Waits on:** S1.

### S3 Effect kinds and the six basic elements

- **Morgan tries:** a fight with a Flame skill and a Water skill; the Ledger says what each did.
- **Checks that fail now:** J3; one test per effect kind (`tests/test_effects.py`); `test_s3_effects_affinity_match`.
- **Files:** `engine/effects.py`, `engine/combat.py` calls, `world/data/effects.yaml` (all 57 signatures), `world/data/conditions.yaml` (new conditions and effects), `skills.yaml` `effects` for flame, frost, tide, storm, wind and stone skills (`canon:`), fight panel and Ledger lines.
- **Waits on:** S1.

### S4 The other thirteen elements

- **Morgan tries:** a fight with a Shadow, Life or Blood skill.
- **Checks that fail now:** `test_s4_every_fight_form_skill_has_effects_or_is_listed` (every Bolt, Strike, Ward, Guard, Wall, Move, Mend and Bind skill has effects or is on the PR's story-only list kept in `docs/specs/skills-rework/story-only.md`).
- **Files:** `skills.yaml` `effects` for the remaining 13 affinities and Martial skills (`canon:`); `story-only.md`.
- **Waits on:** S3.

### S5 Insight

- **Morgan tries:** use one skill 10 times cleanly; see "Insight 1" on the sheet and its effect grow.
- **Checks that fail now:** J4; `test_s5_insight_capped_by_tier`, `test_s5_held_level_granted_after_tier_rise`.
- **Files:** `world/data/insight.yaml`, `engine/magic.py` `count_use`, `engine/state.py`, `engine/effects.py` (growth), sheet line.
- **Waits on:** S3.

### S6 Everyday specialities

- **Morgan tries:** train Fishing for 3 days; make a fishing check and see its +5.
- **Checks that fail now:** J5; `test_s6_speciality_wrong_category_rejected`, `test_s6_train_speciality`.
- **Files:** `world/data/specialities.yaml` (`canon:`), schemas and loader, `engine/tools.py` (`_check_request`, `_train`), narrator prompt list, sheet grouping.
- **Waits on:** S1.

### S7 Invented skills

- **Morgan tries:** in play, ask for something no skill covers; see the offered skill, take it; read `session invented`.
- **Checks that fail now:** J6.
- **Files:** `engine/tools.py` (`invent_skill`), `engine/magic.py` (offer through discovery), `engine/state.py` (`invented`), the skill lookup, `ui/cli/session.py` (`invented`), `prompts/narrator.md` (when to invent: the story needs a skill or a gap shows, never to win a fight in progress).
- **Waits on:** S3.

### S8 Balance script

- **Morgan tries:** read the first balance report in `docs/playtests/`.
- **Checks that fail now:** J7.
- **Files:** `scripts/balance_sim.py`, `tests/test_balance_sim.py`, the first report.
- **Waits on:** S4 (S5 makes its numbers fuller but is not needed).

Order: S1, S2, S3, then S4 to S8 as their waits allow. S2 and S3 both touch `progression.py` only lightly and `combat.py` only in S3, so they can run together; S3 and S5 both edit `effects.py`, so not together.

## Verification

- Every push: AGENTS.md "Local checks".
- End to end: J1 to J6 as named tests; J7 by running `scripts/balance_sim.py --runs 200` and reading the report; the owner's next playtest records how paths and element effects feel (GAME-06).

## Open questions

- None from the owner. Assumptions are labelled in Design; each build slice records them in DECISIONS as "Assumed".

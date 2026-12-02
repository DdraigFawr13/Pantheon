# Talent kinds that change how you play (magic S2 follow-up)

- **Status:** Approved (2026-12-01, owner's form https://claude.ai/artifact/XDvCDKXYzGHn7Qgx2jqFwg, collection `talents2`: every recommended answer, and Stolen Weave moved up to Now). Decision: D-079. Builds on `docs/specs/magic.md` (D-058) and Magic S2 (D-076); needs Magic S3 (foe elements, pairs) merged first.
- **Problem (owner's words, S2 form):** the nine Talents "don't offer a ton of gameplay options"; wanted: "changes to affinities", "a rule that modifies all spells", "odd innate powers used in clever ways".

## Scope

Build now, in one slice (call it **TK**): four new kinds, two Talents each (8 new, 17 in all), an offer rule that always shows one of them, rule-based growth, and one swap offer for characters who already have a Talent.

Later (owner marked Soon): `last_stand` (Unfallen: once a fight a blow that would Down you leaves 1 HP) and `pool_swap` (Iron Breath: pay a mana cost from stamina). Not in TK; built afterwards as D-084 (Stubborn Heart and Spite, `last_stand {saves}`; Iron Breath, `pool_swap {pays_from, no_backlash}`; both featured).

Unchanged: the nine existing Talents and their growth, naming (A11), facets per tier (A10), the A5 discount cap.

## Kinds (params, rule)

- **`second_element {from, also}`** Two-Natured. A skill whose affinity is `from` also counts as `also`: (1) on a clean hit it puts on every condition whose `applied_by` holds either affinity; (2) for foe elements (S3) it takes the better of the two results (weak beats neutral beats resists); (3) a pair (S3) fires if either affinity makes it, at most one pair a hit. Growth param `both_ways` (0 or 1): at 1, skills of `also` count as `from` too.
- **`rider {forms, adds}`** Second Nature. On a clean outcome of a skill whose form is in `forms` (`spell` means any skill with an affinity), in a fight, also apply `adds` at the size row `common` stepped up by `size_step` rows (and the usual `tier_step`). `adds` is one of: `ward` (this exchange's block becomes `min(100, block + ward_bonus)`, the higher of the two if the skill was itself a Ward), `sense` (the target's `sense_bonus` becomes the higher of its own and the row's). Recorded as `form_applied` with `rider: true`.
- **`innate {purpose, words}`** Odd Gift. Out of fights, `cast` with `purpose` and no skill (`skill: "gift"`) works with no roll and no cost, `uses` times a day (keyed on `state.day`, field `gift_used_on: {day, used}`). It records what that purpose records on a Success (S5: `spell_worked`, or a persuade step or a Mend, with their daily limits). `words` is the gift's own wording, shown on the sheet and given to the narrator; the narrator offers the gift only where those words fit (prompt rule).
- **`turncoat {skills}`** Stolen Weave. When a foe with an element (S3) lands a blow that deals damage, the first such foe by id lends its element: the next `skills` costed skills in this fight use that element instead of their own for conditions, foe elements and pairs. A new lending replaces the old; the fight's end clears it. Fight fields `stolen_element: str | None`, `stolen_left: int`.

## Starter Talents (canon `world/data/talents.yaml`)

| id | name | rarity | kind, params | tags |
|---|---|---|---|---|
| cold_fire | Cold Fire | uncommon | second_element {from: flame, also: frost} | flame, frost, elementalist, spellblade |
| thunderhead_tide | Thunderhead Tide | uncommon | second_element {from: tide, also: storm} | tide, storm, saltborn, cantor |
| warding_hand | Warding Hand | uncommon | rider {forms: [spell], adds: ward} | arcanist, cantor, warden, life |
| hunters_read | Hunter's Read | uncommon | rider {forms: [strike], adds: sense} | beast, wayfinder, sellsword, reaver |
| stonewalker | Stonewalker | rare | innate {purpose: cross, words: "pass through stone or packed earth"} | stone, stonekin, fistsworn |
| drowned_voices | Drowned Voices | rare | innate {purpose: find, words: "ask still water or the dead what they saw"} | tide, death, fenfolk, seer |
| thief_of_weather | Thief of Weather | rare | turncoat {skills: 1} | storm, wind, hexer, cutpurse |
| borrowed_skin | Borrowed Skin | rare | turncoat {skills: 1} | beast, wildblood, toll_ferry_orphan, inquisitor |

The tags are first guesses (A3 weighting) and must name ids the loader knows; a missing id is fixed to the nearest real one in the build's `canon:` commit.

## Growth (owner: alternate a widening step and +5 on its checks)

Added to `talents.yaml` `growth`, same shape as today:

- `second_element`: `both_ways` +1 at Tier 4; `check_bonus` +5 at Tiers 2, 3, 5, 6, 7 on skills of its affinities.
- `rider`: `size_step` +1 at Tiers 2 and 4; `check_bonus` +5 at Tiers 3, 5, 6, 7 on skills of its forms.
- `innate`: `uses` +1 at Tiers 2, 4, 6; `check_bonus` +5 at Tiers 3, 5, 7 on rolled `cast` checks of its purpose.
- `turncoat`: `skills` +1 at Tiers 2, 4, 6; `check_bonus` +5 at Tiers 3, 5, 7 on skills using a lent element.

Base params gain the growth keys at 0 (`both_ways: 0`, `size_step: 0`, `uses: 1`).

## Offers

- `talents.yaml` gains `featured_kinds: [second_element, rider, innate, turncoat]`.
- The first pick of every offer is drawn (same weights, same `world` stream walk) from featured Talents only; the second and third from all that remain. So every offer shows at least one.
- **One swap (owner: yes).** A character who chose a Talent before TK, with no `talent_swap` flag, is offered three featured Talents once at the next turn (`talent_swap_offered`, same draw). `session choose talent <id>` swaps (`talent_swapped {from, to}`): the name is cleared so the naming card returns, prefilled with the new Talent's name; facets stay by tier and take the new kind's growth. `session choose talent keep` declines (`talent_swap_declined`). Either way the flag is set and it never comes again. `pantheon play` shows the same choice in its menu.

## Checks (tests named with D-079)

1. Cold Fire: a clean Ember Brand on a foe puts on `burning` and `held`; on a burning foe it fires `shatter`; against a foe weak to frost it does the weak hit. At Tier 4 a frost Bolt also burns.
2. Warding Hand: a clean Spark Bolt makes the exchange's block 10 % (Common row) and the blows are cut by it; a failed one does not. Hunter's Read: a clean Strike sets the target's `sense_bonus` to 5.
3. Stonewalker: `cast` cross with skill `gift` outside a fight records `spell_worked` with no roll and no `skill_spent`; a second the same day is rejected ("used today"); in a fight it is rejected; at Tier 2 two a day work.
4. Thief of Weather: a storm foe's damaging blow sets `stolen_element: storm`; the next Ember Brand holds instead of burning; the one after burns again.
5. Offers: with a fixture of 3 plain and 2 featured Talents, every one of 30 seeded offers holds a featured one (one determinism test, GAME-06: same seed, same offer).
6. Swap: a pre-TK save gets `talent_swap_offered` once; choosing swaps and asks for a name; `keep` declines; neither offers again; replay of the events gives the same state.
7. Old saves: fight and state fields default (GAME-05); `RULES_VERSION` bumps.

## Files

`world/data/talents.yaml` (`canon:`), `world/schemas.py` (`featured_kinds`), `engine/talents.py` (params, offer, swap, rule words), `engine/magic.py` (affinity set for conditions, elements and pairs; rider; gift), `engine/combat.py` (rider, lending), `engine/tools.py` (`cast` with `gift`), `engine/state.py` (fields, folds), `ui/cli/session.py` and `ui/cli/app.py` (swap choice), `prompts/narrator.md` (one line on gifts), the Table page's Talent card (shows the rule words already; check the swap card), tests.

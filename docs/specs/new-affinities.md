# The eight new affinities: how to build one (MF15)

- **Status:** the groundwork (S0) is built (D-247, "S0 as built"). What each affinity is stands in D-247 and its own spec (`affinity-<name>.md`). This page says only where a build puts things.
- **Read with it:** `affinity-own.md` ("The rules, exactly"), `ability-text.md`, `docs/names.md`.

**Terms.** *New affinity*: one of Force, Arcane, Poison, Sand, Illusion, Conjuring, Summoning, Time. *Closed*: listed, with its mix names checked, and nowhere in the game. *Open*: built; its rows join the game's tables when they load. *Older 19*: the affinities from before MF15.

## Files of its own

| What | Where |
| --- | --- |
| Every row of data: skills, effects, paths, kit, offers, foes made of it, conditions, Epic, names | `world/data/affinities/<name>.yaml` |
| Rules of its paths (`RULES`) and of skills with a rule of their own (`SKILLS`) | `src/pantheon/engine/own/<name>.py` |
| Words on cards and in the story (`WORDS`; the fields are in `parts.py`) | `src/pantheon/ui/cli/new_cards/<name>.py` |
| Kits for the balance fights (`KITS`) | `scripts/own_kits/<name>.py` |
| Tests | `tests/engine/own/test_<name>.py`, which the build makes |

The schema, with a word on each field, is `AffinityFile` in `src/pantheon/world/new_affinities.py`. A smallest open file is `rows()` in `tests/world/stand_in.py`.

## Building one

1. Merge `main` and read the affinity's spec again: the review of varied and clever skills may have changed it. The mix names are approved.
2. Fill the data file and set `open: true` last. The loader then names what is missing. `stat`, `about`, `backlash` and `kit` are needed. Any other part left out goes under `without` with the reason, and into the PR: `element`, `colour`, `basics`, `style_offer`, `second_offer`, `skills`, `effects`, `own_things`, `martial`, `epics`.
3. Every skill has `affinity_only: true`: characters on the class rules never meet a new affinity. Every skill also has `can`, the card's line on what it can do (`docs/specs/ability-text.md`, "What it can do"); a test fails without it.
4. An `own` effect has the id `own_<skill id>`. A word for what it does that no other effect has goes under `does`.
5. An affinity that names another new one (foes weak to it, a mix, a trio) may be opened first; that name waits until the other opens. A joined skill between two new ones waits for S10.
6. A skill's rule that must go before a path at a turn's end names that path in `Path.before` (`engine/own/parts.py`); don't rely on the order of the modules.
7. In a commit of its own (`canon:`), add its name and a line to "Affinities" in `world/power_tiers.md`.
8. Move `RULES_VERSION`: an open affinity changes what a seed rolls.
9. Run the full test run. **About twenty tests with a fixed seed will fail,** since the rite now rolls among one more. Give each a seed that rolls what it tests; never change what it checks. With Force alone opened as a stand-in (2026-12-26) they were in `test_eval_play.py`, `test_affinity_rite.py`, `test_affinity_kits.py`, `test_skill_offers_d232.py`, `test_skill_offers_d242.py`, `test_lessons_d214.py` and `test_use_with_no_roll.py`. The other failures name words or skills still to be filled.
10. Grade its kits (75 % at least against an elite, 85 % at most against two, D-251), and again if a rule they use changed on `main`.

An open affinity can be chosen at the start by itself: first by Humans and Riftborn, second by anyone, never on the class rules. No list needs a change.

## Still shared

`engine/combat.py`, the hooks in `engine/own/parts.py`, `RULES_VERSION`, `world/power_tiers.md`, the seeds of step 9, HANDOFF and DECISIONS. An Epic's rule is code in the `engine/rare_*.py` modules and its card in `rare_cards.py`; its deed is in `world/hunts/`, which is kept from the owner. So builds merge one at a time.

## A save from before

It has no value for a new affinity. That counts as 0: hidden, and it can grow and wake as any other. Its rolls, its mix name and its log stay as they were.

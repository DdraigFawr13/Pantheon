# Legendary Talents (MF3.S2)

- **Status:** Approved, all 19 (owner, 2026-12-24: every one agreed on rounds `review-legendary-1` and `review-legendary-2`, and in chat "Forms done do all as recommended"). Decision: D-207; the chances are D-206 (2). All six builds are done (2026-12-24) and all 19 are switched on.
- **Why a second set** (owner, 2026-12-24): "But also have some more for offence and other areas of play I don't get that sense in these".
- **Aim (owner's words):** "some rare or like legendary options", "Not to like make it crazy unfair or ridiculous"; each one unique, playing out in unexpected or clever ways, "or be a straightforward boost, and everything in between".
- **Rule for all:** strange rather than strong. In `scripts/balance_talents.py` none may add more wins than D-197's line: 5 points over the best older fight Talent, so +11.8 points on the Mind kit.

## First set: agreed

| Talent | Rule | Works |
|---|---|---|
| Late Wounds | A blow that gets through hurts you one turn late. If the foe that struck it is out of the fight by then, it never hurts you. | fights |
| Never Twice | In a fight, a skill or move you have not used yet in it gets +10. One you have used gets -5. | fights |
| Equal Strength | Every affinity you have awake counts as strong as your strongest: what you may learn and how high a skill may rise. | anywhere |
| Saved Luck | After a good roll you may put it away: this time you fail, and later you use that roll in place of one of your choice, chosen before the dice fall. One at a time; it keeps until used. | anywhere |
| Morning Gift | Each full rest lends you one skill you never learned, from any affinity, awake or not. It is gone at the next full rest. | anywhere |
| Unbreakable Deal | Once a week, make a deal nobody can break. The other person does exactly what was said, no more. If you break your side, it counts as a betrayal and the Talent is silent for 30 days. | outside |
| Take It Back | Once a day, undo the turn you just took. You remember it; the dice fall anew. Not once you are Downed. | anywhere |
| Foes Become Friends | A foe you talk down, calm or scare off and let live stands with you in your next fight. It takes half of each of the first two blows that hurt you, then goes its way. | fights |
| A Skill for a Life | Once a fight, when a blow would Down you, you may forget one fight skill for good. You stay up at 10 % HP (15 until MF9.S5) and can never learn it again. | fights |

## Second set: agreed

| Area | Talent | Rule |
|---|---|---|
| Attack | All or Nothing | Before an attack on a foe with more than 1 hit left, you may call it. A success or a triumph does double hits. Anything less does none, and the blows that land on you this turn hurt half again as much. |
| Attack | No Wasted Blow | Each attack that misses adds 1 hit to your next clean one, up to 2. It is gone when the fight ends. |
| Attack | Who Is Next | When your attack brings a foe down, the others hold back: none of their blows land this turn. |
| Attack | Two at Once | Once a fight, take two attacks in one turn, each with its own skill and its own cost, the second at -10. |
| Exploring | Always Another Way | Once a day, when a way is shut to you or a check to get past fails, there is another way in. It always works, but it comes out somewhere you did not expect. |
| Talking | A Truth for a Truth | Once a day, ask someone a question. They answer truthfully or say they will not, but cannot lie. Then they may ask you one, on the same terms. |
| Companions | Chosen by a Beast | A beast bonds with you from the start, whatever your affinities. It guards you. It takes the companion's place. |
| Crafting | Master for a Day | Once a week, work one job in your own trade as if your level were high enough for anything in it, and a clean result is the fine version if there is one. |
| Magic | Learn What Hurts You | When a foe with an affinity has hurt you and you win, you may learn one of three Common skills of that affinity for good, even if you do not have it awake. Once a week. |
| Vows | Swear It Off | Give up one thing you use: guarding, mending, running away, or one awake affinity. While you hold to it, every other roll in a fight gets +5. Break it and the Talent is silent for 30 days, then you choose again. |

## Measured

A throwaway prototype on the engine's own fights, 2026-12-24: 200 seeds in each of four fights (3 minions, 1 elite, 2 and 3 standard foes), a level-5 character with an attack and a guard at rank 1. Its no-Talent row for Mind gives the 58.4 % of `docs/playtests/talents-2026-12-23.md`. One row is 800 fights, so each is good to about 2 points (estimate). Points of wins added:

| Talent | Mind | Death | Five skills of three affinities | Came up in |
|---|---|---|---|---|
| Stubborn Heart (older, the best of them) | +6.8 | +5.1 | +6.8 | |
| Late Wounds | +7.1 | +6.0 | +7.1 | 66 to 70 % of fights |
| Never Twice | +2.6 | +1.6 | +11.8 | every fight |
| Saved Luck, a good roll saved before each fight | +8.6 | +7.6 | +8.6 | 62 to 63 % |
| Morning Gift, an attack skill at random | +6.9 | +5.4 | +7.8 | |
| Take It Back, used in every fight | +9.3 | +6.5 | +9.3 | 69 to 71 % |
| Foes Become Friends, a helper in every fight | +10.5 | +8.1 | +10.5 | |
| A Skill for a Life | +7.4 | +4.8 | +9.6 | 34 to 42 % |

- The prices of Saved Luck (a check failed), Foes Become Friends (a harder way to win) and A Skill for a Life (the skill) are not in the numbers, nor is that Take It Back works once a day and not once a fight.
- Never Twice at +15 and -5 added +16.1 with five skills, so it is +10. It sits on the line: a wide character gains, a narrow one hardly does.
- Equal Strength, 400 ordinary starts: 43 % have a strongest affinity of 25 or more, and those may learn 92 skills instead of 79. It opens nothing for the rest until they reach 25, so it is offered only from 25 on. A fated first affinity starts at 24 to 30.
- Unbreakable Deal acts outside fights and was not simulated. It would use the promises and betrayals people already remember (`engine/trust.py`).
- **Second set,** same fights and seeds, Mind and Death kits: All or Nothing +9.6 and +7.5, called on every attack it could be; No Wasted Blow +6.0 and +4.3; Who Is Next +7.5 and +5.4; Two at Once on the first turn +6.2 and +2.1; Chosen by a Beast +9.1 and +1.0 with a beast that guards and has the Quick trick. A beast that bites added +21.9 and +14.1, so this one guards.
- Swear It Off, guarding given up: +5.4 and +5.0 over the same character that never guards and gets no bonus. At +10 it added about 10. **The test's own guarding costs it wins:** with no Talent, never guarding won +14.6 (Mind) and +7.8 (Death) more than guarding each heavy blow. So these rows compare Talents on one way of playing; they are not a guide to playing well, and the build should measure each on a second policy too.
- **Tried and changed:** Who Is Next first gave a second move after a kill (+2.2 and +0.4) or a sure next hit (+0.5 and -0.6), which did almost nothing.
- Master for a Day: 14 of the 24 recipes need more than level 1, and 3 of the 4 gathering trades have a find that does. It is the thinnest until crafting grows. All 9 foes in `foes.yaml` have an affinity, so Learn What Hurts You has something to teach; a foe made up in play may not.
- Not simulated: Always Another Way, A Truth for a Truth and Master for a Day act outside fights; what Learn What Hurts You teaches was not played.
- **Dropped:** a bond in which each blow that hurts you hurts one foe too. It added +16.9 to +29.9, and still +18.8 to +24.6 with your hits on that foe hurting you as well.

Script and output: the project files, `pantheon-plan/tools/legendary/` (`proto.py`, `equal.py`, `run1.txt` to `run4.txt`, `equal.txt`).

## Defaults (agreed)

1. One Legendary at most in an offer, in the slot its sort fits, and only if it does something for that character.
2. A fated character made before these gets one swap offer, and one Legendary is in it for sure (assumed in `fated-start.md`).
3. Growth at higher tiers waits for the growth round every Talent waits for (D-197 (5)).

4. However many there are, the chance of seeing one stays as approved, so more Talents mean more variety, not more Legendaries.

## For the build

- Each is a new Talent kind, failing test first, with `rarity: legendary`; measure each again in `scripts/balance_talents.py`, and tune the numbers, not the idea.
- Morning Gift can use the guest skills Guest in the Blood has. Late Wounds needs each foe's share of a blow, which `combat._hurt` does not get today. Take It Back is the dearest: it takes back state while the events stay, and the narrator must be told.
- Late Wounds: decide in a test that what is owed when a fight ends is never paid.
- `Turn Back Time`, `Borrowed Hour` and `Iron Promise` are taken names, hence Take It Back, Late Wounds and Unbreakable Deal.
- Always Another Way can ride `check_rerolled`, as Pay the Toll does. A Truth for a Truth: sealed canon is never revealed; the person says they will not answer. Chosen by a Beast adds a way to be `entitled` in `engine/beasts.py`, and is not offered to someone who already is. Swear It Off reads what it gave up in the engine, never from the narrator, and cannot name something the character does not have.
- **On top of MF3.S1** (merged, PR 242). Assumed: a Legendary counts as a Rare in `talent_draw.rare_count`, so it meets the sure Rare and adds the same points to the floor. The floor throws poor starts away, which would push the share holding a Legendary above 1 in 4: tune the draw so that it is 1 in 4 after the floor, and test that share over 2,000 fated starts. An ordinary draw must never hold one outside its 1 in 20.
- The swap offer goes to a character with `state.fated` whose `state.talent_draw` is older than the raised `DRAW`.

## Adding one (S2.1 as built)

1. **Schema** (`world/schemas.py`): the kind in `TalentKind`, its params in `TALENT_PARAMS`. If it works outside fights and not in them, also `OUTSIDE_KINDS`.
2. **Row** (`world/data/talents.yaml`): `rarity: legendary`; it is on as soon as it is in, unless `offered: false`. No growth entry: a Legendary has none until the growth round, and the loader, the offer and the tier facets all accept that.
3. **Words**: a case in `talents.rule`. What it is doing now goes in `talents._now`.
4. **How often** (`engine/talent_limits.py`), for one used once in so many days or that can fall silent:
   - Put `every_days` (1 a day, 7 a week) and `silent_days` in its params. `often(p)` opens the rule: "Once a day", "Once a week".
   - Ask `talents.refusal(state, data, "<kind>")` first. It gives the reason, or None. Raise `Rejected` with it before anything is emitted.
   - Then `talent_limits.spend(sim)`, or `talent_limits.silence(sim, name, days)` when its terms are broken.
   - While it is silent `talents.kind` is None, so a rule that asks for its kind stops by itself. The sheet says "Ready.", "Used: ready again in 3 days." or "Silent for 12 days more.", and the narrator gets `can_use`. A swap clears both.
   - A day is a calendar day, as for Pay the Toll. Once a fight is not here: use `fight.talent_uses`, as `once` does.
5. **Who may be offered it**: a case in `talent_draw.fits` or `works`. `eligible` never returns a Legendary; `legends` does, and `draw` puts one in an offer when `legend_due` says so (`legend_one_in`: `talents.yaml` for an ordinary character, `affinity_rules.yaml` for a fated one).
6. **Its rules** in a module of their own, with a line or two in the shared files. A new event needs a case in `state.apply_event` and one in `ledger_lines` (`ui/cli/app.py`).
7. **Balance:** a row in `LEGENDS` in `scripts/balance_talents.py`, and what it does in `policy_of`. It then plays both ways, as the kit does and never guarding. `--only legendary --runs 200 --jobs 3` takes about half a minute.
8. **In a test**, `held("<id>", *skills)` from `tests/engine/test_talent_moves_d197.py` gives it.

## Slices

Each Talent went in with `offered: false`, so nobody met half a list and the one swap offer was not spent on it. S2.6 turned all 19 on together (2026-12-24).

| Slice | What | Files it touches most | When |
|---|---|---|---|
| MF3.S2.1 | Groundwork: Legendaries never fall into an ordinary draw; one place for "once a day", "once a week" and "silent for 30 days"; report rows that also run a second way of playing. Then the two that reuse what exists: Equal Strength, Morning Gift. | `schemas.py`, `state.py`, `talents.py`, `talent_draw.py`, `talent_days.py`, `affinity.py`, `scripts/balance_talents.py` | first, alone |
| MF3.S2.2 | Fights: Late Wounds, Never Twice, A Skill for a Life, All or Nothing, No Wasted Blow, Who Is Next, Two at Once, Swear It Off | `combat.py`, `talent_moves.py`, `magic.py`, `checks.py` (bonuses) | after S2.1 |
| MF3.S2.3 | Rolls and trades: Saved Luck, Always Another Way, Master for a Day, Learn What Hurts You | `tools.py`, `talent_days.py`, `professions.py`, `progression.py` | after S2.1 |
| MF3.S2.4 | People and beasts: Unbreakable Deal, A Truth for a Truth, Foes Become Friends, Chosen by a Beast | `trust.py`, `settle.py`, `beasts.py`, `companion.py`, `tools.py` | after S2.1 |
| MF3.S2.5 | Take It Back | `timeline.py`, `state.py`, `session.py`, the narrator's material | after S2.2 to S2.4, since it must take back all they add |
| MF3.S2.6 | Turn them on: the chances (1 in 4 after the floor, 1 in 20), one an offer, the swap offer, `DRAW` raised, the whole balance report, the page seen at 412 px | `talent_draw.py`, `fate.py`, `talents.yaml` | last, alone |

- **Side by side:** S2.2, S2.3 and S2.4, at most two at once, S2.2 with S2.4 first since they share least. All three add to `world/data/talents.yaml`, `schemas.py`, `state.py` and `tools.py`, and each raises `RULES_VERSION`: whichever merges second brings in main and raises it again. Put each slice's rules in its own new module and keep the calls into shared files to a line or two.
- **After every slice:** its Talents can be given in a test by id; a save made before it replays the same; the play skill says how to call on each one that is called.
- **After the whole:** a fated character made after S2.6 that sees one has it from the setup rolls; nothing else about being fated reaches later play (D-206, Confirmed).

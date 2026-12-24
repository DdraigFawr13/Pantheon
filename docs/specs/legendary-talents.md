# Legendary Talents (MF3.S2)

- **Status:** Proposed. Approved already (D-206 (2), owner, 2026-12-24): about six are written, a fated character's offer holds one 1 time in 4 and an ordinary one's 1 time in 20. Names and rules wait on round `review-legendary-1` (form inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT). Nothing is built before it is answered and MF3.S1 has merged; a fresh session builds.
- **Aim (owner's words):** "some rare or like legendary options", "Not to like make it crazy unfair or ridiculous"; each one unique, playing out in unexpected or clever ways, "or be a straightforward boost, and everything in between".
- **Rule for all:** strange rather than strong. In `scripts/balance_talents.py` none may add more wins than D-197's line: 5 points over the best older fight Talent, so +11.8 points on the Mind kit.

## Suggested six

| Talent | Rule | Works |
|---|---|---|
| Late Wounds | A blow that gets through hurts you one turn late. If the foe that struck it is out of the fight by then, it never hurts you. | fights |
| Never Twice | In a fight, a skill or move you have not used yet in it gets +10. One you have used gets -5. | fights |
| Equal Strength | Every affinity you have awake counts as strong as your strongest: what you may learn and how high a skill may rise. | anywhere |
| Saved Luck | After a good roll you may put it away: this time you fail, and later you use that roll in place of one of your choice, chosen before the dice fall. One at a time; it keeps until used. | anywhere |
| Morning Gift | Each full rest lends you one skill you never learned, from any affinity, awake or not. It is gone at the next full rest. | anywhere |
| Unbreakable Deal | Once a week, make a deal nobody can break. The other person does exactly what was said, no more. If you break your side, it counts as a betrayal and the Talent is silent for 30 days. | outside |

## Spares

| Talent | Rule | Works |
|---|---|---|
| Take It Back | Once a day, undo the turn you just took. You remember it; the dice fall anew. Not once you are Downed. | anywhere |
| Foes Become Friends | A foe you talk down, calm or scare off and let live stands with you in your next fight. It takes half of each of the first two blows that hurt you, then goes its way. | fights |
| A Skill for a Life | Once a fight, when a blow would Down you, you may forget one fight skill for good. You stay up at 15 % HP and can never learn it again. | fights |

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
- **Dropped:** a bond in which each blow that hurts you hurts one foe too. It added +16.9 to +29.9, and still +18.8 to +24.6 with your hits on that foe hurting you as well.

Script and output: the project files, `pantheon-plan/tools/legendary/` (`proto.py`, `equal.py`, `run1.txt`, `run2.txt`, `equal.txt`).

## Defaults on the form

1. One Legendary at most in an offer, in the slot its sort fits, and only if it does something for that character.
2. A fated character made before these gets one swap offer, and one Legendary is in it for sure (assumed in `fated-start.md`).
3. Growth at higher tiers waits for the growth round every Talent waits for (D-197 (5)).

## For the build

- Each is a new Talent kind, failing test first, with `rarity: legendary`; measure each again in `scripts/balance_talents.py`, and tune the numbers, not the idea.
- Morning Gift can use the guest skills Guest in the Blood has. Late Wounds needs each foe's share of a blow, which `combat._hurt` does not get today. Take It Back is the dearest: it takes back state while the events stay, and the narrator must be told.
- Late Wounds: decide in a test that what is owed when a fight ends is never paid.
- `Turn Back Time`, `Borrowed Hour` and `Iron Promise` are taken names, hence Take It Back, Late Wounds and Unbreakable Deal.

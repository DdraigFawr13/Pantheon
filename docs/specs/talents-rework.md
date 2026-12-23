# Talents that do something (MT)

- **Status:** Approved (owner, 2026-12-23: round `questions-talents-3` on the form inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT). Decision: D-197. Builds on `docs/specs/talent-kinds.md` (D-079) and D-153, D-156.
- **Problem (owner's words, 2026-12-23):** "make talents more interesting and not just straight numbers all the time".
- **Measured before:** over 4,200 simulated affinity characters, 57 % of offers held a Talent that no held or pickable skill sets off, and 58 % held one that only adds a number (17 of 52 Talents).

## The offer (MT.S1)

Three Talents: one that works in fights, one that works outside them, one of either sort. Each works with a skill the character holds or can pick now, fits their affinities, and is a different kind of rule from the other two while any are left. Nothing else is weighted. An offer nobody has picked from is drawn again when `talent_draw.DRAW` goes up. A character who has a Talent keeps it, and no new swap is offered. `offered: false` in `world/data/talents.yaml` keeps a Talent for its holders and out of new offers.

## The 17 plain ones, same names

| Talent | New rule | Slice |
|---|---|---|
| Water Thrift, Sap Thrift | a failed skill of that affinity gives its cost back (`refund`) | S1 |
| Light Feet, Patient Hands, Honest Tongue, Lockpicker's Ear, Lucky Pockets | Odd Gifts, once a day (`innate`); Lucky Pockets serves open, find or cross | S1 |
| Steady Mender | once a week a clean Mend also cures an Injury (`cure`) | S1 |
| Green Thumb | the player chooses one of a gathering's finds (`choose_find`) | S1 |
| Sure Hands | a failed craft keeps its materials, a failed gathering finds one thing (`no_waste`) | S1 |
| Ember Thrift | when a burning foe falls, the fire jumps to another | S2 |
| Iron Thrift | twice a fight, guard with an Iron attack skill or attack with an Iron guard skill, and the skill still does what it does | S2 |
| Spare Motion | once a fight, a guard that stops a blow turns it back | S2 |
| Far Eye | see each foe's next two moves | S2 |
| Cornered Wolf | once a fight, below half HP, an attack lands clean with no roll | S2 |
| Second Wind | the first time a fight takes you below half HP, one more move before foes strike | S2 |
| Grave Gleaner | a foe felled by Death or Spirit leaves a shade that takes the next blow | S2 |

## New ones

- S1, Odd Gifts: Last Hand, Fog Walker, A Known Face, Leaning Flame (approved list); Homeward, Broken Bread, Nobody in Particular, Green Door, Heard It Sung (the owner asked for more than 14; these are extra and can be vetoed).
- S2, fights: Party Tricks, Second Thoughts, Wrong Way Round, Take the Hit, Loose Magic (one result in six is bad); extra: Catching Cold, Stare Down, Open Hand, Quiet Exit. Each is run in the balance simulator and tuned if it wins too much (`scripts/balance_talents.py`, report `docs/playtests/talents-2026-12-23.md`):
  - Party Tricks: hold a foe with an everyday spell, no roll. Second Thoughts: a foe picks another move. Wrong Way Round: as Iron Thrift, once, any skill.
  - Take the Hit: the attack is a triumph with no roll; every blow lands, the target's too, even if it falls.
  - Loose Magic: a clean spell rolls one of six results in `talents.yaml` `wild`; the bad one costs 15 % of HP.
  - Catching Cold (Frost): when a chilled foe falls, the chill jumps. Stare Down (Beast, Mind): a foe guards instead of striking. Open Hand: a settle move works with no roll. Quiet Exit: a flight works with no roll.
- S3, affinities and coin (`engine/talent_days.py`); extra: Red Ink:
  - Two Rivers: the two strongest affinities count as each other. The better weakness applies; once a fight a clean hit leaves both marks.
  - Guest in the Blood: each full rest lends the two everyday spells of an affinity the character lacks.
  - Pay the Toll: once a day, a failed check outside a fight succeeds for a quarter of full HP (`session toll`).
  - Paid in Silver: a mana cost in coin, 10 copper a point. Red Ink (Blood): in HP, 1 a point.
  - Spell in Hand: a fight spell cast ahead (`cast`, purpose `hold`) goes on top of a normal move with no roll; an attack let go is a plain hit with no mark. One until a full rest.

A "once a fight" Talent is used by choosing it and never fires by surprise. Growth past Tier 1 stays as it is today (more uses at some tiers, +5 at others) until it is designed again, before a character reaches Tier 2.

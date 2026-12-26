# Parts the reworked skills share (MF16.S2b)

Read this before you write a hook for a build of MF16 or MF15. Each part is built once, tested in `tests/engine/own/test_shared_parts.py`, and used by no skill in play yet. Your slice's module only says when a part acts. `Path` hooks are methods in `src/pantheon/engine/own/parts.py`; their docstrings are the contract.

## What there is

| Part | Where | What it does | Drafts that need it |
| --- | --- | --- | --- |
| Set a foe's next move | `set_next`, `may_set_next` in `own/shared.py` | The foe attacks, attacks heavily or blocks next turn, and the player sees it. A block still leads to its heavy attack. Once a turn for each foe; not a foe that is goaded or rushes a long spell | S5 False Blade; S6 Bang; S7 Break Guard; S9 Suggestion; S10 Turn the Blade, Taunt |
| Cancel part of later harm | `cancel_harm` in `effects.py` | Only the part that one skill put off goes; harm held by others stays | S8 Take Their Pain (call it from `healed`); S9 Spread the Pain (from `after_hit`) |
| Another move this turn | `Path.again` | One more move before any foe attacks, one a turn whatever gives it, Second Wind's included | S6 Tailwind; S8 Spirit Guide; S10 First Shot; Time's Borrow a Turn (MF15.S9b) |
| A move that stays, tries or leaves | `Path.goes`, `way_out.py` | `STAYS`, `TRIES`, `OUT` or `RUNS`, by what the player chose. The odds, the roll, the turn and the cards all read it there | S9 Blink; S10 Grapple Line; S7 Through the Thicket |
| Orders that name foes | `naming`, `named`, `spoken` in `own/shared.py` | An order such as `aim f2` beside any move, for one foe or several. An order may fell a foe before the move; a move at that foe then goes to another, and a fight with nobody left ends as won | S11 Stormfence, Rebound, Iron Bulwark; S14 Twin Shafts; S10 Pressure Point; S13 Pocket Prison, Clean Cut |
| An order or choice with a price | `Path.order_price`, `Path.choice_words`; `pay` in `own/parts.py` for upkeep | Mana or stamina on top of the skill, refused if it can't be paid, shown on the card | S10 Edgecast; S6 Ember Brand; S7 Iron Skin (`pay`, each turn); Force's Crushing Grip (MF15.S2b) |
| Another price for a skill | `Path.price` | Asked last, after every discount, in a fight only | S14 Pommel Blow, Arrowrain; S11 Battle Rhythm; S8 Vigour |
| Saved at 0 HP | `Path.saves` | Asked where an attack or held harm would take the character to 0; says the HP left | S12 Ninth Life, Last Breath, Sanctuary; S14 Unbroken |
| Counts as another affinity | `Path.counts_as` | Weakness, resistance and that affinity's condition on a hit | S8 Radiant Edge; S9 Counterspell |
| Stop an attack with no condition | `stop` in `own/parts.py` | Says whether it may, by the rule that no foe is held for ever, and notes it | S5 False Blade, False Pit, Shifting Step; stops in S9, S11, S13 and S14 |
| Use a skill that still waits | `Path.ready` | Lets this one use through | S7 Blood Scent, Bark Shell; S11 Lightning Speed |
| A foe gives in | `gives_in`, `can_give_in` in `own/shared.py` | Out of the fight, alive, counted as beaten; never an elite or a rift's last guardian | S6 Shove's drop; S12 Censure; S14 Last Warning; Snarl uses it now |

## Limits

- **One choice a move.** A skill with `choices` of its own can't carry an order in the same move.
- **One word, one skill.** Each skill's order needs a word of its own. `hit`, `hold` and `guard` are taken (Wake the Trees).
- `set_next` can't be called from `drawn`: the turn is closed by then.
- `Path.price` knows mana and stamina. A price in HP goes through `burn(..., price=True)`, which Clot can make free (S8b).
- `Path.counts_as` feeds a path that spends marks too since S8b: `Blow.also` carries what the attack counts as beside its own affinities, and `Blow.feeds` reads it.
- A rarer ability aimed at a foe that an order has just felled, with nobody else left, is refused and nothing is spent.

## What stays with one build

| Build | What only it needs |
| --- | --- |
| S6b | Built 2026-12-26. It added, for all: `Path.scene` with `fight_move`'s `seen` (a choice that the place must allow), `Path.not_with` (a choice that can't go with this foe), `Path.may_leave_out` (the first choice is the default), `Path.dodges`, `Simulation.choice` (what was chosen with the move), and `again` on a change (a skill changed twice is told twice) |
| S7b | Built 2026-12-26. It added, for all: `Path.weak` (an attack of so many points or less, after halves and quarters, does nothing), `Path.longer` (told that everything that helps you lasts a turn longer; a rule of your own that counts turns answers it, as `adapted_s7.Lasting` does), `Path.bars_flight` (why you can't run away now), `Path.on_the_way_out` (asked as you leave a fight, and a fight with nobody left standing then is won), `Path.mend_percent` (a heal's own size), `stop_until` in `own/shared.py` (stop a foe up to a set turn, by the rule that no foe is held for ever), and `Path.goes_on` now gives a number of foes, not yes or no. `adapted_s8`'s own rules that count turns are not stretched by Anchored |
| S8b | Built 2026-12-26. It added, for all: `foe_hp.mend` with the event `foe_healed` (HP given back to a foe), `burn(..., price=True)` with `effects.hp_spared` and `spare_hp` (a price in HP that a rule pays; every new skill that costs HP by its own rule passes `price=True`), `Path.through_walls` (its `reaches` is asked about a foe behind a wall or under water too) and `Blow.also` |
| S9b | Built 2026-12-26. It added, for all: `Path.near` (a roll that fails by this little is a Success at a cost), `Path.before_roll` (told of a fight move's choice before the dice), `Path.grips` (whether a hold's skill holds this turn, by what was chosen), `Path.got_away` (told that you left the fight), `adapted_talents.see_roll` (how good the next roll will be), and `no_block: 1` on an `own` effect (a block skill that stops nothing itself) |
| S10b | Built 2026-12-26. It added, for all: `loot.rob` and `loot.has_loot` (take now what a foe would leave, once), `run` on a Move skill's `own` effect (its bonus to running away, in place of its size's), and `Act.move` (the move as `fight_move` names it) |
| S10c | Built 2026-12-26. It added, for all: a fight that was left can go on (`engine/comeback.py`). `LeftFight.again` in `state.py` says what lasts over the break, so a new field on `Foe` or `Fight` is settled there |
| S11b | Built 2026-12-26. It added, for all: `Path.unarmoured` (the armour the character wears protects them from nothing now). Breaking a spare item is `options` from the pack with `picked`, and an attack that a rule stops for a price is an order with `order_price`; both needed nothing new |
| S12b | Built 2026-12-26. It added, for all: a skill whose hit wakes nobody and gives nobody away (`own_paths.quiet`, the param `quiet`); a floor of 1 HP under everyone while `Fight.holy` is on, kept in `foe_hp`; falling at a turn's end (`combat.brought_down`); a step an attack makes by itself before it is aimed, in the preview too (`Path.steps_to`); foes kept apart without a wall (`BANK`, `APART` in `state.py`, `rare_foes.no_wall`); a long version asks for no choice (`own.check(long=)`) |
| S13b | Built 2026-12-26, with no new hook. For all: a tie can share a foe's fall (`Tie.shares`, `falls`), and `kit_base.once` in the scripts is where a kit gives the orders and answers a new skill needs. A condition that a rule puts on in `after_tick` goes back as a `Later`, or the turn's end wipes it |
| S14b | Built 2026-12-26. It added, for all: `own_hits` on an `own` effect (a Strike does this many hits whatever its rarity) and `guard_stops: 1` (a foe that blocks loses nothing to it), `Path.choice_bonus` (a choice before the roll that changes the odds, on the check and on the card), `Path.warns` (a line on the odds card about what this move costs or ends), `Path.most_hits` (your attacks do so many hits at most), `Blow.spare` (the hits a fallen foe did not need) and `gain_stamina` |
| MF15.S7b | Built 2026-12-26. It added, for all: `Path.picked` (a skill's own choice, told to its rule before the move is played and on the card, so that `extra_hits`, `ignores_guard` and the like can use it) |
| MF15.S8b | Built 2026-12-26. It added, for all: `effects.dismiss_body` (sends home whoever stands beside the character) and `effects.CREATURE`, which `helpers` counts, so a rule that asks whether someone fights beside you sees a summoned creature too |
| MF15.S9b | Built 2026-12-26. It added, for all: `Path.idles` (an order that makes the whole turn one of doing nothing), `Path.takes_turn` (the character loses the next turn), `Path.landed` (told that a two-turn spell has landed), `effects.put_off` (harm that comes later, each foe's part apart), `foe_hp.outside` and `lets_land` (what a foe loses waits, then lands at once), the event `waits_shortened`, and `rare_field.elsewhere` (no attack reaches you). `Path.brought_down` is now told of a kill by any skill of its row; `sim.by` says which |
| MF15 builds | Being told that a foe fell; late hits (Illusion, Time) |

**Back Way (S10) was a slice of its own, S10c**, as it opens a finished fight again: how a fight ends, its pay, its loot, saves and the Table page.

## Which builds can run beside each other

Read from the drafts and the code each still has to change, not tried. Every build adds one line to `own/__init__.py` and changes `RULES_VERSION`, HANDOFF, DECISIONS and `tests/fixtures/skills_without_a_line.yaml`; those merge by hand in a minute. These pairs change the same code, so they run one after the other:

- **S7b and S9b:** both change what happens when running away works.
- **S8b and S12b:** both change how a foe's HP is kept.
- **S6b and S7b:** both take changed rows out of `world/data/adapted/s10.yaml`. Small: they may run together if the second merges main first.

Every other pair is safe. Three at a time (D-251), the Common ones first: **S6b, S8b and S9b; then S7b, S10b and S13b; then S11b, S12b and S14b.** An MF15 build takes a place in any of them.

## Drafts compared with each other

All ten drafts were read side by side on 2026-12-26. One pair had the same rule:

- **Thick Hide (S7) and Unbowed (S12)** both took less damage the more you were hurt, for the rest of the fight. Unbowed keeps it, as the rarer one. **Thick Hide is changed:** weak attacks do nothing to you, until a heavy attack that costs you HP splits the hide. Built and measured in S7b; its knob is `weak`.

Near, and left as they are because a player would use them differently:

| Skills | The difference |
| --- | --- |
| Bind the Blade (S11), Maul (S14), Constrict (S12), Crushing Grip (S5) | Hold by blocking; hold by attacking while the others hurt you more; squeeze a foe that is already held; hold for a price while you do something else |
| False Blade (S5), Turn the Blade (S10), Suggestion (S9) | An attack that makes a foe block; a full block that does; a hold after which you pick attack or block |
| Turning Wind (S6), Hackles (S12), Granite Hide (S7) | Plain attacks miss; heavy ones do as much as plain; the next heavy one does half |
| Last Warning (S14), Censure (S12) | A badly hurt foe gives in at once; any foe gives in the third time |
| Blink (S9), Shifting Step (S5), Strike from Behind (S13) | Behind a foe or out of the fight; one foe becomes your wall; lasts while you stay on that foe |

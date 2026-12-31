# One unique Talent at the start, feats from levels (MF18.S11)

- **Status:** Approved by the owner 2026-12-27 (D-261, round `questions-unique-talents-1`: every recommendation, no veto). S11a is this design; the build slices are below.
- **Asked for** (owner, 2026-12-27): "I thought talents were supposed to be just a single start of game thing. Anything earned on levels should be akin to feats. Talents should be completely unique for everyone and at least moderately useful. Maybe talents should be tied to their affinity combination in some way but have like a bunch of different ones to modify things in unique ways) and feats should be the ones gotten it upgraded semi regularly (less often than in current gameplay at least)".
- **To try on a phone:** https://claude.ai/artifact/SnNjqANkJqbu3S9XHZMp5h (`mockups/unique-talents.html`). **All the parts:** `unique-talent-parts.md` (S11c, approved).
- **Read with it:** D-256, D-257, `new-talents.md`, D-207 and D-217 (Fated), D-251 (the 85 % line), `docs/names.md`.
- **Fights behind it:** `docs/playtests/unique-talents-2026-12-27.md`, and for the parts `docs/playtests/unique-talents-parts-2026-12-27.md`.

## Answer

A character gets one Talent, at the start, built from their own affinities, and no other character ever has the same one. What levels bring is called a **feat**: a new one at Levels 3 and 9, and one held grows at Level 6. That is 3 times by Level 9 where it is 5 today. The ordinary Talents of today become the feats, rules unchanged.

## The Talent

1. **Three parts.** A *moment* from one affinity ("when you attack right after a turn in which you blocked"), a *change* from another ("you may move every mark on you, or on one foe, to a foe you choose"), and a *gift* for outside fights, once a day, from a third. With two affinities the gift comes from either; with one, all three come from it.
2. **What an affinity needs:** two moments, two changes and two gifts. For 27 affinities that is 162 short texts. They make 216 Talents for one affinity, 11,232 for two and 140,400 for three, before the pairs that do nothing are left out.
3. **A moment** is something the player can bring about. It works with any skill set, or the draw leaves it out for who can't use it. **A change** lets the player do something new or bends a rule. It is never only a number.
4. **The start:** the game deals three, with three different moments and three different changes, and the player picks one. No gift needs a fight.
5. **Unique:** a Talent any earlier character of the owner had, in any save, deleted ones too, is never dealt again. In the world, nobody else has it either.
6. **Limits:** a change marked strong works once a fight if its moment comes often. A change with no foe left waits for the next fight, until the next full rest. Pairs that do nothing for the character are not dealt, as D-197 does now.
7. **Its name** is made from its parts ("Kind Seed", "Sudden Echo"). The player may rename it, as now (A11).
8. **It never grows with a level.** It grows with a new Tier. How is settled before anyone nears Tier 2, as D-197 already left open.

## Inventive Formula

The Inventive + Formula pair replaces its usual trigger and gift with one technique. Existing saves keep their Talent id, name and combat history. The old gift suffix has no effect on this pair. Other combinations still use their own gifts.

- **In a fight** the first move can already use it. Choose a normal spell and add `formula:<second skill id>` under the held Talent id in `talent_says`. Choose Conjure Weapon first to name its shape. The second spell must be available and able to resolve on its own (attack, bind, sense, mend or defense). Use the normal costs and one roll. A miss still spends the attempt. If the first spell drops the target, call out any follow-through and name the next foe.
- **Outside combat** the clock runs for sixty game minutes from the cast, independently of fights. Send a single `cast` with a second `formula` object containing `skill`, `purpose` and `target`. Put the harder check first. When neither spell requires a check, roll nothing. Invalid pairs spend nothing. Leave off additional weaves.
- **Interactions** follow the actual spells, target and surroundings. Use the engine's damage, conditions and costs. Explain a resulting physical advantage in the narration when one follows. An attack and a heal can simply do both jobs. No extra damage for a clever name.
- **Example** — Conjure Weapon (spear) plus Mana Blade prepares a spear with two empowered attacks in a single field cast. A subsequent thrust spends one of them. Casting on an already prepared weapon refreshes the edge without stacking charges.
- **Checks** — Run `uv run pytest tests/engine/unique -k formula` for the first exchange, the hour boundary across a reload, field checks, a miss, wards, healing, weapon preparation and elemental reactions. For a manual test use a throwaway save. Confirm the character card offers the new rule, a single cast charges both pools, and a second field cast is refused before the hour passes.

## Feats

- **Rhythm:** 2 gear, **3 a feat**, 5 gear, **6 a feat grows**, 8 gear, **9 a feat**. Levels 4 and 7 bring stats and the free point only.
- **Which:** the ordinary Talents of today, the 18 built in S3c and the 6 of S3d. Their rules, texts and two ways to grow stand (D-257).
- **An offer** stays three: one for fights, one for outside, one that works with the Talent or a feat already held. A feat that repeats the Talent's gift is left out.
- **The word:** "feat" is only for these. The hidden titles stay "titles" and the big deeds stay "big deeds" on every page; the folder `world/feats/` keeps its name, since no player sees it.

## Fated characters and Legendary Talents

- The 19 Legendary Talents stay, only at the start, at today's odds (1 offer in 20, or 1 in 4 for a Fated character).
- A Legendary takes the place of moment and change and still gets a gift from the character's mix. Each goes to one character only; it comes back once all 19 have been held.
- Built Talents have no rarity, so the Fated floor (D-206) counts only affinities and a Legendary. The build finds the new least number of points, so that a Fated start stays in the upper quarter.

## Characters in play

- **Nothing is taken away.** A Talent held today becomes a feat and works as it did. A Legendary stays the character's Talent and gets a gift.
- Everyone without a Legendary is then offered three unique Talents, once, between fights.
- A choice already owed by a Level reached under the old rhythm is still given. Levels reached later follow the new one.
- Read from the saves on 2026-12-27: `MainG` (Level 4, Growth and Life) holds Pay the Toll and Lucky Pockets and has no offer open; `pantheon`, the first game (Level 4, Storm and Water, class Elementalist), holds Thunderhead Tide and is owed one Talent and one growth; `MainF` holds Know the Outcome, `ashes` Thief of Weather, `MainE` none yet.

## Strength

- **Aim:** each built Talent adds 3 to 10 wins in 100 at one of Levels 1, 6 and 9, and never more than 10. In the first test 10 of 13 pairs did; the other three get stronger changes.
- **A usual character** with the Talent, its feats and grown skills wins 81 % at Level 6 and 59 % at Level 9 in the hard fights, under the 85 % line of D-251.
- Loose Magic and the strongest S3c feats are measured again on top of a built Talent before S11b merges.

## Rejected

- **One Talent written for each pair** (351): the best single texts, but everyone with that pair has the same three or so, and three affinities have 2,925 mixes.
- **A Talent the narrator makes up:** the engine owns every number (ENG-01), and nobody could measure it.
- **Keeping today's Talents at the start and only renaming those of the levels:** not unique, and few have to do with the mix.

## Slices

One PR each, each in a fresh session.

| Slice | What | Waits on |
|---|---|---|
| S11a | This design | approved |
| S11b | Feats: the word on every page, the new rhythm, S3c's 18 as feats (PR 476), owed choices kept | nothing |
| S11c | The parts of the other 19 affinities, as a list to veto from. Texts only, so it runs beside S11b. Written: `unique-talent-parts.md` | approved |
| S11d | The Talent in the engine: moments, changes, gifts, the deal, the page; every pair of a moment and a change measured; switched off. Built: D-261 "S11d as built" | S11b, S11c |
| S11e | Fated and Legendary, characters in play, and switched on for everyone. Built: D-261 "S11e as built" | S11d |

S3d follows S11b. S7e is not touched.

**Acceptance:** two characters never get the same Talent, tested over 10,000 deals; every part is read by a test in every place it can stand; copies of all saves keep what they hold; the 85 % line holds at Levels 1, 6 and 9.

## Not known

- Whether it feels unique in play. Two characters may share a moment or a change, though never both with the same gift.
- How a player says a guess, a promise, a dare or a pretended skill (Foreseen, Promised, Loud, Feigned). Settled 2026-12-27: a small extra button beside the moves, only for who has that Talent, and it takes no turn. Built in S11d.
- Gifts are told by the narrator from their text, and are not measured.
- The changes that move marks or give a second move were only roughly copied in the first test fights; `docs/playtests/unique-talents-build-2026-12-27.md` plays the built ones.

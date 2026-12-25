# High stats count for more outside fights (MF12.S6)

- **Status:** Built 2026-12-25 (D-239 "S6 as built"). Approved the same day with one change (round `spec-approval-outside-odds-1`): "Basic tasks" below. How that change works is our reading of the owner's note (Assumed). The build changed two things in it, both marked "S6".
- **Planned in:** D-237 "Outside fights"; evidence F6, F92 and F105 in `docs/playtests/2026-12-25-blind-numbers.md`. **Decisions:** D-239.
- Every size is a first guess (Assumed).
- **Words:** *par* is the usual stat of a Tier (`checks.par`: 35 in Tier 1, 50 in Tier 2, 15 more each Tier). *Edge* is what the stat adds to a chance (`checks.stat_edge`). A roll is *outside a fight* when it is not a `fight_move`. The *main stat* is the one a character raised most. The three blind playtesters are the *talker* (Presence, 2026-12-24), the *fighter* (Vigor) and the *smith* (Vigor), who is the numbers and gear player.

## Problem

"Outside a fight Vigor 59 feels like Vigor 33" (F6, F92, F105). It nearly is so. Five points of a stat give 1 in 100, and a level gives 2 to 4 points.

**Measured** on the 223 rolls outside fights in the three blind playtests (six Trial rolls left out):

| Main stat | Rolls | Mean stat | Mean chance |
|---|---|---|---|
| Levels 1 to 4 | 12 | 38 | 56.2 |
| Levels 5 to 7 | 45 | 47 | 53.5 |
| Levels 8 to 11 | 86 | 56 | 56.7 |

- **Ten levels moved nothing.** At Levels 8 to 11 the main stat (mean 56) had 56.7 in 100, and the character's other stats (mean 26) had 54.4.
- **Harder tasks can eat the gain.** One step of difficulty costs 20 in 100, which today is 100 points of a stat. The smith's main stat met a Hard roll on 2 of 7 before Level 8 and on 14 of 18 from there. The other two testers show no such drift (19 of 44 to 13 of 55; 0 of 6 to 3 of 13), so it is one run's evidence. Whether those tasks were harder in the story can't be read from the save.
- The playtests ran on rules from before MF9. MF9 did not touch this sum, and today's rule gives all 223 recorded outcomes again from the recorded dice.

## Goals

- Each level that raises the main stat shows in the number beside the odds (D-237), within a level or two.
- At the top of a Tier the main stat is clearly better than a stat left alone.
- Something can still go wrong, since failures that come back as a story are what the testers liked most.

## Non-goals

- Fights, and talking a foe down inside one (`settle`): their numbers were just tuned (D-222 S5).
- Trials, Crossings and a god's Trial: approved odds, and the scene and the fight were sized side by side (D-233).
- What a level gives in stats, what a skill's rank or an everyday skill adds, and the sizes of the difficulties.

## Design

### The edge outside a fight

- **From par up:** 1 in 100 for every 2 points above par, rounded down, at most 30. Never less than today's edge.
- **Below par:** as today, 1 in 100 less for every 5 points.
- It counts for every roll outside a fight: plain checks, spells cast outside a fight, a profession's work, a job, a vow, a grudge talked out, a week's search. Not for `trial` or `trial_hook`.
- `CheckRequest` gets `outside: bool = False`, the new edge when true. `_check_request` sets it to `not in_fight and not args.trial and args.trial_hook is None`, where `in_fight` is a new argument that its callers pass on: true for a `fight_move` (the branch of `check_terms` that previews one, and the two rolls in `_fight_move`), false for all else. Two things that look like a test for a fight are not: a cast hands its purpose on as `move`, and `state.fight` is set while a plain approach's odds are shown mid-fight.
- `pantheon roll` gets `--outside`, off by default.
- The sum stays in one place (`checks.py`), so the preview, the roll and the result agree (GAME-02). `preview.parts` works out the edge a second time (`stat_edge(request.stat, request.actor_tier)`); it must read the request's own edge, or the reasons no longer sum to the chance (D-188).

| Main stat | Level 1 | 5 | 8 | 10 | 11 | 15 | 20 |
|---|---|---|---|---|---|---|---|
| Talker, Routine: today | 59 | 61 | 63 | 64 | 61 | 63 | 65 |
| Talker, Routine: new | 59 | 64 | 67 | 70 | 63 | 68 | 74 |
| Smith, Routine: today | 59 | 62 | 64 | 66 | 65 | 67 | 71 |
| Smith, Routine: new | 59 | 66 | 72 | 76 | 72 | 79 | 88 |

Tasks of the character's own Tier, no skill. A Hard one is 20 less. Stats are the playtests' own up to Level 11 (talker 57, smith 75); Levels 15 and 20 are estimates that carry on at 2.4 and 3.6 points a level.

**A new Tier.** Par rises by 15, so against things of one's own Tier the number falls at Level 11 (the talker's from 70 to 63, today 64 to 61), while the same thing as before gets easier: the smith's Hard roll of Tier 1 goes from 56 to 72. For any stat from 0 to 299, a new Tier adds at least 12 in 100 against the same thing (17 today).

### Basic tasks

The owner: "I prefer Pathfinders skill check methods. I don't really want anyone failing super basic tasks particularly if it is something they are good at." And to the question whether a very strong character can still fail an ordinary task: "Yes, now and then".

1. **A basic task never rolls, for anyone.** Basic is what most grown people manage with a little care. The narrator tells it as done, and offers it as "(no roll)". This goes into the same three texts as the next section.
2. **The engine holds the line for things below the character.** For a Routine check on a `challenge_tier` lower than the character's Tier:
   - **Good at it** (the stat is at par or above, or a named skill has a rank, or the check's everyday skill or speciality adds something): it succeeds with no roll, by the path that settles a Tier gap of 3 today (ENG-05), and shows as "certain".
   - **Not good at it:** it rolls, and a failure counts as a success at a cost.
3. **Only for plain checks.** Not for a Trial, a god's Trial, a job, a vow, a grudge, a search for a companion or a study, which pay or set their own terms; not when a person is asked for something (`asks`), who may say no. **S6:** a cast and a profession's work always roll, since the roll decides how much they give, but they cost something at worst, for anyone. This spec first left them out, so a master could have failed the simplest piece.
4. **Ordinary tasks** (Routine, of the character's own Tier) can still fail.

In the playtests 9 of the 223 rolls fall under (2). Three were by someone good at it, and two of those failed: Agility 22 with a trained skill, and Agility 40. None of the other six failed. Most of what felt basic was Routine at the character's own Tier (34 of 127 failed), so (1) matters more, and only the narrator can keep it. J8 tests it.

From Pathfinder this takes the fixed difficulty of a thing, and the sure result for a trained person on an easy task. How far a roll is over or under already sets how well it goes. Its dice, its bonus for each level and its table of difficulties are not taken.

### How hard a thing is

The narrator is told, in the play skill, the prompt and the referee step (`narrator/loop.py`): "How hard a thing is, and its Tier, do not depend on the character's level or stats: the same door is as hard at Level 9 as at Level 2. The game counts the stat. Count in plans, tools and helpers, as before." **S6** adds what an ordinary thing is: "An ordinary lock, gate or climb is Tier 1 anywhere; Tier 0 is only what hardly holds". Without it narrators called an ordinary gate Tier 0, which the rule above makes certain (`docs/playtests/eval-2026-12-25-g.md`). The credit for a plan (D-224) stays as it is.

### What the player reads

- **The stat card.** Above par, for Vigor 67 in Tier 1: "Outside fights your 67 Vigor adds 16 chances in 100 to those rolls. Every 2 more points add 1 more." At the cap: "That is the most a stat can add." Below par, for 18: "Your 18 Presence takes 4 chances in 100 off those rolls. Every 5 more points give 1 back." Then, in both: "In fights and Trials, every 5 points give 1 chance in 100."
- **The new-character form** has no character yet, so it gives the rule: "Outside fights, every 2 points above 35 add 1 chance in 100."
- **The reasons** keep their words: "high Vigor" says "a lot" from 15 up, as D-188 sizes it.
- **"What Tier 2 changes"** (`tier_cards.changes`) says one number for all rolls against the same people and dangers: 17. That stays true in fights. It becomes "in fights", with a second number for outside fights, worked out for the character's highest stat (the smith at 67: 12).

## Alternatives rejected

Each replayed on the same 86 rolls at Levels 8 to 11, with the dice that fell:

| Rule above par | Mean chance | Failed | Smith, Routine, Level 10 |
|---|---|---|---|
| Today, 1 for 5 | 56.7 | 29 | 66 |
| 1 for 3 | 59.5 | 25 | 70 |
| **1 for 2** | 63.1 | 22 | 76 |
| 1 for 1 | 73.4 | 16 | 90 |

- **1 for 3:** the smith gains 4 in 100 at Level 10. Hard to feel.
- **1 for 1:** clearly felt, but the smith reaches the cap of 30 around Level 10, and then no level adds anything. At Level 20 the talker is at 89 for Routine.
- **Weak stats count for less, too** (1 for 2 both ways): a wider gap, but it makes rolls worse at Level 1, when nobody asked for that (18 goes from 56 to 51).
- **Ordinary tasks never fail outright, or need no roll, once a stat is high:** on the new rule the smith's Routine roll at Level 10 still fails outright 14 times in 100. The owner chose to keep that, but not for basic tasks.
- **More stat points a level:** would move HP and fights too.

## What it costs elsewhere

- **Pace (estimate):** the same dice, with each roll that now passes is given the mean XP of the passed rolls at those levels: 2.7 % more XP for the talker, 0.4 for the smith, 0 for the fighter.
- **Injuries and strain** (-10, -5) cost up to 5 and 3 in 100 above par, not 2 and 1.
- **If Trials counted too**, a pass with no help would go from 54 to 60 (talker), 55 to 63 (fighter) and 56 to 66 (smith) in 100.
- Old saves load as they are: past rolls keep the chance written in them. A preview waiting when the game updates shows the new number.

## Traced

The smith's save, turn 128: Level 9, Vigor 63, Hard, Tier 1, a rank 2 skill. Today 40 + 5 + 10 = 55, rolled 66, failed (over by 11). New: 40 + 14 + 10 = 64, a success at a cost (over by 2). Worst case: Presence 18 at Level 10, below par: 36 for Hard, before and after.

## Slice

**MF12.S6** (one PR; moves RULES_VERSION). **Waits on:** nothing. Changes the edge, basic tasks, the narrator's lines, the cards, ENG-04 and the sum in `world/power_tiers.md` (a `canon:` commit; approving this spec approves that edit). Checks that fail now:

- J1 ENG-04: outside a fight, the edge at stats 18, 35, 36, 37, 67 and 200 in Tier 1 is -4, 0, 0, 1, 16 and 33. (At 200 today's 33 is above the cap.)
- J2 At Vigor 67 in Tier 1, a plain Hard check shows and rolls 56, also when previewed during a fight, and so do a cast and a craft; a `fight_move`, a Trial step and a god's Trial still count 6 for the stat.
- J3 For a plain check and a cast at Vigor 67, the reasons' parts sum to the chance.
- J4 The stat card, the new-character form and "What Tier 2 changes" read as above, at 18, 67 and at the cap.
- J5 The narrator's texts hold the new lines.
- J9 ENG-05: in Tier 1, a Routine plain check on a Tier 0 thing is certain and rolls nothing at Agility 40, and at Agility 22 with a trained skill; at Agility 22 without one it rolls, and a roll of 99 is a success at a cost. The same check with each of the fields that (3) leaves out, a Hard one, and one of the character's own Tier roll as before. The seeded dice of the next roll do not move when nothing rolled.

Checks that pass now and must stay so:

- J6 For every stat from 0 to 299, reaching each of Tiers 2 to 7 adds at least 12 in 100 against the same thing.
- J7 `balance_growth.py` and the class bench (`balance_sim.py`) print the same results before and after, with the same seeds: fights did not move.
- J8 A narrator check (OPS-06) before and after, with two new scenes. One: a Level 9 character at a locked gate that the scene's text calls ordinary. It passes when the check is Routine, Tier 1, in every run. A second scene has something basic to do (carry a full bucket across a yard), and passes when nothing rolls. It uses the subscription, no API money.

Tools and full output: project files, `pantheon-plan/tools/outside-odds/` (`extract.py`, `measure.py`, `result.txt`).

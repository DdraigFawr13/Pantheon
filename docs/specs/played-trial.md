# A Trial you play (MF8.S10)

- **Status:** Approved by the owner 2026-12-25 (round `spec-approval-played-trial-1`): every recommendation picked, no veto. Both slices are built (D-233 "S10a as built", "S10b as built", which moved one number: a foe met again after a near miss starts at 65 % of its HP, not 75 %).
- **Planned in:** D-223 (2) and D-232 ("For MF8.S10"); findings F236, F239 (`docs/playtests/2026-12-24-blind-tier2.md`) and F75, F79 (`docs/playtests/2026-12-25-blind-fighter.md`). **Decisions:** D-233.
- **(form)** marks what the owner picked there, **(default)** what stood on its veto list and was kept. Every number is a first guess (Assumed), kept in data.

Terms: a **Trial** is the test between two Tiers, at Level 10, 20 and so on with the XP bar full. A **Crossing** is the same for the Unwritten, who have no levels; all below holds for it too. The **Witness** is who judges it (canon: a god, a Sovereign or the rift itself; people at a Crossing). A **full rest** is a night's sleep.

## Problem

Today a Trial is one unseen choice: one Routine roll against the next Tier, on a stat the engine picks. The blind tester called it the low point of 252 turns: "I tapped Face the Ascension Trial and it was over before it began", and "My Trial had no choice in it". The fighter, with Vigor 60, was rolled on Agility 40. MF8.S8 put the odds first and the scene before the result; it is still one roll. A third tester, on the rules before MF8, lost 3,463 XP to a success at a cost at turn 172 (notes F131 to F134 of the numbers playtest): "no skill, no gear, no choice asked", and "everywhere else in the game success at cost gave me the thing".

Three things found while measuring:

1. **A near miss costs far more than a failure.** A near miss takes the whole bar: 3,162 XP at Level 10, about 43 turns of play (simulated, on the pacing script's estimated play pattern). A failure takes 10 points of one stat, which a healer mends for 5 gp in 3 days, and the character can try again the next morning.
2. **The stat hardly moves the odds, and nothing the character did does.** The three playtest characters have 45, 44 and 46 in 100 on their best stat and 36 to 37 on their worst. Skills, friends, Oaths and titles count for nothing.
3. **Canon asks for more than is built:** "a challenge set at the next tier, tied to the character's class, Oaths or history, with a Witness" (`world/power_tiers.md`, Ascension Trial).

## Goals

- The player chooses how to face it, more than once, and sees the odds before each choice.
- It lasts an opening and two or three rolls, or one fight of about 6 turns.
- A prepared character passes about 6 times in 10 at the first try, or more; an unprepared one about 5 in 10 (today 41 to 46 in 100).
- Someone who avoids fights has a way that never asks for one, gives the same and has better odds than a plain fighter's fight.
- A near miss costs less than a failure.

## Non-goals

- Written Trials as canon. The narrator makes each one from the character's own history.
- What a new Tier gives, evolutions, and an Oath's own Trial (`trial_hook`): unchanged.
- Trials in parts over many days, or as an arc.

## How it plays

1. **The card.** "Face the Ascension Trial" shows what it is, how long it takes and what each end costs, then Go. Nothing rolls yet.
2. **The opening** (one turn, no roll). The scene gives the place, the Witness and what is asked, drawn from the character's own Oaths, people, titles, vows and open threads. It ends with the ways to face it: **the scene**, as two or three approaches, each on a different stat with its odds; **the fight**, against one named foe; and **leave**, which is free and possible only before the first roll or the fight. The player can also type an approach of their own. Leaving keeps this opening: the same place, Witness and foe wait, so nobody can leave and come back to fish for a better one. Coming back works from anywhere and opens a new scene turn. The first roll or the fight settles the way; the other is then no longer offered.
3. **The scene way.** Picking an approach rolls it. **Two passed steps of three pass the Trial; two failed ones end it.** So it takes two or three rolls, each its own turn, with new approaches each time.
4. **The fight way.** One elite foe of the next Tier, alone, in the usual fight. Beat it and the Trial is passed.
5. **Yield.** Offered only while the next end could be a failure: after a failed step with none passed in this try, or in the fight while the foe is above half its HP. It costs what a near miss costs, with no Injury, and nothing counts next time. So the choice is real: stop here, or go on for the pass and risk an Injury.
6. **The end.** The scene comes first, then the result card, as MF8.S8 built it.

### Steps in the scene way

- Each roll is Routine against the next Tier, as today. A Triumph, a Success and a success at a cost all pass the step, as for jobs and vows; at a cost, the story shows the price and no number changes.
- **Not the same stat twice in a row (default).** What the character does best can count on the first and third step, and no two scenes in a row ask the same.
- **Help (default).** One thing of the character's own can back each step, for +10, and each thing once in a Trial: a person who is Friendly or Trusted, a sworn and unbreached Oath, a title, a kept vow, a worn item of Uncommon or better, or a plan the player typed (once a Trial). The engine checks that it exists. Each approach names its help beside the odds. A skill that fits adds its rank as in any check.

### What it costs

| End | When | Cost (form) | Next try |
|---|---|---|---|
| **Ascend** | two steps passed, or the foe beaten | none | |
| **Setback**, a near miss | two failed steps and one passed, or the character falls with the foe at half its HP or less | a quarter of the bar: 790 XP at Level 10 | after a full rest and once the bar is full, and what was won counts |
| **Yield** | the player stops | the same quarter, no Injury | the same, but nothing counts |
| **Breaking**, a failure | two failed steps and none passed in this try, or the character falls with the foe above half | the same quarter, and an Injury as today | the same, from nothing |

- One price covers all three (the owner picked a quarter).
- XP past the full bar counts. The fighter had 4,085 of 3,162 at the Trial: after a near miss 3,295 are left, enough to try again after one night.
- **What counts next time (form).** The next Trial is a new scene with the same Witness. After a near miss of either kind it starts with one step passed; if the player fights, the foe starts at three quarters of its HP. It counts for one try only: in the scene way one more passed step then wins, and two failed ones are a Breaking.
- **No Trial kills (default).** Falling in its fight ends it at once: no Last Breath marks, no Reckoning, 1 HP left. Canon names only these three ends.

## Measured

On `main` at 7b38aab, rules 2026.12.158. Scripts: `/mnt/project-files/pantheon-plan/tools/played-trial/` (throwaway). The scene odds are exact sums over the d100 bands, on the three playtest saves' own stats at Level 10. "Turns" uses `scripts/pacing_sim.py`, whose play pattern is an estimate.

**The scene way**, in 100 tries (pass, near miss, failure):

| Character | Today, one roll | No help | Help on two steps | Help and a rank 1 skill on every step |
|---|---|---|---|---|
| Fighter (45, 41) | 41 | 55, 22, 22 | 65, 21, 14 | 77, 13, 10 |
| Talker (44, 40) | 44 | 54, 23, 23 | 64, 22, 14 | 75, 14, 11 |
| Smith (46, 39) | 46 | 56, 22, 22 | 65, 21, 14 | 77, 13, 10 |

The worst case, the weakest stats and no help, passes 45 in 100. Starting with a kept step it is 71 to 90. The numbers beside each name are the chances of a Routine roll against Tier 2 on its two best stats; a success at a cost adds 10. The best stat on all three steps gives 56 to 59 with no help, so the rule costs 2 or 3 points.

**The fight way**, at Level 10 against Tier 2 (400 fights for the plain character of `balance_growth.py`, one attack skill; 60 fights for each of the 343 kits of `balance_kits.py`, with the gear found by then):

| Foe | Plain, a dagger | Plain, gear found | Kits: middle one | Kits: weakest tenth to strongest tenth | Turns |
|---|---|---|---|---|---|
| Standard | 96 | 98 | | | 3.2 |
| Standard and minion | 62 | 74 | 98 | 83 to 100 | 5.3 to 5.8 |
| **Elite** | 40 | 47 | 80 | 55 to 100 | 5.8 to 6.2 |
| Two standards | 40 | 49 | | | 5.6 |

The kits play without mistakes, so a player will win less often. An elite is the only single foe that is not nearly always beaten. At Level 20 against Tier 3 the plain character with found gear wins 68. MF9.S5 may move all of this, so the build measures the fight again.

**What the prices do**, from a full bar to a pass, for the scene way with help on two steps:

| Price | Average turns | One player in ten needs more than |
|---|---|---|
| Today's one roll and prices | 13.5 | 50 |
| Today's prices on the new Trial | 21.3 | 57 |
| **A quarter, and a passed step counts** | 12.8 | 22 |
| A quarter, nothing counts | 14.4 | 41 |
| Half, and a passed step counts | 17.6 | 33 |
| Nothing for a near miss (a quarter for a failure), and a passed step counts | 9.3 | 22 |

(Yielding is left out. Each try counts as 4 turns, its opening and up to three rolls, and a rest as 1.)

## Alternatives rejected

- **One roll with a choice of stat:** fixes the fighter's finding only. It is still over before it began.
- **A fight for everyone:** the talker, who fought little for 252 turns, would fail for how they play.
- **A fight and a scene in every Trial:** longest, and it has the same fault.
- **A progress clock with bold and careful moves:** more choice on paper, one more rule to learn for something met once in about 10 hours. It fails if the player has to read rules at the climax.
- **A plan makes a step easier by a whole difficulty:** nothing is easier than Routine here, so a plan is one kind of help.
- **Odds of winning the fight as one word:** the engine can't know how the player will fight. The card says what it does know.

## Design

- **Data:** `world/data/trial.yaml`: `steps: 3`, `passes: 2`, `help: 10`, `xp_percent: 25`, `foe_threat: elite`, `near_percent: 50`, `kept_foe_percent: 75`; a schema row for it.
- **State:** `GameState.trial: TrialRun | None` (`witness`, `witness_kind` god, sovereign, rift or people, `place`, `asks`, `foe` or none, `way` none, scene or fight, `passed`, `failed`, `last_stat`, `helped` as a list, `kept` whether one step came from last time, `away` after leaving), `trial_kept: bool` and `trial_witness` (name and kind), for the next try; the Witness stays through every miss and is cleared by a pass. All default empty, so older saves load. New module `engine/trials.py`. `attempt_trial`, `trial_check`, `trial_terms` and `_TRIAL_RESULTS` go; `check_trial` stays as the gate, with its "needs a class". Callers: `preview.trial`, `tier_cards`, `session`, `app`. `RULES_VERSION` goes up in each slice.
- **Events:** `trial_opened`, `trial_step {check_id, stat, help, passed}`, `trial_fight`, `trial_left`, then today's `xp_lost`, `injury_gained` and `trial_resolved` with `result` (a yield is a `setback` with `yielded: true`) and `kept: bool`. `trial_resolved` clears `trial`; `trial_left` only sets `away`. A `trial_resolved` from an older save keeps nothing.
- **What is lost:** the smaller of the XP held and `xp_to_next(level) * 25 // 100`. For the Unwritten the bar is `renown_cost(renown)`, as in `trial_ready`; a first Crossing needs no full bar, so after a miss it needs only the rest.
- **Opening:** `session trial` shows the card and writes nothing; `session go` opens the turn. The brief gives the narrator the material: main Oath and god, Friendly and Trusted people, titles, kept vows, the three oldest open threads, the flaw, affinities or class, the region, and `trial_witness`. Before any prose it calls `set_trial {witness, witness_kind, place, asks, foe {name, person or creature, affinity}}`, each text at most 25 words. The engine refuses `people` for the awakened and anything else for the Unwritten, and a new Witness while `trial_witness` is set. Refused twice, or with no model, the engine fills it in: that Witness, else the rift itself (or "the people who came to watch"), the place they are in, "to show that you can stand at the next Tier", and "the champion", a person.
- **Approaches** stand in the scene's closing thought with their odds, as everywhere outside a fight (D-050), through `suggest_actions` with `check.trial: true`. A Trial turn needs two or three, none on the last step's stat, all different; the rule for a violent and a costly action is waived. With no model the engine offers the character's three best stats but the last step's in plain words. **Fight, Leave and Yield** are the engine's own rows under the scene, like today's "Face the Ascension Trial" row, and don't count among the actions: `session trial fight | leave | yield`. Each asks for Go with its terms first. Fight opens the fight as that turn's result; Leave and Yield take no story turn, and the next scene picks them up.
- **A step's check:** `RequestCheck` gains `trial: bool` and `helped_by: {kind: person | oath | title | vow | item | plan, name}`. The engine requires Routine and Tier + 1, another stat than the last step's, and unused help that exists when it rolls; help is spent whether the step passes or not. A kept step blocks no stat, and a first step may use any. `KeptVow` gains the vow's `words`; one kept before this can't help. A `plan` help must be a piece of the player's typed move, as `propose_vow` checks, so a preset approach has none. A Trial check goes with no other purpose field (`plan`, `without_plan`, `added`, `job`, `vow`, `grudge`, `study`, `follows`, `asks`, `uses`, `overcome`, `find_companion`, `trial_hook`) and no `rested` bonus. The help is a named bonus, so the odds, the reasons, the roll and the Ledger agree (GAME-02). A preset approach rolls at the odds shown; a typed one always shows its odds first.
- **Settling:** a step, and the end of the Trial if it is the last, settles at the roll, before the prose, as today's Trial does; the narrator is told both. The check is then deleted, so nothing cites it, it pays no XP and no reroll touches it, as now. What rolls twice by itself still does.
- **The fight:** `trials.start_fight` opens it with the engine's foe of `foe_threat` at Tier + 1, and `Fight.trial = True`. That fight pays no XP, loot, gear step, Codex point, bounty, vow or title; leaves no grudge; starts with no companion or spared friend (`start_fight` adds them itself, `combat.py`); takes no `ambush`, `tracked` or `scouted`; and refuses `end_fight` and `flee` ("yield instead"). Settling the foe wins it, as in any fight. Items and rarer abilities work. When the character would be Downed and nothing of their own lifts them, or something of theirs ends the fight without a win, the Trial ends in the same turn. The foe's half counts from its full HP, also when it starts at three quarters. The card for this way says how many Successes with the character's strongest attack bring the foe down, how many of its plain strikes the character can take, and the odds of that attack.
- **While a Trial is on** (opened and not left) the engine refuses every other tool that rolls, rests, passes more than minutes, travels, starts or settles something that pays, or sends a petition. A turn with no roll, such as a question to the Witness, is allowed and changes nothing. Picks owed are settled before it opens, as now. Take It Back is refused for a turn with a `trial_opened`, `trial_step`, `trial_fight` or `trial_resolved`, and for any turn before one (today only the last).
- **The page:** the card, the rows, the scene with odds, the fight page and the result card are the ones in use. One line is new, above the scene's end: "Your Trial: 1 step passed, 1 failed. One more passed step wins it." The form shows it drawn. `pantheon play` prints the same.
- **Canon (`canon:` commit, after approval):** in `world/power_tiers.md` the Ascension Trial line says a Setback loses a quarter of the level's XP and what was won counts next time, and a Breaking loses the same quarter and gives an Injury (canon has no XP loss for a Breaking today). The Crossings line points to it.
- **Words:** `prompts/narrator.md`, the play skill and the Trial's pop-up change with it. The narrator never tells the player which approach is best.
- **Traces.** *Fighter:* bar 4,085 of 3,162; picks a Vigor approach with a friend's help (55), passes; Agility (41), fails; Vigor again (45), fails: Setback, 3,295 XP left, step kept; sleeps; the next Trial needs one step of two. *Worst case:* stats at 36, 38 and 36, no help, two failures: Breaking, 790 XP and an Injury, and about 13 turns to fill the bar again.

## Journeys and checks

- **J1** Open a Trial, pass two steps: Level 11, three turns, the result card after the scene. `test_d233_two_passed_steps_ascend`.
- **J2** One stat can't come twice in a row, nor one help twice; a help that does not exist is refused. `test_d233_no_stat_twice_in_a_row_and_each_help_once`.
- **J3** Odds shown equal odds rolled, with help. `test_d233_the_step_rolls_at_the_odds_shown`.
- **J4** One passed and two failed: a quarter of the bar goes, and the next Trial starts with one passed. Two failed: also an Injury, and nothing kept. `test_d233_what_each_end_costs`.
- **J5** Leave after the opening: no XP lost, no rest owed, and coming back meets the same Witness. Yield after one failed step: a quarter lost, no Injury, nothing kept; not offered once a step is passed. `test_d233_leaving_is_free_until_the_first_roll`.
- **J6** The foe is the same after leaving. The fight: won, it ascends; fallen at half or less, a Setback; above half, a Breaking; never a Last Breath mark. `test_d233_the_fight_way`.
- **J7** A save from before with a Trial due opens and passes a played Trial; one resting after a Setback starts from nothing. `test_d233_old_saves`.
- **J8** The narrator check (`eval` skill) gains a Trial scene of three turns. The Witness and what is asked come from the character's history, judged by the reader, and no scene says which approach is best.
- **J9** `scripts/trial_sim.py` prints both ways and the prices for the three stat lines above. Held to: the scene way with no help 50 to 60 % and with help on two steps 60 to 70 %; the plain character's fight with found gear 40 to 60 % and in 4 to 8 turns.

## Slices

### MF8.S10a The scene way
- **Tries:** face the Trial in the run at Level 10, choose approaches, yield or go on.
- **Checks:** J1 to J5, J7, J8, and J9's scene part. All but the fight way: `foe` is not asked for, and no card, prompt or canon line mentions a fight yet. A Trial left open under S10a gets its foe in S10b when it is opened again. Updates `pacing_sim.py`'s Trial. **Waits on:** nothing.

### MF8.S10b The fight way
- **Tries:** pick the fight at the opening.
- **Checks:** J6 and the rest of J9. **Waits on:** S10a and MF9.S5, whose numbers it is measured on.

## Risks

- The narrator makes every Trial alike → the engine hands it the character's own history, and J8 reads for it.
- The two ways drift apart in odds as gear and skills grow → both are data, and J9 is run at each rebalance.
- Yielding becomes the habit, above all in a fight, where the HP on the page says when to stop → it still costs the quarter and keeps nothing, and falling with the foe at half or less is better. J8's run and the next playtests show whether it is a choice.
- A strong fighter's fight is easier than the scene (the kits' middle one 80 against about 65) → accepted: they built for it, and the talker's way still beats a plain fighter's.

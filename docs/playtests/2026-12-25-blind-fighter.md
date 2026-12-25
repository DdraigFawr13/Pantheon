# 2026-12-25 Blind playtest as an impatient fighter

**Result: Tier 2 at turn 125, from a new character, played to turn 132.** The first blind tester needed 252 turns ([2026-12-24](2026-12-24-blind-tier2.md)). This one would open the game again, for the people and because "it does what I type". They won 21 of 24 fights and never felt their levels: "When I win big it is the roll, when I lose big it is the roll."

**Played on commit 3698f49, before MF8 and MF9.** Every note was then checked against `main` at e7454b0, where MF8.S1 to S9 and MF9.S1 are built. The table says what is still true there.

**What to fix is the owner's choice:** round `review-playtest-fighter-1` on the form inbox. It asked only about what the first round did not. The owner kept every row on 2026-12-25 (D-232); the slices are in `docs/roadmap.md` MF10.

**Read with care**

- One tester is one opinion. This character had the fated start (D-206), which is stronger than usual.
- The tester was never told that growth was the question, but every closing report answered "did I feel stronger?" unasked. Its transcript can't be read, so a leak can't be ruled out. The numbers below come from the save and do not depend on it.
- The tester is a subagent told to use the screen only; no hook enforces that.

**Cost, as reported by the agents:** narrators 268,349, 293,523, 287,010 and 315,796 tokens over the four sittings. The tester's tokens are not reported, so the total is higher. About 2.5 hours of clock time.

Method as in the first run: two agents a sitting, a narrator and a tester, on the real Table page at phone size (412 by 915). The tester skims, prefers a button to typing, takes the way with a fight in it, and aims for Tier 2. The tester's own log, with spoilers folded: https://claude.ai/artifact/XVc29TbAkDWSojxsY2KujV. Save, screens, raw notes and tools: project files, `playtest-fighter/`.

| Sitting | Turns | Level at the end |
|---|---|---|
| 1 | setup to 28 | 6 |
| 2 | 29 to 63 | 8 |
| 3 | 64 to 98 | 10 |
| 4 | 99 to 132 | 11 (Tier 2 at turn 125) |

17,546 XP in 132 turns is 132.9 a turn; the first tester made 59.8 over turns 1 to 186.

## Did the character get stronger?

Read from the save by `tools/bin/growth.py`; the whole table is `growth.txt` in the same folder.

| | Level 1 | Level 5 | Level 8 | Level 10 | Level 11 (Tier 2) |
|---|---|---|---|---|---|
| Main stat | 33 | 45 | 54 | 60 | 62 |
| Max HP | 76 | 140 | 188 | 220 | 234 |
| Mean chance to hit an elite, in 100 | none met | 62 | 58 | 62.5 | 57 |

- **Odds against elites stayed flat.** The other elite fights: 50 at Level 6, 58 at Level 7, 54 and 59 at Level 9. The Level 11 one was a Tier 2 elite.
- **Damage taken has no trend.** As a share of max HP, fight by fight: 22, 62, 16, 15, 22, 15, 12, 30, 45, 15, 0, 98, 61, 90, 0, 0, 0, 8, 92, 0, 25, 25, 10, 0. The two worst wins came at Levels 8 and 10.
- **Hits per exchange** show no steady rise. Every skill was still rank 1 at the end.
- **Gear:** a sword bought on turn 13 (5 more in 100), and the first armour on turn 94, as a quest prize. Drops were five daggers, a second sword, a second chain shirt and tonics.
- **What the tester credited:** skills, spells they wove themselves, foes weak to their element, "known foe +5", and the armour (a 5-damage hit). Not levels, the sword or loot.

MF9 answers most of this: S1 (blows stop growing with your HP) is built, S2 (gear) and S3 (monster HP) are next. These numbers go to MF9.S5 as the "before".

## Notes

85, of which 26 are titled "Liked it". The main session checked the rest below; notes about story taste, and those the tester answered themselves, are left out.

### New, and still so on `main`

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| F8, F9 | bug | The card said "Triumph, Success or Success at a cost: out of the fight. No foe attacks you this turn." The rat fell and 17 HP went | Replayed from the save at turn 6 on `main`: `foretell` gives the felled rat 0, `resolve_exchange` takes 9 HP from it. On a success at a cost every blow lands, the target's too (`src/pantheon/engine/combat.py`, `_attack_move`); only the preview drops a foe with no hits left | A foe that is down does not strike: drop it from `acting` in `resolve_exchange` as `foretell` does. It changes a fight's result, so RULES_VERSION moves. Beside MF9.S3, which edits the same code |
| F75, F79 | pain point | A Vigor 60 fighter's Trial rolled Agility 40, failed, and lost 10 Agility | `trial_check` in `src/pantheon/engine/tools.py` takes the strongest affinity's stat, not the character's best. MF8.S8 now shows the odds first, but not a choice | Let the player choose how to face it. Belongs in MF8.S10's design |
| F32, F68 | bug (wrong card) | Arc "jumps to 1 more foe" did nothing on turns 39, 50, 101 and 105 | `chain_targets` in `src/pantheon/engine/effects.py` jumps only to a foe that already has a condition; `rule_words` still prints "Arc: jumps to 1 more foe" on `main`. The skill card says it right | Say "if it has a condition" in `rule_words`. Letting Arc jump to any foe is a rule change |
| F29 | pain point | "My best move takes two waits every time and the plain ones take one" | `weave_tool` in `src/pantheon/ui/cli/session.py` refuses `confirmed`, so a weave picked from the choices or typed again always previews. The page's WOVEN row rolls at once, since its price was on it | Ask only the first time a weave is used |
| F50 | pain point | Asked for two changes on a kick, got one, "no word why" | The engine refuses Surge on a strike ("cannot carry"), and the sheet lists it with no forms | On the Character tab, say which forms each change fits |
| F22 | pain point | Overcharge shows its price, not what it gives | The turn 36 preview card (shots/370-d.png): stamina, odds and backlash only. D-227 (3) put the rule in the lists of weaves; the preview was not replayed on `main` | Add the weave's rule line to its preview |
| F42, F43, F67 | bug | The page sat on "Sent" for about 10 minutes; the narrator's question was at the top, unseen | The version comes from saved events, the open turn and dropped turns (`screen_version` in `src/pantheon/ui/cli/session.py`), so a narrator who only writes the page's `note` never unlocks it. The play skill asks for exactly that in "Finish this turn first" | Count the note in the version, and show it where the player typed |
| F40 | pain point | "I said throw him, go, and it only opened the fight" | `start_fight` belongs to the scribe step (`.claude/skills/play/SKILL.md`), so the first blow is always the next turn | Offer the typed move as the first choice, already priced. One turn for both needs a design |
| F55 | pain point | Putting an elite's fire out before the fight paid 311 XP, not 748 | The narrator started the weakened foe as standard, and `foe_xp` in `src/pantheon/engine/loot.py` pays by threat | Pay by what the foe was before a clever plan weakened it |
| F62, F27 | pain point | A "choice" with one skill in it; two offers that need a mark nothing on the sheet makes | A full rest's offer can't be declined | Allow "none of these"; put offers the character can use first |
| F1, F2, F4, F11 | pain point | Four rounds of skill pages before any story, no fighter's origin, and an Iron start with no attack | `offer_taught_skill` in `src/pantheon/engine/progression.py` draws three Common skills at random; Iron's were Polish, Forge Armour and Ward Rune. One pick for each affinity is D-214 | Always put an attack among the three, where the affinity has one |
| F14 | pain point (seen once) | The best move for the moment was not on the buttons | The narrator writes the choices; on turn 19 a crab was on its guard and Returning Blade, which ignores a guard, was left out; the narrators' notes don't say why | A rule for the narrator: one of the fight choices is the best answer to the foe's shown move |
| F15 | pain point (seen once) | Six fragments and no word on what they are for | Not traced in the code | A line on the item |
| F77 | pain point (seen once) | XP past the full bar after a failed Trial: "nothing on the screen says if the extra 785 is kept, lost, or helps the Trial" | It is kept: 4,085 XP became 923 at Level 11 on turn 125 (the bar is 3,162) | Say on the full bar that the rest carries over |
| F80 | pain point | The Tier 2 choice says "Storm Bolt skills work one size larger": "Is my kick a Bolt? How big is a size?" | `src/pantheon/engine/branches.py`. The first run's F241 met the same with Water | On each branch, name the skills on the sheet it changes and what they do then |

### Already fixed or already planned

| Notes | Where |
|---|---|
| F18 (how to reach Tier 2), F33 (Insight) | Built, MF8.S3 |
| F20, F39 (loot from the living and the mourned) | Naming built, MF8.S6; the loot list itself still shows |
| F5 (a turn opened past its story) | Built, MF8.S2 |
| F63 (told the Trial was open when it was not) | The narrator's own mistake; the road is on the page since MF8.S3 |
| F75 in part (result before the scene, no odds) | Built, MF8.S8; the played Trial is MF8.S10 |
| F12, F19, F31, F36, F61, F71 (gear says nothing, bosses drop nothing) | MF9.S2 |
| F7, F16, F24, F34, F41, F59, F60, F65, F69, F81, F82 (levels, dots, a miss does nothing) | MF9.S3 and S5 |
| F30, F51 (blows grow with my HP) | Built, MF9.S1 |

### Taste, no change proposed

Every villain turned out to be sad (F49), and a brawl became a row about scales (F56). The tester likes such scenes, and would like "one proper swine" and a fight when they ask for one.

## What must not change

The people, being allowed to stop at the last blow, failure that leads somewhere, and typed ideas that work. The tester's best moments were a foe spared, a monster mended and a plan with water.

## What the narrators met

- `take_bounty` is refused away from a board, though the person offering it stood there; `record_beat` was then refused too, so the deed could not be paid where it was done.
- A small rift the narrator invents can't use `enter_rift`.
- `introduce_npc` answers "is taken in this world; choose another name" for people the brief itself names, when the character is in another place.
- `cure_injury` passes 3 days and does not count as a full rest, so the Trial stays shut after it.
- The page's "weave 2" tap is not described in the play skill (searched: "weave", 0 matches), so one narrator read it as option 2.
- A choice that swings a foe was saved with no move in it, so the narrator made the move by hand. Not reproduced on `main`; MF8.S6 changed this part.

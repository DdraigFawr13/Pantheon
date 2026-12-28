# Your modifier, not your odds (MF18.S10)

- **Status:** Approved 2026-12-27 (owner, in chat; every recommendation of round `questions-modifier-1` stands, see D-259). S10b and S10c are built (D-259 "S10b as built", "S10c as built").
- **Decisions:** D-259. It amends D-050, D-051, D-080 (18), D-188, D-224, D-237, D-240, D-242 and D-254 (a trick's fit), and SPEC NAR-08 and ENG-04.
- **Mock-up:** https://claude.ai/artifact/KAAdP9a5uAwavuJVB3CtTn, `mockups/modifier.html`; the page in it is `mockups/modifier-table.html`.
- **Owner's ask (2026-12-27, while playing):** "just show me the modifier for each so I know what I'm good at in this situation even though it might still be the highest difficulty. I wouldn't know that and it helps me read the scene and think before acting on just the highest number". And of "For you: Dagger (a little)": "It's still not perfectly clear."

## The sum

Today: succeed when a d100 rolls at or under `difficulty + edge + 5 * rank + bonuses + plan + 20 * tier gap`.

The same sum on a d20: succeed when `d20 + modifier >= needed`.

- **d20** = 21 minus the d100 roll divided by 5, rounded up. The engine goes on rolling d100 on the same streams, so saves replay with the same dice.
- **Modifier** = (edge + 5 * rank + bonuses) / 5, rounded to the nearest whole step, plus 4 for each Tier of the character.
- **Needed** = 9 Routine, 13 Hard, 17 Severe, 21 Heroic, plus 4 for each Tier of the thing. So 13 for a Routine thing of Tier 1, 17 for a Hard one. Where an Overcome Condition is met, the thing counts as 2 Tiers above the character, as today (`OVERCOME_GAP`). A plan never changes what is needed; it is a part of the modifier, so it counts once.
- **Results:** the total beats what was needed by 6 or more, or a 20 on the die: Triumph. Reaches it: Success. Misses by 1 or 2: Success at a cost. Less: Failure. A 1 on the die adds a complication and does not fail by itself. These are today's steps of 30, 0 and 10 in 100, and today's 01 to 05 and 96 to 00.
- **Rounded once, on the total**, and the roll uses the rounded total. So the number shown is the number rolled with. The parts on a card are rounded so that they add up to it; a part that comes to 0 is left out.
- **Why 4 a Tier:** a new Tier raises the stat that counts as usual, so without it the number would fall on the day the character rises. The gap between Tiers is worth 20 in 100 today, which is 4. It moves nothing in the roll, because the thing's own Tier adds the same to what is needed.

**Measured** (scripts `an.py`, `ask2.py` and `best.py` in the project's files, `pantheon-plan/tools/modifier/`, since they read private saves; 627 rolls in the owner's saves and eight blind playtests): the d20 rule gives the same result as the d100 rule on every combination tried of base, modifier and roll once the total is rounded. Rounding moves a chance by 2 in 100 at most and by 0.09 on average, and changes 18 of the 627 results. Outside fights the modifiers run mostly from +3 to +6 at Tier 1, in fights from +3 to +13.

## What each earlier decision becomes

| Today | Becomes |
|---|---|
| The odds word and its number, "fair 57%" (D-080 (18), D-188 (4), D-237) | Gone from everything the player reads. The stat and the modifier: "Vigor +3" |
| "For you" and "Against you", "a little", "a lot" (D-188) | One list of parts with their numbers: "Your dagger +1", "Vigor 20 −1" |
| "Harder than it looks", "easier than it looks" (D-188 (6)) | Gone: it would give the difficulty away. The scene says it |
| A plan's credit, "this is routine instead of hard" (D-224) | A part: "Your plan: the rope round the beam +4", +4 for each step it saves. Where the thing was Routine already, up to +2. The two sizes tell a careful player whether it was Routine. Accepted: they found the plan |
| Every roll outside a fight below 50 in 100 asks first (D-242 (6)), and every Hard one (D-051) | "When the game stops you", below. A card that shows only when the odds are bad gives the odds away |
| "Worse odds than the 57% the scene showed" (D-240, D-242) | "Your modifier was +5 when the scene offered this. It is +3 now", with the part that changed. An idea done as offered keeps its difficulty |
| An idea keeps its terms; one stat can't be reshopped in a turn (D-050, D-242) | Stays. The words "same difficulty as your first try" go; the card says "Rewording it doesn't make it easier" |
| The rolled number never shows (D-080 (18), D-237) | The die, the total and what was needed show after every roll |

## Every place that shows odds

| Place | Code | Becomes |
|---|---|---|
| The marks in a scene | `preview.stamp_odds` | "(Vigor +3)"; "(no roll)" stays |
| The box under a mark, and "Do this" | `phone.shown_odds`, `markOdds` | The modifier, its parts, the price |
| The card before a roll | `preview.preview_text` | What the player sees in the scene, the modifier and parts, what is at stake. No difficulty word |
| Fight choices | `app.odds_text`, `fight_cards`, `foldRow` | "Intellect +6 · 106 damage". The damage stays |
| Several foes with different odds | `fight_cards.whose_odds` | Only where the modifier differs, such as against a foe that is held |
| Known changed spells, tricks | `tools.weave_text`, `trick_lines` | The same. Price and backlash risk stay as words: a price is no difficulty |
| A trick's fit (D-254: good +10, fair, poor is Hard) | `fight_tricks`, `trick_lines` | A good fit is a part, "It fits well +2". A poor one shows no grade; the card says why in plain words ("the floor here is dry") |
| The Ascension Trial's steps | `trials`, `tier_cards` | The modifier. Its card goes on saying which Tier it tests |
| The Trial's fight button | `tier_cards.trial_now`, `before_fight` | "Vigor +9 to hit" |
| The dice line in the story | `notices.check_notice` | "Vigor check: 14 + 3 = 17, needed 13: success" (form question `after`: everything shows). In a fight it also names every bonus, "(Really good offer +2)" (D-266) |
| The result card | `phone.roll_moment`, `renderRoll` | For every roll outside a fight, not only Hard ones, or its presence would mean "hard" |
| A second roll (D-216) | `tools._luck` | The line "You roll twice and the better one counts", not a number |
| Saved Luck (D-207) | `legend_rolls.worth` | "You kept a 15" |
| The word "roll", the Trial's help, the start form | `glossary`, `tier_cards`, `app` | Say how the sum works |
| Cards: "10 more chances in 100" | `cards.chances` (103 uses) and about 25 texts in code and data | "+2" (S10c) |
| `pantheon play` in the terminal | `app`, `session` | The same functions, so the same words |
| The Chronicle's "Best roll" | `chronicle.py:124` | "20 on the die, Vigor +3" in place of the d100 roll and its % |
| The novel and the Chronicle's text | `notices.NOTICE`, `ODDS_MARK` | Cut the new marks and, for scenes saved before, the old ones |

**What stays said:** "certain" becomes "(no roll)". What can't work at all says so before it is tried ("far beyond you, too much to force"): nobody should spend a turn on something that has no roll. A vow's "hard rolls" and an oath's test "one hard roll" stay: they are terms the player agrees to, not hints about a scene.

## When the game stops you

An idea picked as the scene offered it rolls at once. For one the player types, the card shows first when:

1. something grave is at stake, there is a price not seen before, a job would be lost, or it adds to a no-roll offer (as today), or
2. the character is bad at it: the modifier is below 4 for each Tier, or
3. it is harder than Routine and the scene has not shown why: the check's `sign` does not stand in the last scene. The card then says what the character sees.

Reason 3 is a hint in itself: a card with a usual modifier and nothing at stake means "look at this first". That is meant. It gives no grade, and nobody rolls against something hard with no hint of it. The form tells the owner.

**Measured** (391 rolls outside fights, stakes and prices left out on both sides, since old saves don't mark them): today's rule stops 133. Reasons 2 and 3 stop 111 at most, fewer once scenes give their hints. A card for every typed idea stops 347. Picks that the player worded differently count as typed here.

## How the scene says it is hard

- MV.S5a owns the prose rule (`docs/specs/dungeon-master.md`, item 6) and MV.S5c builds it, before S10b if it can. S10b needs the rule and carries it into `narrator.md` itself if MV.S5c has not: before the choices, the scene shows one plain, physical reason for each approach being easy or hard, as something the character sees. Never a grade, a number or a comparison.
- **New field `sign`** on the check in `suggest_actions` and on `request_check`: that reason, copied word for word from the scene. For a typed idea the narrator writes it fresh, and the card shows it.
- The engine looks for `sign` in the scene, as tricks do for `seen` (D-254). If it is missing, the scene still goes out and the turn's log says so; no turn is refused for it, since a refusal costs the player a wait.
- `sign` may not hold a number, a difficulty word or an odds word.
- In a fight the foe's own line says it already: its Tier, and minion, standard or elite. An elite needs 4 more than the others.
- **Checked by** a reader who sees only the scene: over 20 scenes from the narrator tests that offer a Routine and a Hard approach, they say which is harder. It passes at 16 of 20 (first guess).

## The weak point

The highest number is still often the best choice. In 264 old scenes that offered two or more rolls, the highest modifier also had the best odds in 219; reading the scene would have changed the choice in 45. In 134 of 275 scenes every offered roll was equally hard, and of 894 offered checks all but 2 were Routine or Hard. Narrators should judge each approach by itself, and the prompt will say so, but it must not make things hard just to mix them. If the owner finds it flat in play, this is the first thing to look at.

## Slices

- **S10b, the rule, the page and the narrator:** the sum, every place above but the cards, the `sign` field, the stop rule. Files: `engine/checks.py`, `preview.py`, `offers.py`, `tools.py`, `state.py`, `legend_rolls.py`, `trials.py`, `trial_fight.py`, `version.py`; `narrator/notices.py`, `loop.py`, `assemble.py`; `ui/cli/session.py`, `app.py`, `phone.py`, `fight_cards.py`, `tier_cards.py`, `foe_lines.py`, `glossary.py`, `sheet_cards.py`; `ui/novel.py`, `chronicle.py`; `engine/fight_tricks.py`; `docs/play/pantheon-table.html`; `prompts/narrator.md`; the play skill; `world/power_tiers.md` (Checks). Moves RULES_VERSION.
  - **Runs into:** MF18.S3c (`tools.py`, `preview.py`), MF18.S8b (`session.py`, the Table page), MF11.S5b (`tools.py`, `preview.py`, the page, the play skill) and MV.S5c (`narrator.md`, the play skill). MF18.S7c and MF11.S5a changed the same files and are merged. So it starts after S3c, S8b and MF11.S5b, and never beside MV.S5c, which goes first unless S10b has already started (agreed 2026-12-27).
- **S10c, the cards:** "+2" for "10 more chances in 100", in code and data; the 15 items whose bonus is not a whole step (7, 12, 14, 16) move to the nearest one. **Built 2026-12-27** (D-259 "S10c as built").

**Acceptance for S10b:**
1. For every difficulty, Tier gap, modifier and roll, the d20 sum and the engine's result agree (ENG-04 test).
2. The parts on a card add up to the modifier, and the modifier shown is the one rolled with, for plain checks, casts, weaves, tricks, fight moves, Trial steps and leads.
3. No chance of success, odds word or difficulty grade of a roll reaches the player before it: a test walks every screen field and dice line. Vows, oaths and the Trial's Tier are the listed exceptions; percentages of HP, mana and blocking stay.
4. A save made before opens, its old scenes still show their marks, and the novel cuts both kinds.
5. The fight benches (`balance_kits.py`, `balance_growth.py`) stay within 2 points of today. More than that comes back to the owner.
6. The `sign` check above, and a browser check at 390 and 360 px.

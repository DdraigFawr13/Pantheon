# 2026-12-27 Blind playtest of the slow mystery, by two testers

**Result: the mystery holds up from its opening to an ending, and both testers loved it. Its end needs work.** The clues were fair, the plainer voice held, and nobody found the scenes too long. This report gives no names and no plot; the evidence with spoilers is in `docs/research/spoilers/`, kept from the owner.

1. **The "Story over" card comes too early.** Both testers got it in the middle of a scene, before the story had told its own end.
2. **A story that is being played is put to rest.** The game takes typed moves for lack of interest and stops leading back to it. A bug.
3. **It was asked for late.** It came near at turn 31, then again at turn 49, and the player heard of it at turn 52, only after I had shortened the wait.

**Played on commit 05f30f8, RULES_VERSION 2026.12.203**, on a test save. `main` has since gained MF18.S2, S4 and S7b; no file of the story or of the story engine's `stories.py` and `wayback.py` changed.

**What to fix:** everything on round `review-playtest-mystery-1`, approved 2026-12-27 (D-236); the slices are in `docs/roadmap.md` MF11.

**Read with care**

- Two testers are two opinions. Tester 1 is a novel reader and mage, from a new character to turn 67. Tester 2 is blunt and hot-headed, and took over a copy of the same character at turn 52, with a page of notes from "a friend".
- **Both runs rolled the same dice.** The copy carried the dice with it, so tester 2's rolls were the ones tester 1 had (49, 24, 21, 16, 19, 34, 63, 4). The two runs are two readings of the story, but only one sample of luck.
- **Two numbers were changed in the test copy only.** The toll story was kept back (its start moved from 3 to 30 steps), and from turn 45 on a story nobody brings up is put forward after 2 turns, not 8.
- The testers were not fully blind: as general-purpose agents they load the repo's rules. They knew that an AI narrates over an engine and that hidden stories exist, not what is in them. Tester 1 also listed the test folder and looked at the phone script once.
- The screen was 412 × 915, a browser made that size, not a real phone.

**Cost, as reported by the agents:** narrators 282,343, 305,385, 314,561 and 323,644 tokens; testers 172,573, 160,714, 163,470 and 154,401. Save, screens, raw notes and tools: project files, `playtest-mystery/`.

## The questions

| Question | Answer |
|---|---|
| Does it hold up start to finish? | Yes. Both took it up at turn 53, found all three truths and closed all four steps. The card came after 13 and 16 turns, the last scene of the story two turns after it. Both reached the same one of the seven endings |
| Are the clues fair and clear? | Yes. All three truths were found with no roll. The testers wrote down guesses before the answers, and most were right. Tester 2 found one culprit "a bit obvious", 80 % sure at first sight |
| Does it stay in the plainer voice? | Yes. No complaint of cleverness; tester 1 noted that every page ends on one neat line |
| Are the scenes too long? | Longer than the rule, not too long to read. In the story the median was 316 words for tester 1, and 300 over all of tester 2's turns; the rule is 200 to 300. Neither tester skimmed, and tester 2 called them short enough |
| Do the new spell prices feel right in its fights? | **Not answered: neither run had a fight in the story.** Both could have started one and chose not to. See below for one fight outside it |
| What goes wrong? | The notes below |

## How hard it was

- **No check in the story failed, in either run** (8 and 9 checks), and both testers said so unasked: "I miss failing a little", "I keep winning and nobody pushes back".
- **That is mostly luck, not a finding about the rules.** The mean chance in the story was 67.5 and 62.1 in 100, against 60.1 over the 36 checks before it, 9 of which failed. By its odds, a run like tester 1's has no failure 12 times in 100, before counting a second roll (worked out from the chances, plus the 10 points in which a miss still succeeds at a cost). Both runs had the same dice, so it happened once, not twice.
- What stays true without the dice: no one in the story pushed back unless provoked, and neither run was ever in danger.

## Spell prices

- **Outside fights** a spell cost 10 to 16 mana, and both testers nearly always found it worth it ("worth every drop"). The exception was the first evening: twice a spell had worse odds than plain words (43 against 58, 23 against 33) and cost mana as well.
- **One fight, outside the story** (tester 2, Level 6, one elite with 105 HP, 5 checks). Three spells cost 16, 10 and 10 mana out of 122. A turn that spent gave no mana back, and one that did not gave 13. A 16 mana success did nothing, because the foe was blocking: "not worth it, and a bit cross". A miss cost 10 mana and 27 HP. Then talking the foe down ended it. "Best fight I have had in a text game." One fight is too few to judge the prices.

## Notes

67 were written, many of them "liked it". Taste and repeats are left out.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| T1 F45, T2 F12, F13 | design gap | "Story over" in the middle of a scene. "It told me how it ends" | `stories.settle` ends a story in the turn its last step closes (R12), and the scene it promises comes a turn later. A step can close on a promise, so tester 1's card also told a different way than they had agreed on | Show the card and pay after the next scene, once that has told the end |
| Narrator, turns 58 to 62 | bug | The story was "resting" while it was played: turns 58 and 62 for tester 1, 55 for tester 2. The narrator then offered the way back and was refused | `wayback.settle` counts three menus with a way back that nobody tapped, and never sees a typed move, a truth found or the place the character is in | A truth found, a step closed or being in the story's place starts the count again |
| Turns 31 to 52 | design gap | The story came near at 31 and passed at 37, when the character left town in the middle of their own adventure | The count of 8 unasked turns starts again when the character leaves | Keep the count when they come back |
| T1 | design gap | The thing the story pays was on the sheet and in no scene. Tester 2 was told, two turns later | The card pays; nothing asks the narrator to tell it | The closing scene tells it |
| T2 | narrator slip | Reached the story at 54, and its first step closed at 64; then 66, 67, 68. The later choice was made before its step was open | One step a turn, and a step that only needs its scene waited for ten turns | The material says when a step's scene has already happened |
| Both | wording | The offer says about three sittings. It took part of one, about 30 minutes | 13 and 16 turns to the card | "One long sitting" |
| T1 F41, T2 F10 | wording | "Standing with" a god nobody had named: "out of nowhere" | The Ledger prints the change and not the deed | Say what the god liked |
| T1 F24, F37, T2 F4 | bug | The card says Illusion uses Presence, and every illusion rolled Intellect | All 21 Illusion casts in the save. `_cast_terms` takes whatever stat the narrator names; `stat: presence` stands in `illusion.yaml`. This character's Intellect is the higher one | A spell rolls the stat of its affinity |
| T1 F14 | design gap | A clever set-up helped other ideas and not the spell | `cast` has no `plan` field; the narrator went round it later with `request_check` | Give `cast` a plan |
| T2 F16 | pain point | A typed spell hit a blocking foe: a success, 16 mana, no effect | The listed move warned of it, a typed one does not | Say it before the roll |
| T2 F15, F17 | narrator slip | The story said the foe charged, the line below that it backed up; and after a Triumph at the door, leaving stood at 36 in 100 | Turns 72 and 75 | The prose follows the intent |
| T2 F18 | wording | Calming a foe "loses 58 HP": read wrong twice | The card of a settle move | "58 of the 105 it takes to calm it" |
| T2 F8 | design gap | Somebody the player had openly turned against still counted as friendly and helped the roll | Turns 65 and 66: +5 | A hostile act ends the bonus |
| T1 F3, T2 F1, F19 | wording | A blade that isn't there "forces open a door" | The outside line printed for every attack skill | Leave it off skills that only fool people |
| T1 F38, T2 F14, F10 | wording | "offer story:yes" in the Sent box, a thread's line cut off, "+0 HP" | Page and Ledger | Plain words |
| T1 F5, F33, T2 F19 | pain point | The picks page is a dozen screens long; four skill picks came right after the best scene; new skill cards are "walls of text" | Seen by earlier testers too | For MF18's level page |

Checked and turned down: the narrator thought nine hours past midnight should change the date. A day runs from dawn to dawn (D-223).

## What must not change

Both testers praised the same things: the people, a hard choice with no villain among the villagers, their own plans becoming the story, scenes with no roll at all, and the quiet scenes after the end.

`pantheon eval --db` on each run: 0 hidden lines copied, 0 calls dropped, 0 turns written by the engine.

## Not tested

A fight in the story, a failed step, letting the story go, six of the seven endings, the other town it can start in, the shipped 8-turn wait, and a real phone.

## For the next blind run

- Give a copied save new dice, or two runs share their luck.
- To see a fight, a tester has to want one: blunt was not enough.

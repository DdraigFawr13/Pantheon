# 2026-12-27 Blind playtest of the three new stories

**Result: all three stories work, and all four testers would come back. Their end cards don't always agree with what was just played, and that is the first thing to fix.** This report gives no names and no plot; the evidence with spoilers is in `docs/research/spoilers/`, kept from the owner.

1. **The "Story over" card said something else than the scene above it** in 6 of the 8 endings, once only slightly. The scene that tells the end is never given the card's last line, so it can't agree with it.
2. **Saying "I quit" in plain words did nothing in a fight.** The game asked a turn later, once the fight was over.
3. **The bad endings are as good as the good ones.** "It felt bad and right."

**Played on commit 40d995e, RULES_VERSION 2026.12.220**: the grand evening (MF11.S6) and the two short stories (MF11.S7), 189 turns. `main` has since gained the villain's story and its rules (D-263), which touch `engine/stories.py`; the causes below were read in the newer code and still stand.

**What to fix waits on the owner:** round `review-playtest-stories-1`. Nothing is built.

**Read with care**

- **Four testers, on copies of two older test saves, each with new dice.** Never the owner's saves.
- **One number was changed in the copies:** a new story could come 3 turns after the last one, not 15. The older stories, and in two runs a story another tester had, were put out of the way. So how often a story comes in real play is not measured.
- **Testers were given a way to play, and some a nudge.** Two were told where to go to meet the third story, one of them to walk out on it. The brawler was told to be loud and not to look into things; the fourth to take the easy way out every time. So these show what the stories do then, not how often a player would do it.
- The testers were not fully blind: as general-purpose agents they had the project's instructions loaded (an engine owns the numbers, some content is hidden), and nothing about these stories. One narrator saw from a folder list that the player was a tester.
- The screen was 412 × 915, a browser made that size, not a real phone.

**Cost, as reported by the agents:** narrators 2,381,703 tokens in 8 sittings, testers 1,361,799. Saves, screens, raw notes and tools: project files, `playtest-stories/`.

## Who played what

| Tester | Turns | The three stories |
|---|---|---|
| 1, a peaceful talker | 76 | All three, a good ending each |
| 2, a rogue after money | 55 | Both short ones, a good ending each; walked out on the evening |
| 3, a brawler | 34 | The evening, a good ending, three fights in it |
| 4, takes the easy way out | 24 | Both short ones, a bad ending each |

**6 of the 21 endings were seen, and the letting go.** From the yes to the end card, the odd short story took 11, 8 and 5 turns, the funny one 11, 11 and 7, and the evening 16 and 30.

## The questions

| Question | Answer |
|---|---|
| Do they hold up start to finish? | Yes. Eight plays reached an end card, and the card, the pay and the item came with the scene that told the end every time |
| Do scenes that tell an ending work? | Yes as scenes, among the best loved of all. The card under them is the trouble (above) |
| Bad endings? | Two seen, both by plain choices. The tester was told beforehand what it would cost, and called both fitting |
| Are the clues fair? | Yes. 17 truths found, none of them behind a roll, and testers often wrote the right guess a turn early |
| Letting a story go? | Works: nobody scolds, a rumour follows, everything won so far is kept. It ends on a small line and no card |
| A failed step? | **Not seen.** Failed rolls bent the way through a step and never closed one as failed |
| Which is best? | The two who played all three put the grand evening or the funny short one first, and the odd one last, still liked |

## Fights

| | Foe | Turns | HP lost | Tester |
|---|---|---|---|---|
| Evening, tester 3, Level 6 | Strong, with a weak one beside them | 8 | 85 | "Properly worried" |
| Evening, tester 3, Level 7 | Strong, alone | 3 | 0 | "Too easy and too short" |
| Evening, tester 3, Level 7 | Strong, with a weak one | 4 | 57 | "Right length and hit hard" |
| Evening, tester 2, Level 7 | Strong, with a weak one | 4 | 41 | Walked out of it |
| Another adventure, tester 1 | Strong, with a weak one | 8 | 57 | "The right kind of hard", the end a drag |
| Another adventure, tester 2 | Two ordinary ones | 4 | 8 | "Easy" |

- **S5d's stronger story foes work when they have company.** Alone, one lucky spell did 172 of 196 HP.
- **Tricks with things lying about failed 5 times out of 7** without a spell, at 15 to 65 chances in 100. Magic won the fights. Too few to call it a fault.
- **Every strong foe has exactly 196 HP,** and the brawler noticed.

## Turn times and lengths

- From the tap to the new page: a median of 35 s over 189 turns, on this machine, by the table's own log. Four took more than 60 s, the longest 97 s. In one of these the narrator had tested its own next step first; the page only says "Sent", and the tester took it for dead.
- Scenes: a median of 483 words, from 347 to 581. The long kind nearly always, as the two playtests before found. Nobody called the pages too long.
- Rolls: 90, with 31 failures. The chances shown added up to 38.7 misses, some of which still succeed at a cost. So the luck was ordinary.

## Notes

58 were written, 21 of them "liked it". T is the tester, F the note.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| T1 F11, F19, F21; T2 F8, F16; T4 F5 | design gap | The end card contradicts the scene, or says the player told something they had kept to themselves | `stories._ended_lines` gives the closing scene an ending's `shown` and not its `place`, nor the steps' `after`, though all three stand on the card. Several `place` lines also name details a player can change | Give the scene the card's own lines; write those lines so that they hold whatever the player did |
| T2 F19 | design gap | "I am done with this job for good", typed in a fight, and nothing answered | `offer_story` is refused in a fight | Note it, and ask as soon as the fight ends, saying so on the page |
| T2 F20 | wording | Letting go ends on one small line | No card for it | A short card: let go, and what you keep |
| Narrator, T1 | bug | A person of the story could not be put on the People page | `names.same_name`: a first name alone counts as anybody with that first name, and the player knew another | A person of the running story counts as new |
| Narrator, T3 | design gap | A step stayed open after the player had settled it in plain words | `arcs._check_chosen` refuses words when the turn's only roll failed, and that roll was about somebody else | Let the words count when the roll was about another matter |
| T3 | design gap | The evening's next step came at breakfast | Steps that come by themselves count turns, and a night's sleep is one turn | A step due soon comes before the character can sleep the evening away |
| All narrators | wording | Steps that only have to happen were refused with the player's words added; one brief said a scene had "most likely been played" when it had not | `arcs._check_proof`; `stories._running_lines` | Drop the extra words instead of refusing; say it only once the story's place is reached |
| T1 F6 | narrator slip | Asked to take up a story while somebody grabbed the character's arm over another matter | The brief says "when the scene has room" and nothing more | Not while somebody else waits for an answer |
| T3 F7 | design gap | A strong foe who stood alone fell in three turns | Above | Measure, then give the strongest one company |
| T1 F7; T2 F10; T3 F1 | bug | Two full stops on the odds card | The scene's sign is printed with its own full stop | Strip it |
| T2 F5 | wording | "Lost 58 HP" and "calm it" for a man who was only talked to | `foe_lines.py` | "Him, her or them", and words for being talked down |
| T1 F14, F18 | wording | "(rerolled)" for a price paid; a once-a-day feat not offered the next morning, with no reason | The page marks both alike; by the clock it was still the same day | "Paid", and say when it is used up |
| T2 F17 | wording | A spell with nothing left was told in the story only | No card for a typed spell that can't be cast | Say so before the turn is told |
| T2 F11 | wording | An odds card read like an order | The narrator's sentence is printed as it is | Say in the tool text that it must be a whole sentence about the place |
| T3 F8, F9 | wording | A long wait looked like a dead page | 97 s and 93 s, above | After a minute, say that it is still being written |
| T2 F13, F18; T3 F1 | by design | No number needed before Go; a hard roll with no card first | D-259: the card shows your modifier, and waits only when the scene has not shown what is hard | None; asked on the form |
| T2 F9 | by design | "The page keeps deciding what I feel" | The narrator's voice, as chosen (D-235, D-260) | None; asked on the form |
| T1 F1; T2 F1; T4 F1, F2 | test artefact | A wall of rule news | Old saves met many new rules at once | None |

**Not a fault:** the same reward twice (161 XP and much the same item from two stories) was noticed by one tester. Different things would be nicer; that is one line in a story's file.

## What must not change

Clues told early in passing, with nobody pointing at them; failures as funny as wins; small words of the player's that come back turns later; and endings that charge for what the player did. "This is the funniest page I have had in any game."

`pantheon eval --db` on all four saves: 0 hidden lines copied, 0 calls dropped, 0 turns written by the engine.

## Not tested

A step closed as failed, 15 of the 21 endings (among them nearly all of the evening's bad ones), a fight in either short story, the lowest levels a story can be taken at, how often stories come by themselves, the villain's story (it was not on `main` when this began), and a real phone.

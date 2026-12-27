# 2026-12-27 Blind playtest of the slow mystery, with fights

**Result: the story still holds, and S5a's end card now comes at the right moment. Its two fights were too easy, and the page never says what a spell costs while you choose it.** This report gives no names and no plot; the evidence with spoilers is in `docs/research/spoilers/`, kept from the owner.

1. **No foe took a single HP.** One spell ended the first fight. The second lasted three turns, only because the tester held that spell back.
2. **A spell's mana price is missing from its move in a fight:** 14 of 14 spell moves shown named none, open or closed.
3. **A typed first blow doesn't land in the turn it is typed,** and two clear dares were turned into talk.

**Played on commit 41374e0, RULES_VERSION 2026.12.214** (S5a, S5b, MV.S5c and the new prices in): turns 53 to 77 of tester 1's save, forked at turn 52 with **new dice**. Nothing in the game was changed for the test. `main` has since gained D-262, which none of this touches.

**What to fix waits on the owner:** round `review-playtest-fights-1`. Nothing is built.

**Read with care**

- One tester, 25 turns, two fights. The tester was told to like fights and to want at least two, so how often fights come up by themselves is not measured.
- The tester was not fully blind: as a general-purpose agent they had the project's instructions loaded (an engine owns the numbers, some content is hidden), and nothing about this story.
- The screen was 412 × 915, a browser made that size, not a real phone.

**Cost, as reported by the agents:** narrator 350,791 tokens, tester 172,266. Save, screens, raw notes and tools: project files, `playtest-mystery-fights/`.

## Do the fixes hold?

| Fix | In play |
|---|---|
| S5a: the end card waits for the end | **Holds.** The last step closed at turn 73; the card, the pay and the item came at 74, in the scene that told the end and handed the item over |
| S5a: a story in play never rests | **Nearly.** It was put to rest at turn 55, on the way to the story's place, after three typed moves, and woke at 56 on arrival. The way there doesn't count as playing it |
| S5a: steps keep up | **Holds.** All four closed in the turn they were played |
| S5b: a spell rolls its own stat | **Holds**, in all four casts |
| S5b: a plan helps a spell | **Holds:** +10, credited on the card |
| S5b: a warning before a blocked spell | The listed move warned, and the tester changed plan because of it. A typed one was not tried |
| S5b: people turned on are no friends | Not seen: nobody friendly was turned on |
| S5a: a story near you gets mentioned | Not tested: the offer was already on the table |

## Fights

| | First | Second |
|---|---|---|
| Foe | Elite, 105 HP, struck first unseen | Standard, 70 HP |
| Character | Level 5, 73 of 98 HP | Level 6, 83 of 108 HP |
| Turns | 1 | 3 |
| Rolls | 46: triumph | 66, 77, 97: all worked |
| HP lost | 0 | 0 |
| Tester | "over before it began, never worried for a second" | "too easy and too short", and "ten times better" than the first |

- **Some of it was luck, not all.** By its card, the tester's Uncommon spell does 80 HP at Level 6, so against the 70 HP foe any result but a failure ends the fight: 87 in 100 (77, plus the 10 points in which a miss succeeds at a cost). Against the elite it does 63 HP and 63 more after each of the next two turns, so one plain success is enough there too, a turn later. The second foe's heaviest attack was 17 HP, or 8 once it was hindered.
- **The spell is not out of line in the skill lab** (`scripts/skill_lab.py see_and_believe`): with it, 80 % wins against one elite, 88 % without. That bench plays its own set hand, not this character. So the lead is how a named foe's strength is set, not this one spell.
- **What made the second fight good was the place:** things to pull down and knock over, each a move with its own odds, and people commenting. "This is what I came for."
- An earlier playtest found the same about danger: foes of your own Tier are none from about Level 5 (`2026-12-25-blind-ordinary.md`).

## Spell prices

- 52 mana spent in 25 turns: 16 for each fight, and 10 each for two spells outside fights. A turn in the fight without a spell gave 13 back. The tester never ran dry.
- **The price never decided anything.** They held the big spell back "not because of its 16 mana but because it is too strong".
- Outside fights both casts were judged fairly: one failed and was "not worth it, but worth it for the scene", the other was "the best I have spent all evening".

## Turn times

From the tap to the new page, on this machine, by the table's own log. The real game adds the page write and the message to the thread, which this set-up doesn't have.

| | Median | Range |
|---|---|---|
| Outside fights, 21 turns | 36 s | 26 to 48 s |
| In a fight, the numbers | 4 s | 4 to 17 s (four turns) |
| In a fight, the whole scene | 30 s | 22 to 43 s (four turns) |

The last fight turn took 17 s to its numbers because its move was typed. The tester: "Waits were short, mostly under a minute."

## The new telling

- **It works over 25 turns.** Places, foes and bystanders were seen and used, and the plainer voice held. The tester called one page "the best page so far" and a later one the "best moment of the game".
- **The short length is never picked outside fights.** All 19 scenes there ran over 350 words (median 447, from 362 to 565), though the rule asks for 250 to 350 in between. The two turns in the middle of a fight ran to 378 and 376. The tester found the length "mostly right" and skimmed one page, the last, for its many unknown names.
- **Nearly every page still ends on a list of what she could do and one neat line.** This tester didn't mind; tester 1 had noticed it.

## Notes

15 were written, five of them "liked it".

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| Report | design gap | Never knew a spell's price while choosing | `price` is filled only for a move that breaks something (`session.py`); the page shows it only after the blow | Put the cost on the move |
| T59 | design gap | Typed the first blow, got a page of walking up and had to choose again | A fight starts in the scribe step, so its first move is the next turn's. Known, "later, not planned" in MF10 | The first blow rolls in the turn it is typed |
| F6 | narrator slip | "I typed a dare, not a persuasion": the dare rolled Presence and won a friend | Turn 62; at 64 a foe took up a weapon and put it down again. "Third time the game pulls back right before a punch" | A plain dare or shove gets a fight if that person would fight |
| F4, F10 | design gap | Fights with no danger | Above | Measure, then set how strong a story's own foes are |
| F14 | design gap | "I was a watcher at my own promise" | The scene after the last step must tell the end, so it told the ten days and the moment the player had promised to be there for | The scene may stop once at such a moment; the end comes a turn later |
| F1 | bug | "[[growth\|Growth]]" on every skill card on the Character page | `growth_cards.py`: the page doesn't turn a link in that label into a word | Draw it as a link |
| F2 | bug | A Talent picked to go "with my next move" stayed behind when the next tap was the story's yes, and the rule news came twice | An offer's button sends no picks | The yes carries them; news once |
| F5, F9 | wording | A beast with a sword and small change; salvage "of hide, shell, bone or metal" from a person | Loot by threat, not by kind of foe | Coin and gear lie near a beast; no salvage from people |
| F11 | wording | A spell offered in the fight was refused after it | Two limits: once a foe in fights, once a rest outside. The card doesn't tell them apart when one is used up | Say "ready in fights, used up outside them" |
| F12 | not a fault | Six of twelve rolls outside fights failed | Expected 3.2; six or more comes 7 times in 100 (worked out from the chances) | None |

Checked and turned down: the narrator reported that a smaller request after a back off kept the harder odds. The engine keeps the shown odds when the call names the approach (`idea`), tried on a copy. The narrator had not named it.

## What must not change

Clues that let the tester guess right one turn early, failures as good to read as wins, small things picked up early that matter fifteen turns later, and the last scene. "I came to hit things and ended up with a lump in my throat."

`pantheon eval --db`: 0 hidden lines copied, 0 calls dropped, 0 turns written by the engine.

## Not tested

A lost or even a close fight, running dry, a typed spell at a blocking foe, a fight with several foes or with a companion, letting the story go, six of the seven endings (this run reached the same one), and a real phone.

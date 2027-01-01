# 2026-12-28 A second look at the strange rift's fight and at endings nobody had seen (MF11.S18)

**Result: the strange rift's fight is on its mark, so it stays as it is. A lost last fight works in both stories: it is told well and the story goes on to an end. No proposal for the owner is needed. A few small word fixes are listed at the end.** This report gives no names, no plot and no rule; what gives a story away is in `docs/research/spoilers/2026-12-28-second-look.md`, kept from the owner.

Docs only: nothing in the game was changed. It answers what `docs/playtests/2026-12-28-blind-villain-rift.md` left open.

## The rift's fight, measured again

The mark is the owner's (D-264): won about 8 times in 10, for about half the HP.

| Level | Characters | Won | HP lost | Fights that cost no HP | Turns |
|---|---|---|---|---|---|
| 6 | 9 | 85 % | 44 % | 5 % | 4.9 |
| 7 | 8 | 84 % | 48 % | 2 % | 4.9 |
| 8 | 4 | 85 % | 50 % | 0 % | 7.4 |
| 9 | 4 | 82 % | 54 % | 2 % | 5.7 |
| 10 | 3 | 86 % | 52 % | 1 % | 5.7 |
| 11 | 3 | 81 % | 47 % | 2 % | 10.6 |

Measured with `scripts/balance_lone.py`, 150 fights for each character, on rules 2026.12.237 (after MF20.S1). The characters are copies of test saves. Each comes in whole, uses no tonic, and is played by the bench with the moves that suit it.

**Why three plays in the blind playtest were cheaper (44, 16 and 0 % of the HP):**

- **Two were by the same strong fighter at Level 7.** That character wins 90 of 100 and loses 36 % on average. In 38 of 100 of its fights it loses 16 % or less, so a cheap one is common for it.
- **The one that cost nothing** used a skill that MF20.S1 has since put right. That character at Level 6 lost 38 % on average before MF20.S1 and loses 55 % now. A fight for 1 % of the HP or less came in 5 of 300 before, and in none of 300 now.

**Stronger groups were tried and are not better.** One more weak foe takes the wins to 78 of 100 at Level 6, 72 at Level 9 and 84 at Level 10, and the cost to 55, 62 and 57 % of the HP. At Level 7 a stronger second foe takes them to 75 of 100 and about 58 %.

**The spread between characters is wide.** At Level 6 the weakest wins 57 of 100 and the strongest 97. At Level 7 it is 62 and 98. This is about the characters, not this fight, and it was so in D-264 too.

**Not measured:** Level 12 and up, a character who comes to the fight already hurt, and tonics. MF11.S16 and MF20.S5 and S6 merged while this ran; they change no foe's strength and no roll. Two of the characters, 300 fights each, were run again on `main` with them in (rules 2026.12.240) and gave the same numbers.

## Endings and lost fights, played by narrators

Eight games of 4 to 13 turns, 69 turns in all, each a copy of a test game with new dice, forked shortly before the end. Each had a fresh narrator, who had never seen the story. The player's lines were written beforehand to steer toward an ending. So this shows how the endings are told, not how often players reach them, and nobody judged how fun it was to play.

| Game | Turns | What came of it |
|---|---|---|
| 1 | 13 | The villain's last fight, **lost to its end**; then a sad ending, new |
| 2 | 7 | The villain's story, a dark ending, new |
| 3 | 13 | Aimed at a third ending; the fight went another way, to an ending seen before |
| 4 | 8 | The rift, a good ending on the very last chance, new |
| 5 | 4 | The rift, walked away from, new |
| 6 | 4 | The rift, a mixed ending, new |
| 7 | 7 | The rift's fight: down, helped up again by people there, left in the middle of the fight |
| 8 | 13 | The rift's fight, **lost to its end**; went back, then a sad ending, new |

**The strange rift: a narrator has now told all nine endings** (this playtest, the last one and MF11.S9c's scenes). **The villain's story: 5 of 12.** Tests reach the others.

**A lost last fight works.** Both times the character went through three Last Breaths, had a Reckoning and woke at the shrine. The XP went as the rules say (1,435 and 759). The people of the story had noticed: they spoke of it, and what the character had failed to stop had happened. Neither game got stuck. Losing also made some of the best scenes of the eight.

**End cards:** each of the seven agrees with what was played, but for one line about pay (below). Card and XP came every time.

**One odd case, checked in the engine:** if the rift's main foe dies and the character then falls to what is left, the story counts the fight as won. That is as designed (D-264, "Assumed" g). No narrator has told it yet.

## What to fix: small, nothing built

| # | What was met | Smallest change | Where I would put it |
|---|---|---|---|
| 1 | While a fight in the rift runs, the narrator's brief says each turn that the scene ends the visit, though it does not | Say that the end waits for the fight | MF20.S7 |
| 2 | After a Reckoning the narrator isn't told how long it took or what hour it is; once a day was gone and once the clock had gone back, and the narrators made up why | Say both in the brief | MF20.S7, which gives the narrator the last hour told |
| 3 | One ending's card says that money was paid, and the purse shows none | Pay it, or say it otherwise | MF11.S17, or the next change to that story |
| 4 | One rumour after a failed step gives a number of people that did not match the scene | Leave the number out | The same |
| 5 | In one game the player did what one ending asks for after a won fight, and the ending for the fight came | Leave it: the fight is the bigger thing | None |

A sixth, a refused road in the last scene of the rift, is already mended by MF11.S16.

## Read with care

- **The stories as of commit 6fec91e, rules 2026.12.237.** MF11.S16 merged during the plays. It changed a few of the words around the endings, not the endings themselves.
- **The narrators bent some lines** that did not fit the scene. That is what they were told to do.
- **Several scenes ran a little over the length asked for,** and in most games one call that offers choices was refused once and sent again. Neither reached the player.
- **Cost, as the agents reported it for their first sitting:** 2,091,391 tokens for the eight. A few were asked to go on for some more turns; that is not counted.

Saves, scenes, lines and bench rows (with spoilers): project files, `playtest-villain/second-look/`.

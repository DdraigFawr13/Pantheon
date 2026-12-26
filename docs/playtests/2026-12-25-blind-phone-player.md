# 2026-12-25 Blind playtest as a phone player with days away

**Result: the story brings the player back, and the page only half helps.** In eight short sittings, with 2 to 22 days between them, the tester found their place every time and called every sitting worth it. What did it was rereading the last scene. The card built for this, "Where you left off", showed on two of the seven returns, and on one of those two it left out the thing the tester had come back for.

1. **The card hides when it is needed most.** A free point left unspent hides it, and so does a fight. It says who waits in the Journal, not what was happening.
2. **People fade first.** Four of the seven returns say the names were gone ("The names Pell, Sorrel and Dunstan I had lost").
3. **On a small screen, answers land out of sight.** The Go / Back off card can appear below what the player is looking at, and the fixed bars take a third of the screen.

**Played on commit 3051ada, RULES_VERSION 2026.12.171**, voice off, default settings, on its own save, to turn 51 and Level 5. It is the third of the playtests in `docs/roadmap.md` "Next playtests". `main` gained only documents while it ran.

**What to fix:** everything on round `review-playtest-phone-1`, approved 2026-12-26 (D-242); the slices are in `docs/roadmap.md` MF14.

**Read with care**

- One tester is one opinion, and here "one" is eight fresh agents with one personality: a friendly, absent-minded novel reader with a full week.
- **The days away were simulated.** Each sitting started with a new agent that got only a few words of memory (15 to 39, no figures), written by the agent before it at the end of its sitting. The page's own memory of the last visit was moved back by the same days, and what a closed browser tab forgets was cleared.
- **The tester was not fully blind.** It was a general-purpose agent, which loads the repo's rules. Asked, it listed: an AI narrator over an engine that owns the numbers, sessions of 20 to 40 minutes, that skills, Talents, gods, rifts, companions and hidden content exist (no contents), and an old "Sent" bug. Nothing on the card or on coming back. Its brief said it plays in gaps; it was not told what was checked.
- The tester was told to use the phone only; no hook enforces that. I could not find the agents' transcripts afterwards, so that is taken on trust.
- The screen was 390 × 740 (earlier playtests: 412 × 915), to leave room for an app's own bars. It is a browser made that size, not a real phone.
- A usage limit cut sitting 2 after its first move; fresh agents carried it on.
- Two notes (F41, F42: stuck on "Sent") were a slip in my set-up: the narrator sent an old screen again beside a refused step, and my relay then said no move had come. The real answer arrived 57 seconds later, 2 seconds before the tester gave up.

**Cost, as reported by the agents:** narrators 201,392, 235,616, 228,808, 257,593 and 232,998 tokens; the tester 141,501, 116,606, 123,683, 108,790, 114,615, 145,452, 117,118 and 148,108. A try against a stopped game server cost 339,432 more and played nothing.

The tester's own log, with spoilers folded: https://claude.ai/artifact/4SDWLg4ZJNeQzsSRkHGPV2. Save, screens, raw notes and tools: project files, `playtest-phone/`.

## Did they find their place again?

| Sitting | Days away | Last turn | Where the game had stopped | The card | How they found their place |
|---|---|---|---|---|---|
| 1 | | 3 | | | Making the character, then 3 turns |
| 2 | 3 | 8 | In a scene | **Shown** | "Told me exactly the two things I half remembered" |
| 3 | 6 | 16 | In a fight | Hidden | Reread the scene. Had forgotten who Sorrel, Pell and Dunstan are |
| 4 | 4 | 21 | In a fight | Hidden | Reread the scene. Same three people forgotten |
| 5 | 13 | 26 | On a cliffhanger | Hidden, by free points | Remembered it: "the one thing I remembered". Names lost |
| 6 | 2 | 34 | In a fight | Hidden | Reread the scene, "in about a minute" |
| 7 | 5 | 41 | A new turn they had not read | Hidden, by a free point | Reread the scene, and thought they had read it before. Went to the Journal for a quarrel they had lost |
| 8 | 22 | 51 | In a scene | **Shown** | "Gave me names but not the thing I cared about; the last scene did" |

- **A free point was waiting on 36 of the 68 screens sent.** The game says it can wait (D-223), and the tester let it wait from turn 4 to turn 28.
- **What the card would have said** in sitting 5, had it shown: only that a stranger, a door-ward, is in town. The scene had ended on a scream from the well. In sitting 8 it named an old quarrel, a debt and the same stranger, and not the boy who had just been arrested.
- The Journal was opened on a return once (sitting 7), for that one question.

## Was a short sitting worth it?

Yes, eight times out of eight, from "yes, for the last few minutes" (sitting 1) to "tonight if I could" (sitting 8). They ran 5 to 14 minutes.

- **Sitting 1 was mostly forms.** The opening came 5 minutes after the start, and 3 turns of story fitted in the 2½ minutes left.
- From sitting 2 on a sitting held 5 to 10 turns, and nearly every one ended on something the tester wanted to know. Stopping in the middle of a fight was "the good way" of hating it.
- The wait from a move to its answer was 25 seconds in the middle, 34 at most. That is this test's own relay, not the owner's Table thread.
- **Numbers of the run:** 31 checks: 14 failures, 10 Triumphs, 6 successes, 1 success at a cost. Failures were often the favourite moments. 3 fights, all in the first 29 turns. 2,532 XP, 49.6 a turn, close to the rule bender's 55.4 and far from the ordinary fighter's 131.8: people who talk level slowly.
- `pantheon eval --db`: 0 hidden lines copied, 0 calls dropped, 0 turns written by the engine, a median of 284 words a turn.

## The page at phone width

Measured on all 68 screens of the run, at 390 × 740 and at 360 × 640:

- **Nothing runs off the side**, at either width.
- **A turn is 2.7 phone screens long in the middle, 6.7 at most; a fight turn 4.6 to 4.8.** At 360 wide: 3.2, 8.3, 5.5 and 5.9.
- **The fixed bars take 33 % of the screen** (177 px on top, 67 below). With a short name the buttons share the name's line and the top is 146 px; "Wren Tallow" pushes them to a line of their own.
- The three buttons on top are 32 px high and the tabs 31. A comfortable tap is about 44.
- **The odds card:** sent from the top of the scene, all 6 cards of the run landed 1,400 to 1,600 px down, out of sight. Sent from the bottom, they landed on screen, but on the longest page its buttons were behind the typing box.

## Notes

58, of which 22 are titled "Liked it". Taste and repeats are left out.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| Sittings 5, 7 | bug | No card on the return, because a free point waited | `renderLeftOff` in `docs/play/pantheon-table.html` hides it on any `choice_groups`; a free point is one of them since D-223. With the point taken off the same screen, the card shows | A free point doesn't hide it |
| Sittings 3, 4, 6 | design gap | No card on a return into a fight | Same line, on purpose (D-164 (4)). A waiting odds card hides it too, and opens at the top of the old scene with the card 1,655 px down (scripted check; the tester never met it) | Show it there as well, one line long |
| F50, F47 | design gap | "Osk is not on the card at all" | `left_off` reads open threads only. The narrator had registered none for the boy's arrest, and the card can't say what the last scene left hanging | One line on the moment itself, written by the narrator with each turn |
| F12, and the "open" entries of sittings 2 to 5 | pain point | "I do not remember who Pell is" | Names and roles are in the save (`npcs`) and not near the scene | The card names who is there, with their role |
| Sitting 7 | pain point (seen once) | "Oh nice, I already led them out! I had forgotten that". It was news: the answer had come as they left | Nothing marks a turn this device has not shown | "New since you were here" |
| F7 | pain point | "The same opening paragraphs and an empty box, as if my message was lost" | A screen of the same turn moves nothing, on purpose (D-223). Measured above | Bring the odds card into view, clear of the typing box |
| Sitting 5 to 6 | pain point | A move typed and not sent is gone the next time | The box is not kept. A reload empties it (scripted check); only a move that failed to send is kept, and only while the tab lives | Keep the draft on the device |
| F2 | bug | "Choosing an origin put my affinity back to Flame" | `sync` in the same file runs on `origin` too and rebuilds the affinity list. Song, then an origin: Flame (scripted check) | Only a change of people rebuilds it |
| F8 | bug | 64 in 100 in the scene, 44 on the card, "Same difficulty as your first try this turn". "This was my first try" | `suggest_actions` took a spell at Routine; `cast` fixes opening things at Hard. The narrator backed off and tried the offered terms, and the turn's first difficulty stood | The scene can't offer a spell at odds its own rule won't give |
| F31, F33 | wording | "takes 55 HP": "I first thought singing would hurt me" | Fight choices | "the eel loses 55 HP" |
| F5, F15 | pain point | After Confirm the next pick was above the screen; a new turn wiped a point half placed | Page. F15 fits D-223's rule that a new turn opens at its first line | Go to the next pick; keep a pick in hand |
| F18 | pain point | "I scrolled about three screens and could not see two choices side by side" | Four choices, a table each | See the choice on the form |
| F55 | design gap | A 45 in 100 idea rolled with no warning and cost a friend | Turn 48: Routine at one Tier up, so no card (D-051, D-224). Of the three rolls outside a fight under 50 in 100, it was the only one that did not stop to ask | See the choice on the form |
| F4 | pain point | "Seven screens and still going... I would rather meet somebody first" | The form took 2 minutes, the picks 3 | See the choice on the form |
| F38, F56 | wording | "You learn two things, and one is false", a turn before the story told them; "Met" for somebody only spoken of | `half_right_due` prints when the roll fails; `introduce_npc` always prints "Met" | Print the first with the two things; "Heard of" for the second |
| F56, F54 | narrator slip | The price of a kindness came after the yes; burnt fingers cost a quarter of all HP | Turns 49 and 45 (26 HP) | The narrator names a price before the yes |
| F49 | narrator slip | "Standing with Veshra" twice in one turn | Turn 41: the story paid it and the narrator paid it again | A refusal for the second |

**Also met by the rule bender, and on their round already:** spells outside fights that cost no mana (F9, F11, F54: five rolls here named a spell and paid nothing, turns 2, 3, 6, 36 and 45), "Spend a week" as the only card in the middle of danger (F23, F27, F29, F39, F44: a note in five of the eight sittings), three fight cards after a tender scene (F57), a plan that changed nothing (F34, F51), a one-line typing box (F6), "lsp" (F37), and doubled brackets (F14).

Not taken up: what a free point adds (F35; D-239), a dagger that helps a sung attack (F17; the rule for weapons), the mana bar that refills a little each exchange (F32; the rule).

## What must not change

The scene that holds up when reread cold. Failures that open something. The player's own words turned into plot: a song asked for as a joke found the lost boy, and later fed the thing in the well. People who bicker in three lines, so that "I knew who both of them are again after six days". The card before a life is at stake: "It made me stop and think of who might throw better than me."

## Not tested

- A real phone, its keyboard over the typing box, and the Claude app's own memory between visits.
- A person's real forgetting. The memory lines were written fresh, then cut.
- Coming back to a waiting odds card or a waiting pick, by a tester. The odds card was checked by script only.
- The owner's Table thread after days away: here the narrator was fresh or had been waiting.
- A finished story, a Trial, Tier 2, crafting, a week, a companion.

## For the next blind run

- Tools: `playtest-phone/tools/`. `plan.json` sets each sitting's day, gap, words of memory and what stops it (a turn count, a fight, a typed move, an odds card). `alive.sh` starts the game server if it has stopped, and the phone's memory now outlives it. `evidence/c.cjs` repeats the page measurements in under a minute.
- One narrator can serve two sittings; that saves about 100,000 tokens a sitting (estimate).
- Tell the narrator to send the page only after reading that the step before it succeeded. "Never chain" was not enough: one ran both side by side.

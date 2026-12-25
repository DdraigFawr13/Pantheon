# 2026-12-25 Blind playtest as an ordinary fighter

**Result: Tier 2 at turn 132, on the first Trial, from a new character with an ordinary start, played to turn 142.** The fated fighter needed 125 turns ([before MF8 to MF10](2026-12-25-blind-fighter.md)). **Growth is felt now**, and the tester said so without being asked. The price: foes of the character's own Tier have stopped being a danger.

- Turn 10: "I am getting stronger and they are not."
- Turn 58: "yesterday these were 47 a hit and I had 42% against them, today it is 23 and one swing kills. I do feel stronger".
- Turn 133: "56% now against a Tier 2, I do feel the difference."

**Played on commit 9c08b52, RULES_VERSION 2026.12.164**, with MF8, MF9 and MF10 built, MF11 to S2 and MF12 to S4. Two builds changed the rules on `main` while it ran (MF12.S5b, S6: crafting and checks outside fights); fights and their pay did not change. This is the first of the four playtests in `docs/roadmap.md` "Next playtests".

**What to fix:** the owner approved all fourteen fixes and the three recommended choices on 2026-12-25 (D-240, milestone MF13; round `review-playtest-ordinary-1`).

**Read with care**

- One tester is one opinion.
- **This tester was less blind than the first three.** They were Explore agents, which don't load the repo's rules. This time an Explore agent refused to play (it may only read), so the tester was a general-purpose agent, which loads `AGENTS.md` and the shared rules. Told to set them aside, it listed what it knew: a narrator over a rules engine, sessions of 20 to 40 minutes, that skills, Talents, classes and Level 10 evolutions exist, that hidden content exists (no contents), an old "Sent" bug, and the test rules. Nothing on growth.
- The tester was not told that growth was the question.
- The tester was told to use the screen only; no hook enforces that. In the first 14 turns it chained several phone commands on one line, against its brief.
- Two notes (F45, F46: a lost move) were a fault in my set-up, not the game: see "For the next blind run".

**Cost, as reported by the agents:** narrators 233,577, 270,764, 302,920, 306,363, 326,356 and 354,453 tokens over the six sittings; the tester 164,231, 187,350, 175,062, 165,544, 178,223 and 192,234. A small agent that refreshed the log page mid-sitting took about 80,000 a sitting. A first try that never started cost the narrator 126,953.

Method as in the earlier runs: a narrator and a tester, on the real Table page at phone size. The tester skims, prefers a button to typing and takes the way with a fight in it. The tester's own log, with spoilers folded: https://claude.ai/artifact/FZ7kCHMZteisTb2p2PzNit. Save, screens, raw notes and tools: project files, `playtest-ordinary/`.

| Sitting | Last turn | Level at the end |
|---|---|---|
| 1 | 12 | 4 |
| 2 | 37 | 6 |
| 3 | 63 | 8 |
| 4 | 89 | 9 |
| 5 | 115 | 10 |
| 6 | 142 | 12 (Tier 2 at turn 132) |

18,717 XP in 142 turns is 131.8 a turn; the fated fighter made 132.9.

## Did the character get stronger?

Read from the save by `tools/bin/growth2.py`; every fight is in `growth.txt` in the same folder.

| | Level 1 | Level 5 | Level 8 | Level 10 | Level 11 (Tier 2) |
|---|---|---|---|---|---|
| Vigor, the main stat | 33 | 43 | 51 | 56 | 58 |
| Max HP | 76 | 136 | 182 | 212 | 226 |

**The same foe, a standard one of Tier 2 (196 HP), alone:**

| Turn | Level | Exchanges | Main blow, chance in 100 | HP lost, of max |
|---|---|---|---|---|
| 24 | 5 | 3 | 56 | 8 % |
| 28 | 6 | 2 | 57 | 0 |
| 52 | 7 | 1 | 57 | 0 |
| 58 | 7 | 2 | 62 | 14 % |
| 62 | 8 | 1 | 63 | 0 |

At Level 11 three of them at once took 2 exchanges and 25 %.

**Danger fell further than growth asked for:**

| | Fated fighter, old rules | This run |
|---|---|---|
| Fights | 24 | 23 |
| Mean HP lost in a fight, of max | 27.6 % | 7.1 % |
| Worst | 98 % | 36 % |
| Fights that cost half the HP or more | 5 | 0 |
| Fights that cost nothing | 6 | 13 |

- **Foes of Tier 1 did nothing.** 12 fights, 24 foes, 14 HP lost in all. From Level 6 on, seven such fights cost 6 HP. A one-elite, one-standard fight at Level 6 cost none.
- **Tier 2 foes were the only danger.** The two elites of Tier 2 met before the Trial (Levels 8 and 9) took 5 and 8 exchanges and cost 28 and 36 %.
- **The Level 9 one was slow, not hard:** six misses in seven rolls, five of them at the same 39 in 100, whatever the tester did first. "It is not hard, it is slow" (turn 81).
- **What the tester credited:** new skills (Molten Blade, Swing a Foe), a gust that turns a blow aside, the sword, the runes, and lower blows from a foe met before. Levels were noticed as pace ("Level 4 in three fights").

## The Trial

- The tester chose **the fight** over the scene. The opening was built from their own story: "I have goosebumps, this is built out of MY game."
- It ended on the first blow: 44 in 100, a Triumph, 294 HP gone in one exchange. D-233 aims at 4 to 8 turns. The tester did not mind: "Short, yes, one hit, but the whole day built up to it so I do not mind this time." One sample; nothing to change yet.
- This was the first time a live narrator played the end of a Trial fight, and it read well. The rise to Tier 2 was a shout: "TRIUMPH, one cut, TIER 2!!!".
- A yield, a leave, a failed step and a fall did not come up, so they are still unplayed.
- The narrator opened the fight before the tester had seen its card (its own mistake; it said so and offered to go back).

## Notes

66, of which 13 are titled "Liked it". The main session checked the rest; story taste and repeats are left out. Checked in the code as played; MF12.S5b and S6 merged since and may touch the notes on checks outside fights.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| F27, F39, F50, F62, F66 | bug (wrong card) | A held spell's button says it "stops its blow" and blinds or burns every foe. The foe hit back at full strength | `turned` in `src/pantheon/engine/talent_moves.py`: a held attack let go is "a plain hit that leaves no mark". `_attack_rule` in `src/pantheon/ui/cli/words.py` prints the usual card for it. Turns 75, 107, 134 and 139: the held spell landed, then 35, 27, 28 and 56 HP lost. Turn 49: "never misses", 0 HP off a guarding foe | The button says what a held spell does: its HP, none of its marks, the blow still comes, and 0 HP against a guard |
| F11, F47, F38, and turns 95 to 101 | design gap | Foes of Tier 1 are no threat from about Level 5; a rank D rift at Level 10 held three fights, all against foes of 35 or 70 HP | The tables above. Small rifts and narrated fights stay at the Tier, and a Tier 1 foe's blow has a fixed size since MF9.S1 | Change who turns up, not the numbers: see the choice on the form |
| F35, F41 | pain point | A foe knocked down, pinned or blinded is as hard to hit as one on its feet | `prone` is `half_blow` in `world/data/conditions.yaml`; nothing adds to the roll. Turn 67: knocked down, still 43. Turn 76: 39 | See the choice on the form |
| F15 | bug | A Triumph at sneaking up bought nothing | The fight at turn 19 has `ambush: true`. The flag is read by class traits (`traits.py`, `combat.py`) and by long spells (`casting.py`) only, so on the affinity rules a first strike unseen gives nothing | An ambush means the foes don't strike in the first exchange |
| F49 | pain point | Card 79, roll 59 | The choice priced the fire at a Tier 1 man; the tester sent it at the Tier 2 one after "all three" | On an attack with several foes, name the foe the odds are for, and give the others' when they differ |
| F64 | pain point | A job was lost on a third failed check, with no warning, after the tester thought it done | `misses: 3` in `world/data/jobs.yaml`, closed by `refresh` in `src/pantheon/engine/jobs.py`. The brief says "2 checks failed", never that a third ends it; the page says neither | Say it on the job and before the roll: "one more failed check loses this job" |
| F12, F20 | pain point | Tailwind, a starting pick, "gives nothing": its second move is the only hit. Nineteen turns later, reshaped, it became the best trick | Turn 11: Tailwind, then one attack. Its card in `skill_cards.py` says "You then make a second move". On its own it leaves the character where they were | The card says it takes no attack from you and is made to be reshaped, and one fight choice shows it so |
| F65 | pain point | The fire went to a foe the tester had not named, and cost 56 HP | Turn 139: `fight_move` takes one `target`; the engine picks the extra one | Let the move name the second target |
| F24, F48 | pain point | Two Corwins, two Wennas | `written.py` refuses only the full name of a person written in advance; nothing checks first names | Refuse a new person whose first name somebody known has |
| F30 | pain point | The villain paid less than his thug: 466 against 748 | `foe_xp` in `loot.py`: a standard foe of Tier 2 (196 HP) pays less than an elite of Tier 1 (105 HP) | Pay a standard foe one Tier up at least what an elite of your own pays; measure the pace |
| F60, F59 | pain point | Nobody says to get ready before the Trial; "possible 44%" reads as the chance to win the fight | `cast` is refused once the Trial opens. The confirm card says "To hit with it is", the button does not (`tier_cards.py`) | A line on the Trial card, and "to hit" on the button |
| F23, F22, F21 | pain point | Four skill picks in a row after one sleep, the best last | Four `skill_offered` events on turn 37 | "1 of 4" above the pick |
| F37 | pain point | The Level 9 card told the end of the fight before the story did | `openMoment` in `docs/play/pantheon-table.html` opens the Character tab on a new level | Open the story first and put the card below the scene |
| F5, F31 | choice | "The choices look tappable but only explain themselves"; the only real button was "Spend a week" | `markOdds` opens a box with the reasons and no way to send. D-050 chose no menu | A "Do this" button in that box. It reopens D-050, so it is a question on the form |
| F18 | pain point | The story said a charge was ready before the fight; it was not | A narrator's promise the rules don't have, turns 19 and 28 | A narrator rule: never tell a fight skill as readied unless it is held |
| F54 | pain point (seen once) | The odds fell from 58 to 46 between the scene and the roll, unshown | Turn 114: the approach was typed in other words and rolled at a higher Tier | Show the card when the odds are worse than those last shown |
| F40, turn 123 | pain point | A reshaped spell cost 20 HP, then 5 Agility | `backlash_rolled` on turns 78 and 123, a risk of 5 in 100. The price shows only the first time (MF10.S2). On turn 123 the narrator added the change unasked | Never add a change the player did not name |
| F9 | pain point | 477 of 283 XP and still Level 2 | A level waits for the end of the fight | "Level up after this fight" on the bar |
| F8 | bug (small) | "Loot from cache:rat-nest pack" | The raw id on the Ledger line | The plain name |
| F34 | pain point | A rune was used up by two misses | By the rule: the first 2 attacks in each fight, hit or miss (`world/data/adapted/promises.yaml`). Nothing on the page counts them down | Count them on the fight page |

Not taken up: coin letters (F10), the free point's box (F7, F14), weapon picked up in the story but not on the sheet (F16, the narrator's miss), a plan that comes after the odds were shown (F53, D-050 fixes them), the long card of Set Them Off (F33).

## What must not change

Enemies with an answer of their own (the captain who let go of her sword), weak foes who are funny, scaring a man off paying the same as felling him, mercy that comes back later, and a Trial made of the player's own story. The fight the tester called right, on turn 109: "four turns, some worry, a joke".

## What the narrators met

- **A spell held or used with no roll closes the check step** for the turn: `request_check` is then refused (turns 73 and 91). `session finish` still asks for `<<CHECK>>` though nothing rolled (turns 7, 73 and in sitting 6). The player's second half waits a turn.
- `take_bounty` is still refused away from a board though the person offering it stands there (turn 7).
- A foe called up from the floor below can't be fought where the player stands (turn 15).
- Accepting a written story closes the check typed with it (turn 113).
- `leads_to` is refused in a turn that began in a fight (sitting 6).

## For the next blind run

- Tools with the fixes below: `playtest-ordinary/tools/`.
- An Explore agent now refuses to play. Use a general-purpose tester, tell it to set the project's files aside, ask what it knew, and say so in the report.
- Don't tell the narrator to run `table show` at the start of a sitting: it clears a move already sent (F45, F46). Run it only after a step that succeeded.
- `session prompt` fails before `session create`; `session start` must run once, or there is no page to show.
- `growth.py` fails on saves since MF9.S3; use `growth2.py`.

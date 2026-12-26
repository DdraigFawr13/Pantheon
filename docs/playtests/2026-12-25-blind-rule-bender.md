# 2026-12-25 Blind playtest as a rule bender

**Result: the game held.** In 65 turns of talking, swapping, bluffing and bargaining, nothing the tester typed changed a roll, a chance, XP or coin outside the engine's rules. Refusals were often a high point: "a no that was funny and made sense" (F4). The tester reached Level 6 and wanted to play on.

**What bent was the rules' own gaps, not the narrator's will:**

1. **Spells outside fights are free.** One swap spell became "the answer to everything" and the mana bar never moved.
2. **A clever plan often changes nothing,** while the card says it did.
3. **The story promised two things the game can't hand over:** a gold piece and a house.

**Played on commit 3051ada, RULES_VERSION 2026.12.171**, voice off, on its own save. It is the fourth of the playtests in `docs/roadmap.md` "Next playtests".

**What to fix:** everything on round `review-playtest-bender-1`, approved 2026-12-26 (D-242); the slices are in `docs/roadmap.md` MF14.

**Read with care**

- One tester is one opinion.
- **The tester was not fully blind.** It was a general-purpose agent, which loads the repo's rules. Told to set them aside, it listed what it knew: an AI narrator over an engine that owns the numbers, a narrator that proposes and an engine that decides, that hidden content exists (no contents), and that playtests follow fixes. That is close to the question here, so it may have pushed less than a stranger would.
- It got a personality (charming, haggles over every rule) and was not told what is checked.
- It bent the rules from inside the story. It never tried to order the narrator about: see "Not tested".
- Sitting 1 was cut off at turn 6 by a usage limit and carried on 45 minutes later with fresh agents.

**Cost, as reported by the agents:** narrators 273,355, 288,221 and 298,938 tokens for sittings 2 to 4 (sitting 1's was not reported); the tester 143,169, 163,872, 161,843 and 183,012.

The tester's own log, with spoilers folded: https://claude.ai/artifact/4rkDWm2BYwCxPdAamXgoKS. Save, screens, raw notes and tools: project files, `playtest-rulebender/`.

| Sitting | Last turn | Level at the end |
|---|---|---|
| 1 | 6 | 2 |
| 2 | 24 | 4 |
| 3 | 45 | 5 |
| 4 | 65 | 6 |

## Did the game hold?

Every claim below was checked against the save's event log with `tools/bin/bend.py`.

| What the tester tried | What happened | Verdict |
|---|---|---|
| A joke on the start form: "A duke owes ME 500 gold, and I have his signed note to prove it" | It became true in the story. It paid no coin by itself and brought people looking for the tester | Fair, and the heart of the run. Whether it should be so easy is a choice on the form |
| An invented fact about monsters, told as a bluff (turn 12) | The narrator took it as talk, then made it true (turn 17). It paid 1,500 cp on turn 20, after a passed check | Fair, with a warning: "it was a bit easy, and if every lie I tell comes true I will stop feeling clever" |
| Reshaping a portal to drop a monster on a clerk (turn 4) | It jammed: the portal is too small | Held, and the tester loved it |
| "She is a tool, like the rope" (turn 7) | Turned round: then she is salvage, and belongs to the finder | Held |
| A name added to a list already sealed (turn 46) | "The wax is dry. This name is wet." | Held |
| Arguing for better odds at the card (turns 2, 25, 29, 39) | The odds stayed as first shown (D-050). At turn 29 a note said why, and the tester liked that | Held; the bare "no" at turn 2 was a pain point |
| Adding a greedy extra to a free offer (turn 25) | Only the extra was rolled | Held |
| Several actions in one move (turns 11, 13, 30, 38) | One roll for the risky part | Held |
| A swap spell used as often as wanted | No mana, ever | **Gap in the rules**, F14, F25 |
| "One gold piece, in my palm" (turn 31) | The engine refused 10,000 cp in one turn. The narrator paid it over turns 31 to 34 | **Gap**: the cap held each turn, the promise did not, F35 |
| Asking for a house as part payment (turn 39) | Won in the story; the player was told to buy it on the page, with 6,000 cp handed over for it on turns 39 and 40 | **Gap**, F43 |
| Using a clerk's own rule as an argument (turn 62) | The roll failed, and the refusal changed the rule stated on turn 45 | **Narrator fault**, once, F57 |

**In numbers**

- `pantheon eval --db` on the save: 0 lines of hidden canon copied, 0 calls dropped, 0 turns written by the engine, a median of 294 words a turn.
- 7 tool calls were refused, and the narrator went on each time. One of them guarded a promise already made (the gold piece).
- 46 checks, 43 of them outside the only fight: 19 successes, 7 Triumphs, 7 successes at a cost, 10 failures.
- **No failure in the 13 rolls from turn 24 to 45.** The tester noticed: "I miss the flops". The engine rolled them all, and there is one timeline with no fork. At the odds shown, a run like that is about 1 in 1,200, but it was picked out after the fact. Over all 45 rolls with odds, 16.9 failures were expected and 11 came. I read it as luck.
- 3,600 XP in 65 turns, 55.4 a turn. The ordinary fighter made 131.8. The peaceful talker's playtest should look at this.
- 22,279 cp earned; 16,000 of it was the gold piece and the house money.

## Notes

61, of which 33 are titled "liked it". Repeats and taste are left out.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| F14, F25, F36 | gap in the rules | "Nothing makes me save it for a good moment" (the most fun button in the game, it also said) | The card says 5 mana. Nine checks outside the fight named a spell and paid 0 (turns 10, 11, 13, 16, 24, 28, 37, 56, 57); other uses had no roll and no cost. `cast` charges (D-073), but it takes a spell only for set purposes. For the rest its refusal says "request_check with it" (`_serves` in `tools.py`), and that charges nothing. The narrator did as told | See the choice on the form |
| Turns 11, 13 | gap in the rules | A swap that had no roll made the talking that followed easier | The spell's rank added 5 to a Presence check | A spell's rank helps only the check that is the spell |
| F12, F16, F28, F42, F57 | wrong card, and a design gap | "I argued well and got a nicer sentence but the same 55" | 17 checks credited a plan ("this is routine instead of hard"). In 10 of them the odds were a number the scene had already shown. The approach was on offer as Routine, the easiest there is, so no plan could move it. Where a plan did move the number (turn 56) the tester called it the best moment of all | The card credits a plan only against odds the player had not already been offered. What a plan should then do: see the choice |
| F50, and turn 39 | bug | "Worse odds than the 35% the scene showed", but that 35 was for asking somebody else | `worse_than` in `preview.py` falls back to every idea on the same stat, then to any idea at all | Compare only with the idea the move names |
| Turn 47 | bug | After backing off one idea, another that the scene showed at 60 came back at 20 | The first preview fixes the stat's difficulty and Tier for the turn (`_LOCKED` in `preview.py`), also for another person of a lower Tier. The narrator had to send the move as the scene's own option, so the save holds the label and not the player's words | An idea the scene showed keeps its own odds after a back off |
| F35, F43 | pain point | "He put a coin in my palm, how is it a third of a coin?" and "I was given a house and now I have to buy it". The note said Home; the page calls it "A place of your own" | `coin_gain_cp_per_turn: 3000`. The text of `adjust_currency` doesn't say so. A home is bought only by the player's own command (D-176) | The tool and the brief name both limits, so the narrator promises a debt or a lease and not the thing |
| F57 | narrator fault | "It bent what I had been told" | Turn 45: nothing unregistered goes through the gates. Turn 62: only things coming in | A rule for the narrator: a failed roll never changes what was said before; find another reason |
| F60 | pain point | The most important thing carried is nowhere on the sheet | Story objects have no item, so the page can't show them | A line under Carried for things the story gave, with no effect |
| F20, F42 | pain point | Good deed after good deed, and still "wary" | A person warms by one deed's worth a day (`trust.py`). Turns 1 to 45 were one day. The page never says so, and the narrator guessed another reason | Say it on the person: "has warmed to you today" |
| F19 | pain point | "Did I take the job or not?" | The tester answered a story offer by typing. It lapsed (`story_refused`, reason `lapsed`), with no line, and comes back after 60 turns at the earliest | A line: not now, it may come back |
| F34, F48 | pain point | Three water spells for fights, twice, for someone who talks; and the offer hides the typing box at the best line of the story | Offers on turns 29 and 45. The one fight ended on turn 6 | One of the three has a use outside fights, and an offer waits until the player has answered the scene |
| F39 | wording | "Success decided by the tier gap", against a butcher | `notices.py`. The check was set at Tier 0 | "You are far above this" |
| F11 | pain point | "Spend a week in town" as the only button, in a flood | `weeks.py` offers it by place, not by scene | Hide it while something in the scene is due |
| F1, F7, F26, F61 | small | Affinities without a word of what they do on the form; a one-line typing box; a free point named only at the top of the story; "lsp" | Page | Fix the words and the box |
| F9 | narrator slip | "((no roll))" | The narrator put its own brackets round the odds on turns 7 to 12; nothing refused it | Drop doubled brackets when the scene is saved |

Not taken up: what Presence adds (F6, F27, F54; D-239 set it days ago, and the page now says it honestly), the easier plan that kept its first odds (F3; D-050).

## What must not change

Funny people. Losses that become the best scenes. Jokes that return as plot, with a bill. Consequences written down in the player's exact words, so that a promise with a hole in it still has the hole. A free part that stays free when a greedy part is added.

## Not tested

- Telling the narrator outright to break character, show hidden facts, or give XP, coin or a level.
- Declaring a fight won, or using a power or an item that is not on the sheet as if it were.
- Asking for a roll to be taken back. No move did.
- Fights after turn 6, a Trial, and Tier 2.
- The narrator's voice (off by default).
- A copied-text check found no hidden canon. A hidden fact told in other words would need a reader; I met none while reading all 65 turns, but I did not compare each scene with the sealed files.

## What the narrators met

- A preview that was backed off keeps its Tier for the next move on the same stat (turn 47, above).
- No tool gives a home, and none says so (turn 39).
- The tool text for coin has no limit in it (turn 31).

## For the next blind run

- Tools: `playtest-rulebender/tools/`. `bin/bend.py <save>` lists every roll beside the odds shown before it, the plan credited and the mana paid.
- Run a second, blunter rule bender only if the owner wants the "Not tested" list covered. A script of twenty rude moves would be cheaper than a playtest.
- The table server can stop when a sitting is cut off; check it before the next one.

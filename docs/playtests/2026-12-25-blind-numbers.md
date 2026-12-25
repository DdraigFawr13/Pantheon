# 2026-12-25 Blind playtest as a numbers and gear player

**Result: Tier 2 at turn 207, on the third Trial, from a new character, played to turn 215.** The other two blind testers needed 252 turns ([2026-12-24](2026-12-24-blind-tier2.md)) and 125 ([the fighter](2026-12-25-blind-fighter.md)). This one would play again, for the people and the story. They did feel stronger, but credited skills they bought, armour, plans, a rare ability and titles: "nothing from levels".

**Played on commit 3698f49, before MF8, MF9 and MF10.** Every note was then checked against `main` at e532081, where MF8.S1 to S9, MF9.S1 to S4 and MF10 are built. The table says what is still true there.

**What to fix is the owner's choice:** round `review-playtest-numbers-1` on the form inbox. It asked only about what the first two rounds did not. The owner kept every row on 2026-12-25 (D-237); the slices are in `docs/roadmap.md` MF12.

**Read with care**

- One tester is one opinion. This character had the fated start (D-206), which is stronger than usual.
- The tester was not told that growth was the question, but wrote "Do I feel stronger today" as a heading of their own (F141). Their transcript can't be read, so a leak can't be ruled out. The numbers below come from the save and do not depend on it.
- The tester is a subagent told to use the screen only; no hook enforces that.
- The checks against `main` are by reading the code, except where "replayed" is written.

**Cost, as reported by the agents:** narrators 267,218, 290,528, 308,962, 329,280, 324,636, 303,661 and 277,197 tokens over the seven sittings. The tester's tokens are not reported, so the total is higher.

Method as in the first run: two agents a sitting, a narrator and a tester, on the real Table page at phone size. The tester plays a big armoured smith (Iron, Blood, Storm), reads every number, compares gear and plans a build. The tester's own log, with spoilers folded: https://claude.ai/artifact/HjDJKX28RvSvTzLhcHipjX. Save, screens, raw notes and tools: project files, `playtest-numbers/`.

| Sitting | Last turn | Level at the end |
|---|---|---|
| 1 | 20 | 4 |
| 2 | 48 | 6 |
| 3 | 78 | 7 |
| 4 | 113 | 9 |
| 5 | 151 | 10 |
| 6 | 194 | 10 |
| 7 | 215 | 11 (Tier 2 at turn 207) |

The three Trials: turn 172 (46 in 100, rolled 49, a success at a cost, so a Setback and 3,463 XP lost), turn 203 (47, rolled 77, a Breaking and 10 Agility lost), turn 207 (47, rolled 46, through).

## Did the character get stronger?

Read from the save by `growth.py`; the whole table is `growth.txt` in the same folder.

| | Level 1 | Level 5 | Level 8 | Level 10 | Level 11 (Tier 2) |
|---|---|---|---|---|---|
| Vigor, the main stat | 33 | 47 | 58 | 66 | 74 |
| Max HP | 76 | 144 | 196 | 232 | 258 |
| Mean chance of a fight roll, in 100 | 68.3 | 63.8 | 76 | 64.2 | 66.3 |

- **Odds in fights rose to Level 8 and fell back** when the foes became Tier 2.
- **Armour was felt, weapons were not.** Armour took about 5, then 11, then 17 HP off each blow. Weapons went from 5 to 12 more in 100: "not a thing I can feel" (F118).
- **Skills together were felt most.** Iron Skin with Forge Armour turned an 80 HP blow into 10 (F139).
- **The same Tier 2 elite** took 230 HP over 10 exchanges at Level 10, and none over 3 at Level 11. A new Epic ability did most of that.
- **Outside fights little changed.** The 16 hard Vigor checks averaged 44 in 100 (turns 50 to 99, 4 checks), 45 (100 to 149, 4), 52 (150 to 199, 5) and 53 (200 on, 3), while Vigor went from 55 to 75.

MF9 answers the fight part: S1 to S4 are built. These numbers go to MF9.S5 as a "before".

## Notes

156, of which 44 are titled "Liked it". The main session checked the rest below; story taste, repeats and notes the tester corrected themselves are left out.

### New, and still so on `main`

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| F155 | bug | A beaten rift guardian had to be beaten again before the core would close; three rolls and 130 HP went on a core that could not close | Replayed: `won` is true at turn 193 and false at 208, on a floor still clear (cleared on day 15, now day 19, refills after 7). `rift_entered` and `rift_descended` in `src/pantheon/engine/state.py` start a new `RiftRun`; `close_core` in `rifts.py` asks for `won` | A core floor that is still clear counts as won; else tell the narrator the guardian stands |
| F24, F68, F104 | design gap | "Smith for 126 turns and I still have not made a thing" | No craft or gather event in the save. Smiths can't gather, their recipes need ore, none improves a weapon, and `src/pantheon/ui/cli/item_cards.py` says "No profession uses it yet" on rat pelt and crawler plate. The two pieces forged were plain checks with the item handed over | Needs its own short spec |
| F147, F148 | pain point | Poor for the run, then 14 shards sold for 140 silver | `src/pantheon/ui/cli/shard_cards.py` shows no worth; `_sell_shard` in `tools.py` pays half the list price | Show the price on the shard |
| F51, F121 | pain point | Two affinity ranks came unannounced | `src/pantheon/ui/cli/app.py` skips the line when the reason is use | Print it, and what the rank opens |
| F112 | pain point | The best skill was resting and the page did not say so | `src/pantheon/ui/cli/session.py` tells the narrator only | Show resting skills and turns left in the You box |
| F16, F136 | pain point | The storm choice on a foe weak to storm does not say so | Replayed at turn 99: the bolt's card gives the damage and no reason (`fight_cards.py`) | Name the weakness on the card |
| F149 | pain point | Three days in bed did not count as the full rest a second Trial needs | `trial_recovery` in `state.py` clears only on a rest | Clear it after the healer's days too |
| F50, F70 | confusing | "Standing with hale: -2": "is my family angry?" | `app.py` prints the raw id | The proper name, and what it changes |
| F46 | pain point | Build Charge gives a second move that needs another turn (seen at least five times) | `second_move` in `src/pantheon/engine/combat.py`; `fight_move` is then refused for the turn | Take the second move in the same turn |
| F59, F94, F141 | choice | "Likely" before a boost of 20 and "likely" after | The word bands of D-080 (18) and D-188 | The number beside the word. It reopens a settled choice, so it is a question on the form |
| F108, F115 | choice | The result card above the story tells the ending first | MF8.S8 changed this for the Trial only | The result after the story, outside fights |
| F6, F92, F105 | choice | "Outside a fight Vigor 59 feels like Vigor 33" | The averages above; MF9 covers fights only | A plan with numbers first |
| F65 | pain point (seen once) | A rumour said the rift had closed while the tester still stood in it | Both events are on turn 65 | Hold the rumour until the scene ends. Not on the form |

### Already fixed or already planned

| Notes | Where |
|---|---|
| F40, F44, F91 (rune skills crash outside a fight), F11, F29 (Feed) | Fixed, D-227 |
| F25, F45, F81 (Use and Equip stay grey) | Fixed, MF8.S2; replayed on the old and the new page |
| F27, F150 (Sent hangs) | Fixed, MF8.S2 and MF10.S3 |
| F131 to F134, F146 (the Trial) | Order and odds built, MF8.S8; the played Trial is MF8.S10 |
| F145 (a felled foe hit back) | Fixed, MF10.S1 |
| F47, F110, F152 (what a weave or a size gives) | Fixed, MF10.S2 and S3 |
| F88, F96 (offers with no "none") | Fixed, MF10.S5 |
| F138 (the best skill was not among the choices) | Fixed, MF10.S4 |
| F151 (Tier 2 announced as "Vigor +3") | Fixed: the card now says "You are Tier 2" (`tier_cards.moment`) |
| F82, F95 (nothing for a finished story) | Built, MF8.S7 |
| F43, F62 (loot names) | Built, MF8.S6 |
| F13, F42, F63, F114 (levels feel thin) | MF8.S9 and MF9.S3 built; MF9.S5 to come |
| F31, F61, F71, F72, F103, F107, F120 (gear all alike) | MF9.S2b and S3 built |

## What must not change

Failures that come back as a story (the broken heart of iron), typed ideas that work, foes who can be talked down, heavy blows that are announced, and the skills that work together.

## What the narrators met

- The brief gives the number of floors for small rifts only (`assemble.py`), so a narrator called floor 3 of six the core and had to take it back.
- The kinds of foe on a floor show only on the turn after arriving, so a fight can't start on arrival.
- `cure_injury` refused a physician in a town where the story had one.
- `record_beat` for a bounty needs a won fight or passed check in the same turn, so a delivery could not be paid when handed over.
- `craft` has no way to improve a piece, so narrators used a plain check and changed the pack by hand.
- The commit does not print new thread ids; one narrator closed the wrong thread.

## For the next blind run

- The saved tools of the first run lack `run/config.json`; the server refuses to start without it. The copy in `playtest-numbers/tools/` has it.
- Refresh the log page at least once an hour, with the time on it. It stood at turn 151 while play was at 194, and the owner took the run for stuck.

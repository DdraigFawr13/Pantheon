# Faster turns (milestone MF17)

- **Status:** Approved 2026-12-26 (D-252, round `questions-faster-turns-1`). S1 is built (D-252 "S1 as built"; timings under "Measured after S1"). S2 is built (D-252 "S2 as built"; timings under "Measured after S2"). S4 is built (D-252 "S4 as built"; timings under "Measured after S4"). S5, added after the four, is built (D-252 "S5 as built"; "Measured after S5"). The owner's reading page: https://claude.ai/artifact/BnD3mKi9ZvZB59K2aackSy.
- **Read with it:** D-252, D-160 (first speed work), D-209 (switching runs), D-251 and `docs/roadmap.md` MF16 (tricks), `.claude/skills/play/SKILL.md` "Each turn".

## Answer

**No refactor.** The rules engine is not what the player waits for. With a character at turn 142 (1,709 saved events), drawing the state takes 0.11 to 0.14 s once the program is running. The wait is the steps around the engine: waking the narrator, its replies, and starting the program again for every small command. That needs one new command and a different order of steps, not a rewrite. `session.py` (3,759 lines) and `tools.py` (5,059 lines) are large, but splitting them would save the player no time.

## Measured

**Taps with no story** (picks, rerolls, new run), from the Table thread's log, 2026-12-26, six taps, medians. The parts are medians of their own, so they don't add up to the total exactly.

| Part | Seconds |
|---|---|
| The tap reaches the narrator and it wakes | 4.6 |
| It reads the move | 4.1 |
| It works out and types the commands | 3.3 |
| The commands run | 6.6 |
| It types the page update | 2.8 |
| The page changes | 4.9 |
| **Tap to page** | **28.1** (22.8 to 31.2) |

- The same kind of tap took a median of 3 to 5 s in the six blind playtests, where a program on the same machine as the narrator passed the taps on.
- The commands: each start of `pantheon session` costs about 1.1 s, and a tap starts it four or more times. In one process the same steps took 0.02 to 0.14 s each, after 0.7 s to start.
- The page change: the page write is sent in one reply with the comment's answer and `watch`, and only runs once all three are typed. The page store's own time for `game/runs` (04:25:47.6) is 3.7 s after the write was typed (04:25:43.9). Page writes sent alone took 1.0 and 1.1 s.
- In five of the six taps the narrator also ran an empty command (about 1.4 s) before reading the move. Cause not known.

**Story moves:** 866 moves in the six blind playtests took a median of 24.6 s, 90 % under 35 s, with no wake and no page store. Fight turns are the quicker ones (medians 16 to 26 s, against 23 to 30 s outside fights). The wait does not grow steadily with the length of the game (turns 1 to 254). On the Table page that makes about 41 s (**estimate**: 24.6 plus wake, reading and page write). No ordinary story turn has been saved from the Table page since D-160 (`saves` branch: `main` and `ashes` last on 2026-12-15; runs made since hold an opening at most), so there is no real one to time yet.

**A new character** (runs `MainG` and `MainF`): create 27.2 s, first picks 23.6 s, last pick and opening 63.9 s. In that opening the narrator wrote the scene, counted its words and wrote it again: 13.5 s.

**What the narrator reads each turn** (`session begin`): 36,000 to 39,000 characters on the owner's runs, 58,000 to 62,000 on the long playtest saves. The narrator's command tool shows about 30,000 characters at a time, so every turn needs more than one read. In a 62,000-character brief about 22,000 are the skills and other due notes, 16,000 are canon on coin, peoples and factions, and 6,000 the scribe rules.

**What the page is sent:** 46,000 to 195,000 characters a screen, up to 74,000 of them lessons for sale. The effect on a phone is not measured.

**The Table thread itself** holds 380,951 tokens and shortens its memory by itself at 384,000. The next tap or two may set that off. How long it takes is not measured, and the narrator must then read its rules again. Page updates also hold it up: three between 03:39 and 04:33 UTC on 2026-12-26 took 59 to 85 s each, and a tap in that time waits.

## The skill round

- **Tricks add almost nothing to the engine's time.** An exchange against three foes ran as fast as any other command (1.2 s, nearly all of it starting up).
- **Tricks can add reading and replies,** which cost more. Three rules for MF16.S1, S2 and S4, so the work is not done twice:
  1. A trick is part of the same `fight_move` call. It adds no step and no extra reply, and a picked trick rolls by itself, as other picked options do.
  2. The rules for tricks are read once a session. The turn's brief names only what is special now, such as tricks already used.
  3. The new line on each card goes on the card, not into the brief.
- **S3 below goes together with MF16.S4.** Both change the narrator's instructions, and each such change needs its own narrator check (0.8 to 2.4 million tokens measured before), so one check covers both.

## Slices

| Slice | What | Saves | Waits on |
|---|---|---|---|
| S0 | A fresh Table thread now, and again whenever one passes 200,000 tokens (Assumed limit); no page updates while the owner is playing | Avoids a stall; not measured | Nothing, no code |
| S1 | One command for each tap: `session tap "<message>"` takes the page's message as it is, runs every step in one process and writes the screen. The page is written first and alone; the comment's answer and the save follow. The scene's length is checked by `finish`, never by the narrator | About 10 s a tap (28 to 18, estimate); about 5 s a story turn (41 to 36, estimate) | Nothing |
| S2 | A new character in two sends: every pick on one page, and the opening in the same trip. A free point, the two carried paths and ready skills can go along with the next move | About 45 s for a new character (115 to 70, with S1, estimate); a whole trip for each small choice | S1 |
| S3 | A shorter brief: canon, scribe rules and skill texts once a session, then only what changed; one read (under 30,000 characters), kept there by a test. Lessons leave the screen until they are opened | A few seconds a turn; timed when built | With MF16.S4 |
| S4 | In fights only: the blows on the page first, the story after | First news at about 17 s; the story about 4 s later than otherwise (estimates) | S1 |

**Files:** S1 `ui/cli/session.py`, a new `ui/cli/tap.py`, the play skill, the play guard; S2 `docs/play/pantheon-table.html`, `ui/cli/session.py`; S3 `narrator/assemble.py`, `ui/cli/session.py`, `prompts/narrator.md`, the play skill. S1 and S2 share no file with MF16.S2's list. MF15.S1 (merged) and MF16.S4 touch `session.py` and the play skill, so they never run beside each other.

**Acceptance:** ten taps and ten story turns on the Table page timed from the thread's log before and after, medians in the PR; every message form of the page has a test through `session tap`; every way back to the player still changes the screen's `version`; the same seed gives the same results; the narrator check passes after S3.

## Measured after S1

2026-12-26, on a test game with a private test page of its own, never the owner's saves or page. The same session played ten taps with no story and ten story turns the old way, then the same kinds the new way. Times are from the session's log, from the command being sent to the page having changed.

| Median | Before | After |
|---|---|---|
| Tap with no story, ten each | 5.2 s | 4.0 s |
| Story turn, ten each | 14.8 s | 13.4 s |
| Switch to another run, one each | 9.6 s | 7.0 s |

- **It does not show the 10 s a tap this plan estimated.** The old way was played there already at its best: every command in one go, the page write first. The live Table thread spent 6.6 s in commands, 3.3 s typing them and 4.9 s on the page change (above); here the new way took 1.1 s in the command (median) and the rest in one short reply and the write. Whether the live page gains the 10 s is known only once the owner has played on it.
- Part of the story turns' gain is shorter scenes: a median of 222 words after, 280 before.
- Not in these times: waking the narrator and reading the move (about 9 s, the same in both), and reading a long brief, which was cut to its end in both.

## Measured after S2

2026-12-26, on two test games with the private test page of S1, never the owner's saves or page. The fullest start: a fated character of a wild rite with four affinities, one affinity reroll taken, then every pick, up to the point where the narrator starts to write the opening. One character each way. Times are from the session's log, from the command being sent to the page having changed.

| From the form's page to the opening being written | Before | After |
|---|---|---|
| Taps the player waits for | 5 | 1 |
| Commands and page writes | 27.7 s (5.6, 5.4, 3.3, 5.9, 7.5) | 5.8 s |
| With the wake and reading the move, about 9 s a tap (from "Measured", **estimate**) | about 73 s | about 15 s |

- Without a reroll it was four taps and 22.1 s before. A character with fewer affinities had fewer taps to lose: two affinities took two pick messages, now one.
- Making the character takes 0.1 to 0.2 s longer (1.36 to 1.41 s against 1.22 to 1.26 s, three each), as every pick is worked out ahead.
- The screen of a new character is 190,871 to 239,557 bytes over eight starts (it was 294,783 as written before, on the start timed here).
- **Not measured:** the live page, with its real wake; how long a phone takes to unpack the skills; and writing the opening, which S2 does not change. The small choices sent along with a move save one tap each (4.0 s in "Measured after S1", plus the wake); that was not timed apart.

## Measured after S4

2026-12-26, on two copies of a blind playtest's save, never the owner's saves or page, with the private test page of S1. The same three turns of one fight against an elite, each played both ways with the same dice and a new scene of 256 to 267 words each time. The order was swapped from turn to turn. Times are from the session's log, from the command being sent to the page having changed.

| Median of three | Before | After |
|---|---|---|
| The page shows what the move did | 11.8 s (11.5 to 16.1) | 4.5 s (3.9 to 4.5) |
| The page shows the story | 11.8 s (11.5 to 16.1) | 15.5 s (15.4 to 19.7) |

- The story comes 3.7 s later (the plan's estimate was 4 s), for one more page write.
- **Not in these times:** waking the narrator and reading the move (about 9 s, the same in both), and reading the brief, which was cut out in both.
- **Not measured:** the live page; a typed move, which needs one more step before its result; and whether seeing the result first makes the story less exciting. Only the owner's play can say that.

## Measured after S3

2026-12-26, on two copies of a blind playtest's save, never the owner's. The same ten moves played side by side by one fresh narrator each, on the code before the slice and after it. Times run from the move being given to the turn being saved and its page ready.

| Ten story turns | Before | After |
|---|---|---|
| Median | 23.4 s (20.2 to 57.9) | 21.9 s (17.9 to 31.5) |
| All ten together | 286 s | 227 s |
| Text read a turn, median | 54,048 characters | 15,037 characters |
| Commands and other steps, all ten | 55 | 35 |

- **The median's 1.5 s is inside the spread,** with one narrator each way. The larger part of the total's gain is that the short brief fits in one read, and that the narrator before had two refused choices, the one after one.
- The rules read once at the start of a sitting are 120,814 to 139,206 characters.
- The largest test save's page went from 184,590 to 122,543 characters with its lessons packed.
- **Not in these times:** waking the narrator and the page write. **Not measured:** the live page, and a sitting long enough for the narrator to summarise.

## Measured after S5

2026-12-26, fresh narrators (Opus 5.6) on new test games, today's voice. "Refused" counts first saves that did not go through.

| Narrators | Before | After |
|---|---|---|
| Read the whole tool list: 4 games of four turns, and 4 openings | 1 of 20 refused | not run |
| Saw only its first 30,000 characters: 3 openings each way, the same seeds | 3 of 3 refused | 0 of 3 refused |
| The list | 94,265 characters | 63,850 characters |

- **Where it comes from:** while testing the openings (PR 447), 5 of 10 narrators had their first save refused, 4 of them because `here` was no list. That did not come back in the 20 saves of narrators told to read everything, and came at once (2 of 3) when the list was cut. That those four had not read to its end is an inference; their screens are gone.
- **What else was refused with the cut list:** `introduce_npc` without `tier` and `disposition` (3 of 3) or with a role over 40 characters (2 of 3), and `register_hook` without `due_condition` (1 of 3). The one refusal with the whole list was an Odd Gift offered with a check. The fifth refusal of PR 447 left no record of its reason.
- **Small samples:** three openings each way show the cause is gone, not a rate. Later turns were not played on the new list. The seconds saved were not timed: a refused save costs at least one more reply.
- Cost: about 2.25M tokens for 14 narrators.

## Limits

- Waking the narrator and reading the move (about 9 s) can't be shortened from here, and writing a scene takes most of the rest. A tap can't get much under 15 s or a story turn much under 30 s on this route (estimates).
- **An app on the owner's computer** is the way past that: buttons would talk to the engine with no narrator between, and there would be no wake. The owner chose the cloud page over it on 2026-12-15 (D-151), with the app as the fallback. The computer would have to be on. The owner decides after the first builds are timed (D-252).

## Not proposed

- A faster model, less thinking or shorter scenes: each trades away story quality.
- Running the engine inside the page: it would put the sealed and secret canon on the page.
- Faster loading of canon: saves about 0.2 s a command, and S1 leaves only one command.

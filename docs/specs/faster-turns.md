# Faster turns (milestone MF17)

- **Status:** Proposed 2026-12-26. The owner asked for the plan now and the work after the skill round. Nothing here is built. Questions: round `questions-faster-turns-1` on the form inbox. The owner's reading page: https://claude.ai/artifact/BnD3mKi9ZvZB59K2aackSy.
- **Read with it:** D-160 (first speed work), D-209 (switching runs), D-251 and `docs/roadmap.md` MF16 (tricks), `.claude/skills/play/SKILL.md` "Each turn".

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
| S1 | One command for each tap: `session tap "<message>"` takes the page's message as it is, runs every step in one process and writes the screen. The page is written first and alone; the comment's answer and the save follow. The scene's length is checked by `finish`, never by the narrator | About 10 s a tap (28 to 18, estimate); about 5 s a story turn (41 to 36, estimate) | The owner's answer |
| S2 | A new character in two sends: every pick on one page, and the opening in the same trip. A free point, the two carried paths and ready skills can go along with the next move | About 45 s for a new character (115 to 70, with S1, estimate); a whole trip for each small choice | S1 |
| S3 | A shorter brief: canon, scribe rules and skill texts once a session, then only what changed; one read (under 30,000 characters), kept there by a test. Lessons leave the screen until they are opened | A few seconds a turn; timed when built | With MF16.S4 |
| S4 | The dice or the blows on the page first, the story after, if the owner wants it | First news at about 17 s; the story about 4 s later than otherwise (estimates) | S1, the owner's answer |

**Files:** S1 `ui/cli/session.py`, a new `ui/cli/tap.py`, the play skill, the play guard; S2 `docs/play/pantheon-table.html`, `ui/cli/session.py`; S3 `narrator/assemble.py`, `ui/cli/session.py`, `prompts/narrator.md`, the play skill. S1 and S2 share no file with MF16.S2's list. MF15.S1 (merged) and MF16.S4 touch `session.py` and the play skill, so they never run beside each other.

**Acceptance:** ten taps and ten story turns on the Table page timed from the thread's log before and after, medians in the PR; every message form of the page has a test through `session tap`; every way back to the player still changes the screen's `version`; the same seed gives the same results; the narrator check passes after S3.

## Limits

- Waking the narrator and reading the move (about 9 s) can't be shortened from here, and writing a scene takes most of the rest. A tap can't get much under 15 s or a story turn much under 30 s on this route (estimates).
- **An app on the owner's computer** is the way past that: buttons would talk to the engine with no narrator between, and there would be no wake. The owner chose the cloud page over it on 2026-12-15 (D-151), with the app as the fallback. The computer would have to be on. Recommended: decide after S1 to S3 are timed.

## Not proposed

- A faster model, less thinking or shorter scenes: each trades away story quality.
- Running the engine inside the page: it would put the sealed and secret canon on the page.
- Faster loading of canon: saves about 0.2 s a command, and S1 leaves only one command.

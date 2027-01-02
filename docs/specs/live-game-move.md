# Moving the live game to main (MF21.S7)

Status: **Accepted** (owner, 2027-01-02, round `questions-live-move-1`: Claude tells the story on the shared Table page; the game and its notes go on the public `saves` branch; all of ChatGPT's further skills come, tested in fights first; no default vetoed). **Moved 2027-01-02** as the run `Stair` (D-309 "S7 as done"). Compared: `codex/chatgpt-table` at d2151dc0 with `main` at a8c3d71 (rules 2026.12.249), and a copy of the save at turn 39.

## What was tried (on copies)

- **The save loads on `main`**, also from its events alone, and the printed sheet is the same as on ChatGPT's version but for the words of the Talent and of the people's skill. Level, XP, HP, mana, stamina, stats, affinities, skills, coin and story are equal.
- The page's data differs in four more places: the cards no longer count the edge on the weapon for spells (61 against 65; 2F7); pelts and plates count as salvage (2 against 1; 2F6); runes wait for Level 5 (D-309 "S3"); and the rival's role reads as the old class until the first turn on `main` is saved. A test turn was played: it then read as the two affinities.
- **The whole move was rehearsed** against a local copy of the `saves` branch: a new run beside the six games, two made-up story notes brought in, a push, a turn, a second push. Only the run's own file changed.
- **There is no way back for turns played on `main`:** after one turn ChatGPT's version refuses the save (`unknown event type: rival_magic_set`).
- **Found, and mended by S7b (PR 543): a newer save did not load.** ChatGPT's version writes `guard_stopped` when a foe's block stops an attack, and `main` refused it. Now it loads and changes nothing.
- **Found, and mended by S7d: Held Edge would go dead.** ChatGPT's version can offer this skill at a full rest to someone with both Arcane and Conjuring, as this character has. A save that holds it loads on `main`, but `main` has no such skill, so it would be a bare name with no rules. **Likely:** in S7b's scripted play on copies from turn 39, ChatGPT's version offered it in 15 of 16 games, and most of those picked it (that thread's count, 2027-01-02).

## What the live version has and main lacks

| What | For the owner | Proposed |
|---|---|---|
| D-267 connector bridge | Plays through a private ChatGPT connector, without the preview page | Leave. See Security |
| D-267 shorter scenes | 160 to 240 words a turn, 265 to 375 at big moments; `main` asks for 180 to 270 and 300 to 400 | Settled by the owner, MF21.S5b |
| D-268 Held Edge | A skill for Arcane with Conjuring: block now, then strike past a block or take mana back | Bring (owner), S7d, before the move |
| D-268 to D-270 late techniques | From Tier 2, a skill grown twice gets one more trick (five skills), and three new ways for a third growth | Bring (owner), S7e, before Tier 2. **Built 2027-01-02** |
| D-268 tricks for skills that do no damage | They may also take Quick Trick and their affinity's way | With S7e. **Built 2027-01-02** |
| D-268, D-270 early foes | At Levels 1 to 3 a lone foe opens carefully, and a pair changes when one falls | Leave: the character is nearly past it, and fights were measured without it |
| D-271 filter in the skill list | Show only skills for attack, healing and so on | Bring, S7c |
| D-271 cleansing order on cards | Says what a cleansing skill would clear now | Bring, S7c |
| D-272 warning before bed | Says on the page that the evening isn't over | Leave: `main` tells it when it happens |
| D-280 Journal | A list of deadlines, buttons that jump to each part, promises under each companion, the date to find someone left behind | Bring, S7c |
| D-280 Week review | Shows both picks, for whom and the cost before the week is taken | Bring, S7c |
| D-281 after a lost story fight | Reminds the narrator to check whether the goal is gone | MF21.S5 settles it |
| D-272, D-277, D-281, D-289, D-290, D-292, D-298, D-299, D-302 | Narrator guidance | MF21.S5 |
| D-279 chapters on the page | Read and save the told story. On `main` only the Cloud page has them; the shared page's "Read it as a novel" always opens the first game's page | The moved game gets a Chronicle page of its own; S7c makes the link open the right one |
| D-282, D-283, D-300, D-304 and their scripts | Measurements; they change nothing in play, but for D-283's advice on early fights | Leave on the branch |
| D-273 | The same work as MF11.S17 | Already replaced |
| D-284 quieter polling | The Cloud page asks for the screen only when it changed | Already on `main` (S2) |

Everything else from D-274 to D-308 came in with S1 to S6b.

## Security (SAFE-01)

- **The proposed move opens nothing.** The shared Table page is an artifact that only the owner can open.
- **If ChatGPT goes on telling the story,** it does so on `main`'s Cloud page (`docs/CHATGPT.md`). Its preview link can be reached from the internet, so the secret and the host name must be set first. Without them only the same machine may open it.
- **The bridge** is half of a whole. `scripts/chatgpt_table.py` is the local half; the service that ChatGPT calls is in no file of the branch (searched: `read_pantheon_move`, `show_pantheon_screen`; only `docs/CHATGPT.md` names them). Bringing it means a service open to the internet that can send moves and read the screen. Who hosts it, who may call it and where its key is kept would each need an answer, then the `security-check` skill and the owner's approval. The save's 40 receipts show that the live game is played on the Cloud page.

## Where the saves are kept

`saves` is a public branch: anyone can read every turn, what the owner typed and the story notes. The six games are there already, and ChatGPT's log of this game is public on `play/ddraig-voice`. The shared page finds its games on that branch, so a private game can't be on that page as it is built today. Keeping only the notes out is a small build; keeping the whole game private needs a slice of its own (a private place for saves, and both scripts reading it). What was once public may have been copied.

## The slices

- **S7b, before the move: built 2027-01-02** (PR 543, D-309 "S7b as built"). Newer saves load, and `scripts/chatgpt_save.py` checks a save on a copy and brings its story notes along. It stopped at Held Edge until S7d was built.
- **S7, the move,** after S5, S7b and S7d: **done 2027-01-02** (D-309 "S7 as done"). Steps below. Fixes F17.
- **S7c, the page,** after the move: the rows marked S7c. A mock-up first for the Journal and the week, since they change a screen.
- **S7d, Held Edge, before the move:** **built 2027-01-02** (D-309 "S7d as built"). By `docs/specs/skill-design.md`, tested by the skill lab and in kit fights (85 % line), with a rules version. Its id stays the one in ChatGPT's version, so a save that holds it or has it on offer fits.
- **S7e, the late techniques** (one more trick for five skills grown twice, three new ways to grow), after the move and before the character reaches Tier 2; designed and tested the same way.

## The move, step by step

1. The owner ends the sitting in ChatGPT with a finished turn: no fight, no preview and no question open. ChatGPT plays no further turn.
2. The owner asks ChatGPT for one zip and uploads it here. Words to paste: "Stop the Table server. Put these in one zip and give me the file: data/cloud/game.db, data/cloud/game.story-notes.db if it exists, data/cloud/receipts.sqlite, data/cloud/game.turn.json if it exists (a turn in progress), and any file beside them whose name ends in -wal or -shm. Change nothing. Tell me the last turn's number."
3. Keep the zip untouched in the project files. Run `scripts/chatgpt_save.py` as `docs/CHATGPT.md`, "Bring a game here", says, with the turn number as told. It works on a copy and writes the save to play on, notes included, only if nothing is wrong.
4. Each line that begins with STOP holds the move; tell the owner. If it names a skill with no rules here, that skill is built first and the script run again on the same zip; the owner plays no turn in between.
5. Load the save it wrote as a new run (proposed name `Stair`) with the shared page's link, and push. The table thread updates to `main`, republishes the page and switches to it.
6. The owner compares the Character tab with ChatGPT's page, then plays one turn.
7. F17: on `play/ddraig-voice` the log's heading gets the right turns and a dated note names the two turns reworded after play (16 and 27); then that log ends, since the save holds every turn. The first scene on `main` accounts for the lamp in half a line, if it still matters.

## What will be different

- Claude tells the story, in the voice S5 settles. A tap is enough: no "Continue my turn".
- Rift-sense counts: +2 on rolls inside a rift, never in a fight (S6b).
- Scenes may be longer, more rolls are asked for and time passes (F14, F25; S5).
- A story note is followed until it is stopped, not for five turns.
- Runes wait for Level 5, stars come one by one from Level 2, and pelts count as salvage.
- Until S7c: no list of deadlines, no jump buttons, no filter and no week review.

## Going back

- **Before a turn is played on `main`:** go on in ChatGPT as if nothing happened. Its files were only copied.
- **After:** ChatGPT can go on from the turn the zip was made at, and the turns played here are lost to it. On `main` itself an earlier turn can be picked up with `session fork`.
- `scripts/saves.sh delete --run Stair` takes the run off the page's list, and `restore` brings it back. It does not take it out of the public branch's history.
- Never play both. Two stories from one turn can't be joined.

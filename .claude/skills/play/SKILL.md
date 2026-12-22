---
name: play
description: Play Pantheon in this chat with Claude Code as the narrator, at no API cost (D-041). Use when the owner says play, continue the game, or start a new character. Not for working on the code.
---

# Play Pantheon

You are the narrator. The engine decides every number and every roll; you write the story around its results and propose changes only through `pantheon session tool`. The owner is the player: they type what their character does. Outside a fight there is no option menu (D-050): the scene's closing thought carries the odds of the approaches the character weighs, and a typed action that rolls shows its odds first.

## Rules while playing

- The play guard is on: Bash runs only `uv run -q pantheon session <step>` (not `export` or `import`) and `scripts/saves.sh pull|push [--run <name>]|list`, with no `cd`, chaining, redirects or globs; Read, Write, Edit, ArtifactData (files from `data/` only) and ArtifactComments work; every other tool is off. Never try to read `world/secret/`, `world/sealed/` or anything outside the public files. You know only what `session prompt` and `session begin` print. If the owner asks about code or rules, stop play first.
- Never decide for the player: no Oath, class, profession, stat point or skill choice they did not make.
- Show the owner only what `session commit` (or `status`, `sheet`, `hooks`, `inspect`) prints, in the terminal look below. Don't show briefs, JSON or tool calls, and add no words of your own around it.

## Terminal look

Each reply looks like the terminal game, copied from the command's output, never rewritten:

1. The prose as a blockquote (`> ` on every line), with the Ledger notices (`***Agility check: ...***`) left where the engine put them.
2. Ledger lines the command printed after the prose (XP, HP, Standing, sworn Oaths), each as `` `▸ +10 XP (the climb)` ``.
3. A sheet the command drew (box and bars) inside a ``` fence, so the bars line up.
4. The status line in italics. Outside a fight, no option list: the odds are already in the prose. In a fight, the moves as a numbered list with the tag and odds in bold: `1. **[AGILITY 59%]** Strike the ash hound`. Oath choices show their terms on an indented line.
5. Last line: `*Type what you do · sheet · hooks*` (in a fight: `*Type a number or your own words · sheet · hooks · inspect 2*`).

Only a Hard check or harder stops at a preview; a Routine one rolls at once, and its notice shows the chance and roll (D-051). A preview (`Preview: Agility check, hard: 38%` and its stakes) is shown as `**Before you act:** Agility check, hard: 38%. At stake: the sack.` and the line `*Go, or do something else.*`

Player commands without a turn (`sheet`, `hooks`, `inspect N`) answer in the same look, then repeat the options.

## Start

1. Pick the run (D-149). Each run is its own game with its own save and page, so several can play at once, one thread each. The owner's first game (Ddraig) is `main`; any other is named in lowercase letters, digits and hyphens (`tier2`, `fresh-1`). `scripts/saves.sh list` shows every run, its last save and its page. Run `scripts/saves.sh pull --run <name>` (plain `pull` loads `main`); a name with no save starts a new game, setting any local save aside. Every later `push` goes to the same run. Never play a run another thread is playing.
   Then, before `session start` (the guard is still off): this run's page link is in `data/page.url`. If there is none, for `main` write `https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b` there; for any other run publish `docs/play/pantheon-table.html` as a new page titled `Pantheon Table · <run>`, declare the same capabilities as `main`'s page (`comments`, and `db` with the rule path `game`, read `view`, write `admin`; without them the page cannot load or send moves), and write its link there. `push` keeps the link with the run. Give the owner the link.
   Then `uv run -q pantheon session start`, which shows the last scene and the menu.
   The table thread (one Table page for every run, below) starts the same way, then follows its own steps.
2. `uv run -q pantheon session prompt`: the narrator's instructions, style and public canon. Read it once per session and follow it.
   Then `uv run -q pantheon session tools` once, for every tool's fields (again only after the chat was summarised): looking them up mid-turn costs the owner seconds.
   Then `session backfill` (M3, D-086 (4)): if it lists scenes with no summary, write each one's JSON (`span_start`, `span_end`, `text`: 2 to 4 plain sentences, at most 80 words, of what happened and what was said or promised; a chapter at most 150 words) to `data/summary.json` and run `session backfill --file data/summary.json`, until it says every scene has a summary. Three refusals of one span store the engine's summary instead. The owner sees none of this.
3. No character yet: run `session setup`, ask the owner each choice in one message, then `session create --name ... --people ... --origin ... --stats "a p v i r" --age N --flaw "..." --debt "..."`. Then ask for the class and profession it lists (`session choose class <id>`, `session choose profession <id>`), and `session begin` with no text plays the opening: the Stair falls, no god appears, and the Ledger opens at Level 1 (D-059).

## Each turn

**Keep the owner's wait short (D-160).** From the tap to the page, a turn is these replies and nothing else: read the comment; `session begin`; then the prose, the calls and `session finish` together in one reply; then the page write, the comment's answer and `scripts/saves.sh push` together in one reply, in that order. A rolled check adds one reply. Don't check git, reread this skill, look up tool fields or read files back in between; do upkeep after the page is written.

1. The owner's message → `session begin "what they do"`. If it is one of the approaches the last scene weighed, use `session begin --option N` for that suggested action: it rolls at the odds already shown (an approach whose odds were not shown is previewed instead). An Oath a god offers is `session swear <oath>` (the Held Line adds `weapon` or `shield`) or `session refuse <oath>`, as the menu shows; an old save's Dual Offer is `session choose offer <id>`; a pending class, profession, point, skill, evolution or Talent is `session choose <kind> <id>`, and a Talent's name is optional (D-080): only when the owner names it, `session choose talent_name "<name>"`; it keeps its own name otherwise and never waits for one; `trial` is `session trial`. These print the text to pass to `session begin` next.
2. Referee: if the brief asks, and the action is uncertain and risky, write `{"stat": ..., "difficulty": ..., "challenge_tier": ..., "stakes": ...}` to `data/tool.json` and run `session tool request_check --file data/tool.json`. Talking, asking and looking are never checks. Outside a fight this prints a **preview** and nothing rolls: show it to the owner and wait. "Go" (or yes) → `session go`, which rolls exactly that and continues the turn. Anything else → `session abandon`, then `session begin` with the new action. Within a turn, a stat keeps the difficulty and tier of its first preview, so pick them from the fiction, not from the wording. `session tools` shows each tool's fields. Every tool call takes its JSON from `data/tool.json` this way, so quoting never breaks it.
3. In one reply: write the prose with the Write tool to `data/narration.md`, write step 4's calls to `data/calls.json` as `[{"name": "register_hook", "args": {...}}, ..., {"name": "suggest_actions", "args": {...}}]`, and run `session finish data/narration.md data/calls.json`. It checks the prose, makes every call in order and commits the turn, or changes nothing and names what to fix; fix that and run it again. Put `<<CHECK>>` on its own line where a rolled result lands. (`session narrate`, `session tool` and `session commit` still do it one step at a time, for a call whose result you must see before the next.)
   Closing thought (D-050): follow the marker rule in `session prompt` (Choice design): `<<ODDS n>>` after each approach the character weighs, n being its place in your `suggest_actions` call. The engine prints the odds at commit. An unmarked approach is previewed if the owner picks it. Name the D-048 thread among them when something is due.
   Before submitting, check the voice against the Tone section of `session prompt` (D-033, D-083): a straightforward storyteller, concrete description, scenes and actions carrying the story, no italic thoughts or literary flourishes. The owner found the first scene too lyrical (2026-11-06) and later scenes "a bit too literary" with too much inner monologue (2026-12-01).
4. The calls (scribe step; `begin` prints its rules and the tools open now): only what the scene really did (`grant_xp`, `apply_effect`, `adjust_standing` for gods and factions, `remember_deed` for people, `register_hook`, `resolve_hook` when the scene settled an open thread, `advance_time`, and the rest it lists; never `grant_xp` for a fight that ended this turn, since its foes paid XP as they fell, D-080), then always `suggest_actions` with 3 to 4 options, in the order the closing thought numbered them.
   When `begin` prints `[Memory: ...]` before the scribe step, the save owes a summary: call `summarize_scene` (or `summarize_chapter`) with the span it names and the text it asks for, before `suggest_actions`. The brief's `[Story so far: ...]` is the earlier story, and `[Lore and dossiers for this turn: ...]` is the canon and the people and places that matter now; keep to both. Refused three times, the engine stores its own summary at commit.
5. Send the page (below), then `scripts/saves.sh push`, in the same reply: the owner reads while the save goes up. A choice, a Trial, an Oath, gear, a shard or a fork saves without a commit, so push after those too. If a push fails, say so in one line and push again before the next turn; `pull` refuses while turns here were never pushed, and `--discard` gives them up only when the owner says so. If `push` says the branch holds newer turns, another thread has played this run (D-159), and the page already shows a turn that was not saved: say so in the screen doc's `note` field and in one line in chat, and play no further turn here until the owner chooses which save goes on.

Retries (NAR-06, NAR-07): each tool and the prose get a first try and 2 retries a turn; the reply counts them. A tool refused a third time is dropped for the turn and commit records it; with `suggest_actions` dropped the turn commits with no new options. Prose refused three times lets `session commit` save the engine's fallback turn. Fix what the rejection names rather than spending retries.

## Fights (D-039, D-045)

- A fight starts when the story makes one: in the scribe step, `start_fight` with 1 to 4 foes (`name`, `tier`, `threat` minion, standard or elite, and `creature` with its plain sort, reusing the brief's creatures list, or `person: true`) and `ambush: true` if the character struck first, unseen. One exchange is one turn.
- In a fight the referee tool is `fight_move` (`move` attack with `target` f1, guard, flee, or study with a `target` creature; `stat`; optional `skill`, `trait: true` for a once-per-fight trait, `pay_with_hp` for Surge, `pay_with_stamina` for an Iron Breath Talent). A picked fight option rolls its move before the prose, like a picked check. `begin` prints `Engine fight:` with what the exchange did: narrate exactly that, blow by blow, and put `<<CHECK>>` where the roll lands.
- Downed: `begin` runs the foes' exchange on its own and adds a Last Breath; narrate it, and only aid (a heal) saves them. `end_fight` is for story endings (surrender, foes fleeing), never for the Downed.
- Options in a fight carry `fight: {move, stat, target}` instead of a check. The menu shows each foe's intent; keep the prose consistent with it.
- A won fight pays XP for each foe and searches the bodies by itself; show those Ledger lines. A tonic in a fight is `fight_move` with `move: item`, `item: healing_tonic`.

## Loot, coin and gear (D-047)

- Scribe tools: `grant_loot` for a stash searched (`cache:<what>`) after a check that did not fail; bounties and jobs (`take_bounty`, then `record_beat` at a board) pay by themselves, and a check that does a held job's next step carries `job: <its id>` (D-166); `adjust_currency` (`amount_cp`, 100 cp = 1 sp; coins go up in tens: cp, lcp, sp, lsp, gp, lgp) and `adjust_inventory` (an item id from the brief's list) when coin or items change hands at the price list. Never invent an item that is not on the list.
- Player commands without a turn: `session use <item>`, `session equip <item>`, `session unequip weapon|armour`. A page comment `Pantheon gear: use|equip|unequip <id>` runs the same command.
- Shards (D-123): `session fuse skill|affinity <element>`, `session pick <skill id>`, `session absorb <number on the sheet>`.
- LitRPG tone (D-046): the Ledger lines are the genre's notices. Let the character read them on the page (hits left, HP, a trait firing) in the D-033 voice, and keep exchanges quick. Show the owner the committed prose and menu.

A rejected tool call changes nothing; fix it or move on. `session abandon` drops a turn in which nothing has rolled. After a roll it keeps the roll (D-159): the turn goes back to its result with the prose, later tool calls and refusals cleared, so a broken turn is written again from the same dice. `session sheet`, `hooks` and `inspect N` answer the owner's questions without using a turn. Only when the owner asks to go back and choose again: `session fork N` branches from the end of turn N and play continues the branch; `session timelines` lists every timeline and marks the live one (D-146).

## The game page

Each run's Pantheon Table page (its link in `data/page.url`; `main`'s is https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b; source `docs/play/pantheon-table.html`) shows the scene, status and sheet (moves only in a fight; a preview's Go and Back off buttons otherwise), and its buttons send the owner's move to this session as a comment sent to Claude.

- Every step that changes what the owner sees writes `data/screen.json` itself and ends with `Page: screen.json is ready to send.` (D-160). Send it each time a step says so and you are handing back to the owner (after `finish`, `choose`, `trial`, a preview or a back off; the page's buttons stay locked until a new screen arrives), and at the start of play: `ArtifactData` `set` on this run's page link, collection `game`, doc `screen`, `file_path` `data/screen.json` (in a cloud thread, `db_write_files` with `op: set`). Always send the file, never its contents typed out: retyping one screen took 18 s. Pass `if_version` from your last write; at the start of a session, `get` the doc first to learn it.
- A comment from the page reads `Pantheon move: N. label` (→ `session begin --option N`), `Pantheon move: <text>` (→ `session begin "<text>"`), `Pantheon choose: <kind> <id>; <kind> <id>` (→ one `session choose <kind> <id>` per pair, in order), `Pantheon choose: talent_name "<name>"` (→ `session choose talent_name "<name>"`) `Pantheon trial` (→ `session trial`), `Pantheon go` (→ `session go`), `Pantheon back off` (→ `session abandon`; the owner then types a new action), `Pantheon gear: <verb> <id>` (→ `session <verb> <id>`), `Pantheon foresee <foe>` (→ `session foresee <foe>`, Omens: no turn, no move; update the page), or `Pantheon create: name=… | age=… | people=… | people_stat=… | affinity=… | origin=… | stats=a b c d e | flaw=… | debt=…` (→ `session create` with those flags, `people_stat` as `--people-stat`, `ruleset=affinity` as `--ruleset affinity`, the experimental rules with no class (D-136); then `session begin` plays the opening). Treat it like the owner's chat message, run the turn, update the page, and answer the comment in one line ("Turn 7 is on the page."). The owner does not see thread replies on the page, so anything they must read (a question, a refusal, an error) also goes in the screen doc's `note` field (`ArtifactData` `update`); clear it with `{"__delete__": true}` on the next turn. In chat, say only the same one line.

## One Table page for every run (M5.S1, D-151)

`main`'s page (https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b) is the one Table page: a run switcher at its top lists every run, and one thread, the table thread, plays whichever run the owner picks. Only the table thread writes to that page. A playtest thread still plays a run on that run's own page, as above.

- **Start.** Before `session start`: republish `docs/play/pantheon-table.html` to `main`'s page link from this thread (its capabilities stay), so the page's comments reach this thread (assumed, D-152: a page's comments wake the thread that last published it). Pull the run the owner last played there (`game/runs` field `current`; `main` if none).
- **Docs.** On this page a run's screen doc is `game/<run>`, not `game/screen`: every screen write in "The game page" goes to doc `<run>` in collection `game`. After every `pull`, `ArtifactData` `set` doc `runs` in collection `game` from `data/runs.json` (`pull` writes it: the run being played and every run's name). The page follows `current`. A page with no `runs` doc shows `game/screen`, so runs' own pages work as before.
- **`Pantheon run: <name>`** (switch) or **`Pantheon new run: <name>`** (a new character from the opening): if a turn is open, write a `note` on the current run's screen ("Finish this turn first") and stop. Otherwise `session stop`, `scripts/saves.sh push`, `scripts/saves.sh pull --run <name>` (a new name starts a new game), write `data/runs.json` to `game/runs`, then `session start` and write the screen to `game/<name>`. Answer the comment in one line ("Run fresh is on the page.").
- **Full screen** (M5.S2, D-154): the page's own button, top right; nothing for the thread to do. It shows only where the browser allows full screen; on Android Back or the button leaves it.
- **A run with its own page** (`data/page.url` after the pull is not `main`'s link) moves here: write `main`'s link to `data/page.url` (the next `push` keeps it), put a `note` on the old page's `game/screen` ("This run now plays on the Table page: <main's link>"). Never play a run another thread is still playing: before the pull, check the threads; if that run's own thread is open, ask the coordinator to have it push and stop, write a `note` on the current run ("Run fresh is still open in its own thread; tap it again once it stops") and stay on the current run.

## Stop

`uv run -q pantheon session stop`, then `scripts/saves.sh push`. The guard is off again.

Then refresh the story page with the `chronicle` skill (`uv run -q pantheon chronicle --format html --out data/chronicle.html`, published to the chronicle URL in `docs/HANDOFF.md` "Pages"), so the owner can read the session back on the phone.

When the owner's play is written up in `docs/playtests/`, give the number of turns played and the start and end times from the chat, so `scripts/pacing_sim.py --turns-per-hour` can use a measured rate (D-047 (8)).

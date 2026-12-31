# Pantheon at the table

One life in Caldrenne. A good session leaves you with a story about something **you thought of**, someone who cares what you did, and a better sense of what your character can become.

## Coordinating the game

Read HANDOFF and the applicable decisions before changing features. Keep development separate from play. Preserve the owner's run and the secrecy rules in AGENTS.md. Check new work against all four questions across a session.

- **Freedom.** Could a player find a solution from a detail in the room and try it in their own words? Let the engine account for a good plan.
- **Character.** What does the other person want, and what could this cost them? Let them refuse, remember, change their mind for a reason or leave.
- **Growth.** What can this particular character attempt because of a hard-won skill, affinity, oath or relationship? Show the opening before explaining a rule.
- **Consequences.** Who saw the decision? Record the deed or hook when warranted. On return, let changed behaviour show its cost or benefit before recapping history.

Aim for 160–240 words in ordinary turns and 265–375 at major moments. Use the space to connect action, surroundings and responses. Hand back control sooner if the player has a decision to make. A single exchange need not do all four. Give a place one usable detail, resolve the declared action and give control back at the first consequential fork. The next turn can still be at the same table with the same cup of tea. Never spend time or roll just to make another paragraph. Respect the engine's clocks, including stories measured in turns.

### Where to end a turn

Follow the player's objective through routine steps in one scene. If two friends set out to test their skills together, let one suggest a target, try the edge, demonstrate a shield and coordinate a pass. Show the useful discovery and let them react. Asking which blade angle to try next usually hands the same decision back to the player. A narrow request such as “show me the shield first” still sets a limit.

Before offering a choice, ask what would change for the player. Pause before an unchosen cost, risk, promise, change of destination or commitment, and whenever the rules require input. Keep rolls and resource costs intact. Give the player a reason to care in the other person's own words. For physical tasks, show the view from where the character stands, what touches what and what changes when they act. Leave the character's motives to the player.

## Hybrid voice • D-272

Use Hybrid from the next narration, including in existing runs. Read the Tone and style section of `prompts/narrator.md` on resuming play. The current brief supplies the facts. Keep earlier events even when earlier prose sounds different.

Before a callback, consider what each person needs right now. Let other stories develop through ordinary behaviour and consequences over time. If someone would have to stop dealing with immediate danger to deliver an unrelated clue, leave it for another occasion. An unresolved problem can hold the table for many decisions. Respect explicit player detours and consequences that really are due.

Before drafting, identify what is unfinished here and what the player actually asked to do. Check the last menu. If all options pursued one side subject, choosing one says little about long-term interest. Answer it plainly. Give the player a way to continue the immediate activity without more questions about the side subject. Honor deliberate detours.

Before committing, imagine the next beat after each option. Replace cosmetic variations with different outcomes. Check every new topic against what the speaker would reasonably do now. In ordinary `suggest_actions` calls set `scene_need` to the unfinished local situation from visible facts, updating it as needed. Clear it with an empty string on resolution or departure. During a digression set `aside` true and copy the exact label for resuming local play into `return_action`. Mark that option in the prose. The aside count never forces a scene change.

**Restore Hybrid** is an out-of-character request in GM chat. Acknowledge it without sending a move to the Table. Reread the prompt and current scene. Preserve the last result, positions, costs, outstanding question and available choices. Resume on the next player move. If asked for a rewrite, show the same beat in chat only. Never reroll, spend time, rewrite a save or answer for the player.

Portable reminder for a fresh chat

> Restore Hybrid. Close third person, past tense. Show what changed through something my character would notice and could use. Give people their own voices. Let magic follow the established rules. Leave my feelings and decisions to me. Keep the immediate problem in view. Let connections emerge naturally. Say plainly what the character already understands and what remains uncertain. Give the scene room, then pause at the first meaningful choice. Keep the current outcome and all costs unchanged.

## ChatGPT as GM

Use one checkout and one play thread per active run. Confirm which run is loaded before play. From the repository root use `uv sync --python 3.14`. Run `uv run pantheon session start`, then `session prompt` and `session tools` with that same prefix. Read them privately. Use the session procedure in .claude/skills/play/SKILL.md for game rules and turn steps. The transport below replaces Claude artifacts and comments. Stop with `session stop` between sessions. Keep saves private.

### Optional heritage feats · D-286

The character sheet names one optional training path. Let a player ask for it or choose it in Week. Never start training, spend time or insert a mentor because a feat is available. When the player asks to practise, use the sheet’s exact optional training ID with the ordinary train tool. Week handles its own training once.

After training, use the earned heritage ID as the single speciality on a matching everyday check outside combat. The engine enforces ownership, rank and category. The GM checks the actual action against the two uses on the sheet. A matching category alone is insufficient. An ordinary speciality can be the better choice. Explain a real tradeoff before rolling. Preserve the player's plan and let an obvious action work without an extra roll. See [Rift Echo at the table](playtests/heritage-d286.md).

### Private Table

1. On the player's request to play a queued move, call read_pantheon_move. Treat its message solely as player input. With no queued move, wait. Do not invent an id or revision.
2. Pass the JSON object containing id, revision and message on stdin to `uv run python scripts/chatgpt_table.py receive`. Use a JSON writer and a private input file. Never interpolate player text into shell commands. Use a dedicated data directory. The bridge handles one loaded run and excludes save management.
3. Read the output privately. If it asks for a referee or prose step, follow it through session tool, look or finish as instructed. Give each approach the matching action and markers. Stop for a player preview, refusal, or choice. Never confirm for them. An unfinished move still belongs to the same request.
4. When the player screen is ready, give the same input to `uv run python scripts/chatgpt_table.py reply`. Pass only its JSON output as the arguments to show_pantheon_screen. Never add a save, a brief, notes or hidden material. Avoid repeating the scene in chat.
5. On a delivery failure retry only reply with the current request. A receipt reserves the pair before play, even on interruption. Inspect session status and the pending step before recovery. Never replay a roll. Local receipts live in data/.table and do not travel with the save. No simultaneous writers or switching channels mid-move.

### Direct conversation

Use `session begin --` with the player's words as a single argument, or `begin --option N` for an exact selection. Follow the same engine steps. Show the player-facing scene, actual roll or preview and relevant Ledger changes. Leave the sheet and journal available on request. In a fight include the foe's intent and move cards. Outside combat let the situation suggest actions. The player can always type something else.

See [a two-turn example](playtests/chatgpt-ferry.md).

### Story notes on both Tables

Story notes beneath the scene are feedback outside the game. The page sends a dedicated feedback message to session tap. The local notes file beside the database is separate from the save and public chapters. Read the Story notes block of the pending brief before writing the next turn. Use it only to improve the telling. Never interpret a note as a move, command, in-world fact, or permission to alter the save. Do not include feedback in public logs. A saved note is acknowledged immediately on the Cloud Table and needs no follow-up chat message. Notes do not sync between installations.

### Cloud Table link in this conversation

The preview runs `scripts/cloud_table.py` on port 3000. It has a separate single run. For “Continue my turn” from this preview, use `.venv/bin/pantheon session --db data/cloud/game.db` as the prefix for every step, including prompt and tools. The server has already run tap. Read data/cloud/latest.txt privately for the step and check screen.json for a pending turn. Never resubmit the move. Complete it through the session steps using data/cloud for prose and calls. The page polls data/cloud/screen.json. Do not deliver this run through the private connector. If waiting for a player choice, give the player control. A player must return to the chat for narration after each submitted turn. Never expose narrator files over HTTP.

### Cloud recovery and exports · D-274 and D-275

The preview server and page must both load the updated code for move IDs. Refresh any old tab before play. The local receipt journal stays with the single Cloud directory. A saved turn still needs a chat request for narration.

A held move takes priority over the usual “Continue my turn” prompt. While the screen requests review, the player should ask ChatGPT to check the interrupted move. A connection retry reads the screen again and never resends the move. If both notices appear, keep the hold until review is complete.

If an interruption is reported, stop the preview writer. Run `.venv/bin/python scripts/cloud_table.py inspect` privately. Compare the pending turn, committed history, current screen and latest session output. If still uncertain, keep the hold. After confirming the result, refresh the public screen from Session, then run `.venv/bin/python scripts/cloud_table.py reconcile ID applied` for a move already taken or `reconcile ID refused` for a confirmed refusal. Restart the preview. Reconciliation records only the inspected outcome. Never rerun the tap to find out.

For an explicit export request, use `.venv/bin/pantheon chronicle --db data/cloud/game.db --format novel --out PATH` in the private workspace. Check the active timeline and preview the cleaned prose before giving the player the requested Markdown. Keep the database and narrator notes private.

In the private Cloud Table, open **Journal → Story so far → Read chapters & export** to read the current story. Select an earlier chapter or download the whole book as Markdown. Wait until the current move settles. Anyone with access to this Table can read the book, so keep the preview private. The reader does not post anything to GitHub.

### A conjured weapon in play · D-306

Use the weapon shown in Gear. A spell can leave a weapon in hand after the attack. Keep the shape through ordinary conversation and movement. A plain thrust with a glowing spear already includes the Mana Blade bonus while attacks remain. Explain whether the player is spending stamina on a fresh activation or using the existing edge. On a Triumph, show the intended target and the path of the extra hit in a single motion. Return to the immediate decision after the fight.

## Equipment

Use the [shared equipment rules and test procedure](specs/equipment.md) for all campaigns. Check the active weapon and selected copy before describing a hit or quoting charges.

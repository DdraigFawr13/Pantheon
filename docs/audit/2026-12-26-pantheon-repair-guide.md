# Pantheon | Audit and repair guide

## 00 | What to fix first

> A player should be able to close the phone after a costly choice, reopen it a week later and get one consistent answer about what happened, what it cost and who remembers.

**Baseline** [DdraigFawr13/Pantheon at 306d7ce](https://github.com/DdraigFawr13/Pantheon/tree/306d7cea4e4df9008f4cde0dd6a711fea22adc62), rules 2026.12.209, save schema 4. Reviewed December 26, 2026 Pacific time. Some project records are dated December 27. This is a repair proposal. No game rules or saves changed.

### Three decisions

**Keep the architecture.** The deterministic engine, typed proposals, replayable turns and free-form narrator give Pantheon a sound basis. Most serious problems occur where one component describes the work of another. Fix those handoffs before adding another abstraction or rewriting the narrator.

**Start with recovery and numeric truth.** I reproduced a saved turn that blocked the next move and a narrator claiming XP before an award. Both undermine trust even when SQLite is correct. Start with failing tests for E3 and E1. U2 can proceed independently.

**Finish the approved story work.** MF11.S5a already covers the early ending and missed engagement. Use N1 and N2 to test that design. Avoid creating a competing story system.

### How to navigate this guide

- **E1–E6 (PDF 2–8)** cover number validation, interrupted saves, instructions, interface tests and balance.
- **U1–U4 (PDF 9–12)** cover submission, retries, returning after a break and assistive technology.
- **N1–N4 (PDF 13–16)** cover payoff, free-text agency, prose rhythm and alternate outcomes.
- **A1–A4 (PDF 17–20)** add save compatibility, hidden information, long campaigns and release checks.
- **S1–S6 (PDF 21–26)** compare three voices, recommend a default and show how to handle combat, quieter scenes, character speech and narrator testing.
- **V1–V3 (PDF 27–29)** give the delivery sequence, release tests, evidence and limitations.

Priority reflects impact and urgency. “Reproduced” means a local probe exercised the behavior. “Recorded” refers to repository playtests on named earlier builds. “Review” describes a code path or risk. Suggested targets are proposals unless identified as project rules.

## E1 | Match numbers to what actually happened

> High · Reproduced in the shared validator and in session play. A valid number can describe the wrong resource, person or direction.

### Evidence and cause

With only 12 allowed, “You gain 12 XP” and “You lose 12 HP” both passed. An unlisted 13 failed. A temporary Wren session accepted “Wren gained 1 XP.” before a reward tool ran. The sheet and accepted results contribute integers to a common set. Once flattened, level 1 and an award of 1 look identical.

### Implementation

1. Add a shared, read-only list of facts beside the existing allowed numbers. Each fact needs a subject identifier, resource, kind, signed amount, unit and originating event or sheet field. Distinguish balance, cost, damage, healing, award and quoted probability. Collect only visible facts from the current replay and accepted results.
2. Derive changes from the engine’s settled facts. An attempted heal of 8 at 18/20 restores 2. A hit for 8 with 3 absorbed costs 5 HP if those are the engine’s results. Keep raw hit, absorbed amount and actual loss separate. Preserve individual hits and never infer causality from the net turn delta.
3. In both prose entry points, parse explicit mechanical claims first. “You have 12 mana” needs a balance. “You spent 12 mana” needs a cost. Normalize player names and pronouns. When a recipient is ambiguous, request wording without the figure. An ordinary count such as “three doors” stays under the existing prose rules.
4. Session prose may precede bookkeeping. If no award exists yet, let the Ledger report it once awarded. Never create a reward to make prose true. Rebuild facts on reroll, rejection and replay. Do not carry superseded outcomes into the next attempt.

### Acceptance tests

Given 12 mana, a companion losing 4 HP and a player award of 3 XP, accept the balance and award. Reject 12 XP, a loss of 3 XP, the player losing 4 HP and a repeated award counted twice. Run through the API loop, session narrate and session finish. Verify retries consume no additional game resources.

Source — src/pantheon/narrator/assemble.py 328–356, narrator/loop.py 497–510 and 877–892, ui/cli/session.py 694–744 and 1364–1399. NAR-04, D-033.

## E2 | Catch ordinary wording without silencing dialogue

> Medium · Reproduced. The same outcome can pass or fail depending on tense or how the author writes the number.

### Repair the narrow bugs first

The expression `rolled?` matches “rolle” and “rolled”. Replace that part with `roll(?:ed)?` while retaining the existing subject and dice context. Test present and past tense together. “You roll a 12” and “You rolled a 12” should both be refused even if 12 occurs on the sheet. “You roll a barrel” and “She rolled her shoulder” must survive.

“You gain zero XP” and “You spend two more points of mana” also passed without authorized values. Add zero to the word parser. Recognize a short, explicit set of modifiers and compound units such as “more points of mana”. Parse the complete phrase before matching a number. For unrecognized mechanical constructions, return a specific rewrite request instead of silently accepting a substring.

### Use a shared test table

- **Equivalence** — 12, twelve, Twenty-one and twenty one. Verify case, hyphens, punctuation and unit aliases. Reject a decimal presented as a whole-number outcome.
- **Direction** — “lost two more HP” needs a loss of two. “Has two HP left” needs the final balance. “Took no damage” needs a confirmed zero result if it describes this hit.
- **Dialogue** — “I’ll pay you five tomorrow” is a promise, not a completed transfer. “She counted the coins twice” is descriptive. Keep ordinary dialogue intact.
- **Correction** — Tell the narrator which clause lacks support and give one safe action, such as “Describe the recoil. The Ledger will show the loss.” Do not expose hidden state.

### Rollout and stop condition

Correct the tense bug independently. Replay selected approved transcripts through the broader parser in report-only mode. Manually classify every new refusal before enforcing it. Keep the existing two-retry ceiling, then use the established fallback. Require zero false refusals in the agreed dialogue fixtures and no additional tool execution caused by wording alone.

Source — src/pantheon/narrator/validators.py 8–55 and 103–119, narrator/notices.py, tests/narrator/test_loop.py, tests/test_session.py. NAR-04, NAR-06, NAR-07.

## E3 | Recover a committed turn exactly once

> High · Reproduced on a temporary save. The turn survived. Recovery told the player nothing had been saved.

### Failure sequence

Session.commit writes the SQLite transaction, calls Session.wrote to update narrator memory, unlinks the pending JSON and records display metadata. I interrupted wrote. The database held turn 1. Begin returned 1 because the file still existed. Commit returned 1 because the save had advanced. Abandon returned 0, reported no save and left turn 1 intact. The evidence shows a blocked turn and misleading guidance. I observed no duplicate charge.

### Durable design

1. Assign a stable action ID when creating Pending. Preserve it in every reconstruction, including rolled_turn, retries and preview confirmation. For a phone move, reuse the intent ID from U1. Bind it to the full timeline ID and the expected starting position. A short display prefix is insufficient.
2. Add an optional receipt to Database.commit_turn. In the same transaction as events, turn, summaries and snapshot, record timeline, action ID, base position, committed turn and result reference. Enforce uniqueness per timeline and action. Reject reuse with changed input. Keep the CLI caller compatible. See A1 before changing schema.
3. Reconcile before no_pending, replay, startup and screen creation. If receipt and committed row match the pending action, rebuild only derived output and remove the file after checking it still describes that action. If the database still expects this turn, resume. For conflicting records preserve the file and show a recovery notice. Never replay a roll to repair a screen.
4. Treat narrator memory, shown odds and page generation as rebuildable. Reuse committed narration, odds events and persisted summaries. When the memory file cannot be refreshed, allow a full reread. Write replacement files beside the originals and rename atomically. Keep one writer per run.

### Legacy saves

Older pending files have no ID. A matching turn number or identical player text cannot prove identity. Preserve ambiguous data, display the committed scene and provide an explicit reconciliation choice. Never discard the last roll. An exact recovery should say “Turn 1 was saved. You can continue.”

Source — src/pantheon/storage/db.py 510–546, ui/cli/session.py 420–450, 557–576, 661–675, 1508–1527 and 1604–1653, narrator/sitting.py 58–63. OPS-03, D-159.

## E3 tests | Interrupt each write boundary

> The decisive test compares a recovered game with an uninterrupted copy. Both must reach the same next roll.

### Regression fixture

Use the existing Game helper and even_hits fixture in tests/test_session.py. Create Wren with the existing seed, choose the start, begin, narrate a plain sentence and submit SUGGEST. Patch Session.wrote to raise InterruptedError on the first commit only. Restore the method and open a new session against the same temporary path. This is the exact interruption point from the audit. Also use a subprocess exit at the same boundary to cover cleanup that an exception might otherwise run.

### Expected outcomes by interruption point

- **Before SQLite commit** — Inject a failure after writing events and before inserting the turn. Reopen with no partial rows. Resume the original pending action. A roll already revealed to the player must stay fixed.
- **After commit, before wrote** — Find the receipt, show the saved scene and clear only the matching pending record. The next begin should succeed without abandon.
- **After wrote, before unlink** — Repeating memory maintenance produces no duplicate reminder. A second startup performs no further repair.
- **After unlink, before shown metadata** — Restore the same displayed odds from accepted events. Never ask for the move again.
- **After publication, before acknowledgment** — Redeliver the same phone intent. Return the stored result. A later legitimate identical sentence with a new ID still works.
- **Wrong run or different timeline** — Leave both games unchanged. A pending record from the parent cannot authorize a child. Repeat with a damaged JSON file and an unreadable side file.

### What to compare

Compare state, wallet, inventory, event order, summary spans, recorded turn text, next random draw per stream, screen controls and count of receipts. Include a rolled action, a no-roll action, turn 10 with its snapshot, a level-up and a summary boundary. Reopen twice. Use fixed inputs and a temporary directory. Exclude timestamps and newly allocated IDs from equality checks.

Keep the existing moved-save test. It changes a pending turn number and correctly demands caution. This new case supplies positive proof that the action committed.

Source — tests/test_session.py 317–327, tests/storage/test_db.py, tests/test_tap_d252.py, src/pantheon/storage/db.py 600–625.

## E4 | Make the current build easy to identify

> Medium · Source review. The README points to M1d, the handoff opening describes M2 as planned, and the latest entries describe MF18. A contributor can easily start from the wrong assumptions.

### Repair the entry points

**README.md** should explain what the game is, what can be played today, how to launch the supported modes and where to read current status. Replace the historic “next” paragraph with a relative link to the handoff. Keep setup instructions, including model configuration, separate from project history.

**docs/HANDOFF.md** should open with one current snapshot. Derive the rules and schema versions from src/pantheon/engine/version.py. Give each active track one line with its current slice, what is merged, what is waiting, and the evidence link. Move superseded phase text to the existing monthly archive. Keep settled design decisions in DECISIONS.md. Avoid maintaining a second manual list of test totals.

**docs/roadmap.md** should remain the authority on approved work. Check the latest merge and active work before naming the next step. Parallel tracks can each have a next action. The approved documentation publishing workflow still applies when changing the roadmap.

### Example replacement for the README

“Pantheon supports local play and a narrated session with a companion phone page. For the current rules, active work and known limitations, read the handoff. For the reasoning behind a rule, use the decision log.”

### Verification

Have a clean checkout answer four questions from the first screen of each entry point. Which play modes work? Which build created a test result? Which changes are approved but incomplete? What should I test first? Resolve every contradiction. Check links and run the existing master sync check. On this checkout the check reported 10,900 bytes in HANDOFF against its 8,192-byte target and one oversized line.

A lightweight check can compare a single marked status block with the version constants. Avoid scanning historical decisions for old milestone strings. This keeps a documentation cleanup from invalidating legitimate historical records.

Source — README.md, docs/HANDOFF.md, docs/DECISIONS.md D-251 to D-258, docs/roadmap.md, .claude/master/RULES.md CTX-02.

## E5 | Test the phone and engine together

> Medium · Source review. The Python checks protect many screen fields. A valid field can still be ignored, hidden or handled in the wrong order by the browser.

### Build a small repeatable harness

1. Reuse Game in tests/test_session.py to produce real session screens in a temporary directory. Start with creation, ordinary scene, hard preview, refusal, fight result before prose, abandoned turn, saved turn, switch and return. Strip personal data and use synthetic public text. Keep fixtures reproducible from a named seed.
2. Load docs/play/pantheon-table.html unchanged in a browser harness. Supply a local stub for window.claude.use with db and comments. Implement doc(path).onSnapshot, canSendToClaude, anchorFor and sendToClaude. Keep a queue of snapshots and promises so the test controls their order. Never connect a test to a real comment thread.
3. Capture the outgoing message and feed it to session tap in the disposable game. Run the next scripted engine step, then deliver its actual screen. Assert the right run, pending action, preview terms, available buttons, focus, draft, announcement and eventual database count.
4. Use a controlled clock for the ten-minute wait and wake window. A test must finish in seconds. Inject disconnect, response before acknowledgment, double press and out-of-order callbacks. Test a stale snapshot without assuming versions are chronological strings.

### Minimum acceptance matrix

- **Hard check** — Show exact odds and stakes before any random draw. Go rolls once. Back off before a draw preserves the random stream. After a draw the original result stands.
- **Refusal** — A note with the same text and a new version releases only the appropriate wait. The draft remains editable.
- **Fight** — Interim damage appears once. Prose does not re-enable a spent move before the final screen.
- **Reload or change of run** — Drafts remain separate. A delayed result for A cannot modify B.

Start with an offline development harness. Add it to CI only after choosing a supported runner and measuring its cost. A4 covers the trigger.

Source — tests/test_table_page.py, tests/test_tap_d252.py, tests/test_page_notes_d232.py, docs/play/pantheon-table.html 810–850, 1087–1095, 3109–3215.

## E6 | Measure growth across different ways of playing

> Medium · Evidence gap. Earlier fighters reached Tier 2 on turns 125 and 132 but described progression differently. The later MF18 changes make those historical results unsuitable as current targets.

### Separate three questions

**Can the build win?** Use scripts/balance_growth.py and the existing kit tests for controlled combat. Match starting state, gear, enemy composition, tactics and seed across comparisons. Keep ordinary and exceptional starts separate. Record win probability, turns, resources remaining, severe losses and the move that changed the outcome. Track the distribution across kits so a healthy average cannot conceal a weak group.

**When does a player get a meaningful new option?** Replay combat-heavy, social and mixed routes under the same rules revision. Start with 12 matched seeds per route as a pilot. Log first meaningful deed, fourth deed, offered choices, first selection, first practical use, first setback, level and tier gates. Compare turns and elapsed play time separately. Report incomplete runs and the reason they stopped.

**Does the player notice?** Before showing the sheet, ask which earlier obstacle they would now handle differently and why. Test that answer in play. Record a concrete new tactic, a faster familiar action and a number that changed without changing behavior separately.

### Decide what to change

- If a social route has fewer eligible opportunities, inspect deed recognition and availability before changing universal XP.
- If rewards arrive on schedule but go unused, compare offer relevance, card clarity and actual opportunities. A reward that opens a new solution matters even when its raw damage is low.
- If new skills dominate every situation, check opportunity cost, counterplay and weaker alternatives using paired encounters. Avoid changing prices and encounter strength simultaneously.

### Repeatable baseline

Run `uv run python scripts/balance_growth.py --date 2026-12-26 --runs 400 --jobs 2 --save /tmp/growth.json` in a Linux test checkout. On the candidate use the same arguments with a different save path and the original file as --before. This is a proposed experiment. The combat script does not simulate a social campaign.

Source — docs/playtests/2026-12-25-blind-fighter.md and 2026-12-25-blind-ordinary.md, tests/test_balance_growth.py, tests/test_big_deeds_page_d256.py. D-256, D-258.

## U1 | Tell the player whether a move arrived

> High · Reproduced wording conflict. The message says delivery may have succeeded while the heading says “Not sent”. A duplicate game event has not been demonstrated.

### Change the experience first

**Sending** — Preserve the exact move and selected extras. Disable duplicate submission. If the player switches runs, keep status with the original run.

**Confirmed refusal** — Use “Move not sent” only when the service guarantees no post. Explain the remedy. Return focus to the draft. A narrator refusing a move after receiving it should instead say why it did not happen.

**Delivery unknown** — Say “We lost the connection. Your move may have arrived.” Offer “Check for reply” and “Keep draft”. Refresh the run list and screen. Unchanged state cannot prove non-delivery. Until duplicate protection exists, avoid a prominent immediate resend. Preserve a deliberate recovery path for a permanently disconnected session.

**Received or completed** — A comment acknowledgment means the transport accepted the post. A matching preview or committed result gives the actual game status. Say “Waiting for the narrator” until there is evidence of an outcome. Do not clear a draft edited after sending.

### Make retries safe end to end

Start with turn-producing moves. Create a random intent ID once per deliberate submission. Preserve it with the frozen action, run, full timeline reference and starting position on retry. Send structured metadata using a versioned message format parsed by tap.play before tap.take. Encode the player text separately so a literal suffix cannot be mistaken for metadata. Continue reading legacy comments.

Check run ownership and the expected position first. For an existing matching pending action, show its status. For a committed action, return its receipt. Reject changed content under the same ID. Perform this check before the branch that can abandon a pending preview. Protect Go and Back off with their own command identity tied to the original preview. Never auto-repeat purchases or multi-step gear changes without separate guarantees.

### Rollout

Deploy a receiver that accepts both formats before enabling new messages on the page. An old session should keep using its existing format. Test two tabs, identical consecutive legitimate actions, a changed draft, stale confirmation and a wrong run. Each intended turn should commit at most once.

Source — docs/play/pantheon-table.html 2223–2305, src/pantheon/ui/cli/tap.py 48–121 and 174–191, .claude/skills/play/SKILL.md 126–146.

## U2 | Give every send its own timeout

> Medium · Reproduced in isolated JavaScript. An earlier failed attempt can release the wait for a later successful retry on the same screen.

### Reproduction

The Table sets sentAt to the current screen version and uses that value in the timer closure. In a controlled test, the first post failed, a second post succeeded at version 42, and firing the first timer changed sentAt from 42 to null. Other engine state may still disable controls. The result proves a stale callback, not a second committed turn.

### Minimal independent patch

1. Give each call to send a unique local attempt token. Store its token, run path, stable intent ID, expected screen version, deadline and timer handle together. Keep the version for screen reconciliation. Do not reuse it as a timer identity.
2. Centralize completion. Before any delayed success, failure or timeout changes the UI, check that the active token and run still match. Cancel the handle when an attempt settles. The comparison remains necessary because a callback may already be queued.
3. Bind saved waiting state to the run and intent. On restore, allocate a fresh local token and schedule only the remaining time. On run switch detach the old timer. Preserve the old pending intent so the original run can recover.
4. Apply the same guard to clearing the input, writing session storage, changing the active thread, blurring controls and showing errors. A reply can arrive before sendToClaude resolves. A late promise must not clear a new draft or overwrite a completed screen.

### Regression timeline

At minute 0 fail attempt A. At minute 9 accept retry B on the unchanged screen. At minute 10 fire A’s callback and confirm B is still waiting. At minute 19 expire B into the unknown-delivery state if no matching result arrived. Repeat after reloading at minute 9.5, switching runs, and receiving a preview just before timeout.

A timer releases the local wait only. It cannot cancel a committed move or prove that a request failed. The token fix can ship before the receiver changes in U1.

Source — docs/play/pantheon-table.html 810–850, 2156–2175, 2223–2251, 2345–2350 and 3195–3215. SENT_MS is 600,000 milliseconds.

## U3 | Help a returning player make the next decision

> Medium · Verify the current build. In an earlier simulated phone test the return card appeared on two of seven returns. Four returns mentioned forgotten names. MF14 has since changed the behavior.

### Start with what already works

The December 25 test used simulated gaps and a resized browser. A later MF14 evaluation recorded the current moment and people on all 30 turns. The current page already has long and compact versions. In a fight, preview, oath clash or blocking choice the compact version returns early after a line of context. This is where to test whether readers can recover a name and motive.

### Proposed interaction

Put the immediate decision first. Give one sentence of context, a short person-and-motive line when known, and a “Last scene” action. Use the existing left_off fields. If the compact mode lacks room, make names expandable without forcing a tab change. Never add a generated motive that has no recorded basis.

**Illustrative copy** — “You left the ferryman waiting at the crossing. He needs your answer before dusk.” Below that, show the pending action and its actual stakes. If no deadline exists, omit it. A reader returning mid-roll gets the accepted result first. An optional point or skill can wait in Character.

Keep the return context visible until deliberate dismissal or an accepted move. A failed post, passive refresh or another run’s activity should not dismiss it. Preserve an edited draft when navigating back to the scene.

### Test on a phone

1. Record the current behavior at 360 × 740, 390 × 740 and a larger Android viewport. Repeat with the keyboard open and enlarged text. Cover a new device, overnight return, one week away and a fresh reply arriving during the five-second wake window.
2. Include an ordinary scene, an unspent point, a fight, a hard preview and an overdue obligation. Use identical saved states before and after the change.
3. Ask who is present, what just changed and what is waiting. A proposed target is all three in 15 seconds without opening the Journal. Record mistakes, time and taps. If the current layout succeeds, keep it.

Source — ui/cli/phone.py 120–136, docs/play/pantheon-table.html 1863–1936, tests/test_left_off.py, docs/playtests/2026-12-25-blind-phone-player.md and eval-2026-12-26-b.md.

## U4 | Preserve focus and announce the right change

> Medium · Accessibility review. Multiple live regions can compete while the changing dock status has no explicit announcement role. Actual screen-reader behavior still needs device testing.

### Establish one announcement policy

Use one persistent polite status region for short ordinary transitions. Keep a separate alert for errors that require attention. Change only the text that matters. Suppress identical messages for the same action and stage. A new action with identical words must still be announced.

- **Move sent** — Announce “Move sent. Waiting for the narrator.” Keep focus in the composition area if the player has started a new draft.
- **Preview ready** — Announce the action, odds and immediate stakes once. Associate the Go and Back off controls with the visible explanation. Never commit a roll just because focus moved.
- **Combat result** — Announce the mechanical result once. When the narrative arrives, provide “Read new scene” without repeating the damage or reading an entire scene over the player.
- **Connection uncertain** — Announce one actionable warning. Let the player check the reply or keep the draft. Do not echo the same warning every time the page polls.

### Focus and reading order

Keep the status element mounted outside the region regularly rebuilt by render. Preserve the focused control by semantic identity across redraws. If it disappears, move focus to the next logical heading or action. After closing a dialog return focus to its opener when it still exists. Do not steal focus on background updates. Respect reduced motion when the roll animates.

### Acceptance script

On Android with TalkBack, start typing, receive an update, open a preview, back off, edit, submit, hear a fight result and switch runs. Repeat with a hardware keyboard, enlarged text and reduced motion. Verify all controls have names, errors are understandable without color, no focused content sits behind the dock, and each transition produces one useful announcement. Record spoken output separately from DOM assertions. A browser-only test cannot verify TalkBack speech.

Source — docs/play/pantheon-table.html 671–718, 883–895, 2156–2198, 2308–2350 and 2438–2454. Preserve the existing action label, draft restoration and character warning.

## N1 | Let the scene deliver the ending

> High · Recorded and confirmed in code. Both mystery testers saw completion two turns before the story finished. One saw a payment only on the sheet. MF11.S5a already authorizes a change.

### Why it happens

After prose is prepared, stories.settle checks for remaining beats, chooses the ending, emits story_ended, applies effects and reaches _pay. The phone’s end_card reads story_paid. The _ended_lines instruction to dramatize the result arrives on the following turn and explicitly leaves payment to the card. The system therefore tells the player before it tells the author of the scene.

### Implement the approved sequence

1. **Final step.** Resolve eligibility once using the final step’s state. Persist the chosen ending and the information required to finish it. Do not select again after travel, leveling or a reload. Preserve any immediate mechanical effects required by existing decisions. Audit all readers of story_ended before changing timing, including Journal, summaries and place changes.
2. **Following scene.** Give the narrator only the approved consequence and an accurate description of the pending reward. If reward values depend on level, choose and document the calculation point. Use the same pure quote for narration and settlement, or keep figures in the Ledger. Ask for a visible reaction, a change in circumstances and the player’s next opening. Do not dictate a player response.
3. **Settlement.** On eligible accepted prose, consume the outstanding obligation, pay once, then build the card below that scene. Use the same resolution identifier for effects, XP, item and title. Ensure the next story cannot eclipse the ending in the same display. The Journal and export must agree with what has been told.
4. **Deferral.** A retry, interrupted turn, unrelated Trial card or fallback must not lose the obligation. Keep it until an eligible scene can present it. If prose cannot be produced, use an approved, engine-rendered consequence before payment or leave it pending. Do not let a wording check permanently hold earned progress.

### Completion test

Open an old unpaid ending, a paid ending, a running story and a new final step. Include a simultaneous level-up. Verify one payoff, one application of each effect, zero early spoilers and no duplicate narration after reload.

Source — engine/stories.py 138–158, 184–210 and 392–406, engine/state.py 2756–2771, ui/cli/story_cards.py 39–72, tests/test_stories_d236.py. D-236.

## N2 | Recognize engagement in the player’s own words

> High · Recorded and locally isolated. “Ask the ferryman about his boat” matched “Ask the ferryman”. “I ask the ferryman” did not. The player’s intent was identical.

### Where the signals diverge

wayback.begin uses offers.says, which compares a normalized prefix. wayback.settle counts menus pointing to a thread, with rest after three. A recorded beat already wakes the story. A found truth updates the story’s last movement but does not call _wake in its state handler. A relevant action can therefore look like a passed offer. Rest removes the suggestion route while the thread remains due.

### Change the counter, preserve the check rules

Use authoritative progress as the primary signal. Keep the existing match for an explicit choice. Also recognize a truth found for this story, a recorded step, and presence in the active story location as approved in MF11.S5a. Compare stable story and place IDs. Do not infer progress from a mentioned name. A player can discuss a place while walking away from it.

Determine engagement before the new menu increments its count. Both play paths call wayback.settle before stories.settle, so a reset only in late story settlement can miss a refusal earlier in the turn. Check when offers are validated. Apply progress early enough that a valid way back is permitted. Prevent incrementing a newly reset count on the same turn. Keep a location-based reset separate from actual plot advancement or payment.

Preserve D-225 rest behavior for unrelated hooks and clocks. Do not broaden offers.says globally to solve this. It also informs check identity and the cost of extending a plan. A paraphrase that advances a thread does not automatically inherit every quoted no-roll promise.

### Paired tests

Run from the same save with an exact option, a first-person paraphrase, a relevant action with no label overlap and three unrelated actions elsewhere. Verify identical story progress for equivalent outcomes and normal rest for genuine disengagement. Test entering the correct place after rest, staying there while occupied, explicitly declining, leaving and returning, and a menu-free fight. Compare counters after replay and after loading an old snapshot.

Source — engine/offers.py 23–49 and 74–107, engine/wayback.py 110–129, engine/state.py 2762–2766, 2827–2836, 3125–3153, tests/test_m4_wayback.py.

## N3 | Vary the rhythm without hiding decisions

> Medium · Editorial finding. Good physical detail and independent characters make the existing scenes work. The repeated position of the choice paragraph can make otherwise different scenes feel alike.

### A close reading

In the chores sample, an ostler’s back explains why he needs help. A mare’s stance gives the player a reason to look closer. The player lights a stove and people outside examine the hoof independently. That is excellent agency. Both men then follow with the evidence and another request. If every ignored opportunity follows the character indoors, leaving becomes cosmetic.

In eval-2026-12-25-g, 13 of 15 turn blocks had “(no roll)” in the penultimate prose paragraph. In eval-2026-12-26-b, 16 of 30 did. I split at turn headings, removed player and Ledger lines and counted blank-line paragraphs. These are selected tests with different prompts and purposes. They measure placement, not quality or improvement over time.

### A small prompt experiment

Keep the existing word budget, no-menu convention, preview contract and required odds. Preserve the existing plain voice. Change only the final instruction in an experiment. “Finish the consequence the player set in motion. If the cost and choices are clear, let a task finish, let somebody answer, or leave room for the player to speak. Add a new interruption only when something in the scene caused it.”

Compare alternative closing beats for a generic scene after the same choice paragraph. These are illustrations, not new canon.

- **Quiet completion.** “The clerk sanded the entry and turned the book around so she could check the spelling.”
- **An answer with a cost.** “He put his hand over the second signature. ‘I’ll give you my name. You’ll have to ask her for hers.’”
- **A consequence elsewhere.** “By the time she got back, the last cart had gone. The porter had left her parcel with the cook.”

### Editorial test

Read three adjacent turns aloud. Ask what changed because of the player, what a speaker wanted and whether the last line changed the next decision. Cut a redundant hook. Then read the novel export. A sentence removed with its odds must not take the only explanation of a consequence with it.

Source — prompts/narrator.md 35–46, narrator/habits.py 14–34, ui/novel.py 43–52, tests/narrator/test_habits_mvs2.py. D-235.

## N4 | Test consequence, difficulty and alternate outcomes

> Medium · Evidence gap. The recorded mystery was comprehensible and well received. Two simulated testers shared a starting save, used modified timing, reached the same outcome and had no failed checks or story fights.

### Build a controlled comparison

Preserve the original test as a historical case. Run a baseline with unchanged production timing. Use the same initial save to isolate decisions, then independent seeds and a fresh character to check that the result generalizes. Record rule version, prompt revision, seed, play mode, state at entry and any overrides. Keep hidden evidence separate from the owner-facing report.

- **Miss with a cost.** Use a known legal miss through the deterministic test fixture. The loss should be visible and remembered. A later route may exist but must respect the original cost.
- **Refusal.** Decline a request and pursue another goal. Confirm the person responds appropriately, the refusal persists and the abandoned opportunity does not simply reappear under another name.
- **Combat route.** Run the approved MF11.S5c test after S5a and S5b. Record the offered odds, governing stat, plan credit, blocker, resources and actual consequence. Compare one ordinary approach and one creative use of a skill.
- **Relationship route.** Help someone at a personal cost, leave, then encounter them again. Compare with a matched run where no help was given. Verify the NPC knows the deed only if justified. Check for both a mechanical effect and believable conduct.
- **Interruption.** Save between decision and delivery. Resume after a simulated week. Ask for the player’s recollection before opening the Journal. Compare what is told with what was recorded.

### Grade without dictating the plot

For each route score comprehension, agency, persistence, character motivation and emotional payoff from 0 to 2. Zero means absent or contradictory, one means inferable, two means the reader can cite an observable consequence. Record the evidence for each score. Keep lucky rolls separate from difficulty. A duplicate reward, impossible knowledge or erased choice blocks acceptance regardless of the total.

Use fresh readers without briefing them on the desired conclusion. Report attempted and completed routes, unresolved questions and alternative interpretations. Two routes may converge if their costs and relationships remain meaningfully different.

Source — docs/playtests/2026-12-27-blind-slow-mystery.md, docs/roadmap.md MF11.S5a–c, tests/test_mystery_d236.py, tests/test_story_keeps_its_word_d242.py.

## A1 | Prove old saves, forks and undo still agree

> High priority before changing persistence. This is a compatibility requirement for E3, U1 and N1. I have not established corruption of existing saves.

### The risk

Schema 4 upgrades existing databases in steps. Event replay can bypass incomplete old snapshots. A structurally complete snapshot can still contain an outdated counter if an event’s meaning changes. The fork code has an explicit list of tables and columns. New receipts or summary timestamps need a deliberate fork policy. They will not automatically inherit the behavior of turn rows.

### Proposed implementation checklist

1. Before a schema change, preserve the existing backup and upgrade path. If schema 4 is still current, add a transactional 4-to-5 migration. Register it in UPGRADES and update initial creation. Use optional fields or a companion table for evidence unavailable in old saves. Never invent a historical receipt or timestamp.
2. Keep gameplay state in the event log. Keep transport receipts separate. Use a full timeline identifier, action ID and unique key. Include the receipt in save export and import where relevant. Leave parent delivery rights on the parent. A copied story history must not authorize a stale comment in the child.
3. Version any changed replay semantics. If an old snapshot contains invalid derived counters, invalidate or rebuild that snapshot only under the documented migration. For old story endings, distinguish paid, unpaid and waiting for narration. A replay must not manufacture a second payment.
4. On undo preserve evidence of the original request with its superseded status. A duplicate delivery of the old move must never resurrect it. Rebuild affected summaries and derived display data from the surviving history. Preserve the existing player-settings exception on forks.

### Test and rollback

Generate disposable games at turns 0, 9, 10 and 11. Reopen from snapshot, compare with full replay in a separate copy, fork immediately before and after a payment, and perform a permitted take-back. Compare the next draw from each stream. Inject failure midway through migration. Confirm the backup opens with the old reader and rerunning the upgrade creates no duplicates.

Roll back with the matching reader and an untouched backup. Preserve both copies if play continued after migration. Never downgrade in place by editing the version number.

Source — storage/db.py 27–37, 172–182, 224–268, 339–365 and 401–420, storage/undo.py, tests/storage/test_upgrade_and_fork.py and test_old_snapshots.py.

## A2 | Check hidden information at the time it was used

> High for evaluation integrity · Reproduced a false negative with invented text. This establishes a limitation of the retrospective grader. It does not show that hidden story material reached a player.

### Reproduction

The evaluator checks each turn and hook against what was released before that turn. For summaries, it uses the end of the entire run because the save does not retain when each summary was written. In a four-turn synthetic example, an invented marker inside a summary covering turn 1 was flagged. Adding a release at turn 3 changed the result to zero findings without changing the summary.

An early summary written before the release and a legitimate late backfill can look identical in today’s data. The runtime scribe already checks hidden lines. Keep that safeguard. Using the summary’s final covered turn as the sole replacement would incorrectly reject some valid backfills.

### Correct the evidence

At summary creation, record the visibility boundary actually available to the writer. Prefer the last visible event sequence in that timeline, captured when the summary inputs are assembled. Distinguish a normal scribe call, template and later backfill. Save the boundary atomically with the summary. For a release at the end of a turn, prose written before release stays ineligible.

Reconstruct visibility from events through that boundary, respecting undo. Carry or remap boundary metadata on forks. A backfilled summary copied into a branch that lacks the later release could carry information into the past. Check the child’s own visible events. Omit and regenerate any summary whose supporting visibility is absent. For legacy records classify timing as unknown when the result depends on it. Never silently certify them.

### Test without spoilers

Use only invented markers and a synthetic gate. Check pre-release, same-turn, following-turn, delayed backfill, sibling branch, fork before release and undo. Check retrieval inputs, prompt layers, player prose, hook, Journal, recap, export and diagnostic output. In reports use only category, count, surface and turn. Keep sealed content excluded. Verbatim comparison alone cannot catch paraphrases, so prevent unauthorized input from entering the wrong surface.

Source — evals/grade.py 136–159, memory/scenes.py 149–166 and 190–201, memory/lore.py 277–325, storage/db.py 172–178 and 566–589, tests/test_eval.py. NAR-02, D-094.

## A3 | Measure long-term memory and real usage

> Medium · Measured behavior. The context budget is a soft target on selected input layers. Session estimates and API usage are different measurements.

### What the numbers mean

The default budget is 20,000 estimated tokens, excluding the fixed prefix and tool definitions. The chronicle has a separate 3,000-token cap. The fitter removes older recent turns down to two, then retrieved sections, then eligible summaries. It can exceed the target to preserve essential context. This is deliberate.

I used ten synthetic turns of 300 input and 600 reply characters, six 250-character lore sections and 1,500 fixed characters. The default fit estimated 3,012 tokens. With an artificial 400-token cap it removed eight turns and six sections, kept two turns and reported 825 tokens with over set. This stress test is not a typical production cost.

Session commit stores a fitted estimate in tokens_in and zeros for cache and output. The API loop accumulates reply usage across calls. The adapter reads input, cache reads and output. Comparing those columns directly or treating unknown usage as free would distort cost per scene.

### How to measure

Record measurement source, run mode, revision, turn, model configuration label, retry count, visible input estimate, removed layers, over-budget flag, elapsed time and fallback. For APIs record separately reported input, cache creation, cache reads and output when available. Preserve unknown fields as unknown. Exclude prompt text, private save content and secrets. Calculate prices only from a dated rate sheet with compatible units.

### Campaign test

At turns 10, 50, 100 and 250, check a promise, price, witness, changed relationship and expired obligation. Compare an uninterrupted run, a cold restart, a fork and summaries backfilled late. Record correct recalls, contradictions, omissions, median and 95th-percentile usage and time per accepted scene. Confirm one correction does not add multiple counted turns.

If the wrong fact is stored, repair the summary. If stored but absent, inspect retrieval and trim order. If present but ignored, adjust prompt placement. Increase the budget only after measuring improvement on the same cases.

Source — memory/budget.py 13–24 and 107–135, ui/cli/session.py 1027–1044 and 1491–1492, narrator/loop.py 545–547, llm/anthropic_adapter.py, tests/test_memory_s3.py.

## A4 | Protect the playable page in release checks

> High · Confirmed configuration gap. Both CI triggers ignore docs/**. The live Table source is docs/play/pantheon-table.html. A page-only change can bypass the standard workflow.

### Close the gap without making every document expensive

Replace the broad paths-ignore on both ready pull requests and main pushes with an ordered paths list. Include all files, exclude documentation and README, then re-include the playable page. Preserve the existing draft, concurrency, manual and branch conditions. Do not combine paths and paths-ignore for the same event. Keep the separate combat rules filter intact.

**Proposed sequence in YAML list notation** — `['**', '!docs/**', '!README.md', 'docs/play/pantheon-table.html']`. If runtime assets move into adjacent files, include those paths too. Audit what the publishing step actually consumes. Avoid accidentally enabling heavy simulation jobs on documentation edits.

Start with the current green gate for page changes. Then measure whether a narrower UI job would save meaningful time. If using a separate job, make the existing check depend on it when applicable. A missing or failed required result cannot be treated as success. Confirm repository branch rules before changing any required check name.

### Prove the trigger and the result

- **Report only** — This guide alone should continue to skip heavy checks.
- **Table only** — The relevant ready PR and main checks must run. A deliberately broken control in a temporary test fixture should make the UI check fail.
- **Table plus engine** — Require screen contracts, the main test gate and the existing combat job where its own paths apply.
- **Draft to ready** — Verify the draft does not spend test minutes and the ready event does run. Test the final merged path separately.
- **Windows** — Exercise the manual job before shipping a storage migration or file replacement change. Verify restart, rename and a file held open by another reader.

### Release record

Record commit, rules, schema, tool versions, workflow results and the exact page revision actually published. Confirm the receiving session understands the message format before republishing. Retain a known-compatible page and receiver pair for rollback. A green engine build cannot prove which page a player has open.

Source — .github/workflows/ci.yml 7–16, .github/workflows/kit-fights.yml, docs/play/pantheon-table.html, .claude/skills/play/SKILL.md 126–146, tests/test_tap_d252.py.

## S1 | Voice A — the working world

> Read A, B and C as alternative drafts of the same turn. All three are original, noncanonical samples. The player has asked why Nell was left off the ferry payroll.

### The pay book

The ferryman kept the wages in little linen bags. As each hand came up to the window he checked the name on the bag against the pay book, drew a line through the entry and handed the money across.

When Nell came up, he shut the book.

At Wren’s question he opened it again and turned it round so she could see. Beside the night crossing he’d written the name of Nell’s father.

“He took ill before we loaded,” the ferryman said. “Nell took his end of the sweep and brought us across. I put him down because he’s licensed, and if the guild finds out I ran a boat with an unlicensed hand they’ll have me up before the wardens.”

Wren had spent the crossing bailing water out of the bow. She knew how hard Nell had worked to keep the boat straight, and it angered her to see somebody else getting paid for it.

“Dad’s in bed,” Nell said. “I’ve been up all night and I’ve got to get his medicine. Will you at least let me take the money home?”

The ferryman looked past her at the guild clerk, who was packing up to leave.

Wren could put her name down as a witness (no roll) and risk the ferryman’s job, ask Nell what she wanted on the record (no roll), or catch the clerk before he left (no roll) and miss the next boat.

The ferryman took the bag marked with her father’s name out of the drawer and laid it on the open book.

### What this version does

The physical routine establishes the rules before anyone explains them. The book closing is the first sign that something is wrong. This approach works well for unfamiliar jobs, equipment, guild procedures and the first use of a skill. Its risk is spending the opening on procedure when the player already understands it.

Source — Voice calibration for D-083 and D-235. The three no-roll labels are assumed fixture results for initiating actions. No outcome of persuasion is guaranteed.

## S2 | Voice B — close to the character

> Same player question, witness, guild rule, family need, time pressure, three actions and closing image. The emphasis shifts to what the player character experienced.

### The pay book

Wren had been looking forward to seeing Nell get paid. Last night, when the water came in over the bow, she’d had to keep her head down to bail. Each time she looked up, Nell was still at the other end of the sweep, working to keep the boat straight. Wren knew how hard that was to do in the dark.

Now the ferryman was closing the pay book on her.

When Wren asked why, he turned back a page and showed her the entry. He’d put Nell’s father down for the crossing.

“He was too ill to come,” he said. “I needed somebody on the other end of the sweep and she knew the work. If I put her name in there, the guild will know I took an unlicensed hand out last night. I could lose my job over it.”

Wren was still sore across the shoulders from bailing. She’d have been frightened to make that crossing with anybody less capable than Nell, and she hated hearing him explain why he couldn’t write her name.

“Can I take Dad’s pay home, then?” Nell asked. “He’s still in bed. I told him I’d bring his medicine back with me.”

The guild clerk had begun putting his papers away.

Wren could sign as a witness (no roll) and put the ferryman’s job at risk, ask Nell what she wanted recorded (no roll), or go to the clerk now (no roll) and miss the next crossing.

The ferryman laid the bag with her father’s name on it across the open book.

### What this version does

The reader learns why the moment matters to Wren before hearing the rule. It gives a quiet scene more weight. The cost is delay. The player asked a direct question, and this version takes a paragraph to get back to it. I’d use this opening after a long shared ordeal, where the reader already cares who will get the credit.

Source — Calibration draft B. The emotion is Wren’s. The response still belongs to the player.

## S3 | Voice C — let the people disagree

> Same situation and choices. This version opens with the person most affected and lets the ferryman explain himself in response.

### The pay book

“Will you give me Dad’s money, then?” Nell asked. “He’s still too ill to get out of bed. I said I’d bring his medicine home when we’d been paid.”

The ferryman had already shut the pay book. When Wren asked him why Nell’s name was missing, he opened it at last night’s crossing and put his finger on her father’s name.

“I had a boat ready to go and nobody to take the other end of the sweep,” he said. “I knew she could do it, so I asked her to stand in. I put him down because she hasn’t got her licence yet. If the guild sees who I took out, I could lose my job.”

Nell bent over the book. “You asked me to take his place. I did the work you asked me to do. Can you tell me when you mean to put my name in there?”

Wren had spent most of the crossing on her knees in the bow, bailing as fast as she could. It upset her to hear Nell having to ask for the money after she’d worked so hard to get them across.

Behind the pay window the guild clerk was gathering his papers to leave.

Wren could sign as a witness (no roll) and risk the ferryman’s job, ask Nell what she wanted recorded (no roll), or speak to the clerk now (no roll) and miss the next boat.

The ferryman laid the bag marked with her father’s name on the open book.

### What this version does

Nell’s answer changes the argument. The reader sees why having her wages and having her work acknowledged might be different goals. The risk is allowing two other people to argue so long that Wren disappears from her own scene. Hand the decision back while both still have something to gain.

Source — Calibration draft C. Compare the exchange with A’s physical opening and B’s private reaction.

## S4 | Recommended voice — plain, close and responsive

> Use A to orient the reader, B for a brief personal reaction and C when someone has a reason to speak. Choose the entry point that best answers what the player just did. Keep one narrator across the game.

### The pay book, revised

The ferryman had paid every hand ahead of Nell. When she reached the window he shut the pay book, and at Wren’s question he opened it again at last night’s crossing.

Nell’s father was down for the wages.

“He was ill,” the ferryman said. “I asked Nell to take his end of the sweep because I knew she could do it. But he’s got a licence and she hasn’t, and if the guild finds out I took her across I could lose my job.”

Wren’s shoulders still ached from bailing out the bow. She’d been grateful every time she looked up and saw Nell keeping the boat straight, and it hurt to see her standing there with her hand out.

“Can you give me the money to take home?” Nell asked. “Dad’s still in bed and he needs his medicine. I can wait for you to put the book right, but I can’t go home without the money.”

The ferryman pulled open the drawer. Behind him the guild clerk was putting his papers away.

Wren could sign as a witness (no roll) and risk the ferryman’s job, ask Nell what she wanted written down (no roll), or speak to the clerk before he left (no roll) and miss the next boat.

The ferryman found the bag with her father’s name on it and laid it on the open book.

### Why I prefer this draft

The first paragraph answers the player’s question quickly. Wren’s sore shoulders connect the scene to the work she shared with Nell. Nell wants something specific now and can afford to wait for something else. The bag is within reach, but nobody has accepted a compromise for the player. This version needs no additional backstory.

**Suggested narrator instruction.** “Start with the part of the scene the player just affected. Let the person with most at stake answer in their own words. Give the character one plain reaction grounded in what they experienced. Leave the decision where the player can still change it.”

Source — Suggested refinement for prompts/narrator.md, subject to comparison. Keep the existing D-235 single-voice decision.

## S5 | Carry the same voice into action and rest

> These are short extracts, not full turns. In live play the engine supplies notices, valid options and odds.

### In a fight

**Given** — Wren has blocked a blow without injury. Her opponent can still reach her. He intends to get past her to the stair.

The blow caught the rim of Wren’s shield and turned it far enough for her to see his face over the top. He was looking past her again. The stair ran up the wall behind her, and once he got a foot on it there was room for him to climb out of reach.

She was glad she’d held him. She’d been afraid he’d get upstairs before Nell could get the door barred.

He shifted his grip down the haft and came in close, trying to push her off the bottom step with his shoulder.

**Keep** — Show what the last action accomplished, the opponent’s next intention and a usable feature of the space. No invented injury, flourish, free counterattack or forced retreat.

### Immediately after a level

**Given** — The character has earned a choice. A displayed option would let her protect another person. She has not selected it.

The Ledger opened while Wren was still at the foot of the stair. She read the offer twice. If she took it, she could put the protection on Nell the next time they were separated.

She’d spent most of the fight wondering what was happening on the other side of the door. It was a relief to know there was something she could do about that.

**Keep** — Explain a new possibility through a recent problem. Conditional language preserves the difference between an offer and an acquired skill. Use only a capability supported by the actual card.

### After the danger has passed

Nell came downstairs carrying the wooden bar in both hands. “I couldn’t get it back out of the brackets,” she said. “I had to lift the door a little with my foot. Will you hold it while I try that again?”

Wren was glad to hear her talking about the door. From the foot of the stair she’d heard the bar scraping for so long she’d begun to think Nell was trapped.

**Keep** — Give recovery room. A practical request can sustain the scene without another enemy appearing.

## S6 | Keep character voices distinct

> A speaker’s first concern should usually identify them more reliably than an accent or a catchphrase. The following lines are voice exercises, not events in the world.

### Same situation, different priorities

**A clerk concerned with proof.** “I can enter what you saw. I’ll need your name beside it, and I’ll have to leave room for his account as well. Will you be here when he comes in?”

**A coworker concerned with getting paid.** “I’ll go with you if you want me there. Just let me collect my wages first. They shut the window when the last boat goes, and I’ve still got the walk home.”

**A friend who knows what it costs.** “You’ve been up all night and you’ve got the crossing to make. If you want to stay, I can take the parcel over for you. Tell me who’s meeting the boat.”

### Same petition, three gods

The petitioner asks whether a duty has been fulfilled. These examples follow prompts/gods.md and make no ruling about a live Oath.

**Veshra** — “You promised to see the wages delivered. I understand why you gave them to the ferryman, and I accept that he agreed to carry them. Did the woman receive them?”

**Kaul** — “Go and check. You left a man to finish the work, and you’ve come back without finding out whether he did it.”

**Maru-Ghen** — “Her father was ill when you left. Sit with her a little when you go back. She’ll tell you about the money when she’s ready.”

### Decide which voice survives sustained play

Compare three linked turns with the same established facts, player lines, offers and results. Hide the draft labels and change reading order. Ask “Which line sounded written for effect?”, “Who wanted what?”, “Did the narrator decide for you?” and “Which would you read for another half hour?” Keep track of invented facts separately from taste. Any variant that changes consequences fails the comparison.

Use the recommended blend as the starting draft. Adjust one tendency at a time. If the speech starts explaining rules the characters already know, move that information to the Ledger. If calm scenes drag, remove repeated explanation before shortening the conversation.

Source — prompts/gods.md, prompts/narrator.md 33–46 and 88–92, docs/DECISIONS.md D-235. Fictional calibration only.
## V1 | Deliver the changes in small, testable steps

> One shared failure scenario should drive the work. A player spends a resource, loses connectivity, returns to the game and sees the consequence once.

### Recommended order

1. **Protect the baseline.** Add failing tests for the E3 interruption, E1 wrong-resource claim, U2 stale timer and A2 synthetic visibility check. Capture current behavior before changing it. Correct E4 independently. Establish A4 coverage before a page-only release.
2. **Ship narrow corrections.** Fix E2 tense and introduce the first validated E1 categories. Change U1 wording and U2 timer ownership. These can be verified without a paid narrator or save migration. Do not advertise safe retries yet.
3. **Plan one compatible storage change.** Define E3 receipts and A2 summary visibility together, then review A1 creation, upgrades, backups, fork and undo. Separate the migration from the behavior that consumes it. A legacy import must work before activating the new protocol.
4. **Enable end-to-end recovery.** Deploy the compatible receiver before new Table messages. Test all E5 transitions offline. Rehearse the U3 return and U4 reading sequence on a real phone. If the new receiver is unavailable, keep legacy submission and show uncertainty honestly.
5. **Complete MF11.S5a–c.** Add N1 and N2 cases to the approved work. Coordinate the shared session file with MF18. Test the final step, level-up and return card in the same game. Run N4 after the approved spell changes. Keep editorial experiments separate from reward changes.
6. **Measure before tuning.** Compare N3 prose experiments, E6 progression and A3 recall with pinned inputs and one variable changed at a time. Archive outcomes, including failed or inconclusive runs.

### The final acceptance scenario

Create a disposable character with a known balance. Make a costly choice and receive the exact preview. Confirm it once. Interrupt after the SQLite commit and before the phone acknowledgment. Reopen, deliver the old comment again and switch away and back. Confirm one action, one cost, one result, the same next random draw, a readable scene and a clear next step. Return after a simulated week and verify who remembers. Fork before the choice and prove that the consequence is absent there.

The same fixture can protect engineering, UX and storytelling across later releases. Keep results attached to a specific revision and separate measured behavior from reader opinion.

## V2 | Reproduce the validator and grader results

> These are offline diagnostics for the pinned revision. They use invented data, make no model calls and require no existing game. Their expected results describe the bug before repair.

Save this block outside the repository as /tmp/pantheon_probe.py and run `uv run python /tmp/pantheon_probe.py` from the project root with the project dependencies available. The Python module imports and both probes were executed in the review environment.

```python
from unittest.mock import patch

from pantheon.evals.grade import Played, _leaks
from pantheon.narrator.validators import prose_problems
from pantheon.storage.db import Summary, TurnRecord

# Probe 1. Pretend the sheet has supplied the integer 12.
for text in (
    "You gain 12 XP.",
    "You lose 12 HP.",
    "You gain 13 XP.",
    "You roll a 12.",
    "You rolled a 12.",
):
    print(text, prose_problems(text, {12}))

# Probe 2. Hold the summary fixed. Vary only the release log.
marker = "Example blue spoon"
turns = tuple(TurnRecord(i, "Look", "Ordinary.") for i in range(1, 5))
summaries = (Summary("scene", 1, 1, marker),)
release = {"type": "secret_released", "turn": 3, "payload": {"id": "toy"}}


def invented_lines(world, given):
    return () if "toy" in given else (marker,)


with patch("pantheon.evals.grade.hidden_lines", invented_lines):
    for events in ((), (release,)):
        print(_leaks(Played(turns, events, summaries), None))
```

### Expected evidence

Probe 1 prints empty problem lists for both claims using 12 and for “You roll a 12.” The unlisted 13 and past-tense roll are flagged. After E1, run the equivalent cases with explicit resource facts. A bare integer set cannot establish entitlement to an award.

Probe 2 reports the turn 1 summary first, then an empty list. The patch substitutes harmless test data for the hidden-line lookup. The comparison still uses the real grading logic. After A2, explicitly record an early write boundary and confirm the later release cannot clear the finding. Add a genuinely late backfill as the positive control.

## V3 | Verification record and limits

> The original 14 findings and four additional reviews have different levels of evidence. The source of each result matters when deciding what to ship.

### GitHub at the reviewed commit

[CI run 52058516378](https://github.com/DdraigFawr13/Pantheon/actions/runs/52058516378) reported 2,073 and 6,645 passes across the two standard jobs, one skipped test and 96% combined coverage. Lint and the combined gate passed. The manual Windows job was skipped. [Kit run 52058516319](https://github.com/DdraigFawr13/Pantheon/actions/runs/52058516319) passed all 93 combat tests. Those results apply to the pinned game revision.

### Independent checks

The original targeted run passed 368 tests. For this expansion, I also ran the standard Python suite locally on Linux with Python 3.12.16 and four workers. It reported 8,717 passes, one skip and one failure, with 95.97% coverage. The failure came from my relative source path. A subprocess launched inside scripts could not import pantheon. I reproduced the missing import and reran the entire affected test file with an absolute source path. All four tests passed without game changes. The other standard tests were not rerun after that correction.

The pinned Ruff 0.17.3 lint and format checks and mypy 2.4.1 passed. Newer unpinned tools had reported two findings in ui/cli/app.py. This difference is a reason to use the locked versions for acceptance. The master sync check passed with size warnings and could not check upstream release tags. The local dependency set differed from CI. No new combat simulation run was needed for this document.

### Boundaries

The review covered critical paths and test evidence across a project with 278 Python source files. It was not a line-by-line certification. The phone fixture was generated, but the browser could not reach its local server. The isolated timer test, source review and earlier simulated play do not establish visual quality, real service delivery or TalkBack behavior.

The voice scenes are authored examples. No paid campaign, real player study, production save, deployment or hidden plot material was used. All changes in this branch are documentation. Source references under engine, storage, narrator, llm, memory, evals and ui are relative to src/pantheon. Other repository paths begin at the root.

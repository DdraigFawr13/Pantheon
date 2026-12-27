# Living world I — people and information

[Rankings and shared rules](README.md) · Draft proposals. Examples are invented fixtures. All paths below are relative to src/pantheon unless stated otherwise.

## 01 World news and rumors

**Player value 9.5 · Effort 3.** Arrive at an inn and hear that traffic has returned to a road you helped clear. Someone who has never visited that road can hear the report without receiving a map of it.

**Build 1.** Add a read-only “Heard nearby” filter to the existing Journal → Rumours card. Project a maximum of three public reports from already disclosed job outcomes, known place changes and existing rival reports. Reuse engine/rival.py rumour and engine/jobs.py settlement records. D-124 already schedules rival news. Preserve its cadence and avoid showing the same fact twice. Only reports already safe for this player qualify in the first release.

**Data contract.** The current reducers for rumour_recorded and rival_rumoured append text to GameState.rumours. Preserve that history. A first projection can pair visible rumor events with the region recorded by job_taken using the corresponding job ID in beat_recorded only when attribution is unambiguous. Label that region “Board region”, never the physical location of a witness. If several causes share a turn, leave attribution unknown. For new records, put an optional stable reference and public metadata directly on the existing event. The base list stays in append order. Send a parallel sparse detail map keyed by row index for that screen version. Persist by event identity, never row index or text. An old row missing a source stays in All with no claimed source. No duplicate card or second generation pass.

**Build 2.** For secondhand news add a proposed report_heard event carrying source event ID, region, public subject, speaker, heard day, confidence and optional replacement ID. Use a small allowlist of public phrases. Rank local consequences first, then newest, then stable ID. Offer at most one conversational lead per arrival at a safe stop. An authoritative discovery can mark a report confirmed or superseded. Keep that correction visible beside the original. A rumor cannot unlock travel, assign guilt or alter prices. Defer deliberately false reports until there is a correction path.

**Check N01.** Resolve a public job, visit twice and reload. One matching row appears in the local filter, and the All view has exactly one copy of that report. Fork before resolution and it disappears. Supply an unrevealed source and check the page payload, narrator brief and export for zero identifying text. On an empty day omit the section. In play, ask what changed and how the player knows.

## 03 NPC correspondence

**Player value 9 · Effort 3.** A former employer writes to say where the last delivery ended up. The player may put the letter away without acquiring a debt.

**Build 1.** Add a dated letter under People → sender, with an unread count in Journal. Allow one thank-you per completed public favor from an already met, reachable person. Use engine/trust.py known/out_of_reach and the same identity checks as engine/companion.py. Suppress a sender currently beside the player. Queue until a safe town stop, check eligibility again, and deliver at most one per stop. No mandatory pop-up.

**Build 2.** Store letter_delivered(id, sender_id, source_id, day, public_text) and letter_read(id). Derive identity from sender, cause and purpose. Start with reviewed text templates. If narration is later used, freeze the approved text on delivery. A reply inviting play opens a normal conversation with the draft visible before sending. Only an explicitly accepted request may create a normal hook. Archive keeps the letter. Reading, rereading and dismissing cost no turn or trust.

**Check L03.** Save before delivery and lose contact with the sender. There should be no new message. A delivered letter remains readable after loss. Opening it twice creates one read transition. If its request expired, show the old text with an unavailable action. Verify two NPCs with the same display name do not share mail. Resolve audit F1 before adding invitations that depend on visits.

## 06 Companion conversations

**Player value 9.5 · Effort 4.** After retreating, a companion might ask, “When you called for us to run, did you know I was still on the other side?” Give space for an answer, including silence.

**Build 1.** In engine/companion.py select one witnessed event involving the active companion. Start with a retreat and an act of help. The companion must have been present, conscious enough to know and currently available. Exclude off-screen facts, private thoughts and invented player intent. Queue one topic with companion ID, event ID, public evidence, earliest safe turn and expiry. Prefer direct personal consequences. Authored companion beats, urgent choices and fights take precedence.

**Build 2.** Offer “Talk about the retreat” under People. Pass only the selected facts and established perspective to narrator/assemble.py. The narrator writes one natural opener and waits. Consume a topic only when the scene commits. A free-text reply uses the ordinary turn path. Dismissal costs nothing. First version gives no relationship bonus for opening a conversation. Later, use existing witnessed-deed checks for actual actions. Do not advance authored story steps through this channel.

**Check C06.** Repeat a rest, reopen an interrupted scene and swap companions. The opener is delivered once to the right person. A companion absent during the event cannot claim to have seen it. The same test with a scheduled authored beat gives that beat priority. Ask whether the player could tell what the companion wanted.

## 08 Reputation-based recognition

**Player value 9 · Effort 4.** A ferryman knows the player by a deed. A traveler from another region has no reason yet to recognize them.

**Build 1.** At an ordinary introduction, select one publicly witnessed deed from the same settlement or a verified public report from 01. Use engine/trust.py for personal knowledge and ui/cli/standing_text.py for public faction wording. Keep individual trust, faction Standing and public recognition separate under D-167. A hidden title, a private promise or fame alone cannot supply the anecdote.

**Build 2.** Record recognition_used(observer_id, source_id, place_id, turn) after a committed acknowledgment. Require a known audience, exclude repeat observer/source pairs and allow one acknowledgment per arrival. The narrator can vary warmth according to existing attitudes. Begin with dialogue only. Discounts, new tasks and combat advantages need separate balance work.

**Check R08.** Play one public and one private deed in the same town. Only the public deed appears. The same stranger cannot repeat it. A distant stranger needs a recorded propagation event. Test a hostile observer who recognizes the deed without becoming friendly. Compare purse, trust and Standing before and after.

## 13 NPC personal ambitions

**Player value 9.5 · Effort 6.** A smith who wants an apprentice might find one while the player is away. On return, the workshop conversation changes even if the player declined to help.

**Build 1.** Limit the pilot to two known, nonessential NPCs and one authored aspiration each. Store actor ID, goal template, phase, last evaluated game day, next eligible day, evidence IDs and outcome. Suggested phases are seeking, making progress, fulfilled and abandoned. Each template declares permitted transitions, prerequisites and what the player may learn. No direct edits to relationship values, location or availability.

**Build 2.** Evaluate when game time advances using engine/calendar.py and the scheduler in 10. An already settled player contribution wins a same-day tie. Otherwise take a deterministic fallback after the due day. A gone or protected actor stops. Announce only on a later meeting or through 01 or 03. Keep a personal offer separate from the actor's goal so refusing help leaves the NPC free to act. Do not turn every ambition into a quest.

**Check A13.** Fork before the player helps. One branch acknowledges the aid. The other reaches the independent outcome. Advancing seven days together and one day at a time must agree under equal inputs. No duplicate success or mail after load. Ask what the NPC was pursuing without the player.

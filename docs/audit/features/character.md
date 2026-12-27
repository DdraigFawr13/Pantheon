# Personal identity and equipment

[Rankings and shared rules](README.md) · Draft proposals. Paths are relative to src/pantheon. All actions below belong to the player.

## 02 Personal ambitions

**Player value 9.5 · Effort 3.** A smith pins “Build a workshop in Cinder Ford”. With 162 sp available, the card reads “162 of 270 sp · 108 sp to go”. A purchase elsewhere reduces available savings. Spending on the home reduces the remaining project cost.

**Build 1.** Extend the pre-purchase room preview from audit F5. Use engine/home.py place_price and the room catalogue, plus engine/tasks.py for display patterns. Add one optional active goal with kind, town, room, set turn and status. The target is ownership of that room in the selected town. Sum only the unowned components, subtract available copper, floor the shortfall at zero and format through existing money helpers. Never reserve funds. If another property blocks purchase, explain why and omit a misleading total.

**Build 2.** Character → home → “Make this my goal” puts one collapsible line in Journal. Add replace and clear commands. Show “Affordable” until the room exists. Record completion once when built and keep the dated accomplishment after a sale. D-177 vows retain their own promises and consequences. Ambitions carry no penalty, automatic action, guaranteed loot or XP. Later support known gear and profession targets through separate typed evaluators. A freeform goal can be a private note under 12.

**Check G02.** Test 269 sp, 270 sp and actual purchase. With 270 sp before purchase and 70 sp after buying the place, the remaining shortfall is zero in both states. A sale before building reintroduces the place cost. Test another town's price, a goal replacement, repeated taps and an old save. Ask a returning player what to do next.

## 04 Equipment history

**Player value 8 · Effort 2 for a limited log.** Give a named weapon an acquisition note, improvement trail and memorable victories. A true per-object history for every duplicate is a separate effort of about 6.

**Build 1.** engine/state.py holds item counts by ID and equipped slots by item ID. A stack does not prove which copy fought. Start with an explicitly recorded named piece that can be uniquely identified. Capture its origin event, current item ID and slot. Use engine/improve.py and engine/professions.py finish_improve to carry its history through an explicit improvement. Stop attribution if identity becomes ambiguous. Never retroactively attribute older battles or attach a sold piece's history to a replacement.

**Build 2.** In ui/cli/item_cards.py show “History” with dated public facts. Count a battle once at settlement only when that tracked piece was verifiably equipped throughout. Keep three recent highlights and a count. Derive enemy descriptions from revealed records. No stat bonuses. If per-instance tracking is approved later, introduce stable instance IDs through acquisition, equip, sale, loss and upgrade events before enabling duplicate tracking.

**Check H04.** Equip one named sword, win twice, improve it, sell it and obtain the same item type. Expect two victories on the archived history, zero on the new item. A second indistinguishable copy suspends attribution. A reroll or preview never increments counts. Compare inventory, combat and salvage to the feature-off run.

## 09 Training grounds

**Player value 8 · Effort 3 for an isolated drill.** Try a known technique against a familiar opponent before risking a real expedition.

**Build 1.** Offer one scripted three-exchange drill at a safe town. Refuse while a live fight, pending turn, mandatory pick or preview exists. Build an isolated Simulation with copied public loadout, a reviewed generic foe profile and an independent fixed practice seed. Reuse engine/combat.py and ui/cli/fight_cards.py. Do not copy hidden foe templates, live dice state, pending choices or database writers. Start each attempt with the same disclosed resource policy and starting conditions.

**Build 2.** Mark every view “Practice”. Route practice actions to an ephemeral context scoped to the current run and starting version. Display costs, status changes, damage and resources left. Allow reset and exit at any time. Discard on reload, run switch or live version change. Block export, loot, bestiary unlocks, achievements, companion consequences, progression and model-generated rewards. Add alternative builds only after isolation tests pass.

**Check T09.** Run victory, defeat, consumable use and disconnect. Compare live state, database event count, next real roll and all skill counters against an untouched control. Replay the same drill twice for identical results. A practice command submitted to live play must fail closed.

## 11 Skill experimentation

**Player value 9.5 · Effort 6.** A player tests whether a known setup changes a follow-up move, then discovers how to reproduce it in actual play.

**Build 1.** D-258 already tracks successful uses and offers skill growth. Extend engine/skill_growth.py and engine/fight_tricks.py with an evidence view. Select one existing pair of compatible actions from public skill definitions. Log setup, target, expiry, follow-up and whether the existing effect fired. Show “What worked” only for witnessed outcomes. Explain a failed setup without listing undiscovered skills.

**Build 2.** Use 09 for controlled comparisons. In actual play, a confirmed combination can add a technique note under the skill, keyed by rule ID and rules version. Training notes stay inside the drill. A move that consumes a setup cannot consume it twice. Preserve the existing growth credit path. New mechanical effects require a distinct skill design and the D-253/D-255 skill lab and balance checks.

**Check X11.** Compare the same seed with and without the setup. Test expired setup, wrong target, resisted follow-up, reroll and repeated hit. Confirm one explanation per real trigger and unchanged growth counters compared with the original rules. Have the tester reproduce the effect without reading a design file.

## 12 Personal journal and bookmarks

**Player value 7.5 · Effort 2.** Save an important exchange and add “Ask about the ferry next time” without creating a promise.

**Build 1.** Add Bookmark to a committed scene and a Saved section to Journal. Reference the immutable turn record and timeline, with a short optional plain-text note, suggested limit 240 characters. Read the excerpt from the original player-visible scene. Use the existing storage layer for a separate annotation record. Never use scene numbers alone. No dice, time or game rewards.

**Build 2.** Support edit, remove and jump to scene. A fork inherits only reachable bookmarks through its branch point. Editing a copied note affects only that timeline. Undo hides unreachable entries. If a source is unavailable, show a missing-reference label. Keep private notes out of model prompts, recaps and ordinary shared exports. Include them in private backups only under an explicit, versioned policy.

**Check B12.** Bookmark the same turn twice, then edit, fork, undo and reuse its number. The note never attaches to a different scene. Test markup as literal text and a note containing an instruction to the narrator. Confirm no prompt inclusion, new game event or altered next roll. On a phone, return to the same reading position after viewing a bookmark.

## 15 Equipment sets and loadouts

**Player value 7 · Effort 3.** Save a travel outfit and a fighting outfit. A missing charm should explain why a switch cannot complete before anything is removed.

**Build 1.** Save two named snapshots of supported equipped slots, explicit empty slots and item references. Read engine/state.py equipped and use the same validation as ordinary equip commands. Reference identity from 04 where available. Never reserve a duplicate or retain ownership after loss. Keep consumables, skill choices and companion orders out of the first release.

**Build 2.** Character → Gear → Sets shows a before/after list. Simulate all changes on a copy, including two-slot conflicts, inventory counts, class restrictions and bound items. Revalidate at commit against the submitted version. Commit the ordinary equip events together or none. Refuse in combat and while blocked. Never substitute an item by name. Renaming a set must not rename its gear.

**Check S15.** Save two legal sets, sell one required item, attempt the switch and compare the entire live equipment and inventory with pre-switch state. Repeat after improvement, a Reckoning and a stale double tap. An unchanged set is a no-op. For a valid switch, compare end state to the equivalent manual sequence.

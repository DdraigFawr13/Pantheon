# Exploration, work and the economy

[Rankings and shared rules](README.md) · Draft proposals. Paths are relative to src/pantheon. All example towns, offers and prices other than existing game data are illustrative.

## 05 Regional exploration map

**Player value 9 · Effort 4.** Answer “Where have I been, and where can I find a board?” without revealing the next destination.

**Build 1.** Start with GameState.been in engine/state.py. Project a list of known settlements grouped by region from committed arrivals in engine/travel.py, services the player has seen and an optional last visit day. A place accepted by known_place is not necessarily discovered. Require player-visible evidence for every row. Group aliases under the same place ID. Where records establish only that two places were visited, do not invent a road between them.

**Build 2.** Add a compact connection diagram backed by explicitly observed traversals. A node opens known services, people last seen, outstanding commitments and dated local news. Preserve the list as the accessible phone view. Mark uncertain whereabouts with “Last seen”. A rumor may appear as a text lead, never as verified coordinates. Selecting a destination can draft “I want to head toward…” for the player to edit. Arrival still requires normal play. No instant travel or generated geography.

**Check M05.** Give two saves identical public journeys but different hidden destinations. Their complete map payloads must match. Revisit one town, change a service, undo arrival and fork. Verify dates and edges. Test a disconnected settlement, an alias and a long place name at 412 px. A player should find a known board within two selections from the list.

## 07 Custom crafting commissions

**Player value 8.5 · Effort 4 for fixed orders.** A local buyer requests two daggers. The smith sees the deadline, proceeds and material exposure before accepting.

**Build 1.** Use engine/jobs.py for board eligibility, active commitments and deadlines. Use engine/professions.py plan_craft and engine/weeks.py for materials and time. Approve one common recipe and a fixed quantity before broadening the table. Freeze commission ID, issuer, town, recipe, quantity, accepted quality, deadline and payment in copper at acceptance. Require the matching profession and one open commission at most. Explain whether existing stock qualifies. Recommended pilot accepts ordinary matching stock and labels the request a supply order. A true made-to-order variant requires subsequent craft evidence.

**Build 2.** Offer an explicit Deliver action in the correct town. Preview the exact items leaving and payment. Exclude equipped, protected and bound pieces. Validate the current day, quantity and job status again. Remove goods, settle one payment and close the order in the same transaction. Missed orders close without taking inventory. Use the job's reward path once. No extra sale, new XP stream or automatic purchases. Resolve audit F4 before showing a combined weekly cost.

**Check Q07.** Deliver on the last eligible day, one day late, short by one, with only equipped stock and twice on a duplicate tap. Failure must leave stock and purse untouched. Compare net pay after materials with a standard job over the same simulated turns. A buy-and-deliver loop must not produce unbounded same-day income. Add negotiations only once fixed-price play is stable.

## 16 Faction career progression

**Player value 9 · Effort 7.** A trusted courier earns the right to choose a difficult assignment. Public approval alone cannot appoint them to office.

**Build 1.** Pilot one approved faction with two named roles, one qualification per role and one privilege. Store membership, current role, qualification evidence, outstanding duty and exit status separately from existing Standing. Use engine/tools.py _adjust_standing through its normal typed path and ui/cli/standing_text.py for display. D-167 keeps personal relationships separate. No reputation grind retroactively enlists the player.

**Build 2.** Show Join, duties, known incompatibilities, promotion conditions and consequences of leaving before commitment. Resolve ordinary assignments through engine/jobs.py. Require explicit acceptance of promotion. First privilege is access to an extra assignment type within the existing reward budget. Falling below a threshold suspends future privileges while preserving work already accepted. Defer automatic demotion, forced allegiance and political simulation.

**Check F16.** High Standing without joining grants no role. One verified duty cannot pay twice. Try declining promotion, leaving during a duty and rejoining. Check a disputed allegiance before spending a turn. A change to personal trust alone cannot change membership. Gate implementation on approved faction canon, thresholds and exit terms.

## 17 Player-owned businesses

**Player value 8.5 · Effort 7.** Run a small workshop through a weekly order book. The player chooses whether an order is worth the labor.

**Scope gate.** D-176 and docs/specs/home.md exclude home income, storage and shops. Start outside the home with the commission board from 07. A home-based business, staff or passive revenue requires a separate decision. Do not implement an income rule through the housing subsystem.

**Build 1.** Prototype a repeat customer and one weekly slot. Persist customer ID, accepted commission ID, requested quantity, paid expenses, receipts and close reason. Use engine/weeks.py plan and spend to account for labor. Display projected cost range before committing. Charge actual materials once and recognize revenue only after delivery. Keep stock in the ordinary inventory. A failed or shortened week records real output and permits normal manual delivery.

**Build 2.** Add a ledger showing gross receipts, paid inputs and cash difference, clearly excluding the value of gathered materials. Derive all totals from actual events. Pilot a single recurring contract after reviewing earnings. No auto-renewal, debt, offline ticks, extra inventory or staff simulation.

**Check B17.** Test zero funds, work cut short, partial delivery refusal, missed deadline, repeated settlement, loss of workshop access and a week followed by rollback. Reconcile cash to the last copper. Compare income per active turn against jobs, crafting and rifts under matched assumptions before expanding.

## 19 Dynamic regional economy

**Player value 8 · Effort 8.** A disrupted route temporarily raises the price of common ore in one town. The player can see why and when to check again.

**Build 1.** Depend on 10 and a central quote function. Run in observation mode first. Compute a proposed regional adjustment without spending money. Start with a single common material, a single active cause per town and no player-induced scarcity. Store source event ID, town, material, start and end days, bounded percentage and quote version. Suggested experiment uses a maximum movement of 10% either way. Neutral conditions use the current price exactly.

**Build 2.** Route direct crafting, automatic purchases, weekly previews and commission estimates through one engine function using integer copper. engine/prices.py handles combat resources. Put material pricing with engine/professions.py. For the pilot, round the adjusted positive unit price half up to a minimum of one copper, then multiply. Preview the funding ceiling under 07. Reject a stale quote and show the revised total before payment. Accepted contract pay remains fixed. Do not adjust unique goods, healing, housing or story rewards.

**Check E19.** Cross a day boundary between quote and payment. Compare direct and weekly prices for the same stock. Test expiry, duplicate event, simultaneous shocks, a free item, a one-copper item and two unaffected regions. Compare matched simulations of route trading against work income, and reject any repeatable instant profit cycle. Roll back by stopping new shocks and honoring accepted terms. Defer a full supply model until the small pilot changes real decisions.

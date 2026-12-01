# Playtest 2026-12-01: the new opening (Oath S1, D-059)

Scripted check, not the owner's play. Narrator: this Claude Code session through `pantheon session` on a scratch save (seed 42). Player choices were scripted. Character: Wren, Saltborn, Toll-ferry orphan, Cutpurse, Merchant.

## Findings

- `session create` printed a Level 1 sheet titled "The Ledger" with "Oaths: none", and `class` was due at once. No god was drawn and nothing was offered.
- Events at creation: `character_created`, `awakened {level: 1}`, then the Debt and complication hooks. There was no `opening_gods_drawn` or `oath_offered`.
- In session play the class and profession come before the opening prose, because `session begin` waits for due choices. In `pantheon play` the opening prose comes first and the class is asked right after. Both match the spec ("the class choice comes first" after the Ledger opens).
- The opening turn has the full scribe tools, because nothing waits on a Dual Offer.

## Turn 1

**Player:** [The opening instruction, `OPENING_INPUT` in `src/pantheon/ui/cli/app.py`.]

Wren had been paid two coppers to hold a lantern at the lip of the Sunken Stair while the Rifters climbed out. It was dull work until the floor of the old mill split down the middle.

The Stair went first. Wren went second, lantern and all, sliding down broken steps into a dark that kept going. She hit, rolled, and stopped against something soft that turned out to be a sack of grain.

*Saved by the toll grain. The ferry-master would charge me for it.*

She lay still and took stock. Nothing broken. Her Agility, 32, the best thing she had, had turned the fall into a slide. Above, dust drifted through a crack of daylight.

Then something opened behind her eyes: a page in her own handwriting that she did not remember writing. Her name. Level 1. Cutpurse. Merchant. Streetwise. No god spoke, and nothing asked for anything back.

*So this is the Ledger. I thought it would be louder.*

A voice called from the crack above. A caravan-master's lantern swung on a rope.

"Anyone alive down there?"

Wren could climb toward the light now and owe the stranger for the rope, or search the rubble first for whatever the Rifters had dropped, and hope the stone held.

**Options:** Call up and take the rope · Search the rubble for what the Rifters dropped [CUTPURSE] · Ask the caravan-master what the rope will cost [MERCHANT]

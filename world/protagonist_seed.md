---
id: protagonist_seed
type: character-creation
visibility: public
tags: [character, creation, origin, opening, hook]
---

# Protagonist Seed

Used by the character-creation flow in M2. The player may override any element with free text; the engine records the result.

## Start state

- Level 1 at the Awakening; the Ledger opens then; the player picks a base class and profession. No god appears at the opening. Oaths are earned later.
- Or Unwritten (the harder road): in the Awakening the Ledger opens and the character closes it. No class, no level; a profession, and one Common skill of the people's affinity from a teacher (`world/power_tiers.md` The Unwritten).
- People: one of the eight in `world/peoples.md` (innate affinity, +3 to one stat, and a trait for the first five).
- Age: 16 to 30, player's choice.
- Standard stat array, assigned freely: **30, 27, 24, 20, 18**, plus the people's +3 and the Origin's +2.
- Starting coin: 12 silver.
- Starting gear: plain clothes and a pack, plus the Origin's kit (below).

## Origins (pick one)

| Origin | Stat bonus | Skill | Starting Standing | Complication |
|---|---|---|---|---|
| **Ledger-clerk's apprentice** | Intellect +2 | Lore 1 | Hale +10, Tallyhouse +5 | Owes a master 40 silver for training |
| **Toll-ferry orphan** | Agility +2 | Streetwise 1 | Harbors +5, Underlanes +5 | A pursuer in the Underlanes remembers your parent |
| **Shrine-sweeper** | Resolve +2 | Ritual 1 | Convent +5, Lantern +5 | Has seen something in the cracked altar they cannot explain |
| **Road-mender** | Vigor +2 | Craft 1 | Ironmarch +5, Hale +5 | None, a memory |
| **Market interpreter** | Presence +2 | Persuasion 1 | Harbors +5, Tallyhouse +5 | None, a memory |
| **Fever ward orderly** | Intellect +2 | Medicine 1 | Lantern +5, Wilds +5 | None, a memory |


**Origin kits:** Ledger-clerk's apprentice: a dagger, 1 healing tonic, a ledger-book with ink. Toll-ferry orphan: a dagger, rope (15 m), 1 healing tonic. Shrine-sweeper: 2 healing tonics, a shuttered lantern and candle stubs. Road-mender: a dagger, rope (15 m), 1 healing tonic, a folding rule with a brass hinge. Market interpreter: a dagger, 1 healing tonic, a slate with two columns of prices. Fever ward orderly: 2 healing tonics, a copper spoon with a bent handle. The ledger-book, lantern, candles, rule, slate and spoon are story items with no rules.

**Origins with a memory** open no thread. What the work taught may show in what the character notices, with no bonus. The person in the memory comes into the story only if the player brings them up.

## Flaw (pick one or write one)

Hot-tempered. Compulsive about debts. Cannot refuse a dare. Distrusts anyone in a uniform. Hoards small objects.

## Debt (pick one or write one)

A sum owed. A favor owed. A name owed. The Debt is registered as a hook at turn 0.

## Opening scene

**Title: The Awakening.**

The Sunken Stair collapses under a team of Rifters. The player, working at the edge of the rift as a porter, a clerk, or a lantern-bearer, is dragged into the fall and survives it.

Level 1 at the Awakening; the Ledger opens then; the player picks a base class and profession. No god appears at the opening. Oaths are earned later.

**The rival:** someone else survives the fall. When the player swears a first Oath, that rival catches another god's eye.

**Required engine events from the opening:** `character_created`, `awakened` (Level 1), `hook_registered` (the Debt, and the Origin's complication if it has one).

**Narrator guidance:** the scene shall end with the player standing in the rubble of the Stair, a Ledger open in the mind for the first time, an NPC rescuer present (Registrar Edric Pell or an Ironmarch caravan-master), and one clear short-term goal. No more than one major reveal in the first 5 turns.

# Names for affinity mixes (MF6)

- **Status:** Approved (owner, 2026-12-24: "Go with all you come up with as recommended and work on building it all through the next 8 hours"). The list is on form round `spec-approval-mix-names-1` (form inbox, HANDOFF "Pages") for vetoes and new names afterwards; nothing waits on it. Built 2026-12-24 (MF6.S1). Decision: D-215.
- **Asked** (owner, 2026-12-24): "I want there to be various names for different affinity mixes. Sort of like names for mana mixes in magic the gathering but like with real things like the verdant mage and shit".
- **The names:** `world/data/mixes.yaml`, checked by the loader and `tests/engine/test_mixes_d215.py` (every pair covered, no name used twice, none already a name in the game or one of Magic's faction names, three words at most).

- **The new affinities (MF15):** their names are in `world/data/affinities/<name>.yaml` and join the list when each one opens (`new-affinities.md`).

**Terms.** *Mix*: a character's awake affinities. *Strongest*: highest value first, ties in `affinities.yaml` order.

## The rule

1. **Two affinities:** the pair's own name (the usual start; new characters are to start with three at most). All 171 pairs have one.
2. **Three:** one of 24 trios with its own name, in any order of strength. Otherwise the name of the two strongest, then "of" and the third's word: Water and Mind with Flame is Fog Mage of Embers.
3. **Four:** if the three strongest are a named trio, its name and "of" the fourth's word: White Whale of Thunder. Otherwise the two strongest's name and both words, the stronger first: Fog Mage of Embers and Dawn.
4. **Five or more:** the four strongest decide.
5. **One:** the affinity's name and Mage: Flame Mage, Water Mage. A character always wakes two or more at the rite, so this is for people met.
6. **A name only.** No rule, number, roll or offer reads it.
7. **When it is set:** at the rite, when an affinity wakes, and on reaching a new tier. Between those a change in values does not touch it, so two close values can't swap it back and forth. An affinity given up through a Talent does not change it: the affinity is still awake.
8. **When it changes,** the turn says so in one line: "You are now a White Whale of Thunder." The first name is not announced; the rolls card shows it.

## Where it shows

- **Rolls card** (D-213, `ui/cli/rolls.py`): the name as a heading above the affinities.
- **Character tab:** under the character's name.
- **Narrator:** the brief carries the name. It is what people call the character, not a creature, job or crime: a Sea Wolf is not a wolf, and nobody hunts a Necromancer for the word alone. Only people who have seen or heard of the character's magic use it, and only now and then. The narrator gives a person met who has magic a name from the same list, never an invented one, when that person's affinities are known.
- **Class rules:** no mix name; the class name stays.

## Build (one slice, MF6.S1)

0. Read that round first: a name the owner changed there replaces the one in the list. (It closed 2026-12-26, approved with no name changed.)
1. Move the names to `world/data/mixes.yaml` with a loader schema that refuses a missing pair, a repeat or an unknown affinity. The check above becomes tests.
2. A pure function from ordered affinities to the name, in the engine.
3. The state keeps the ordered mix the name was last set from, written when `affinity_woke` and `crossed` (or whatever event raises the tier) are applied, so replaying an older save gives its character a name with no new event and no remake. A snapshot from the older build must give way to the events (D-196).
4. The two places on the page, the line on a change, the narrator's brief and its rule line, and the play skill if it lists what the brief holds.

**Runs into:** the clearer setup text (D-211), which changes the same setup screens; build after it or merge `main` often.

**Acceptance**

- All 171 pairs, 24 trios and 19 singles give the listed name; every one of the 969 trios and 3,876 fours gives a name.
- Water, Beast and Light in any order is White Whale; Death, Storm and Growth in any order is Autumn Storm Mage.
- A copy of each live save on the affinity rules shows its name after loading; its dice and everything else are unchanged. A class character shows none.
- Two values that cross between tiers do not change the name; a new affinity does, with its one line.
- Phone screenshots of both places at 390 px, with the longest name ("Wandering Minstrel of Embers and Dreams" or longer).

## Assumed

- Some names hold the name of a skill plus Mage (Echo Mage, Fog Mage, Sandstorm Mage, Blood Oath Mage and others). Nobody can take a person for a spell, so they stay.
- No joined skill, Talent or path is named here, and pairs with a joined skill are not marked.

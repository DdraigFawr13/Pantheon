# A fated start (MF3)

- **Status:** Approved (owner, 2026-12-24: "I approve all as recommended", on round `questions-chosen-one-1`). Decision: D-206. Mock-up: https://claude.ai/artifact/46FhayCNS5eXPfU4yQGYxi (`mockups/fated.html`; the page change is in `mockups/fated-table.html`).
- **Problem (owner's words):** "a chosen one option where it gives me some rare or like legendary options or just like better odds on those and affinities. Not to like make it crazy unfair or ridiculous but just to be on the upper 1/4 end of the bell curve".
- **Amended by D-217** (2026-12-24): at most three wake, each affinity after the first is strong 1 time in 3, and the floor counts strong ones (least 288). Where the numbers below differ, D-217 and `affinity_rules.yaml` hold.
- **Amended by D-261** (2026-12-27): Talents at the start have no rarity any more, so the floor counts the affinities and a Legendary only (least 275, `affinity_rules.yaml`), and a fated offer holds no sure Rare.
- **Amended by D-221** (2026-12-24): two strong affinities and up to two weaker ones, four at most. It replaces the affinity odds below and in D-217.
- **Not in it:** class characters, extra stats, coin, items or skills, a prophecy arc, any change to a character already made.
- **Rejected:** picking one gift (the rest can still roll badly); plain dice rolled again (1 in 10 has a rare affinity); a rare affinity 2 times in 5 or always (half of those starts beat 96 % and 99 % of ordinary ones).

## S1: the choice, the odds and the sign (built 2026-12-24)

1. **Choice.** `CharacterChoices.fate`: `ordinary` (default) or `fated`; `session create --fate fated`; the page sends `fate=fated`; the terminal form asks too. Refused off the affinity ruleset. It is fixed once the character is made, and the sheet shows "Fated" as in the mock-up.
2. **Odds,** in `affinity_rules.yaml`: the first affinity rolls 24 to 30; on the usual rite more than two wake 1 time in 2; each extra is rare 1 time in 4. The split of three and four, the second's 10 to 17 and the choices of a first and second affinity stay. The usual rite's line on both forms says the fated odds when Fated is picked.
3. **Talents.** The offer keeps D-197's three slots and holds at least one Rare: if none was drawn, the third slot is drawn again from the Rare ones that fit. This amends D-150 (5) for a fated character only.
4. **The floor.** Add up the points below. Under 232, roll the affinities and the offer again. 24 % of ordinary starts reach 232.

| Counted | Points |
|---|---|
| First affinity's value, 18 to 30 in order | 4, 11, 19, 26, 34, 42, 50, 57, 65, 72, 80, 88, 96 |
| Awake: 2, 3, 4 | 37, 84, 97 |
| Rare ones among the extras (a chosen second does not count): 0, 1, 2 | 49, 99, 100 |
| Rare Talents on offer: 0, 1, 2, 3 | 20, 65, 95, 100 |

5. **The sign.** A Ledger line at the rite, and a hook registered at creation like the Debt: someone at the rite noticed the sign. It says no more, so the narrator is free to use it and no arc depends on it.

**Assumed:** at most 20 rolls, then the best of them stands (from the model, fewer than 1 fated start in a million gets there). Rolls thrown away leave no event and are never shown. The dice of an ordinary start fall exactly as before.

**Checks** (each fails today): the same seed gives the same fated start; an ordinary start's events are unchanged for a set of seeds; over 2,000 fated starts on the usual rite every one reaches 232 and holds a Rare Talent, 70 to 78 % wake more than two and 18 to 26 % have a rare extra; a wild rite takes it; the class ruleset refuses it; the page at 412 px matches the mock-up; saves replay the same.

## S2: Legendary Talents (built 2026-12-24, D-207)

About six, strange rather than strong: none may win more than D-197's line (5 points over the best older fight Talent). A fated offer holds one 1 time in 4, an ordinary one 1 time in 20. **The owner sees their names and rules on a form before any is built**, so S2 starts as a design session. A fated character made before S2 gets one swap offer. Assumed: that offer holds one Legendary for sure, or the swap would mean little.

## After S1 is live

The table thread makes Garin (run `newtest`) and Ddraig (run `MainB`) again as fated with their other choices kept, and Mind and Space chosen for Ddraig. The old ones stay until the new ones are made. Neither opening is played before that.

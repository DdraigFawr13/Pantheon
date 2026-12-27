# Levels, spells and Talents that feel like a LitRPG (milestone MF18)

- **Status:** Approved 2026-12-27 (D-256, round `questions-litrpg-1`: every recommendation picked, nothing vetoed, nothing added). S3a, S6a, S7a and S8a still come back to the owner with a form or a mock-up. The owner's reading page: https://claude.ai/artifact/PhZqxWKpuE3XEBy4v5mpS8.
- **Read with it:** D-256, D-014 (pace), D-058 and D-076 (one Talent), D-199 and D-214 (rest offers, lessons), D-222 (what a level gives), D-223 (3) (skill picks at levels), D-251 (varied skills, the 85 % line), `world/power_tiers.md`, `world/data/combat.yaml`.
- **Asked for** (owner, 2026-12-27): "I just want it to feel more like a litrpg. It also feels like I can really just spam spells with little cost. Also there aren't enough talents to make this interesting and I don't think spells should be rewarded on level up. Also make level ups a little slower".

## Answer

One change with five parts. Spells cost twice as much and mana does not come back in a turn that spends it. Levels stop giving spells and give Talents instead: a new one at Levels 3, 6 and 9, and a choice of how one grows at Levels 4 and 7. New spells are found and earned. Each level takes 250 more XP. A level becomes a real moment in the Ledger.

## Measured

From save copies, 2026-12-27. The owner's run is `MainG` (12 turns, Level 3). The six blind playtests are testers, not the owner.

| What | The owner's run | Six blind playtests |
|---|---|---|
| Mana spent in fights, and given back | 10 and 8, one finished fight | 486 and 509, 86 fights |
| Mana at the end of a fight | 97 % | 80 % or more in 84 of 86 |
| Lowest mana in any fight | 92 % | 66 % |
| Level 2, then Level 3 | turns 8 and 9 | turns 3 to 6, then 5 to 15 |
| Talents held, and others that would fit | 1, and 47 more | 1 each, and 54 to 66 |

- **Why spells feel free:** a Common spell costs 5, and every fight turn gives back 5 % of the pool. At Level 3 the owner's pool is 87, so 4 or 5 mana come back. A stronger character casts at no cost at all.
- **Why the first levels rush:** Level 1 takes 100 XP and Level 2 takes 283, while an ordinary turn of the owner's run paid 60 (714 XP in 12 turns).
- **Level picks matter little for strength:** without them, wins at Level 9 against a Tier 2 elite go from 59.9 to 55.7 % and against a Tier 1 elite they don't change (`docs/playtests/level-gifts-2026-12-25.md`).

**Costs in simulated fights:** 24 kits at Levels 1, 5 and 10, 12 fights each, so a difference of a few points is noise. "Left" is the lower of mana and stamina, on average, after three fights in a row without a rest.

| Rule | Wins against two elites (L1, L5, L10) | Left after three fights (L1, L5, L10) |
|---|---|---|
| Today | 34.4, 75.0, 88.5 % | 75, 93, 99 % |
| Lighter: today's price, nothing back in a turn that spends | 34.4, 75.0, 87.8 % | 34, 39, 59 % |
| **Recommended:** double price, nothing back in a turn that spends, 10 % in other turns | 30.9, 75.7, 87.2 % | 27, 26, 41 % |
| The same, but 5 % in other turns | 30.2, 75.3, 86.1 % | 23, 22, 38 % |

- A single fight is about as safe as today: against one foe, three minions or one elite, average wins move by 1.1 points at most. The weakest kit's result, 75 % against an elite at Level 1, stays the same.
- A harder rule, triple price with 10 %, was tried only in a smaller run (6 kits, 10 fights): 28, 22 and 26 % left after three fights.
- **The same fights replayed with the double price** (blind playtests, same choices, 5 % in other turns): three of six characters would have run dry on 6 or 7 casts, over days of 2 to 7 fights between rests. The owner's one finished fight would have ended at 73 %.

## 1. What a spell costs

- Mana or stamina does not come back in a turn that spends from that pool. In any other fight turn 10 % of it comes back (today: 5 %, always).
- Everyday skills cost 6, Common 10, Uncommon 16, Rare 24 (today 3, 5, 8, 12). Weapon skills pay the same in stamina. Outside fights the same prices hold (D-242).
- Rests stay as they are. A short rest gives 25 %, twice for each full rest.
- **What it changes in play:** a plain attack, a guard, a trick or a word now also pays you back. Talents that change a price, nearly useless today, become good picks.
- **Rejected:** a price that rises each time the same spell is cast. It punishes a favourite spell, needs more to remember on a phone, and feels like a rule and not a world (GAME-07).

## 2. More Talents

- A new Talent, one of three, at Levels 3, 6 and 9, beside the one from the start: four by the Tier 2 Trial.
- At Levels 4 and 7 the player picks one Talent they hold and one of two ways it grows. Growing gives it a new use or fewer limits, not only a bigger number.
- Legendary Talents stay a matter of the start. Offers hold only Talents that work with what the character has.
- A set of new Talents that work with each other is designed with it, by the design tools (D-253) and with a content form of its own.
- **Size:** the engine holds one Talent as a single value, read in more than 16 modules. Holding several is a slice of its own.

## 3. Spells come from the world

- The skill pick at Levels 3, 5, 7 and 9 goes for characters who use affinities. Class characters keep theirs (default, not vetoed).
- Instead four big deeds pay a skill to choose, one of three, by a count the player sees (owner, 2026-12-27, D-256 "S8a", which lists the deeds; it replaces a chance that grew with each deed). Tuned to about four skills by Level 9, as many as the picks it replaces.
- Lessons, teachers, shards and the offers after a night's sleep stay. The last is a default the owner did not veto.

## 4. Slower levels

`xp_to_next` becomes `round(100 * level ** 1.5) + 250`. Replayed on the real XP of the runs:

| | Today | **+250 a level** | A quarter more | Half more |
|---|---|---|---|---|
| XP for all of Tier 1 | 14,268 | 16,768 | 17,835 | 21,400 |
| The owner's Levels 2 and 3 | turns 8 and 9 | turn 9, then not yet | turns 7 and 9 | turns 7 and 10 |
| Testers reach Level 10 | turns 185, 90, 140, 96 | 232, 104, 161, 110 | 243, 110, 163, 121 | not in every log |

The first column's Level 2 is the turn the save shows; the replay of a changed curve can be a turn early. Only the flat 250 slows the start, where the rush is.

## 5. The LitRPG feel

1. **The level moment:** a full Ledger page at each level. It shows what went up from what to what, the choice this level gives, and what each level to the Trial will give. Changes the page, so a mock-up comes first (VER-06). Mock-up (S6a, approved 2026-12-27): https://claude.ai/artifact/3qTRD9kDSF6LbNC8CahQPi, `mockups/level-moment.html`; what it settles: D-256 "S6a".
2. **Skills grow with use:** a much-used skill lets the player choose how it grows. Already wanted (D-251 (6)); its design is `docs/specs/skill-growth.md` (D-258, approved 2026-12-27).
3. **Ledger tasks:** a goal with its progress and its reward shown before it is done, for things the character already does. Mock-up, approved 2026-12-27: https://claude.ai/artifact/R6jmn9yw6j4LsujyoBzLj2 (D-256 "S8a").

**The rhythm of Tier 1:**

| Level | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| Gives, beside stats, HP and pools | gear | **Talent** | **a Talent grows** | gear | **Talent** | **a Talent grows** | gear | **Talent** | the Trial |

Gear steps are today's (D-222). Stats, the free point, HP, pools and damage at each level stay.

## What it does to the road to Tier 2 and the 85 % line

- **Road to Tier 2:** testers would reach Level 10 15 to 25 % later in turns. The pacing sim's 9.2 hours to Level 10 would be about 11 (**estimate**, by XP). D-014 aimed at about 7, so the owner's yes also changes D-014.
- **Tier 2 and up** take their XP as a multiple of the same curve (`loot.xp_scale`), so S4 must choose whether the 250 grows with the tier. Default: it does not reach past Level 10.
- **85 % line** (no kit wins more than 85 % against two elites, D-251): it is measured at Level 1 with no Talent, so slower levels and later Talents can't move it. The new costs lower the average there by 3.5 points, and the highest kit of the sample stays at 83.3 %.
- **New check:** the same fights at Levels 6 and 9 with the Talents a character would hold. What several Talents do together is **not measured**. One strong fight Talent alone was worth up to about 11 points at Level 1.
- The kits' 75 % floor against one elite is held by all kits, and S1 measures all of them, not only the 24 here.

## Games already in progress

- Levels, XP, skills already learned and choices already open all stay. Nobody loses a level: the new curve counts from the level they hold.
- New prices apply from the first turn after the update. The game says so once, with old and new numbers.
- Talents owed for levels already passed are offered between turns, one at a time. `MainG`, at Level 3, gets one.
- A fight in progress ends under the old prices.

## Slices

One PR each, each in a fresh session from an up to date `main`.

| Slice | What | Waits on |
|---|---|---|
| S1 | Costs and what comes back; every kit measured again. **Built 2026-12-27** (D-256 "S1 as built") | nothing |
| S2 | The engine holds several Talents; no change in play | nothing |
| S3a | Levels give Talents; design of the growth choices and new Talents (approved, D-257) | nothing |
| S3b | Offers, growth and the older fight Talents' ways, with the check at Levels 6 and 9 (`new-talents.md`) | S1, S2 |
| S3c, S3d | The new Talents for fights; then those for outside fights and the remaining ways | S3b |
| S4 | Slower levels. **Built 2026-12-27** (D-256 "S4 as built") | nothing |
| S5 | No skill picks from levels; skills from deeds. **Built 2026-12-27** (D-256 "S5 as built") | S3b |
| S6a, S6b | The level moment: mock-up, then build. **Built 2026-12-27** (D-256 "S6b as built") | S3b for the build |
| S7a to S7e | Skills grow with use: design with its own round (approved), two builds, then a way for each affinity, designed and built (`skill-growth.md`). **All built 2026-12-27** (D-258) | S7b on S1 |
| S8a, S8b | Ledger tasks: mock-up, then build. **Built 2026-12-27** (D-256 "S8b as built") | S8b on S6b and S5 |
| S9 | A fresh blind player to Level 6, and the report. **Played 2026-12-27:** `docs/playtests/2026-12-27-blind-growth.md`; fixes in MF20 (D-266) | the rest |

S1, S2 and S4 touch different rules, but all raise the rules version, so they merge one after another. S5 waits for S3b so no level is ever empty.

**Acceptance:** an old save loads and replays; the once-told notice shows; in a fresh blind playtest mana falls under half in some fights, and no level goes by without a choice or gear; every kit holds the floor and the line; the full test run stays in its budget.

## Not known

- How several Talents stack: measured for S3a, `docs/playtests/new-talents-2026-12-27.md`. S3b measures it again in the engine.
- Whether 10 % back in a quiet turn makes waiting the best play. **Checked in S1: it doesn't** (`docs/playtests/balance-2026-12-27-mf18-s1.md`).
- How the owner fights on a long day: `MainG` holds one finished fight.

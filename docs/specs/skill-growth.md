# Skills that grow your way (MF18.S7a)

- **Status:** Approved 2026-12-27 (D-258, round `questions-skill-growth-1`): every recommendation picked, no default vetoed, and one thing added, ways that belong to one affinity ("The affinity's own ways"). S7b, S7c and S7e are built (2026-12-27, D-258 "S7b as built", "S7c as built" and "S7e as built"). The words on the cards live in `world/data/skill_growth.yaml`.
- **Replaced in part (2027-01-02, D-325, `true-growth.md`):** a skill is offered only its own ways. The shared ways, Stronger and the affinities' ways below are no longer offered; they still work where they were taken, and Rewrite It still gives them to a skill without ways of its own.
- **Read with it:** D-251 (6) (a much-used skill lets the player choose how it grows), D-256 and `levels-spells-talents.md`, D-104 (Insight), D-223 (quiet Insight), `new-talents.md` (D-257, how Talents grow; PR 458 until it merges), `tricks.md`, `ability-text.md`.
- **Fights behind it:** `docs/playtests/skill-growth-2026-12-27.md`.

## Answer

After 5 and after 15 successful uses a skill grows, and the player picks one of three ways. There are 13 ways, shared by all skills, and a plain fourteenth, Stronger, which is today's Insight. Two of the three offered come from what the player did with that skill. Growth replaces Insight. On top, each affinity gets a way that only its own skills can take.

## How it differs from a Talent's growth

| | A Talent (D-257) | A skill |
|---|---|---|
| When | at Levels 4 and 7 | when that skill has been used enough |
| Which | any Talent held, the player's pick | the skill that was used |
| Ways | two, fixed for that Talent | three of up to eight, by what was done with it |
| What changes | the Talent's own rule | how this one skill is aimed, paid for or hidden |

## Rules

1. A successful use is a Success or a Triumph, counted as `skill_clean_uses` does today. Outside fights at most 3 uses of one skill count each day. A use there that took no roll and was paid for counts too, within the same 3 (D-319). It teaches the skill alone: an affinity and a discovery still take a use that was rolled for.
2. The first growth comes at 5, the second at 15. A third comes at 30, from Tier 2 on. Any skill may grow; there is no limit on how many.
3. The offer has three ways that fit the skill and that it does not have: the two whose "offered first" deed the player did most with this skill (ties by the order of the table), and one new one, drawn by the seeded dice. The card says what was done and how often. If fewer than two deeds were done, the rest are drawn.
4. Stronger fills a place when fewer than three others fit, and is the drawn one like any other. It may be taken more than once. 13 of the 662 skills, all attacks that do no damage of their own, have only two ways that fit; they are offered those two.
5. A choice waits until it is answered, is never put in the middle of a fight, and comes one at a time. A growth is for good.
6. After the second growth the player may give the skill a name of their own, by the rule for a named piece of gear (`improve.checked_name`).
7. Characters with a class have it too. A retired skill that is still held grows as well.
8. **Games in progress:** uses already made count. An Insight level already held stays as Stronger and as that growth; when its offer comes, the player may trade it once for one of the ways. The game says so once.

## The ways

"Attack" is a Bolt or a Strike, "block" a Ward, Guard or Wall, "hold" a Bind. The count is of the 662 skills a character with affinities can come across (1,430 with those of classes); a way fits by the skill's form and rule, so nothing is listed by hand.

| Way | Fits | Skills | What it does | Offered first if you |
|---|---|---|---|---|
| **Split It** | attacks and holds | 253 | You may aim it at two foes. Each loses 70 % of the HP one foe would lose. A hold lasts one turn less on each. | used it with two or more foes standing |
| **After a Block** | attacks | 250 | On the turn after you blocked, it does half again as much damage. | used it on the turn after a block |
| **Carry Through** | attacks | 250 | When it brings a foe to 0 HP, the damage that foe did not need goes to another foe. | brought foes to 0 HP with it |
| **Stop Short** | attacks | 250 | When it would bring a foe to 0 HP, you may leave that foe beaten and alive. If it can speak, it answers one question with the truth. | used it in a fight where you also talked to a foe |
| **Half Price** | attacks and blocks | 461 | You may pay half its price for a small version. A small attack does half the damage and still leaves its mark. A small block stops one foe's attack, the one you name. | used it with less than half your mana or stamina left |
| **Strike Back** | blocks | 211 | When it stops a heavy attack, the foe that made it loses 35 % of a plain attack's damage. | stopped heavy attacks with it |
| **Mix In** | attacks and holds, if you have two affinities | 276 | Choose another of your affinities, once. From then on, each time you use the skill you say which of the two it counts as, for what a foe is weak to or resists. | used it in the same fight as a skill of that other affinity |
| **Sooner** | skills you have to wait for | 249 | You wait one turn less for it, and it costs half as much again. | used it as soon as its wait was over |
| **For Two** | blocks, moves, healing and senses | 291 | It also works for your companion, or for one person beside you. | used it with a companion or somebody you protect beside you |
| **Unseen** | all but blocks | 450 | Nobody sees or hears you use it. It wakes nobody and doesn't give away where you hide. | used it while hidden, or before a fight began |
| **Quick Trick** | all but attacks | 388 | Once a fight, you may do a trick with it on top of your move. The foes still attack that turn. | did tricks with it |
| **Bigger** | skills for outside fights | 138 | It covers a whole house or street, where it covered a room or a doorway. | used it on a place |
| **Last All Day** | blocks and skills for outside fights | 313 | Used outside a fight, it can last until your next full rest. You can have one skill lasting this way at a time. | used it again while its first use still helped you |
| **Stronger** | skills with a number that grows | 159 | Today's Insight: each number on its card that can grow goes up one step. | (fills a place when fewer than three others fit) |

## Only from the third growth on (MF21.S7e, D-309)

- **Three more ways:** Catch Your Breath, Last Reserve and Field Practice. Each makes the skill cheaper at one kind of moment, and only the best price counts. An offer at the third growth holds one of them: Catch Your Breath if the skill was used after a block, else Last Reserve if it was used at half price, else one drawn. Insight traded in and Rewrite It never give one.
- **One more trick for five skills**, by itself, from Tier 2 on and after two growths for good: `techniques` in `world/data/skill_growth.yaml`. What Rewrite It lends doesn't count.

## Ways of one skill alone (MF22.S9, D-317)

A skill's growth stays true to what the skill is for (owner, 2027-01-02). A skill with rows of its own (`skill:` in `world/data/skill_growth.yaml`, five or more, each with a rule in `engine/own/skill_ways.py`) is offered only those, and Rewrite It gives it one of them. Mana Blade is the first and Conjure Weapon the second (D-319). To write some: name the skill's core in one line, build each way on it, and hold each to the line for strength below.

## The affinity's own ways

The owner added this on the round (2026-12-27): "Some growth should be exclusive to the affinity the spell is from (where applicable)".

- Each of the 27 affinities gets one way of its own, on top of the 13. Only a skill of that affinity can be offered it. All but one of the 662 skills have an affinity.
- "Where applicable": a skill without an affinity, or one the way does not fit, has the shared ways only.
- A way of an affinity does something that affinity is about, by the owner's test for an own thing (D-199): what it is at heart, a real choice, guessable from its name. It is not a shared way with other numbers.
- The same line for strength holds (under 5 points alone).

**The design is approved:** `affinity-growth.md` (S7d, 2026-12-27, round `audit-veto-affinity-growth-1`). Where it differs from the guesses below, it goes first: the way is offered from the first growth on, a joined skill gets the way of the stronger affinity, one way with two sides is enough for each affinity, and the owner sees the list before the build.

Assumed, for the design (S7d) to test and change:

1. The affinity's way takes the "one new" place at the second growth if it fits and the skill does not have it yet, so a player can count on seeing it. At the first growth, and from the third, it is drawn like any other.
2. A joined skill may be offered the way of either of its affinities.
3. One way an affinity is enough to start; it should fit at least half of that affinity's skills. Where no single idea does, the affinity gets two, one for attacks and one for the rest.
4. The 27 are built and then listed for a veto, as the owner asked for new rules in MF16; they are not shown on a form first.

What the build of the shared ways must know:

- **Split It** is not for a hold that lasts one turn, nor for a skill that already takes every foe. A skill's own rule and its mark act on the first foe only.
- **Carry Through** works for a Success too. The Triumph's carried hit (D-080 (3)) is part of it, not on top.
- **Stop Short** never applies to a rift's last guardian. The foe counts as beaten and pays the same. It adds no strength in a fight.
- **Half Price:** a rule of the skill's own that is not damage, a mark or a block does not happen in the small version.
- **Mix In** counts for weakness and resistance only. It does not feed a path or leave the other affinity's mark.
- **Quick Trick** still keeps the rules of tricks (D-254): the same result works once a fight, and an elite shakes it off after a turn. As the foes still attack, a success acts like a trick's Success at a cost.
- **Bigger** and **Last All Day** are told by the narrator, who reads them in the skill's row of the brief. The one lasting skill is kept in the state.

## The line for strength

A way that adds more than 5 points alone in the hard fights of Level 6 or 9 is turned down in the build, without asking. Strike Back was, from 50 to 35 %. With Talents picked with some care the average must stay under 85 % at Level 9. Single hands that pass it are listed for the owner.

## What each choice costs to build

Estimates, from MF16, where a build reworked 18 to 40 skills:

| Choice | Builds |
|---|---|
| 13 shared ways | 2: S7b the count, the offer, the cards and the ways for fights; S7c the five for both and outside, with the narrator's brief |
| One way of its own for each of about 100 skills, on top | 3 or 4 more |
| Ways of its own for every skill (662, about 30 a build) | about 22 |

**Chosen:** the shared ways, and one way for each affinity on top. That adds a design and about one build (27 new rules, an estimate from MF16's sizes):

- **S7b:** the count, the offer, the cards, growth in place of Insight, and the ways for fights. The offer already knows a way that belongs to one affinity, so S7e adds rows and rules, not a second offer.
- **S7c:** the ways for both and outside, with the narrator's brief.
- **S7d:** the design of the 27 affinity ways, each played in fights; docs only.
- **S7e:** their build, and a list for the owner to veto from.

S7b waits on S1. It changes the same files as S3b (the offers between turns, `combat.py`), so the two run one after the other. S7c waits on S7b, and S7e on S7c and S7d. S7d waits on nothing.

## Rejected

- **A growth that only raises numbers:** that is Insight today. Alone it added 0.0 to 0.8 points and does something for 159 of 662 skills.
- **Points to spend on a skill:** another number to keep in mind, and no link to what the player did.
- **A way that makes a skill free or stops its roll:** D-256 has just made spells cost something.

## Not known

- How often a skill is used at D-256's prices. The pace was counted in games at the old ones.
- Stop Short, For Two, Unseen, Bigger and Last All Day were not played in fights; For Two is the one of them that changes a fight's numbers. Half Price was played for blocks only, Quick Trick only as a pinned foe, Mix In in a small sample.
- The texts of the ways for fights were read by a fresh reader in S7b, and the five of S7c in S7c (D-211).

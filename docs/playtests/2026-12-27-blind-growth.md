# 2026-12-27 Blind playtest of levels, spells and Talents (MF18.S9)

**Result: Level 7 at turn 81, from a new character, played to turn 88. Growing is fun now, and new skills change how the tester plays. But after the first fight no foe took a single HP, so nothing forces them to use what they have won.** This report gives no story names and no plot.

1. **New skills are the best part of growing.** "The first time my magic felt like MY magic." The tester used a new spell within a few turns, often for a joke that worked.
2. **Fights don't hurt.** Six fights, 23 HP lost, all of it in the first one. Two of them were against foes a Tier higher, and in one of those two of the four rolls failed.
3. **Mana is a limit outside fights, not in them.** It ran down to 4 of 81 on a day of talking and tricks. In the fights from Level 4 on it never fell under two thirds.

**Played on commit 0d08ebe, RULES_VERSION 2026.12.227**, with all of MF18 built. `main` has since gained MF19.S1, MF11.S12 and MF11.S13 (2026.12.230); S13 already mended one fault met here.

**What to fix waits on the owner:** round `review-playtest-growth-1`. Nothing is built.

**Read with care**

- One tester, one character (Sand and Space, so with a portal), six fights. The numbers show what happened here, not how often it happens.
- The tester was told to use the full form, the affinity rules and an ordinary start, to make somebody who fights with magic, and to reach Level 6. In the third sitting they were also told to look for real danger. They were never told that growth was the question.
- Not fully blind: the project's instructions were loaded. The tester listed what they knew: an AI tells the story over a rules engine, skills are meant to be used cleverly, some content is hidden, and "Path of Ascension" is a model.
- In sitting 1 the tester sent several phone commands at once, against the brief.
- The screen was 412 × 915 in a browser, not a real phone.

**Cost, as reported by the agents:** narrators 346,157, 112,624 and 96,682 tokens, the tester 174,866, 220,724 and 210,904: 1,161,957 in all. Save, screens, raw notes and tools (with spoilers): project files, `playtest-growth/`.

## The spec's two tests

| `docs/specs/levels-spells-talents.md`, Acceptance | Here |
|---|---|
| Mana falls under half in some fights | **Only early.** 2 of 6 fights, at Levels 1 and 2 (30 and 39 %). From Level 4 on the lowest was 67 % |
| No level goes by without a choice or gear | **Just.** Every level had a free point; Levels 4, 5 and 7 had nothing else to choose. Gear stood still: the first dagger is still in hand at Level 7 |

## What each part of MF18 felt like

| Part | What happened | Verdict |
|---|---|---|
| Spell prices (S1) | 29 casts, 18 outside fights. "10 a go is steep for tidying up"; later "I would run tonight if I had any mana", so they slept first | Works outside fights. In fights one or two casts were enough |
| Slower levels (S4) | Levels at turns 13, 19, 34, 51, 61 and 81. "Feels generous, not cheap" | Good. 81.6 XP a turn, against 131.8 for the ordinary fighter, who fought more |
| The level page (S6) | Every choice made on it was understood | Good, but at Level 6 it landed in the middle of a race against time |
| Skills that grow (S7) | One grew, the first spell, at turn 81. "This is the kind of growth I want: a new trick on my very first spell" | Loved, and late |
| Skills from big deeds (S5) | One paid, at turn 61, and used seven turns later. "Best use of a new spell on day one ever" | Loved |
| Ledger tasks (S8) | Two small ones done | Not one word about them in the tester's log |
| Modifiers (S10) | "Every part of my plan counted (+4)" | Clear outside fights; in a fight one bonus is hidden (below) |
| Feats (S11b) | One picked at Level 3, grown at Level 6 | Never used after that. "None of the three had anything to do with sand or space" |
| The unique Talent (S11e) | Picked with joy: "I wanted to play that at once" | See the next section |

Skills held: 2 at the start, 9 at the end, and 2 Epic ones. Three were bought, three came as free offers after one night, one from deeds.

### The unique Talent

It works when the first turn of a fight holds no attack: then something a foe carries turns to dust.

- **Missed in the first two fights.** Nothing on the fight page says that it depends on this very turn. "I forgot my own Talent wants me NOT to attack on turn one."
- **It came in all four fights after that**, once the tester chose spells for it ("it is a turn 1 move that is not an attack, so it suits my Talent"). That is what a Talent should do.
- **The live narrator told it well** every time, also for a foe with nothing but its hands. No fault from S11e's last fixes showed.
- **Its gift outside fights** was used once and loved.
- It never mattered in numbers: it weakens a foe's blows, and no blow landed.

## Fights

| Turns | Level | Foes | Exchanges | Mana at the start, lowest | HP lost | How it ended |
|---|---|---|---|---|---|---|
| 7 to 13 | 1 | Two weak ones | 6 | 72 %, 30 % | 23 of 64 | Beaten |
| 16 to 17 | 2 | Two weak ones | 2 | 42 %, 39 % | 0 | Beaten |
| 49 to 51 | 4 | One strong, made ordinary by the plan | 2 | 88 %, 88 % | 0 | Talked down |
| 56 to 61 | 5 | One strong | 5 | 89 %, 67 % | 0 | Beaten |
| 77 to 81 | 6 | One ordinary of Tier 2, one weak | 4 | 90 %, 69 % | 0 | Beaten |
| 85 to 88 | 7 | One ordinary of Tier 2 | 3 | 100 %, 100 % | 0 | Talked down |

**Why nothing hurt,** read from the save, fights four to six:

- **Open a Portal holds on a failed roll too.** It sends the next blow back at the foe. It did so twice, for 35 and 52 HP, and the second time that ended the fight on a turn when the tester's own attack failed.
- **Fall Upward** (Epic) kept every foe out of reach for two turns and did 142 HP.
- **A foe that stands alone gives up its turn often:** one on guard, pinned or answered doesn't hit, and nobody else is there to.
- Fights were rare: 6 in 88 turns. Much of that was the tester's choice, but they asked for danger in sitting 3 and still met two fights.

`scripts/skill_lab.py open_a_portal` says that a kit with it wins 100 % against one strong foe and 60 % against two (80 % and 12 % without). So it is far too safe against one foe and not against two. **Not measured:** the same with Fall Upward, a unique Talent and feats together.

"I was thrilled and never in danger, and today I came to be in danger."

## Notes

33, of which 9 are titled "Liked it". Checked in the save, the screens or the code; repeats and taste are left out.

| Notes | Verdict | What the tester met | Evidence | Smallest change |
|---|---|---|---|---|
| F30, F33 | design gap | No danger after Level 1 | Above | Measure, then a portal that a failed roll does not open, and company for foes that stand alone |
| F32 | bug | A job was done in the story, start to end. Later it "lapsed", with Standing lost and a rumour that nobody had done it. "I am being punished for the best thing I did yesterday" | This kind of job needs two passed checks. The narrator offered the last step with no roll, so the count stayed at one. The page never says what is left to do | A step the story has settled counts, and the job's line says what is left |
| F5 | pain point | The fight page never mentions the Talent | At turn 7 it stands neither in the moves nor in the fight's data | One line on the turn it depends on |
| F29, and never raised | pain point | The first dagger at Level 7, with a rare part in the bag. A ring that helps with bargaining lay unused through three failed talks (turns 65, 67 and 69) | The sheet at turn 88. The part is only named on the level page and the trade's card | Say it once in the Ledger when something you carry can be used, or can make your gear better |
| F27, F25 | pain point | An Epic turned down came back the next turn; "two epics in two turns makes epic feel cheap". Three kinds of pick came at once | One fight both dealt a find and finished that ability's own deed, so it was offered twice | If its deed is done, take it out of the find. Let picks wait for a quiet moment |
| F8 | pain point | The tester built a mage on Intellect, and the Sand and Space attacks roll Agility | In the save. Of the attacks used only the Water one rolled Intellect. No skill card says which stat it rolls, neither on the form nor later | A line on the card |
| F24 | bug (wrong card) | "In a fight my good argument does not count" | It did: +2 for a really good offer stands in the save. The roll's line shows only the sum, "5 + 5 = 10" | Name the bonus in the line |
| F14 | pain point | "I could have learned spells days ago and nobody told me" | No scene in the town spoke of teachers | The narrator lets somebody mention them on the first visit |
| F6 | by design, a pity | Burning oil on foes "weak to flame" did no damage | Tricks change what a foe can do and never hurt (D-254) | See the form |
| F22, F23 | narrator slip | "Two days ago" was yesterday, and the clock went back an hour between two scenes | Turns 56 and 60 | Give the narrator the last hour it told |
| F9 | pain point | A third affinity woke in one grey line; the story spoke of it a turn later | Turn 13's Ledger | A card of its own |
| F31 | pain point | A night slept in a written story's place gave no rest, and the page said so only when the tester tried to change an ability | Turn 82 | Say it before the night |
| F18, F15 | wording | The Water skills' cards could not be understood ("water that is with the foes"), nor what a "path" is | Two skills skipped "because of the reading" | Rewrite the two cards, and one plain line on paths |
| F2, F3, F19, F26 | wording | The same line twice on a card; the first roll's numbers still in the Ledger after a reroll; Presence 19 shown as −1 with no reason; a card to confirm what the scene had offered | Seen on the screens | One small fix each |
| F17 | narrator slip | Standing for turning down an offer nobody had made | Turn 34 | None yet, seen once |
| F7, F10 | by design | A friend's help or an ambush planned in words gave no plus in a fight | The ambush did stop the foes' first blows | None |

Seen again, as in two playtests before: **every foe turns out to be sad.** The tester asked for one real brute and didn't get one.

## What must not change

Silly ideas that count, failed rolls that make the best scenes, spells that are useful outside fights, and things typed on the first form that come back much later. "I would miss my bus stop for this."

`pantheon eval --db` on the save: 0 hidden lines copied, 0 calls dropped, 0 turns written by the engine; scenes a median of 463 words. From a move to the next thing on the page: a median of 30 s over 113 sends, the longest 57 s.

## What the narrators met

- After `session look` had described a rift's floor, a scene that stopped short of it could not be finished, and a second look didn't clear it. The turn had to be abandoned and played again (turn 4).
- A line that began "In somebody's pocket" was refused, because "In" counted as a first name. **Fixed on `main` since** (MF11.S13), checked.
- Limits on the words of a plan, a label or an offer show only when the call is refused.

## Not tested

Levels 8 to 10, the feat at Level 9, a loss or being downed, a character with a fighting trade, a Legendary Talent, the other unique Talents, and a real phone.

## For the next blind run

- Send the tester to the full form: the quick start picks the Talent and skills for them.
- Tools: `playtest-growth/tools/`. `bin/pools.py` prints mana and HP turn by turn and `bin/sums.py` the totals.

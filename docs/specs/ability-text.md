# Clearer rules text

- **Status:** Accepted (D-211, owner, 2026-12-24: "Make the keywords highlighted text I can select and read a s apopup and we are good to go on that"). Mock-up https://claude.ai/artifact/LMHdTTjqgxATgxxDSvogik (`mockups/ability-text.html`, version 2 with the popup). Nothing is built.
- **Asked** (owner, 2026-12-24): "Be clear. Use bullet points and just like make it easier to read and understand for all abilities". On version 1: "Better but still not perfectly clear [...] very strangely worded [...] Bring more clarity". Then: "do the same treatment of making things clearer to skills and everything as well" and "the party tricks talent wasn't clear on what it did. Do the clarity pass for everything similarly explained".
- **Reading (Assumed):** "everything" is all rules text the player sees: setup choices, Talents, skills, spells, professions, stats, affinities and paths, conditions, items, titles, classes, Oaths. Story prose stays as it is.

## The card

1. **Lead:** what it is for, one short line.
2. **Bullets:** one fact each, in the order it happens.
3. **Your roll decides:** a table of the four results, when the thing rolls. Equal results share a row.
4. **Rows:** Cost, You roll (the stat, on the affinity rules; MF20.S5, one fresh reader, nine questions, two sentences reworded), When, Can't use, Wait, Limit, Also (outside fights), what a higher Tier gives as totals. A row with nothing to say is left out.
5. **Keywords:** game words are highlighted in the text and open a popup (owner, 2026-12-24). No list of meanings on the card and no box above the choices.

### Keywords

- A keyword is a game word with a meaning: those of one card (Water, Chilled, Exhausted) and those nearly every card uses (Roll, Turn, Hits, Full HP, Full rest, Tier).
- The first use of each keyword in a card's bullets, table or rows is a button in the accent colour with a broken underline. A card marks it in its text as `[[id|words shown]]`, so plurals and other forms match. The bold lead is left plain. Later uses are plain text.
- A tap opens a popup (a modal sheet at the bottom of the screen) with the word and its meaning, one fact per bullet when there are several. Close, a tap outside, Escape or Android's Back shuts it, and focus returns to the word. Keywords inside a popup open their own meaning in the same popup.
- A tap on a keyword never picks the card or sends a move. So a card is no longer one big button, because a button can't hold buttons: it gets its own Choose button, and a tap anywhere else on the card still picks it.
- The tap area of a keyword reaches past its letters, as far as the line spacing allows; Close is at least 44 px high.
- Each meaning is written once, in `src/pantheon/ui/cli/glossary.py`, and sent with the cards that use it; numbers in it are the character's own.
- The mock-up shows the idea, not the exact build: its popup is centred, the card's name is the button, and it finds keywords by matching text (`explain` and `keywords` in `mockups/ability-text-table.html`).

| Where | Shows |
|---|---|
| Skill, discovery, lesson and Talent picks | The whole card |
| Professions (15) and other long lists | Name and lead; a tap opens the card |
| Skill list and stats on the Character tab | Lead (stats: the bar), cost, kind of move; a tap opens the card |
| A choice in a fight | Only what the move does now: the result table with HP worked out for these foes, and what it spends |

## Writing standard

- State the rule literally: who does what, when, and by how much. No story language, no figure of speech, no flavour line.
- **The check:** someone who has never played can say exactly what happens from the card alone. Each slice gives its new sentence patterns and hand-written cards to a fresh agent that has only the card text, with questions whose answers come from the engine. A wrong or "not settled" answer is a wording bug.
- One word for one thing: "attack" (never blow or strike), "block" (never guard or ward), "turn" (never exchange), "foe", "HP" (never hits, see "HP, not hits"), "move". "Can't attack", not "held".
- Name the actor: "the foe you choose", not "it", when two things could be meant.
- Give the character's own numbers ("you heal 5 HP"), rounded as the engine rounds, and the percent only where the HP is approximate.
- A bonus to a roll is what it adds to the modifier (D-259): "+2 to hit" for an attack, "gets +2" for any other roll. One step is 5 in the data. Where a bonus grows by less than a whole step, say each total ("+1 to hit with 1 or 2 water and +2 with 3"; `cards.adds_with`). A real chance of something happening stays a chance ("65 chances in 100").
- Say every result, a failure included, and what stays in force on a failure.
- Name a wait by turns: "If you use it on turn 1, you can use it again on turn 4."
- Growth is given as totals ("10 from Tier 5"), with what it applies to.
- Rules that hold for every attack stay off the card; the fight choice shows them when they matter.
- Name an affinity as the player knows it: Water, not tide.

Tested on the mock-up's cards: five fresh readers in turn, 10 to 13 questions each. The first found that "all the water comes back" and "1 comes back" contradict each other on one card. The last answered every rules question right but one it called not settled (whether Party Tricks uses the turn's move), since reworded.

## Where the words come from

Measured on `world/data` at b791dc5, skills not cut:

| | Count | Source |
|---|---|---|
| Skills whose effects are all rule kinds, or plain martial ones | 793 of 1,120 | Written from the rule data, one sentence pattern per effect kind |
| Skills with an `own` or `story` effect | 104 | By hand, numbers filled in from `params` |
| Skills with no effect row (122 are Shape, 87 Sense) | 223 | By hand from `fx`, cost and use from data |
| Affinity paths | 36 | By hand, numbers from `params` |
| Talents | 104, from 55 kinds | One pattern per kind (and per `once` act) in `talents.rule`, growth as totals from the growth table |
| Professions | 15 | One pattern from `crafts.yaml` (finds, hours, perk, recipes) and the yields in `rewards` |
| Stats | 5 | By hand, numbers from the state |
| Conditions, items | 19, 82 | Patterns from their fields |
| Titles, classes, evolutions, Oaths | 25, 25, 76, 7 | By hand from their rule text; hidden titles stay hidden (D-163) |

Today a skill pick is 185 characters at the median and 523 at most, in one paragraph; a profession pick says only "Gathering" or "Crafting". `fx`, shown on the skill list, is written by hand and has drifted: Mending Water says it ends "one condition", the engine ends a backlash cost.

## Slices

Most-seen text first. Each slice is live when it merges. A thing not yet rewritten keeps its old text.

- **S1 the card and the first choices:** the card as data (lead, bullets, rolls, rows, keywords) from one module beside `ui/cli/words.py`; the page draws it; highlighted keywords and their popup; all Talents, professions and stats. It adds no skill text, so it need not wait for MF4. It shares the setup screen with the slice that shows the character's rolls before the choices, so the second of the two to start takes the first's merge.
- **S2 skills from the rules:** a pattern for every effect kind and condition; skill picks, the skill list and fight choices. After MF4's builds merge, since those add skills and effect kinds. MF5's two-turn versions (D-210) use the same card, with a bullet for each turn.
- **S3 skills by hand:** affinities and the 36 paths, the 104 own and story skills, the 223 with no effect row, MF4's 30. Then `fx` is no longer shown.
- **S4 the rest:** conditions, items, titles, classes, evolutions, Oaths and the page's help text.

**Tests:** every row of a finished kind gives a card; no banned word in any; every number on a card comes from the engine's own values; each effect kind's sentence is checked against one fight played through the engine; a card with rolls names all four results; every keyword a card lists appears in its text; in the browser, a tap on a keyword opens its popup and picks nothing. The narrator's brief keeps its short `fx` line until S3 shows the new lead does as well.

## Found on the way

A foe held or frightened for 1 turn by an attack gains the player nothing: the success already stops its attack, and the hold ends with that turn. Of the 12 attack skills listed here at first, all played through the engine on 2026-12-24, five do nothing more than a plain attack: Static Dart, Seed Pod, Snarl, Death Rattle and Thunderclap Kick. MF7.S1 repairs them (D-216). The other seven stop the foe's next attack, because Uncommon and Rare skills hold a turn longer: Thunderjar, Heaven's Brand, Ball Lightning, Blood Lightning, Bloodroot, Bolas and Freeze Solid.

## S1 as built (2026-12-24)

- A card is data (`ui/cli/cards.py`): a lead, bullets, the roll table and rows of facts. The feed keeps it under `about`; the page draws any `about` with `about()`. A word is marked `[[id|words shown]]` where the text is written, never searched for afterwards.
- One meaning for each word (`ui/cli/glossary.py`), with the character's own numbers. The feed's `words` holds the meanings the shown cards need. A marked word with no meaning is an error, and a test fails on it.
- Every Talent kind has its own writer (`talent_cards.py`, `talent_cards_more.py`). A card reads the Talent's numbers at the character's Tier, then says the totals of the Tiers to come.
- `tests/test_rules_cards.py` holds the banned words and checks numbers against play. A new card goes through its `check_text`.
- Two fresh readers answered 38 rules questions from the Talent cards alone. One answer was wrong (whether Ember Thrift works on a foe that gives in); that card now says it, and what they called unclear was reworded.
- `talents.rule` keeps the old text for the narrator, the sheet and the Ledger.

## S2 as built (2026-12-24)

- `ui/cli/skill_cards.py` writes a skill's card from its form, cost and effect rows; `ui/cli/fight_cards.py` writes what a fight choice would do now, from the same functions that resolve the turn (`combat.foretell`). Shown at the picks (setup, rests, shards), in town lessons, the rolls, the skill list and the fight choices. A skill with no card keeps its old line. The narrator's brief is unchanged.
- Of 1,120 skills not cut, 771 have a card. `tests/test_skill_cards.py` plays them through the engine and compares hits, conditions, blocking and healing. Two fresh readers answered 46 questions on 40 skills and 6 fight choices; every rule answer was right, and what they left unsettled or read twice was reworded.

**What a new or changed skill needs** to get its card: nothing beyond its row in `skills.yaml` with its form, cost and effects. Then, only where the slice adds one of these (`test_skill_cards.py` fails until it is there):

- a new effect kind, or a new parameter that changes what a kind does: a sentence in `skill_cards.LINES`, filled from `params`, that says who, what, when and how much, and a played check in the test;
- a new condition, count or ground: its data row, which already writes its popup; a new game word: a row in `glossary.WORDS`;
- a new form: a card function beside `attack_card` and `block_card`;
- a move that takes more than one turn (D-210): a bullet for each turn in the card, and `foretell` for the first turn;
- an `own` effect: a row in `ui/cli/own_lines.py` (`OWN`, by what it `does`), or a whole card in the slice's `WRITTEN` (below). Without either the skill keeps its old line;
- a Sense or Shape skill, or a `story` effect: its words by id in `ui/cli/story_text.py` (`SAYS`). Nothing there may promise what no rule does (D-218).

A card by hand for a slice's own rules (MF7.S6, first used there): a function from `Use` to a card in that slice's module, listed in its `WRITTEN` (`ui/cli/adapted_cards_<slice>.py`) and added to `skill_cards.whole_cards()`, where `skill_card` looks first. `attack_card` and `block_card` take the rule's own lines and keep the rest from data.

**Left for S3 (349, all written since: "S3 as built"):** 210 Sense and Shape skills or skills with no form, 103 with an `own` or `story` effect, 17 of the paths and joined skills, and 19 whose text promises something no fight rule does: Slip the Knot, and `x_cutpurse_back_way`, `x_fistsworn_iron_body`, `x_gearwright_flash_powder`, `x_hearthwright_quick_fix`, `x_marshal_banner`, `x_marshal_rally_cry`, `x_riftwalker_doorway`, `x_sellsword_second_wind`, `x_spellblade_spell_parry`, `x_warden_taunt`, `y_feather_fall`, `y_mind_blank`, `y_soothe`, `y_suggestion`, `y_vigour`, `y_warm_blood`, `y_water_breathing`, `y_work_song`.

**Where the old text and the rule disagree** (the card follows the rule; no rule was changed):

- 43 skills say they stop the "next N blows"; the rule stops every attack for N turns.
- 10 skills put a 1-turn condition on a foe that ends before it matters: Kestrel Drop, Foreseen, Stormstride, Echo Palm, Portcullis, Maze, Ribcage, Crushing Embrace, Struck True and Tripwire. Repaired since on the affinity rules (D-216, "Ten more repairs"): it lasts through the foe's next turn, and the card says so.
- Skills that save you at 0 HP say they leave you with a share of your HP; the rule never gives back more than you had before the attack.
- `x_gearwright_flash_powder` says it blinds every foe; the rule is a plain attack.
- Mending Water says it ends one condition; the rule ends only Exhausted or Strained.

## S3 as built (2026-12-24)

- All of the 349 have a card but 8, all of them retired on the affinity rules (D-216). Static Dart, Snarl and Death Rattle got theirs at MF7's close-out. The affinity paths and the 30 rarer abilities have cards too.
- `ui/cli/story_text.py`: skills for outside a fight. `ui/cli/path_cards.py`: paths and joined skills, on the page's path picks. `ui/cli/own_lines.py`: one sentence for each `own` effect. `ui/cli/rare_cards.py`: the 30 rarer abilities, on offers and in the skill list. A new path or rarer ability needs its row there; `tests/test_hand_cards.py` fails without it and compares the numbers with the rules.
- **A fight choice shows the clear card for every skill that has one**, a `WRITTEN` one too: its bullets, and what each result does to the foes now. Two exceptions keep the old line: Swear an Oath, which needs a second pick, and a move that a rare foe's own rule changes. (The second ended with MF8.S6, D-223.)
- The cards say a percent of your full HP as HP. The card of Low Water and High Water now says when you gain and use up its water, which S2 left out.
- Three fresh readers answered 45 questions on a sample. The first two met about 24 cards; what they misread or found open was reworded, and the third answered 14 on the fixed text with every rule answer right.

**Where the old text and the rules disagree** (the card follows the rule; no rule was changed):

- 50 skills promised something no rule did. Settled since: "The 50 promises" below.
- Some skills name a bonus of their own; the rule gives +1 for each rank.

## The 50 promises (D-218, 2026-12-24)

No skill card says "Not in the game yet" any more. The 12 class cards still do ("S4 as built").

- **27 have a rule now**, on the affinity rules: `world/data/adapted/promises.yaml`, `engine/own/promises.py`, cards in `ui/cli/promise_cards.py`, fights in `docs/playtests/promises-2026-12-24.md`. Class characters keep the old rules, and their cards promise nothing more.
  - Ten Senses leave the turn's move, whatever the roll: Case the Mark, Flawfinder, Bloodsense, Feel the Charge, Measured Space, Quiet Word, Read the Omens, Searing Mark, True Name, Glimpse Ahead.
  - In a fight: Mark of Judgement, Flare, Hasten Rot, High Noon, Iron Body, Flash Powder, Second Wind.
  - Outside one, with no roll: five runes (edge, fire, frost, storm, ward), Hearthrest, Moss Bed, Freshen, Beast Shape. Bonded Beast brings a companion.
- **5 were kept already** by what they do for a companion (D-181), which no card said. Every skill with such a part now has a "With a companion" line: Pinned in Light, Orders, Rally Cry, Weak Point, Spotter.
- **18 lost the promise**, as a rule would add nothing worth playing: Truce, Patter, Elemental Shift, Old Counsel, Call Rain, Hot Meal, Quick Fix, Reforge, Banner, Resupply, Sermon, Masterwork, Watchful, Spell Parry, Stored Spell, Taunt, Wild Shift, Call the Pack.
- Pocket Embers no longer says that a companion can throw them: a throw on top of your move was far too strong when D-208 measured it. One Law keeps its rule, and its text now says that getting away costs nothing.

One fresh reader took the 27 cards; what it could read two ways was reworded.

## S4 as built (2026-12-24)

- Items, titles, conditions and Injuries are in `ui/cli/item_cards.py`, classes, evolved classes and class paths in `class_cards.py`, Oaths in `oath_cards.py`. Numbers come from the engine's rows, so a new item, title or evolved class needs no text. A new base class, class path or Oath needs its line in `_LEADS`, `_PATHS` or `_RULE`; a test fails without it.
- A foe's condition is one line in the fight panel, and its name opens the meaning. The fight panel says "Turn", not "Exchange".
- `class_catalogue` left the feed: the Codex holds the classes. The screen data grew by 7 to 14 kB (24 to 30 %) and takes the same time to write (13.5 ms against 12.8 ms, one run each of 20).
- `tests/test_rules_cards_s4.py` checks each class card's bonuses against `traits.bonuses` in seven fight situations, and used-up items against play. The deed in a title's lead is canon, so the banned words do not apply to it.
- Two fresh readers: the first answered 22 questions and found nine sentences to fix; the second answered 12 on the fixed text, all right.
- Left: the names of a foe's moves. Left alone: the terminal's and the Ledger's lines.

**Where the old text and the rules disagree.** The cards say what the engine does.

- Twelve base classes were promised something no rule runs (D-045): Oathknight, Spellblade, Wayfinder, Riftwalker, Arcanist, Cantor, Seer, Votary, Gravewalker, Greenwarden, Runesmith and Gearwright. Their cards show it under "Not in the game yet".
- Every Oath's new skills and new class at the later levels do nothing yet. The card says so once the level is reached.
- Hexer: canon says the foe gets -10 on its checks. In play your attacks on it get +2 to hit, and its attacks do less damage.
- Inquisitor: canon says "a foe you have studied". In play it is every attack on every foe from turn 2.
- Sellsword: only attacks count toward the bonus, or end it.
- `world/power_tiers.md` gives a bonus with a favoured god's affinities. No rule runs it, so no card says it.

## HP, not hits (MF9.S4, 2026-12-25)

The rules still count hits (D-222); a card says what they come to for this character: "The foe you choose loses 35 HP." No card writes the number itself.

- **How to write it:** a card's maker is a `Sized` (`ui/cli/cards.py`: a skill's `Use`, a path's `Of`, a Talent's `Held`, or a plain `Fighter`). `takes(n)` gives "35 HP", `more(n)` "35 more HP", `damage(n)` the bare number. All follow `engine/foe_hp.py`, so a change to the damage rule changes every card.
- **Which stat:** what the move itself does takes the stat rolled, which a fight choice knows; elsewhere it is the best stat, and the word's pop-up says so. What comes later (a turn's end, a trap, an answer to an attack) takes the best stat: pass `later=True`.
- **A foe's own size:** a foe made to attack another, or finished below some HP, uses `foes(n)`, sized for a foe of the character's Tier, followed by `ATTACKER` or `LIMIT`, which say that other Tiers differ.
- **Still counted in hits:** a companion's health. It is written with `companion_hits`, whose word opens what it means.
- "Good hit" stays the name of a Triumph or a Success. "Attack one foe and hit others too" stays: it is no amount.
- **The check:** `tests/test_cards_in_hp_d222.py` searches every skill, path, rarer ability, Talent, class, Oath and glossary card for a counted hit.
- One fresh reader had 17 cards and the pop-ups, and answered 7 questions on HP, all right. Three lines it could read two ways are fixed.

## What it can do (MF16.S3, D-251, 2026-12-26)

Each skill card on the affinity rules opens its facts with the row "What it can do": what the skill does to the world, then two to four things to try it on. "Freezes something shut: a blade in its sheath, a mouth, a wet gate before a chase."

- **It gives ideas and settles fit, not results.** The narrator uses it to judge whether a trick fits the skill (MF16.S1): a use that the line names or plainly covers is never a poor fit. So the line stays inside what the skill does. It never says that something always works, never gives knowledge that the skill doesn't give, and never helps somebody else if the skill helps only you. Where the limit isn't plain, it names it: "one person", "until you rest", "a small thing".
- **Form:** one sentence with a capital and one full stop, at most 125 characters, with no digit, no rules word (HP, foe, turn, roll, chance, damage) and none of the words that the writing standard bans. No two skills share a line. `tests/test_what_it_can_do_d251.py` checks all of it.
- **Where it goes:** `Skill.can`. The lines of today's skills are in `world/data/uses/`, a file for each affinity. A slice that gives a skill a new rule writes its line under `can:` in its own file in `world/data/adapted/`. A new affinity writes `can` on the skill's own row.
- **A slice of the 255 copies** also takes its skills off `tests/fixtures/skills_without_a_line.yaml`; the test fails until it has. The "Can really do" columns and the `also:` maps of the drafts in `docs/specs/varied-skills/` are drafts of these lines: bring them to the form above.
- **To read one:** `can_do(state, data, skill)` in `engine/traits.py`. It is empty for a skill with no line and on the class rules; then the card's own text counts.
- **Never in the turn's brief** (`docs/specs/faster-turns.md`). A test holds it to that.
- **No line:** the 30 rarer abilities of D-208 whose cards already say exactly what they do and refuse the rest, and skills invented in play.
- A fresh reader had 120 of the 579 cards and understood what the row is for. It named 25 lines that were unclear or said more than the skill does; all are rewritten, and the other 459 lines were read again for the same faults (two more changed). The reader took "When: In a fight" to forbid the uses that the line suggests outside one, so since MF16.S4 that row ends with: "To try another idea with it, in a fight or outside one, type it."

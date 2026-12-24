# Clearer ability descriptions

- **Status:** Proposed (D-211). Mock-up https://claude.ai/artifact/LMHdTTjqgxATgxxDSvogik (`mockups/ability-text.html`), form round `mockup-approval-ability-text-1`. Nothing is built.
- **Asked** (owner, 2026-12-24): "figure out a way to write abilities clearer. I got the release the tide ability and it is really difficult to read. Be clear. Use bullet points and just like make it easier to read and understand for all abilities" (spelling tidied).
- **Reading (Assumed):** "release the tide" is Recall the Tide or Release the Flood, so both are shown. "All abilities" is every skill, spell and Talent, everywhere the player reads one.

## The card

1. **Lead:** what it is for, 12 words or fewer.
2. **Bullets:** one fact each, most important first, five or six at most.
3. **Rows:** Cost, Use, Also (outside fights), Not when, Limit. A row with nothing to say is left out.
4. **How your <thing> works:** the affinity's own rule, in the same words on every skill of that path.

| Where | Shows |
|---|---|
| Skill, discovery, lesson and Talent picks | The whole card |
| Skill list on the Character tab | Lead, cost, kind of move; Full rules opens the card |
| A choice in a fight | Only what the move does now: a bullet for each result with the hits worked out, and what it spends |

## Writing standard

- Plain words: "turn", not "exchange". No "signature", no bare number in brackets, no form name (Ward, Bolt) without what it means.
- A game word is explained on the card that uses it (Held, Chilled, Backlash, Down).
- Say what a percent is of, and the most it can reach. Numbers are for the character as it is now (tier, rarity, insight).
- Say what happens on a failure if the ability still does something.
- Rules that hold for every attack stay off the card; the fight choice shows them when they matter.
- Name an affinity as the player knows it: Water, not tide.
- No flavour line on the card.

## Where the words come from

Measured on `world/data` at b791dc5, skills not cut:

| | Count | Source |
|---|---|---|
| Skills whose effects are all rule kinds, or plain martial ones | 793 of 1,120 | Written from the rule data, one sentence pattern per effect kind |
| Skills with an `own` or `story` effect | 104 | By hand, numbers filled in from `params` |
| Skills with no effect row (122 are Shape, 87 Sense) | 223 | By hand from `fx`, cost and use from data |
| Affinity paths | 36 | By hand, numbers from `params` |
| Talents | 104, from 55 kinds | One pattern per kind in `talents.rule` |

A pick today is 185 characters at the median and 523 at most, in one paragraph. `fx`, shown on the skill list, is written by hand and has drifted: Mending Water says it ends "one condition", the engine ends a backlash cost.

## Slices

They start after MF4's builds merge, since those add skills in the same files. MF5's two-turn versions (D-210) use the same card, with a bullet for each turn.

- **S1** the card as data (lead, bullets, rows, how) from one builder in `ui/cli/words.py` or a module beside it, read by the picks, the skill list and the fight choices; patterns for every effect kind, condition and Talent kind; the page. A skill not yet rewritten keeps its old text inside the new shape.
- **S2** the hand-written ones: 36 paths, 104 own and story skills, 223 with no effect row, and MF4's 30. Then `fx` is no longer shown.

**Tests:** every skill and Talent gives a card; no banned word in any; every number on a card comes from the engine's own values; each effect kind's sentence is checked against one fight played through the engine. The narrator's brief keeps its short `fx` line until S2 shows the new lead does as well.

## Found on the way

A foe held or frightened for 1 turn by an attack gains nothing from it: the success already stops its blow, and the hold ends with that turn (played through the engine with Static Dart). 12 attack skills have a 1-turn hold or fright at their base size: Static Dart, Thunderjar, Seed Pod, Snarl, Death Rattle, Heaven's Brand, Ball Lightning, Blood Lightning, Bloodroot, Bolas, Thunderclap Kick, Freeze Solid. Only Static Dart was played; some have a second effect. A rules fix of its own.

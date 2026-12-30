# First Tier playtest · Build 8

**Keep the current rules for now.** The second higher-tier foe is the clearest source of pressure. Test it with more developed characters before changing the encounter. The healer spent more turns recovering without gaining more wins. The results do not support a global healing change or an extra fee for basic practice.

[Read Wren’s illustrated playtest log](../playtests/first-tier-d283.md)

## Encounter composition

The six specialist builds from the [earlier study](rift-balance.md) fought at levels 8, 9 and 10 with allocated points, generated gear, rank-one kit skills and full resources. Each cell contains 300 fights, 50 seeds per build. The benchmark stops at Downed or fight closure. A seed pairs starting conditions, but changes in enemy count, order and moves can change how later rolls are consumed.

| Group, in encounter order | Level 8 wins | Level 9 wins | Level 10 wins | Mean HP lost across levels |
|---|---:|---:|---:|---:|
| Current 8 • Tier 2 standard, Tier 1 elite, Tier 1 minion | 201 | 228 | 236 | 57.9% |
| Remove only the minion | 229 | 248 | 260 | 51.7% |
| Also replace the elite with a Tier 1 standard | 271 | 284 | 287 | 35.4% |
| Current 9 and 10 • two Tier 2 standards | 131 | 168 | 180 | 74.4% |
| Current 8 in reverse order | 147 | 165 | 193 | 77.3% |

At level 9, removing the minion raised wins from 76.0% to 82.7%. With two standards, raising just the second from Tier 1 to Tier 2 cut wins from 94.7% to 56.0%. That last comparison holds both enemy count and threat category fixed. Across levels 9 and 10 the current pair gave the six specialists between 27 and 81 wins per 100. The weaker pair gave them 88 to 100. Changing the pair globally could leave several builds with little challenge.

Against the reversed group, the specialists won 505 of 900 fights under normal targeting. Prioritizing the higher-tier foe, then the elite, lifted this to 596. In the original order both policies won 665. Targeting recovered 91 of the 160 lost wins. Remaining differences may reflect enemy action order, random draws or abilities that select their own targets. None of the 4,800 composition and healing runs ended in one exchange.

## Field Healer

Both policies retained Steady Healing. The alternate policy omitted Cleansing Heal. Each row covers 150 fights with the same seeds and levels.

| Group | Cleansing Heal | Wins | Mean HP restored | Mean exchanges | Mean mana left |
|---|---|---:|---:|---:|---:|
| 8 | Available | 96 | 73.5 | 9.66 | 28.5 |
| 8 | Skipped | 100 | 55.4 | 8.89 | 34.2 |
| 9 | Available | 37 | 58.5 | 7.55 | 38.8 |
| 9 | Skipped | 39 | 33.9 | 6.84 | 50.4 |

Across 300 pairs, 12 wins depended on keeping the heal and 18 on skipping it. In 270 the winner stayed the same. This small net difference gives little reason to remove the skill. Test fights with backlash to cleanse before deciding whether the skill needs a change.

## One developed character

Wren reached level 9 through class progression, training and scripted milestone awards. She kept her equipment and skills. No gear was added for this comparison. Against the same 100 field seeds she won 47 fights against group 8 and 31 against group 9 using plain attacks. With Shoulder In when affordable and legal, she won 77 and 66. Both policies guarded against a heavy intent from their target.

At the first Trial, 200 seeds per approach started from the same level 10 checkpoint. No previous Setback carried into these tests.

| Approach | Ascend | Setback | Breaking |
|---|---:|---:|---:|
| Scene, highest eligible stat | 110 | 42 | 48 |
| Guard heavy attacks, otherwise strike | 79 | 40 | 81 |
| Same, using Shoulder In when available | 147 | 31 | 22 |

A trained attack moved the fight pass rate from 39.5% to 73.5%. The scene route passed 55%. These are three policies for one character. The skill, stat investment and equipment matter. No general change to Trial odds follows from this sample.

## Training and money

Wren's work covered lodging at Tier 1 and left 1,322 copper at Tier 2. In separate Tier 1 affinity fixtures a common teacher charged 1,400 copper for seven days. The engine refused purses of 1,200 and 1,399 without spending anything. A purse of 1,400 finished empty and 5,000 finished at 3,600. Those weeks also included work. A new basic practice fee would take savings from a character whose work just covers lodging. The rehearsal does not establish typical campaign income from treasure, contracts or trading.

## Reproduction

From the repository root with the project environment active, run the following commands.

```sh
PYTHONPATH=. python scripts/rift_tactics.py --study composition --runs 50 > /tmp/composition.csv
PYTHONPATH=. python scripts/rift_tactics.py --study targeting --runs 50 > /tmp/targeting.csv
python -m scripts.tier_playtest
```

The first two commands cover 4,800 and 1,800 fights. The last replays the journey, 600 Trial attempts, 400 field fights and four teacher balances. All are isolated from campaign files. The journey and its Trial and field branches check reconstructed state against recorded events. These are engine exercises with scripted decisions, not a live narrated campaign.

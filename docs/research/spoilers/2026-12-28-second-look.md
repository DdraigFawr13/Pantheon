# 2026-12-28 A second look: the evidence (MF11.S18), KEPT FROM THE OWNER

The report without spoilers: `docs/playtests/2026-12-28-second-look.md`. Saves, scenes, player lines, briefs and bench rows: project files, `playtest-villain/second-look/`. Stories as of commit 6fec91e, rules 2026.12.237, before MF11.S16.

## Games

Each is a fork of one of MF11.S14's saves (letters as in `2026-12-28-villain-rift-playtest.md`) with new dice.

| Game | From | Turns | Steps and end | XP at the end |
|---|---|---|---|---|
| `lost` | K at 130, already down | 131 to 143 | killed by Rollo on the road, Reckoning 1 at 133 (1,435 XP); would not go again: `lr_offer`, `lr_ledge`, `lr_rollo` failed; `toast` at 142, told at 143 | 69 |
| `partner` | K at 125 | 126 to 132 | backed his story in the Lantern, `deal`; `partner` | 161 |
| `square` | K at 125 | 126 to 138 | aimed at `square`; beat Rollo at the shaft and spared him, `felled` | 403, Level 8 |
| `summer` | D at 128 | 129 to 136 | last pass; the Great Kite and one line, Nora told nothing; `summer` | 403, a lens |
| `kites` | C at 92 | 93 to 96 | walked out and left them to it; `kites` | 69 |
| `road` | E at 50 | 51 to 54 | everybody up the steps, Dilly not named; `road` | 161 |
| `fold` | D at 121, 73 of 130 HP | 122 to 128 | killed the long thing at 2 HP, went down, Dilly and Nora took hold of her; left at 33 HP in the middle of the fight, story not ended | |
| `fold2` | D at 121, other dice | 122 to 134 | killed by the long thing, Reckoning 1 at 128 (759 XP); walked back in, Dilly remembered her and told what happened; `stop`, then left; `last_kites` at 133 | 69 |

Endings told by a narrator so far: all nine of the rift (`sisters`, `road_told`, `evening`, `supper` in S14; `summer`, `road`, `last_kites`, `kites` here; `dark` in S9c). Of the villain's twelve: `early_true`, `felled`, `partner`, `toast`, and the statue in S8c.

## What the lost fights showed

- **`lost`:** the two on the ledge, Davy and Peg, are gone when the others get there. The wake is for them, and Rollo comes in and mourns them. The player lets it be, and he "would never pay for any of it now". Hanne: "You didn't say anything for me, either. I minded that. I'd still sooner have you here than not."
- **`fold2`:** Dilly: "You died, that's what happened. Nora saw it." A death in there counts as a pass lived through, and only Dilly knows. It suits the story better than anything written for it.
- **`fold`:** holding hands saves the character though the fight still runs. The long thing passes by whoever holds on, as written.

## Findings

1. **The fight and the hour.** `story_loop.lines` writes "after this scene it is over, and the hours begin again" whenever `loop.left` is 1, but a turn with a fight isn't counted (`_count`). Both `fold` narrators saw the line turn after turn and ignored it. Say that the hour waits while the fight runs.
2. **After a Reckoning** the brief gives neither the time that passed nor the hour. `lost`: the date went from 10 to 11 Seedtide. `fold2`: from the last light to five in the afternoon, and Hester was made to explain it.
3. **`partner`'s card:** "he pays you your third to the last coin". In 131 he counts out a heap of coins, and the purse did not change.
4. **`lr_offer`'s failed rumour** says "six people". In `lost` two went down. The narrator had bent that, and the step's own brief says six, so this one is small.
5. **`square` could not be reached after the shaft fight.** Rollo beaten alive closes the last step as `fight`, though the player then walked into the Lantern with Hanne, just as `square` asks. Hanne did speak there, and the scene was among the best of the eight. Leave it.
6. **Mended by S16:** `road` 53, `travel_to` refused in the last scene of the rift.
7. **Small:** "wind it up" did not close the ledge step until the turn after (`partner`); the clock said six in the morning in an evening scene (`partner`); the leaving card came up in `lost`, was not answered, and did no harm.

## The odd case

From `fold` at turn 124, with the long thing dead and two lengths alive, a character who then dies gets `story_foes_fell`, `ko_dusk` by `fight` and `passes_done`, as after a win. That is D-264 "S9c assumed" (g). No narrator has told it.

## The fight

Groups: Level 6 one of Tier 2 and one standard; Level 7 the same and a minion; Level 8 one of Tier 2, one elite, one minion; Levels 9 and 10 two of Tier 2; Level 11 one elite and one standard of Tier 2 and two minions. MF20.S1's company does not touch a story's own foes. What it changed here is Open a Portal: for `growth` (MF18.S9's tester) at Level 6, 97 wins of 100 for 38 % of the HP became 86 for 55 % (300 fights each).

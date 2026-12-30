# Fighting alongside the other survivor

A companion who trusts you at the start of a fight gains **Combine** for that fight. You can change orders with your next move. The order stays in place until changed or combat ends. Trust never accepts an invitation for you.

| Pair | Separate choices | Combine |
|---|---|---|
| Stone and Life | Intercept a blow or spend the exchange mending wounds. An ordinary strike remains available. | Risk taking a blow while healing. Both the interception chance and healing amount are halved. |
| Wind and Growth | Direct a gust at your target or bind wounds with living fibres. | Mend while aiming a gust with half the base hit chance. No interception. |
| Iron and Light | Guard someone with iron or focus on a flash of light. | Attack from behind the guard. Halve both the base hit chance and the chance of intercepting a blow. |

### A moment at the table

> The first sling stone struck Sorrel square on the shield. A chip of slate spun past your ear.
>
> “Give me your hand,” she said.
>
> You’d been squeezing the spear so hard you hadn’t noticed the blood creeping down the shaft. Sorrel tucked the shield against her shoulder and caught your wrist with her free hand. The cut began to close, slowly this time.
>
> Across the yard, the slinger was already fishing another stone out of his pouch. With the shield tipped like that, he had a clear shot at your legs.

This illustrative scene assumes that the earlier interception and partial healing succeeded. It leaves the next move open. Describe what the engine actually resolves.

### Controlled trial

Run `.venv/bin/python -m scripts.companion_trials` from the project root. The script uses a disposable starting Conjuring and Arcane character, fixes the relationship at Trusted and varies the companion's pair. Each row uses seeds 1 through 25. The player repeatedly makes a basic attack against the first standing enemy. Each order stays on for the entire fight.

One encounter starts with a standard enemy. The mixed encounter starts with a standard enemy and a minion. Existing party scaling strengthens the lone enemy and adds another minion to the group. All 650 fights replayed to their final state. None ended on the first exchange. This sample does not measure how a live GM chooses encounters.

| Mixed encounter | Order | Wins / 25 | Mean exchanges | Mean wounds remaining | Mean companion hits taken |
|---|---|---:|---:|---:|---:|
| Stone and Life | Cover | 24 | 4.28 | 19.52 | 2.36 |
| Stone and Life | Mend | 24 | 4.32 | 6.84 | 1.16 |
| Stone and Life | Strike | 25 | 2.88 | 14.68 | 1.08 |
| Stone and Life | Combine | 24 | 4.32 | 12.08 | 1.56 |
| Wind and Growth | Strike | 25 | 2.48 | 17.60 | 0 |
| Wind and Growth | Combine | 25 | 3.12 | 9.08 | 0 |
| Iron and Light | Guard | 24 | 4.32 | 16.40 | 3.32 |
| Iron and Light | Strike | 25 | 2.48 | 17.60 | 0 |
| Iron and Light | Combine | 25 | 3.12 | 16.92 | 1.40 |
| All three | Hold back | 24 | 4.28 | 31.16 | 0 |

The biggest choice for Stone and Life is whether the next attack could drop someone before healing lands. Full healing left fewer wounds on average. A well-timed interception may be worth the extra risk to the companion. Iron and Light showed a small benefit from combining against the group. Against a lone opponent it left more wounds than either single duty. Watch that pair before increasing its power.

Wounds use the final injury counter. Subtracting final HP from starting HP gave misleading negative values when maximum HP rose. Output columns are pair, encounter, order, victories, player downs, first-exchange endings, mean exchanges, mean wounds and mean hits taken by the ally.

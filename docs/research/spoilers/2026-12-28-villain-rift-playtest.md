# SPOILERS: the villain's story and the strange rift played blind (MF11.S14, 2026-12-28)

**Kept from the owner (D-234, D-264).** Morgan: please don't read on. The report without spoilers is `docs/playtests/2026-12-28-blind-villain-rift.md`.

A and K are Wren Tallow (forked at turn 50, Level 5; K from A at 123), B, E and H Bram (B at 47, E at 42, H from E at 46), C, D, F, G, I and J Ilse Marrow (C at 77, D at 111, G and J from C at 89, F and I from D at 122 and 117). Saves, screens, raw notes: project files, `playtest-villain/`. K had `apart_turns: 2` and `back_turns: 1`; C, D, E, F, G, H, I and J `gap_turns: 3`.

## The rift (`kites_over_tillowby`)

| Run | Turns | Passes | Steps | Ending |
|---|---|---|---|---|
| A | 96 to 106 | 1 | `together`, `tell`; first plan failed on a 1 (Nora saw the twine), saved by Dilly shouting "Coming!" | `sisters` |
| C | 86 to 103 | 2 | `try`, `together`, `tell` | `sisters` |
| D | 114 to 135 | 3 | `please`, `together`, `tell` | `sisters` |
| E | 45 to 55 | 1 | `out`, `tell`, then the long thing killed | `road_told` |
| F | from 122, ended 127 | last | `stop`, `rest` (Dilly was told it is all right to stop) | `evening` |
| G | from 89, ended 103 | 2 | bets on what comes again, a song about a bishop, the sisters made to dance | `sisters` |
| H | from 46, ended 56 | 1 | the fight; Dilly never named | `supper` |
| I | from 117, let go 121 | 1 | "I'm not coming back" | let go |
| J | from 89, ended 103 | 2 | sewed the whole first day; `try`, `together`, `keep` | `supper` |

MF18.S9's tester played it too: turns 69 to 82, `sisters`, the long thing killed for 0 HP.

- **Granny is Dilly** was guessed within 2 to 5 turns by nearly everybody: the bench, the hands, "everybody calls me Granny". H found it too loud.
- **No pass was stuck,** so no nudge. J did nothing at all in the first pass, and the dusk itself gave two truths, `turns` and `alone`. A player has to miss the dusk to be stuck.
- **`out`:** the narrator had Dilly say "that's the end of Kite Day" as they left (E51), and the tester did not take it in. The village sinks though the thing was killed two turns later. The brief for `out` should have Dilly say it plainly before anybody is on the steps.
- **`start_fight` was refused at five o'clock** (H50): "long thing does not come before the evening". The brief had not said so, and the narrator had offered to stand guard.
- **The end scene's rest:** A108, C104, E56, G104, H57, J104.
- **`find_truth` `dilly` renames Granny in the same batch,** so `remember_deed` and `suggest_actions` for "Granny" are refused (A, C, D, G, J). `register_hook` for a promise made in there is refused, and the brief does not say so (A, D, F, G, J).
- **Pages with nothing to tap:** C97, C98, D119, D130, E47, E48, E50, G96, G103, J99, J100. In each, one row of `odds_shown.seen` is 100. The people of Tillowby are Tier 0 (+4), so it shows up there; it could happen anywhere.

## The villain (`luckiest_man`)

| Run | First meeting | Second | Third | Ending |
|---|---|---|---|---|
| A | 66 to 70, `somebody` | 111 to 121, `lr_toast` failed on a 1, `warn` | never, by 167 | none |
| B | 55 to 63, `ask` | 91 to 100, `claim`, attacked and killed him at the wake | dropped; `lr_after` `tell` | `early_true`, 105 |
| K | A's | A's | 124 to 134, killed him on the road, `stop` | `felled` |

- **All three truths by turn 72 (A) and 77 (B),** before the second meeting. That is allowed (assumption 1 of S8c). So the second meeting is not a reveal: the player knows and the town doesn't, and both testers loved that.
- **A brought his last crew back alive to their own wake,** under the onions, and he took the credit. The story knows nothing of a crew saved between meetings 1 and 2; the narrator bent the wake.
- **A drove him off,** then Colm, Crewe and the closed pages took over: the narrator's own plot, 45 turns, "the best story in the game". `meetings[1].when` is `town == "cinder_ford"`.
- **K's fight:** 60, guard, 116 (Set the Hour), then 74 to 2 HP in one exchange, a failure, down at 130, two Last Breaths, healed by Nessa (one of the six) at 132, won at 134. His hour stood at 2 from 129 to 133.
- **B told the whole inn about the rope** at turn 77 and chased him; he turned up at the wake by himself in the second meeting. "It makes the lost chase good again."
- **Gorse alone** (105 HP, elite) fell to one Break Guard (B).

### Where the card and the scene disagree

| Run | The card | The play |
|---|---|---|
| K135 | "You kept Rollo Hathersage's new crew from ever leaving town" (`after` of `stop`) | They were at a salt halt four hours down the road |
| B106 | "You brought Hanne Brook to the burial" (`after` of `tell`) | She came by herself, "and that was the point". Nothing on killing him while he was down |
| F129 | "You made the old woman on the bench give up turning the day back" (`after` of `stop`) | "I've wanted it for years." It also says the same as the next line, and not by her name |
| E56 | Nothing on the fight | The long thing was killed after everybody was out |

- **The rumour:** "Alfie Marrable ... is still thinking about it" (A133, K124), row 1 of the third meeting's `meanwhile`, after he had said no to Rollo's face and signed with Wren.
- **The rival's rumour:** Sorrel "sold a haul from the Stair this week" (A), all week in Wren's boat.

## The goose

B, 80 to 86: `rights_of_a_goose`, no deal, read the judge's letters out himself, `named`. The card says "Haverstoke has a new barn" on the afternoon he promised one.

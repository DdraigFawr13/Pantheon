# Playtest 2026-12-01: a god notices you (Oath S2, D-059, D-066)

Scripted check, not the owner's play. Narrator: this Claude Code session through `pantheon session` on a scratch save (seed 42). Player choices and prose were scripted. Character: Bryn, Stonekin, Shrine-sweeper, Sellsword, Smith.

## Findings

- Notice works from play: Ironmarch +5 for hauling a carter out (Kaul +2 through A9, "a deed for ironmarch, one of its peoples"), Kaul +15 for holding the gate a night, then Kaul +5 to 22 on the second night. That deed printed "Kaul has noticed you. Kaul offers the Held Line", and the menu gave the answer-by date (30 days on) and three choices: `session swear held_line weapon`, `session swear held_line shield`, `session refuse held_line`.
- `session swear held_line shield` swore the main Oath, equipped Kaul's Shield and drew the rival hook (Maru-Ghen on this seed). The sheet reads "Oaths: Held Line (Kaul, Sworn, main): Kaul's Shield: blows 10 points softer, bound to your Oath, never sold or dropped".
- `test_burden` with kept false (Bryn left her post to pull the shrine-keeper out of a fire) printed the Breach, Standing with Kaul -20 to +2, and the atonement petition. The sheet then tags the Oath "suspended".
- Fixed during this run (first pass found them): the Oath Ledger lines showed ids ("kaul offers the held_line"); the menu showed the old `session choose offer` command; the sheet cut the Oath line off at the panel edge; engine hooks read "(day 0)" and now carry the date; the narrator's `send_petition atones` after a Breach was refused because the Breach already opens the atonement, so the tool hint and prompt now say `atones` is only for a new task after one lapsed.
- Left as is: item lines from swearing read "+1 kauls shield" and "Equipped: kauls shield (armour)", the existing item-line style; the atonement hook's due text says "before the deadline" without the date (the deadline is 90 days, kept on the hook).

## Turn 4 (the notice)

**Player:** I go back to the gate the next night when Orrin asks for volunteers.

Orrin asked for volunteers the next evening, and Bryn stepped forward before she had decided to.

The second night was quieter. One pale thing came up an hour before dawn, alone and hungry. It went for the gap the runaway soldier had left the night before. Bryn was already standing in it. She took the blow on the beam and kept her ground until two soldiers came at it from the side.

When it was over, Orrin made a mark on a wax tablet and showed it to her. Two nights, the left post, held as ordered.

*She keeps a ledger too. Everyone in this town keeps a ledger.*

Then her own Ledger stirred. A line wrote itself under her name in a hand that was not hers: heavy, square, like letters struck into iron.

Bryn stood very still on the wet stones. Somewhere far off, something that did not sleep had noticed a woman who would not leave her post.

```
  Standing with kaul: +5, now +22 (held the gate a second night as ordered)
  Kaul has noticed you. Kaul offers the Held Line
An Oath is offered. Answer by 1 Greenmonth 1,140 AS, or it lapses (held_line).
  1. Swear the Held Line to Kaul, and take the blade (`session swear held_line weapon`)
  2. Swear the Held Line to Kaul, and take the shield (`session swear held_line shield`)
  3. Refuse the Held Line (`session refuse held_line`)
```

## Swearing

```
$ session swear held_line shield
  Sworn: the Held Line to Kaul, your main Oath
  Gift: Forged boon
  Consequence noted: A rival who survived the fall has caught Maru-Ghen's eye (1 Seedtide 1,140 AS)
```

## Turn 5 (the Breach)

**Player:** Orrin posts me at the gate again, but the shrine-keeper's boy runs up shouting that the shrine is on fire. I leave the gate and run to the shrine.

Bryn left the post. She ran. She got the keeper out through the back window, coughing and furious and alive. When she turned back toward the mill, the shield on her arm had gone cold and dull as river stone. In her Ledger, the heavy square line under her name had a crack running through it.

```
  Breach: you broke the Held Line. Its gifts are suspended
  Standing with kaul: -20, now +2 (broke the Held Line: left her post at the mill gate unordered ...)
  Consequence noted: Atone to Kaul for the Held Line (1 Seedtide 1,140 AS)
```

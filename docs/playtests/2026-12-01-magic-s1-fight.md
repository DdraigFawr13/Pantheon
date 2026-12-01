# Magic S1: a scripted fight with the starter skills (2026-12-01)

Engine only (no narrator): a new Saltborn Elementalist, seed 11, given Chain Lightning, Tideward, Binding Thread and Mending Tide, fights an Ash Hound and a Grey Wolf (Tier 1, standard). Every roll is the seeded dice, not forced. The narrator-facing change in S1 is the `cast` move and the foe lines that show conditions; a narrated playtest comes after S3 (spec, Verification).

What it shows: the class offers Tideward and Mending Tide at Level 1; Chain Lightning on a Triumph reaches the second foe and holds its target (Storm); Tideward adds 10 % to a costly guard (60 %); Binding Thread holds the Grey Wolf so it cannot strike; Mending Tide heals 10 % of max HP while the Hound still strikes; the hold ends after one foe action and the replay of the events gives the same state.

```text
offered at level 1: [['tideward', 'mending_tide']]
True
>> attack chain_lightning True Ash Hound takes no hit and has 2 left. Blows land for 15 HP, leaving 35. Ash Hound now shows a guarded stance; Grey Wolf now shows a guarded stance. Show this at the end of the scene.
>> guard tideward True The guard stops 60 percent of what comes. No blow lands. Ash Hound now shows a guarded stance; Grey Wolf now shows a plain strike. Show this at the end of the scene.
>> cast binding_thread True Grey Wolf is held. Grey Wolf is held and cannot strike. No blow lands. Ash Hound now shows a plain strike; Grey Wolf now shows a plain strike. Show this at the end of the scene.
>> cast mending_tide True Mending Tide restores 5 HP. Blows land for 15 HP, leaving 25. Ash Hound now shows a plain strike; Grey Wolf now shows a guarded stance. Show this at the end of the scene.
>> attack chain_lightning True Grey Wolf takes 1 hit and has 1 left. Ash Hound takes 1 hit from Chain Lightning and has 1 left. Grey Wolf is held. Blows land for 8 HP, leaving 17. Ash Hound now shows a plain strike; Grey Wolf now shows a plain strike. Show this at the end of the scene.
   [bold]A fight begins:[/bold] Ash Hound, Grey Wolf
   chain_lightning: -8 mana
   Intellect check, Dagger +5: 69% chance, rolled 91: failure
   -15 HP (blows in the exchange)
   tideward: -5 mana
   Resolve check: 63% chance, rolled 70: success at cost
   Tideward blocks 60%
   binding_thread: -5 mana
   Intellect check: 64% chance, rolled 51: success
   Grey Wolf is held (1 exchange)
   Grey Wolf is no longer held
   mending_tide: -5 mana
   Intellect check: 64% chance, rolled 8: triumph
   +5 HP (Mending Tide)
   -15 HP (blows in the exchange)
   chain_lightning: -8 mana
   Intellect check, Dagger +5: 69% chance, rolled 18: triumph
   Grey Wolf takes 1 hit
   Ash Hound takes 1 hit
   Chain Lightning arcs on to 1 more foe
   Grey Wolf is held (1 exchange)
   -8 HP (blows in the exchange)
   Grey Wolf is no longer held
replay ok; hp 17 / 50 mana 54
```

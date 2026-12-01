# Magic S3: scripted fights with elements and conditions (2026-12-01)

Engine only (no narrator): a new Saltborn Elementalist attuned to Frost, given Rime Dart, Ember Brand and Spark Bolt, fights a Salamander (Tier 1 elite, affinity flame) and an Ash Hound (Tier 1 standard). Every roll is the seeded dice, not forced; the moves follow one fixed plan (Rime Dart and Spark Bolt at the Salamander, Ember Brand at the Hound). Built on the recommended answers of the owner's slice 3 form (D-077): a hit's hold lasts 2 exchanges, burning 1.

What it shows. Seed 13: a Triumph Rime Dart does 2 hits (weak to frost) and holds the Salamander, which cannot strike next exchange; Spark Bolt on the held Salamander conducts. Seed 12: Ember Brand on the Salamander is resisted (1 hit) and burns it for its last hit. Seed 11: Ember Brand burns the Hound down at the exchange's end, and the summary says so. Every replay gives the same state.

Found while running it: the summary did not say when burning felled a foe, so the narrator could not know; fixed (`<foe> burns and is down.`). Not this slice: one early fight still gives 1,059 XP and three levels (HANDOFF Next, foe XP).

## Seed 13

```text
True 
>> rime_dart f1 True Salamander takes 2 hits (weak to frost) and has 1 left. Salamander is held. Blows land for 9 HP, leaving 49. Salamander now shows a guarded stance; Ash Hound now shows a plain strike. Show this at the end of the scene.
>> spark_bolt f1 True Salamander is down. Blows land for 9 HP, leaving 40. Ash Hound now shows a heavy blow, plain to see. Show this at the end of the scene.
>> ember_brand f2 True Ash Hound takes 1 hit and has 1 left. Blows land for 18 HP, leaving 22. Ash Hound now shows a plain strike. Show this at the end of the scene.
>> rime_dart f2 True Ash Hound is down. Blows land for 9 HP, leaving 13. The fight is over.
   [bold]A fight begins:[/bold] Salamander (Flame), Ash Hound
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 54% chance, rolled 15: triumph
   Salamander takes 2 hits (weak to frost)
   Salamander is held (2 exchanges)
   -9 HP (blows in the exchange)
   spark_bolt: -5 mana
   Intellect check, Dagger +5: 49% chance, rolled 36: success
   Salamander takes 1 hit (conduct)
   -9 HP (blows in the exchange)
   ember_brand: -5 mana
   Intellect check, Dagger +5: 69% chance, rolled 76: success at cost
   Ash Hound takes 1 hit
   -18 HP (blows in the exchange)
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 74% chance, rolled 81: success at cost
   Ash Hound takes 1 hit
   -9 HP (blows in the exchange)
   +1059 XP (brought down Salamander, Ash Hound)
   [bold]Level 2![/bold] intellect +2, vigor +1
   [bold]Level 3![/bold] intellect +2, vigor +1
   [bold]Level 4![/bold] intellect +2, vigor +1
   [bold]Loot[/bold] from Salamander's remains:
   Shard: shadow (common)
   +4 sp 3 cp (Salamander's remains)
   [bold]Loot[/bold] from Ash Hound's remains:
   +1 healing tonic (Ash Hound's remains)
   [bold]The fight ends:[/bold] no foe is left standing
replay ok ; hp 49 / 94 mana 90
```

## Seed 12

```text
True 
>> rime_dart f1 True Salamander takes no hit and has 3 left. No blow lands. Salamander now shows a plain strike; Ash Hound now shows a plain strike. Show this at the end of the scene.
>> spark_bolt f1 True Salamander takes 1 hit and has 2 left. Blows land for 18 HP, leaving 40. Salamander now shows a heavy blow, plain to see; Ash Hound now shows a heavy blow, plain to see. Show this at the end of the scene.
>> ember_brand f2 True Ash Hound is down. Blows land for 18 HP, leaving 22. Salamander now shows a guarded stance. Show this at the end of the scene.
>> rime_dart f1 True Salamander takes no hit and has 2 left. No blow lands. Salamander now shows a heavy blow, plain to see. Show this at the end of the scene.
>> ember_brand f1 True Salamander takes 1 hit (resists flame) and has 1 left. Salamander is burning. No blow lands. Salamander burns and is down. The fight is over.
   [bold]A fight begins:[/bold] Salamander (Flame), Ash Hound
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 54% chance, rolled 82: failure
   spark_bolt: -5 mana
   Intellect check, Dagger +5: 49% chance, rolled 58: success at cost
   Salamander takes 1 hit
   -18 HP (blows in the exchange)
   ember_brand: -5 mana
   Intellect check, Dagger +5: 69% chance, rolled 35: triumph
   Ash Hound takes 2 hits
   -18 HP (blows in the exchange)
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 54% chance, rolled 81: failure
   ember_brand: -5 mana
   Intellect check, Dagger +5: 49% chance, rolled 25: success
   Salamander takes 1 hit (resists flame)
   Salamander is burning (1 exchange)
   Salamander takes 1 hit (burning)
   +1059 XP (brought down Salamander, Ash Hound)
   [bold]Level 2![/bold] intellect +2, vigor +1
   [bold]Level 3![/bold] intellect +2, vigor +1
   [bold]Level 4![/bold] intellect +2, vigor +1
   [bold]Loot[/bold] from Salamander's remains:
   +1 healing tonic (Salamander's remains)
   +12 sp (Salamander's remains)
   [bold]Loot[/bold] from Ash Hound's remains:
   Shard: song (common)
   [bold]The fight ends:[/bold] no foe is left standing
replay ok ; hp 58 / 94 mana 89
```

## Seed 11

```text
True 
>> rime_dart f1 True Salamander takes no hit and has 3 left. Blows land for 18 HP, leaving 40. Salamander now shows a guarded stance; Ash Hound now shows a guarded stance. Show this at the end of the scene.
>> spark_bolt f1 True Salamander takes no hit and has 3 left. No blow lands. Salamander now shows a guarded stance; Ash Hound now shows a plain strike. Show this at the end of the scene.
>> ember_brand f2 True Ash Hound takes 1 hit and has 1 left. Ash Hound is burning. No blow lands. Ash Hound burns and is down. Salamander now shows a plain strike. Show this at the end of the scene.
>> rime_dart f1 True Salamander is down. No blow lands. The fight is over.
   [bold]A fight begins:[/bold] Salamander (Flame), Ash Hound
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 54% chance, rolled 91: failure
   -18 HP (blows in the exchange)
   spark_bolt: -5 mana
   Intellect check, Dagger +5: 49% chance, rolled 70: failure
   ember_brand: -5 mana
   Intellect check, Dagger +5: 69% chance, rolled 51: success
   Ash Hound takes 1 hit
   Ash Hound is burning (1 exchange)
   Ash Hound takes 1 hit (burning)
   rime_dart: -4 mana
   Intellect check, Dagger +5, Attuned +5: 54% chance, rolled 8: triumph
   Salamander takes 3 hits (weak to frost)
   +1059 XP (brought down Salamander, Ash Hound)
   [bold]Level 2![/bold] intellect +2, vigor +1
   [bold]Level 3![/bold] intellect +2, vigor +1
   [bold]Level 4![/bold] intellect +2, vigor +1
   [bold]Loot[/bold] from Salamander's remains:
   +10 sp 6 cp (Salamander's remains)
   +13 sp (Salamander's remains)
   [bold]Loot[/bold] from Ash Hound's remains:
   +1 healing tonic (Ash Hound's remains)
   [bold]The fight ends:[/bold] no foe is left standing
replay ok ; hp 76 / 94 mana 90
```


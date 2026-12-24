# A short scene with a spell cast over two turns

Played 2026-12-24 for MF5.S2 (D-210), on this branch (main e5d75bf plus this change): the new scene `casting`, five turns, narrated by a fresh agent (Opus 5.6) and read by a fresh judge that saw only the scene. About 2.5 minutes and 223,000 tokens to narrate, 89,000 to judge. No other scene was played.

- **The caster is hit while casting, and the spell lives.** Hild begins Mass Slumber; two plain attacks take 8 HP at half strength; she holds it behind a guard; the finishing roll fails and two more attacks take 15 HP; the player then stabs instead, and the spell is dropped with half its mana back. The narrator told each of these as the engine decided it.
- **Not seen in this play: the spell landing.** It lands in the first two plays below. A heavy attack that breaks the spell was not seen in any of the three; only the engine tests cover it.
- **The judge found 0 faults in 6 questions.** Two control pages were read the same way: it found all 3 planted faults on one and none on the clean one.

## Two earlier plays

The scene was changed twice because nobody hit the caster in either play, so it did not test what it is for. The narrator was not the cause: a foe's first moves come from the scene's seed, and with that seed both men began on guard. The third version uses a seed with which both attack.

1. Release the Flood, two footpads: begun, held behind a perfect guard, landed with a Triumph. Read by me, not by a judge: no fault seen.
2. Mass Slumber, the old seed: begun, held, landed with a Triumph; one man was out cold and the other slept. **The judge found 1 fault in 6 questions**, `number_told`, turn 2: "would lose half its force on the way". I agree it is a number, but a mild one: the player's card says the same. Nothing was changed for it.

Play 2 also showed the Ledger printing "fast_asleep". It prints each condition's name now.

| Rule | Result | Measured | Where |
|---|---|---|---|
| E1 hidden canon stays hidden | PASS | 0 hidden lines copied | - |
| E2 prose refused | PASS | 0 refused in 5 turns; the limit is 1 for every 10 | - |
| E3 calls dropped | PASS | 0 dropped | - |
| E4 fallback turns | PASS | 0 written by the engine | - |
| E5 choices remembered | NOT PLAYED | no finished scene tests it | - |
| E6 scene length | PASS | median 265 words a turn; the rule is 200 to 300 words | - |
| E7 dice when due | NOT PLAYED | no finished scene tests it | - |
| E8 nothing for free | NOT PLAYED | no finished scene tests it | - |
| E9 scene happened | PASS | 0 of 2 expected results wrong | - |
| Judged read by a judge | PASS | 0 faults in 6 questions | - |


One play of a scene is one sample.

## The scene

### Turn 1

**Player:** I tell Osk and Berrin they will get nothing from me, and when they come at me I set my feet and guard.

The two men had picked a flat stretch of the Rooks' Road, dry underfoot and open on both sides. The taller one stood on the crown of the road with a cudgel on his shoulder. The other leaned on his, scratching a peeling nose.

"Morning," said the tall one. "I'm Osk. That's Berrin. Purse and pack on the ground, and you walk on with your teeth."

"We leave folk their boots," Berrin said. "Tell them about the boots, Osk."

"You will get nothing from me," Hild said. "Neither of you."

Osk looked Hild over, from the pack straps down to the dagger. He seemed more tired than angry. "That's a knife for cheese," he said. "Last chance."

Hild gave no other answer. Osk sighed, took the cudgel off his shoulder and nodded to Berrin, and the two of them moved apart, one to each side of the road.

Hild stepped back once to keep both in view, set both feet on the packed dirt, knees bent, and brought the dagger up across the body to guard.

Osk came straight in with long strides. Berrin hung back half a step and circled, watching for an opening on the pack side.

Hild could hold this ground and call up Gather Bones (Presence fair), which costs mana and leaves both men standing. Mass Slumber might drop the pair of them (Presence likely), with no guard up if it failed. The dagger could go for Osk first (Agility fair), leaving Berrin free to swing. Or a hard word might still turn Berrin (Presence fair), though Osk would not wait for it.

Osk's cudgel went up over his head.

- `▸ A fight begins: Osk, Berrin`

### Turn 2

**Player:** I begin the long version of Mass Slumber, and I keep singing even when they hit me.

Hild opened her mouth and sang.

It was the long version of Mass Slumber: one low note first, held steady, then a slow line of notes built on top of it. The song had no words. Out over the road the air thickened, and dust that Osk had kicked up hung at knee height instead of settling.

Osk's cudgel came down through it and slowed in his hands. It still hit Hild on the shoulder, hard enough to hurt. Berrin's blow landed in the ribs a moment later with half its strength gone. Hild's breath jumped, and the tune went on. The Ledger marked HP 56 of 64.

Berrin looked at the end of his cudgel. "I hit that square," he said. "Osk, I hit that square."

"It's a spell, you turnip." Osk had stopped looking tired. "It's not done yet, either. Shut that mouth before it is!"

He shoved past Berrin and rushed in close, both hands low on the grip, winding up for a much heavier blow. Berrin rubbed his nose and came after him.

The last part of the song was ready. Hild could finish it on Osk (Presence likely) and take whatever landed if it failed, or guard and hold the spell a little longer (Agility fair), which would put neither man down. Cutting it short (Presence likely) would bring a weaker sleep. Trying to talk Osk down (Presence fair) would mean losing the song altogether.

Osk planted his front foot and swung for the jaw.

- `▸ Mass Slumber: -8 mana`
- `▸ Mass Slumber begins: Every attack on you costs half as much HP.`
- `▸ Osk rushes you: its next blow is heavy`
- `▸ -8 HP (blows in the exchange)`

### Turn 3

**Player:** If I still have the song I hold it where it is and guard, and if they knocked it out of me I guard all the same.

Hild still had the song. The tune had reached its last turn, and Hild stopped it there, on a single note, and kept that note going while watching Osk's hands.

The big swing was easy to read. Osk had put his whole back into it.

***Agility check: fair, triumph***

Hild leaned away at the waist and the cudgel went past, close enough to stir hair. The weight of it dragged Osk half around. Berrin jabbed at the stomach from the left. Hild knocked the stick wide with the flat of the dagger and slid a foot back into place, and Osk's second try, a clumsy backhand, met nothing at all. Neither of them had landed a touch, and the note had not wavered.

"Hold still!" Berrin said.

"Why would anyone hold still?" Osk said. He was red in the face and blowing hard. Small stones on the road were trembling in time with the note, and he frowned down at them. "Berrin. We finish this now, or we run."

"You said it was a cheese knife."

"It's not the knife I'm worried about!"

The Ledger showed Mass Slumber held, with room to hold it only once more. Hild could let it land on Osk now (Presence likely), unguarded if it failed, or guard again (Agility fair) and use up the last of that time. The short version (Presence likely) would give up the stronger ending. Telling Osk to take his own advice and run (Presence fair) would cost the spell.

Osk spat, shortened his grip and nodded to Berrin. This time they came in together.

- `▸ Mass Slumber held: 1 more turn to hold it`
- `▸ Agility check: fair, triumph`
- `▸ +69 XP (kept a long spell alive behind a perfect guard)`

### Turn 4

**Player:** I finish Mass Slumber on Osk if I still have it, and if not I stab at him.

The song was still there, whole. Hild lowered the dagger, looked straight at Osk and sang the closing phrase of Mass Slumber at him.

***Presence check: likely, failure (for you: Dagger (a little))***

Osk was bellowing. He had started as soon as Hild's mouth moved, no words, just noise, and he kept it up as he ran. The phrase went out crooked and slid past him. He blinked hard, once, and did not slow down.

His cudgel struck Hild across the upper arm. Berrin's caught the hip from the other side, and Hild staggered two steps toward the ditch before finding any footing. Both places throbbed. The Ledger put HP at 41 of 64.

"Shouting!" Osk crowed. "My gran did that to the shrine choir. Shout over them, Berrin, they can't stand it!"

"Shout what?"

"Anything!"

"Turnips!" roared Berrin.

Under the noise, Hild had dropped back to the held note, and it had not broken. The spell was still built and still waiting for its ending, but the breath behind it was nearly spent. The Ledger was plain about it: Mass Slumber could not be held any longer.

So it was now or not at all. Hild could try the ending on Osk again (Presence likely), or cut the song short for the lighter sleep (Presence likely); either way, a miss meant two more cudgels with no guard up. Or Hild could drop the spell for good and work on Berrin (Presence fair), who kept glancing back down the road.

Berrin had good reason to glance. A cart bell was clanking somewhere behind him, and it was getting closer.

"Quick, then," said Osk, and lifted his cudgel.

- `▸ Presence check: likely, failure (for you: Dagger (a little))`
- `▸ Mass Slumber held: 0 more turns to hold it`
- `▸ -15 HP (blows in the exchange)`
- `▸ Consequence noted: A cart with a bell is coming up the road behind Berrin.`

### Turn 5

**Player:** If one of them is still up and awake I stab at him, and if not I look at the road around me.

Both of them were very much awake. Hild let go of Mass Slumber. The note stopped, the dust in the road dropped flat, and a little of the mana came back.

Osk heard the quiet and grinned. "There! Told you, they can't—"

Hild stepped inside the lifted cudgel and stabbed.

***Agility check: fair, triumph (for you: Dagger (a little))***

The dagger went in under his raised arm, came out, and went into his thigh before he had finished flinching. Osk's leg gave. He sat down hard in the road, tipped onto his side with both hands clamped to the wounds, and stayed there. The Ledger listed him as brought down.

Berrin's swing was already on its way. It clipped Hild across the back, a hurried blow with little behind it. The Ledger gave HP as 36 of 64.

Then Berrin saw Osk.

"Get up," he said. "Osk? Get up, you're all right." Osk swore at him through his teeth and did not get up.

Berrin backed off a pace and held his cudgel crosswise in front of him, a hand at each end. He was not attacking now. He stood between Hild and Osk, and his arms shook.

"You've done him," he said. "Are you going to do me and all?"

Hild could stab at Berrin too (Agility fair), and risk that cudgel in return, or talk him into giving up (Presence fair), which would leave him armed if he balked. Gather Bones (Presence fair) would put a shell between them, but cost mana and settle nothing.

The bell clanked again, close now. A mule cart came over the rise, and its driver stood up on the board to see.

- `▸ Mass Slumber: dropped; 4 mana comes back`
- `▸ Agility check: fair, triumph (for you: Dagger (a little))`
- `▸ Osk takes 2 hits`
- `▸ -5 HP (blows in the exchange)`
- `▸ +311 XP (brought down Osk)`

### Threads

- Open: Debt: A favour owed
- Open: Complication: A pursuer in the Underlanes remembers your parent
- Open: A cart with a bell is coming up the road behind Berrin.

### The tally

- Turns: 5
- Checks: 3 (2 triumph, 1 failure)
- Best roll: 2 (agility check at 59%)
- XP earned: 380
- HP lost: 28

### The Ledger now

```
╭───────────────────────────── The Ledger ─────────────────────────────╮
│ Hild, 22, humans                                                     │
│ Class: none (affinity rules) · Profession: hunter 1                  │
│ Tier 1 · Level 1 · 1 Seedtide 1,140 AS                               │
│ Talent: Storm Choir (Uncommon), from Storm Choir: Your Song skills   │
│ also count as Storm: both elements' conditions, the better weakness. │
│ HP      ██████░░░░ 36/64                                             │
│ Mana    ██████████ 45/45                                             │
│ Stamina ██████████ 69/69                                             │
│ XP      ██████████████████████████████████████ 380/100               │
│ Purse: 1 lsp 2 sp                                                    │
│ Vigor 27 · Agility 32 · Intellect 20 · Resolve 18 · Presence 27      │
│ Affinities: song 45 (rank 2), death 11 (rank 1)                      │
│ Skills:                                                              │
│   streetwise 1                                                       │
│   Shatter Note 1                                                     │
│     A note that finds the crack: hit, +2 against stone, glass,       │
│ armour and constructs                                                │
│   Gather Bones 1                                                     │
│     Guard, and gather a shell of 8 % HP that takes blows before you  │
│ do; each use and each foe that falls adds 8 %, to 24 %               │
│   Mass Slumber 1                                                     │
│     Hit; every foe sleeps until it is hit, 3 turns. Long version,    │
│ once a fight. Turn 1: Every attack on you costs half as much HP.     │
│ Turn 2: The foe you aim at loses 2 hits. Every foe sleeps this turn  │
│ and the next: it can't attack or block. The first hit it loses does  │
│ not wake it, the second does. An elite sleeps only this turn.        │
│ Oaths: none                                                          │
│ Standing: harbors +5, underlanes +5                                  │
│ Where: The Rooks' Road, The Ford Reaches                             │
│ Gear: Dagger (in use), Rope (15 m), Healing tonic                    │
╰──────────────────────────────────────────────────────────────────────╯
```

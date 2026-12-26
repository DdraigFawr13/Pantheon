# Time: skills and two paths (MF15.S9a)

- **Status:** Approved (D-247, owner, 2026-12-26, in chat: "I approve all these paths and skills as recommended and they should all go through whatever we come up with for the other skills"). Every skill is kept and every recommendation stands; round `review-time-1` is closed, with nothing saved on it.
- **Better rules (MF16.S5, D-251, 2026-12-26):** Slow Motion, Too Late, Days of Healing and Stand Still have a rule of their own now; the tables below hold the new texts. Exact rules, clever uses, card lines, fights and what the build needs: [`varied-skills/s5.md`](varied-skills/s5.md) and `s5.yaml`. The owner vetoes after the build. The fights measured below were played with the old rules.
- **Before the build:** the owner's review of varied and clever skills is done (D-251): see the line above. S9b waits for MF16.S2, and builds last and alone.
- **Built** (S9b, 2026-12-26): as written here, but for how often the Epic can be used. What this page left open, and the fights: D-247 "S9b as built, Time" and `docs/playtests/kits-2026-12-26-time.md`. "Not tested" below was true of the sketch; the skills, joined skills and Epic have been played since.
- **Asked** (owner, 2026-12-26): Time, on the idea "act twice now and lose a turn later". Rare, no god at first (D-247). Main stat Resolve (Assumed).
- **Stays apart:** Time moves turns, Space moves places. No Time skill undoes a turn (Space keeps Turn Back Time and Undo), kills by ageing (Death's hour) or repeats the player's own turn (Shadow).

## Path 1: Borrowed Turns

- Borrow a Turn: the attack, hit or miss, then a second move that turn; +1 owed. Refused as a second move, or at 2 owed.
- Borrowed on turn N: pay on N+1 or N+2 with a whole turn of doing nothing; otherwise turn N+3 is lost. The second turn owed starts its own 2 turns when the first is settled.
- Buy Time moves the due turn 2 later; refused with nothing owed. Steal Time adds 1 hit a turn owed, under the cap of 3 path hits an attack, and clears the debt if the foe falls.
- What is owed when the fight ends: it stays owed, into the next fight, until paid or a full rest (owner, 2026-12-26).

## Path 2: Time Loop

- A Time hit, or Once More, makes that foe repeat its intent next turn, 3 times running at most; a block is repeated once at most.
- While it repeats: its attack does 50 %, and its block doesn't stop your attack. Break the Loop adds 1 hit a repeat and ends the loop.
- **Both paths:** when you lose a turn, a foe in a loop loses it too.

## With the other rules

- At most one extra move a turn, whatever gives it.
- D-210: a borrowed move can't finish a two-turn spell the turn it begins; a lost turn makes a begun spell wait. A foe rushing a caster wins over a loop. Neither is tested.
- Stop Time's free moves can't pay a turn. Not tested.
- Time's two-turn spell: a longer Stand Still (its new rule, 1 turn more), then no foe can attack for a turn. Numbers from the build.

## Measured

A sketch in the real engine, level 1, scripted moves, 800 fights each (2026-12-26, at eb66ad7). Wins against one foe, three minions, one elite. D-199's band: at least 75 % in each, at most 97 % against an elite.

| Kit | One foe | Minions | Elite | Notes |
|---|---|---|---|---|
| Time attack, no path | 100 | 98.8 | 84.5 | offense 0.74, defense 5.0 |
| Borrowed Turns | 100 | 99.8 | 94.8 | offense 1.68 |
| Time Loop | 100 | 98.1 | 89.1 | defense 8.0 |
| Both | 100 | 99.9 | 96.1 | 93.9 without what both do together |

- Fights that end with a turn owed: 51 % (one foe), 96 % (minions), 54 % (elite).
- 200 fights a row, against an elite, so a few points off: starting with 1 owed 88.5 (92.5 without); 1 owed at most 87.5; never paying by choice 82 (87 with); no Buy Time 83; repeated attacks at 75 % 85.5, at 25 % 91.5.
- Portals (Space) wins 99.0 against an elite, and 99.0 with Borrow a Turn added.
- **Not tested:** every skill outside the paths, the joined skills, the Epic, and Time beside strong paths other than Portals.

The sketch and the form's generator are in the project's files, `pantheon-plan/tools/affinity-time/`. The sketch is not code to keep.

## The skills, as on the form

### The paths' skills

| Skill | Kind | What it does |
|---|---|---|
| Borrow a Turn | Common attack | 1 hit. Hit or miss, you make another move this turn, and you owe a turn. |
| Buy Time | Common block, 3 turns between uses | Block. You can pay up to 2 turns later than before. |
| Steal Time | Uncommon attack | 1 hit, and 1 more for each turn you owe. If the foe falls, you owe nothing. If it doesn't, you still owe them. |
| Once More | Common block | Block. The foe you choose does the same thing again next turn, as if you had hit it. |
| Break the Loop | Uncommon attack | 1 hit, and 1 more for each turn in a row the foe has repeated itself, up to 3. The loop ends. |

### In fights

| Skill | Kind | What it does |
|---|---|---|
| Slow Motion | Common attack | 1 hit. The foe's next attack hangs in the air and does nothing on its turn. It comes together with the attack after it, at a quarter of its damage. If you stop that one, with a block, a dodge or a good hit, you stop both. |
| Too Late | Common attack, costs stamina, 2 turns between uses | You let the foe act first. 2 hits, and a block doesn't help it, but your hit doesn't stop its attack this turn unless it falls. |
| Skip Ahead | Common move, 3 turns between uses | No attack lands on you this turn. Every other skill you are waiting for is ready 1 turn sooner. |
| Days of Healing | Common heal, on top of your move, 4 turns between uses | The days start to gather, and you still make your move this turn. On any later turn, with any move, take them all at once: you heal 4 % of your full HP if you take them on the next turn, 8 % on the one after, and so on up to 16 %. Then they are gone. |
| Slow Air | Common block, 3 turns between uses | Block. For 3 turns, the attacks of every foe do a quarter less damage. |
| Not Yet | Uncommon block, 3 turns between uses | Block. Damage that gets through reaches you at the end of next turn. If the foe that did it is down by then, you lose nothing. |
| Stand Still | Uncommon, 4 turns between uses | The foe stands outside time for this turn and the next 2. It can't attack or block, and hits on it do nothing yet. When time comes back, all of them count at once, and 1 more. If you never hit it, nothing happens then. |
| Try Again | Uncommon block | Block. The next time one of your attacks misses in this fight, it rolls once more. |

### Outside fights

| Skill | Kind | What it does |
|---|---|---|
| Tell the Time | Comes free | You always know the exact time, and how long a task will take. |
| Catch It | Comes free | One small thing in the air, such as a dropped cup, stops for a breath. |
| How Old | Cheap to learn | Touch a thing and know how old it is, and when someone last touched it. |
| Quick Work | Cheap to learn | A small chore, such as packing a bag or washing a pot, is done in a blink. |
| As It Was | Common | A broken thing you touch is whole again for an hour. Then it is broken again. |
| Let It Age | Common | Years pass for one thing you touch: a lock rusts, wood rots, wine matures. It doesn't work on anything alive. |
| Look Back | Uncommon | See what happened in the place where you stand, up to a day ago. You can't hear it or change it. |
| Extra Hour | Uncommon, once a day | You do an hour's work in a minute. It counts as work, not as rest. |

### Joined skills and the Epic

| Skill | Kind | What it does |
|---|---|---|
| Already There | Time + Space | 1 hit that a block can't stop. That foe's attack misses you this turn. |
| Lightning Twice | Time + Storm | 1 hit. At the end of next turn, lightning hits the same foe again for 1 hit. |
| Heal Ahead | Time + Life | You heal 16% of your full HP now. After that, nothing heals you for 3 turns. |
| Early Grave | Time + Death | 1 hit, and the foe is withered for 3 turns. If you have set the hour on it with Death's path, that hour comes 2 turns sooner. |
| Seen It Before | Time + Mind | Block. For 2 turns you see what every foe will do the turn after. Attacks on you next turn do half damage. |
| Your Later Self | Epic, once every three days (approved as once a day; see D-247 "S9b as built, Time") | You from later today steps in to help, and does 1 hit at the end of each of the next 3 turns. On the turn after that you go back to do the helping: you lose that turn, but no attack lands on you. |

### Mix names

Flame: Everburning Mage, Frost: Ice Age Mage, Water: Water Clock Mage, Storm: Split Second Mage, Wind: Changing Wind Mage, Stone: Fossil Mage, Iron: Veteran, Growth: Tree Ring Mage, Beast: Old Wolf, Light: Sundial Mage, Shadow: Midnight Mage, Life: Ageless Mage, Death: Last Hour Mage, Mind: Fortune Teller, Song: Timekeeper, Binding: Fate Weaver, Space: Time Traveller, Blood: Bloodline Mage, Spirit: Old Ghost, Force: Pendulum Mage, Arcane: Eternal Mage, Poison: Slow Poison Mage, Sand: Hourglass Mage, Illusion: False Memory Mage, Conjuring: Windup Mage, Summoning: Mammoth Caller. Third affinity: "of Ages".

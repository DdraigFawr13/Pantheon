# Joined skills between the new affinities (MF15.S10)

- **Status:** Approved (owner, 2026-12-26, in chat: "Continue as recommended on the forma"), all 12 as recommended (round `review-joined-new-1`). **Built 2026-12-26** (S10b, D-247 "S10b as built"); the numbers below are the approved ones and stand.
- **What it is:** 12 joined skills, each for two of the eight new affinities (D-247). They follow the rules of every joined skill (D-199, `affinity-own.md`): both affinities awake, Uncommon, 8 mana, wait 3 turns, counts as both, offered at a full rest.
- **The data:** [`s10.yaml`](joined-new/s10.yaml), rows as in `world/data/`; it is the source of the texts below. [`s10_rules.py`](joined-new/s10_rules.py) is the prototype the fights were played with, not game code. [`s10_kits.py`](joined-new/s10_kits.py) plays them.

## Why 12 pairs

Neither the roadmap nor D-247 says how many. There are 28 pairs. **Recommended: 12**, one skill each.

- Of the 171 older pairs, 39 have a joined skill, and each new affinity has 4 or 5 with an older one. Twelve gives each new affinity 2 to 4 more: Force 3, Arcane 3, Poison 3, Sand 3, Illusion 2, Conjuring 3, Summoning 3, Time 4.
- A pair is in only where the two affinities' own rules change each other. For the rest the best idea was a plain boost or a copy (D-251).
- Twelve is one build slice; MP3.S11 and S12 built 19 and 20.

**Left out, for after play:** Force + Arcane, Force + Poison, Force + Sand, Force + Summoning, Arcane + Illusion, Arcane + Conjuring, Arcane + Time, Poison + Sand, Poison + Conjuring, Poison + Summoning, Sand + Illusion, Sand + Summoning, Illusion + Conjuring, Illusion + Summoning, Illusion + Time, Conjuring + Time.

## The skills

| Pair | Skill | Form | Needs the path | What the player reads | A clever use | What it can do outside |
|---|---|---|---|---|---|---|
| Force + Time | Pendulum | attack | none | 1 hit, and a heavy weight of force starts to swing. It comes back at you 2 turns later, and every 2 turns after that. If you block on that turn, you send it back: a foe loses 1 hit, the next time 2, then 3, and then it stops. If you don't block, it costs you 8% of your health and stops. | Start it 2 turns before you expect a heavy attack. The block that stops the attack also swings the weight back. | Swings something heavy to and fro, harder each time: against a gate, a wall, a stuck wheel. |
| Illusion + Force | Bursting Double | block | Which One Is You | Block, and fill your doubles with force. If you have none, one appears. As long as they stand, each foe that attacks a double bursts it and loses 1 hit. | Use it when many small foes are about. Their own attacks wear them down while you do something else. | Leaves a picture of you that bursts when someone grabs it: in a chair, at a window, on a bridge. |
| Conjuring + Force | Throw What Stands | attack | Things That Stand | 2 hits with one of your standing things, and you choose which. A sword does 3 hits instead, and a block doesn't help the foe. A shield knocks the foe down: its attacks do half damage this turn and next. A net holds it: it can't attack this turn or next. If you hit, the thing is gone. | Throw the oldest thing just before you make a fourth. It was about to vanish anyway. | Throws something you made much harder than an arm could: a ladder up to a roof, a rope across a gap. |
| Summoning + Arcane | Teach a Spell | block | Your Creature | Block, and your creature learns the last Common attack spell you used in this fight, of any affinity. Each time the creature attacks, it casts that spell too: 1 more hit, and whatever the spell leaves on a foe. Each cast costs you 3 mana. | Cast one spell of another affinity first. Then your hunter's bites also burn, chill or poison. | Lets a creature you called cast one simple spell for you, in a place where you can't be. |
| Sand + Arcane | Buried Spell | block | none | Block, and bury one of your Common attack spells in the sand. You pay for it now. From next turn, the first foe to attack you steps on it: it loses 1 hit, gets whatever the spell leaves on a foe, and its attack does a quarter less damage. On that turn the spell counts as cast. You can have one buried at a time. | Bury a spell on turn 1, then keep your row of spells going through a turn in which you block. | Buries a spell where someone will step, and it waits until dawn: a doorway, a path, your camp. |
| Poison + Arcane | Brew Poison | block | Doses That Add Up | Block, and turn mana into poison inside a foe. Choose 6 or 12 more mana: the foe gets 1 dose for 6, or 2 for 12. You don't have to hit it. | When one more dose fells the foe, you don't have to hit it or get past its block. You can even block a heavy attack in the same turn. | Turns mana into plain poison with no herbs and no fire, enough to coat a blade or clear a cellar of rats. |
| Illusion + Poison | Imaginary Poison | attack | Doses That Add Up | 1 hit, and the foe believes there are 4 more doses in it than there are. For this turn and the next 2, they count like real ones. If they are enough, the foe faints and is out of the fight, alive. Otherwise it stops believing in them. | Give a foe a few real doses first. Belief does the rest, and leaves someone alive to question. | Makes someone sure they have been poisoned, for a few minutes: enough to make them drop a cup and run. |
| Time + Poison | Poisoned Long Ago | attack | Doses That Add Up | 1 hit, and it turns out that you poisoned this foe when the fight began. The hit leaves 1 dose for each turn the fight has lasted, up to 5. This works once on each foe. After that it leaves 1 dose, as other hits do. | Fight on as you like and save it for turn 5. Then one hit brings 5 doses at once. | Finds that a cup, a blade or a meal you touched earlier today was poisoned all along. |
| Time + Sand | Hourglass | block | none | Block, and an hourglass stands beside you. While its sand runs, up to 3 turns, attacks on you do a quarter less damage. On any later turn you can turn it over, with any move: for as many turns as it has run, this one included, each attack of yours that hits does 1 more hit. | Let it run while you block and heal. Turn it over when a foe stops blocking. | Slows what happens around one spot for a few breaths, then gives the time back at double speed. |
| Conjuring + Sand | Sand Copy | block | Things That Stand | Block, and make a copy of one of your standing things out of sand. It doesn't count as one of your three. It does its work once and falls apart: a sword attacks at the end of next turn, a shield or a net waits for its moment as the real one does. | With a net standing, copy it before two foes attack hard. Each net stops one of them. | Copies a thing you can see in sand, good for one use: a key, a step, a seal, a hammer. |
| Summoning + Conjuring | Arm Your Creature | block | Your Creature | Block, and make something for your creature. A sword: its next attack does 2 more hits. A shield: it can protect you 1 more time. A net: the next foe it protects you from can't attack on the turn after. | Give it the net before it protects you. The foe it stops also loses its next attack. | Gives a creature you called the right tool for its hands, claws or tail: a lamp, a hook, a saddle. |
| Time + Summoning | Take Its Turn | attack | Your Creature | 1 hit. Hit or miss, you make another move this turn. Your creature pays for it: it stands still in time for 3 turns, this one included, and neither attacks nor protects you. You owe nothing. | Use it when your creature has nothing left to protect you with. Standing still then costs little. | Takes a few breaths from a creature you called and gives them to you, to do two things at once. |

The mix names Pendulum Mage and Hourglass Mage (MF15.S0) echo two of these on purpose.

## The rules, exactly

A turn count includes the turn of use unless it says "next".

- **Pendulum.** Cast on turn 1, it comes back at the end of turns 3, 5 and 7, if you blocked in that turn, with any block. The foe you aim at loses the hits. The 8 % can't fell you. It must land first; one pendulum at a time, and a new one starts again at 1 hit.
- **Bursting Double.** Counts from the turn of use for as long as a double stands, also doubles made later. If none stands at the end of that turn, 1 is made. The hit is lost at the end of the turn, once for each foe that struck a double. A blinded foe isn't fooled, so it never bursts one.
- **Throw What Stands.** Choices: only the kinds that stand now. The burning sword counts as a sword; the ballista can't be thrown. Prone and held go through `put`, so a foe stopped in the last 3 turns isn't stopped again. A miss keeps the thing.
- **Teach a Spell.** The last mana attack of Common rarity you used in this fight, hit or miss. Works on every turn the creature attacks a foe; with less than 3 mana it only attacks. The extra hit lands with the creature's own at the end of the turn. A new use replaces the spell; a creature that leaves takes it along. The spell's own rule (a choice, a push) doesn't run, only its hit and its conditions.
- **Buried Spell.** Price: 8 mana and the spell's own cost, at once. From the next turn, when your move is done, the first foe that is about to attack you sets it off. The lost hit doesn't stop its attack. It marks a spell as cast that turn (`arcane.CAST`), so Spells in a Row doesn't break. Unused, it is gone when the fight ends.
- **Brew Poison.** The foe you aim at, or the first in reach. The doses are real and stay. The 6 or 12 mana comes on top of the 8.
- **Imaginary Poison.** Counts while turn of use + 2 lasts, checked after each move and at the end of the turn: real doses + 4 against the HP left. A foe that `can_give_in` faints: beaten, alive, full XP. An elite or a rift's last guardian can't faint; it falls as from real doses. The 4 never add to real doses and nothing else reads them. A second use renews the 3 turns, it doesn't add 4 more.
- **Poisoned Long Ago.** Doses = the number of this turn, 5 at most, the path's own 1 for the hit included. Once for each foe in a fight; a foe that came later counts the fight's turns all the same.
- **Hourglass.** Set on turn 1: 25 % less damage on turns 1 to 3. The order `turn it over` goes with any move from turn 2 on. It has run 1 turn on turn 2, 2 on turn 3, 3 from turn 4 on, and the bonus lasts as many turns, the turn of the order included. +1 hit to an attack that hits. The two halves never run together; one glass at a time, and none while the bonus lasts.
- **Sand Copy.** Choices: sword, shield, net, if one stands. A sword's copy does 1 hit at the end of next turn. A copied shield or net works by the real one's rule, once. It isn't counted among the three, and a fourth thing never ends it. **The prototype adds the shield and the net as real things; the build keeps the copy apart.**
- **Arm Your Creature.** Sword: the creature's next attack only, +2 hits. Shield: +1 to the times it can still protect you (`summoning.USES`). Net: the first foe it protects you from is held 1 turn, if `can_stop`. Sword and net wait until used; each at most once in store. They go when the creature does.
- **Take Its Turn.** The other move comes through `Path.again`, so one extra move a turn at most, whatever gives it. Still on this turn and the next 2: it doesn't attack, protect or take orders. Not usable while it stands still, or as the extra move itself.

## What keeps them apart

- **Pendulum:** Returning Blade comes back by itself. This one comes back only for as long as you time your blocks.
- **Bursting Double:** Make Doubles only mislead, and Strike Together spends them on one foe. These cost the foe that guessed wrong.
- **Throw What Stands:** All Swords Strike uses swords and keeps them. This uses up any one thing, and each does something else.
- **Teach a Spell:** Bat Swarm and the orders make the creature attack more. This changes what its attack is.
- **Buried Spell:** Glyph Trap and Tripwire do one set thing. This holds whichever of your spells you choose.
- **Brew Poison:** Heavy Dose and the darts need a hit. This needs only mana.
- **Imaginary Poison:** Every other dose is real and stays. These run out, and they never kill.
- **Poisoned Long Ago:** Doses normally count your hits. These count the turns.
- **Hourglass:** Borrow a Turn gives one big turn now for one later. This gives back exactly as much as you waited.
- **Sand Copy:** Conjuring makes things that last. This doubles one of them, once, past the limit of three.
- **Arm Your Creature:** Send It Forward and Fight as One order the creature. This changes what it can do.
- **Take Its Turn:** Borrow a Turn makes you owe a turn of your own. Here the creature pays, and you owe nothing.

## Test fights

Each kit without the skill, then with it. Wins in %, Level 1, a short plan; 500 fights a cell, 1,000 for Throw What Stands, Teach a Spell and Brew Poison with the skill. With 500 fights a result near 30 % moves by about 4 points by chance, one near 95 % by about 2 (estimated from the count of fights).

| Skill | Kit | Weak foes | One elite | Two elites | Weak foes, with | One elite, with | Two elites, with |
|---|---|---|---|---|---|---|---|
| Pendulum | Force, no path | 95.6 | 93.0 | 34.6 | 99.4 | 95.0 | 52.2 |
| Bursting Double | Which One Is You | 99.2 | 95.0 | 32.4 | 100 | 95.8 | 50.2 |
| Throw What Stands | Things That Stand | 98.4 | 94.2 | 30.0 | 98.7 | 93.2 | 30.9 |
| Sand Copy | Things That Stand | 98.4 | 94.2 | 30.0 | 99.0 | 95.0 | 34.6 |
| Arm Your Creature | Your Creature, hunter | 96.8 | 89.4 | 21.0 | 97.6 | 93.4 | 29.0 |
| Take Its Turn | Your Creature, hunter | 96.8 | 89.4 | 21.0 | 99.0 | 93.2 | 33.2 |
| Teach a Spell | the same with Poison Dart | 97.8 | 91.8 | 20.4 | 97.7 | 92.0 | 21.9 |
| Buried Spell | Sand, no path | 90.0 | 88.6 | 19.2 | 100 | 96.4 | 38.8 |
| Hourglass | Sand, no path | 90.0 | 88.6 | 19.2 | 93.0 | 93.6 | 26.2 |
| Brew Poison | Doses That Add Up | 100 | 92.8 | 28.4 | 100 | 96.1 | 33.7 |
| Imaginary Poison | Doses That Add Up | 100 | 92.8 | 28.4 | 100 | 95.2 | 52.6 |
| Poisoned Long Ago | Doses That Add Up | 100 | 92.8 | 28.4 | 100 | 94.4 | 39.4 |

- **In the band of D-199:** all 12 kits win 75 % at least and 97 % at most against one elite. Highest: Buried Spell 96.4, Brew Poison 96.1.
- **Changed after the first fights:** Brew Poison gave every foe up to 3 doses (100 %), then one foe up to 3 (98.8 %); now one foe, up to 2, at 6 mana each. Bursting Double also knocked the foe down (97.7 % over 1,000 fights). Buried Spell halved the attack (97.0 %). Throw What Stands did 1 hit fewer. Teach a Spell cost 5 mana a cast.
- **Level with their kit, not above it:** Throw What Stands and Teach a Spell. Their plans use them seldom. S10b measures these two first.
- **The skill lab** (`scripts/skill_lab.py --draft`, run before those last changes): all 12 have a rule of their own. With plans it found itself, 60 uses each, it called Teach a Spell, Imaginary Poison, Hourglass and Sand Copy "not worth a turn"; the plans written by hand gain with the last three. It says Teach a Spell and Arm Your Creature "never changed anything" because its plans don't order the creature to attack; in the kits both did.
- **A fresh reader** answered 14 questions on the texts. Three texts were made clearer after it: Pendulum, Bursting Double, Hourglass.
- **Not tested:** Level 2, where kits win more (Illusion's and Summoning's did); two new paths together with a joined skill; talk and uses outside fights; Imaginary Poison on a foe that can't faint, which the prototype treats like any other.

## For the build (S10b)

- One module, `engine/own/joined_new.py`, with its own tests, kits and rows, as MF15's other slices have. Every effect needs its `says`.
- **Hooks:** none is missing from the engine. `YourCreature` must ask whether the creature stands still (`takes_blow`, `_wait`); the prototype patches that. `things()` must know a sand copy that isn't counted.
- **Uses that exist:** `Path.again`, `order_price`, `put` and `can_stop`, `can_give_in`, `poison.give`, `move_stock`, `arcane.CAST`.
- Measure at Level 1 and Level 2, 1,000 fights for any result within 2 points of 97 %.
- New joined skills change what is offered at a full rest, so check that seeds and old saves still replay.

## Held Edge (MF21.S7d, D-309)

A thirteenth, for Conjuring with Arcane, which the list above had left out. It comes from ChatGPT's version (D-268 there) with its id, `held_edge`, so a save that holds it or has it on offer carries over. Block, Uncommon, 16 mana, waits 3 turns, needs no path, offered at a full rest once a skill of each side is known.

- **What it does:** block, and a blade of mana waits beside you. It goes with your first attack next turn: a good hit then gets past a block and does 1 more hit. Hit or miss, the blade is then gone. If you don't attack that turn, it turns back into up to 8 mana when the turn ends.
- **The rules, exactly:** the blade comes whatever the block's roll was. Any attack takes it, with any skill or none, and only the first of two in a turn. A Success at a cost doesn't get past a block, as with every rule that goes through one. The mana is never more than is missing. In a fight from before prices doubled (MF18.S1) it is 4, half like the price.
- **A clever use:** when a foe blocks, a heavy attack follows. Hold the blade while it blocks. Then either strike, or block again and take the mana.
- **What keeps it apart:** Mana Blade gives mana for a hit, and the hammer gets through a block at once. This asks you to choose next turn, once you see what the foe does.
- **Changed from ChatGPT's version:** no number. The card says that only a good hit gets past a block, and the mana follows the old prices in an old fight. Its Tier 2 trick, Recall, came with MF21.S7e: if the attack that the blade goes with is a Failure, up to 4 mana comes back.

**Measured** (rules 2026.12.251, Level 1, wins against two elites in %, 2,000 fights a cell, `_edge` in `scripts/own_kits/joined_new.py` or the same at heavy blows only):

| Kit | Without | With |
|---|---|---|
| Conjuring today (no path) | 23.9 | 24.9 |
| Arcane today (no path) | 12.3 | 17.0 |
| Things That Stand and The Right Weapon | 39.9 | 36.9 |
| Living Torch, the strongest kit of all | 82.4 | 83.6 |
| Living Torch, Common | 82.7 | 83.4 |

- **Under the 85 % line everywhere tried.** The eight strongest kits of other affinities were tried too, 300 fights each. Living Torch is a Flame kit, so that hand needs three affinities.
- **Its own kit holds** (200 fights, Level 2): 94 % against one elite, 42 % against two.
- **Weak rather than strong.** It helps a hand with few blocks. Beside both of Conjuring's paths a plan that uses it at every heavy blow does worse, since their own blocks are better. The skill lab says the same: "not worth a turn", hardly ever clearly best for a hand of Falling Anvil and Scatter Spikes, with no gain. The numbers stay ChatGPT's all the same, as the owner asked for that skill; raising them waits for play.

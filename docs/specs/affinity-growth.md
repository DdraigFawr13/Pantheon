# One way to grow for each affinity (MF18.S7d)

- **Status:** Approved 2026-12-27 (D-258 "S7d", round `audit-veto-affinity-growth-1`: nothing vetoed, both findings agreed). **Built 2026-12-27** (MF18.S7e, D-258 "S7e as built"). The words on the cards live in `world/data/skill_growth.yaml`; "Changed in the build" below lists where they differ from the table.
- **Asked for:** "Some growth should be exclusive to the affinity the spell is from (where applicable)" (owner, 2026-12-27, round `questions-skill-growth-1`).
- **Read with it:** `skill-growth.md` (the 13 shared ways, the offer, the line for strength), `affinity-own.md` (D-199, the paths), D-251.
- **Fights behind it:** `docs/playtests/affinity-growth-2026-12-27.md`.

## Answer

Each of the 27 affinities gets one way of its own. Each way is one idea with two sides, one for fights and one for outside them, so every skill of the affinity can take it. It is offered from a skill's first growth on, not the second as S7a guessed.

## Rules

1. Only a skill of that affinity can take it. A skill used in fights has the fight side; Sense and Shape skills have the outside side; a skill used both ways has both. The card shows only the sides that fit.
2. **When it is offered:** it takes the third of the three places ("one new") from the first growth on, until the skill has it. After that the place is drawn by the dice again. Why: in the six blind playtests only 2 skills in all reached 15 successful uses, by Levels 5 to 12 (counted in their saves), and four of the six players had none, so a way kept for the second growth would hardly be seen before Tier 2. The two places for what the player did stay as they are.
3. A joined skill (123 of 662) is offered the way of the affinity the character is stronger in; on a tie the seeded dice choose.
4. A way works when the skill succeeds (a Success or a Triumph), takes no extra move and costs nothing more, unless its text says otherwise.
5. **"The foe"** is the one the skill is used on. If it is aimed at nobody, as a block or a move is, it is the first foe that attacks the character that turn. If several do, the player chooses which counts as first. If none does, the fight side does nothing.
6. "A plain attack's damage" is `foe_hp.hit`. What a way takes is no attack: it leaves no mark, builds nothing on a path and spends nothing.
7. Several skills may have the same way. Each counts for itself, once-a-fight and once-a-day limits too. Two exceptions, so that they don't pile up: a fallen foe gives one dead hand in all, and one ghost can scare each foe once a fight in all.
8. A way that stops a foe (Dead Hands) keeps the rule against locks (D-199: none that anything stopped in the last 3 turns).

## The ways

"One clever use" goes on the form and in the card's line "What it can do"; it is no rule.

| Affinity | Way | In a fight | Outside a fight | One clever use |
|---|---|---|---|---|
| Flame | **Burning Ground** | Fire stays on the ground through the next turn. You choose one place. In front of you: the first foe that attacks you next turn loses 35 % of a plain attack's damage. Behind the foes: none of them can run away next turn. | A fire you light with it burns for a day without wood, and stays the size you made it. | Burn the ground behind the foe that wants to run for help. |
| Frost | **Leave Ice** | The foe stands on ice next turn. If it attacks, it slips, and that attack does 25 % less damage. If it blocks, it slides, and the block doesn't help it. | You may leave a patch of ice as big as a cart. Whoever runs onto it falls. It melts after an hour, or when you say so. | Leave ice on the stairs, then wake the guards. |
| Water | **Find a Way** | When the skill fails, the water still goes somewhere. You choose: another foe loses 35 % of a plain attack's damage, or one foe's attack this turn does 25 % less damage. | When the skill fails, you still learn one thing: where water can get into that place, or out of it. | You fail to break the door, but now you know there is a drain under the wall. |
| Storm | **Tallest First** | Lightning looks for the tallest: the foe with the most HP left. Use the skill on that foe, or block while that foe attacks you, and the lightning also jumps to the foe with the least HP. That one loses 50 % of a plain attack's damage. It needs two foes. If two have the same HP, you choose. | Lightning you make with it goes to the highest thing you can see, up to a bowshot away. You don't have to aim. | Set a metal pole on a roof, and hit that roof from two streets away. |
| Wind | **Carried Along** | The wind takes you with it. You choose. Up to the foe: your attack on it next turn does 30 % more damage. Away from it: its attack on you next turn does 40 % less damage. | The wind also carries you up to ten steps, over a gap or up to a ledge. | Use a skill as an excuse to cross the gap that stopped everyone else. |
| Stone | **Gather Weight** | The skill gets heavier each turn you don't use it, counted from the start of the fight or from its last use, for 5 turns at most. When you use it, the foe loses 7 % of a plain attack's damage more for each of those turns. | Take an hour over it, and what it did to stone or earth stays that way for good. | Leave it alone while you deal with the small foes, then drop it on their leader. |
| Iron | **Until It Breaks** | Once a fight, after the roll, you may push the skill until it breaks. An attack does 50 % more damage, or a failed block still stops half the damage. Then you can't use the skill until the fight is over. | You may break one metal thing you hold to mend another one of about the same size. | Break it on the hit that ends the fight, and you lose nothing. |
| Growth | **Bear Fruit** | Two turns later, you get a fruit. Eating it takes no turn and heals 4 % of your HP. You can hold 3, give one to your companion, or keep them until your next full rest. | Once a day, you get a fruit from it. It is a meal for one person. | Grow fruit in an easy fight, and eat it in the hard one. |
| Beast | **Choose Your Prey** | The first foe you use the skill on is your prey until it falls. Each time you use the skill on it, the first time too, it loses 30 % of a plain attack's damage more. Then the next foe you use it on is your prey. | You can follow the trail of whoever you used it on until the next day, even through water. | Choose the one you mean to follow home, not the one closest to you. |
| Light | **Show Me** | Ask one thing about the foe, and you get a true answer: what it does next turn, what it is weak to, or what would make it give up. | Ask one thing about the place or object, once a day each, and you get a yes or a no: is something hidden here, was it changed today, or was magic used on it? | Ask what would make the leader give up, then offer exactly that. |
| Shadow | **Take Its Shadow** | You take the foe's shadow and keep it until you take another. While you have it, that foe's attacks do 15 % less damage and it can't hide from you. | You take a person's shadow until dawn. Once before then, you hear through it what is said around them, for one minute. | Take the clerk's shadow in the morning, and listen when their master comes in. |
| Life | **Give a Little Life** | You choose who gets it. You or your companion: heals 4 % HP. The foe: talking it into giving up has 10 more chances in 100 to work, once for each foe. | It also heals one small hurt near you: a cut, a headache, a limping dog, a wilted plant. | Heal the foe you are fighting. It has a harder time hating you after that. |
| Death | **Dead Hands** | For each foe that has fallen in this fight, you may call up a dead hand once, as you use the skill. It holds a foe you choose, and that foe can't attack next turn. One hand each time you use it. An elite still attacks, for half damage. | Where somebody has died, the skill also tells you how, and about how long ago. | Bring the weak ones down first. Each one is a hand to hold their leader with. |
| Mind | **Make It Forget** | The foe forgets how to do one thing next turn. You choose: a heavy attack, so it makes a normal one instead, or a block, so its block doesn't help it. | The person you use it on forgets one thing from the last minute, such as your face or a word you said. It works once a day on the same person. | Say the wrong name at the gate, then take it back. |
| Song | **On the Beat** | Use the skill exactly every second turn. From the second time on, the foe loses 60 % of a plain attack's damage more each time. Miss the beat, or fail, and you start again. | Everyone who hears it feels what you choose while it lasts: calm, brave, sad or happy. It is a mood, not an order. | Find a second skill for the turns between, and never miss the beat. |
| Force | **Hard or Soft** | Before you roll, you may go hard or soft. Hard: 5 fewer chances in 100 to succeed, but an attack does 40 % more damage, and a foe that attacks into your block loses 30 % of a plain attack's damage. Soft: 10 more chances in 100, but an attack does 30 % less damage, and a block does nothing but block. | Hard breaks what it touches. Soft moves it without a scratch, even an egg. | Go soft when the foe has almost no HP left and you must not miss. |
| Poison | **Choose the Sickness** | You choose what the poison does to the foe next turn. Shaking hands: its attack does 30 % less damage. Weak legs: it can't run away, and a block doesn't help it. Loose tongue: talking it into giving up has 10 more chances in 100 to work. | Whoever you use it on is sleepy, talkative or sick to the stomach for an hour. You choose which. It works once a day on the same person. | Make the guard talkative, not sleepy, and just listen. |
| Sand | **Grain by Grain** | For each time you have already used the skill in this fight, the foe loses 10 % of a plain attack's damage more, up to 50 %. | Each time you use it on the same thing, it wears away a little more. The third time goes through a lock, a bar, or a wall as thick as your arm. | Visit the same cell window three nights in a row. |
| Binding | **Tie Two Skills** | When you take this way, tie the skill to another one you have. When you use one of the two on the turn after the other, it has 20 more chances in 100 to succeed. | It works outside fights too, if you use the second one within an hour. | Tie your surest skill to the one that fails too often. |
| Space | **Trade Places** | Once a fight, you and the foe trade places as you use the skill. This turn, the other foes' attacks hit it instead of you, and each costs it 35 % of a plain attack's damage. If it stands alone, its attack next turn does half damage instead. | Once a day, you may make two things you can see trade places. Neither may be bigger than a chair, and nobody may be holding them. | Trade the locked box for the stool beside you. |
| Blood | **Learn Its Blood** | Win a fight in which you used the skill, and it learns the blood of one kind of foe you beat there. From then on it has 15 more chances in 100 to succeed against that kind. It can know three kinds. For a fourth, you choose which one it forgets. | From a drop of blood, you know if it comes from a kind the skill has learned, and if two people are related. | Hunt a few wolves before you go after the wolf lord. |
| Spirit | **Leave a Ghost** | A ghost stays with the foe and waits for you. On a later turn you choose, it scares the foe, and the foe's attack that turn does half damage. Each foe can be scared once a fight. | A ghost stays in the room until dawn, and tells you once who came by. | Keep the ghost for the heavy attack you can't block. |
| Arcane | **Rewrite It** | After each full rest, you choose one more way for this skill to grow, and it has that way until your next full rest. Then you may choose another. You make the first choice right away. (D-317: a skill with ways of its own gets one of those.) | Some of the ways you can choose work there too. | Going to a masked ball? Make it Unseen. Going to war? Split It. |
| Illusion | **Pretend It Failed** | You may make the foe think that nothing happened. It gets careless next turn: your attack on it has 10 more chances in 100 to succeed, but its own attack does 30 % more damage. | Whoever is watching is sure that nothing happened, for an hour. | Pretend it failed, then block the careless attack and hit back. |
| Conjuring | **One Small Thing** | A small, ordinary thing that you name falls into your hand, such as a rope, a key or a handful of nails. It is gone after an hour. A trick you do with it in this fight has 15 more chances in 100 to work. | The same. It can't be money, magic, or anything bigger than your hand could hold. | Block, and have a handful of nails ready for whoever runs at you next. |
| Summoning | **Ask It to Stay** | Something small comes along and stays through the next turn. In that turn you choose. It bites: one foe loses 35 % of a plain attack's damage. It gets in the way: one foe's attack does 30 % less damage. | Something no bigger than a cat stays for an hour. It can fetch a thing, carry a note or keep watch. | Send it through the gap under the door for the key. |
| Time | **Already Done** | Once a day, say that you used the skill just before this turn. You pay for it and roll for it now, and you still make your move. | Once a day, say that you used the skill up to an hour ago, in a place where you were then. It can't change what you have already seen. | The guard finds the gate locked. You did that an hour ago, didn't you? |

## Changed in the build

The table above is the approved design. The game differs in these places:

- **Already Done:** an attack used that way does 70 % less damage. Without it, the way added 7 to 9 points at Levels 6 and 9.
- **Learn Its Blood:** 10 more chances in 100, not 15. With 15 it added 5.4 to 5.8 points at Level 9.
- **Until It Breaks:** said with the move, before the roll, as a turn has no stop after it. The skill breaks only if the push helped.
- **Hard or Soft:** a hard block costs only the first foe that attacks into it.
- **Bear Fruit** and **Give a Little Life:** a companion has hits and no HP, so they get 1 hit back, once a fight.
- **Give a Little Life** on the foe makes talking easier and gives it no HP.
- **Show Me:** outside, the same three questions in plainer words.

## Strength

As designed, in the bench. As built, in the game's own engine: `docs/playtests/affinity-growth-build-2026-12-27.md`.

From `docs/playtests/affinity-growth-2026-12-27.md`; noise is about 3 points.

- No way adds 5 points or more alone at Level 6 or 9. Six were turned down to get there: Find a Way, Until It Breaks, Gather Weight, Bear Fruit, Trade Places and Pretend It Failed. Hard or Soft was reworked: always going hard with an attack lost fights, so it became a choice.
- In place of Split It on an attack grown twice, the affinity's way is worth the same: 53.2 % against 53.5 at Level 9 without Talents, and 69.5 against 70.3 with four Talents picked with some care. The line of 85 % on average holds.
- Next to nothing in these fights: Dead Hands and Grain by Grain, because few foes fall early and few skills are used often in one fight. They stay as they are; long fights with many foes are where they pay, and those were not played.

## What the build (S7e) must know

- **On S7b as built** (D-258 "S7b as built"): a way is a row with `affinity` in `world/data/skill_growth.yaml` and a rule in `engine/skill_growth.py`; what the player says with a move goes in `fight_move`'s `grown` (`GrownUse`). Three things differ from this design and change in S7e (the owner agreed):
  - `own_way_at: 2` gives the way the last place at the second growth. Here it has that place from the first growth on, until the skill has it.
  - A joined skill fits the ways of both its affinities. Here only the one the character is stronger in; the dice settle a tie.
  - A row has one `text`. A way here has two, one for fights and one for outside, and the card shows those that fit the skill.
- **What the player says:** Leave Ice, Tallest First, Gather Weight, Choose Your Prey, Take Its Shadow, On the Beat, Grain by Grain, Learn Its Blood, Tie Two Skills and Rewrite It need no word during a fight. The other 17 do; one shared field in `GrownUse`, a choice and a foe, is cheaper than one for each.
- **New kinds of rule** the shared ways don't bring: something that happens when a skill fails (Find a Way, Until It Breaks on a block), a choice before the roll (Hard or Soft), a chance that depends on the foe's kind (Learn Its Blood), and a pick at each full rest (Rewrite It).
- **Kept in the state:** for a fight, the prey, the shadow, the beat, the count of uses, the turns waited, who has fallen, and the ghosts. Longer than a fight: fruit, the tied skill, the kinds of blood, the way rewritten, and what was used today.
- **Choices** a way asks for go into the move the player makes, not into a screen of their own. A turn that waits for one changes the screen's `version`.
- **A second move with no foe left:** when Loose Magic beats the last foe and Storm's Build Charge then gives a second move, the bench stops with an error, with or without a way (seen on the kit Charge, on the code before S2). Test it in the game; S2 mended two errors of this kind.
- **Until It Breaks:** a block pushed after a failed roll stops half; a success needs no push.
- **Take Its Shadow** and **Leave Ice** cut the same attack as Weaken and other cuts do; use the game's own order and floor for cuts, not a second one.
- **Outside sides** are told by the narrator from the skill's row in the brief, as Bigger and Last All Day are. Those that give a fact (Show Me, Find a Way, Dead Hands, Learn Its Blood) take it from the engine's state or canon, and say so when it knows nothing.
- **One Small Thing** never makes coin, gear or anything with a price.
- After the build, play every kit that holds two attacks of one affinity with the way on both.

## Assumed

- One way an affinity is enough. S7a allowed two where one doesn't fit half of the skills; the two sides made that unnecessary.
- The bench plays the prices S1 was approved with, on the code before S1. S1 as built matches, but for three skills it retuned.
- Learn Its Blood was played as if half of the foes were of a kind it knows. Already Done was played once in every fight, so its numbers are an upper bound.
- Rewrite It is as strong as the best shared way that fits the skill; it was not played by itself.

## Not tested

Show Me, One Small Thing, every outside side, the choices about talking (Give a Little Life, Loose tongue), the fire behind the foes, and Make It Forget on a block. None of these adds damage or takes any away. Whether the ways are fun is for play to say.

## Not taken

- **Keep the way for the second growth** (S7a's guess): hardly anyone would see it before Tier 2.
- **Offer both ways of a joined skill:** leaves one place for what the player did with the skill.
- **A way as a number for the affinity's own thing** (more heat, more beats): grows a path, not the skill, and does nothing for characters without one.
- **"Haunt" and "Swap Places"** as names: skills have them already.

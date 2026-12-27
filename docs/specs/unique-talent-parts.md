# The parts of the unique Talents (MF18.S11c)

- **Status:** Approved by the owner 2026-12-27 (round `audit-veto-unique-talents-1`: no veto, all three findings agreed). S11d builds it (D-261).
- **Read with it:** `unique-talents.md` (how the parts go together), `docs/playtests/unique-talents-parts-2026-12-27.md` (the fights).
- **How to read it:** a Talent is "When *moment*, *change*", and its *gift* works outside fights, once a day. *(often)* is a moment that can come many times in a fight. *(strong)* is a change that then works once a fight. S11d moves these texts to `world/data/`, and this file then points there.
- **Left out of the deal,** as the game already uses the name: Still Mountain, Grave Step, Grave Bond, Last Spark, Radiant Edge, Vengeful Shield.

## Written in S11a

### Growth

- Moment **Patient**: you end a turn without using a skill. *(often)*
- Moment **Practised**: you use a skill for the second time in a fight.
- Change **Seed**: you plant a copy of the last skill you used. Two turns later it goes off by itself, and it costs nothing. *(strong)*
- Change **Roots**: roots hold a foe you choose. It can't attack, block or run next turn. An elite still attacks, for half damage. *(strong)*
- Gift: touch something made of wood, and it grows into the shape you need, such as a step, a handle or a peg.
- Gift: ask a plant who came past it last.

### Life

- Moment **Kind**: you heal yourself or somebody else. *(often)*
- Moment **Merciful**: a foe gives up or runs away.
- Change **Return**: all the HP you lose next turn comes back one turn later, if you are still standing.
- Change **Thorns**: your next healing also hurts a foe you choose, for twice the amount.
- Gift: put a hand on somebody and know what ails them, in body or heart.
- Gift: wake a sleeping animal or person, and they are glad to see you.

### Storm

- Moment **Coiled**: you attack right after a turn in which you blocked. *(often)*
- Moment **Sudden**: your attack succeeds on the first turn of a fight.
- Change **Step**: you get a second move next turn. *(strong)*
- Change **Spark**: your next attack also hits every other foe, for full damage.
- Gift: call one clap of thunder out of a clear sky, anywhere you can see.
- Gift: know who in the room is most afraid.

### Water

- Moment **Untouched**: a foe attacks you and you lose no HP. *(often)*
- Moment **Empty**: your mana falls below a quarter for the first time in a fight.
- Change **Current**: you may move every mark on you, or on one foe, to a foe you choose.
- Change **Reflection**: your next skill counts as any affinity you name, and leaves that affinity's mark.
- Gift: look into a cup of water and see the place it was drawn from.
- Gift: slip through a gap as narrow as your hand.

### Frost

- Moment **Still**: you block two turns in a row. *(often)*
- Moment **Layered**: you put a second mark on the same foe.
- Change **Echo**: next turn repeats this one. Every foe does exactly what it did this turn, and your move of this turn comes back at half strength, on top of the new one you make. *(strong)*
- Change **Keepsake**: the last skill you used is kept on ice. You may use it once more in this fight, with no price and no wait. *(strong)*
- Gift: stop one small thing where it is, such as a falling cup, until you let it go.
- Gift: keep the last words said in a room, and hear them again when you like.

### Shadow

- Moment **Sly**: you attack a foe that isn't attacking anybody that turn. *(often)*
- Moment **Lying**: one of your tricks works on a foe.
- Change **Shadow**: the foes lose sight of you. None of them attacks you next turn. A foe on its own still attacks, but does half damage for two turns. *(strong)*
- Change **Mask**: a foe you choose takes another foe for you, and its next attack hits that one. If there is no other foe, its next attack does half damage.
- Gift: leave your shadow standing where you were. From behind, people take it for you.
- Gift: listen through any shadow you can see, for one minute.

### Death

- Moment **Grave**: a foe falls.
- Moment **Last**: you fall below half HP for the first time in a fight.
- Change **Shade**: a shade stands in front of you and takes the next attack meant for you. *(strong)*
- Change **Bargain**: next turn you may pay for a skill with HP instead of mana. A foe you hit with it also loses twice the HP you paid.
- Gift: ask something dead one question that it can answer with yes or no.
- Gift: touch a thing and know if somebody died holding it.

### Iron

- Moment **Unbroken**: you block a heavy attack.
- Moment **Plain**: you hit with a plain attack. *(often)*
- Change **Edge**: the damage of the last attack made on you, blocked or not, is added to your next attack, up to twice its usual damage.
- Change **Shield**: your next block can't fail.
- Gift: hold a lock or a blade and learn whose hand was on it last.
- Gift: bend cold metal like wax, for as long as you hold your breath.

## New in S11c

### Flame

- Moment **Fierce**: you hit a foe and lose HP on the same turn. *(often)*
- Moment **Eager**: you attack on both of the first two turns of a fight.
- Change **Blaze**: you may burn away one of your skills until the fight is over. If you do, your next attack does twice its usual damage. *(strong)*
- Change **Ember**: you get an ember. On any later turn, in this fight or another one, you may throw it on top of your move: the foe loses three quarters of what a plain attack does. You can hold three.
- Gift: light or put out every candle, lamp and fire in sight with one breath.
- Gift: stand close to somebody and warm their anger up, or cool it down.

### Wind

- Moment **Restless**: you attack a different foe from the one you attacked last. *(often)*
- Moment **Wayward**: your attack fails. *(often)*
- Change **Gust**: your next turn gets a second chance. If your move fails, you may make a different one at once, and the first one costs nothing.
- Change **Whirl**: next turn, if your attack succeeds, you may attack another foe as well, and go on until you miss or have attacked each foe once. If there is only one foe, you may attack it twice.
- Gift: open or shut every door and window of a house at once.
- Gift: whisper something, and the wind takes it to one person you know, wherever they are.

### Stone

- Moment **Steadfast**: a heavy attack hurts you and you are still standing. *(often)*
- Moment **Unmoved**: you do exactly what you did last turn, and it succeeds. *(often)*
- Change **Mountain**: you are as hard to hurt as a mountain. For the next two turns, no attack can take more than a tenth of your HP.
- Change **Weight**: a foe you choose becomes too heavy to move. It does nothing next turn. What it was about to do, it does the turn after. *(strong)*
- Gift: lay your hand on a wall and know who built it, and if they hid something in it.
- Gift: stand still, and nobody can move you from that place until you take a step.

### Beast

- Moment **Hunting**: you hit a foe and leave it with less than half its HP. *(often)*
- Moment **Bristling**: you lose HP for the first time in a fight.
- Change **Howl**: every foe hears you howl. Next turn, a foe with less than half its HP is too afraid to attack, and any other attacks for half damage. *(strong)*
- Change **Fangs**: your next attack can't miss. If you roll too low, it still does three quarters of its damage. *(strong)*
- Gift: smell a person and know where they have been since yesterday.
- Gift: see through the eyes of an animal nearby, for one minute.

### Light

- Moment **Radiant**: one of your rolls in a fight is a triumph. *(often)*
- Moment **Spotless**: you hit a foe while you have all your HP. *(often)*
- Change **Dawn**: it is a new day for you. All your skills are ready again, every harmful effect on you ends, and you heal a sixth of your HP. *(strong)*
- Change **Glare**: you are too bright to look at. Attacks on you next turn do half damage, and each foe that attacks you then can't attack on the turn after. A foe on its own still can, for half damage. *(strong)*
- Gift: read any writing, however old, burned or foreign it is.
- Gift: see for one minute whether the person in front of you is telling the truth.

### Mind

- Moment **Foreseen**: a foe does exactly what you said last turn it would do. *(often)*
- Moment **Focused**: you hit the same foe with two attacks in a row. *(often)*
- Change **Thought**: you choose what a foe does next turn: a normal attack, a block, or no move at all while it answers one question of yours truthfully. A foe on its own can still attack, for half damage. *(strong)*
- Change **Memory**: you may use one skill you never learned, once in this fight, with no price. It can be any Common skill of your affinities. *(strong)*
- Gift: hear the one word that somebody is trying hardest not to say.
- Gift: call back one thing you saw, heard or read, as clearly as if it were in front of you.

### Song

- Moment **Varied**: you do three different things on three turns in a row. *(often)*
- Moment **Loud**: you dared a foe last turn, and now it attacks you, for a quarter more damage. *(often)*
- Change **Lullaby**: a foe you choose falls asleep for two turns. It wakes up if anything hurts it. A foe on its own only gets sleepy: its next attack does half damage. *(strong)*
- Change **Refrain**: once this fight, you may use the number you just rolled again for your next roll. *(strong)*
- Gift: make a room go silent for one minute, so that no sound gets in or out.
- Gift: start a tune, and everybody who hears it hums it until evening.

### Binding

- Moment **Promised**: you keep a promise: you said what you would do on two turns, and did both. *(often)*
- Moment **Firm**: you put a mark on a foe. *(often)*
- Change **Chain**: you chain two foes together. Until one of them falls, all the HP that one loses, the other loses too. A foe on its own is chained to you: next turn it loses as much HP as it takes from you.
- Change **Leash**: you put a foe you choose on a leash. Next turn it can only attack if you attack it. *(strong)*
- Gift: tie a knot that nobody but you can undo before morning.
- Gift: seal a small promise with somebody, and both of you know at once if it is broken.

### Space

- Moment **Distant**: no foe attacks you for a whole turn. *(often)*
- Moment **Measured**: you don't attack on the first turn of a fight.
- Change **Pocket**: you catch the next attack that would hurt you and put it in your pocket. On any later turn of the fight you may let it out at a foe, on top of your move, for half damage. *(strong)*
- Change **Door**: a door stays open beside you. On any later turn of the fight you may stand in it after your move. Attacks on you that turn do only a third of their damage. *(strong)*
- Gift: put away something no bigger than a chair where nobody can find it, and take it back wherever you are.
- Gift: walk to a place you have been before in half the time.

### Blood

- Moment **Daring**: you hit a foe while you have less than half your HP. *(often)*
- Moment **Vengeful**: you hit a foe that hurt you last turn. *(often)*
- Change **Bond**: you share your blood with a foe you choose. Next turn, for each HP you lose, it loses two.
- Change **Thirst**: your next attack gives you back all the HP it takes, up to a quarter of your HP.
- Gift: listen to somebody's heart and know if they are calm, afraid or in love.
- Gift: leave a red thread that only you can see, from where you are to wherever you go before midnight.

### Spirit

- Moment **Fading**: a mark on a foe runs out, or a foe falls with a mark on it.
- Moment **Called**: you succeed with the one skill the spirits named when the fight started.
- Change **Ghost**: your spirit helps you next turn. If you attack then, it also blocks for you, and if you block, it also attacks for you, each at half strength.
- Change **Favour**: a spirit owes you a favour. Once later in this fight, when your move fails, it succeeds at a cost instead. *(strong)*
- Gift: ask the spirit of a place if you may stay, and nothing there troubles you until morning.
- Gift: send a homeless spirit on one errand that a child could do.

### Force

- Moment **Headlong**: you hit a foe on the turn it makes a heavy attack.
- Moment **Rebounding**: your block fails.
- Change **Impact**: your next attack goes through a block and does one and a half times its usual damage. If that is more than the foe has left, another foe loses the rest.
- Change **Throw**: you throw a foe you choose at another one. Both lose some HP, and neither can make a heavy attack next turn. A foe on its own hits the ground instead. *(strong)*
- Gift: push one thing as hard as ten people could.
- Gift: make one thing as light as an egg or as heavy as an anvil, until you look away.

### Arcane

- Moment **Costly**: you succeed with the skill that costs you the most mana. *(often)*
- Moment **Flowing**: you use a skill for the third turn in a row. *(often)*
- Change **Wonder**: something happens that isn't yours. The game shows you two changes from any affinity in the world, and you choose one. *(strong)*
- Change **Formula**: next turn you may use two skills as one move. You pay for both, roll once, and both do what they do. *(strong)*
- Gift: make one small impossible thing happen for a minute, such as rain that falls up or a teapot that sings.
- Gift: tell an ordinary tool, such as a broom, an oar or a pen, to work by itself for an hour.

### Poison

- Moment **Festering**: you hit a foe that already has a mark on it. *(often)*
- Moment **Bitter**: one of your moves in a fight succeeds at a cost. *(often)*
- Change **Venom**: a foe you choose is poisoned. It loses a little HP at the end of every turn, until it spends a whole turn on stopping the poison. *(strong)*
- Change **Cure**: the next attack that would hurt you heals you instead, for a quarter as much. *(strong)*
- Gift: eat or drink anything without harm, and know everything that is in it.
- Gift: take a headache, a craving or a bad habit away from somebody until morning.

### Sand

- Moment **Sinking**: the same foe attacks you for the third time in a fight.
- Moment **Wearing**: a foe drops below half its HP.
- Change **Dust**: you turn one thing on a foe you choose to dust until the fight is over: its weapon, so that its attacks do a third less damage, its shield, so that it can't block, or its boots, so that it can't run. *(strong)*
- Change **Dune**: sand piles up in front of you and takes damage for you until it is used up. It holds an eighth of your HP each time, and new sand adds to the old.
- Gift: close your hand around something small, and it crumbles to dust.
- Gift: walk through dust, snow or sand and leave somebody else's footprints.

### Illusion

- Moment **Feigned**: you pretend to use a skill and pay its price for nothing, on top of your move. *(often)*
- Moment **Surprising**: you hit a foe for the first time in a fight.
- Change **Vision**: you show the foes something that isn't there. You say what it is. For two turns they watch it as well as you: their attacks do half damage, and their blocks don't stop yours. *(strong)*
- Change **Double**: a double of you moves when you do. The next two times you roll in this fight, you roll twice and keep the better one. *(strong)*
- Gift: make one thing you hold look like another, until somebody touches it.
- Gift: show somebody, for a moment, the face they most want to see.

### Conjuring

- Moment **Inventive**: you succeed with a skill you haven't used yet in this fight. *(often)*
- Moment **Prepared**: you block an attack for the first time in a fight.
- Change **Wall**: a wall splits the fight for two turns. You choose which foes are on your side of it. The others can't reach you, and you can't reach them. A foe on its own breaks through, for half damage. *(strong)*
- Change **Tool**: you make one thing you can name, no bigger than a door, and it stays until the fight is over. The first trick you try with it works without a roll. *(strong)*
- Gift: make a copy of something that fits in your hand. It falls apart at midnight.
- Gift: put a broken thing back together as if it had never broken, if you have all the pieces.

### Summoning

- Moment **Awaited**: every fourth turn of a fight ends.
- Moment **Outnumbered**: two or more foes attack you on the same turn. *(often)*
- Change **Visitor**: something small and strange comes to help you. Each turn it bites a foe you choose. It takes one attack for you, which you choose, and then goes home. *(strong)*
- Change **Arrival**: something big is on its way. It lands on a foe you choose, one, two or three turns from now, as you like. The longer it falls, the harder it lands. *(strong)*
- Gift: think of somebody you know, and they feel that you want them to come.
- Gift: knock on something, and a polite voice tells you one thing about what is inside.

### Time

- Moment **Renewed**: a skill you had to wait for is ready again. *(often)*
- Moment **Late**: only one foe is left standing.
- Change **Rewind**: your HP goes back to what it was two turns ago, if that was more. *(strong)*
- Change **Hourglass**: you hand a wait to a foe. One of your skills is ready at once, and a foe you choose has to wait instead: it can't attack next turn. A foe on its own still attacks, for half damage. *(strong)*
- Gift: know to the minute how long something will take, or when somebody will come.
- Gift: take back the last thing you said, as if you had never said it.

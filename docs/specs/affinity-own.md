# MP3 Affinities of their own, and joined skills

- **Status:** Approved (owner, 2026-12-23, round `questions-affinity-own-1` on the form inbox https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT: every recommended answer, no default vetoed, no notes). **Decisions:** D-199.
- **Amended 2026-12-23 (owner):** "Height for wind is dumb ... maybe wind could be like momentum"; then "Momentum as written" on a card in the build thread. Wind's rows below are that rule, built in MP3.S1. Every other affinity's own thing is **held**: the owner asked for the same thinking on the rest, so the design thread redoes the weak ones and the owner answers on a form. Build none of their rows before that. The new ideas for Shadow, Water, Growth, Space, Spirit, Light, Frost, Binding, Iron and Flame are in `affinity-own/concepts2.py` (round `review-affinity-own-2`); second paths and more joined skills, asked for the same day ("the more paths and combos the better as long as they meet these same standards"), are in `affinity-own/concepts3.py` (round `audit-veto-affinity-paths-1`). This spec is rewritten from the answers.
- **Read with it:** the owner's page https://claude.ai/artifact/Cp7ihNmkquGkFtvVpz7zFJ; research `docs/research/2026-12-23-affinity-own-things-and-combos.md`; `docs/specs/play-types.md` (its Terms hold here) and `docs/specs/play-types-2.md`.
- Every number is a first guess that a slice's own report may change. A rule that has to change goes back to the owner.

## Problem

The owner, 2026-12-23: "I actually like the idea of having some specific resource type skills that are unique to the affinities ... Maybe develop more of those and combination style abilities ... so that gameplay is more interesting"; "maybe not all of them need it but something similar ish"; "similar to path of ascension where everyone has some sort of uniqueness ... unexpected and unique or clever ways or even just be straightforward boosts. And everything inbetween". Today the nine counts all fill to 3 and are thrown for a hit each, so they play alike.

## Goals

- Each of the 19 affinities has one thing no other has, on 32 new skills.
- 19 joined skills, each needing two awake affinities; each affinity is in exactly two.
- Nine Talents that bend them.
- Every kit wins at least 75 % of each simulated fight at 200 seeds and beats its affinity's *today* row in at least one measure. No Talent wins too much by D-197's line. No class bar moves.
- A saved character gets one pick for each affinity it has awake.

## Non-goals

- Automatic reactions beyond `shatter` and `conduct` (measured below). Rare skills. The class ruleset: the new rules, offers and Talents work on the affinity ruleset only (Assumed: a class character holding a count skill from a shard keeps today's rule).
- The ground itself, which stays MP2.S12. Joined skills for the pairs not listed (see Risks).

## The list

"Hit" here means what it means in `play-types-2.md`. C is Common (cost 5), U is Uncommon (cost 8). Strikes and Guards cost stamina, the rest mana. No wait unless given; Quiet Step and Blood Debt wait 3, every joined skill waits 3.

| Affinity | Its own thing | The rule | New skills |
|---|---|---|---|
| Flame | Heat you can barely hold | Each clean Flame hit adds 1 heat, and each heat adds 5 to your attacks. At 3 it burns you for 4% of your health every turn until you let it go. | **Heat Burst** (U, Bolt): With 2 heat or more, let it all go: 1 extra hit, and every other foe loses 1. |
| Frost | Icicles worth keeping | Each icicle you hold adds 5 to your defence, so throwing them costs you something. | **Icicle Guard** (C, Guard): Break 1 icicle. No blow lands this turn, and whoever swung is chilled. |
| Water | One pool, two uses | Every turn a foe swings at you, 1 water gathers. The same water can hit or heal, never both. | **Drain the Pool** (C, Ward): Guard, drink all the water, and heal 6% for each. |
| Storm | Charge that never sits still | A clean Storm hit adds 1 charge and guarding loses 1. With 3 held, your next Storm hit overloads: 1 extra hit, and every other foe loses 1. | **Spark Dodge** (C, Move): Spend 1 charge. No blow lands this turn, and you get a second move. |
| Wind | Momentum | Each turn you attack or use a Move skill adds 1, up to 3, even if you miss, and each makes blows hurt you 10% less. A turn spent guarding or standing still loses it all; a blow that hurts costs 1. | **Crashing Winds** (U, Bolt): Spend all your momentum: 1 extra hit, and every foe falls for 2 turns.<br>Changed: Dive Strike spends momentum, not height; Take Flight builds nothing, and in the air guarding does not cost momentum. |
| Stone | Rooted (nothing to count) | You answer with patience. Stone rewards the turns you spent taking it. | **Hold Firm** (C, Guard): A stance. No single turn can take more than 12% of your health. Your attacks lose 5.<br>**Waiting Strike** (C, Strike): 1 extra hit for each turn in a row you just spent guarding, up to 3. |
| Iron | Blades you call back | Blades you throw stay where they land, and they are still yours. | **Recall Blades** (C, Strike): With blades thrown, 1 extra hit as they fly back through the foe and onto your rack. |
| Growth | Rings that grow by themselves | Once planted, you gain 1 ring every turn, up to 4, whatever else you do. | **Grow Rings** (C, Ward): Start growing rings for the rest of the fight.<br>**Harvest Rings** (C, Bolt): Spend all your rings: 1 extra hit for every 2, and heal 3% for each. |
| Beast | Frenzy | Each clean hit adds 1 frenzy, worth 7 on your attacks. One turn without attacking loses all of it. | **Build Frenzy** (C, Strike): A hit that adds 2 frenzy instead of 1.<br>**Release Frenzy** (U, Strike): With 2 frenzy or more, spend it all for 2 extra hits. |
| Light | Guilt on one named foe | You name a foe. Every time it swings at you, its guilt grows by 1, up to 3. | **Mark Guilt** (C, Ward): Guard and name a foe. It starts with 1 guilt.<br>**Punish Guilt** (C, Bolt): 1 extra hit for each guilt. No guard stops it. |
| Shadow | Quiet | Each turn nothing hurts you adds 1 quiet, worth 5 on your attacks. One blow that hurts loses all of it. | **Quiet Step** (C, Move): No blow lands this turn, and your attacks gain 10 for 2 turns.<br>**Silent Strike** (U, Strike): Spend your quiet: 1 extra hit for each. |
| Life | A heartbeat | Do something different from last turn (strike, guard, move) to keep the beat: heal 3% and gain 1. Do the same thing twice and you lose them all. | **Steady Heartbeat** (C, Guard): A guard that always keeps the beat, unless you use it twice running.<br>**Surging Heartbeat** (C, Bolt): Spend beats: 1 extra hit and 3% healing for each. |
| Death | Last breaths | You catch 1 when a foe falls, and 1 each turn a withered foe is still standing. | **Dying Breath** (C, Bolt): A hit that withers the foe for 3 turns.<br>**Inhale** (C, Ward): Spend your breaths to heal 7% for each.<br>**Exhale** (U, Bolt): Spend your breaths: 1 extra hit for each. |
| Mind | A thought that grows on its own | You plant it and wait. Two turns later the foe breaks: it loses 1 hit and cannot strike back next turn. | **Plant Thought** (C, Bolt): A hit that plants the thought.<br>**Spread Thought** (C, Ward): Every thought comes due a turn sooner, and one spreads to a second foe. |
| Song | Verses that must differ | A Song skill different from your last one adds a verse. Repeating yourself adds nothing (Sing a Verse always adds one). | **Resounding Chorus** (U, Bolt): With 2 verses or more, spend them: a hit, and every other foe loses 1. |
| Blood | A debt | You borrow from your own health and must win it back. | **Blood Debt** (C, Ward): Pay 8% of your health. Your attacks gain 20 for 3 turns.<br>**Collect Debt** (C, Strike): A bleeding foe pays back everything you are owed. Any other foe pays half. |
| Binding | Knots (every mark counts) | You do not keep a count. Every different mark on a foe is a knot, whoever put it there. | **Fraying Curse** (C, Bolt): A hit that curses the foe for the fight and opens its guard for 2 turns.<br>**Unravel** (U, Bolt): 1 extra hit for each different mark, up to 3. The marks end. |
| Spirit | A circle of three guests | They take turns, one each turn: the Aunt blocks part of a blow, the Soldier hits for 1, the Midwife heals 6%. | **Spirit Circle** (C, Ward): The guests stay for the fight.<br>**Urge Spirits** (C, Guard): The guest whose turn it is acts, and so does the next. |
| Space | Saved moments | You put a turn away and take it out later. | **Save a Moment** (C, Ward): Guard, and save 1 moment, up to 2.<br>**Spend a Moment** (C, Move): Spend 1 for a second move, with 10 on your attacks for 2 turns. |

### Joined skills

| Affinities | Skill | Form | What it does |
|---|---|---|---|
| Shadow + Wind | Blinding Gust | Move | No blow lands this turn, and every foe is blinded for a turn. |
| Wind + Growth | Scatter Seeds | Bolt | A hit. Every mark on that foe blows onto all the others. |
| Storm + Frost | Frozen Lightning | Bolt | 1 extra hit on a chilled or held foe, and every other chilled or held foe loses 1. |
| Water + Storm | Electrify Water | Bolt | A hit through the water, and every foe is held for a turn. |
| Iron + Flame | Molten Blade | Strike | The foe’s guard is gone for the fight, and it burns. |
| Stone + Flame | Molten Floor | Guard | Whoever swings at you burns for 2 turns. |
| Death + Frost | Deadly Frost | Bolt | A hit that holds the foe for 2 turns and withers it for 3. |
| Life + Water | Healing Rain | Ward | Guard, and heal 10%. |
| Stone + Growth | Wall of Roots | Ward | Whoever swings at you is held, and your defence gains 15 for 2 turns. |
| Iron + Binding | Chain Two Foes | Strike | The foe beside it loses 1 hit too and falls. The first foe’s guard is gone. |
| Beast + Blood | Blood Hunt | Strike | 1 extra hit on a bleeding foe, and heal 6%. |
| Spirit + Beast | Ghost Pack | Ward | For 2 turns after this one, the pack takes 1 hit from a foe each turn. |
| Light + Mind | Cruel Mirror | Bolt | The foe sees what you see: frightened for a turn, confused for 2. |
| Life + Light | Second Dawn | Ward | Heal 8%, or 25% if you are under 30% health. |
| Shadow + Space | Shadow Ambush | Strike | Its guard does not help it, and no blow lands on you this turn. |
| Binding + Space | Pin in Place | Bolt | Held for a turn, and every other mark on the foe lasts 2 turns longer. |
| Mind + Song | Haunting Tune | Bolt | Confused at once. Two turns later the foe loses 1 hit, and the tune moves to another foe. |
| Song + Spirit | Spirit Choir | Ward | For 3 turns your attacks gain 15 and you heal 2% a turn. |
| Death + Blood | Life Harvest | Bolt | If this hit fells the foe, heal 16%. |

### Talents

| Talent | Sort | What it does | Prototype key |
|---|---|---|---|
| Head Start | Plain boost | You start every fight with 1 of your affinity’s own thing: 1 heat, 1 blade, 1 verse. | start |
| Free Combination | Plain boost | Your first joined skill each fight costs nothing. | not tried |
| Learn from Misses | In between | A failed attack gives you 1 of your own thing instead of nothing. | badluck |
| Empty Reserves | In between | While you hold none of it, your attacks and defence gain 5. Spending everything is now a plan. | empty |
| Repeat Combination | In between | Once a fight, use a joined skill again without waiting. | not tried |
| Shared Power | Clever | Clean hits from your other affinities fill your own thing too, so a Frost dart can add a blade. | bothhands |
| Heal Instead | Clever | When you spend it, you may take 8% healing for each instead of the extra hits. | wrongway |
| Spend Early | Odd | Outside a fight, spend what you would start the next one with, for +10 on one roll. | not tried |
| Carry Over | Odd | What you still hold when a fight ends waits for you: 1 carries into the next. | not tried |

## The rules, exactly

Terms: `slip` (no blow lands that exchange), sundered (guards do nothing), the conditions, stances and the bars are `play-types-2.md`'s and `conditions.yaml`'s; a *today* row is the affinity before its play types, in `docs/playtests/kits-2026-12-23.md`. The words in the list are for the player; where they are looser than this table, this table decides. "Stock" means a number in `Fight.counts`. The most is 3 unless given, and an extra hit is never more than 3 from one skill.

| Affinity | Stock | Fills | Does while held | Lost |
|---|---|---|---|---|
| Flame | `heat` | +1 on a clean hit with a Flame skill, except Release Heat and Heat Burst; Build Heat as today | +5 attack each | when spent; Release Heat now spends all it holds, adds only the hits the foe needs, and loses the rest. At 3, each exchange's end costs 4 % HP, never the last HP, but only for a character who holds Release Heat or Heat Burst |
| Frost | `icicle` | as today | +5 defence each | when thrown or broken |
| Water | `tide` | +1 at the end of an exchange in which a foe's blow was above 0 %, landed or not, on top of what Low Water gathers | nothing | when spent |
| Storm | `static` | +1 on a clean hit with a Storm skill, except Release Charge; Build Charge as today | at 3, the next clean Storm hit but Release Charge, which spends as today, does +1 hit, every other standing foe loses 1, and all 3 are spent; that hit adds none | −1 at the end of an exchange spent guarding (move `guard`, with or without a skill) |
| Wind | `momentum` | +1 at the end of an exchange with an attack or a Move skill in it, hit or miss, also one that spent some | a blow's percent is cut by 10 % for each, after block | all, at the end of an exchange spent guarding (unless the stance `keeps` it, as Take Flight's does) or on a cast, an item, a look or talk; a plain flight that fails neither adds nor loses. Then −1 if a blow cost HP |
| Stone | none | | `guards`: exchanges in a row just before this one whose move was `guard` | any other move sets it to 0 |
| Iron | `blade` | as today | nothing | Launch Blades moves the blades it spends to `thrown` (most 3) |
| Growth | `ring`, most 4 | +1 at each exchange's end once Grow Rings is cast, that exchange included | nothing | when harvested |
| Beast | `frenzy` | +1 on any clean attack, plain or skill, 2 with Build Frenzy, none with Release Frenzy | +7 attack each | all, at the end of an exchange whose move was not `attack` |
| Light | `guilt`, on one named foe | +1 at the end of an exchange in which the named foe's blow was above 0 % | nothing | when spent; the name goes when that foe falls, however it falls |
| Shadow | `quiet` | +1 at the end of an exchange with no HP lost to a blow | +5 attack each | all, when a blow costs HP |
| Life | `beat` | +1, and heal 3 %, at the end of an exchange whose move kind (attack, guard, any other) differs from the one before; the first exchange only sets the kind | nothing | all, when the kind repeats. Steady Heartbeat is a kind of its own |
| Death | `breath` | +1 for each foe that fell this exchange, whatever felled it, and +1 if any standing foe is withered, read before conditions tick; both are added after the tick | nothing | when spent |
| Mind | none | a `thought` on a foe: 3, −1 at each exchange's end, the casting one included; at 0 the foe loses 1 hit and is held for 2, set before conditions tick, so it stops the next blow | | with the foe |
| Song | `verse` | +1 at the end of an exchange with a Song skill that is not the last Song skill used; not Sing the Chorus or Resounding Chorus. Sing a Verse adds its own one, as today, and no second one here, and counts as the last one | nothing | when spent |
| Blood | none | `debt`: the HP Blood Debt cost | | when collected, or with the fight |
| Binding | none | counts the different conditions on a foe, whoever put them there | | |
| Spirit | none | `guest`: Aunt, Soldier, Midwife in turn, one each exchange from the one after the cast | Aunt: 40 added to block that exchange, to 100 at most. Soldier: the first standing foe loses 1 hit at the end. Midwife: heal 6 % at the end | |
| Space | `moment`, most 2 | Save a Moment, +1 | nothing | when spent |

**When a rule is on.** The rule of an affinity runs for a character on the affinity ruleset who holds at least one of its own-thing skills: the new ones in the list, and for the seven old counts the skills that build or throw them (Build Heat, Release Heat; Grow Icicles, Launch Icicles; Build Charge, Release Charge; Turn the Tide, Release the Flood; Take Flight, Dive Strike; Floating Blade, Launch Blades; Sing a Verse, Sing the Chorus). So a character with neither sees no new number. `dawn` (Light) and `dread` (Mind) keep today's rule. The starting 1 of an old count stays; new stocks start at 0.

**Spending.** `needed` spends one for each extra hit the foe still needs after the base hit; `all` spends everything. A clean hit is needed for the extra hits; a miss spends nothing.

| Skill | Spends | Effect |
|---|---|---|
| Heat Burst | all, with 2 or more | +1 hit; every other standing foe loses 1 |
| Icicle Guard | 1 | `slip` for this exchange; each foe that struck is chilled, 2 |
| Drain the Pool | all | heal 6 % each |
| Spark Dodge | 1 | `slip` for this exchange, and a second move |
| Crashing Winds | all, with 1 or more | +1 hit; every foe falls, 2 |
| Hold Firm | | a one-sided stance, taken and ended as any other; an exchange's blows together cost at most 12 % of max HP; −5 attack |
| Waiting Strike | | +1 hit for each of `guards`, to 3 |
| Recall Blades | all of `thrown` | +1 hit if any; they go back to `blade` |
| Harvest Rings | all | +1 hit for every 2, as needed; heal 3 % for each ring |
| Release Frenzy | all, with 2 or more | +2 hits |
| Mark Guilt | | names the move's target, or the first standing foe, with 1 guilt; refused while a foe is named |
| Punish Guilt | needed, on the named foe | +1 hit each; ignores guard on any foe |
| Quiet Step | | `slip` for this exchange; +10 attack, 2 |
| Silent Strike, Exhale | needed | +1 hit each |
| Surging Heartbeat | needed | +1 hit each, and heal 3 % each |
| Dying Breath | | withered, 3 |
| Inhale | all | heal 7 % each |
| Plant Thought | | a clean hit plants a thought (3) if the foe still stands; on a foe that has one it is a plain hit |
| Spread Thought | | every thought −1, to no less than 1; the first standing foe without one gets one (3), also when there was none |
| Resounding Chorus | all, with 2 or more | every other standing foe loses 1 |
| Blood Debt | | pays 8 % of max HP, never the last; adds it to `debt`; +20 attack, 3 |
| Collect Debt | all | on a clean hit, heal `debt` if the foe is bleeding, half if not |
| Fraying Curse | | cursed for the fight; sundered, 2 |
| Unravel | | +1 hit for each different condition, to 3; those conditions end |
| Spirit Circle | | the guests come, for the fight; a second cast is refused |
| Urge Spirits | | the guest due and the next both act this exchange, and the turn moves on by two |
| Save a Moment, Spend a Moment | 1 to spend | a guard that saves 1; a second move, and +10 attack, 2 |

**Refused before the cost** (as `Rejected`, saying why): Icicle Guard, Drain the Pool, Spark Dodge, Inhale, Spend a Moment and Collect Debt with nothing to spend; Urge Spirits with no circle. The others are plain hits when there is nothing to spend.

**What a form already does still counts**, as in MP2.S2: an Uncommon Bolt reaches a second foe, so Heat Burst or Resounding Chorus can hit one twice, and an Uncommon Strike does 1 more. The simulated numbers include both. The effect of a Bolt or a Strike needs a clean hit; that of a Ward, Guard or Move comes whatever the roll, as today.

**Which skills need another.** A new `Skill.needs: str` names a skill the character must hold before this one is offered, drawn from a shard or taught: Icicle Guard needs Grow Icicles; Recall Blades, Launch Blades; Spark Dodge, none; Harvest Rings, Grow Rings; Punish Guilt, Mark Guilt; Collect Debt, Blood Debt; Urge Spirits, Spirit Circle; Spend a Moment, Save a Moment. No skill on this list goes to a character on the class ruleset, from any source.

**Two moves in one exchange.** The exchange counts as an attack if either move was one, else as a guard if either was, else as any other. An exchange that Downs the character, or ends the fight by flight, runs no own-thing end rules. Spark Dodge and Spend a Moment are refused, before the cost, as a second move, as an `extra_move` never grants a third.

**Meeting older rules.** "HP lost" is what is left after a slip, the companion, block and a shell, so a shell keeps Shadow quiet and Wind's momentum. A stance's `no_heal` stops every heal here. Hold Firm caps before a shell takes its part. A hit from Soldier, a thought, a tune, the pack or an overload is no attack, and a foe it fells falls as one felled by `retaliate` does: it triggers nothing further, leaves no mark and adds to no stock except Death's breath when a foe falls to it. A second move may use any of these skills, but ends of exchange run once.

## Joined skills

- `Skill.affinity` is the first of the pair in the list and a new `Skill.joins: str` the second. The loader requires both to differ, `rarity: uncommon`, `cooldown: 3`, and no joined skill in `style_offer`, `own_offer` or a kit. `GameData.shard_skills` and the teachers leave joined skills out.
- **Learning.** At the end of a full rest, a character with both affinities awake and a learned skill from each that is not a cheap basic (`basic_ids`) may be offered it. One offer a full rest, of up to 3 open joined skills not held, drawn on the `world` stream; none while an offer made only of joined skills still waits. A starting kit's skill counts as known. The value of 25 an Uncommon needs does not apply (the owner chose "once you know a skill from each side"). It is never taught by a shard, teacher or discovery.
- **Using.** It counts as both affinities for weaknesses, `conduct`, `shatter`, stock gains, Talents and growth: the better weakness applies once, and growth goes to the lower of the two values. Its rank cap reads the higher of the two values, and it ranks up by training like any other; its roll is unchanged. It leaves no mark but the ones in its line. "The next standing foe" is the next in fight order.
- **On the ground (built with MP2.S12):** Frozen Lightning strikes every other foe on icy ground, chilled or not; Electrify Water holds for 2 on wet ground. Neither needs the ground to work.

Exact effects, where the list is loose. Spans are the number the tag shows.

| Skill | Exactly |
|---|---|
| Blinding Gust | `slip` for this exchange; every standing foe blinded, 1 |
| Scatter Seeds | on a clean hit the target bleeds, 2, if it stands; every other foe gets each condition the target had before the hit, 2, or bleeding, 2, if it had none |
| Frozen Lightning | +1 hit if the target was chilled or held; every other chilled or held foe loses 1 |
| Electrify Water | every standing foe held, 1 |
| Molten Blade | sundered for the fight; burning, 2 |
| Molten Floor | each foe that struck burns, 2 |
| Deadly Frost | held, 2; withered, 3 |
| Healing Rain | heal 10 % |
| Wall of Roots | each foe that struck is held, 1; +15 defence, 2 |
| Chain Two Foes | the target sundered for the fight; the next standing foe loses 1 and is prone, 2 |
| Blood Hunt | +1 hit if the target was bleeding; heal 6 % |
| Ghost Pack | at the end of each of the next 2 exchanges the last standing foe loses 1; refused while it runs |
| Cruel Mirror | frightened, 1; confused, 2 |
| Second Dawn | heal 25 % if under 30 % HP when cast, else 8 % |
| Shadow Ambush | ignores guard; on a clean hit no blow lands this exchange |
| Pin in Place | held, 1; chilled, withered, cursed, sundered and prone already there last 2 longer |
| Haunting Tune | a tune (3) on a clean hit: confused, 2, whenever it lands on a foe; it runs as a thought does but does not hold, and at 0 it moves to the first standing foe without one, again and again |
| Spirit Choir | +15 attack, 3; heal 2 % at each of 3 exchanges' ends |
| Life Harvest | heal 16 % if this hit fells the target |

## Talents

New kinds in `talents.py`. "A stock affinity" is one with a stock in the table above, and such a Talent is offered only to a character holding one of its own-thing skills. With several, the one whose affinity has the highest value counts, then the name first in the alphabet.

| Talent | Kind | Exactly | Offered to |
|---|---|---|---|
| Head Start | `own_start {amount: 1}` | a fight starts with 1 more; guilt names the first foe | a stock affinity |
| Free Combination | `join_free {casts: 1}` | the first joined skill of a fight costs nothing | two affinities that join, both awake |
| Learn from Misses | `own_on_miss {amount: 1}` | an attack whose outcome is `failure` adds 1 | a stock affinity (for Wind a miss adds 1 already: S9 settles what it does there) |
| Empty Reserves | `own_empty {attack: 5, defence: 5}` | while it stands at 0 | a stock affinity |
| Repeat Combination | `join_again {uses: 1}` | once a fight, by choosing it (`talent: true`), a joined skill still waiting may be used | as Free Combination |
| Shared Power | `own_from_any {amount: 1}` | a clean hit with another affinity's skill adds 1; a joined skill that already adds one does not add two | a stock affinity and another awake; not Wind, which any attack fills |
| Heal Instead | `own_heal {percent: 8}` | by choosing it (`talent: true`, any number of times), a skill that spends for hits (Release Heat, Launch Icicles, Release Charge, Release the Flood, Dive Strike, Launch Blades, Sing the Chorus, Heat Burst, Crashing Winds, Harvest Rings, Release Frenzy, Punish Guilt, Silent Strike, Exhale, Surging Heartbeat, Resounding Chorus) spends all it holds and heals 8 % for each: no extra hits, no loss for other foes, no falling. Its own healing is replaced | a character holding one of those skills |
| Spend Early | `own_early {bonus: 10}` | outside a fight, once until the next fight: `pantheon session early` before a check, as `session toll` is after one: +10 on it, and the next fight starts with 1 less | both halves of an old count that starts at 1 (Frost, Storm, Iron, Flame, Song) |
| Carry Over | `own_carry {most: 1}` | 1 held when a fight ends adds 1 to the next fight's start; lost at a full rest | a stock affinity |

A start never passes the most. Rarities: Head Start and Free Combination Common, the others Uncommon. They join the offer of D-197 like the rest: Spend Early counts as one for outside fights, the others as ones for fights.

## Journeys and checks

New tests are in `tests/engine/test_own.py`, `test_joined.py` and `test_own_talents.py`. Each fails at the commit its slice starts from, except J3 and J6, which are guards: see them fail with the switch in `own.py` or the default taken out.

- **J1 Garin's Shadow (S1).** **Given** a copy of the `newtest` save, **when** it takes a full rest, **then** one offer for Wind (Shadow's waits for its new design), once ever, after the play type offers that hold the same skills are answered. **Check:** `test_a_saved_character_gets_one_own_offer_each`, and the run on a copy pasted in the PR.
- **J2 Each affinity (S1 to S7).** Three rows for each: how it fills, what it does, how it is lost, and one row for each skill. **Checks:** `test_<affinity>_own_thing`, `test_<affinity>_own_skills`, and `test_refused_before_the_cost` for those that can be.
- **J3 Both ways off.** **Given** a class character, or one with no own-thing skill, **then** the fight's events are the same as before the slice. **Check:** `test_own_things_stay_off`.
- **J4 Joined skills (S8).** Offered only with both sides known; one a rest; each does its line; counts as both. **Checks:** `test_a_joined_skill_is_offered_when_both_sides_are_known`, `test_joined_skills`, `test_a_joined_skill_counts_as_both`.
- **J5 Talents (S9).** One test for each, and `scripts/balance_talents.py` at 200 seeds.
- **J6 Saves.** A fight saved before the slice still folds. **Check:** `test_old_fights_have_no_own_state`.
- The worst cases: heat at 3 on 1 HP; the last foe falling to a thought, the Soldier or the pack (victory in that exchange); a second move that fells the last foe; an overload with one foe; guilt when the named foe falls to something else.

## What it means for balance

A rough copy of the engine, not the engine: 200 seeds a fight, Level 5, scripted moves. Raw rows: `docs/specs/affinity-own/{own200,join200,tal200}.txt`.

- **Own things.** All 19 kits win at least 81 % of each fight and beat their affinity's "today" row in at least one column. Against an elite 13 win more than today, Flame, Death and Binding the same, and three win less: Growth 88 % (98 today), Beast 88 % (91), Iron 88 % (91). Those three are the ones to tune in their build.
- **Over twice a class bar:** control for Frost (0.92, today 1.15) and Storm (0.65, today 0.58); sustain for Water (4.85). Frost's defense rises from 7.2 to 18.1, just under the line (21.8).
- **Joined skills.** 15 of 19 raise wins against an elite. Scatter Seeds, Electrify Water, Blood Hunt and Life Harvest do not; the first two act on several foes and raise offense, the last two barely move anything and need work.
- **Talents.** Head Start, Learn from Misses, Empty Reserves and Shared Power add 3 to 4 points on average against an elite and at most 10, under D-197's line of 11.8 (that line comes from a different set of kits, so it is a guide). Heal Instead loses when forced every time. The other four were not tried.
- **Kits already in the game, with the new count rules on** (200 seeds, `oldkits.py`): all nine hold. Icicle Rack goes from 90 to 98 % against an elite, Ebb and Flood from 86 to 89 %, Ebb and Flood with Release the Flood from 91 to 94 %; Furnace's defense falls from 6.2 to 4.9 and its offense rises from 1.24 to 1.44. Skydancer, Stormcell, Bladecaller and Versemaker win the same.
- **Changed after the owner's form:** Build Frenzy adds 2 frenzy and Steady Heartbeat never breaks the beat (both did nothing of their own). Beast went from 86 to 88 % against an elite, Life from 81 to 87 %. Release Heat spending all it holds, and `needs`, are not in the test copy.
- **Dropped:** a Talent that raises the most you can hold, by 1 or by 2. At 50 seeds it changed nothing measurable: fights end before anyone holds 3.

## What fell short: automatic reactions

Striking a foe marked by one affinity with another, as in Guild Wars 2 and Genshin Impact. Over 20 pairs and 400 fights of each kind: against a standard foe 83 reactions, 7 before the fight was over; against an elite 161, 44 before the end (`fins.py`). Marks that take a hit, such as burning and bleeding, burn out before they can be used. Not wired in the test copy: Death's refund.

The owner took the recommendation: no automatic reactions.

## What happens to saved characters

Nothing they hold is taken away, and the counts they have take the new rules (form default). A row's `offer` lists the thing's new Common skills and the older Common ones that build or throw its stock (Assumed, so that Flame, Wind and Song, whose only new skill is Uncommon, have something to offer). `offer_styles` makes it after `style_offer`, kept in `style_offered` as `own:<id>`; creation marks it made for the affinities the rite wakes, as it does today. It holds 3 or fewer, leaves out a skill whose `needs` is not held, and with none left to learn it makes no offer. Shadow's holds Quiet Step alone. The Uncommon skills come from shards and teachers at a value of 25, as MP2's do. MP2's `second_offer` stays with MP2.S12.

| Character | Gets |
|---|---|
| Garin | a Wind offer after S1, Shadow's once it is redone; Blinding Gust can be offered after S8 |
| Sarina | Storm and Frost offers after S2; Frozen Lightning after S8 |
| The third (`fresh`) | Growth after S3, Wind after S1; Scatter Seeds after S8 |
| Ddraig | class rules: nothing changes |

## Design

- **Data.** `world/data/own_things.yaml`: one row an own thing `{id, affinity, name, stock?, skills, offer, text}`, so an affinity may have several (owner, 2026-12-23); the numbers in the rules table live there as `params`. `counts.yaml` gains `ring`, `frenzy`, `guilt`, `quiet`, `beat`, `breath` and `moment`. Skill ids are the names in snake case. The new effects are `own_<skill id>` rows of one new kind, `own {does, ...}`, so a skill keeps at most two.
- **State.** `Fight.own: OwnState` with `thrown, guards, debt, guest, pack, choir: int`, `growing, twice: bool`, `named, last_kind, last_song: str | None`, `thoughts, tunes: dict[str, int]`, all empty by default, changed only by a new event `own_changed {field, to, foe?}`. Stocks go on using `count_changed`.
- **Code.** A new module `engine/own.py` holds every rule and is called from a few named places, so other work on `combat.py` meets it seldom: the start of a fight (`effects.ready_counts`), refusals (where a skill's cost is checked), the attack bonus (`magic.bonuses`), the defence bonus (`effects.bonus_of`), extra hits and ignoring guard (`combat._attack`, beside `effects.spending`), block and Hold Firm's cap (where the exchange's percent is worked out), after a clean hit, after a cast, and the end of an exchange (after `effects.gather`). The prototype's hooks are in `affinity-own/prototype.patch`; it is a sketch, not code to copy.
- **On screen.** The chips and tags the fight panel has for counts; no layout changes. A stock's chip shows its number and most; a thought shows its turns on the foe's row, as a condition does. The rule's sentence shows on the sheet beside the count.
- **Order at the end of an exchange:** what `play-types-2.md` "Trace" says, with own things after counts: heat's burn, gains and losses, thoughts and tunes, the guest, the pack; withered is read; then conditions tick, breaths are added and victory is tested.
- **Trace.** Garin once Shadow reaches 25 (23 today), with Quiet Step and Silent Strike, one elite (3 hits). Exchange 1: a plain hit, the elite strikes and hurts: quiet 0, 2 hits left. Exchange 2: Quiet Step for its heavy blow: it misses, quiet 1. Exchange 3: Silent Strike: 2 for an Uncommon Strike, and it falls with the quiet unspent. With a guarding foe or one more hit to go, the quiet is the hit that finishes it. Before 25, quiet is worth its +5 attack. **Worst:** every blow lands; quiet never leaves 0, and Silent Strike is a plain Uncommon Strike.

## Slices

One draft PR each, in a fresh thread. Each moves `RULES_VERSION`, updates HANDOFF, runs the kit report at 200 seeds (`docs/playtests/kits-<date>.md`) and adds its kits to `scripts/balance_kits.py` (policies from `affinity-own/ownkits.py`).

| Slice | What | Skills | Waits on |
|---|---|---|---|
| **MP3.S1** | `engine/own.py`, the data file, the offer; Wind (built 2026-12-23) | 1 | nothing |
| **Shadow** | Held with the rest until the owner's new form; then a slice of its own or with S2 | | the form |
| **MP3.S2** | Storm and Frost | 2 | S1 |
| **MP3.S3** | Growth and Water | 3 | S1 |
| **MP3.S4** | Flame, Iron, Stone | 4 | S1 |
| **MP3.S5** | Beast, Light, Life | 6 | S1 |
| **MP3.S6** | Death, Blood, Binding | 7 | S1, MP2.S10 |
| **MP3.S7** | Mind, Song, Spirit, Space | 7 | S1, MP2.S9 |
| **MP3.S8** | Joined skills and how they are learned | 19 | S1 to S7 |
| **MP3.S9** | The nine Talents | | S8 |
| **MP2.S12** | The ground, with the two joined skills that use it | | MP3.S8, MP2.S11 |

**Side by side.** Two lanes at most: one MP2 slice (S8, then S9, S10, S11, one at a time as before) and one MP3 slice. S1 runs alone in its lane because the others stand on its module. S2 to S5 need nothing from MP2, S6 waits for held harm and scars, and S7 for the waiting rule a thought resembles; its builder reuses `later` if it fits and says so. Both lanes move `RULES_VERSION` and add to `skills.yaml`, `effects.yaml`, `balance_kits.py` and HANDOFF, so the later PR of a pair merges `main` and runs its checks and kits again.

- **The owner tries:** S1, a full rest and a fight with Garin; S2 the same with Sarina; S3 with the third character; S4 to S7, a new character; S8, a full rest with any of the three.

## Alternatives rejected

- **Automatic reactions:** see What fell short.
- **A higher most for some stocks:** measured, no effect.
- **A resource bar for every affinity:** the owner said not all need one, and the weakest job gauges are those added to justify a gauge (research note).
- **One big slice for all 19:** nothing for the owner to try until the end, and one report for everything.

## Risks

- **Most pairs have no joined skill.** 19 of the 171 possible pairs do. All three live characters on these rules have one, but many new characters with two affinities will not. More pairs are a later batch, once the owner has played these.
- **Too much to track.** A character sees only the rules of its own affinities and only with one of the skills.
- **Growth, Beast and Iron** won less against an elite than today in the test copy; their slices tune numbers until each holds within 5 points of today or beats it in offense, defense or sustain by a clear margin, and say which.

## Open questions

- None that stop a slice.

## The test copy

`docs/specs/affinity-own/`: copy the repo to `/tmp/proto`, apply `prototype.patch`, put `own.py` in `src/pantheon/engine/` and `ownkits.py` at the root, then `PYTHONPATH=src python ownkits.py 200 own` (or `join`, `tal`). It keeps the first draft's names; `rename.py` maps old to new.

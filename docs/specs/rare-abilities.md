# Rarer abilities (MF4)

- **Status:** Approved, all 30 (owner, 2026-12-24, in chat: "Ok I approve all build as quickly as possible so I can maybe play tonight"). The round `review-rare-abilities-1` was closed with no answers in it, so every recommendation on it stands. Built slice by slice; what changed from this page is in D-208, "as built". Decision: D-208.
- **Asked** (owner, 2026-12-24): "I want rarer abilities as well please. Again draw on pathfinder in particular and all it's wealth of spells for effects to copy".
- **Reading (Assumed):** skills a character finds in play, on top of the Legendary Talents chosen at creation (D-207).
- **Sources:** `docs/research/2026-12-24-rarer-abilities.md`. Ideas only: names (`docs/names.md`) and wording are ours.

## Problem

- On the affinity rules a Rare needs a value of 50 and Tier 1 stops at 49 (`affinity_rules.yaml`), so Uncommon is the rarest skill a Tier 1 character can learn.
- Nothing above Rare exists, though the ladder goes on to Epic and Legendary (`world/power_tiers.md`, Skills) and `sizes.yaml` has rows for them.
- All 259 Rares use one of the seven Rare-only kinds of D-128. More of the same would read as number bumps, as the owner said of the first ones (D-128).

## Rule for all

- Each has a rule of its own that changes what the player can do. No plain bonuses.
- The limit is the price: a fight, a day, a week, or one at a time. A skill's rank and size row do not apply.
- The engine owns every effect (ENG-01, ENG-02). Those that change what people know or who is alive are recorded as state, not left to the narrator.
- Being fated gives nothing here (D-206, Confirmed).

## Epic: one for each affinity

<!-- epic -->
| Skill | Affinity | What it does | Limit | Pathfinder idea | Can build on |
|---|---|---|---|---|---|
| Pocket Embers | Flame | At a full rest you make 3 embers. Throw one as your move, once a fight: 1 hit on every foe (it was on top of a move; far too strong, D-208 S1). A companion can throw them too, and outside a fight one is a fuse, a signal or a trap. | 3 a full rest | Fire Seeds | `spread`, an item count |
| Frozen Sleep | Frost | Put one living thing or object that does not resist into ice. Time stops for it: a dying friend, a poison, a piece of evidence. It keeps until you thaw it. | one thing at a time | Temporal Stasis | story clocks, people's fates |
| Sweep Away | Water | A wave carries every minion out of the fight. They are alive, they pay no XP or loot, and they may turn up again. | once a day | Tsunami | `away`, without the return |
| Gathering Storm | Storm | A storm grows over four turns: rain (wet ground), wind (blows at you miss 1 time in 4), thunder (no foe can guard), lightning (1 hit on every foe). It rewards a long fight. | once every two days | Storm of Vengeance | `later`, `ground` |
| Ride the Wind | Wind | You and whoever holds on become cloud. You cross a day's road in an hour, unseen, and nothing on the road happens to you. | once a week | Wind Walk | travel time, `pass` |
| Split the Field | Stone | A wall cuts the fight in two. You choose which foes are on your side; the rest reach you three turns later. | once a day | Wall of Stone | `away`, chosen foes |
| Swing a Foe | Iron | Seize one foe by its metal and swing it at another. Both take 1 hit, and the blow it was about to land hits its friend. | once a fight; needs two foes | Enemy Hammer | `throw`, a foe's shown move |
| Tree Road | Growth | Step into a tree and out of another one you have marked before. You can keep three trees marked, and you can leave a fight this way if a tree is near. | once a day | Tree Stride | travel, `sure_flee` |
| Turn into a Hare | Beast | One foe becomes a small, harmless animal for 3 turns. It cannot strike, and any hit turns it back. If it is the last one standing, you have won, and it is yours to question or let go. | once a day; an elite may resist | Baleful Polymorph | `lulled`, `settle` |
| One Law | Light | Forbid one thing for 2 turns: striking, guarding or running. The first foe to do it each turn takes 1 hit, and if you do it, it costs you 30 % of your HP. | once a fight | Forbid Action, Weapon of Judgment | foes' shown moves, `trigger` |
| Send Your Shadow | Shadow | Your shadow goes on an errand alone: follow someone, listen, or bring back one small thing. Until it returns you have no shadow, people may notice, and your Shadow skills roll at -10. | one errand a day | Shadow Projection | `scout`, a job in the background |
| Move a Wound | Life | Take an Injury, a sickness or a poison out of one living thing and put it into another: yourself, someone willing, or a beaten foe. It never just vanishes. | once a day | Withdraw Affliction | Injuries, conditions, remembered deeds |
| False Death | Death | You drop dead, and everyone believes it. The fight ends, nothing is taken from you, and whoever hunts you stops. It lasts until someone who knows you sees you alive. | once a week | Drop Dead | fleeing, grudges, what people remember |
| Take a Memory | Mind | One person forgets one thing: a face, a debt, what you did last night. You remember it for them. If they ever learn of it, it counts as a betrayal. | once a week | Rewrite Memory | deeds people remember (`trust`) |
| Lead the Dance | Song | For 3 turns every foe must do what you do. You attack, and they all strike with their guard down. You do anything else, and none of them strikes. | once a day | Uncontrollable Dance | foes' moves, `no_guard` |
| Spell Trigger | Binding | At a full rest, tie one of your skills to an event you name: the first blow that hurts you, a foe at its last hit, someone opening your door. When it happens, the skill casts itself for free. | one tied at a time | Contingency | `trigger`, any skill you know |
| Fall Upward | Space | Up and down change places for 2 turns, and nobody can reach anybody. Then everyone falls: 1 hit each and knocked down. You are spared if you guarded. | once every two days | Reverse Gravity | `no_blow`, `prone`, `ground` |
| Blood Kin | Blood | Make one willing person your kin. You always know where they are and how they fare. When either of you would go Downed, the other may take half the harm, from any distance. | one person at a time | Sacred Bond, Shield Other | companions, `hold` |
| Borrow a Body | Spirit | Step into someone else. In a fight you play one foe's turn for 2 turns while your own body stands open: it lands 1 hit a turn, an elite 2. Outside one, you walk as them for an hour, and they recall it as a dream. | once a day; an elite may resist | Possession | foes' moves, Leave Your Body |
<!-- /epic -->

## Legendary

<!-- legendary -->
| Skill | Affinity | What it does | Limit | Pathfinder idea | Can build on |
|---|---|---|---|---|---|
| Stop Time | Space | Take three moves while everything else stands still. None of them can hurt anyone, so guard, heal, set things up, or walk away with the thing on the table. | once a week | Time Stop | `extra_move` |
| One More Day | Death, Life or Blood | Someone dead lives again until the next dawn, as themselves. They know it is one day. | once ever for each person | Temporary Resurrection | people's fates |
| Small Wish | any | Cast any Common or Uncommon skill in the game once, whether or not you know it. | once a week | Wish | the skill list, as Morning Gift does |
| Falling Star | Flame or Stone | Call it, and it comes in 3 turns: 5 hits on every foe, and the place is wrecked. You cannot call it back. If you are still there and not guarding, it hits you too. | once a week | Meteor Swarm | `later`, `hasten` |
| Kneel | Light or Song | Everyone who can hear you kneels. Minions stay down and the fight goes on without them; stronger foes lose a turn. A crowd kneels too, and does not forget it, for good or ill. | once a week | Overwhelming Presence | `settle`, what people remember |
| Everyone Believes | Mind or Shadow | Say one false thing. Everyone in the place believes it until the next dawn. Then they know it was a lie, and who told it. | once a week | Fabricated Truth | `persuade`, deeds with a day on them |
| Choose the Weather | Storm, Wind or Water | Set the weather for a whole region for a day. Every fight outdoors starts on the ground it makes, roads close or open, and farmers and fleets notice. | once a week | Control Weather | `ground`, travel, clocks |
| Bottle a Foe | Binding, Iron or Spirit | Seal a foe you have beaten into an object. Break it later and the foe fights one fight for you. After that it is free, and it remembers. | one at a time | Bind Soul | summoned bodies, then a grudge |
| Wake the Giant | Beast or Growth | Something huge gets up. For 3 turns it does 3 hits a turn to whoever is nearest, and on a bad roll that is you. Then it wanders off, and the region has a giant. | once a week | Summon Kaiju | `body`, a story thread |
| Call a Miracle | any, with an Oath kept | Ask your god for one thing, in your own words. They answer in their own way, and then they ask for something back. You cannot refuse and keep the Oath. | once a month | Miracle | Oaths: requests, favour, Breach |
| Longest Night | Frost or Shadow | The light and the heat go out for 4 turns. Anyone who did the same thing as last turn freezes for the next one, foes and you alike. Learn to keep moving. | once a week | Polar Midnight | `held`, foes' shown moves |
<!-- /legendary -->

"Can build on" is from reading the effect kinds and engine modules, not from a prototype.

## Settled: the recommended answers

1. **When:** an Epic at an affinity of 25 and a Legendary at 40, so both can come at Tier 1 (recommended); Legendaries from Tier 2; or all from Tier 2. Of 400 ordinary starts, 43 % had a strongest affinity of 25 or more (`docs/specs/legendary-talents.md`, Measured).
2. **How found:** Epics from closed rifts, beaten elites and deeds that suit them, each Legendary with its own hunt (recommended); a hunt for every one; or luck.
3. **How many ready:** one Epic and one Legendary, one more Epic at each new tier, changed at a full rest (recommended); two of each; or all.
4. **A second Epic for each affinity:** not before play (recommended), or now.

## Defaults on the form

- Affinity rules only. An earned one is a choice of up to three that fit the character. They cannot be bought or taught. A Legendary with several affinities needs one of them.

## Close to something that exists

| New | Existing | Difference to keep |
|---|---|---|
| Small Wish | Morning Gift (Talent) | the player chooses the skill at the moment of need, once a week |
| Spell Trigger | Stored Spell (Spellblade) | any skill, on an event the player names, not on the next hit |
| Bottle a Foe | Pocket Prison (Space) | kept after the fight, and serves later |
| Send Your Shadow | Shadow Double (Shadow) | works alone and away from the character |
| Frozen Sleep | Kept on Ice (Frost's path) | holds a person or thing in the story, not a fight condition |

## For the build

- **Strength is not measured.** Test each fight one in `scripts/balance_talents.py`'s fights, used in every fight and at its real limit, before it is switched on. Tune the numbers or the limit, not the idea. Likeliest to be too strong (a guess): Sweep Away, Lead the Dance, Falling Star, Stop Time.
- **Limits:** `engine/talent_limits.py` already does once a day and once a week for the one held Talent; a skill needs the same, kept per skill.
- **Learning:** `affinity.learn_refusal` refuses Epic and above. A gate row for each lifts that, but `shard_skills`, teachers and the Morning Gift draw must go on leaving these out.
- **A Rare still needs 50** while an Epic would need 25. The reason to give the player: a Rare is taught, these are found.
- **Deeds and hunts are hidden from the owner,** as titles and jobs are (D-163, D-166): written as canon, shown by count only, checked by a reviewer agent.
- **Story ones:** Take a Memory and Everyone Believes use the deeds people remember (`engine/trust.py`), False Death also grudges (`engine/grudges.py`). Sealed canon is never revealed or undone by one. One More Day is approved with the rest; its slice adds one line on it to `world/power_tiers.md`, Death.
- **Miracles** ask through the Oath requests that exist, and a refusal is a Breach.

## Slices

| Slice | What | Its own module |
|---|---|---|
| MF4.S1 | Groundwork: rows and gates (Epic 25, Legendary 40), limits per skill, one of each ready and the swap at a full rest, one shared call to use a rare skill with a table of handlers, the choice of up to three, a chance from closed rift cores and beaten elites, the page. Pocket Embers, Tree Road | `engine/rare.py` |
| MF4.S2 | Foes in a fight: Sweep Away, Split the Field, Turn into a Hare, Swing a Foe, Lead the Dance, One Law, Borrow a Body, Kneel | `engine/rare_foes.py` |
| MF4.S3 | Time and ground: Gathering Storm, Fall Upward, Falling Star, Longest Night, Stop Time, Spell Trigger, Small Wish, Choose the Weather, Wake the Giant | `engine/rare_field.py` |
| MF4.S4 | People and the world: Frozen Sleep, Ride the Wind, Send Your Shadow, Move a Wound, False Death, Take a Memory, Blood Kin, One More Day, Everyone Believes, Bottle a Foe, Call a Miracle | `engine/rare_story.py` |
| MF4.S5 | A deed that suits each Epic and a hunt for each Legendary (hidden from the owner), then the whole balance report | canon |

- S1 first, alone. S2, S3 and S4 side by side. S5 last.
- **Shared by all:** `skills.yaml`, `schemas.py`, `state.py`, `tools.py`, `ledger_lines` in `ui/cli/app.py`, `version.py`, the play skill. S2 and S3 also share `combat.py`: keep calls there to a line or two. Whichever merges second brings in main and raises `RULES_VERSION` again.
- A skill is live when its slice merges, so the owner can play before all are done. Until S5, Legendaries come from the same rift cores and elites, more rarely (Assumed).

# MP Play types: Spirit, Water and Frost

- **Status:** Approved 2026-12-22 (rounds `spec-approval-play-types-1` and `mockup-approval-play-types-1`: every recommended answer, no veto, no notes). MP.S1 built 2026-12-22; its test holds the wins at 20 seeds, and the 200-seed report holds the lead over the *today* row (D-180). MP.S2 built 2026-12-22: every Water and Spirit kit holds; its test takes about 7 s, because fewer than 20 seeds fail by luck. MP.S3 built 2026-12-23: its tests are in `tests/engine/test_play_types_outside.py`, `test_lasting_line` among them. Closed 2026-12-23; the owner then had a fight start with 1 icicle and the Bear give +15 defence (D-180), so the first guesses for both below are out of date.
- **Planned in:** `docs/research/2026-12-22-affinity-play-types.md` (114 drafts, 6 for each affinity). The owner said yes to planning a first version of three affinities on 2026-12-22. **Decisions:** D-180. **Mock-up:** https://claude.ai/artifact/CStwUsJo5LfEuqZkrK8Knb.
- **(assumed)** marks a first guess that play can change. **(form)** marks the owner's answer.

## Problem

The owner wants "a large list of potential play types for each affinity", where not every affinity has every play type, but each has "options" and "unique and different play styles", and doesn't mind "a large skill list if it gives a lot of versatility". Today a Tier 1 character of one affinity casts one hit spell, over and over, with one guard. Spirit has 7 Common skills to draw from shards, and nothing Uncommon. More skills alone won't fix this: they would repeat the same few effects. So this adds three new rules and only the skills that use them well.

## Goals

- 14 play types (5 Water, 5 Spirit, 4 Frost) that ask for different moves in play, from 20 new skills: 14 Common and 6 Uncommon. The game goes from 822 skills to 842.
- Every fight play type wins at least 75 % of each simulated fight, and beats its affinity's *today* row in the table below in at least one measure. No skill already in the game changes in a fight; four everyday ones gain a use outside fights.
- 3 of the 14 (Coldkeeper, Riverwise, Medium) give a character something to do outside fights that the engine keeps track of.
- Saved games load as they are, and their characters can learn the new skills.

## Non-goals

- Rare skills. A Rare needs an affinity value of 50 and Tier 1 stops at 49 (`affinity_rules.yaml`). The drafts that use one of the seven Rare-only rules (D-128) wait for a Tier 2 list.
- The other 16 affinities. They follow only if the owner likes these in play.
- Changing or removing any skill, class, path or bar.
- Stances and counts for foes or companions.

## Terms

- **Play type:** a few skills that work together. It is a name in this spec and its reports, never shown in play and never stored.
- **Kit:** the 1 to 3 skills a play type is measured with. (`affinity_kits.yaml` uses the word for the free everyday skills that come when an affinity wakes; this spec calls those **starting skills**.)
- **Count:** a number built up in a fight and spent in it (icicles, tide). **Stance:** a lasting way of fighting, one at a time. **Lasting spell:** a spell cast outside a fight that waits to be used or holds until rest.
- **Slip:** an effect that makes every blow miss for a number of exchanges. **Weave:** changing a spell as it is cast (D-139). **Omens:** an Oath gift that shows a foe's next intents. **Teacher, shard, Ledger offer:** the three ways to learn a skill today; Ledger offers come with class levels.
- **Clean hit:** a Triumph or Success on an attack (`CLEAN` in `combat.py`). **Exchange:** one round. **Hit:** one unit of a foe's health; a standard foe has 2, an elite 3, a minion 1.
- **Affinity ruleset:** the experimental rules with no class (D-136). **Value:** 0 to 100 in each affinity; a Common skill needs 10, an Uncommon 25. **Awake:** value 10 or more. **Rite:** the roll at creation that sets every value and wakes two affinities.
- **Water** is shown to players; the id is `tide` (D-088).
- **The bars:** the fixed score a class path must reach in the role it is built for (`role-bars.yaml`, D-113): offense 1.325, defense 10.905, control 0.2678, sustain 1.9949, utility 3.

## The play types

New skills are in bold. C is Common, U is Uncommon.

| Play type | Skills | How it plays |
|---|---|---|
| Frost: Icebreaker | Icicle C, **Locked Joints** U, **Hairline** C | Chill, freeze, then break what is frozen |
| Frost: Long Freeze | **Numbing Air** U, **Locked Joints** U | Chill the whole group, then freeze them one by one |
| Frost: Icicle Rack | **Grow a Fang** C, **All Teeth** C | Guard and grow icicles, then throw them all |
| Frost: Coldkeeper | **Hold the Hour** C, Snowstride C, Frozen Breath C | Outside fights: bear the cold, scout by breath |
| Water: Drowner | Water Lash C, **Lungful** C | The fastest Water hits: a drowning foe loses 1 more hit |
| Water: Washer | Water Lash C, **Clear Spring** C | Heal behind a guard, and outlast them |
| Water: Millwheel | **Round Again** C, **Backwash** U | Let them strike, and pay them back |
| Water: Ebb and Flood | **Turn the Tide** C, **Floodmark** U | Gather in Low Water, spend it in High Water |
| Water: Riverwise | **What the River Saw** C, Water Breathing C | Outside fights: question water, breathe under it |
| Spirit: Exorcist | **Name the Guest** U, Ghost Touch C | Name the foe, and no guard helps it |
| Spirit: Caller | **Aunt's Warning** C, Ghost Touch C | A dead aunt tells you when to duck |
| Spirit: Ghostwalker | **Thin** U, **Cold Hand** C | Blows pass through you; your hand passes through guards |
| Spirit: Host | **Let the Bear In** C, **Let the Thief In** C | Lend your body to a spirit; it helps, and it takes something away |
| Spirit: Medium | Call a Spirit C, **Leave the Chair** C | Outside fights: question the dead, walk ahead without your body |

## Journeys and checks

New tests are in `tests/engine/test_play_types.py` unless named otherwise.

### J1 A count (MP.S1)
- **Given** a fight and Grow a Fang on the sheet, **when** it is used to guard, **then** the count `icicle` rises by 1, to 3 at most, and the fight panel says "Icicles 1 of 3". It rises whatever the roll, as Slip does. **Check:** `test_charge_adds_one_to_three`.
- **Given** icicles, **when** All Teeth lands a clean hit, **then** it does 1 more hit for each icicle spent, and spends only as many as it takes to fell the target. The rest stay. **Check:** `test_release_spends_only_what_it_needs`.
- Nothing is spent on a miss, a success at a cost, or when the foe's guard stops the whole hit. **Check:** `test_release_spends_nothing_without_a_hit`.
- The count ends with the fight. **Check:** `test_count_ends_with_the_fight`.

### J2 A stance (MP.S2)
- **Given** no stance, **when** Turn the Tide is used, **then** Low Water starts: defence +10, attacks −10, and the count `tide` rises by 1 at each exchange's end, to 3. Used again it becomes High Water: attacks +5, and each clean hit spends 1 tide for 1 more hit. When a hit spends the last tide, Low Water returns by itself; used a third time it goes back at once. Each use still guards and costs its mana, also one that ends a stance. The tide held stays through any change of stance. **Check:** `test_turn_the_tide_goes_round`.
- **When** a different stance is taken **then** the first ends. **When** Let the Bear In or Let the Thief In is used while its own stance is up **then** the stance ends. **Check:** `test_one_stance_at_a_time`, `test_a_second_use_ends_a_one_sided_stance`.
- In the Bear (defence +10, attacks +5) no skill that costs mana can be used. In the Thief (attacks +10, a flight always works with no roll) the character can't guard. Both are refused with the reason, before anything is spent. A skill with a `stance` effect is always allowed. **Check:** `test_a_stance_bars_moves`, `test_the_thief_always_gets_away`.

### J3 Outside fights (MP.S3)
- **Given** Call a Spirit, **when** it is cast with purpose `speak` on a spirit, water or a place, **then** any outcome but failure leaves a lasting spell: the narrator gives an answer, and one later `request_check` that uses what was learned gets +15. **Check:** `test_speak_helps_one_check_in_odds_and_roll`.
- **Given** Leave the Chair, **when** it is cast with purpose `scout`, **then** the lasting spell is spent in one of two ways: +15 on one check, or `start_fight` with `scouted: true`, which shows each foe's next two intents beside its present one. **Check:** `test_scout_shows_two_intents_and_leaves_omens`, `test_scout_helps_one_check`.
- **Given** Hold the Hour, **when** it is cast with purpose `endure` against one hazard, such as `cold`, **then** the engine refuses `apply_effect` damage from `hazard:cold` while the spell lasts. Other hazards still hurt. **Check:** `test_endure_stops_a_hazard`.
- One lasting spell for each purpose; a new one replaces the old. All end at a full rest or when a new day starts (`GameState.day` goes up), and a skill can leave one once until then. **Check:** `test_lasting_spells_end_at_rest`, `test_one_use_until_rest`.

### J4 A character of Spirit (MP.S2) **(form)**
- **Given** the affinity rules, **when** a new character is made with Spirit as the second affinity, **then** Spirit wakes at 10 to 17 with its two starting skills and a Common skill to pick. Left at "Rolled", the same seed gives the same affinity values as before (the skills offered can differ, since the pools are larger). **Check:** `tests/engine/test_affinity_rite.py::test_spirit_can_be_the_second`, `::test_rolled_second_is_unchanged` (guard).
- **Then** Spirit shards can drop for that character, and for nobody else. **Check:** `test_awake_rare_affinity_drops_shards`, `test_loot_without_spirit_is_unchanged` (guard).

### J5 Saved games
- **Given** each save on the `saves` branch **when** loaded **then** it folds with no counts, stance or lasting spells, and plays on. **Check:** `test_old_payloads_have_none`, written in MP.S1 and extended by S2 and S3; the builder also loads copies of the saves by hand and pastes the output in the PR.
- **Given** a character on the affinity rules with Frost, Water or Spirit awake, **when** they take a full rest **then** each such affinity that has made no offer yet offers 3 of its new Common skills, and they pick one. Each affinity does this once. **(form)** **Check:** `test_one_offer_for_each_affinity` (MP.S3).

## What it means for balance

**The class bars and role grades don't move.** None of the 75 graded class builds holds a new skill or one that gains an outside use (checked with `loadouts_for`), and no existing skill, effect or number changes. So `role-bars.yaml` stays, and no path is graded again.

**The three affinities get their own report.** The grading only covers classes. MP.S1 adds `scripts/balance_sim.py --kits`, which plays the kits below and writes `docs/playtests/kits-<date>.md`. A kit fails under 75 % wins in any fight, or if it beats its affinity's *today* row in none of the seven columns. (Water's is the plain one; the dodging row is there for comparison and isn't a baseline.) A score over twice a class bar is listed for the owner, not failed.

Measured 2026-12-22 on a throwaway copy of the engine: 200 seeds, a Level 5 character with no armour and rank 1 skills. The policies that choose each move are hand-written, so read these as a first look, not a proof.

| Kit | Offense | Defense | Control | Sustain | Wins: 1 standard foe | Wins: 3 minions | Wins: 1 elite |
|---|---|---|---|---|---|---|---|
| *Frost today* (Icicle, Frost Shell) | 0.79 | 7.2 | 1.15 | 0.08 | 100 % | 96 % | 84 % |
| Icebreaker | 0.98 | 5.0 | 0.29 | 0.01 | 100 % | 99 % | 85 % |
| Icicle Rack | 0.66 | 6.2 | 0.00 | 0.03 | 100 % | 94 % | 88 % |
| Long Freeze | 1.29 | 5.0 | 0.37 | 0.01 | 100 % | 100 % | 86 % |
| *Water today* (Water Lash) | 0.72 | 5.0 | 0.14 | 0.01 | 100 % | 99 % | 78 % |
| *Water today*, dodging with Ebb (for comparison) | 0.72 | 30.0 | 1.05 | 8.80 | 100 % | 100 % | 98 % |
| Drowner | 1.18 | 5.6 | 0.07 | 0.07 | 100 % | 99 % | 89 % |
| Washer | 0.72 | 6.6 | 0.10 | 3.23 | 100 % | 97 % | 81 % |
| Millwheel | 0.72 | 9.2 | 0.05 | 0.36 | 100 % | 100 % | 100 % |
| Ebb and Flood | 0.65 | 7.4 | 0.05 | 0.07 | 100 % | 97 % | 86 % |
| Ebb and Flood with Floodmark | 0.77 | 7.4 | 0.01 | 0.07 | 100 % | 100 % | 91 % |
| *Spirit today* (Ghost Touch) | 0.80 | 4.8 | 0.00 | 0.00 | 100 % | 100 % | 81 % |
| Exorcist | 1.02 | 4.8 | 0.00 | 0.00 | 100 % | 100 % | 82 % |
| Caller | 0.80 | 7.1 | 0.33 | 0.06 | 100 % | 98 % | 88 % |
| Ghostwalker | 0.80 | 10.9 | 0.58 | 0.64 | 100 % | 94 % | 93 % |
| Caller and Ghostwalker together | 0.80 | 10.9 | 0.66 | 0.64 | 100 % | 96 % | 95 % |
| Host, the Bear | 0.58 | 7.3 | 0.00 | 0.06 | 100 % | 99 % | 77 % |
| Host, the Thief | 0.79 | 6.3 | 0.00 | 0.09 | 100 % | 100 % | 89 % |
| *No skill at all* | 0.61 | 4.8 | 0.00 | 0.00 | 97 % | 66 % | 58 % |

- Offense is hits an exchange, defense is exchanges survived, up to 30, against one foe two Tiers up. Control is blows stopped an exchange; several foes strike, so it can pass 1. Sustain is HP healed an exchange, plus a twelfth of what is left after 12 exchanges. The character uses only the kit's skills, plain attacks and plain guards.
- Tuning already done: Aunt's Warning and Thin wait 3 exchanges between uses and don't grow, because with no wait no blow ever landed; the two held together still get hit. Backwash waits 2. Clear Spring guards as it heals, because losing a turn to heal lost 29 % of elite fights. Lungful's first draft (more damage to a fallen foe) added nothing, since a foe is up again before the next hit.
- No kit reaches the offense bar (1.325). Washer passes the sustain bar, and Long Freeze, Icebreaker, Caller and Ghostwalker pass the control bar, as Frost does today. Ghostwalker is just short of the defense bar.
- **Found, and left alone:** Ebb already lets Water dodge every blow, with no wait between uses. Several class skills do the same. Changing that would touch graded builds, so it isn't part of this.

## What happens to saved characters

Read from the `saves` branch on 2026-12-22. No skill they hold is changed or taken away.

| Character | Rules | Has now | Gets |
|---|---|---|---|
| Ddraig (`main`) | Class, Elementalist | Storm and Water skills | New Water and Frost skills can come from skill shards |
| Sarina (`ashes`) | Affinity | Storm, and Frost at 13 | The one-time Frost offer; shards and teachers. The Uncommon ones once Frost reaches 25 |
| The third (`fresh`) | Affinity | Growth and Wind | The offer for Frost or Water at the first full rest after it wakes, if it ever does. Spirit can't wake for them |

On the affinity rules nobody has Spirit, and today nobody can: the rite leaves it at 0 to 4, only an affinity shard could raise it, and those drop for basic affinities only (`loot.py:122`). J4 opens it for new characters.

## Decisions

Recorded as D-180.

1. Three new rules: a count, a stance, and three outside uses.
2. 20 skills, listed below, on both rulesets: `classes: []`, so they come from skill shards, teachers and offers, never from a class's Ledger offers, as the 11 skills of MA.S3 do (D-140).
3. A count goes to 3, is spent only as needed, and ends with the fight.
4. One stance at a time. **No stance lowers defence.** In a trace, −10 defence let two heavy elites Down a character from full health in one exchange. Stances cost attack, or a kind of move, instead. **(form)**
5. Outside uses are cast by name through the `cast` tool that exists, at difficulty Hard for `speak` and `scout`, Routine for `endure`. Leave the Chair, What the River Saw and Frozen Breath are of form Sense, so they can also do what any Sense does today: `find`, `persuade`, and reading a foe in a fight. The skills that serve the new uses are named one by one, not by form: `speak` by What the River Saw and Call a Spirit; `scout` by Leave the Chair and Frozen Breath; `endure` by Hold the Hour, Water Breathing and Snowstride. **(form)** for how much they do.
6. Spirit opens by choice at creation, on the affinity rules only. **(form)**
7. Each character gets one offer for each of the three affinities, so older ones aren't left out. **(form)**

## Alternatives rejected

- **Only new skills, no new rules:** the research found every Rare reuses the same 7 rules, so new names would play the same.
- **All 114 drafts at once:** nothing would be tested in play before it was multiplied by 19.
- **A count that carries between fights:** a full rack before every fight would become the only right way to play.
- **Spend the whole count at once:** simpler, but it punishes saving up against small foes.
- **Outside uses as story only:** the skill would then do nothing the engine knows of, and the narrator could forget it (GAME-04).
- **Spirit from a rare shard in a rift:** keeps it special, but a character would wait many sessions. The owner chose creation instead.

## Risks

- **Too slow to matter.** Fights last about 3 to 8 exchanges in the simulation, so a count that takes 3 turns pays off once. The Icicle Rack wins 88 % against an elite with the lowest offense of the Frost kits; if it feels slow in play, start it at 1 icicle.
- **The Host is thin.** The Bear wins 77 % against an elite, just over the floor. The same character with no skill wins 58 %.
- **The narrator forgets a lasting spell.** Its brief lists each one, and the tool result repeats it.
- **The narrator tells too much.** An answer from `speak` may use only what its brief already holds. It never invents a secret or gives one away early (NAR-02), and the tool says so.
- **More to read each turn.** Lasting spells are at most 3 lines.
- **Other plans are open** (MF.S6c beasts and ally skills, MF.S10 time between adventures, MF.S11 past characters). The rules version and HANDOFF will overlap. Nothing here summons: the Bear and the Thief are stances in the character's own body, end with the fight, and never take a companion's place (S6c's draft rule, D-181).

## Design

### Trace

**A usual fight.** A character with Frost at 18 (value), two standard foes (2 hits each). Exchange 1: Grow a Fang guards; icicle 1. Exchange 2: All Teeth lands on the first foe: 1 hit, needs 1 more, spends 1 icicle, the foe falls; icicle 0. Exchange 3: Grow a Fang; icicle 1. Exchange 4: All Teeth, the second falls. 20 mana.

**The worst case.** A guarding elite (3 hits) with 3 icicles held: the guard takes the 1 hit, so nothing lands and no icicle is spent. Next exchange it doesn't guard: 1 hit and 2 icicles; it falls, and 1 icicle stays. High Water, 1 tide, a foe with 1 hit left: the hit fells it alone, so no tide is spent and High Water stays.

### Data (`canon:` commits)

`world/data/skills.yaml`, all with `classes: []`:

```yaml
- {id: numbing_air, name: Numbing Air, affinity: frost, form: bolt, rarity: uncommon, pool: mana, cost: 8, fx: "Hit + Chill, and the chill spreads to every other foe", effects: [frost_chill, own_numbing_air]}
- {id: locked_joints, name: Locked Joints, affinity: frost, form: strike, rarity: uncommon, pool: stamina, cost: 8, fx: "Hit; a foe already chilled freezes, 2 turns", effects: [frost_freeze]}
- {id: hairline, name: Hairline, affinity: frost, form: strike, rarity: common, pool: stamina, cost: 5, fx: "Hit; +1 hit on a frozen or held foe", effects: [frost_brittle]}
- {id: grow_a_fang, name: Grow a Fang, affinity: frost, form: ward, rarity: common, pool: mana, cost: 5, fx: "Guard, and grow an icicle (up to 3)", effects: [own_grow_a_fang]}
- {id: all_teeth, name: All Teeth, affinity: frost, form: bolt, rarity: common, pool: mana, cost: 5, fx: "Hit, +1 hit for each icicle you need", effects: [own_all_teeth]}
- {id: hold_the_hour, name: Hold the Hour, affinity: frost, form: shape, rarity: common, pool: mana, cost: 5, fx: "Outside fights: one harm, such as the cold or a fever, cannot hurt you until you rest"}
- {id: lungful, name: Lungful, affinity: tide, form: strike, rarity: common, pool: stamina, cost: 5, fx: "Hit; the foe drowns and takes 1 more hit as the exchange ends", effects: [own_lungful]}
- {id: clear_spring, name: Clear Spring, affinity: tide, form: ward, rarity: common, pool: mana, cost: 5, cooldown: 2, fx: "Guard, and heal a little each turn, 3 turns", effects: [own_clear_spring]}
- {id: backwash, name: Backwash, affinity: tide, form: ward, rarity: uncommon, pool: mana, cost: 8, cooldown: 2, fx: "Guard; every foe that strikes you is knocked over: its blows are halved, 2 turns", effects: [tide_undertow]}
- {id: round_again, name: Round Again, affinity: tide, form: guard, rarity: common, pool: stamina, cost: 5, fx: "Guard; whoever strikes you takes 1 hit back, 2 turns", effects: [own_round_again]}
- {id: turn_the_tide, name: Turn the Tide, affinity: tide, form: ward, rarity: common, pool: mana, cost: 5, fx: "Guard, and change your water: Low Water gathers, High Water strikes", effects: [own_turn_the_tide]}
- {id: floodmark, name: Floodmark, affinity: tide, form: bolt, rarity: uncommon, pool: mana, cost: 8, fx: "Hit, +1 hit for each gathered water you need", effects: [own_floodmark]}
- {id: what_the_river_saw, name: What the River Saw, affinity: tide, form: sense, rarity: common, pool: mana, cost: 5, fx: "Outside fights: ask water what has passed it"}
- {id: name_the_guest, name: Name the Guest, affinity: spirit, form: bolt, rarity: uncommon, pool: mana, cost: 8, fx: "Hit through any guard; the foe can't guard, 2 turns", effects: [own_name_the_guest, own_name_the_guest_2]}
- {id: aunts_warning, name: Aunt's Warning, affinity: spirit, form: ward, rarity: common, pool: mana, cost: 5, cooldown: 3, fx: "Guard; for 1 turn no blow lands on you", effects: [own_aunts_warning]}
- {id: thin, name: Thin, affinity: spirit, form: move, rarity: uncommon, pool: mana, cost: 8, cooldown: 3, fx: "For 2 turns every blow passes through you", effects: [own_thin]}
- {id: cold_hand, name: Cold Hand, affinity: spirit, form: bolt, rarity: common, pool: mana, cost: 5, fx: "Hit that passes through any guard", effects: [own_cold_hand]}
- {id: let_the_bear_in, name: Let the Bear In, affinity: spirit, form: ward, rarity: common, pool: mana, cost: 5, fx: "Guard, and host the Bear: tougher and stronger, but no skill that costs mana", effects: [own_let_the_bear_in]}
- {id: let_the_thief_in, name: Let the Thief In, affinity: spirit, form: ward, rarity: common, pool: mana, cost: 5, fx: "Guard, and host the Thief: surer hits and a sure escape, no guarding", effects: [own_let_the_thief_in]}
- {id: leave_the_chair, name: Leave the Chair, affinity: spirit, form: sense, rarity: common, pool: mana, cost: 5, fx: "Outside fights: walk ahead as a spirit while your body sits"}
```

`world/data/effects.yaml`. The `own_` prefix keeps an effect off the list a weave (a spell changed as it is cast, D-139) can add to other skills:

```yaml
- {id: own_numbing_air, affinity: frost, name: Numbing Air, kind: spread, params: {condition: chilled, foes: 3}}
- {id: own_grow_a_fang, affinity: frost, name: Icicle, kind: charge, params: {count: icicle, add: 1}}
- {id: own_all_teeth, affinity: frost, name: All Teeth, kind: release, params: {count: icicle}}
- {id: own_lungful, affinity: tide, name: Lungful, kind: condition, params: {condition: drowning, exchanges: 1}, grows: {}}
- {id: own_clear_spring, affinity: tide, name: Clear Spring, kind: regrow, params: {percent: 3, exchanges: 3}, grows: {percent: 1}}
- {id: own_round_again, affinity: tide, name: Round Again, kind: retaliate, params: {hits: 1, exchanges: 2}, grows: {exchanges: 1}}
- {id: own_turn_the_tide, affinity: tide, name: Turn the Tide, kind: stance, params: {sides: [{name: Low Water, gives: {defence: 10, attack: -10}, gain: tide}, {name: High Water, gives: {attack: 5}, spend: tide}]}}
- {id: own_floodmark, affinity: tide, name: Floodmark, kind: release, params: {count: tide}}
- {id: own_name_the_guest, affinity: spirit, name: Name the Guest, kind: condition, params: {condition: sundered, exchanges: 1}, grows: {exchanges: 1}}
- {id: own_name_the_guest_2, affinity: spirit, name: Name the Guest, kind: ignore_guard}
- {id: own_aunts_warning, affinity: spirit, name: Aunt's Warning, kind: slip, params: {blows: 1}, grows: {}}
- {id: own_thin, affinity: spirit, name: Thin, kind: slip, params: {blows: 2}, grows: {}}
- {id: own_cold_hand, affinity: spirit, name: Cold Hand, kind: ignore_guard}
- {id: own_let_the_bear_in, affinity: spirit, name: Let the Bear In, kind: stance, params: {sides: [{name: Bear, gives: {defence: 10, attack: 5}, bars: [mana]}]}}
- {id: own_let_the_thief_in, affinity: spirit, name: Let the Thief In, kind: stance, params: {sides: [{name: Thief, gives: {attack: 10}, sure_flee: true, bars: [guard]}]}}
```

`world/data/conditions.yaml` gains `{id: drowning, name: drowning, effect: lose_hit}`: the same rule as burning. `world/data/counts.yaml` (new): `{icicle: {name: Icicles, max: 3}, tide: {name: Gathered water, max: 3}}`. Players never see "Tide" as a name for Water (D-088). `world/data/purposes.yaml` gains three rows with `skills` in place of `forms`:

```yaml
- {id: speak, difficulty: hard, skills: [what_the_river_saw, y_call_a_spirit]}
- {id: scout, difficulty: hard, skills: [leave_the_chair, y_frozen_breath]}
- {id: endure, difficulty: routine, skills: [hold_the_hour, y_water_breathing, snowstride]}
```

`world/data/affinity_rules.yaml` gains `choosable_second: [spirit]`, `lasting: {check_bonus: 15, intents: 2}` and `style_offer: {frost: [hairline, grow_a_fang, all_teeth, hold_the_hour], tide: [lungful, clear_spring, round_again, turn_the_tide, what_the_river_saw], spirit: [aunts_warning, cold_hand, let_the_bear_in, let_the_thief_in, leave_the_chair]}`.

### Counts and stances (`engine/effects.py`, `engine/combat.py`, `engine/state.py`)

- New kinds `charge {count, add}`, `release {count}` and `stance {sides}`. `charge` and `stance` join `_ON_SELF`; `release` joins `_ON_HIT`. A side is `{name, gives: {attack?, defence?}, gain?, spend?, bars?: list of mana | guard, sure_flee?}`; the loader checks count ids against `counts.yaml` and allows 1 or 2 sides. A weave can't add them, and no other skill uses them yet.
- `Fight.counts: dict[str, int]`, changed only by the event `count_changed {count, to}`. An event that would change nothing is not emitted.
- A stance is one `SelfEffect` of kind `stance` with `left` at `FIGHT` and `params: {side: <index>, ...the side}`. `effects.stance_of(fight)` returns it. Its `gives` is read where `bonus` effects are: `effects.bonus_of` for defence, and the attack bonuses in `magic.py`, so odds and roll agree (GAME-02).
- `release` and High Water run in `combat._attack` on a clean hit, before `_land`. Base hits are what `magic.hits_after_modifiers` gives with every other bonus counted. If base is 0, nothing is spent. Otherwise spend `min(held, hits left − base)`, never below 0; High Water spends 1 at most. A companion's later hit doesn't change it. When both could spend the same count, `release` does, and High Water doesn't.
- High Water falls back to Low Water in the same step that its last tide is spent, whichever of the two spent it. With 0 tide on taking High Water it stays until a clean hit finds none to spend, then falls back.
- `gain` adds 1 in `_end_exchange`, after a companion acts and before conditions tick, if the fight goes on. The exchange in which Low Water starts counts.
- `bars: [mana]` refuses any move with a skill whose pool is mana, also when Iron Breath pays it from stamina; `bars: [guard]` refuses `move: guard` and skills of form guard, ward and wall. Checked with the other fight move refusals, before cost. The Bear's text says the character can still guard without a skill.
- `sure_flee` in the Thief: `effects.sure_flee(state, data, skill)` also returns the stance, with or without a skill. Its three callers (`tools.py:923` and `:2486`, `ui/cli/words.py:57`) then agree: the flight is a Triumph with no roll, and `effect_fired` names the stance with an empty skill. A step such as Thin is still a step.
- What each skill shows, worked out from the fight as it stands: "Icicles +1"; the side this use will take ("High Water"), or "the Bear leaves you" when it will end; both "on you when cast"; and "All Teeth: +1 hit for each of up to 3 icicles" with "on a clean hit", and how many icicles a success would spend on the chosen foe. The Ledger: "Icicles: 2 of 3.", "All Teeth spends 2 icicles.", "You turn to High Water.", "The Bear leaves you."
- `combat.py:732` writes "burns and is down" for every `lose_hit` condition; it takes the words from the condition instead, as does its "from burning", so a drowning foe drowns. The Ledger line at `ui/cli/app.py:560` names every `lose_hit` condition, not only burning and bleeding.
- Rank growth: `release`, `charge` and `stance` don't grow. The cost and the roll do, as for every skill.

### Outside uses (`engine/tools.py`, `engine/lasting.py`, new)

- `schemas.Purpose` gets the three ids and `skills: tuple[str, ...] = ()`; exactly one of `forms` and `skills` is set. `Purpose.serves(skill)` is the one test, used by `_cast_terms`, the insight cast in `magic.py`, `ui/cli/words.py`, and `balance_sim.utility_of`. The two places that print the list, `Cast.purpose`'s description and `tools.py:3165`, name the skills where there are no forms.
- `GameState.lasting: dict[str, Lasting]` by purpose, `Lasting = {skill, target, day}`, and `GameState.lasting_used: list[str]` (skills used since the last full rest or new day). Events: `lasting_set {purpose, skill, target, day}` on any outcome but failure, `lasting_spent {purpose, on}`, and `lasting_cleared {reason: rest | day}`, which empties both. Clearing happens in `_sleep` and, for days, in `calendar.pass_time` when `state.day` goes up. `lasting_set` follows the cast's own `spell_worked`.
- A failed cast costs its mana, leaves nothing, and counts as that skill's use. The refusal reads "<skill> can be used again after a full rest or on a new day".
- `RequestCheck.uses: Literal["speak", "scout"] | None`. Refused with no such lasting spell, for a `trial_hook`, and in a fight. It adds the term `(<skill name>, 15)` to the terms both `_request_check` and `check_preview` build, then emits `lasting_spent` after the roll. A reroll keeps the bonus.
- `StartFight.scouted: bool`. Refused with no `scout` spell. It works for a grudge fight too. It emits `intents_scouted {foe, intents}` with 2 more intents for each foe, drawn as Omens draws them, which fills `intent_queue` and leaves `Fight.foreseen` alone. With Omens later, its draw replaces the queue as today.
- With an `endure` spell up, `apply_effect` damage is refused when the words after `hazard:` equal the spell's target, both trimmed and in lower case. The refusal names the spell. The brief gives the exact name to use, so the narrator can't miss it by accident; if it calls the cold "blizzard", the damage goes through.
- The narrator's brief gains one line for each lasting spell, such as "Lasting: What the River Saw, about the ferry: one check that uses it gets +15 (`uses: speak`)." (**check:** `test_lasting_line` in `tests/narrator/`.) Two sentences in `prompts/narrator.md`: an answer to `speak` uses only facts in the brief, and may be "it doesn't know"; a lasting spell is offered in the closing thought when it fits.

### Spirit at creation

`CharacterChoices.second_affinity: str | None`, `session create --second spirit`, refused on the class rules. The page's create message adds `second=spirit`. `affinity.rite` still rolls the second as today, so the stream is the same; the chosen one takes the `second` span, and the rolled one is drawn as hidden. On the affinity rules `loot.roll_loot` draws its shard's affinity from the basic ones and any `choosable_second` one that is awake. `progression.random_skill_shard` (an elite's remains) treats a `choosable_second` element as having no skills for anyone who holds it at rank 0, so it falls back to the other affinities, as it does today with no Uncommon Spirit skill to find. The narrator still can't name Spirit as a loot affinity.

### One offer for each affinity

`GameState.style_offered: list[str]`. On the affinity rules, at the end of a full rest, for each awake affinity in `style_offer` and not in that list: `skill_offered {level: 0, taught: true}` with 3 drawn on the `world` stream from its row, without those held (none left: no offer), then `style_offered {affinity}`. Creation emits `style_offered` for the affinities the rite wakes, since its own pick already includes the new skills. An affinity that wakes later makes its offer at the next full rest. An offer is picked like the one at creation, and costs nothing.

### Screens

As in the mock-up (`mockups/play-types.html`). The fight panel already shows chips for the character's effects. A stance is one, with what it does: "Low Water: defence +10, attack −10, gathers water". `session.fight_data` adds one for each count above 0: "Icicles 2 of 3" (**check:** `test_count_chip`, S1). The Character tab gets a card, "Spells still with you", only when there is one. The new-character form gets "Second affinity: Rolled or Spirit" on the affinity rules only. `pantheon play` prints the same words.

## Slices

One draft PR each, in this order. Each moves `RULES_VERSION` and adds its Ledger lines (`ui/cli/app.py`).

### MP.S1 The count, and Frost in fights

- **The owner tries:** a new Frost character. Creation gives one Common Frost skill from 3 drawn; a teacher (2 sp a day) gives another. The build thread makes the test run at a seed whose first pick is Grow a Fang, and names it in its report; All Teeth comes from the teacher. Then: guard twice, and throw.
- **Skills:** Numbing Air, Locked Joints, Hairline, Grow a Fang, All Teeth.
- **Checks that fail now:** J1, `test_count_chip`; `tests/test_balance_kits.py::test_frost_kits_hold` (20 seeds, under 5 s; if it takes longer, fewer seeds).
- **Files:** `world/data/{skills,effects,counts}.yaml`, `src/pantheon/world/{schemas,loader}.py`, `engine/{effects,combat,state,version}.py`, `ui/cli/{app,session}.py`, `scripts/balance_sim.py` (`--kits`; the policies are in the scratch copy, below), `docs/playtests/`.
- **Waits on:** MF.S6c, which also changes fights and builds first.

### MP.S2 Stances, Water and Spirit in fights

- **The owner tries:** a new character with Spirit, or with Water and Turn the Tide, which needs no second skill.
- **Skills:** Lungful, Clear Spring, Backwash, Round Again, Turn the Tide, Floodmark; Name the Guest, Aunt's Warning, Thin, Cold Hand, Let the Bear In, Let the Thief In.
- **Checks that fail now:** J2, J4 but its two guards, `test_water_and_spirit_kits_hold`, `tests/test_table_page.py::test_second_affinity_field`.
- **Files:** as S1, and `world/data/{conditions,affinity_rules}.yaml` (`choosable_second` only), `ui/cli/words.py`, `engine/{magic,tools,affinity,commands,loot,progression}.py`, `docs/play/pantheon-table.html`, the play skill's creation step.
- **Waits on:** MP.S1.

### MP.S3 Outside fights, and the offer

- **The owner tries:** resting with Sarina and picking a Frost skill; with Water, asking a river what passed.
- **Skills:** Hold the Hour, What the River Saw, Leave the Chair.
- **Checks that fail now:** J3, J5's offer, `test_lasting_line`, `tests/test_table_page.py::test_lasting_card`.
- **Files:** `world/data/{purposes,skills,affinity_rules}.yaml` (`lasting`, `style_offer`), `src/pantheon/world/{schemas,loader}.py`, `engine/{lasting,tools,state,calendar,magic,combat,commands,progression,version}.py`, `narrator/assemble.py`, `prompts/narrator.md`, `ui/cli/{words,session,app}.py`, `docs/play/pantheon-table.html`, `scripts/balance_sim.py`.
- **Waits on:** MP.S2.

## Verification

- Every push: the local checks in AGENTS.md. Each slice also runs `balance_sim.py --kits` at 200 runs, and MP.S1 runs `--grade` on one path before and after, with the same result.
- End to end: a scripted `pantheon session` run that makes the character of "The owner tries" and plays one fight or scene.
- The scratch copy's policies, skill drafts and patch are kept in the project files, `pantheon-plan/tools/play-types/spec/`. They are a reference, not code to commit as is.

## Open questions

None. The owner settled the four on 2026-12-22: Spirit is chosen as the second affinity of a new character; a stance costs weaker attacks or a kind of move; an outside use gives +15 on one roll or shows each foe's next two intents; each awake affinity of the three makes one offer.

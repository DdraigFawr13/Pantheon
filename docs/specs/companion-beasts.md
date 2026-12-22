# MF.S6c Beasts and ally skills

- **Status:** Draft, waits for the owner's answers (form round `questions-beasts-1`, mock-up round `mockup-approval-beasts-1`). Nothing is built.
- **Extends:** `docs/specs/companion.md` (D-170, slice C, journey J7). Its rules hold here unless this file says otherwise. **Decision number:** D-181, written when the owner has answered.
- **(form)** marks what the owner decides; the text follows the recommendation.

## Problem

The Wildkin's trait is "a beast companion that levels with the character", and Hurrow's Chosen are given one, but both are story text. 46 live rows of `skills.yaml` name an ally or a companion in `fx` (47 with one cut), and none of them touches the companion who has fought beside the character since S6a.

## Goals

- A beast can take the companion's one place, by the same fight rules, and it grows with the character.
- Skills and traits that name an ally do something for the companion, or say why not.
- Without a companion every skill, trait and fight stays exactly as it is.

## Non-goals

- Two companions, a pack that stays, riding, gear for beasts, or beasts for sale.
- Creatures made by a skill: summons stay as they are, and golems or raised dead belong to the play types work (D-180, PR 171).
- Written companions (S6d). Healing that shortens the 3 days hurt (the owner's answer in D-170 (4)).

## Terms

- **Beast:** one animal bonded to the character: a name, a kind (free words, such as "marsh wolf"), a way to fight, and tricks. It has no trust, values or story, is not an `Npc`, and never leaves by itself.
- **Way:** `fang` has the blade's hits and acts, `hide` the shield's acts with 5 hits instead of 6. No beast mends.
- **Trick:** one thing the player picks for the beast as they level.
- **Beside you / waiting:** a beast has the companion's place, or waits safely out of play while a person has it or nobody does.
- **Ally part:** what a skill does for the companion, on top of what it does today.
- **Summon:** today's `summon` effect.

### A beast is not a summon

| | Summon | Beast |
|---|---|---|
| What it is | A timed effect on the character (`Fight.self_effects`) | Part of the character's life (`GameState.beast`) |
| Lasts | Some exchanges, never past the fight | Until it is lost |
| Can be hit, ordered or hurt | No | Yes, by the companion rules |
| Makes the fight bigger | No | Yes, as a person does |
| How many | As many as skills allow | One, in the companion's place |
| Ally parts reach it | No | Yes |

The rule for later work: only a person or a bonded beast may set `Fight.ally`. Anything a skill makes, with a body or not, ends with the fight, never fills or empties the companion's place, gets no ally parts, and is never called a companion or a beast of yours on the page. A character can have both at once.

## Journeys and checks

New tests in `tests/engine/test_beasts.py` and `tests/engine/test_ally_skills.py`. All fail at the starting commit except guards.

### J1 A beast bonds
- **Given** someone entitled to a beast with none (below) **when** the narrator calls `offer_beast`, **then** the player sees an offer with its kind and way, and only the player's yes bonds it; the player then names it. A no costs nothing, and another may be offered from the next day. **Check:** `test_wildkin_beast`, `test_hurrow_beast`, `test_only_the_player_bonds`, `test_offer_beast_refusals`.
- **Entitled:** a Wildkin or its three evolutions; Hurrow's Chosen (`beast_companion`); **(form)** on the affinity rules, a character whose Beast value is 25 or more. An entitlement that ends later does not take the beast away.

### J2 It fights and grows
- **Given** a fit beast beside the character **then** a fight takes it in as it takes a person: it acts, takes blows, is ordered, makes the fight grow, and falls hurt for 3 days. **Check:** `test_beast_fights_by_the_companion_rules`.
- **(form)** **Given** level 3, 6 and 9 **then** the player picks one trick each time from those left; a beast bonded later starts with the picks its character's level has earned. **Check:** `test_tricks_by_level`, one test for each trick.

### J3 One place
- **Given** no fight and nobody left behind **when** the player says so **then** the beast waits, or comes back, at no cost. Accepting a person sends the beast to wait. Calling the beast while a person is along is refused with the reason "part with them first". **Check:** `test_beast_and_person_share_one_place`.

### J4 It can be lost
- **(form)** **Given** the beast is down when the character flees or meets a Reckoning **then** the 7-day search opens as for a person, and keeps the place taken as theirs does; `session companion part` gives it up. Past it the beast is lost, and a new one may be offered 7 days later. **Check:** `test_lost_beast_and_the_next_one`.

### J5 Ally skills
- **(form)** **Given** a companion in the fight, person or beast **when** a skill with an ally part has a clean outcome **then** the character gets what the skill gives today and the companion gets the ally part, at no extra cost. **Check:** `test_every_ally_skill_is_mapped` (all 46 live rows are in the mapping or on the story-only list with a reason), `test_every_ally_part_fires` (each mapped skill, cast cleanly in a real fight, changes something for the companion by the next drawn blow or act), `test_ally_part_shows_in_the_preview`.
- **Guard:** with nobody in the fight, a use of each of the 46 gives the same events as before. **Check:** `test_ally_skills_alone_unchanged`.

### J6 Traits
- **Given** a companion in the fight **then** Bulwark, Sworn Edge and Rally work for them (Design). **Check:** `test_bulwark_takes_a_blow`, `test_sworn_edge_heals_by_touch`, `test_rally`.

### J7 Old saves
- **Given** each save on the `saves` branch as of the build **then** it loads with no beast and plays on. An existing Wildkin is entitled at once. **Check:** `test_old_payloads_have_no_beast`, and the builder loads copies by hand.

## Design

### Tricks (names and numbers are first guesses)

| Trick | What it does |
|---|---|
| Sure Bite | Once a fight, its first miss hits instead |
| Tough | 1 more hit before it is down |
| Quick | +10 to its chance to hit |
| Bring Down | Its first hit of a fight leaves that foe Prone for 1 exchange |
| Good Nose | +10 on Survival checks while it is beside you and fit |
| Finds Its Way | Left behind, it comes back hurt on the 7th day unless you find it first |

### Ally parts: `world/data/ally_skills.yaml`

Keyed by skill id: `{part, ...}`, `{named: true}` or `{story: reason}`. A part comes with a clean outcome and never touches the character's own numbers. Casting a part again replaces the one of its kind; different kinds add up.

| Part | Effect on the companion | Skills |
|---|---|---|
| `mend {hits}` | Gets back hits, up to what they started with; not while down | 1 hit: Lullaby, Grave Bond, Bloom, Tonic, Hearthfire, Rally Cry, Holy Ground. 2 hits: Lay On Hands, Mass Heal, Circle of Mercy |
| `raise` | Down: up again with 1 hit, once a fight. Still hurt afterwards | Revive |
| `shield {blows}` | The next blows drawn to them take 1 hit less each | 1 blow: Ancestor's Hand, Hallowed Stand, Last Bastion. 2 blows: Field Repair. 4 blows: Sworn Shield |
| `take {percent, blows}` | The next blows drawn to them cost them nothing, and that percent of each lands on the character after the block | 100 %, 1 blow: Bulwark, Intercept. 50 %, 1 blow: Aegis. 50 %, 3 blows: Shield Brothers |
| `steady {amount, exchanges}` | Added to their chance to hit | +10 for 3 exchanges: Steady Note, Pinned in Light, Blessing, Spotter. +10 for 1: Lucky Charm, Spirit Guide. +20 for 1: Flank |
| `sharpen {exchanges}` | Their hits take 1 more | 1 exchange: Charge. 3 exchanges: Heat Treat, Weak Point |
| `again` | They act once more this exchange | Orders |

- **Why `shield` and `take` count blows, not exchanges:** a clean guard blocks 100 percent (`combat.yaml` `block_percent`), so no blow is drawn in the exchange that casts one (`combat.py`, `companion.draw`). They wait for the next blow that is drawn, and end with the fight.
- **Order when a blow is drawn:** the Bulwark trait, then `take`, then `shield`. Only the first that applies is used up.
- **Surge:** a part from the first move is up at once; `again` waits for the companion's act after the second move. **Downed:** the character casts nothing, so parts already up just run on.
- **Mend skills** apply the ally part before `_cast` returns early for a character with no wounds.
- **Bonded Beast** (the skill): while it is known, the beast has 1 more hit.
- **Off the Leash** is `named`: its summon works as today, and with a companion up in the fight the summary says it is them striking. Alone, or with them down, it says "a beast answers", never "your companion".
- **Story-only, 13:** Marching Song, Swap, Doorway, Mark the Trail, Bellcall, Pilgrim's Road (movement, signs and travel: a fight has no places); Hot Meal, Resupply, Work Song (used outside fights, or restore what a companion does not have); Banner, Purify, Watchful (a companion has no conditions and is never ambushed); Righteous Fury (it pays the character, and would need a rule of its own).
- Rows that name "your beast" without an ally word (Pack Hold, Pack Tactics, Guardian Beast, Twin Strike, Dragged Down) keep their effects; the summary names the beast when it is there.
- The mapping is by skill id, so a character on the affinity rules who learns one of these gets the same.

### Traits

- **Bulwark** (Warden and evolutions): a button that stays on until tapped off or the fight ends, no cost. While on, the first blow each exchange drawn to the companion lands on the character instead.
- **Sworn Edge** (Oathknight and evolutions): a button; once an exchange, 5 mana gives the companion back 1 hit, with the next move.
- **Rally** (Marshal and evolutions): the companion has +5 to hit, always; once a fight a button makes them act again.
- They travel with the next move as orders do (D-170 (10)): `fight_move` gains `ally_trait: bool | None`: for Bulwark true turns it on and false off, for the others true uses it with this move, and left out changes nothing. Refused without such a trait, or when Rally is spent or the mana is short, before anything is recorded. Class traits need a class, so the affinity rules have none.

### State, events, tools

- `GameState.beast: Beast | None` = `{name, kind, way, tricks, hurt_until, since_day}`, `beast_lost_day`, `beast_offer`. `Companion.npc` becomes optional and `Companion.beast: bool = False` says the beast has the place, so the search, hurt and order code is shared. `with_you` stays people only (trust, values, story, deeds and visits read it); a new `beside` returns either.
- `Fight.ally` gains `beast: bool = False` and the running parts. Old payloads fold unchanged.
- Events: `beast_offered`, `beast_declined`, `beast_bonded`, `beast_named`, `beast_trick {trick}`, `beast_waits`, `beast_called`, `ally_part {skill, part, ...}`; falling, searching and losing use the `companion_*` events with `npc: null` and `beast: true`.
- Narrator tool `offer_beast {kind, way}`, refused in a fight, while Downed, while another offer is open, or when not entitled. The due material says when one is owed and that its kind must fit the place. The beast shows as `With you:` or `Waiting:`; the narrator may give it habits, never words.
- Player commands: `session beast yes|no|name <name>|trick <id>|wait|call`. Everything rolled stays on the `companion` stream. An unanswered offer lapses as a person's does. Until it is named the beast goes by its kind, and a trick not picked yet blocks nothing. A character with no levels (Unwritten) has no picks.
- The page, as in `mockups/companion-beasts.html`: the companion row serves a beast; a trait adds one full-width button under the three orders; the beast heads the People list, marked "With you" or "Waiting", with a wait or call button. Offers use the offer card, names the naming card.
- `world/` changes (`ally_skills.yaml`, the beast numbers in `companions.yaml`) go in a `canon:` commit; the owner's form is the approval.

### Strength

D-170's band is 0 to 15 points above fighting alone, averaged over six fights. A scratch run (2026-12-22, scripted player, 15 of the 75 loadouts at Level 5, seeds 1 to 24, 360 fights a cell):

| | Win, mean of six | Above alone |
|---|---|---|
| Alone | 78.1 % | |
| Fang, no tricks | 86.3 % | +8.2 |
| Fang, Sure Bite, Tough and Quick | 90.6 % | +12.5 |
| Hide, no tricks | 89.1 % | +11.0 |
| Hide, the same three tricks | 95.1 % | +17.0 |
| Person (blade), ally skills in steady use | 89.0 % | +10.9 |
| Person (shield), the same | 93.0 % | +14.9 |
| Person (mender), the same | 93.2 % | +15.1 |

"Steady use" is a stand-in: 1 hit back every second exchange and one more act every fourth, on top of the player's normal moves. The script is `beast.py` in the project folder `pantheon-plan/tools/beasts/`; it used 6 hits for hide. Two rows are over the band: hide with three fight tricks (so hide starts at 5 hits here, not measured yet) and a mender with ally skills in steady use. The stand-in leaves out `shield`, `take`, `steady`, `sharpen` and Rally. The build extends `scripts/companion_sim.py` with both ways, all three tricks, and loadouts that really hold and use ally skills, and `--check` holds every one of those rows to 0 to 15. Only this slice's numbers are tuned (ways, tricks, parts, traits), never the three person styles the owner has approved; the band is not widened.

## Alternatives rejected

- **A beast as an `Npc`:** least code, but trust, values, deeds, gossip and visits would all need an exception for it.
- **A beast as a long `summon`:** it could not be hit, ordered or hurt, and would blur the line above.
- **A beast beside a person:** settled in D-170 (6), one place.
- **Ally parts written into `effects`:** a signature acts on the character or a foe, and a skill holds at most two.

## Risks

- **Ally skills break the band.** The check above runs on real loadouts before merge.
- **Too many taps.** Traits and orders travel with the move; tricks come three times in ten levels.
- **The narrator treats a summon as the beast.** The `With you:` line names the beast, and the prompt says a summon is not it.

## Slices

One build, one PR: J1 to J7. If it passes one session, it is cut at J4: beasts first, then ally skills and traits, each leaving the game working.

- **The owner tries:** a new Wildkin with a beast, or an ally skill on a companion.
- **Files:** `world/data/ally_skills.yaml`, `companions.yaml`, `world/schemas.py`, `loader.py`; a new `engine/beasts.py`; `engine/companion.py`, `state.py`, `combat.py`, `effects.py`, `tools.py`, `progression.py`, `version.py`; `narrator/assemble.py`; `ui/cli/session.py`, `app.py`; `docs/play/pantheon-table.html`; `prompts/narrator.md`; the play skill; `scripts/companion_sim.py`.

## Verification

The local checks, `companion_sim.py --check`, and `balance_sim.py --grade` unchanged against `main` for the loadouts that hold an ally skill. The full narrator suite is not run (about 1.7 million tokens); the shared run covers the new prompt lines.

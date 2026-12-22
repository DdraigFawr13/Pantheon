# MF.S6 One companion: an ally with their own mind

- **Status:** Draft
- **Planned in:** D-161 (feature 2 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md`. Open choices are on round `spec-approval-companion-1`. **Decisions:** D-170 (written on approval).
- Items marked **(form)** follow the recommended answer and change if the owner picks another.

## Problem

The character always fights alone. Senna joined a fight in run `main` and the engine had no place for her (`docs/playtests/2026-12-01-fight-playtest.md` finding 8). 47 of the rows in `skills.yaml` name an ally or a companion in `fx`, the Wildkin's Bonded Beast is story text only, and so is the beast Hurrow's Chosen are given (`oaths.yaml`, `beast_companion`). MF.S5 gave people trust and memory, but nobody can act on it by coming along.

## Goals

- One person the character has won over can travel and fight beside them. The engine owns their turns, numbers and state.
- Having them makes fights shorter and safer, and hard fights can still be lost (Measured). The solo role bars (D-113) do not move, because a character without a companion plays exactly as today.
- They have opinions the player can see the reasons for, and a story of their own.

## Non-goals

- A party. There is one place, for a person or a beast.
- Romance (D-015's "after" list), and gear, levels or a skill list for the companion.
- A second trust number. How a companion sees the character is `Npc.trust` (`engine/trust.py`, D-167).
- Vows, homes, downtime and grudges (S7 to S11).

## Terms

- **Companion:** the one person or beast travelling with the character. **Style:** how they fight on their own: `blade`, `shield` or `mender`.
- **Act:** what the companion does in one exchange: `strike`, `cover`, `tend` or `back`. **Order:** the player's choice of act.
- **Hits:** what a companion can take before they are down, as foes have. **Hurt:** down in an earlier fight and not fit yet.
- **Word:** how a person sees the character, `Npc.disposition` (D-167). **At commit:** in a new `companion.settle`, called wherever `titles.settle` is, so session play and `pantheon play` both run it.
- **Values:** (slice B) one thing the companion cares about and one they can't stand.
- **Place at the end of the exchange:** where a `summon` strikes now (`effects.summoned`, called in `combat._end_exchange`): after the foes' blows and before conditions tick.

## Journeys and checks

All tests are new and fail at the starting commit, except guards. Slice A tests are in `tests/engine/test_companion.py` unless named otherwise.

### J1 Someone joins (slice A)
- **Given** a Friendly person and a `request_check` this turn with `asks` naming them that did not fail (a success at a cost counts), **or** a Trusted person and no check, **when** the narrator calls `offer_companion`, **then** the player sees an offer with name and style, and only `session companion yes` makes them the companion. **Check:** `test_friendly_needs_a_yes_roll`, `test_trusted_needs_none`, `test_only_the_player_accepts`.
- **Then** the engine refuses the offer for: someone unknown, below Friendly or holding an open betrayal; the rival; a Vessel; someone lost; anyone more than one Tier above the character; while there is a companion, an open offer or a fight, or while the character is Downed. **Check:** `test_offer_refusals`, one case each, asserting the reason given.

### J2 They fight (slice A)
- **Given** a fit companion **when** a fight starts **then** they are in it with their style's hits and their next act is shown before the player moves; each exchange they do that act, and some blows go to them instead of the character. **Check:** `test_companion_acts_each_exchange`, `test_blow_drawn_costs_the_companion_not_the_character`, `test_order_changes_the_act`.
- **Guard:** with no companion, a fight at a fixed seed gives the same events as before. **Check:** `test_solo_fight_unchanged`, against an event list recorded at the starting commit.

### J3 They fall (slice A)
- **Given** a companion at 0 hits **then** they are out of the fight and hurt for 3 days; while hurt they travel but do not fight. **Check:** `test_down_then_hurt_then_fit`.
- **(form)** **Given** they went down in this fight **when** the character flees it or meets a Reckoning **then** they are left behind: a search opens with 7 days to find them, and past it they are lost for good. Someone already hurt who was not in the fight comes along. **Check:** `test_left_behind_opens_a_search`, `test_search_lapses_and_they_are_lost`, `test_found_in_time_returns_them_hurt`, `test_search_needs_a_check`.

### J4 They part (slice A)
- **Given** a companion who is not left behind **when** the player says `session companion part`, or outside a fight their word is Wary or Hostile at commit **(form)**, or a betrayal is remembered, **then** they leave, stay in the People list with their trust, and the Ledger says why. When their word drops to Neutral, the narrator's material holds one warning for that drop. **Check:** `test_part_by_choice`, `test_neutral_warns_once`, `test_leaves_when_wary`, `test_betrayal_ends_it`.

### J5 They have opinions (slice B)
- **Given** a deed the companion knows of **when** `remember_deed` marks it as touching a value **then** its size is 5 larger in its own direction, so a help that touches what they care about is 15 (`trust.remember` already caps a day by the largest deed). `cares` goes only with a warm kind and `cannot_stand` only with a cold one; anything else is refused with a reason. **Check:** `test_value_makes_a_deed_count_more`, `test_value_mismatch_is_refused`.

### J6 Their story (slice B)
- **Given** a companion for 3 days **then** the engine deals one story of 3 steps from the hidden pool that fits their style and values; a step opens at least 5 days after the last one closed, the third only when they are Trusted. **Check:** `test_story_deals_and_paces`, `test_third_step_needs_trust`, `test_story_text_never_on_the_page` (guards what the owner must not see before play).
- **Given** the third step ends well **then** they gain a bond: once a fight, the first of their hit rolls that misses hits instead. **Check:** `test_bond_once_a_fight`.

### J7 Beasts and ally skills (slice C)
- **Given** a Wildkin (or its three evolutions), or Hurrow's Chosen, **then** a beast can take the companion's place by the same fight rules. It has no trust and never leaves on its own; the player may leave it behind to bring a person and call it back later. **Check:** `test_wildkin_beast`, `test_hurrow_beast`.
- **Given** a companion in the fight **then** the listed ally skills and the Warden's, Oathknight's and Marshal's traits do for them what their text says. **Check:** `test_every_ally_skill_is_mapped` (each row is in the mapping or on a story-only list with a reason), and one test for each mapping kind.

### J8 Old saves (slice A)
- **Given** each save on the `saves` branch as of the build **when** loaded **then** it folds with no companion and plays on. **Check:** `test_old_payloads_have_no_companion`; the builder also loads copies of the three saves by hand.

## Decisions

Proposed; recorded as D-170 on approval.

1. **(form)** Anyone the character has won over can come if the narrator judges they plausibly would, not only people written in advance.
2. **(form)** Strength is modest: the numbers in Design, measured below.
3. **(form)** They act on their own by style; the player may change the act before any move, at no cost.
4. **(form)** Down means hurt for 3 days. They are only lost if left behind and not found within 7 days, or if the player gives up the search.
5. **(form)** They say what they think, warn at Neutral and leave at Wary. They never refuse an order or turn on the character.
6. One place, for a person or a beast. A Wildkin brings one or the other.
7. XP, loot and foes stay as they are. The narrator's prompt says not to add foes because a companion is there.
8. A companion counts as present for every scene, so they always `saw` a deed unless the scene parts them.
9. The style is the narrator's pick from the person's role; the engine only checks it is one of three.
10. Their story is written by Claude, checked by a reviewer agent and kept from the owner, like jobs (D-166).
11. An act and an order never cost a turn or a round trip: the order travels with the player's next move.

## Alternatives rejected

- **Written companions only:** better scenes, but the people the owner already likes could never come, and a run that misses them has nobody.
- **The companion as a second character sheet:** the player would run two sheets on a phone, and every skill rule would need a second owner. It would fail on session length.
- **A permanent `summon` effect on the character:** almost free to build, but a summon cannot be hurt, ordered, or leave.
- **An equal partner plus one more foe in each fight:** measured below; three of the six fights go worse than alone, and the companion falls more often.
- **Killing them at 0 hits:** one bad roll would end a story that took hours.

## Risks

- **Fights become too easy.** The bars are solo. Slice A adds a companion column to `scripts/balance_sim.py` and holds the win rate and HP gains near the table below.
- **Slower turns.** Nothing here adds a narrator call in a fight; joining adds one tool call, once.
- **The narrator speaks too much for them.** The prompt allows one opinion a turn, and never an answer the player should give.
- **People feel thin without a written past.** The hidden story (slice B) is the remedy; until it lands they have trust, values and deeds only.
- **A deed counted twice** by S5 and by values: values change the size of the one deed; they never add one.

## Design

### Measured

A throwaway probe put a companion into `scripts/balance_sim.py`'s fights: all 75 class and path loadouts at Level 5, seeds 1 to 8, so 600 fights in each cell (policy `path-first`, 2026-12-22). A cell gives fights won and the character's average HP left, with a lost fight as 0 or close to it. It ignores Tiers between companion and foe, trust, and orders; a Trusted blade (60) falls between the blade and stronger blade columns. It drew blows before the block, so in play companions fall somewhat less often. Mean length over the six fights: 5.8 exchanges alone, 4.2 with a blade, 5.3 with a shield, 5.4 with a mender. "Down" is how often the companion fell, over the six fights.

| Fight | Alone | Blade | Shield, 5 hits | Mender | Weaker blade (25/10) | Stronger blade (80/35) | Stronger blade, one more foe |
|---|---|---|---|---|---|---|---|
| 3 minions | 99 %, 73 | 100 %, 87 | 99 %, 85 | 99 %, 90 | 100 %, 80 | 100 %, 91 | 94 %, 60 |
| 1 elite | 97 %, 76 | 100 %, 88 | 100 %, 84 | 100 %, 91 | 98 %, 82 | 100 %, 90 | 96 %, 69 |
| 3 standard | 69 %, 31 | 89 %, 49 | 86 %, 53 | 89 %, 60 | 82 %, 41 | 93 %, 58 | 58 %, 26 |
| 1 elite, 2 minions | 74 %, 45 | 88 %, 59 | 86 %, 63 | 89 %, 68 | 85 %, 56 | 92 %, 66 | 66 %, 34 |
| 2 elites | 45 %, 24 | 78 %, 45 | 72 %, 44 | 73 %, 50 | 61 %, 34 | 85 %, 55 | 59 %, 27 |
| 2 standard, a Tier above | 63 %, 40 | 87 %, 59 | 81 %, 56 | 85 %, 62 | 74 %, 47 | 96 %, 70 | 72 %, 41 |
| Down, lowest to highest | | 0 to 36 % | 6 to 49 % | 6 to 41 % | 4 to 10 % | 0 to 35 % | 18 to 56 % |

Even the modest companion turns hard fights from uncertain to likely wins, so the owner chooses the strength on the form. The policy is a plain player; a good one wins more.

### Data: `world/data/companions.yaml` (`canon:` commit; numbers are first guesses)

```yaml
heavy_blow_hits: 2        # any other blow that lands on them takes 1
hurt_days: 3
search_days: 7
tier_step: 15             # chance to hit: + or - this for each Tier between them and the foe
trusted_bonus: 10         # chance to hit while Trusted
styles:                   # the first act is what they do on their own
  blade:  {label: a blade,  hits: 3, acts: {strike: {hit: 50, draw: 20}, cover: {hit: 25, draw: 35}, back: {}}}
  shield: {label: a shield, hits: 5, acts: {cover: {hit: 25, draw: 50}, strike: {hit: 35, draw: 20}, back: {}}}
  mender: {label: a mender, hits: 3, acts: {tend: {hit: 25, draw: 20, heal: 8}, strike: {hit: 35, draw: 20}, back: {}}}
values:                   # id, label, and the side it can stand on
  - {id: brought_home, label: people being brought home, side: cares}
  - {id: lied_to, label: being lied to, side: cannot_stand}
```

`hit` is the percent chance to take 1 hit off the first standing foe (or the player's target that exchange, if it still stands); a foe's guard does not reduce it. `draw` is the percent chance, rolled for each foe that would land a blow, that the blow goes to the companion. `heal` is a percent of the character's max HP, rounded up; it does not act while the character is Downed. The hit chance stays within 5 and 95. `back` neither strikes nor draws. A heavy blow is one whose intent is `heavy`. The `values` list comes in slice B with 6 to 8 of each side: plain labels, shown on the page.

### State and events (`engine/companion.py`, `engine/state.py`)

- `GameState.companion: Companion | None` = `{npc, style, since_day, hurt_until: int | None, search_until: int | None, warned: bool}`. Slice B adds `cares`, `cannot_stand` and the story; for someone already travelling, the narrator sets the two values once. `GameState.companion_offer` holds the open offer; it lapses at the next story turn's commit (never at a command's), is checked again on yes, and is refused while an Oath offer is open.
- **States:** fit, hurt (`hurt_until` is a later day), left behind (`search_until` set: not travelling, no new offer to anyone else, trust and betrayal wait until they are found; `part` gives up the search, which loses them), lost (`Npc.gone`; no offers, deeds, asks or visits). `trust.visitor` also skips the current companion.
- `Fight.ally: Ally | None` = `{npc, name, style, tier, hits_left, act}`. `fight_started` carries `ally` only when a fit companion is there, so old logs fold unchanged. The Tier is the higher of the person's and the character's.
- Events: `companion_offered`, `companion_joined`, `companion_declined`, `companion_ordered {act}`, `companion_hit {foe, hits, left}`, `companion_hurt {until}`, `companion_left_behind {until}`, `companion_found`, `companion_parted {reason}` with reason `choice`, `trust`, `betrayal` or `lost`. `companion_hurt` is also kept on the `Npc` (`hurt_until`), so parting and rejoining heals nobody. Hits on foes use `foe_hit` with `source: companion`; healing uses `effect_applied` with `source: companion`.
- Rolls use a new RNG stream, `companion`, so no other stream shifts (D-022). `from_state` already starts a stream the save lacks.
- **Order in an exchange** (`combat.resolve_exchange`). The player's move; a Surge's first move returns here and nothing below runs until the second. Then stray, Slip and block as today. If the block is under 100 percent, each foe that would still land a blow is rolled against `draw`; a drawn foe's share comes out of the damage and the companion loses hits. `acting` and `hitters` stay as they are, so retaliate, triggers and Talents do not change. Then the companion's act, in `_end_exchange` after `effects.summoned`, with the player's target passed in; if a draw has just put them down, they do not act. An act that fells the last foe wins the fight; if no foe stands, only `heal` applies. The heal is added to the HP the summary states.
- A foe the companion fells pays XP, loot and bestiary points as usual, but is not counted in `dropped`, so an Oath's harvest stays for the character's own attacks.
- **Downed:** `downed_exchange` has no blows to draw, so the companion only acts. If they fell the last foe, the fight ends as it does today when a burn does it; a test pins this. On the third Last Breath they do not act.
- Canon's Ally Overcome Condition (`world/power_tiers.md`) is left alone: it needs an ally at the challenge's Tier, three or more above the character, and nobody that far above joins. A person lent for one deed is not a companion.
- Lost people: `Npc` gains `gone: bool`; the People list shows "Lost", and they are skipped by visits.
- `RULES_VERSION` moves in each slice.

### Tools and commands

- `offer_companion {npc, style}`: offered in the narrator's step after checks have rolled. Refusals as J1.
- `session companion yes|no|part`, and the same choices in `pantheon play`. `fight_move` gains `order` (`strike`, `cover`, `tend`, `back`), refused if the style lacks it; it lasts until changed or the fight ends, and a preview keeps it. The page's three buttons add "companion: <order>" to the move it sends next, and the narrator passes it on.
- `request_check` gains `find_companion: true` (`search` already means something hidden) while someone is left behind: Hard, once a day; anything but a failure finds them, hurt. The day after `search_until`, `companion.settle` loses them. No narrator tool can find them without the roll.
- The narrator reads one `With you:` line: name, word, style, hurt or fit, and any warning.

### The page

As in the mock-up (`mockups/companion.html`): a companion row above the foes in the fight card with three order buttons, and "With you" plus style and whether they are hurt on their People entry (values join in slice B). The offer uses the existing offer card.

### Hidden stories (slice B)

`world/companions/*.yaml`, loaded as `world/jobs/` is (`world/jobs.py`) and listed in AGENTS.md beside it. A story has an id, the styles and values it fits, and 3 steps, each with a `hook` text and a `way` it can end well. A step opens as a hook with `companion_step`; `resolve_hook` closes it with `kept`. A step that ends badly (`kept: false`) counts as a slight and the story goes on; a bad third step gives no bond. At least 12 stories, and none is dealt twice in a run.

### Beasts and ally skills (slice C, outline only)

Slice C gets its own short spec and form before it is built. It must settle: the beast's record, name, style and growth (canon: it "levels with the character"); how the 46 live rows that name an ally (47, one of them cut) act on a companion, each mapped or on a story-only list with a reason; and how the player calls on Bulwark, Sworn Edge and Rally, which are choices, not passive effects.

## Slices

### MF.S6a Someone at your side

- **The owner tries:** asking someone Friendly to come along, then a fight with them and one order.
- **Checks that fail now:** J1 to J4, J8, `test_table_page.py::test_companion_row`, and a companion column in the balance report. That column uses no orders and Neutral-to-Friendly trust, and passes when each win rate is within 5 points of the Measured table; a wider miss changes the numbers in `companions.yaml` or goes to the owner. It also reports a Trusted row and a Level 15 row, without a bar.
- **Files:** `world/data/companions.yaml`; `world/schemas.py` and `world/loader.py`: its schema; `engine/companion.py`: the rules; `engine/state.py`, `rng.py`, `combat.py`, `tools.py`, `trust.py` (visits skip the lost), `version.py`; `narrator/assemble.py` and `loop.py`: the line and the tool; `ui/cli/session.py` and `app.py`: commands and screen data; `docs/play/pantheon-table.html`; `prompts/narrator.md`; the play skill; `scripts/balance_sim.py`; `docs/architecture.md`.
- **Waits on:** this approval and the mock-up.

### MF.S6b A mind and a story of their own

- **The owner tries:** a companion whose own likes weigh what you do, and the first step of their story.
- **Checks that fail now:** J5, J6. **Files:** `world/companions/`, its loader, `engine/companion.py`, `trust.py`, `state.py`, `tools.py` (`remember_deed` gains `touches: cares | cannot_stand`), prompt, AGENTS.md.
- **Waits on:** S6a.

### MF.S6c Beasts and ally skills

- **The owner tries:** a new Wildkin with their beast, or an ally skill on a companion.
- **Checks that fail now:** J7.
- **Waits on:** S6b, and its own short spec and form.

## Verification

- Every push: the local checks in AGENTS.md. S6a also runs `balance_sim.py --grade` (class and path results unchanged) and the pacing sim.
- End to end: a scripted `pantheon session` run on a new character that recruits, fights, orders and parts. The owner's playtests are on hold, so no slice waits on one.

## Open questions

The five on round `spec-approval-companion-1`, marked (form) above.

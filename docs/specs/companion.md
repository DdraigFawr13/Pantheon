# MF.S6 One companion: an ally with their own mind

- **Status:** Approved (owner, 2026-12-22: "Approved with the changes I wrote" on `spec-approval-companion-1`, "Approve" on the mock-up). All four slices are built. S6d (`docs/specs/companion-written.md`, D-184) changed the pace of J6 from days to turns.
- **Planned in:** D-161 (feature 2 of the owner's list); evidence in `docs/research/2026-12-22-features-worth-adding.md`. **Decisions:** D-170.
- Items marked **(form)** are the owner's answers. Two differ from the draft: anyone can come *and* a few written people come later (S6d), and strength is a near equal with one more foe, or foes scaled to match.

## Problem

The character always fights alone. Senna joined a fight in run `main` and the engine had no place for her (`docs/playtests/2026-12-01-fight-playtest.md` finding 8). 47 of the rows in `skills.yaml` name an ally or a companion in `fx`, the Wildkin's Bonded Beast is story text only, and so is the beast Hurrow's Chosen are given (`oaths.yaml`, `beast_companion`). MF.S5 gave people trust and memory, but nobody can act on it by coming along.

## Goals

- One person the character has won over can travel and fight beside them. The engine owns their turns, numbers and state.
- Fights grow to match them, so having them leaves the odds near fighting alone, a little above (Measured). The solo role bars (D-113) do not move, because a character without a companion plays exactly as today.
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
- **Then** the engine refuses the offer for: someone unknown, below Friendly or holding an open betrayal; the rival on the class rules (on the affinity rules they may come along since D-296); a Vessel; someone lost; anyone more than one Tier above the character; while there is a companion, an open offer or a fight, or while the character is Downed. **Check:** `test_offer_refusals`, one case each, asserting the reason given.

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
- **Given** a companion for 10 turns (3 days before D-184) **then** the engine deals one story of 3 steps from the hidden pool that fits their style and values; a step opens at least 15 turns after the last one closed (5 days before D-184), the third only when they are Trusted. **Check:** `test_story_deals_and_paces`, `test_third_step_needs_trust`, `test_story_text_never_on_the_page` (guards what the owner must not see before play).
- **Given** the third step ends well **then** they gain a bond: once a fight, the first of their hit rolls that misses hits instead. **Check:** `test_bond_once_a_fight`.

### J7 Beasts and ally skills (slice C)
- **Given** a Wildkin (or its three evolutions), or Hurrow's Chosen, **then** a beast can take the companion's place by the same fight rules. It has no trust and never leaves on its own; the player may leave it behind to bring a person and call it back later. **Check:** `test_wildkin_beast`, `test_hurrow_beast`.
- **Given** a companion in the fight **then** the listed ally skills and the Warden's, Oathknight's and Marshal's traits do for them what their text says. **Check:** `test_every_ally_skill_is_mapped` (each row is in the mapping or on a story-only list with a reason), and one test for each mapping kind.

### J8 Old saves (slice A)
- **Given** each save on the `saves` branch as of the build **when** loaded **then** it folds with no companion and plays on. **Check:** `test_old_payloads_have_no_companion`; the builder also loads copies of the three saves by hand.

## Decisions

Proposed; recorded as D-170 on approval.

1. **(form)** Anyone the character has won over can come if the narrator judges they plausibly would. A few written people with bigger stories follow in S6d.
2. **(form)** A near equal. A fight they are in has one more of its weakest foe; where one more does not fit (one foe, all elite, or four foes) every foe takes twice the hits (Design, Growing fights).
3. **(form)** They act on their own by style; the player may change the act before any move, at no cost.
4. **(form)** Down means hurt for 3 days. They are only lost if left behind and not found within 7 days, or if the player gives up the search.
5. **(form)** They say what they think, warn at Neutral and leave at Wary. They never refuse an order or turn on the character.
6. One place, for a person or a beast. A Wildkin brings one or the other.
7. XP and loot stay as they are: the one more foe pays nothing and counts toward no job, creature, feat or grudge. The engine makes the fight bigger; the narrator's prompt says to choose foes as if the character were alone.
8. A companion counts as present for every scene, so they always `saw` a deed unless the scene parts them.
9. The style is the narrator's pick from the person's role; the engine only checks it is one of three.
10. Their story is written by Claude, checked by a reviewer agent and kept from the owner, like jobs (D-166).
11. An act and an order never cost a turn or a round trip: the order travels with the player's next move.

## Alternatives rejected

- **Written companions only:** better scenes, but the people the owner already likes could never come, and a run that misses them has nobody.
- **The companion as a second character sheet:** the player would run two sheets on a phone, and every skill rule would need a second owner. It would fail on session length.
- **A permanent `summon` effect on the character:** almost free to build, but a summon cannot be hurt, ordered, or leave.
- **One more standard foe in every fight:** the draft's probe; three of the six fights went worse than alone. Adding one of the *weakest* foe, or doubling hits, does not.
- **Killing them at 0 hits:** one bad roll would end a story that took hours.

## Risks

- **Fights become too easy.** The bars are solo. `scripts/companion_sim.py --check` fails when a style's mean win rate leaves the band of 0 to 15 points above fighting alone.
- **Slower turns.** Nothing here adds a narrator call in a fight; joining adds one tool call, once.
- **The narrator speaks too much for them.** The prompt allows one opinion a turn, and never an answer the player should give.
- **People feel thin without a written past.** The hidden story (slice B) is the remedy; until it lands they have trust, values and deeds only.
- **A deed counted twice** by S5 and by values: values change the size of the one deed; they never add one.

## Design

### Measured

`uv run python scripts/companion_sim.py --jobs 4`: the built engine, all 75 class and path loadouts at Level 5, seeds 1 to 8, so 600 fights in each cell (policy `path-first`, no orders, 2026-12-22). A cell gives fights won, the character's average HP left (a lost fight counts as about 0), and how often the companion fell.

| Fight | alone | blade | shield | mender | blade, trusted |
|---|---|---|---|---|---|
| 3 minions | 98 %, 73 HP | 100 %, 82 HP, falls 18 % | 100 %, 88 HP, falls 16 % | 100 %, 94 HP, falls 10 % | 100 %, 83 HP, falls 12 % |
| 1 elite | 96 %, 75 HP | 100 %, 81 HP, falls 1 % | 100 %, 85 HP, falls 1 % | 100 %, 93 HP, falls 0 % | 100 %, 83 HP, falls 1 % |
| 3 standard | 69 %, 31 HP | 80 %, 47 HP, falls 43 % | 84 %, 60 HP, falls 30 % | 81 %, 65 HP, falls 24 % | 78 %, 47 HP, falls 46 % |
| 1 elite, 2 minions | 74 %, 45 HP | 80 %, 58 HP, falls 50 % | 87 %, 71 HP, falls 26 % | 87 %, 77 HP, falls 18 % | 83 %, 61 HP, falls 46 % |
| 2 elites | 45 %, 24 HP | 65 %, 36 HP, falls 31 % | 76 %, 45 HP, falls 30 % | 75 %, 63 HP, falls 10 % | 66 %, 36 HP, falls 29 % |
| 2 standard, a Tier above | 63 %, 40 HP | 74 %, 43 HP, falls 25 % | 76 %, 56 HP, falls 34 % | 76 %, 59 HP, falls 15 % | 74 %, 44 HP, falls 24 % |
| All six | 74 %, 5.8 exchanges | 83 %, 5.2 exchanges | 87 %, 6.1 exchanges | 86 %, 5.8 exchanges | 83 %, 5.0 exchanges |

With the bond of slice B, a trusted blade wins 86 % over all six, against 83 % without it (same 600 fights a cell, 2026-12-22). A companion is most worth having against elites, where the odds alone are worst. The policy is a plain player; a good one wins more. There is no Tier 2 row: the balance script cannot build a Tier 2 character.

### Growing fights

`companion.one_more`: a fight of 2 or 3 foes with a minion or a standard one in it gains another of the weakest, named "Another ...". Otherwise every foe has twice its hits (`tougher`). A foe that comes back over a grudge (D-171) comes alone, so it is tougher. A companion who is hurt or left behind makes nothing grow.

### Data: `world/data/companions.yaml`

The numbers live there. `hit` is the percent chance to take 1 hit off the player's target that exchange if it still stands, else off the first standing foe; a foe's guard does not reduce it. `draw` is the percent chance, rolled for each foe that would land a blow, that the blow goes to the companion. `heal` is a percent of the character's max HP, rounded up; it does not act while the character is Downed. The hit chance stays within 5 and 95. `back` neither strikes nor draws. A heavy blow is one whose intent is `heavy`. `values` holds 8 of each side (what they care about, what they can't stand): plain labels, shown on the page.

### State and events (`engine/companion.py`, `engine/state.py`)

- `GameState.companion: Companion | None` = `{npc, style, since_day, search_until, searched_on, warned}`; being hurt is on the `Npc`. Slice B adds `cares`, `cannot_stand` and the story, kept on the `Npc` like being hurt, so parting and coming back changes neither; for someone already travelling, the narrator sets the two values once, with `offer_companion`. `GameState.companion_offer` holds the open offer; it lapses at the next story turn's commit (never at a command's), is checked again on yes, and is refused while an Oath offer is open.
- **States:** fit, hurt (`hurt_until` is a later day), left behind (`search_until` set: not travelling, no new offer to anyone else, trust and betrayal wait until they are found; `part` gives up the search, which loses them), lost (`Npc.gone`; no offers, deeds, asks or visits). `trust.visitor` also skips the current companion.
- `Fight.ally: Ally | None` = `{npc, name, style, tier, hits_left, act}`. `fight_started` carries `ally` only when a fit companion is there, so old logs fold unchanged. The Tier is the higher of the person's and the character's.
- Events: `companion_offered`, `companion_joined`, `companion_declined`, `companion_ordered {act}`, `companion_hit {foe, hits, left}`, `companion_hurt {until}`, `companion_left_behind {until}`, `companion_searched {found}`, `companion_warned {stage}`, `companion_parted {reason}` with reason `choice`, `trust`, `betrayal` or `lost`. `companion_hurt` is kept on the `Npc` (`hurt_until`), so parting and rejoining heals nobody. Hits on foes use `foe_hit` with `source: companion`; healing uses `effect_applied` with `source: companion`.
- Slice B's events: `companion_values`, `companion_story_dealt {story}` (its id), `companion_step_closed {step, kept, day}`, `companion_bond`; `deed_remembered` gains `touches`.
- Rolls use a new RNG stream, `companion`, so no other stream shifts (D-022). `from_state` already starts a stream the save lacks.
- **Order in an exchange** (`combat.resolve_exchange`). The player's move; a Surge's first move returns here and nothing below runs until the second. Then stray, Slip and block as today. If the block is under 100 percent, each foe that would still land a blow is rolled against `draw`; a drawn foe's share comes out of the damage and the companion loses hits. `acting` and `hitters` stay as they are, so retaliate, triggers and Talents do not change. Then the companion's act, in `_end_exchange` after `effects.summoned`, with the player's target passed in; if a draw has just put them down, they do not act. An act that fells the last foe wins the fight; if no foe stands, only `heal` applies. The heal is added to the HP the summary states.
- A foe the companion fells pays XP, loot and bestiary points as usual, but is not counted in `dropped`, so an Oath's harvest stays for the character's own attacks.
- **Downed:** `downed_exchange` has no blows to draw, so the companion only acts. If they fell the last foe, the fight ends as it does today when a burn does it; a test pins this. On the third Last Breath they do not act.
- Canon's Ally Overcome Condition (`world/power_tiers.md`) is left alone: it needs an ally at the challenge's Tier, three or more above the character, and nobody that far above joins. A person lent for one deed is not a companion.
- Lost people: `Npc` gains `gone: bool`; the People list shows "Lost", and they are skipped by visits.
- `RULES_VERSION` moves in each slice.

### Tools and commands

- `offer_companion {npc, style, cares, cannot_stand}` (the two values from slice B, needed the first time): offered in the narrator's step after checks have rolled. Refusals as J1.
- `session companion yes|no|part|<order>`, `session begin --companion <order>`, and `/companion` in `pantheon play`. `fight_move` gains `order` (`strike`, `cover`, `tend`, `back`), refused if the style lacks it; it lasts until changed or the fight ends, and a preview keeps it. The page's three buttons add "; companion: <order>" to the move it sends next, and the narrator passes it on.
- `request_check` gains `find_companion: true` (`search` already means something hidden) while someone is left behind: Hard, once a day; anything but a failure finds them, hurt. The day after `search_until`, `companion.settle` loses them. No narrator tool can find them without the roll.
- The narrator reads one `With you:` line: name, word, style, hurt or fit, and any warning.

### The page

As in the mock-up (`mockups/companion.html`): a companion row above the foes in the fight card with three order buttons, and "With you" plus style and whether they are hurt on their People entry (values join in slice B). The offer uses the existing offer card.

### Hidden stories (slice B)

`world/companions/*.yaml`, loaded as `world/jobs/` is (`world/jobs.py`) and listed in AGENTS.md beside it. A story has an id, the styles and values it fits, and 3 steps, each with a `hook` text and a `way` it can end well. A step opens as a hook with `companion_step`; `resolve_hook` closes it with `kept`. The hook's own words are neutral ("Tam has something of their own to settle"), because the page lists open hooks; only the narrator's material holds the step's text, and the save holds none of it. The engine deals the story that fits the style and most of the two values. If they part, the open step closes and opens again once they have been back for 3 days. A step that ends badly (`kept: false`) counts as a slight and the story goes on; a bad third step gives no bond. At least 12 stories, and none is dealt twice in a run.

### Beasts and ally skills (slice C, outline only)

Slice C has its own short spec, `docs/specs/companion-beasts.md` (draft). It must settle: the beast's record, name, style and growth (canon: it "levels with the character"); how the 46 live rows that name an ally (47, one of them cut) act on a companion, each mapped or on a story-only list with a reason; and how the player calls on Bulwark, Sworn Edge and Rally, which are choices, not passive effects.

## Slices

### MF.S6a Someone at your side

- **The owner tries:** asking someone Friendly to come along, then a fight with them and one order.
- **Checks:** J1 to J4, J8 in `tests/engine/test_companion.py` (each named `test_mf_s6_...`), the page and session tests, and `companion_sim.py --check`.
- **Files:** `world/data/companions.yaml`; `world/schemas.py` and `world/loader.py`: its schema; `engine/companion.py`: the rules; `engine/state.py`, `rng.py`, `combat.py`, `tools.py`, `trust.py` (visits skip the lost), `version.py`; `narrator/assemble.py` and `loop.py`: the line and the tool; `ui/cli/session.py` and `app.py`: commands and screen data; `docs/play/pantheon-table.html`; `prompts/narrator.md`; the play skill; `scripts/companion_sim.py`; `docs/architecture.md`.

### MF.S6b A mind and a story of their own

- **The owner tries:** a companion whose own likes weigh what you do, and the first step of their story.
- **Checks that fail now:** J5, J6. **Files:** `world/companions/`, its loader, `engine/companion.py`, `trust.py`, `state.py`, `tools.py` (`remember_deed` gains `touches: cares | cannot_stand`), prompt, AGENTS.md.
- **Waits on:** S6a.

### MF.S6c Beasts and ally skills

- **The owner tries:** a new Wildkin with their beast, or an ally skill on a companion.
- **Checks that fail now:** J7.
- **Waits on:** S6b, and its own short spec and form.

### MF.S6d Written companions

- **The owner tries:** meeting one of a few people written in advance, with a longer story than a dealt one (the owner's answer "both").
- **Waits on:** S6c, and its own short spec and form (`docs/specs/companion-written.md`). Their text is kept from the owner, like the hidden stories.

## Verification

- Every push: the local checks in AGENTS.md. S6a also runs `balance_sim.py --grade` (class and path results unchanged) and the pacing sim.
- End to end: a scripted `pantheon session` run on a new character that recruits, fights, orders and parts. The owner's playtests are on hold, so no slice waits on one.

## Open questions

None for S6a and S6b.

# Architecture

## 1. Narrative-control options

The central decision is how much of the story is authored versus improvised. Three options:

| Option | Mechanism | Strength | Weakness |
|---|---|---|---|
| A. Pure improvisation | LLM narrates freely; a state file is passed each turn | Maximum freedom; lowest build cost | Drift, forgotten threads, no long-range structure |
| B. Authored storylet graph | Hand-written scenes with preconditions (quality-based narrative) | Strong pacing and payoff; fully consistent | Authoring cost grows with scope; free text is constrained |
| C. Hybrid (selected) | Authored arc skeleton (beats with preconditions and clocks) plus LLM improvisation between beats | Long-range structure with open-ended moment-to-moment play | Requires a beat scheduler and hook ledger |

**Selected: C.** Branching emerges from state (flags, standing, clocks, oaths, tier), not from a drawn tree. A written story starts only when the player says yes, its steps open as their conditions come to hold, and it ends when none is open (D-236); the narrator improvises everything between beats and is required to register hooks that later beats can consume.

## 2. Components

```
            +------------------+
 player --> |  UI (CLI / web)  |
            +---------+--------+
                      |
            +---------v--------+       +--------------------+
            |  Turn Orchestrator| <---> |  Memory            |
            +----+--------+----+       |  summaries, FTS5   |
                 |        |            +--------------------+
      tool calls |        | prompt
                 v        v
        +--------+--+   +-+------------+      +-----------+
        |  Engine   |   |  Narrator    | ---> | LLMClient |
        |  (rules,  |   |  (prompt     |      | (adapter) |
        |  events)  |   |  assembly)   |      +-----------+
        +-----+-----+   +--------------+
              |
        +-----v------+
        |  SQLite    |  events, snapshots, summaries, lore index
        +------------+
```

- **Engine**: pure Python, no network, no LLM imports. Deterministic given a seed.
- **Narrator**: builds prompts, runs the tool-call loop, validates structured output.
- **Memory**: produces and retrieves summaries and lore; enforces the token budget.
- **Orchestrator**: owns the turn transaction.

## 3. Turn loop

Every turn runs the same three steps (D-031) on an uncommitted simulation of the state, so model calls never hold a database write lock. `pantheon play` runs them through the API (`narrator/loop.py` `take_turn`); in session play (D-041) the Claude Code session is the narrator and runs each step as a command (`pantheon session begin`, `tool`, `narrate`, `commit`, or `finish` for the last three at once, D-160; `tap "<message>"` plays a message of the Table page whole, D-252) behind the play guard (D-044). One rule, `turn_tools`, says which tools count at each step for both paths; every call is sent the same tool list, so the model's cache survives (D-031).

```python
def take_turn(state, rng_state, recent, player_input, chosen_check=None):
    sim = Simulation(state, rng)                                  # uncommitted copy
    system, messages = assemble(state, world, recent, player_input)  # NAR-01, section 4
    try:
        if state.fight and state.downed:
            downed_exchange(sim)                                  # the foes act by themselves (D-039)
        elif chosen_check:
            roll_chosen(sim, chosen_check)                        # the option's own check (D-036)
        if turn_tools(state, player_input):                       # request_check, or fight_move in a fight
            referee(sim, messages)                                # 1. roll first; prose must follow the dice
        narration = narrate(messages)                             # 2. prose only, told the exact outcome;
                                                                  #    NAR-04 checked, retried up to 2 times
        if narration:
            narration = place_notices(narration, sim.events)      # Ledger notices where the narrator marked (D-036)
            scribe(sim, messages, turn_tools(..., narrated=True)) # 3. grant_xp, hooks, Standing, suggest_actions
    except LLMUnavailable:
        pass
    text = narration or fallback.render(sim)                      # NAR-07: engine text only
    return TurnOutcome(text, sim.events, rng.state())             # the caller commits in one transaction (OPS-03)
```

In words: the referee step may only roll (`request_check`, or `fight_move` in a fight), before any prose exists. The narrator step writes prose with no tool calls, told the outcome in words; prose with unsupplied numbers, banned mechanical terms, no text or a repeat of an earlier turn is retried with the reason, and prose that keeps failing becomes the fallback text, so invalid prose never enters the chronicle. The scribe step records consequences after the prose. If it only misses or is refused something, the prose stands; if the model is lost in the middle of it, the prose is withheld, since it may promise what nothing recorded, and the accepted changes stay (D-294). Each distinct tool may be rejected at most twice before further calls are dropped and a `tool_call_dropped` event is logged (NAR-06). If the model is unavailable, the engine renders the turn from what was already resolved. Only then are the events and the turn written in one short transaction; a crash before it leaves the log untouched.

## 4. Prompt layers (fixed order)

| # | Layer | Source | Cached | Where | Budget (ceiling) |
|---|---|---|---|---|---|
| 1 | Narrator rules | `prompts/narrator.md`; the brief also says how the gods (`prompts/gods.md`) and known people in the scene talk, and how earlier scenes closed (`narrator/habits.py`, D-235) | Yes | system | 2,500 tokens |
| 2 | Canon core | `world/00_overview.md`, `power_tiers.md`, `pantheon.md` | Yes | system | 9,000 tokens |
| 3 | Character state | Engine snapshot (JSON), sent in the latest message (D-031) | No | messages | 1,500 tokens |
| 4 | Chronicle | Story so far: the newest chapter summary and the open chapter's scenes (`memory.budget.chronicle`, D-086) | No | messages | 3,000 tokens |
| 5 | Retrieved lore and NPC dossiers | Each public lore file's core digest, then FTS5 matches by place, region, names in play and open hooks: `##` sections, people and place dossiers, older chapters, released secrets (`memory/lore.py`, D-091) | No | messages | 4,000 tokens |
| 6 | Due material | Beats, hooks, clock states, sent in the latest message (D-031) | No | messages | 1,000 tokens |
| 7 | Recent turns | N to 2N-1 turns verbatim, then back to N (N = `recent_turns_verbatim`, 6), so the cache survives most turns (D-031) | No | messages | 6,000 tokens |
| 8 | Player input | Current turn | No | messages | 500 tokens |

The latest message holds layers 4, 5, 3, 6 and 8, in that order, together with the step's instructions, after the recent turns, so every call in a turn reuses the cache up to the steps (D-031, D-086). Both play paths build layers 4 and 5 with one function, `pantheon.memory.context`. The system block's only per-state lore is `protagonist_seed`, until the first scene. Layers 1 and 2 form the cache prefix; the cache breakpoint sits at the end of layer 2, so every instruction (including the output format) is above it. Layers 3 to 8 total approximately 16,000 tokens, within the MEM-04 target of 20,000. Measured 2026-10-30: the layer 1 and 2 files are 23,946 bytes on disk (estimate at 4 characters per token: about 6,000 tokens, under the 11,500-token ceiling); check it against the provider's minimum cacheable prefix when the adapter is built.

## 5. Data model (SQLite)

| Table | Key columns |
|---|---|
| `meta` | `schema_version` (ENG-10; upgraders run on open, a failed upgrade aborts without writing) |
| `timeline` | `id`, `parent_id`, `fork_turn`, `seed`, `rng_state`, `rules_version`, `created_at` |
| `event` | `timeline_id`, `seq`, `turn`, `type`, `payload_json` (resolved outcome) |
| `snapshot` | `timeline_id`, `turn`, `state_json` (every 10 turns, replay accelerator; one that lacks a field this build has is passed over for the full log, D-196) |
| `turn` | `timeline_id`, `turn`, `player_input`, `narration`, `is_fallback`, `tokens_in`, `tokens_cached`, `tokens_out` |
| `story_note` | `timeline_id`, `n`, `turn`, `text`, `followed`: the player's notes on the telling, never game state (D-291) |
| `summary` | `timeline_id`, `level` (`scene` or `chapter`), `span_start`, `span_end`, `text` |
| `rng_checkpoint` | `timeline_id`, `turn`, `stream`, `state` (each RNG stream that moved in a turn, for forks; D-038) |
| (not a save table) | `lore` is an in-memory FTS5 table rebuilt from `world/` once per process (D-086; about 2 ms, D-091), never stored in the save |

**Source and projections.** `event` is the only source of game state (ENG-06). Hooks, NPCs, locations, clocks, flags, inventory, released secrets and the calendar are projections: rebuilt by folding events, cached in snapshots, never written directly. `turn` and `summary` are not game state but are non-reproducible text, so forks copy them (ENG-08), and so is `story_note`, the player's notes to the narrator (D-291). `created_at` is metadata only and never read by rules (ENG-11).

**Events record outcomes.** `check_resolved` stores the dice, modifiers, total and outcome; `xp_gained` stores the amount the engine set. Replay never calls the RNG. A timeline keeps the `rules_version` it was created under; old timelines replay their recorded events, and an upgrader is needed only when a change alters how an existing event folds (the Oath rework, D-059, added events and fields and altered no existing fold).

Event types (initial): `opening_gods_drawn` (old saves only, D-059), `settings_set` (the run's death rule and violence level, ENG-14), `awakened`, `check_resolved`, `xp_gained`, `level_up`, `trial_opened`, `trial_step`, `trial_fight`, `trial_left`, `trial_resolved` (`engine/trials.py`, D-233), `class_evolved`, `stat_point_allocated`, `skill_offered`, `skill_learned`, `skill_used`, `skill_evolved`, `shard_absorbed`, `fragments_fused`, `affinity_raised`, `loot_granted`, `title_earned`, `deeds_noted` (the tally hidden titles read, D-163), `profession_xp_gained`, `item_crafted`, `oath_offered`, `oath_sworn`, `oath_conflict_raised`, `oath_conflict_resolved`, `oath_breached`, `burden_tested`, `petition_resolved` (a petition is a `hook_registered` with a god and a deadline; D-038), `bounty_accepted`, `bounty_completed`, `standing_changed`, `rumour_recorded`, `flag_set`, `item_changed`, `currency_changed`, `effect_applied`, `injury_gained`, `fight_started`, `foe_hit`, `skill_spent`, `overspend_rolled`, `exchange_ended`, `fight_ended`, `level_lost`, `downed`, `last_breath`, `died`, `reckoning`, `time_advanced`, `clock_advanced`, `clock_engaged`, `npc_introduced`, `location_introduced`, `hook_registered`, `hook_resolved`, `beat_fired`, `secret_released`, `actions_suggested`, `tool_call_dropped`, `refusals_counted` (how often each tool and the prose were refused in the turn; no state, D-169), `rift_closed`, `grudge_formed`, `grudge_warned` (the foe is heard of, a step stronger), `grudge_deferred`, `grudge_refused`, `grudge_ended` (D-171), the `companion_*` events (`engine/companion.py`, D-170; a dealt story is an id, never its words; `companion_clock_set` in saves from before stories counted turns), `written_word` and `written_word_closed` (`engine/written.py`, D-184: an id, never their text), `beast_offered`, `beast_declined`, `beast_bonded`, `beast_named`, `beast_trick`, `beast_prone`, `beast_waits` and `beast_called` (`engine/beasts.py`), `ally_part` and `ally_trait` (`engine/ally_parts.py`, D-181).

**The home (D-176).** `engine/home.py` owns the one place a character can buy, its prices and what each room gives; the numbers are in `world/data/home.yaml`. Only player commands (`session home ...`, `home ...` in `pantheon play`) buy, name, build, repair and sell, and answer or part with a housemate. Events: `home_bought`, `home_named`, `home_built`, `home_sold`, `home_rested`, `home_tonic`, `rested_spent`, `home_harmed`, `home_repaired`, `housemate_offered`, `housemate_joined`, `housemate_declined`, `housemate_left`. `home.settle` runs before every commit: an old offer lapses, and a housemate who turned against the character moves out. Which room trouble shuts is the one roll, on the `home` stream. The narrator reads a `Home:` line in the due material, with a line for an open offer and one for trouble that came to the door.

**The week (D-178).** `engine/weeks.py` settles a week the player spends on two things in a board town (`session week`, `week` in `pantheon play`), with the numbers in `world/data/weeks.yaml`; no narrator tool takes one. The card (`screen.week`) and the commit share its functions, and it reuses the work of `train`, `craft`, `gather` and the healer without their limits, time or XP. Events: `week_spent`, `lead_found`, `lead_spent`. `request_check` takes `follows` for a lead, and in the turn that tells the week `apply_tool` refuses what would pay it twice.

**The unique Talent (D-261).** `engine/unique/` holds it: `parts.py` the deal and the gift, `moments.py` when it comes, `changes.py` what comes, `fights.py` where a fight asks it, and `kept.py`, below them all, what the rest of the engine reads. Its id names its parts (`unique_kind_seed_flame1`) and `UniqueTalents.talent` makes the row from `world/data/unique_talents.yaml`. The fight's record is `Fight.unique`, written only by the event `unique_changed`; `unique_came` and `unique_gift_used` are Ledger lines. What waits for the next fight stands in the Talent's `kept`. `Rules.had_talents` names those of earlier characters, from this save and from `data/had-talents.txt`.

**Past characters (D-179).** `engine/past.py` owns retiring a character, the record an ended one leaves (`PastRecord` in `engine/state.py`, a closed list of fields) and what a later game makes of it; the numbers are in `world/data/past.yaml`. Only the player retires (`session retire`, `yes`, `undo`; `/retire` in `pantheon play`), and a retired run refuses turns until undone. `ui/cli/past_games.py` reads throwaway copies of the other runs' saves when `scripts/saves.sh pull` starts a new run, and writes `data/past.json`; `session create --past <id>` copies one record into the new game's first events, which never read another save again. Events: `retired`, `unretired`, `past_character_set`, `past_word_came`, `past_visited`, `past_gift_given`. `past.settle` runs before a turn is saved and brings word of them once, as a hook only the engine closes. Nothing here rolls.

## 6. Tool contracts (narrator to engine)

All arguments are validated by Pydantic. Unknown tools are rejected. Where the narrator names a `kind`, the engine maps it to a number from its rules table (ENG-09); the tables are canon balance values (see `docs/canon_gaps.md`).

| Tool | Arguments | Engine behavior |
|---|---|---|
| `request_check` | `stat`, `skill?`, `category?` (an everyday skill, D-065), `difficulty` (`routine`/`hard`/`severe`/`heroic`), `challenge_tier`, `approach` (`force`/`other`), `stakes`, `overcome?`, `study?` (a creature, D-165), `job?` (a held job, D-166), `asks?` (a known person asked for something, D-167), `grudge?` (a way out with a foe that came back, D-171) | Rolls d100 per ENG-04/05; ENG-05 auto-fail applies only to `approach: force`, and a met Overcome Condition lifts any approach to a gap of -2 (G-24); validates the `overcome` parts it can (Standing, Artifact tier, Ally tier); a `job` check must be at least as hard and as high a tier as the job, one a turn, and its result counts toward the proof at commit; returns chance, roll, outcome, `check_id` |
| `start_fight` | `foes` (`name`, `tier`, `threat`, `creature` or `person`) or `grudge` or `back`, `reason`, `ambush?` | Begins a fight; draws each foe's intent (D-039). With `grudge` the engine sets the foe, which comes alone (`engine/grudges.py`, D-171). With `back: true` the fight left by Back Way goes on (`engine/comeback.py`, D-251 S10c). `ambush: true` sets up Opening (D-045) |
| `fight_move` | `move` (`attack`/`guard`/`flee`/`study`/`settle`), `stat`, `target?`, `skill?`, `overspend?`, `trait?`, `offer?` | The player's move in one exchange. The engine sets difficulty and tier, rolls, applies hits and blows, regenerates pools and draws new intents (D-039). `trait: true` uses a once-per-fight trait (Malediction, Beast Form, D-045). `settle` takes a foe's hits with passed rolls; at none left it gives in (`engine/settle.py`, D-189), easier on a pinned or disarmed foe and with an `offer` whose words the engine finds in the player's move and a told scene (D-251 S18), and the fight ends `settled` instead of `victory`. After a move that leaves a second one it is offered again in the same turn (D-237 S4) |
| `end_fight` | `reason`, `got_away?` | Ends a fight for a story reason; refused for the Downed (D-039). `got_away` lets the strongest foe left hold a grudge (D-171) |
| `use_skill` (not built; `fight_move` covers fights, D-039) | `skill_id`, `target?`, `overspend?` | Checks the skill is known, unblanked and off cooldown, and that the pool can pay (overspend up to 50 % if allowed); deducts the cost; rolls for Injury after an overspend; may chain a `request_check` |
| `grant_loot` | `source` (`cache:<what>`; later `rift_floor:<id>`, `rift_core:<id>`), `affinity?` | Built for caches after a check that did not fail (bounties and jobs pay by themselves through `record_beat`, D-166), once a turn; fallen foes are searched by the engine when a fight is won (D-047). Rolls shards, fragments and items from the source's loot table; the narrator never picks shard rarity. `rift_core:<id>` is legal only after a successful check this turn at that rift's core tier; it emits `rift_closed` (which adds 1 to `flags.rifts_closed`) and grants the rift's title |
| `apply_effect` | `target`, `kind` (`damage`/`heal`/`condition`), `source` (`check_id` or named hazard), `reason` | Size from the source check's outcome and the effect table; bounds-checks; returns new values; HP 0 emits `downed` |
| `grant_xp` | `kind` (for example `minor`, `major`, `milestone`), `reason` | Amount from the XP table; per-turn cap; returns level state |
| `adjust_standing` | `entity` (god/faction; a person goes through `remember_deed`, D-167), `kind` (`slight`/`notable`/`grave`), `direction` (`+`/`-`), `witness` (`npc:<id>`/`evidence:<item>`/`record:<office>`/`none`), `reason` | Delta from the Standing table; clamps to [-100, 100]; with `witness: none` records a rumour instead (D-013) |
| `send_petition` | `god`, `ask`, `due_condition` | Registers a petition as a hook, from a sworn god, one open per god; passing its deadline counts as ignored and lowers Standing (D-038) |
| `resolve_petition` | `hook_id`, `granted`, `reason` | Closes an open petition and adjusts Standing; not in the turn it arrived (D-038) |
| `engage_clock` | `clock_id`, `reason` | Records that a tested deed this turn touched a clock's threads, so it is not neglected this season; once per clock per day (D-038) |
| `test_burden` | `oath_id`, `situation`, `kept` (bool) | Records the narrator's judgement; `kept: false` applies the Breach. The `burden_tested` event keeps `situation`, and the status panel and `pantheon log` show it, so the player can see why a blessing was suspended (GAME-04) |
| `adjust_inventory` | `item`, `quantity` (+/-), `reason` | Narrator chooses the item and count (ENG-09); rejects removing what is not held, items above the character's tier or uncommon rarity, and more than 3 gained a turn (D-047) |
| `adjust_currency` | `amount_cp` (+/-), `reason` | Narrator chooses the amount in copper; rejects overdraft and gains above the bound for the character's tier, 30 sp a turn at Tier 1 (D-047) |
| `advance_time` | `span` (`minutes`/`hours`/`rest`/`short_rest`/`day`/`days`), `count?`, `reason` | Advances the calendar; ticks time-driven clocks and lapses overdue petitions. `rest` is a night's sleep: it ends at the next dawn, when the date changes (at least 6 hours, D-223), and refills everything; `short_rest` is 1 hour, recovers 10 % HP and 25 % mana and stamina, at most twice between full rests (D-065). Oath timers and daily Boons wait for canon rules (D-038) |
| `set_flag` | `key`, `value`, `reason` | A registered key (section 7) only when its `set_by` is `narrator` and its `accept` rule holds; any other key only under `story.` and only `true` or `false` |
| `register_hook` | `description`, `known`, `due_condition`, `source_choice`, `due`, `who`, `wants`, `promise`, `days`, `visit` | Stores in consequence ledger (NAR-05). `description` and `due_condition` are the narrator's alone; the player reads `known`, else `who` and `wants`, else `source_choice` (D-183). `promise` is the character's word to a known person, `visit` a known person's unasked act the due material allowed (D-167). `who` and `wants` go together and feed the Where you left off card (D-164) |
| `propose_vow` | `words`, `kind` (`foes`/`rift`/`jobs`/`rule`/`rolls`), `target`, `size` (`ordinary`/`great`), `heard_by`, `against_oath` | Weighs a goal the player swore in their typed move, word for word (`engine/vows.py`, D-177). Offered only in such a turn. The game shows the terms and asks; the engine alone counts, keeps or breaks a vow. `request_check` takes `vow`, `register_hook` takes `tests_vow` |
| `offer_vow_end` | `vow`, `reason` | Says the story has done the deed of a vow settled by rolls before its count is full (D-190). It keeps nothing: the game asks the player, whose next roll for it is then the last, for a share of the pay. Offered only while such a vow is open |
| `resolve_hook` | `hook_id`, `reason`, `kept` (a promise, D-167, or a step of a companion's own story, D-170), `branch` (`a`/`b`, only for the turning of a written person's story, D-184), `home_harmed` (trouble at the home only, after a failed check, D-176) | Closes a story hook once the scene settled it (NAR-05, D-158); petitions, Oath hooks and bounties close through their own tools |
| `advance_clock` | `clock_id`, `cause` (`standing:<id>` or `beat:<id>`), `reason` | One segment. Accepts only a cause the clock's data lists (`world/data/clocks.yaml` `causes`): a `standing:` cause needs a witnessed Standing change with that entity this turn; a `beat:<clock>` cause needs a bounty tied to that clock to have failed or lapsed this turn. At most once per clock per season by story, and not on a day the clock was already engaged. This is the computable form of "only when the story supports it" (`world/factions.md`; spec m2c S3) |
| `introduce_npc` | `name`, `role`, `tier`, `disposition`, `why?`, `talks?` | Rejects duplicates and tier above region cap. `why` is the one past deed behind a disposition that is not neutral (D-167). `talks` is one line on how they talk, for the narrator alone; with it, somebody known who has none may be named again (D-235). The name of a person written in advance is refused until word of them is open and the character is in that town; then the engine records their card (`engine/written.py`, D-184) |
| `offer_companion` | `npc`, `style` (`blade`/`shield`/`mender`), `cares?`, `cannot_stand?` (ids in `world/data/companions.yaml`) | Someone Trusted, or Friendly after a check this turn with `asks` that did not fail, would come along (`engine/companion.py`, D-170). The game asks the player; the offer lapses at the next turn. The two values are needed the first time a person is offered and then stay theirs; called for a companion who has none, it only records them |
| `offer_housemate` | `npc`, `room` | Someone Friendly or Trusted would move into the guest room and run this built room (`engine/home.py`, D-176). The game asks the player; the offer lapses at the next turn |
| `offer_beast` | `kind`, `way` (`fang`/`hide`) | An animal would bond with a character whose class, Oath or Beast affinity entitles them to one (`engine/beasts.py`, D-181). The game asks the player, who names it; the offer lapses at the next turn. A beast has the companion's one place and may wait out of play |
| `skip_hours` | `to`, `chosen` | Only in a story of the strange rift's kind; its design says when (D-264). `chosen` quotes the player |
| `offer_story` | `story`, `leave?` | Somebody in the scene has asked the character to take up the written story that is near or, with `leave`, the player wants to let the running one go (`engine/stories.py`, D-236). The game asks the player. Unanswered it lapses after the next turn: as "not now", or for `leave` as "go on". Offered only while a story is near, runs or is between two meetings (D-263) |
| `meet_past_character` | `reason` | The scene reached the past character, or their grave (`engine/past.py`, D-179). Offered only while word of them is open, and only in their town. The engine adds a retired one to the People list and gives the one lesson, or puts the one keepsake from a grave in the pack; below Level 5 neither. At the rank cap the lesson waits |
| `remember_deed` | `npc`, `kind` (`kindness`/`help`/`amends`/`slight`/`harm`/`betrayal`), `deed`, `how` (`saw`/`told`/`done_to_them`), `touches?` (`cares`/`cannot_stand`) | A known person learns of a deed; the engine sets how far trust moves (`engine/trust.py`, D-167). One deed a person a turn, 3 a turn in all. `touches` is only for the companion: the deed counts 5 more in its own direction, warm kinds for `cares` and cold ones for `cannot_stand` |
| `introduce_location` | `name`, `region`, `description`, `within?` | Registers for retrieval. `within` names the town it stands in, so an inn still reaches that town's board (D-166) |
| `offer_oath` | `god`, `oath_id` | Checks prerequisites and oath conflicts |
| `resolve_oath_conflict` (later: a player command once canon defines Oath conflicts, D-052) | `conflict_id`, `choice` (`honor:<oath>`) | Breaches the other Oath (blessing suspended, Standing -20) per `world/power_tiers.md` |
| `set_trial` | `witness`, `witness_kind` (`god`/`sovereign`/`rift`/`people`), `place`, `asks`, `foe` (`name`, `person` or `creature`, `affinity`) | Who judges a Trial the player has opened (`session trial`, D-037), before any prose. People judge only a Crossing; the Witness of a lost Trial judges the next one too. Each step is then a `request_check` with `trial` and perhaps `helped_by`; the engine ends the Trial at the last step's roll. `session trial fight` opens a fight with `foe` instead, which only `fight_move` and what helps in a fight go into; it ends the Trial when either side falls (`engine/trials.py`, D-233) |
| `mark_hostile_exchange` (replaced: the engine adds a mark each turn in a fight while Downed, D-039) | `reason` | While Downed, adds a Last Breath mark; three marks is death or Reckoning per config |
| `travel_to` | `place`, `reason` | Arrives at a canon or introduced place; the character's region, and so `introduce_npc`'s Tier cap, follow it. Time passes only through `advance_time` (G-40, D-065) |
| `train` | `skill`, `days`, `reason` | Whole days of training: one point a day toward the next rank (3 x that rank), a minor XP award, time passes; an everyday skill can be learned from rank 0; tier and affinity caps apply (G-27, D-065) |
| `cure_injury` | `skill`, `injury?`, `reason` | The character's own Rare+ Life skill, or Rare+ Medicine as a physician, cures one Injury and restores its stat (G-18, D-065); or a `healer` for a price (D-069), who also comes to a home with a sickroom, for less (D-176) |
| `sell_shard` | `index`, `reason` | At a Tallyhouse: half the `world/economy.md` list price; above Rare and non-Common fragments are not bought (G-37, D-065) |
| `take_bounty` | `bounty_id` | Only in a town with a board. A job the engine posted (`job_<n>`, at most 2 held, D-166), or a written Tallyhouse bounty from `world/data/bounties.yaml` at most one tier above the character, not taken before. Registers a hook with the bounty's deadline (M2d) |
| `job_step` | `job`, `shown` | The next step of a held job, settled by a scene with no roll linked to it (D-266). `shown` copies four or more words of a scene the player read. Counts one step a turn, once a check for the job has passed, or when this turn's own check (as hard as the job asks) or won fight did the step; refused in the turn a check for the job failed. Offered only while a held job has a step left, outside a fight |
| `record_beat` | `beat_id`, `outcome` (`done`, `failed`), `reason`, `way?`, `chosen?` | For a job, `done` needs the engine's own proof (kills, place reached, job checks, rift closed) and a board, and pays coin, XP and Standing by rank (D-166). Otherwise closes a taken bounty once (its id is the beat id): `done` needs a check that paid off or a won fight this turn. Otherwise closes an open step of the story under way, one a turn and never on the turn it opened; the step's `proof` says what `done` needs, and `chosen` quotes the player's own words when a choice settled it (D-236). Records `beat_recorded`, Standing with the poster (+notable or -slight), a rumour; done engages the bounty's clock, failed lets `beat:<clock>` advance it this turn. A bounty past its deadline lapses as failed in `pass_time` |
| `suggest_actions` | `actions`: 3 to 4 of `{label, violent: bool, cost: str?, tag: str?}`; private notes for later briefs `scene_need?`, `aside?`, `place?`, `small?`; `spot?`, where in this place the character is, which the player reads (D-318); `fall?` while the first morning goes on (D-309) | Rejects sets without a non-violent action and an action with a cost (NAR-03), and tags the character does not have (D-033); the UI renders them |

### Player commands (UI to engine, no narrator)

Choices that belong to the player go straight from the UI to the engine and are logged as events like any other: `allocate_point(stat)`, `pick_skill(choice)` (or `decline`, on an offer a full rest made, D-232), `absorb_shard(shard_id, target_skill?)`, `fuse_fragments(kind)`, `choose_evolution(option_id)`, `craft(recipe_id, inputs)`, `choose_class` and `choose_profession` at awakening, and `choose_attunement(element)` once an Elementalist's class is chosen (D-045). The narrator learns the result through the state snapshot.

## 7. Reveal gates

`reveal_gate` is a boolean expression over engine state, for example:

```
tier >= 3 and standing.ilvane >= 40 and flags.rifts_closed >= 1
```

The evaluator shall use a restricted expression grammar (comparison, `and`, `or`, `not`, parentheses, dotted state paths; a bare path is true when its value is set and truthy). No `eval`. Released secrets are recorded as `secret_released` events so they remain released after a fork.

**Flag registry.** A gate may read only state fields (`tier`, `level`, `standing.<id>`, where a god's id is its name in lower case with `_` for `-`, for example `ilvane`, `maru_ghen`) and flags listed in `world/data/flags.yaml` or `world/sealed/data/flags.yaml` (D-024). Each entry gives the flag's `kind` (`bool` or `counter`), who sets it (`engine`, `beat` or `narrator`) and, for narrator flags, an `accept` rule the engine checks. Counters only go up. The M0 test fails on a gate path that is in neither list, so no gate depends on a flag nothing sets.

## 8. Timeline forks

A fork creates a new `timeline` row with `parent_id` and `fork_turn`, copies events, `turn` rows, snapshots and `rng_checkpoint` rows with `turn <= N`, `story_note` rows with `turn <= N` and `summary` rows with `span_end <= N`, and sets the RNG state recorded at N. Loading it restores the nearest earlier snapshot and replays to N, so cost is proportional to the replay distance from that snapshot. Player commands after turn N are stamped N + 1, so a fork at N does not include them. A save that recorded no RNG state at N refuses the fork (D-038). A violence level the player set after turn N comes along, as a `settings_set` at turn N+1 (D-172).

## 9. Testing strategy

| Layer | Method |
|---|---|
| Engine | Unit tests; `hypothesis` generates action sequences for invariants: HP bounds, standing clamps, tier-delta rules, replay equivalence (state after replay equals live state) |
| Determinism | One fixed-seed test: same seed and inputs yield byte-identical event logs (GAME-06) |
| Boundaries | A pytest walks imports under `engine/` and fails on `narrator`, `llm` or `ui` |
| Narrator loop | `MockClient` with recorded tool-call transcripts; assert rejection handling, retry cap, forced-prose round and fallback turn |
| Prose validator | Unit tests for NAR-04: digits and number words not returned by the engine this turn are rejected |
| Prompt assembly | Golden-file tests for layer order, cache breakpoint position and budget trimming |
| Secrets | Test that an unreleased secret string never appears in any assembled prompt |
| Rule adherence (eval) | `pantheon eval` grades played scenarios, or one save with `--db`, on the rules of `docs/specs/polish-export.md` D1 (`src/pantheon/evals/`); on demand, never in CI (OPS-06) |

## 10. Cost control

- Cache the layer 1 and 2 prefix.
- Log per-turn tokens; expose a running session total in the CLI.
- Use a smaller model for summarization if quality holds in eval; keep the model identifier per task in `config.toml`.
- Enforce a hard per-session spend ceiling in config, priced from the `[pricing]` table (per million input, cached and output tokens per model).

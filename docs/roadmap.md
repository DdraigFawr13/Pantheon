# Roadmap

Each milestone is playable or testable on its own. Do not begin a milestone until the previous one meets its acceptance criteria.

## M0: Scaffold (1 session)

- `uv` project, package layout from `docs/BUILD_PLAN.md`, `ruff`, `mypy`, `pytest` configured.
- World loader parses every lore file in `world/` (not `README.md`) and every `world/data/` table, and validates frontmatter (WLD-01).
- `uv run pantheon new` creates an empty timeline in SQLite.

**Acceptance:** all world files load; every reveal-gate path resolves to a registered flag or a state field (NAR-02); a schema test fails on a deliberately malformed file; CI-equivalent local command passes.

## M1.5: Thin narrator loop (first fun check, D-029)

- After the dice from M1: events and fold, seven narrator tools, the LLM adapter, the turn loop, character creation and CLI play on Claude Haiku 5.5 (D-032). Details: `docs/BUILD_PLAN.md`.

**Acceptance:** a 10-turn scripted playtest against `MockClient` with an outage produces no invariant violations, no lost events and no unsupplied numbers; a live transcript is saved; the owner plays it and reports whether it is fun.

## M1.6 and M1.7: Real odds and session play

- M1.6 (D-036): options show the real odds of their check, and mid-story Ledger notices land where the narrator marks them. Scope in `docs/BUILD_PLAN.md`.
- M1.7 (D-041): play in a Claude Code session, with the session as the narrator, the play guard and saves on the `saves` branch. Scope in `docs/BUILD_PLAN.md`.

## M1: Engine core (ENG-01 to ENG-11, OPS-05)

- Character model per `world/power_tiers.md`: people, class, profession, stats and free points, HP/mana/stamina, affinities, skills (rarity, rank, caps), shards, titles, Injuries.
- Dice with seeded RNG; d100 `request_check` resolution (ENG-04, ENG-05).
- Class offers, evolutions and Ascension Trials as data; shard absorb and fusion; overspend and Injury.
- Event log of resolved outcomes, snapshots, replay, fork (copies turns and summaries); schema and rules versions.
- In-world calendar and `advance_time`; reward and loot tables for XP, Standing, damage and shards, tuned to D-014 pacing.
- Combat exchanges with enemy intents, Downed and Last Breath, Reckonings.
- XP curve and Ascension gating.
- CLI commands to roll checks and inspect state, without any LLM.

**Acceptance:** replay equivalence holds under `hypothesis`; seeded determinism test passes; tier-gap rules covered at gaps -4 to +4; d100 outcome bands covered at their edges; engine coverage at least 90 %.

## M2: Narrator loop (NAR-01 to NAR-08, OPS-01 to OPS-04)

Built in M1.5 to M1.7: the `LLMClient` protocol, the Anthropic adapter, `MockClient`, prompt assembly, the API loop with retry cap and fallback, the validators, character creation and session play. Remaining (D-050 to D-052):

- M2a: odds without a menu (built in PR #25, D-050); only Hard checks or harder stop at the preview (D-051); 150 to 250 word scenes.
- M2b: retry cap, dropped-call log and fallback turn in session play; D-050's design in `pantheon play`.
- M2c: `introduce_npc`, `introduce_location`, `offer_oath`, `test_burden`, `advance_clock`.
- M2d: a first Tallyhouse bounty board and `record_beat`.
- Status panel rendered from state (built); no streaming (D-029).

**Acceptance:** a 10-turn scripted playtest on both play paths completes with no engine invariant violations; rejected tool calls are surfaced and retried at most twice; no unsupplied numeric outcomes in prose; a model outage produces a fallback turn and no lost events; a preview draws no random numbers before confirm; the owner plays a session with a fight and records the findings.

## M2.5: Phone page

- The Pantheon Table page is the phone page (D-069): prose, text input, suggested actions and the status panel rendered from the screen data, narrated by a Claude Code session through the owner's subscription. Adds the last 3 turns, a roll moment for Hard checks and harder, and the sheet on big moments, in a simpler page. No local server.

**Acceptance:** the opening plays end to end on the owner's phone from the Table page, with a Claude Code session narrating.

## M3: Memory (MEM-01 to MEM-04)

- Scene and chapter summarization with stored results.
- FTS5 retrieval for lore and NPC dossiers.
- Token budgeting and trimming order: recent turns, then retrieved lore, then scene summaries.
- Reveal-gate evaluator and secret-release events (NAR-02).

**Acceptance:** a 60-turn playtest keeps input context at or below the configured budget; the test that scans assembled prompts for unreleased secret strings passes; the narrator recalls a fact introduced in turn 3 at turn 55.

## M3.5: First content pass (first playable version)

- The Sunken Stair as the first rift (data template: floors, tier, affinity, loot tables, core).
- Tier 1 class skill lists and the Level 10 evolution options for the 25 base classes (D-042); profession recipes for the first-version professions.
- One rival (D-013), Tallyhouse bounty board, the Unwritten path, god petitions, witnessed deeds and rumours.
- The sealed affinity's first trace (WLD-04).
- Skills rework (D-098): the approved workshop list, element effects, class paths, everyday skills and skills that grow with use and insight (spec `docs/specs/skills-rework.md`, form `skillspec1`).
- Class balance tests (owner, 2026-12-02): a scripted series of fights and other scenarios run for every class, reporting win rate, turns and resources used, to guide skill balancing.
- Higher-tier skill lists with more dramatic effects, one canon batch per tier, starting with Tier 2 (owner, 2026-12-02).

**Acceptance:** a playtest reaches Tier 2 from a new timeline; the sealed reviewer and the reveal-gate reachability test pass; the owner's playtest notes are recorded.

## M4: Branching structure

- Arc skeleton format (beats with preconditions) and beat scheduler.
- Soft guidance back to the story (owner, 2026-11-06; D-048): when the player strays, the scheduler keeps open threads that lead to planned story lines and progression in reach. A due beat or hook gets one way back in each turn's options and closing thought, in the scene's own terms. It is never forced and never labelled "main quest", and if the player ignores it the world moves on. It replaces D-048's prompt rule with an engine-chosen thread.
- Global clocks and a faction tick (clocks advance on elapsed in-world time and on events).
- Hook ledger surfaces due hooks to the narrator.
- Oath conflict detection producing forced-choice scenes.
- Timeline fork command in the CLI.

**Acceptance:** after five turns spent off the planned threads, each turn still offers one way back to the most urgent due beat or hook; two forks from the same turn with different choices diverge in clock state and available beats; an unresolved hook from turn 5 produces a due-hook entry by its condition; an oath conflict generates a Trial or Breach decision.

## M5: Web UI

- The cloud Table page becomes the web UI (D-151, `docs/specs/web-app.md`): one page for every run with a run switcher and New run, a Full screen button, and a cleaner look from an approved mock-up. Narrated by a Claude Code thread on the owner's plan; no local server for now (a PC app driving `claude -p` stays a later option). Journal view and timeline picker with fork come later.

**Acceptance:** on the owner's Android phone, switch between two runs on one page and each shows its own last turn; one tap goes full screen.

## M6: Polish and export

- Eval harness (section 9 of the architecture doc) with a saved scenario suite.
- Export a timeline's chronicle to a Markdown "novelization".
- Content settings (violence level, permadeath on or off) in each run's save, with `config.toml` as the default.
- Spec: `docs/specs/polish-export.md` (approved 2026-12-22, D-162), five slices in the order S3, S1, S4, S2, S5.

**Acceptance:** the eval suite runs from one command and reports pass or fail per rule; export of a 60-turn timeline produces a readable chapterized document.

## MF: New features

Eleven approved ideas in the owner's order (D-161; evidence in `docs/research/2026-12-22-features-worth-adding.md`):

- S1 titles for feats, S2 where you left off, S3 a bestiary that pays off, S4 bounties and rifts that don't run out (D-166).
- S5 people who remember you, S6 one companion, S7 foes with a grudge, S8 a place of your own.
- S9 the player's own vows, S10 time between adventures, S11 past characters live on.

**Acceptance:** each slice settles its own design with the owner first and meets it with tests; the pacing and balance checks still hold.

## MF2: New features, round 2

Ten approved ideas from two blind playtests (D-185; evidence in `docs/research/2026-12-22-features-from-blind-playtests.md`):

- Built: S1 reasons beside the odds (D-188), S2 peaceful wins pay (D-189), S3 finish a vow early (D-190).
- After the owner has played two sittings: S4 the things your story gives you, S5 one edge from good groundwork (needs S1), S6 people take a part in the plan, S7 class evolutions in the Codex, S8 your flaw tempts you, S9 your rivals' next step, S10 more people under your roof (after a home has been lived in).

**Acceptance:** each slice settles its own design with the owner first and meets it with tests; the pacing and balance checks still hold.

## MP: Play types

New ways to play an affinity, tried on three first (D-180; spec `docs/specs/play-types.md`):

- S1 a count built and spent in a fight, with Frost; S2 stances, with Water and Spirit; S3 uses outside fights, and one offer of the new skills for each of the three affinities.

**Acceptance:** each slice's checks pass; every kit wins at least 75 % of each simulated fight; the class bars don't move.

## MP2: Play types for the other 16 affinities

The owner lifted the wait on 2026-12-23 (D-198; spec `docs/specs/play-types-2.md`). Closed 2026-12-23:

- **Part A**, on rules the game has: 62 play types, 111 skills. S1 Shadow and Wind; S2 Storm, Stone, Iron, Growth; S3 Beast, Light, Life, Death; S4 Flame, Mind, Song; S5 Binding, Space, Blood.
- **Part B**, on eight new rules: 34 play types, 62 skills. S6 stances that do more; S7 spare health; S8 answering a move and tied foes; S9 now or later; S10 holding harm; S11 a body beside you; S12 the ground changes. Approved 2026-12-23, one at a time; all twelve slices built 2026-12-23.

**Acceptance:** each slice's checks pass; every kit wins at least 75 % of each simulated fight at 200 seeds; the class bars don't move; a character with one of the 16 awake gets one offer of its new skills.

## MP3: Affinities of their own, and joined skills

Approved 2026-12-23 (D-199; spec `docs/specs/affinity-own.md`). Closed 2026-12-23:

- S1 the shared module and Wind (momentum; built 2026-12-23).
- S2 paths: opening, carrying two, swapping at a full rest; Shadow, and Wind's second path (built 2026-12-23).
- S3 Storm and Frost (built 2026-12-23); S4 Growth and Water (built 2026-12-23); S5 Flame and Iron (built 2026-12-23); S6 Stone, Beast, Life (built 2026-12-23); S7 Light and Mind (built 2026-12-23); S8 Death and Blood (built 2026-12-23); S9 Binding and Song (built 2026-12-23); S10 Spirit and Space (built 2026-12-23). Any two at once after S2.
- S11 joined skills, the first 19 (built 2026-12-23); S12 the other 20 (built 2026-12-23); S13 nine Talents (built 2026-12-23). MP2.S12 (the ground) followed S12 (built 2026-12-23).

**Acceptance:** each slice's checks pass; every kit wins at least 75 % of each simulated fight and at most 97 % against an elite (or its affinity's row today, if higher) at 200 seeds; no Talent wins too much; the class bars don't move; a saved character gets an offer for each awake affinity and carries two paths.

## MF3: A fated start

Approved 2026-12-24 (D-206; spec `docs/specs/fated-start.md`):

- S1 the choice at creation, better odds with a floor, and the sign in the story (built 2026-12-24). S2 the 19 Legendary Talents (approved 2026-12-24, D-207; spec `docs/specs/legendary-talents.md`), in six builds: S2.1 groundwork, S2.2 fights, S2.3 rolls and trades, S2.4 people and beasts, S2.5 Take It Back, S2.6 turning them on (all built 2026-12-24).

**Acceptance:** each slice's checks pass; an ordinary start's dice are unchanged; no Legendary Talent wins too much.

## MF4: Rarer abilities

Approved 2026-12-24 (D-208; spec `docs/specs/rare-abilities.md`): 19 Epic and 11 Legendary skills found in play.

- S1 groundwork and the first two. S2 foes in a fight, S3 time and ground, S4 people and the world, side by side. S5 deeds, hunts and the balance report. All five are built (2026-12-24).

**Acceptance:** each slice's checks pass; no rare skill wins too much at its real limit; nothing favours a fated character.

## MF5: Casting times

Approved 2026-12-24 (D-210; spec `docs/specs/casting-times.md`): one Uncommon skill for each affinity gets a bigger version that takes two turns.

- S1 the rule and 6 skills. S2 the other 13. Both are built (2026-12-24). Later, once the owner has played: foes that cast, quick moves, hours outside fights, times for the rarer abilities.

**Acceptance:** each slice's checks pass; a character with a long version wins within 5 points of the same one without it, except from an ambush.

## MF6: Names for affinity mixes

Approved 2026-12-24 (D-215; spec `docs/specs/mix-names.md`): a name for each pair of affinities, 24 trios, and a rule for the rest.

- S1 the names, where they show, and names for saved characters. Built 2026-12-24.

**Acceptance:** every mix has a name, saved characters included; no rule or roll changes.

## MF7: Pathfinder's ideas

Approved 2026-12-24 (D-216; spec `docs/specs/pathfinder.md`): 111 abilities adapted from Pathfinder's spells, classes and feats, and 75 repeated ones retired on the affinity rules.

- S1 groundwork, repairs and plain retirements, alone. Then side by side: S2 and S3 new plays for each affinity, S4 weapon moves, S5 Talents, S6 and S7 joined skills for 31 more pairs. Then S8 and S9 Rares.
- Second batch, after S7: S11 three plays for a mix of any two or three affinities, S12 joined skills for six more pairs. S10 the balance report, last. All twelve built 2026-12-24 (S10: `docs/playtests/adapted-s10-2026-12-24.md`). Closed the same day (D-216).

**Acceptance:** each slice's checks pass; saves from before load and play; no kit passes the balance line, or the report says so; each swap can be put back alone.

## MF8: Fixes from the playtest to Tier 2

Approved 2026-12-25 (D-223; evidence for each note in `docs/playtests/2026-12-24-blind-tier2.md`). One PR a slice. **Closed 2026-12-25** (round `milestone-close-mf8-1`: not tedious; audit at phase end). Growth (D-222) is MF9; the order between the two was agreed with its thread.

- S1 the date (built, D-223 "S1 as built"): a night ends the next morning, the narrator is told the hour, and a deadline shows its date (`nights`). Edits the rest line in `world/power_tiers.md`.
- S2 the page: a sent move survives a reload, a new turn opens at its first line, a free point can wait (`sent`, `scroll`, `point`). **Built** 2026-12-25 (D-223 "S2 as built").
- S3 the road to Tier 2: where it starts, the last bar, what Tier 2 changes; how a skill gains rank; Insight hidden where it does nothing (`road`, `rank-help`, `insight`). After S2, same page file. **Built** 2026-12-25 (D-223 "S3 as built").
- S4 rolls that keep their word: "(no roll)" holds, a plan's credit is shown, the warning card for grave stakes (`no-roll`, `plans`). Built 2026-12-25 (D-224).
- S5 the narrator's tools: limits named before a refusal, and an ignored thread rests (`narrator`, `nag`). After S4; one narrator check (`eval` skill) covered S1, S4 and S5. **Built** 2026-12-25 (D-225).
- S6 wrong or unclear cards (`cards`). After MF9.S1 (your HP counts) and before MF9.S3 (monster HP): all three edit the fight cards. **Built** 2026-12-25 (D-223 "S6 as built").
- S7 experience for deeds: ending a thread and closing a rift pay (`deed-xp`, `rift-pay`), with the pacing simulation run. Before MF9.S2b (gear). **Built** 2026-12-25 (D-226).
- S8 the Trial in the right order: odds and warning, scene, then result, and never offered in a fight (`trial-order`). After S3. **Built** 2026-12-25 (D-223 "S8 as built").
- S9 a Common skill at Levels 3, 5, 7 and 9 (`level-gift`). After MF9.S1 and before MF9.S5 (the rebalance). **Built** 2026-12-25 (D-223 "S9 as built").
- S10 the played Trial: design and form first, then the build (`trial-shape`). After S8 and MF9.S3. The player chooses how to face it (D-232). **Designed** 2026-12-25 (D-233, `docs/specs/played-trial.md`), approved the same day. S10a the scene way: **Built** 2026-12-25 (D-233 "S10a as built"). S10b the fight way: **Built** 2026-12-25 (D-233 "S10b as built"); it is the last slice of MF8.

**Acceptance:** each slice's checks pass, each bug has a test that failed first, and a save from before loads and plays.

## MF9: Growth you can feel

**Closed 2026-12-25** (round `milestone-close-mf9-1`, D-222 "MF9 closed"). Approved 2026-12-25 (D-222; spec `docs/specs/growth.md`): foes get HP, damage grows with stat, weapon and level, and better gear turns up.

- S1 your HP counts. **Built** 2026-12-25 (D-222 "S1 as built").
- S2a the gear list (a form, **approved** 2026-12-25). S2b better gear turns up. **Built** 2026-12-25 (D-230 "S2b as built"); it frees S3 and MF10.S4.
- S3a the fight page with HP (a mock-up, **approved** 2026-12-25), S3 monster HP. **Built** 2026-12-25 (D-222 "S3 as built"); it frees S4, S5 and MF8.S10. S4 hand-written text. **Built** 2026-12-25 (D-222 "S4 as built"). S5 the rebalance. **Built** 2026-12-25 (D-222 "S5 as built"); it is the last slice, and it frees MF8.S10b and MF12.S4, S5 and S6a.

**Acceptance:** each slice's checks pass; the same Tier 1 fight goes from about 56 % wins at Level 1 to 90 % or more at Level 10; saves from before load and play.

## MF10: Fixes from the impatient fighter's playtest

Approved 2026-12-25 (D-232; evidence for each note in `docs/playtests/2026-12-25-blind-fighter.md`). One PR a slice, each in a fresh thread. **Closed 2026-12-25** (round `milestone-close-mf10-1`: not tedious; audit at phase end).

- S1 a beaten foe does not strike (`dead-foe`): `resolve_exchange` drops a foe with nothing left, as `foretell` does. **Waits on:** nothing. Goes before MF9.S3, which edits the same function and then keeps this slice's tests. Moves RULES_VERSION; run the fight benches before and after. **Built** 2026-12-25 (D-232 "S1 as built").
- S2 changed spells (`weave-once`, `weave-words`): a known weave goes at once from the choices and when typed again; each weave says what it gives, what must be true of the foe and which forms take it. **Built 2026-12-25** (D-232 "S2 as built").
- S3 the page (`sent-note`, `small-words`): a note changes the screen's version and shows where the player typed; the three lines of text. **Waits on:** nothing of S2's any more; not beside MF9.S2b's or S3's page work. **Built 2026-12-25** (D-232 "S3 as built").
- S4 the narrator (`best-move`, `clever-pay`): a rule for a fight's choices, and `start_fight` told what a weakened foe was, so XP and loot follow that. One narrator check (`eval` skill) covers both. **Built 2026-12-25** (D-232 "S4 as built").
- S5 skill offers (`offer-none`, `fighter-start`): "none of these" at a full rest, usable skills first, and an attack in every starting pick that can have one. **Built 2026-12-25** (D-232 "S5 as built").

That the player chooses how to face the Trial goes into MF8.S10's design. Later, not planned: opening a fight and making the first move in one turn.

**Acceptance:** each slice's checks pass, each bug has a test that failed first, and a save from before loads and plays.

## MF11: Written adventures

Approved 2026-12-25 (D-234; `docs/research/2026-12-25-adventure-ideas.md`, told without spoilers). The full designs are in `docs/research/spoilers/`, kept from the owner. One PR a slice, each in a fresh thread; a reviewer agent checks every story text against secret and sealed canon.

- S1 the groundwork's spec (docs only): **done** (D-236, `docs/specs/written-stories.md`): a start from a place, level or deed; yes or no; one written story at a time; a hidden story sheet; steps that close without a roll; clues in the Journal; an ending that pays and shows what changed. **Waits on:** nothing.
- S2 the groundwork in the engine: everything but the Journal, the ending's pay and its changed place, with the toll story repaired (J1 to J9 in the spec): **done** (D-236 "S2 as built").
- S3a a mock-up, for the owner's approval: the Journal's story lines and the end card. **Waits on:** nothing. **Done**, approved 2026-12-25: https://claude.ai/artifact/CNbhgQQpWz2Y8iHwxW5SmD (D-236 "S3a"). For S3: `mockups/story-lines-table.html` holds the page's edits; the Threads card must show when only a story is in it; `openTurn` opens at the scene when a story ended; if the pay brings a Level, the Character tab must not open over the end card (as after a Trial, D-223); an ending roll's own card goes above the end card.
- S3 the Journal's clues and the paying ending (J10 to J13): **done** (D-236 "S3 as built").
- S4 the slow mystery: **done** 2026-12-27 (D-236 "S4 as built").
- S5 a blind playtest of the mystery, and its fixes. **Played** 2026-12-27 (`docs/playtests/2026-12-27-blind-slow-mystery.md`, D-236 "S5 as played"). All ten fixes are approved (owner, 2026-12-27, round `review-playtest-mystery-1`), in two builds and one more run:
  - S5a stories: **done** 2026-12-27 (D-236 "S5a as built"). What it was (`end-card`, `resting`, `asked`, `steps`, `length`): the end card and its pay come with the scene after the last step, once that scene has told the end and what the player gets; a truth found, a step closed or being in the story's place starts the count of passed menus again, so a running story never rests while it is played; the count towards being asked goes on when the player comes back; the narrator is told when a step's scene has already happened; the offer says one long sitting. Files: `engine/stories.py`, `engine/wayback.py`, `engine/arcs.py`, the story events in `engine/state.py`, `ui/cli/story_cards.py`, the story end in `ui/cli/session.py`, `world/data/stories.yaml`, and one line of the mystery's file in `world/arcs/`. A save in the middle of a story, or ended and not yet paid, goes on. Moves RULES_VERSION. **Waits on:** nothing. Beside MF18.S3c, S5 and S7c; it meets MF18.S6b in `session.py`, where a story's end and a new level come in one turn, so whichever merges second tests that turn: since S5a that is the turn after the last step.
  - S5b spells and small words: **done** 2026-12-27 (D-236 "S5b as built"). What it was (`spell-stat`, `spell-plan`, `blocked`, `friendly`, `words`): a spell rolls the stat of its affinity, in a fight and outside one; `cast` takes a plan, as `request_check` does; a typed spell at a blocking foe says so before it rolls; someone the player openly turns on no longer helps the roll as a friend; the small words in the report's Notes table. Files: `engine/tools.py`, `engine/preview.py`, `engine/trust.py`, `ui/cli/skill_cards.py`, `ui/cli/foe_lines.py`, `ui/cli/standing_text.py`, `ui/cli/app.py`, the Sent words in `docs/play/pantheon-table.html`, the play skill. Runs the kit fights. Moves RULES_VERSION. **Waits on:** nothing.
  - S5c a short blind run of the mystery by a tester who wants to fight, from the same save with new dice. **Played** 2026-12-27 (`docs/playtests/2026-12-27-blind-mystery-fights.md`, D-236 "S5c as played"): the end card holds, the fights are too easy, and a move doesn't name its mana price. The owner answered the same day (round `review-playtest-fights-1`): all seven fixes, as S5d.
  - S5d the fixes from it: **done** 2026-12-27 (D-236 "S5d as built"). What it was (`price`, `first-blow`, `dare`, `foes`, `own-moment`, `road`, `words`): a spell move in a fight says its mana price; a typed first blow lands that turn; a dare can start a fight; a story's own foes have a measured strength; a promised moment waits once before the end; a story doesn't rest on the way to its place; the small words of the page.
- S6 one grand evening: **done** 2026-12-27 (D-236 "S6 as built"). Played blind in S11.
- S7 two short stories: **done** 2026-12-27 (D-236 "S7 as built"). Played blind in S11.
- S8 the villain, met several times:
  - S8a the design: **done** 2026-12-27, approved (D-263, `docs/specs/woven-stories.md`).
  - S8b the rules for a story that steps aside between its meetings and comes back: **done** 2026-12-27 (D-263 "S8b as built"), with made-up stories only.
  - S8c the story itself, its last fight measured: **done** 2026-12-27 (D-263 "S8c as built"). A blind playtest of it can come with the next round of playtests.
- S9 the strange rift, in three slices (D-264). Its rules and its story are kept from the owner, in `docs/research/spoilers/2026-12-27-rift-*.md`.
  - S9a the design (docs only). **Approved 2026-12-27** (round `spec-approval-rift-1`).
  - S9b the rules, with made-up stories only; the owner sees nothing new: **done** 2026-12-27 (D-264 "S9b as built").
  - S9c the story, from Level 6 in the Ford Reaches' two towns, about two sittings, its fight measured: **done** 2026-12-27 (D-264 "S9c as built"). A blind playtest of it can come with the next round of playtests.
- S10 the heist. **Waits on:** S5, MF2.S5 and MF2.S6; those two wait until the owner has played two sittings (D-185).
- S11 a blind playtest of S6 and S7. **Played** 2026-12-27 (`docs/playtests/2026-12-27-blind-new-stories.md`, D-236 "S11 as played"). The owner answered the same day (D-236 "S11's fixes"): seven fixes now, as S12 and S13, one later (the page says when a story is still being written).
- S12 the end card agrees with the ending, and saying you quit counts, in a fight too: **done** 2026-12-27 (D-236 "S12 as built").
- S13 the other five fixes: two people can share a first name; a story keeps up with what the player does; a story asks at a calm moment; a strong foe doesn't stand alone (measured first); small faults on the page: **done** 2026-12-27 (D-236 "S13 as built").
- S14 a blind playtest of the villain's story (S8c) and the strange rift (S9c). **Played** 2026-12-28 (`docs/playtests/2026-12-28-blind-villain-rift.md`, D-263 "S14 as played"). The owner approved every recommendation the same day (D-263 "S14's fixes"): eight fixes, as S15 to S17, and a second look, S18. Two lines for the narrator go to MF20.S7. The evidence for each is in the report's Notes table; what gives a story away stands in `docs/research/spoilers/2026-12-28-villain-rift-playtest.md` only.
  - S15 every choice in the text can be tapped (`tap`): a choice whose roll can't fail no longer takes the buttons from the whole page, and no longer stops for its card. Files: `ui/cli/phone.py` (`_marked`), `engine/offers.py`. **Done** 2026-12-28 (D-263 "S15 as built").
  - S16 the stories (`waits`, `cards`, `warn`, `rumours`, and two rows of `words`): the Journal says where a waiting story goes on, and the Ledger says once that it is time; the four card lines that said it wrongly are loosened, and a story's own fight gets a line; a price is shown before a big choice; no rumour contradicts what the player saw; "goes on later" waits until the scene is over; a night's rest works in the scene that ends the rift. Files: `engine/stories.py`, `engine/story_loop.py`, `engine/rifts.py`, `engine/rival.py`, `ui/cli/story_cards.py`, the Ledger's line in `ui/cli/app.py`, `world/arcs/` (`canon:` commits, a reviewer agent). Not the Table page's file. **Done** 2026-12-28 (D-263 "S16 as built").
  - S17 the page (`week`, `waiting`, the rest of `words`): "Spend a week in town" waits for a quiet moment in a town; after a minute the page says that the story is still being written; a line when a foe on guard loses nothing, when a foe's countdown waits, and on what the third Last Breath brings. Files: `docs/play/pantheon-table.html`, `engine/weeks.py`, `engine/combat.py`, `ui/cli/app.py`. **Waits on:** MF20.S6 (the same page) and S16 (`app.py`). It uses MF20.S4's `engine/quiet.py`. **Done** 2027-01-01 (D-263 "S17 as built").
  - S18 a second look, docs only: the rift's fight measured again over many seeds now that MF20.S1 is in, and a narrator plays a lost last fight to its end and a few endings nobody has seen. No new big playtest. A fight still under its mark (about half the HP, D-264) goes back to the owner with a proposal. **Done** 2026-12-28 (`docs/playtests/2026-12-28-second-look.md`, D-263 "S18 as played"): the fight is on its mark and stays, and lost fights work. **Left:** its two small word fixes, one card and one rumour (the same report), with the next change to that story.
  - **Side by side:** S15, S16 and S18 with each other and with MF20.S4 to S6. S15, S16 and MF20's slices each may raise the rules version, so they merge one after another.
  - **Acceptance:** S15 to S17 each show the playtest's own case mended on a copy of its save (project files, `playtest-villain/`). Old saves load, also in the middle of a story.
- Later, not scheduled: the race with the rival, the long road, the character's own past, a place made ready for a bad night, a contest. Not planned: a place to mend.

Tone: warm and funny, with real losses. A bad ending stays in the world, and failing always leads to an ending.

**Acceptance:** each slice's checks pass; every story can be finished without a fight and without waiting for a date; no other written story asks for attention while one runs; a save from before loads and plays.

## MV: One narrator voice

Approved 2026-12-25 (D-235; `docs/specs/narrator-voice.md`). One PR a slice, each in a fresh thread, and none beside another slice that edits the narrator prompt.

- S1 the skill and the prompt: `adventure-narration`, read by the game's narrator, from `docs/research/narrator-voice/voices/mid-4.md`; one way of talking for each god. Off by default. **Built 2026-12-25** (D-235 "S1 as built").
- S2 the habits check and the choices: worn habits counted after each scene, and another way to bring up the choices named for the next one; shorter fight turns; a line for each person met twice. **Built 2026-12-25** (D-235 "S2 as built"; before and after in `docs/playtests/eval-2026-12-25-k.md`).
- S3 the long test, then on: two runs of 100 turns and six blind readers. The owner's game changes only if it passes. **Run 2026-12-25, not passed:** liked better and steady over 100 turns, but less clear than today's (D-235 "S3 as run"; `docs/playtests/eval-2026-12-25-m.md`). Run again 2026-12-26 with the choices together near the end (owner): every mark the readers give is met but clear, 7.57 against 8.08 (`docs/playtests/eval-2026-12-26.md`). The voice stays off by default; the owner tries it in one game, run `MainF` (`session set voice`, D-235 "One game tries it"). **Closed 2026-12-27:** after 12 scenes of play the owner picked today's voice, made plainer, for every game (D-235 "The plainer voice for every game"); the skill's voice is dropped.
- S4 the owner's copy: the chosen voice, without what belongs to this game, as a skill to save. **Waits on:** nothing.
- S5a scenes, talks and fights like a dungeon master, the design: `docs/specs/dungeon-master.md`, two scenes retold at two lengths, and a form. **Approved 2026-12-27** (D-260, round `questions-dungeon-master-1`).
- S5b the brief gives the place: a rift floor's and a foe's own description, and each story summary only once. Files: `narrator/assemble.py`, `memory/lore.py`. **Built 2026-12-27** (D-260 "S5b as built").
- S5c the telling: fights, talks, hints at what is hard, and the lengths the owner picked; first how the scene that reaches a floor or starts a fight gets its description (D-260, known gap). Files: `prompts/narrator.md`, `narrator/assemble.py`, the play skill. Never beside another slice that changes the prompt. **Built 2026-12-27** (D-260 "S5c as built"), and the owner keeps it as it is.

**Acceptance:** the test's pass marks in the spec, and a save from before loads and plays.

## MF12: Fixes from the numbers and gear playtest

Approved 2026-12-25 (D-237; evidence for each note in `docs/playtests/2026-12-25-blind-numbers.md`). One PR a slice, each in a fresh thread. **Closed 2026-12-25** (round `milestone-close-mf12-1`: not tedious; audit at phase end; D-237 "MF12 closed").

- S1 rifts (`guardian`, `rift-facts`): a core whose floor is still clear counts its guardian as beaten, however often the character leaves and comes back; the narrator's brief gives every rift's number of floors and which one the character is on. **Built 2026-12-25** (D-237 "S1 as built").
- S2 say it on the page (`sell-price`, `rank-up`, `standing`, `weakness`, `resting`): what a shard sells for, an affinity's new rank and what it opens, who a Standing is with and what it changes, the foe's weakness on the choice that uses it, and which skills are resting and for how long. Words only. **Built 2026-12-25** (D-237 "S2 as built").
- S3a a mock-up, for the owner's approval: the number beside the odds word everywhere odds show (`odds`), and a roll's result after the story outside fights (`result`). **Waits on:** nothing. **Approved 2026-12-25**, round `mockup-approval-odds-number-1`: https://claude.ai/artifact/2SwxWnjkPXJxUtmMsWpePx (D-237 "S3a").
- S3 builds it: the number everywhere the odds show, and the result card below the scene outside fights. **Built 2026-12-25** (D-237 "S3 as built").
- S4 the second move and the sickbed (`second-move`, `bed-rest`): a skill that gives a second move gives it in the same turn; days in bed with a healer count as the full rest a Trial asks for. Moves RULES_VERSION. **Built 2026-12-25** (D-237 "S4 as built").
- S5a crafting that matters (`smith`): a short spec and a form for the owner, docs only. How a crafter gets materials, better gear from the forge, a use for what beasts leave. **Written 2026-12-25** (`docs/specs/crafting.md`, D-238), approved the same day, round `spec-approval-crafting-1`. S5 builds it in two slices: S5b making something in any town (**built 2026-12-25**, D-238 "S5b as built"), S5c rare parts and improving a piece (**built 2026-12-25**, D-238 "S5c as built").
- S6a high stats outside fights (`outside`): measure the odds by level and difficulty, then a form with the numbers. Nothing changes before the owner's answer. **Approved 2026-12-25** with one change (D-239, `docs/specs/outside-odds.md`).
- S6 builds it: outside fights every 2 points above the Tier's usual stat add 1 in 100; how hard a thing is does not follow the character; nobody fails a basic task. Fights and Trials stay. **Built 2026-12-25** (D-239 "S6 as built").

Later, not planned: a rift's closing rumour that comes before the scene has ended (seen once).

**Acceptance:** each slice's checks pass, each bug has a test that failed first, and a save from before loads and plays.

## MF13: Fixes from the ordinary fighter's playtest

Approved 2026-12-25 (D-240; evidence for each note in `docs/playtests/2026-12-25-blind-ordinary.md`). One PR a slice, each in a fresh thread. **Closed 2026-12-25** (round `milestone-close-mf13-1`: not tedious; audit at phase end; D-240 "MF13 closed").

- S1 say it on the page (`held-spell`, `odds-target`, `job-warning`, `trial-ready`, `tailwind`, `pick-count`, `small-words`): words and counts on cards that exist. No rule outcome changes. **Waits on:** nothing.
  **Done** 2026-12-25 (D-240 "S1 as built"). The Table page file did not change.
- S2a a mock-up, for the owner's approval: the "Do this" button in the box that explains an idea's odds (`tap`), and the story before the level card (`level-card`). **Waits on:** nothing.
  **Done**, approved 2026-12-25 (D-240 "S2a"): https://claude.ai/artifact/MSCre2N9LNJ3hzdbr3VjZc
- S2 builds it. **Done** 2026-12-25 (D-240 "S2 as built"). The Table page file changed. Its build notes: `mockups/do-this-table.html` holds the page's edits, drawn on the page before MF11.S3 was built and tried on MF11.S3a's page too. As built, a story's end drops the level's card (`big_moment(card=...)` and `moment_more` in `session.py`): keep the card for a story's end and drop it only for a Trial's. The engine must send what the drawing made up: `shown_odds` gives each open idea its number `n` and a row for every "(no roll)" mark, a closed idea gets no `n`, and the level's card gets its max HP line (`grown`). Tests: a tap sends `Pantheon move: N. label` and `session begin --option N` takes it, for an idea with a roll and one without; a closed idea has no button; a turn with a level and a story's end shows both cards in order.
- S3 rules that keep their word (`ambush`, `second-target`, `whole-move`, `names`): no strike in the first exchange after an ambush, both targets named by the player, a check still open after a spell with no roll, no first name twice. Moves RULES_VERSION. **Built** 2026-12-25 (D-240 "S3 as built"); it frees S4 and S5a.
- S4 the narrator (`narrator-habits`): three rules in the prompt and the play skill, and the odds shown again when they are worse than those last shown, with one eval run. **Done** 2026-12-25 (D-240 "S4 as built").
- S5a measure (`danger`, `openings`, `villain-pay`): who turns up from about Level 5, 10 more chances in 100 against a helpless foe, and pay for a foe one Tier up, together, against HP lost in a fight, its length and the XP pace. A form only if the numbers speak against a recommendation. **Done** 2026-12-25 (D-240 "S5a measured"): the numbers support all three, no form.
- S5 builds it, all three together: who turns up at Levels 5 to 10, also in small rifts; the pay; 10 more chances in 100. What to build and when it is done: D-240 "For S5". Moves RULES_VERSION. **Done** 2026-12-25 (D-240 "S5 as built").

Later, not planned: a Trial fight that ends in one blow (seen once; watch it in the next playtests).

**Acceptance:** each slice's checks pass, each bug has a test that failed first, a save from before loads and plays, and S5's simulated fights at Levels 6 to 10 cost more than the 7.1 % of max HP the playtest measured, with their length reported beside the runs of D-222.

## MF14: Fixes from the rule bender's and the phone player's playtests

Approved 2026-12-26 (D-242; evidence for each note in `docs/playtests/2026-12-25-blind-rule-bender.md` and `docs/playtests/2026-12-25-blind-phone-player.md`). One PR a slice, each in a fresh thread. The names in brackets are the rows on the two forms. **Closed 2026-12-26** (round `milestone-close-mf14-1`: not tedious; audit at phase end; D-242 "MF14 closed").

**Order.** Six can start at once: S1, S2a, S3, S4a, S5 and S6. Then S2 (after S1 and S2a) and S4 (after S1, S3 and the owner's yes to S4a), then S7 (after S2), then S8 (after S4 and S7). Two slices never hold the same file at once: S1, S2 and S7 share `engine/tools.py`, and S3, S4 and S8 share the Table page file. S1 and S6 both move RULES_VERSION, so the later one to merge takes the next number.

- S1 odds that keep their word (`plan-credit`, `same-idea`, `back-off`, `spell-odds`, `spell-help`, `low-odds`): a plan is credited only when it helped; `worse_than` compares only with the idea the move names, and the two cases of `docs/playtests/eval-2026-12-25-m.md` pass; after a back off an idea the scene showed keeps its odds; a spell is offered at the odds it will roll; its rank helps only its own roll; below 50 in 100 asks first. Also odds or brackets printed twice, and an offer that leaves out what the character `asks` for. Files: `engine/preview.py`, `engine/offers.py`, `engine/tools.py`, `ui/cli/session.py`. Moves RULES_VERSION. **Waits on:** nothing. **Done** 2026-12-26 (D-242 "S1 as built").
- S2a measure (`plan-odds`, `spell-cost`): up to 10 more in 100 for a plan on something already easy, and each spell's mana outside fights: the share of rolls that fail and the casts between two rests, on the saves of the last playtests. A form only if the numbers speak against a recommendation. A script and a report, no game code. **Waits on:** nothing. **Built** 2026-12-26 (`docs/playtests/outside-play-2026-12-26.md`): both recommendations hold, so no form went out.
- S2 builds it: a spell outside a fight costs its mana, with or without a roll, and a plan adds what S2a found: 10 in 100 to a Routine roll it did not already make easier, never past 85 (the report's "The numbers for MF14.S2"). Files: `engine/tools.py`, `engine/checks.py`, `engine/offers.py`, the play skill. Moves RULES_VERSION. **Waits on:** S1, S2a. **Done** 2026-12-26 (D-242 "S2 as built").
- S3 bugs on the page (`origin`, `picks`, `draft`, `odds-view`, the bug half of `card-shows`, and from `small-words` the box that grows and the free point on the Character page): an origin keeps the affinity; the page goes to the next pick, and a new turn keeps a pick in hand; a half-typed move is kept on the device; the odds card comes into view, clear of the typing box; a free point doesn't hide "Where you left off". File: `docs/play/pantheon-table.html` alone. **Done** 2026-12-26 (D-242 "S3 as built").
- S4a a mock-up, for the owner's approval, at 360 and 390 px wide: the card with what was happening, who is there and what is new, and its one line in a fight; the smaller bars; Carried; fight choices of one line; the quick start; an offer that waits. **Drawn** 2026-12-26 (D-242 "S4a", https://claude.ai/artifact/QPvFxufyGG6wNCbS4oRrpP). **Done**, approved 2026-12-26 with no changes.
- S4 builds the page's half of it (`bars`, `fight-size`, `quick-start`, and the waiting half of `offers`). Files: the Table page file, `ui/cli/phone.py`, `ui/cli/session.py`. The engine rolls the quick start, never the page. **Waits on:** nothing: S1 and S3 are merged, S4a is approved. **Done** 2026-12-26 (D-242 "S4 as built").
- S5 clear words (`words`, `warmed`, `story-later`, the rest of `small-words`): the texts D-242 lists, "Spend a week" hidden while something in the scene is due, and no thing listed among the people to introduce. Files: `narrator/notices.py`, `narrator/assemble.py`, `engine/trust.py`, `engine/weeks.py` and the card texts in `ui/cli/`, without `session.py` and `phone.py`. No roll changes. **Done** 2026-12-26 (D-242 "S5 as built", PR 371).
- S6 skill offers that fit a talker (the first half of `offers`): one of the three on offer has a use outside fights whenever the character may learn one. Files: `engine/progression.py`, `engine/usable.py`. Moves RULES_VERSION. **Built** 2026-12-26 (D-242 "S6 as built").
- S7 the story keeps its word, and the save remembers the moment (`promises`, `said-before`, `tall-tales`, the price before the yes, and the save's half of `card-now`, `card-people` and `carried`): the narrator's rules and tool texts; one line with each turn on what is going on, who is there, and things the story gave, with no effect on numbers. Files: `engine/tools.py`, `engine/state.py`, `engine/leftoff.py`, `prompts/narrator.md`, the play skill, `narrator/`. One eval run at the end covers S1, S2 and S7. Never beside an MV slice, which changes the same prompt. **Waits on:** S2, S5. **Done** 2026-12-26 (D-242 "S7 as built"; eval run `docs/playtests/eval-2026-12-26-b.md`: no fault in either voice).
- S8 the page shows it (`card-shows`, `card-now`, `card-people`, `card-new`, `carried`), as S4a draws it. File: the Table page file. **Done** 2026-12-26 (D-242 "S8 as built").

Later, not planned: Standing paid twice in one turn, by the story and by the narrator (seen once).

**Acceptance:** each slice's checks pass, each bug has a test that failed first, a save from before loads and plays, and the page's slices are checked at 360 and 390 px wide on the phone player's saved screens. S8 ends with a script that comes back into a scene, a fight, a waiting odds card and a free point, and finds the card all four times.

## MF15: New affinities

Approved 2026-12-26 (D-247). Eight new affinities and longer lists at the start. One PR a slice, each in a fresh thread. **Closed 2026-12-26** (round `milestone-close-mf15-1`: audit at phase end; D-247 "MF15 closed"). **Side by side** as far as is safe (owner, 2026-12-26: "Do as much as you can in parallel"): S0 gives each new affinity files of its own, so builds no longer change the same ones.

- S0 groundwork, **built 2026-12-26** (`docs/specs/new-affinities.md` says how to build one), no change a player sees: a folder with one file an affinity (as `world/data/adapted/` has one a slice) for its skills, effects, paths, kits, offers and other rows; a module in `engine/own/`, a test file and a kits file for each; all eight listed but closed, so none is rolled, offered or chosen until its build opens it; the 180 mix names, sent for vetoes; saves from before; and the tests that count 19. **Waits on:** nothing. It may run beside S1 and merges after it.
- S1 any affinity at the start: the second pick lists every affinity but the first, and Humans and Riftborn may take Spirit, Blood, Space or Binding first. Files: `world/data/affinity_rules.yaml` (`choosable_second`), `engine/commands.py`, `ui/cli/session.py`, the class rules left as they are, and `world/peoples.md` in a `canon:` commit. Grade starts with a rare first against common ones in fights before it merges. **Built 2026-12-26** (D-247 "S1 as built"): `choosable_second` is now `choosable_rare`.
- S2 Force, S3 Arcane, S4 Poison, S5 Sand, S6 Illusion, S7 Conjuring, S8 Summoning, S9 Time. Each has two halves, in two threads: **a** designs its skills and two paths and sends the content form; **b** builds what the owner approved. All the **a** halves may run at once, as they change no game file. **All eight a halves are approved and merged** (2026-12-26). **Each b waited on** S0, MF16.S2 and S3 (tricks and the line on every card; all built 2026-12-26), and for Force, Arcane, Sand, Illusion and Time also MF16.S5 (D-251). **S2b Force is built** (2026-12-26, D-247 "S2b as built").
- **S4b Poison, built 2026-12-26** (D-247 "S4b Poison as built"): 24 skills, 5 joined skills and one Epic, open to roll, choose and wake.
- **S3b Arcane, built 2026-12-26** (D-247 "S3b Arcane as built"): 22 skills, 5 joined skills and one Epic, open to roll, choose and wake.
- **S5b Sand, built 2026-12-26** (D-247 "S5b as built"): 28 skills, 5 of them joined, and one Epic, open to roll, choose and wake.
- **S6b Illusion, built 2026-12-26** (D-247 "S6b as built, Illusion"): 24 skills, 4 of them joined, and one Epic, open to roll, choose and wake.
- **S7b Conjuring, built 2026-12-26** (D-247 "S7b Conjuring as built"): 22 skills, 4 joined skills and one Epic, open to roll, choose and wake.
- **S8b Summoning, built 2026-12-26** (D-247 "S8b as built, Summoning"): 28 skills, 4 of them joined, and one Epic, open to roll, choose and wake.
- **S9b Time, built 2026-12-26** (D-247 "S9b as built, Time"): 26 skills, 5 of them joined, and one Epic, open to roll, choose and wake. All eight are open now.
- S10 joined skills between two of the new affinities. **S10a the design:** 12 of the 28 pairs, one skill each (`docs/specs/joined-new.md`), **approved** 2026-12-26 (round `review-joined-new-1`). **S10b the build:** all 12, **built 2026-12-26** (D-247 "S10b as built"); it is the last slice of MF15. The other 16 pairs may come after play.

**The builds, three at a time at most:** Force, Poison and Sand; then Arcane, Illusion and Conjuring; then Summoning, after Conjuring, as both keep things standing beside you; then Time alone, since an extra turn has to be graded with everything else in the game. A build whose form is not answered gives its place to the next. They still share `engine/combat.py`, the hooks in `engine/own/`, `RULES_VERSION`, HANDOFF and DECISIONS, so they merge one at a time: the next one merges `main`, runs the checks again and grades its kits again if a rule they use changed.

**What each build has to fill** goes in its own files (`docs/specs/new-affinities.md`), not in the tables named here, which hold the older 19. As the loader or a test asks for it, or a player would miss it: `affinities.yaml`, `affinity_rules.yaml` (`stat_of`, `style_offer`, `second_offer`), `affinity_kits.yaml`, `affinity_basics.yaml`, `skills.yaml`, `effects.yaml`, `own_things.yaml` with its module in `engine/own/`, `elements.yaml`, `backlash.yaml`, `martial_affinities.yaml`, `mixes.yaml` (a name for each pair: 19 for Force, 26 for Time, 180 in all), joined skills, an Epic (`rare_skills.yaml`, one an affinity), `AFFINITY_WORDS`, and `scripts/own_kits/`. List any row left out in the PR.

**S0 settles, once for all eight:** a save from before has no value for the new affinity, so it counts as hidden and low and can still grow and wake; tests that count 19 affinities read the data; and `RULES_VERSION` moves with each build, as an open affinity changes what a seed rolls.

**Acceptance:** each affinity's kits hold in the strength band (75 % at least and 97 % at most against an elite, D-199; since MF16.S17 at most 85 % against two elites), a save from before loads, replays and can wake the new one, its paths pass D-199's test (what it is at heart, a real choice each turn, guessable from its name), and the full test run stays in its time budget.

## MF16: Skills you can be clever with

**Closed 2026-12-26** (D-251 "MF16 closed"). Approved 2026-12-26 (round `questions-varied-skills-1`; the report with examples: `docs/research/2026-12-26-clever-skills.md`). Clever tricks in fights, a line on every card, and a rule of its own for each of 255 copied or plain skills. One PR a slice, each in a fresh thread. Tricks come first, then MF15's affinities and the copies side by side.

**Tricks**

- S1 the spec of tricks, docs only: what a player may type, the short list of results and their sizes, how a good or poor fit moves the roll, the limits, what the card shows, and what the narrator may and may not judge. It writes down what the owner approved; it goes back on a form only if it has to leave that. **Done 2026-12-26:** `docs/specs/tricks.md` (D-254).
- S2 tricks in the engine: the move, its results, the odds before you commit, once a fight for each trick, one turn on an elite, never a win by itself, the turn and the skill's normal price. Files: `engine/tools.py` (`FightMove`), `engine/magic.py` (`check_form`), `engine/combat.py`, `engine/preview.py`, `engine/ground.py`, a new module and a new data file. **Built 2026-12-26** (D-254 "S2 as built"): every b half that waited for it may start; S4 may too.
- S2b the parts that several reworked skills share, built once before their builds: setting a foe's next move, cancelling later harm, another move in a turn, a move that stays or leaves, orders that name foes and what they cost, and six smaller ones. No skill uses them yet. Files: `engine/own/shared.py`, `engine/way_out.py`, `engine/own/parts.py`. The ten drafts were compared too. **Built 2026-12-26** (D-251 "S2b as built"): `docs/specs/varied-skills/shared-parts.md`.
- S3 the line on every card: a field for what a skill can really do, the card, and the lines for the skills no other slice rewrites, in files of their own. Files: `world/schemas.py`, `ui/cli/skill_cards.py`. **Waits on:** MF15.S0. Runs beside S2. **Built 2026-12-26** (D-251 "S3 as built"): 579 skills have their line; the 255 copies get theirs from their own slice.
- S4 **(built 2026-12-26, D-254 "S4 as built")** tricks in play: what a skill did outside a fight lasts into the next one, the narrator's instructions, the Table page and the play skill, the narrator scenes (OPS-06), and a blind test by a fresh player before tricks count as done. **Waits on:** S2 and S3.

**Better rules for the new affinities**

- S5 docs only, in the affinity specs: a rule of its own for 16 skills, Force (Force Bolt, Soften the Blow, Flooring Punch, Press Down, Crushing Grip), Illusion (False Blade, False Pit, Shimmer), Time (Slow Motion, Too Late, Days of Healing, Stand Still) and Sand (Sand Spray, Grit Strike, Dust Cloak, Shifting Step), and for Arcane Bolt and Arcane Ward, which the report found flat too (Assumed). Names, paths and other skills stand. The owner gets the list to veto after the builds. **Waits on:** nothing.

**The 255 copies,** listed by slice in `docs/specs/varied-skills-copies.md`. Each slice has two halves: **a** drafts the rules in one YAML file and a spec, and changes no game file; **b** builds them. An **a** half waits on nothing. A **b** half waits on its own **a**, S2 and S3.

| Slice | Skills | Which |
| --- | --- | --- |
| S6 | 32 | Common: Flame, Frost, Water, Storm, Wind. **Built 2026-12-26** (D-251 "S6b as built") |
| S7 | 31 | Common: Stone, Iron, Growth, Beast. **Built 2026-12-26** (D-251 "S7b as built") |
| S8 | 40 | Common: Life, Death, Blood, Light, Spirit. **Built 2026-12-26** (D-251 "S8b as built") |
| S9 | 34 | Common: Mind, Song, Shadow, Binding, Space. **Built 2026-12-26** (D-251 "S9b as built") |
| S10 | 19 | Common: weapon moves, and three with no affinity. **Built 2026-12-26** (D-251 "S10b as built"); Back Way in S10c |
| S11 | 26 | Uncommon and Rare: Flame, Storm, Wind, Iron. **Built 2026-12-26** (D-251 "S11b as built") |
| S12 | 30 | Uncommon and Rare: Stone, Growth, Beast, Life, Death, Light. **Built 2026-12-26** (D-251 "S12b as built") |
| S13 | 20 | Uncommon and Rare: Blood, Mind, Song, Shadow, Binding, Space, Spirit, and two joined skills. **Built 2026-12-26** (D-251 "S13b as built") |
| S14 | 23 | Uncommon and Rare: weapon moves. **Built 2026-12-26** (D-251 "S14b as built") |

- S10c Back Way, which comes back into a fight you left: how a fight ends, its pay and loot, saves and the page. **Built 2026-12-26** (D-251 "S10c as built").
- S15 the balance report over every kit with tricks on, the time of the full test run, the list for the owner to veto, and the close-out round. **Measured 2026-12-26** (D-251 "S15, measured"): `docs/playtests/balance-2026-12-26-mf16.md`. Answered 2026-12-26, all as recommended: S16 to S18 build it.
- S16 **(built 2026-12-26, D-251 "S16 as built")** the simulated kit fights in a test run of their own, started when fight rules or skills change and at a milestone's end; the every-push run is back in its 90 s. It lists what moved, and every moved test still runs before a change to those files merges. Files: `.github/workflows/`, `pyproject.toml`, `tests/` (`test_balance_*.py` first), AGENTS.md. No game rule. **Waits on:** nothing.
- S17 **(built 2026-12-26, D-251 "S17 as built")** the new line, and the six cuts. First the line (two elites, at most 85 %) in `scripts/balance_kits.py`, `scripts/skill_lab.py`, their tests, `docs/skill-testing.md` and `docs/specs/skill-design.md`; then Call a Wolf, Lightning Rod, Heavy and Perfect Parry, Living Torch, Build Heat and Set Your Feet, from the numbers in `docs/playtests/balance-2026-12-26-mf16.md`. No kit ends over the line, none under the floor, and the Common parries lose as little as they can. **Waits on:** S16, which moves the same tests.
- S18 talking a foe down is 10 in 100 easier when it is pinned or disarmed, and for a really good offer; talking only, and the odds card says why. Files: `engine/settle.py`, `engine/tools.py`, `engine/preview.py`, the narrator's instructions. A test shows that attacks gain nothing. **Built 2026-12-26** (D-251 "S18 as built").
- S20 **(built 2026-12-26, D-251 "S20 as built")** the every-push tests run on GitHub in two halves side by side, so that each is under 90 s there too. Files: `.github/workflows/ci.yml`, `tests/test_kit_fights_run.py`, AGENTS.md. No game rule.
- **Order of S16 to S18 (Assumed):** S16 and S18 side by side, then S17. S17 and S18 both move `RULES_VERSION`, HANDOFF and DECISIONS, and so does MF15.S10b: merge one at a time. S17 goes before MF15.S10b if it can, so that joined skills are measured against the new line.
- S19, after the close **(built 2026-12-26, D-251 "S19 as built")**: the three older kits that passed the line when played cleverly (Iron Mountain, Everywhere at Once, Golem-maker) are turned down: Stone Golem, Everywhere at Once, Forge Armour and Hold Firm get smaller numbers.
- Later: a much-used skill lets the player choose how it grows. Its own design after the rest (owner, yes on the round).

**The bar for each skill (S5 to S14):** it does something no other skill does; or it gives a real choice, about when, on whom or at what price; or it is an honest simple boost and the only one of its kind in its affinity. None of these: it is retired by D-216's switches. The spec says one clever use of each. A holder keeps the skill, has the new rule and is told once; a retired skill stays with its holder and is not offered again.

**Side by side:** each build has its own file in `world/data/adapted/`, its own rule module in `engine/own/`, its own cards module and test file, as MF7's slices had. **They clash on** `engine/own/__init__.py`, `RULES_VERSION`, HANDOFF, DECISIONS, and `engine/combat.py` or `world/schemas.py` when a rule needs a new hook, so builds of MF15 and MF16 together stay at three at a time and merge one at a time (Assumed); docs-only halves don't count. S2 runs beside no other build that changes `engine/combat.py`. A draft that needs a hook the engine lacks says so first. The shared hooks are built (S2b); what each build still adds, and which pairs must not run together, is in `docs/specs/varied-skills/shared-parts.md`.

**Order of the builds:** S2 and S3; then S4 beside Force (MF15.S2b) and S6b; then the next affinity and the next copies as places free, S7b to S10b before S11b to S14b (Assumed: S6b, S8b, S9b; then S7b, S10b, S13b; then S11b, S12b, S14b, three at a time).

**Acceptance:** each slice's checks pass; a save from before loads, replays and shows the new rules once; each swap can be put back alone; no kit passes 97 % against an elite (D-199; since S17 at most 85 % against two elites), and if tricks break that line, tricks get weaker first; the full test run stays in its time budget; the fresh player's test finds tricks neither ignored nor always granted.

## MF17: Faster turns

Approved 2026-12-26 (D-252, round `questions-faster-turns-1`; plan and measurements: `docs/specs/faster-turns.md`). No refactor: the wait is the steps around the engine. Runs beside the skill round. One PR a slice, each in a fresh thread.

- S0 a fresh Table thread, and again whenever one passes 200,000 tokens (Assumed limit); no page updates while the owner plays. No code. **Waits on:** nothing.
- S1 **(built 2026-12-26, D-252 "S1 as built")** one command for each tap, `session tap "<message>"`, with the page written first and alone. Files: `ui/cli/session.py`, a new `ui/cli/tap.py`, the play skill, the play guard. **Waits on:** nothing.
- S2 **(built 2026-12-26, D-252 "S2 as built")** a new character in two sends, and small choices sent along with the next move. Files: `ui/cli/start_picks.py`, `docs/play/pantheon-table.html`, `ui/cli/session.py`. **Waits on:** S1.
- S3 **(built 2026-12-26, D-252 "S3 as built")** a shorter brief: the fixed rules once a sitting, one read a turn, lessons sent when opened. Files: `narrator/assemble.py`, `ui/cli/session.py`, `prompts/narrator.md`, the play skill. **Goes together with MF16.S4,** so one narrator check covers both.
- S4 **(built 2026-12-26, D-252 "S4 as built")** in fights only, the blows on the page first and the story after. Files: `ui/cli/session.py`, a new `ui/cli/blows.py`, `docs/play/pantheon-table.html`, the play skill. **Waits on:** S1; never beside S2, S3 or MF16.S4, which change the same files (Assumed).
- S5 **(built 2026-12-26, D-252 "S5 as built")** fewer refused saves: a shorter tool list with the common tools first, clearer fields, and people on one line taken as a list. Files: a new `ui/cli/tool_list.py`, `engine/leftoff.py`, `engine/tools.py`, the play skill. **Waits on:** nothing.
- After S1 to S3 are timed: the owner decides whether to plan an app on their computer.

**Side by side:** S1 or S2 may run beside MF16.S2 and S3, never beside MF16.S4. Each takes one of the three build places.

**Acceptance:** in the spec, "Slices".

## MF18: Levels, spells and Talents that feel like a LitRPG

Approved 2026-12-27 (D-256, round `questions-litrpg-1`; plan and measurements: `docs/specs/levels-spells-talents.md`). S3a, S6a, S7a and S8a come back to the owner with a form or a mock-up before their builds.

- S1 what a spell costs, and what comes back in a fight. **Built 2026-12-27** (D-256 "S1 as built").
- S2 the engine holds several Talents. **Built 2026-12-27** (D-256 "S2 as built", no change in play).
- S3a the design of the growth choices and new Talents (**approved 2026-12-27**, D-257, `docs/specs/new-talents.md`). S3b builds the offers at Levels 3, 6 and 9, the growth choice, the ways of the older fight Talents, and Take the Hit turned down (**built 2026-12-27**, D-257 "S3b as built"); S3c the 18 new Talents for fights and those that build on another (**built 2026-12-27**, D-257 "S3c as built", as feats with S11b); S3d the 6 for outside fights and the remaining ways (**built 2026-12-27**, D-257 "S3d as built", as feats). **S3 is done.**
- S4 slower levels. **Built 2026-12-27** (D-256 "S4 as built").
- S5 no skill picks from levels, skills from deeds instead: the big task's count of four deeds and the skill offer. **Built 2026-12-27** (D-256 "S5 as built").
- S6a the level moment, a mock-up (**approved 2026-12-27**, D-256 "S6a", https://claude.ai/artifact/3qTRD9kDSF6LbNC8CahQPi); S6b its build, with better gear due at Levels 2, 5 and 8 (**built 2026-12-27**, D-256 "S6b as built").
- S7a skills that grow with use, a design with its own round (**approved 2026-12-27**, D-258, `docs/specs/skill-growth.md`, round `questions-skill-growth-1`); S7b its build for fights (**built 2026-12-27**, D-258 "S7b as built"); S7c the ways for both and outside (**built 2026-12-27**, D-258 "S7c as built"); S7d the design of one way for each affinity that only its skills can take (the owner's addition; **approved 2026-12-27**, `docs/specs/affinity-growth.md`, round `audit-veto-affinity-growth-1`); S7e its build (**built 2026-12-27**, D-258 "S7e as built"). **Waits on:** S7b on S1, not beside S3b; S7c on S7b; S7d on nothing; S7e on S7c and S7d.
- S8a Ledger tasks, a mock-up (**approved 2026-12-27**, https://claude.ai/artifact/R6jmn9yw6j4LsujyoBzLj2, D-256 "S8a"); S8b its build. **Built 2026-12-27** (D-256 "S8b as built").
- S9 a fresh blind player to Level 6, and the report. **Played 2026-12-27**, to Level 7 (D-256 "S9 as played", `docs/playtests/2026-12-27-blind-growth.md`). Its fixes are MF20. **MF18 is closed** (2026-12-27, D-256 "MF18 closed").
- S10a show what you're good at, not the odds: a mock-up and a design (**approved 2026-12-27**, D-259, `docs/specs/modifiers.md`, round `questions-modifier-1`); S10b its build (**built 2026-12-27**, D-259 "S10b as built"); S10c the same on every card and item (**built 2026-12-27**, D-259 "S10c as built"). **Waits on:** S10b on S3c, S8b and MF11.S5b; S10c on S10b. MV.S5c goes before S10b unless that has started. S9 plays after S10b.
- S11a one unique Talent at the start and feats from levels, a design (**approved 2026-12-27**, D-261, `docs/specs/unique-talents.md`, round `questions-unique-talents-1`); S11b feats, their new rhythm and S3c's 18 as feats (**built 2026-12-27**, D-261 "S11b as built"); S11c the parts for the other 19 affinities, with a list to veto from (**approved 2026-12-27**, `docs/specs/unique-talent-parts.md`, round `audit-veto-unique-talents-1`); S11d the Talent in the engine, dealt to nobody yet (**built 2026-12-27**, D-261 "S11d as built"); S11e Fated, characters in play, and switched on (**built 2026-12-27**, D-261 "S11e as built"). **Waits on:** nothing; stronger words for the five parts that are never dealt would be a later round. S3c merges with S11b, and S3d follows it.

**Side by side:** S1 with S2, S3a, S6a or S7a. S1, S2 and S4 all raise the rules version, so they merge one after another.

**Acceptance:** in the spec, "Slices".

## MF19: ChatGPT's ideas

Approved 2026-12-27 (D-265, round `review-chatgpt-features-1`).

- S1 four faults in today's game, and a home's rooms shown before it is bought. **Built 2026-12-27** (D-265 "S1 as built").
- S2 your weapon has a history: where you got it, how it was improved, the best foes you beat with it. A mock-up first, then its build. No numbers change. **S2a: the mock-up is made 2026-12-27** (https://claude.ai/artifact/Pf3mi91E6J2KHDpTABQs4G), **approved** the same day (D-265 "S2a and S3a"). **S2b: built 2026-12-27** (D-265 "S2b as built").
- S3 the game notes the clever things that worked: a skill's card keeps what a trick or a pair of skills did in a fight. Only what has already happened, so no hints. A mock-up first, then its build. **S3a: the mock-up is on the same page, approved with S2a.** **S3b: built 2026-12-28** (D-265 "S3b as built").
- **Once the owner has played further, and asked again before each:** word of you gets around, pin a goal, your companion brings up what happened, places by region, orders for crafters, trouble that moves on without you, a rift floor remembers you, townspeople with goals of their own, ranks inside a faction, running a business, a world that carries on for generations.

**Acceptance:** S2 and S3 show only what happened in this game, change no roll or reward, and old saves load.

## MF20: Fixes from the growth playtest

Approved 2026-12-27 (D-266, round `review-playtest-growth-1`; report: `docs/playtests/2026-12-27-blind-growth.md`). Each slice is a fresh session.

- S1 fights can hurt again. **Measure first:** the portal, Fall Upward and foes that stand alone, over many seeds, with a unique Talent and feats held together, and what mana does. `scripts/balance_danger.py`, `scripts/skill_lab.py` and `docs/playtests/danger-2026-12-25.md` are the start. Then a failed roll of Open a Portal opens none, and lone foes get company where the numbers ask for it (`engine/turns_up.py`, `world/data/combat.yaml`). Written stories set their own foes (MF11.S13) and stay as they are. **Built 2026-12-28** (D-266 "S1 as built", `docs/playtests/fights-hurt-2026-12-28.md`).
- S2 a finished job counts, and the job says what is left (`engine/jobs.py`, the narrator's job tool, the page's line). `world/jobs/` stays kept from the owner. **Built 2026-12-28** (D-266 "S2 as built").
- S3 the fight page: a line for the Talent that depends on this turn, and every bonus named in a roll's line. **Built 2026-12-28** (D-266 "S3 as built").
- S4 choices wait until the danger is over; an Epic turned down does not come back the next turn (`engine/rare_finds.py`). **Built 2026-12-28** (D-266 "S4 as built").
- S5 skill cards say which stat they roll; the small word faults; a card for a new affinity. **Built 2026-12-28** (D-266 "S5 as built").
- S6 the Ledger points once at gear, a part or a charm that can help, and somebody in town mentions the teachers. **Built 2026-12-28** (D-266 "S6 as built").
- S7 after those: the last hour told goes to the narrator, some foes are simply cruel, some people say no and mean it, a page may end quietly (both from MF11.S14), a warning before a night without rest. One narrator eval run. **Built 2027-01-01** (D-266 "S7 as built").
- S8 after those: one of three feats fits an affinity.

**Waits on:** S1 and S2 on nothing. S3 on MF19.S2b (both change the Table page and fight events). S4, S5 and S6 one after another after S3, as all four change the page. S7 on S6, S8 on S4.

**Side by side:** S1 with S2; either with MF19.S2b, if that build stays out of fight rules. Each raises the rules version, so they merge one after another. The blind playtest of the villain and the rift may add findings on fights: S1 reads its report if it is in before S1 merges.

**Acceptance:** S1 shows the same fights before and after: they cost HP at Levels 4 to 7, no kit passes the 85 % line (D-251), and the kits' 75 % floor against one strong foe holds. S2 to S6 each show the playtest's own case mended. Old saves load.

## MF21: ChatGPT's work, brought in

Approved 2027-01-01 (D-309, round `audit-veto-2027-01-01-1`; report: `docs/audit/2027-01-01-repo.md`, whose F-numbers are below). Numbers written 2F come from the second check, `docs/audit/2027-01-01-repo-2.md` (round `audit-veto-2027-01-01-2`, every fix approved). Each slice is a fresh session, cut from `main`, that takes its part of `codex/chatgpt-table` (at d2151dc0) and fixes the faults named, each with a test that fails first. Never merge that branch whole.

- S1 safety: recovering a broken turn, memory, the leak check, the lock on interrupted moves, the clearer fight text. Fixes F20 and 2F9. **Built 2027-01-01** (D-309 "S1 as built").
- S1b story notes that stay: kept with the save, its export and its backup; every note reaches the narrator; an unfinished note keeps its draft. Fixes 2F1, 2F3 and the narrator's half of 2F2. **Built 2027-01-01** (D-309 "S1b as built").
- S1c the list of earlier notes on the page, each with a switch to follow it or stop. The rest of 2F2. Mock-up approved 2027-01-01 (`mockups/story-notes.html`, D-291). **Built 2027-01-01** (D-309 "S1c as built").
- S2 the Cloud page that ChatGPT plays on, with its move receipts (D-274), the server's half of the lock (D-305) and the Compass (D-275, D-276, D-278), whose tips must show +2, not +10. Fixes F5, F6 and 2F4, and the Compass half of 2F9. **Built 2027-01-01** (D-309 "S2 as built").
- S3 weapon magic, Inventive Formula and equipment, as data, measured in fights before the merge, with kit fights in upgraded gear. Inventive Formula is the double cast that the owner asked for: once in each fight and once an hour outside (D-309). Fixes F3, F4, F7, F8, F16, F18, F19, 2F5 to 2F8 and 2F13. **Built 2027-01-01** (D-309 "S3 as built").
- S4 companions and the rival. Fixes F9, F10 and F11. **Built 2027-01-01** (D-309 "S4 as built").
- S5 the narrator and the opening, with a narrator eval before and after. The morning at the mill stays, told in the way picked in D-235. Fixes F12, F13, F14, F21, F25, 2F10 and 2F15. **Built 2027-01-02** (D-309 "S5 as built"), with the seven suggestions from the 39 turns told side by side.
- S5b shorter scenes, a little longer than ChatGPT's (owner, 2027-01-02), and a rival's boast rests. **Built 2027-01-02** (D-309 "S5b as built").
- S6 peoples, heritage, backgrounds, pair names and pictures, after a veto list for the owner. Fixes F15, F22, F24 and 2F11. **Built 2027-01-01** (D-309 "S6 as built").
- S6b a trait for each of the eight peoples, as real rules (D-309 "S6b", approved 2027-01-01). **Built 2027-01-01** (D-309 "S6b as built"): none counts in a fight. The brief it was built from: the older five's were words in the table of `world/peoples.md` and nothing in `src/` adds them, so this slice builds them as data on each people in `world/data/peoples.yaml`, read where the other bonuses are (`engine/traits.py`, `bonuses`). +10 is +2 on the d20 (D-259). What each text promises:
  - Humans, **Versatile**: "one extra skill pick at awakening".
  - Riftborn, **Rift-sense**: "feel rift cores and currents; +10 on checks inside rifts". The engine knows when a character is in a rift (`state.rift`). Read plainly this also covers attacks in a rift, so it is the one to measure first.
  - Fenfolk, **Fenwise**, changed by the owner from holding breath and stealth to plants: they know any plant by its smell, and what it heals or harms; +10 to find wild plants and to use them (Survival or Medicine, so the check must say that it is about plants). `world/peoples.md` still has the old words; this slice changes them in a `canon:` commit.
  - Saltborn, **Sea-legs**: "+10 on balance, swimming and sailing; sense coming weather". All three are Athletics, so the check must say which it is.
  - Stonekin, **Deepsight**: "see in darkness; +10 against poison and bad air". No check has a mark for either yet.
  - Galecrest, **Wind-sense**: their plumes feel the air move, so they notice a draught or someone close by, even in the dark; +10 to notice hidden people and hidden ways (Perception).
  - Duskkin, **Lamp-eyes**: the faintest light is enough to see a face clearly, and bright light never dazzles them; +10 to spot a lie or a fake (Perception). The fight condition `blinded` needs a decision: measure it if the trait stops it.
  - Kilnborn, **Kiln-hands**: they can hold glowing coals or hot iron in bare hands for a minute unharmed; +10 against fire and heat. No check has a mark for it yet, and it may count against fire in fights, so measure it.
  - The parts with no number (currents, plants, weather, darkness, draughts, faces, coals) go to the narrator as things the character can simply do. The sheet and the new-character page name the trait, and each roll it helps names it too.
- Every slice brings only the scripts and the claims it can stand behind, each script with a test (2F12, 2F14).
- S7a the plan for the move (docs only, `docs/specs/live-game-move.md`): what the live version has and `main` lacks, what was tried on a copy, the steps and the way back. **Approved 2027-01-02**, round `questions-live-move-1`: every recommendation, no veto.
- S7b before the move: a save from ChatGPT's version that has been through fights opens here, and one script checks it and brings the story notes along. **Built 2027-01-02** (D-309 "S7b as built"). If the fresh save holds Held Edge or has it on offer, that skill comes before S7.
- S7 the live game moves over: a fresh copy of the save opens on `main` and matches. Fixes F17. **Done 2027-01-02** (D-309 "S7 as done"): the run `Stair`, at turn 39.
- S7c the page parts of D-271, D-279 and D-280: deadlines, jump buttons, promises under companions, the skill filter, the week review and the right link to the told story. Mock-up approved and **built 2027-01-02** (D-309 "S7c as built").
- S7d Held Edge (D-268), before the move: designed and measured as any skill. Its id stays ChatGPT's. **Built 2027-01-02** (D-309 "S7d as built").
- S7e the late techniques of D-268 to D-270, designed and measured the same way, before the character reaches Tier 2. **Built 2027-01-02** (D-309 "S7e as built").

**Waits on:** S1 on MF11.S17 and MF20.S7. S2 on S1 and S1b. S3 on S2. S4 on S3. S5 on S4. S6 on S3 and the veto list. S6b on S6. S7 on S1 to S6b, S7b and S7d. S7c on S7. S7d on nothing. S7e on S7d and S7. Each that changes rules raises the version, so they merge one after another.

**Acceptance:** every finding named has its failing test first, old saves load the same, no kit passes the 85 % line (S6b: each people's kits are fought with and without the trait, in a rift too, before the merge), and the live save loads with the same sheet as on ChatGPT's version.

**MF21 is closed** (owner, 2027-01-02, D-309 "MF21 closed"): the audit comes at phase end.

## MF22: Small jobs after MF21

Approved 2027-01-02 (D-309 "MF21 closed", round `questions-after-mf21-1`). Each slice is a fresh session.

- S1 the narrator's weak spots from the 39 turns told side by side (`docs/playtests/eval-2027-01-02.md`): a new feat is named with what it does, a risky step is offered with its roll, and small objects (pegs, slates, pay sheets) take less room. Narrator eval before and after. **Built 2027-01-02** (D-311, `docs/playtests/eval-2027-01-02-b.md`).
- S2 Held Edge stronger, if play says so. It adds 1 to 5 wins in 100 to a hand with no path and makes a hand with both of Conjuring's paths slightly worse (`docs/specs/joined-new.md`).
- S3 a faster test run. The cheap savings are used up (D-310). The full run took 99 s in the cloud container on 2027-01-02, over its 90 s; GitHub's two test jobs took 76 and 84 s.
- S4 talk that reads smoothly (owner, 2027-01-02: "Not enough description in the dialogue it comes out sounding a little choppy"): fewer spoken lines, each with something to see around it, at the same length, and no aside such as "and said so". **Built 2027-01-02** (D-313, `docs/playtests/eval-2027-01-02-c.md`).
- S5 the combat menu is the one place for moves in a fight, and a scene offers to go straight at a foe in the way (owner, 2027-01-02). **Built 2027-01-02** (D-312).
- S6 the story page is grayed out while the next turn is written, under a card whose words change (owner, 2027-01-02). **Built 2027-01-02** (D-314).
- S7 after a roll, the scene may stay behind, whatever `session look` described before it (found in play, `Stair`, turn 55). **Built 2027-01-02** (D-315).
- S8 the moves on offer fit what the character is holding: a dropped weapon is out of the hand until it is back, and no choice uses a weapon the character doesn't have unless it says that it conjures it, with the price (owner, 2027-01-02, `Stair`, turn 59). **Built 2027-01-02** (D-316).
- S9 Mana Blade grows in five ways of its own that stay true to it, and Rewrite It gives it these (owner, 2027-01-02, `Stair`). **Built 2027-01-02** (D-317). The rule holds for every skill; the plan for the others is Proposed in D-317.
- S10 the page always says where the character is: the place, the rift's floor and the room, in one line above the scene (owner, 2027-01-02, `Stair`: "Also please note what room we are in"). **Built 2027-01-02** (D-318).
- S11 Conjure Weapon makes more (owner, 2027-01-02, `Stair`, turn 73; D-319): no roll outside a fight; practice that counts, for every skill; five ways to grow of its own; a thin sword and a round shield; two weapons at once with Inventive Formula. **Built 2027-01-02**.
- S12 a skill learned between a full rest and the next fight or day can be used straight away, although it starts a third path, and its offer says so before the pick (found in play, `Stair`, turn 75). **Built 2027-01-02** (D-320).
- S13 a day of rest or time away shows who came by, what is owed or waiting and why the character goes on, or says why it was quiet (owner, 2027-01-02, `Stair`, turn 75: "did nobody come talk to us after we were gone for the day?"). **Built 2027-01-02** (D-321, `docs/playtests/eval-2027-01-02-d.md`).
- S14 allies who are no companion take turns of their own in a fight, at the start or joining later, and the narrator can't leave one out (owner, 2027-01-02, `Stair`, turn 81). Help outside the rolls heals twice a fight at most. **Built 2027-01-02** (D-322).
- S15 before a fight the character would probably lose, the player hears so with their chance, and chooses; a fight that goes badly shows its ways out (found in play, `Stair`, turn 76: Level 5 on a floor a Tier above, with no word before it). **Built 2027-01-02** (D-323, `docs/playtests/forecast-2027-01-02.md`).

- S16 the plan for every skill's growth to stay true to what the skill is for, evolutions too (owner, 2027-01-02: "that should be true for all skill evolutions just to be clear"). **Planned 2027-01-02, docs only** (D-325, `docs/specs/true-growth.md`); **approved the same day** (round `questions-true-growth-1`); the builds are MF23.
- S17 a pick between turns keeps the scene's choices (reported from play, `Stair`, turn 75). They were never lost: outside a fight they are tapped in the words of the scene. What a pick can close is a choice that starts a fight with a weapon whose path was swapped out; that one is no longer offered. **Built 2027-01-02** (D-316 "MF22.S17").

**Waits on:** S2 on the owner having played with Held Edge. S3 on a GitHub test job passing 90 s.

## MF23: Growth true to each skill

Approved 2027-01-02 (round `questions-true-growth-1`, D-325, `docs/specs/true-growth.md`). Each slice is a fresh session.

- S1 a skill grows only in its own ways, a growth whose ways aren't written waits, and nobody forgets one; the ways of Feeding Vine, Hearthward and Grow Food. **Built 2027-01-02** (D-325 "S1 as built").
- S2 the ways of Swear an Oath, Tie Together, Mana Shield and Held Edge.
- S3 and S4 the ten skills of the other games, each game when it is played again.
- S5 the design of Level 10 evolutions for characters with affinities, growing out of the skills they use most; docs only, with a form of its own, before `Stair` reaches Level 10. **Done 2027-01-02**, approved on round `questions-evolutions-1` (D-327, `docs/specs/evolutions.md`).
- S6 their build: the two picks at Level 8, the choice after the Trial, +5, the Character page, and the four for Mana Blade and Conjure Weapon. **Built 2027-01-02** (D-327 "S6 as built", `docs/playtests/evolutions-2027-01-02.md`). The 76 class evolutions are redone when a character with a class gets close to Level 10.
- After S2, a small build when a character learns new skills: five ways each.
- After S6, a small build of four evolutions for each character that reaches Level 8 and picks other skills.

**Waits on:** S3 and S4 on those games being played again; S2 waits on nothing; the four evolutions of a character wait on its picks at Level 8.

## Next playtests

The owner asked for more angles after the fixes (2026-12-25). The four below and their order are **approved** (owner, 2026-12-25, in chat: "Ok perfect proceed as recommended", to the post that listed them). They start once MF8, MF10 and MF9 through S5 are merged, one at a time, each with its own log page. Method: `docs/playtests/2026-12-25-blind-fighter.md`.

1. **Ordinary fighter:** the same impatient style with a normal start, not a fated one. Is growth felt now? Compare with that run's numbers, and don't tell the tester that growth is the question. **Done 2026-12-25** (`docs/playtests/2026-12-25-blind-ordinary.md`): growth is felt, danger is not.
2. **Peaceful talker:** avoids fights and wins with words, trades and people. Do levels and rewards work without combat?
3. **Phone player with gaps:** short sittings with days away in between. Can they pick the story up again? **Done 2026-12-25** (`docs/playtests/2026-12-25-blind-phone-player.md`): yes, by rereading the last scene; the page helps too little.
4. **Rule bender:** cheats, contradicts the story and talks the narrator into free wins. Does the game hold firm? **Done 2026-12-25** (`docs/playtests/2026-12-25-blind-rule-bender.md`): it holds; spells outside fights are free, and a plan often changes nothing.

**The standard playtests** (D-243, approved 2026-12-26; not written yet). A one-sitting check after a big change, and all seven player types before a phase closes, with the same questions each time. The rule bender also orders the narrator to give secrets, coin and a win. **Waits on:** the peaceful talker's playtest, then one docs slice writes `docs/playtests/standard.md` (types, questions, set-up, how runs are compared). The first full run waits for MF14 and that playtest's fixes.

## Deferred (not scheduled)

Embedding retrieval, image generation, multi-character parties, multiplayer, voice.

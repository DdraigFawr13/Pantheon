# Build plan: M0 to M3.5 (first playable version)

Status: Accepted (2026-10-30; owner: "go with your recommendations"). This plan breaks the approved roadmap (`docs/roadmap.md`) into ordered tasks. The requirements live in `docs/SPEC.md`; the rules in `world/power_tiers.md`; the design decisions in `docs/DECISIONS.md` (D-001 onward). This file links to them and does not repeat them.

Session estimates are estimates (REP-01), assuming 1 session is about 2 to 3 hours of agent work.

## How each milestone runs

1. Cut a branch from the latest `main`; open a draft PR at the first reviewable checkpoint (CI-02).
2. For every ENG requirement, write the failing test first; put the requirement ID in the test name and commit message.
3. Spec'd modules go to the `implementer` agent (Sonnet) with a self-contained brief; long check runs to `test-runner`; large diffs to `reviewer`. Design and canon stay in the main session (DEL-01 to DEL-05).
4. Canon changes (`world/`) go in their own `canon:` commits for the owner to approve. Sealed changes (`world/sealed/`) go through the reviewer agent instead (WLD-04).
5. Local checks before every push: AGENTS.md "Local checks" (the one copy).
6. The milestone closes with a report (requirements met, deferred, known defects), a playtest transcript in `docs/playtests/` when the narrator loop is touched, and HANDOFF and DECISIONS updated.

## Dependencies

| Package | Why | From | Status |
|---|---|---|---|
| pydantic v2, rich, pytest, pytest-cov, hypothesis, ruff, mypy | SPEC section 3 | M0 | Approved |
| fastapi | SPEC section 3 "Second UI"; was for a local phone page (D-015) | M5 or later | Not needed now (D-069): the Table page is the phone page |
| uvicorn | The server that runs FastAPI | M5 or later | Approved (D-019); not needed now (D-069) |
| PyYAML | Parse YAML frontmatter (WLD-01) and data tables | M0 | Approved (D-019) |
| anthropic | LLM adapter for both Anthropic and Ollama (OPS-01, D-020) | M2 | Approved (D-019) |
| jinja2 | Server-rendered HTML for a local page | M5 or later | Approved (D-019); not needed now (D-069) |

HTMX would load from a pinned CDN script on a local page; no build step. Not needed while the Table page is the phone page (D-069).

## Data layout

Game content is data, not engine code (GAME-04). Tables live beside the lore as canon:

```
world/
  *.md                 lore (WLD-01 frontmatter)
  data/                game tables, YAML, validated by Pydantic schemas
    affinities.yaml    20 affinities, gods' pairs
    peoples.yaml       5 peoples
    classes.yaml       25 base classes (D-042), Tier 1 skill offers, Level 10 evolutions
    skills.yaml        skills: affinity, rarity, cost, cooldown, effect kind
    oaths.yaml         7 Oaths: affinity, perk, Burden
    professions.yaml   15 professions; recipes for the first-version ones
    titles.yaml        titles: condition, bonus, witness needed
    rewards.yaml       XP, Standing, damage and loot tables by tier (G-08)
    flags.yaml         flag registry: kind, who sets it, accept rule (D-024)
    rifts/sunken_stair.yaml
  sealed/              sealed lore and sealed/data/ tables (WLD-04)
  secret/              secret lore
```

The prose in `world/power_tiers.md` stays the readable rulebook; `world/data/` holds the numbers the engine loads. A test checks that the two agree on names (classes, affinities, Oaths, professions).

## Package layout

```
src/pantheon/
  engine/     dice.py, checks.py, character.py, progression.py, skills.py, shards.py,
              combat.py, oaths.py, standing.py, calendar.py, clocks.py, events.py,
              state.py (fold), timeline.py (log, snapshot, fork), tools.py (tool schemas
              and validation), commands.py (player commands), rewards.py
  world/      loader.py, schemas.py, gates.py (reveal-gate grammar)
  sealed/     sealed rules, loaded through the same registry (WLD-04)
  llm/        client.py (LLMClient protocol), mock.py, anthropic_adapter.py
  narrator/   assemble.py, loop.py, validators.py, fallback.py
  memory/     summaries.py, retrieval.py, budget.py
  storage/    db.py (SQLite, WAL, schema_version, upgraders)
  ui/cli/     app.py
  ui/web/     app.py, templates/
  config.py   config.toml and environment
tests/        mirrors src/; fixtures/ holds recorded MockClient transcripts
```

## M0: Scaffold (1 session)

1. `uv init`, `pyproject.toml` with the package layout (Windows-safe paths and line endings, D-021), ruff, mypy (`--strict` on `engine/`), pytest, pytest-cov.
2. `config.py`: load `config.toml` and environment (OPS-02); fail clearly when a model id is missing only for commands that need one.
3. `world/schemas.py` + `loader.py`: parse every `world/**/*.md` frontmatter except `README.md` (id, type from a closed list, visibility, tags, reveal_gate) and every `world/data/*.yaml` and `world/sealed/data/*.yaml` against Pydantic models (WLD-01, WLD-02, D-024).
4. `world/gates.py`: the restricted reveal-gate grammar (comparison, and, or, not, parentheses, dotted paths, bare truthy paths); no `eval`.
5. `storage/db.py`: SQLite in WAL mode, `meta.schema_version`, the tables in `docs/architecture.md` section 5.
6. CLI: `pantheon new` creates a timeline with a seed and rules version (ENG-10), and draws the opening's two gods from the seed (D-017).
7. Tests: every world file loads; a malformed fixture fails the schema; every reveal gate (secret and sealed) parses and every path in it is a registered flag or a state field (NAR-02); no `README.md` is in the lore index; a sealed-type file outside `world/sealed/`, or the reverse, fails the load (WLD-04); the engine import-boundary test.
8. CI: add the uv, ruff, mypy and pytest steps to the existing `check` job with the `efficient-github-actions` skill (CI-06). A `windows-latest` job runs the tests from "Run workflow" only (D-023).
9. Canon batch 2 (`canon:`): first `world/data/` tables for affinities, peoples, Oaths, professions (names only, from canon). `flags.yaml` already exists (D-024); the loader adopts its format.

**Acceptance:** roadmap M0. **You test:** nothing to play; read the M0 report.

## M1.5: Thin narrator loop (first fun check, D-029)

Built right after M1a, before the rest of M1, so the plan's top risks are tested first. The remaining M1 and M2 items land behind the same tool and event pattern.

- Thin M1c: events, pure fold, snapshot every 10 turns, one atomic turn commit. No forks yet.
- Six narrator tools plus `request_check`: `apply_effect`, `grant_xp`, `adjust_standing`, `set_flag`, `register_hook`, `suggest_actions`. The Dual Offer, class, profession and free points are player commands.
- `llm/` (protocol, `MockClient`, Anthropic adapter), `narrator/` (referee, narrator and scribe steps, validators, fallback; D-031), first-guess reward tables, character creation, CLI play and `start.bat`. The narrator is Claude Haiku 5.5 (D-032).
- Not in the slice: class skills, shards, combat exchanges, Last Breath and death, items, coin changes, the calendar, forks, summaries, and streaming prose.

**Acceptance:** the roadmap M2 acceptance against `MockClient`, plus a saved live transcript. **You test:** run `start.bat`, play the opening and a few scenes, and say whether it is fun.

## M1.6: Writing style (D-033, D-034)

**First build, merged in PR #11:** new narrator prompt and turn instructions (third person, past tense, plain prose, engine numbers allowed), 3 to 4 options tagged with what the character really has, plain Oath terms on the menu, the drawn sheet on swearing and level-up, commands on screen.

**Second build, on `style-pass-2` (D-036):** real odds on options that roll exactly what they show, mid-story Ledger notices with chance and roll, and `inspect`. Titles move to M1b; the moment for high-stakes rolls waits for M2.5.

**You test:** play the opening and a few scenes with `start.bat`, and say whether it reads right and is fun.

## M1.7: Play in Claude Code (D-041)

`pantheon session` runs each step of a turn as its own command, so this Claude Code session is the narrator and play costs nothing beyond the subscription. The `/play` skill holds the steps; the play guard keeps secret and sealed canon out of the narrator's context; `scripts/saves.sh` keeps the save on the `saves` branch. `pantheon play` with Haiku stays.

Odds without an option menu (D-050): the closing thought carries each approach's odds, and a typed action that rolls is previewed first (`session go` or back off). Mock-up: `mockups/odds-without-menus.html`.

**You test:** say "play" in a Claude Code session on this repo, create a character, and play the opening and a few scenes.

## M1: Engine core (4 to 6 sessions)

M1a to M1f are merged (M1d to M1f in PR #19). Ordered so each step is testable alone.

**M1a Dice and checks** (ENG-03, ENG-04, ENG-05)
- Seeded RNG per timeline, split into named streams (checks, loot, opening draw, rival, world) so rolls in one system never shift another; stream state serialisable for forks (D-022).
- d100 check: chance formula, outcome bands, 01 to 05 and 96 to 00, tier-gap automatic rules, Overcome Conditions (the parts the engine can verify).
- Tests: table-driven tests at every band edge; tier gaps -4 to +4; one fixed-seed determinism test that compares a hash of the event log (GAME-06).

**M1b Character and progression** (ENG-01, ENG-07). Engine built on `m1b-progression` (D-037). Skills, titles and evolutions wait for M3.5's canon batches, and shards for loot, so most of it cannot appear in play yet.
- Character: people, class, profession, five stats, free points, HP/mana/stamina formulas, affinities, skills (rarity, rank), titles, Injuries, Oaths, age.
- Caps: skill rank by tier and affinity; affinity by `tier + 1`; Unwritten caps (D-013).
- XP curve, level-ups, class skill offers (1 of 3 at levels 1, 3, 5, 7, 9), Level 10 gate, Ascension Trial, evolution choice.
- Shards: absorb, fuse fragments, skill evolution at rank 5.
- Player commands (`allocate_point`, `pick_skill`, `absorb_shard`, `fuse_fragments`, `choose_evolution`).

**M1c Event log, replay, fork, versions** (ENG-06, ENG-08, ENG-10, ENG-11). Merged in PR #15 (D-038). Oath timers and daily Boons wait for canon rules, and training gains for G-27.
- One command funnel: validate, then roll, then mutate, then append. A rejected tool call fails at validate and consumes no randomness (D-022).
- Events store resolved outcomes; state is a pure fold; snapshots every 10 turns.
- Save versions upgrade one step at a time through a migration chain; a save newer than the game is refused, never overwritten (ENG-10, GAME-05).
- Fork copies events, turns, snapshots and summaries up to turn N with the RNG state.
- Calendar (1 Seedtide 1,140 AS start, Blank Days), `advance_time`, clocks (one segment per season, neglect rule), petitions as hooks.
- Tests: `hypothesis` generates action sequences; replay equals live state; bounds hold.

**M1d Combat and death**. Built on `m1d-combat` (D-039), merged into PR #19 with nine solo fight traits (D-045) and fights in session play. The other traits and real foe tables wait for M3.5.
- Exchanges, enemy intents as data, skill costs and cooldowns, pool regeneration, overspend and Injury roll (D-009), Downed, Last Breath per hostile exchange, Reckoning escalation (fourth is final).

**M1e Reward tables v0** (ENG-09, G-08). Built on PR #19 with the owner's numbers (D-047): tier-scaled XP, foe XP, loot, coin, five canon items and gear.
- `rewards.yaml`: XP per kind scaled by tier to hit D-014 pacing; Standing deltas; damage by outcome; Tier 1 loot tables. Damage is sized by outcome only; damage by rarity waits for skill content (M3.5). Numbers live in `rewards.yaml`; the pace target is D-014. `scripts/pacing_sim.py` estimates the time to the Tier 2 Trial (its result and inputs: D-047 (8)).

**M1f Dev CLI**. Built on PR #19.
- `pantheon roll`, `pantheon sheet`, `pantheon log`, no LLM. `pantheon fork N` came early, with M1c.

**Acceptance:** roadmap M1; engine coverage at least 90 %. **You test:** read the scripted fight and level-up transcript (`docs/playtests/2026-11-06-m1-fight-check.md`); optional: run the CLI. Shard absorption and evolution evidence moves to M3.5, since their content waits for canon.

## M2: Narrator loop (4 to 6 sessions, estimate; D-051, D-052)

Already built in M1.5 to M1.7: the `llm/` layer with `MockClient` and the Anthropic adapter, prompt assembly, the API turn loop with retry cap and fallback, the validators, character creation, CLI play and session play, odds without a menu (PR #25, D-050), and 17 engine tools (`src/pantheon/engine/tools.py`). M2 is the remaining work, in four parts; the owner plays after M2a.

**M2a The feel** (NAR-03, NAR-08; 1 session). Merged as PR #27.
- PR #25 built odds without a menu (D-050): closing-thought odds, a preview with `session go` or `session abandon`, and the Go and Back off card on the Table page.
- Only Hard checks or harder stop at the preview; Routine checks roll at once and show their chance and roll (D-051).
- Scenes of 150 to 250 words, longer for big moments, with the number in one home (now in `prompts/narrator.md` and `narrator/assemble.py`).
- Your playtest moved to the end of M2 (D-052, amended).

**M2b Reliability** (NAR-06, NAR-07; 1 session)
- Session play counts rejections in the pending turn, allows 2 retries, records a dropped-call event at commit and has a fallback turn that commits without new suggestions (D-049 (1)).
- `pantheon play` gets D-050's design (closing-thought odds and the preview) through the same engine function.
- A scripted 10-turn run on both paths: `MockClient` for `pantheon play`, a scripted command run for session play.

**M2c Story tools** (ENG-02; 1 to 2 sessions)
- `introduce_npc`, `introduce_location`. `offer_oath` and `test_burden` (S2) moved to the Oath spec (D-060).
- `advance_clock`, with each clock's allowed causes added to `world/data/clocks.yaml` as a `canon:` change for your approval.

**M2d Bounty board** (NAR-05; 1 session, plus a canon round)
- 3 to 5 Tallyhouse bounties as data (hooks, beats, witnessed Standing, rumours), as a `canon:` change for your approval, and `record_beat` for their beats with a minimal schema that M4 may extend.

**Cut or moved (D-052):** the Ollama side-by-side (D-032), streaming prose (D-029), gear commands on `pantheon play`, the cost-estimate step (SAFE-01 still applies before any paid Haiku playtest), and `begin_trial` and `resolve_trial` (`session trial`, D-037). `grant_title` moves to M3.5 with titles data; `resolve_oath_conflict` becomes a player command once canon defines Oath conflicts.

**Acceptance:** roadmap M2. **You test:** after M2d, play a session with a fight in Claude Code. Does choosing read like a book or like optimizing? If the closing thought still pulls you toward its listed approaches, D-051 (4) has the next steps. Your call is the measure (GAME-06).

## M2.5: Phone page (1 session)

Spec: `docs/specs/phone-page.md` (approved 2026-12-01, D-069). The Pantheon Table page is the phone page, played through your subscription with no API cost; no local server. One build slice after your fight playtest, starting with a mock-up you approve: a nicer, simpler page, the last 3 turns folded above the scene, a roll moment for Hard checks and harder, and the Character tab opening on a level-up, a class choice or a sworn Oath. A small separate slice builds G-44 (healers cure an Injury for 5 gp and 3 days) and G-45 (the engine records the last shrine).

**Acceptance:** roadmap M2.5. **You test:** play the opening on your phone from the Table page, unfold Earlier, preview a Hard check and tap Go, level up once.

## M3: Memory (2 to 3 sessions)

- Scene and chapter summaries stored, never regenerated (MEM-02); FTS5 retrieval keyed on tags, names and location (MEM-03); token budget and trimming order (MEM-04); reveal-gate evaluation and `secret_released` events (NAR-02); a test that no unreleased secret or sealed string appears in any assembled prompt.

**Acceptance:** roadmap M3 (60-turn run within budget; turn-3 fact recalled at turn 55). **You test:** one long session on your phone.

## Canon engine slice (D-063, D-064, D-065; built 2026-12-01)

The engine side of the answered canon gaps and approved drafts: 6-hour full rest and a 1-hour short rest; the ten everyday skills as data and check categories (Kitcraft's +10 on craft checks); Origin kits at creation; `world/data/factions.yaml` as the Standing list; the character's region and place as state with `travel_to`; `train` (G-27), `cure_injury` (G-18), `sell_shard` (G-37); an Overcome Condition helps any approach (G-24); attuning opens the element's affinity (G-36); god lines in the Codex tab. Numbers are first guesses (D-065).

**You test:** in your next session, take a short rest after a fight, travel to the Long Wall, and train a skill for a few days; check the Ledger lines.

## Oaths (D-059, D-060; after M2d, before magic; 5 sessions, estimate)

Spec: `docs/specs/oaths.md` (approved 2026-12-01). It replaces M2c S2. One build session per slice, each with its own tests: S1 the new opening (Level 1, no god, no Dual Offer); S2 notice, offers, swearing, Burdens and Breaches; S3 Sworn gifts in play; S4 Favoured and Chosen; S5 Burden tests and priced breaking options. S2 and S4 start with a mock-up you approve. Old saves keep their Oath as a Sworn main Oath. **S1 to S5 built 2026-12-01** (D-062, D-066, D-067, D-068, D-071).

**You test:** each slice's "Morgan tries" line in the spec; after S2, a scripted run from a new character to a sworn Oath.

## Magic (D-056 to D-058; after the Oaths, before M3.5; 7 sessions, estimate)

Spec: `docs/specs/magic.md` (approved 2026-11-30). One build session per slice, each with its own tests: S1 forms and sizes in fights, with `held`; S2 Talents; S3 conditions and foe elements; S4 backlash; S5 magic outside fights; S6 discoveries; S7 branches at Tier 2. S2 to S6 need only S1; S7 needs S1 and S6. S2 and S3 start with a mock-up you approve. **S1 built 2026-12-01** (D-072). **S5 built 2026-12-01** (D-073). **S4 built 2026-12-01** (D-074). **S6 built 2026-12-01** (D-075). **S2 built 2026-12-01** (D-076; mock-up https://claude.ai/artifact/BK28ksyKR21KiwxHwYWo6R). **S7 built 2026-12-01** (D-077). **S3 built 2026-12-01** (D-078; mock-up https://claude.ai/artifact/EGuJ9cDuymXokq6hwczJHf).

**You test:** each slice's "Morgan tries" line in the spec; after S3, a recorded fight playtest. M3.5's skill batches are then written as element + form + size.

## M3.5: First content pass (2 to 3 sessions, plus canon review rounds)

Canon batches for your approval (`canon:`), each a small PR:

1. Tier 1 skill lists for the 25 base classes (D-042; about 8 to 10 skills each) and their Level 10 evolution options (2 to 4 each), in batches of about 5 classes (D-044).
2. Profession skills and recipes for the first-version professions; the Tier 1 shard and item catalogue.
3. The Sunken Stair rift: floors 1 to 6, tier by depth, affinity, foes and intents, loot tables, core.
4. Cinder Ford NPCs, the rival, bounty templates, god petition templates.
5. The Unwritten path's first steps (G-38).
6. The skill-rank form of Injury and the Injury cure, once G-18 is answered (D-009, D-039 (12)).
7. Sealed: the trace beat and its data (reviewer agent, not you). No player command takes the sealed affinity in the first version (D-012); the engine lock is a missing command, not the reveal gate, and a data test checks that no first-version loot table or shard source grants it.
8. Skills rework (D-098): build the approved workshop list, element effects, class paths, everyday skills and growth by use and insight, slice by slice from `docs/specs/skills-rework.md` once its form (`skillspec1`) is answered.
9. Class balance tests (owner, 2026-12-02): a script that runs every class through a fixed set of scenarios (Tier 1 fights against each foe type, a long fight, a group fight, a few non-fight checks) with seeded rolls, and reports win rate, turns, HP and pool left per class. It runs on demand, not on every push. Results guide skill number changes, which come to you as a balance form.
10. Higher-tier skills (owner, 2026-12-02: the workshop skills are the low-level ones): each tier gets its own class skill lists, written as a canon batch before that tier is playable, with Rare and higher skills and bigger effects built from the same effect kinds. Tier 2's lists come with the Level 10 evolutions.

Then the engine wiring and a full playtest from a new timeline to Tier 2, including a shard absorption and a Level 10 evolution (moved from M1's acceptance).

**Acceptance:** roadmap M3.5. **You test:** play to Tier 2 (D-014's target); your notes go into `docs/playtests/` and decide what "fun" means here (GAME-06).

## Total and order

M0 1 session, M1 4 to 6, M2 4 to 6, M2.5 1, M3 2 to 3, M3.5 2 to 3: about 14 to 20 sessions of agent work to the first playable version (estimate), plus your canon reviews and playtests.

## Risks

- **Balance:** the reward tables are guesses until M3.5 playtests. Mitigation: tables are data, and the M1e simulation checks pacing before any play.
- **Narrator obedience:** the model may describe effects it never requested through tools. Mitigation: NAR-04 validator, tool-only state changes, the eval suite in M6.
- **Content volume:** about 200 to 250 skills and 50 to 100 evolution options for Tier 1 alone across 25 classes (estimate: 25 × 8 to 10 skills, 25 × 2 to 4 evolutions). Mitigation: Claude drafts in batches; you approve each batch.
- **Sealed content drift:** nobody human reads it. Mitigation: reviewer agent on every change; reachability tests (WLD-04).
- **Model cost:** live playtests cost money per turn. Mitigation: MockClient for all automated tests; estimates before any live run.

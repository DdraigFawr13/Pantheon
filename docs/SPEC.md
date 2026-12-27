# Pantheon build specification

## 1. Mission

Build a single-player, text-based, AI-narrated LitRPG in a medieval fantasy world (`world/`). The player acts as one character through free-text or suggested actions. The world is persistent, state-driven, and branching. Scope is grand: gods, a tiered power ladder (Tier 0 to Tier 8), factions, global clocks, and long-horizon consequences.

Primary user: one person, local use, short play sessions (20 to 40 minutes). Sessions shall resume exactly where they ended.

## 2. Requirements

Requirement IDs are stable. Reference them in commits and tests.

### 2.1 Engine (ENG)

- **ENG-01** The engine shall be the sole authority for numeric state: stats, HP, mana, stamina, XP, level, tier, class, affinity and skill ranks, shards, profession levels, currency, inventory counts, standing values, and clocks.
- **ENG-02** The narrator shall not write state directly. It shall request changes through typed tool calls. The engine shall validate each call against the rules and return `accepted` or `rejected` with a reason.
- **ENG-03** All randomness shall derive from a seeded RNG stored per timeline. Identical seed and identical inputs shall reproduce identical outcomes.
- **ENG-04** Checks shall roll d100 at or under `chance = difficulty + stat_edge + 5 * skill_rank + 20 * tier_gap`, with difficulty 60/40/20/0 (Routine, Hard, Severe, Heroic), `stat_edge = floor((stat - par(actor_tier)) / 5)`, `par(tier) = 20 + 15 * tier` and `tier_gap = actor_tier - challenge_tier`. Outside fights and Trials, a stat above par shall add `floor((stat - par) / 2)` instead, at most 30 and never less than in a fight (D-239). A roll of 01 to 05 shall succeed and upgrade the outcome one step; 96 to 00 shall add a complication. The player reads the same sum on a d20 (D-259): d20 + modifier against a number needed, where the die is 21 less the d100 roll divided by 5 and rounded up, the edge, ranks and bonuses are rounded once to whole steps of 5 in 100, and both sums agree on every roll. Rules detail: `world/power_tiers.md`.
- **ENG-05** If `tier_gap <= -3` on a direct-force action, the check shall fail automatically unless an Overcome Condition is satisfied (Oath, Artifact, Terrain, Ally, Divine Favor); when satisfied, the roll shall proceed with `tier_gap` raised to -2. If `tier_gap >= 3`, the check shall succeed automatically without a roll. Outside fights, a Routine check on a thing of a lower tier shall do the same for a character good at it, and shall cost something at worst for any other; `docs/specs/outside-odds.md`, Basic tasks, says where this does not hold (D-239).
- **ENG-06** Every state change shall be appended to an immutable event log. Events shall record resolved outcomes (rolls, totals, deltas), not requests, so replay is a pure fold that never re-rolls. Current state shall be derivable by replaying the log from the timeline origin.
- **ENG-07** Tier advancement shall require an Ascension Trial, which is also the class evolution. XP alone shall not advance a tier. Affinity rank shall cap skill rank of that affinity, and tier shall cap both.
- **ENG-08** Timelines shall be forkable from any prior turn. A fork shall copy the event log, turn records and stored summaries up to that turn, and the RNG state at that turn.
- **ENG-09** The narrator shall choose the kind of an XP, Standing or damage change; the engine shall set its size from a rules table. The narrator may choose other rewards (items, coin, information, favours) within engine-validated bounds.
- **ENG-10** Each timeline shall record the rules version it was created under. Saves shall carry a schema version and upgrade on load; an unreadable save shall never be overwritten.
- **ENG-11** In-world time shall be engine state (a day counter from 1,140 AS), advanced only by events. The engine shall never read the wall clock for game state.
- **ENG-12** Fights shall run in exchanges, one per turn, with each foe's intent drawn by the engine and shown before the player moves. At 0 HP the character shall be Downed; each turn in a fight while Downed shall add a Last Breath mark, and three marks shall be death. With the run's `permadeath` setting off (the default) death shall bring a Reckoning and the fourth Reckoning shall be final; with it on, the first death shall be final (the setting: ENG-14). Rules detail: `world/power_tiers.md` Combat and Death; numbers in `world/data/combat.yaml` (D-039).
- **ENG-13** A class signature trait that the engine runs shall be data in `world/data/combat.yaml`, shall show in the odds of the moves it changes, and shall be named on the roll's Ledger line (D-045).
- **ENG-14** A run's `permadeath` and `violence` settings shall be events in its save, with `config.toml` as the value where the save holds none. `permadeath` shall be fixed when the run is created; `violence` (low, moderate or graphic) may change between turns, and the narrator shall be told what the level means (D-162, M6.S4).

### 2.2 Narrator (NAR)

- **NAR-01** The narrator prompt shall be assembled from layers in a fixed order (section 4 of `docs/architecture.md`) to keep the canon prefix cache-stable. Recent turns shall be sent as a window that grows from N to 2N-1 turns and then resets, and the turn's state and due material shall come in the latest message (D-031).
- **NAR-02** The narrator shall receive secret lore only when the engine evaluates the entry's `reveal_gate` as satisfied. Secret entries not yet released shall not appear in the prompt. Every path in a `reveal_gate` shall be a flag in the flag registry (`world/data/flags.yaml`, `world/sealed/data/flags.yaml`) or a state field, so that every gate can open.
- **NAR-03** Each turn shall offer 3 to 4 suggested actions through the `suggest_actions` tool and shall accept free text. The engine shall reject a set without at least one non-violent suggestion and at least one with a visible cost or risk. In session play outside a fight they are not shown as a menu: the closing thought names the approaches with their odds (D-050).
- **NAR-04** Narrator prose shall not contain numeric outcomes (damage, XP, chances, rolls) except values returned by the engine in the same turn. A runtime validator shall reject prose that breaks this; the rejection counts toward NAR-06. The status panel shall be rendered by the UI from state, not written by the narrator.
- **NAR-05** Every significant choice shall register at least one downstream hook in the consequence ledger (`register_hook`). The engine shall surface due hooks to the narrator as prompt material.
- **NAR-06** On an invalid tool call, the engine shall return the rejection reason to the narrator and permit at most 2 retries before the turn proceeds without the rejected change and logs the failure. This holds in session play too; a dropped `suggest_actions` leaves the turn with no new suggestions (D-052, D-053).
- **NAR-07** If the model is unavailable after retries, the turn shall complete with engine-rendered text (the check result in plain words and the previous suggested actions), marked as a fallback turn.
- **NAR-08** Every choice that rolls shall show the stat and the character's own modifier with its parts, from the calculation the roll uses, and no chance, odds word or grade of difficulty; the scene shall show why it is easy or hard (D-259). An action the player words shall show its card and wait for the player to go ahead or back off when the character is bad at it, or when it is harder than Routine and the last scene did not show why; any action shall when something grave is at stake, its price is new, a job could be lost, or its modifier fell since the scene offered it. Nothing shall roll before the player goes ahead. Within a turn, a stat's first preview shall fix that stat's difficulty and tier. Every other check shall roll at once, and each shall show the die, the sum and what was needed after it (D-259). One on something the player added to an approach offered with no roll shall also wait (D-224). An approach offered with "(no roll)" shall not roll when the player picks it as offered. When the player's plan made a check easier, the engine shall say so among the parts of the modifier (D-224). Once a roll has been made it stands: backing off then returns the turn to that roll, never to before it (D-159). The narrator shall add no part and no reason of its own to a card (D-188).

### 2.3 Memory (MEM)

- **MEM-01** Context shall be built from five layers: canon, character state, chronicle summaries, retrieved lore, recent turns.
- **MEM-02** At each scene boundary the system shall produce a scene summary. At each chapter boundary (default every 10 scenes) it shall produce a chapter summary. Summaries shall be stored, not regenerated.
- **MEM-03** Lore and NPC dossier retrieval shall use SQLite FTS5 keyed on tags, names, and current location. Embeddings are out of scope until a measured retrieval failure justifies them.
- **MEM-04** Input context per turn shall target at most 20,000 tokens, excluding the cached canon prefix. The budget shall be configurable. The system shall log input, cached, and output tokens per turn.
- **MEM-05** A timeline shall export to Markdown as a novel in chapters of whole scenes, with no dice notice, odds, player line or Ledger line in it, and no other word changed (D-162, M6.S3).

### 2.4 World data (WLD)

- **WLD-01** Lore files shall be Markdown with YAML frontmatter: `id` (unique across `world/`), `type` (from the closed list in the loader schema), `visibility` (`public` or `secret`), `tags`, and optional `reveal_gate`. A file named `README.md` is a folder note, not lore: the loader skips it, and it never enters the lore index or a prompt.
- **WLD-02** Files under `world/` are canon and read-only at runtime. Runtime world changes shall be stored in the timeline's state overlay.
- **WLD-03** Changes to canon files shall be flagged in the commit message with the prefix `canon:`.
- **WLD-04** Sealed canon (`world/sealed/`, later `src/pantheon/sealed/`) is not read by the owner. An independent reviewer agent shall check each change against public canon and the approved outline (D-012), a test shall prove each sealed `reveal_gate` parses and is reachable, the loader shall fail when a file under `world/sealed/` lacks `type: sealed-lore` or a file elsewhere has it, and commits, PRs and docs shall describe sealed changes only by file name and outline item.

### 2.5 Operations (OPS)

- **OPS-01** The LLM client shall sit behind a provider-neutral interface (`LLMClient` protocol). The first adapter targets the Anthropic API. A deterministic `MockClient` shall exist for tests.
- **OPS-02** Model identifiers, API keys, and budgets shall come from environment or `config.toml`. No model identifier shall appear in source code.
- **OPS-03** Network calls shall use timeouts and exponential backoff with jitter. Failures shall not corrupt the event log. A turn is committed atomically or not at all.
- **OPS-04** Prompt caching shall be applied to the canon prefix.
- **OPS-05** Engine code shall have at least 90 % line coverage. Narrator-loop code shall be tested against `MockClient` with recorded tool-call transcripts.
- **OPS-06** One command shall grade a saved scenario suite and report pass or fail per narrator rule. It shall run on demand, never in CI and never through the paid API (D-162, M6.S1 and S2).

## 3. Technology decisions

| Concern | Decision | Rationale |
|---|---|---|
| Language | Python 3.12+ | Owner familiarity; strong typing via Pydantic |
| Packaging | `uv` | Reproducible, fast |
| Storage | SQLite (WAL mode) | Single file, transactional, FTS5 built in |
| Schemas | Pydantic v2 | Tool-call validation and state models |
| First UI | CLI (`rich`) | Fastest path to a playable loop |
| Second UI | FastAPI + server-sent events + HTMX | Streaming prose, no SPA build step |
| Tests | `pytest`, `pytest-cov`, `pytest-xdist` (D-186), `hypothesis` for engine invariants | Seeded, deterministic; coverage measures OPS-05 |
| Lint/type | `ruff`, `mypy --strict` on `src/pantheon` (D-044) | Engine correctness is the project's backbone |

## 4. Layout to create

The package layout is in `docs/BUILD_PLAN.md` ("Package layout"). Saves go in `data/` at the repository root (git-ignored).

The `engine/` package shall not import from `narrator/`, `llm/`, or `ui/`. Enforce with a pytest that walks the imports under `engine/` (no extra dependency).

## 5. Working agreements for Claude Code

1. Read `docs/architecture.md` and `docs/roadmap.md` before the first edit. Work one milestone at a time.
2. State assumptions explicitly in `docs/DECISIONS.md` (date, decision, rationale). Do not stop to ask unless a decision is irreversible.
3. Write the failing test first for every ENG requirement.
4. Do not edit `world/` except under WLD-03. Gaps in canon shall be listed in `docs/canon_gaps.md` and not invented silently.
5. Keep commits small and reference requirement IDs.
6. After each milestone, run the full test suite and report: requirements satisfied, requirements deferred, known defects.
7. Do not add dependencies without recording them in `docs/DECISIONS.md`.

## 6. Definition of done (per milestone)

- All acceptance criteria in `docs/roadmap.md` for the milestone pass.
- `ruff`, `mypy --strict` (all of `src/pantheon`, D-044), and `pytest` pass.
- A short playtest transcript is saved to `docs/playtests/` for any milestone that touches the narrator loop.
- `docs/DECISIONS.md` is current.

## 7. Commands (to be created in M0)

```
uv run pantheon new      # create a timeline
uv run pantheon play     # resume the active timeline
uv run pantheon fork N   # fork from turn N
uv run pytest
uv run ruff check . && uv run mypy   # the full list: AGENTS.md "Local checks"
```

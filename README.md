# Pantheon (working title)

An open-ended, AI-narrated LitRPG. The player controls one life in a medieval fantasy world governed by gods, oaths, and an explicit ladder of power tiers. Choices are free-text or suggested; consequences persist and branch through world state, not through a hand-drawn tree.

## Design principle

**The engine owns the numbers. The narrator owns the prose.**

- Deterministic Python engine: stats, dice, tiers, XP, inventory, standing, clocks, event log.
- LLM narrator: scenes, dialogue, NPC voice, proposals for state changes via typed tool calls.
- The engine validates every proposal. The narrator never writes state directly.

## Repository layout

| Path | Purpose |
|---|---|
| [Testing guide](docs/TESTING.md) | Setup, regression suites, disposable experiments and live checks |
| `AGENTS.md` | Agent instructions: read order, local checks, project rules (read first) |
| `CLAUDE.md` | Loads `AGENTS.md` and the shared rules from AI-Master-Instructions |
| `docs/SPEC.md` | Build specification: requirement IDs and working agreements |
| `docs/HANDOFF.md`, `docs/DECISIONS.md`, `docs/LESSONS.md` | Session state, settled decisions, lessons |
| `docs/architecture.md` | Components, data model, turn loop, memory layers, tool contracts |
| `docs/roadmap.md` | Milestones M0 to M6 with acceptance criteria |
| `docs/BUILD_PLAN.md` | Ordered tasks from M0 to the first playable version (M3.5) |
| `prompts/narrator.md` | Runtime system prompt template for the in-game narrator |
| `prompts/gods.md` | How each god talks, told in a turn with that god in it (D-235) |
| `world/` | Canon: world bible (public lore) |
| `world/secret/` | Canon: narrator-only lore, released through reveal gates |
| `world/sealed/` | Sealed canon the owner does not read (WLD-04) |
| `src/`, `tests/`, `data/` | Code, tests, runtime saves (git-ignored) |

## Status

The game is playable and still growing. [`docs/HANDOFF.md`](docs/HANDOFF.md) has the current state and the next step.

Play on the PC with `start.bat` (Claude Haiku through the API), or in a Claude Code session on this repo by saying "play": the session is the narrator, at no API cost (D-041).

## Configuration

Copy `.env.example` to `.env` and `config.example.toml` to `config.toml`. The model identifier is configuration, never code.

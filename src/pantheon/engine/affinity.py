"""The affinity ruleset (experimental, milestone MA; docs/specs/affinity-magic.md, D-136).

No class: a rite gives every named affinity a value from 0 to 100, and only awake ones (a value of
`awake_at` or more) carry a rank in `GameState.affinities`, so every rule that reads ranks keeps working.
Engine rules branch on `on(state)`; the ruleset is compared by name only here and in `GameState.needs_class`.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import AffinityRules, GameData, Stat

AFFINITY = "affinity"


def named(ruleset: str) -> bool:
    """True if a ruleset name is the affinity ruleset's."""
    return ruleset == AFFINITY


def on(state: GameState) -> bool:
    """True for a character made on the affinity ruleset."""
    return named(state.ruleset)


def band(rules: AffinityRules, value: int) -> int:
    """The rank a value sits in: the count of band starts at or below it (0 to 5)."""
    return sum(1 for start in rules.bands if value >= start)


def awake(state: GameState) -> dict[str, int]:
    """Awake affinities and their values; hidden ones never leave the engine (J2)."""
    return {a: state.affinity_values[a] for a in state.affinities if a in state.affinity_values}


def _draw(sim: Simulation, low: int, high: int) -> int:
    return low + sim.rng.roll("world", high - low + 1) - 1


def rite(sim: Simulation, innate: str) -> None:
    """Roll a value for each of the 19 named affinities on the `world` stream, in `affinities.yaml` order:
    the innate one awake, one other basic awake, the rest hidden. The sealed slot gets no value."""
    data = sim.rules.data
    rules = data.affinity_rules
    basic, rare = data.affinities.basic, data.affinities.rare
    others = tuple(a for a in basic if a != innate)
    second = others[sim.rng.roll("world", len(others)) - 1]
    values: dict[str, int] = {}
    for a in (*basic, *rare):
        if a == innate:
            span = rules.rite.innate
        elif a == second:
            span = rules.rite.second
        elif a in basic:
            span = rules.rite.hidden_basic
        else:
            span = rules.rite.hidden_rare
        values[a] = _draw(sim, *span)
    shown = {a: values[a] for a in (innate, second)}
    sim.emit(
        "affinity_values_set",
        {"values": values, "start": dict(values), "people": sim.state.people, "awake": shown},
    )
    for a in (innate, second):
        sim.emit(
            "affinity_woke",
            {"affinity": a, "value": values[a], "rank": band(rules, values[a]), "reason": "rite"},
        )


def _top_two(state: GameState) -> list[str]:
    return [a for a, _ in sorted(awake(state).items(), key=lambda kv: (-kv[1], kv[0]))[:2]]


def primary_stat(state: GameState, data: GameData) -> Stat | None:
    """The stat of the highest awake value (ties: lower id); it stands where a class's primary stat would."""
    top = _top_two(state)
    return data.affinity_rules.stat_of[top[0]] if top else None


def stat_gains(state: GameState, data: GameData) -> dict[Stat, int]:
    """A level's stat gains: `primary` to the stat of the highest awake value, `secondary` to the second's
    (ties: lower id); both to one stat when they share it. The free point is given as today."""
    table, stat_of = data.rewards.level_gains, data.affinity_rules.stat_of
    top = _top_two(state)
    gains: dict[Stat, int] = {}
    for affinity, amount in zip(top, (table.primary, table.secondary), strict=False):
        stat = stat_of[affinity]
        gains[stat] = gains.get(stat, 0) + amount
    return gains

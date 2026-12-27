"""A fated start: the owner's "chosen one" option (MF3.S1, docs/specs/fated-start.md, D-206).

The dice of the rite and of the first Talent offer fall until the start is worth `fated.floor.least` points.
Every try but the one kept is thrown away: it leaves no event and is never shown. Whether the offer holds a
Legendary is settled once, before the first try, so the floor cannot make one more likely (D-207).
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import affinity, talent_draw, talents
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData


def points(state: GameState, data: GameData, extras: tuple[str, ...]) -> int:
    """How lucky a start is, each thing the floor counts alike. `extras` woke beyond the first two; the
    strongest counts as the first."""
    rules = data.affinity_rules
    floor = rules.fated.floor
    first, *later = sorted(affinity.awake(state).values(), reverse=True)
    return (
        floor.first[first]
        + floor.awake[len(state.affinities)]
        + floor.strong[sum(affinity.is_strong(rules, v) for v in later)]
        + floor.rare_extras[sum(1 for a in extras if a in data.affinities.rare)]
        + floor.legends[sum(talent_draw.is_legend(data, t) for t in state.talent_offers)]
    )


def start(sim: Simulation, hold_rite: Callable[[Simulation], tuple[str, ...]]) -> None:
    """Hold the rite and draw the Talents on a copy, again until one try reaches the floor, or the best of
    `tries` if none does; then make that try the character's. The `world` dice run on from the last try."""
    data = sim.rules.data
    floor = data.affinity_rules.fated.floor
    legend = talent_draw.legend_due(sim.state, data, sim.rng)
    best, most = None, -1
    for _ in range(floor.tries):
        tried = Simulation(sim.state, sim.rng, sim.rules, sim.turn)
        extras = hold_rite(tried)
        talents.offer_talents(tried, legend=legend)
        worth = points(tried.state, data, extras)
        if worth > most:
            best, most = tried, worth
        if worth >= floor.least:
            break
    assert best is not None
    for type_, payload in best.events:
        sim.emit(type_, payload)

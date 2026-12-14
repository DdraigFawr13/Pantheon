"""Clocks that matter (M4.S4, D-135 (3), spec `docs/specs/branching.md` D5).

A clock fills by the seasons, by `advance_clock` or by a beat's effects. After every commit `fill_clocks`
finds each clock that is full and has not yet filled: it records `clock_filled` (dated) and runs the clock's
written `on_filled` effects once. The clock then stays full; nothing moves it again. One clock's effects
may fill another, so the pass repeats until none is left; each clock fills once, so it ends.
"""

from __future__ import annotations

from pantheon.engine.arcs import run_effects
from pantheon.engine.calendar import clock_value
from pantheon.engine.timeline import Simulation


def fill_clocks(sim: Simulation) -> None:
    """Emit `clock_filled` and run `on_filled` for each newly full clock, in data order, till none is left."""
    data = sim.rules.data
    while True:
        state = sim.state
        full = next(
            (
                c
                for c in data.clocks
                if c.id not in state.clocks_filled and clock_value(state, data, c.id) >= c.segments
            ),
            None,
        )
        if full is None:
            return
        sim.emit("clock_filled", {"clock": full.id, "name": full.name, "day": state.day})
        run_effects(sim, full.on_filled, f"clock:{full.id}", full.name, witnessed=False)

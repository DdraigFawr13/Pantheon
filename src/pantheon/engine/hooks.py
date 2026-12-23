"""Registering hooks, shared by the narrator's tools and the engine's own calls (calendar, Oaths)."""

from __future__ import annotations

from typing import Any

from pantheon.engine.timeline import Rejected, Simulation

MAX_HOOKS_PER_TURN = 2


def add_hook(sim: Simulation, description: str, due_condition: str, source_choice: str, **extra: Any) -> int:
    """Register a hook. Narrator calls count against the turn's limit; engine calls run exempt."""
    if any(h.description == description for h in sim.state.hooks):
        raise Rejected("that hook is already registered")
    sim.count_call("register_hook", MAX_HOOKS_PER_TURN)
    hook_id = len(sim.state.hooks) + 1
    sim.emit(
        "hook_registered",
        {
            "id": hook_id,
            "turn": sim.turn,
            "description": description,
            "due_condition": due_condition,
            "source_choice": source_choice,
            **extra,
        },
    )
    return hook_id


def add_engine_hook(sim: Simulation, description: str, due_condition: str, source: str, **extra: Any) -> int:
    """A hook the engine registers itself: exempt from the narrator's limits, dated so it never repeats."""
    from pantheon.engine.calendar import (  # Here: calendar imports oaths, which imports us.
        date_of,
        format_date,
    )

    exempt, sim.exempt_from_limits = sim.exempt_from_limits, True
    try:
        dated = f"{description} ({format_date(date_of(sim.state.day))})"
        return add_hook(sim, dated, due_condition, source, **extra)
    finally:
        sim.exempt_from_limits = exempt


def told_today(sim: Simulation, description: str) -> str:
    """`description`, reworded if `add_engine_hook` would refuse it because the same words are out today."""
    from pantheon.engine.calendar import date_of, format_date  # Here: see above.

    today = f"({format_date(date_of(sim.state.day))})"
    while any(h.description == f"{description} {today}" for h in sim.state.hooks):
        description += ", again"
    return description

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
    exempt, sim.exempt_from_limits = sim.exempt_from_limits, True
    try:
        return add_hook(sim, f"{description} (day {sim.state.day})", due_condition, source, **extra)
    finally:
        sim.exempt_from_limits = exempt

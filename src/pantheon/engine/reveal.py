"""Secret release (M3 S4, D-086, NAR-02): a `world/secret/` entry is released once its reveal gate holds.

Every commit runs `release` at the end of its simulation, on both play paths. A release is the event
`secret_released {"id"}`, folded into `GameState.released`, so a replay and a fork keep it (architecture
section 7). It is quiet: the Ledger shows nothing, and the narrator meets the text only through the lore
layer (D-086 (6)). Sealed canon is never released here.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.gates import evaluate


def gate_view(state: GameState) -> dict[str, Any]:
    """The paths a gate may read (`world.loader.STATE_FIELDS`, `flags.<key>`, `standing.<god>`)."""
    flags: dict[str, Any] = {}
    for key, value in state.flags.items():
        flags[key] = value
        head, _, rest = key.partition(".")
        if rest and isinstance(flags.setdefault(head, {}), dict):  # "opening.x" also reads as a path.
            flags[head][rest] = value
    return {"tier": state.tier, "level": state.level, "standing": dict(state.standing), "flags": flags}


def release(sim: Simulation) -> None:
    """Emit `secret_released` for each gate that now holds and was not released before, in id order."""
    if not sim.rules.secret_gates:
        return
    view = gate_view(sim.state)
    for secret_id, gate in sim.rules.secret_gates:
        if secret_id not in sim.state.released and evaluate(gate, view):
            sim.emit("secret_released", {"id": secret_id})

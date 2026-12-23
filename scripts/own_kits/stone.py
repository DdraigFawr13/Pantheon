"""Stone's one path: rooted (MP3.S6, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, guard, heavy, hit

from pantheon.engine import effects
from pantheon.engine.timeline import Simulation


def _rooted(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Firm at the first heavy blow and Granite Hide for the next ones; Waiting Strike after any guard."""
    fight = sim.state.fight
    assert fight is not None
    firm = effects.stance_of(fight) is not None  # Hold Firm used again would end it.
    wards = [*([] if firm else [guard(stat, "hold_firm")]), guard(stat, "granite_hide")]
    if mode == "defend":
        return wards
    waited = [hit(sim, stat, "waiting_strike")] if fight.own.get("guards", 0) else []
    return [*(wards if mode == "fight" and heavy(sim) else []), *waited, hit(sim, stat, "rock_fist")]


KITS = (
    Kit("Rooted", "stone", ("rock_fist", "granite_hide", "hold_firm", "waiting_strike"), _rooted,
        "Hold Firm at the first heavy blow, Granite Hide for the next ones, Waiting Strike after any guard, "
        "and Rock Fist", stat="vigor", path=True),
)  # fmt: skip

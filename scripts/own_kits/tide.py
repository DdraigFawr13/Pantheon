"""Water's one path, a tide that moves (MP3.S4, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.effects import stance_of
from pantheon.engine.timeline import Simulation


def _tide(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Release the Flood once it finishes the foe; pull the water back when it is all out and hurt, or for a
    heavy blow."""
    fight, state = sim.state.fight, sim.state
    assert fight is not None
    held, need = fight.counts.get("tide", 0), first(sim).hits_left
    recall = guard(stat, "recall_the_tide")
    if mode == "defend":
        return [recall]
    hurt = held == 0 and state.hp * 10 < state.max_hp * 7
    back = [recall] if mode == "fight" and ((heavy(sim) and held < 3) or hurt) else []
    flood = [hit(sim, stat, "floodmark")] if need > 1 and 1 + held >= need else []
    return [*back, *flood, hit(sim, stat, "water_lash")]


def _low(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Low Water throughout: it gathers what each hit sends out."""
    assert sim.state.fight is not None
    if stance_of(sim.state.fight) is None:
        return [guard(stat, "turn_the_tide")]
    return _tide(sim, stat, mode)


_SAYS = (
    "Release the Flood once it finishes the foe, Recall the Tide for a heavy blow, or with no water left and "
    "under 70 % HP, and Water Lash between"
)
KITS = (
    Kit("A moving tide", "tide", ("water_lash", "recall_the_tide", "floodmark"), _tide, _SAYS, path=True),
    Kit("A moving tide, Common", "tide", ("water_lash", "recall_the_tide"), _tide,
        _SAYS + ", without the Flood", path=True),
    Kit("A moving tide, at Low Water", "tide",
        ("water_lash", "turn_the_tide", "recall_the_tide", "floodmark"), _low,
        "Turn the Tide once, to Low Water, then as A moving tide", path=True),
)  # fmt: skip

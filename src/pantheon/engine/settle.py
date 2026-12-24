"""Settling a foe in a fight: talked down, calmed, tricked or scared off (MF2.S2, D-189).

A settle rolls like an attack on its foe, with any stat and no skill. Each passed roll takes one of the hits
the foe has left, a Triumph two, so wounding it first helps and settling is never a shortcut. At none left it
gives in: it pays the XP of beating it and teaches as much, but leaves no body to search.
"""

from __future__ import annotations

from pantheon.engine import rifts
from pantheon.engine.checks import Outcome
from pantheon.engine.state import Fight, Foe, GameState, settled_before
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

PASSES = {Outcome.TRIUMPH: 2, Outcome.SUCCESS: 1, Outcome.SUCCESS_AT_COST: 1, Outcome.FAILURE: 0}


def check(state: GameState, data: GameData, skill: str | None, trait: bool) -> None:
    """Refuse a settle that cannot be, from state alone, so the odds and the roll agree (GAME-02)."""
    if skill is not None:
        raise Rejected("settle takes no skill: the character's words or wits do it")
    if trait:
        raise Rejected("settle cannot call on the class's trait")
    if last_guardian(state, data):
        raise Rejected("the rift's last guardian cannot be settled; it must be beaten")


def last_guardian(state: GameState, data: GameData) -> bool:
    """The rift's last floor, whose guardian must be beaten (D-189)."""
    here = rifts.current(state, data)
    return here is not None and here[1].n == here[0].floors[-1].n


def settle(sim: Simulation, foe: Foe, outcome: Outcome) -> str:
    """Apply a settle roll to its foe. Returns the engine's line."""
    hits = min(PASSES[outcome], foe.hits_left)
    if not hits:
        return f"{foe.name} will not hear it."
    _take(sim, foe, hits)
    if foe.hits_left:
        more = f"{foe.hits_left} more passed roll{'s' if foe.hits_left > 1 else ''}"
        return f"{foe.name} wavers: {more} and it gives in."
    return f"{foe.name} gives in and is out of the fight, alive."


def _take(sim: Simulation, foe: Foe, hits: int) -> None:
    left = foe.hits_left - hits
    again = not left and foe.creature is None and settled_before(sim.state, foe.name)
    sim.emit(
        "foe_settled",
        {"foe": foe.id, "name": foe.name, "hits": hits, "left": left, **({"again": True} if again else {})},
    )


def give_in(sim: Simulation, foe: Foe) -> None:
    """The foe gives in at once, whatever it had left: a rare skill did it (D-208)."""
    _take(sim, foe, foe.hits_left)


def won_as(fight: Fight) -> str:
    """How a fight with nobody left standing ended. The one more foe a companion brings does not count
    (D-170)."""
    return "settled" if any(f.settled and not f.extra for f in fight.foes) else "victory"


def gave_in(sim: Simulation) -> bool:
    """Whether a foe gave in this turn: the engine has seen to its XP."""
    return any(t == "foe_settled" and not p["left"] for t, p in sim.events)

"""Skills that can be used once in a fight, on each foe of it, a day or a week (`Skill.limit`; MF7, D-216).

The first two are kept with the fight and end with it, the others in `GameState.skill_notes`.
"""

from __future__ import annotations

from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import Skill

WEEK = 7
_USED = "used"  # In a skill's notes: the day it was last used.
_BURNT = "burnt"  # Pushed too far (Push Your Luck, D-216): of no use until a full rest.


def _key(skill: Skill) -> str:
    return f"used:{skill.id}"


def _foe(state: GameState, target: str | None) -> Foe | None:
    foes = state.fight.foes if state.fight is not None else []
    return next((f for f in foes if f.id == target), None)


def check(state: GameState, skill: Skill, target: str | None) -> None:
    """Refuse a skill whose limit is reached, before anything is spent."""
    foe, fight = _foe(state, target), state.fight
    if skill.id in burnt(state):
        raise Rejected(f"{skill.name} has burnt out; it works again after a full rest")
    if skill.limit == "fight" and fight is not None and fight.own.get(_key(skill)):
        raise Rejected(f"{skill.name} has been used in this fight; it works once a fight")
    if skill.limit == "foe" and foe is not None and foe.own.get(_key(skill)):
        raise Rejected(f"{skill.name} has been used on {foe.name}; it works once on each foe")
    last = state.skill_notes.get(skill.id, {}).get(_USED)
    if skill.limit == "day" and last == state.day:
        raise Rejected(f"{skill.name} has been used today; it works once a day")
    if skill.limit == "week" and last is not None and state.day < last + WEEK:
        raise Rejected(f"{skill.name} can be used again on day {last + WEEK}; it works once a week")


def use(sim: Simulation, skill: Skill, target: str | None) -> None:
    """Count a use, whatever its roll."""
    foe = _foe(sim.state, target)
    if skill.limit == "fight" and sim.state.fight is not None:
        sim.emit("own_changed", {"key": _key(skill), "to": 1})
    elif skill.limit == "foe" and foe is not None:
        sim.emit("own_changed", {"key": _key(skill), "to": 1, "foe": foe.id})
    elif skill.limit in ("day", "week"):
        sim.emit("skill_noted", {"skill": skill.id, "set": {_USED: sim.state.day}})


def burnt(state: GameState) -> list[str]:
    """The skills that have burnt out."""
    return [s for s, kept in state.skill_notes.items() if kept.get(_BURNT)]


def burn(sim: Simulation, skill: Skill, tag: str) -> None:
    sim.emit("skill_noted", {"skill": skill.id, "set": {_BURNT: 1}, "tag": tag})


def after_rest(sim: Simulation) -> None:
    for skill in burnt(sim.state):
        sim.emit("skill_noted", {"skill": skill, "set": {_BURNT: None}})

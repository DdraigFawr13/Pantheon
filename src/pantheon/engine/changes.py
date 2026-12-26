"""Telling a character on the affinity rules, once, that a skill they hold works in a new way (MF7, D-216).

The new rule holds from the next turn on whether or not they have been told: `traits.skill_data` reads it. One
who learns the skill as it now is has nothing to be told (`Simulation.emit` marks that).
"""

from __future__ import annotations

from pantheon.engine import affinity
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, Skill


def due(state: GameState, data: GameData) -> list[Skill]:
    """The changed skills the character holds and has not been told of."""
    if not data.adapted.changed or not affinity.on(state):
        return []
    adapted, known = data.adapted, state.changes_known
    return [s for s in adapted.changed if s.id in state.skills and adapted.change_key(s.id) not in known]


def tell(sim: Simulation) -> None:
    for skill in due(sim.state, sim.rules.data):
        key = sim.rules.data.adapted.change_key(skill.id)
        sim.emit("skill_changed", {"skill": skill.id, "name": skill.name, "text": skill.fx, "known": key})

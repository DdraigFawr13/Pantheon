"""Set Them Off, the play for any mix of affinities that is a skill (MF7.S11, D-216;
docs/specs/pathfinder.md). The two that are Talents are in `engine/mix_talents.py`.

A mark is what a foe's row shows: a condition, or what a path or a skill's own rule left there. `Foe.left_by`
says which skill left each, so one from a Talent, an item, the companion or a plain attack is not here.
"""

from __future__ import annotations

from dataclasses import dataclass

from pantheon.engine import own, rare
from pantheon.engine.magic import skill_affinities
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Blow, fight_of, lose, note
from pantheon.engine.state import OWN, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill


@dataclass(frozen=True)
class Left:
    """The marks of the character's skills on one foe, by their keys in `Foe.left_by`."""

    marks: tuple[str, ...]
    affinities: frozenset[str]


def _of(state: GameState, data: GameData, by: str) -> list[str]:
    """The affinities of what left a mark. A joined skill's mark is of both, a weapon skill's of none."""
    if (skill := skill_data(state, data, by)) is not None:
        return skill_affinities(state, data, skill)
    found = rare.row(data, by)
    return list(found.affinities) if found is not None else []


def _shows(state: GameState, data: GameData, foe: Foe, key: str) -> bool:
    """Whether this number of `Foe.own` is a mark: the foe's row says something else without it."""
    bare = foe.model_copy(update={"own": {k: n for k, n in foe.own.items() if k != key}})
    return own.foe_marks(state, data, bare) != own.foe_marks(state, data, foe)


def left_on(state: GameState, data: GameData, foe: Foe) -> Left:
    marks = [
        m
        for m in foe.left_by
        if (_shows(state, data, foe, m.removeprefix(OWN)) if m.startswith(OWN) else foe.conditions.get(m))
    ]
    of = {a for m in marks for a in _of(state, data, foe.left_by[m])}
    return Left(tuple(marks), frozenset(of))


class SetThemOff(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if any(left_on(state, data, f).affinities for f in fight_of(state).reachable):
            return None
        return "no foe has a mark that a skill of one of your affinities left"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """The marks are read first and all go, then the hits come, so none answers another."""
        state, data = sim.state, sim.rules.data
        found = [(f, left_on(state, data, f)) for f in fight_of(state).reachable]
        for foe, left in found:
            for mark in left.marks:
                if mark.startswith(OWN):
                    note(sim, mark.removeprefix(OWN), None, foe)
                else:
                    gone = {"foe": foe.id, "name": foe.name, "condition": mark}
                    sim.emit("condition_ended", gone)
        words = []
        for foe, left in found:
            if left.affinities:
                lose(sim, foe, min(len(left.affinities), row.params["most"]), row.name)
                names = sorted(data.affinities.label(a) for a in left.affinities)
                words.append(f"The marks on {foe.name} go off: {', '.join(names)}.")
        return words


RULES: dict[str, Joined] = {"set_them_off": SetThemOff()}  # By skill id.

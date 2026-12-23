"""Joined skills (MP3.S11, D-199; docs/specs/affinity-own.md, "Joined skills"): each needs two affinities and
counts as both.

A joined skill's rule is asked at the same moments as a path's, so it is a `Path` too: but it is there for
whoever can use the skill, whichever paths are carried, and its `row` is made from the skill (`row_of`). What
several of them do by the same `own` effect is in `SHARED`; a skill that needs more has a class in `RULES`.

What touches a path (cold, hiding, a knot) is done only while that path runs, and by the path's own module.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

from pantheon.engine import own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active
from pantheon.engine.own.parts import Blow, Path, fight_of, heal, put
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill


def _put(sim: Simulation, a: Active, foe: Foe) -> str:
    name, turns = str(a.params["condition"]), int(a.params["exchanges"])
    return put(sim, foe, name, turns, f"{a.effect.name}: {name} ({turns})")


def _every(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    """Puts its condition on every foe within reach."""
    return [_put(sim, a, f) for f in fight_of(sim.state).reachable]


def _stop(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    """Puts a condition that stops a foe on the one that was hit, under the rule against locking one."""
    return [_put(sim, a, foe)] if foe is not None and foe.hits_left else []


def _mend(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    healed = heal(sim, int(a.params["heal"]), a.effect.name, skill=True)
    return [f"{a.effect.name} heals {healed} HP."] if healed else []


# What an `own` effect does by the same words for several skills. `foe` is the one hit, None for a cast.
SHARED: dict[str, Callable[[Simulation, Active, Foe | None], list[str]]] = {
    "every": _every,
    "stop": _stop,
    "mend": _mend,
}
AFTER_A_HIT = ("mend",)  # Those that need a hit that did something, not only a clean roll.


class Joined(Path):
    """A joined skill's rule. `hit` and `cast` are called for its own skill only."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return []

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        return []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.skill is None or blow.skill.id != row.id:
            return []
        words = []
        for a in _shared(blow.acts):
            if blow.hits or a.params["does"] not in AFTER_A_HIT:
                words += SHARED[str(a.params["does"])](sim, a, blow.foe)
        return words + self.hit(sim, row, blow)

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        if skill.id != row.id:
            return []
        words = [w for a in _shared(acts) for w in SHARED[str(a.params["does"])](sim, a, None)]
        return words + self.cast(sim, row, acts, target)


def _shared(acts: list[Active]) -> list[Active]:
    return [a for a in acts if a.kind == "own" and a.params["does"] in SHARED]


# The skills -------------------------------------------------------------------------------------------------

PLAIN = Joined()  # The rule of a joined skill with none of its own: what is `SHARED`.
RULES: dict[str, Joined] = {}  # The others, by skill id.


def row_of(data: GameData, skill: Skill) -> OwnThing:
    """The row its rule reads: its own name and the numbers of its `own` effects."""
    params: dict[str, int] = {}
    for effect_id in skill.effects:
        effect = data.effect_of(effect_id)
        if effect is not None and effect.kind == "own":
            params |= {k: n for k, n in effect.params.items() if isinstance(n, int)}
    return OwnThing(
        id=skill.id,
        affinity=skill.affinity or "",
        name=skill.name,
        skills=(skill.id,),
        params=params,
        text=skill.fx,
    )


def rule_of(skill: Skill) -> Path:
    return RULES.get(skill.id, PLAIN)


def rules(state: GameState, data: GameData) -> Iterator[tuple[Path, OwnThing]]:
    """The rule and row of each joined skill the character can use, in the order of the data."""
    for skill in own_paths.joined(state, data):
        yield rule_of(skill), row_of(data, skill)

"""Paths: one of a base class's three sub-styles, picked once at level 5 (D-099 (2), D-101).

Spec: docs/specs/skills-rework.md.

`classes.yaml` holds each class's paths and `skills.yaml` tags a skill with its `path`. The engine offers the
class's paths when `level_up` reaches level 5 (or at the next turn's start for a save already past it), the
player picks one for life, and only that path's skills then join the class's skill offers. Shaped like
`engine/branches.py`; the narrator only names the path.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import BaseClass, ClassPath, Evolution, GameData

PATH_LEVEL = 5  # The level a path is first offered.


def class_paths(data: GameData, class_id: str | None) -> tuple[str, ...]:
    """The path ids of the character's class, or of the base class an evolved class came from (D-101 (1))."""
    cls = data.class_of(class_id)
    base = data.class_of(cls.from_class) if isinstance(cls, Evolution) else cls
    return tuple(p.id for p in base.paths) if isinstance(base, BaseClass) else ()


def offer_paths(sim: Simulation, *, missed: bool = False) -> None:
    """At level 5 exactly (`missed`: at level 5 or more, for an old save) offer the class's paths in
    `classes.yaml` order. Acts once: not with a path chosen, an offer open, or a class with no paths."""
    state = sim.state
    if state.path is not None or state.path_offers or state.class_id is None:
        return
    if state.level < PATH_LEVEL or (state.level != PATH_LEVEL and not missed):
        return
    options = class_paths(sim.rules.data, state.class_id)
    if options:
        sim.emit("path_offered", {"class": state.class_id, "options": list(options)})


def choose_path(sim: Simulation, choice: str) -> None:
    """A player command: take one of the offered paths. A path is for life; there is no decline."""
    offers = sim.state.path_offers
    if not offers:
        raise Rejected("no path is on offer")
    choice = choice.strip().lower().replace("-", "_")
    if choice not in offers:
        raise Rejected(f"choose {' or '.join(offers)}")
    sim.emit("path_chosen", {"path": choice})
    from pantheon.engine.progression import offer_missed_picks  # Late: progression imports paths.

    offer_missed_picks(sim)  # The skill offer the path offer held back, now able to hold the path's skills.


def _path(data: GameData | None, path_id: str) -> ClassPath | None:
    classes = data.classes if data is not None else ()
    return next((p for c in classes for p in c.paths if p.id == path_id), None)


def path_name(data: GameData | None, path_id: str) -> str:
    found = _path(data, path_id)
    return found.name if found else path_id


def path_style(data: GameData | None, path_id: str) -> str:
    found = _path(data, path_id)
    return found.style if found else ""


def path_missed(state: GameState, data: GameData) -> bool:
    """A save at level 5 or more with no path and no offer yet: `offer_missed_picks` makes the offer."""
    return (
        state.class_id is not None
        and state.path is None
        and not state.path_offers
        and state.level >= PATH_LEVEL
        and bool(class_paths(data, state.class_id))
    )

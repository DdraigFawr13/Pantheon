"""The one speciality that only a character's own people can train (D-286). Its id starts with `heritage_`,
as in the games that trained one before this was built."""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import adds
from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, PeopleSkill

SPECIALITY_BONUS = 5  # A speciality's check bonus for each rank (skills rework S6, D-105).


def of(state: GameState, data: GameData) -> PeopleSkill | None:
    """The skill of this character's people. A skill the game invented earlier under that id keeps the id."""
    found = next((p.skill for p in data.peoples if p.id == state.people), None)
    return found if found is not None and found.id not in state.invented else None


def is_it(state: GameState, data: GameData, skill: str) -> bool:
    found = of(state, data)
    return found is not None and found.id == skill


def practised(state: GameState, data: GameData, points: int) -> str:
    return f"{points} of {data.rewards.training.points_per_rank} days"


def card(state: GameState, data: GameData) -> dict[str, Any] | None:
    """What the page shows of it, trained or not, with the speciality that anyone can train in its place."""
    found = of(state, data)
    if found is None:
        return None
    wider = data.speciality_of(found.wider)
    assert wider is not None  # The loader checks it.
    names = {e.id: e.name for e in data.everyday_skills}
    return {
        "id": found.id,
        "name": found.name,
        "uses": [[names[c], use] for c, use in found.uses.items()],
        "earned": bool(state.specialities.get(found.id)),
        "practised": state.skill_progress.get(found.id, 0),
        "days": data.rewards.training.points_per_rank,
        "adds": adds(SPECIALITY_BONUS),
        "wider": {"id": wider.id, "name": wider.name, "covers": wider.covers},
    }


def told(state: GameState, data: GameData) -> dict[str, Any]:
    """What the narrator sees of it."""
    found = of(state, data)
    if found is None:
        return {}
    if state.specialities.get(found.id):
        view: dict[str, Any] = {"speciality": found.id, "only_outside_fights_and_only_for": found.uses}
    else:
        points = state.skill_progress.get(found.id, 0)
        view = {"can_train": found.id, "practised": practised(state, data, points), "for": found.uses}
    return {"skill_of_their_people": view}


def preview(found: PeopleSkill) -> str:
    """One line for the new-character form and the Codex, before anyone has trained it."""
    return f"{found.name}: {' '.join(found.uses.values())}"

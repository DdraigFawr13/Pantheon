"""What a test reads of a character who holds a single Talent (several: test_several_talents_d256.py)."""

from typing import Any

from pantheon.engine import talents, talents_held
from pantheon.engine.state import GameState, HeldTalent, TalentInFight
from pantheon.world.schemas import GameData


def hold(state: GameState, *talent_ids: str) -> None:
    """These Talents alone, with no facet gained and nothing used up."""
    state.talents = [HeldTalent(id=t) for t in talent_ids]


def held(state: GameState) -> HeldTalent:
    (only,) = state.talents
    return only


def kind(state: GameState, data: GameData) -> str | None:
    """The kind of the one at work, or None: a silent one is none."""
    found = talents_held.one(state, data)
    return found.kind if found is not None else None


def params(state: GameState, data: GameData) -> dict[str, Any]:
    """The params of the one at work, with the facets gained."""
    found = talents_held.one(state, data)
    assert found is not None
    return found.params


def summary(state: GameState, data: GameData) -> dict[str, Any]:
    (only,) = talents.summaries(state, data)
    return only


def mark(state: GameState) -> TalentInFight:
    """What the fight keeps for it."""
    assert state.fight is not None
    return state.fight.of_talent(held(state).id)

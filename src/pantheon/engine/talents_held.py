"""The Talents a character holds, each with its row, its grown params and its name (D-256).

A character may hold several, two of one kind among them. A rule asks for the Talents of its kind that work
now (`working`, or `one` where the data has a single Talent of the kind) and reads the params, the name and
what the fight keeps from that one. This module sits below every other that is about Talents.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pantheon.engine.state import GameState, HeldTalent, TalentInFight
from pantheon.world.schemas import GameData, Talent


@dataclass(frozen=True)
class Held:
    """One Talent held, as the rules read it. `own` is the state's own record of it."""

    own: HeldTalent
    row: Talent
    params: dict[str, Any]  # With every facet gained.

    @property
    def id(self) -> str:
        return self.row.id

    @property
    def kind(self) -> str:
        return self.row.kind

    @property
    def label(self) -> str:
        """What a bonus or a line calls it: the player's name for it, else its own."""
        return self.own.name or self.row.name

    def way(self, number: int) -> bool:
        """Whether it has grown in this one of its two ways (D-257, `talent_growth.yaml`)."""
        return number in self.own.ways

    def in_fight(self, state: GameState) -> TalentInFight:
        """What the fight keeps for it, to read; nothing outside one."""
        return state.fight.of_talent(self.id) if state.fight is not None else TalentInFight()


def grown(data: GameData, row: Talent, facets: Sequence[int]) -> dict[str, Any]:
    """A Talent's params after these facets: the base params plus each growth step's adds."""
    found: dict[str, Any] = {"check_bonus": 0, **row.params}
    if facets and data.talents is not None:
        for tier in facets:
            for step in data.talents.growth.get(row.kind, ()):
                if tier in step.tiers:
                    for key, amount in step.add.items():
                        found[key] = int(found.get(key, 0)) + amount
    return found


def every(state: GameState, data: GameData) -> list[Held]:
    """Every Talent held, a silent one too, in the order they came, then a borrowed one (D-257)."""
    return [
        Held(own, row, grown(data, row, own.facets))
        for own in state.held_talents
        if (row := data.talent_of(own.id)) is not None
    ]


def is_feat(state: GameState, talent_id: str) -> bool:
    """Whether what goes by this id is a feat, brought by a level (D-261), and not their Talent."""
    return not state.talents or talent_id != state.talents[0].id


def of_their_own(state: GameState, data: GameData) -> bool:
    """Whether the character has a Talent that nobody else has: a unique one, or a Legendary (D-261)."""
    rows = (data.talent_of(own.id) for own in state.talents)
    return any(row is not None and (row.kind == "unique" or row.rarity == "legendary") for row in rows)


def silent_left(state: GameState, own: HeldTalent) -> int:
    """Days until a silent Talent works again; 0 if it is not silent (D-207)."""
    return max(0, own.silent_until - state.day) if own.silent_until else 0


def working(state: GameState, data: GameData, *kinds: str) -> list[Held]:
    """The Talents at work, of these kinds if any are named: a silent one is left out."""
    return [
        Held(own, row, grown(data, row, own.facets))
        for own in state.held_talents
        if (row := data.talent_of(own.id)) is not None
        and (not kinds or row.kind in kinds)
        and not silent_left(state, own)
    ]


def one(state: GameState, data: GameData, *kinds: str) -> Held | None:
    """The first Talent at work of one of these kinds."""
    return next(iter(working(state, data, *kinds)), None)


def of_id(state: GameState, data: GameData, talent_id: str) -> Held | None:
    return next((t for t in every(state, data) if t.id == talent_id), None)

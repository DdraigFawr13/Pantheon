"""Skills that make a weapon or sharpen the one in hand, for longer than their own attack (D-306, D-308).

What such a skill does is data (`Skill.weapon`), and no rule names one. A made weapon covers the one in the
pack and is never an item, so it can't be sold or improved. An edge counts for weapon attacks alone
(`is_attack`): it adds to their hits, and each uses up one of its attacks, a miss too.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict

from pantheon.world.lookup import row_of

if TYPE_CHECKING:
    from pantheon.engine.state import GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.world.schemas import GameData, Skill, WeaponMagic


How = Literal["dropped", "thrown", "given", "taken"]


class Loose(BaseModel):
    """The weapon that left the hand: an item's id, or the shape of a made one with the skill and the edge."""

    model_config = ConfigDict(frozen=True)
    weapon: str
    made: bool = False
    by: str | None = None
    edge_attacks: int = 0
    edge_by: str | None = None
    how: How
    where: str


def makes(skill: Skill | None) -> bool:
    return skill is not None and skill.weapon is not None and bool(skill.weapon.makes)


def sharpens(skill: Skill | None) -> bool:
    return skill is not None and skill.weapon is not None and bool(skill.weapon.attacks)


def of(data: GameData, skill: str | None) -> Skill | None:
    """The skill with this id if it is one that makes or sharpens a weapon."""
    row = row_of(data.skills, skill.lower()) if skill else None
    return row if row is not None and row.weapon is not None else None


def is_attack(skill: Skill | None) -> bool:
    """Whether an attack with this skill, or with none, is made with the weapon and not with a spell."""
    return skill is None or skill.form == "strike" or skill.weapon is not None


def armed(state: GameState) -> bool:
    return bool(state.conjured) or "weapon" in state.equipped


def maker(state: GameState, data: GameData) -> Skill | None:
    """The skill that made the weapon in hand. ChatGPT's saves don't name it: then the first that could."""
    if state.conjured is None:
        return None
    named = row_of(data.skills, state.conjured_by or "")
    return named or next((s for s in data.skills if s.weapon and state.conjured in s.weapon.makes), None)


def sharpener(state: GameState, data: GameData) -> Skill | None:
    if not state.edge_attacks:
        return None
    return row_of(data.skills, state.edge_by or "") or next((s for s in data.skills if sharpens(s)), None)


def grown(state: GameState, magic: WeaponMagic) -> int:
    """What the character's stat adds to its damage now."""
    past = state.stats.get(magic.grows_with, 0) - magic.grows_from
    return 0 if past < 0 else min(magic.grows_most, 1 + past // magic.grows_each)


def worth(state: GameState, skill: Skill | None) -> int:
    """The damage this skill's weapon, or its edge, adds to a hit for this character."""
    if skill is None or skill.weapon is None:
        return 0
    return skill.weapon.damage + grown(state, skill.weapon)


def damage(state: GameState, data: GameData) -> int:
    return worth(state, maker(state, data))


def edge(state: GameState, data: GameData) -> int:
    return worth(state, sharpener(state, data))


def hit_bonus(state: GameState, data: GameData) -> int:
    by = maker(state, data)
    return by.weapon.hit if by is not None and by.weapon is not None else 0


def name(shape: str) -> str:
    return f"Conjured {shape}"


def _emit(sim: Simulation, shape: str | None, by: str | None, attacks: int, edge_by: str | None) -> None:
    after = sim.state.model_copy(
        update={"conjured": shape, "conjured_by": by, "edge_attacks": attacks, "edge_by": edge_by}
    )
    said = describe(after, sim.rules.data) if shape or attacks else "Weapon magic ended"
    sim.emit("weapon_ready", {"shape": shape, "by": by, "attacks": attacks, "edge_by": edge_by, "said": said})


def make(sim: Simulation, skill: Skill, shape: str) -> None:
    """A new weapon takes the place of the last one, and of its edge."""
    _emit(sim, shape, skill.id, 0, None)


def sharpen(sim: Simulation, skill: Skill) -> None:
    """An edge on the weapon in hand, as new; never a second one on top."""
    from pantheon.engine.own import skill_ways  # It is built on this module.

    assert skill.weapon is not None
    attacks = skill.weapon.attacks + skill_ways.longer(sim.state, sim.rules.data, skill.id)
    _emit(sim, sim.state.conjured, sim.state.conjured_by, attacks, skill.id)


def dismiss(sim: Simulation) -> None:
    _emit(sim, None, None, 0, None)


def end(sim: Simulation, why: str) -> str:
    """What was made ends by itself, and the Ledger and the narrator are told why."""
    state = sim.state
    if not state.conjured and not state.edge_attacks:
        return ""
    what = name(state.conjured) if state.conjured else "The edge on your weapon"
    said = f"{what} is gone: {why}"
    sim.emit("weapon_ready", {"shape": None, "by": None, "attacks": 0, "edge_by": None, "said": said})
    return f"{said}."


def clear(state: GameState) -> None:
    """What was made is gone, and the edge with it: for the events that end it (`apply_event`)."""
    state.conjured = state.conjured_by = state.edge_by = None
    state.edge_attacks = 0
    if state.loose is not None and state.loose.made:  # Nor can it be picked up again (D-316).
        state.loose = None


def left_hand(state: GameState, payload: dict[str, Any]) -> None:
    """The weapon in hand leaves it (D-316, `engine/in_hand.py`)."""
    gone = Loose.model_validate(payload["loose"])
    if not gone.made:
        state.equipped.pop("weapon", None)
    clear(state)
    state.loose = gone


def came_back(state: GameState) -> None:
    """It is in the hand again, a made one with the edge it had."""
    gone = state.loose
    clear(state)
    state.loose = None
    if gone is None:
        return
    if gone.made:
        state.conjured, state.conjured_by = gone.weapon, gone.by
        state.edge_attacks, state.edge_by = gone.edge_attacks, gone.edge_by
    elif state.inventory.get(gone.weapon):
        state.equipped["weapon"] = gone.weapon


def blunt(state: GameState) -> None:
    """The weapon with the edge is not in hand any more. A made one keeps its own."""
    if not state.conjured:
        state.edge_attacks, state.edge_by = 0, None


@contextmanager
def attacking(sim: Simulation, skill: Skill | None) -> Iterator[None]:
    """The hits in here are the turn's own attack with this skill: the edge counts if it is a weapon's."""
    was, sim.edged = sim.edged, is_attack(skill)
    try:
        yield
    finally:
        sim.edged = was


def finish_attack(sim: Simulation, skill: Skill | None, hit: bool) -> None:
    """The turn's own attack is over: a cut that hit leaves its edge, any other weapon attack uses it up."""
    state = sim.state
    if skill is not None and sharpens(skill) and hit and armed(state):
        sharpen(sim, skill)
    elif state.edge_attacks and is_attack(skill):
        left = state.edge_attacks - 1
        _emit(sim, state.conjured, state.conjured_by, left, state.edge_by if left else None)


def describe(state: GameState, data: GameData) -> str:
    """What is in hand, for the gear list, the sheet and the Ledger."""
    from pantheon.engine.checks import adds

    held = "Equipped weapon"
    if state.conjured:
        bonus = adds(hit_bonus(state, data))
        held = f"{name(state.conjured)} ({bonus} to hit, +{damage(state, data)} damage)"
    sharp = sharpener(state, data)
    if sharp is None:
        return held
    left = f"{state.edge_attacks} attack{'s' if state.edge_attacks != 1 else ''} left"
    return f"{held} · {sharp.name} +{edge(state, data)} damage per hit · {left}"


def said(payload: dict[str, Any]) -> str:
    """The Ledger's line for `weapon_ready`. ChatGPT's events carry no words of their own."""
    if "said" in payload:
        return str(payload["said"])
    held = name(payload["shape"]) if payload["shape"] else "Equipped weapon"
    if payload["attacks"]:
        return f"{held} · its edge has {payload['attacks']} left"
    return held if payload["shape"] else "Weapon magic ended"


def rows(state: GameState, data: GameData) -> list[dict[str, object]]:
    """An overlay on the gear list. Only the real inventory can be traded or improved."""
    if not state.conjured and not state.edge_attacks:
        return []
    return [
        {
            "id": "active_weapon_magic",
            "name": describe(state, data),
            "count": 1,
            "kind": "weapon" if state.conjured else "effect",
            "in_use": True,
            "bound": False,
            "about": None,
        }
    ]

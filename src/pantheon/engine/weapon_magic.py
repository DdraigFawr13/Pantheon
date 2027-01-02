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


LASTS = "made_to_last"  # The way to grow by which what was made stays (`own/skill_ways.py`).
COPY = "copy"  # The shape that is a copy of what a foe uses (D-327).
SHIELD = "shield"  # The one shape that is held beside the weapon and is none itself (D-319).
CALLED = {"sword": "thin sword", SHIELD: "round shield"}  # Where a shape's name says more than its id.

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


def made(state: GameState) -> bool:
    """Whether the character holds anything that a skill made."""
    return bool(state.conjured or state.other_hand)


def _can_make(skill: Skill, shape: str) -> bool:
    """A copy is made by a skill that makes weapons, though no row lists it: an evolution adds it."""
    return skill.weapon is not None and (shape in skill.weapon.makes or (shape == COPY and makes(skill)))


def maker(state: GameState, data: GameData) -> Skill | None:
    """The skill that made the weapon in hand. ChatGPT's saves don't name it: then the first that could."""
    if state.conjured is None:
        return None
    named = row_of(data.skills, state.conjured_by or "")
    return named or next((s for s in data.skills if _can_make(s, state.conjured)), None)


def _other_by(state: GameState, data: GameData) -> Skill | None:
    """The skill that made what is in the other hand."""
    shape = state.other_hand
    return next((s for s in data.skills if _can_make(s, shape)), None) if shape else None


def second(state: GameState, data: GameData) -> int:
    """The damage that a second made weapon adds to a weapon attack's hit."""
    by = _other_by(state, data)
    if by is None or by.weapon is None or state.other_hand == SHIELD:
        return 0
    return worth(state, by) * by.weapon.second // 100


def cover(state: GameState, data: GameData) -> int:
    """How many percent less each attack on the character does, past a made shield."""
    by = _other_by(state, data) if state.other_hand == SHIELD else None
    return by.weapon.cover if by is not None and by.weapon is not None else 0


def past_shield(state: GameState, data: GameData, blow: int) -> int:
    """What is left of an attack on the character, past a made shield."""
    return blow * (100 - cover(state, data)) // 100 if state.other_hand == SHIELD else blow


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


def called(shape: str) -> str:
    return CALLED.get(shape, shape)


def name(shape: str) -> str:
    return f"Conjured {called(shape)}"


def _emit(
    sim: Simulation,
    shape: str | None,
    by: str | None,
    attacks: int,
    edge_by: str | None,
    other: str | None = None,
) -> None:
    now = {"conjured": shape, "conjured_by": by, "edge_attacks": attacks, "edge_by": edge_by}
    after = sim.state.model_copy(update=now | {"other_hand": other})
    said = describe(after, sim.rules.data) if shape or attacks or other else "Weapon magic ended"
    event = {"shape": shape, "by": by, "attacks": attacks, "edge_by": edge_by, "said": said}
    sim.emit("weapon_ready", event | ({"other": other} if other else {}))


def make(sim: Simulation, skill: Skill, shape: str, first: str | None = None) -> None:
    """A new weapon takes the place of the last one, and of its edge; a shield goes to the other hand.
    `first`: the shape just made in the same move, beside which this one is the second (D-319)."""
    state = sim.state
    if shape == SHIELD or first not in (None, SHIELD):
        _emit(sim, state.conjured, state.conjured_by, state.edge_attacks, state.edge_by, shape)
    else:
        _emit(sim, shape, skill.id, 0, None, state.other_hand)
        from pantheon.engine.own import evolutions  # It is built on this module.

        if (by := row_of(sim.rules.data.skills, evolutions.edge_waits(sim) or "")) is not None:  # D-327.
            sharpen(sim, by)


def sharpen(sim: Simulation, skill: Skill) -> None:
    """An edge on the weapon in hand, as new; never a second one on top."""
    from pantheon.engine.own import skill_ways  # It is built on this module.

    assert skill.weapon is not None
    attacks = skill.weapon.attacks + skill_ways.longer(sim.state, sim.rules.data, skill.id)
    _emit(sim, sim.state.conjured, sim.state.conjured_by, attacks, skill.id, sim.state.other_hand)


def dismiss(sim: Simulation) -> None:
    _emit(sim, None, None, 0, None)


def lasts(state: GameState) -> bool:
    """Whether what was made outlasts a sleep and a fall: its skill has grown so (D-319)."""
    by = state.conjured_by if state.conjured else None
    grown = [g for i, g in state.skill_growth.items() if by in (None, i) and LASTS in g.now]
    return made(state) and bool(grown)


def fades(state: GameState) -> None:
    """A full rest, or a fall: what was made is gone, unless it lasts. An edge never does."""
    if lasts(state):
        state.edge_attacks, state.edge_by = 0, None
    else:
        clear(state)


def breaks(sim: Simulation) -> None:
    """The made weapon in hand is gone. What the other hand holds stays; a second weapon is then the one."""
    state = sim.state
    if state.other_hand in (None, SHIELD):
        _emit(sim, None, None, 0, None, state.other_hand)
    else:
        _emit(sim, state.other_hand, state.conjured_by, 0, None)


def end(sim: Simulation, why: str) -> str:
    """What was made ends by itself, and the Ledger and the narrator are told why."""
    state = sim.state
    if lasts(state):
        return ""  # `fades` takes the edge.
    if not made(state) and not state.edge_attacks:
        return ""
    what = " and ".join(name(s) for s in (state.conjured, state.other_hand) if s) or "The edge on your weapon"
    said = f"{what} {'are' if state.conjured and state.other_hand else 'is'} gone: {why}"
    sim.emit("weapon_ready", {"shape": None, "by": None, "attacks": 0, "edge_by": None, "said": said})
    return f"{said}."


def clear(state: GameState) -> None:
    """What was made is gone, and the edge with it: for the events that end it (`apply_event`)."""
    state.conjured = state.conjured_by = state.other_hand = state.edge_by = None
    state.edge_attacks = 0
    if state.loose is not None and state.loose.made:  # Nor can it be picked up again (D-316).
        state.loose = None


def left_hand(state: GameState, payload: dict[str, Any]) -> None:
    """The weapon in hand leaves it (D-316, `engine/in_hand.py`). What the other hand holds stays, and a
    second weapon is then the one in hand."""
    gone, other, by = Loose.model_validate(payload["loose"]), state.other_hand, state.conjured_by
    if not gone.made:
        state.equipped.pop("weapon", None)
    clear(state)
    state.loose = gone
    if other == SHIELD:
        state.other_hand = other
    elif other:
        state.conjured, state.conjured_by = other, by


def came_back(state: GameState) -> None:
    """It is in the hand again, a made one with the edge it had."""
    gone, held, other = state.loose, state.conjured, state.other_hand
    clear(state)
    state.loose = None
    if gone is None:
        return
    state.other_hand = (other or held) if gone.made else other if other == SHIELD else None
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
        by = state.edge_by if left else None
        _emit(sim, state.conjured, state.conjured_by, left, by, state.other_hand)


def describe(state: GameState, data: GameData) -> str:
    """What is in hand, for the gear list, the sheet and the Ledger."""
    from pantheon.engine.checks import adds

    held = "Equipped weapon"
    if state.conjured:
        bonus = adds(hit_bonus(state, data))
        held = f"{name(state.conjured)} ({bonus} to hit, +{damage(state, data)} damage)"
    if state.other_hand == SHIELD:
        held += f" · {name(SHIELD)}: attacks on you do {cover(state, data)} % less damage"
    elif state.other_hand:
        held += f" · {name(state.other_hand)} in the other hand (+{second(state, data)} damage)"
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
    if not made(state) and not state.edge_attacks:
        return []
    return [
        {
            "id": "active_weapon_magic",
            "name": describe(state, data).removeprefix("" if state.edge_attacks else "Equipped weapon · "),
            "count": 1,
            "kind": "weapon" if made(state) else "effect",
            "in_use": True,
            "bound": False,
            "about": None,
        }
    ]

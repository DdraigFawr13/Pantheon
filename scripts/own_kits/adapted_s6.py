"""The first ten joined skills of MF7 (S6, D-216), each beside a kit that is here already, as in `joined.py`.

A skill that works on something another one leaves (a fire) stands beside a kit that leaves it."""

from __future__ import annotations

from dataclasses import replace

from kit_base import Kit, Move, heavy, hit, plain, step

from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation

from .joined import (
    _FROST,
    _LIFE,
    _LIGHT,
    _MIND,
    _SONG,
    _STONE,
    _STORM,
    _crowd,
    _crowd_or_tough,
    _today,
    _tough,
    _with,
)

_FLAME = _today("Flame", "flame", "cinder_shot", "ember_mantle")
_BURNER = Kit("Slow Burner, Common", "flame", ("tinderline",), plain("tinderline"), "")


def _in_reach(sim: Simulation) -> list[Foe]:
    assert sim.state.fight is not None
    return sim.state.fight.reachable


def _on_fire(sim: Simulation) -> bool:
    return any(f.conditions.get("burning", 0) > 0 for f in _in_reach(sim))


def _fallen(sim: Simulation) -> bool:
    """A foe has fallen, or this one needs more than a hit."""
    assert sim.state.fight is not None
    return any(f.hits_left <= 0 for f in sim.state.fight.foes) or _tough(sim)


def _wounded(sim: Simulation) -> bool:
    return _tough(sim) and sim.state.hp * 10 < sim.state.max_hp * 9


def _calling(base: Kit) -> Kit:
    """Carry a Voice to whoever shows a heavy blow or a guard, and in the defense fight whenever it is ready;
    the kit's own move comes after it."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = base.policy(sim, stat, mode)
        worth = [f for want in ("heavy", "guard") for f in _in_reach(sim) if f.intent == want]
        worth = worth or (_in_reach(sim) if mode == "defend" else [])
        return [*([step(sim, stat, "carry_a_voice") | {"target": worth[0].id}] if worth else []), *rest]

    return replace(
        base, name="Carry a Voice", skills=(*base.skills, "carry_a_voice"), policy=moves,
        says=f"Carry a Voice to a foe that shows a heavy blow or a guard, then as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


def _lifting(base: Kit) -> Kit:
    """Tornado in place of a ward, for a heavy blow from one of several foes: it stops them all."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = base.policy(sim, stat, mode)
        due = mode == "fight" and heavy(sim) and _crowd(sim)
        return [hit(sim, stat, "tornado"), *rest] if due else rest

    return replace(
        base, name="Tornado", skills=(*base.skills, "tornado"), policy=moves,
        says=f"Tornado for a heavy blow from one of several foes, then as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


KITS = (
    _with(_FROST, "blizzard", "Blizzard for a heavy blow or a crowd", _crowd, wards=True),
    _with(_BURNER, "scalding_steam", "Scalding Steam once a foe burns", _on_fire),
    _with(_LIFE, "shared_life", "Shared Life under 90 % HP on a foe that needs more than a hit", _wounded),
    _calling(_SONG),
    _with(_LIGHT, "peace_to_the_dead", "Peace to the Dead once a foe has fallen, or on one that needs more "
          "than a hit", _fallen),
    _with(_STONE, "wake_the_stone", "Wake the Stone for a heavy blow or a crowd", _crowd, wards=True),
    _lifting(_STORM),
    _with(_FLAME, "pillar_of_fire", "Pillar of Fire on a foe that needs more than a hit", _tough),
    _with(_MIND, "hidden_order", "Hidden Order on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_FLAME, "black_fire", "Black Fire on a foe that needs more than a hit", _tough),
)  # fmt: skip

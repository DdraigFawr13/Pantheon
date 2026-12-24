"""MF7.S3's plays for fights (D-216), each added to a kit that is here already and read against it.

Hidden Room, Spirit Helper and Host a Teacher work outside fights, and Marching Song's fight rule is an old
one, so they have no kit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation

from . import shadow, song
from .joined import _CUTS, _KNOT, _LIFE, _LIGHT, _MIND, _today

Policy = Callable[[Simulation, str, str], list[Move]]

_DEATH = _today("Death", "death", "grave_chill", "grave_shroud", "resolve")
_HIDDEN = next(k for k in shadow.KITS if k.name == "Hidden")
_SHADOW = next(k for k in shadow.KITS if k.name == "Your shadow")
_VERSES = next(k for k in song.KITS if k.name == "Verses that differ")


def _own(sim: Simulation, key: str) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.own.get(key) or 0


def _add(
    base: Kit, skill: str, says: str, moves: Policy, wards: bool = False, point: tuple[str, ...] = ()
) -> Kit:
    """The base kit with this skill's moves before its own, but never in the defense fight unless it wards."""

    def policy(sim: Simulation, stat: str, mode: str) -> list[Move]:
        new = moves(sim, stat, mode) if wards or mode != "defend" else []
        return [*new, *base.policy(sim, stat, mode)]

    return replace(
        base, name=f"{base.name.removesuffix(' today')} with {skill.replace('_', ' ')}",
        skills=(*base.skills, skill), policy=policy, says=f"{says}; else as {base.name}",
        today=False, path=True, against=base.name, without=base.name, point=point,
    )  # fmt: skip


def _mark(sim: Simulation, stat: str, mode: str) -> list[Move]:
    foe = first(sim)
    return [hit(sim, stat, "mark_with_light")] if foe.hits_left > 1 and not foe.own.get("glows") else []


def _unseen(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """On a foe that needs more than a hit, before its heavy blow or at once."""
    foe = first(sim)
    move = {"move": "flee", "stat": stat, "skill": "unseen_by_one", "target": foe.id}
    return [move] if foe.hits_left > 1 or heavy(sim) else []


def _harm(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return [guard(stat, "do_no_harm")] if mode == "defend" or heavy(sim) else []


def _mercy(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return [hit(sim, stat, "final_mercy")] if first(sim).hits_left == 1 else []


def _thought(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    foes = sim.state.fight.reachable
    foe = next((f for f in foes if f.intent == "heavy"), first(sim))
    ward = {**guard(stat, "move_by_thought"), "target": foe.id}
    return [ward] if mode == "defend" or (mode == "fight" and heavy(sim)) else []


def _finish(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return [guard(stat, "big_finish")] if mode == "defend" or heavy(sim) else []


def _luck(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return [guard(stat, "lend_luck")] if mode == "defend" or heavy(sim) or first(sim).hits_left > 1 else []


def _boil(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """On a bleeding foe that needs more than a hit, then a guard while it hurts itself. Never in the offense
    fight, where nobody guards and two heavy blows would down the character."""
    assert sim.state.fight is not None
    foe = first(sim)
    if mode != "fight":
        return []
    if (foe.own.get("boiling") or 0) >= sim.state.fight.exchange:
        return [guard(stat, "thick_blood")]
    return [hit(sim, stat, "boil_the_blood")] if foe.hits_left > 1 else []


KITS = (
    _add(_LIGHT, "mark_with_light", "Mark with Light on a foe that needs more than a hit", _mark),
    _add(_HIDDEN, "unseen_by_one", "Unseen by One on a foe that needs more than a hit", _unseen),
    _add(_SHADOW, "unseen_by_one", "Unseen by One on a foe that needs more than a hit", _unseen),
    _add(_LIFE, "do_no_harm", "Do No Harm for a heavy blow", _harm, wards=True, point=("defense", "sustain")),
    _add(_DEATH, "final_mercy", "Final Mercy on a foe with 1 hit left", _mercy, point=("sustain",)),
    _add(_MIND, "move_by_thought", "Move by Thought for a heavy blow", _thought, wards=True),
    _add(_VERSES, "big_finish", "Big Finish for a heavy blow", _finish, wards=True),
    _add(_KNOT, "lend_luck", "Lend Luck before a foe that needs more than a hit", _luck, wards=True),
    _add(_CUTS, "boil_the_blood", "Boil the Blood on a bleeding foe, then Thick Blood", _boil),
)

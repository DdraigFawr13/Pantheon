"""The last six joined skills of MF7 (S12, D-216), each beside a kit already here, as in `joined.py`."""

from __future__ import annotations

from dataclasses import replace

from kit_base import Kit, Move, first, heavy, hit, step

from pantheon.engine.magic import guarding
from pantheon.engine.own.adapted_s12 import AUTUMN, SEASONS, SPRING, SUMMER, WINTER
from pantheon.engine.timeline import Simulation

from .joined import _GROWTH, _HIDDEN, _IRON, _STONE, _crowd, _crowd_or_tough, _today, _with

_BEAST = _today("Beast", "beast", "rending_claws", "thick_hide", "vigor")


def _season(sim: Simulation, mode: str) -> str:
    """Winter for a heavy blow, autumn for a guard, spring when hurt; else summer first, and winter last."""
    fight, state = sim.state.fight, sim.state
    assert fight is not None
    wanted = [WINTER] if heavy(sim) else []
    wanted += [AUTUMN] if guarding(sim.rules.data, first(sim)) and fight.own.get("four_seasons") else []
    wanted += [SPRING] if state.wounds * 100 >= state.max_hp * 6 else []
    wanted += [WINTER, SPRING, SUMMER, AUTUMN] if mode == "defend" else [SUMMER, SPRING, AUTUMN, WINTER]
    return next(s for s in wanted if f"season_{s}" not in fight.own)


def _seasons(base: Kit) -> Kit:
    """Four Seasons on several foes, or one that needs more than a hit; then a season with each move."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        rest, own = base.policy(sim, stat, mode), sim.state.fight.own
        if "four_seasons" in own:
            up = own["four_seasons"] >= sim.state.fight.exchange
            if not up or all(f"season_{s}" in own for s in SEASONS):
                return rest
            named = {"choice": _season(sim, mode)}
            plain: list[Move] = [
                {"move": "attack", "stat": stat, "target": first(sim).id},
                {"move": "guard", "stat": stat},
            ]
            return [{**m, **named} for m in [*rest, *(plain[::-1] if mode == "defend" else plain)]]
        due = mode != "fight" or _crowd_or_tough(sim)
        return [step(sim, stat, "four_seasons") | {"choice": _season(sim, mode)}, *rest] if due else rest

    return replace(
        base, name="Four Seasons", skills=(*base.skills, "four_seasons"), policy=moves,
        says=f"Four Seasons on several foes or a tough one, and a season with each move; else as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


def _crows(base: Kit) -> Kit:
    """Circling Crows whenever none circle, on several foes or one that needs more than a hit."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        rest = base.policy(sim, stat, mode)
        up = sim.state.fight.own.get("circling_crows", -1) >= sim.state.fight.exchange
        due = not up and (mode == "offense" or (mode == "fight" and not heavy(sim) and _crowd_or_tough(sim)))
        return [hit(sim, stat, "circling_crows"), *rest] if due else rest

    return replace(
        base, name="Circling Crows", skills=(*base.skills, "circling_crows"), policy=moves,
        says=f"Circling Crows on several foes or a tough one, while none circle; else as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


KITS = (
    _with(_IRON, "rust_rain", "Rust Rain on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_STONE, "buried_in_sand", "Buried in Sand for a heavy blow or a crowd", _crowd, wards=True,
          point=("control",)),
    _with(_BEAST, "same_thought", "Same Thought on several foes, or one that needs more than a hit",
          _crowd_or_tough, wards=True),
    _seasons(_GROWTH),
    _crows(_BEAST),
    _with(_HIDDEN, "half_light", "Half Light on several foes, or one that needs more than a hit",
          _crowd_or_tough, wards=True),
)  # fmt: skip

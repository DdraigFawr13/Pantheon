"""The 15 weapon moves of MF7 (S4, D-216), each against the plain Common strike it was.

They are for `balance_adapted.py`. A strike takes the place of the plain one; a move comes before it. All
guard a heavy blow plainly."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, heavy, hit, title

from pantheon.engine.timeline import Simulation

PLAIN = "x_sellsword_weapon_master"  # A Common strike with no rule of its own, as all 15 were.


def _striking(skill: str, name: str) -> Kit:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        ward: list[Move] = [{"move": "guard", "stat": stat}]
        if mode == "defend":
            return ward
        opened = skill == "opening_blow" and sim.state.fight is not None and sim.state.fight.exchange > 1
        weakest = min(sim.state.fight.reachable, key=lambda f: f.hits_left) if sim.state.fight else None
        blow = hit(sim, stat, PLAIN if opened else skill)
        if skill == "cleave" and weakest is not None:
            blow["target"] = weakest.id
        return [*(ward if mode == "fight" and heavy(sim) else []), blow]

    skills = (skill,) if skill == PLAIN else (skill, PLAIN)
    return Kit(name, "iron", skills, moves, f"{name} over and over; plain guards", stat="vigor", aside=True)


def _overreached(sim: Simulation, stat: str) -> Move | None:
    """Give Ground's harder attack, on a foe that attacked last turn."""
    fight = sim.state.fight
    assert fight is not None
    due = next((f for f in fight.reachable if f.own.get("overreached") == fight.exchange - 1), None)
    return {**hit(sim, stat, PLAIN), "target": due.id} if due is not None else None


def _quiet(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return all(f.intent == "guard" for f in sim.state.fight.reachable)


def _stepping(skill: str, name: str, when: Callable[[Simulation], bool]) -> Kit:
    base = _BASE

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        rest = base.policy(sim, stat, mode)
        if mode == "fight" and skill == "give_ground" and (due := _overreached(sim, stat)):
            return [due]
        foe = next((f for f in sim.state.fight.reachable if f.intent == "heavy"), first(sim))
        aim = {"target": foe.id} if skill == "sidestep" else {}
        rushed = skill == "headlong_rush" and sim.state.fight.own.get(skill) == sim.state.fight.exchange - 1
        if rushed:
            return [hit(sim, stat, PLAIN)]
        due_now = mode == "defend" or (mode == "fight" and when(sim))
        return [{"move": "flee", "stat": stat, "skill": skill, **aim}, *rest] if due_now else rest

    return replace(base, name=name, skills=(skill, PLAIN), policy=moves, says=f"{name}, then a plain strike")


def _opens(sim: Simulation) -> bool:
    return sim.state.fight is not None and sim.state.fight.exchange == 1


_BASE = _striking(PLAIN, "Plain strike")
STRIKES = ("heavy_cut", "cleave", "aimed_shot", "shield_bash", "wild_swing", "pommel_strike", "palm_strike",
           "opening_blow", "side_by_side", "quick_knife")  # fmt: skip
MOVES = {"sidestep": heavy, "give_ground": heavy, "headlong_rush": _quiet, "rolling_fall": heavy,
         "take_the_high_ground": _opens}  # fmt: skip
KITS = tuple(
    replace(k, against=_BASE.name, aside=False)
    for k in (
        *(_striking(s, title(s)) for s in STRIKES),
        *(_stepping(s, title(s), when) for s, when in MOVES.items()),
    )
)
BASES = (_BASE,)

"""Binding's two paths: a knot that tightens, and an oath (MP3.S9, D-199)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.own import running
from pantheon.engine.own.binding import tied
from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]


def _held(sim: Simulation, count: str) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get(count, 0)


def _tied(sim: Simulation) -> bool:
    return first(sim) in tied(sim.state, sim.rules.data, running(sim.state, sim.rules.data)["knot"])


def _knots(sim: Simulation, stat: str) -> list[Move]:
    """Snap where it fells the foe and a plain hit would not, or a full knot; tie whoever is not tied."""
    fight, need, knot = sim.state.fight, first(sim).hits_left, _held(sim, "knot")
    assert fight is not None
    if _tied(sim):
        snaps = need > 1 and (1 + knot >= need or knot == 3)
        return [hit(sim, stat, "snap_the_knot")] if snaps else []
    if len(fight.standing) > 1:
        return [hit(sim, stat, "tie_together")]
    return [hit(sim, stat, "shared_skin")]


def _knot(sim: Simulation, stat: str, mode: str) -> list[Move]:
    ward = guard(stat, "tighten_the_knot")
    if mode == "defend":
        return [ward]
    return [
        *([ward] if mode == "fight" and heavy(sim) else []),
        *_knots(sim, stat),
        hit(sim, stat, "knotted_spite"),
    ]


def _swearing(sim: Simulation, stat: str, oath: str) -> list[Move]:
    """Swear at once, unless a hit wins the fight."""
    fight = sim.state.fight
    assert fight is not None
    if "sworn" in fight.own_words or sum(f.hits_left for f in fight.standing) < 2:
        return []
    return [{**guard(stat, "swear_an_oath"), "choice": oath}]


def _calls(sim: Simulation, stat: str) -> list[Move]:
    """Call the oath in where that fells the last foe and a plain hit would not."""
    fight, need = sim.state.fight, first(sim).hits_left
    assert fight is not None
    ends = len(fight.standing) == 1 and 1 < need <= 1 + _held(sim, "oath")
    return [hit(sim, stat, "call_in_the_oath")] if ends else []


def _oath(oath: str, attack: str = "knotted_spite", ward: str | None = "debt_ward") -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        warding = [guard(stat, ward)] if ward else []
        if mode == "defend":
            return [*_swearing(sim, stat, oath), *(warding or [{"move": "guard", "stat": stat}])]
        return [
            *_swearing(sim, stat, oath),
            *(warding if mode == "fight" and heavy(sim) else []),
            *_calls(sim, stat),
            hit(sim, stat, attack),
        ]

    return moves


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    ward = guard(stat, "tighten_the_knot")
    swear = _swearing(sim, stat, "one_foe")
    if mode == "defend":
        return [*swear, ward]
    return [
        *swear,
        *([ward] if mode == "fight" and heavy(sim) else []),
        *_knots(sim, stat),
        *_calls(sim, stat),
        hit(sim, stat, "knotted_spite"),
    ]


_KNOT = ("knotted_spite", "tie_together", "shared_skin", "tighten_the_knot", "snap_the_knot")
_OATH = ("knotted_spite", "debt_ward", "swear_an_oath", "call_in_the_oath")
_ALL = (*_KNOT, "swear_an_oath", "call_in_the_oath")
_SAYS = (
    "Swear to strike only one foe, then tie and snap as the knot's kit does, and Call In the Oath where it "
    "fells the last foe; Tighten the Knot for a heavy blow, else Hex Bolt"
)
KITS = (
    Kit("A knot that tightens", "binding", _KNOT, _knot,
        "Tie Together on two foes or Shared Pain on one, Snap the Knot where it fells the foe or at 3, "
        "else Hex Bolt; Tighten the Knot for a heavy blow", path=True),
    Kit("An oath: one foe", "binding", _OATH, _oath("one_foe"),
        "Swear to strike only one foe, Hex Bolt, Returned in Kind for a heavy blow, and Call In the Oath "
        "where it fells the last foe", path=True),
    Kit("An oath: never guard", "binding", _OATH, _oath("never_guard", ward=None),
        "Swear never to guard, Hex Bolt, and Call In the Oath where it fells the last foe", path=True),
    Kit("An oath: no mana", "binding", ("shared_skin", "swear_an_oath", "call_in_the_oath"),
        _oath("no_mana", "shared_skin", None),
        "Swear to use no mana, Shared Pain, and Call In the Oath where it fells the last foe; no guard",
        path=True),
    Kit("A knot and an oath", "binding", _ALL, _both, _SAYS, path=True),
    Kit("A knot and an oath, apart", "binding", _ALL, _both, _SAYS + "; the paths never meet",
        aside=True, apart="A knot and an oath"),
)  # fmt: skip

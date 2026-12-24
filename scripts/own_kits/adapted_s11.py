"""Set Them Off (MF7.S11, D-216) beside kits of two and of three affinities, whose attacks each leave a mark.

Each stands against the same kit without it. The attacks mark every foe, which is where it does
most: marks put on one foe a turn never paid here, as no foe of these fights has the hits left by then. All
guard a heavy blow with Mind's ward, as a stronger one wins these fights by itself. The other two
plays of the slice are Talents: `balance_talents.py`."""

from __future__ import annotations

from dataclasses import replace

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.own.adapted_s11 import left_on
from pantheon.engine.timeline import Simulation

_MARK = {  # What each leaves, the last three on every foe.
    "rime_dart": "chilled",
    "idle_hands": "disarmed",
    "harsh_noon": "blinded",
    "dream_cap": "confused",
}


def _marking(*attacks: str, name: str) -> Kit:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        ward = [guard(stat, "y_mind_blank")]
        if mode == "defend":
            return ward
        new = [a for a in attacks if not first(sim).conditions.get(_MARK[a], 0)]
        ward = ward if mode == "fight" and heavy(sim) else []
        return [*ward, *(hit(sim, stat, a) for a in (*new, *attacks))]

    return Kit(
        name, "mind", (*attacks, "y_mind_blank"), moves,
        "the attack whose mark its target has not got yet; Mind's ward for a heavy blow", aside=True,
    )  # fmt: skip


def _worth(sim: Simulation) -> int:
    """The hits that setting every mark off would do now, none counted past what fells a foe."""
    assert sim.state.fight is not None
    left = [(f, left_on(sim.state, sim.rules.data, f)) for f in sim.state.fight.reachable]
    return sum(min(len(marks.affinities), 3, f.hits_left) for f, marks in left)


def _setting_off(base: Kit, name: str) -> Kit:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = base.policy(sim, stat, mode)
        due = mode != "defend" and not (mode == "fight" and heavy(sim)) and _worth(sim) > 1
        return [hit(sim, stat, "set_them_off"), *rest] if due else rest

    return replace(
        base, name=name, skills=(*base.skills, "set_them_off"), policy=moves, aside=False, path=True,
        against=base.name, without=base.name,
        says=f"Set Them Off once it does 2 hits or more in all; else as {base.name}",
    )  # fmt: skip


_ALL_TWO = _marking("idle_hands", "harsh_noon", "rime_dart", name="Two marks everywhere")
_ALL_THREE = _marking("idle_hands", "harsh_noon", "dream_cap", "rime_dart", name="Three marks everywhere")
KITS = (
    *(
        k
        for base, n in ((_ALL_TWO, "two"), (_ALL_THREE, "three"))
        for k in (base, _setting_off(base, f"Set Them Off, {n} affinities"))
    ),
)

"""Spirit's two paths: spirits that ask, and out of your body (MP3.S10, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _asks(sim: Simulation) -> str | None:
    assert sim.state.fight is not None
    return sim.state.fight.own_words.get("asks")


def _out(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return "out" in sim.state.fight.own


def _hurt(sim: Simulation, percent: int) -> bool:
    return sim.state.hp * 100 < sim.state.max_hp * percent


def _attacks(sim: Simulation, stat: str) -> list[Move]:
    """Ghost Touch; a plain attack for the Midwife while hurt, unless Ghost Touch grants her wish too."""
    plain = {"move": "attack", "stat": stat, "target": first(sim).id}
    bare = _asks(sim) == "midwife" and not _out(sim) and _hurt(sim, 92)
    return [plain] if bare else [hit(sim, stat, "y_ghost_touch")]


def _wishes(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The circle first, Grant Every Wish for a heavy blow, and else an attack."""
    if not _asks(sim):
        return [guard(stat, "spirit_circle")]
    every, plain = guard(stat, "grant_every_wish"), {"move": "guard", "stat": stat}
    if mode == "defend":
        return [every, plain]
    ward = [every, plain] if mode == "fight" and heavy(sim) else []
    return [*ward, *_attacks(sim, stat)]


def _body(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Step out before a foe that needs more than a hit, and back in from under a heavy blow."""
    back, plain, leave = (
        guard(stat, "snap_back"),
        {"move": "guard", "stat": stat},
        guard(stat, "leave_your_body"),
    )
    if mode == "defend":
        return [back, leave, plain]
    ward = [back, leave, plain] if mode == "fight" and heavy(sim) else []
    step = [leave] if first(sim).hits_left > 1 and not _out(sim) else []
    return [*ward, *step, hit(sim, stat, "y_ghost_touch")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The circle, then out of the body before a foe that needs more than a hit; Snap Back or Grant Every Wish
    for a heavy blow."""
    if not _asks(sim):
        return [guard(stat, "spirit_circle")]
    back, every = guard(stat, "snap_back"), guard(stat, "grant_every_wish")
    leave, plain = guard(stat, "leave_your_body"), {"move": "guard", "stat": stat}
    wards = [back, every, leave, plain]
    if mode == "defend":
        return wards
    ward = wards if mode == "fight" and heavy(sim) else []
    step = [leave] if first(sim).hits_left > 1 and not _out(sim) else []
    return [*ward, *step, *_attacks(sim, stat)]


_WISHES = ("y_ghost_touch", "spirit_circle", "grant_every_wish")
_BODY = ("y_ghost_touch", "leave_your_body", "snap_back")
_ALL = (*_WISHES, "leave_your_body", "snap_back")
_SAYS = (
    "Spirit Circle once, Leave Your Body before a foe that needs more than a hit, Snap Back or Grant Every "
    "Wish for a heavy blow, and Ghost Touch"
)
KITS = (
    Kit("Spirits that ask", "spirit", _WISHES, _wishes,
        "Spirit Circle once, Grant Every Wish or a plain guard for a heavy blow, a plain attack while hurt "
        "when the Midwife asks, and Ghost Touch", stat="resolve", path=True),
    Kit("Out of your body", "spirit", _BODY, _body,
        "Leave Your Body before a foe that needs more than a hit, Snap Back or a guard for a heavy blow, and "
        "Ghost Touch", stat="resolve", path=True),
    Kit("Spirits, out of your body", "spirit", _ALL, _both, _SAYS, stat="resolve", path=True),
    Kit("Spirits, out of your body, apart", "spirit", _ALL, _both, _SAYS + "; the paths never meet",
        stat="resolve", aside=True, apart="Spirits, out of your body"),
)  # fmt: skip

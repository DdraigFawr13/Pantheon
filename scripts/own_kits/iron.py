"""Iron's two paths: metal you forge, and a magnet (MP3.S5, D-199)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _metal(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get("metal", 0)


def _forge(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Forge an edge from 2 metal on a foe that stays up, and armour for a heavy blow."""
    armour, plain = guard(stat, "forge_armour"), {"move": "guard", "stat": stat}
    if mode == "defend":
        return [armour if _metal(sim) else plain]
    dodge = [armour if _metal(sim) else plain] if mode == "fight" and heavy(sim) else []
    edge = [hit(sim, stat, "forge_blade")] if _metal(sim) >= 2 else []
    return [*dodge, *edge, hit(sim, stat, "tempered_edge")]


def _magnet(*wards: str) -> Callable[[Simulation, str, str], list[Move]]:
    """Pull In over and over; for a heavy blow the first of these guards that is ready, or a plain one."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        guards = [*(guard(stat, w) for w in wards), {"move": "guard", "stat": stat}]
        pull = hit(sim, stat, "pull_in")
        if mode == "defend":
            return guards if any(f.own.get("magnet") for f in sim.state.fight.standing) else [pull]
        return [*(guards if mode == "fight" and heavy(sim) else []), pull]

    return moves


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Pull In, which hammers twice, an edge from 3 metal on a foe that stays up, and armour or a push for a
    heavy blow."""
    push, armour = guard(stat, "push_away"), guard(stat, "forge_armour")
    plain = {"move": "guard", "stat": stat}
    if mode == "defend":
        return [armour if _metal(sim) else plain]
    dodge = [push, armour, plain] if mode == "fight" and heavy(sim) else []
    edge = [hit(sim, stat, "forge_blade")] if _metal(sim) >= 3 and first(sim).hits_left != 2 else []
    return [*dodge, *edge, hit(sim, stat, "pull_in")]


_SKILLS = ("forge_blade", "forge_armour", "pull_in", "push_away")
_SAYS = (
    "Pull In, Forge Blade from 3 metal on a foe it would not finish, and Push Away or else Forge Armour for "
    "a heavy blow"
)
KITS = (
    Kit("Metal you forge", "iron", ("tempered_edge", "forge_blade", "forge_armour"), _forge,
        "Tempered Edge, Forge Blade from 2 metal, and Forge Armour for a heavy blow", stat="vigor",
        path=True),
    Kit("A magnet", "iron", ("pull_in", "push_away", "iron_skin"), _magnet("push_away", "iron_skin"),
        "Pull In over and over, and Push Away or else Iron Skin for a heavy blow", stat="vigor", path=True),
    Kit("A magnet, alone", "iron", ("pull_in", "push_away"), _magnet("push_away"),
        "Pull In over and over, and Push Away or a plain guard for a heavy blow", stat="vigor", path=True),
    Kit("Metal and a magnet", "iron", _SKILLS, _both, _SAYS, stat="vigor", path=True),
    Kit("Metal and a magnet, apart", "iron", _SKILLS, _both, _SAYS + "; the paths never meet",
        stat="vigor", aside=True, apart="Metal and a magnet"),
)  # fmt: skip

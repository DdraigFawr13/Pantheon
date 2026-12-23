"""Blood's two paths: a debt, and on the edge (MP3.S8, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _under(sim: Simulation, percent: int) -> bool:
    return sim.state.hp * 100 < sim.state.max_hp * percent


def _bleeds(sim: Simulation) -> bool:
    return first(sim).conditions.get("bleeding", 0) > 0


def _collects(sim: Simulation, stat: str) -> list[Move]:
    """Collect Debt from a foe that pays all of it, or one the hit fells, who pays half at worst."""
    fight = sim.state.fight
    assert fight is not None
    pays = _bleeds(sim) or first(sim).hits_left == 1 or ("cut_deep" in sim.state.skills and _under(sim, 50))
    return [hit(sim, stat, "collect_debt")] if fight.own.get("debt", 0) and pays else []


def _debt(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Blood Debt for a heavy blow, when it is ready, else Thick Blood; it is collected while a foe bleeds."""
    wards = [*([] if _under(sim, 40) else [guard(stat, "blood_debt")]), guard(stat, "thick_blood")]
    if mode == "defend":
        return wards[-1:]
    return [
        *(wards if mode == "fight" and heavy(sim) else []),
        *_collects(sim, stat),
        hit(sim, stat, "paper_cuts"),
    ]


def _cuts(sim: Simulation, stat: str) -> list[Move]:
    """Cut Deep where it fells the foe and Bleeding Cuts would not: on two hits, or on three on the edge."""
    need, edge, bleeds = first(sim).hits_left, _under(sim, 50), _bleeds(sim)
    deep = need > 2 if edge else need == 2 and not bleeds
    return [hit(sim, stat, "cut_deep")] if deep and not _under(sim, 10) else []


def _plain(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The same skills with no path: Bleeding Cuts, and Thick Blood for a heavy blow."""
    ward = guard(stat, "thick_blood")
    if mode == "defend":
        return [ward]
    return [*([ward] if mode == "fight" and heavy(sim) else []), hit(sim, stat, "paper_cuts")]


def _edge(sim: Simulation, stat: str, mode: str) -> list[Move]:
    wards = [*([guard(stat, "hold_the_edge")] if _under(sim, 40) else []), guard(stat, "thick_blood")]
    if mode == "defend":
        return wards
    ward = wards if mode == "fight" and heavy(sim) else []
    return [*ward, *_cuts(sim, stat), hit(sim, stat, "paper_cuts")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return _edge(sim, stat, mode)
    first_ward = "hold_the_edge" if _under(sim, 40) else "blood_debt"
    ward = [guard(stat, first_ward), guard(stat, "thick_blood")] if mode == "fight" and heavy(sim) else []
    return [*ward, *_collects(sim, stat), *_cuts(sim, stat), hit(sim, stat, "paper_cuts")]


_DEBT = ("paper_cuts", "thick_blood", "blood_debt", "collect_debt")
_EDGE = ("paper_cuts", "thick_blood", "cut_deep", "hold_the_edge")
_ALL = (*_DEBT, "cut_deep", "hold_the_edge")
_SAYS = (
    "Collect Debt from a bleeding foe, one that a hit fells, or under half HP; Cut Deep where it fells the "
    "foe; else Bleeding Cuts; for a heavy blow Hold the Edge under 40 % HP or Blood Debt over it, else Thick "
    "Blood"
)
_BASE = "Bleeding Cuts with Thick Blood"
KITS = (
    # Bleeding Cuts beats Blood Lash by itself, so what a path adds is read against it.
    Kit(_BASE, "blood", ("paper_cuts", "thick_blood"), _plain,
        "Bleeding Cuts, and Thick Blood for a heavy blow; no path", stat="vigor", aside=True),
    Kit("A debt", "blood", _DEBT, _debt,
        "Blood Debt over 40 % HP or else Thick Blood for a heavy blow, Collect Debt from a bleeding foe or "
        "one that a hit fells, and Bleeding Cuts", stat="vigor", path=True, against=_BASE),
    Kit("On the edge", "blood", _EDGE, _edge,
        "Cut Deep where it fells the foe and Bleeding Cuts would not, else Bleeding Cuts; for a heavy blow "
        "Hold the Edge under 40 % HP, else Thick Blood", stat="vigor", path=True, against=_BASE),
    Kit("A debt, on the edge", "blood", _ALL, _both, _SAYS, stat="vigor", path=True, against=_BASE),
    Kit("A debt, on the edge, apart", "blood", _ALL, _both, _SAYS + "; the paths never meet",
        stat="vigor", aside=True, apart="A debt, on the edge"),
)  # fmt: skip

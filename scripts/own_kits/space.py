"""Space's two paths: portals, and near and far (MP3.S10, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _pull(sim: Simulation, stat: str) -> list[Move]:
    """Pull Near on the foe that is far, if one is."""
    far = next((f for f in _fight(sim).standing if f.far), None)
    return [{"move": "attack", "stat": stat, "target": far.id, "skill": "pull_near"}] if far else []


def _portals(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """A portal first against a foe that needs more than a hit, then Step Through; Rend between."""
    held, need = _fight(sim).counts.get("portal", 0), first(sim).hits_left
    opened = guard(stat, "open_a_portal")
    if mode == "defend":
        return [opened]
    step = [hit(sim, stat, "step_through")] if held and (need > 1 or heavy(sim)) else []
    ward = [opened] if (not held and need > 1) or (mode == "fight" and heavy(sim) and not held) else []
    return [*step, *ward, hit(sim, stat, "rend")]


def _far(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Push Far for a heavy blow or a foe that needs more than a hit, Pull Near on it once it is the last or
    shows a heavy blow, Rend on the others."""
    push, plain = guard(stat, "push_far"), {"move": "guard", "stat": stat}
    fight = _fight(sim)
    if mode == "defend":
        return [push, plain]
    if not fight.reachable:
        return [*_pull(sim, stat), plain]
    big = [hit(sim, stat, "pull_near")] if first(sim).hits_left > 1 else []
    ward = [push, plain] if mode == "fight" and heavy(sim) else []
    need = [push] if first(sim).hits_left > 2 else []
    return [*ward, *need, *big, hit(sim, stat, "rend")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = _fight(sim)
    if mode == "defend":
        return [guard(stat, "push_far"), guard(stat, "open_a_portal")]
    if not fight.reachable:
        return [*_pull(sim, stat), guard(stat, "open_a_portal")]
    ward = [guard(stat, "push_far")] if mode == "fight" and heavy(sim) else []
    return [*ward, *_portals(sim, stat, mode)]


_PORTALS = ("rend", "open_a_portal", "step_through")
_FAR = ("rend", "push_far", "pull_near")
_ALL = (*_PORTALS, "push_far", "pull_near")
_SAYS = "Push Far for a heavy blow, Pull Near once the far foe is the last, and else as Portals"
# Both paths only keep blows away; HP that is never lost is what the sustain column counts.
KITS = (
    Kit("Portals", "space", _PORTALS, _portals,
        "Open a Portal before a foe that needs more than a hit or for a heavy blow, then Step Through, and "
        "Rend", stat="agility", path=True),
    Kit("Near and far", "space", _FAR, _far,
        "Push Far or a plain guard for a heavy blow, Push Far on a foe with three hits or more, Pull Near on "
        "a far foe once no other is near and on any that needs more than a hit, and Rend",
        stat="agility", path=True),
    Kit("Portals, near and far", "space", _ALL, _both, _SAYS, stat="agility", path=True,
        point=("defense", "sustain")),
    Kit("Portals, near and far, apart", "space", _ALL, _both, _SAYS + "; the paths never meet",
        stat="agility", aside=True, apart="Portals, near and far"),
)  # fmt: skip

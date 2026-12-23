"""Light's two paths: what the light shows, and coloured light (MP3.S7, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _shown(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Reveal Weakness on several foes, Glare on one; Reveal Attack for a heavy blow, or a plain guard."""
    fight = sim.state.fight
    assert fight is not None
    see = [guard(stat, "reveal_attack"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return see
    found = see if mode == "fight" and heavy(sim) else []
    bare = [f for f in fight.reachable if not f.own.get("weak_spot")]
    crowd = [hit(sim, stat, "reveal_weakness")] if len(bare) > 1 else []
    return [*found, *crowd, hit(sim, stat, "glare")]


def _ready(sim: Simulation) -> bool:
    """The last skill was one of another affinity, so a Light hit takes its colour."""
    assert sim.state.fight is not None
    return sim.state.fight.own_words.get("last_skill", "none") not in ("none", "light")


def _coloured(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Cinder Shot, then a Light hit in its colour, turn about; White Light for a heavy blow."""
    white = [guard(stat, "white_light"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return white
    found = white if mode == "fight" and heavy(sim) else []
    if not _ready(sim):
        return [*found, hit(sim, stat, "cinder_shot")]
    more = [hit(sim, stat, "every_colour")] if first(sim).hits_left > 2 else []
    return [*found, *more, hit(sim, stat, "glare")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """As Coloured light, with Reveal Weakness on several foes, and Reveal Attack or White Light."""
    fight = sim.state.fight
    assert fight is not None
    wards = [guard(stat, "reveal_attack"), guard(stat, "white_light"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return wards
    found = wards if mode == "fight" and heavy(sim) else []
    bare = [f for f in fight.reachable if not f.own.get("weak_spot")]
    crowd = [hit(sim, stat, "reveal_weakness")] if len(bare) > 1 else []
    return [*found, *crowd, *_coloured(sim, stat, "offense")]


_ALL = ("glare", "cinder_shot", "reveal_weakness", "reveal_attack", "every_colour", "white_light")
_SAYS = (
    "Reveal Weakness on several foes, else Cinder Shot and then Every Colour or Glare in its colour, and "
    "Reveal Attack or White Light for a heavy blow"
)
KITS = (
    Kit("What the light shows", "light", ("glare", "reveal_weakness", "reveal_attack"), _shown,
        "Reveal Weakness on several foes, Glare on one, and Reveal Attack or a plain guard for a heavy blow",
        stat="resolve", path=True),
    Kit("Coloured light", "light", ("glare", "cinder_shot", "every_colour", "white_light"), _coloured,
        "Cinder Shot, then Every Colour on a foe with three hits or more, or Glare, and White Light for a "
        "heavy blow", stat="resolve", path=True),
    Kit("Light, shown and coloured", "light", _ALL, _both, _SAYS, stat="resolve", path=True),
    Kit("Light, shown and coloured, apart", "light", _ALL, _both, _SAYS + "; the paths never meet",
        stat="resolve", aside=True, apart="Light, shown and coloured"),
)  # fmt: skip

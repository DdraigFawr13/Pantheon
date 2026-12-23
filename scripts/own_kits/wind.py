"""Wind's second path, alone and with momentum (MP3.S2, D-199). `balance_kits.py` has Momentum."""

from __future__ import annotations

from kit_base import Kit, Move, first, heavy, hit, step

from pantheon.engine.timeline import Simulation


def _carrying(sim: Simulation) -> bool:
    return sim.state.fight is not None and bool(sim.state.fight.own_words.get("caught"))


def _on_the_wind(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Set down whatever is carried; gather it all up from under a heavy blow."""
    catch = step(sim, stat, "wind_catch")
    if mode == "defend":
        return [catch]
    dodge = [catch] if mode == "fight" and heavy(sim) else []
    drop = [hit(sim, stat, "wind_drop")] if _carrying(sim) else []
    return [*dodge, *drop, hit(sim, stat, "hard_gust")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """At full speed the marks go on every foe; else Dive Strike to finish, and Wind Drop on a lone one."""
    fight = sim.state.fight
    assert fight is not None
    catch = step(sim, stat, "wind_catch")
    if mode == "defend":
        return [catch]
    speed, need = fight.counts.get("momentum", 0), first(sim).hits_left
    found = [catch] if mode == "fight" and heavy(sim) else []
    if _carrying(sim) and (speed >= 3 or len(fight.reachable) == 1 or need <= 2):
        found.append(hit(sim, stat, "wind_drop"))
    if speed and speed + 1 >= need:
        found.append(hit(sim, stat, "stoop"))
    return [*found, hit(sim, stat, "hard_gust")]


_SKILLS = ("hard_gust", "stoop", "wind_catch", "wind_drop")
_SAYS = (
    "Wind Drop at 3 momentum or on a lone foe, Dive Strike to finish, Wind Catch for a heavy blow, and Shove"
)
KITS = (
    Kit("On the wind", "wind", ("hard_gust", "wind_catch", "wind_drop"), _on_the_wind,
        "Wind Drop whenever the wind carries something, Wind Catch for a heavy blow, and Shove",
        stat="agility", path=True),
    Kit("On the wind, at speed", "wind", _SKILLS, _both, _SAYS, stat="agility", path=True),
    Kit("On the wind, at speed, apart", "wind", _SKILLS, _both, _SAYS + "; the paths never meet",
        stat="agility", aside=True, apart="On the wind, at speed"),
)  # fmt: skip

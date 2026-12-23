"""Flame's two paths: a fire you feed, and embers (MP3.S5, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _sow(sim: Simulation, stat: str) -> list[Move]:
    """Scatter Embers in a crowd whose others have none yet."""
    assert sim.state.fight is not None
    others = sim.state.fight.reachable[1:]
    bare = len(others) >= 2 and not any(f.own.get("embers") for f in others)
    return [hit(sim, stat, "scatter_embers")] if bare else []


def _hurt(sim: Simulation, percent: int) -> bool:
    return sim.state.hp * 100 < sim.state.max_hp * percent


def _fire(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Feed it with Cinder Shot; let it go once that finishes the foe, or while it burns someone hurt."""
    fight = sim.state.fight
    assert fight is not None
    heat, need = fight.counts.get("heat", 0), first(sim).hits_left
    mantle, burst = guard(stat, "ember_mantle"), hit(sim, stat, "heat_burst")
    if mode == "defend":
        return [mantle]
    dodge = [mantle] if mode == "fight" and heavy(sim) else []
    spend = heat >= 2 and (need == 2 or _hurt(sim, 25))
    return [*dodge, *([burst] if spend else []), hit(sim, stat, "cinder_shot")]


def _furnace(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The older pair under the new rule: Build Heat for a heavy blow, Release Heat to finish."""
    fight = sim.state.fight
    assert fight is not None
    heat, need = fight.counts.get("heat", 0), first(sim).hits_left
    build = guard(stat, "bank_the_fire")
    if mode == "defend":
        return [build]
    dodge = [build] if mode == "fight" and heavy(sim) else []
    spend = [hit(sim, stat, "vent")] if heat and 1 < need <= 1 + heat else []
    return [*dodge, *spend, hit(sim, stat, "cinder_shot")]


def _embers(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Scatter them in a crowd, Cinder Shot otherwise, and wake them once they finish a foe."""
    fight = sim.state.fight
    assert fight is not None
    mantle, foe = guard(stat, "ember_mantle"), first(sim)
    if mode == "defend":
        return [mantle]
    dodge = [mantle] if mode == "fight" and heavy(sim) else []
    glowing, all_told = foe.own.get("embers", 0), sum(f.own.get("embers", 0) for f in fight.reachable)
    wake = (glowing and 1 + glowing >= foe.hits_left > 1) or all_told - glowing >= 2
    return [
        *dodge,
        *([hit(sim, stat, "wake_the_embers")] if wake else []),
        *_sow(sim, stat),
        hit(sim, stat, "cinder_shot"),
    ]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Build Heat for a heavy blow; the wild fire wakes the embers, and Wake the Embers finishes a foe."""
    fight = sim.state.fight
    assert fight is not None
    build, foe = guard(stat, "bank_the_fire"), first(sim)
    if mode == "defend":
        return [build]
    dodge = [build] if mode == "fight" and heavy(sim) else []
    glowing = foe.own.get("embers", 0)
    wake = glowing and 1 + glowing >= foe.hits_left > 1
    return [
        *dodge,
        *([hit(sim, stat, "wake_the_embers")] if wake else []),
        *_sow(sim, stat),
        hit(sim, stat, "cinder_shot"),
    ]


_SKILLS = ("cinder_shot", "bank_the_fire", "scatter_embers", "wake_the_embers")
_SAYS = (
    "Build Heat for a heavy blow, Wake the Embers once it finishes the foe, Scatter Embers once in a crowd, "
    "Cinder Shot otherwise"
)
KITS = (
    Kit("A fire you feed", "flame", ("cinder_shot", "ember_mantle", "heat_burst"), _fire,
        "Cinder Shot, Heat Burst on a foe with two hits left or under 25 % HP, and Ember Mantle for a heavy "
        "blow", path=True),
    Kit("A fire you feed, Common", "flame", ("cinder_shot", "bank_the_fire", "vent"), _furnace,
        "Cinder Shot, Release Heat once it finishes the foe, and Build Heat for a heavy blow", path=True),
    Kit("Embers", "flame", ("cinder_shot", "ember_mantle", "scatter_embers", "wake_the_embers"), _embers,
        "Scatter Embers once in a crowd, Cinder Shot otherwise, Wake the Embers once it finishes the foe or "
        "two glow in others, and Ember Mantle for a heavy blow", path=True),
    Kit("A fire and embers", "flame", _SKILLS, _both, _SAYS, path=True),
    Kit("A fire and embers, apart", "flame", _SKILLS, _both, _SAYS + "; the paths never meet",
        aside=True, apart="A fire and embers"),
)  # fmt: skip

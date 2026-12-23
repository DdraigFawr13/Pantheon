"""Death's two paths: last breaths, and the hour (MP3.S8, D-199)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]


def _breaths(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get("breath", 0)


def _hurt(sim: Simulation, percent: int) -> bool:
    return sim.state.hp * 100 < sim.state.max_hp * percent


def _exhales(sim: Simulation, stat: str) -> list[Move]:
    """Exhale once it finishes a foe that needs more than a hit, or with three held."""
    held, need = _breaths(sim), first(sim).hits_left
    return [hit(sim, stat, "exhale")] if held and need > 1 and (1 + held >= need or held >= 3) else []


def _breath(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Dying Breath, and Exhale; for a heavy blow Inhale with two breaths while hurt, else Grave Shroud."""
    inhale = [guard(stat, "inhale")] if _breaths(sim) >= 2 and _hurt(sim, 80) else []
    wards, wither = [*inhale, guard(stat, "grave_shroud")], hit(sim, stat, "dying_breath")
    if mode == "defend":
        return wards
    return [*(wards if mode == "fight" and heavy(sim) else []), *_exhales(sim, stat), wither]


def _hours(sim: Simulation, stat: str) -> list[Move]:
    """The hour on a foe that needs more than two hits, then Hasten the Hour on it."""
    foe = first(sim)
    if "hour" in foe.own:
        return [hit(sim, stat, "hasten_the_hour")]
    return [hit(sim, stat, "set_the_hour")] if foe.hits_left > 2 else []


def _hour(sim: Simulation, stat: str, mode: str) -> list[Move]:
    shroud = guard(stat, "grave_shroud")
    if mode == "defend":
        return [shroud]
    ward = [shroud] if mode == "fight" and heavy(sim) else []
    return [*ward, *_hours(sim, stat), hit(sim, stat, "grave_chill")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Exhale when it pays, else the hour, else Dying Breath; as Last breaths while in danger."""
    if mode == "defend" or (mode == "fight" and heavy(sim)):
        return _breath(sim, stat, mode)
    return [*_exhales(sim, stat), *_hours(sim, stat), hit(sim, stat, "dying_breath")]


def _with_corpse(policy: Policy, burst: bool = False) -> Policy:
    """Raise the Dead whenever a foe has fallen and no corpse stands, then the policy. With `burst` the corpse
    is thrown at once while two foes are left."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        up = fight.body is not None
        throw = [hit(sim, stat, "corpse_burst")] if burst and up and len(fight.reachable) > 1 else []
        return [*([] if up else [guard(stat, "raise_the_dead")]), *throw, *policy(sim, stat, mode)]

    return moves


_BREATH = ("dying_breath", "inhale", "exhale", "grave_shroud")
_HOUR = ("grave_chill", "grave_shroud", "set_the_hour", "hasten_the_hour")
_ALL = (*_BREATH, "set_the_hour", "hasten_the_hour")
_SAYS = (
    "Exhale once it finishes the foe or three are held, Set the Hour on a foe that needs more than two "
    "hits and Hasten the Hour on it, else Dying Breath; for a heavy blow as Last breaths"
)
KITS = (
    Kit("Last breaths", "death", _BREATH, _breath,
        "Exhale once it finishes the foe or three are held, else Dying Breath; for a heavy blow Inhale with "
        "two breaths or more under 80 % HP, else Grave Shroud", stat="resolve", path=True),
    Kit("The hour", "death", _HOUR, _hour,
        "Set the Hour on a foe that needs more than two hits, Hasten the Hour on it, else Grave Chill; Grave "
        "Shroud for a heavy blow", stat="resolve", path=True),
    Kit("Last breaths and the hour", "death", _ALL, _both, _SAYS, stat="resolve", path=True),
    Kit("Last breaths and the hour, apart", "death", _ALL, _both, _SAYS + "; the paths never meet",
        stat="resolve", aside=True, apart="Last breaths and the hour"),
    # With MP2.S11's risen corpse: it needs a fallen foe, so these are read against four minions too.
    Kit("Last breaths with a corpse", "death", (*_BREATH, "raise_the_dead"), _with_corpse(_breath),
        "Raise the Dead once a foe has fallen, then as Last breaths",
        stat="resolve", path=True, crowd=True),
    Kit("Last breaths with a burst", "death", (*_BREATH, "raise_the_dead", "corpse_burst"),
        _with_corpse(_breath, burst=True),
        "Raise the Dead once a foe has fallen, Corpse Burst with it while two foes are left, then as Last "
        "breaths", stat="resolve", path=True, crowd=True),
)  # fmt: skip

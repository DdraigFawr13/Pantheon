"""Sand's paths: foes that sink as they attack, and foes worn down for good (MF15.S5, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.magic import guarding
from pantheon.engine.own.sand import PARTS, sunk
from pantheon.engine.state import Fight, Foe
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _plain(stat: str) -> Move:
    return {"move": "guard", "stat": stat}


def _step(sim: Simulation, stat: str) -> Move:
    """Behind the foe with the least left, so that the others can't reach the character next turn."""
    weakest = min(_fight(sim).reachable, key=lambda f: f.hits_left, default=first(sim))
    return {"move": "flee", "stat": stat, "skill": "shifting_step", "target": weakest.id}


def _drag(sim: Simulation, stat: str, least: int) -> list[Move]:
    """On the foe it takes the most from, if that is more than a plain attack."""
    foe = max(_fight(sim).reachable, key=lambda f: min(sunk(f) + 1, f.hits_left), default=first(sim))
    worth = sunk(foe) >= least and foe.hits_left > 1
    return [{**hit(sim, stat, "drag_down"), "target": foe.id}] if worth else []


def _scour(sim: Simulation, stat: str) -> Move:
    """The guard while the foe hides behind one, then its weapon, then its footing."""
    foe = first(sim)
    left = [c for c, p in zip(("block", "weapon", "footing"), PARTS, strict=True) if not foe.own.get(p)]
    shut = guarding(sim.rules.data, foe)
    choice = next((c for c in left if shut or c != "block"), left[0] if left else "block")
    return {**hit(sim, stat, "scour"), "choice": choice}


def _gone(foe: Foe) -> int:
    return sum(bool(foe.own.get(p)) for p in PARTS)


def _play(paths: str, rare: bool = True, least: int = 1) -> Policy:
    """`s` for Sinking, `w` for Worn Away; `rare`: with their Uncommon skills; `least` steps to drag at."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        cloak, quick = guard(stat, "dust_cloak"), guard(stat, "quicksand")
        wards = [*([_step(sim, stat)] if "w" in paths else []), *([quick] if "s" in paths else []), cloak]
        if mode == "defend":
            return [*wards, _plain(stat)]
        foe, found = first(sim), [*wards, _plain(stat)] if mode == "fight" and heavy(sim) else []
        if "w" in paths and rare and _gone(foe) and foe.hits_left > 2:
            found.append(hit(sim, stat, "grind_down"))
        if "s" in paths:
            found += _drag(sim, stat, least)
            found += [hit(sim, stat, "sinkhole")] if rare and len(_fight(sim).reachable) > 1 else []
        if "w" in paths and _gone(foe) < len(PARTS):
            found.append(_scour(sim, stat))
        return [*found, hit(sim, stat, "sand_spray")]

    return moves


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    cloak, spray = guard(stat, "dust_cloak"), hit(sim, stat, "sand_spray")
    if mode == "defend":
        return [cloak]
    return [*([cloak] if mode == "fight" and heavy(sim) else []), spray]


def _with(skill: str) -> Policy:
    """One more skill whenever it is ready and has something to do, then as Sand today."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe, fight = _today(sim, stat, mode), first(sim), _fight(sim)
        many, tough = len(fight.reachable) > 1, foe.hits_left > 1
        if skill in ("storm_of_grit", "desert_floor", "body_of_sand"):
            return [guard(stat, skill), *found] if mode == "defend" or heavy(sim) else found
        if skill == "shifting_step":
            return [_step(sim, stat), *found] if mode == "defend" or heavy(sim) else found
        if skill == "bite_from_below":
            return [hit(sim, stat, skill), *found]  # It slips the heavy blow too.
        when = {
            "grit_strike": not foe.own.get("grit") and tough,
            "sandblast": many or guarding(sim.rules.data, foe),
            "whirling_sand": not fight.own.get("whirl_last", 0) > fight.exchange and (many or tough),
            "swallow_a_weapon": tough and not guarding(sim.rules.data, foe),
        }.get(skill, many)
        attack = [hit(sim, stat, skill)] if when and mode != "defend" else []
        if skill == "swallow_a_weapon":  # Before any heavy blow, so that it is weaker already.
            return [*attack, *found]
        return [*found[:-1], *attack, found[-1]] if mode != "defend" else found

    return moves


def _sinks_with(skill: str) -> Policy:
    """The same for a joined skill that needs foes to sink: as `Sinking, Common`."""
    base = _play("s", rare=False)

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe = base(sim, stat, mode), first(sim)
        if skill == "wet_sand":
            return [guard(stat, skill), *found] if mode == "defend" or heavy(sim) else found
        lies = foe.conditions.get("buried", 0) > 0 and foe.hits_left > 1
        return [hit(sim, stat, skill), *found] if lies and mode != "defend" else found

    return moves


_PLAIN = ("sand_spray", "dust_cloak")
_SINKS, _WEARS = ("quicksand", "drag_down", "sinkhole"), ("scour", "shifting_step", "grind_down")


def _path(name: str, skills: tuple[str, ...], moves: Policy, says: str, point: tuple[str, ...] = ()) -> Kit:
    return Kit(name, "sand", (*_PLAIN, *skills), moves, says, stat="agility", path=True, point=point)


def _one(name: str, skill: str, says: str) -> Kit:
    return Kit(name, "sand", (*_PLAIN, skill), _with(skill), f"{says}, then as Sand today",
               stat="agility", aside=True)  # fmt: skip


def _joined(name: str, skill: str, says: str, point: tuple[str, ...] = ()) -> Kit:
    return Kit(name, "sand", (*_PLAIN, skill), _with(skill), f"{says}, then as Sand today",
               without="Sand today", stat="agility", path=True, point=point)  # fmt: skip


_QUICK = "Quicksand for a heavy blow"
_STEP = "Shifting Step or else Dust Cloak for a heavy blow"
_BOTH = "Shifting Step or else Quicksand for a heavy blow, Drag Down on a foe that sank, and Scour"
KITS: tuple[Kit, ...] = (
    Kit("Sand today", "sand", _PLAIN, _today, "Sand Spray over and over, and Dust Cloak for a heavy blow",
        stat="agility", today=True),
    _path("Sinking", _SINKS, _play("s"),
          f"{_QUICK}, Drag Down on any foe that sank, and Sinkhole into a crowd", ("control",)),
    _path("Sinking, Common", _SINKS[:2], _play("s", rare=False),
          f"{_QUICK}, and Drag Down on any foe that sank", ("control",)),
    Kit("Sinking, never drags", "sand", (*_PLAIN, *_SINKS[:2]), _play("s", rare=False, least=9),
        f"{_QUICK}, and never Drag Down", stat="agility", aside=True),
    _path("Worn Away", _WEARS, _play("w"),
          f"{_STEP}, Scour until all three are gone, and Grind Down on a worn foe"),
    _path("Worn Away, Common", _WEARS[:2], _play("w", rare=False),
          f"{_STEP}, and Scour until all three are gone"),
    _path("Sinking and Worn Away", (*_SINKS, *_WEARS), _play("sw"), _BOTH, ("control",)),
    Kit("Sinking and Worn Away, apart", "sand", (*_PLAIN, *_SINKS, *_WEARS), _play("sw"),
        "The same; the paths never meet", stat="agility", aside=True, apart="Sinking and Worn Away"),
    _one("Grit Strike", "grit_strike", "Grit Strike once on each foe with more than 1 hit left"),
    _one("Shifting Step", "shifting_step", "Shifting Step for a heavy blow"),
    _one("Whirling Sand", "whirling_sand", "Whirling Sand whenever no whirl is about"),
    _one("Storm of Grit", "storm_of_grit", "Storm of Grit for a heavy blow"),
    _one("Desert Floor", "desert_floor", "Desert Floor for the first heavy blow"),
    _one("Body of Sand", "body_of_sand", "Body of Sand for the first heavy blow"),
    _one("Swallow a Weapon", "swallow_a_weapon", "Swallow a Weapon on the first foe that isn't blocking"),
    _joined("Glass Shards", "glass_shards", "Glass Shards into a crowd"),
    _joined("Sandblast", "sandblast", "Sandblast into a crowd or a foe that blocks"),
    Kit("Wet Sand", "sand", (*_PLAIN, *_SINKS[:2], "wet_sand"), _sinks_with("wet_sand"),
        "Wet Sand for a heavy blow, then as Sinking, Common", without="Sinking, Common", stat="agility",
        path=True, point=("control",)),
    Kit("Shallow Grave", "sand", (*_PLAIN, *_SINKS[:2], "shallow_grave"), _sinks_with("shallow_grave"),
        "Shallow Grave on a buried foe, then as Sinking, Common", without="Sinking, Common", stat="agility",
        path=True, point=("control",)),
    _joined("Bite from Below", "bite_from_below", "Bite from Below whenever it is ready"),
)  # fmt: skip

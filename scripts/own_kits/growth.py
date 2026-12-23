"""Growth's two paths: a seed that doubles, and a vine that feeds (MP3.S4, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _harvest(sim: Simulation, stat: str) -> list[Move]:
    """Harvest Growth on a foe that Thorn Spray and its bleeding would not finish, once the seed finishes it
    or beats Thorn Spray; and on any foe for its healing."""
    assert sim.state.fight is not None
    seed, need = sim.state.fight.counts.get("seed", 0), first(sim).hits_left
    hurt = seed >= 4 and sim.state.hp * 10 < sim.state.max_hp * 7
    ready = hurt or (need > 2 and (1 + seed // 2 >= need or seed >= 4))
    return [hit(sim, stat, "harvest_growth")] if ready else []


def _seed(sim: Simulation, stat: str, mode: str, ward: str = "deep_bark") -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    bark = guard(stat, ward)
    if mode == "defend":  # Healing Bark grows the seed; it is taken for its healing.
        seed = fight.counts.get("seed", 0)
        skill = "harvest_growth" if seed >= 8 else None if seed else "plant_a_seed"
        return [*([hit(sim, stat, skill)] if skill else []), bark]
    dodge = [bark] if mode == "fight" and heavy(sim) else []  # A Growth skill too, so the seed grows.
    if first(sim).intent == "guard":  # A guard takes a hit that would plant or harvest; the bleeding lands.
        return [hit(sim, stat, "thorn_spray")]
    plant = [] if fight.counts.get("seed", 0) else [hit(sim, stat, "plant_a_seed")]
    return [*dodge, *_harvest(sim, stat), *plant, hit(sim, stat, "thorn_spray")]


def _vine(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    foe, bark = first(sim), guard(stat, "barkskin")
    if mode == "defend":
        return [bark] if any("vine" in f.own for f in fight.standing) else [hit(sim, stat, "feeding_vine")]
    dodge = [bark] if mode == "fight" and heavy(sim) else []
    strength = foe.own.get("vine", 0)
    if strength and foe.hits_left > 1 and (1 + strength >= foe.hits_left or strength >= 3):
        return [*dodge, hit(sim, stat, "strangle")]
    sets = [] if any("vine" in f.own for f in fight.standing) else [hit(sim, stat, "feeding_vine")]
    return [*dodge, *sets, hit(sim, stat, "thorn_spray")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The vine first, then the seed, which it doubles by itself."""
    fight = sim.state.fight
    assert fight is not None
    if not any("vine" in f.own for f in fight.standing):
        return _vine(sim, stat, mode)
    return _seed(sim, stat, mode, "barkskin")


def _thorny(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return _seed(sim, stat, mode, "barkskin")


_SKILLS = ("thorn_spray", "barkskin", "feeding_vine", "plant_a_seed", "harvest_growth")
_SAYS = "Feeding Vine first, then as A seed that doubles"
KITS = (
    Kit("A seed that doubles", "growth",
        ("thorn_spray", "deep_bark", "plant_a_seed", "harvest_growth"), _seed,
        "Plant a Seed, Harvest Growth from a seed of 4 on a foe with three hits or more or under 70 % HP, or "
        "once it finishes the foe, Healing Bark for a heavy blow, and Thorn Spray",
        stat="presence", path=True),
    Kit("A seed that doubles, Barkskin", "growth",
        ("thorn_spray", "barkskin", "plant_a_seed", "harvest_growth"), _thorny,
        "as A seed that doubles, with Barkskin; shown to compare, held to nothing",
        stat="presence", aside=True),
    Kit("A vine that feeds", "growth", ("thorn_spray", "barkskin", "feeding_vine", "strangle"), _vine,
        "Feeding Vine once, Strangle once it finishes the foe or the vine is full, Barkskin for a heavy "
        "blow, and Thorn Spray", stat="presence", path=True),
    Kit("A seed and a vine", "growth", _SKILLS, _both, _SAYS, stat="presence", path=True),
    Kit("A seed and a vine, apart", "growth", _SKILLS, _both, _SAYS + "; the paths never meet",
        stat="presence", aside=True, apart="A seed and a vine"),
)  # fmt: skip

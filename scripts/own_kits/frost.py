"""Frost's two paths: cold that deepens, and kept on ice (MP3.S3, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _frozen(sim: Simulation) -> bool:
    foe = first(sim)
    return bool(foe.own.get("frozen")) and foe.conditions.get("held", 0) > 0


def _cold(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Cold Wave on a crowd, Deep Chill on one foe, Icicle to shatter it; plain guards."""
    fight = sim.state.fight
    assert fight is not None
    block: Move = {"move": "guard", "stat": stat}
    if mode == "defend":
        return [block]
    found = [block] if mode == "fight" and heavy(sim) else []
    if _frozen(sim):
        return [*found, hit(sim, stat, "rime_dart")]
    wave = [hit(sim, stat, "cold_wave")] if len(fight.reachable) > 1 else []
    return [*found, *wave, hit(sim, stat, "deep_chill")]


def _marks(sim: Simulation) -> int:
    return sum(left > 0 for left in first(sim).conditions.values())


def _on_ice(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Icicle to mark, Thaw on a foe that has a mark; Keep on Ice for a heavy blow, or Frost Shell."""
    wards = [guard(stat, "keep_on_ice"), guard(stat, "frost_shell")]
    if mode == "defend":
        return wards
    found = wards if mode == "fight" and heavy(sim) else []
    thaw = [hit(sim, stat, "thaw")] if _marks(sim) and first(sim).hits_left > 1 else []
    return [*found, *thaw, hit(sim, stat, "rime_dart")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Keep on Ice for a heavy blow; Thaw on a foe with 2 marks or that it fells; else as Deep cold."""
    fight = sim.state.fight
    assert fight is not None
    wards = [guard(stat, "keep_on_ice"), guard(stat, "frost_shell")]
    if mode == "defend":
        return wards
    found = wards if mode == "fight" and heavy(sim) else []
    if _marks(sim) and not _frozen(sim) and first(sim).hits_left > 1:
        found = [*found, hit(sim, stat, "thaw")]
    return [*found, *_cold(sim, stat, "offense")]


_ALL = ("rime_dart", "frost_shell", "deep_chill", "cold_wave", "keep_on_ice", "thaw")
_SAYS = (
    "Thaw on a foe with a mark, else Cold Wave on several foes and Deep Chill on one, Icicle on a frozen "
    "one, and Keep on Ice or Frost Shell for a heavy blow"
)
KITS = (
    Kit("Deep cold", "frost", ("rime_dart", "deep_chill", "cold_wave"), _cold,
        "Cold Wave on several foes, Deep Chill on one, Icicle on a frozen one; plain guards", path=True),
    Kit("Kept on ice", "frost", ("rime_dart", "frost_shell", "keep_on_ice", "thaw"), _on_ice,
        "Icicle to chill, Thaw on a foe with a mark, and Keep on Ice or Frost Shell for a heavy blow",
        path=True),
    Kit("Deep cold, on ice", "frost", _ALL, _both, _SAYS, path=True),
    Kit("Deep cold, on ice, apart", "frost", _ALL, _both, _SAYS + "; the paths never meet",
        aside=True, apart="Deep cold, on ice"),
)  # fmt: skip

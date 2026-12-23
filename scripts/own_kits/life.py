"""Life's two paths: a heartbeat, and life that spills over (MP3.S6, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _held(sim: Simulation, count: str) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get(count, 0)


def _beat(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Surging Heartbeat once it finishes the foe or three are held; Steady Heartbeat between two attacks
    while hurt, and for a heavy blow, where Hearthward follows a Steady Heartbeat."""
    fight = sim.state.fight
    assert fight is not None
    last = fight.own_words.get("beat_kind", "")
    steady, hearth = guard(stat, "steady_heartbeat"), guard(stat, "hearthward")
    ward = hearth if last == "steady" else steady
    if mode == "defend":
        return [ward]
    beats, need, dodge = _held(sim, "beat"), first(sim).hits_left, mode == "fight" and heavy(sim)
    surge = [hit(sim, stat, "surging_heartbeat")] if beats and (1 + beats >= need or beats >= 3) else []
    hurt = mode == "fight" and last == "attack" and beats and sim.state.hp * 2 < sim.state.max_hp
    return [*([ward] if dodge else []), *surge, *([steady] if hurt else []), hit(sim, stat, "lifesear")]


def _over(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Fill to the Brim for a heavy blow; Spill Over once it finishes the foe or three are held."""
    fill = guard(stat, "fill_to_the_brim")
    if mode == "defend":
        return [fill]
    held, need = _held(sim, "overflow"), first(sim).hits_left
    spill = [hit(sim, stat, "spill_over")] if held and (1 + held >= need or held >= 3) else []
    return [*([fill] if mode == "fight" and heavy(sim) else []), *spill, hit(sim, stat, "lifesear")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Fill to the Brim after an attack and Steady Heartbeat after a guard; Spill Over, then as Heartbeat."""
    fight = sim.state.fight
    assert fight is not None
    attacked = fight.own_words.get("beat_kind", "attack") == "attack"
    ward = guard(stat, "fill_to_the_brim" if attacked else "steady_heartbeat")
    if mode == "defend":
        return [guard(stat, "fill_to_the_brim")]
    if mode == "fight" and heavy(sim):
        return [ward, *_beat(sim, stat, mode)]
    held, need = _held(sim, "overflow"), first(sim).hits_left
    spill = [hit(sim, stat, "spill_over")] if held and (1 + held >= need or held >= 3) else []
    return [*spill, *_beat(sim, stat, mode)]


_ALL = ("lifesear", "hearthward", "steady_heartbeat", "surging_heartbeat", "fill_to_the_brim", "spill_over")
_SAYS = (
    "Spill Over or Surging Heartbeat once it finishes the foe or three are held, Lifesear on the rest; for a "
    "heavy blow Fill to the Brim after an attack and Steady Heartbeat after a guard"
)
# Healing is what both paths are for, so their kits may pass twice the bar for sustain.
KITS = (
    Kit("A heartbeat", "life", ("lifesear", "hearthward", "steady_heartbeat", "surging_heartbeat"), _beat,
        "Surging Heartbeat once it finishes the foe or three are held, Steady Heartbeat for a heavy blow and "
        "between two attacks under half HP, and Lifesear", stat="resolve", path=True, point=("sustain",)),
    Kit("Life that spills over", "life", ("lifesear", "fill_to_the_brim", "spill_over"), _over,
        "Fill to the Brim for a heavy blow, Spill Over once it finishes the foe or three are held, and "
        "Lifesear", stat="resolve", path=True, point=("sustain",)),
    Kit("A heartbeat, spilling over", "life", _ALL, _both, _SAYS,
        stat="resolve", path=True, point=("sustain",)),
    Kit("A heartbeat, spilling over, apart", "life", _ALL, _both, _SAYS + "; the paths never meet",
        stat="resolve", aside=True, apart="A heartbeat, spilling over"),
)  # fmt: skip

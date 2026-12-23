"""Mind's two paths: a thought that grows, and a step ahead (MP3.S7, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _sow(sim: Simulation, stat: str) -> list[Move]:
    """Plant Thought on a foe without one that a hit would not fell; Spread Thought in a crowd."""
    fight = sim.state.fight
    assert fight is not None
    foe, bare = first(sim), [f for f in fight.reachable if not f.own.get("thought")]
    if not foe.own.get("thought") and foe.hits_left > 1:
        return [hit(sim, stat, "plant_thought")]
    return [guard(stat, "spread_thought")] if len(fight.reachable) > 1 and bare else []


def _thought(sim: Simulation, stat: str, mode: str) -> list[Move]:
    spread = guard(stat, "spread_thought")
    if mode == "defend":
        return [spread]
    dodge = [spread] if mode == "fight" and heavy(sim) else []
    return [*dodge, *_sow(sim, stat), hit(sim, stat, "dread_word")]


def _guess(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Predict a Blow of a foe on guard, whose next move is always a heavy blow; else Predict a Guard."""
    foe = first(sim)
    sure = foe.intent == "guard" and not foe.own.get("foiled") and mode == "fight"
    return [*([guard(stat, "predict_a_blow")] if sure else []), hit(sim, stat, "predict_a_guard")]


def _ahead(sim: Simulation, stat: str, mode: str) -> list[Move]:
    say = [guard(stat, "predict_a_blow"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return say
    return [*(say if mode == "fight" and heavy(sim) else []), *_guess(sim, stat, mode)]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    say, spread = guard(stat, "predict_a_blow"), guard(stat, "spread_thought")
    if mode == "defend":
        return [say, spread]
    dodge = [say, spread] if mode == "fight" and heavy(sim) else []
    return [*dodge, *_sow(sim, stat), *_guess(sim, stat, mode)]


_ALL = ("plant_thought", "spread_thought", "predict_a_blow", "predict_a_guard")
_SAYS = (
    "Plant Thought on a foe with none, Spread Thought in a crowd, Predict a Blow of a foe on guard, Predict "
    "a Guard between, and Predict a Blow or Spread Thought for a heavy blow"
)
KITS = (
    Kit("A thought", "mind", ("dread_word", "plant_thought", "spread_thought"), _thought,
        "Plant Thought on a foe with none, Dread Word between, and Spread Thought in a crowd and for a heavy "
        "blow", path=True),
    Kit("A step ahead", "mind", ("predict_a_blow", "predict_a_guard"), _ahead,
        "Predict a Blow of a foe on guard, Predict a Guard between, and Predict a Blow or a plain guard for "
        "a heavy blow", path=True),
    Kit("A thought, a step ahead", "mind", _ALL, _both, _SAYS, path=True),
    Kit("A thought, a step ahead, apart", "mind", _ALL, _both, _SAYS + "; the paths never meet",
        aside=True, apart="A thought, a step ahead"),
)  # fmt: skip

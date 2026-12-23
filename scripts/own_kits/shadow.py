"""Shadow's two paths: hidden, and your shadow follows (MP3.S2, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit, step

from pantheon.engine.timeline import Simulation


def _hidden(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Strike from hiding; hide again before a foe that needs more than a hit, and from a heavy blow."""
    fight = sim.state.fight
    assert fight is not None
    away = step(sim, stat, "slip_away")
    if mode == "defend":
        return [away]
    dodge = [away] if mode == "fight" and heavy(sim) else []
    if fight.own.get("hidden"):
        return [*dodge, hit(sim, stat, "unseen_strike")]
    hide = [away] if first(sim).hits_left > 1 else []
    return [*dodge, *hide, hit(sim, stat, "pinch_of_night")]


def _shadow(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Wake it, then strike; swap with it for a heavy blow."""
    fight = sim.state.fight
    assert fight is not None
    if not fight.own.get("follows"):
        return [guard(stat, "wake_your_shadow")]
    swap = step(sim, stat, "shadow_swap")
    if mode == "defend":
        return [swap]
    dodge = [swap, {"move": "guard", "stat": stat}] if mode == "fight" and heavy(sim) else []
    return [*dodge, hit(sim, stat, "pinch_of_night")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    if not fight.own.get("follows"):
        return [guard(stat, "wake_your_shadow")]
    return _hidden(sim, stat, mode)


KITS = (
    Kit("Hidden", "shadow", ("pinch_of_night", "slip_away", "unseen_strike"), _hidden,
        "Slip Away before a foe that needs more than a hit and for a heavy blow, Unseen Strike from hiding, "
        "Fistful of Dusk between", stat="agility", path=True),
    Kit("Your shadow", "shadow", ("pinch_of_night", "wake_your_shadow", "shadow_swap"), _shadow,
        "Wake Your Shadow once, Fistful of Dusk, and Shadow Swap or a guard for a heavy blow", stat="agility",
        path=True),
    Kit("Hidden, with a shadow", "shadow",
        ("pinch_of_night", "slip_away", "unseen_strike", "wake_your_shadow"), _both,
        "Wake Your Shadow once, then as Hidden", stat="agility", path=True),
)  # fmt: skip

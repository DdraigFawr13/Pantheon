"""Temporary weapons overlay the packed weapon. Never add a saleable item."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pantheon.engine.state import GameState
    from pantheon.engine.timeline import Simulation

SHAPES = ("axe", "hammer", "spear", "staff")
HIT_BONUS = 1
DAMAGE = 6
EDGE = 3
DURATION = 2


def quality(state: GameState) -> int:
    """One grade for each tier benchmark reached, from 35 to 140 Intellect."""
    return max(0, min(8, (state.stats.get("intellect", 0) - 20) // 15))


def damage(state: GameState) -> int:
    return DAMAGE + quality(state)


def edge(state: GameState) -> int:
    return EDGE + quality(state)


def name(shape: str) -> str:
    return f"Conjured {shape}"


def ready(sim: Simulation, shape: str | None, attacks: int) -> None:
    sim.emit("weapon_ready", {"shape": shape, "attacks": attacks, "quality": quality(sim.state)})


def finish_attack(sim: Simulation, skill: str | None, hit: bool) -> None:
    state = sim.state
    if skill == "mana_blade" and hit and (state.conjured or "weapon" in state.equipped):
        ready(sim, state.conjured, DURATION)
    elif state.edge_attacks:
        ready(sim, state.conjured, state.edge_attacks - 1)


def describe(shape: str | None, attacks: int, grade: int) -> str:
    held = f"{name(shape)} (+{HIT_BONUS} to hit, +{DAMAGE + grade} damage)" if shape else "Equipped weapon"
    if attacks:
        return (
            f"{held} · Mana Blade +{EDGE + grade} damage per hit · "
            f"{attacks} attack{'s' if attacks != 1 else ''} left"
        )
    return held


def rows(state: GameState) -> list[dict[str, object]]:
    """An overlay on the gear list. Only the real inventory can be traded or improved."""
    if not state.conjured and not state.edge_attacks:
        return []
    return [
        {
            "id": "active_weapon_magic",
            "name": describe(state.conjured, state.edge_attacks, quality(state)),
            "count": 1,
            "kind": "weapon" if state.conjured else "effect",
            "in_use": True,
            "bound": False,
            "about": None,
        }
    ]

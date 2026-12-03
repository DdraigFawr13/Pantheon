"""Rifts (M3.5, D-116): entering, floors in order, clearing a floor, leaving. Content is `rifts.yaml` and
`foes.yaml`; the engine runs without them until the canon batch lands.

A floor counts as cleared for the rift's `refill_days`; after that its foes are back and it must be cleared
again before the character goes deeper. Nobody rests inside a rift (`world/power_tiers.md`, Rest)."""

from __future__ import annotations

from typing import Any

from pantheon.engine.loot import roll_loot, scaled
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Rift, RiftFloor

FLOOR_LOOT = "rift_floor"  # The loot table a cleared floor rolls, if rewards.yaml has one.


def current(state: GameState, data: GameData) -> tuple[Rift, RiftFloor] | None:
    """The rift and floor the character is on, or None outside a rift."""
    if state.rift is None:
        return None
    rift = data.rift_of(state.rift.rift)
    floor = rift.floor(state.rift.floor) if rift else None
    return (rift, floor) if rift and floor else None


def is_clear(state: GameState, rift: Rift, n: int) -> bool:
    """A floor cleared fewer than `refill_days` ago is still clear."""
    day = state.rift_cleared.get(rift.id, {}).get(n)
    return day is not None and state.day - day < rift.refill_days


def _here(sim: Simulation) -> tuple[Rift, RiftFloor]:
    if sim.state.fight is not None:
        raise Rejected("the fight must end first")
    found = current(sim.state, sim.rules.data)
    if found is None:
        raise Rejected("the character is not inside a rift")
    return found


def _floor_payload(rift: Rift, floor: RiftFloor) -> dict[str, Any]:
    return {"rift": rift.id, "floor": floor.n, "name": floor.name, "tier": floor.tier}


def enter(sim: Simulation, rift_id: str, reason: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    rift = data.rift_of(rift_id.strip().lower()) or next(
        (r for r in data.rifts if r.name.lower() == rift_id.strip().lower()), None
    )
    if rift is None:
        raise Rejected(
            f"there is no rift {rift_id}; one of: {', '.join(r.id for r in data.rifts) or 'none yet'}"
        )
    if state.fight is not None:
        raise Rejected("the fight must end first")
    if state.rift is not None:
        raise Rejected("the character is already inside a rift")
    if state.place != rift.place:
        raise Rejected(f"{rift.name} is entered at its own place; travel_to {rift.place} first")
    sim.emit("rift_entered", {**_floor_payload(rift, rift.floors[0]), "reason": reason})
    return _floor_payload(rift, rift.floors[0])


def descend(sim: Simulation, reason: str) -> dict[str, Any]:
    rift, floor = _here(sim)
    if not is_clear(sim.state, rift, floor.n):
        raise Rejected(f"floor {floor.n} is not clear; win its fight and clear_floor first")
    below = rift.floor(floor.n + 1)
    if below is None:
        raise Rejected(f"floor {floor.n} is the deepest floor of {rift.name}")
    sim.emit("rift_descended", {**_floor_payload(rift, below), "reason": reason})
    return _floor_payload(rift, below)


def clear_floor(sim: Simulation, reason: str) -> dict[str, Any]:
    """A floor whose fight was won is cleared once: floor XP, and a loot roll if the table exists."""
    state, data = sim.state, sim.rules.data
    rift, floor = _here(sim)
    assert state.rift is not None
    if is_clear(state, rift, floor.n):
        raise Rejected(f"floor {floor.n} is already clear")
    if not state.rift.won:
        raise Rejected(f"no fight has been won on floor {floor.n} yet")
    sim.emit("rift_floor_cleared", {**_floor_payload(rift, floor), "day": state.day, "reason": reason})
    paid: dict[str, Any] = {}
    if state.level > 0 or state.unwritten:  # The Unwritten earn Renown XP (D-117).
        amount = scaled(data.rewards.xp[rift.floor_xp], state, data)
        gain_xp(sim, amount, rift.floor_xp, f"cleared {rift.name} floor {floor.n}")
        paid["xp"] = amount
    if FLOOR_LOOT in data.rewards.loot:
        paid["loot"] = roll_loot(sim, FLOOR_LOOT, f"rift_floor:{rift.id}:{floor.n}", rift.affinity)
    return {**_floor_payload(rift, floor), **paid}


def leave(sim: Simulation, reason: str) -> dict[str, Any]:
    rift, floor = _here(sim)
    sim.emit("rift_left", {"rift": rift.id, "from_floor": floor.n, "reason": reason})
    return {"rift": rift.id, "left_from": floor.n}


def check_foes(state: GameState, data: GameData, kinds: list[str | None]) -> None:
    """Inside a rift every foe is a kind from the floor's list (D-116)."""
    found = current(state, data)
    if found is None:
        return
    rift, floor = found
    for kind in kinds:
        if kind not in floor.foes:
            raise Rejected(f"on {rift.name} floor {floor.n} the foes are kinds from: {', '.join(floor.foes)}")


def no_rest(state: GameState, what: str) -> None:
    if state.rift is not None:
        raise Rejected(f"nobody can {what} inside a rift; leave_rift first")

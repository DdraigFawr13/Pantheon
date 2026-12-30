"""The rival (M3.5 item 4, D-124): the other survivor of the fall, from `world/data/rival.yaml`.

The engine introduces them when the character picks a profession, gives them magic, a Level that grows with
the days but stays near the character's, set scenes that fire once each, and a rumour every few days. They
cannot be brought down before the Tier the data names.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import GameState, rival_magic, rival_pairs
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Rival, RivalScene

_WITH_THEM = 5  # Turns: seen beside the character so lately, the rival still travels with them (MF11.S16).


def rival_of(data: GameData, state: GameState) -> Rival | None:
    """The rival once introduced in this timeline; None before, or when canon has no rival."""
    return data.rival if state.rival_class is not None or state.rival_affinities else None


def introduce(sim: Simulation) -> None:
    """Use complementary affinities or a class with a different primary stat."""
    state, data = sim.state, sim.rules.data
    rival = data.rival
    if rival is None or rival_of(data, state) is not None:
        return
    if state.ruleset == "affinity":
        pairs = rival_pairs(state)
        pair = pairs[sim.rng.roll("rival", len(pairs)) - 1]
        sim.emit("rival_introduced", {"affinities": pair})
        kind = rival_magic(state)
    else:
        own = next((c for c in data.classes if c.id == state.class_id), None)
        pool = [c for c in data.classes if own is None or c.primary != own.primary] or list(data.classes)
        chosen = pool[sim.rng.roll("rival", len(pool)) - 1]
        sim.emit("rival_introduced", {"class_id": chosen.id})
        kind = chosen.name
    if state.rival_god is None:  # A save from before D-124: read the god from the rival hook it already has.
        named = next(
            (
                g
                for g in data.gods
                for h in state.hooks
                if "rival" in h.description and g.name in h.description
            ),
            None,
        )
        if named is not None:
            sim.emit("rival_chosen", {"god": named.id, "reason": "an older save's rival hook"})
    if any(n.id == rival.id for n in state.npcs):
        return
    sim.emit(
        "npc_introduced",
        {
            "id": rival.id,
            "name": rival.name,
            "role": f"{rival.role}, {kind}",
            "tier": rival.tier,
            "disposition": rival.disposition,
            "turn": sim.turn,
            "region": state.region,
        },
    )


def level(state: GameState, rival: Rival) -> int:
    """1 plus one a `level_every_days`, held within `level_spread` of the character's Level."""
    own = max(state.level, 1)
    by_days = 1 + state.day // rival.level_every_days
    return max(1, own - rival.level_spread, min(own + rival.level_spread, by_days))


def _holds(state: GameState, when: str) -> bool:
    if when == "first_oath":
        return state.rival_god is not None
    if when.startswith("stair_floor_"):
        floors = state.rift_cleared.get("sunken_stair", {})
        return any(n >= int(when.removeprefix("stair_floor_")) for n in floors)
    return state.level >= int(when.removeprefix("level_"))


def unavailable(state: GameState, rival: Rival) -> bool:
    """A missing companion cannot appear in a rival scene or resume travelling in rumours."""
    held = state.companion
    if held and held.npc == rival.id and held.search_until is not None:
        return True
    return any(n.id == rival.id and n.away for n in state.npcs)


def due_scene(state: GameState, data: GameData) -> RivalScene | None:
    """The first scene not yet played whose condition holds, outside fights; one at a time, in order."""
    rival = rival_of(data, state)
    if rival is None or state.fight is not None or unavailable(state, rival):
        return None
    for scene in rival.scenes:
        if scene.id not in state.beats:
            return scene if _holds(state, scene.when) else None
    return None


def is_scene(data: GameData, beat_id: str) -> bool:
    return data.rival is not None and any(s.id == beat_id for s in data.rival.scenes)


def record_scene(sim: Simulation, beat_id: str, outcome: str, reason: str) -> dict[str, Any]:
    """`record_beat` for a rival scene: only the due one, only done."""
    scene = due_scene(sim.state, sim.rules.data)
    if scene is None or scene.id != beat_id:
        raise Rejected(f"{beat_id} is not due")
    if outcome != "done":
        raise Rejected(f"{beat_id} cannot fail; record it done when it happens, or leave it due")
    sim.count_call("record_beat", 1)
    sim.emit("beat_recorded", {"beat": scene.id, "name": "rival scene", "outcome": "done", "reason": reason})
    return {"beat": scene.id, "outcome": "done"}


def _beside(sim: Simulation, rival: Rival) -> bool:
    """Whether the rival is with the character. A scene names only a few of those who are there, so one that
    leaves them out doesn't send them away."""
    state = sim.state
    person = next((n for n in state.npcs if n.id == rival.id), None)
    along = state.companion is not None and state.companion.npc == rival.id
    return along or (person is not None and person.seen > 0 and sim.turn - person.seen <= _WITH_THEM)


def rumour(sim: Simulation) -> None:
    """After time passes: a rumour of the rival every `rumour_every_days`, naming their Level and god. While
    they are with the character there is none: it would put them elsewhere (MF11.S16)."""
    state, data = sim.state, sim.rules.data
    rival = rival_of(data, state)
    if rival is None or not rival.rumours or unavailable(state, rival):
        return
    last = state.rival_rumour_day if state.rival_rumour_day is not None else 0
    if state.day - last < rival.rumour_every_days or _beside(sim, rival):
        return
    gods = {g.id: g.name for g in data.gods}
    god = f"sworn to {gods[state.rival_god]}" if state.rival_god in gods else "sworn to no god yet"
    template = rival.rumours[state.rival_rumours % len(rival.rumours)]
    text = template.format(name=rival.name, level=level(state, rival), god=god)
    sim.emit("rival_rumoured", {"day": state.day, "text": text})


def named(data: GameData, name: str) -> bool:
    """Whether a foe's name is the rival's, by full name or first name."""
    if data.rival is None:
        return False
    full = data.rival.name.lower()
    return full.split()[0] in name.lower().split() or full in name.lower()


def protect(state: GameState, data: GameData, names: list[str]) -> None:
    """Refuse a fight against the rival before their protected Tier: they cannot be brought down yet."""
    rival = rival_of(data, state)
    if rival is None or state.tier >= rival.protected_below_tier:
        return
    if any(named(data, n) for n in names):
        raise Rejected(
            f"{rival.name} cannot be brought down before Tier {rival.protected_below_tier}; "
            "settle a rivalry with checks, not a fight"
        )

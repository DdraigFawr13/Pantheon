"""A foe's HP and what one hit takes of it (MF9.S3, D-222; docs/specs/growth.md "Monster HP").

Skills, Talents and effects count in hits. Here a hit gets its size, and `land` turns the hits into damage and
emits `foe_hit`: every loss of a foe's HP but a settle's goes through it, so the clamp at the foe's HP is in
one place.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, NamedTuple

from pantheon.engine import gear, weapon_magic
from pantheon.engine.state import STATS, Foe, GameState, apply_event, own_copy
from pantheon.engine.timeline import Simulation, foes_grown
from pantheon.world.schemas import GameData


class Landed(NamedTuple):
    """What a blow did: the hits that counted, the HP they took, and the hits past the foe's last HP."""

    hits: int = 0
    damage: int = 0
    spare: int = 0


# How big a hit is -------------------------------------------------------------------------------------------


def best_stat(state: GameState) -> str:
    """The highest of the five, the first of equals."""
    return max(STATS, key=lambda s: state.stats.get(s, 0))


def for_level(state: GameState, data: GameData) -> int:
    """What levels, or Renown steps, add to a hit."""
    return data.combat.hit_grown(state.steps)


def weapon(state: GameState, data: GameData, edged: bool = False) -> int:
    """What the weapon in hand adds to a hit, an Oath's growth with it. `edged`: the hit is a weapon attack's
    own, so an edge a skill put on the weapon counts too (D-306)."""
    held = data.item_of(state.equipped.get("weapon", ""))
    edge = weapon_magic.edge(state, data) if edged else 0
    if state.conjured:
        return weapon_magic.damage(state, data) + edge + (weapon_magic.second(state, data) if edged else 0)
    return gear.number(state, data, held) + edge if held is not None else 0


def hit(state: GameState, data: GameData, stat: str | None = None, edged: bool = False) -> int:
    """The HP one of the character's hits takes: the stat rolled (the highest if nothing was), the weapon and
    the levels."""
    own = state.stats.get(stat or best_stat(state), 0)
    return max(1, own + weapon(state, data, edged) + for_level(state, data))


def next_hit(state: GameState, data: GameData, gains: Mapping[Any, int]) -> list[int]:
    """One hit of the character's best stat now, and once they have one more step and these stats."""
    best = max(state.stats.get(s, 0) + gains.get(s, 0) for s in STATS)
    return [hit(state, data), best + weapon(state, data) + data.combat.hit_grown(state.steps + 1)]


def talk(state: GameState, data: GameData, foe: Foe, stat: str | None = None) -> int:
    """The HP a passed settle roll takes: no weapon helps, and it is never less than a hit was before HP."""
    return max(foe.hit_hp, state.stats.get(stat or best_stat(state), 0) + for_level(state, data))


def companion_hit(state: GameState, data: GameData, tier: int) -> int:
    """The HP a hit of a companion of this tier takes. It grows with the character's levels above the tier's
    first."""
    table, first = data.combat, 10 * (tier - 1) + 1
    return table.hit_hp_at(tier) + max(0, table.hit_grown(state.steps) - table.hit_grown(first))


def needs(foe: Foe, size: int) -> int:
    """How many hits of this size it takes to bring the foe down."""
    return math.ceil(max(0, foe.hp) / size)


# Taking it --------------------------------------------------------------------------------------------------


OUTSIDE = "outside_time"  # On a foe: the last turn in which what it should lose waits (Stand Still, MF15.S9).
WAITING_HP, WAITING_HITS = "waiting_hp", "waiting_hits"  # And how much of it there is.


def outside(foe: Foe) -> bool:
    return OUTSIDE in foe.own


def _can_lose(sim: Simulation, foe: Foe) -> int:
    """The HP the foe can lose now: all it has, or all but the last of it on holy ground (Sanctuary, MF16)."""
    fight = sim.state.fight
    return max(0, foe.hp - (1 if fight is not None and fight.holy else 0))


def _waits(sim: Simulation, foe: Foe, hits: int, damage: int) -> Landed:
    """A foe outside time loses nothing yet."""
    for key, more in ((WAITING_HP, damage), (WAITING_HITS, hits)):
        sim.emit("own_changed", {"key": key, "to": foe.own.get(key, 0) + more, "foe": foe.id})
    return Landed()


def lets_land(sim: Simulation, foe: Foe, more: int, **said: Any) -> Landed:
    """Time comes back to the foe: all that waited lands at once, and `more` hits with it; nothing if
    nothing waited."""
    damage, hits = foe.own.get(WAITING_HP, 0), foe.own.get(WAITING_HITS, 0)
    for key in (OUTSIDE, WAITING_HP, WAITING_HITS):
        if key in foe.own:
            sim.emit("own_changed", {"key": key, "to": None, "foe": foe.id})
    if not damage:
        return Landed()
    damage = min(_can_lose(sim, foe), damage + more * hit(sim.state, sim.rules.data))
    _lose(sim, foe, hits + more, damage, said)
    return Landed(hits + more, damage)


def _lose(sim: Simulation, foe: Foe, hits: int, damage: int, said: dict[str, Any]) -> None:
    row = {"foe": foe.id, "name": foe.name, "hits": hits, "damage": damage, "left": foe.hp - damage}
    sim.emit("foe_hit", {**row, **said})


def land(
    sim: Simulation, foe: Foe, hits: int, size: int | None = None, *, over: bool = False, **said: Any
) -> Landed:
    """The foe loses `hits` hits. With no `size` they are the character's, of the stat rolled for the move
    under way (`sim.rolled`). `said` goes on the event: its source, its tag; with `over`, so do the hits it
    did not need, for the sim (D-112)."""
    size = hit(sim.state, sim.rules.data, sim.rolled, sim.edged) if size is None else size
    done = min(hits, needs(foe, size))
    if done <= 0:
        return Landed(spare=max(0, hits))
    if outside(foe):
        return _waits(sim, foe, hits, hits * size)
    damage, spare = min(_can_lose(sim, foe), done * size), hits - done
    if damage <= 0:
        return Landed()
    said |= {"overkill": spare} if over and spare else {}
    _lose(sim, foe, done, damage, said)
    return Landed(done, damage, spare)


def fell(sim: Simulation, foe: Foe, **said: Any) -> Landed:
    """It takes all the HP the foe has left, whatever a hit's size; not the last of it on holy ground."""
    return cut(sim, foe, foe.hp, **said)


def cut(sim: Simulation, foe: Foe, damage: int, **said: Any) -> Landed:
    """The foe loses this much HP, a share of what it has and not a hit; the count is in its own `hit_hp`."""
    damage = min(_can_lose(sim, foe), damage)
    if damage <= 0:
        return Landed()
    done = math.ceil(damage / foe.hit_hp)
    if outside(foe):
        return _waits(sim, foe, done, damage)
    _lose(sim, foe, done, damage, said)
    return Landed(done, damage)


def mend(sim: Simulation, foe: Foe, hits: int, tag: str) -> int:
    """The foe gets back up to this many hits of the HP it lost, each the character's own (MF16). Returns the
    HP."""
    back = min(foe.max_hp - foe.hp, hits * hit(sim.state, sim.rules.data)) if foe.hp > 0 else 0
    if back > 0:
        sim.emit(
            "foe_healed", {"foe": foe.id, "name": foe.name, "hp": back, "left": foe.hp + back, "tag": tag}
        )
    return max(0, back)


# Saves from before foes had HP ------------------------------------------------------------------------------


def current(state: GameState, data: GameData) -> GameState:
    """The state as the next turn begins with it, for a preview: a fight from before foes had HP is given it
    on a copy (`timeline.foes_grown`)."""
    found = foes_grown(state, data)
    if found is None:
        return state
    state = own_copy(state)
    apply_event(state, "foes_grown", found)
    return state

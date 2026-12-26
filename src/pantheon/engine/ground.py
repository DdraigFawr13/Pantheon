"""The ground a fight stands on (MP2.S12, D-198; docs/specs/play-types-2.md, Part B, the eighth rule).

A fight begins on plain ground. A skill may lay one of the five rows of `world/data/grounds.yaml`, and a new
one takes the place of the old. What a ground does is in its row; this module holds the moments it is asked
at: a check, a clean hit, the foes' blows, and the exchange's end. The misses are rolled on the `world`
stream, as confused blows are. What lays a ground or uses it is the skills' own (`engine/effects.py`).
"""

from __future__ import annotations

from collections.abc import Sequence

from pantheon.engine import effects, foe_hp
from pantheon.engine.effects import Active, Facts, Spend
from pantheon.engine.magic import apply_condition, skill_affinities, wake
from pantheon.engine.state import GROUND, Fight, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import PLAIN, GameData, GroundMark, GroundRow, Skill

GUARD = "guard"  # What `own.act_of` calls a turn whose last move is a guard.
SOURCE = "ground"  # The `source` of what the ground heals, and of the hit of a foe thrown into another.


def row_of(data: GameData, fight: Fight | None) -> GroundRow | None:
    """The ground the fight stands on; None for plain ground."""
    return data.grounds.get(fight.ground.id) if fight is not None and fight.ground is not None else None


def _said(row: GroundRow, mark: GroundMark) -> str:
    return f"{row.name}: {mark.condition} ({mark.exchanges})"


def _put(sim: Simulation, foe: Foe, row: GroundRow, mark: GroundMark) -> str:
    assert sim.state.fight is not None
    with sim.done_by(sim.state.fight.left_by.get(GROUND)):  # The skill that laid it (MF7).
        return apply_condition(sim, foe, mark.condition, mark.exchanges, tag=_said(row, mark)) or ""


# A clean hit ------------------------------------------------------------------------------------------------


def more_hits(state: GameState, data: GameData, skill: Skill | None, base: int) -> list[Spend]:
    """The hits a clean attack that already does `base` gets from the ground, at no cost."""
    row = row_of(data, state.fight)
    if row is None or row.feeds is None or skill is None or base < 1:
        return []
    mine = row.feeds.affinity in skill_affinities(state, data, skill)
    return [Spend(row.name, "", 0, row.feeds.hits)] if mine else []


def after_hit(
    sim: Simulation, foe: Foe, skill: Skill | None, hits: int, acts: Sequence[Active], seen: Facts
) -> tuple[list[str], int]:
    """What a clean attack does with the ground: the skill's own `worst` and `throw`, what the ground adds to
    its affinity, then what ends the ground. Returns the words, and how many foes it brought down."""
    fight, words, dropped = sim.state.fight, [], 0
    assert fight is not None
    row = row_of(sim.rules.data, fight)
    for a in acts:
        if a.kind == "worst" and foe.hp:
            words.append(_worst(sim, foe, a, row))
        elif a.kind == "throw" and hits:
            felled, said = _throw(sim, foe, a)
            dropped, words = dropped + felled, [*words, said]
    mine = skill_affinities(sim.state, sim.rules.data, skill) if skill is not None else []
    if row is not None and row.marks is not None and row.marks.affinity in mine and foe.hp:
        words.append(_put(sim, foe, row, row.marks))
    if row is not None and row.ended_by in mine:
        words.append(_clear(sim, row.gone))
        if row.burst is not None:
            words += [_put(sim, f, row, row.burst) for f in fight.reachable]
    for a in [a for a in acts if a.kind == "ground" and effects.holds(a.params, seen)]:
        if a.params["to"] != PLAIN:
            words.append(effects.lay_ground(sim, a))
        elif row is not None and fight.ground is not None:  # Its own affinity may have ended it already.
            words.append(_clear(sim, row.gone))
    return words, dropped


def _worst(sim: Simulation, foe: Foe, a: Active, row: GroundRow | None) -> str:
    """The ground's worst for a foe, or the skill's own on plain ground."""
    condition, turns = effects.worst_of(a, row)
    said = f"{a.effect.name}: {condition} ({turns})"
    return apply_condition(sim, foe, condition, turns, tag=said) or ""


def _throw(sim: Simulation, foe: Foe, a: Active) -> tuple[int, str]:
    """The foe is thrown into the next one, which loses hits; its guard does not help."""
    fight = sim.state.fight
    assert fight is not None
    other = next(iter(fight.others(foe.id, sim.also)), None)
    if other is None:
        return 0, ""
    took = foe_hp.land(sim, other, int(a.params["hits"]), source=SOURCE, tag=a.effect.name).damage
    wake(sim, other)
    left = f"loses {took} HP" if other.hp else "is down"
    return int(not other.hp), f"{foe.name} is thrown into {other.name}, which {left}."


def _clear(sim: Simulation, said: str) -> str:
    sim.emit("ground_changed", {"ground": None, "tag": said})
    return f"{said}."


# The blows --------------------------------------------------------------------------------------------------


def missed(sim: Simulation, foes: Sequence[Foe]) -> list[Foe]:
    """The foes whose blows miss on this ground, each rolled for."""
    row = row_of(sim.rules.data, sim.state.fight)
    if row is None or not row.miss_one_in:
        return []
    found = [f for f in foes if sim.rng.roll("world", row.miss_one_in) == 1]
    for foe in found:
        sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": f"{foe.name} {row.misses}"})
    return found


def missed_words(data: GameData, fight: Fight, foe: Foe) -> str:
    row = row_of(data, fight)
    return f"{foe.name} {row.misses}." if row is not None else ""


def brace(state: GameState, data: GameData, act: str) -> int:
    """Percent points the ground takes off each blow while the character guards."""
    row = row_of(data, state.fight)
    return row.guard_defence if row is not None and act == GUARD else 0


# The exchange's end -----------------------------------------------------------------------------------------


def end(sim: Simulation, act: str, hitters: Sequence[Foe]) -> None:
    """While the character guards: who struck gets the ground's mark, and the ground heals them."""
    state = sim.state
    row = row_of(sim.rules.data, state.fight)
    if row is None or act != GUARD:
        return
    if row.strikers is not None:
        for foe in hitters:
            _put(sim, foe, row, row.strikers)
    healed = min(-(-state.max_hp * row.guard_heals // 100), state.mendable)
    if healed > 0 and state.hp > 0:
        sim.emit("effect_applied", {"kind": "heal", "amount": healed, "source": SOURCE, "reason": row.name})


def closing(sim: Simulation) -> bool:
    """Before the exchange closes: whether the ground takes hold of every foe for the next one."""
    fight = sim.state.fight
    row = row_of(sim.rules.data, fight)
    if fight is None or fight.ground is None or row is None or row.holds is None:
        return False
    return (fight.exchange - fight.ground.since + 1) % row.holds.every == 0


def take_hold(sim: Simulation) -> None:
    """After the conditions have ticked, so it lasts through the next exchange."""
    fight = sim.state.fight
    row = row_of(sim.rules.data, fight)
    if fight is not None and row is not None and row.holds is not None:
        assert fight.ground is not None
        for foe in fight.reachable:
            if fight.ground.trick and foe.threat == "elite":  # A trick's ground holds it once (D-254).
                if foe.id in fight.held_once:
                    continue
                sim.emit("ground_held", {"foe": foe.id})
            _put(sim, foe, row, row.holds)


def end_tags(data: GameData, fight: Fight | None) -> set[str]:
    """The Ledger's words for what the ground may put on a foe at an exchange's end, for its summary."""
    row = row_of(data, fight)
    return {_said(row, m) for m in (row.strikers, row.holds) if m is not None} if row is not None else set()

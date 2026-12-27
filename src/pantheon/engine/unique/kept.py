"""What a fight keeps for the unique Talent, and what the rest of the engine reads of it (D-261).

This module sits below the rules of a fight: it knows the state alone. `changes.py` writes what is read here.
Every reader is cheap and says nothing for a character with no such Talent.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import (
    UNIQUE_OPEN,
    UNIQUE_WALLED,
    Foe,
    GameState,
    UniqueCut,
    UniqueDue,
    UniqueFight,
)
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, Skill

CHANGED = "unique_changed"
SOURCE = "unique_talent"  # On the events of HP it takes or gives.
KIND = "unique"  # The kind of its rule, and how its id begins.
DOUBLE = "Double"
CHANGE, EMBERS = "unique_change", "unique_embers"  # In `HeldTalent.kept`, for the next fight.
CAP = 10  # Mountain: the percent of all their HP that one attack can still take.
OPEN, BEHIND = UNIQUE_OPEN, UNIQUE_WALLED


def of(state: GameState) -> UniqueFight | None:
    return state.fight.unique if state.fight is not None else None


def who(state: GameState) -> dict[str, str]:
    """The name of each foe on its feet, by its id, with its place among those of the same name."""
    assert state.fight is not None
    foes, found = state.fight.standing, {}
    for foe in foes:
        same = [f.id for f in foes if f.name == foe.name]
        found[foe.id] = f"{foe.name} ({same.index(foe.id) + 1} of {len(same)})" if len(same) > 1 else foe.name
    return found


def ready(state: GameState) -> bool:
    """Whether a change waits for the move that comes."""
    kept = of(state)
    return kept is not None and bool(kept.ready)


def turn(state: GameState) -> int:
    assert state.fight is not None
    return state.fight.exchange


def num(state: GameState, key: str) -> int:
    kept = of(state)
    return kept.nums.get(key, 0) if kept is not None else 0


def word(state: GameState, key: str) -> str:
    kept = of(state)
    return kept.words.get(key, "") if kept is not None else ""


def this_turn(state: GameState, key: str) -> bool:
    """Whether a change that is for one turn is for this one."""
    return state.fight is not None and num(state, key) == state.fight.exchange


# Writing it -------------------------------------------------------------------------------------------------


def save(sim: Simulation, tag: str = "", **fields: Any) -> None:
    """These fields of the record take new values. `intents`, `own`, `rested` and `closed` go beside them."""
    beside: dict[str, Any] = {k: fields.pop(k) for k in ("intents", "own", "rested", "closed") if k in fields}
    kept = of(sim.state)
    plain = {k: _plain(v) for k, v in fields.items() if kept is None or v != getattr(kept, k)}
    if plain or beside or tag:
        more = {"tag": tag} if tag else {}
        sim.emit(CHANGED, {**({"set": plain} if plain else {}), **beside, **more})


def _plain(value: Any) -> Any:
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else value


def note(sim: Simulation, words: str) -> None:
    """A Ledger line, and nothing else."""
    save(sim, words)


def set_num(sim: Simulation, key: str, to: int, tag: str = "") -> None:
    kept = of(sim.state)
    assert kept is not None
    nums = {k: n for k, n in {**kept.nums, key: to}.items() if n}
    if nums != kept.nums:
        save(sim, tag, nums=nums)


def set_word(sim: Simulation, key: str, to: str, tag: str = "") -> None:
    kept = of(sim.state)
    assert kept is not None
    words = {k: w for k, w in {**kept.words, key: to}.items() if w}
    if words != kept.words:
        save(sim, tag, words=words)


def on_foe(sim: Simulation, foe: Foe, **nums: int) -> None:
    kept = of(sim.state)
    assert kept is not None
    row = {k: n for k, n in {**kept.foes.get(foe.id, {}), **nums}.items() if n}
    save(sim, foes={**{i: r for i, r in kept.foes.items() if i != foe.id}, foe.id: row})


def cut(sim: Simulation, percent: int, foe: Foe | None = None, turns: int = 1) -> None:
    """From this turn on, for so many turns, so much less damage from this foe's attacks, or every foe's."""
    kept, now = of(sim.state), turn(sim.state)
    assert kept is not None
    row = UniqueCut(foe=foe.id if foe is not None else "", first=now, last=now + turns - 1, percent=percent)
    save(sim, cuts=[*kept.cuts, row])


def due(sim: Simulation, row: UniqueDue) -> None:
    kept = of(sim.state)
    assert kept is not None
    save(sim, due=[*kept.due, row])


# Reading it -------------------------------------------------------------------------------------------------


def foe_num(state: GameState, foe: Foe, key: str) -> int:
    kept = of(state)
    return kept.foes.get(foe.id, {}).get(key, 0) if kept is not None else 0


def _asleep(state: GameState, foe: Foe) -> bool:
    until = foe_num(state, foe, "sleep")
    return until >= turn(state) and foe.hp >= foe_num(state, foe, "sleep_hp")


def _alone(state: GameState) -> bool:
    assert state.fight is not None
    return len(state.fight.standing) == 1


def leashed(state: GameState, foe: Foe) -> bool:
    """It can't attack this turn, as the character has not attacked it."""
    kept = of(state)
    if kept is None or foe_num(state, foe, "leash") != turn(state):
        return False
    moves = kept.now.moves if kept.now is not None else []
    return not any(m.move == "attack" and m.target == foe.id for m in moves)


def masked(state: GameState, foe: Foe) -> bool:
    """Its next attack goes for another foe."""
    return bool(foe_num(state, foe, "mask")) and not _alone(state)


def blow(state: GameState, data: GameData, foe: Foe, points: int) -> int:
    """What the foe's attack still does, in points (`combat.blow_percent`)."""
    kept = of(state)
    if kept is None or not points:
        return points
    if _asleep(state, foe) or leashed(state, foe) or masked(state, foe):
        return 0
    now, left = turn(state), float(points)
    for row in kept.cuts:
        if row.first <= now <= row.last and row.foe in ("", foe.id):
            left = left * (100 - row.percent) / 100
    if foe_num(state, foe, "half") or foe_num(state, foe, "mask"):  # Its next attack, whenever it comes.
        left /= 2
    if foe_num(state, foe, "dust"):
        left = left * 2 / 3
    if foe_num(state, foe, "dare"):
        left = left * 5 / 4
    if num(state, "mountain") >= now:
        most = max(1, state.max_hp * CAP // 100)
        left = min(left, 100 * most // data.combat.hp_at(state.tier))  # `blow_cost` rounds up.
    return max(0, int(left + 0.5))


def means(state: GameState, foe: Foe, intent: str) -> str:
    """What the foe shows for the next turn: what it could not do in this one (Weight), else its own idea."""
    return foe.intent if state.fight is not None and foe_num(state, foe, "weight") == turn(state) else intent


def size(state: GameState) -> int:
    """How big the next attack that hits is, in percent of its usual damage."""
    kept = of(state)
    if kept is None:
        return 100
    return (100 + 100 * bool(kept.nums.get("blaze"))) * (100 + 50 * bool(kept.nums.get("impact"))) // 100


def through(state: GameState) -> bool:
    """Whether the next attack goes through a block."""
    return bool(num(state, "impact"))


def sure(state: GameState, move: str) -> str:
    """Why this move can't fail, or nothing."""
    return "Shield" if move == "guard" and num(state, "shield") else ""


def free(state: GameState, skill: Skill) -> bool:
    """Whether this use of the skill has no price and no wait: one kept on ice, or one never learned."""
    kept = of(state)
    if kept is None:
        return False
    once = kept.words.get("memory") if not kept.nums.get("memory_used") else None
    return skill.id in (kept.words.get("keepsake"), once)


def twice(state: GameState) -> str:
    """The name of what makes the next roll of the fight two, with the better one kept."""
    return DOUBLE if num(state, "double") else ""


def next_roll(state: GameState) -> int | None:
    """The number that is used again, once the player has said so (Refrain)."""
    return num(state, "die") or None if num(state, "die_called") else None


def tooled(state: GameState) -> bool:
    """Whether this trick is done with the thing that was made for it, so it works (Tool)."""
    return this_turn(state, "tool_now")


def favour(state: GameState) -> bool:
    return bool(num(state, "favour"))

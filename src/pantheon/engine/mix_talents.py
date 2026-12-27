"""The two Talents for any mix of affinities (MF7.S11, D-216; docs/specs/pathfinder.md): Moving Spark, called
on with a move, and Three in a Row, which works by itself. Their rows are in `world/data/adapted/s11.yaml`.

Where the spark sits is kept for good in `GameState.skill_notes`. What each turn's skills were of is in
`Fight.used_affinities`. A skill of two affinities counts as either, and one of none as nothing. `tools`,
`adapted_talents` and `talent_draw` call these.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
from typing import TYPE_CHECKING

from pantheon.engine import affinity, talent_ways, talents
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, Talent

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

SPARK = "spark"  # `talents.CALLED`.
_SPARK, _ROW = KINDS = ("moving_spark", "three_in_row")  # The kinds `fits` answers for.
ROW = "row"  # The act of the `talent_used` that Three in a Row makes.
_TURNS = 3
_LAST = "row_at"  # In `Fight.talent_marks`: the turn of its last use, from where a second row counts (D-257).


def fits(state: GameState, data: GameData, chosen: Talent, skills: Sequence[Skill]) -> bool:
    """Whether the character has the mix one of these needs; any other kind does not ask. `skills` are those
    held and those on open offers, as for every Talent (D-197)."""
    if chosen.kind not in KINDS:
        return True
    mine, need = set(affinity.awake(state)) if affinity.on(state) else set(), int(str(chosen.params["mix"]))
    if len(mine) < need:
        return False
    from pantheon.engine.talent_draw import in_fights  # It imports this module.

    fighting = [s for s in skills if in_fights(data, s)]
    if chosen.kind == _SPARK:  # Something it would have to wait for.
        return any(s.cooldown and mine & set(s.affinities) for s in fighting)
    return len(mine & {a for s in fighting for a in s.affinities}) >= need


# Moving Spark -----------------------------------------------------------------------------------------------


def sits(state: GameState, data: GameData) -> str | None:
    """The affinity the spark sits in: the strongest until it has moved."""
    if not affinity.on(state) or one(state, data, _SPARK) is None:
        return None
    mine = affinity.awake(state)
    kept = state.skill_notes.get(_SPARK, {}).get("at")
    return str(kept) if kept in mine else next(iter(affinity.strongest(state)), None)


def goes_to(state: GameState, data: GameData, args: FightMove) -> str:
    """Where it goes next: the affinity named, or the only other one."""
    stays = talent_ways.grew(state, data, _SPARK, 2)  # Once a fight it may stay where it is (D-257).
    may_stay = stays is not None and not talent_ways.spent(state, stays, 2)
    others = [a for a in affinity.awake(state) if may_stay or a != sits(state, data)]
    wanted = (args.talent_affinity or "").strip().lower()
    if not wanted and len(others) == 1:
        return others[0]
    found = next((a for a in others if wanted in (a, data.affinities.label(a).lower())), None)
    if found is None:
        raise Rejected(f"talent_affinity says where the spark goes next: one of {', '.join(others)}")
    return found


def check_spark(state: GameState, data: GameData, args: FightMove, name: str, skill: Skill | None) -> None:
    """Refuse a call on it that cannot be, from state alone (GAME-02)."""
    at = sits(state, data)
    if skill is None or not state.cooldowns.get(skill.id):
        raise Rejected(f"{name} is for a skill that is still waiting")
    if at not in skill.affinities:
        where = data.affinities.label(at) if at is not None else "no affinity"
        raise Rejected(f"the spark sits in {where}, and {skill.name} is not of it")
    goes_to(state, data, args)


def move_spark(sim: Simulation, args: FightMove, name: str) -> str:
    """The waiting skill is used, and the spark moves on. Returns the words."""
    to = goes_to(sim.state, sim.rules.data, args)
    held = one(sim.state, sim.rules.data, _SPARK)
    if held is not None and to == sits(sim.state, sim.rules.data):
        talent_ways.spend(sim, held, 2, "the spark stays where it is")
        return f"{name}: the wait is skipped, and the spark stays in {sim.rules.data.affinities.label(to)}."
    label = sim.rules.data.affinities.label(to)
    sim.emit(
        "skill_noted", {"skill": _SPARK, "set": {"at": to}, "tag": f"{name}: the spark is in {label} now"}
    )
    return f"{name}: the wait is skipped, and the spark goes to {label}."


# Three in a Row ---------------------------------------------------------------------------------------------


def third(state: GameState, data: GameData, skill: Skill | None) -> Held | None:
    """The Talent, still unspent, if this skill, used now, is the third of three turns in a row that each had
    one of a different affinity."""
    fight, held = state.fight, one(state, data, _ROW)
    if fight is None or skill is None or held is None or not talents.fight_left(state, held):
        return None
    turns = _before(state, held)
    return held if any(len(set(row)) == _TURNS for row in product(skill.affinities, *turns)) else None


def _before(state: GameState, held: Held) -> list[list[str]]:
    """The affinities of the last turns of the row, the latest first. One turn with a plain attack or a guard
    may stand between for a Talent that has grown so, and nothing from before its last use counts, but for
    the skill it was used on (D-257)."""
    turns: list[list[str]] = []
    fight, gaps = state.fight, int(held.way(1))
    assert fight is not None
    turn, first = fight.exchange - 1, max(1, fight.talent_marks.get(_LAST, 0))
    while turn >= first and len(turns) < _TURNS - 1:
        used = fight.used_affinities.get(turn)
        if used == [] and gaps:
            gaps -= 1
        else:
            turns.append(used or [])
        turn -= 1
    return [*turns, *([[]] * (_TURNS - 1 - len(turns)))]


def noted(sim: Simulation, skill: Skill | None, move: str = "") -> None:
    """A skill has been used, whatever came of it: this turn had its affinities. A plain attack or a guard is
    noted too, as a turn with none, for a row that may have one in it (D-257)."""
    state = sim.state
    if state.fight is None:
        return
    if skill is None or not skill.affinities:
        plain = skill is None and move in ("attack", "guard")
        if plain and talent_ways.grew(state, sim.rules.data, _ROW, 1) is not None:
            sim.emit("affinities_used", {"exchange": state.fight.exchange, "affinities": []})
        return
    if one(state, sim.rules.data, _ROW) is not None:
        sim.emit("affinities_used", {"exchange": state.fight.exchange, "affinities": list(skill.affinities)})


def lands(sim: Simulation, held: Held) -> None:
    """The third one gets the best result: the Talent's use is spent."""
    sim.emit("talent_used", {"talent": held.id, "name": held.label, "act": ROW})
    if held.way(2) and sim.state.fight is not None:
        sim.emit("talent_marked", {"set": {_LAST: sim.state.fight.exchange}})


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent holds at this moment, after its rule on the sheet, with a space in front."""
    if held.kind == _SPARK and (at := sits(state, data)) is not None:
        return f" The spark is in {data.affinities.label(at)} now."
    fight = state.fight
    if held.kind != _ROW or fight is None:
        return ""
    if not talents.fight_left(state, held):
        return " Spent for this fight."
    last, before = _before(state, held)
    if not last:
        return " No turn in the row yet."
    said = [" or ".join(data.affinities.label(a) for a in turn) for turn in (before, last) if turn]
    two = bool(before) and any(a != b for a, b in product(before, last))
    return f" In the row: {', then '.join(said if two else said[-1:])}."

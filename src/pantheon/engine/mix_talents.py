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

from pantheon.engine import affinity, talents
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, Talent

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

SPARK = "spark"  # `talents.CALLED`.
_SPARK, _ROW = KINDS = ("moving_spark", "three_in_row")  # The kinds `fits` answers for.
ROW = "row"  # The act of the `talent_used` that Three in a Row makes.
_TURNS = 3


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
    if talents.kind(state, data) != _SPARK or not affinity.on(state):
        return None
    mine = affinity.awake(state)
    kept = state.skill_notes.get(_SPARK, {}).get("at")
    return str(kept) if kept in mine else next(iter(affinity.strongest(state)), None)


def goes_to(state: GameState, data: GameData, args: FightMove) -> str:
    """Where it goes next: the affinity named, or the only other one."""
    others = [a for a in affinity.awake(state) if a != sits(state, data)]
    wanted = (args.talent_affinity or "").strip().lower()
    if not wanted and len(others) == 1:
        return others[0]
    found = next((a for a in others if wanted in (a, data.affinities.label(a).lower())), None)
    if found is None:
        raise Rejected(f"talent_affinity says where the spark goes next: one of {', '.join(others)}")
    return found


def check_spark(state: GameState, data: GameData, args: FightMove, skill: Skill | None) -> None:
    """Refuse a call on it that cannot be, from state alone (GAME-02)."""
    name, at = talents.label(state, data), sits(state, data)
    if skill is None or not state.cooldowns.get(skill.id):
        raise Rejected(f"{name} is for a skill that is still waiting")
    if at not in skill.affinities:
        where = data.affinities.label(at) if at is not None else "no affinity"
        raise Rejected(f"the spark sits in {where}, and {skill.name} is not of it")
    goes_to(state, data, args)


def move_spark(sim: Simulation, args: FightMove, name: str) -> str:
    """The waiting skill is used, and the spark moves on. Returns the words."""
    to = goes_to(sim.state, sim.rules.data, args)
    label = sim.rules.data.affinities.label(to)
    sim.emit(
        "skill_noted", {"skill": _SPARK, "set": {"at": to}, "tag": f"{name}: the spark is in {label} now"}
    )
    return f"{name}: the wait is skipped, and the spark goes to {label}."


# Three in a Row ---------------------------------------------------------------------------------------------


def third(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether this skill, used now, is the third of three turns in a row that each had one of a different
    affinity, with the Talent still unspent."""
    fight = state.fight
    if fight is None or skill is None or talents.kind(state, data) != _ROW:
        return False
    if fight.talent_uses >= int(talents.params(state, data)["uses"]):
        return False
    turns = [fight.used_affinities.get(fight.exchange - n, []) for n in range(1, _TURNS)]
    return any(len(set(one)) == _TURNS for one in product(skill.affinities, *turns))


def noted(sim: Simulation, skill: Skill | None) -> None:
    """A skill has been used, whatever came of it: this turn had its affinities."""
    state = sim.state
    if state.fight is None or skill is None or not skill.affinities:
        return
    if talents.kind(state, sim.rules.data) == _ROW:
        sim.emit("affinities_used", {"exchange": state.fight.exchange, "affinities": list(skill.affinities)})


def lands(sim: Simulation) -> None:
    """The third one gets the best result: the Talent's use is spent."""
    name = talents.label(sim.state, sim.rules.data)
    sim.emit("talent_used", {"talent": sim.state.talent, "name": name, "act": ROW})


def now(state: GameState, data: GameData) -> str:
    """What the Talent holds at this moment, after its rule on the sheet, with a space in front."""
    if (at := sits(state, data)) is not None:
        return f" The spark is in {data.affinities.label(at)} now."
    fight = state.fight
    if talents.kind(state, data) != _ROW or fight is None:
        return ""
    if fight.talent_uses >= int(talents.params(state, data)["uses"]):
        return " Spent for this fight."
    last, before = (fight.used_affinities.get(fight.exchange - n, []) for n in (1, 2))
    if not last:
        return " No turn in the row yet."
    said = [" or ".join(data.affinities.label(a) for a in turn) for turn in (before, last) if turn]
    two = bool(before) and any(a != b for a, b in product(before, last))
    return f" In the row: {', then '.join(said if two else said[-1:])}."

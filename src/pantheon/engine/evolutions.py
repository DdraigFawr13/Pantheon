"""Evolutions for characters with affinities (MF23.S6, D-327; docs/specs/evolutions.md).

From Level 8 the player picks two of their most used skills. After the Level 10 Trial they choose one of four
evolutions: two for the first skill, one for the second, and one that joins both. The four are rows of
`world/data/skill_evolutions.yaml`, written for that character's skills; their rules are in
`engine/own/evolutions.py`. Until all of them are written the choice waits, and nothing is stored about it:
whether it is open is worked out from the state (`is_open`), so writing them opens it between two turns.

An evolution is no growth. It takes no place in `GameState.skill_growth`, and Rewrite It never gives one.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from pantheon.engine import affinity, weapon_magic
from pantheon.engine.checks import adds
from pantheon.engine.state import STATS, EvolvedSkill, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, SkillEvolution

FURTHER, NEW, JOINED = "further", "new", "joined"
COPY = "copy_weapon"  # Its weapon is one more shape of Conjure Weapon's (`own/conjuring.py`).
PICKS = 2
BODY = ("vigor", "agility")  # What a weapon attack rolls, whatever skill made or sharpened the weapon.


class Place(NamedTuple):
    """One of the evolutions a character is offered: whose it is, and its row once it is written."""

    skills: tuple[str, ...]
    row: SkillEvolution | None


def held(state: GameState, data: GameData) -> list[SkillEvolution]:
    """The evolutions at work: those whose skills the character still has."""
    table = data.skill_evolutions
    if not state.skill_evolutions or table is None or not affinity.on(state):
        return []
    mine = {e.id for e in state.skill_evolutions if all(s in state.skills for s in e.skills)}
    return [r for r in table.rows if r.id in mine]


def row_of(data: GameData, evolution: str) -> SkillEvolution | None:
    table = data.skill_evolutions
    return next((r for r in table.rows if r.id == evolution), None) if table is not None else None


def has(state: GameState, evolution: str) -> bool:
    return any(e.id == evolution and all(s in state.skills for s in e.skills) for e in state.skill_evolutions)


def of_skill(state: GameState, data: GameData, skill_id: str) -> list[SkillEvolution]:
    """Those this skill has, a joined one under both of its skills."""
    return [r for r in held(state, data) if skill_id in r.skills]


def text(row: SkillEvolution) -> str:
    """What it does, in a fight and outside one."""
    return " ".join(sentences(row))


def sentences(row: SkillEvolution) -> list[str]:
    """The same for a card: what it is first, then each thing it does, and the use outside a fight last."""
    shown = {k: adds(n) if k == "chances" else n for k, n in row.params.items()}
    return [*re.split(r"(?<=\.) ", row.text.format(**shown)), f"Outside a fight: {row.outside}"]


# Picking the two skills -------------------------------------------------------------------------------------


def _can_grow(state: GameState, data: GameData, skill_id: str) -> bool:
    from pantheon.engine.traits import plain_skill

    skill = plain_skill(state, data, skill_id)
    return skill is not None and skill.pool is not None and skill.form is not None


def most_used(state: GameState, data: GameData) -> list[str]:
    """The skills to pick from: the most successful uses first, then the one learned first."""
    table = data.skill_evolutions
    able = [s for s in state.skills if _can_grow(state, data, s)]
    able.sort(key=lambda s: -state.skill_clean_uses.get(s, 0))  # Stable, and `skills` is in order learned.
    return able[: table.shown] if table is not None else []


def _begun(state: GameState, data: GameData) -> bool:
    """Whether this character picks at all now: one evolution only, until the next Tier's are designed."""
    table = data.skill_evolutions
    if table is None or not affinity.on(state) or state.skill_evolutions:
        return False
    return state.level >= table.from_level or state.tier >= table.from_tier


def to_pick(state: GameState, data: GameData) -> list[str]:
    """The skills the next pick chooses from; none when nothing is to be picked now."""
    if not _begun(state, data) or state.fight is not None or len(state.evolution_picks) >= PICKS:
        return []
    return [s for s in most_used(state, data) if s not in state.evolution_picks]


def pick(sim: Simulation, choice: str) -> None:
    """A player command: the first skill, then the second. The picks stand, as writing starts with them."""
    able, choice = to_pick(sim.state, sim.rules.data), choice.strip().lower()
    if not able:
        raise Rejected("no skill is to be picked for an evolution now")
    if choice not in able:
        raise Rejected(f"choose one of {', '.join(able)}")
    sim.emit("evolution_picked", {"skill": choice, "place": len(sim.state.evolution_picks) + 1})


# The four ---------------------------------------------------------------------------------------------------


def places(state: GameState, data: GameData) -> list[Place]:
    """What the picked skills are offered, written or not: nothing before the picks are made."""
    table, picks = data.skill_evolutions, state.evolution_picks
    if table is None or not picks or not _begun(state, data):
        return []
    own = [r for r in table.rows if r.skills == (picks[0],)]
    found = [Place((picks[0],), next((r for r in own if r.kind == k), None)) for k in (FURTHER, NEW)]
    if len(picks) == PICKS:
        theirs = (r for r in table.rows if r.skills == (picks[1],))
        both = (r for r in table.rows if r.kind == JOINED and {*r.skills} == {*picks})
        found += [Place((picks[1],), next(theirs, None)), Place((picks[0], picks[1]), next(both, None))]
    return found


def missing(state: GameState, data: GameData) -> list[Place]:
    """The ones still to be written."""
    return [p for p in places(state, data) if p.row is None]


def is_open(state: GameState, data: GameData) -> bool:
    """Whether the player may choose now: the Trial passed, both picks made, and all of them written."""
    table = data.skill_evolutions
    if table is None or state.tier < table.from_tier or state.fight is not None or to_pick(state, data):
        return False
    found = places(state, data)
    return bool(found) and all(p.row is not None for p in found)


def choose(sim: Simulation, choice: str) -> None:
    """A player command: one of them, for good."""
    state, data = sim.state, sim.rules.data
    if not is_open(state, data):
        raise Rejected("no evolution can be chosen now")
    rows, choice = [p.row for p in places(state, data) if p.row is not None], choice.strip().lower()
    row = next((r for r in rows if r.id == choice), None)
    if row is None:
        raise Rejected(f"choose one of {', '.join(r.id for r in rows)}")
    sim.emit("skill_evolved", {"evolution": row.id, "skills": list(row.skills), "tier": state.tier})
    if len(able := stats(state, data, row.skills)) == 1:
        choose_stat(sim, able[0])


# Its stat ---------------------------------------------------------------------------------------------------


def rolls(data: GameData, skill: Skill) -> tuple[str, ...]:
    """The stats a check with this skill can roll (`traits.rolled_stat`)."""
    if skill.weapon is not None or weapon_magic.makes(skill):
        return BODY
    of = data.affinity_rules.stat_of
    return tuple(dict.fromkeys(of[a] for a in skill.affinities if a in of)) or STATS


def stats(state: GameState, data: GameData, skills: tuple[str, ...]) -> list[str]:
    from pantheon.engine.traits import plain_skill

    found = [rolls(data, s) for i in skills if (s := plain_skill(state, data, i)) is not None]
    return [s for s in STATS if any(s in f for f in found)]


def unplaced(state: GameState) -> EvolvedSkill | None:
    """The evolution whose bonus still waits for its stat."""
    return next((e for e in state.skill_evolutions if e.stat is None), None)


def stat_options(state: GameState, data: GameData) -> list[str]:
    waits = unplaced(state)
    return stats(state, data, tuple(waits.skills)) if waits is not None and state.fight is None else []


def choose_stat(sim: Simulation, choice: str) -> None:
    """A player command: which of the stats that the evolved skill rolls goes up."""
    able, table = stat_options(sim.state, sim.rules.data), sim.rules.data.skill_evolutions
    choice = choice.strip().lower()
    if not able or table is None:
        raise Rejected("no evolution waits for a stat")
    if choice not in able:
        raise Rejected(f"choose one of {', '.join(able)}")
    sim.emit("evolution_stat", {"stat": choice, "bonus": table.bonus})

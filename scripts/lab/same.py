"""Which skills have the same rule, as the owner's review of 2026-12-26 counted them (D-251).

Two skills are copies when they are the same sort of move and their effects are the same once the numbers are
taken away. A skill with a rule of its own is a copy of nothing. The count covers what a character on the
affinity rules can meet.
"""

from __future__ import annotations

import json
from collections import defaultdict

from pantheon.world.schemas import GameData, Skill

SORT = {"bolt": "attack", "strike": "attack", "ward": "block", "guard": "block", "wall": "block"}
OWN, ALONE, COPY, PLAIN, OUTSIDE = (
    "a rule of its own",
    "a shared effect, alone in its form",
    "a copy",
    "nothing beyond its form",
    "no rule in a fight",
)


def can_meet(data: GameData) -> list[Skill]:
    return [
        s
        for s in data.skills_on(True)
        if not (s.cut or s.path or s.evolution)
        and s.id not in data.adapted.closed
        and (s.affinity or s.id in data.martial_affinities or s.rarity == "common")
    ]


def shape(data: GameData, skill: Skill) -> tuple[str, tuple[tuple[str, str], ...]]:
    """The sort of move and what its effects do, with no numbers."""
    parts = []
    ally = data.ally_skills.skills.get(skill.id)
    if ally and ally.part:
        parts.append(("companion", str(ally.part)))
    for row in (data.effect_of(e) for e in skill.effects):
        assert row is not None
        words = {k: v for k, v in row.params.items() if isinstance(v, bool) or not isinstance(v, int | float)}
        parts.append(
            (row.kind, skill.id if row.kind == "own" else json.dumps(words, sort_keys=True, default=str))
        )
    return SORT.get(str(skill.form), str(skill.form)), tuple(sorted(parts))


def families(data: GameData) -> dict[tuple[str, tuple[tuple[str, str], ...]], list[Skill]]:
    found = defaultdict(list)
    for skill in can_meet(data):
        found[shape(data, skill)].append(skill)
    return found


def kind_of(data: GameData, skill: Skill, copies: int) -> str:
    kinds = {row.kind for e in skill.effects if (row := data.effect_of(e)) is not None}
    if "own" in kinds:
        return OWN
    ally = data.ally_skills.skills.get(skill.id)
    if not kinds and not (ally and ally.part):
        return OUTSIDE if skill.form in ("shape", "sense") else PLAIN
    return COPY if copies else ALONE


def copies_of(data: GameData, skill: Skill) -> list[Skill]:
    """The other skills a character can meet with the same rule; none for one that has only its form."""
    ally = data.ally_skills.skills.get(skill.id)
    if not skill.effects and not (ally and ally.part):
        return []
    return [s for s in families(data)[shape(data, skill)] if s.id != skill.id]

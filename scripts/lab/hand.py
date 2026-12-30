"""Which skills a tested skill is played beside, and the character who holds them.

A skill is judged in a hand, because most do little alone: what it builds, another spends. The hand is the
smallest kit of `balance_kits.py` that holds it; a skill in no kit gets its affinity's plain attack and ward,
the skills it needs first, and one that leaves what it asks for. A draft may name its own hand with `with`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import balance_kits
from kit_base import Kit

from pantheon.engine import own_paths
from pantheon.engine.talent_draw import leaves, leaves_condition
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.usable import MARKS, _asks_for, attacks
from pantheon.world.lookup import row_of
from pantheon.world.schemas import GameData, Skill

FIGHT_FORMS = ("bolt", "strike", "ward", "guard", "wall", "mend", "bind", "sense", "move")
GUARDS = ("ward", "guard", "wall")
MARTIAL_STAT = "vigor"


@dataclass(frozen=True)
class Hand:
    skills: tuple[str, ...]
    stat: str
    level: int
    kit: str = ""  # The kit it came from, if one held the skill.


def skill_of(data: GameData, skill_id: str) -> Skill:
    found = row_of(data.skills_on(True), skill_id)
    assert found is not None, skill_id
    return found


def home_of(data: GameData, skill: Skill) -> str:
    """The affinity it is played with: its own, or the first that opens a weapon skill."""
    mapped = data.martial_affinities.get(skill.id, ())
    return skill.affinity or (mapped[0] if mapped else "iron")


def _today(affinity: str) -> Kit | None:
    return next((k for k in balance_kits.KITS if k.affinity == affinity and k.today), None)


def _basics(data: GameData, affinity: str) -> list[str]:
    """The affinity's plain attack and ward: its today kit's, or for one with no kit yet its first of each."""
    if (kit := _today(affinity)) is not None:
        return list(kit.skills)
    mine = [
        s
        for s in data.skills_on(True)
        if s.affinity == affinity and s.rarity == "common" and s.tier == 1
        if not (s.needs or s.joins or s.cut)
    ]
    first = [next((s.id for s in mine if attacks(data, s)), None)]
    first.append(next((s.id for s in mine if s.form in GUARDS), None))
    return [s for s in first if s is not None]


def _near(data: GameData, skill: Skill) -> list[Skill]:
    """The skills that could stand beside it, its own affinities' and common ones first."""
    every = [s for s in data.skills_on(True) if s.tier <= skill.tier and not (s.needs or s.cut or s.joins)]
    return sorted(every, key=lambda s: (s.affinity not in skill.affinities, s.rarity != "common"))


def _helpers(data: GameData, skill: Skill, held: Sequence[str]) -> list[str]:
    """What it cannot do without: the skill it needs, and one that leaves each condition it asks for."""
    found = []
    needs = skill.needs
    while needs is not None and needs not in found:
        found.append(needs)
        needs = skill_of(data, needs).needs
    for asked in sorted(_asks_for(data, skill)):
        gives = lambda s: leaves_condition(data, s) if asked == MARKS else leaves(data, s, asked)  # noqa: E731, B023
        if any(gives(skill_of(data, s)) for s in [skill.id, *held, *found]):
            continue
        found += [s.id for s in _near(data, skill) if gives(s)][:1]
    return found


def hand_of(data: GameData, skill_id: str, given: Mapping[str, Sequence[str]] | None = None) -> Hand:
    """The hand a skill is judged in; `given` names one for a draft, by its id."""
    skill = skill_of(data, skill_id)
    today = _today(home_of(data, skill))
    stat = MARTIAL_STAT if skill.affinity is None else today.stat if today is not None else "intellect"
    level = 1 + 10 * (skill.tier - 1)
    if given is not None and skill_id in given:
        return Hand(tuple(dict.fromkeys((*given[skill_id], skill_id))), stat, level)
    kits = [k for k in balance_kits.KITS if skill_id in k.skills and not k.apart]
    if kits:
        kit = min(kits, key=lambda k: (bool(k.meals or k.rested or k.drawn), len(k.skills), k.name))
        if len(kit.skills) > 1:
            return Hand(kit.skills, kit.stat, level, kit.name)
    held = [s for s in _basics(data, home_of(data, skill)) if s != skill_id]
    return Hand(tuple(dict.fromkeys((*held, *_helpers(data, skill, held), skill_id))), stat, level)


def with_help(data: GameData, hand: Hand, skill_id: str, refused: str) -> Hand:
    """The hand and a skill that leaves the condition the engine's refusal names, if it names one: a rule
    written in code may ask for what no row of its data says."""
    named = next((c.id for c in data.conditions if re.search(rf"\b{re.escape(c.name)}\b", refused)), None)
    if named is None or any(leaves(data, skill_of(data, s), named) for s in hand.skills if s != skill_id):
        return hand
    more = [s.id for s in _near(data, skill_of(data, skill_id)) if leaves(data, s, named)][:1]
    return Hand(tuple(dict.fromkeys((*more, *hand.skills))), hand.stat, hand.level)


def character(rules: Rules, hand: Hand, seed: int) -> Simulation:
    """A new character on the affinity rules who holds the hand and nothing else, all at rank 1."""
    kit = Kit("lab", "", hand.skills, lambda *_: [], "", stat=hand.stat)
    sim = balance_kits.build(rules, kit, seed, hand.level)
    for skill_id in hand.skills:
        for affinity in skill_of(rules.data, skill_id).affinities:
            sim.state.affinities.setdefault(affinity, 1)
    sim.state.own_carried = [t.id for t in own_paths.started(sim.state, rules.data)][-own_paths.CARRIED :]
    sim.state.xp = -(10**9)  # No level comes in the middle of a fight, which would change what is measured.
    return sim

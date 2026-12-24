"""Which paths a character has started, may learn from and carries (MP3.S2, D-199; docs/specs/affinity-own.md,
"Paths: opening and carrying").

A path is a row of `world/data/own_things.yaml`. This module only reads the state; it is apart from
`engine/own/`, which holds the rules, because `affinity.closed_to` and `magic.apply_condition` ask it too.
Whether the character is on the affinity ruleset at all is the caller's question.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import GameState
from pantheon.world.lookup import once
from pantheon.world.schemas import GameData, OwnThing, Skill

CARRIED = 2  # Paths whose rules run, at most.
OPENS = 2  # Skills of one path that open the affinity's other one.


@once
def _paths_of(rows: tuple[OwnThing, ...]) -> dict[str, list[OwnThing]]:
    """The paths each skill belongs to, in the order of the data."""
    found: dict[str, list[OwnThing]] = {}
    for path in rows:
        for skill in dict.fromkeys(path.skills):
            found.setdefault(skill, []).append(path)
    return found


def started(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths with a skill learned, in the order each one's first was. One a guest lends starts none."""
    paths = _paths_of(data.own_things)
    return list({t.id: t for s in state.skills if s in paths for t in paths[s]}.values())


def carried(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths carried: those the player chose, then the others started, first come, while there is room."""
    have = {t.id: t for t in started(state, data)}
    order = [*(p for p in state.own_carried if p in have), *(p for p in have if p not in state.own_carried)]
    return [have[p] for p in order[:CARRIED]]


def stepped(state: GameState, data: GameData, start: bool = False) -> OwnThing | None:
    """The path a Talent moves by a step: the first one carried that has one. `start`: that has one as a fight
    begins (MP3.S13)."""
    wanted = ("any",) if start else ("any", "later")
    return next((t for t in carried(state, data) if t.step in wanted), None)


def is_open(state: GameState, data: GameData, path: OwnThing) -> bool:
    """Whether its skills may be learned: it is started, no path of its affinity is, or two skills of the
    other one are held."""
    if path.second_affinity and not any(a != path.affinity for a in state.affinities):
        return False
    held = {
        t.id: sum(s in state.skills for s in t.skills) for t in data.own_things if t.affinity == path.affinity
    }
    return held[path.id] > 0 or not any(held.values()) or any(n >= OPENS for n in held.values())


def stops_foes(state: GameState, data: GameData) -> bool:
    """Whether this character has what may stop a foe under the rule against locking one: a path that is
    carried, or a joined skill (MP3.S11). Only for them is it noted when a foe was stopped."""
    return bool(carried(state, data) or joined(state, data))


@once
def _joined_among(rows: tuple[Skill, ...]) -> tuple[Skill, ...]:
    return tuple(s for s in rows if s.joins is not None)


@once
def _joined_ids(rows: tuple[Skill, ...]) -> frozenset[str]:
    return frozenset(s.id for s in _joined_among(rows))


def joined_skills(data: GameData) -> tuple[Skill, ...]:
    """Every joined skill in the data."""
    return _joined_among(data.skills)


def joined(state: GameState, data: GameData) -> list[Skill]:
    """The joined skills the character can use now: learned, or lent by a guest."""
    ids = _joined_ids(data.skills)
    if ids.isdisjoint(state.skills) and ids.isdisjoint(state.guest_skills):
        return []  # Nearly everyone, and a fight asks many times a turn.
    return [s for s in joined_skills(data) if s.id in state.skills or s.id in state.guest_skills]


def joinable(state: GameState, data: GameData) -> list[Skill]:
    """The joined skills a full rest may offer now: both affinities awake, a skill learned from each side that
    is no cheap basic nor a joined one, and the path it leans on started, if it leans on one."""
    basics, begun = data.basic_ids(), {t.id for t in started(state, data)}
    rows = {**state.invented, **{s.id: s for s in data.skills}}
    sides = {
        rows[i].affinity for i in state.skills if i in rows and i not in basics and rows[i].joins is None
    }
    return [
        s
        for s in joined_skills(data)
        if s.id not in (*state.skills, *state.forgotten)
        and all(a in sides and a in state.affinities for a in s.affinities)
        and (s.leans is None or s.leans in begun)
    ]


def path_of(data: GameData, skill: Skill) -> OwnThing | None:
    """The path a skill belongs to, if it has one."""
    return next(iter(_paths_of(data.own_things).get(skill.id, ())), None)


def screen(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The page's Paths card, and the list to choose the two from while a full rest leaves it open (D-203)."""
    mine = started(state, data)
    if not mine:
        return None
    up, names, label = carried(state, data), {s.id: s.name for s in data.skills}, data.affinities.label
    choice = len(mine) > CARRIED
    if not choice:
        when = "You carry every path you have. With a third, you choose two after a full rest."
    elif state.own_swap:
        when = "You can change them now, until your next fight or the next day."
    else:
        when = "You can change them after a full rest, until your next fight or the next day."
    return {
        "open": choice and state.own_swap,
        "when": when,
        "list": [
            {
                "id": t.id,
                "name": t.name,
                "affinity": label(t.affinity),
                "does": t.short,
                "rule": t.text,
                "carried": t in up,
                # Its skills that can't be used without it: those older than the paths still can.
                "idle": [names[s] for s in t.skills if s in state.usable_skills and s not in t.older],
            }
            for t in mine
        ],
        "both": [
            {"affinity": label(t.affinity), "ids": pair, "gives": t.meets}
            for t in mine
            if t.meets and len(pair := [o.id for o in mine if o.affinity == t.affinity]) == CARRIED
        ],
    }

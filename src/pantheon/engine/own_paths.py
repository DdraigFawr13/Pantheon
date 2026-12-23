"""Which paths a character has started, may learn from and carries (MP3.S2, D-199; docs/specs/affinity-own.md,
"Paths: opening and carrying").

A path is a row of `world/data/own_things.yaml`. This module only reads the state; it is apart from
`engine/own/`, which holds the rules, because `affinity.closed_to` and `magic.apply_condition` ask it too.
Whether the character is on the affinity ruleset at all is the caller's question.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, OwnThing, Skill

CARRIED = 2  # Paths whose rules run, at most.
OPENS = 2  # Skills of one path that open the affinity's other one.


def started(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths with a skill learned, in the order each one's first was. One a guest lends starts none."""
    learned = {s: n for n, s in enumerate(state.skills)}
    firsts = [(min((learned[s] for s in t.skills if s in learned), default=None), t) for t in data.own_things]
    return [t for _, t in sorted(((n, t) for n, t in firsts if n is not None), key=lambda f: f[0])]


def carried(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths carried: those the player chose, then the others started, first come, while there is room."""
    have = {t.id: t for t in started(state, data)}
    order = [*(p for p in state.own_carried if p in have), *(p for p in have if p not in state.own_carried)]
    return [have[p] for p in order[:CARRIED]]


def is_open(state: GameState, data: GameData, path: OwnThing) -> bool:
    """Whether its skills may be learned: it is started, no path of its affinity is, or two skills of the
    other one are held."""
    if path.second_affinity and not any(a != path.affinity for a in state.affinities):
        return False
    held = {
        t.id: sum(s in state.skills for s in t.skills) for t in data.own_things if t.affinity == path.affinity
    }
    return held[path.id] > 0 or not any(held.values()) or any(n >= OPENS for n in held.values())


def path_of(data: GameData, skill: Skill) -> OwnThing | None:
    """The path a skill belongs to, if it has one."""
    return next((t for t in data.own_things if skill.id in t.skills), None)

"""What the character knows of each creature, and the edge it gives (MF.S3, D-165).

A foe is a creature (a kind from `foes.yaml`, or the plain name the narrator gives) or a person. Knowledge
points come from bringing the creature down, settling it (D-189) and studying it; enough points make it
Known, then Mastered, and each adds a bonus to attacks, casts and settling aimed at one. People are never
studied and never give an edge.
"""

from __future__ import annotations

import re

from pantheon.engine.checks import Outcome
from pantheon.engine.state import Creature, Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

KNOWN_POINTS = 3
MASTERED_POINTS = 10
STUDY_POINTS = 2  # A foe brought down or settled is 1.
MAX_STUDIES = 2  # Successful studies that count: study alone makes a creature Known, never Mastered.
EDGES = {"known": 5, "mastered": 10}
_EDGE_MOVES = ("attack", "cast", "settle")
_ARTICLE = re.compile(r"^(?:the|an|a) ")
_MAX_LISTED = 20


def key_of(name: str) -> str:
    """One key per creature however its name is written: case, spaces, hyphens, article and a plural s."""
    words = _ARTICLE.sub("", " ".join(re.split(r"[\s_-]+", name.strip().casefold())))
    return (words[:-1] if words.endswith("s") and not words.endswith("ss") else words).replace(" ", "-")


def points(creature: Creature) -> int:
    return creature.down + creature.settled + STUDY_POINTS * creature.studies


def level_of(points_held: int) -> str | None:
    if points_held >= MASTERED_POINTS:
        return "mastered"
    return "known" if points_held >= KNOWN_POINTS else None


def edge(state: GameState, foe: Foe, move: str | None) -> tuple[str, int] | None:
    """The check bonus against this foe as (label, amount), for an attack, a cast or a settle
    aimed at it."""
    known = state.creatures.get(foe.creature or "")
    level = level_of(points(known)) if known is not None and move in _EDGE_MOVES else None
    return (f"{level.capitalize()} foe", EDGES[level]) if level else None


def meet(sim: Simulation, met: list[tuple[str, int, str | None, str | None]]) -> None:
    """Record a new fight's creatures, one event each with how many: (name, tier, affinity, foe kind)."""
    groups: dict[str, list[tuple[str, int, str | None, str | None]]] = {}
    for row in met:
        groups.setdefault(key_of(row[0]), []).append(row)
    for key, rows in groups.items():
        name, _, affinity, kind = rows[0]
        sim.emit(
            "creature_met",
            {
                "creature": key,
                "name": name,
                "tier": max(r[1] for r in rows),
                "affinity": affinity,
                "kind": kind,
                "count": len(rows),
            },
        )


def _learn(sim: Simulation, key: str, name: str, how: str, gained: int, **more: object) -> str | None:
    """Emit what was learned; returns the level just reached, or None."""
    held = sim.state.creatures.get(key)
    before = points(held) if held is not None else 0
    after = level_of(before + gained)
    reached = after if after != level_of(before) else None
    sim.emit(
        "creature_learned",
        {
            "creature": key,
            "name": name,
            "how": how,
            **({"level": reached, "edge": EDGES[reached]} if reached else {}),
            **more,
        },
    )
    return reached


def learn_fallen(sim: Simulation) -> None:
    """A point for each creature brought down or settled, in the exchange it happened. A foe counts once."""
    fight = sim.state.fight
    for foe in fight.foes if fight is not None else []:
        if foe.hits_left <= 0 and foe.creature and not foe.learned:
            known = sim.state.creatures[foe.creature]
            _learn(sim, foe.creature, known.name, "settled" if foe.settled else "fallen", 1, foe=foe.id)


def learn_settled(sim: Simulation, name: str) -> None:
    """A point for a creature talked round outside a fight, over its grudge (D-189)."""
    known = sim.state.creatures.get(key_of(name))
    if known is not None:
        _learn(sim, key_of(name), known.name, "settled", 1)


def studiable(state: GameState, key: str) -> str | None:
    """Why this creature cannot be studied now, or None when it can."""
    known = state.creatures.get(key)
    if known is None:
        return None
    if known.studies >= MAX_STUDIES:
        return f"study has no more to teach about the {known.name}; only fighting it does"
    if known.studied_on == state.day:
        return f"the {known.name} has been studied today; once a day each"
    return None


def check_study(state: GameState, data: GameData, name: str, tier: int) -> str:
    """Validate a study outside a fight, from state alone (GAME-02). Returns the creature's key."""
    key = key_of(name)
    if not key:
        raise Rejected("name the creature to study")
    refused = studiable(state, key)
    if refused:
        raise Rejected(refused)
    kind = next((k for k in data.foes if key_of(k.name) == key), None)
    known = state.creatures.get(key)
    least = kind.tier if kind is not None else known.tier if known is not None else 0
    if tier < least:
        raise Rejected(f"studying the {name} is at least a Tier {least} challenge")
    return key


def check_study_foe(state: GameState, foe: Foe) -> str:
    """Validate the study move on a foe in a fight. Returns the creature's key."""
    if foe.creature is None:
        raise Rejected(f"{foe.name} is a person, not a creature to study")
    refused = studiable(state, foe.creature)
    if refused:
        raise Rejected(refused)
    return foe.creature


def study(sim: Simulation, name: str, tier: int, outcome: Outcome) -> str:
    """Settle a study's roll: every result but a failure teaches (D-165). Returns the engine's line."""
    key = key_of(name)
    known = sim.state.creatures.get(key)
    kind = next((k for k in sim.rules.data.foes if key_of(k.name) == key), None)
    shown = known.name if known is not None else kind.name if kind is not None else name.strip()
    if outcome is Outcome.FAILURE:
        return f"The study of the {shown} teaches nothing."
    reached = _learn(
        sim,
        key,
        shown,
        "study",
        STUDY_POINTS,
        tier=tier,
        affinity=kind.affinity if kind else None,
        kind=kind.id if kind else None,
    )
    return f"The {shown} is now {reached}." if reached else f"The character learns something of the {shown}."


def habits(data: GameData, kind: str | None) -> str:
    """How the creature fights, in words: its likeliest intents first, then what always follows a guard."""
    own = data.foe_of(kind)
    rows = [(i.kind, i.label, i.weight) for i in own.intents] if own is not None and own.intents else []
    rows = rows or [(i.id, i.label, i.weight) for i in data.combat.intents]
    short = [(k, label.split(",")[0], w) for k, label, w in sorted(rows, key=lambda r: -r[2])]
    said = [
        f"Most often {short[0][1]}" + (f"; also {' or '.join(s[1] for s in short[1:])}" if short[1:] else "")
    ]
    for intent in data.combat.intents:
        first = next((s[1] for s in short if s[0] == intent.id), None)
        after = next((s[1] for s in short if s[0] == intent.then), None)
        if first and after:
            said.append(f"After {first}, always {after}")
    return ". ".join(said) + "."


def known_lines(state: GameState) -> list[str]:
    """The creatures met or studied, for the narrator to reuse by name; the latest ones first."""
    if not state.creatures:
        return []
    latest = list(state.creatures.values())[-_MAX_LISTED:][::-1]
    listed = ", ".join(c.name + (f" ({level})" if (level := level_of(points(c))) else "") for c in latest)
    return [
        "Creatures this character has met or studied (reuse the same name in `creature` or `study`): "
        f"{listed}."
    ]

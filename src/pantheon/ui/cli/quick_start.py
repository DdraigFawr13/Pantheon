"""The quick start on the new-character form, and the card that tells what was rolled (D-242)."""

from __future__ import annotations

from pantheon.engine import affinity, talents
from pantheon.engine.state import STATS, GameState
from pantheon.engine.talents_held import every
from pantheon.world.schemas import GameData

# The stat that comes first, the kind of person, and what it means.
KINDS = (
    ("presence", "A talker", "Wins people over. Presence first."),
    ("vigor", "A fighter", "Strong and hard to stop. Vigor first."),
    ("agility", "A nimble one", "Speed and careful hands. Agility first."),
    ("intellect", "A thinker", "Knows things and works them out. Intellect first."),
    ("resolve", "A steady one", "Nerve against fear and pain. Resolve first."),
)
SAY = (
    "Everything else is rolled for you, your Talent and first skills too. You play with affinities and no "
    "class. Death brings you back at a price, but the fourth is final. Violence is moderate."
)
SETTINGS = {"permadeath": False, "violence": "moderate"}  # What `SAY` promises, whatever the config says.


def who_you_are(state: GameState, data: GameData, last_turn: int) -> list[list[str]] | None:
    """What the dice made of a quick start, above the opening. It goes with the player's first move."""
    if not state.quick or last_turn > 1:
        return None
    people = next(p.name for p in data.peoples if p.id == state.people)
    origin = next(o for o in data.origins.origins if o.id == state.origin)
    best = sorted(STATS, key=lambda s: -state.stats[s])[:2]
    values = affinity.awake(state)
    told = "; ".join(f"{t.label}: {talents.rule(t.kind, t.row.params)}" for t in every(state, data))
    names = {s.id: s.name for s in data.skills}
    first = [names[s] for s in state.skills if s != origin.skill and s in names]
    woke = [f"{data.affinities.label(a)} {values[a]}" for a in sorted(values, key=lambda a: -values[a])]
    rows = [
        ["People", f"{people}, {state.age} years old"],
        ["Before this", origin.name],
        ["Best at", ", ".join(f"{s.capitalize()} {state.stats[s]}" for s in best)],
        ["Affinities", ", ".join(woke)],
        ["Talent", told],
        ["First skills", ", ".join(first)],
        ["Work", (state.profession or "").capitalize()],
        ["Flaw", state.flaw],
        ["Debt", state.debt],
        ["Experience", origin.memory.experience if origin.memory else ""],
    ]
    return [row for row in rows if row[1]]

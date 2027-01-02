"""Choices wait until the danger is over (MF20.S4, D-266).

An offer is dealt when it is earned and stays as it was dealt. While the character is in danger the player is
neither shown it nor stopped by it. A fight, a Trial and being Downed are dangers the engine knows of; a
chase or a race against time is one only the narrator can see, and says so with `pressing` in
`suggest_actions`. The class, attunement and profession that finish a character, and an Oath clash,
never wait."""

from __future__ import annotations

from collections.abc import Iterable

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation

MOST = 3  # Scenes in a row that the narrator's word alone holds a choice back.
NEVER_WAIT = ("class", "attunement", "profession")
_WORDS = {
    "talent": "a Talent or a feat",
    "talent_growth": "a feat that can grow",
    "rare": "a rarer ability",
    "evolution": "your evolved class",
    "path": "your path",
    "branch": "your branch",
    "skill": "a new skill",
    "growth": "a skill that can grow",
    "evolution_pick": "a skill to pick for its evolution",
    "skill_evolution": "how your skills evolve",
    "evolution_stat": "the stat your evolution raises",
    "discovery": "a skill you discovered",
    "lesson": "a skill to learn from what hurt you",
    "point": "a free point",
}


def danger(state: GameState) -> bool:
    return state.fight is not None or state.downed or state.in_trial or 0 < state.pressed <= MOST


def settle(sim: Simulation) -> None:
    """At the end of a story turn: count the scenes in a row that ended in danger outside a fight, and note
    the turn when a fight ended, as its scene goes on after it (MF11.S17)."""
    if sim.state.fight is None and any(type_ == "fight_ended" for type_, _ in sim.events):
        sim.emit("fight_over", {"turn": sim.turn})
    count = sim.state.pressed + 1 if sim.pressing and sim.state.fight is None else 0
    if count != sim.state.pressed:
        sim.emit("scene_pressed", {"count": count})


def waiting(kinds: Iterable[str]) -> str:
    """What the page says in place of the choices, or nothing when none of these kinds waits."""
    held = set(kinds)
    said = [words for kind, words in _WORDS.items() if kind in held]
    if not said:
        return ""
    listed = f"{', '.join(said[:-1])} and {said[-1]}" if len(said) > 1 else said[0]
    return f"To choose once the danger is over: {listed}."

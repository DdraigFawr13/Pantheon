"""What a move that flees does with the fight (MF16): the one reading of it for the odds, the roll, the
exchange and the cards.

A Move skill's own rule may say so by what the player chose (`Path.goes`): Blink goes behind a foe or out of
the fight. Any other says it by its effects: a step stays (D-112), a `sure_flee` leaves (D-103).
"""

from __future__ import annotations

from pantheon.engine import effects, own
from pantheon.engine.own.parts import OUT, RUNS, STAYS, TRIES
from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, Skill

__all__ = ["OUT", "RUNS", "STAYS", "TRIES", "stays", "way"]


def way(state: GameState, data: GameData, skill: Skill | None, choice: str | None = None) -> str:
    """`STAYS`, `TRIES`, `OUT` or `RUNS`. What makes every flight sure, such as an old enemy, is not in it."""
    if said := own.goes(state, data, skill, choice):
        return said
    if effects.is_step(data, skill):
        return STAYS
    return OUT if effects.sure_flee(state, data, skill) else RUNS


def stays(state: GameState, data: GameData, skill: Skill | None, choice: str | None = None) -> bool:
    """Whether the character is still in the fight after it, whatever it rolls: no flight at all."""
    return way(state, data, skill, choice) in (STAYS, TRIES)

"""What the narrator is told of a day of rest or away (MF22.S13, D-321): who or what comes up, or that it
stays quiet, and that the reader learns why the character goes on. `engine/day_away.py` picks it."""

from __future__ import annotations

import re

from pantheon.engine import day_away, rifts
from pantheon.engine.day_away import Day
from pantheon.engine.state import GameState
from pantheon.narrator.lengths import LONG
from pantheon.world.schemas import GameData

# Words of a move in which days may pass, beside those of a night.
_DAYS = re.compile(r"\b(?:days?|week|tomorrow|morning|recover|heal up|train(?:ing)?)\b", re.IGNORECASE)
_IF = "If the player's move ends in a night's sleep, or a day or more passes:"
_OUT = (
    "If the player's move takes the character out of the rift to sleep, or a day or more passes outside it:"
)
_SURE = "A day passes in this scene:"
_WHY = (
    "The reader also learns why the character goes on now, out of what they want, owe or gave their word on: "
    "somebody asks, or it shows in what they do. Take it from what the player has said and done, and decide "
    "nothing new for them. If an earlier scene gave a promise, a debt or a request that no open hook holds, "
    "register_hook it now."
)
_QUIET = (
    "nobody comes with anything that day, and the scene says why it was quiet in a sentence or two, from "
    "what was told before: who is busy and with what, who doesn't know where the character is, or who told "
    "the others to let them sleep."
)
_HOLDS = (
    "the world didn't stand still meanwhile. That day holds: {held}. Show it as a moment in which somebody "
    "speaks, before the character sets out again, even when the move goes straight on. Where nobody could "
    "reach them, it is a note, a messenger or a talk with whoever is there. It may ask for something, bring "
    "something or only remind. If the story has settled that thread already, resolve_hook it and take "
    "another open one."
)


def words(day: Day, start: str = _SURE) -> str:
    """The note, as it reads once the calls have let a day pass, or with the `start` of a brief."""
    if day.quiet:
        return f"[{start} {_QUIET} {_WHY}]"
    held = _HOLDS.format(held=day_away.held(day))
    return (
        f"[{start} {held} {_WHY} Tell that scene longer, whatever length is asked below: {LONG.words}, aim "
        f"for about {LONG.aim}.]"
    )


def line(state: GameState, data: GameData, said: str) -> str:
    """For the brief, when the player's move may be such a day. Else empty: `session finish` asks then."""
    if said.startswith("[") or not (rifts.NIGHT.search(said) or _DAYS.search(said)):
        return ""
    day = day_away.of(state, data)
    return words(day, _IF if state.rift is None else _OUT) if day is not None else ""

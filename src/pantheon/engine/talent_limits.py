"""How often a Talent works: once in so many days, or not at all while it is silent (D-207).

`every_days` in a Talent's params is the days from one use to the next: 1 is once a day, 7 once a week.
`silent_days` is how long it is silent once its terms are broken. While it is silent `talents.kind` is None,
so no reader of a kind has to ask. This module sits below `talents`, which reads it; the older Talents with a
day of their own (`innate`, `toll`, `cure`) keep their fields.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, Talent

EVERY, SILENT = "every_days", "silent_days"


def silent_left(state: GameState) -> int:
    """Days until a silent Talent works again; 0 if it is not silent."""
    until = state.talent_silent_until
    return max(0, until - state.day) if until else 0


def acting(state: GameState, data: GameData) -> Talent | None:
    """The Talent held, unless it is silent."""
    if state.talent is None or silent_left(state):
        return None
    return data.talent_of(state.talent)


def wait(state: GameState, params: Mapping[str, Any]) -> int:
    """Days until the Talent can be used again; 0 if it can be used now."""
    last = state.talent_spent_on
    spent = 0 if last is None or EVERY not in params else last + int(params[EVERY]) - state.day
    return max(0, spent, silent_left(state))


def refusal(state: GameState, params: Mapping[str, Any], name: str) -> str | None:
    """Why the Talent cannot be used now, or None."""
    if left := silent_left(state):
        return f"{name} is silent for {_days(left)} more"
    if left := wait(state, params):
        return f"{name} has been used; it can be used again {_when(left)}"
    return None


def spend(sim: Simulation) -> None:
    """Count a use. The caller has asked `talents.refusal` first and refuses before it emits anything; what
    the Talent did is its own event, with its own Ledger line."""
    sim.emit("talent_spent", {"talent": sim.state.talent})


def silence(sim: Simulation, name: str, days: int) -> None:
    """Its terms were broken: it is silent for so many days, today counted."""
    until = sim.state.day + days
    sim.emit("talent_silenced", {"talent": sim.state.talent, "name": name, "days": days, "until": until})


def often(params: Mapping[str, Any]) -> str:
    """ "Once a day", "Once a week" or "Once every 3 days", to open a rule with."""
    days = int(params[EVERY])
    return {1: "Once a day", 7: "Once a week"}.get(days, f"Once every {days} days")


def now(state: GameState, params: Mapping[str, Any]) -> str:
    """What the sheet adds to the rule, with a space in front; empty for a Talent with no limit."""
    if left := silent_left(state):
        return f" Silent for {_days(left)} more."
    if EVERY not in params:
        return ""
    left = wait(state, params)
    return f" Used: ready again {_when(left)}." if left else " Ready."


def _days(n: int) -> str:
    return "1 day" if n == 1 else f"{n} days"


def _when(left: int) -> str:
    return "tomorrow" if left == 1 else f"in {left} days"

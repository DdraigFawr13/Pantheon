"""How often a Talent works: once in so many days, or not at all while it is silent (D-207).

`every_days` in a Talent's params is the days from one use to the next: 1 is once a day, 7 once a week.
`silent_days` is how long it is silent once its terms are broken. While it is silent `talents_held.working`
leaves it out, so no reader of a kind has to ask. The older Talents with a day of their own (`innate`,
`toll`, `cure`) keep their fields.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pantheon.engine.state import GameState
from pantheon.engine.talents_held import Held, silent_left
from pantheon.engine.timeline import Simulation

EVERY, SILENT = "every_days", "silent_days"


def wait(state: GameState, held: Held) -> int:
    """Days until the Talent can be used again; 0 if it can be used now."""
    last = held.own.spent_on
    spent = 0 if last is None or EVERY not in held.params else last + int(held.params[EVERY]) - state.day
    return max(0, spent, silent_left(state, held.own))


def refusal(state: GameState, held: Held) -> str | None:
    """Why the Talent cannot be used now, or None."""
    if left := silent_left(state, held.own):
        return f"{held.label} is silent for {_days(left)} more"
    if left := wait(state, held):
        return f"{held.label} has been used; it can be used again {_when(left)}"
    return None


def spend(sim: Simulation, held: Held) -> None:
    """Count a use. The caller has asked `talents.ready` first and refuses before it emits anything; what
    the Talent did is its own event, with its own Ledger line."""
    sim.emit("talent_spent", {"talent": held.id})


def silence(sim: Simulation, held: Held) -> None:
    """Its terms were broken: it is silent for so many days, today counted."""
    days = int(held.params[SILENT])
    until = sim.state.day + days
    sim.emit("talent_silenced", {"talent": held.id, "name": held.label, "days": days, "until": until})


def often(params: Mapping[str, Any]) -> str:
    """ "Once a day", "Once a week" or "Once every 3 days", to open a rule with."""
    days = int(params[EVERY])
    return {1: "Once a day", 7: "Once a week"}.get(days, f"Once every {days} days")


def silent_words(state: GameState, held: Held) -> str:
    left = silent_left(state, held.own)
    return f" Silent for {_days(left)} more." if left else ""


def now(state: GameState, held: Held) -> str:
    """What the sheet adds to the rule, with a space in front; empty for a Talent with no limit."""
    if silent := silent_words(state, held):
        return silent
    if EVERY not in held.params:
        return ""
    left = wait(state, held)
    return f" Used: ready again {_when(left)}." if left else " Ready."


def _days(n: int) -> str:
    return "1 day" if n == 1 else f"{n} days"


def _when(left: int) -> str:
    return "tomorrow" if left == 1 else f"in {left} days"

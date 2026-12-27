"""A typed spell that a blocking foe would waste (MF11.S5b, D-236): the player is told before it is paid for.

The listed moves carry this warning beside them; a move in the player's own words went straight to the roll.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import offers, own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import foretell
from pantheon.engine.magic import guarding
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import FightMove, check_preview, own_stat, skill_price
from pantheon.engine.traits import skill_data
from pantheon.engine.unique import kept as unique_kept

WARNS = "warns"  # On a fight move that waits: what the player is told before it rolls.
_OWN_WAY = ("long", "weave", "talent", "trait", "rare", "choice", "grown", "talent_says")  # Decide for
# themselves what the hit does, so nothing is foretold of them here.


def warning(state: GameState, rules: Rules, check: dict[str, Any], said: str) -> str:
    """Why this attack is likely to do nothing, or "": it pays for a skill, its foe is blocking, and a Success
    would leave the fight as a Failure would. A move picked as the last scene listed it was warned of there,
    and one that can't be made is left to its own refusal."""
    words = offers.plain(said)
    if state.fight is None or any(offers.plain(a.label) == words for a in state.suggested):
        return ""
    try:
        move = FightMove.model_validate(check)
        if move.move != "attack" or not move.skill or any(getattr(move, name) for name in _OWN_WAY):
            return ""
        check_preview(state, rules.data, check)
        price = skill_price(state, rules.data, move)
    except (Rejected, ValueError):
        return ""
    foe = next((f for f in state.fight.standing if f.id == move.target), None)
    skill = skill_data(state, rules.data, move.skill)
    if (
        not price
        or foe is None
        or not guarding(rules.data, foe)
        or own.asks(state, rules.data, skill, foe.id)
    ):
        return ""
    stat = own_stat(state, rules.data, check)["stat"]

    def after(outcome: Outcome) -> GameState:
        found = foretell(state, rules, foe.id, outcome, skill, stat, move.also)[0]
        if unique_kept.of(found) is None:
            return found
        found = found.model_copy(deep=True)
        assert found.fight is not None and found.fight.unique is not None
        found.fight.unique.now = None  # A unique Talent noting the result does nothing by itself (D-261).
        return found

    failed = after(Outcome.FAILURE)
    if after(Outcome.SUCCESS) != failed:
        return ""
    best = "Only a Triumph gets through" if after(Outcome.TRIUMPH) != failed else "Not even a Triumph would"
    return f"{foe.name} is blocking, so a Success does nothing. {best}. It costs {price} either way."


def waits(sim: Simulation, args: dict[str, Any], *, first: bool) -> dict[str, Any] | None:
    """The move as it waits for the player's go, with its warning, or None when it is made at once. Only the
    turn's `first` move can wait: nothing of the turn stands before it."""
    said = warning(sim.state, sim.rules, args, sim.said) if first else ""
    if not said:
        return None
    request = own_stat(sim.state, sim.rules.data, args)
    return {**request, WARNS: said}

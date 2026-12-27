"""Slower levels (MF18.S4, D-256): each level up to 10 takes 250 more XP than it did.

The curve is in `state.py` (`xp_to_next`), and `GameState.xp_bar` is the bar a character has now. A game begun
before the change keeps the old bar until it is told, which waits until no fight is on, so a level that was
earned in that fight still comes. At Level 10 the old bar stays for good: one that is full already has opened
the Trial, and that must not close again.
"""

from __future__ import annotations

from pantheon.engine.state import EXTRA_XP, EXTRA_XP_LEVELS, GameState, plain_xp, xp_to_next
from pantheon.engine.timeline import Simulation

TEXT = (
    "Each XP bar up to {name} {last} now takes {extra} more XP than before. You keep your {name} and all "
    "your XP. The bar you are on takes {now:,} XP in all, not {before:,}."
)


def due(state: GameState) -> bool:
    return state.old_bars and state.fight is None and state.bar_step < EXTRA_XP_LEVELS


def tell(sim: Simulation) -> None:
    """The news, once, between fights; the longer bar holds from then on."""
    state = sim.state
    if not due(state):
        return
    text = TEXT.format(
        name="Renown" if state.unwritten else "Level",
        last=EXTRA_XP_LEVELS,
        extra=EXTRA_XP,
        now=xp_to_next(state.bar_step),
        before=plain_xp(state.bar_step),
    )
    sim.emit("bars_changed", {"text": text})

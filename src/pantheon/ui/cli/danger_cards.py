"""The words for a fight the character would probably lose (MF22.S15, D-323): the card that waits before it,
the Ledger's line when it came unasked, and the ways out of one that goes badly. None of them says who or
what waits: the player has not met it yet."""

from __future__ import annotations

from typing import Any

from pantheon.engine import danger
from pantheon.engine.danger import Danger
from pantheon.engine.state import GameState

RESTED = 90  # Percent of HP from which a rest would change little.


def chances(percent: int) -> str:
    """The estimate as the player reads it: in tens, for it is no finer than that."""
    return f"about {round(percent, -1)} chances in 100" if percent >= 10 else "fewer than 10 chances in 100"


def _verdict(percent: int) -> str:
    return "would almost surely" if percent < 10 else "would probably" if percent < 35 else "could well"


def card(state: GameState, found: Danger, rolled: bool = False) -> dict[str, Any]:
    """The card before they go in, as the page and the terminal show it."""
    where = "the fight that waits there" if found.floor else "this fight"
    text = f"You {_verdict(found.chance)} lose {where}. You have {chances(found.chance)} to win it."
    grows = "Renown" if state.unwritten else "Level"
    helps = [f"a higher {grows}"]
    if state.hp * 100 < RESTED * state.max_hp:
        helps.append(f"a rest first (you have {state.hp} of {state.max_hp} HP)")
    if not found.beside:
        helps.append("somebody who fights at your side")
    does = [
        *(["What you would face is a Tier above you."] if found.above else []),
        "The chance is a rough guess for you as you are now. A clever idea can do better.",
        *([f"It counts {' and '.join(found.beside)} at your side."] if found.beside else []),
        f"What would help: {'; '.join(helps)}.",
        "Once the fight is on, you can still try to run, or to settle it with words.",
        "If you back off, your last roll still stands, and you stay out of the fight."
        if rolled
        else "If you back off, nothing has happened and you can do something else.",
    ]
    return {"text": text, "stakes": "", "about": {"lead": "", "does": does}}


def ledger_line(payload: dict[str, Any]) -> str:
    """For a fight that gave no choice; the card has said it before any other."""
    if not payload.get("sprung"):
        return ""
    above = " What you face is a Tier above you." if payload["above"] else ""
    won = payload["chance"]
    return (
        f"[bold]A fight you {_verdict(won)} lose.[/bold] You have {chances(won)} to win it, as a rough "
        f"guess.{above} You can try to run or to settle it."
    )


def way_out(state: GameState) -> str:
    """Under a fight that goes badly: how to end it with nobody beaten down."""
    if not danger.losing(state):
        return ""
    ways = danger.ways_out(state)
    if "flee" not in ways:
        return "This fight is going badly, and you can't run now. You can still settle it with words."
    words = ", or settle it with words" if "settle" in ways else ""
    return f"This fight is going badly. You can still run from it{words}."

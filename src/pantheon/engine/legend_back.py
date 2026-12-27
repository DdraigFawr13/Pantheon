"""Take It Back, the Legendary Talent that undoes a turn (docs/specs/legendary-talents.md, MF3.S2.5, D-207).

The save keeps every event: `turn_taken_back` names the event the undone turn began with, and `live` leaves
out all from there to it. So the state after it is the replay of what is left, whatever the turn changed, and
no Talent or system has to know how to undo itself. The dice go on from where they were.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from pantheon.engine import talents
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import every, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

KIND = "take_back"
BEGAN = "turn_began"
BACK = "turn_taken_back"
MARK = "[Taken back: this turn never happened, and only the character remembers it]"  # Before what was said.
_TRIAL = frozenset(
    {"trial_opened", "trial_step", "trial_fight", "trial_resolved"}
)  # Faced, it stands (D-233).
_DOWN = frozenset({"downed", "reckoning", "died"})
# What a player command after the turn may do that is no part of it: time, dice and words given for good.
_SINCE = frozenset(
    {
        "week_spent",
        "time_advanced",
        "trial_resolved",
        "trial_left",
        "check_resolved",
        "oath_sworn",
        "oath_refused",
        "oath_conflict_resolved",
        "vow_released",
    }
)


def begin(sim: Simulation) -> None:
    """Mark where a turn begins, so that it can be taken back. Only with the Talent."""
    if one(sim.state, sim.rules.data, KIND) is not None:
        sim.emit(BEGAN, {"turn": sim.turn})


def live(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The events that still stand, in order, each with its `seq`."""
    kept: list[dict[str, Any]] = []
    for event in events:
        if event["type"] == BACK:
            while kept and kept[-1]["seq"] >= event["payload"]["from"]:
                kept.pop()
        kept.append(event)
    return kept


def find(state: GameState, data: GameData, events: Sequence[dict[str, Any]], turn: int, said: str) -> int:
    """The event the last turn began with, or why it can't be taken back. `events` are the live ones."""
    if why := talents.refusal(state, data, KIND):
        raise Rejected(why)
    began = next((e["seq"] for e in events if e["type"] == BEGAN and e["payload"]["turn"] == turn), None)
    if began is None:
        raise Rejected("there is no turn to take back: none was taken since the Talent came or was last used")
    own = [e for e in events if e["seq"] >= began]
    if state.downed or any(e["type"] in _DOWN for e in own):
        raise Rejected("it does not work once the character is Downed")
    if any(e["type"] in _TRIAL for e in own):
        raise Rejected("a Trial, once faced, stands")
    if said.startswith("["):
        raise Rejected("the last turn only told of something that had already happened")
    if any(e["type"] in _SINCE for e in own if e["turn"] > turn):
        raise Rejected("something has happened since that turn, so it is no longer the last thing done")
    return int(began)


def take_back(sim: Simulation, turn: int, began: int, day: int) -> None:
    """`sim` holds the state from before the turn; `day` is the day it was taken back on, which may be later:
    a use counts on the day the player spent it, so a night can't be slept over and over."""
    held = next(t for t in every(sim.state, sim.rules.data) if t.kind == KIND)
    sim.emit(BACK, {"turn": turn, "from": began, "day": day, "name": held.label, "talent": held.id})


def lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """The narrator's due material for the turn right after one was taken back."""
    if state.taken_back is None or turn is None or state.taken_back != turn - 1:
        return []
    return [
        f"{talents.name_of(state, data, KIND)}: the player has just taken back turn {state.taken_back}. "
        "It never happened. Go on from the end of the turn before it: what the sheet says is true, and "
        "nobody but the character remembers what was said, done, given or learned in it. Show in a line "
        "that the character remembers, then tell what they do now; it may go another way this time."
    ]

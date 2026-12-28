"""Where a story between two of its meetings goes on, in words for the player (MF11.S16, D-263).

The next meeting opens by itself, but only where it plays, and a player who has travelled away can't guess
that. So the Journal says where, and the Ledger says once that it is time. The place is read from the
meeting's own condition, so that no story has to write it twice.
"""

from __future__ import annotations

from pantheon.engine.state import GameState, StoryRun
from pantheon.world.gates import Node, parse
from pantheon.world.schemas import Arc, GameData


def _named(node: Node) -> list[str]:
    """The places a condition asks for, in its own order. One that it rules out is not among them."""
    if node.kind == "cmp" and node.value == "==":
        left, right = node.children
        asks = left.kind == "path" and left.value in ("town", "place") and isinstance(right.value, str)
        return [right.value] if asks and right.kind == "lit" else []
    if node.kind in ("and", "or"):
        return [place for child in node.children for place in _named(child)]
    return []


def places(arc: Arc, run: StoryRun) -> list[str]:
    """Where the meeting ahead plays, by id; empty when its condition names no place."""
    ahead = run.meeting - 2
    if not 0 <= ahead < len(arc.meetings):
        return []
    return list(dict.fromkeys(_named(parse(arc.meetings[ahead].when))))


def name(data: GameData, arc: Arc, run: StoryRun) -> str:
    """The same in words, as they stand in a sentence: "Cinder Ford or the Heron"."""
    found = [p.name for i in places(arc, run) if (p := data.regions.place_of(i)) is not None]
    return " or ".join("the " + n.removeprefix("The ") if n.startswith("The ") else n for n in found)


def line(state: GameState, data: GameData) -> str:
    """The Journal's sentence on the story between two meetings, or nothing when there is none."""
    run = state.story_apart
    arc = data.arc_of(run.id) if run is not None else None
    if run is None or arc is None:
        return ""
    where = name(data, arc, run)
    if run.called and where:
        return f"It is time: it goes on in {where}, once you are there."
    return f"It goes on later, in {where}." if where else "It goes on later."

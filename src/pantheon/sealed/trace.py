"""The first sealed trace beat (M3.5 item 7, D-012, WLD-04). Not shown to the owner.

The engine marks the trace ready on the first done bounty in the start region; while it is ready and not
yet seen, and the character is in that region, the narrator's due material carries the beat's own text
from `world/sealed/trace_a.md`. Only `record_beat` with the beat's id marks it seen, never prose.
"""

from __future__ import annotations

from pantheon.engine.state import START_REGION, GameState
from pantheon.engine.timeline import Rejected, Simulation

BEAT_ID = "sealed_a_trace"  # The trace file's id; also the beat id for `record_beat`.
READY = "sealed_a_trace_ready"
SEEN = "sealed_a_trace_seen"
REGION = START_REGION  # The Ford Reaches (world/sealed/data/flags.yaml).


def mark_ready(sim: Simulation) -> None:
    """Called when a bounty's beat is recorded done: the first in the region makes the trace ready."""
    state = sim.state
    if state.region == REGION and not state.flags.get(READY):
        sim.emit("flag_set", {"key": READY, "value": True, "reason": "a bounty done in the Ford Reaches"})


def due(state: GameState) -> bool:
    """The beat waits for the narrator: ready, not yet seen, in the region and not inside a rift."""
    return (
        bool(state.flags.get(READY))
        and not state.flags.get(SEEN)
        and state.region == REGION
        and state.rift is None
    )


def check(sim: Simulation, outcome: str) -> None:
    """Refuse a record of the beat that is not due or not done. It cannot fail; it stays due until it
    happens."""
    if outcome != "done":
        raise Rejected(f"{BEAT_ID} cannot fail; record it done when it happens, or leave it due")
    if not due(sim.state):
        raise Rejected(f"{BEAT_ID} is not due")
    if sim.state.fight is not None:
        raise Rejected("end the fight first")


def record(sim: Simulation) -> dict[str, str]:
    """The beat fired in the story (after `check`): mark it seen."""
    sim.emit("flag_set", {"key": SEEN, "value": True, "reason": "beat"})
    return {"beat": BEAT_ID, "outcome": "done"}

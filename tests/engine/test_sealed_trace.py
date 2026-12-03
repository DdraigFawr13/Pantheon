"""M3.5 item 7 (D-012, D-120, WLD-04, NAR-02): the first sealed trace beat and the sealed-affinity lock.

A test of the reveal gate (NAR-02): it reads sealed text from the world files and asserts on it, but never
prints it. Failures name ids only (WLD-04).
"""

from typing import Any

from pantheon.engine.progression import absorb_shard
from pantheon.engine.reveal import gate_view
from pantheon.engine.state import GameState, RiftRun, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.sealed import trace
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.gates import evaluate
from tests.conftest import WORLD
from tests.engine.test_story_tools import DATA, next_turn, sworn


def _lines(entry_id: str) -> list[str]:
    return [s for line in WORLD.by_id(entry_id).body.splitlines() if len(s := line.strip()) >= 40]


def _carries(text: str, entry_id: str) -> bool:
    return any(line in text for line in _lines(entry_id))


def beat(sim: Simulation, beat_id: str, outcome: str = "done") -> Any:
    return apply_tool(sim, "record_beat", {"beat_id": beat_id, "outcome": outcome, "reason": "it happened"})


def bounty_done(outcome: str = "done") -> tuple[Simulation, list[Any]]:
    """A new character takes the Stair's mouth bounty and records it; returns the next turn and all events."""
    sim = sworn()
    events = list(sim.events)
    assert apply_tool(sim, "take_bounty", {"bounty_id": "stair_mouth"}).accepted
    events += sim.events[len(events) :]
    sim = next_turn(sim)
    if outcome == "done":
        args = {"stat": "vigor", "difficulty": "routine", "challenge_tier": 0}
        assert apply_tool(sim, "request_check", args).accepted
    result = beat(sim, "stair_mouth", outcome)
    assert result.accepted, result.reason
    events += sim.events
    return next_turn(sim), events


def test_d120_a_done_bounty_in_the_ford_reaches_makes_the_trace_due() -> None:
    sim, events = bounty_done()
    assert sim.state.flags.get(trace.READY) is True
    assert trace.due(sim.state)
    due = due_material(sim.state, WORLD)
    assert f"record_beat with beat_id {trace.BEAT_ID}" in due
    assert _carries(due, trace.BEAT_ID)
    assert not _carries(due, "sealed_a")  # The sealed entry itself never rides along.
    assert replay(events) == sim.state


def test_d120_a_failed_bounty_or_another_region_leaves_the_trace_waiting() -> None:
    sim, _ = bounty_done("failed")
    assert trace.READY not in sim.state.flags
    assert not _carries(due_material(sim.state, WORLD), trace.BEAT_ID)
    ready, _ = bounty_done()
    away = ready.state.model_copy(update={"region": "hale_plains"})
    assert not trace.due(away)
    assert not _carries(due_material(away, WORLD), trace.BEAT_ID)
    below = ready.state.model_copy(update={"rift": RiftRun(rift="sunken_stair")})
    assert not trace.due(below)  # Never inside a rift.


def test_d120_only_record_beat_marks_the_trace_seen() -> None:
    fresh = sworn()
    assert "not due" in beat(fresh, trace.BEAT_ID).reason
    sim, _ = bounty_done()
    assert "cannot fail" in beat(sim, trace.BEAT_ID, "failed").reason
    result = beat(sim, trace.BEAT_ID)
    assert result.accepted, result.reason
    assert result.data == {"beat": trace.BEAT_ID, "outcome": "done"}
    assert sim.state.flags.get(trace.SEEN) is True
    assert not trace.due(sim.state)
    assert not _carries(due_material(sim.state, WORLD), trace.BEAT_ID)
    assert "not due" in beat(next_turn(sim), trace.BEAT_ID).reason
    assert sim.state.beats == {"stair_mouth": "done"}  # The beat leaves no bounty-style record.
    assert not any(trace.BEAT_ID in line or "sealed" in line for line in ledger_lines(sim.events, DATA))


def test_nar02_sealed_gates_are_reachable_through_the_trace() -> None:
    """The trace's gate opens on the first done bounty; the sealed entry's after the beat, at Tier 2 or on
    the Unwritten path (D-012)."""
    gates = {e.id: e.gate for e in WORLD.lore if e.type == "sealed-lore"}
    assert set(gates) == {trace.BEAT_ID, "sealed_a"}
    before, _ = bounty_done("failed")
    assert not evaluate(gates[trace.BEAT_ID], gate_view(before.state))  # type: ignore[arg-type]
    sim, _ = bounty_done()
    assert evaluate(gates[trace.BEAT_ID], gate_view(sim.state))  # type: ignore[arg-type]
    assert beat(sim, trace.BEAT_ID).accepted
    seen = sim.state
    assert not evaluate(gates["sealed_a"], gate_view(seen))  # type: ignore[arg-type]
    assert evaluate(gates["sealed_a"], gate_view(seen.model_copy(update={"level": 11})))  # type: ignore[arg-type]
    unwritten = seen.model_copy(update={"flags": {**seen.flags, "unwritten_path": True}})
    assert evaluate(gates["sealed_a"], gate_view(unwritten))  # type: ignore[arg-type]


def test_d012_no_command_takes_an_affinity_the_ledger_does_not_list() -> None:
    """BUILD_PLAN M3.5 item 7: the lock is a missing command. Shards come only from loot (basic affinities)
    and fusing held fragments; absorbing refuses any affinity outside the public lists."""
    sim = sworn()
    sim.emit(
        "shard_gained", {"kind": "affinity", "target": "x_unlisted", "rarity": "common", "fragment": False}
    )
    before = len(sim.events)
    try:
        absorb_shard(sim, len(sim.state.shards) - 1)
    except Rejected as refused:
        assert "not an affinity the Ledger lists" in str(refused)
    else:
        raise AssertionError("an unlisted affinity shard was absorbed")
    assert len(sim.events) == before
    public = {*DATA.affinities.basic, *DATA.affinities.rare}
    assert all(r.affinity is None or r.affinity in DATA.affinities.basic for r in DATA.rifts)
    assert all(f.affinity is None or f.affinity in public for f in DATA.foes)


def test_d120_old_states_without_the_flags_are_not_due() -> None:
    assert not trace.due(GameState())

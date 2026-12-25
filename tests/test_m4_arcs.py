"""M4.S2 (D-135, D-144), as MF11.S2 changed it (D-236): stories as data, and steps that open, close and are
missed. How a story starts, holds its place and ends is in test_stories_d236.py."""

import dataclasses
from pathlib import Path
from typing import Any

import pytest
import yaml

from pantheon.engine import arcs, stories
from pantheon.engine.calendar import pass_time
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, StoryRun, apply_event
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.arcs import ArcError, arc_problems, load_arcs
from pantheon.world.schemas import Arc
from pantheon.world.yamlio import read_yaml
from tests.conftest import WORLD
from tests.engine.test_tools import RULES, sworn

FIXTURE = Path(__file__).parent / "fixtures" / "arcs"
FLAGS = set(WORLD.flags)
ARCS = load_arcs(FIXTURE, WORLD.data, FLAGS)
assert WORLD.data is not None
DATA = WORLD.data.model_copy(update={"arcs": ARCS})
ARC_WORLD = dataclasses.replace(WORLD, data=DATA)
DAY = 1440


def _sim() -> Simulation:
    """A sworn character in a world with the test arc, on day 0."""
    base = sworn()
    return Simulation(base.state, base.rng, Rules(DATA, RULES.flag_setters), base.turn + 1)


def _next(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _types(sim: Simulation) -> list[str]:
    return [t for t, _ in sim.events]


def _due_toll() -> Simulation:
    """The player has taken the story up, so its first step is open; now it is the turn after."""
    sim = _sim()
    sim.emit("story_begun", {"story": "test_ferry", "name": "x", "adopted": False, "turn": sim.turn})
    stories.settle(sim)
    return _next(sim)


def test_the_fixture_loads_in_place_of_canon_arcs() -> None:
    assert [a.id for a in DATA.arcs] == [
        "test_ferry"
    ]  # Canon's arcs (M4.S6) are tested in test_m4_first_arc.
    assert [b.id for b in ARCS[0].beats] == ["test_toll", "test_road", "test_ashes"]
    assert DATA.beat_of("test_road") == (ARCS[0], ARCS[0].beats[1])
    assert DATA.beat_of("stair_mouth") is None  # A bounty is not an arc beat.


def _raw() -> dict[str, Any]:
    loaded: dict[str, Any] = read_yaml((FIXTURE / "test_arc.yaml").read_text(encoding="utf-8"))
    return loaded


@pytest.mark.parametrize(
    "change, problem",
    [
        (lambda a: a.update(region="nowhere"), "unknown region nowhere"),
        (lambda a: a["beats"][0].update(when="day >="), "does not parse"),
        (lambda a: a["beats"][0].update(when="hook.1.resolved"), "reads hook.1.resolved"),
        (lambda a: a["beats"][0].update(when="day >= 1"), "reads day"),
        (lambda a: a["beats"][0].update(when='weather == "rain"'), "reads weather"),
        (lambda a: a["beats"][1].update(when='beat.no_such == "done"'), "reads beat.no_such"),
        (lambda a: a["beats"][2].update(id="test_toll"), "test_toll: id used twice"),
        (lambda a: a["beats"][1].update(id="stair_mouth"), "also a bounty"),
        (lambda a: a["beats"][0]["on_done"].update(standing={"tallyhouse": "+lots"}), "not like +notable"),
        (lambda a: a["beats"][0]["on_done"].update(standing={"nobody": "+slight"}), "entity nobody"),
        (lambda a: a["beats"][0]["on_missed"].update(clocks={"no_clock": 1}), "unknown clock no_clock"),
        (lambda a: a["beats"][0]["on_missed"].update(clocks={"grain_war": 0}), "moves by 0"),
        (lambda a: a["beats"][0]["on_done"].update(flags={"Loud": True}), "flag Loud"),
    ],
)
def test_a_bad_arc_is_refused_at_load(change: Any, problem: str) -> None:
    raw = _raw()
    change(raw)
    problems = arc_problems((Arc.model_validate(raw),), DATA, FLAGS)
    assert any(problem in p for p in problems), problems


def test_a_bad_arc_file_fails_the_world_load(tmp_path: Path) -> None:
    raw = _raw()
    raw["region"] = "nowhere"
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(ArcError, match="unknown region"):
        load_arcs(tmp_path, DATA, FLAGS)


def test_a_step_opens_once_and_only_in_a_story_under_way() -> None:
    sim = _sim()
    pass_time(sim, DAY, "day", "a day at the ford")
    stories.settle(sim)
    assert "beat_due" not in _types(sim) and "Step test_toll" not in due_material(sim.state, ARC_WORLD)
    sim.emit("story_begun", {"story": "test_ferry", "name": "x", "adopted": False, "turn": sim.turn})
    stories.settle(sim)
    stories.settle(sim)
    assert [p for t, p in sim.events if t == "beat_due"] == [
        {"beat": "test_toll", "arc": "test_ferry", "day": 1, "turn": sim.turn}
    ]
    material = due_material(sim.state, ARC_WORLD, sim.turn + 1)
    assert "- Step test_toll (done once the player has chosen" in material and ", 2 days left)" in material


def test_done_needs_evidence_then_runs_on_done_and_opens_the_next_beat() -> None:
    sim = _due_toll()
    args = {"beat_id": "test_toll", "outcome": "done", "reason": "talked them down"}
    refused = apply_tool(sim, "record_beat", args)
    assert not refused.accepted and "check that paid off" in refused.reason
    sim.checks["talk"] = Outcome.SUCCESS
    assert apply_tool(sim, "record_beat", args).accepted
    state = sim.state
    assert state.beats["test_toll"] == "done" and state.flags["story.test_toll_settled"] is True
    assert state.standing["tallyhouse"] == DATA.rewards.standing["notable"]
    assert "The test toll is settled." in state.rumours
    assert not apply_tool(sim, "record_beat", args).accepted  # Recorded once.
    stories.settle(sim)
    assert set(sim.state.beats_due) == {"test_toll", "test_road"}  # test_ashes waits on a miss or failure.
    assert "Step test_toll" not in due_material(sim.state, ARC_WORLD)


def test_failed_runs_on_failed_and_not_on_missed() -> None:
    sim = _due_toll()
    clock_before = sim.state.clocks.get("grain_war", 2)
    hooks_before = len(sim.state.hooks)
    args = {"beat_id": "test_toll", "outcome": "failed", "reason": "came to blows"}
    assert apply_tool(sim, "record_beat", args).accepted
    assert sim.state.standing["tallyhouse"] == -DATA.rewards.standing["slight"]
    assert sim.state.clocks.get("grain_war", 2) == clock_before and len(sim.state.hooks) == hooks_before
    stories.settle(sim)
    assert "test_ashes" in sim.state.beats_due


def test_a_beat_not_yet_due_cannot_be_recorded() -> None:
    sim = _sim()
    sim.checks["talk"] = Outcome.SUCCESS
    result = apply_tool(sim, "record_beat", {"beat_id": "test_toll", "outcome": "done", "reason": "early"})
    assert not result.accepted and "not due" in result.reason


def test_an_ignored_beat_is_missed_off_screen_and_the_world_moves() -> None:
    sim = _due_toll()
    pass_time(sim, 2 * DAY, "day", "two days elsewhere")
    assert "beat_recorded" not in _types(sim)  # Open on day 0, expires 2: still open on day 2.
    pass_time(sim, DAY, "day", "one more")
    missed = [p for t, p in sim.events if t == "beat_recorded"]
    assert missed == [
        {
            "beat": "test_toll",
            "arc": "test_ferry",
            "name": "Trouble at the test ferry",
            "outcome": "missed",
            "reason": "left too long; it happened off-screen",
            "turn": sim.turn,
        }
    ]
    state = sim.state
    assert state.beats["test_toll"] == "missed" and state.clocks["grain_war"] == 3
    assert "The test ferry burned while no one watched." in state.rumours
    assert state.hooks[-1].description.startswith("The test ferry's ashes")
    assert "tallyhouse" not in sim.standing_causes
    told = ledger_lines(sim.events, DATA)
    assert not any("test ferry moves" in t or "bad turn" in t for t in told)  # Off-screen: no line.
    stories.settle(sim)
    assert "test_ashes" in sim.state.beats_due


def test_due_beats_list_the_nearest_expiry_first() -> None:
    opened = {"test_toll": 3, "test_road": 3, "test_ashes": 3}
    state = GameState(
        minutes=4 * DAY,
        beats_due={"test_road": 1, "test_ashes": 0, "test_toll": 3},
        story=StoryRun(id="test_ferry", turn=3, moved=3, opened=opened),
    )
    assert [b.id for _, b in arcs.due_beats(state, DATA)] == ["test_toll", "test_ashes", "test_road"]
    lines = [line for line in stories.lines(state, DATA, 9) if line.startswith("- Step")]
    assert "test_toll" in lines[0] and "1 day left" in lines[0]  # A tie on expiry keeps the file's order.
    assert "test_ashes" in lines[1] and "1 day left" in lines[1] and "left)" not in lines[2]


def test_beat_due_replays() -> None:
    state = GameState()
    apply_event(state, "beat_due", {"beat": "test_toll", "arc": "test_ferry", "day": 4})
    assert state.beats_due == {"test_toll": 4}
    assert GameState.model_validate({}).beats_due == {}  # An old save loads with none due.

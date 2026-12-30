"""MF11.S17 (D-263): the Table waits for a quiet moment in a board town."""

from pantheon.engine import arcs, quiet, weeks
from tests.engine.test_rest_skills_regions import DATA, call, turn
from tests.engine.test_weeks import ready
from tests.test_stories_d236 import FERRY, running


def test_d263_a_week_waits_for_the_chase_to_end() -> None:
    sim = ready()
    assert weeks.offer(sim.state, DATA, sim.turn) is not None
    sim.pressing = True
    quiet.settle(sim)
    assert weeks.card(sim.state, DATA, sim.turn) is not None  # An explicit request still works (D-242).
    assert weeks.offer(sim.state, DATA, sim.turn) is None
    sim.pressing = False
    quiet.settle(sim)
    assert weeks.offer(sim.state, DATA, sim.turn) is not None


def test_d263_an_open_story_step_keeps_the_week_off_even_when_its_reminder_rests() -> None:
    sim = running(FERRY)
    data = sim.rules.data
    sim.state.way_rests[f"story:{FERRY.id}"] = sim.state.region
    assert arcs.due_beats(sim.state, data)
    assert weeks.card(sim.state, data, sim.turn) is not None
    assert weeks.offer(sim.state, data, sim.turn) is None
    assert sim.state.story is not None
    sim.state.story.opened.clear()
    assert weeks.offer(sim.state, data, sim.turn) is not None


def test_d263_a_quiet_road_is_not_a_board_town() -> None:
    sim = ready()
    call(sim, "travel_to", place="greywater_shrine", reason="the road")
    assert weeks.offer(sim.state, DATA, sim.turn) is None
    sim = turn(sim)
    call(sim, "travel_to", place="cinder_ford", reason="back to town")
    assert weeks.offer(sim.state, DATA, sim.turn) is not None

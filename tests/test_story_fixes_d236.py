"""MF11.S5a (D-236, ENG-01, NAR-02): the story fixes of the slow mystery's playtest. The end card and the pay
come with the scene that tells the end, a story that is played never rests, the count towards being asked goes
on when the character comes back, and the narrator hears when a step's scene has been played. Every story here
is made up; the one canon file is read for its length alone."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine import stories, wayback, weeks
from pantheon.engine.arcs import due_beats
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState, Hook, StoryPast, replay
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import MAX_ON_THE_ROAD, MAX_PASSED, way_back
from pantheon.ui.cli import story_cards
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.test_session import SUGGEST, Game, _screen
from tests.test_stories_d236 import FERRY, PACE, ferry, game, later, of, play, put, running, sim_of
from tests.test_stories_s3_d236 import PLAIN_ITEM, end, ending_with, find, paid, settle, tell, told

__all__ = ["ferry", "game"]  # Fixtures.
FAR, TOWN = "open_road", "cinder_ford"
OWN = "story:single"


def far_story(**pays: Any) -> Arc:
    """`ending_with`, asked for in Cinder Ford and played out on the open road."""
    raw = ending_with(**pays).model_dump(mode="json")
    raw["endings"][0]["place"]["id"] = FAR
    return Arc.model_validate(raw)


def go(sim: Any, place: str) -> Any:
    sim.state.place = place
    return sim


def pass_over(sim: Any, thread: str = OWN) -> Any:
    """One turn whose menu leads to the thread, which the player then ignores."""
    sim = later(sim)
    sim.said = "I do something else"
    stories.begin(sim)
    wayback.begin(sim)
    sim.emit("actions_suggested", {"actions": [{"label": "Turn back to it", "leads_to": thread}]})
    wayback.settle(sim)
    return settle(sim)


# The end card waits for the closing scene.


def test_d236_the_next_brief_asks_for_the_end_and_what_it_gives() -> None:
    sim = running(ending_with(item=PLAIN_ITEM))
    assert "tells its end" not in told(sim.state, sim)
    sim = end(sim)
    brief = told(sim.state, sim)
    assert "this scene tells its end: The test ferry is gone." in brief
    assert "Let the character get Healing tonic (the item) in it" in brief
    assert FERRY.sheet.strip() in brief  # The scene that tells the end knows what is true (R16).
    sim = tell(sim)
    after = told(sim.state, sim)
    assert "tells its end" not in after and FERRY.sheet.strip() not in after


@pytest.mark.parametrize("held_up", ["fight", "downed", "trial", "engine"])
def test_d236_the_card_waits_until_a_scene_could_tell_the_end(held_up: str) -> None:
    sim = end(running(ending_with()))
    busy = later(sim)
    if held_up == "engine":  # The engine wrote the scene (NAR-07), and it tells no story's end.
        stories.begin(busy)
        busy.story_told = None
    else:
        was = busy.state
        on: dict[str, dict[str, Any]] = {
            "fight": {"fight": object()},
            "downed": {"downed": True},
            "trial": {"trial": SimpleNamespace(away=False)},
        }
        busy.state = was.model_copy(update=on[held_up])
        assert "tells its end" not in "\n".join(stories.lines(busy.state, busy.rules.data, busy.turn))
        stories.begin(busy)
        busy.state = was  # Over by the time this turn commits.
    settle(busy)
    assert paid(busy) == [] and busy.state.story_closing == "single"
    assert paid(tell(busy))


@pytest.mark.parametrize("breaks_out", ["fight", "downed", "trial"])
def test_d236_trouble_in_the_closing_scene_does_not_tell_the_end_twice(breaks_out: str) -> None:
    """The scene told the end before it began, so the pay comes now and the next brief is silent."""
    sim = later(end(running(ending_with(item=PLAIN_ITEM))))
    stories.begin(sim)
    if breaks_out == "downed":
        sim.state.downed = True
    elif breaks_out == "fight":
        foes = [{"name": "Test Hound", "threat": "minion", "tier": 0, "person": True}]
        begun = apply_tool(sim, "start_fight", {"foes": foes, "reason": "they come"})
        assert begun.accepted, begun.reason
    else:
        sim.events.append(("trial_opened", {}))
    stories.settle(sim)
    assert paid(sim) and sim.state.story_closing is None
    sim.state.fight, sim.state.downed = None, False
    assert "tells its end" not in told(sim.state, sim)
    assert paid(tell(sim)) == []


def test_d236_an_ending_no_longer_written_blocks_nothing() -> None:
    lost = StoryPast(result="ended", turn=3, ending="cut_since")
    sim = sim_of(ending_with(), at=19, stories={"single": lost})
    assert sim.state.story_holds
    sim = tell(sim)
    assert paid(sim) == [] and sim.state.story_closing is None and not sim.state.story_holds


def test_d236_nothing_else_opens_before_the_end_is_told() -> None:
    sim = end(running(ending_with()))
    assert sim.state.story is None and sim.state.story_holds
    assert weeks.in_the_middle(sim.state, sim.rules.data, sim.turn + 1)
    assert left_off(sim.state, sim.rules.data).waiting[0].who == FERRY.name
    sim = tell(sim)
    assert not sim.state.story_holds
    assert FERRY.name not in [w.who for w in left_off(sim.state, sim.rules.data).waiting]


def test_d236_a_story_let_go_has_no_end_to_tell() -> None:
    sim = running(ending_with())
    stories.offer(sim, "single", leave=True)
    stories.answer(sim, yes=False)
    assert sim.state.story_closing is None and not sim.state.story_holds
    assert sim_of(stories={"x": StoryPast(result="ended", turn=3)}).state.story_closing is None


def test_d236_the_truths_stay_in_the_journal_until_the_end_is_told() -> None:
    sim = running(ending_with())
    assert find(sim) == ""
    before = story_cards.under_way(sim.state, sim.rules.data)
    sim = end(sim)
    assert before is not None and before["truths"]
    assert story_cards.under_way(sim.state, sim.rules.data) == before
    assert story_cards.past(sim.state, sim.rules.data) == []
    sim = tell(sim)
    assert story_cards.under_way(sim.state, sim.rules.data) is None
    assert len(story_cards.past(sim.state, sim.rules.data)) == 1
    assert sim.state.stories["single"].truths == []


def test_d236_a_save_that_ended_and_was_not_paid_goes_on() -> None:
    """Written before this slice: the past story has no `truths`, a near one no `waited`."""
    old = sim_of(ending_with(), at=20)
    raw = old.state.model_dump(mode="json")
    raw["stories"] = {"single": {"result": "ended", "turn": 18, "ending": "over", "paid": False}}
    raw.pop("story_waited")
    old.state = GameState.model_validate(raw)
    assert "tells its end" in told(old.state, old)
    assert paid(tell(old))


# A story that is played never rests.


def test_d236_a_story_nobody_plays_still_rests() -> None:
    sim = running(far_story())
    for _ in range(MAX_ON_THE_ROAD):
        assert OWN not in sim.state.way_rests
        sim = pass_over(sim)
    assert OWN in sim.state.way_rests


def test_d236_a_story_never_rests_in_its_own_place() -> None:
    sim = go(running(far_story()), FAR)
    for _ in range(MAX_PASSED + 1):
        sim = pass_over(sim)
        assert sim.state.way_rests == {} and sim.state.way_shown == {}


def test_d236_coming_to_its_place_wakes_a_story() -> None:
    sim = running(far_story())
    for _ in range(MAX_ON_THE_ROAD):
        sim = pass_over(sim)
    assert "(resting)" in told(sim.state, sim)
    start = sim.state.model_copy(deep=True)
    go(sim, FAR)
    start.place = FAR
    there = later(sim)
    wayback.settle(there)  # No menu at all this turn.
    way = way_back(there.state, there.rules.data)
    assert there.state.way_rests == {} and way is not None and way.id == OWN
    assert of(there, "way_woken") == [{"thread": OWN}]
    assert replay(there.events, start) == there.state


def test_d236_the_town_that_asks_is_not_the_storys_place() -> None:
    """A character is in the town where a story is asked for with no thought of it, so it rests as before."""
    sim = running(ending_with())
    assert not stories.in_its_place(sim.state, sim.rules.data, sim.rules.data.arcs[0])
    for _ in range(MAX_ON_THE_ROAD):
        sim = pass_over(sim)
    assert OWN in sim.state.way_rests


def test_d236_a_truth_starts_the_count_again() -> None:
    sim = running(far_story())
    for _ in range(MAX_PASSED - 1):
        sim = pass_over(sim)
    found = later(sim)
    assert find(found) == ""
    sim = pass_over(found)
    assert OWN not in sim.state.way_rests and sim.state.way_shown == {OWN: 1}


def test_d236_other_threads_rest_in_a_storys_place() -> None:
    hook = Hook(id=7, turn=1, description="a debt", source_choice="x", due_condition="x", due_day=0)
    sim = go(running(far_story()), FAR)
    sim.state.hooks.append(hook)
    for _ in range(MAX_PASSED):
        sim = pass_over(sim, "hook:7")
    assert "hook:7" in sim.state.way_rests


# The count towards being asked goes on.


def _near_for(sim: Any, turns: int) -> Any:
    """The story near for so many turns, and then the character leaves town."""
    stories.settle(sim)
    gone = go(later(sim, turns), FAR)
    stories.settle(gone)
    assert gone.state.story_near is None and gone.state.story_waited == {"single": turns}
    return gone


def test_d236_the_count_goes_on_when_the_character_comes_back() -> None:
    sim = _near_for(sim_of(ending_with()), PACE.unasked_turns - 2)
    back = go(later(sim, 12), TOWN)
    stories.settle(back)
    assert back.state.story_near is not None and not back.state.story_near.waits
    assert back.state.story_waited == {}
    soon = later(back)
    stories.settle(soon)
    assert soon.state.story_near is not None and soon.state.story_near.waits


def test_d236_the_count_adds_up_over_two_absences() -> None:
    sim = _near_for(sim_of(ending_with()), 3)
    back = go(later(sim, 5), TOWN)
    stories.settle(back)
    gone = go(later(back, 4), FAR)
    stories.settle(gone)
    assert gone.state.story_waited == {"single": 7}
    home = go(later(gone, 5), TOWN)
    stories.settle(home)
    assert home.state.story_near is not None and home.state.story_near.waits  # At once: the 8th turn.


def test_d236_a_refusal_ends_the_count() -> None:
    sim = _near_for(sim_of(ending_with()), 5)
    back = go(later(sim), TOWN)
    stories.settle(back)
    stories.offer(back, "single")
    stories.answer(back, yes=False)
    again = later(back, PACE.again_turns)
    stories.settle(again)
    assert again.state.story_near is not None and again.state.story_near.waited == 0


# Steps keep up with play.


def _welcome() -> Arc:
    """A first step that only has to happen, on the open road."""
    raw = far_story().model_dump(mode="json")
    raw["beats"][0] |= {"proof": "happens", "ways": []}
    return Arc.model_validate(raw)


def test_d236_the_narrator_hears_that_a_scene_has_been_played() -> None:
    says = "this scene has most likely been played"
    sim = running(_welcome())
    assert says not in told(sim.state, sim)
    there = go(later(sim), FAR)
    assert says in told(there.state, there)
    knows = running(_welcome())
    assert find(knows) == "" and says not in told(knows.state, knows)  # Not there yet (MF11.S13).
    choice = go(running(far_story()), FAR)
    assert due_beats(choice.state, choice.rules.data) and says not in told(choice.state, choice)


def test_d236_a_step_that_opens_this_turn_is_not_called_played() -> None:
    sim = go(running(_welcome()), FAR)
    assert sim.state.story is not None
    opened = sim.state.story.opened["single_a"]
    lines = "\n".join(stories.lines(sim.state, sim.rules.data, opened))
    assert "opens this turn" in lines and "most likely been played" not in lines


def test_d236_a_played_step_closes_in_one_call() -> None:
    sim = go(running(_welcome()), FAR)
    done = {"beat_id": "single_a", "outcome": "done", "reason": "they were made welcome"}
    assert apply_tool(sim, "record_beat", done).accepted


# The length is honest, and the page never locks.


def test_d236_the_mystery_says_one_long_sitting() -> None:
    assert WORLD.data is not None
    arc = next(a for a in WORLD.data.arcs if a.id == "quiet_dog")
    assert arc.length == "one long sitting"


def test_d236_an_engine_written_scene_keeps_the_card_back(ferry: Game, tmp_path: Path) -> None:
    """Through a real session: a turn the engine had to write leaves the end for the next one."""
    put(ferry, "story_begun", {"story": "test_ferry", "name": "x", "adopted": False, "turn": 3})
    put(ferry, "beat_due", {"beat": "test_ashes", "arc": "test_ferry", "day": 0, "turn": 3})
    play(ferry, "I look around", "The posts leaned over the water.")  # The first step opens here too.
    fails = {"beat_id": "test_toll", "outcome": "failed", "reason": "it went wrong"}
    play(ferry, "I walk away from the crew", "They shouted after him.", ("record_beat", fails))
    ashes = {"beat_id": "test_ashes", "outcome": "done", "reason": "it took place"}
    assert ferry("begin", "I look at the ashes")[0] == 0
    assert ferry.narrate("They were still warm.")[0] == 0
    for step in (
        ("tool", "record_beat", json.dumps(ashes)),
        ("tool", "suggest_actions", SUGGEST),
        ("commit",),
    ):
        code, out = ferry(*step)
        assert code == 0, out
    assert _screen(ferry, tmp_path)["story_end"] is None
    code, brief = ferry("begin", "I sit down")
    assert code == 0 and "this scene tells its end" in brief
    for _ in range(3):  # Refused on the first try and every retry, so the engine writes the turn (NAR-07).
        ferry.narrate("Wren sat 99 feet from the water.")
    code, out = ferry("commit")
    assert code == 0, out
    before = _screen(ferry, tmp_path)
    assert before["story_end"] is None and before["story_now"] is not None
    play(ferry, "I look back once", "Only the posts still stood.")
    after = _screen(ferry, tmp_path)
    assert after["story_end"] is not None and after["version"] != before["version"]


@pytest.mark.parametrize(
    ("said", "taken"),
    [("I check the lock.", True), ("I do not check the lock", False), ("I might check the lock", False)],
)
def test_eng01_first_person_reminder_only(said: str, taken: bool) -> None:
    sim = running(ending_with(item=PLAIN_ITEM))
    sim.emit("actions_suggested", {"actions": [{"label": "Check the lock", "leads_to": OWN}]})
    sim.said = said
    wayback.begin(sim)
    assert any(t == "way_taken" for t, _ in sim.events) is taken

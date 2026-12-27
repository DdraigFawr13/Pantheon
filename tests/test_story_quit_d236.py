"""MF11.S12 (D-236, ENG-01, NAR-04): the scene that tells a story's end is given every line of the card that
stands below it, and a player who says they are done with a story is heard at any time, in a fight too. The
stories played here are made up; canon's are read for ids and counts alone."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.state import GameState
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli import story_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.test_session import FIGHT_SUGGEST, Game, _screen
from tests.test_stories_d236 import FERRY, LEAVE, ferry, game, later, of, play, put, running
from tests.test_stories_s3_d236 import end, ending_with, settle, tell, told
from tests.test_woven_stories_d263 import MILL, OTHER, parted, turn

__all__ = ["ferry", "game"]  # Fixtures.
QUIT = {"story": "single", "leave": True}
FOE = {"name": "Test Hound", "threat": "minion", "tier": 0, "creature": "dog"}


def quits(sim: Any, story: str = "single") -> str:
    """Why the player's word was refused, or nothing."""
    return apply_tool(sim, "offer_story", {**QUIT, "story": story}).reason or ""


def fighting(*tales: Arc) -> Any:
    sim = running(*(tales or (ending_with(),)))
    begun = apply_tool(sim, "start_fight", {"foes": [FOE], "reason": "it comes"})
    assert begun.accepted, begun.reason
    return sim


def won(sim: Any) -> Any:
    """The next turn, in which the fight is over."""
    sim = later(sim)
    sim.state.fight = None
    return sim


# The card and the scene above it.


def test_d236_the_closing_scene_is_given_every_line_of_its_card() -> None:
    raw = ending_with().model_dump(mode="json")
    raw["beats"][0]["ways"][0]["after"] = "You told the test cook the whole of it."
    raw["endings"][0]["place"] = {"id": "cinder_ford", "text": "The test posts stand in the river."}
    sim = end(running(Arc.model_validate(raw)))
    brief = told(sim.state, sim)
    sim = tell(sim)
    card = story_cards.end_card(sim.state, sim.rules.data, sim.events)
    assert card is not None and card["label"] == "Story over"
    assert card["after"] == ["You told the test cook the whole of it."]
    assert card["facts"][1] == ["Cinder Ford", "The test posts stand in the river."]
    for line in (*card["after"], card["shown"], ": ".join(card["facts"][1])):
        assert line in brief, line
    assert "speak against a line of it" in brief
    assert "speak against a line of it" not in told(sim.state, sim)  # Told once.


# Saying that you are done.


def test_d236_quitting_in_a_fight_is_heard_and_asked_once_it_is_over() -> None:
    sim = fighting()
    assert "in a fight too, call offer_story with story single" in told(sim.state, sim)
    assert quits(sim) == ""
    assert sim.state.story_offer is None and sim.state.story_quit == "single"
    line = f"Heard: you are done with {FERRY.name}. The game asks you as soon as the fight is over."
    assert line in [
        s.replace("[bold]", "").replace("[/bold]", "") for s in ledger_lines(sim.events, sim.rules.data)
    ]
    assert "has heard it" in told(sim.state, sim) and "call offer_story with" not in told(sim.state, sim)
    assert "heard it already" in quits(sim)
    settle(sim)
    assert of(sim, "story_offered") == []  # The fight still runs.
    sim = settle(won(sim))
    assert of(sim, "story_offered") == [{"story": "single", "leave": True, "turn": sim.turn}]
    assert sim.state.story_quit is None
    assert stories.answer(sim, yes=False).startswith("[I let ")
    assert sim.state.stories["single"].result == "left"


@pytest.mark.parametrize("busy", ["downed", "vow_offer"])
def test_d236_quitting_waits_for_whatever_stands_in_the_way(busy: str) -> None:
    sim = running(ending_with())
    was = sim.state
    sim.state = was.model_copy(update={busy: True if busy == "downed" else object()})
    assert quits(sim) == ""
    sim.state = sim.state.model_copy(update={busy: getattr(was, busy)})
    settle(sim)
    assert of(sim, "story_offered") and sim.state.story_quit is None


def test_d236_a_story_that_ends_first_takes_the_word_with_it() -> None:
    sim = fighting()
    assert quits(sim) == ""
    sim = end(won(sim))
    assert of(sim, "story_ended") and of(sim, "story_offered") == [] and sim.state.story_quit is None


def test_d236_only_a_story_under_way_can_be_quit_and_none_begins_in_a_fight() -> None:
    sim = fighting()
    assert "is not a story that is running" in quits(sim, "no_such")
    assert sim.state.story_quit is None
    near = apply_tool(sim, "offer_story", {"story": "single"})
    assert not near.accepted and "not in a fight" in (near.reason or "")
    calm = running(ending_with())
    assert quits(calm) == "" and calm.state.story_offer is not None and calm.state.story_quit is None
    assert "open already" in quits(later(calm))


def test_d236_a_story_between_two_meetings_can_be_quit_in_a_fight() -> None:
    sim = parted(MILL, OTHER)
    assert apply_tool(sim, "start_fight", {"foes": [FOE], "reason": "it comes"}).accepted
    assert quits(sim, "test_mill") == "" and "has heard it" in told(sim.state, sim)
    sim = turn(won(sim))
    assert sim.state.story_offer is not None and sim.state.story_offer.id == "test_mill"


def test_d236_an_older_save_has_nobody_waiting_to_quit() -> None:
    raw = running(ending_with()).state.model_dump(mode="json")
    del raw["story_quit"]
    assert GameState.model_validate(raw).story_quit is None


# Letting go has a card of its own.


def in_fight(game: Game, said: str, prose: str, tool: str, args: dict[str, Any]) -> None:
    """One turn that ends in a fight, with one call of the narrator's."""
    assert game("begin", said)[0] == 0
    assert "Prose accepted" in game.narrate(prose)[1]
    for step in (("tool", tool, json.dumps(args)), ("tool", "suggest_actions", FIGHT_SUGGEST), ("commit",)):
        code, out = game(*step)
        assert code == 0 and "Rejected" not in out, out


def test_d236_letting_go_shows_a_card(ferry: Game, tmp_path: Path) -> None:
    """Through a real session, from the word in a fight to the scene after the answer."""
    begun = {"story": "test_ferry", "name": "x", "adopted": False, "turn": 3}
    put(ferry, "story_begun", begun)
    put(ferry, "beat_due", {"beat": "test_toll", "arc": "test_ferry", "day": 0, "turn": 3})
    foes = {"foes": [FOE], "reason": "it comes"}
    in_fight(ferry, "I look around", "The dog came at once.", "start_fight", foes)
    before = _screen(ferry, tmp_path)
    in_fight(ferry, "I am done with this job for good", "The dog did not care.", *LEAVE)
    heard = _screen(ferry, tmp_path)
    assert any(line.startswith("Heard: you are done with") for line in heard["ledger"]), heard["ledger"]
    assert heard["version"] != before["version"] and heard["offers"] == []
    put(ferry, "fight_ended", {"result": "fled"})
    play(ferry, "I look around", "The road was quiet.")
    asked = _screen(ferry, tmp_path)
    assert [o["id"] for o in asked["offers"]] == ["story:yes", "story:no"] and asked["story_end"] is None
    code, out = ferry("story", "no")
    assert code == 0, out
    card = _screen(ferry, tmp_path)["story_end"]
    assert card["label"] == "Story let go" and card["name"] == FERRY.name and "does not" not in card["shown"]
    code, brief = ferry("begin", "[I let it go. Narrate the moment.]")
    assert code == 0 and "The game's own card stands below this scene" in brief
    assert ferry("abandon")[0] == 0
    play(ferry, "[I let it go. Narrate the moment.]", "Nobody shouted after them.")
    assert _screen(ferry, tmp_path)["story_end"] == card
    play(ferry, "I walk on", "The road was dry.")
    assert _screen(ferry, tmp_path)["story_end"] is None
    assert "PLANTED" not in json.dumps(card)


def test_d236_the_plain_game_shows_the_same_card() -> None:
    sim = running(ending_with())
    assert quits(sim) == ""
    stories.answer(sim, yes=False)
    lines = story_cards.end_lines(sim.state, sim.rules.data, sim.events)
    assert lines[0] == f"Story let go: {FERRY.name}" and lines[-1].startswith("You keep: ")


def test_d236_the_page_names_the_card() -> None:
    html = (Path(__file__).resolve().parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert 'el("div", "mlabel", e.label || "Story over")' in html


def test_d236_every_written_ending_reaches_the_scene_that_tells_it() -> None:
    """Canon, by id: the brief of the closing scene holds both lines of each ending."""
    assert WORLD.data is not None
    for arc in WORLD.data.arcs:
        for ending in arc.endings:
            sim = running(ending_with())
            past = {"result": "ended", "turn": 3, "ending": ending.id}
            state = GameState.model_validate(
                {**sim.state.model_dump(), "story": None, "stories": {arc.id: past}}
            )
            brief = "\n".join(stories.lines(state, WORLD.data, sim.turn))
            assert (ending.shown in brief) and (ending.place.text in brief), f"{arc.id}.{ending.id}"

"""MF11.S16 (D-263 "S14's fixes", ENG-01, NAR-04, GAME-04): a story says where it goes on, its end card names
its own fights, no rumour of the rival comes while they are there, and a night's rest works in the scene that
ends a story inside its rift. Every story played here is made up; canon is read by id and never by text."""

from typing import Any

import pytest

from pantheon.engine import stories, story_where
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState, StoryRun
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli import story_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import Arc
from tests import test_strange_rift_d264 as rift
from tests.conftest import WORLD
from tests.engine.test_ford_people import RIVAL
from tests.engine.test_tools import sworn
from tests.test_stories_d236 import later, of
from tests.test_woven_stories_d263 import (
    APART,
    FAR,
    HAND,
    MILL,
    MILLER,
    TOWN,
    close,
    fell,
    fight,
    go,
    over,
    parted,
    person,
    quiet,
    record,
    taken_up,
    told,
    turn,
)

assert WORLD.data is not None
DATA = WORLD.data
WON, LOST = "You beat the test miller.", "You lost to the test miller."


def ledger(sim: Simulation) -> str:
    return "\n".join(ledger_lines(sim.events, sim.rules.data))


def journal(sim: Simulation) -> str:
    row = story_cards.apart(sim.state, sim.rules.data)
    assert row is not None
    return str(row["offer"])


def told_mill(**foe: Any) -> Arc:
    """The mill with what its card says of a fight."""
    raw = MILL.model_dump(mode="json")
    raw["foes"][0] |= {"won": WON, "lost": LOST, **foe}
    return Arc.model_validate(raw)


# Where it goes on.


@pytest.mark.parametrize(
    "when, where",
    [
        ('town == "cinder_ford"', "Cinder Ford"),
        ('steps >= 5 and (town == "cinder_ford" or place == "tallyhouse_of_brannock")', "or the Tallyhouse"),
        ('steps >= 5 and not town == "cinder_ford"', ""),
        ("steps >= 5", ""),
    ],
)
def test_d263_the_place_is_read_from_the_meetings_own_condition(when: str, where: str) -> None:
    raw = MILL.model_dump(mode="json")
    raw["meetings"][0]["when"] = when
    said = story_where.name(
        DATA, Arc.model_validate(raw), StoryRun(id="test_mill", turn=1, moved=1, meeting=2)
    )
    assert where in said and bool(said) is bool(where)


def test_d263_every_meeting_of_canon_has_a_place_to_name() -> None:
    for arc in DATA.arcs:
        for n in range(2, arc.last_meeting + 1):
            assert story_where.name(DATA, arc, StoryRun(id=arc.id, turn=1, moved=1, meeting=n)), (arc.id, n)


def test_d263_it_is_time_is_said_once_and_only_to_who_is_elsewhere() -> None:
    sim = quiet(go(parted(), FAR), APART - 1)
    assert "goes on later, in Cinder Ford." in journal(sim)
    stories.settle(sim)
    assert of(sim, "story_called") == [
        {"story": "test_mill", "name": MILL.name, "where": "Cinder Ford", "turn": sim.turn}
    ]
    assert "It is time:[/bold] The Test Mill goes on in Cinder Ford, once you are there." in ledger(sim)
    assert "It is time: it goes on in Cinder Ford" in journal(sim)
    sim = later(sim)
    assert "It is time: it goes on in Cinder Ford" in left_off(sim.state, sim.rules.data).waiting[0].why
    assert "It goes on in Cinder Ford" in told(sim) and "the wait is over" in told(sim)
    for _ in range(3):
        stories.settle(sim)
        assert of(sim, "story_called") == []
        sim = later(sim)
    stories.settle(go(sim, TOWN))
    assert of(sim, "story_returned") and sim.state.story is not None and not sim.state.story.called


def test_d263_who_is_in_the_town_already_is_not_sent_there() -> None:
    raw = MILL.model_dump(mode="json")
    raw["meetings"][0]["when"] = 'town == "cinder_ford" and steps >= 90'
    sim = quiet(parted(Arc.model_validate(raw)), APART + 3)
    assert sim.state.story_apart is not None and not sim.state.story_apart.called


def test_d263_a_save_whose_wait_is_long_over_hears_it_on_its_next_turn() -> None:
    sim = go(parted(), FAR)
    assert sim.state.story_apart is not None
    old = sim.state.model_dump()
    for key in ("aside", "called", "fought"):
        del old["story_apart"][key]
    sim = Simulation(GameState.model_validate(old), sim.rng, sim.rules, sim.turn + 2 * APART)
    stories.settle(sim)
    assert "It is time" in ledger(sim) and "goes on later" not in ledger(sim)


# Later, once the scene is over.


@pytest.mark.parametrize(
    "event",
    [
        ("arrived", {"place": FAR, "name": "Far", "region": "ford_reaches", "region_name": "Ford"}),
        ("time_advanced", {"minutes": 480, "span": "rest", "reason": "sleep"}),
    ],
    ids=["gone elsewhere", "slept"],
)
def test_d263_goes_on_later_waits_until_the_scene_is_over(event: tuple[str, dict[str, Any]]) -> None:
    sim = parted()
    stories.settle(sim)
    assert "goes on later" not in ledger(sim)
    sim = later(sim)
    sim.events.append(event)
    stories.settle(sim)
    assert "The Test Mill goes on later, in Cinder Ford." in ledger(sim)
    sim = later(sim)
    sim.events.append(event)
    stories.settle(sim)
    assert of(sim, "story_set_aside") == []


def test_d263_the_way_to_the_scene_that_closed_it_does_not_end_that_scene() -> None:
    sim = close(taken_up(), "mill_wheel", way="tell")
    sim.events.append(("time_advanced", {"minutes": 480, "span": "rest", "reason": "sleep"}))
    sim.said = "I make up my mind about it"
    assert record(sim, "mill_talk", chosen="I make up my mind") == ""
    stories.settle(sim)
    assert of(sim, "story_parted") and "goes on later" not in ledger(sim)


def test_d263_a_scene_that_never_ends_is_over_after_three_turns() -> None:
    sim = parted()
    said = []
    for _ in range(5):
        stories.settle(sim)
        said.append(bool(of(sim, "story_set_aside")))
        sim = later(sim)
    assert said == [False, False, True, False, False]


def test_d263_an_old_saves_parting_was_told_when_it_happened() -> None:
    old = [("story_parted", {"story": "test_mill", "name": MILL.name, "meeting": 2, "turn": 9})]
    assert ledger_lines(old, DATA) == ["The Test Mill goes on later."]


# The card at the end names the story's own fights.


@pytest.mark.parametrize(
    "how, fallen, says",
    [
        ("victory", ["Test Miller", "Mill hand"], WON),
        ("fled", ["Test Miller"], WON),
        ("reckoning", [], LOST),
        ("reckoning", ["Test Miller"], WON),
        ("fled", [], None),
        ("story", [], None),
        ("story", ["Mill hand"], None),
    ],
)
def test_d263_the_card_names_a_fight_won_or_lost(how: str, fallen: list[str], says: str | None) -> None:
    arc = told_mill()
    sim = close(taken_up(arc), "mill_wheel", way="tell")
    assert fight(sim, MILLER, HAND) == ""
    fell(sim, *fallen)
    over(sim, how)
    assert stories.done_lines(sim.state, arc) == ["You told her.", *([says] if says else [])]


def test_d263_a_fight_stands_where_it_came_among_the_steps() -> None:
    arc = told_mill()
    sim = taken_up(arc)
    assert fight(sim, MILLER, HAND) == ""
    fell(sim, "Test Miller")
    over(sim, "story")
    sim = close(close(turn(sim), "mill_wheel", way="tell"), "mill_grave")
    assert sim.state.story is None
    stories.begin(sim)
    assert f"It says: {WON} / You told her." in told(sim)  # The scene above the card reads it too.
    stories.settle(sim)
    card = story_cards.end_card(sim.state, sim.rules.data, sim.events)
    assert card is not None and card["after"] == [WON, "You told her."]


def test_d263_a_step_and_its_fight_that_say_the_same_say_it_once() -> None:
    arc = told_mill(won="You told her.")
    sim = close(taken_up(arc), "mill_wheel", way="tell")
    assert fight(sim, MILLER) == ""
    fell(sim, "Test Miller")
    over(sim, "story")
    assert stories.done_lines(sim.state, arc) == ["You told her."]


def test_d263_only_the_lead_foe_himself_stands_for_his_fight() -> None:
    arc = told_mill()
    sim = taken_up(arc)
    assert fight(sim, person("Mill hand", "minion")) == ""
    fell(sim, "Mill hand")
    over(sim, "victory")
    assert of(sim, "story_fought") == []


def test_d236_a_fight_the_rest_of_a_band_won_is_lost() -> None:
    """The first of them fell, and those with him brought the character down: that is no win. A lead foe who
    fell is beaten all the same (the row above)."""
    raw = told_mill().model_dump(mode="json")
    said = {"won": "You beat a thug.", "lost": "You lost to the thugs."}
    raw["foes"].append(
        {"called": ["thug"], "who": "two thugs", "fights": "you", "strength": {1: {"minion": 2}}} | said
    )
    arc = Arc.model_validate(raw)
    sim = taken_up(arc)
    assert fight(sim, person("First thug", "minion"), person("Second thug", "minion")) == ""
    fell(sim, "First thug")
    over(sim, "reckoning")
    assert stories.done_lines(sim.state, arc) == ["You lost to the thugs."]


def test_d263_he_fell_in_a_save_from_before() -> None:
    arc = told_mill()
    sim = close(taken_up(arc), "mill_wheel", way="tell")
    sim.emit("story_foe_beaten", {"story": "test_mill", "foe": "miller"})
    assert stories.done_lines(sim.state, arc) == ["You told her.", WON]


@pytest.mark.parametrize("how, says", [("killed", True), ("spared", False), ("settled", False)])
def test_d264_a_creature_has_to_die_for_its_line(how: str, says: bool) -> None:
    raw = rift.raw()
    raw["foes"][0] |= {"won": "It was killed.", "lost": "It beat you."}
    sim = rift.evening(rift.inside(Arc.model_validate(raw)))
    assert rift.fight(sim, rift.shade()) == "" and sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    if how == "settled":
        sim.emit("foe_settled", {"foe": foe.id, "hits": 9, "damage": foe.hp, "name": foe.name})
    else:
        rift.fell(sim, foe.name)
    if how == "spared":
        sim.emit("foe_spared", {"foe": foe.id, "name": foe.name})
    over(sim, "story")
    (arc,) = sim.rules.data.arcs
    assert ("It was killed." in stories.done_lines(sim.state, arc)) is says


def test_d236_every_foe_of_a_written_story_has_its_two_lines() -> None:
    rows = [(arc.id, own) for arc in DATA.arcs for own in arc.foes]
    assert len(rows) > 10
    assert [(arc, own.ref) for arc, own in rows if not (own.won and own.lost)] == []
    for arc, own in rows:
        assert not {own.won, own.lost} & {own.who, own.fights, own.turn}, arc


# No rumour of the rival while they are there.


def beside(sim: Simulation, turns_ago: int, name: str = RIVAL.name) -> Simulation:
    here = [{"name": name, "role": ""}]
    sim.emit("moment_told", {"turn": sim.turn, "now": "Supper.", "here": here})
    return later(sim, turns_ago)


def days(sim: Simulation) -> list[dict[str, Any]]:
    assert apply_tool(sim, "advance_time", {"span": "days", "count": 10, "reason": "the road"}).accepted
    return of(sim, "rival_rumoured")


def test_d124_no_rumour_of_the_rival_while_they_travel_along() -> None:
    assert len(days(later(sworn()))) == 1
    assert len(days(beside(later(sworn()), 1, "Somebody Else"))) == 1
    sim = beside(later(sworn()), 5)
    assert days(sim) == []
    sim = later(sim)  # Six turns since: they have gone, and the rumour that was held back comes.
    assert apply_tool(sim, "advance_time", {"span": "hours", "count": 1, "reason": "supper"}).accepted
    assert len(of(sim, "rival_rumoured")) == 1


# A night's rest in the scene that ends a story inside its rift.


def telling() -> Simulation:
    """The scene that tells the end, with the character still in there."""
    sim = rift.evening(rift.inside())
    while sim.state.story is not None:
        sim = rift.turn(sim)
    assert sim.state.in_story_rift
    stories.begin(sim)
    assert sim.story_told is not None
    return sim


@pytest.mark.parametrize("span", ["rest", "short_rest", "day"])
def test_d264_a_nights_rest_brings_the_character_out(span: str) -> None:
    sim = telling()
    assert "too: just call that" in rift.told(sim)
    assert rift.call(sim, "advance_time", span=span, count=1, reason="sleep at last") == ""
    kinds = [t for t, _ in sim.events]
    assert kinds.index("rift_left") < kinds.index("time_advanced") and sim.state.rift is None
    stories.settle(sim)
    assert len(of(sim, "rift_left")) == 1 and len(of(sim, "story_paid")) == 1


def test_d264_so_does_the_road_home() -> None:
    sim = telling()
    assert rift.call(sim, "travel_to", place=TOWN, reason="home") == ""
    assert sim.state.rift is None and sim.state.place == TOWN


def test_d264_a_refused_rest_leaves_the_character_where_they_are() -> None:
    sim = telling()
    assert "at most" in rift.call(sim, "advance_time", span="short_rest", count=9, reason="sleep")
    assert "already at" in rift.call(sim, "travel_to", place="rooks_road", reason="nowhere")
    assert sim.state.in_story_rift and of(sim, "rift_left") == []


def test_d264_before_the_end_nobody_sleeps_in_there() -> None:
    sim = rift.inside()
    stories.begin(sim)
    assert "leave_rift first" in rift.call(sim, "advance_time", span="rest", count=1, reason="sleep")


def test_d281_a_lost_fight_stays_in_the_brief_until_a_step_closes() -> None:
    """MF21.S5: the scenes that told the loss may be out of the brief when the open step is settled."""
    arc = told_mill()
    sim = close(taken_up(arc), "mill_wheel", way="tell")
    assert fight(sim, MILLER, HAND) == ""
    over(sim, "reckoning")
    sim = turn(turn(sim))
    assert f"The last fight of this story was lost: {LOST}" in told(sim)
    won = close(taken_up(arc), "mill_wheel", way="tell")
    assert fight(won, MILLER) == ""
    fell(won, "Test Miller")
    over(won, "story")
    assert "was lost" not in told(turn(turn(won)))

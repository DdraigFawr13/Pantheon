"""MF11.S8b (D-263, ENG-01, NAR-02): a written story with several meetings steps aside between them and comes
back, and its lead foe can be fought early for real. The names follow the journeys J1 to J10 in
docs/specs/woven-stories.md. Every story here is made up."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import arcs, combat, grudges, rival, stories
from pantheon.engine.leftoff import left_off
from pantheon.engine.rare_story_state import Beaten
from pantheon.engine.state import GameState, LeftFight, RiftRun, StoryRun, replay
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import MAX_ON_THE_ROAD, way_back
from pantheon.narrator import lengths
from pantheon.narrator.assemble import due_material, reminder
from pantheon.narrator.loop import turn_tools
from pantheon.storage.db import Database
from pantheon.ui.cli import session, story_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.arcs import arc_problems, load_arcs
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine.test_tools import RULES
from tests.test_m4_arcs import ARC_WORLD, DATA, FLAGS
from tests.test_session import Game, _screen
from tests.test_stories_d236 import (
    PACE,
    SCENE,
    _companion_step,
    _hunt,
    _past_word,
    _rival_scene,
    _written_word,
    game,
    later,
    near,
    of,
    play,
    put,
    record,
    shape,
    sim_of,
    walk,
)
from tests.test_story_fixes_d236 import pass_over

__all__ = ["game"]  # A fixture.
MILL = load_arcs(Path(__file__).parent / "fixtures" / "woven_arcs", WORLD.data, FLAGS)[0]
OTHER = shape("single", {"a": ""}, ("one", "two"))
FAR, TOWN = "open_road", "cinder_ford"
APART, BACK, HALF = PACE.apart_turns, PACE.back_turns, PACE.apart_turns // 2


def taken_up(*tales: Arc, **changes: Any) -> Simulation:
    """The mill taken up, on the turn after its first steps opened."""
    sim = near(sim_of(*(tales or (MILL,)), **changes))
    stories.offer(sim, "test_mill")
    stories.answer(sim, yes=True)
    stories.settle(sim)
    return later(sim)


def close(sim: Simulation, beat: str, **more: Any) -> Simulation:
    """One turn that closes a step on the player's own words; the turn after it."""
    sim.said = "I make up my mind about it"
    chosen = {} if beat in ("mill_grave", "mill_rope") else {"chosen": "I make up my mind"}
    assert record(sim, beat, **chosen, **more) == ""
    return turn(sim)


def turn(sim: Simulation) -> Simulation:
    stories.settle(sim)
    return later(sim)


def quiet(sim: Simulation, turns: int) -> Simulation:
    """Turns in which nothing of a story is played."""
    for _ in range(turns):
        sim = turn(sim)
        stories.begin(sim)
    return sim


def parted(*tales: Arc, way: str = "tell", **changes: Any) -> Simulation:
    """The first meeting played out, on the turn after the story stepped aside."""
    sim = close(taken_up(*tales, **changes), "mill_wheel", way=way)
    sim = close(sim, "mill_talk")
    assert sim.state.story is None and sim.state.story_apart is not None
    return sim


def back(way: str = "tell", **changes: Any) -> Simulation:
    """The story back in its next meeting, on the turn after its step opened."""
    sim = quiet(parted(way=way, **changes), APART)
    assert sim.state.story is not None
    return sim


def told(sim: Simulation) -> str:
    return due_material(sim.state, replace(ARC_WORLD, data=sim.rules.data), sim.turn)


def go(sim: Simulation, place: str) -> Simulation:
    sim.state = sim.state.model_copy(update={"place": place}, deep=True)
    return sim


# J1: it parts and comes back.


def test_d263_parts_and_comes_back() -> None:
    sim = close(taken_up(), "mill_wheel", way="hush")
    assert sim.state.story is not None and sim.state.story.meeting == 1  # A step is still open.
    sim.said = "I make up my mind about it"
    assert record(sim, "mill_talk", chosen="I make up my mind") == ""
    stories.settle(sim)
    assert of(sim, "story_parted") == [
        {"story": "test_mill", "name": MILL.name, "meeting": 2, "turn": sim.turn, "quiet": True}
    ]
    assert of(sim, "story_ended") == [] and "goes on later" not in "".join(ledger_lines(sim.events, DATA))
    left = sim.turn
    sim = later(sim)
    for _ in range(APART - 1):
        assert sim.state.story_apart is not None and sim.state.story is None
        assert "is not due" in record(sim, "mill_rope")
        sim = turn(sim)
    assert sim.turn == left + APART and sim.state.story is None
    stories.settle(sim)
    assert of(sim, "story_returned") == [
        {"story": "test_mill", "name": MILL.name, "meeting": 2, "turn": left + APART}
    ]
    assert "goes on." in "".join(ledger_lines(sim.events, DATA))
    run = sim.state.story
    assert run is not None and sim.state.story_apart is None and run.moved == sim.turn
    assert [b.id for _, b in arcs.due_beats(sim.state, sim.rules.data)] == ["mill_rope"]
    assert "opens this turn" in record(sim, "mill_rope")
    sim = close(later(sim), "mill_rope")  # And it parts again, with the third meeting ahead.
    assert sim.state.story_apart is not None and sim.state.story_apart.meeting == 3
    sim = close(quiet(sim, APART), "mill_brake")
    assert sim.state.story_closing == "test_mill" and sim.state.stories["test_mill"].ending == "quiet"


def test_d263_a_meeting_with_nothing_to_open_is_passed_over() -> None:
    sim = back(way="tell")
    assert sim.state.story is not None and sim.state.story.meeting == 3
    assert list(sim.state.story.opened)[-1] == "mill_brake"


def test_d263_a_passed_meeting_leaves_only_the_place_of_the_next_to_wait_for() -> None:
    raw = MILL.model_dump(mode="json")
    raw["meetings"][1]["when"] = f'place == "{FAR}"'
    sim = quiet(parted(Arc.model_validate(raw)), APART + 3)
    assert sim.state.story_apart is not None and sim.state.story_apart.meeting == 3
    stories.settle(go(sim, FAR))
    assert sim.state.story is not None and sim.state.story.meeting == 3


def test_d263_with_no_meeting_left_to_open_it_ends() -> None:
    raw = MILL.model_dump(mode="json")
    raw["beats"][-1]["when"] = 'way.mill_wheel == "hush"'
    sim = parted(Arc.model_validate(raw))
    sim = quiet(sim, APART)
    assert sim.state.story_apart is None and sim.state.story is None
    assert sim.state.stories["test_mill"].ending == "mule" and sim.state.story_closing == "test_mill"


@pytest.mark.parametrize(
    "held_up",
    [{"place": FAR}, {"rift": RiftRun(rift="x")}, {"downed": True}, {"vow_offer": object()}],
    ids=["elsewhere", "a rift", "downed", "another offer"],
)
def test_d263_the_next_meeting_waits_for_a_free_moment(held_up: dict[str, Any]) -> None:
    sim = quiet(parted(), APART - 1)
    free = sim.state
    sim.state = free.model_copy(update=held_up)
    stories.settle(sim)
    assert of(sim, "story_returned") == []
    sim.state = free
    stories.settle(sim)
    assert of(sim, "story_returned")


def test_d263_it_never_comes_back_between_turns() -> None:
    sim = quiet(parted(), APART - 1)
    stories.settle(sim, story=False)
    assert sim.state.story is None and of(sim, "story_meanwhile") == []


def test_d263_another_story_runs_in_between() -> None:
    sim = parted(MILL, OTHER)
    first = sim.turn - 1
    while sim.state.story_near is None:
        sim = turn(sim)
    assert sim.turn - 1 == first + BACK and sim.state.story_near.id == "single"
    stories.offer(sim, "single")
    stories.answer(sim, yes=True)
    sim = turn(sim)
    sim = quiet(sim, APART + 5)
    assert sim.state.story is not None and sim.state.story.id == "single"  # It holds the mill off.
    sim.said = "I make up my mind about it"
    assert record(sim, "single_a", way="one", chosen="I make up my mind") == ""
    stories.settle(sim)
    ended = sim.turn
    assert sim.state.story_closing == "single" and sim.state.story_apart is not None
    sim = later(sim)
    stories.begin(sim)
    stories.settle(sim)
    assert sim.state.stories["single"].paid
    sim = later(sim)
    while sim.state.story is None:
        sim = turn(sim)
    assert sim.state.story.id == "test_mill" and sim.turn - 1 == ended + BACK


def test_d263_a_story_only_near_steps_back_unrefused() -> None:
    sim = quiet(parted(MILL, OTHER), APART - 1)
    assert sim.state.story_near is not None
    waited = sim.turn - sim.state.story_near.turn
    asked = Simulation(sim.state.model_copy(deep=True), sim.rng, sim.rules, sim.turn)
    stories.offer(asked, "single")
    stories.settle(asked)  # Its open card waits for the player first.
    assert asked.state.story is None
    stories.settle(sim)
    assert sim.state.story is not None and sim.state.story_near is None
    assert "single" not in sim.state.stories and sim.state.story_waited == {"single": waited}


def test_d263_no_second_woven_story_beside_it() -> None:
    raw = json.loads(MILL.model_dump_json().replace("mill_", "loom_").replace("test_mill", "test_loom"))
    loom = Arc.model_validate(raw)
    sim = quiet(parted(MILL, loom), APART - 1)
    assert sim.state.story_near is None
    assert quiet(parted(MILL, OTHER), APART - 1).state.story_near is not None


def test_d263_a_woven_story_comes_near_first() -> None:
    assert near(sim_of(OTHER, MILL)).state.story_near.id == "test_mill"  # type: ignore[union-attr]


def test_d263_back_again_it_is_on_the_road_once_more() -> None:
    sim = back()
    assert sim.state.story is not None and not sim.state.story.reached
    way = way_back(sim.state, sim.rules.data)
    assert way is not None and way.id == "story:test_mill"
    for _ in range(MAX_ON_THE_ROAD):
        assert sim.state.way_rests == {}
        sim = pass_over(go(sim, TOWN), "story:test_mill")
    assert "story:test_mill" in sim.state.way_rests


# J2: apart, it holds nothing back.


@pytest.mark.parametrize("thread", [_past_word, _written_word, _hunt, _companion_step, _rival_scene])
def test_d263_apart_holds_nothing(thread: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rival, "due_scene", lambda state, data: SCENE)
    sim, opens = thread()
    run = StoryRun(id="test_mill", turn=sim.turn, moved=sim.turn, meeting=2)

    def with_(**changes: Any) -> Simulation:
        state = sim.state.model_copy(update=changes)
        return Simulation(state, sim.rng, sim.rules, sim.turn)

    assert not opens(with_(story=run))
    assert opens(with_(story_apart=run.model_copy(update={"apart": sim.turn})))


def test_d263_apart_it_is_no_way_back_and_never_asks() -> None:
    sim = go(parted(), FAR)
    way = way_back(sim.state, sim.rules.data)
    assert way is None or not way.id.startswith("story:")
    asked = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 3 * PACE.quiet_turns)
    stories.settle(asked)
    assert of(asked, "story_offered") == [] and asked.state.story_apart is not None


# J3: what he does meanwhile.


@pytest.mark.parametrize("way, row, heard", [("tell", 0, "sold his mule"), ("hush", 1, "buying rope")])
def test_d263_he_acts_meanwhile(way: str, row: int, heard: str) -> None:
    sim = quiet(parted(way=way), HALF - 1)
    assert "test_mule" not in str(sim.state.flags)
    stories.settle(sim)
    assert of(sim, "story_meanwhile") == [{"story": "test_mill", "row": row, "turn": sim.turn}]
    assert [heard in p["text"] for p in of(sim, "rumour_recorded")] == [True]
    assert sim.state.flags.get("story.test_mule", False) is (way == "tell")
    once = later(sim)
    stories.settle(once)
    assert of(once, "story_meanwhile") == [] == of(once, "rumour_recorded")


def test_d263_a_gap_with_nothing_written_is_settled_quietly() -> None:
    raw = MILL.model_dump(mode="json")
    raw["meetings"][0]["meanwhile"] = raw["meetings"][0]["meanwhile"][:1]
    sim = quiet(parted(Arc.model_validate(raw), way="hush"), HALF - 1)
    stories.settle(sim)
    assert of(sim, "story_meanwhile")[0]["row"] is None and of(sim, "rumour_recorded") == []


# J4: looking into him.


@pytest.mark.parametrize("other", [False, True])
def test_d263_looking_into_him(other: bool) -> None:
    sim = parted(MILL, OTHER)
    if other:
        sim = quiet(sim, BACK)
        stories.offer(sim, "single")
        stories.answer(sim, yes=True)
        sim = turn(sim)
    brief = told(sim)
    assert "Test Miller is away" in brief and "PLANTED flour" in brief
    assert (MILL.sheet.strip() in brief) is not other
    assert brief.count("What is true behind it") == 1
    assert "find_truth" in turn_tools(sim.state, "I ask about him", narrated=True)
    assert "has no truth where" in (apply_tool(sim, "find_truth", {"truth": "where", "clue": 1}).reason or "")
    assert apply_tool(sim, "find_truth", {"truth": "brake", "clue": 1}).accepted
    row = story_cards.apart(sim.state, sim.rules.data)
    offer = f"{MILL.offer} It goes on later, in Cinder Ford."
    assert row == {"name": MILL.name, "offer": offer, "truths": ["The test miller holds the brake."]}
    now = story_cards.under_way(sim.state, sim.rules.data)
    assert (now is not None) is other
    first = left_off(sim.state, sim.rules.data).waiting[0]
    assert first.who == (OTHER.name if other else MILL.name)
    assert "is not here" in fight(sim, MILLER)
    assert fight(sim, person("Mill hand", "minion")) == ""
    sim = Simulation(sim.state, sim.rng, sim.rules, sim.turn)
    assert sim.state.fight is not None


def test_d263_the_way_back_into_his_fight_is_shut_while_he_is_away() -> None:
    sim = parted()
    here = taken_up()
    assert fight(here, MILLER, HAND) == "" and here.state.fight is not None
    kept = LeftFight(fight=here.state.fight, minutes=sim.state.minutes, grudges_made=0)
    sim.state = sim.state.model_copy(update={"left_fight": kept})
    args = {"foes": [], "back": True, "reason": "back in"}
    assert "those foes have gone" in (apply_tool(sim, "start_fight", args).reason or "")
    here.state = here.state.model_copy(update={"left_fight": kept, "fight": None})
    assert apply_tool(here, "start_fight", args).accepted


# J5: fought early.


def person(name: str, threat: str, **more: Any) -> dict[str, Any]:
    return {"name": name, "threat": threat, "tier": 1, "person": True, **more}


MILLER, HAND = person("Test Miller", "elite"), person("Mill hand", "minion")


def fight(sim: Simulation, *foes: dict[str, Any]) -> str:
    return apply_tool(sim, "start_fight", {"foes": list(foes), "reason": "it comes to blows"}).reason or ""


def fell(sim: Simulation, *names: str) -> None:
    """A blow takes the last HP of each."""
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        if foe.name in names:
            sim.emit("foe_hit", {"foe": foe.id, "hits": 1, "damage": foe.hp, "name": foe.name})


def over(sim: Simulation, how: str) -> None:
    if how == "left":
        combat.leave_fight(sim, "a god steps in")
        return
    if how in ("fled", "victory"):
        combat._end_exchange(sim, how if how == "fled" else None, 0)
        return
    if how == "reckoning":
        sim.emit("downed", {})
        for _ in range(3):
            combat.downed_exchange(sim)
        return
    told = {"reason": "they break off", "got_away": how == "got_away"}
    assert apply_tool(sim, "end_fight", told).accepted


@pytest.mark.parametrize("how", ["story", "left", "got_away", "fled", "victory", "reckoning"])
def test_d263_fought_early(how: str) -> None:
    sim = taken_up()
    assert sim.state.story is not None and set(sim.state.story.opened) == {"mill_wheel", "mill_talk"}
    assert fight(sim, MILLER, HAND) == ""
    fell(sim, "Test Miller", *(["Mill hand"] if how == "victory" else []))
    over(sim, how)
    assert sim.state.fight is None and not sim.state.downed
    assert of(sim, "story_foe_beaten") == [{"story": "test_mill", "foe": "miller"}]
    stories.settle(sim)
    assert of(sim, "story_steps_dropped") == [{"story": "test_mill", "steps": ["mill_talk"]}]
    assert set(sim.state.story.opened) == {"mill_wheel", "mill_grave"}
    sim = later(sim)
    assert "has fallen" in told(sim) and "is not due" in record(sim, "mill_talk", "failed")
    assert "out of The Test Mill for good" in fight(sim, MILLER)
    assert "the story sets" in fight(sim, person("Mill hand", "standard"))
    sim = close(close(sim, "mill_wheel", way="tell"), "mill_grave")
    assert sim.state.story_apart is None and sim.state.stories["test_mill"].ending == "early"
    stories.begin(sim)
    assert "for good" in fight(sim, MILLER)  # Also in the scene that tells the end.


def test_d263_a_won_fight_still_closes_the_step_it_was_fought_in() -> None:
    sim = back()
    assert fight(sim, MILLER, HAND) == ""
    fell(sim, "Test Miller", "Mill hand")
    over(sim, "story")
    sim.said = "I finish it here and now"
    assert record(sim, "mill_brake", chosen="I finish it here") == ""
    stories.settle(sim)
    assert of(sim, "story_steps_dropped") == []
    assert sim.state.stories["test_mill"].ending == "felled"


@pytest.mark.parametrize("how", ["settled", "spared", "swept", "standing"])
def test_d263_who_lives_stays_in_the_story(how: str) -> None:
    sim = taken_up()
    assert fight(sim, MILLER) == ""
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    if how == "settled":
        sim.emit("foe_settled", {"foe": foe.id, "hits": 9, "damage": foe.hp, "name": foe.name})
    elif how == "spared":
        fell(sim, "Test Miller")
        sim.emit("foe_spared", {"foe": foe.id, "name": foe.name})
    elif how == "swept":
        sim.emit("foes_swept", {"foes": [foe.id]})
    over(sim, "story")
    assert of(sim, "story_foe_beaten") == []
    sim = turn(sim)
    assert sim.state.story is not None and "mill_talk" in sim.state.story.opened
    sim = close(close(sim, "mill_wheel", way="tell"), "mill_talk")
    assert fight(quiet(sim, APART), MILLER) == ""


def test_d263_no_grudge_forms_over_him() -> None:
    sim = taken_up()
    assert fight(sim, MILLER, HAND) == ""
    over(sim, "got_away")
    assert sim.state.grudges == []
    stranger = taken_up()
    assert fight(stranger, person("Rope thief", "elite")) == ""
    over(stranger, "got_away")
    assert [g.name for g in stranger.state.grudges] == ["Rope thief"]
    for name in ("Test Miller", "Rope thief"):  # The other way one forms: somebody the character held.
        grudges.hold(sim, Beaten(name=name, tier=1, threat="elite", person=True), "bottled")
    assert [g.name for g in sim.state.grudges] == ["Rope thief"]


def test_d263_only_his_whole_name_is_him() -> None:
    sim = taken_up()
    assert "one person" in fight(sim, MILLER, person("The miller", "minion"))
    assert fight(sim, person("The miller's hand", "minion")) == ""  # Somebody with him, met alone.
    fell(sim, "The miller's hand")
    over(sim, "story")
    assert of(sim, "story_foe_beaten") == []


# J6: the last fight.


def test_d263_the_last_fight() -> None:
    sim = back()
    assert "1 Tier 1 elite with 1 Tier 1 minion" in told(sim)
    assert "the first of these" in fight(sim, person("Test Miller", "minion"), person("Mill hand", "elite"))
    weak = [person("Test Miller", "standard"), HAND]
    assert "the story sets" in fight(sim, *weak)
    assert apply_tool(sim, "find_truth", {"truth": "brake", "clue": 1}).accepted
    assert "1 Tier 1 standard with 1 Tier 1 minion" in told(sim)
    assert "the story sets" in fight(sim, MILLER, HAND)
    assert fight(sim, *weak) == ""


def halve(sim: Simulation) -> None:
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    sim.emit("foe_hit", {"foe": foe.id, "hits": 1, "damage": foe.max_hp - foe.max_hp // 2, "name": foe.name})


def test_d263_his_moment_comes_once() -> None:
    sim = back()
    assert fight(sim, MILLER, HAND) == ""
    sim = turn(sim)
    assert "throws the brake lever" not in told(sim)
    assert lengths.SHORT.words in reminder(sim.state, [], turn=sim.turn)
    assert sim.state.fight is not None
    miller = sim.state.fight.foes[0]
    miller.hp = miller.max_hp // 2 + 1  # Hurt, and not yet by half.
    stories.settle(sim)
    assert of(sim, "story_turned") == []
    miller.hp = miller.max_hp
    halve(sim)
    stories.settle(sim)
    assert of(sim, "story_turned") == [{"story": "test_mill", "turn": sim.turn}]
    sim = later(sim)
    assert "throws the brake lever" in told(sim)
    assert lengths.LONG.words in reminder(sim.state, [], turn=sim.turn)
    assert lengths.of_turn(sim.state, sim.state, [], sim.turn) is lengths.LONG
    sim = turn(sim)
    assert "throws the brake lever" not in told(sim) and of(sim, "story_turned") == []
    assert lengths.of_turn(sim.state, sim.state, [], sim.turn) is lengths.SHORT


def test_d263_no_moment_in_an_earlier_meeting() -> None:
    sim = taken_up()
    assert fight(sim, MILLER, HAND) == ""
    halve(sim)
    stories.settle(sim)
    assert of(sim, "story_turned") == []


# J7: let go while apart.


@pytest.mark.parametrize("yes", [True, False])
def test_d263_let_go_while_apart(yes: bool) -> None:
    sim = quiet(parted(MILL, OTHER), BACK)
    stories.offer(sim, "single")
    stories.answer(sim, yes=True)
    sim = turn(sim)
    before = sim.state.story
    assert before is not None and "offer_story" in turn_tools(sim.state, "I am done", narrated=True)
    before = before.model_copy(deep=True)
    stories.offer(sim, "test_mill", leave=True)
    assert MILL.name in stories.offer_choices(sim.state, sim.rules.data)[1][1]
    line = stories.answer(sim, yes=yes)
    assert sim.state.story == before and sim.state.story_offer is None
    assert (sim.state.story_apart is not None) is yes
    assert line == ("" if yes else f"[I let {MILL.name} go. Narrate the moment.]")
    if not yes:
        assert sim.state.stories["test_mill"].result == "left" and sim.state.flags["story.test_mill_left"]


def test_d263_an_unanswered_card_keeps_the_story_it_names() -> None:
    sim = parted()
    stories.offer(sim, "test_mill", leave=True)
    sim = turn(turn(sim))
    assert sim.state.story_offer is None and sim.state.story_apart is not None


# J9 and J10: saves, and what the page shows.


def test_d263_saved_while_apart() -> None:
    start = sim_of(MILL).state.model_copy(deep=True)
    sim, events = sim_of(MILL), []
    sim.state = start.model_copy(deep=True)

    def next_turn() -> None:
        nonlocal sim
        stories.settle(sim)
        events.extend(sim.events)
        sim = later(sim)

    next_turn()
    stories.offer(sim, "test_mill")
    stories.answer(sim, yes=True)
    next_turn()
    for beat, way in (("mill_wheel", {"way": "tell"}), ("mill_talk", {})):
        sim.said = "I make up my mind about it"
        assert record(sim, beat, chosen="I make up my mind", **way) == ""
        next_turn()
    assert sim.state.story_apart is not None and replay(events, start) == sim.state
    loaded = GameState.model_validate_json(sim.state.model_dump_json())
    assert loaded == sim.state
    sim = quiet(Simulation(loaded, sim.rng, sim.rules, sim.turn), APART)
    assert sim.state.story is not None and sim.state.story.meeting == 3


def test_d263_an_older_save_loads_with_nothing_new_in_it() -> None:
    run = StoryRun(id="test_mill", turn=1, moved=1).model_dump()
    for key in ("meeting", "apart", "meanwhile", "beaten", "turned", "aside", "called", "fought"):
        del run[key]
    assert StoryRun.model_validate(run) == StoryRun(id="test_mill", turn=1, moved=1)


@pytest.fixture
def mill(game: Game, monkeypatch: pytest.MonkeyPatch) -> Game:
    """A game whose woven story is between two meetings, with a truth found."""
    game.aftermath()
    data = DATA.model_copy(update={"arcs": (MILL,)})
    monkeypatch.setattr(session, "load_world", lambda path: replace(ARC_WORLD, data=data))
    monkeypatch.setattr("tests.test_stories_d236.DATA", data)  # What `menu` reads the way back from.
    state, _ = game.state()
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        rules = Rules(data, RULES.flag_setters)
        sim = Simulation(state, sim_of(MILL).rng, rules, db.last_turn(tid) + 1)
        story = {"story": "test_mill", "turn": sim.turn}
        sim.emit("story_begun", {**story, "name": MILL.name, "adopted": False})
        sim.emit("truth_found", {**story, "truth": "brake", "way": 1})
        sim.emit("story_parted", {**story, "name": MILL.name, "meeting": 2})
        db.commit_events(tid, sim.turn, sim.events, db.rng_state(tid))
    return game


def test_d263_the_sheet_stays_hidden_while_apart(mill: Game, tmp_path: Path) -> None:
    code, brief = mill("begin", "I look around")
    assert code == 0 and "PLANTED the test miller stops the wheel" in brief
    assert mill("abandon")[0] == 0
    seen = play(mill, "I look around", "The street was quiet, and the mill wheel stood still.")
    screen = _screen(mill, tmp_path)
    assert screen["story_now"] is None and screen["story_apart"]["truths"]
    assert "PLANTED" not in seen + json.dumps(screen)
    assert b"PLANTED" not in b"".join(p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())


def test_d263_it_parts_and_returns_in_play(mill: Game, tmp_path: Path) -> None:
    put(mill, "story_returned", {"story": "test_mill", "name": MILL.name, "meeting": 1, "turn": 3})
    play(mill, "I look around", "The wheel stood still.")
    done = {"outcome": "done", "reason": "said it", "chosen": "tell her what I saw"}
    steps = (
        ("mill_wheel", {"way": "tell"}, "The cobbler nodded."),
        ("mill_talk", {}, "He put the cup down."),
    )
    for beat, way, told in steps:
        call = ("record_beat", {"beat_id": beat, **done, **way})
        seen = play(mill, "I tell her what I saw", told, call)
    assert "goes on later" not in seen and "PLANTED" not in seen
    for _ in range(3):  # Once the scene is over (MF11.S16).
        assert "goes on later" not in seen
        seen = play(mill, "I look at the wheel", "It stood still.")
    assert "The Test Mill goes on later, in Cinder Ford." in seen
    left = mill.state()[0].story_apart
    assert left is not None and left.meeting == 2 and left.apart is not None
    again = {"story": "test_mill", "name": MILL.name, "meeting": 2}
    put(mill, "story_returned", {**again, "turn": 3})  # The same parting, long enough ago.
    put(mill, "story_parted", {**again, "turn": left.apart - APART})
    seen = play(mill, "I walk by the mill", "Someone waved from the door.")
    assert "The Test Mill goes on." in seen and _screen(mill, tmp_path)["story_now"] is not None


@pytest.mark.parametrize("word", ["yes", "no"])
def test_d263_the_card_unlocks_the_page_while_apart(mill: Game, tmp_path: Path, word: str) -> None:
    play(
        mill,
        "I am done with the mill",
        "They walked on.",
        ("offer_story", {"story": "test_mill", "leave": True}),
    )
    before = _screen(mill, tmp_path)
    assert [o["id"] for o in before["offers"]] == ["story:yes", "story:no"]
    code, out = mill("story", word)
    assert code == 0, out
    after = _screen(mill, tmp_path)
    assert after["version"] != before["version"] and after["offers"] == []
    assert (after["story_apart"] is not None) is (word == "yes")
    assert ("Next: `session begin" in out) is (word == "no")


# What the loader refuses, by id and never by text.


def _foe(raw: dict[str, Any]) -> dict[str, Any]:
    return raw["foes"][0]


@pytest.mark.parametrize(
    "change, problem",
    [
        (lambda a: a["beats"][-1].update(meeting=4), "beat mill_brake: no meeting 4"),
        (lambda a: a["beats"].pop(3), "meeting 2 has no step"),
        (lambda a: a["foes"].append({**_foe(a), "called": ["x"], "lead": ["x"]}), "only one lead foe"),
        (lambda a: _foe(a).update(id=None), "foes 1: lead, eased and turn need an id"),
        (lambda a: _foe(a).update(lead=[]), "foes 1: an id needs a lead"),
        (lambda a: _foe(a).update(lead=["PLANTED"]), "foes 1: a lead name is not in called"),
        (lambda a: a["meetings"][0].update(when="truth.brake"), "meeting 2: when reads truth.brake"),
        (lambda a: a["meetings"][0].update(when="day >= 2"), "meeting 2: when reads day"),
        (lambda a: _foe(a)["eased"][0].update(strength={2: {"elite": 1}}), "strength starts at level 1"),
        (lambda a: _foe(a)["eased"][0].update(strength={1: {"minion": 9}}), "over max_foes"),
        (lambda a: _foe(a)["eased"][0].update(when="since.mill_wheel >= 2"), "since.mill_wheel"),
        (lambda a: a["endings"][0].update(when="beaten.nobody"), "beaten.nobody"),
        (lambda a: a["meetings"][0]["meanwhile"].reverse(), "meeting 2: meanwhile 1: only the last row"),
        (lambda a: a["meetings"][0]["meanwhile"][1]["effects"].update(hook="PLANTED"), "no hook may open"),
        (lambda a: _foe(a).update(turn="PLANTED " * 460), "words"),
    ],
)
def test_d263_a_bad_woven_story_is_refused_by_id(change: Any, problem: str) -> None:
    raw = MILL.model_dump(mode="json")
    change(raw)
    found = arc_problems((Arc.model_validate(raw),), DATA, FLAGS)
    assert any(problem in p for p in found), found
    assert not any("PLANTED" in p for p in found)


def test_d263_a_woven_storys_truths_are_its_own() -> None:
    raw = json.loads(OTHER.model_dump_json())
    raw["truths"] = [MILL.truths[0].model_dump(mode="json")]
    found = arc_problems((MILL, Arc.model_validate(raw)), DATA, FLAGS)
    assert [p for p in found if "truth brake is another story's too" in p] == [
        "arc test_mill: truth brake is another story's too"
    ]


def test_d263_a_meeting_needs_a_when_and_counts_from_one() -> None:
    for key, value in (("meetings", [{}]), ("beats", [{**MILL.model_dump()["beats"][0], "meeting": 0}])):
        with pytest.raises(ValueError):
            Arc.model_validate({**MILL.model_dump(mode="json"), key: value})


def test_d263_a_way_that_is_not_apart_is_refused_by_name() -> None:
    sim = parted()
    with pytest.raises(Rejected, match="test_mill is"):
        stories.offer(sim, "single", leave=True)


def test_d263_every_path_ends(uncounted: None) -> None:
    assert walk(MILL) == {e.id for e in MILL.endings}

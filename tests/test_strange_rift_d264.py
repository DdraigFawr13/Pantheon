"""MF11.S9b (D-264, ENG-01, NAR-02): a written story that plays inside a rift of its own. The names follow the
journeys J1 to J13 of its design, kept from the owner with the story. Every story here is made up."""

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import combat, rifts, settle, stories, story_loop, trust
from pantheon.engine.state import GameState, LoopRun, Npc, Remembered, RiftRun, StoryRun, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, tool_definitions
from pantheon.narrator.assemble import due_material, state_view
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli import session
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.arcs import arc_problems, load_arcs
from pantheon.world.schemas import Arc
from tests import test_stories_d236
from tests import test_woven_stories_d263 as woven
from tests.conftest import WORLD
from tests.test_m4_arcs import ARC_WORLD, DATA, FLAGS
from tests.test_session import Game, _screen
from tests.test_stories_d236 import game, later, near, of, play, put, record, sim_of, walk

__all__ = ["game"]  # A fixture.
YARD = load_arcs(Path(__file__).parent / "fixtures" / "loop_arcs", WORLD.data, FLAGS)[0]
OUT = {"reason": "up the steps"}
STAIR = next(r for r in DATA.rifts if r.id == "sunken_stair")
SAID = "I make up my mind about it"


def raw() -> dict[str, Any]:
    return YARD.model_dump(mode="json", by_alias=True)


def call(sim: Simulation, tool: str, **args: Any) -> str:
    """Why the engine refused, or nothing."""
    return apply_tool(sim, tool, args).reason or ""


def turn(sim: Simulation) -> Simulation:
    stories.settle(sim)
    return later(sim)


def taken_up(arc: Arc = YARD, **changes: Any) -> Simulation:
    """The story taken up, at the place of its rift."""
    sim = near(sim_of(arc, **changes))
    stories.offer(sim, "test_yard")
    stories.answer(sim, yes=True)
    stories.settle(sim)
    sim.state = sim.state.model_copy(update={"place": "rooks_road"}, deep=True)
    return later(sim)


def go_in(sim: Simulation) -> Simulation:
    assert call(sim, "enter_rift", rift="test_yard", reason="down the steps") == ""
    return turn(sim)


def inside(arc: Arc = YARD, **changes: Any) -> Simulation:
    return go_in(taken_up(arc, **changes))


def scenes(sim: Simulation, n: int) -> Simulation:
    for _ in range(n):
        sim = turn(sim)
    return sim


def count(sim: Simulation) -> tuple[int, int]:
    now = sim.state.loop_now
    assert now is not None
    return now[1].n, now[1].left


def loop(sim: Simulation) -> LoopRun:
    now = sim.state.loop_now
    assert now is not None
    return now[1]


def chosen(sim: Simulation, beat: str, way: str | None = None, **more: Any) -> str:
    sim.said = SAID
    way_of = {"way": way} if way else {}
    return record(sim, beat, chosen="I make up my mind", **way_of, **more)


def met(sim: Simulation, name: str = "Test Baker", **more: Any) -> Npc:
    told = {"name": name, "role": "baker", "tier": 0, "disposition": "wary", "reason": "met", **more}
    result = apply_tool(sim, "introduce_npc", told)
    assert result.accepted, result.reason
    return next(n for n in sim.state.npcs if n.name == result.data["name"])


def who(sim: Simulation, npc: str) -> Npc:
    return next(n for n in sim.state.npcs if n.id == npc)


def told(sim: Simulation) -> str:
    return due_material(sim.state, replace(ARC_WORLD, data=sim.rules.data), sim.turn)


def person(name: str, threat: str = "minion", **more: Any) -> dict[str, Any]:
    return {"name": name, "threat": threat, "tier": 1, "person": True, **more}


def shade(threat: str = "standard", name: str = "Yard shade") -> dict[str, Any]:
    return {"name": name, "threat": threat, "tier": 1, "creature": "shade"}


def fight(sim: Simulation, *foes: dict[str, Any]) -> str:
    return call(sim, "start_fight", foes=list(foes), reason="it comes to blows")


def fell(sim: Simulation, *names: str) -> None:
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        if foe.name in names:
            sim.emit("foe_hit", {"foe": foe.id, "hits": 1, "damage": foe.hp, "name": foe.name})


def win(sim: Simulation, *names: str) -> None:
    fell(sim, *names)
    combat._end_exchange(sim, None, 0)
    assert sim.state.fight is None


def evening(sim: Simulation) -> Simulation:
    """On to the first of the last two scenes."""
    return scenes(sim, loop(sim).left - 2)


# J1: the way in.


def test_d264_the_way_in() -> None:
    sim = near(sim_of(YARD))
    sim.state = sim.state.model_copy(update={"place": "rooks_road"}, deep=True)
    refused = call(sim, "enter_rift", rift="test_yard", reason="down")
    assert "one of: sunken_stair. " in refused and "Test Steps" not in refused
    assert "Test Steps" not in "".join(rifts.lines(sim.state, sim.rules.data))
    sim = taken_up()
    assert "enter_rift with test_yard" in told(sim)
    sim = go_in(sim)
    assert sim.state.in_story_rift and count(sim) == (1, 6)
    for tool, args in {"descend": OUT, "clear_floor": OUT, "close_core": OUT}.items():
        assert "nothing to clear" in call(sim, tool, **args)
    assert state_view(sim.state, sim.rules.data)["rift"] == {
        "name": "The Test Steps",
        "text": "Steps go down to a yard in the sun.",
    }
    assert sim.state.rift_cleared == {} and rifts.lines(sim.state, sim.rules.data) == []


def test_d264_the_way_in_after_the_evening_and_after_the_end() -> None:
    sim = evening(inside())
    assert chosen(sim, "yard_dusk", "hide") == ""
    sim = turn(sim)
    assert call(sim, "leave_rift", **OUT) == ""
    sim = go_in(turn(sim))
    assert sim.state.in_story_rift and loop(sim).done and loop(sim).n == 1
    assert chosen(sim, "yard_after") == ""
    sim = turn(sim)
    assert sim.state.story is None and sim.state.in_story_rift  # The end is told in there.
    assert "Bring the character out" in told(sim)
    stories.begin(sim)
    stories.settle(sim)
    assert not sim.state.in_story_rift and sim.state.stories["test_yard"].paid
    assert call(later(sim), "enter_rift", rift="test_yard", reason="again")


# J2: the count.


def test_d264_the_count() -> None:
    sim = inside()
    assert count(sim) == (1, 6)
    sim = scenes(sim, 5)
    assert count(sim) == (1, 1)
    stories.settle(sim)
    assert [p["n"] for p in of(sim, "pass_begun")] == [2] and count(sim) == (2, 6)
    assert "[bold]The test clock strikes noon again.[/bold]" in ledger_lines(sim.events, sim.rules.data)


def test_d264_a_turn_with_a_fight_is_not_counted() -> None:
    sim = inside()
    assert fight(sim, person("Test Baker")) == ""
    sim = turn(sim)
    assert count(sim) == (1, 6) and sim.state.fight is not None
    win(sim, "Test Baker")
    sim = turn(sim)
    assert count(sim) == (1, 6)
    assert count(turn(sim)) == (1, 5)


def test_d264_what_happens_by_itself_is_not_asked_for() -> None:
    """The engine closes such a step when the first time is over, so the brief must not hurry the narrator."""
    sim = scenes(inside(), 2)
    assert "yard_noon" in told(sim) and "most likely been played" not in told(sim)
    assert scenes(sim, 4).state.beats["yard_noon"] == "done"


def test_d264_out_and_in_again() -> None:
    sim = scenes(inside(), 2)
    assert call(sim, "leave_rift", **OUT) == ""
    sim = turn(sim)
    assert loop(sim).n == 1 and not loop(sim).running
    sim = scenes(sim, 5)
    assert loop(sim).n == 1 and "Going back in" in told(sim)
    sim = go_in(sim)
    assert count(sim) == (2, 6)
    assert call(sim, "leave_rift", **OUT) == ""  # And round again within one turn.
    sim = go_in(sim)
    assert count(sim) == (3, 6) and loop(sim).doors == []


def test_d264_a_fall_ends_it_for_this_time() -> None:
    sim = inside()
    assert fight(sim, person("Test Baker")) == ""
    sim.emit("downed", {})
    stories.settle(sim)
    assert count(sim) == (1, 6) and loop(sim).running
    sim = later(sim)
    for _ in range(3):
        combat.downed_exchange(sim)
    assert not sim.state.in_story_rift
    sim = turn(sim)
    assert loop(sim).n == 1 and not loop(sim).running and sim.state.story is not None


def test_d264_each_beginning_counts_as_the_story_moving() -> None:
    sim = scenes(inside(), 12)  # The second time over closes no step.
    assert sim.state.story is not None and sim.state.story.moved == sim.turn - 1
    assert sim.state.story.reached


# J3: what stays.


def test_d264_what_stays() -> None:
    sim = taken_up()
    known = met(sim, "Test Friend")
    sim = go_in(sim)
    baker, clock = met(sim).id, met(sim, "the clock man").id
    assert who(sim, baker).kept_in == "test_yard" and not who(sim, known.id).kept_in
    first = who(sim, baker).model_copy(deep=True)
    clock_first = who(sim, clock)
    for npc in (baker, clock):
        who(sim, npc).disposition = "friendly"
    sim.state.persuaded_on[baker] = sim.state.day
    sim.state.settled_people = ["test baker", "test friend"]
    sim.state.wounds = 3
    assert call(sim, "find_truth", truth="who", clue=1) == ""
    sim = scenes(sim, 6)
    assert loop(sim).n == 2
    assert who(sim, baker) == first and who(sim, clock).disposition == "friendly"
    assert who(sim, clock).id == clock_first.id
    assert baker not in sim.state.persuaded_on and sim.state.settled_people == ["test friend"]
    assert sim.state.wounds == 3 and sim.state.story is not None and sim.state.story.truths == ["who"]


# J4: nothing goes home.

LASTING: list[tuple[str, dict[str, Any]]] = [
    ("adjust_inventory", {"item": "healing_tonic", "quantity": 1, "reason": "a gift"}),
    ("adjust_currency", {"amount_cp": 50, "reason": "a gift"}),
    ("carry_thing", {"name": "Test key", "what": "a key", "reason": "a gift"}),
]


@pytest.mark.parametrize("tool, args", LASTING, ids=[t for t, _ in LASTING])
def test_d264_nothing_goes_home(tool: str, args: dict[str, Any]) -> None:
    sim = inside()
    assert "nothing lasts yet" in call(sim, tool, **args)
    sim = evening(sim)
    assert chosen(sim, "yard_dusk", "hide") == ""
    assert "nothing lasts yet" not in call(turn(sim), tool, **args)


# J5: the last one.


def test_d264_a_plan_that_fails_is_no_failed_step() -> None:
    sim = evening(inside())
    assert "record nothing" in chosen(sim, "yard_dusk", outcome="failed")
    assert chosen(sim, "yard_clock", outcome="failed") == ""  # It says that it may.


def test_d264_the_evening_met() -> None:
    sim = evening(inside())
    assert chosen(sim, "yard_dusk", "hide") == ""
    stories.settle(sim)
    assert of(sim, "passes_done") == [{"story": "test_yard", "shut": False}]
    assert of(sim, "pass_counted") == []
    assert sim.state.beats["yard_clock"] == "missed" and sim.state.beats["yard_noon"] == "done"
    assert sim.state.story is not None and "yard_after" in sim.state.story.opened
    assert "stopped coming again" in told(later(sim))
    assert count(scenes(later(sim), 9))[0] == 1


def test_d264_the_last_one() -> None:
    sim = scenes(inside(), 18)
    assert count(sim) == (4, 6) and "This is the last time" in told(sim)
    assert "must hear" in call(sim, "leave_rift", **OUT)
    sim = turn(sim)
    assert loop(sim).warned and "the player knows it" in told(sim)
    sim = scenes(sim, 4)
    stories.settle(sim)
    assert of(sim, "passes_done") == [{"story": "test_yard", "shut": True}]
    assert sim.state.story is None and sim.state.stories["test_yard"].ending == "gone"
    assert "yard_after" not in sim.state.beats
    sim = later(sim)
    stories.begin(sim)
    stories.settle(sim)
    assert not sim.state.in_story_rift


def test_d264_nothing_opens_after_the_last_one() -> None:
    tale = raw()
    tale["beats"][3]["when"] = 'beat.yard_dusk == "missed"'
    sim = scenes(inside(Arc.model_validate(tale)), 24)
    assert sim.state.story is None and "yard_after" not in {*sim.state.beats, *sim.state.beats_due}


def test_d264_the_warning_is_asked_for_once() -> None:
    sim = scenes(inside(), 18)
    assert call(sim, "leave_rift", **OUT) and call(sim, "leave_rift", **OUT) == ""
    stories.settle(sim)
    assert sim.state.stories["test_yard"].ending == "gone"
    third = scenes(inside(), 18)
    assert call(third, "leave_rift", **OUT) and call(third, "leave_rift", **OUT) == ""
    assert "takes nobody in again" in call(third, "enter_rift", rift="test_yard", reason="back down")
    second = scenes(inside(), 6)
    assert call(second, "leave_rift", **OUT) == ""


def test_d264_the_last_one_may_come_sooner() -> None:
    sim = scenes(inside(), 5)
    assert chosen(sim, "yard_clock", "smash") == ""
    sim = turn(sim)  # In the last scene: two more are left.
    assert count(sim) == (1, 2) and loop(sim).last == 1 and "This is the last time" in told(sim)
    sim = turn(sim)
    stories.settle(sim)
    assert sim.state.stories["test_yard"].ending == "gone"


def test_d264_the_last_scene_can_still_do_it() -> None:
    sim = scenes(inside(), 23)
    assert count(sim) == (4, 1)
    assert fight(sim, shade(), shade("minion", "Lesser shade")) == ""
    stories.settle(sim)
    assert sim.state.story is not None and count(sim) == (4, 1)
    sim = later(sim)
    win(sim, "Yard shade", "Lesser shade")
    stories.settle(sim)
    assert sim.state.beat_ways["yard_dusk"] == "fight" and loop(sim).done and not loop(sim).shut


def test_d264_the_first_one_closes_what_was_seen() -> None:
    sim = scenes(inside(), 6)
    assert sim.state.beats == {"yard_noon": "done"}


@pytest.mark.parametrize("done", [False, True])
def test_d264_let_go_inside(done: bool) -> None:
    sim = evening(inside())
    baker = met(sim).id
    if done:
        assert chosen(sim, "yard_dusk", "hide") == ""
    sim = turn(sim)
    stories.offer(sim, "test_yard", leave=True)
    terms = stories.offer_choices(sim.state, sim.rules.data)[1][2]
    assert ("as things stand" in terms) is done
    stories.answer(sim, yes=False)
    past = sim.state.stories["test_yard"]
    if done:
        assert past.ending == "half" and sim.state.in_story_rift
        sim = later(sim)
        stories.begin(sim)
        stories.settle(sim)
    else:
        assert sim.state.flags["story.test_yard_left"] is True
    assert not sim.state.in_story_rift and who(sim, baker).gone is not done
    assert not who(sim, baker).kept_in


def test_d264_one_may_fare_otherwise() -> None:
    sim = evening(inside())
    baker, clock = met(sim).id, met(sim, "the clock man").id
    assert call(sim, "find_truth", truth="who", clue=1) == ""
    assert chosen(sim, "yard_dusk", "hide") == ""
    sim = turn(sim)
    assert chosen(sim, "yard_after") == ""
    sim = turn(sim)
    assert sim.state.stories["test_yard"].ending == "out"
    stories.begin(sim)
    stories.settle(sim)
    assert who(sim, clock).gone and not who(sim, baker).gone


# J6: a time that got nowhere.


def test_d264_stuck() -> None:
    sim = inside()
    assert record(sim, "yard_noon") == ""  # What only happens got them nowhere.
    sim = scenes(sim, 6)
    assert "PLANTED the baker drops" in told(sim)
    sim = turn(sim)
    assert "PLANTED the baker drops" not in told(sim)
    sim = scenes(sim, 5)
    assert "PLANTED the old man asks" in told(sim)
    sim = scenes(sim, 6)
    assert loop(sim).nudge is None and "got them nowhere" not in told(sim)


@pytest.mark.parametrize("how", ["truth", "step"])
def test_d264_not_stuck(how: str) -> None:
    sim = inside()
    if how == "truth":
        assert call(sim, "find_truth", truth="who", clue=1) == ""
    else:
        assert chosen(sim, "yard_clock", "wind") == ""
    sim = scenes(sim, 6)
    assert loop(sim).nudge is None and not loop(sim).nudged


# J7: skipping.


def skip(sim: Simulation, to: str, words: str = "make up my mind", said: str = SAID) -> str:
    sim.said = said
    return call(sim, "skip_hours", to=to, chosen=words)


def test_d264_skip() -> None:
    sim = inside()
    assert "no hours to skip" in skip(sim, "evening") and "skip_hours" not in turn_tools(
        sim.state, "wait", narrated=True, checked=True
    )
    sim = scenes(sim, 6)
    assert "skip_hours" in turn_tools(sim.state, "wait", narrated=True, checked=True)
    assert skip(sim, "evening", "never said")
    assert skip(sim, "evening") == ""
    sim = turn(sim)
    assert count(sim) == (2, 2)
    assert "evening already" in skip(sim, "evening") and skip(sim, "again") == ""
    sim = turn(sim)
    assert count(sim) == (3, 6)
    assert fight(sim, person("Test Baker")) == "" and "end the fight" in skip(sim, "again")
    win(sim, "Test Baker")
    sim = scenes(turn(sim), 6)
    assert loop(sim).n == 4 and "last time" in skip(sim, "again")
    out = scenes(inside(), 6)
    assert call(out, "leave_rift", **OUT) == "" and "no hours" in skip(turn(out), "evening")


# J8: fights.


def test_d264_fights() -> None:
    sim = inside()
    assert "is not in there" in fight(
        sim, {"name": "Wolf", "threat": "minion", "tier": 0, "creature": "wolf"}
    )
    assert "before the evening" in fight(sim, shade())
    for name in ("the clock man", "Test Oldman", "Oldman"):
        refused = fight(sim, person(name))
        assert "turns the blow back" in refused and "Oldman" not in refused
    before = sim.state.xp
    assert fight(sim, person("Test Baker")) == ""
    win(sim, "Test Baker")
    assert sim.state.xp == before and sim.state.grudges == []
    assert sim.state.rift == RiftRun(rift="test_yard", story=True)  # Nor is a floor won.


@pytest.mark.parametrize("there", [True, False])
def test_d264_nobody_in_there_holds_a_grudge(there: bool) -> None:
    sim = inside() if there else taken_up()
    assert fight(sim, person("Olla Reed", "elite" if there else "standard")) == ""
    told = {"reason": "they break off", "got_away": True}
    assert apply_tool(sim, "end_fight", told).accepted
    assert bool(sim.state.grudges) is not there


def test_d264_its_own_foe_pays_once() -> None:
    sim = evening(inside())
    gained = []
    for _ in range(2):
        before = sim.state.xp
        assert fight(sim, shade(), shade("minion", "Lesser shade")) == ""
        fell(sim, "Yard shade", "Lesser shade")
        sim.state.beats["yard_dusk"] = "missed"  # So that it can come again here.
        combat._end_exchange(sim, None, 0)
        gained.append(sim.state.xp - before)
        sim = later(sim)
    assert gained[0] > 0 and gained[1] == 0


# J9: those held in there, seen from outside.


@pytest.mark.parametrize("end", ["live", "lost"])
def test_d264_guests_outside(end: str) -> None:
    sim = evening(inside())
    baker = met(sim).id
    assert not who(sim, baker).away
    if end == "live":
        assert chosen(sim, "yard_dusk", "hide") == ""
    else:
        assert call(sim, "leave_rift", **OUT) == ""
        sim = turn(sim)
        assert who(sim, baker).away and not who(sim, baker).gone
        sim = go_in(sim)
        assert not who(sim, baker).away
        sim = scenes(sim, 18)
    sim = turn(sim)
    if end == "live":
        assert call(sim, "leave_rift", **OUT) == "" and not who(sim, baker).away
        assert chosen(sim, "yard_after") == ""
        sim = turn(sim)
    stories.begin(sim)
    stories.settle(sim)
    assert who(sim, baker).gone is (end == "lost") and not who(sim, baker).kept_in


# J10: no way of playing it gets stuck.


def test_d264_every_path_ends(uncounted: None) -> None:
    assert walk(YARD) == {"out", "half", "gone"}


# J11: the brief.


def test_d264_the_brief() -> None:
    sim = inside()
    assert state_view(sim.state, sim.rules.data)["hour"] == "PLANTED noon"
    assert "6 scenes of it are left" in told(sim) and "don't know the character" not in told(sim)
    sim = scenes(sim, 4)
    assert "The evening comes in this scene" in told(sim) and "PLANTED dusk" in told(sim)
    sim = turn(sim)
    assert "the hours begin again" in told(sim) and "this scene is its last" in told(sim)
    sim = turn(sim)
    assert "only the clock man does" in told(sim)
    assert call(sim, "leave_rift", **OUT) == ""
    assert "PLANTED" not in state_view(turn(sim).state, sim.rules.data)["hour"]


def test_d264_the_player_sees_none_of_it(game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    world = replace(ARC_WORLD, data=DATA.model_copy(update={"arcs": (YARD,)}))
    monkeypatch.setattr(session, "load_world", lambda path: world)
    monkeypatch.setattr(test_stories_d236, "DATA", world.data)
    game.aftermath()
    begun = {"story": "test_yard", "name": YARD.name, "adopted": False, "turn": 2, "pass_turns": 6}
    put(game, "story_begun", begun)
    put(game, "arrived", {"region": "ford_reaches", "place": "rooks_road", "name": "x", "region_name": "x"})
    seen = [play(game, "I go down", "The steps went down.", ("enter_rift", {"rift": "test_yard", **OUT}))]
    keeper = {"name": "the clock man", "role": "clock mender", "tier": 0, "disposition": "wary"}
    seen.append(play(game, "I look", "A man wound a clock.", ("introduce_npc", {**keeper, **OUT})))
    for _ in range(6):
        seen.append(play(game, "I wait", "The yard lay in the sun."))
    page = json.dumps(_screen(game, tmp_path), ensure_ascii=False)
    assert "The test clock strikes noon again." in "".join(seen)
    for text in (*seen, page):
        assert "PLANTED" not in text and "Oldman" not in text


# J13: the evening, and a name that is still a secret.


@pytest.mark.parametrize("way", ["fight", "hide", "plan"])
def test_d264_the_evening(way: str) -> None:
    sim = taken_up()
    assert "is not due" in chosen(sim, "yard_dusk", way)
    sim = go_in(sim)
    assert call(sim, "find_truth", truth="who", clue=1) == ""
    if way == "plan":
        assert chosen(sim, "yard_dusk", way) == ""
        return
    assert "the last two scenes" in chosen(sim, "yard_dusk", way)
    sim = evening(sim)
    assert (chosen(sim, "yard_dusk", way) == "") is (way == "hide")


def test_d264_the_evening_from_outside() -> None:
    sim = scenes(inside(), 2)
    assert call(sim, "find_truth", truth="who", clue=1) == "" and call(sim, "leave_rift", **OUT) == ""
    sim = turn(sim)
    assert chosen(sim, "yard_dusk", "plan")


@pytest.mark.parametrize("how", ["dead", "settled", "driven off", "the lesser"])
def test_d264_what_counts_as_its_death(how: str) -> None:
    sim = evening(inside())
    assert fight(sim, shade(), shade("minion", "Lesser shade")) == ""
    assert sim.state.fight is not None
    fell(sim, "Lesser shade" if how == "the lesser" else "Yard shade")
    if how == "settled":
        sim.state.fight.foes[0].settled = "talked"
    if how == "driven off":
        sim.state.fight.foes[0].hp = 1
    combat.leave_fight(sim, "a bell rings")
    assert (sim.state.beat_ways.get("yard_dusk") == "fight") is (how == "dead")


def test_d264_two_names() -> None:
    sim = inside()
    refused = call(
        sim, "introduce_npc", name="Test Oldman", role="mender", tier=0, disposition="wary", reason="x"
    )
    assert "introduce them as the clock man" in refused and "Oldman" not in refused
    entry = met(sim, "the clock man")
    assert entry.id == "the_clock_man" or entry.id == "clock_man"
    assert "already known" in call(
        sim, "introduce_npc", name="clock man", role="mender", tier=0, disposition="wary", reason="x"
    )
    assert "never to be said yet" in told(sim)
    assert call(sim, "find_truth", truth="who", clue=1) == ""
    assert who(sim, entry.id).name == "Test Oldman" and len(sim.state.npcs) == len(
        {n.name for n in sim.state.npcs}
    )
    assert "never to be said yet" not in told(sim)
    assert "Test Oldman turns the blow back" in fight(sim, person("the clock man"))


def test_d264_met_after_the_truth() -> None:
    sim = inside()
    assert call(sim, "find_truth", truth="who", clue=1) == ""
    assert met(sim, "the clock man").name == "Test Oldman"


# The save.


def test_d264_a_save_from_the_middle_goes_on() -> None:
    sim = scenes(inside(), 8)
    met(sim)
    saved = GameState.model_validate_json(sim.state.model_dump_json())
    assert saved == sim.state
    again = Simulation(saved, sim.rng, sim.rules, sim.turn)
    assert count(turn(again)) == (2, 3)


def test_d264_another_story_has_no_count() -> None:
    old = StoryRun.model_validate({"id": "x", "turn": 1, "moved": 1})
    assert (
        old.loop is None
        and Npc.model_validate(
            {"id": "a", "name": "A", "role": "x", "tier": 0, "disposition": "wary", "turn": 1}
        ).kept_in
        == ""
    )


# What the file must say.

BAD: list[tuple[str, Callable[[dict[str, Any]], Any], str]] = [
    ("no loop", lambda a: a.update(loop=None), "needs a loop"),
    ("hours", lambda a: a["loop"]["hours"].pop(), "5 hours for 6 turns"),
    ("place", lambda a: a["loop"].update(place="cinder_ford"), "no ending changes its place"),
    ("nobody", lambda a: a["people"][0].update({"remembers": False, "as": "", "until": None}), "exactly one"),
    ("two", lambda a: a["people"][1].update(remembers=True), "exactly one"),
    ("until", lambda a: a["people"][0].update(until="nope"), "until names no truth"),
    ("alone", lambda a: a["people"][0].update(until=None), "go together"),
    ("reads", lambda a: a["loop"].update(done_when="day >= 3"), "which it may not"),
    ("bare", lambda a: a["loop"]["nudges"].reverse(), "only the last one"),
    ("pass", lambda a: a["beats"][0].update(when="pass == 2"), "reads pass only as"),
    ("not", lambda a: a["beats"][0].update(when="not pass >= 2"), "reads pass only as"),
    ("fates", lambda a: a["endings"][0].update(guests=None), "guests is missing"),
    ("but", lambda a: a["endings"][0].update(but={"Nobody": "live"}), "not in people"),
    ("expires", lambda a: a["beats"][0].update(expires=3), "no step of a loop story expires"),
    ("key", lambda a: a["foes"][0].update(key=None), "need a key"),
    ("fell", lambda a: a["beats"][2]["ways"][0].update(fell="wolf"), "fell names no foe"),
    ("at", lambda a: a["beats"][1]["ways"][0].update(at="evening"), "for a choice that done_when reads"),
]


@pytest.mark.parametrize("change, problem", [b[1:] for b in BAD], ids=[b[0] for b in BAD])
def test_d264_a_bad_story_is_refused(change: Any, problem: str) -> None:
    bad = raw()
    change(bad)
    found = arc_problems((Arc.model_validate(bad),), DATA, FLAGS)
    assert any(problem in p for p in found), found
    assert "PLANTED" not in "".join(found) and "Oldman" not in "".join(found)


def test_d264_it_replays(game: Game) -> None:
    sim = scenes(inside(), 7)
    begun = sim.state
    now = Simulation(begun.model_copy(deep=True), sim.rng, sim.rules, sim.turn)
    met(now)
    assert skip(now, "again") == ""
    stories.settle(now)
    assert replay(now.events, begun) == now.state


def test_d264_each_tool_that_lasts_is_a_tool() -> None:
    state = inside().state
    assert {d["name"] for d in tool_definitions()} >= story_loop._LASTING
    for tool in story_loop._LASTING:
        with pytest.raises(Rejected, match="nothing lasts yet"):
            story_loop.check_lasts(state, tool, {})
    story_loop.check_lasts(state, "introduce_npc", {})
    story_loop.check_lasts(state, "adjust_inventory", {"quantity": -1})


# What waits for it, and what it keeps out.


def test_d264_only_its_own_come_to_blows() -> None:
    sim = inside()
    for more in ({"back": True}, {"grudge": 1}):
        refused = call(sim, "start_fight", foes=[], reason="it comes to blows", **more)
        assert "only foes are the story's own" in refused


def test_d264_nobody_in_there_is_a_last_guardian() -> None:
    sim = inside()
    assert not settle.last_guardian(sim.state, sim.rules.data)
    stair = sim.state.model_copy(update={"rift": RiftRun(rift="sunken_stair", floor=len(STAIR.floors))})
    assert settle.last_guardian(stair, sim.rules.data)


def test_d264_who_is_held_can_not_be_reached_or_come() -> None:
    sim = inside()
    baker = who(sim, met(sim).id)
    baker.disposition, baker.trust = "friendly", 80
    baker.deeds = [Remembered(text="You carried the tray.", up=True, day=-3, turn=1)]
    assert call(sim, "leave_rift", **OUT) == ""
    sim = turn(sim)
    with pytest.raises(Rejected, match="still in there"):
        trust.known(sim.state, "Test Baker")
    assert trust.visitor(sim.state) is None
    reached = sim.state.model_copy(deep=True)
    next(n for n in reached.npcs if n.id == baker.id).shut_in = False
    assert trust.visitor(reached) is not None  # But for that, they would come.
    reached.rift = RiftRun(rift="test_yard", story=True)
    assert trust.visitor(reached) is None  # And nobody comes in there.


def test_d264_heard_of_outside_is_held_all_the_same() -> None:
    sim = scenes(inside(), 1)
    assert call(sim, "leave_rift", **OUT) == ""
    sim = turn(sim)
    baker = met(sim, heard_of=True)
    assert baker.kept_in == "test_yard" and baker.shut_in
    assert not met(later(sim), "Olla Reed").kept_in


def test_d264_what_the_other_story_does_meanwhile_waits() -> None:
    sim = woven.quiet(woven.parted(woven.MILL, YARD), woven.HALF - 1)
    sim.emit("story_begun", {"story": "test_yard", "name": "x", "adopted": False, "turn": 1, "pass_turns": 6})
    sim.state.place = "rooks_road"
    sim = go_in(later(sim))
    assert of(turn(sim), "story_meanwhile") == []
    assert sim.state.story_apart is not None and not sim.state.story_apart.meanwhile
    assert call(sim, "leave_rift", **OUT) == ""
    stories.settle(sim)
    assert len(of(sim, "story_meanwhile")) == 1

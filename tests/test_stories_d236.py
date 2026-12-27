"""MF11.S2 (D-236, ENG-01, NAR-02): how a written story starts, holds its place and ends. The names
follow the journeys J1 to J8 in docs/specs/written-stories.md. Every story here is made up; canon's are only
walked, by id."""

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine import arcs, companion, past, rare_finds, rival, stories, story_loop
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, Hook, StoryRun, replay
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import way_back
from pantheon.narrator.assemble import due_material
from pantheon.storage.db import Database
from pantheon.ui.cli import session
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.arcs import MAX_WAIT, arc_problems
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine import test_companion_story, test_rare_finds_d208, test_written_companions
from tests.engine.test_companion import joined
from tests.engine.test_past import with_past
from tests.engine.test_tools import RULES, sworn
from tests.test_m4_arcs import ARC_WORLD, ARCS, DATA, FLAGS
from tests.test_session import SUGGEST, Game, _screen

FERRY = ARCS[0]
PACE = DATA.stories
SCENE = SimpleNamespace(id="x", text="x")  # A rival's scene that is due.
assert PACE is not None and WORLD.data is not None


def sim_of(*tales: Arc, at: int = PACE.first_turn, **changes: Any) -> Simulation:
    """A sworn character in a world with only these stories, at the first turn one may come near."""
    base = sworn()
    data = DATA.model_copy(update={"arcs": tales or ARCS})
    state = base.state.model_copy(update=changes)
    return Simulation(state, base.rng, Rules(data, RULES.flag_setters), at)


def later(sim: Simulation, turns: int = 1) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + turns)


def of(sim: Simulation, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in sim.events if t == kind]


def twin(story: str) -> Arc:
    """The test ferry again under other ids."""
    text = json.dumps(FERRY.model_dump(mode="json"))
    for old in ("test_ferry", "test_toll", "test_road", "test_ashes"):
        text = text.replace(old, story if old == "test_ferry" else f"{story}_{old}")
    return Arc.model_validate(json.loads(text))


def shape(story: str, steps: dict[str, str], ways: tuple[str, ...] = ()) -> Arc:
    """A story of these steps and their conditions, with no `expires` and one bare ending."""
    raw = FERRY.model_dump(mode="json")
    beat = {"proof": "choice", "brief": "x", "ways": [{"id": w, "text": w, "after": w} for w in ways]}
    ending = {**raw["endings"][-1], "id": "over", "effects": {}}
    steps_in = [{**beat, "id": f"{story}_{i}", "when": w} for i, w in steps.items()]
    return Arc.model_validate({**raw, "id": story, "beats": steps_in, "endings": [ending]})


def near(sim: Simulation) -> Simulation:
    stories.settle(sim)
    assert sim.state.story_near is not None
    return later(sim)


def running(*tales: Arc, **changes: Any) -> Simulation:
    """The first story taken up, on the turn after its first step opened."""
    sim = near(sim_of(*tales, **changes))
    assert sim.state.story_near is not None
    stories.offer(sim, sim.state.story_near.id)
    stories.answer(sim, yes=True)
    stories.settle(sim)
    return later(sim)


def record(sim: Simulation, beat: str, outcome: str = "done", **more: Any) -> str:
    """Why `record_beat` was refused, or nothing."""
    args = {"beat_id": beat, "outcome": outcome, "reason": "it is settled", **more}
    return apply_tool(sim, "record_beat", args).reason or ""


# J1: a start by place, and only the player says yes.


def test_d236_starts_from_a_place_and_only_with_a_yes() -> None:
    away = sim_of(place="open_road")
    stories.settle(away)
    early = sim_of(at=PACE.first_turn - 1)
    stories.settle(early)
    assert away.state.story_near is None and early.state.story_near is None
    sim = sim_of()
    assert sim.state.day == 0
    sim = near(sim)
    assert sim.state.day == 0 and sim.state.story is None and sim.state.beats_due == {}
    assert "A story may start here: Trouble at the test ferry" in due_material(sim.state, ARC_WORLD)
    assert apply_tool(sim, "offer_story", {"story": "no_such"}).accepted is False
    assert apply_tool(sim, "offer_story", {"story": "test_ferry"}).accepted
    rows = stories.offer_choices(sim.state, sim.rules.data)
    assert [r[0] for r in rows] == ["story:yes", "story:no"] and "about one sitting" in rows[0][2]
    stories.settle(sim)
    assert sim.state.story is None and sim.state.story_offer is not None  # The card stays for the player.
    sim = later(sim)
    line = stories.answer(sim, yes=True)
    assert line.startswith("[I take up Trouble at the test ferry") and sim.state.story is not None
    stories.settle(sim)
    assert list(sim.state.story.opened) == ["test_toll"] and sim.state.story_offer is None


def test_d236_no_costs_nothing() -> None:
    def kept(state: GameState) -> dict[str, Any]:
        return state.model_dump(exclude={"stories", "story_near", "story_offer"})

    sim = near(sim_of())
    before = kept(sim.state)
    stories.offer(sim, "test_ferry")
    assert stories.answer(sim, yes=False) == ""
    assert sim.state.stories["test_ferry"].result == "refused"
    fields = {"tool_calls", "calls"}
    assert {k: v for k, v in kept(sim.state).items() if k not in fields} == {
        k: v for k, v in before.items() if k not in fields
    }
    soon = later(sim, PACE.again_turns - 1)
    stories.settle(soon)
    assert soon.state.story_near is None
    again = later(sim, PACE.again_turns)
    stories.settle(again)
    assert again.state.story_near is not None


def test_d236_an_unanswered_card_means_not_now() -> None:
    sim = near(sim_of())
    stories.offer(sim, "test_ferry")
    stories.settle(sim)
    sim = later(sim)
    stories.settle(sim)
    told = {"story": "test_ferry", "reason": "lapsed", "turn": sim.turn, "asked": True}
    assert of(sim, "story_refused") == [told]


# J2: one at a time.


def test_d236_one_story_at_a_time() -> None:
    other = twin("test_mill")
    sim = near(sim_of(FERRY, other))
    assert sim.state.story_near is not None and sim.state.story_near.id == "test_ferry"
    stories.settle(sim)
    assert of(sim, "story_near") == []  # Only one is near, and it stays.
    with pytest.raises(Rejected, match="not a story that is near"):
        stories.offer(sim, "test_mill")
    stories.offer(sim, "test_ferry")
    stories.answer(sim, yes=False)
    stories.settle(sim)
    assert [p["story"] for p in of(sim, "story_near")] == ["test_mill"]  # Never refused goes first.
    sim = running(FERRY, other)
    stories.settle(sim)
    assert sim.state.story_near is None
    stories.offer(sim, "test_ferry", leave=True)
    stories.answer(sim, yes=False)
    stories.settle(sim)
    ended = sim.turn
    wait = later(sim, PACE.gap_turns - 1)
    stories.settle(wait)
    assert sim.state.story_near is None and wait.state.story_near is None
    wait = Simulation(wait.state, wait.rng, wait.rules, ended + PACE.gap_turns)
    stories.settle(wait)
    assert [p["story"] for p in of(wait, "story_near")] == ["test_mill"]


def _leads(sim: Simulation) -> str:
    way = way_back(sim.state, sim.rules.data)
    return way.id if way is not None else ""


def test_d236_a_near_story_presses_nobody() -> None:
    """R3: it becomes the way back only once its card stayed closed for a while."""
    sim = near(sim_of())
    assert _leads(sim) != "story:test_ferry"
    soon = later(sim, PACE.unasked_turns - 3)
    stories.settle(soon)
    assert _leads(soon) != "story:test_ferry"
    sim = later(sim, PACE.unasked_turns)
    stories.settle(sim)
    assert _leads(sim) == "story:test_ferry"
    gone = Simulation(sim.state.model_copy(update={"place": "open_road"}), sim.rng, sim.rules, sim.turn + 1)
    stories.settle(gone)
    assert gone.state.story_near is None and gone.state.stories == {}  # No refusal: it may come again.


def _past_word() -> tuple[Simulation, Any]:
    return with_past(), lambda sim: (past.settle(sim), past.waiting(sim.state))[1]


def _written_word() -> tuple[Simulation, Any]:
    sim = test_written_companions.begin(at=19)
    return later(sim), lambda s: (companion.settle(s), test_written_companions.word(s))[1]


def _hunt() -> tuple[Simulation, Any]:
    return test_rare_finds_d208.ready(), lambda sim: (rare_finds.settle(sim), sim.state.hunt)[1]


def _companion_step() -> tuple[Simulation, Any]:
    sim = test_companion_story.turns(joined(), 8)
    return later(sim), lambda s: (companion.settle(s), test_companion_story.step(s))[1]


def _rival_scene() -> tuple[Simulation, Any]:
    sim = later(sworn())
    sim.rules = Rules(DATA, RULES.flag_setters)
    return sim, lambda s: "A rival scene is due" in due_material(s.state, ARC_WORLD)


@pytest.mark.parametrize("thread", [_past_word, _written_word, _hunt, _companion_step, _rival_scene])
def test_d236_what_waits_while_a_story_runs(thread: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """R6: nothing else written opens while a story is under way; at rest, or with none, it does."""
    monkeypatch.setattr(rival, "due_scene", lambda state, data: SCENE)
    sim, opens = thread()
    under_way = StoryRun(id="test_ferry", turn=sim.turn, moved=sim.turn)

    def with_(**changes: Any) -> Simulation:
        return Simulation(sim.state.model_copy(update=changes), sim.rng, sim.rules, sim.turn)

    assert not opens(with_(story=under_way))
    assert opens(with_(story=under_way, way_rests={"story:test_ferry": sim.turn}))
    assert opens(with_(story=None))


# J3: what closes a step.


def test_d236_a_choice_closes_a_step() -> None:
    sim = running()
    sim.said = "All right. I give her the Purse back, and say no more!"
    assert "exactly as they typed" in record(sim, "test_toll", chosen="I keep the purse for myself")
    assert "at least 3" in record(sim, "test_toll", chosen="purse back")
    assert "with chosen" in record(sim, "test_toll")
    assert record(sim, "test_toll", chosen="i give her the purse back") == ""
    stories.settle(sim)
    assert sim.state.story is not None and "test_road" in sim.state.story.opened
    assert "opens this turn" in record(sim, "test_road", chosen="I give her the Purse back", way="walk")
    road = later(sim)
    road.said = "I walk the open road"
    assert "not closed by a choice alone" in record(
        road, "test_road", way="walk", chosen="walk the open road"
    )
    assert "done only after a check" in record(road, "test_road", way="walk")  # `roll` closes as before.
    road.checks["x"] = Outcome.SUCCESS
    assert record(road, "test_road", way="walk") == ""
    stories.settle(road)
    assert of(road, "story_ended")[0]["ending"] == "walked"


def test_d236_a_short_move_counts_whole() -> None:
    sim = running()
    sim.said = "Forgive her."
    assert record(sim, "test_toll", chosen="forgive her") == ""


def test_d236_words_do_not_undo_a_failed_roll() -> None:
    sim = running()
    sim.said = "I talk them all down"
    sim.checks["x"] = Outcome.FAILURE
    assert "don't undo a failed roll" in record(sim, "test_toll", chosen="I talk them all down")
    sim.checks["y"] = Outcome.SUCCESS
    assert record(sim, "test_toll", chosen="I talk them all down") == ""


def test_d236_an_engine_line_is_not_the_players_word() -> None:
    sim = running()
    sim.said = "[I take up Trouble at the test ferry. Narrate the moment.]"
    assert "exactly as they typed" in record(sim, "test_toll", chosen="I take up Trouble")


def test_d236_what_happens_needs_no_proof() -> None:
    sim = running()
    assert record(sim, "test_toll", "failed") == ""
    stories.settle(sim)
    sim = later(sim)
    assert "cannot fail" in record(sim, "test_ashes", "failed")
    assert record(sim, "test_ashes") == ""
    stories.settle(sim)
    assert of(sim, "story_ended")[0]["ending"] == "burnt"
    assert sim.state.flags["story.test_burnt"] is True


# J4: no story gets stuck.

IN_A_ROW = shape("row", {"a": "", "b": "beat.row_a", "c": "beat.row_b"}, ("one", "two"))
TWO_THEN_ONE = shape("pair", {"a": "", "b": "", "c": "beat.pair_a and beat.pair_b"}, ("one",))
EVENING = shape("eve", {"a": "", "b": "since.eve_a >= 3", "c": "since.eve_b >= 1"})
SINGLE = shape("single", {"a": ""}, ("one", "two", "three"))
KNOWING = shape("knowing", {"a": "", "b": "beat.knowing_a and truth.who"}, ("one", "two"))
KNOWING = KNOWING.model_copy(
    update={
        "endings": (
            KNOWING.endings[0].model_copy(update={"id": "knew", "when": "beat.knowing_b"}),
            KNOWING.endings[0],
        )
    }
)


def on_to_the_next(sim: Simulation, arc: Arc) -> Simulation:
    """Half the gap, for what happens meanwhile, then the rest of it in the place of the meeting ahead."""
    assert PACE is not None and sim.state.story_apart is not None
    ahead = sim.state.story_apart.meeting
    sim = later(sim, PACE.apart_turns // 2)
    stories.settle(sim)
    sim = later(sim, PACE.apart_turns)
    for place in DATA.regions.places:
        there = sim.state.model_copy(
            update={"place": place.id, "region": place.region, "level": 9}, deep=True
        )
        moved = Simulation(there, sim.rng, sim.rules, sim.turn)
        stories.settle(moved)
        run = moved.state.story_apart
        if run is None or run.meeting > ahead:
            return moved
    raise AssertionError(f"{arc.id}: meeting {ahead} opens nowhere")


def time_goes_by(sim: Simulation, arc: Arc) -> list[GameState]:
    """In a loop story (D-264): the character goes in, or its hours run out, or they leave."""
    assert sim.state.story is not None and sim.state.story.loop is not None
    rift = {"rift": arc.id}
    if not sim.state.story.loop.running:
        inside = Simulation(sim.state.model_copy(deep=True), sim.rng, sim.rules, 2)
        inside.emit("rift_entered", {**rift, "floor": 1, "story": True})
        return [inside.state]
    late = Simulation(sim.state.model_copy(deep=True), sim.rng, sim.rules, 2)
    late.emit("pass_counted", {"story": arc.id, "left": 1})
    out = Simulation(sim.state.model_copy(deep=True), sim.rng, sim.rules, 2)
    out.emit("rift_left", {**rift, "from_floor": 1, "reason": "x"})
    return [late.state, out.state]


def walk(arc: Arc) -> set[str]:
    """Every order of outcomes, driven by `stories.settle` itself; the endings reached. Two states that no
    condition of the story tells apart are walked once. Each clock a condition reads is empty or
    full, each Standing low or high, and each truth not found or found."""
    data = DATA.model_copy(update={"arcs": (arc,)})
    rules = Rules(data, RULES.flag_setters)
    ways_on = [r.when for m in arc.meetings for r in m.meanwhile]
    text = " ".join([b.when for b in arc.beats] + [e.when for e in arc.endings] + ways_on)
    worlds: list[dict[str, Any]] = [{}]
    for clock in sorted(set(re.findall(r"clock\.(\w+)", text))):
        full = next(c.segments for c in data.clocks if c.id == clock)
        worlds = [{**w, "clocks": {**w.get("clocks", {}), clock: v}} for w in worlds for v in (0, full)]
    for who in sorted(set(re.findall(r"standing\.(\w+)", text))):
        worlds = [{**w, "standing": {**w.get("standing", {}), who: v}} for w in worlds for v in (-100, 100)]
    for truth in sorted(set(re.findall(r"truth\.(\w+)", text))):
        worlds = [{**w, "truths": w.get("truths", []) + v} for w in worlds for v in ([], [truth])]
    if arc.lead_foe is not None:  # Standing, or fallen from here on (MF11.S8b).
        worlds = [{**w, "beaten": b} for w in worlds for b in ([], [arc.lead_foe.id])]
    exact = {b.id for b in arc.beats if f"beat.{b.id} ==" in text}
    ways_read = set(re.findall(r"way\.(\w+)", text))

    def key_of(state: GameState) -> str:
        closed = {b: o if b in exact else "" for b, o in state.beats.items()}
        taken = {b: w for b, w in state.beat_ways.items() if b in ways_read}
        run = state.story
        where = [run.meeting, run.beaten] if run is not None else []
        flags = {k: v for k, v in state.flags.items() if f"flags.{k}" in text}
        hours = run.loop if run is not None else None
        passed = (
            [hours.n, hours.left, hours.done, hours.running, hours.last, hours.doors]
            if hours is not None
            else []
        )
        return json.dumps([closed, taken, where, flags, passed], sort_keys=True)

    ended: set[str] = set()
    seen: set[str] = set()
    base = sworn()
    begun = Simulation(base.state, base.rng, rules, 1)
    told = {"story": arc.id, "name": "x", "adopted": False, "turn": 1, **story_loop.begun(arc)}
    begun.emit("story_begun", told)
    todo = [begun.state]

    def add(state: GameState) -> None:
        if (key := key_of(state)) not in seen:
            seen.add(key)
            todo.append(state)

    while todo:
        state = todo.pop()
        for world in worlds:
            fields = {k: v for k, v in world.items() if k not in ("truths", "beaten")}
            sim = Simulation(state.model_copy(update=fields, deep=True), base.rng, rules, 2)
            assert sim.state.story is not None
            sim.state.story.truths = world.get("truths", [])
            sim.state.story.beaten = sim.state.story.beaten or world.get("beaten", [])
            stories.settle(sim)
            while sim.state.story_apart is not None:  # Turns pass, and the character goes where it plays.
                sim = on_to_the_next(sim, arc)
            if sim.state.story is None:
                ended.add(sim.state.stories[arc.id].ending)
                continue
            assert sim.state.day == state.day
            if stories.to_come(sim.state, data, sim.turn):  # Its next step comes with a few more turns.
                sim = later(sim, MAX_WAIT)
                stories.settle(sim)
            found = arcs.due_beats(sim.state, data)
            goes_on = story_loop.goes_on(sim.state)
            assert found or goes_on, f"{arc.id} is stuck after {sorted(state.beats.items())}"
            if goes_on:
                for state_after in time_goes_by(sim, arc):
                    add(state_after)
            for _, beat in found:
                ways = [w.id for w in beat.ways] or [None]
                for outcome, way in [("failed", None), ("missed", None), *(("done", w) for w in ways)]:
                    then = Simulation(sim.state, base.rng, rules, 2)
                    told = {"beat": beat.id, "arc": arc.id, "name": "x", "outcome": outcome, "reason": "x"}
                    then.emit("beat_recorded", {**told, "turn": 2, **({"way": way} if way else {})})
                    add(then.state)
    return ended


@pytest.mark.parametrize(
    "arc", [*WORLD.data.arcs, FERRY, IN_A_ROW, TWO_THEN_ONE, SINGLE, KNOWING, EVENING], ids=lambda a: a.id
)
def test_d236_every_path_ends(arc: Arc, uncounted: None) -> None:
    assert walk(arc) == {e.id for e in arc.endings}


# MF11.S6: a step that comes by itself, some turns after another closed.


def test_d236_a_step_comes_by_itself_some_turns_later() -> None:
    sim = running(EVENING)
    assert record(sim, "eve_a", "failed") == ""
    closed = sim.turn
    stories.settle(sim)
    owed = Hook(id=99, turn=0, description="a debt", due_condition="soon", due_day=0)
    sim.state = sim.state.model_copy(update={"hooks": [owed]}, deep=True)
    told: list[str] = []
    while sim.turn < closed + 3:  # Nothing is open, and the story neither ends nor lets anything else in.
        assert sim.state.story is not None and sim.state.story_holds and _leads(sim) == ""
        assert arcs.due_beats(sim.state, sim.rules.data) == []
        assert "is not due" in record(sim, "eve_b", "failed")
        sim = later(sim)
        told += [x for x in stories.lines(sim.state, sim.rules.data, sim.turn) if "Comes by itself" in x]
        assert "No step is open right now" in stories.lines(sim.state, sim.rules.data, sim.turn)[-1]
        stories.settle(sim)
    assert [line.split("later: ")[1].split(".")[0] for line in told] == [
        "eve_b in 3 scenes",
        "eve_b after the next scene",
        "eve_b after this scene",
    ]
    assert [b.id for _, b in arcs.due_beats(sim.state, sim.rules.data)] == ["eve_b"]
    assert _leads(sim) == "story:eve"


def test_d236_a_menu_may_still_lead_to_the_story_when_its_only_open_step_closed_this_turn() -> None:
    sim = running(EVENING)
    sim.told_way = "story:eve"  # As this turn's brief asked.
    assert record(sim, "eve_a", "failed") == ""
    actions = [{"label": "Wait by the gate", "cost": "the cold"}, {"label": "Go home"}, {"label": "Sit"}]
    stray = [{**actions[0], "leads_to": "story:other"}, *actions[1:]]
    assert not apply_tool(sim, "suggest_actions", {"actions": stray}).accepted
    led = [{**actions[0], "leads_to": "story:eve"}, *actions[1:]]
    result = apply_tool(sim, "suggest_actions", {"actions": led})
    assert result.accepted, result.reason


def test_d236_a_story_that_waits_can_be_let_go() -> None:
    sim = running(EVENING)
    assert record(sim, "eve_a", "failed") == ""
    stories.settle(sim)
    sim = later(sim)
    stories.offer(sim, "eve", leave=True)
    assert stories.answer(sim, yes=False).startswith("[I let ")
    assert sim.state.stories["eve"].result == "left"


# J5: left alone, it asks.


def test_d236_a_quiet_story_asks() -> None:
    sim = running(shape("single", {"a": ""}))
    began = sim.turn - 1
    before = Simulation(sim.state, sim.rng, sim.rules, began + PACE.quiet_turns - 1)
    stories.settle(before)
    assert of(before, "story_offered") == []
    sim = Simulation(sim.state, sim.rng, sim.rules, began + PACE.quiet_turns)
    stories.settle(sim)
    assert sim.state.story_offer is not None and sim.state.story_offer.leave
    asked = later(sim)
    stories.settle(asked)  # Played on past the card: it goes on.
    assert of(asked, "story_kept")[0]["reason"] == "lapsed" and asked.state.story is not None
    again = Simulation(asked.state, asked.rng, asked.rules, asked.turn + PACE.quiet_turns)
    stories.settle(again)
    assert of(again, "story_offered")
    line = stories.answer(again, yes=False)
    assert line.startswith("[I let ") and again.state.flags["story.test_left"] is True
    assert again.state.stories["single"].result == "left"
    long_after = later(again, 10 * PACE.again_turns)
    stories.settle(long_after)
    assert long_after.state.story_near is None  # Let go is for good.


# J6: saves from before this slice.


@pytest.mark.parametrize(
    "events, runs, opens, over",
    [
        ([], False, [], False),
        ([("beat_due", "test_toll", "")], False, [], False),
        ([("beat_due", "test_toll", ""), ("beat_recorded", "test_toll", "missed")], False, [], False),
        (
            [("beat_due", "test_toll", ""), ("beat_recorded", "test_toll", "done")],
            True,
            ["test_road"],
            False,
        ),
        (
            [
                ("beat_due", "test_toll", ""),
                ("beat_recorded", "test_toll", "done"),
                ("beat_due", "test_road", ""),
                ("beat_recorded", "test_road", "done"),
            ],
            False,
            [],
            True,
        ),
        (
            [
                ("beat_due", "test_ashes", ""),
                ("beat_recorded", "test_ashes", "missed"),
                ("beat_recorded", "test_toll", "missed"),
            ],
            False,
            [],
            True,
        ),
    ],
    ids=["nothing", "only due", "only missed", "a step done", "all done", "the last step cannot open"],
)
def test_d236_old_saves(events: list[tuple[str, str, str]], runs: bool, opens: list[str], over: bool) -> None:
    """The events are as an older build wrote them, with no turn."""
    sim = sim_of(at=20)
    for kind, beat, outcome in events:
        payload: dict[str, Any] = {"beat": beat, "arc": "test_ferry"}
        if kind == "beat_due":
            sim.emit(kind, {**payload, "day": 0})
        else:
            sim.emit(kind, {**payload, "name": "x", "outcome": outcome, "reason": "x"})
    old = later(sim)
    stories.settle(old)
    state = old.state
    assert (state.story is not None, list(state.story.opened) if state.story else []) == (runs, opens)
    assert ("test_ferry" in state.stories) is over and (state.story_near is not None) is (
        not runs and not over
    )
    assert ledger_lines(old.events, old.rules.data) == []  # No ending, no pay, no question.
    assert old.state.flags == sim.state.flags
    stories.settle(old)
    assert len(of(old, "story_begun") + of(old, "story_ended")) <= 1  # Once.


# J7 and J8: through a real session.


@pytest.fixture
def ferry(game: Game, monkeypatch: pytest.MonkeyPatch) -> Game:
    """A game in the test world, past its opening, with the test story near."""
    game.aftermath()
    monkeypatch.setattr(session, "load_world", lambda path: ARC_WORLD)
    put(game, "story_near", {"story": "test_ferry", "turn": 2})
    return game


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def put(game: Game, kind: str, payload: dict[str, Any]) -> None:
    """One event, saved as a turn of its own."""
    state, _ = game.state()
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        sim = Simulation(state, sworn().rng, Rules(DATA, RULES.flag_setters), db.last_turn(tid) + 1)
        sim.emit(kind, payload)
        db.commit_events(tid, sim.turn, sim.events, db.rng_state(tid))


def menu(game: Game) -> str:
    """Three approaches, one of them leading to the thread that waits, when one does (D-225)."""
    actions = json.loads(SUGGEST)["actions"]
    way = way_back(game.state()[0], DATA)
    if way is not None:
        actions[0]["leads_to"] = way.id
    return json.dumps({"actions": actions})


def play(game: Game, said: str, prose: str, *calls: tuple[str, dict[str, Any]]) -> str:
    """One turn; what the narrator was given is left out of what it returns."""
    offered = menu(game)
    assert game("begin", said)[0] == 0
    out = game.narrate(prose)[1]
    for tool, args in (*((t, json.dumps(a)) for t, a in calls), ("suggest_actions", offered)):
        code, more = game("tool", tool, args)
        assert code == 0, more
        out += more
    code, more = game("commit")
    assert code == 0, more
    return out + more


OFFER = ("offer_story", {"story": "test_ferry"})
LEAVE = ("offer_story", {"story": "test_ferry", "leave": True})
ASKED = "The cook at the ferry wiped her hands and asked whether anyone here kept a level head."


def test_d236_the_sheet_stays_hidden(ferry: Game, tmp_path: Path) -> None:
    code, brief = ferry("begin", "I look around")
    assert code == 0 and "PLANTED the test cook raised the toll" in brief
    assert ferry("abandon")[0] == 0
    seen = play(ferry, "I look around", ASKED, OFFER) + json.dumps(_screen(ferry, tmp_path))
    seen += ferry("story", "yes")[1]
    seen += play(ferry, "[I take up the ferry matter.]", "She poured two cups and began to talk.")
    seen += json.dumps(_screen(ferry, tmp_path))
    wrong = {"beat_id": "test_toll", "outcome": "done", "reason": "it is settled"}
    assert ferry("begin", "I give her the purse back")[0] == 0
    assert ferry.narrate("She took the purse, and her shoulders came down.")[0] == 0
    code, error = ferry("tool", "record_beat", json.dumps(wrong))
    assert "with chosen" in error
    seen += error
    right = {**wrong, "chosen": "I give her the purse back"}
    for step in (
        ("tool", "record_beat", json.dumps(right)),
        ("tool", "suggest_actions", SUGGEST),
        ("commit",),
    ):
        code, more = ferry(*step)
        assert code == 0, more
        seen += more
    seen += json.dumps(_screen(ferry, tmp_path))
    state = ferry.state()[0]
    assert state.beats == {"test_toll": "done"} and state.story is not None
    assert "PLANTED" not in seen
    assert b"PLANTED" not in b"".join(p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())


@pytest.mark.parametrize("leave", [False, True])
@pytest.mark.parametrize("word", ["yes", "no"])
def test_d236_the_card_unlocks_the_page(ferry: Game, tmp_path: Path, leave: bool, word: str) -> None:
    if leave:
        begun = {"story": "test_ferry", "name": "x", "adopted": False, "turn": 3}
        put(ferry, "story_begun", begun)
        put(ferry, "beat_due", {"beat": "test_toll", "arc": "test_ferry", "day": 0, "turn": 3})
    play(ferry, "I look around", ASKED, LEAVE if leave else OFFER)
    before = _screen(ferry, tmp_path)
    assert [o["id"] for o in before["offers"]] == ["story:yes", "story:no"]
    code, out = ferry("story", word)
    assert code == 0, out
    after = _screen(ferry, tmp_path)
    assert after["version"] != before["version"] and after["offers"] == []
    assert (ferry.state()[0].story is not None) is (word == "yes")
    assert ("Next: `session begin" in out) is (leave != (word == "yes"))
    assert ferry("story", word)[0] == 1  # Nothing waits any more.


# What the loader refuses, by id and never by text.


@pytest.mark.parametrize(
    "change, problem",
    [
        (lambda a: a["start"].update(when="day >= 3"), "day"),
        (lambda a: a["endings"][-1].update(when='beat.test_toll == "done"'), "ending"),
        (lambda a: a["endings"].reverse(), "ending"),
        (lambda a: a["endings"][0]["pays"].update(item="no_such_item"), "no_such_item"),
        (lambda a: a["endings"][0]["place"].update(id="no_such_town"), "no_such_town"),
        (lambda a: a["beats"][1]["ways"][1].update(needs=["no_truth"]), "no_truth"),
        (lambda a: a["beats"][1]["ways"][0].update(needs=["who"]), "test_road"),
        (lambda a: a["beats"][2].update(ways=[{"id": "x", "text": "PLANTED", "after": "x"}]), "test_ashes"),
        (lambda a: a["beats"][1].update(when="since.test_toll >= 0"), "waits for turns"),
        (lambda a: a["beats"][1].update(when="since.test_toll >= 11"), "waits for turns"),
        (lambda a: a["beats"][1].update(when="since.test_toll <= 2"), "waits for turns"),
        (lambda a: a["beats"][1].update(when="not since.test_toll >= 2"), "waits for turns"),
        (lambda a: a["beats"][1].update(when="since.no_such >= 2"), "since.no_such"),
        (lambda a: a["endings"][0].update(when="since.test_toll >= 2"), "since.test_toll"),
        (lambda a: a.update(sheet="PLANTED " * 460), "words"),
        (lambda a: a.update(people=a["people"] * 8), "people"),
    ],
)
def test_d236_a_bad_story_is_refused_by_id(change: Any, problem: str) -> None:
    raw = FERRY.model_dump(mode="json")
    change(raw)
    found = arc_problems((Arc.model_validate(raw),), DATA, FLAGS)
    assert any(problem in p for p in found), found
    assert not any("PLANTED" in p for p in found)


def test_d236_a_story_replays() -> None:
    """The saved events alone give the same state."""
    start = sim_of().state.model_copy(deep=True)
    sim = sim_of()
    sim.state = start.model_copy(deep=True)
    stories.settle(sim)
    asked = later(sim)
    stories.offer(asked, "test_ferry")
    stories.answer(asked, yes=True)
    stories.settle(asked)
    assert replay([*sim.events, *asked.events], start) == asked.state

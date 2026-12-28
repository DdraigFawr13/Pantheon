"""MF11.S3 (D-236, ENG-01, NAR-02): the truths of a written story, an ending that pays once, the place it
changes, and what the page shows of it. The names follow the journeys J10 to J13 in
docs/specs/written-stories.md. Every story here is made up."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories, threads, titles
from pantheon.engine.checks import Outcome
from pantheon.engine.leftoff import left_off
from pantheon.engine.loot import scaled_xp
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import GameState, Hook, StoryPast, StoryRun, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli import phone, story_cards
from pantheon.world.schemas import Arc
from tests.test_m4_arcs import ARC_WORLD, DATA
from tests.test_session import SUGGEST, Game, _screen
from tests.test_stories_d236 import (
    FERRY,
    ferry,
    game,
    later,
    of,
    play,
    put,
    record,
    running,
    shape,
    sim_of,
)

__all__ = ["ferry", "game"]  # Fixtures.
PLAIN_ITEM, TITLE = "healing_tonic", DATA.titles[0].id


def find(sim: Simulation, truth: str = "who", clue: int = 1) -> str:
    """Why `find_truth` was refused, or nothing."""
    return apply_tool(sim, "find_truth", {"truth": truth, "clue": clue}).reason or ""


def ending_with(**pays: Any) -> Arc:
    """A story of one step, closed by a choice, whose one ending pays this."""
    raw = shape("single", {"a": ""}, ("one", "two")).model_dump(mode="json")
    raw["endings"][0]["pays"] = {"xp": "major", **pays}
    return Arc.model_validate(raw)


def end(sim: Simulation) -> Simulation:
    """Close the one step of `ending_with` and settle the turn as both loops do."""
    sim.said = "I tell them the whole of it"
    assert record(sim, "single_a", way="one", chosen="I tell them the whole") == ""
    return settle(sim)


def tell(sim: Simulation, turns: int = 1) -> Simulation:
    """The next turn, whose scene tells how a story ended (MF11.S5a)."""
    sim = later(sim, turns)
    stories.begin(sim)
    return settle(sim)


def settle(sim: Simulation) -> Simulation:
    stories.settle(sim)
    threads.settle(sim)
    titles.settle(sim)
    return sim


def told(state: GameState, sim: Simulation) -> str:
    """The narrator's due material, in a world with only this simulation's stories."""
    return due_material(state, replace(ARC_WORLD, data=sim.rules.data))


def paid(sim: Simulation) -> list[int]:
    return [p["amount"] for p in of(sim, "xp_gained")]


def worth(kind: str, state: GameState) -> int:
    return scaled_xp(DATA.rewards.xp[kind], state, DATA)


# J10: truths.


def test_d236_truths() -> None:
    """Found with no roll, once, and in the Journal; a way that needs one waits for it."""
    assert "no story is under way" in find(sim_of())
    sim = running()
    sim.checks["x"] = Outcome.SUCCESS
    assert record(sim, "test_toll") == ""
    stories.settle(sim)
    road = later(sim)
    assert road.state.story is not None and road.state.story.truths == []
    road.checks["y"] = Outcome.SUCCESS
    refused = record(road, "test_road", way="creep")
    assert "needs who" in refused and "test cook" not in refused  # The id, never the text.
    assert "has no truth where; it has: who" in find(road, "where")
    assert find(road) == ""
    assert not of(road, "check_resolved")
    assert of(road, "truth_found") == [{"story": "test_ferry", "truth": "who", "way": 1, "turn": road.turn}]
    assert "already found" in find(road)
    shown = story_cards.under_way(road.state, road.rules.data)
    assert shown == {"name": FERRY.name, "offer": FERRY.offer, "truths": ["The test cook raised the toll."]}
    assert record(road, "test_road", way="creep") == ""


def test_d236_a_way_without_a_need_is_open() -> None:
    sim = running()
    assert sim.state.story is not None
    sim.emit("beat_due", {"beat": "test_road", "arc": "test_ferry", "day": 0, "turn": sim.turn - 1})
    sim.checks["y"] = Outcome.SUCCESS
    assert record(sim, "test_road", way="walk") == ""


def test_d236_two_truths_a_turn() -> None:
    raw = FERRY.model_dump(mode="json")
    raw["truths"] = [{**raw["truths"][0], "id": i} for i in ("one", "two", "three")]
    raw["beats"][1]["ways"][1]["needs"] = ["one"]
    sim = running(Arc.model_validate(raw))
    assert find(sim, "one") == "" and find(sim, "two", 0) == ""
    assert "limit" in find(sim, "three")
    assert find(later(sim), "three") == ""


def test_d236_a_truth_moves_a_quiet_story() -> None:
    """R19 and `moved`: a player who is finding things out is not asked whether to go on."""
    sim = running(ending_with())
    raw = sim.rules.data.arcs[0]
    assert raw.truths[0].id == "who" and sim.state.story is not None
    far = later(sim, 30)
    assert find(far) == ""
    assert far.state.story is not None and far.state.story.moved == far.turn


def test_d236_an_ending_can_read_a_truth() -> None:
    raw = ending_with().model_dump(mode="json")
    knew = {**raw["endings"][0], "id": "knew", "when": "truth.who"}
    tale = Arc.model_validate({**raw, "endings": [knew, raw["endings"][0]]})
    blind, wise = running(tale), running(tale)
    assert find(wise) == ""
    assert of(end(blind), "story_ended")[0]["ending"] == "over"
    assert of(end(wise), "story_ended")[0]["ending"] == "knew"


def test_d236_the_narrator_reads_the_clues() -> None:
    sim = running()
    told = due_material(sim.state, ARC_WORLD)
    assert "who, not found" in told and "1 PLANTED a wet purse; 2 " in told
    assert find(sim) == ""
    told = due_material(sim.state, ARC_WORLD)
    assert "who, found: The test cook" in told and "a wet purse" not in told
    open_road = {"beat": "test_road", "arc": "test_ferry", "day": 0, "turn": sim.turn}
    for state, says in ((running().state, True), (sim.state, False)):
        here = Simulation(state, sim.rng, sim.rules, sim.turn)
        here.emit("beat_due", open_road)
        assert ("only once who is found" in due_material(here.state, ARC_WORLD)) is says


def test_d236_find_truth_is_offered_while_a_story_runs() -> None:
    assert "find_truth" in turn_tools(running().state, "I look around", narrated=True)
    assert "find_truth" not in turn_tools(sim_of().state, "I look around", narrated=True)


# J11: an ending pays once.


@pytest.mark.parametrize("kind", ["minor", "major", "milestone"])
def test_d236_an_ending_pays_once(kind: str) -> None:
    sim = running(ending_with(xp=kind, item=PLAIN_ITEM))
    held, due = sim.state.inventory.get(PLAIN_ITEM, 0), worth(kind, sim.state)
    end(sim)
    assert paid(sim) == [] and of(sim, "story_ended") and not sim.state.stories["single"].paid
    sim = tell(sim)
    assert paid(sim) == [due] and of(sim, "xp_gained")[0]["kind"] == "story"
    assert sim.state.inventory[PLAIN_ITEM] == held + 1 and sim.state.stories["single"].paid
    after = tell(sim)
    tell(after)
    assert paid(after) == [] and len(of(after, "story_paid")) == 0


def test_d236_an_ending_pays_on_top_of_a_roll_and_no_thread() -> None:
    sim = running(ending_with())
    hook = Hook(id=99, turn=0, description="an old debt", source_choice="x", due_condition="x")
    sim.state.hooks.append(hook)
    sim.ended_threads.append(99)
    alone = later(sim, 0)
    alone.state = sim.state.model_copy(deep=True)
    alone.ended_threads.append(99)
    threads.settle(alone)
    assert [p["kind"] for p in of(alone, "xp_gained")] == ["thread"]  # With no ending, the thread pays.
    end(sim)
    assert paid(sim) == []  # Nor in the turn it ends: its pay comes with the next scene.
    told_in = later(sim)
    stories.begin(told_in)
    told_in.ended_threads.append(99)
    gain_xp(told_in, 5, "minor", "a roll")
    settle(told_in)
    assert [p["kind"] for p in of(told_in, "xp_gained")] == ["minor", "story"]


def test_d236_an_ending_gives_a_title_not_held() -> None:
    sim = tell(end(running(ending_with(title=TITLE))))
    assert [p["title"] for p in of(sim, "title_earned")] == [TITLE]
    assert of(sim, "story_paid")[0]["title"] == TITLE
    held = tell(end(running(ending_with(title=TITLE), titles=[TITLE])))
    assert of(held, "title_earned") == [] and of(held, "story_paid")[0]["title"] is None
    assert paid(held)


def test_d236_letting_go_pays_nothing() -> None:
    sim = running(ending_with(item=PLAIN_ITEM))
    stories.offer(sim, "single", leave=True)
    stories.answer(sim, yes=False)
    tell(settle(sim))
    assert paid(sim) == [] and of(sim, "story_paid") == [] and sim.state.place_changes == {}


@pytest.mark.parametrize("ending, pays", [("burnt", True), ("", False)])
def test_d236_a_story_that_ended_before(ending: str, pays: bool) -> None:
    """One that ended before endings paid is paid on the next turn, once; one an older save had lived out
    has no ending and never is."""
    past = StoryPast(result="ended", turn=3, ending=ending)
    sim = tell(sim_of(at=19, stories={"test_ferry": past}))
    assert paid(sim) == ([worth("minor", sim_of().state)] if pays else [])
    assert (story_cards.end_card(sim.state, DATA, sim.events) is not None) is pays
    assert paid(tell(sim)) == []


def test_d236_a_trials_turn_keeps_its_own_card() -> None:
    past = StoryPast(result="ended", turn=3, ending="burnt")
    sim = sim_of(at=20, stories={"test_ferry": past})
    stories.begin(sim)
    sim.events.append(("trial_resolved", {"result": "setback"}))
    settle(sim)
    assert paid(sim) == []
    assert paid(tell(sim))


# J12: a place stays changed.


def test_d236_a_place_stays_changed() -> None:
    sim = later(tell(end(running(ending_with()))), 5)
    line = FERRY.endings[-1].place.text
    assert line in told(sim.state, sim)
    away = sim.state.model_copy(update={"place": "open_road"})
    assert line not in told(away, sim)
    back = GameState.model_validate_json(sim.state.model_dump_json())
    assert line in told(back, sim)
    assert line not in back.model_dump_json()  # The save holds ids, never text (R18).
    assert back.place_changes == {"cinder_ford": ["single.over"]}


def test_d236_a_place_tells_its_newest_three() -> None:
    raw = ending_with().model_dump(mode="json")
    told = [{**raw["endings"][0], "id": f"e{n}", "when": "truth.who"} for n in range(4)]
    for n, ending in enumerate(told):
        ending["place"] = {"id": "cinder_ford", "text": f"Change number {n}."}
    tale = Arc.model_validate({**raw, "endings": [*told, raw["endings"][0]]})
    sim = sim_of(tale, place_changes={"cinder_ford": [f"single.e{n}" for n in range(4)]})
    lines = "\n".join(stories.lines(sim.state, sim.rules.data, sim.turn))
    assert [n for n in range(4) if f"number {n}" in lines] == [1, 2, 3]


def test_d236_a_paid_story_replays() -> None:
    """The saved events alone give the same state."""
    sim = running(ending_with(item=PLAIN_ITEM, title=TITLE))
    start, sim.events = sim.state.model_copy(deep=True), []
    assert find(sim) == ""
    ended = end(sim)
    paid_for = tell(ended)
    assert replay([*ended.events, *paid_for.events], start) == paid_for.state


# J13: what the player reads.


def test_d236_the_end_card() -> None:
    sim = tell(end(running(ending_with(item=PLAIN_ITEM))))
    card = story_cards.end_card(sim.state, sim.rules.data, sim.events)
    assert card == {
        "label": "Story over",
        "name": FERRY.name,
        "after": ["one"],
        "shown": "The test ferry is gone.",
        "facts": [
            ["You get", f"{worth('major', running().state)} XP and a healing tonic"],
            ["Cinder Ford", "Only the test ferry's posts still stand."],
        ],
    }
    lines = story_cards.end_lines(sim.state, sim.rules.data, sim.events)
    assert lines[0] == f"Story over: {FERRY.name}" and "- one" in lines and len(lines) == 5
    assert story_cards.end_card(sim.state, sim.rules.data, []) is None
    assert story_cards.past(sim.state, sim.rules.data) == [
        {"name": FERRY.name, "line": "The test ferry is gone."}
    ]


def test_d236_a_failed_step_adds_no_line() -> None:
    sim = running()
    assert record(sim, "test_toll", "failed") == ""
    stories.settle(sim)
    ashes = later(sim)
    assert record(ashes, "test_ashes") == ""
    stories.settle(ashes)
    ashes = tell(ashes)
    card = story_cards.end_card(ashes.state, DATA, ashes.events)
    assert card is not None and card["after"] == []


def test_d236_a_story_let_go_stands_under_past_stories() -> None:
    gone = sim_of(stories={"test_ferry": StoryPast(result="left", turn=9)}).state
    assert story_cards.past(gone, DATA) == [{"name": FERRY.name, "line": f"You let {FERRY.name} go."}]
    for quiet in (StoryPast(result="refused", turn=9), StoryPast(result="ended", turn=9)):
        assert story_cards.past(sim_of(stories={"test_ferry": quiet}).state, DATA) == []


def test_d236_where_you_left_off_starts_with_the_story() -> None:
    hooks = [
        Hook(id=n, turn=n, description=f"thread {n}", source_choice="x", due_condition="x", who=f"P{n}")
        for n in range(1, 6)
    ]
    run = StoryRun(id="test_ferry", turn=1, moved=1)
    with_story = left_off(sim_of(hooks=hooks, story=run).state, DATA)
    assert [w.who for w in with_story.waiting] == [FERRY.name, "P5", "P4"] and with_story.more == 3
    without = left_off(sim_of(hooks=hooks).state, DATA)
    assert [w.who for w in without.waiting] == ["P5", "P4", "P3"] and without.more == 2


def test_d240_only_a_trials_end_tells_the_level_itself() -> None:
    events = [("story_paid", {}), ("level_up", {})]
    assert phone.big_moment(events) == "level"
    assert phone.big_moment(events, trial=True) is None


def test_d236_the_screen_tells_the_story(ferry: Game, tmp_path: Path) -> None:
    """Through a real session: the Journal, the end, and the Journal after it. No clue ever shows."""
    begun = {"story": "test_ferry", "name": "x", "adopted": False, "turn": 3}
    put(ferry, "story_begun", begun)
    put(ferry, "beat_due", {"beat": "test_ashes", "arc": "test_ferry", "day": 0, "turn": 3})
    first = _screen(ferry, tmp_path)
    assert first["story_now"]["truths"] == [] and first["stories_done"] == []
    assert first["left_off"]["waiting"][0]["who"] == FERRY.name
    out = play(ferry, "I look at the purse", "It was wet.", ("find_truth", {"truth": "who", "clue": 1}))
    known = _screen(ferry, tmp_path)
    assert known["story_now"]["truths"] == ["The test cook raised the toll."]
    assert known["story_end"] is None and known["version"] != first["version"]
    ashes = {"beat_id": "test_ashes", "outcome": "done", "reason": "it took place"}
    # The fixture's first step is open by now too: it goes wrong, and the story has no step left.
    fails = {"beat_id": "test_toll", "outcome": "failed", "reason": "it went wrong"}
    out += play(ferry, "I walk away from the crew", "They shouted after him.", ("record_beat", fails))
    for step in (  # Its thread is gone once the last step closes, so no approach leads there.
        ("begin", "I look at the ashes"),
        ("tool", "record_beat", json.dumps(ashes)),
        ("tool", "suggest_actions", SUGGEST),
        ("commit",),
    ):
        code, more = ferry(*step)
        assert code == 0, more
        if step[0] == "begin":
            more = ferry.narrate("They were still warm.")[1]
        out += more
    closing = _screen(ferry, tmp_path)  # The last step has closed, and no scene has told the end yet.
    assert closing["story_end"] is None and closing["stories_done"] == [] and "Story over" not in out
    assert closing["story_now"] == known["story_now"]
    assert closing["left_off"]["waiting"][0]["who"] == FERRY.name
    put(ferry, "xp_gained", {"amount": closing["xp_next"] - 1, "kind": "story", "reason": "test"})  # A Level.
    out += play(ferry, "I look back once", "Only the posts still stood.")
    assert "Story over: Trouble at the test ferry. The test ferry is gone." in " ".join(out.split())
    over = _screen(ferry, tmp_path)
    assert over["story_now"] is None and over["story_end"]["shown"] == "The test ferry is gone."
    assert over["stories_done"] == [{"name": FERRY.name, "line": "The test ferry is gone."}]
    assert over["level"] == known["level"] + 1
    assert over["level_page"]["ups"] and FERRY.name in over["level_page"]["line"], over["level_page"]["line"]
    assert over["moment"] == "level"  # Its card stands below the story's end (D-240).
    assert over["moment_more"]["grown"] == f"Max HP {known['max_hp']} to {over['max_hp']}."
    play(ferry, "I walk on", "The road was dry.")
    after = _screen(ferry, tmp_path)
    assert after["story_end"] is None and after["moment"] is None
    assert "PLANTED" not in out + json.dumps([first, known, closing, over])


@pytest.mark.parametrize(
    "part",
    [
        "renderStoryEnd(s.story_end);",
        'holdHeader(box); box.after($("waits"));',
        "[...(screen.trial_end || screen.story_end || screen.moment || (screen.awoke || []).length ? [] : "
        '["waits"])',
        'keep(hooks, rows, "Threads", "")',  # The card shows when only a story is in it.
        '"trialend", "storyend"',
    ],
)
def test_d236_the_page_draws_the_story(part: str) -> None:
    html = (Path(__file__).resolve().parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert part in html
    assert html.index('id="story"') < html.index('id="storyend"') < html.index('id="due"')

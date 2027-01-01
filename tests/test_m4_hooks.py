"""M4.S1 (D-135, spec branching.md D3): hooks the engine can read, and the widened precondition language."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.due import mark_due, precondition_view
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, Hook, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import way_back
from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import take_turn
from pantheon.world.gates import evaluate, parse
from tests.conftest import WORLD
from tests.engine.test_tools import RULES, sworn
from tests.narrator.test_loop import ACTIONS, WORDS, call, sworn_state, tools
from tests.test_session import SUGGEST, Game


def _play(state: GameState, rng: dict[str, Any], turn: int, *calls: Any) -> Any:
    actions = ACTIONS
    if thread := way_back(state, RULES.data):
        actions = [{"label": thread.label, "leads_to": thread.id}, *ACTIONS[1:]]
    script: list[LLMReply | None] = [
        tools(),  # Nothing to resolve before the prose.
        LLMReply(text=f"The road runs on under a grey sky; the {WORDS[turn]} mile marker leans in the mud."),
        tools(*calls, call("suggest_actions", turn, actions=actions)),
    ]
    return take_turn(MockClient(script), WORLD, RULES, state, rng, [], f"Action {turn}", turn)


def test_m4_hook_due_from_turn5() -> None:
    """Roadmap M4: an unresolved hook from turn 5 produces a due-hook entry when its condition holds."""
    state, rng = sworn_state()
    events: list[tuple[int, str, dict[str, Any]]] = []
    for turn in range(1, 9):
        calls = []
        if turn == 5:
            due = f"day >= {state.day + 1}"
            calls.append(
                call(
                    "register_hook",
                    turn,
                    description="The ferryman wants his fare",
                    due_condition="tomorrow",
                    due=due,
                )
            )
        if turn == 7:
            calls.append(call("advance_time", turn, span="day", reason="a day on the road"))
        outcome = _play(state, rng, turn, *calls)
        assert not outcome.is_fallback, outcome
        state, rng = outcome.state, outcome.rng_state
        events += [(turn, t, p) for t, p in outcome.events]
        hook = next((h for h in state.hooks if h.description == "The ferryman wants his fare"), None)
        if turn in (5, 6):
            assert hook is not None and hook.due_day is None
            assert "DUE" not in due_material(state, WORLD)
    due_events = [(turn, p) for turn, t, p in events if t == "hook_due"]
    assert [turn for turn, _ in due_events] == [7]  # Once, on the turn the condition first held.
    assert hook is not None and hook.turn == 5 and hook.due_day == state.day
    material = due_material(state, WORLD)
    assert f"- Hook {hook.id} (turn 5, DUE): The ferryman wants his fare. Due: tomorrow." in material


def test_due_hooks_lead_the_list() -> None:
    sim = sworn()
    for n in range(3):
        apply_tool(sim, "register_hook", {"description": f"Plain {n}", "due_condition": "later"})
        sim.call_counts.clear()
    apply_tool(
        sim, "register_hook", {"description": "Ready now", "due_condition": "now", "due": "level >= 1"}
    )
    mark_due(sim)
    lines = [line for line in due_material(sim.state, WORLD).splitlines() if line.startswith("- Hook")]
    assert "Ready now" in lines[0] and "DUE" in lines[0]
    assert all("DUE" not in line for line in lines[1:])


@pytest.mark.parametrize(
    "due, problem",
    [
        ("day >=", "does not parse"),
        ("place == cinder_ford", "quotes"),
        ("clock.no_such_clock >= 2", "no_such_clock"),
        ("hook.99.resolved", "hook 99"),
        ("standing.nobody > 1", "nobody"),
        ('weather == "rain"', "weather"),
    ],
)
def test_register_hook_refuses_a_due_it_cannot_read(due: str, problem: str) -> None:
    sim = sworn()
    before = len(sim.state.hooks)
    result = apply_tool(sim, "register_hook", {"description": "x", "due_condition": "y", "due": due})
    assert not result.accepted and problem in result.reason
    assert len(sim.state.hooks) == before


def test_the_widened_paths_read_state() -> None:
    sim = sworn()
    first = apply_tool(sim, "register_hook", {"description": "First", "due_condition": "later"}).data[
        "hook_id"
    ]
    sim.emit("hook_closed", {"hook_id": first})
    sim.state.clocks["seat_vote"] = 4
    sim.state.beats["ferry_toll"] = "done"
    sim.state.place = "cinder_ford"
    view = precondition_view(sim.state, RULES.data)
    holds = [
        f"hook.{first}.resolved",
        "clock.seat_vote >= 4",
        "clock.ember_fever == 0",  # A clock no event moved reads its canon start.
        'beat.ferry_toll == "done"',
        'place == "cinder_ford" and region == "' + sim.state.region + '"',
        f"day == {sim.state.day}",
        "not beat.never_recorded",
    ]
    for text in holds:
        assert evaluate(parse(text), view), text


def test_hook_due_fires_once_and_replays() -> None:
    sim = sworn()
    soon = apply_tool(
        sim, "register_hook", {"description": "Soon", "due_condition": "soon", "due": "level >= 1"}
    )
    plain = apply_tool(sim, "register_hook", {"description": "Plain", "due_condition": "soon"})
    mark_due(sim)
    mark_due(sim)
    fired = [p for t, p in sim.events if t == "hook_due"]
    assert fired == [{"hook_id": soon.data["hook_id"], "day": sim.state.day}]
    folded = {h.id: h for h in replay(sim.events).hooks}
    assert folded[soon.data["hook_id"]].due_day == sim.state.day
    assert folded[plain.data["hook_id"]].due_day is None


def test_a_resolved_hook_never_comes_due() -> None:
    sim = sworn()
    done = apply_tool(
        sim, "register_hook", {"description": "Done", "due_condition": "x", "due": "level >= 1"}
    )
    sim.emit("hook_closed", {"hook_id": done.data["hook_id"]})
    mark_due(sim)
    assert not [t for t, _ in sim.events if t == "hook_due"]


def test_an_old_saved_hook_loads_without_due() -> None:
    hook = Hook.model_validate({"id": 1, "turn": 1, "description": "Old", "due_condition": "soon"})
    assert hook.due is None and hook.due_day is None
    sim = Simulation(GameState(hooks=[hook]), RngStreams.from_seed(1), RULES, 2)
    mark_due(sim)
    assert not sim.events


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_session_play_marks_a_hook_due_on_commit(game: Game) -> None:
    """Session play (the owner's path, D-041) runs the same check when a turn commits."""
    game.aftermath()
    assert game("begin", "[Wait by the ford.]")[0] == 0
    assert game.narrate("Wren waited by the ford while the ferry rope creaked in the cold.")[0] == 0
    hook = json.dumps(
        {"description": "The ferry rope will snap", "due_condition": "soon", "due": "level >= 1"}
    )
    code, out = game("tool", "register_hook", hook)
    assert code == 0, out
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    state, _ = game.state()
    marked = next(h for h in state.hooks if h.description == "The ferry rope will snap")
    assert marked.due == "level >= 1" and marked.due_day == state.day

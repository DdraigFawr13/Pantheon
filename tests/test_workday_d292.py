"""The player gets to do the job introduced by the backstory before the fall."""

import json
from pathlib import Path

import pytest

from pantheon.narrator.assemble import assemble, reminder
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import DATA, _made
from tests.test_session import Game
from tests.test_tap_d252 import feed


@pytest.mark.parametrize("pick", [1, 2, 3])
def test_workday_survives_restart(tmp_path: Path, capsys: pytest.CaptureFixture[str], pick: int) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    code, out = game("begin")
    assert code == 0
    assert "Start with a short backstory" in out
    assert "ferry" in out.lower()
    assert "before anything breaks" in out
    assert "Tell the collapse" not in out
    help_out = "Help Sorrel rebalance the cart"
    line = (
        "Wren had learned to balance a load on the ferry. Now the cart tilted as Sorrel put a sack on it. "
        "Wren could shift the sack with Sorrel <<ODDS 1>>, leave for the cart shed <<ODDS 2>> "
        "or check the axle <<ODDS 3>>."
    )
    offers = [
        {"label": help_out},
        {"label": "Leave for the cart shed", "cost": "Delay the next load"},
        {"label": "Check the axle"},
    ]
    assert game.narrate(line)[0] == 0
    assert (
        game(
            "tool",
            "suggest_actions",
            json.dumps({"actions": offers, "scene_need": "The load is unbalanced."}),
        )[0]
        == 0
    )
    assert game("commit")[0] == 0
    move = offers[pick - 1]["label"]
    page = feed(game)
    assert page["turn"] == 1 and move in json.dumps(page)
    game = Game(tmp_path, capsys)
    code, out = game("tap", f"Pantheon move: {pick}. {move}; turn: 1")
    assert code == 0, out[-240:]
    assert "Carry the result" in out
    assert move in out
    brief = " ".join(out.split())
    assert brief.index("If they left") < brief.index("the Sunken Stair gives way")
    if pick == 1:
        scene = "They shifted the sack together. When the floor gave way, Sorrel was beside Wren."
        need = "Find a way up."
        labels = ["Check on Sorrel", "Call for Pell", "Look for a way up"]
    elif pick == 2:
        scene = "Outside, Wren found both handcarts chained to the shed. The yard was empty."
        need = "Get a handcart."
        labels = ["Look for the key", "Go back for help", "Check the chain"]
    else:
        scene = "Wren knelt to look. The axle had split under the load. Sorrel still held the cart level."
        need = "Keep the cart level."
        labels = ["Brace the axle", "Unload the cart", "Chock the wheel"]
    routes = f"{labels[0]} <<ODDS 1>>, {labels[1].lower()} <<ODDS 2>> or {labels[2].lower()} <<ODDS 3>>."
    assert game.narrate(f"{scene}\n\n{routes}")[0] == 0
    choices = [{"label": label} for label in labels]
    choices[1]["cost"] = "Lose time"
    payload = json.dumps({"actions": choices, "scene_need": need})
    code, out = game("tool", "suggest_actions", payload)
    assert code == 0 and "Rejected" not in out, out
    code, out = game("commit")
    assert code == 0, out[-300:]
    page = feed(game)
    assert page["turn"] == 2 and scene in " ".join(page["prose"])
    assert all(label in json.dumps(page["odds"]) for label in labels), page["odds"]
    game = Game(tmp_path, capsys)
    code, out = game("tap", f"Pantheon move: 1. {labels[0]}; turn: 2")
    assert code == 0 and "Carry the result" not in out


def test_workday_varies_with_origin_and_does_not_restart() -> None:
    from pantheon.narrator.opening import workday

    for path in ("affinity", "classes", "unwritten"):
        starts = set()
        for origin in DATA.origins.origins:
            state = _made(
                9,
                origin=origin.id,
                ruleset="affinity" if path == "affinity" else "classes",
                unwritten=path == "unwritten",
            ).state
            first = workday(state, 9)
            assert first == workday(state, 9) and first != workday(state, 10)
            starts.add(first)
            if origin.memory:
                assert origin.memory.connection not in first
            recent = [(first, "The cart creaked.")]
            _, m = assemble(state, WORLD, recent, "Steady the wheel.", turn=2)
            follow = m[-1]["content"]
            assert "Carry the result" in follow
            assert {
                "affinity": "awake affinities",
                "classes": "chosen class",
                "unwritten": "closes the Ledger",
            }[path] in follow
            assert "Carry the result" not in reminder(
                state, [*recent, ("Steady it.", "She survived.")], turn=3
            )
            assert "Carry the result" not in reminder(
                state,
                [
                    (
                        "[The game begins. Open with The Awakening. Start a little before anything breaks.]",
                        "She survived.",
                    )
                ],
                turn=2,
            )
        assert len(starts) == len(DATA.origins.origins)

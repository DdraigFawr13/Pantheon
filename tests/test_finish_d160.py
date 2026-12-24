"""`session finish` and the fast turn (D-160): one command for the prose, the scribe calls and the commit."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from tests.test_session import CLIMB, SUGGEST, Game

SUGGESTED = {"name": "suggest_actions", "args": json.loads(SUGGEST)}
HOOK = {
    "name": "register_hook",
    "args": {"description": "The ferryman wants his rope back", "due_condition": "at the ferry"},
}
PROSE = "The ferryman held out his hand for the rope and waited."


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def finish(game: Game, prose: str, calls: Any) -> tuple[int, str]:
    game.prose.write_text(prose, encoding="utf-8")
    path = game.db.with_name("calls.json")
    path.write_text(calls if isinstance(calls, str) else json.dumps(calls), encoding="utf-8")
    return game("finish", str(game.prose), str(path))


def turn_file(game: Game) -> dict[str, Any]:
    held: dict[str, Any] = json.loads(game.db.with_name("game.turn.json").read_text(encoding="utf-8"))
    return held


def events(game: Game) -> list[tuple[str, Any]]:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [(e["type"], e["payload"]) for e in db.events(tid) if e["turn"] >= 2]


def climbed(game: Game) -> None:
    """Turn 2 with its check rolled, ready for the prose."""
    game.started()
    assert game("begin", "I climb the broken stair")[0] == 0
    assert game("tool", "request_check", CLIMB)[0] == 0
    assert game("go")[0] == 0


def test_d160_finish_saves_the_same_turn_as_the_steps_one_by_one(tmp_path: Path, capsys: Any) -> None:
    prose = "She reached for the next step.\n\n<<CHECK>>\n\nThe stone held or it did not."
    saved = []
    for way in ("steps", "finish"):
        (tmp_path / way).mkdir()
        game = Game(tmp_path / way, capsys)
        climbed(game)
        if way == "steps":
            assert game.narrate(prose)[0] == 0
            for call in (HOOK, SUGGESTED):
                assert "accepted" in game("tool", str(call["name"]), json.dumps(call["args"]))[1]
            code, out = game("commit")
        else:
            code, out = finish(game, prose, [HOOK, SUGGESTED])
        assert code == 0, out
        assert "The stone held" in out
        state, turn = game.state()
        with Database.open(game.db) as db:
            tid = db.latest_timeline()
            assert tid is not None
            saved.append((state.model_dump(), turn, events(game), db.recent_turns(tid, 1), db.rng_state(tid)))
    assert saved[0] == saved[1]
    assert saved[0][1] == 2


def test_d160_a_refused_call_commits_nothing_and_a_fixed_file_goes_through(game: Game) -> None:
    game.started()
    game("begin", "I give the rope back")
    before = turn_file(game)
    bad = {"name": "register_hook", "args": {"nonsense": 1}}
    code, out = finish(game, PROSE, [HOOK, bad, {"name": "request_check", "args": {}}, SUGGESTED])
    assert code == 1  # D-183: a refused turn is not a success to a caller that reads the exit code.
    assert "register_hook: Rejected (2 retries left)" in out
    assert "request_check: also refused: not available now" in out
    assert "Nothing was committed" in out
    assert game.state()[1] == 1
    assert turn_file(game) == {**before, "rejections": {"register_hook": 1}}
    code, out = finish(game, PROSE, [HOOK, SUGGESTED])
    assert code == 0 and game.state()[1] == 2, out
    assert [t for t, _ in events(game)].count("hook_registered") == 1


def test_nar06_finish_drops_a_tool_after_its_two_retries_and_then_commits(game: Game) -> None:
    game.started()
    game("begin", "I give the rope back")
    calls = [{"name": "register_hook", "args": {"nonsense": 1}}, SUGGESTED]
    for _ in range(3):
        code, out = finish(game, PROSE, calls)
        assert code == 1 and game.state()[1] == 1, out
    assert "register_hook is dropped for this turn" in out
    code, out = finish(game, PROSE, calls)
    assert code == 0 and game.state()[1] == 2, out
    assert "tool_call_dropped" in [t for t, _ in events(game)]


def test_nar04_finish_refuses_prose_with_an_invented_number_and_applies_no_call(game: Game) -> None:
    game.started()
    game("begin", "I give the rope back")
    code, out = finish(game, "The ferryman counted 9417 coins.", [HOOK, SUGGESTED])
    assert code == 1 and "Not accepted" in out
    held = turn_file(game)
    assert held["narration"] is None and held["calls"] == [] and held["rejections"] == {"prose": 1}


@pytest.mark.parametrize(
    ("calls", "message"),
    [
        ("[{", "is not JSON"),
        ({"name": "suggest_actions"}, "must be a list"),
        ([{"name": "suggest_actions"}], "must be a list"),
        ([HOOK], "Call suggest_actions before committing"),
    ],
)
def test_d160_finish_leaves_the_turn_as_it_was_when_the_calls_cannot_be_used(
    game: Game, calls: Any, message: str
) -> None:
    game.started()
    game("begin", "I give the rope back")
    before = turn_file(game)
    code, out = finish(game, PROSE, calls)
    assert code == 1 and message in " ".join(out.split())
    assert turn_file(game) == before and game.state()[1] == 1


def test_d160_finish_leaves_the_turn_as_it_was_when_an_odds_marker_has_no_approach(game: Game) -> None:
    game.started()
    game("begin", "I give the rope back")
    before = turn_file(game)
    code, out = finish(game, PROSE + " She could run <<ODDS 9>>.", [SUGGESTED])
    assert code == 1 and "ODDS 9" in out
    assert turn_file(game) == before


def test_d160_finish_waits_for_a_preview(game: Game) -> None:
    game.started()
    game("begin", "I climb the broken stair")
    game("tool", "request_check", CLIMB)
    code, out = finish(game, PROSE, [SUGGESTED])
    assert code == 1 and "preview is waiting" in " ".join(out.split())


def test_d160_begin_gives_the_scribe_step_with_the_brief_and_only_once(game: Game) -> None:
    game.started()
    out = game("begin", "I climb the broken stair")[1]
    assert "Scribe step" in out and "suggest_actions" in out and "session finish" in out
    game("tool", "request_check", CLIMB)
    rolled = game("go")[1]
    assert "Scribe step" not in rolled
    assert "grant_xp" in rolled  # A tested deed opens it, so the list is given again.


def test_d160_steps_write_the_page_and_say_when_to_send_it(game: Game) -> None:
    game.started()
    page = game.db.with_name("screen.json")
    ready = "screen.json is ready to send"

    def step(*args: str) -> tuple[bool, Any]:
        out = game(*args)[1]
        return ready in out, json.loads(page.read_text(encoding="utf-8"))

    told, _ = step("begin", "I climb the broken stair")
    assert not told
    told, shown = step("tool", "request_check", CLIMB)
    assert told and shown["preview"]
    told, shown = step("abandon")
    assert told and not shown["preview"]
    game("begin", "I give the rope back")
    assert ready in finish(game, PROSE, [SUGGESTED])[1]
    shown = json.loads(page.read_text(encoding="utf-8"))
    game("screen", str(page))
    assert json.loads(page.read_text(encoding="utf-8")) == shown


def test_d160_a_refused_begin_still_shows_the_choice_it_opened(game: Game) -> None:
    game.create()
    game("choose", "class", "wayfinder")
    game.pick_class_skill()
    game("choose", "profession", "hunter")
    code, _ = game("begin")
    assert code == 1
    shown = json.loads(game.db.with_name("screen.json").read_text(encoding="utf-8"))
    assert "talent" in [group["kind"] for group in shown["choice_groups"]]


def test_d160_session_commands_do_not_load_the_api_client() -> None:
    """The SDK was over half of every command's time, and session play never calls it."""
    code = "import sys, pantheon.ui.cli.app; sys.exit('anthropic' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0


def test_d202_a_step_refuses_a_file_that_was_not_written_since_it_was_used(game: Game) -> None:
    """A failed write left the turn before's move in `data/tool.json`, and it was played in place of the
    player's."""
    path = game.db.with_name("tool.json")
    game.started()
    game("begin", "I climb the broken stair")
    path.write_text(CLIMB, encoding="utf-8")
    assert game("tool", "request_check", "--file", str(path))[0] == 0
    assert game("go")[0] == 0
    assert game.narrate("She reached up.\n\n<<CHECK>>\n\nThe stone held or it did not.")[0] == 0
    path.write_text(SUGGEST, encoding="utf-8")
    assert game("tool", "suggest_actions", "--file", str(path))[0] == 0
    assert game("commit")[0] == 0
    game("begin", "I leap the gap")
    path.write_text(CLIMB, encoding="utf-8")
    assert game("tool", "request_check", "--file", str(path))[0] == 0
    game("abandon")
    game("begin", "I hide")
    before = turn_file(game)
    code, out = game("tool", "request_check", "--file", str(path))
    assert code == 1 and "tool.json was already used" in out
    assert turn_file(game) == before
    path.write_text(CLIMB, encoding="utf-8")  # The same words, written again, are a new move.
    code, out = game("tool", "request_check", "--file", str(path))
    assert code == 0 and "Preview" in out, out


def test_d202_a_refused_call_needs_its_file_written_again(game: Game) -> None:
    path = game.db.with_name("tool.json")
    game.started()
    game("begin", "I give the rope back")
    assert game.narrate(PROSE)[0] == 0
    path.write_text(json.dumps({"nonsense": 1}), encoding="utf-8")
    assert "2 retries left" in game("tool", "register_hook", "--file", str(path))[1]
    code, out = game("tool", "register_hook", "--file", str(path))
    assert code == 1 and "Write it again" in out
    assert turn_file(game)["rejections"] == {"register_hook": 1}


def test_d202_finish_refuses_the_calls_of_the_turn_before(game: Game) -> None:
    """The same calls again would pay the last turn's XP twice."""
    game.started()
    game("begin", "I give the rope back")
    assert finish(game, PROSE, [HOOK, SUGGESTED])[0] == 0
    game("begin", "I wait by the water")
    game.prose.write_text("The water moved past the piles, brown and slow.", encoding="utf-8")
    calls = game.db.with_name("calls.json")
    code, out = game("finish", str(game.prose), str(calls))
    assert code == 1 and "calls.json was already used" in out and game.state()[1] == 2

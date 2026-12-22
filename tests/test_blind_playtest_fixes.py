"""D-183: the defects two blind playtests turned up on 2026-12-22, one test each."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState
from pantheon.engine.wayback import way_back
from pantheon.engine.weeks import _open_threads
from pantheon.narrator.assemble import due_material, state_view
from pantheon.storage.db import Database
from pantheon.ui.chronicle import build
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, call, make, refused
from tests.test_finish_d160 import PROSE, SUGGESTED, finish
from tests.test_session import CLIMB, Game, _screen

SECRET = "Behind the door waits her brother Osk"
WHEN = "when the door opens on Osk"
HOOK = {"description": SECRET, "due_condition": WHEN}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def registered(**args: Any) -> tuple[list[str], GameState]:
    sim = make()
    call(sim, "register_hook", **HOOK, **args)
    return ledger_lines(sim.events, DATA), sim.state


# 1. A story hook's description is the narrator's own note.


@pytest.mark.parametrize(
    ("args", "shown"),
    [
        ({}, "Consequence noted"),
        ({"known": "Someone is behind the door"}, "Consequence noted: Someone is behind the door"),
        ({"source_choice": "You knocked"}, "Consequence noted: You knocked"),
        ({"who": "Ann", "wants": "Wants the key."}, "Consequence noted: Ann: Wants the key."),
        ({"known": "A noise", "source_choice": "You knocked"}, "Consequence noted: A noise"),
    ],
)
def test_nar05_the_ledger_shows_only_what_the_character_knows_of_a_hook(
    args: dict[str, Any], shown: str
) -> None:
    lines, state = registered(**args)
    assert lines[-1] == f"[dim]{shown}[/dim]"
    assert SECRET in due_material(state, WORLD, 2)  # The narrator still has the whole of it.


def test_nar05_an_engine_hook_and_an_old_save_keep_their_words() -> None:
    lines = ledger_lines([("hook_registered", {"description": "Debt: a favour"})], DATA)
    assert lines == ["[dim]Consequence noted: Debt: a favour[/dim]"]


def test_nar05_no_surface_the_player_reads_shows_a_surprise(game: Game, tmp_path: Path) -> None:
    game.started()
    game("begin", "I knock on the door")
    noted = {"name": "register_hook", "args": {**HOOK, "due": "day >= 0"}}
    code, out = finish(game, PROSE, [noted, SUGGESTED])
    assert code == 0 and "Consequence noted" in out and SECRET not in out and WHEN not in out
    state = game.state()[0]
    hook = state.hooks[-1]
    assert hook.description == SECRET, out
    assert "Osk" not in game("hooks")[1] and "Debt" in game("hooks")[1]
    assert "Osk" not in json.dumps(_screen(game, tmp_path))
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        told = build(db, WORLD, tid)
    assert "Osk" not in str(told)
    assert hook.id not in [h.id for h in _open_threads(state)]  # A week cannot list what is not known.
    due = state.model_copy(update={"hooks": [hook.model_copy(update={"due_day": 0})]})
    back = way_back(due, DATA)
    assert back is not None and SECRET in back.line and "Osk" not in back.label
    left = left_off(due, DATA)
    assert left.waiting == () and left.more == 0


def test_mf_s2_the_card_does_not_say_the_same_thing_twice() -> None:
    _, state = registered(source_choice="You knocked")
    [waiting] = [w for w in left_off(state, DATA).waiting if "knocked" in w.why]
    assert waiting.after == ""


# 2. A settled debt leaves the Character tab.


def test_a_settled_debt_leaves_the_character_tab(game: Game, tmp_path: Path) -> None:
    game.started()
    assert _screen(game, tmp_path)["debt"] == "A favour owed"
    debt = next(h for h in game.state()[0].hooks if h.description.startswith("Debt: "))
    game("begin", "I pay what I owe")
    settle = {"name": "resolve_hook", "args": {"hook_id": debt.id, "reason": "paid in full"}}
    code, out = finish(game, PROSE, [settle, SUGGESTED])
    assert code == 0, out
    assert _screen(game, tmp_path)["debt"] == ""


# 3 and 4. The session's own commands.


def test_d031_session_tools_lists_the_turns_tools_before_the_prose(game: Game) -> None:
    game.started()
    game("begin", "I climb the broken stair")

    def names() -> list[str]:
        return [json.loads(line)["name"] for line in game("tools")[1].splitlines()]

    before = names()
    assert before[0] == "request_check" and "suggest_actions" in before
    assert len(before) == len(set(before))
    game("tool", "request_check", CLIMB)
    game("go")
    after = names()
    assert "grant_xp" in after and "suggest_actions" in after and "request_check" not in after


# 5. A field that belongs to another check is refused, not dropped.


@pytest.mark.parametrize(
    "extra",
    [{"vow": 1}, {"follows": 2}, {"asks": "Tam"}, {"grudge": 1}, {"job": "j1"}, {"study": "wolf"}],
)
def test_a_cast_refuses_what_only_a_check_can_do(extra: dict[str, Any]) -> None:
    args = {"skill": "x", "purpose": "open", "target": "a door", "stat": "agility", "challenge_tier": 1}
    said = refused(make(), "cast", **args, **extra)
    assert next(iter(extra)) in said and "request_check" in said
    empty = dict.fromkeys(extra)
    assert "request_check" not in refused(make(), "cast", **args, **empty)


def test_a_cast_with_a_vow_says_why_in_session_play(game: Game) -> None:
    game.started()
    game("begin", "I open the lock with a word")
    cast = {"skill": "x", "purpose": "open", "target": "a door", "stat": "agility", "challenge_tier": 1}
    _, out = game("tool", "cast", json.dumps({**cast, "vow": 1}))
    assert "vow" in out and "request_check" in out and "2 retries left" in out


# 6. The narrator sees a resting skill before it asks for one.


def test_the_narrators_sheet_names_resting_skills() -> None:
    sim = make()
    assert "resting_skills" not in state_view(sim.state, DATA)
    sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 1, "cooldown": 2})
    assert state_view(sim.state, DATA)["resting_skills"] == {"x": 2}


# 7. A place of the story that is no rift on the list.


def test_an_unlisted_rift_is_refused_with_the_way_on() -> None:
    said = refused(make(), "enter_rift", rift="nowhere_rift", reason="x")
    assert "there is no rift nowhere_rift" in said and "request_check" in said

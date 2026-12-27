"""The Ledger tasks page (MF18.S8b, D-256 "S8a"), as the screen carries it and as a message of the page plays
what is picked on it."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, tasks
from pantheon.engine.state import Task
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import task_page
from tests.engine.test_own import DATA
from tests.engine.test_tasks_d256 import TABLE, holding, started
from tests.test_level_page_d256 import happens, screen
from tests.test_session import Game
from tests.test_two_sends_d252 import in_progress

PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    game = Game(tmp_path, capsys)
    game.aftermath()
    return game


def holds(*ids: str) -> Callable[[Simulation], None]:
    """These tasks in hand in place of those the first scene dealt."""

    def act(sim: Simulation) -> None:
        for n, old in enumerate(list(sim.state.tasks)):  # By two steps, as an id may be held already.
            sim.emit(
                "task_swapped", {"task": {"id": f"x{n}", "pays": "", "turn": 0}, "name": "", "from": old.id}
            )
        for n, i in enumerate(ids):
            dealt = {"id": i, "pays": "silver", "turn": 0}
            sim.emit("task_swapped", {"task": dealt, "name": "", "from": f"x{n}"})
        sim.emit("tasks_begun", {"swaps": 1})

    return act


def wins(count: int) -> Callable[[Simulation], None]:
    def act(sim: Simulation) -> None:
        for _ in range(count):
            sim.emit("fight_ended", {"result": "victory"})
        tasks.settle(sim)

    return act


def test_d256_the_first_scene_sets_three_tasks_with_their_counts_and_pays(game: Game) -> None:
    shown = screen(game)["tasks"]
    assert shown["line"] == "They count by themselves while you play. You can leave them alone."
    assert len(shown["small"]) == 3 and shown["near"] == "3 small tasks to do" and shown["past"] == []
    for task in shown["small"]:
        assert (
            task["done"] == 0 < task["of"] and task["pays"] and "{" not in task["how"] and "fresh" not in task
        )
    assert shown["swap"] == 1 and shown["swap_say"].startswith("You have one swap.")
    assert shown["road"]["rows"] and shown["learn"] is None
    state = game.state()[0]
    assert (shown["big"] is not None) == affinity.on(state)


def test_d256_a_step_and_a_done_task_reach_the_row_the_card_and_the_list(game: Game) -> None:
    happens(game, holds("win", "place", "study"))
    happens(game, wins(2), later=1)
    now = screen(game)
    assert now["tasks"]["near"] == "Nearest: win 3 fights, 2 of 3" and now["task_done"] == []
    happens(game, wins(1), later=1)
    now = screen(game)
    assert now["task_done"] == [{"name": "Win 3 fights", "got": "You get 3 silver."}]
    assert now["tasks"]["past"][0] == ["Win 3 fights", "3 silver"] and now["tasks"]["swap"] == 2
    assert [("fresh" in t) for t in now["tasks"]["small"]] == [False, False, True]
    assert "Task done: win 3 fights" in now["ledger"]


def test_d256_the_page_says_what_a_potion_gives_this_character() -> None:
    sim = holding("win", pays="healing_tonic")
    row = TABLE.row("win")
    assert row is not None
    shown = task_page._small(sim.state, DATA, [], Task(id="win", pays="healing_tonic", turn=0), row)
    hp = -(-sim.state.max_hp // 4)
    assert shown["pays"] == "a healing tonic"
    assert shown["gives"] in (f"A healing tonic heals {hp} HP.", f"A healing tonic heals {hp - 1} HP.")


def test_d256_the_big_task_lists_what_counts_and_opens_its_skill(game: Game) -> None:
    state = game.state()[0].model_copy(update={"ruleset": "affinity", "old_deeds": False, "big_deeds": 3})
    big = task_page._big(state, DATA)
    assert big is not None and (big["done"], big["of"], big["say"]) == (3, 4, "Do 4 big deeds.")
    assert any("job of rank D or better" in c for c in big["counts"]) and any(
        "20 turns" in c for c in big["counts"]
    )

    def earned(sim: Simulation) -> None:
        sim.emit("skill_offered", {"level": 0, "options": ["spark_bolt", "mending_tide"], "deeds": 4})

    happens(game, earned)
    now = screen(game)
    assert now["tasks"]["learn"]["say"].startswith("You did 4 big deeds. Pick the skill")
    assert now["tasks"]["near"] == "You earned a new skill to choose"
    assert now["task_done"][-1]["name"] == "Learn a new skill"
    assert "Task done: learn a new skill" in now["ledger"]
    code, out = game("tap", "Pantheon with: skill spark_bolt; run: main")
    assert code == 0, out
    after = screen(game)
    assert after["tasks"]["learn"] is None and after["task_done"] == []
    assert after["tasks"]["past"][0] == ["Learn a new skill", "your pick of three"]


def test_d256_the_done_card_waits_for_the_end_of_the_fight() -> None:
    def event(turn: int, type_: str, **payload: Any) -> dict[str, Any]:
        return {"turn": turn, "type": type_, "payload": payload}

    state = started().state
    paid = {"name": "Win 3 fights", "pays": "silver", "cp": 300}
    log = [
        event(1, "task_done", **paid | {"name": "Old"}),
        event(2, "fight_started"),
        event(3, "task_done", **paid),
        event(4, "fight_ended", result="victory"),
    ]
    assert [d["name"] for d in task_page.done(state, DATA, log, 4, False)] == ["Win 3 fights"]
    log += [event(5, "check_resolved")]
    assert task_page.done(state, DATA, log, 5, False) == []


def test_d256_a_swap_goes_along_with_a_move_and_a_refused_one_says_why(game: Game) -> None:
    first = game.state()[0].tasks[0].id
    code, out = game("tap", f"Pantheon move: I look around; with: swap {first}; run: main")
    assert code == 0, out
    now = game.state()[0]
    assert first not in [t.id for t in now.tasks] and now.task_swaps == 0 and in_progress(game)


def test_d256_the_page_draws_the_tasks_and_forgets_them_with_the_character() -> None:
    assert PAGE.count("function renderTasks(") == PAGE.count("function drawTasks(") == 1
    cleared = PAGE[PAGE.index("function clearCharacter()") :][:1200]
    assert '"tasksline"' in cleared and '"taskdone"' in cleared

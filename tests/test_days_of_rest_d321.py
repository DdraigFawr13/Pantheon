"""MF22.S13 (D-321): a day of rest or away shows who came by and what is owed, or why it was quiet."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import day_away, trust
from pantheon.engine.state import GameState, apply_event
from pantheon.narrator import days, lengths
from pantheon.narrator.assemble import due_lines
from pantheon.narrator.loop import settle_turn
from pantheon.world.loader import World
from tests.engine.test_rest_skills_regions import assert_replays, call, turn
from tests.narrator.test_places_and_monsters_d260 import inside
from tests.test_finish_d160 import SUGGESTED, finish, turn_file
from tests.test_session import Game

REST = {"name": "advance_time", "args": {"span": "rest", "reason": "a night's sleep"}}
BED = "She lay down by the stove and slept until the light came."


def quest(state: GameState, n: int, shown: str, **more: Any) -> None:
    payload = {"id": n, "turn": 1, "description": shown, "due_condition": "later", **more}
    apply_event(state, "hook_registered", payload)


@pytest.fixture
def sim() -> Any:
    """Outside any rift, with no thread and nobody known."""
    sim = turn(inside())
    state = sim.state
    state.rift, state.moment = None, None
    state.hooks.clear()
    state.npcs.clear()
    return sim


def met(sim: Any, name: str, role: str = "clerk") -> str:
    call(sim, "introduce_npc", name=name, role=role, tier=1, disposition="neutral", why="met at the mill")
    return str(sim.state.npcs[-1].id)


def of(sim: Any) -> day_away.Day:
    day = day_away.of(sim.state, sim.rules.data)
    assert day is not None
    return day


def test_d321_a_day_brings_the_oldest_thread_nobody_has_told_and_a_person(sim: Any) -> None:
    quest(sim.state, 1, "Debt: A favour owed", source_choice="character creation")
    quest(sim.state, 2, "Owes a master 40 silver")
    met(sim, "Hob Marrin")
    day = of(sim)
    assert day.thread and day.thread.id == 1 and day.person and day.person.name == "Hob Marrin"
    told = days.words(day)
    assert "hook 1, “Debt: A favour owed”" in told and "Hob Marrin, clerk" in told
    assert lengths.LONG.words in told and "why the character goes on" in told


def test_d321_days_differ_bring_something_else_and_some_are_quiet(sim: Any) -> None:
    for n in range(1, 4):
        quest(sim.state, n, f"Thread number {n}")
    met(sim, "Hob Marrin")
    met(sim, "Ada Brill")
    seen = []
    for _ in day_away.SHAPES:
        day = of(sim)
        seen.append((day.thread and day.thread.id, day.person and day.person.name))
        day_away.begin(sim)
        call(sim, "advance_time", span="rest", reason="sleep")
        sim = turn(sim)
    threads, people = [t for t, _ in seen if t], [p for _, p in seen if p]
    assert threads == [1, 3, 2]  # The oldest, then the newest.
    assert seen.count((None, None)) == 1
    assert len(set(people[:2])) == 2
    assert sim.state.days_away == len(day_away.SHAPES)


def test_d321_what_is_due_soon_comes_on_a_quiet_day_too(sim: Any) -> None:
    quest(sim.state, 1, "An old debt")
    quest(sim.state, 2, "The boat leaves", deadline_day=sim.state.day + 2)
    sim.state.days_away = day_away.SHAPES.index("quiet")
    assert of(sim).thread is sim.state.hooks[1]
    sim.state.hooks[1].resolved = True
    assert of(sim).quiet and "why it was quiet" in days.words(of(sim))


def test_d321_never_names_what_the_character_does_not_know_or_who_cannot_come(sim: Any) -> None:
    quest(sim.state, 1, "A spy follows them", known="")
    quest(sim.state, 2, "The Keeper wakes", source_choice="beat:x")
    met(sim, "Hob Marrin")
    sim.state.npcs[0].gone = True
    assert of(sim).quiet
    sim.state.npcs[0].gone = False
    sim.state.npcs[0].region = "elsewhere"
    assert of(sim).quiet


@pytest.mark.parametrize("field", ["dead", "downed", "fall_waits"])
def test_d321_no_such_day_where_none_can_be_told(sim: Any, field: str) -> None:
    setattr(sim.state, field, True)
    assert day_away.of(sim.state, sim.rules.data) is None


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("advance_time", {"span": "rest", "reason": "sleep"}),
        ("advance_time", {"span": "days", "count": 2, "reason": "the road"}),
        ("apply_effect", {"kind": "heal", "source": "rest", "reason": "sleep"}),
    ],
)
def test_d321_every_way_to_rest_counts_once(sim: Any, tool: str, args: dict[str, Any]) -> None:
    quest(sim.state, 1, "An old debt")
    sim.state.wounds = 1
    sim = turn(sim)
    before = sim.state.days_away
    day_away.begin(sim)
    call(sim, tool, **args)
    assert sim.state.days_away == before + 1
    call(sim, "advance_time", span="day", reason="another")
    assert [p for t, p in sim.events if t == day_away.CAME_UP] == [{"keys": ["hook:1"]}]
    assert sim.state.days_away == before + 1 and sim.state.came_up == ["hook:1"]


def test_d321_climbing_out_of_a_rift_to_sleep_is_such_a_day() -> None:
    """One turn leaves the rift and sleeps, as the turn in `Stair` did that the owner asked about."""
    sim = turn(inside())
    quest(sim.state, 90, "Debt: A favour owed")
    data = sim.rules.data
    assert "out of the rift to sleep" in days.line(sim.state, data, "We should rest before going on")
    day_away.begin(sim)
    call(sim, "leave_rift", reason="up for the night")
    call(sim, "advance_time", span="rest", reason="sleep")
    assert sim.state.days_away == 1


def test_d321_an_hour_is_no_day(sim: Any) -> None:
    day_away.begin(sim)
    call(sim, "advance_time", span="hours", count=3, reason="a walk")
    assert sim.state.days_away == 0


def test_d321_what_runs_out_unseen_is_told_in_the_next_brief_once(sim: Any, world: World) -> None:
    quest(sim.state, 1, "Ada Brill, a letter-writer, is in Cinder Ford")
    day_away.begin(sim)
    sim.emit("hook_closed", {"hook_id": 1, "reason": "they moved on"})
    settle_turn(sim, "They slept.")
    assert any("Ada Brill" in x and "they have moved on" in x for x in due_lines(sim.state, world))
    after = turn(sim)
    day_away.begin(after)
    settle_turn(after, "Somebody spoke of it.")
    assert after.state.lapsed == []


def test_d321_what_runs_out_in_a_rift_waits_until_they_are_out(world: World) -> None:
    sim = inside()
    quest(sim.state, 90, "Ada Brill is in Cinder Ford")
    day_away.begin(sim)
    sim.emit("hook_closed", {"hook_id": 90, "reason": "they moved on"})
    settle_turn(sim, "")
    after = turn(sim)
    day_away.begin(after)
    assert not any("Ran out meanwhile" in x for x in due_lines(after.state, world))
    settle_turn(after, "")
    assert len(after.state.lapsed) == 1


def test_d321_somebody_named_in_a_scene_with_no_card_is_asked_for(sim: Any) -> None:
    here = [
        {"name": "Edric Pell", "role": "the registrar"},
        {"name": "Two guards", "role": "at the gate"},
        {"name": "the cook", "role": "busy"},
    ]
    sim.emit("moment_told", {"turn": sim.turn, "now": "Pell waits.", "here": here})
    later = {"turn": sim.turn + 1, "now": "Alone.", "here": []}
    sim.emit("moment_told", later)
    assert trust.unmet(sim.state, sim.rules.data) == ["Edric Pell"]
    met(sim, "Edric Pell", "registrar")
    assert trust.unmet(sim.state, sim.rules.data) == []


def test_d321_an_old_save_opens_with_nothing_lost() -> None:
    sim = inside()
    old = sim.state.model_dump()
    for field in ("days_away", "came_up", "lapsed", "strangers"):
        old.pop(field)
    assert GameState.model_validate(old) == sim.state
    assert_replays(sim)


@pytest.mark.parametrize(
    ("prose", "told"),
    [
        ("“You still owe that favour,” said the smith.", True),
        ("Hob sat down on the step.", True),
        ("She slept and went back down.", False),
    ],
)
def test_d321_told_in_finds_a_name_or_what_it_is_about(sim: Any, prose: str, told: bool) -> None:
    quest(sim.state, 1, "Debt: A favour owed")
    met(sim, "Hob Marrin")
    assert day_away.told_in(of(sim), prose) is told


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    game = Game(tmp_path, capsys)
    game.started()
    assert game.state()[0].rift is None
    return game


def test_d321_the_brief_says_what_a_day_of_rest_holds(game: Game) -> None:
    out = game("begin", "I sleep until morning")[1]
    assert "That day holds: hook 1" in " ".join(out.split())
    game("abandon")
    assert "That day holds" not in " ".join(game("begin", "I look at the door")[1].split())


def test_d321_finish_stops_once_when_the_scene_has_none_of_it(game: Game) -> None:
    game("begin", "I sleep until morning")
    turn_before = game.state()[1]
    code, out = finish(game, BED, [REST, SUGGESTED])
    assert code == 1 and "no try was used" in " ".join(out.split()), out
    assert game.state()[1] == turn_before and turn_file(game)["rejections"] == {}
    code, out = finish(game, BED, [REST, SUGGESTED])
    assert code == 0, out
    assert game.state()[0].days_away == 1


def test_d321_finish_says_what_the_day_held_when_the_brief_could_not_know(game: Game) -> None:
    game("begin", "I sit down by the stove")
    code, out = finish(game, BED, [REST, SUGGESTED])
    assert code == 1 and "A day passes in this scene" in " ".join(out.split()), out
    assert finish(game, BED, [REST, SUGGESTED])[0] == 0


def test_d321_a_scene_that_has_it_goes_straight_through(game: Game) -> None:
    game("begin", "I sleep until morning")
    day = day_away.of(game.state()[0], game_data())
    assert day is not None and day.thread is not None
    prose = f"{BED} “About {day.thread.shown.split(': ')[-1]},” said the smith, and sat down."
    code, out = finish(game, prose, [REST, SUGGESTED])
    assert code == 0, out


def game_data() -> Any:
    return inside().rules.data

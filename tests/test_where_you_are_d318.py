"""MF22.S10 (D-318): the page always says where the character is, from the game itself."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import whereabouts
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from tests.narrator.test_loop import ACTIONS, RULES, sworn_state
from tests.test_session import SUGGEST, Game
from tests.test_table_page import TABLE_PAGE

STAIR = "The Sunken Stair"
DATA = RULES.data


def call(state: GameState, turn: int, name: str, **args: Any) -> GameState:
    sim = Simulation(state, RngStreams.from_seed(turn), RULES, turn)
    result = apply_tool(sim, name, args)
    assert result.accepted, result.reason
    return sim.state


def says(state: GameState, turn: int, spot: str = "") -> GameState:
    return call(state, turn, "suggest_actions", actions=ACTIONS, **({"spot": spot} if spot else {}))


def refused(state: GameState, spot: str) -> str:
    sim = Simulation(state, RngStreams.from_seed(1), RULES, 9)
    result = apply_tool(sim, "suggest_actions", {"actions": ACTIONS, "spot": spot})
    assert not result.accepted
    return result.reason


def row(state: GameState) -> list[str]:
    return whereabouts.row(state, DATA)


@pytest.fixture
def state() -> GameState:
    return sworn_state()[0]


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


@pytest.fixture
def inside(state: GameState) -> GameState:
    state = call(state, 2, "travel_to", place="sunken_stair", reason="test")
    return call(state, 3, "enter_rift", rift="sunken_stair", reason="test")


def test_d318_eng_01_the_line_follows_through_floors_and_out_with_no_word_from_the_narrator(
    state: GameState,
) -> None:
    assert row(state) == ["The Ford Reaches"]
    state = call(state, 2, "travel_to", place="cinder_ford", reason="test")
    assert row(state) == ["Cinder Ford"]
    state = call(state, 3, "travel_to", place="sunken_stair", reason="test")
    assert row(state) == ["Outside the Sunken Stair"]
    state = call(state, 4, "enter_rift", rift="sunken_stair", reason="test")
    rift = DATA.rift_of("sunken_stair")
    assert rift is not None
    for at in rift.floors:
        assert row(state) == [STAIR, f"Floor {at.n}, {at.name}"]
        if at is not rift.floors[-1]:
            assert state.rift is not None
            state.rift.won = True
            state = call(state, 5 + 2 * at.n, "clear_floor", reason="test")
            state = says(state, 5 + 2 * at.n)  # A scene that names no spot changes nothing.
            state = call(state, 6 + 2 * at.n, "descend", reason="test")
    state = call(state, 30, "leave_rift", reason="test")
    assert row(state) == ["Outside the Sunken Stair"]


def test_d318_the_spot_is_kept_until_it_changes_or_the_character_leaves(inside: GameState) -> None:
    state = says(inside, 4, "the old sluice  gate.")
    assert row(state)[2:] == ["The old sluice gate"]
    state = says(state, 5)
    assert row(state)[2:] == ["The old sluice gate"]
    state = says(state, 6, "On the dry stairs")
    assert row(state)[2:] == ["On the dry stairs"]
    assert row(call(state, 7, "leave_rift", reason="test")) == ["Outside the Sunken Stair"]


@pytest.mark.parametrize(
    ("type_", "payload"),
    [
        ("arrived", {"region": "ford_reaches", "place": "cinder_ford"}),
        ("rift_entered", {"rift": "sunken_stair"}),
        ("rift_descended", {"floor": 2}),
        ("rift_left", {"rift": "sunken_stair"}),
        ("reckoning", {"count": 1, "region": "ford_reaches", "place": "cinder_ford"}),
    ],
)
def test_d318_every_way_to_another_place_or_floor_ends_the_spot(
    inside: GameState, type_: str, payload: dict[str, Any]
) -> None:
    inside.spot = "On the dry stairs"
    apply_event(inside, type_, payload)
    assert inside.spot == ""


def test_d318_a_spot_never_names_a_floor_the_character_has_not_reached(
    state: GameState, inside: GameState
) -> None:
    assert "has not reached" in refused(inside, "By the door to the Drowned Chapel")
    assert "no digits" in refused(inside, "Room 2")
    outside = call(state, 2, "travel_to", place="sunken_stair", reason="test")
    assert "has not reached" in refused(outside, "Above the Millrace")
    inside.rift_cleared["sunken_stair"] = {1: 0, 2: 0, 3: 0, 4: 0}
    assert whereabouts.row(says(inside, 9, "Near the Drowned Chapel"), DATA)[-1] == "Near the Drowned Chapel"


def test_d318_a_spot_that_says_the_floor_again_is_not_shown_twice(inside: GameState) -> None:
    assert row(says(inside, 4, "The Millrace")) == [STAIR, "Floor 1, The Millrace"]


def test_d318_the_narrator_reads_what_the_page_says(inside: GameState) -> None:
    assert "Floor 1, The Millrace. Give spot, the room." in whereabouts.lines(inside, DATA)[0]
    held = whereabouts.lines(says(inside, 4, "On the dry stairs"), DATA)[0]
    assert "On the dry stairs. Give spot again once that is wrong." in held


def test_d318_an_old_save_without_a_spot_still_has_its_line(inside: GameState) -> None:
    old = inside.model_dump(mode="json")
    del old["spot"]
    assert row(GameState.model_validate(old)) == [STAIR, "Floor 1, The Millrace"]


def test_d318_the_screen_carries_the_line(game: Game, tmp_path: Path) -> None:
    game.create()
    game.choose_start()
    game("begin")
    game.narrate("The Stair gave way. The dark took her.")
    code, out = game(
        "tool", "suggest_actions", json.dumps({**json.loads(SUGGEST), "spot": "The mill's cellar"})
    )
    assert code == 0, out
    assert game("commit")[0] == 0
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    where = json.loads(page.read_text(encoding="utf-8"))["where"]
    assert where == ["The Ford Reaches", "The mill's cellar"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_d318_the_page_puts_the_line_first_above_the_scene_and_an_old_screen_has_none() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("    if ((s.where || []).length) {")
    assert html.rindex('const story = $("story"); story.replaceChildren();', 0, start) > start - 80
    code = html[start : html.index('    if (s.downed) story.append(el("div", "notice"', start)]
    stage = """
const el = (tag, cls, text) => ({ cls, text: text || "", attrs: {}, setAttribute(k, v) { this.attrs[k] = v; },
  append(...k) { k.forEach((x) => { this.text += x.text ?? x; }); } });
const shown = (s) => { const kids = [], story = { append: (k) => kids.push(k) };
"""
    play = "return kids.map((k) => k.text); };\n" + (
        'console.log(JSON.stringify([shown({ where: ["A", "Floor 1, B", "C"] }), shown({})]));'
    )
    done = subprocess.run(["node", "-e", stage + code + play], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [["A · Floor 1, B · C"], []]

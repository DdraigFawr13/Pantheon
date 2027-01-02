"""MF22.S14 (D-321): people who fight beside the character, through the session and on the Table page."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tests.test_finish_d160 import SUGGESTED, finish
from tests.test_session import Game, _screen, _story, _with_tam
from tests.test_table_page import TABLE_PAGE

HOUND = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
MET = "Two shapes the colour of soot came round the landing, and Tam stepped up beside her."


@pytest.fixture
def fought(tmp_path: Path, capsys: Any) -> Game:
    """A fight with Tam in it, who is no companion."""
    game = Game(tmp_path, capsys)
    _with_tam(game)
    brings = {"foes": [HOUND, HOUND], "reason": "they come", "beside": [{"name": "Tam", "style": "shield"}]}
    assert "Tam fights beside you, so there is one more foe" in _story(
        game, "We go down the stair", MET, "start_fight", brings
    )
    return game


def test_eng_12_the_page_shows_an_ally_as_it_does_a_companion(fought: Game, tmp_path: Path) -> None:
    screen = _screen(fought, tmp_path)
    row = screen["fight"]["companion"]
    assert (row["name"], row["style"], row["hits_left"]) == ("Tam", "shield · in this fight", 6)
    assert [o["id"] for o in row["orders"]] == ["cover", "strike", "back"]
    assert "allies" not in screen["fight"]  # Rows of a second and a third, when there are any.
    assert fought.state()[0].companion is None and screen["offers"] == []
    code, out = fought("begin", "I hold the stair", "--companion", "strike")
    assert code == 0, out
    held = fought.state()[0].fight
    assert held is not None and held.ally is not None and held.ally.act == "strike"


def test_eng_12_an_order_for_somebody_who_is_not_there_is_refused(fought: Game) -> None:
    code, out = fought("begin", "I hold the stair", "--companion", "strike@2")
    assert code == 1 and "an order is for one of ['Tam']" in out


def test_eng_12_a_scene_that_forgets_an_ally_is_not_saved(fought: Game) -> None:
    """The stop costs no try: the same turn is finished once the scene names them."""
    turn = fought.state()[1]
    code, out = fought("begin", "I hold the stair")
    assert code == 0 and "Beside the character in this fight: Tam." in out
    guard = json.dumps({"move": "guard", "stat": "vigor"})
    assert fought("tool", "fight_move", guard)[0] == 0
    code, out = finish(
        fought, "<<CHECK>>\n\nShe held the stair, and the soot-coloured things circled.", [SUGGESTED]
    )
    assert code == 1 and "Tam fought beside the character this turn" in out and "no try was used" in out
    assert fought.state()[1] == turn
    code, out = finish(
        fought, "<<CHECK>>\n\nShe held the stair while Tam kept the nearest off her.", [SUGGESTED]
    )
    assert code == 0, out
    assert fought.state()[1] == turn + 1


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_eng_12_the_page_sends_an_order_for_each_by_their_place() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("  function ordersNow()")
    code = html[start : html.index("\n", html.index("const ordersSaid", start))]
    script = f"""
let order = {{ acts: {{ 1: "cover", 2: "strike" }}, version: "v1" }};
let screen = {{ version: "v1", fight: {{}} }};
{code}
const first = ordersSaid(); screen = {{ version: "v2", fight: {{}} }};
console.log(JSON.stringify([first, ordersSaid()]));
"""
    done = subprocess.run(
        ["node", "-"], input=script, capture_output=True, text=True, timeout=30, check=False
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["; companion: cover; companion: strike@2", ""]  # Gone with the screen.
    assert "(f.allies || [])" in html

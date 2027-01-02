"""MF22.S5 (D-312): in a fight its menu is the one place for moves, and a scene can offer to start one."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.preview import in_fight, modifier, stamp_odds
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Action
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.loop import NOBODY_STRUCK, OPENS_REFEREE_PROMPT, referee_prompt, turn_tools
from pantheon.narrator.notices import ODDS_MARK
from pantheon.storage.db import Database
from pantheon.ui.cli.phone import OPENS, shown_odds
from tests.conftest import WORLD
from tests.narrator.test_loop import RULES, sworn_state
from tests.test_session import FIGHT_SUGGEST, Game, _screen, _start_a_fight

assert WORLD.data is not None
DATA = WORLD.data
GO = "Go in after the eel with the dagger"
EEL = {"foes": [{"name": "Eel", "tier": 0, "threat": "standard", "creature": "eel"}], "reason": "it waits"}
MENU: dict[str, Any] = {
    "actions": [
        {"label": "Ask Benn about the eels"},
        {"label": GO, "violent": True, "opens_fight": True, "cost": "It is within reach of your legs"},
        {
            "label": "Creep past along the wall",
            "cost": "Cold water",
            "check": {"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "a bite"},
        },
    ]
}
SCENE = (
    "The eel lay across the steps. Wren could ask Benn <<ODDS 1>>, go in after it <<ODDS 2>>, "
    "or creep past <<ODDS 3>>."
)


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def fresh() -> Simulation:
    state, rng = sworn_state()
    return Simulation(state, RngStreams.from_state(rng), RULES, 2)


def foe_in_the_way(game: Game) -> None:
    game.aftermath()
    assert game("begin", "I look down the steps")[0] == 0
    assert game.narrate(SCENE)[0] == 0
    code, out = game("tool", "suggest_actions", json.dumps(MENU))
    assert code == 0, out
    code, out = game("commit")
    assert code == 0 and "go in after it (starts a fight)" in out, out


# In a fight ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "scene, left",
    [
        ("It came up. He could cut <<ODDS 1>>, or guard <<ODDS 2>>.", "It came up."),
        ("It came up.\n\nHe could cut <<ODDS 1>>.\n\n“Look out!”", "It came up.\n\n“Look out!”"),
        ("He could cut <<ODDS 1>>.", "He could cut ."),  # Nothing else to tell, so the words stay.
        ("It came up (its eyes were white).", "It came up (its eyes were white)."),
    ],
)
def test_d312_a_scene_in_a_fight_weighs_no_move(scene: str, left: str) -> None:
    assert in_fight(scene) == left


def test_d312_a_saved_scene_in_a_fight_shows_no_marks_and_the_menu_has_the_moves(
    game: Game, tmp_path: Path
) -> None:
    _start_a_fight(game, tmp_path)
    assert game("begin", "--option", "1")[0] == 0
    told = "Wren swung.\n\n<<CHECK>>\n\nThe hound reeled. She could strike <<ODDS 1>>, or guard <<ODDS 2>>."
    assert game.narrate(told)[0] == 0
    assert game("tool", "suggest_actions", FIGHT_SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    state, _ = game.state()
    assert state.fight is not None and state.odds_shown == []
    screen = _screen(game, tmp_path)
    assert "The hound reeled." in screen["prose"] and "could strike" not in " ".join(screen["prose"])
    assert screen["odds"] == [] and len(screen["options"]) == len(json.loads(FIGHT_SUGGEST)["actions"])
    # A scene from before says it still, in the save; the page leaves it out.
    with Database.open(game.db) as db:
        db.conn.execute(
            "update turn set narration = ? where turn = (select max(turn) from turn)",
            ("The hound reeled. She could strike (Vigor +3), or guard (no roll).",),
        )
        db.conn.commit()
    assert _screen(game, tmp_path)["prose"] == ["The hound reeled."]


@pytest.mark.parametrize("typed", [False, True])
def test_d312_a_move_rolls_with_the_menus_modifier_picked_or_typed(
    game: Game, tmp_path: Path, typed: bool
) -> None:
    _start_a_fight(game, tmp_path)
    option = _screen(game, tmp_path)["options"][0]
    state, _ = game.state()
    check = state.suggested[0].check
    assert check is not None
    shown = modifier(state, DATA, check)
    assert option["odds"].startswith(shown.sum) and shown.total is not None, option
    if typed:
        assert game("begin", "I swing at the hound as hard as I can")[0] == 0
        move = {k: check[k] for k in ("move", "target", "stat", "skill")}
        code, out = game("tool", "fight_move", json.dumps(move))
    else:
        code, out = game("begin", "--option", "1")
    found = re.search(r"Engine check: (\{.*\})", out)
    assert code == 0 and found, out
    assert json.loads(found[1])["modifier"] == shown.total


# Before one ------------------------------------------------------------------------------------------------


def test_d312_going_straight_at_a_foe_opens_the_fight_with_nothing_rolled(game: Game, tmp_path: Path) -> None:
    foe_in_the_way(game)
    row = next(r for r in _screen(game, tmp_path)["odds"] if r["label"] == GO)
    assert (row["n"], row["mark"], row["text"], row["parts"]) == (2, "starts a fight", OPENS, [])
    code, out = game("begin", "--option", "2")
    assert code == 0 and OPENS_REFEREE_PROMPT in out and "nothing rolls for it" not in out, out
    assert "request_check" not in out.split("Tools with the prose")[0].split("[Referee step")[1]
    code, out = game("tool", "start_fight", json.dumps(EEL))
    assert code == 0 and NOBODY_STRUCK.split("{")[0] in out, out
    code, out = game("tool", "fight_move", json.dumps({"move": "attack", "target": "f1", "stat": "vigor"}))
    assert code == 1 and "not available" in out  # The first move is the player's, from the menu.
    assert game.narrate("It turned on her.")[0] == 0
    assert game("tool", "suggest_actions", FIGHT_SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        turn = [e["type"] for e in db.events(tid) if e["turn"] == db.last_turn(tid)]
    assert "fight_started" in turn and "check_resolved" not in turn


def test_d312_the_word_is_kept(game: Game) -> None:
    foe_in_the_way(game)
    assert game("begin", "--option", "2")[0] == 0
    assert game.narrate("She went in.")[0] == 0
    _, out = game("tool", "suggest_actions", json.dumps(MENU))
    assert "which starts a fight: call start_fight first" in out


def test_d312_words_added_to_it_are_the_players_own_move(game: Game) -> None:
    foe_in_the_way(game)
    code, out = game("begin", f"{GO}, aiming for its eye")
    assert code == 0 and OPENS_REFEREE_PROMPT not in out


@pytest.mark.parametrize(
    "change, why",
    [
        ({"check": MENU["actions"][2]["check"]}, "no check or purpose"),
        ({"purpose": "other"}, "no check or purpose"),
    ],
)
def test_d312_it_takes_no_check(change: dict[str, Any], why: str) -> None:
    actions = [dict(a) for a in MENU["actions"]]
    actions[1] |= change
    result = apply_tool(fresh(), "suggest_actions", {"actions": actions})
    assert not result.accepted and why in str(result.reason)


def test_d312_it_is_for_a_scene_with_no_fight() -> None:
    sim = fresh()
    assert apply_tool(sim, "start_fight", EEL).accepted
    result = apply_tool(sim, "suggest_actions", MENU)
    assert not result.accepted and "no fight on" in str(result.reason)


def test_d312_the_mark_is_the_engines_and_every_reader_knows_it() -> None:
    sim = fresh()
    sim.state.suggested = [Action(label="Ask"), Action(label=GO, opens_fight=True)]
    text, shown, _ = stamp_odds("Ask <<ODDS 1>>, or go in (starts a fight) (<<ODDS 2>>).", sim.state, DATA)
    assert text == "Ask (no roll), or go in (starts a fight)." and shown == [1, 2]
    assert ODDS_MARK.findall(text) == ["(no roll)", "(starts a fight)"]
    sim.state.odds_shown = shown
    assert [r["text"] for r in shown_odds(text, sim.state, DATA)] == ["No roll needed", OPENS]
    assert turn_tools(sim.state, GO) == ("start_fight",)
    assert referee_prompt(sim.state, GO) == OPENS_REFEREE_PROMPT

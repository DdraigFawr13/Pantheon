"""The GM gets the confirmed exit and the unfinished job before writing prose."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.narrator.loop import scene_notes
from tests.engine.test_magic import force  # noqa: F401
from tests.engine.test_rest_skills_regions import call, turn
from tests.engine.test_settle import MARA, WOLF, fight, settle
from tests.test_session import Game, _start_a_fight


def test_eng04_retreat_after_a_surrender(force: Any) -> None:  # noqa: F811
    sim = fight(MARA, WOLF)
    sim.state.scene_need = "The ferryman is waiting for the cart."
    force(Outcome.TRIUMPH)
    settle(sim)
    notes = scene_notes(sim)
    assert "alive and out" in notes and "fight continues" in notes
    assert "escaped" not in notes
    sim = turn(sim)
    force(Outcome.FAILURE)
    call(sim, "fight_move", move="flee", stat="agility")
    assert sim.state.fight and "escaped" not in scene_notes(sim)
    sim = turn(sim)
    force(Outcome.SUCCESS)
    call(sim, "fight_move", move="flee", stat="agility")
    assert not sim.state.fight
    notes = scene_notes(sim)
    assert "escaped" in notes and sim.state.scene_need in notes
    assert "extra roll" in notes and "rest" in notes


def test_eng04_settlement_leaves_decisions_open(force: Any) -> None:  # noqa: F811
    sim = fight(MARA)
    force(Outcome.TRIUMPH)
    settle(sim)
    assert not sim.state.fight
    notes = scene_notes(sim)
    assert "alive and out" in notes and "accept terms" in notes
    assert "escaped" not in notes


def test_session_exit_before_prose(tmp_path: Path, capsys: pytest.CaptureFixture[str], force: Any) -> None:  # noqa: F811
    game = Game(tmp_path, capsys)
    _start_a_fight(game, tmp_path)
    assert game("begin", "I run back to the road.")[0] == 0
    force(Outcome.SUCCESS)
    code, out = game("tool", "fight_move", '{"move":"flee","stat":"agility"}')
    assert code == 0 and "escaped" in out and "extra roll" in " ".join(out.split())


def test_eng04_guard_has_a_purpose(force: Any) -> None:  # noqa: F811
    sim = fight(MARA)
    sim.state.scene_need = "Keep the slipway clear while Pell pushes off."
    force(Outcome.SUCCESS)
    call(sim, "fight_move", move="guard", stat="vigor")
    notes = scene_notes(sim)
    assert sim.state.scene_need in notes
    assert "what changed" in notes and "automatic success" in notes
    sim.state.scene_need = ""
    assert "slipway" not in scene_notes(sim)


def test_eng04_victory_does_not_commit_the_player(force: Any) -> None:  # noqa: F811
    sim = fight({**MARA, "threat": "minion"})
    force(Outcome.TRIUMPH)
    call(sim, "fight_move", move="attack", target="f1", stat="vigor")
    assert sim.state.fight is None
    assert "before another commitment" in scene_notes(sim)

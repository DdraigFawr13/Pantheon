"""`session choose skill decline`, played through the session to a saved state (D-232, MF10.S5)."""

from pathlib import Path
from typing import Any

from pantheon.storage.db import Database
from tests.test_session import Game


def test_eng02_a_rests_offer_is_turned_down_through_the_session(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        offer = {"level": 0, "options": ["spark_bolt", "mending_tide"], "taught": True, "rest": True}
        db.append_event(tid, db.last_turn(tid), "skill_offered", offer)
    held = game.state()[0].skills
    code, out = game("choose", "skill", "decline")
    assert code == 0 and "Skills turned down: " in out, out
    state, _ = game.state()
    assert state.skill_offers == state.rest_offers == [] and state.skills == held
    assert game("choose", "skill", "decline")[0] == 1  # Nothing is on offer any more.

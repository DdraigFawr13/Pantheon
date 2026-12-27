"""Big deeds (MF18.S5, D-256), as the page plays them: the fourth brings a skill that waits, and goes along
with a move."""

from pathlib import Path
from typing import Any

from pantheon.engine.rng import RngStreams
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from tests.engine.test_own import CANON
from tests.test_session import Game
from tests.test_two_sends_d252 import feed, in_progress


def test_d256_a_skill_for_big_deeds_waits_and_goes_along_with_a_move(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        for n in range(1, 5):
            sim.emit("big_deed", {"kind": "floor", "name": f"the Stair, floor {n}", "done": n, "of": 4})
        offer = ["spark_bolt", "mending_tide"]
        sim.emit("skill_offered", {"level": 0, "options": offer, "deeds": 4})
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    [group] = [g for g in feed(game)["choice_groups"] if g["kind"] == "skill"]
    assert group["title"] == "Your big deeds earned a new skill"
    assert group["waits"] and [o["id"] for o in group["options"]] == offer
    code, out = game("tap", f"Pantheon move: I look around; with: skill {offer[0]}; run: main")
    assert code == 0, out
    now = game.state()[0]
    assert now.skills[offer[0]] == 1 and not now.skill_offers and now.big_deeds == 0 and in_progress(game)

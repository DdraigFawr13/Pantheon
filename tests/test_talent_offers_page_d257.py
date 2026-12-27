"""More Talents and how they grow (MF18.S3b, D-257), as the page and the steps in this chat play them: both
choices wait beside the move, go along with one or alone, and a grown Talent reaches the sheet."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from tests.engine.test_own import CANON
from tests.test_finish_d160 import PROSE, SUGGESTED, finish
from tests.test_session import Game
from tests.test_two_sends_d252 import feed, in_progress

PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
SKILL = Path(".claude/skills/play/SKILL.md").read_text(encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def at_level(game: Game, level: int) -> None:
    """The talking turn after the opening, at this Level. What it brings is offered as the next step looks."""
    game.aftermath()
    reach(game, level)


def reach(game: Game, level: int) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        while sim.state.level < level:
            sim.emit("xp_gained", {"amount": sim.state.xp_bar, "kind": "test", "reason": "a test"})
            level_up(sim)
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def waiting(game: Game) -> dict[str, dict[str, Any]]:
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    return {g["kind"]: g for g in feed(game)["choice_groups"] if g.get("waits")}


def test_d257_a_talent_waits_and_goes_along_with_a_move(game: Game) -> None:
    at_level(game, 3)
    code, out = game("start")
    assert code == 0 and "session choose talent <id>" in out, out
    group = waiting(game)["talent"]
    assert len(group["options"]) == 3 and all(o["about"]["lead"] for o in group["options"])
    pick = group["options"][0]["id"]
    code, out = game("tap", f"Pantheon move: I look around; with: talent {pick}; run: main")
    assert code == 0, out
    assert [t.id for t in game.state()[0].talents][1:] == [pick] and in_progress(game)


def test_d257_both_picks_go_in_one_move_the_talent_first(game: Game) -> None:
    at_level(game, 4)
    groups = waiting(game)
    kinds = list(groups)
    assert kinds.index("talent") < kinds.index("talent_growth")
    way = next(o for o in groups["talent_growth"]["options"] if o.get("needs"))
    before, turn = feed(game)["version"], game.state()[1]
    code, out = game("tap", f"Pantheon with: talent {way['needs']}, talent_growth {way['id']}; run: main")
    assert code == 0, out
    now, held = feed(game), game.state()[0].talents[-1]
    assert (held.id, held.ways) == (way["needs"], [int(way["id"][-1])])
    assert game.state()[1] == turn and not in_progress(game) and now["version"] != before
    assert not {g["kind"] for g in now["choice_groups"]} & {"talent", "talent_growth"}
    card = next(t for t in now["talents"] if t["id"] == held.id)["about"]
    assert f"Grown: {way['about']['lead']}" in " ".join(card["does"])


def test_d257_a_growth_before_its_talent_is_refused_and_unlocks_the_page(game: Game) -> None:
    at_level(game, 4)
    way = next(o for o in waiting(game)["talent_growth"]["options"] if o.get("needs"))
    before = feed(game)["version"]
    assert game("tap", f"Pantheon with: talent_growth {way['id']}; run: main")[0] == 1
    assert "first" in feed(game)["note"] and feed(game)["version"] != before


def test_d257_a_game_past_the_levels_is_owed_one_after_the_other(game: Game) -> None:
    at_level(game, 9)
    for held in range(2, 5):
        pick = waiting(game)["talent"]["options"][0]["id"]
        assert game("tap", f"Pantheon with: talent {pick}; run: main")[0] == 0
        assert len(game.state()[0].talents) == held
    assert "talent" not in waiting(game)


def test_d257_the_page_and_the_play_skill_know_both_choices() -> None:
    for part in ('offer("talent")', 'offer("talent_growth")', "o.needs", "c.dataset.id"):
        assert part in PAGE, part
    for part in ("talent_growth <talent id>", "talent_says", "which_talent"):
        assert part in SKILL, part
    assert "--voice new" not in SKILL


def test_d257_the_turn_that_brings_a_level_brings_what_it_owes(game: Game) -> None:
    """Live play, 2026-12-27: the screen after the turn had the Level and its point, but no Talent offer, no
    word of the new prices and bars, and the old bar, until the next `session start`."""
    game.started()
    assert game("begin", "I look around")[0] == 0
    with Database.open(
        game.db
    ) as db:  # A game from before the new prices and bars (D-256), told after a fight.
        rows = db.conn.execute(
            "SELECT seq, payload_json FROM event WHERE type = 'character_created'"
        ).fetchall()
        for seq, payload in rows:
            old = {k: v for k, v in json.loads(payload).items() if k not in ("prices", "bars")}
            db.conn.execute("UPDATE event SET payload_json = ? WHERE seq = ?", (json.dumps(old), seq))
        db.conn.execute("DELETE FROM snapshot")
        db.conn.commit()
    reach(game, 4)
    assert game.state()[0].old_prices
    code, out = finish(game, PROSE, [SUGGESTED])
    assert code == 0, out
    state, shown = game.state()[0], feed(game)  # The page's own data: no other step has run.
    kinds = {g["kind"] for g in shown["choice_groups"]}
    assert state.level == 4 and {"talent", "talent_growth"} <= kinds
    assert not state.old_prices and not state.old_bars and state.xp_bar == xp_to_next(4)
    assert "The Ledger offers one more Talent" in out and "session choose talent <id>" in out
    version, saved = shown["version"], len(game.state()[0].talent_offers)
    assert game("start")[0] == 0  # Nothing is left for it to bring.
    assert (feed(game)["version"], len(game.state()[0].talent_offers)) == (version, saved)

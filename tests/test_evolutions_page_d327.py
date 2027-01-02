"""The Level 10 evolutions (MF23.S6, D-327), as the page and the steps in this chat play them: the two
picks from Level 8, the choice after the Trial, its stat, and the card on the Character page."""

from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.engine.rng import RngStreams
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from pantheon.ui.cli import evolution_cards
from pantheon.ui.cli.app import _player_choices
from tests.engine.test_evolutions_d327 import at
from tests.engine.test_own import CANON, awake
from tests.test_growth_page_d258 import PAGE, _awake_start
from tests.test_session import Game
from tests.test_two_sends_d252 import feed, in_progress

BLADE, WEAPON = "mana_blade", "conjure_weapon"


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def reached(
    game: Game, level: int, picks: tuple[str, ...] = (), skills: tuple[str, ...] = (BLADE, WEAPON)
) -> None:
    """The talking turn after the opening, at this level, with these skills used most and these picked."""
    game._start("awake_start", 3, lambda: _awake_start(game))
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        for n, skill in enumerate(skills):
            sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
            clean = {"skill": skill, "affinity": "arcane", "form": "strike", "clean": True}
            for _ in range(4 - n):
                sim.emit("skill_resolved", clean)
        sim.emit("level_up", {"level": level, "xp_spent": 0, "gains": {}, "free_points": 0})
        for place, skill in enumerate(picks, 1):
            sim.emit("evolution_picked", {"skill": skill, "place": place})
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def shown(game: Game, kind: str) -> dict[str, Any] | None:
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    return next((g for g in feed(game)["choice_groups"] if g["kind"] == kind), None)


def test_eng12_both_picks_are_taken_from_the_page_and_change_it_each_time(game: Game) -> None:
    reached(game, 8)
    code, out = game("start")
    assert code == 0 and "session choose evolution_pick" in out, out
    group = shown(game, "evolution_pick")
    assert group is not None and group["waits"] and not feed(game)["evolutions"]
    assert [o["id"] for o in group["options"]][:2] == [BLADE, WEAPON]
    before, turn = feed(game)["version"], game.state()[1]
    code, out = game("tap", f"Pantheon with: evolution_pick {BLADE}; run: main")
    assert code == 0, out
    first = feed(game)
    assert game.state()[1] == turn and not in_progress(game) and first["version"] != before
    assert first["evolutions"]["line"] == "Pick the second skill too."
    code, out = game("tap", f"Pantheon move: I look around; with: evolution_pick {WEAPON}; run: main")
    assert code == 0, out
    assert game.state()[0].evolution_picks == [BLADE, WEAPON] and in_progress(game)


def test_eng12_the_picked_skills_show_what_they_may_become_before_the_trial(game: Game) -> None:
    reached(game, 9, (BLADE, WEAPON))
    assert shown(game, "skill_evolution") is None
    page = feed(game)["evolutions"]
    assert len(page["rows"]) == 4 and "after the Level 10 Trial" in page["line"]
    assert all(r["about"]["lead"] for r in page["rows"])
    before = feed(game)["version"]
    assert game("tap", "Pantheon with: skill_evolution stealing_blade; run: main")[0] == 1
    assert feed(game)["note"] and feed(game)["version"] != before  # A refusal unlocks the page too.


def test_eng12_the_evolution_and_its_stat_are_chosen_from_the_page(game: Game) -> None:
    reached(game, 11, (BLADE, WEAPON))
    group = shown(game, "skill_evolution")
    assert group is not None and len(group["options"]) == 4
    before = feed(game)["version"]
    assert game("tap", "Pantheon with: skill_evolution weapon_eater; run: main")[0] == 0
    now = feed(game)
    assert now["version"] != before and not in_progress(game)
    assert [r["name"] for r in now["evolutions"]["rows"]] == ["Weapon-Eater"]
    stats = shown(game, "evolution_stat")
    assert stats is not None and len(stats["options"]) > 1
    stat = stats["options"][0]["id"]
    had = game.state()[0].stats[stat]
    assert game("tap", f"Pantheon with: evolution_stat {stat}; run: main")[0] == 0
    assert game.state()[0].stats[stat] == had + CANON.data.skill_evolutions.bonus  # type: ignore[union-attr]
    assert feed(game)["version"] != now["version"] and shown(game, "evolution_stat") is None
    held = [k["name"] for k in feed(game)["skill_list"] if "Weapon-Eater" in k["grown"]]
    assert held == ["Mana Blade", "Conjure Weapon"]


def test_eng12_the_terminal_asks_the_same_choices() -> None:
    sim = at(awake(BLADE, WEAPON), 11, **{BLADE: 3, WEAPON: 2})
    out = Console(record=True, width=200)
    _player_choices(sim, lambda _: "1", out)
    state = sim.state
    assert state.evolution_picks == [BLADE, WEAPON] and len(state.skill_evolutions) == 1
    assert state.skill_evolutions[0].stat is not None and not evolution_cards.groups(state, CANON.data)


def test_eng12_the_page_draws_what_the_engine_sends() -> None:
    for kind in evolution_cards.KINDS:
        assert f'"{kind}"' in PAGE, kind
    assert ".evolutions" in PAGE

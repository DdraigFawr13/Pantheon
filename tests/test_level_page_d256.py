"""The Ledger page a level opens (MF18.S6b, D-256 "S6a"): what went up, what waits, the gear and the road, as
the screen carries them and the steps in this chat take what is picked on it."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import gear, progression
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from pantheon.ui.cli import level_page
from tests.engine.test_gear_d230 import DATA, at
from tests.engine.test_own import CANON
from tests.test_session import Game
from tests.test_two_sends_d252 import feed, in_progress

PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def happens(game: Game, act: Callable[[Simulation], None], later: int = 0) -> None:
    """Something that the turn on the page brought (`later` 1: what came after its scene)."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + later)
        act(sim)
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def beats(levels: int) -> Callable[[Simulation], None]:
    def act(sim: Simulation) -> None:
        bars = sim.state.xp_bar - sim.state.xp
        bars += sum(xp_to_next(sim.state.level + n) for n in range(1, levels))
        progression.gain_xp(sim, bars, "foes", "brought down Old Tusk")

    return act


def screen(game: Game) -> dict[str, Any]:
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    return feed(game)


def test_d256_a_level_sends_its_page_with_every_number_from_what_to_what(game: Game) -> None:
    game.aftermath()
    before = game.state()[0]
    happens(game, beats(1))
    after, page = game.state()[0], screen(game)["level_page"]
    assert page["levels"] == [2] and page["line"].startswith("You brought down Old Tusk: +")
    rows = {name: (was, now) for name, was, now, _ in page["ups"]}
    assert rows["Max HP"] == (before.max_hp, after.max_hp)
    assert rows["Max mana"] == (before.max_mana, after.max_mana)
    assert rows["Max stamina"] == (before.max_stamina, after.max_stamina)
    raised = {s.capitalize(): (n, after.stats[s]) for s, n in before.stats.items() if n != after.stats[s]}
    assert raised and raised.items() <= rows.items() and len(rows) == 4 + len(raised)
    assert "still takes" in page["same"]
    assert page["kinds"] == ["point"]
    assert page["gear"][0] == "Better gear is on its way"


def test_d256_several_levels_in_one_turn_share_one_page(game: Game) -> None:
    game.aftermath()
    before = game.state()[0]
    happens(game, beats(5))
    page = screen(game)["level_page"]
    assert page["levels"] == [2, 3, 4, 5, 6] and page["line"].endswith("That is five levels at once.")
    assert page["ups"][0][1:3] == [before.max_hp, game.state()[0].max_hp]
    assert page["kinds"][:2] == ["talent", "talent_growth"]
    assert page["heads"]["talent"][0] == "Level 3: choose a feat"
    assert page["heads"]["talent_growth"][0] == "Level 6: one feat grows"


def test_d256_the_page_stays_while_a_choice_waits_and_goes_with_the_last(game: Game) -> None:
    game.aftermath()
    happens(game, beats(1), later=1)
    happens(game, lambda sim: None, later=1)
    assert screen(game)["level_page"]["ups"]
    points = game.state()[0].free_points
    move = f"Pantheon move: I look around; with: {', '.join(['point vigor'] * points)}; run: main"
    code, out = game("tap", move)
    assert code == 0 and in_progress(game), out
    assert game.state()[0].free_points == 0 and feed(game)["level_page"] is not None  # This turn's own level.
    happened = [{"type": "level_up", "turn": 1, "payload": {"level": 2}}]
    assert level_page.page(game.state()[0], DATA, happened, [], 2) is None


def test_d256_a_level_from_before_has_its_choices_and_no_numbers(game: Game) -> None:
    game.aftermath()
    happens(game, beats(2))
    state, groups = game.state()[0], screen(game)["choice_groups"]
    old = [{"type": "level_up", "turn": 1, "payload": {"level": n, "gains": {}}} for n in (2, 3)]
    page = level_page.page(state, DATA, old, groups, 5)
    assert page is not None and page["ups"] == [] and page["levels"] == [3] and "talent" in page["kinds"]


def test_d256_a_level_that_waited_for_a_fight_names_all_the_fight_paid() -> None:
    def event(turn: int, type_: str, **payload: Any) -> dict[str, Any]:
        return {"turn": turn, "type": type_, "payload": payload}

    def paid(turn: int, amount: int, reason: str) -> dict[str, Any]:
        return event(turn, "xp_gained", amount=amount, kind="foes", reason=reason)

    log = [
        paid(1, 7, "a talk"),
        event(2, "fight_started"),
        paid(3, 100, "brought down Ash Hound"),
        paid(4, 200, "settled Old Tusk"),
        event(4, "fight_ended"),
        event(4, "level_up", level=2),
    ]
    said = level_page._earned(log, log[-1:])
    assert said == "You brought down Ash Hound: +100 XP. You settled Old Tusk: +200 XP."


def test_d256_a_skill_is_on_the_page_only_for_a_class() -> None:
    state = at(3).state
    groups = [{"kind": "skill", "waits": True}, {"kind": "point", "waits": True}, {"kind": "path"}]
    state.ruleset = "affinity"
    assert level_page._open(state, groups) == ["point"]
    state.ruleset = "class"
    assert level_page._open(state, groups) == ["skill", "point"]


# The road, and when gear is due.


def road(level: int, *items: str, step: int | None = None) -> dict[int, str]:
    state = at(level, *items).state
    state.ruleset, state.class_id, state.gear_step = "affinity", None, step
    return dict(level_page.road(state, DATA))


def test_d256_the_road_of_the_first_ten_levels() -> None:
    assert road(3, "dagger", step=2) == {
        2: "Better gear",
        3: "A new feat",
        4: "A free point",
        5: "Better gear",
        6: "A feat grows",
        7: "A free point",
        8: "Better gear",
        9: "A new feat",
        10: "Your Ascension Trial",
    }


def test_d256_the_road_promises_no_gear_that_the_tier_does_not_have() -> None:
    best = (DATA.rewards.gear.weapons[1], DATA.rewards.gear.armour[1])  # type: ignore[union-attr]
    assert road(3, *best, step=3)[5] == road(3, *best, step=3)[8] == "A free point"
    one_left = road(3, best[0], DATA.rewards.gear.armour[0], step=3)  # type: ignore[union-attr]
    assert one_left[5] == "Better gear" and one_left[8] == "A free point"


def test_d256_a_trade_that_improves_gear_has_rare_parts_on_its_road() -> None:
    sim = at(5, "dagger")
    sim.state.profession, sim.state.gear_step = "smith", 4
    sim.state.gear_came = {2: "part", 4: "part"}
    rows = dict(level_page.road(sim.state, DATA))
    assert rows[2] == "A rare part for your trade"
    assert [n for n, said in rows.items() if "rare part" in said] == [2, 4, 6, 8, 10]
    assert gear.coming(sim.state, DATA) == ""
    sim.state.level = 6
    assert gear.coming(sim.state, DATA) == "part"


def test_d256_a_find_beside_rare_parts_keeps_its_three_levels() -> None:
    sim = at(5, "dagger")
    sim.state.profession, sim.state.gear_step = "leatherworker", 4
    assert not gear.due(sim.state, DATA)
    sim.state.level = 7
    assert gear.due(sim.state, DATA)


@pytest.mark.parametrize("found", [2, 3, 4])
def test_d256_gear_is_due_at_level_5_whenever_the_last_was_found(found: int) -> None:
    sim = at(found, "dagger")
    gear.find(sim, "x")
    assert sim.state.gear_step == found and not gear.due(sim.state, DATA)
    due = {}
    for level in range(found + 1, 6):
        sim.state.level = level
        due[level] = gear.due(sim.state, DATA)
    assert due.pop(5) and not any(due.values())


def test_d256_one_find_answers_for_every_level_so_far() -> None:
    sim = at(8, "dagger")
    gear.find(sim, "x")
    assert not gear.due(sim.state, DATA)


# The page.


def test_d256_the_page_opens_by_a_tap_alone_and_holds_up_nothing() -> None:
    calls = [line for line in PAGE.splitlines() if "openLedger" in line]
    assert (
        len(calls) == 4
    )  # The function, the card's button, the waiting line's, and the free point's own line.
    assert all("click" in line or "function" in line or "lpKinds" in line for line in calls)
    assert '<dialog id="ledgerpage"' in PAGE and "Do it with my next move" in PAGE

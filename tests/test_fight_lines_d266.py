"""MF20.S3 (D-266 (3) and (4)): a fight roll names every bonus in its line, and the fight page has a line
for a unique Talent whose chance is this very turn."""

import io
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.engine import tools
from pantheon.engine.checks import CheckResult, Outcome, signed
from pantheon.engine.preview import modifier
from pantheon.engine.timeline import Simulation
from pantheon.narrator.notices import NOTICE, check_notice
from pantheon.ui.cli.app import show_fight
from tests.engine.own.test_shadow import TWO
from tests.engine.test_magic import DATA, move, of
from tests.engine.test_own import facing
from tests.engine.test_promises import read
from tests.engine.unique.scene import scene
from tests.test_session import WORLD, Game, _affinity_fight
from tests.test_table_page import TABLE_PAGE
from tests.test_unique_page_d261 import screen

ROLLED = {"stat": "presence", "outcome": "failure", "chance": 41, "roll": 77, "modifier": 5, "needed": 13}


# Every bonus of a fight roll, by name -----------------------------------------------------------------------


def test_d266_nar04_a_fight_rolls_line_names_every_bonus() -> None:
    line = check_notice({**ROLLED, "bonus_steps": [["Really good offer", 2], ["Tam is wary", -1]]})
    named = "Really good offer +2, Tam is wary \u22121"
    assert line == f"***Presence check: 5 + 5 = 10, needed 13: failure ({named})***"
    assert NOTICE.fullmatch(line)


def test_d266_nar04_the_plan_stands_before_the_bonuses() -> None:
    plan = {"plan": "the rope", "without_plan": "hard", "plan_steps": 4}
    line = check_notice({**ROLLED, **plan, "bonus_steps": [["Dagger", 1]]})
    assert line.endswith("failure (Your plan: the rope +4, Dagger +1)***")


SETTLE = {"move": "settle", "target": "f1", "stat": "presence"}


@pytest.fixture(name="marked")
def _marked() -> Simulation:
    """A fight in which the first foe is easier to talk down; the dice are real."""
    sim = facing("x_inquisitor_mark_of_judgement", foes=TWO)
    with pytest.MonkeyPatch.context() as patch:
        sure = CheckResult(Outcome.SUCCESS, False, 0, False, 50, 10, False)
        patch.setattr(tools, "resolve_check", lambda rng, request: sure)
        read(sim, "x_inquisitor_mark_of_judgement")
    return sim


def test_d266_nar04_a_fight_move_names_its_choices_bonuses_in_the_same_steps(
    marked: Simulation,
) -> None:
    card = dict(modifier(marked.state, DATA, SETTLE).parts)
    (rolled,) = of(move(marked, **SETTLE)["events"], "check_resolved")
    names = {name for name, _ in rolled["bonuses"]}
    assert names and rolled["bonus_steps"] == [[name, n] for name, n in card.items() if name in names]
    assert all(f"{name} {signed(n)}" in check_notice(rolled) for name, n in rolled["bonus_steps"])


def test_d266_a_roll_outside_a_fight_keeps_its_short_line(marked: Simulation) -> None:
    """D-259: the choice's card has the names there."""
    ask = tools.RequestCheck.model_validate(
        {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "a truce"}
    )
    tools.roll_check(marked, ask, "settle", "f1")
    rolled = of(marked.events, "check_resolved")[-1]
    assert rolled["bonuses"] and "bonus_steps" not in rolled


# The line for a Talent whose chance is now ------------------------------------------------------------------

MEASURED = "It works if you don't attack this turn. After the first turn of a fight it can't."


@pytest.fixture(name="first_turn")
def _first_turn(tmp_path: Path, capsys: Any) -> Game:
    """The playtest's own case: a Talent of the first turn, and the fight page of Turn 1."""
    chosen = {
        "talent": "unique_measured_dust_flame1",
        "name": "Measured Dust",
        "rarity": "rare",
        "settled": True,
    }
    _affinity_fight(tmp_path, ("talent_chosen", {**chosen, "settled": True}))
    made = Game(tmp_path, capsys)
    made.db = tmp_path / "g.db"
    return made


def test_d266_game04_the_fight_page_says_that_the_talent_depends_on_this_turn(first_turn: Game) -> None:
    now = screen(first_turn)["fight"]["talent_now"]
    assert now["says"] == MEASURED and now["name"]


def test_d266_the_page_has_no_line_when_any_turn_will_do(tmp_path: Path, capsys: Any) -> None:
    _affinity_fight(tmp_path)
    made = Game(tmp_path, capsys)
    made.db = tmp_path / "g.db"
    assert "talent_now" not in screen(made)["fight"]


def test_d266_the_page_draws_the_line_above_the_foes() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    fight = html[html.index("function renderFight(") :]
    assert fight.index("f.talent_now.says") < fight.index("f.companion") < fight.index("f.foes")


def test_d266_a_terminal_fight_has_the_line_too() -> None:
    sim, out = scene("measured", "gust"), io.StringIO()
    show_fight(sim.state, WORLD, Console(file=out, width=200))
    assert f"Mine: {MEASURED}" in out.getvalue()

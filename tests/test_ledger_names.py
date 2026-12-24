"""Ledger lines name skills as the sheet does, never by their ids (owner's runs, 2026-12-15)."""

from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from rich.text import Text

from pantheon.config import load_config
from pantheon.engine.checks import Outcome
from pantheon.engine.state import STATS, Action, GameState, Injury
from pantheon.storage.db import Database
from pantheon.ui.cli.app import inspect_option, ledger_lines, sheet
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD
from tests.engine.test_magic import character, fight, force, move
from tests.engine.test_own import awake
from tests.engine.test_talents import given

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

assert WORLD.data is not None
DATA = WORLD.data
NAME = {s.id: s.name for s in DATA.skills}
TALENT = {t.id: t.name for t in DATA.talents.talents}


def _plain(events: list[tuple[str, dict[str, object]]]) -> str:
    return " | ".join(Text.from_markup(line).plain for line in ledger_lines(events, DATA))


def test_ledger_lines_name_skills_not_ids() -> None:
    sid = "y_quicken"
    text = _plain(
        [
            ("skill_gained", {"skill": sid, "rank": 1, "rarity": "common", "kit": "growth"}),
            ("trained", {"skill": sid, "days": 2}),
            ("discovery_declined", {"skill": sid}),
            ("skill_spent", {"skill": sid, "cost": 5, "pool": "mana"}),
        ]
    )
    assert NAME[sid] in text and sid not in text and "y quicken" not in text


@pytest.mark.parametrize("people", ["humans", "saltborn", "stonekin"])
def test_d194_a_rite_line_keeps_its_plain_words(people: str, tmp_path: Path) -> None:
    """The page's names pass left "a rift-touched stone" as "a rift-touched Stone"."""
    rite = next(p.rite for p in DATA.peoples if p.id == people)
    event = ("affinity_values_set", {"people": people, "awake": {"tide": 20, "stone": 12}})
    with Database.open(tmp_path / "g.db") as db:
        page = Session(db, tmp_path / "g.db", WORLD, load_config(tmp_path / "none.toml"), Console())
        assert page.pretty(_plain([event])) == f"{rite} The Ledger reads: Water 20, Stone 12."


def test_ledger_lines_name_elements_as_the_sheet_does() -> None:
    raised = _plain([("affinity_raised", {"affinity": "tide", "rank": 2})])
    lent = _plain([("element_lent", {"element": "tide"})])
    assert "water rank 2" in raised and lent.endswith("is water")


@pytest.mark.parametrize(
    ("talent", "skill", "kind", "said"),
    [
        ("warding_hand", "deep_chill", "attack", "Your Talent blocks 10%"),
        ("hunters_read", "stoop", "attack", "Your Talent: +5 against Cave Bear this fight"),
        ("kind_hands", "mending_tide", "cast", "Your Talent blocks 10%"),
        ("watchful_step", "wind_catch", "flee", "Your Talent: +5 against Cave Bear this fight"),
    ],
)
def test_a_talent_that_adds_a_form_has_its_own_ledger_line(
    talent: str, skill: str, kind: str, said: str, force: Any
) -> None:
    """The line read a skill the event never had, so the turn was saved and its page could not be drawn."""
    sim = given(awake(skill), talent, TALENT[talent])
    force(Outcome.SUCCESS)
    fight(sim, "heavy", foes=({"name": "Cave Bear", "tier": 1, "threat": "elite", "person": True},))
    if kind == "cast":  # A Mend needs a wound.
        sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "foe", "reason": "Cave Bear"})
    assert said in _plain(move(sim, move=kind, target="f1", skill=skill)["events"])


def test_watchful_step_reads_the_first_foe_when_the_move_names_none(force: Any) -> None:
    """A Move is aimed at nobody, so its added Sense did nothing unless a foe was named (D-202)."""
    sim = given(awake("wind_catch"), "watchful_step", TALENT["watchful_step"])
    force(Outcome.SUCCESS)
    bear = {"name": "Cave Bear", "tier": 1, "threat": "elite", "person": True}
    fight(sim, "heavy", foes=(bear, {**bear, "name": "Grey Wolf"}))
    done = _plain(move(sim, move="flee", skill="wind_catch")["events"])
    assert "Your Talent: +5 against Cave Bear this fight" in done


def test_a_sense_names_its_foe_and_an_older_event_does_not_show_an_id(force: Any) -> None:
    sim = fight(
        character("quiet_word"),
        "strike",
        foes=({"name": "Cave Bear", "tier": 1, "threat": "elite", "person": True},),
    )
    force(Outcome.SUCCESS)
    done = _plain(move(sim, move="cast", target="f1", skill="quiet_word")["events"])
    assert f"{NAME['quiet_word']}: +5 against Cave Bear this fight" in done
    old = {"form": "sense", "skill": "quiet_word", "size": "common", "foe": "f1", "sense_bonus": 5}
    assert _plain([("form_applied", old)]) == f"{NAME['quiet_word']}: +5 against the foe this fight"


@pytest.mark.parametrize("source", ["blood_price", "surge", "overdrive"])
def test_hp_paid_for_a_skill_names_the_skill(source: str) -> None:
    paid = {"kind": "damage", "amount": 5, "source": source, "reason": "y_quicken"}
    assert _plain([("effect_applied", paid)]) == f"-5 HP ({NAME['y_quicken']})"


def test_an_injury_from_overspending_names_the_skill() -> None:
    hurt = {"stat": "", "skill": "y_quicken", "amount": 1, "reason": "overspending y_quicken"}
    name = NAME["y_quicken"]
    assert _plain([("injury_gained", hurt)]) == f"Injury: {name} -1 rank (overspending {name})"
    state = GameState(
        name="Edda", stats=dict.fromkeys(STATS, 20), injuries=[Injury(stat="", skill="y_quicken", amount=1)]
    )
    text = str(sheet(state, WORLD).renderable)
    assert f"Injuries: {name} -1 rank" in text


def test_an_option_names_its_skill() -> None:
    state = GameState(stats=dict.fromkeys(STATS, 20), skills={"y_quicken": 1})
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "skill": "y_quicken"}
    state.suggested = [Action(label="Hurry", check=check)]
    text = inspect_option(state, WORLD, "1")
    assert f"Agility 20 + {NAME['y_quicken']}" in text and "y_quicken" not in text

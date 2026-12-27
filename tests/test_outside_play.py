"""The script of MF14.S2a (D-242): a plan's bonus and what spells would cost outside fights, on real saves."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState
from tests.engine.test_story_tools import DATA

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
NOW, BEFORE = (2026, 12, 171), (2026, 12, 164)
SPELL = "open_a_portal"  # 10 mana.


@pytest.fixture
def play(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("outside_play")


def somebody(**more: Any) -> GameState:
    stats = {"vigor": 55, "agility": 18, "intellect": 20, "resolve": 18, "presence": 18}
    return GameState(**{"stats": stats, "level": 5, "skills": {SPELL: 1}, "awakened": True, **more})


def check(turn: int, **more: Any) -> tuple[int, str, dict[str, Any]]:
    terms = {"check_id": f"c{turn}", "stat": "vigor", "stat_value": 55, "skill": None, "skill_rank": 0}
    terms |= {"difficulty": "routine", "challenge_tier": 1, "approach": "other", "stakes": "time"}
    terms |= {"tier_gap": 0, "chance": 64, "roll": 80, "outcome": "failure", "complication": False}
    return turn, "check_resolved", terms | {"automatic": False, "overcome_applied": False} | more


def test_a_plan_never_lifts_past_the_most_and_never_lowers(play: Any) -> None:
    rule = play.up_to(10, 85)
    assert [rule(c) for c in (20, 60, 75, 80, 85, 92)] == [30, 70, 85, 85, 85, 92]
    assert play.exact([60])[Outcome.FAILURE] == 30 and play.exact([85])[Outcome.FAILURE] == 5
    assert play.exact([90])[Outcome.FAILURE] == 0


def test_an_old_save_gets_todays_edge_and_fixed_terms_are_left_out(play: Any) -> None:
    events = [check(1), check(2, plan="the rope", without_plan="hard"), check(3, challenge_tier=0)]
    events += [check(4), (4, "vow_left", {})]
    with_state = play.rolls_of("a", BEFORE, events[:3], somebody())
    assert [(r.turn, r.chance, r.planned) for r in with_state] == [(1, 70, False), (2, 70, True)]
    assert [r.chance for r in play.rolls_of("a", NOW, events[:1], somebody())] == [64]
    assert play.rolls_of("a", NOW, events[3:4], somebody())  # The same roll counts with no vow beside it.
    assert not play.rolls_of("a", NOW, events[3:], somebody())


def test_a_named_spell_is_charged_once_and_refused_when_too_dear(play: Any) -> None:
    paid = {"skill": SPELL, "pool": "mana", "cost": 10, "cooldown": 0}
    events = [check(1, skill=SPELL), (2, "skill_spent", paid), check(2, skill=SPELL), check(3)]
    whole = somebody().max_mana

    def left(charge: str, unrolled: dict[int, list[str]], **more: Any) -> Any:
        bar = play.mana_of(DATA, events, unrolled, charge, somebody(**more))
        return bar.casts, bar.lowest_at[1], bar.short

    assert left("no", {}) == (0, whole - 10, [])
    assert left("named", {}) == (1, whole - 20, [])
    assert left("named", {3: [SPELL]}) == (2, whole - 30, [])
    assert left("every", {}) == (2, whole - 30, [])
    assert left("named", {3: [SPELL]}, mana_spent=whole - 21) == (1, 1, [3])


def test_mana_comes_back_to_a_bar_the_save_had_full(play: Any) -> None:
    """The save wrote down 0, since nothing was missing there."""
    short = (2, "short_rested", {"hp": 0, "mana": 0, "stamina": 0, "reason": "a sit down"})
    bar = play.mana_of(DATA, [check(1, skill=SPELL), short], {}, "named", somebody())
    assert (bar.casts, bar.refills) == (1, 1)


def test_a_save_that_does_not_replay_is_told(play: Any) -> None:
    assert play.misread(DATA, [check(1)]) == []
    assert play.misread(DATA, [check(1, outcome="success")]) == ["turn 1: 64 and 80 gave success"]

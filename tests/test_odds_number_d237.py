"""The modifier beside every choice (D-259), and a roll's result below the scene outside fights (D-237)."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import tools
from pantheon.engine.checks import MINUS, ODDS_BANDS, CheckOdds, Outcome
from pantheon.engine.own import AGAIN, TWICE
from pantheon.engine.preview import stamp_odds
from pantheon.engine.state import Action
from pantheon.narrator.notices import NOTICE, ODDS_MARK, check_notice
from pantheon.ui.cli import glossary
from pantheon.ui.cli.phone import roll_moment, shown_odds
from pantheon.ui.novel import prose
from tests.engine.test_odds_reasons import PLAIN
from tests.engine.test_rest_skills_regions import DATA, make
from tests.engine.test_second_rolls import ATTACK, Gives, move, of, ready

HARD = {
    "check_id": "c1",
    "stat": "vigor",
    "difficulty": "hard",
    "chance": 45,
    "roll": 50,
    "modifier": 5,
    "needed": 17,
    "outcome": "success_at_cost",
}


# The modifier ----------------------------------------------------------------------------------------------


def test_d259_what_the_tier_settles_has_no_number() -> None:
    assert CheckOdds(Outcome.SUCCESS, 2, False, None).words == "no roll"
    assert CheckOdds(Outcome.TRIUMPH, 0, False, None).words == "no roll"
    assert CheckOdds(Outcome.FAILURE, -2, False, None).words == "far beyond you"


def test_d259_the_scene_its_card_and_the_line_after_the_roll_say_the_same() -> None:
    sim = make()
    odds = tools.check_preview(sim.state, DATA, PLAIN)
    sim.state.suggested = [Action(label="Try it", check=PLAIN)]
    text, sim.state.odds_shown, _ = stamp_odds("He could try <<ODDS 1>>.", sim.state, DATA)
    mark = f"{str(PLAIN['stat']).capitalize()} {odds.words}"
    assert text == f"He could try ({mark})."
    assert [(row["mark"], row["sum"]) for row in shown_odds(text, sim.state, DATA)] == [(mark, mark)]
    assert tools.apply_tool(sim, "request_check", PLAIN).accepted
    [rolled] = of(sim.events, "check_resolved")
    assert odds.modifier is not None and rolled["modifier"] == odds.modifier
    said = f"{'+' if odds.modifier >= 0 else MINUS} {abs(odds.modifier)} = "
    assert said in check_notice(rolled) and f"needed {odds.needed}: " in check_notice(rolled)


@pytest.mark.parametrize("kind", [TWICE, AGAIN])
@pytest.mark.parametrize("first", [Outcome.SUCCESS, Outcome.FAILURE])
def test_d259_a_second_roll_changes_no_number_before_or_after(
    monkeypatch: pytest.MonkeyPatch, kind: str, first: Outcome
) -> None:
    sim, _ = ready(monkeypatch, Gives(kind), first, Outcome.SUCCESS)
    before = tools.check_preview(sim.state, sim.rules.data, dict(ATTACK))
    [check] = of(move(sim, **ATTACK)["events"], "check_resolved")
    assert "second_adds" not in check and before.modifier is not None


def test_d259_the_word_roll_says_how_the_sum_works() -> None:
    told = " ".join(glossary.WORDS["roll"][1](make().state, DATA))
    assert "a die with 20 sides" in told and "adds your modifier" in told
    assert "6 more than that, or a 20 on the die, is a Triumph" in told and "1 or 2 too few" in told
    assert "in 100" not in told and "odds" not in told


def test_d259_the_word_roll_tells_of_a_second_roll_to_who_has_one(monkeypatch: pytest.MonkeyPatch) -> None:
    sim, _ = ready(monkeypatch, Gives(AGAIN), Outcome.SUCCESS)
    assert "second roll" in glossary.WORDS["roll"][1](sim.state, sim.rules.data)[-1]
    assert "second roll" not in " ".join(glossary.WORDS["roll"][1](make().state, DATA))


# The novel and the page still find the marks ----------------------------------------------------------------


@pytest.mark.parametrize("odds", [word for _, word in ODDS_BANDS] + [f"{word} 45%" for _, word in ODDS_BANDS])
def test_d237_the_novel_cuts_the_odds_with_and_without_the_number(odds: str) -> None:
    assert ODDS_MARK.findall(f"He could run (Vigor {odds}).") == [f"(Vigor {odds})"]
    assert prose(f"The rope was wet. He could run (Vigor {odds}). Rain fell.") == [
        "The rope was wet. Rain fell."
    ]
    assert NOTICE.fullmatch(check_notice({"stat": "vigor", "outcome": "success", "chance": 45}))


# Where the result stands ------------------------------------------------------------------------------------

STARTED: tuple[str, dict[str, Any]] = ("fight_started", {"foes": []})
ENDED: tuple[str, dict[str, Any]] = ("fight_ended", {"result": "story"})
ROLL: tuple[str, dict[str, Any]] = ("check_resolved", HARD)


@pytest.mark.parametrize(
    ("events", "fight_on", "in_fight"),
    [
        ([ROLL], False, False),
        ([ROLL], True, True),
        ([ROLL, STARTED], True, False),  # The roll that starts a fight was made outside one.
        ([STARTED, ROLL], True, True),
        ([ROLL, ENDED], False, True),
        ([ENDED, ROLL], False, False),
        ([ENDED, ROLL, STARTED], True, False),
    ],
)
def test_d237_a_roll_knows_whether_it_was_made_in_a_fight(
    events: list[tuple[str, dict[str, Any]]], fight_on: bool, in_fight: bool
) -> None:
    moment = roll_moment(events, fight_on)
    assert moment is not None
    told = "You rolled 11, plus your 5 = 16. You needed 17."
    assert (moment["chance"], moment["in_fight"]) == (told, in_fight)


@pytest.mark.parametrize("mark", ["Vigor +3", "Vigor \u22122", "Vigor +11", "Vigor far beyond you"])
def test_d259_the_novel_cuts_the_modifier_too(mark: str) -> None:
    assert ODDS_MARK.findall(f"He could run ({mark}).") == [f"({mark})"]
    assert prose(f"The rope was wet. He could run ({mark}). Rain fell.") == ["The rope was wet. Rain fell."]
    assert NOTICE.fullmatch(check_notice(HARD)) and NOTICE.fullmatch(check_notice({**HARD, "modifier": -2}))


def test_d259_a_roll_from_before_the_rule_has_no_result_card() -> None:
    old = {k: v for k, v in HARD.items() if k not in ("modifier", "needed")}
    assert roll_moment([("check_resolved", old)], False) is None

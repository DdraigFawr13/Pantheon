"""D-237 (MF12.S3): the number beside every odds word, and a roll's result below the scene outside fights."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import tools
from pantheon.engine.checks import (
    ODDS_BANDS,
    CheckOdds,
    Outcome,
    odds_words,
    outcome_for,
    second_roll,
    shown_chance,
)
from pantheon.engine.own import AGAIN, TWICE
from pantheon.engine.preview import preview_text, stamp_odds
from pantheon.engine.state import Action
from pantheon.narrator.notices import NOTICE, ODDS_MARK, check_notice
from pantheon.ui.cli import glossary
from pantheon.ui.cli.phone import roll_moment, shown_odds
from pantheon.ui.novel import prose
from tests.engine.test_odds_reasons import PLAIN
from tests.engine.test_rest_skills_regions import DATA, make
from tests.engine.test_second_rolls import ATTACK, Gives, move, of, ready

HARD = {"check_id": "c1", "stat": "vigor", "difficulty": "hard", "chance": 45, "outcome": "success_at_cost"}


# The number -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("chance", "said"),
    [
        (130, "certain 100%"),
        (95, "certain 95%"),
        (59, "fair 59%"),
        (45, "possible 45%"),
        (-20, "unlikely 5%"),
    ],
)
def test_d237_the_number_follows_the_word(chance: int, said: str) -> None:
    assert CheckOdds(None, 0, False, chance).words == odds_words(shown_chance(chance)) == said


def test_d237_odds_the_tier_settles_have_no_number() -> None:
    assert CheckOdds(Outcome.SUCCESS, 2, False, None).words == "certain"
    assert CheckOdds(Outcome.TRIUMPH, 0, False, None).words == "certain"
    assert CheckOdds(Outcome.FAILURE, -2, False, None).words == "no chance"


def test_d237_the_card_the_scene_and_the_line_after_the_roll_say_the_same() -> None:
    sim = make()
    odds = tools.check_preview(sim.state, DATA, PLAIN)
    assert odds.words.endswith(f" {odds.shown}%")
    assert odds.words in preview_text(sim.state, DATA, PLAIN)
    sim.state.suggested = [Action(label="Try it", check=PLAIN)]
    text, sim.state.odds_shown, _ = stamp_odds("He could try <<ODDS 1>>.", sim.state, DATA)
    mark = f"{str(PLAIN['stat']).capitalize()} {odds.words}"
    assert text == f"He could try ({mark})."
    assert [(row["mark"], odds.words in row["text"]) for row in shown_odds(text, sim.state, DATA)] == [
        (mark, True)
    ]
    rolled = {"stat": PLAIN["stat"], "outcome": "success", "chance": odds.chance}
    assert f"check: {odds.words}, success" in check_notice(rolled)


@pytest.mark.parametrize("kind", [TWICE, AGAIN])
@pytest.mark.parametrize("first", [Outcome.SUCCESS, Outcome.FAILURE])
def test_d237_a_second_roll_counts_after_the_roll_as_it_did_before(
    monkeypatch: pytest.MonkeyPatch, kind: str, first: Outcome
) -> None:
    sim, _ = ready(monkeypatch, Gives(kind), first, Outcome.SUCCESS)
    before = tools.check_preview(sim.state, sim.rules.data, dict(ATTACK))
    assert before.more > 0
    [check] = of(move(sim, **ATTACK)["events"], "check_resolved")
    monkeypatch.undo()
    # The dice are rigged here, so the raw chance is the test's own: what the second roll adds is the game's.
    assert check["second_adds"] == before.more
    said = check_notice(check | {"chance": before.chance})
    assert f"check: {before.words}, " in said


def test_d237_the_word_roll_is_right_about_a_success_at_a_cost() -> None:
    """The most a Success at a cost adds to the number, over every chance, with one roll and with two."""

    def cost(chance: int, kind: str) -> float:
        first = [outcome_for(chance, roll) for roll in range(1, 101)]
        p = {o: first.count(o) / 100 for o in Outcome}
        clean = p[Outcome.SUCCESS] + p[Outcome.TRIUMPH]
        at_cost, fail = p[Outcome.SUCCESS_AT_COST], p[Outcome.FAILURE]
        if not kind:
            return at_cost
        assert abs(100 * clean + second_roll(chance, kind == TWICE) - 100 * (clean + (
            (1 - clean) * clean if kind == TWICE else fail * clean))) < 1 + 1e-9  # fmt: skip
        return at_cost**2 + 2 * at_cost * fail if kind == TWICE else at_cost + fail * at_cost

    most = {kind: max(cost(c, kind) for c in range(-30, 131)) for kind in ("", TWICE, AGAIN)}
    assert round(100 * most[""]) == 10
    assert 18 < 100 * max(most[TWICE], most[AGAIN]) <= 19
    sim = make()
    told = glossary.WORDS["roll"][1](sim.state, DATA)
    assert "out of 100" in told[-1] and "Up to 10 more in 100" in told[-1]


def test_d237_the_word_roll_counts_a_skill_that_rolls_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    sim, _ = ready(monkeypatch, Gives(AGAIN), Outcome.SUCCESS)
    assert "up to 19 more in 100" in glossary.WORDS["roll"][1](sim.state, sim.rules.data)[-1]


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
    assert (moment["chance"], moment["in_fight"]) == ("possible 45%", in_fight)


def test_d237_the_result_card_counts_the_second_roll_too() -> None:
    moment = roll_moment([("check_resolved", {**HARD, "second_adds": 14})], False)
    assert moment is not None
    assert moment["chance"] == "fair 59%"

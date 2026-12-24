"""The cards of the twelve Rares of MF7.S9 (D-216, `ui/cli/adapted_cards_s9.py`), and of the choices they
bring to a fight. The rules themselves are played in `tests/engine/test_adapted_s9.py`."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.own import adapted_s9 as s9
from pantheon.ui.cli import cards, skill_cards
from pantheon.ui.cli.adapted_cards_s9 import WRITTEN
from tests.engine.own.test_shadow import the
from tests.engine.test_adapted_s8 import PAIR, THREE, TOUGH, cast, tough
from tests.engine.test_magic import DATA, force
from tests.engine.test_own import attack, awake
from tests.test_adapted_cards_s8 import choice, says
from tests.test_effects import armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT = Outcome.SUCCESS
UNSAID = {"no_hit", "quick"}
ELITE = {**TOUGH, "threat": "elite"}


def test_every_rule_of_the_slice_has_its_words() -> None:
    assert set(WRITTEN) == set(s9.RULES) <= set(skill_cards.whole_cards())


@pytest.mark.parametrize("skill", sorted(s9.RULES))
def test_the_words_read_their_numbers_from_the_rule(skill: str) -> None:
    """Every number of a rule is in its words: changed in the data, the card changes."""
    sim = awake(skill)
    row = next(e for e in DATA.effects if e.id == f"own_mf7_{skill}")
    for key, n in row.params.items():
        if not isinstance(n, int) or key in UNSAID:
            continue
        other = row.model_copy(update={"params": {**row.params, key: n + 40}})
        data = DATA.model_copy(update={"effects": [other if e is row else e for e in DATA.effects]})
        now = skill_cards.skill_card(sim.state, data, skill)
        assert now is not None and cards.as_text(now).replace("\u00a0", " ") != says(sim, skill), key


def test_no_card_says_that_what_can_be_done_outside_a_fight_can_not() -> None:
    for row in (s for s in DATA.skills if s.id in s9.RULES):
        assert ("No use outside" in row.fx) == ("Outside a fight" not in says(awake(row.id), row.id)), row.id


def test_whom_a_foe_attacks_is_named_before_and_after_the_roll(force: Any) -> None:
    sim = tough("pull_the_strings", foes=PAIR)
    the(sim).foes[1].name = "Wolf"
    the(sim).foes[0].conditions["bleeding"] = 5
    before = choice(sim, "attack", "pull_the_strings")
    assert "It attacks itself: Brute loses 2 hits" in before
    assert "It attacks Wolf:" in before and "Wolf loses 2 hits" in before and "It falls:" in before
    force(HIT)
    attack(sim, "pull_the_strings")
    after = choice(sim, "attack", "pull_the_strings", choice="attack f2")
    assert "You have rolled already: Success." in after and "Wolf loses 2 hits" in after
    assert "Brute loses no hits" in after


def test_an_elite_that_is_controlled_is_told_whom_to_attack(force: Any) -> None:
    sim = tough("take_control", foes=(ELITE, TOUGH))
    the(sim).foes[1].name = "Wolf"
    before = choice(sim, "attack", "take_control")
    assert "It attacks itself:" in before and "It attacks Wolf:" in before


def test_a_foe_on_your_side_is_told_and_does_not_attack(force: Any) -> None:
    sim = tough("take_control", foes=THREE)
    the(sim).foes[0].name = "Osk"
    assert "Osk loses no hits, is on your side" in choice(sim, "attack", "take_control")
    force(HIT)
    attack(sim, "take_control")
    said = choice(armed(sim), "guard")
    assert "Osk still attacks" not in said


def test_a_foe_that_fights_its_fear_is_told(force: Any) -> None:
    sim = tough("its_worst_fear", foes=PAIR)
    assert "loses no hits, fights its worst fear and can't attack you this turn" in choice(
        sim, "attack", "its_worst_fear"
    )


@pytest.mark.parametrize(
    ("who", "does"),
    [("soldier", "once every 3 turns"), ("healer", "you heal 3 HP"), ("liar", "misses 1 time in 4")],
)
def test_the_ancestor_you_choose_is_on_the_choice(force: Any, who: str, does: str) -> None:
    sim = tough("call_an_ancestor", foes=PAIR)
    assert f"You chose the {who}: " in choice(sim, "guard", "call_an_ancestor", choice=who)
    assert does in choice(sim, "guard", "call_an_ancestor", choice=who).split("You chose the")[1]
    force(HIT)
    cast(sim, "call_an_ancestor", choice=who)
    assert f"the {who}" in the(sim).own_words.values() or who in the(sim).own_words.values()

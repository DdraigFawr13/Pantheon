"""MF7's close-out, number 18 (D-216): the five Common guards that hit back work on the turn they are used and
then wait, so plain Flame, Growth and Binding no longer win nearly every fight."""

from typing import Any

import pytest

from pantheon.engine import affinity
from pantheon.engine.checks import Outcome
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.world import adapted
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move
from tests.engine.test_own import awake, facing
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

GUARDS = ("ember_mantle", "barkskin", "thornbark_guard", "debt_ward", "chainbound_parry")
THORNS = GUARDS[1:]  # These take the hit at once; the mantle's Burning takes it at the turn's end.
WAIT = 3


def left(sim: Any) -> int:
    assert sim.state.fight is not None
    return int(sim.state.fight.foes[0].hits_left)


def used(sim: Any, skill: str) -> dict[str, Any]:
    return move(armed(sim), move="guard", skill=skill)


def test_d216_the_slice_changes_these_five_and_nothing_else() -> None:
    mine = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s10")
    assert {c.id for c in mine.changes} == set(GUARDS)
    assert not mine.skills and not mine.swaps


@pytest.mark.parametrize("skill", GUARDS)
def test_d216_a_guard_that_hits_back_costs_the_foe_one_hit_and_no_more(force: Any, skill: str) -> None:
    sim = facing(skill, foes=(BRUTE,), hits=9)
    force(Outcome.SUCCESS)
    used(sim, skill)
    assert left(sim) == 8
    move(armed(sim), move="guard")  # The next turn the foe attacks a plain guard, for nothing.
    assert left(sim) == 8


@pytest.mark.parametrize("skill", GUARDS)
def test_d216_it_can_be_used_again_after_three_turns(force: Any, skill: str) -> None:
    sim = facing(skill, foes=(BRUTE,), hits=9)
    force(Outcome.SUCCESS)
    used(sim, skill)
    for _ in range(WAIT):
        with pytest.raises(AssertionError, match="is cooling down"):  # `move` asserts that it is accepted.
            used(sim, skill)
        move(armed(sim), move="guard")
    used(sim, skill)
    assert left(sim) == 7


@pytest.mark.parametrize("skill", THORNS)
def test_d216_class_characters_keep_the_old_rule(force: Any, skill: str) -> None:
    sim = fight(character(skill, rules=CANON), "strike", foes=({**HOUND, "threat": "elite"},))
    assert not affinity.on(sim.state)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 9
    force(Outcome.SUCCESS)
    used(sim, skill)
    used(sim, skill)  # No wait, and it hits back on each turn.
    assert left(sim) == 7


@pytest.mark.parametrize("skill", GUARDS)
def test_d216_the_card_says_the_turn_and_the_wait(skill: str) -> None:
    state = awake(skill).state
    made = skill_card(state, DATA, skill)
    assert made is not None
    check_text(made, state)
    text = as_text(made)
    assert "Wait: 3 turns. If you use it on turn 1, you can use it again on turn 5." in text
    assert "this turn and" not in text.split("Your roll decides")[0].replace("Burning", "")

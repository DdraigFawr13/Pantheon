"""The cards of the skills whose promises have rules now (D-218, `ui/cli/promise_cards.py`).

`tests/engine/test_promises.py` plays each rule. Here the words are held to the writing standard, to the rows
their numbers come from and to what a fight's choice shows.
"""

from typing import Any

import pytest

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, fight_cards, skill_cards, story_text
from pantheon.ui.cli.promise_cards import RULED_ELSEWHERE, WRITTEN
from tests.engine.test_magic import DATA
from tests.engine.test_own import awake, facing
from tests.engine.test_promises import FILE, SENSES
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody

FROM_THE_RULES = {"hasten_rot", "read_the_embers"}  # Their cards need no words of their own.
UNSAID = {("x_gearwright_flash_powder", "no_hit")}  # Said in words: "No foe loses hits."
OWN = {
    c.id: next(e for e in DATA.effects if e.id == f"own_mf7_{c.id}")
    for c in FILE.changes
    if any(e.id == f"own_mf7_{c.id}" for e in DATA.effects)
}


def says(state: GameState, skill: str) -> str:
    made = skill_cards.skill_card(state, DATA, skill)
    assert made is not None
    check_text(made, state)
    return cards.as_text(made).replace("\u00a0", " ")


def test_d218_every_promise_has_its_words() -> None:
    assert set(WRITTEN) | FROM_THE_RULES == {c.id for c in FILE.changes}
    assert set(WRITTEN) <= set(skill_cards.whole_cards()) and set(WRITTEN) >= RULED_ELSEWHERE


def test_d218_no_skill_says_that_something_is_missing() -> None:
    """On either set of rules: a card says what the skill does, and nothing it does not."""
    for state in (somebody(), GameState(level=1, stats=somebody().stats)):
        for skill in DATA.skills:
            made = skill_cards.skill_card(state, DATA, skill.id)
            assert made is None or "Not in the game yet" not in dict(made.get("facts", [])), skill.id


@pytest.mark.parametrize("skill", sorted({*WRITTEN, *FROM_THE_RULES}))
def test_d218_the_words_are_plain(skill: str) -> None:
    says(somebody(), skill)


@pytest.mark.parametrize("skill", sorted(set(WRITTEN) & set(OWN)))
def test_d218_the_words_read_their_numbers_from_the_rule(skill: str) -> None:
    state, row = somebody(), OWN[skill]
    for key, n in row.params.items():
        if not isinstance(n, int) or key == "quick" or (skill, key) in UNSAID:
            continue
        other = row.model_copy(update={"params": {**row.params, key: n + 40}})
        data = DATA.model_copy(update={"effects": [other if e is row else e for e in DATA.effects]})
        now = skill_cards.skill_card(state, data, skill)
        assert now is not None, skill
        assert cards.as_text(now).replace("\u00a0", " ") != says(state, skill), key


@pytest.mark.parametrize("skill", SENSES)
def test_d218_a_fights_choice_says_that_the_sense_leaves_the_move(skill: str) -> None:
    sim: Simulation = armed(facing(skill, foes=(BRUTE,)))
    check: dict[str, Any] = {"move": "cast", "skill": skill, "target": "f1", "stat": "resolve"}
    made = fight_cards.fight_card(sim.state, sim.rules, check)
    assert made is not None
    check_text({**made, "lead": "A choice."}, sim.state)
    text = cards.as_text(made)
    assert "It doesn't use your move" in text


def test_d218_the_class_rules_promise_no_rune() -> None:
    state = GameState(level=1, stats=somebody().stats)
    assert "Your numbers in a fight stay the same." in says(state, "y_fire_rune")
    assert "Burning" in says(awake("y_fire_rune").state, "y_fire_rune")


def test_d218_what_a_skill_does_for_a_companion_is_on_its_card() -> None:
    state = somebody()
    for skill, rule in DATA.ally_skills.skills.items():
        if rule.part is None or skill in WRITTEN:  # Bonded Beast says it in its own words.
            continue
        made = skill_cards.skill_card(state, DATA, skill)
        assert made is not None and "With a companion" in dict(made["facts"]), skill
        check_text(made, state)
    assert "makes one more move this turn" in says(state, "x_marshal_orders")


def test_d218_the_dropped_promises_are_gone() -> None:
    assert not hasattr(story_text, "NOT_YET")

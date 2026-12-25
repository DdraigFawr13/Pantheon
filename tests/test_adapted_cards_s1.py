"""Every ability MF7 added or changed shows the clear card (D-211, D-216). The page to browse them
(docs/specs/pathfinder.md) draws the same cards, so one without a card is a paragraph on both."""

import pytest

from pantheon.engine.own import adapted_s1
from pantheon.ui.cli import cards, skill_cards, talent_cards
from pantheon.ui.cli.adapted_cards_s1 import WRITTEN
from pantheon.world.yamlio import read_yaml
from tests.engine.test_magic import DATA
from tests.engine.test_own import awake
from tests.test_rules_cards import check_text
from tests.world.test_data import WORLD

LIST = read_yaml((WORLD.parent / "docs/specs/pathfinder/abilities.yaml").read_text(encoding="utf-8"))


def test_d216_every_ability_of_mf7_has_a_clear_card() -> None:
    state, bare = awake("spark_bolt").state, []
    for row in LIST:
        talent = DATA.talent_of(row["id"])
        if talent is not None:
            made: cards.Card | None = talent_cards.talent_card(state, DATA, talent)
        else:
            made = skill_cards.skill_card(state, DATA, row["id"])
        if made is None:
            bare.append(row["id"])
        else:
            check_text(made, state)
    assert not bare


def test_d216_every_skill_with_a_rule_in_s1_has_its_words() -> None:
    assert set(WRITTEN) == set(adapted_s1.RULES) <= set(skill_cards.whole_cards())


@pytest.mark.parametrize("skill", sorted(adapted_s1.RULES))
def test_d216_the_words_read_their_numbers_from_the_rule(skill: str) -> None:
    """Every number of a rule is in its words: changed in the data, the card changes."""
    state = awake(skill).state
    said = skill_cards.skill_card(state, DATA, skill)
    held = next(s for s in DATA.adapted.changed if s.id == skill)
    row = next(e for e in DATA.effects if e.id == held.effects[0])
    for key, n in row.params.items():
        if not isinstance(n, int):
            continue
        other = row.model_copy(update={"params": {**row.params, key: n + 40}})
        data = DATA.model_copy(update={"effects": [other if e is row else e for e in DATA.effects]})
        assert skill_cards.skill_card(state, data, skill) != said, key

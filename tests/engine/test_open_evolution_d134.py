"""ENG-07, D-134: every base class keeps its open evolution, whatever the stats (playtest to Tier 2)."""

from pantheon.engine.progression import evolution_options, is_open
from tests.engine.test_traits import DATA, of_class


def test_eng07_d134_every_base_class_has_exactly_one_open_option() -> None:
    bases = {e.from_class for e in DATA.evolutions}
    assert len(bases) == 25
    for cls in bases:
        assert len([e for e in DATA.evolutions if e.from_class == cls and is_open(e)]) == 1, cls


def test_eng07_d134_the_open_option_is_offered_with_every_stat_at_zero() -> None:
    for cls in sorted({e.from_class for e in DATA.evolutions}):
        state = of_class(cls).state
        for stat in state.stats:
            state.stats[stat] = 0
        assert [e for e in evolution_options(state, DATA) if is_open(e)], cls


def test_eng07_d134_other_options_still_need_their_gates() -> None:
    state = of_class("sellsword").state
    state.stats["agility"] = 10  # The playtest's Vigor-first Sellsword.
    assert [e.id for e in evolution_options(state, DATA)] == ["swordmaster"]

"""What was made quicker for the test run in MF16.S16 still does what it did."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import usable
from pantheon.engine.rng import reroll_seeds
from pantheon.engine.state import GameState
from pantheon.engine.talent_draw import leaves, leaves_condition
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import remake, start_picks
from pantheon.ui.cli.talent_cards import TOP_TIER, Held
from tests import conftest
from tests.engine import test_affinity_rite
from tests.engine.test_affinity_rite import RULES, _choices, _made, made

assert conftest.WORLD.data is not None
DATA = conftest.WORLD.data


def test_the_kept_rolls_ahead_are_those_worked_out_anew() -> None:
    choices, seed = _choices(), 7
    own = made(seed).state
    kept = remake.ahead(choices, RULES, seed)
    assert remake.ahead(choices, RULES, seed) is kept
    assert [s for s, _ in kept] == list(reroll_seeds(seed, remake.BATCH))
    fresh = conftest._REAL_AHEAD(choices, RULES, seed)
    shown = remake.talents_shown(own, DATA, [own.talent_offers])
    for _ in range(2):  # Worked out, then given again.
        assert remake.rows(kept, DATA, shown) == conftest._REAL_ROWS(fresh, DATA, shown)
        assert start_picks.cards([(seed, own), *kept], DATA) == conftest._REAL_STARTS(
            [(seed, own), *fresh], DATA
        )
    assert kept == fresh  # Reading them changed nothing.
    other = own.model_copy(update={"skill_offers": own.skill_offers[:1]})  # One pick is made.
    found = [start_picks.cards([(seed, state), *kept], DATA) for state in (own, other)]
    assert found[1] == conftest._REAL_STARTS([(seed, other), *fresh], DATA)
    assert list(found[0]) != list(found[1])


def test_a_test_with_a_patch_of_its_own_gets_no_kept_rolls(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = remake.ahead(_choices(), RULES, 7)
    for size in (2, 3):
        monkeypatch.setattr(remake, "BATCH", size)
        assert len(remake.ahead(_choices(), RULES, 7)) == size
    assert len(kept) == 20


def test_a_kept_character_is_the_one_made_anew_and_nobody_shares_it(monkeypatch: pytest.MonkeyPatch) -> None:
    def all_of(sim: Simulation) -> dict[str, Any]:
        return {k: v for k, v in vars(sim).items() if k != "rng"} | {"dice": sim.rng.state()}

    first, second = made(9, fate="fated"), made(9, fate="fated")
    assert all_of(first) == all_of(second) == all_of(_made(9, fate="fated"))
    assert first.rules is second.rules is RULES and all_of(made(10, fate="fated")) != all_of(first)
    first.state.skills["mine"] = 1
    first.events.clear()
    first.rng.roll("world", 6)
    assert all_of(made(9, fate="fated")) == all_of(second)
    for level in (3, 4):  # Two patches of one name are not taken for each other.
        monkeypatch.setattr(test_affinity_rite, "_made", lambda *_, level=level, **__: level)
        assert made(9, fate="fated") == level


def test_a_skill_is_usable_by_the_same_rows_as_before() -> None:
    """A canon row still wins over an invented one with its id, and an invented one still counts."""

    def slow(state: GameState, skill: Any) -> bool:
        rows = {**state.invented, **{s.id: s for s in DATA.skills_on(True)}}
        known = [rows[i] for i in state.skills if i in rows]
        if skill.id in usable._AFTER_A_HIT:
            affinity, others = usable._AFTER_A_HIT[skill.id]
            if not any(
                s.id in others or (s.form in usable._ATTACKS and affinity in s.affinities) for s in known
            ):
                return False
        return all(
            any(
                leaves_condition(DATA, s) if asked == usable.MARKS else leaves(DATA, s, asked)
                for s in [skill, *known]
            )
            for asked in usable._asks_for(DATA, skill)
        )

    rows = DATA.skills_on(True)
    bolt = next(s for s in rows if s.form == "bolt" and "iron" in s.affinities)
    talk = next(s for s in rows if s.form == "sense")
    states = [GameState(), made(3).state]
    states.append(GameState(skills={"mine": 1}, invented={"mine": bolt.model_copy(update={"id": "mine"})}))
    states.append(GameState(skills={talk.id: 1}, invented={talk.id: bolt.model_copy(update={"id": talk.id})}))
    found = [[usable.usable(state, DATA, s) for s in rows] for state in states]
    assert found == [[slow(state, s) for s in rows] for state in states]
    assert found[0] != found[2] and found[0] == found[3]


def test_a_talents_number_grows_as_its_rows_say() -> None:
    assert DATA.talents is not None
    grown = 0
    for talent in DATA.talents.talents:
        held = Held(GameState(tier=1), DATA, talent)
        for key in {
            *talent.params,
            *(k for step in DATA.talents.growth.get(talent.kind, ()) for k in step.add),
        }:
            if isinstance(talent.params.get(key, 0), int):
                slow = held.later(lambda p, _, key=key: int(p.get(key, 0)))  # type: ignore[misc]
                assert held.totals(key) == slow
                grown += bool(slow)
    assert grown > 5 and TOP_TIER > 1

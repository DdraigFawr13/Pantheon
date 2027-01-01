"""MF15.S1 (D-247): any affinity can be the second, and Humans and Riftborn can start with a rare one."""

from typing import Any

import pytest

from pantheon.engine import affinity, quick
from pantheon.engine.commands import create_character, innate_affinity_options
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from tests.engine.test_affinity_rite import (
    DATA,
    HUMAN,
    NAMED,
    RULES,
    SKILLS,
    _awake,
    _choices,
    _found,
    affinity_picks,
    made,
    with_odds,
)

BASIC, RARE = DATA.affinities.basic, DATA.affinities.rare
RIFTBORN: dict[str, Any] = {"people": "riftborn"}
FREE = [HUMAN, RIFTBORN]


def refused(**changes: Any) -> str:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    with pytest.raises(Rejected) as why:
        create_character(sim, _choices(**changes))
    assert sim.events == []
    return str(why.value)


# The second -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("chosen", sorted(NAMED - {"tide"}))
def test_d247_any_affinity_can_be_the_second(chosen: str) -> None:
    state, rite = with_odds(second_affinity=chosen).state, DATA.affinity_rules.rite
    assert _awake(state) == {"tide", chosen}
    assert rite.second[0] <= state.affinity_values[chosen] <= rite.second[1]
    assert [{SKILLS[s].affinity for s in o} for o in state.skill_offers] == [{"tide"}, {chosen}]


def test_d247_the_second_is_never_the_first() -> None:
    assert "other than the first" in refused(second_affinity="tide")
    assert "other than the first" in refused(**HUMAN, innate_affinity="blood", second_affinity="blood")
    assert "one of" in refused(second_affinity="gravel")


def test_d247_a_random_first_leaves_the_chosen_second_out() -> None:
    for seed in range(1, 9):
        state = made(seed, people="stonekin", innate_affinity="random", second_affinity="iron").state
        assert {"stone", "iron"} <= _awake(state)


# The first --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("people", FREE)
@pytest.mark.parametrize("first", RARE)
def test_d247_humans_and_riftborn_may_start_with_a_rare_one(people: dict[str, Any], first: str) -> None:
    sim = with_odds(**people, innate_affinity=first, second_affinity="flame")
    state, rite = sim.state, DATA.affinity_rules.rite
    assert _awake(state) == {first, "flame"} and set(state.affinity_values) == NAMED
    assert rite.innate[0] <= state.affinity_values[first] <= rite.innate[1]
    assert affinity.strongest(state)[0] == first
    assert [{SKILLS[s].affinity for s in o} for o in affinity_picks(state)] == [{first}, {"flame"}]
    assert _found(sim) == {*BASIC, first}  # Its shards are found, as a rare second's are.


@pytest.mark.parametrize("first", RARE)
@pytest.mark.parametrize("fate", ["ordinary", "fated"])
def test_d247_a_rare_first_on_a_twin_rite_and_a_fated_start(first: str, fate: str) -> None:
    other = next(a for a in RARE if a != first)
    state = made(2, **HUMAN, innate_affinity=first, second_affinity=other, rite="twin", fate=fate).state
    assert _awake(state) == {first, other}
    assert all(affinity.is_strong(DATA.affinity_rules, state.affinity_values[a]) for a in (first, other))


def test_d247_the_other_peoples_keep_theirs() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    lists = {p.id: set(innate_affinity_options(sim, p.id, "affinity")) for p in DATA.peoples}
    assert lists["humans"] == lists["riftborn"] == NAMED
    assert (lists["fenfolk"], lists["saltborn"], lists["stonekin"]) == (
        {"beast", "growth"},
        {"tide"},
        {"stone", "iron"},
    )
    assert "innate affinity must be one of" in refused(people="stonekin", innate_affinity="blood")


@pytest.mark.parametrize("people", FREE)
def test_d247_the_class_rules_keep_the_common_list(people: dict[str, Any]) -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    assert innate_affinity_options(sim, people["people"], "classes") == DATA.affinities.basic_on(False)
    assert "innate affinity must be one of" in refused(**people, innate_affinity="spirit", ruleset="classes")


def test_d247_the_dice_still_roll_a_common_first() -> None:
    """Random, a wild rite and a quick start: a rare first is only ever chosen, so old seeds roll the same."""
    for seed in range(1, 41):
        for changes in ({"innate_affinity": "random"}, {"rite": "wild"}):
            events = made(seed, **HUMAN, **changes).events
            assert next(p["affinity"] for t, p in events if t == "affinity_woke") in BASIC
        sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
        create_character(sim, quick.roll(sim, "Wren", "vigor"))
        assert next(p["affinity"] for t, p in sim.events if t == "affinity_woke") in BASIC

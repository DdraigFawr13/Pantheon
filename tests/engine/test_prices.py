"""What skills cost and what a fight turn gives back (MF18.S1, D-256): twice the price, and a turn that spends
from a pool gives none of it back."""

from typing import Any

import pytest

from pantheon.engine import ally_parts, prices
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.state import GameState, apply_event, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_varied_s14 import facing
from tests.engine.test_ally_skills import ally, beside
from tests.engine.test_magic import character, fight, force, move, of
from tests.engine.test_own import CANON, DATA, HIT, armed, awake

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
FIRE, CUT = "cinder_shot", "hew"  # A Common spell and an Uncommon weapon skill.
PRICES = {"common": 10, "uncommon": 16, "rare": 24}


def back(sim: Simulation) -> tuple[int, int]:
    """The mana and stamina that the last exchange gave back."""
    last = of(sim.events, "exchange_ended")[-1]
    return last["mana_regen"], last["stamina_regen"]


def tenth(most: int, percent: int = 10) -> int:
    return -(-most * percent // 100)


def tired(sim: Simulation) -> Simulation:
    """Half of both pools is used up, so whatever comes back shows."""
    sim.state.mana_spent, sim.state.stamina_spent = sim.state.max_mana // 2, sim.state.max_stamina // 2
    return sim


def from_before(*skills: str) -> Simulation:
    """A character made before the prices doubled, rebuilt from events that say nothing of prices."""
    sim = awake(*skills)
    state = GameState()
    for kind, payload in sim.events:
        apply_event(state, kind, {k: v for k, v in payload.items() if k != "prices"})
    sim.state = state
    return sim


def test_eng12_a_skill_costs_by_its_rarity_and_an_everyday_one_six() -> None:
    everyday = {i for ids in DATA.affinity_basics.values() for i in ids}
    for skill in DATA.skills_on(True):
        if skill.pool:
            assert skill.cost == (6 if skill.id in everyday else PRICES[skill.rarity]), skill.id


def test_eng12_a_turn_that_spends_a_pool_gives_none_of_it_back(force: Any) -> None:
    force(HIT)
    sim = tired(fight(awake(FIRE, CUT), "guard", "guard"))
    mana, stamina = tenth(sim.state.max_mana), tenth(sim.state.max_stamina)
    move(armed(sim), move="guard")
    assert back(sim) == (mana, stamina)
    tired(sim)
    move(armed(sim), move="attack", target="f1", skill=FIRE)
    assert back(sim) == (0, stamina)
    tired(sim)
    move(armed(sim), move="attack", target="f2", skill=CUT)
    assert back(sim) == (mana, 0)
    tired(sim)
    move(armed(sim), move="guard")  # The turn after gives again.
    assert back(sim) == (mana, stamina)


def test_eng12_a_first_move_that_paid_counts_when_the_second_is_a_later_call(force: Any) -> None:
    """A Surge leaves the exchange open, and the second move comes as a turn of its own."""
    force(HIT)
    surge = next(s.id for s in DATA.skills_on(True) if "storm_surge" in s.effects and s.pool == "mana")
    sim = tired(fight(awake(surge), "guard", "guard"))
    sim.state.mana_spent = 0
    how = {"ward": "guard", "guard": "guard", "wall": "guard", "move": "flee"}
    form = str(skill_data(sim.state, DATA, surge).form)  # type: ignore[union-attr]
    move(armed(sim), move=how.get(form, "cast"), skill=surge)
    assert sim.state.fight is not None and sim.state.fight.extra_move
    assert not of(sim.events, "exchange_ended")
    later = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)
    move(later, move="guard")
    assert back(later)[0] == 0


def test_eng12_a_price_given_back_whole_leaves_the_turn_unpaid() -> None:
    sim = tired(fight(awake(FIRE), "guard", "guard"))
    sim.emit("pool_paid", {"pool": "mana", "amount": 10, "reason": "test"})
    sim.emit("skill_refunded", {"skill": FIRE, "pool": "mana", "amount": 10})
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    assert back(sim)[0] == tenth(sim.state.max_mana)


# Games from before ------------------------------------------------------------------------------------------


def test_eng10_a_fight_from_before_ends_under_the_old_prices(force: Any) -> None:
    force(HIT)
    sim = tired(fight(from_before(FIRE), "guard", "guard"))
    offer_missed_picks(sim)
    assert not of(sim.events, "prices_changed")  # Not in the middle of a fight.
    done = move(armed(sim), move="attack", target="f1", skill=FIRE)
    assert of(done["events"], "skill_spent")[0]["cost"] == 5
    assert back(sim) == (tenth(sim.state.max_mana, 5), tenth(sim.state.max_stamina, 5))
    sim.emit("fight_ended", {"result": "mercy"})
    skill = skill_data(sim.state, DATA, FIRE)
    assert skill is not None and skill_cost(sim.state, DATA, skill) == 10


def test_eng10_the_new_prices_are_told_once_and_never_to_a_new_character() -> None:
    fresh = awake(FIRE)
    offer_missed_picks(fresh)
    assert not of(fresh.events, "prices_changed")
    sim = from_before(FIRE)
    assert prices.due(sim.state)
    begun = len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    (said,) = [x for x in ledger_lines(sim.events[begun:], DATA) if "New prices" in x]
    for number in ("10, not 5", "16, not 8", "24, not 12", "10 % of your mana", "5 % back"):
        assert number in said
    assert not prices.due(sim.state) and replay(sim.events) == sim.state


def test_eng10_the_class_rules_are_told_as_well() -> None:
    sim = character(rules=CANON)
    sim.state.old_prices = True
    offer_missed_picks(sim)
    assert len(of(sim.events, "prices_changed")) == 1


@pytest.mark.parametrize(
    ("skill", "old", "new"),
    [("t2_wayfinder_arrowrain", 12, 24), ("cordon", 8, 16), ("cinder_shot", 5, 10)],
)
def test_eng10_the_same_skill_in_a_fight_from_before_and_a_new_one(skill: str, old: int, new: int) -> None:
    sim = facing(skill)
    row = skill_data(sim.state, DATA, skill)
    assert row is not None and skill_cost(sim.state, sim.rules.data, row) == new
    sim.state.old_prices = True
    assert skill_cost(sim.state, sim.rules.data, row) == old


def test_eng10_a_companions_touch_costs_the_old_mana_in_a_fight_from_before() -> None:
    for before, cost in ((False, 10), (True, 5)):
        sim = beside(class_id="oathknight")
        ally(sim).hits_left, sim.state.old_prices = 2, before
        sim.state.mana_spent = sim.state.max_mana - cost + 1
        with pytest.raises(Rejected, match=f"costs {cost} mana"):
            ally_parts.check_trait(sim, on=True)
        sim.state.mana_spent = 0
        ally_parts.use_trait(sim)
        assert sim.state.mana_spent == cost


def test_eng10_a_skill_made_in_an_old_game_costs_twice_as_much_too() -> None:
    row = skill_data(GameState(), DATA, FIRE)
    assert row is not None
    made = row.model_copy(update={"id": "my_own", "cost": 5}).model_dump(mode="json")
    old, new = GameState(), GameState()
    apply_event(old, "skill_invented", {"skill": made, "turn": 1})
    apply_event(new, "skill_invented", {"skill": made | {"cost": 10}, "turn": 1, "prices": 2})
    assert old.invented["my_own"].cost == new.invented["my_own"].cost == 10


def test_eng12_too_little_mana_refuses_the_new_price() -> None:
    sim = fight(awake(FIRE), "guard", "guard")
    sim.state.mana_spent = sim.state.max_mana - 9
    args = {"stat": "intellect", "move": "attack", "target": "f1", "skill": FIRE}
    refused = apply_tool(sim, "fight_move", args)
    assert not refused.accepted and "more mana than is left" in str(refused.reason)

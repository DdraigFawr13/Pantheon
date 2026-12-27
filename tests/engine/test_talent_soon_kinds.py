"""Unfallen (`last_stand`) and Iron Breath (`pool_swap`): the Talent kinds D-079 left for Soon (D-084).

Canon Talents from `world/data/talents.yaml` with the magic fixture skills (an affinity skill costs 5 mana, a
plain one 5 stamina); outcomes are forced where a move rolls, so each rule is tested, not the dice.
"""

from typing import Any

from pantheon.engine import talents
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import bonuses
from pantheon.engine.progression import level_up
from pantheon.engine.state import replay
from pantheon.engine.tools import apply_tool
from tests.engine import one_talent
from tests.engine.test_magic import DATA, fight, force, move, of
from tests.engine.test_talents import character, given

_ = force  # The fixture, re-exported for pytest.

OGRE = {"name": "Hill Ogre", "tier": 1, "threat": "elite", "person": True}


def _hurt_to(sim: Any, hp: int) -> None:
    sim.emit(
        "effect_applied", {"kind": "damage", "amount": sim.state.hp - hp, "source": "test", "reason": "x"}
    )


def _to_level(sim: Any, level: int) -> None:
    while sim.state.level < level:
        level_up(sim)


# Unfallen ---------------------------------------------------------------------------------------------------


def test_d084_last_stand_leaves_one_hp_once_a_fight(force: Any) -> None:
    """Stubborn Heart: a blow that would Down the character leaves 1 HP instead, once a fight; the next one
    Downs them. A fight later it works again."""
    sim = given(character("warden"), "stubborn_heart", "Stubborn Heart")
    force(Outcome.FAILURE)
    _hurt_to(sim, 3)
    fight(sim, "heavy", foes=(OGRE,))
    done = move(sim, move="guard")
    assert of(done["events"], "last_stand") == [{"talent": "stubborn_heart", "name": "Stubborn Heart"}]
    assert sim.state.hp == 1 and not sim.state.downed
    assert "stays up at 1 HP" in done["result"]["summary"]
    assert done["result"]["damage"] == 2
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "heavy"
    again = move(sim, move="guard")
    assert not of(again["events"], "last_stand") and sim.state.downed
    assert replay(sim.events) == sim.state


def test_d084_last_stand_waits_for_a_blow_that_would_down(force: Any) -> None:
    """A blow that leaves HP to spare uses nothing; without the Talent the same blow Downs."""
    sim = given(character("warden"), "spite", "Spite")
    force(Outcome.FAILURE)
    fight(sim, "heavy", foes=(OGRE,))
    done = move(sim, move="guard")
    assert done["result"]["damage"] and not of(done["events"], "last_stand")
    assert sim.state.fight is not None and one_talent.mark(sim.state).stands == 0
    plain = character("warden")
    _hurt_to(plain, 3)
    fight(plain, "heavy", foes=(OGRE,))
    move(plain, move="guard")
    assert plain.state.downed


def test_d084_last_stand_grows_guard_and_flee_checks_then_twice_a_fight() -> None:
    sim = given(character("warden"), "stubborn_heart", "Stubborn Heart")
    _to_level(sim, 11)
    fight(sim, "heavy", foes=(OGRE,))
    assert ("Stubborn Heart", 5) in bonuses(sim.state, sim.rules.data, None, "guard", None)
    assert ("Stubborn Heart", 5) in bonuses(sim.state, sim.rules.data, None, "flee", None)
    assert ("Stubborn Heart", 5) not in bonuses(sim.state, sim.rules.data, None, "attack", "f1")
    sim.state.fight = None
    _to_level(sim, 31)
    p = one_talent.params(sim.state, sim.rules.data)
    assert p["saves"] == 2
    assert talents.rule("last_stand", p).startswith("Twice a fight")


# Iron Breath ------------------------------------------------------------------------------------------------


def test_d084_pool_swap_pays_a_mana_cost_from_stamina(force: Any) -> None:
    sim = given(character("warden", "spark_bolt", "iron_strike"), "iron_breath", "Iron Breath")
    force(Outcome.SUCCESS)
    fight(sim, "strike")
    events = move(sim, move="attack", target="f1", skill="spark_bolt", pay_with_stamina=True)["events"]
    assert of(events, "skill_spent")[0] | {"cooldown": 0} == {
        "skill": "spark_bolt",
        "pool": "stamina",
        "cost": 5,
        "cooldown": 0,
        "swapped": True,
    }
    assert sim.state.mana_spent == 0 and sim.state.stamina_spent > 0  # Less the exchange's regen.
    stamina_skill = apply_tool(
        sim,
        "fight_move",
        {"move": "attack", "target": "f1", "stat": "vigor", "skill": "iron_strike", "pay_with_stamina": True},
    )
    assert not stamina_skill.accepted and "mana" in stamina_skill.reason
    both = apply_tool(
        sim,
        "fight_move",
        {
            "move": "attack",
            "target": "f1",
            "stat": "intellect",
            "skill": "spark_bolt",
            "pay_with_stamina": True,
            "pay_with_hp": True,
        },
    )
    assert not both.accepted
    assert replay(sim.events) == sim.state
    plain = character("warden", "spark_bolt")
    fight(plain, "strike")
    refused = apply_tool(
        plain,
        "fight_move",
        {
            "move": "attack",
            "target": "f1",
            "stat": "intellect",
            "skill": "spark_bolt",
            "pay_with_stamina": True,
        },
    )
    assert not refused.accepted and "Iron Breath" in refused.reason


def test_d084_pool_swap_overspends_stamina_with_backlash_until_tier_three(force: Any) -> None:
    sim = given(character("warden", "spark_bolt"), "iron_breath", "Iron Breath")
    force(Outcome.SUCCESS)
    sim.state.stamina_spent = sim.state.max_stamina - 2
    fight(sim, "strike")
    events = move(sim, move="attack", target="f1", skill="spark_bolt", pay_with_stamina=True, overspend=True)[
        "events"
    ]
    assert of(events, "backlash_rolled")[0]["pool"] == "stamina"
    sim.state.fight = None
    _to_level(sim, 21)
    assert one_talent.params(sim.state, sim.rules.data)["no_backlash"] == 1
    sim.state.stamina_spent = sim.state.max_stamina - 2
    fight(sim, "strike")
    events = move(sim, move="attack", target="f1", skill="spark_bolt", pay_with_stamina=True, overspend=True)[
        "events"
    ]
    assert not of(events, "backlash_rolled")
    assert of(events, "skill_spent")[0]["pool"] == "stamina"


def test_d084_pool_swap_outside_fights_and_its_check_bonus() -> None:
    """Iron Breath pays a cast outside a fight from stamina too, and from Tier 2 gives +5 on mana skills."""
    sim = given(character("warden", "tidal_step", "iron_strike"), "iron_breath", "Iron Breath")
    cast = {"skill": "tidal_step", "purpose": "cross", "target": "the gap", "stat": "agility"}
    result = apply_tool(sim, "cast", {**cast, "challenge_tier": 1, "pay_with_stamina": True})
    assert result.accepted, result.reason
    assert sim.state.mana_spent == 0 and sim.state.stamina_spent == 5
    assert replay(sim.events) == sim.state
    sim.state.stamina_spent = sim.state.max_stamina - 1
    short = apply_tool(sim, "cast", {**cast, "challenge_tier": 1, "pay_with_stamina": True})
    assert not short.accepted and "stamina" in short.reason
    _to_level(sim, 11)
    data = sim.rules.data
    assert ("Iron Breath", 5) in bonuses(sim.state, data, "tidal_step", "cross", None)
    assert ("Iron Breath", 5) not in bonuses(sim.state, data, "iron_strike", "open", None)


# Canon and offers -------------------------------------------------------------------------------------------


def test_d084_soon_kinds_are_in_canon_and_featured() -> None:
    assert DATA.talents is not None
    counts = {k: sum(t.kind == k for t in DATA.talents.talents) for k in ("last_stand", "pool_swap")}
    assert counts == {"last_stand": 3, "pool_swap": 2}  # D-153 added Unbowed and Hard Breath.
    assert {"last_stand", "pool_swap"} <= set(DATA.talents.featured_kinds)
    for kind_, p in (("last_stand", {"saves": 1}), ("pool_swap", {"pays_from": "stamina", "no_backlash": 0})):
        assert talents.rule(kind_, p)
    assert "Grows:" in talents.growth_words("pool_swap", DATA)

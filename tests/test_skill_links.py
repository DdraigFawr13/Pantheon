"""The Compass teaches a sequence. A live hint must still fit the foe and the player."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.ui.cli import skill_links
from tests.engine.test_magic import character, fight, force, move, of
from tests.engine.test_magic_conditions import _put

__all__ = ["force"]
pytestmark = pytest.mark.usefixtures("even_hits")
GIANT = {"name": "Hill giant", "tier": 1, "threat": "elite", "person": True}


def test_game02_conduct_uses_the_condition_that_survived(force: Any) -> None:
    sim = character("frost_bolt", "spark_bolt", "ember_bolt")
    data = sim.rules.data
    links = skill_links.practice(sim.state, data)
    assert any("Frost Bolt" in line and "Spark Bolt" in line for line in links)
    assert not any("Ember Bolt" in line for line in links)
    fight(sim, "strike", foes=(GIANT,))
    assert sim.state.fight
    assert not skill_links.openings(sim.state, data, sim.state.fight.foes[0])
    force(Outcome.SUCCESS)
    move(sim, move="attack", skill="frost_bolt", target="f1")
    foe = sim.state.fight.foes[0]
    before = sim.state.model_dump()
    lines = skill_links.openings(sim.state, data, foe)
    assert "Spark Bolt" in lines[0] and "held" in lines[0] and "mana" in lines[0].lower()
    assert before == sim.state.model_dump()
    events = move(sim, move="attack", skill="spark_bolt", target="f1")["events"]
    assert of(events, "foe_hit")[0]["pair"] == "conduct"


def test_game02_shatter_has_a_tradeoff_and_needs_a_live_target() -> None:
    sim = fight(character("frost_bolt"), "strike", foes=(GIANT,))
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    _put(sim, "f1", "burning", 2)
    assert "ends burning" in skill_links.openings(sim.state, sim.rules.data, foe)[0]
    sim.state.mana_spent = sim.state.max_mana
    assert not skill_links.openings(sim.state, sim.rules.data, foe)
    sim.state.mana_spent = 0
    foe.hp = 0
    assert not skill_links.openings(sim.state, sim.rules.data, foe)


def test_game02_settlement_shows_only_the_best_bonus() -> None:
    sim = fight(character(), "strike", foes=(GIANT,))
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    for mark in ("pinned", "disarmed"):
        _put(sim, "f1", mark, 2)
    lines = skill_links.openings(sim.state, sim.rules.data, foe)
    assert len(lines) == 1 and "+10" in lines[0]
    foe.conditions.clear()
    assert not skill_links.openings(sim.state, sim.rules.data, foe)


def test_game02_iron_fetters_can_lead_to_talk_or_lightning(force: Any) -> None:
    from dataclasses import replace

    from tests.engine.test_magic import DATA, RULES

    sim = character("iron_fetters", "spark_bolt", rules=replace(RULES, data=DATA))
    tips = skill_links.practice(sim.state, DATA)
    assert any("Iron Fetters" in line and "Static Dart" in line for line in tips)
    assert any("talk" in line for line in tips)
    fight(sim, "strike", foes=(GIANT,))
    force(Outcome.SUCCESS)
    move(sim, move="cast", skill="iron_fetters", target="f1")
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    lines = skill_links.openings(sim.state, DATA, foe)
    assert len(lines) == 2
    assert "talk" in lines[0] and "Static Dart" in lines[1]
    sim.state.cooldowns["spark_bolt"] = 1
    assert skill_links.openings(sim.state, DATA, foe) == lines[:1]


def test_game02_mana_blade_against_guard(force: Any) -> None:
    from pantheon.ui.cli.skill_cards import skill_card
    from tests.engine.own.test_arcane import given, param, ready, shot, spent

    sim = spent(ready("mana_blade", "conjure_weapon"), 30)
    data = sim.rules.data
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    foe.intent = "guard"
    card = skill_card(sim.state, data, "mana_blade")
    tips = skill_links.openings(sim.state, data, foe)
    force(Outcome.SUCCESS)
    done = shot(sim, "mana_blade", "guard")
    assert given(done, "Mana Blade") == param("own_mana_blade", "mana")
    assert card and "only on a Triumph" not in str(card["does"])
    assert any("Mana Blade" in line and "stamina" in line.lower() for line in tips)


def test_game02_hammer_does_not_repeat(force: Any) -> None:
    from tests.engine.own.test_conjuring import ready, use
    from tests.engine.test_own import awake

    player = awake("mana_blade", "conjure_weapon")
    assert any(
        "Mana Blade" in s and "Conjure Weapon" in s
        for s in skill_links.practice(player.state, player.rules.data)
    )
    sim = ready("conjure_weapon")
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    foe.intent = "guard"
    assert any("hammer" in s for s in skill_links.openings(sim.state, sim.rules.data, foe))
    force(Outcome.SUCCESS)
    use(sim, "conjure_weapon", "attack", "guard", choice="hammer")
    foe = sim.state.fight.foes[0]
    foe.intent = "guard"
    assert not skill_links.openings(sim.state, sim.rules.data, foe)


def test_martial_guard_advice_tracks_cost_and_actual_hit(force: Any) -> None:
    from dataclasses import replace

    from tests.engine.test_magic import DATA, RULES

    sim = character("heavy_cut", rules=replace(RULES, data=DATA))
    assert "Heavy Cut" in skill_links.practice(sim.state, DATA)[0]
    fight(sim, "guard", foes=(GIANT,))
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    lines = skill_links.openings(sim.state, DATA, foe)
    assert "Heavy Cut" in lines[0] and "stamina" in lines[0].lower()
    sim.state.stamina_spent = sim.state.max_stamina
    assert not skill_links.openings(sim.state, DATA, foe)
    sim.state.stamina_spent = 0
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", skill="heavy_cut", target="f1", stat="vigor")
    assert of(done["events"], "foe_hit")

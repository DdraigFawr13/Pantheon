"""ENG-12. Conjure Weapon outside a fight never rolls (D-319, MF22.S11)."""

from __future__ import annotations

from typing import Any

from pantheon.engine.tools import apply_tool
from tests.engine.test_own import awake

CHECK: dict[str, Any] = {
    "stat": "intellect",
    "difficulty": "hard",
    "challenge_tier": 1,
    "stakes": "ten mana, and a morning",
}
OTHERS = [{"label": "Go home", "cost": "the day is lost"}, {"label": "Sit by the fire", "cost": "it is late"}]


def test_eng12_a_roll_to_make_a_weapon_is_refused_and_costs_nothing() -> None:
    sim = awake("conjure_weapon", "mana_blade")
    mana = sim.state.mana
    refused = apply_tool(sim, "request_check", dict(CHECK, skill="conjure_weapon"))
    assert not refused.accepted and "needs no roll outside a fight" in (refused.reason or "")
    assert sim.state.mana == mana and not sim.state.checks_made


def test_eng12_making_one_works_at_once_for_its_price() -> None:
    sim = awake("conjure_weapon")
    mana = sim.state.mana
    made = apply_tool(
        sim,
        "cast",
        {
            "skill": "conjure_weapon",
            "purpose": "other",
            "target": "a hammer",
            "stat": "intellect",
            "challenge_tier": 1,
        },
    )
    assert made.accepted, made.reason
    assert sim.state.conjured == "hammer" and sim.state.mana == mana - 10 and not sim.state.checks_made


def test_eng12_no_choice_offers_a_roll_to_make_a_weapon() -> None:
    sim = awake("conjure_weapon")
    action = {"label": "Conjure a hammer and see if it holds", "check": dict(CHECK, skill="conjure_weapon")}
    offered = apply_tool(sim, "suggest_actions", {"actions": [action, *OTHERS]})
    assert not offered.accepted and "needs no roll outside a fight" in (offered.reason or "")


def test_eng12_other_spells_still_roll_when_they_could_fail() -> None:
    sim = awake("handy_tool")
    assert apply_tool(sim, "request_check", dict(CHECK, skill="handy_tool")).accepted

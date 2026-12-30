"""Choices on either side of a two-person fight, D-270."""

from typing import Any

import pytest

from pantheon.engine import combat, turns_up
from pantheon.engine.checks import Outcome
from pantheon.engine.state import WALLED, GrownSkill
from pantheon.narrator.foe_moves import words
from tests.engine.own.test_force import use
from tests.engine.own.test_held_edge import trained
from tests.engine.test_early_fights import DATA, FOE, new, start
from tests.engine.test_magic import force, move
from tests.engine.test_own import facing, struck
from tests.test_effects import BRUTE, armed

__all__ = ["force"]
PARTNER = ("Scout", 1, "minion")


@pytest.mark.parametrize(("survivor", "reaction"), [(0, "guard"), (1, "heavy")])
def test_partner_falls_changes_only_the_next_fresh_strike(
    monkeypatch: pytest.MonkeyPatch, survivor: int, reaction: str
) -> None:
    sim = start(new(), 1, FOE, PARTNER)
    fight = sim.state.fight
    assert fight and turns_up.paired(sim.state)
    assert "Scout tends to rush" in words(sim.state, DATA)
    monkeypatch.setattr(combat, "_draw_intent", lambda *_: "strike")
    foe = fight.foes[survivor]
    foe.intent = "strike"
    fight.foes[1 - survivor].hp = 0
    combat._end_exchange(sim, None, dropped=1)
    assert foe.intent == reaction
    assert "tends to rush" not in words(sim.state, DATA)
    combat._end_exchange(sim, None)
    assert foe.intent == ("heavy" if reaction == "guard" else "strike")
    combat._end_exchange(sim, None)
    assert foe.intent == "strike"


def test_prediction_and_established_encounters_keep_their_rules() -> None:
    sim = start(new(), 1, FOE, PARTNER)
    fight = sim.state.fight
    assert fight
    leader, scout = fight.foes
    scout.hp = 0
    leader.intent_queue = ["strike"]
    combat._end_exchange(sim, None, dropped=1)
    assert leader.intent == "strike" and not leader.intent_queue
    leader.kind = "special"
    assert not turns_up.paired(sim.state)
    assert not turns_up.paired(start(new(), 1, FOE, PARTNER, ambush=True).state)


def test_crossfire_spends_the_circling_bolt_once(force: Any) -> None:
    sim = trained("arcane_bolt")
    force(Outcome.FAILURE)
    use(sim, "arcane_bolt", "attack")
    force(Outcome.SUCCESS)
    armed(sim, "guard")
    assert "a plain attack" in words(sim.state, DATA)
    assert struck(move(sim, move="attack", target="f1")) == 2
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0


@pytest.mark.parametrize(
    ("intent", "blocked", "hp", "falls"),
    [
        ("heavy", False, 1, True),
        ("strike", False, 1, False),
        ("heavy", True, 1, False),
        ("heavy", False, 10, False),
    ],
)
def test_aftershock_requires_a_heavy_finish_and_reach(
    force: Any, intent: str, blocked: bool, hp: int, falls: bool
) -> None:
    sim = facing("falling_anvil", foes=(BRUTE, BRUTE), hits=hp)
    sim.state.level = 11
    sim.state.skill_growth["falling_anvil"] = GrownSkill(ways=["spare", "after_block"])
    assert sim.state.fight
    other = sim.state.fight.foes[1]
    if blocked:
        other.own[WALLED] = 2
    force(Outcome.SUCCESS)
    use(sim, "falling_anvil", "attack", intent)
    assert ("prone" in other.conditions) == falls


def test_pair_warning_only_accompanies_a_real_choice_of_targets() -> None:
    from tests.test_skills_rework_s3 import _panel

    sim = start(new(), 1, FOE, PARTNER)
    lead, scout = _panel(sim.state)["foes"]
    assert "block if left alone" in lead["intent_note"]
    assert "rush if left alone" in scout["intent_note"]
    assert sim.state.fight
    sim.state.fight.foes[0].own[WALLED] = 2
    assert "if left alone" not in str(_panel(sim.state))


def test_a_foretold_heavy_after_a_block_is_never_replaced() -> None:
    sim = start(new(), 1, FOE, PARTNER)
    assert sim.state.fight
    lead, scout = sim.state.fight.foes
    lead.intent = "guard"
    scout.hp = 0
    combat._end_exchange(sim, None, dropped=1)
    assert lead.intent == "heavy"

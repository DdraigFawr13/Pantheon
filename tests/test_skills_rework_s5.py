"""Skills rework S5 (D-104; docs/specs/skills-rework.md, J4 and D-258): clean uses count, Stronger adds."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import tools
from pantheon.engine.checks import CheckResult, Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import _skill_lines, ledger_lines
from tests.engine.test_magic import DATA, character, fight, force, move, of
from tests.engine.test_magic import RULES as FIXTURES
from tests.test_effects import BRUTE, _skill, rules_with

RULES = replace(FIXTURES, data=DATA)  # The real skills, not the fixtures.

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def _use(sim: Any, skill: str = "ember_brand") -> dict[str, Any]:
    """One strike with `skill` on a foe that cannot fall, so a run of clean uses stays in one fight."""
    assert sim.state.fight is not None
    for foe in sim.state.fight.standing:
        foe.hits_left = 99
        foe.intent = "strike"
    return move(sim, move="attack", target="f1", skill=skill)


def test_j4_stronger_raises_burn(force: Any) -> None:
    sim = fight(character("ember_brand", rules=RULES), "strike", foes=(BRUTE,))
    assert sim.state.insight == {} and sim.state.skill_clean_uses == {}
    force(Outcome.SUCCESS)
    before = of(_use(sim)["events"], "condition_applied")
    assert [(c["condition"], c["exchanges"]) for c in before] == [("burning", 1)]
    sim.emit("growth_chosen", {"skill": "ember_brand", "way": "stronger"})
    assert sim.state.insight == {"ember_brand": 1}
    assert any("Ember Brand" in line and "Stronger" in line for line in ledger_lines(sim.events, DATA))
    after = of(_use(sim)["events"], "condition_applied")
    assert [(c["condition"], c["exchanges"], c["tag"]) for c in after] == [("burning", 2, "Burn (2)")]
    world = type("W", (), {"data": DATA})()
    assert "  Ember Brand 1 · Stronger" in _skill_lines(sim.state, world)  # type: ignore[arg-type]
    assert replay(sim.events, GameState()).insight == {"ember_brand": 1}


def test_s5_a_failure_does_not_count(force: Any) -> None:
    sim = fight(character("ember_brand", rules=RULES), "strike", foes=(BRUTE,))
    for outcome, uses in ((Outcome.FAILURE, 0), (Outcome.SUCCESS_AT_COST, 0), (Outcome.SUCCESS, 1)):
        force(outcome)
        _use(sim)
        assert sim.state.skill_clean_uses.get("ember_brand", 0) == uses
    assert not of(sim.events, "insight_gained")  # Uses bring an offer now, never a level (D-258).


def test_s5_stronger_adds_to_a_story_cast(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    scry = _skill("t_scry", "mind", "sense", ())  # A Sense skill with no fight effect.
    rules = rules_with(scry)
    sim = character("t_scry", "ember_brand", rules=rules)
    bonus: list[int] = []

    def fake(rng: Any, request: Any) -> CheckResult:
        bonus.append(request.bonus)
        return CheckResult(Outcome.SUCCESS, False, 0, False, 50, 10, False)

    monkeypatch.setattr(tools, "resolve_check", fake)
    args = {
        "skill": "t_scry",
        "purpose": "find",
        "target": "the ford",
        "stat": "intellect",
        "challenge_tier": 1,
    }
    sim.emit("affinity_raised", {"affinity": "mind", "rank": 1})
    assert apply_tool(sim, "cast", args).accepted
    sim.state.insight["t_scry"] = 2
    sim.state.cooldowns.clear()
    assert apply_tool(sim, "cast", args).accepted
    assert bonus[1] - bonus[0] == 10  # +5 per step.
    assert sim.state.skill_clean_uses == {"t_scry": 2}
    sim.state.insight["ember_brand"] = 3  # A skill with a fight effect gets no such bonus.
    from pantheon.engine import magic

    assert [
        b for b in magic.bonuses(sim.state, rules.data, "ember_brand", "find", None) if b[0] == "Stronger"
    ] == []
    assert ("Stronger", 10) in magic.bonuses(sim.state, rules.data, "t_scry", "find", None)


def test_s5_old_save_without_the_fields_loads() -> None:
    old = GameState().model_dump()
    del old["insight"], old["skill_clean_uses"]
    state = GameState.model_validate(old)
    assert state.insight == {} and state.skill_clean_uses == {}
    sim = character("ember_brand", rules=RULES)
    kept = [e for e in sim.events if e[0] != "insight_gained"]
    assert replay(kept, GameState()).insight == {}

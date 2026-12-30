"""Combat explanations must follow resolution and the current run rules."""

from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange, resolve_exchange
from pantheon.engine.state import replay
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.foe_lines import breath_warning
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD
from tests.engine.test_combat import downed, fighting, set_intents
from tests.engine.test_own import facing


@pytest.mark.parametrize(
    "outcome,blocked",
    [
        (Outcome.SUCCESS, True),
        (Outcome.SUCCESS_AT_COST, True),
        (Outcome.TRIUMPH, False),
        (Outcome.FAILURE, False),
    ],
)
def test_guard_feedback(outcome: Outcome, blocked: bool) -> None:
    sim = fighting()
    set_intents(sim, "guard")
    before = sim.state.model_copy(deep=True)
    start = len(sim.events)
    resolve_exchange(sim, "attack", "f1", outcome)
    events = sim.events[start:]
    assert any("blocked the hit" in line for line in ledger_lines(events, sim.rules.data)) is blocked
    assert replay(events, before) == sim.state


def test_last_breath_stakes() -> None:
    sim = fighting()
    assert not breath_warning(sim.state, sim.rules)
    downed(sim)
    sim.state.permadeath = False
    limit = sim.rules.data.combat.last_breath_marks
    assert f"0 of {limit}" in breath_warning(sim.state, sim.rules)
    downed_exchange(sim)
    assert "Reckoning 1" in breath_warning(sim.state, sim.rules)
    sim.state.permadeath = True
    assert "permanently" in breath_warning(sim.state, sim.rules)
    sim.state.permadeath = False
    sim.state.reckonings = sim.rules.data.combat.final_reckoning - 1
    assert "permanently" in breath_warning(sim.state, sim.rules)


def test_hour_warning_only_on_marked_foe() -> None:
    sim = downed(facing("set_the_hour", "hasten_the_hour"))
    assert sim.state.fight
    foe = sim.state.fight.foes[0]
    view: Any = SimpleNamespace(world=WORLD)

    def shown() -> str:
        return str(Session._foe_magic(view, sim.state, foe).get("intent_note", ""))

    assert "Set the Hour" not in shown()
    foe.own["hour"] = 2
    downed_exchange(sim)
    assert foe.own["hour"] == 2
    assert "Set the Hour waits" in shown()
    sim.state.downed = False
    assert "Set the Hour" not in shown()

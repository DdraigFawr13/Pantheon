"""More of what an adapted skill's own rule does (MF7, D-216; `own/parts.py`). The rules here are made up."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Blow
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import sheet_words
from pantheon.world.schemas import GameData, OwnThing
from tests.engine.test_adapted import with_rule
from tests.engine.test_magic import fight, force
from tests.engine.test_own import attack, awake
from tests.engine.test_play_types_outside import do, no
from tests.test_effects import BRUTE

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

USE = {"skill": "t_skill", "purpose": "use", "target": "self", "stat": "resolve", "challenge_tier": 1}


class Hooks(Joined):
    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return "it needs the first foe" if foe.id != "f1" else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return ["The best."] if blow.best else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return "Used."

    def lasts(self, state: GameState, row: OwnThing) -> str:
        return "Two are left."


class OnTop(Hooks):
    on_top = True


def test_a_rule_refuses_a_foe_before_anything_is_paid(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = awake("t_skill", data=with_rule(monkeypatch, Hooks()))
    fight(sim, "strike", "strike", foes=(BRUTE, BRUTE))
    args = {"move": "attack", "stat": "vigor", "skill": "t_skill"}
    assert no(sim, "fight_move", **args, target="f2") == "it needs the first foe"
    assert not sim.state.mana_spent and do(sim, "fight_move", **args, target="f1")


@pytest.mark.parametrize("outcome", list(Outcome))
def test_a_blow_knows_the_best_result(force: Any, monkeypatch: pytest.MonkeyPatch, outcome: Outcome) -> None:
    sim = awake("t_skill", data=with_rule(monkeypatch, Hooks()))
    fight(sim, "strike", foes=(BRUTE,))
    force(outcome)
    assert ("The best." in attack(sim, "t_skill")["result"]["summary"]) == (outcome is Outcome.TRIUMPH)


def test_a_use_on_top_of_a_move(monkeypatch: pytest.MonkeyPatch) -> None:
    for rule, works in ((Hooks(), False), (OnTop(), True)):
        sim = awake("t_skill", data=with_rule(monkeypatch, rule))
        fight(sim, "strike", foes=(BRUTE,))
        if works:
            assert do(sim, "cast", **USE)["result"]["summary"] == "Used."
            assert sim.state.fight is not None and sim.state.fight.exchange == 1
        else:
            assert "rides fight_move" in no(sim, "cast", **USE)
        sim.emit("fight_ended", {"result": "fled"})
        assert do(sim, "cast", **USE)["result"]["summary"] == "Used."


def test_the_sheet_says_what_it_keeps(monkeypatch: pytest.MonkeyPatch) -> None:
    data = with_rule(monkeypatch, Hooks())
    assert "Two are left." in sheet_words(awake("t_skill", data=data).state, data, data.skills[-1])

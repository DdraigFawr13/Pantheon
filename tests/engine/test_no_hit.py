"""An attack skill that does no hit of its own (MF7, D-216): `no_hit: 1` on its `own` effect."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Blow
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import skill_words
from pantheon.world.schemas import GameData, OwnThing
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted import with_rule
from tests.engine.test_magic import fight, force, of
from tests.engine.test_own import attack, awake

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


class Says(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return [f"It works on {blow.foe.name}, {blow.hits} hits."]


def bare(monkeypatch: pytest.MonkeyPatch, **row: Any) -> GameData:
    data = with_rule(monkeypatch, Says(), rarity="uncommon", **row)
    *others, last = data.effects
    last = last.model_copy(update={"params": {**last.params, "no_hit": 1}})
    return data.model_copy(update={"effects": (*others, last)})


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("form", ["bolt", "strike"])
def test_only_its_rule_works(
    monkeypatch: pytest.MonkeyPatch, force: Any, form: str, outcome: Outcome
) -> None:
    sim = awake("t_skill", data=bare(monkeypatch, form=form))
    fight(sim, "strike", "strike", foes=TWO)
    force(outcome)
    done = attack(sim, "t_skill")
    said, clean = done["result"]["summary"], outcome in CLEAN
    assert not of(done["events"], "foe_hit") and "hit and has" not in said
    assert ("It works on" in said) == clean and ("fails to take hold" in said) != clean
    assert len(the(sim).standing) == 2


def test_the_words_promise_no_hit(monkeypatch: pytest.MonkeyPatch) -> None:
    data = bare(monkeypatch)
    said = skill_words(awake("t_skill", data=data).state, data, data.skills[-1].id)
    assert "more foe" not in said

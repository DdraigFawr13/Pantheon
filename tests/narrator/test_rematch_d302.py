"""A returning person keeps their identity and the first settlement's history."""

from typing import Any

from pantheon.engine.checks import Outcome
from pantheon.narrator.loop import referee_prompt, scene_notes
from tests.engine.test_magic import force  # noqa: F401
from tests.engine.test_rest_skills_regions import turn
from tests.engine.test_settle import MARA, fight, paid, settle


def test_mem03_settlement_rematch(force: Any) -> None:  # noqa: F811
    sim = fight(MARA)
    for name, again in (("Mara Voss", False), ("MARA VOSS", True), ("Lena Moss", False)):
        if sim.state.fight is None:
            prompt = referee_prompt(sim.state, "I challenge the guard.")
            assert "distinct" in prompt and "same person" in prompt
            sim = turn(fight({**MARA, "name": name}, sim=turn(sim)))
        force(Outcome.TRIUMPH)
        settle(sim)
        assert not sim.state.fight
        assert bool(paid(sim)) != again
        assert ("no repeat settlement XP" in scene_notes(sim)) == again

"""Check the objective and the actual control effect reach the GM together."""

from pantheon.narrator.assemble import assemble
from scripts.tabletop_audit import opening
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import call, turn


def test_cover_is_not_an_automatic_rescue() -> None:
    sim = opening()
    call(
        sim,
        "start_fight",
        foes=[dict(name="Watchman", person=True, tier=1, threat="standard")],
        reason="Hold the landing while the skiff clears the steps",
    )
    sim = turn(sim)
    move = "I cast Conjure Net to give the ferry hand time to shove off."
    system, messages = assemble(sim.state, WORLD, [], move, turn=sim.turn)
    text = " ".join(block["text"] for block in system)
    assert move in messages[-1]["content"]
    assert "conjure_net" in text and "Watchman" in messages[-1]["content"]
    assert "Give the player the next choice as soon as the goal is within reach" in text

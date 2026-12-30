"""Session and API close simultaneous obligations in the same order."""

from pantheon.engine.rare_story_state import Errand
from pantheon.engine.state import TruthOwed
from pantheon.narrator import loop
from pantheon.ui.cli import session
from tests.engine.test_combat import fighting


def test_two_obligations_expire_together() -> None:
    api, cli = fighting(), fighting()
    for sim, close in [(api, loop.settle_turn), (cli, session.settle_turn)]:
        sim.turn = 8
        sim.state.truth_owed = TruthOwed(name="Test", question="Ready?", turn=7)
        sim.state.wonders.errand = Errand(task="fetch", about="test", back_at=1, back_turn=7)
        close(sim, "")
    kinds = [kind for kind, _ in api.events]
    assert kinds.index("wonder_shadow_told") < kinds.index("truth_closed")
    assert api.state.truth_owed is None
    assert api.events == cli.events
    assert api.state == cli.state
    assert api.rng.state() == cli.rng.state()

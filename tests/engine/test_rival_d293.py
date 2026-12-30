"""The other survivor follows the same campaign rules."""

import pytest

from pantheon.engine import companion, rival
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rejected
from pantheon.narrator.assemble import _rival_lines
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_companion import VALUES


def test_affinity_survivor() -> None:
    sim = _made(1100)
    rival.introduce(sim)
    state = sim.state
    pair = state.rival_affinities
    assert len(set(pair)) == 2 and set(pair) <= set(DATA.affinities.basic)
    assert not set(pair).intersection(state.affinities)
    assert state.rival_class is None and DATA.rival
    person = next(n for n in state.npcs if n.id == DATA.rival.id)
    for name in pair:
        assert name.title() in person.role and name.title() in _rival_lines(state, DATA)[0]
    count = len(sim.events)
    rival.introduce(sim)
    assert len(sim.events) == count
    with pytest.raises(Rejected, match="neutral"):
        companion.offer(sim, person.name, "blade", **VALUES)
    person.disposition, person.trust = "trusted", 80
    companion.offer(sim, person.name, "blade", **VALUES)
    assert state.companion is None
    companion.answer(sim, yes=True)
    assert companion.with_you(state) is person


def test_old_twin() -> None:
    state = GameState(ruleset="affinity", affinities={"arcane": 2, "conjuring": 2})
    apply_event(state, "rival_introduced", {"class_id": "gravewalker"})
    payload = dict(
        id="sorrel_calloway", name="Sorrel", role="rival, Gravewalker", tier=1, disposition="neutral", turn=1
    )
    apply_event(state, "npc_introduced", payload)
    assert state.rival_affinities == ["stone", "life"] and state.rival_class is None
    assert state.npcs[0].role == "rival, Stone and Life"
    assert payload["role"] == "rival, Gravewalker"


def test_new_twin_replay() -> None:
    from pantheon.engine.state import replay
    from scripts.tabletop_audit import opening

    sim = opening()
    rival.introduce(sim)
    assert sim.state.rival_affinities and sim.state.rival_class is None
    assert replay(sim.events) == sim.state

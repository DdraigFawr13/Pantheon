"""MA.S3b: an affinity's core kit comes free when it wakes, for a character made before D-214 (D-142)."""

from pantheon.engine.progression import absorb_shard
from pantheon.engine.state import GameState, apply_event
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_affinity_learning import _shard
from tests.engine.test_affinity_rite import from_before, made

assert WORLD.data is not None
DATA = WORLD.data
KITS = DATA.affinity_kits


def test_mas3b_rite_grants_both_kits() -> None:
    sim = from_before(made())
    state = sim.state
    assert len(state.affinities) == 2
    for name in state.affinities:
        for skill_id in KITS[name]:
            assert state.skills[skill_id] == 1 and state.skill_rarity[skill_id] == "common"
    gained = [p for t, p in sim.events if t == "skill_gained" and p.get("kit")]
    assert sorted(p["skill"] for p in gained) == sorted(s for a in state.affinities for s in KITS[a])
    assert all(p["kit"] in state.affinities for p in gained)


def test_mas3b_rite_offer_skips_held_skills() -> None:
    for seed in range(1, 8):  # Seed 8 wakes a third.
        sim = from_before(made(seed))
        state = sim.state
        assert len(state.skill_offers) == len(state.affinities)
        for offer in state.skill_offers:
            assert not set(offer) & set(state.skills), (seed, offer)


def test_mas3b_waking_later_brings_its_kit() -> None:
    sim = from_before(made())
    state = sim.state
    hidden = next(a for a in DATA.affinities.basic if a not in state.affinities)
    assert not set(KITS[hidden]) & set(state.skills)
    state.affinity_values[hidden] = 3
    before = len(sim.events)
    absorb_shard(sim, _shard(sim, "affinity", hidden))
    assert hidden in state.affinities
    for skill_id in KITS[hidden]:
        assert state.skills[skill_id] == 1
    new = sim.events[before:]
    kinds = [t for t, _ in new]
    assert kinds.index("affinity_woke") < kinds.index("skill_gained")  # The kit follows the waking.
    lines = ledger_lines(new, DATA)
    label = DATA.affinities.label(hidden)
    assert any(f"comes with {label}" in ln for ln in lines), lines


def test_mas3b_hidden_rise_brings_no_kit() -> None:
    """A value that rises but cannot wake (three awake at Tier 1) gives no kit (J2: hidden stays hidden)."""
    sim = from_before(made())
    state = sim.state
    third = next(a for a in DATA.affinities.basic if a not in state.affinities)
    state.affinity_values[third] = 3
    absorb_shard(sim, _shard(sim, "affinity", third))
    fourth = next(a for a in DATA.affinities.basic if a not in state.affinities)
    state.affinity_values[fourth] = 5
    held = dict(state.skills)
    absorb_shard(sim, _shard(sim, "affinity", fourth))
    assert fourth not in state.affinities and state.skills == held


def test_mas3b_held_kit_skill_is_not_given_twice() -> None:
    sim = from_before(made())
    state = sim.state
    hidden = next(a for a in DATA.affinities.basic if a not in state.affinities)
    first = KITS[hidden][0]
    sim.emit("skill_gained", {"skill": first, "rank": 3, "rarity": "common"})
    state.affinity_values[hidden] = 3
    absorb_shard(sim, _shard(sim, "affinity", hidden))
    assert state.skills[first] == 3 and state.skills[KITS[hidden][1]] == 1
    given = [p["skill"] for t, p in sim.events if t == "skill_gained" and p.get("kit") == hidden]
    assert given == [KITS[hidden][1]]


def test_mas3b_class_ruleset_gets_no_kits() -> None:
    sim = made(ruleset="classes")
    assert not [p for t, p in sim.events if t == "skill_gained" and p.get("kit")]
    assert not set(KITS["tide"]) & set(sim.state.skills)


def test_mas3b_kits_replay() -> None:
    sim = from_before(made())
    state = GameState()
    for type_, payload in sim.events:
        apply_event(state, type_, payload)
    assert state.skills == sim.state.skills and state.skill_offers == sim.state.skill_offers

"""MA.S3b: the cheap learnable basics (owner's round questions-core-2, 2026-12-14; D-142)."""

from pantheon.engine.commands import create_character
from pantheon.engine.progression import offer_taught_skill
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import CP_PER_SP, GameState
from pantheon.engine.timeline import Simulation
from tests.conftest import WORLD
from tests.engine.test_affinity_learning import _with_teacher
from tests.engine.test_affinity_rite import RULES, _choices, made
from tests.engine.test_rest_skills_regions import assert_replays, call, refused, turn

assert WORLD.data is not None
DATA = WORLD.data
BASICS = {s for ids in DATA.affinity_basics.values() for s in ids}


def test_mas3b_basic_taught_at_half_fee() -> None:
    sim = _with_teacher(["ember_keep"])
    purse = sim.state.purse_cp
    result = call(sim, "train", skill="ember_keep", days=3, teacher="Ilse Varrow", reason="by the fire")
    assert result["rank"] == 1 and sim.state.skills["ember_keep"] == 1
    assert purse - sim.state.purse_cp == 3 * 1 * CP_PER_SP  # 3 days at 1 silver, half the Common fee.
    sim = turn(sim)
    assert_replays(sim)


def test_mas3b_basic_needs_its_affinity() -> None:
    hidden = next(a for a in DATA.affinities.basic if a not in made().state.affinities and a != "flame")
    basic = DATA.affinity_basics[hidden][0]
    sim = _with_teacher(["ember_keep", basic])
    label = DATA.affinities.label(hidden)
    assert (
        refused(sim, "train", skill=basic, days=1, teacher="Ilse Varrow", reason="x") == f"needs {label} 10"
    )


def test_mas3b_rite_never_offers_basics() -> None:
    for seed in range(1, 13):
        for offer in made(seed).state.skill_offers:
            assert not set(offer) & BASICS, (seed, offer)


def test_mas3b_unwritten_offer_never_offers_basics() -> None:
    """The class ruleset's Unwritten start draws from the same pool: basics stay out of it."""
    for seed in range(1, 9):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
        create_character(sim, _choices(ruleset="classes"))
        for name in DATA.affinities.basic:
            offer_taught_skill(sim, name)
        for offer in sim.state.skill_offers:
            assert not set(offer) & BASICS, (seed, offer)

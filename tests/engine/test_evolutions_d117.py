"""ENG-07, D-117: the first Level 10 evolutions (batch 1) and evolved traits from their own rows."""

import shutil
from pathlib import Path

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import evolution_options
from pantheon.engine.traits import needs_attunement, skill_cost, trait_of
from pantheon.world.loader import CanonError, load_data
from tests.engine.test_traits import DATA, FIRE_BOLT, chance, fight, of_class, steady

BATCH_1 = {"sellsword": 3, "cutpurse": 3, "elementalist": 4, "votary": 3, "hexer": 3}
WORLD_DATA = Path(__file__).resolve().parents[2] / "world" / "data"


def test_eng07_d117_batch_1_gives_each_class_its_options_with_a_trait_row() -> None:
    counts: dict[str, int] = {}
    for e in DATA.evolutions:
        counts[e.from_class] = counts.get(e.from_class, 0) + 1
        assert e.id in DATA.combat.traits, e.id
        assert e.trait.startswith(DATA.combat.traits[e.id].name + ":"), e.id
    assert {c: counts[c] for c in BATCH_1} == BATCH_1  # Later batches add other classes (D-122).


def test_eng07_d117_every_batch_1_class_has_one_open_option_on_a_stat() -> None:
    for cls in BATCH_1:
        opens = [e for e in DATA.evolutions if e.from_class == cls and e.needs_stat]
        assert len(opens) == 1 and not opens[0].needs_affinity and opens[0].needs_oath is None, cls


def test_eng07_d117_options_unlock_from_stat_affinity_and_oath() -> None:
    state = of_class("sellsword").state
    state.stats["agility"] = 39
    assert [e.id for e in evolution_options(state, DATA)] == ["swordmaster"]  # D-134: the open option stays.
    state.stats["agility"] = 40
    state.affinities["flame"] = 2
    state.oaths.append("held_line")
    assert [e.id for e in evolution_options(state, DATA)] == ["swordmaster", "emberblade", "shieldwarden"]


def test_eng07_d117_an_evolved_class_runs_its_own_trait_row() -> None:
    sim = steady(fight(of_class("sellsword")), hits=99)
    sim.state.class_id = "swordmaster"
    for expected in (5, 10, 15, 20, 25, 25):
        sim.state.wounds = 0
        resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS)
        assert sim.state.fight is not None and sim.state.fight.momentum == expected
        steady(sim)


def test_eng07_d117_an_evolved_trait_adds_its_bonus_and_keeps_the_base() -> None:
    sim = fight(of_class("sellsword", "fire_bolt"))
    base_cost = skill_cost(sim.state, sim.rules.data, FIRE_BOLT)
    sim.state.class_id = "emberblade"
    assert skill_cost(sim.state, sim.rules.data, FIRE_BOLT) == base_cost * 80 // 100
    trait = trait_of(sim.state, sim.rules.data)
    assert trait is not None and trait.attack_bonus_cap == 15
    guard = {"move": "guard", "stat": "vigor"}
    sim.state.wounds = sim.state.max_hp // 2 + 1
    sim.state.class_id = "sellsword"
    hurt = chance(sim, guard)
    sim.state.class_id = "shieldwarden"
    assert chance(sim, guard) == hurt + 10


def test_eng07_d117_an_evolved_elementalist_keeps_its_attunement() -> None:
    sim = of_class("elementalist")
    sim.state.attunement = "flame"
    sim.state.class_id = "stormbrand"
    assert not needs_attunement(sim.state, sim.rules.data)
    trait = trait_of(sim.state, sim.rules.data)
    assert trait is not None and trait.attuned_bonus == 10


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        (
            "from_class: hexer\n  primary: presence\n  secondary: resolve",
            "from_class: nobody\n  primary: presence\n  secondary: resolve",
            "unknown base class nobody",
        ),
        ("needs_oath: last_rest", "needs_oath: no_oath", "unknown Oath no_oath"),
        ("needs_affinity: {light: 2}", "needs_affinity: {dusk: 2}", "unknown affinity dusk"),
        ("needs_stat: {resolve: 45}", "needs_stat: {luck: 45}", "unknown stat luck"),
    ],
)
def test_d117_the_loader_refuses_a_bad_evolution(tmp_path: Path, old: str, new: str, problem: str) -> None:
    folder = tmp_path / "data"
    shutil.copytree(WORLD_DATA, folder)
    path = folder / "evolutions.yaml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(CanonError, match=problem):
        load_data(folder)

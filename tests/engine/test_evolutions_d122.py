"""ENG-07, D-122: Level 10 evolutions batch 2 (Warden, Reaver, Wayfinder, Cantor, Arcanist)."""

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import evolution_options
from tests.engine.test_traits import DATA, STORM_BOLT, chance, fight, of_class, steady

BATCH_2 = {"warden": 3, "reaver": 3, "wayfinder": 3, "cantor": 3, "arcanist": 3}


def test_eng07_d122_batch_2_gives_each_class_open_hybrid_and_oath_options() -> None:
    for cls, count in BATCH_2.items():
        rows = [e for e in DATA.evolutions if e.from_class == cls]
        assert len(rows) == count, cls
        assert [bool(e.needs_stat) for e in rows] == [True, False, False], cls
        assert [bool(e.needs_affinity) for e in rows] == [False, True, False], cls
        assert rows[2].needs_oath is not None, cls
        for e in rows:
            assert e.trait.startswith(DATA.combat.traits[e.id].name + ":"), e.id


def test_eng07_d122_warden_options_unlock_from_stat_affinity_and_oath() -> None:
    state = of_class("warden").state
    state.stats["resolve"] = 44
    assert [e.id for e in evolution_options(state, DATA)] == ["stonewall"]  # D-134: the open option stays.
    state.stats["resolve"] = 45
    state.affinities["iron"] = 2
    state.oaths.append("held_line")
    assert [e.id for e in evolution_options(state, DATA)] == ["stonewall", "ironwall", "vowshield"]


def test_eng07_d122_bloodsworn_halves_blood_up_cost() -> None:
    sim = fight(of_class("reaver"))
    guard = {"move": "guard", "stat": "vigor"}
    sim.state.wounds = sim.state.max_hp // 2 + 1
    hurt = chance(sim, guard)
    sim.state.class_id = "bloodsworn"
    assert chance(sim, guard) == hurt + 5


def _volley(class_id: str) -> list[int]:
    """A Bolt spell rides the attack move (forms.yaml), so Momentum counts it with no new rule."""
    sim = steady(fight(of_class("arcanist", "storm_bolt")), hits=99)
    sim.state.class_id = class_id
    built = []
    for _ in range(4):
        sim.state.wounds = 0
        resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS, STORM_BOLT)
        assert sim.state.fight is not None
        built.append(sim.state.fight.momentum)
        steady(sim)
    return built


def test_eng07_d122_boltcaster_builds_momentum_on_bolts_up_to_15() -> None:
    assert _volley("boltcaster") == [5, 10, 15, 15]
    assert _volley("magister") == [0, 0, 0, 0]


def test_eng07_d122_spellshield_defends_unarmoured_with_intellect() -> None:
    sim = fight(of_class("arcanist"))
    sim.state.stats["intellect"] = 60
    guard = {"move": "guard", "stat": "agility"}
    plain = chance(sim, guard)
    sim.state.class_id = "spellshield"
    assert chance(sim, guard) > plain

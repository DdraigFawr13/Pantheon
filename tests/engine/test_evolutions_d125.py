"""ENG-07, D-125: Level 10 evolutions batch 3 (Spellblade, Wildblood, Seer, Inquisitor, Fistsworn)."""

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import evolution_options
from pantheon.engine.tools import apply_tool
from tests.engine.test_traits import ATTACK, DATA, chance, fight, of_class

BATCH_3 = {"spellblade": 3, "wildblood": 3, "seer": 3, "inquisitor": 3, "fistsworn": 3}


def test_eng07_d125_batch_3_gives_each_class_open_hybrid_and_oath_options() -> None:
    for cls, count in BATCH_3.items():
        rows = [e for e in DATA.evolutions if e.from_class == cls]
        assert len(rows) == count, cls
        assert [bool(e.needs_stat) for e in rows] == [True, False, False], cls
        assert [bool(e.needs_affinity) for e in rows] == [False, True, False], cls
        assert rows[2].needs_oath is not None, cls
        for e in rows:
            assert e.trait.startswith(DATA.combat.traits[e.id].name + ":"), e.id


def test_eng07_d125_inquisitor_options_unlock_from_stat_affinity_and_oath() -> None:
    state = of_class("inquisitor").state
    state.stats["intellect"] = 44
    assert [e.id for e in evolution_options(state, DATA)] == ["arbiter"]  # D-134: the open option stays.
    state.stats["intellect"] = 45
    state.affinities["mind"] = 2
    state.oaths.append("open_hand")
    assert [e.id for e in evolution_options(state, DATA)] == ["arbiter", "confessor", "lawsworn"]


def test_eng07_d125_lawsworn_marks_from_the_first_exchange() -> None:
    sim = fight(of_class("inquisitor"))
    plain = chance(sim, ATTACK)
    sim.state.class_id = "lawsworn"
    assert chance(sim, ATTACK) == plain + 10
    sim.state.class_id = "arbiter"
    assert chance(sim, ATTACK) == plain
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    sim.state.class_id = "inquisitor"
    studied = chance(sim, ATTACK)
    sim.state.class_id = "arbiter"
    assert chance(sim, ATTACK) == studied + 5


def test_eng07_d125_surgeborn_surge_costs_less_hp() -> None:
    sim = fight(of_class("wildblood", "storm_bolt"))
    sim.state.class_id = "surgeborn"
    hp = sim.state.hp
    move = {"move": "guard", "stat": "intellect", "skill": "storm_bolt", "pay_with_hp": True}
    assert apply_tool(sim, "fight_move", move).accepted
    surge = next(p for t, p in sim.events if t == "effect_applied" and p["source"] == "surge")
    assert surge["amount"] == 16 and sim.state.hp <= hp - 16


def test_eng07_d125_starseer_defends_unarmoured_with_presence() -> None:
    sim = fight(of_class("seer"))
    sim.state.stats["presence"] = 60
    guard = {"move": "guard", "stat": "agility"}
    plain = chance(sim, guard)
    sim.state.class_id = "starseer"
    assert chance(sim, guard) > plain

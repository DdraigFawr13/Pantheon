"""ENG-07, D-127: Level 10 evolutions batch 5 (Wildkin, Skinchanger, Hearthwright, Runesmith, Gearwright)."""

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import evolution_options
from pantheon.engine.tools import apply_tool
from tests.engine.test_traits import ATTACK, DATA, chance, fight, of_class, steady

BATCH_5 = ("wildkin", "skinchanger", "hearthwright", "runesmith", "gearwright")


def test_eng07_d127_batch_5_gives_each_class_open_hybrid_and_oath_options() -> None:
    for cls in BATCH_5:
        rows = [e for e in DATA.evolutions if e.from_class == cls]
        assert len(rows) == 3, cls
        assert [bool(e.needs_stat) for e in rows] == [True, False, False], cls
        assert [bool(e.needs_affinity) for e in rows] == [False, True, False], cls
        assert rows[2].needs_oath is not None, cls
        for e in rows:
            assert e.trait.startswith(DATA.combat.traits[e.id].name + ":"), e.id


def test_eng07_d127_every_base_class_now_has_evolutions() -> None:
    evolved = {e.from_class for e in DATA.evolutions}
    assert {c.id for c in DATA.classes} <= evolved


def test_eng07_d127_hearthwright_evolutions_keep_fusing_from_two_fragments() -> None:
    for e in DATA.evolutions:
        if e.from_class == "hearthwright":
            assert DATA.class_of(e.id) is not None and DATA.class_of(e.id).fragments_to_fuse == 2, e.id  # type: ignore[union-attr]


def test_eng07_d127_skinchanger_options_unlock_from_stat_affinity_and_oath() -> None:
    state = of_class("skinchanger").state
    state.stats["vigor"] = 44
    assert [e.id for e in evolution_options(state, DATA)] == ["primal"]  # D-134: the open option stays.
    state.stats["vigor"] = 45
    state.affinities["growth"] = 2
    state.oaths.append("long_hunt")
    assert [e.id for e in evolution_options(state, DATA)] == ["primal", "thornback", "bloodfang"]


def test_eng07_d127_primal_beast_form_gives_fifteen() -> None:
    sim = fight(of_class("skinchanger"))
    guard = {"move": "guard", "stat": "agility"}
    plain = chance(sim, guard)
    assert chance(sim, {**guard, "trait": True}) == plain + 10
    sim.state.class_id = "primal"
    assert chance(sim, {**guard, "trait": True}) == plain + 15


def test_eng07_d127_thornback_keeps_beast_form_and_hardens_when_hurt() -> None:
    sim = fight(of_class("skinchanger"))
    sim.state.class_id = "thornback"
    guard = {"move": "guard", "stat": "agility"}
    plain = chance(sim, guard)
    assert chance(sim, {**guard, "trait": True}) == plain + 10
    sim.state.wounds = sim.state.max_hp * 2 // 3
    assert chance(sim, guard) == plain + 10


def test_eng07_d127_mechanist_snares_one_foe_once_per_fight() -> None:
    sim = fight(of_class("gearwright"))
    plain = chance(sim, ATTACK)
    snaring = {**ATTACK, "trait": True}
    assert not apply_tool(sim, "fight_move", snaring).accepted  # The base Gearwright has no fight trait.
    sim.state.class_id = "mechanist"
    assert chance(sim, snaring) == plain + 10
    assert apply_tool(sim, "fight_move", snaring).accepted
    assert sim.state.fight is not None and sim.state.fight.cursed == "f1"


def test_eng07_d127_forgemaster_builds_momentum_and_its_base_does_not() -> None:
    for class_id, built in (("forgemaster", [5, 10, 15, 15]), ("runesmith", [0, 0, 0, 0])):
        sim = steady(fight(of_class("runesmith")), hits=99)
        sim.state.class_id = class_id
        seen = []
        for _ in range(4):
            sim.state.wounds = 0
            resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS)
            assert sim.state.fight is not None
            seen.append(sim.state.fight.momentum)
            steady(sim)
        assert seen == built, class_id


def test_eng07_d127_alchemist_keeps_kitcraft_and_adds_medicine() -> None:
    sim = of_class("hearthwright")
    mend = {"stat": "intellect", "category": "medicine"}
    make = {"stat": "intellect", "category": "craft"}
    plain_mend, plain_make = chance(sim, mend), chance(sim, make)
    sim.state.class_id = "alchemist"
    assert chance(sim, mend) == plain_mend + 10
    assert chance(sim, make) == plain_make

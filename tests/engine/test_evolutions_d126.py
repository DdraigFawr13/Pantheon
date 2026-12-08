"""ENG-07, D-126: Level 10 evolutions batch 4 (Oathknight, Marshal, Riftwalker, Gravewalker, Greenwarden)."""

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.progression import evolution_options
from pantheon.engine.tools import apply_tool
from tests.engine.test_traits import ATTACK, DATA, chance, fight, of_class, steady

BATCH_4 = {"oathknight": 3, "marshal": 3, "riftwalker": 3, "gravewalker": 3, "greenwarden": 3}


def test_eng07_d126_batch_4_gives_each_class_open_hybrid_and_oath_options() -> None:
    for cls, count in BATCH_4.items():
        rows = [e for e in DATA.evolutions if e.from_class == cls]
        assert len(rows) == count, cls
        assert [bool(e.needs_stat) for e in rows] == [True, False, False], cls
        assert [bool(e.needs_affinity) for e in rows] == [False, True, False], cls
        assert rows[2].needs_oath is not None, cls
        for e in rows:
            assert e.trait.startswith(DATA.combat.traits[e.id].name + ":"), e.id


def test_eng07_d126_oathknight_options_unlock_from_stat_rare_affinity_and_oath() -> None:
    state = of_class("oathknight").state
    state.stats["vigor"] = 44
    assert [e.id for e in evolution_options(state, DATA)] == ["paragon"]  # D-134: the open option stays.
    state.stats["vigor"] = 45
    state.affinities["binding"] = 2
    state.oaths.append("open_hand")
    assert [e.id for e in evolution_options(state, DATA)] == ["paragon", "chainbearer", "sentinel"]


def test_eng07_d126_paragon_builds_momentum_and_its_base_does_not() -> None:
    for class_id, built in (("paragon", [5, 10, 15, 15]), ("oathknight", [0, 0, 0, 0])):
        sim = steady(fight(of_class("oathknight")), hits=99)
        sim.state.class_id = class_id
        seen = []
        for _ in range(4):
            sim.state.wounds = 0
            resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS)
            assert sim.state.fight is not None
            seen.append(sim.state.fight.momentum)
            steady(sim)
        assert seen == built, class_id


def test_eng07_d126_witherthorn_rots_one_foe_once_per_fight() -> None:
    sim = fight(of_class("greenwarden"))
    plain = chance(sim, ATTACK)
    rotting = {**ATTACK, "trait": True}
    assert not apply_tool(sim, "fight_move", rotting).accepted  # The base Greenwarden has no fight trait.
    sim.state.class_id = "witherthorn"
    assert chance(sim, rotting) == plain + 10
    assert apply_tool(sim, "fight_move", rotting).accepted
    assert sim.state.fight is not None and sim.state.fight.cursed == "f1"


def test_eng07_d126_phantom_doubles_the_first_unseen_strike() -> None:
    sim = steady(fight(of_class("riftwalker"), ambush=True))
    sim.state.class_id = "phantom"
    assert resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS)["hits"] == 2
    plain = steady(fight(of_class("riftwalker"), ambush=True))
    assert resolve_exchange(plain, "attack", "f1", Outcome.SUCCESS)["hits"] == 1


def test_eng07_d126_briarheart_defends_unarmoured_with_resolve() -> None:
    sim = fight(of_class("greenwarden"))
    sim.state.stats["resolve"] = 60
    guard = {"move": "guard", "stat": "agility"}
    plain = chance(sim, guard)
    sim.state.class_id = "briarheart"
    assert chance(sim, guard) > plain


def test_eng07_d126_strategos_commands_with_persuasion() -> None:
    sim = of_class("marshal")
    talk = {"stat": "presence", "category": "persuasion"}
    plain = chance(sim, talk)
    sim.state.class_id = "strategos"
    assert chance(sim, talk) == plain + 10

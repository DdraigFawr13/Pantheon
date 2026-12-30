"""A blade held for a single exchange. Attack past a guard or take the mana."""

from typing import Any

from pantheon.engine import mastery
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GrownSkill
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_arcane import given, spent
from tests.engine.own.test_force import use, wait
from tests.engine.own.test_joined_new import chips, ready
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_own import struck
from tests.test_effects import armed

__all__ = ["force"]


def test_eng01_held_edge_guard_then_attack(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = ready("held_edge")
    use(sim, "held_edge")
    assert "Held Edge" in chips(sim)
    done = move(armed(sim, "guard"), move="attack", target="f1")
    assert struck(done) == 2
    assert "Held Edge" not in chips(sim)
    assert not any(e.get("reason") == "Held Edge" for e in of(done["events"], "pools_restored"))
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0


def test_eng01_held_edge_recovers_once_if_unused(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = ready("held_edge")
    use(sim, "held_edge")
    restored = of(wait(sim)["events"], "pools_restored")
    assert [e["mana"] for e in restored if e.get("reason") == "Held Edge"] == [8]
    assert "Held Edge" not in chips(sim)
    assert not any(e.get("reason") == "Held Edge" for e in of(wait(sim)["events"], "pools_restored"))


def trained(skill: str) -> Simulation:
    sim = ready(skill)
    sim.state.level = 11
    sim.state.skill_growth[skill] = GrownSkill(ways=["stronger", "stronger"])
    return sim


def test_mastery_needs_tier_and_two_permanent_choices() -> None:
    sim = trained("mana_blade")
    state = sim.state
    state.level = 10
    assert "Unlocks at Tier 2" in str(skill_card(state, DATA, "mana_blade"))
    assert not mastery.ready(state, "mana_blade")
    state.level = 11
    assert "Deep Draw · Active" in str(skill_card(state, DATA, "mana_blade"))
    state.skill_growth["mana_blade"].ways.pop()
    assert not mastery.ready(state, "mana_blade")


def test_staff_is_a_fourth_shape_that_takes_its_turn(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = trained("conjure_weapon")
    sim.emit("pool_paid", {"pool": "stamina", "amount": 10, "reason": "test"})
    done = use(sim, "conjure_weapon", "attack", choice="staff")
    assert any(
        e.get("reason") == "Walking Staff" and e["stamina"] == 5 for e in of(done["events"], "pools_restored")
    )
    assert sim.state.fight and sim.state.fight.own_words["shape"] == "staff"


def test_deep_draw_tests_reserve_before_normal_refund(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = trained("mana_blade")
    spent(sim, sim.state.max_mana - sim.state.max_mana // 4)
    done = use(sim, "mana_blade", "attack")
    assert given(done, "Deep Draw") == 4
    again = use(sim, "mana_blade", "attack")
    assert not any(e.get("reason") == "Deep Draw" for e in of(again["events"], "pools_restored"))


def test_recall_does_not_stack_with_the_unused_refund(force: Any) -> None:
    sim = trained("held_edge")
    force(Outcome.SUCCESS)
    use(sim, "held_edge")
    force(Outcome.FAILURE)
    done = move(armed(sim, "guard"), move="attack", target="f1")
    assert given(done, "Recall") == 4
    assert not any(e.get("reason") == "Held Edge" for e in of(done["events"], "pools_restored"))


def test_held_edge_can_be_offered_once_both_sides_are_learned() -> None:
    from pantheon.engine import own_paths
    from tests.engine.test_own import awake

    state = awake("conjure_weapon", "mana_blade").state
    state.affinities = {"conjuring": 1, "arcane": 1}
    assert "held_edge" in {s.id for s in own_paths.joinable(state, DATA)}
    del state.skills["mana_blade"]
    assert "held_edge" not in {s.id for s in own_paths.joinable(state, DATA)}

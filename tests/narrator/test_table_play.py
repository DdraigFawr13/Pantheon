"""The guidance for a decision uses the same facts as the moves."""

from pantheon.engine.own.conjuring import SHAPE
from pantheon.engine.state import WALLED
from pantheon.narrator.assemble import due_material
from pantheon.narrator.foe_moves import words
from tests.conftest import WORLD
from tests.engine.test_own import DATA, facing
from tests.engine.test_trust import PROMISE, call, friend_and_foe, meet, next_day
from tests.narrator.test_foe_moves_d232 import facing as field
from tests.narrator.test_skill_lines import played
from tests.test_effects import armed


def test_hammer_is_a_real_choice_only_when_available() -> None:
    state = armed(facing("conjure_weapon"), "guard").state
    before = state.model_dump_json()
    assert "choice hammer" in words(state, DATA)
    assert state.model_dump_json() == before
    assert state.fight
    state.fight.own_words[SHAPE] = "hammer"
    assert "choice hammer" not in words(state, DATA)
    state.fight.own_words.clear()
    state.mana_spent = state.max_mana
    assert "choice hammer" not in words(state, DATA)


def test_fight_tracks_the_two_sides_of_a_wall() -> None:
    state = field(played("water_lash"), ("strike", None), ("heavy", None))
    assert state.fight
    state.fight.foes[1].own[WALLED] = 1
    brief = due_material(state, WORLD)
    assert "behind a wall, out of reach" in brief and "targets within reach now: f1." in brief
    assert "f2" not in words(state, DATA)
    state.fight.foes[1].own.clear()
    assert "targets within reach" not in due_material(state, WORLD)
    assert "f2" in words(state, DATA)


def test_deed_behind_a_visit_is_visible_with_the_invitation() -> None:
    sim = next_day(friend_and_foe())
    line = next(x for x in due_material(sim.state, WORLD).splitlines() if "Unasked: Ode" in x)
    assert "burned the toll-book" in line and "shared your bread" not in line


def test_only_open_promises_name_the_stake() -> None:
    sim = meet("friendly")
    call(sim, "register_hook", **PROMISE)
    assert "bring back the rope" in due_material(sim.state, WORLD)
    sim.state.hooks[-1].resolved = True
    assert "promised tam to bring back" not in due_material(sim.state, WORLD).lower()

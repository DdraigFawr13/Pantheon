"""D-271. A skill should do in play what the player saw on its card."""

from typing import Any

from pantheon.engine.checks import Outcome
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.test_adapted_s8 import use
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_own import awake, facing
from tests.test_effects import armed

__all__ = ["force"]


def test_wellspring_previews_what_will_clear_in_order(force: Any) -> None:
    name = "t2_elementalist_wellspring"
    sim = facing(name)
    state = sim.state
    state.level = 11
    state.exhausted = True
    state.wounds = 15
    state.strains = {"resolve": 3, "vigor": 4, "agility": 4}
    before = state.model_dump_json()
    assert "Would clear now: exhaustion, Agility strain and Vigor strain." in str(
        skill_card(state, DATA, name)
    )
    assert state.model_dump_json() == before
    force(Outcome.SUCCESS)
    result = move(armed(sim, "guard"), move="cast", skill=name)
    assert [p["stat"] for p in of(result["events"], "backlash_cleansed")] == [None, "agility", "vigor"]
    assert state.strains == {"resolve": 3}
    assert "Would clear now: Resolve strain." in str(skill_card(state, DATA, name))


def test_acid_eats_a_lock_in_a_scene_and_breaks_a_block_in_combat(force: Any) -> None:
    force(Outcome.SUCCESS)
    line = use(awake("acid"), "acid", "the brass lock")["result"]["summary"]
    assert "without a sound" in line and "the brass lock" in line
    sim = facing("acid")
    move(armed(sim), move="attack", target="f1", skill="acid")
    assert sim.state.fight and sim.state.fight.foes[0].conditions.get("sundered")


def test_reveal_and_listening_are_visible_on_the_table_and_in_the_brief() -> None:
    from pantheon.narrator.assemble import _skill_lines

    examples = {
        "pinned_in_light": ("turn invisible", "turn invisible"),
        "x_inquisitor_mark_of_judgement": ("run away or lie", "run away or lie"),
        "wall_of_noon": ("Nothing near you can hide", "nothing near you can hide"),
        "read_the_air": ("every voice and step", "every voice and step"),
    }
    state = awake(*examples).state
    brief = _skill_lines(state, DATA)
    for name, (shown, told) in examples.items():
        assert shown in str(skill_card(state, DATA, name))
        assert any(name in line and told in line for line in brief)

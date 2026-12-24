"""D-201: the narrator is told what each skill is called and does, which paths are carried, and what the fight
stands on. Before it saw bare ids (`stoop` for Dive Strike) and nothing of ground laid turns ago."""

from pathlib import Path

from pantheon.engine.state import GameState, replay
from pantheon.evals.scenario import load_suite
from pantheon.narrator.assemble import due_material, state_view
from pantheon.narrator.loop import numbers_in
from pantheon.world.loader import load_world

WORLD = load_world(Path(__file__).parents[2] / "world")
ROWS = {s.id: s for s in load_suite(Path(__file__).parents[2] / "evals")}


def played(*skills: str, ruleset: str = "affinity") -> GameState:
    given = [(g.type, g.payload) for g in ROWS["paths"].given if g.type != "skill_gained"]
    learned = [("skill_gained", {"skill": s, "rank": 1, "rarity": "common"}) for s in skills]
    state = replay([*given, *learned])
    state.ruleset = ruleset
    return state


def test_nar02_each_skill_has_its_name_move_and_words() -> None:
    due = due_material(played("stoop", "y_whisper"), WORLD)
    assert "stoop is Dive Strike (attack): Drop on a foe" in due
    assert "y_whisper is Whisper (outside fights)" in due
    assert "The character's skills" not in due_material(played(), WORLD)


def test_nar04_a_skills_numbers_are_not_the_proses_to_quote() -> None:
    state = played("leave_the_ground")
    assert "+15 defence" in due_material(state, WORLD)
    view = state_view(state, WORLD.data)
    assert view["skills"] == {"leave_the_ground": 1} and "15 defence" not in str(view)
    assert numbers_in(view) == numbers_in(state_view(played(), WORLD.data)) | {1}


def test_nar02_the_paths_say_which_two_are_carried() -> None:
    due = due_material(played("slip_away", "stoop", "wind_catch"), WORLD)
    assert "Hidden (carried): " in due and "Momentum (carried): " in due
    assert "On the Wind (not carried): " in due
    assert "The character's paths" not in due_material(played("stoop", ruleset="class"), WORLD)

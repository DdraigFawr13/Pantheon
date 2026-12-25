"""MF10.S4 (D-232 (6)): before a fight's choices are written, the narrator is told what the foes show next and
which skills answer it. In the playtest a crab was on its guard and Returning Blade, which ignores one, was
left off the buttons."""

import re
from typing import Any

from pantheon.engine.state import Fight, Foe, GameState
from pantheon.llm.client import LLMReply
from pantheon.narrator import foe_moves
from pantheon.narrator.foe_moves import words
from pantheon.narrator.loop import SCRIBE_PROMPT, SUGGEST_PROMPT
from tests.conftest import WORLD
from tests.narrator.test_loop import CHECK, PROSE, SUGGEST, run
from tests.narrator.test_skill_lines import played

DATA = WORLD.data
assert DATA is not None


def facing(state: GameState, *foes: tuple[str, str | None]) -> GameState:
    """A fight with a foe for each shown move and element, and mana and stamina to spare."""
    state.stats = {s: 40 for s in ("vigor", "agility", "intellect", "resolve", "presence")}
    state.fight = Fight(
        foes=[
            Foe(id=f"f{n}", name="Crab", tier=1, threat="standard", hits_left=2, intent=i, affinity=a)
            for n, (i, a) in enumerate(foes, 1)
        ]
    )
    return state


def test_nar02_the_skills_that_get_past_a_guard_are_named_by_their_id() -> None:
    said = words(facing(played("returning_blade", "drag_by_the_mail"), ("guard", None)), DATA)
    assert (
        "f1 (Crab) is on its guard" in said and "past the guard: Returning Blade (returning_blade)." in said
    )
    assert "drag_by_the_mail" not in said


def test_nar02_with_nothing_that_gets_past_a_guard_the_turn_is_free() -> None:
    state = facing(played("returning_blade", "drag_by_the_mail"), ("guard", None))
    state.cooldowns = {"returning_blade": 2}  # Resting, so it is no answer now.
    said = words(state, DATA)
    assert "no attack skill ready now gets past it" in said and "returning_blade" not in said


def test_nar02_a_heavy_blow_and_a_weakness_have_their_answers() -> None:
    said = words(facing(played("water_lash"), ("heavy", None), ("strike", "flame"), ("strike", None)), DATA)
    assert "f1 (Crab) shows a heavy blow: guard against it" in said
    assert "f2 (Crab) it is weak to Water Lash (water_lash)." in said and "f3" not in said


def test_nar02_nothing_is_said_when_there_is_nothing_to_answer() -> None:
    assert words(played("water_lash"), DATA) == ""
    assert words(facing(played("water_lash"), ("strike", None)), DATA) == ""


def test_nar04_the_words_hold_for_hits_and_for_hp() -> None:
    """MF9.S3 turns a foe's hits into HP, so these name neither."""
    said = words(facing(played("returning_blade"), ("guard", "flame"), ("heavy", None)), DATA)
    assert said and not re.search(r"\bhits?\b|\bHP\b", said)


def test_nar02_the_scribe_step_asks_for_the_best_answer_and_the_full_worth() -> None:
    for prompt in (SCRIBE_PROMPT, SUGGEST_PROMPT):
        assert "best answer to what the foes show next" in prompt
    assert "the character's own plan weakened first" in SCRIBE_PROMPT


def test_nar02_the_words_reach_the_step_that_writes_the_choices(monkeypatch: Any) -> None:
    monkeypatch.setattr(foe_moves, "words", lambda *_a: "[What the foes show next.]")
    _, client = run([CHECK, LLMReply(text=PROSE), SUGGEST])
    referee, narrator, scribe = (str(c["messages"][-1]["content"]) for c in client.calls)
    assert "[What the foes show next.]" in scribe
    assert "[What the foes show next.]" not in referee + narrator

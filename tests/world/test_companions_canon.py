"""MF.S6b (D-170): the stories companions carry. They are kept from the owner, so no test names one: a failure
gives the id of the story to look at, and nothing more."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.world.companions import StoryError, load_companions, story_problems
from pantheon.world.schemas import CompanionStory
from tests.conftest import WORLD, WORLD_DIR

assert WORLD.data is not None and WORLD.data.companions is not None
STORIES = WORLD.data.companion_stories
RULES = WORLD.data.companions


def test_mf_s6_there_are_enough_stories_and_they_fit_the_rules() -> None:
    assert len(STORIES) >= 12 and story_problems(STORIES) == []
    same = load_companions(WORLD_DIR / "companions") == (STORIES, WORLD.data.written_people)
    assert same, "the loaded stories differ"  # A bare comparison would print them.


def test_mf_s6_every_style_and_value_has_two_stories_so_a_second_companion_still_gets_one_that_fits() -> None:
    for style in RULES.styles:
        for value in (*RULES.values.cares, *RULES.values.cannot_stand):
            fitting = [s.id for s in STORIES if style in s.styles and value in s.values]
            assert len(fitting) >= 2, (style, value)


def test_mf_s6_every_step_is_short_and_says_how_it_ends_well() -> None:
    for story in STORIES:
        for step in story.steps:
            assert 8 <= len(step.hook.split()) <= 60 and 5 <= len(step.way.split()) <= 40, story.id


def broken(**change: Any) -> CompanionStory:
    first = STORIES[0]
    step = first.steps[0].model_copy(update=change)
    return first.model_copy(update={"steps": (step, *first.steps[1:])})


@pytest.mark.parametrize(
    ("stories", "said"),
    [
        ((STORIES[0], STORIES[0]), "used twice"),
        ((broken(hook="{town} calls."),), "cannot use {town}"),
        ((broken(way="They wait 3 days."),), "numbers in words"),
        ((broken(way="They wait {"),), "step 1: "),
    ],
)
def test_wld03_the_loader_names_what_is_wrong(stories: tuple[CompanionStory, ...], said: str) -> None:
    assert any(said in p for p in story_problems(stories))


def test_wld03_a_bad_file_stops_the_load(tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text("stories: [{id: x}]", encoding="utf-8")
    with pytest.raises(StoryError, match="bad.yaml: stories.0.styles: missing"):
        load_companions(tmp_path)
    (tmp_path / "bad.yaml").write_text("stories: [{hook: 'kept from the owner]", encoding="utf-8")
    with pytest.raises(StoryError, match="cannot be read at line 1") as caught:
        load_companions(tmp_path)
    assert "kept from" not in str(caught.value)
    (tmp_path / "bad.yaml").write_text(
        "stories:\n- {id: x, styles: [blade], values: [lies], steps: ["
        + ", ".join(["{hook: 'All 3 of {name}', way: w}"] * 3)
        + "]}",
        encoding="utf-8",
    )
    with pytest.raises(StoryError, match="numbers in words"):
        load_companions(tmp_path)

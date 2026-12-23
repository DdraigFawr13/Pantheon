"""MF.S6b (D-170): the stories companions carry. They are kept from the owner, so no test names one: a failure
gives the id of the story to look at, and nothing more."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.world.companions import StoryError, load_companions, people_problems, story_problems
from pantheon.world.schemas import CompanionStory
from tests.conftest import WORLD, WORLD_DIR
from tests.engine.test_written_companions import made_up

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


def _people(*changes: dict[str, Any]) -> list[str]:
    """What the loader says of three made-up people, the first few changed."""
    assert WORLD.data is not None
    people = [
        made_up(name, style).model_copy(update=changes[n] if n < len(changes) else {})
        for n, (name, style) in enumerate((("Zefir Quoll", "shield"), ("Ibbe Marl", "blade"), ("Oda Fen", "mender")))
    ]
    return people_problems(WORLD.data.model_copy(update={"written_people": tuple(people)}))


def test_wld03_made_up_people_fit_the_rules() -> None:
    assert WORLD.data is not None
    assert _people() == [] and people_problems(WORLD.data) == []


GOES = made_up("Zefir Quoll", "shield", a_kept="goes", b_failed="goes")


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"name": "Edric Pell"}, "person 1: the name is taken"),
        ({"name": "Marl"}, "person 2: the name is taken"),
        ({"id": "ibbe_marl"}, "people: id used twice"),
        ({"id": STORIES[0].id}, "person 1: the id is taken"),
        ({"voice": "in a secret voice, 3 times"}, "person 1: write numbers in words"),
        ({"word": "{name} is a secret"}, "person 1: write the name out, without braces"),
        ({"after": GOES.after}, "person 1: no way through leaves them staying"),
        ({"style": "blade"}, "people: nobody is a shield"),
    ],
)
def test_loader_errors_show_no_words(change: dict[str, Any], said: str) -> None:
    problems = _people(change)
    assert problems == [said] and "secret" not in str(problems)


@pytest.mark.parametrize(
    "text",
    [
        "people: [{a secret line: x}]",
        "people: [{steps: [1, 2, {hook: h, way: w, branches: {a secret line: x}}]}]",
        "people: [{tier: a secret line, style: a secret line}]",
    ],
)
def test_loader_errors_show_no_stray_text(text: str, tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(StoryError, match="people.0") as caught:
        load_companions(tmp_path)
    assert "secret" not in str(caught.value)

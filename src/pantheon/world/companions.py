"""The stories companions carry, and people written in advance, from `world/companions/*.yaml` (MF.S6b, D-170;
MF.S6d, D-184).

The files are kept from the owner like arcs, hidden titles and jobs (WLD-04, D-135 (1)): the owner learns only
how many there are, so no problem named here quotes a word of them. The engine deals a story to a companion
(`engine/own_story.py`) and brings word of a person (`engine/written.py`); numbers and the list of values are
in `world/data/companions.yaml`.
"""

from __future__ import annotations

import re
import string
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_core import ErrorDetails

from pantheon.world.names import name_words, same_name
from pantheon.world.schemas import CompanionStory, GameData, StoryStep, WrittenPerson
from pantheon.world.yamlio import read_yaml

_DIGIT = re.compile(r"\d")


class StoryError(ValueError):
    """A companion story file does not load or does not fit the rules."""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stories: tuple[CompanionStory, ...] = ()
    people: tuple[WrittenPerson, ...] = ()


def place_of(error: ErrorDetails) -> str:
    """The place of an error. An unknown key may be a stray piece of the text, so it is left out."""
    loc = error["loc"]
    if error["type"] == "extra_forbidden" or loc[-1:] == ("[key]",):
        loc = loc[: -2 if loc[-1] == "[key]" else -1]
    return ".".join(map(str, loc))


def load_companions(folder: Path) -> tuple[tuple[CompanionStory, ...], tuple[WrittenPerson, ...]]:
    """Every story and every written person in `folder`; raise StoryError naming every problem."""
    stories: list[CompanionStory] = []
    people: list[WrittenPerson] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            file = _File.model_validate(read_yaml(path.read_text(encoding="utf-8")))
        except ValidationError as exc:  # Only where and what kind: the words are kept from the owner.
            found = "; ".join(f"{place_of(e)}: {e['type']}" for e in exc.errors())
            raise StoryError(f"{path}: {found}") from None
        except (OSError, yaml.YAMLError) as exc:
            mark = getattr(exc, "problem_mark", None)
            where = f" at line {mark.line + 1}" if mark else ""
            raise StoryError(f"{path}: cannot be read{where} ({type(exc).__name__})") from None
        stories += file.stories
        people += file.people
    problems = story_problems(stories)
    if problems:
        raise StoryError(f"{folder}: " + "; ".join(problems))
    return tuple(stories), tuple(people)


def story_problems(stories: Iterable[CompanionStory]) -> list[str]:
    """Ids are unique, and a text names only the companion and no number (NAR-04)."""
    stories = tuple(stories)
    problems = [f"story {i}: id used twice" for i, n in Counter(s.id for s in stories).items() if n > 1]
    for story in stories:
        for n, step in enumerate(story.steps, 1):
            for text in (step.hook, step.way):
                try:
                    used = {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}
                except ValueError as exc:
                    problems.append(f"story {story.id} step {n}: {exc}")
                    continue
                problems += [f"story {story.id} step {n}: cannot use {{{f}}}" for f in sorted(used - {"name"})]
                if _DIGIT.search(text):
                    problems.append(f"story {story.id} step {n}: write numbers in words")
    return problems


def _texts(person: WrittenPerson) -> list[str]:
    steps: tuple[StoryStep, ...] = (*person.steps, *person.after.a, *person.after.b)
    return [
        *(person.name, person.role, person.voice, person.wants, person.word),
        *(text for step in steps for text in (step.hook, step.way)),
        *person.steps[2].branches.values(),
    ]


def people_problems(data: GameData) -> list[str]:
    """What is wrong with the written people, each told by their place in the list: names and ids are nobody
    else's, no text holds a number (NAR-04), every style is there, and each can end by staying."""
    people = data.written_people
    others = [*(n.name for n in data.regions.notables), *(g.name for g in data.gods)]
    others += [data.rival.name] if data.rival is not None else []
    problems = []
    for n, person in enumerate(people, 1):
        words = name_words(person.name)
        if not words or any(same_name(words, name_words(name)) for name in others):
            problems.append(f"person {n}: the name is taken")
        if person.id in {s.id for s in data.companion_stories}:
            problems.append(f"person {n}: the id is taken")
        others.append(person.name)
        if any(_DIGIT.search(text) for text in _texts(person)):
            problems.append(f"person {n}: write numbers in words")
        if any(brace in text for text in _texts(person) for brace in "{}"):
            problems.append(f"person {n}: write the name out, without braces")
        if "stays" not in {e for _, last in (person.after.a, person.after.b) for e in (last.kept, last.failed)}:
            problems.append(f"person {n}: no way through leaves them staying")
    if len({p.id for p in people}) < len(people):
        problems.append("people: id used twice")
    missing = {"blade", "shield", "mender"} - {p.style for p in people} if people else set()
    return problems + [f"people: nobody is a {style}" for style in sorted(missing)]

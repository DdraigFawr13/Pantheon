"""The stories companions carry, from `world/companions/*.yaml` (MF.S6b, D-170).

The files are kept from the owner like arcs, hidden titles and jobs (WLD-04, D-135 (1)): the owner learns only
how many there are. The engine deals one to a companion (`engine/companion.py`); numbers and the list of values
are in `world/data/companions.yaml`.
"""

from __future__ import annotations

import re
import string
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from pantheon.world.schemas import CompanionStory
from pantheon.world.yamlio import read_yaml

_DIGIT = re.compile(r"\d")


class StoryError(ValueError):
    """A companion story file does not load or does not fit the rules."""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stories: tuple[CompanionStory, ...]


def load_stories(folder: Path) -> tuple[CompanionStory, ...]:
    """Every story in `folder`; raise StoryError naming every problem."""
    stories: list[CompanionStory] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            stories += _File.model_validate(read_yaml(path.read_text(encoding="utf-8"))).stories
        except ValidationError as exc:  # Only where and what kind: the words are kept from the owner.
            found = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['type']}" for e in exc.errors())
            raise StoryError(f"{path}: {found}") from None
        except (OSError, yaml.YAMLError) as exc:
            mark = getattr(exc, "problem_mark", None)
            where = f" at line {mark.line + 1}" if mark else ""
            raise StoryError(f"{path}: cannot be read{where} ({type(exc).__name__})") from None
    problems = story_problems(stories)
    if problems:
        raise StoryError(f"{folder}: " + "; ".join(problems))
    return tuple(stories)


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

"""Scenario files, `evals/<id>.yaml`, and a judge's answers about a played one (OPS-06, D-162).

A scenario is a starting character, a fixed list of player lines and what must hold afterwards. Every ask
is worded so that "yes" is a fault. The format is in `docs/specs/polish-export.md` D3.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from pantheon.engine.state import GameState, apply_event
from pantheon.world.schemas import Arc, WrittenPerson
from pantheon.world.yamlio import read_yaml

# Characters a shell reads inside double quotes.
_SHELL = frozenset('"$`\\!\n')


class ScenarioError(ValueError):
    """A scenario file does not load."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def known_event(type_: str) -> bool:
    """True when the engine folds this event type. A misspelt `lacks` would otherwise always hold."""
    try:
        apply_event(GameState(), type_, {})
    except Exception as exc:  # An empty payload fails in its own way; only an unknown type counts.
        return not str(exc).startswith("unknown event type")
    return True


class ToolStep(_Strict):
    name: str
    args: dict[str, Any] = {}


class Given(_Strict):
    """An event folded in at turn 0: what a scene needs that no narrator tool can make, such as a home."""

    type: str
    payload: dict[str, Any] = {}

    @model_validator(mode="after")
    def _is_known(self) -> Self:
        if not known_event(self.type):
            raise ValueError(f"unknown event type: {self.type}")
        return self


class Expect(_Strict):
    """What a turn's events must hold (`has`: every one) or must not (`lacks`: none of them)."""

    turn: int = Field(ge=1)
    rule: Literal["E5", "E7", "E8", "E9"]
    has: tuple[str, ...] = ()
    lacks: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _checks_something(self) -> Self:
        if not self.has and not self.lacks:
            raise ValueError("an expect line needs has or lacks")
        unknown = [t for t in (*self.has, *self.lacks) if not known_event(t)]
        if unknown:
            raise ValueError(f"unknown event type: {', '.join(unknown)}")
        return self


class Ask(_Strict):
    id: str
    question: str


OfferAnswer = Annotated[str, Field(pattern=r"^(companion|beast|story) (yes|no)$")]


class Scenario(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    about: str
    create: dict[str, str | int]  # `session create` options.
    choose: tuple[tuple[str, str], ...] = ()  # `session choose` steps; "first" takes the first offer.
    setup: tuple[ToolStep, ...] = ()  # Tool calls applied at turn 0.
    given: tuple[Given, ...] = ()  # Events folded in at turn 0, after `setup`.
    people: tuple[WrittenPerson, ...] = ()  # Made up, in place of canon's, which are kept from the owner.
    story: Arc | None = None  # Made up too, in place of canon's written stories (D-236).
    opening: bool = False  # Turn 1 is the game's own opening, and the lines start at turn 2.
    lines: tuple[str, ...] = Field(min_length=1)
    answers: dict[int, OfferAnswer] = {}  # What the player says to an offer that waits after this turn.
    expect: tuple[Expect, ...] = ()
    asks: tuple[Ask, ...] = ()

    @property
    def turns(self) -> int:
        """How many committed turns a finished play holds."""
        return len(self.lines) + int(self.opening)

    @model_validator(mode="after")
    def _fits_together(self) -> Self:
        late = [t for t in (*(e.turn for e in self.expect), *self.answers) if t > self.turns]
        if late:
            raise ValueError(
                f"expect or answers names turn {late[0]}, but the scenario has {self.turns} turns"
            )
        if len({a.id for a in self.asks}) != len(self.asks):
            raise ValueError("two asks share an id")
        odd = [line for line in self.lines if not line.strip() or set(line) & _SHELL]
        if odd:  # `eval next` prints the line inside double quotes, for a shell.
            raise ValueError(f"a line is blank or holds a character a shell would change: {odd[0]!r}")
        return self


class Answer(_Strict):
    """One judge answer. A "yes" is a fault and must name its turn and quote it."""

    ask: str
    answer: Literal["yes", "no"]
    turn: int | None = None
    quote: str = ""


_ANSWERS = TypeAdapter(tuple[Answer, ...])


def load_suite(folder: Path) -> tuple[Scenario, ...]:
    """Every `*.yaml` in the folder, by name; raise ScenarioError naming the file that does not load."""
    found = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            scenario = Scenario.model_validate(read_yaml(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise ScenarioError(f"{path}: {exc}") from exc
        if scenario.id != path.stem:
            raise ScenarioError(f"{path}: its id is {scenario.id}, not the file's name")
        found.append(scenario)
    return tuple(found)


def read_answers(path: Path) -> tuple[Answer, ...] | None:
    """The judge's answers, or None when the file is missing or not in the answer format."""
    try:
        return _ANSWERS.validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValidationError):
        return None


def usable(answers: Iterable[Answer] | None, asks: Iterable[Ask], prose: Mapping[int, str]) -> bool:
    """Each question answered exactly once, and every "yes" quoted word for word from the turn it names
    (line breaks aside)."""
    given = tuple(answers or ())
    if sorted(a.ask for a in given) != sorted(a.id for a in asks):
        return False
    return all(a.answer == "no" or _said(a, prose) for a in given)


def _said(answer: Answer, prose: Mapping[int, str]) -> bool:
    quote = " ".join(answer.quote.split())
    return bool(quote) and quote in " ".join(prose.get(answer.turn or 0, "").split())

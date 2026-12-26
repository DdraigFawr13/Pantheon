"""The adapted skills and Talents of milestone MF7 (D-216; docs/specs/pathfinder.md, "Adding one").

Each file in `world/data/adapted/` is one slice's. Its rows join the same lists as those of the other tables, so
the rest of the game knows no difference. Its `changes` and `swaps` hold on the affinity rules alone, and each
has a switch, `on`, which puts back what was there.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from pantheon.world.schemas import GameData
from pantheon.world.yamlio import read_yaml

# What a change may set. The rest of a row says who may hold the skill, which saves have settled already.
CHANGES = frozenset({"name", "form", "pool", "cost", "cooldown", "limit", "blurb", "fx", "effects"})
OWN = "own_mf7_"  # How an adapted effect's id begins: no weave takes an `own_` one, and none shares it.
_LISTS = ("effects", "skills", "conditions")
_MAPS = ("counts", "grounds", "martial_affinities")

type _Row = dict[str, Any]


class AdaptedError(ValueError):
    """An adapted file that does not fit the tables it adds to."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Switched(_Strict):
    on: bool = True

    @model_validator(mode="before")
    @classmethod
    def _bare_on(cls, row: Any) -> Any:
        """YAML reads a bare `on` as true, so the switch comes in under that key."""
        return {("on" if k is True else k): v for k, v in row.items()} if isinstance(row, dict) else row


class Change(_Switched):
    """A skill that keeps its id and gets other rules on the affinity rules. `to` is what is new in its row.
    `again` counts the changes that an earlier build made to it, so whoever was told of those is told once more
    (MF16)."""

    id: str
    to: _Row = Field(min_length=1)
    again: int = Field(default=0, ge=0)


class Swap(_Switched):
    """A skill or Talent no longer offered on the affinity rules, and what is offered in its place, if
    anything. Switched off, the old one is offered and the new one is not; who holds either keeps it."""

    old: str
    new: str | None = None
    why: str = Field(min_length=1)


class AdaptedFile(_Strict):
    slice: str
    effects: tuple[_Row, ...] = ()
    skills: tuple[_Row, ...] = ()
    talents: tuple[_Row, ...] = ()
    conditions: tuple[_Row, ...] = ()
    counts: dict[str, _Row] = Field(default_factory=dict)
    grounds: dict[str, _Row] = Field(default_factory=dict)
    martial_affinities: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    purposes: dict[str, tuple[str, ...]] = Field(default_factory=dict)  # Skills added to a purpose that lists some.
    changes: tuple[Change, ...] = ()
    swaps: tuple[Swap, ...] = ()
    can: dict[str, str] = Field(default_factory=dict)  # Lines for the cards of these skills or others (`uses.py`).


def read(folder: Path) -> list[AdaptedFile]:
    """Every file of the folder, by name; none if there is no folder."""
    found = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            found.append(AdaptedFile.model_validate(read_yaml(path.read_text(encoding="utf-8"))))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise AdaptedError(f"{path}: {exc}") from exc
    return found


def merge(raw: dict[str, Any], files: list[AdaptedFile]) -> dict[str, Any]:
    """The tables, before they are validated, with every file's rows and what the switches leave."""
    if not files:
        return raw
    if problems := _twice(files):
        raise AdaptedError("; ".join(problems))
    raw = dict(raw)
    for table in _LISTS:
        raw[table] = [*raw.get(table, ()), *(row for f in files for row in getattr(f, table))]
    for table in _MAPS:
        raw[table] = {**raw.get(table, {}), **{k: row for f in files for k, row in getattr(f, table).items()}}
    talents = raw["talents"]
    raw["talents"] = {**talents, "talents": [*talents["talents"], *(t for f in files for t in f.talents)]}
    raw["purposes"] = [_serving(p, files) for p in raw["purposes"]]
    skills = {row["id"]: row for row in raw["skills"]}
    known = {*skills, *(t["id"] for t in raw["talents"]["talents"])}
    changes = [c for f in files for c in f.changes]
    swaps = [s for f in files for s in f.swaps]
    problems = [f"change {c.id}: no such skill" for c in changes if c.id not in skills]
    problems += [f"change {c.id}: cannot set {k}" for c in changes for k in sorted(set(c.to) - CHANGES)]
    problems += [f"swap {i}: no such skill or Talent" for s in swaps for i in (s.old, s.new) if i and i not in known]
    if problems:
        raise AdaptedError("; ".join(problems))
    closed = {s.old: s.why for s in swaps if s.on}
    live = {s.new for s in swaps if s.on}
    closed |= {s.new: "it is switched off" for s in swaps if s.new and s.new not in live}
    raw["adapted"] = {
        "changed": [{**skills[c.id], **c.to} for c in changes if c.on],
        "again": {c.id: c.again for c in changes if c.on and c.again},
        "closed": {i: why for i, why in closed.items() if i in skills},
        "closed_talents": {i: why for i, why in closed.items() if i not in skills},
    }
    return raw


def _serving(purpose: _Row, files: list[AdaptedFile]) -> _Row:
    more = [s for f in files for s in f.purposes.get(purpose["id"], ())]
    return {**purpose, "skills": [*purpose.get("skills", ()), *more]} if more else purpose


def _twice(files: list[AdaptedFile]) -> list[str]:
    """What two rows, of one file or of two, would both settle."""
    names = {
        "slice": [f.slice for f in files],
        "change": [c.id for f in files for c in f.changes],
        "swap": [s.old for f in files for s in f.swaps],
    }
    return [f"{what} {i}: twice" for what, ids in names.items() for i in sorted({i for i in ids if ids.count(i) > 1})]


def problems(data: GameData, files: list[AdaptedFile]) -> list[str]:
    """What the tables' own checks don't see: rules that could reach a class character, and skills that a kit,
    a path or another skill still counts on though they are no longer offered."""
    found = []
    fresh = {str(row["id"]) for f in files for row in f.skills}
    found += [
        f"skill {s.id}: an adapted skill is affinity_only" for s in data.skills if s.id in fresh and not s.affinity_only
    ]
    found += [
        f"effect {row['id']}: an adapted effect's id begins with {OWN}"
        for f in files
        for row in f.effects
        if not str(row["id"]).startswith(OWN)
    ]
    closed = data.adapted.closed
    lists = [
        *((f"the kit of {a}", ids) for a, ids in data.affinity_kits.items()),
        *((f"the basics of {a}", ids) for a, ids in data.affinity_basics.items()),
        *((f"the path {t.id}", t.skills) for t in data.own_things),
        *((f"{s.id}, which needs it", (s.needs,)) for s in data.skills if s.needs and s.id not in closed),
    ]
    found += [f"swap {i}: no longer offered, but in {where}" for where, ids in lists for i in ids if i in closed]
    found += [f"skill {s.id}: changed and no longer offered" for s in data.adapted.changed if s.id in closed]
    return found

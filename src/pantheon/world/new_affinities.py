"""The affinities of milestone MF15 (D-247; docs/specs/new-affinities.md, "Building one").

Each file in `world/data/affinities/` is one affinity: everything the tables need for it, so two builds never
change the same table. A closed one is only listed: its names for mixes are checked, and nothing else in the
game knows it. An open one's rows join the tables of `world/data/` before they are validated, so the rest of
the game knows no difference.
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pantheon.world.schemas import Stat
from pantheon.world.yamlio import read_yaml

type _Row = dict[str, Any]

# What an open affinity fills, or says in `without` why it does not. The rest is optional.
PARTS = (
    "element", "colour", "basics", "style_offer", "second_offer", "skills", "effects", "own_things", "martial",
    "epics",
)  # fmt: skip
NEEDED = ("stat", "about", "backlash", "kit")  # What the game cannot do without.
_LISTS = ("effects", "skills", "conditions", "own_things", "discoveries", "branches")
_MAPS = ("counts", "grounds")


class NewAffinityError(ValueError):
    """An affinity file that does not fit the tables it adds to."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Element(_Strict):
    """Its own row of `elements.yaml`, and its place in the rows of the others."""

    weak_to: tuple[str, ...] = ()
    resists: tuple[str, ...] = ()
    beats: tuple[str, ...] = ()  # Affinities whose foes are weak to this one.
    resisted_by: tuple[str, ...] = ()  # Affinities whose foes resist this one.


class AffinityFile(_Strict):
    id: str
    place: int = Field(ge=1)  # Its order among the new ones: an earlier one is named first and rolls first.
    kind: Literal["basic", "rare"]
    open: bool = False
    name: str = ""  # Shown in place of the id, if it differs.
    mixes: dict[str, str]  # Its name with each affinity before it (D-215).
    adds: str  # What it adds to a longer mix name.
    trios: tuple[tuple[tuple[str, str, str], str], ...] = ()
    stat: Stat | None = None
    about: str = ""  # A few plain words for the new-character page.
    backlash: str = ""  # The Ledger's words for overspending on it.
    kit: tuple[str, ...] = ()  # `affinity_kits.yaml`.
    basics: tuple[str, ...] = ()  # `affinity_basics.yaml`.
    style_offer: tuple[str, ...] = ()  # These two: `affinity_rules.yaml`.
    second_offer: tuple[str, ...] = ()
    element: Element | None = None
    colour: tuple[str, int] | None = None  # The condition Light's colours take from it, and its turns.
    does: tuple[str, ...] = ()  # What its `own` effects do that no other's did.
    applies: tuple[str, ...] = ()  # Conditions of the tables that its plain hits leave.
    martial: tuple[str, ...] = ()  # Weapon skills it opens too (`martial_affinities.yaml`).
    purposes: dict[str, tuple[str, ...]] = Field(default_factory=dict)  # Skills added to a purpose's list.
    ally_skills: dict[str, _Row] = Field(default_factory=dict)  # What its skills do for a companion.
    skills: tuple[_Row, ...] = ()
    effects: tuple[_Row, ...] = ()
    own_things: tuple[_Row, ...] = ()
    conditions: tuple[_Row, ...] = ()
    counts: dict[str, _Row] = Field(default_factory=dict)
    grounds: dict[str, _Row] = Field(default_factory=dict)
    talents: tuple[_Row, ...] = ()
    epics: tuple[_Row, ...] = ()  # `rare_skills.yaml`.
    discoveries: tuple[_Row, ...] = ()
    branches: tuple[_Row, ...] = ()
    without: dict[str, str] = Field(default_factory=dict)  # A part left out, and why.


def read(folder: Path) -> list[AffinityFile]:
    """Every file of the folder in the order of `place`; none if there is no folder."""
    found = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            one = AffinityFile.model_validate(read_yaml(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise NewAffinityError(f"{path}: {exc}") from exc
        if one.id != path.stem:
            raise NewAffinityError(f"{path}: its id is {one.id}")
        found.append(one)
    return sorted(found, key=lambda f: f.place)


def merge(raw: dict[str, Any], files: list[AffinityFile]) -> dict[str, Any]:
    """The tables, before they are validated, with the rows of every open affinity and the ids of the closed."""
    if not files:
        return raw
    if problems := _problems(raw, files):
        raise NewAffinityError("; ".join(problems))
    raw, live = dict(raw), [f for f in files if f.open]
    listed = raw["affinities"]
    raw["affinities"] = {
        **listed,
        **{kind: [*listed[kind], *(f.id for f in live if f.kind == kind)] for kind in ("basic", "rare")},
        "names": {**listed.get("names", {}), **{f.id: f.name for f in live if f.name}},
        "later": [f.id for f in live],
        "closed": [f.id for f in files if not f.open],
        "about": {f.id: f.about for f in live},
        "colours": {f.id: f.colour for f in live if f.colour},
    }
    if not live:
        return raw
    for table in _LISTS:
        raw[table] = [*raw.get(table, ()), *(row for f in live for row in getattr(f, table))]
    for table in _MAPS:
        raw[table] = {**raw.get(table, {}), **{k: row for f in live for k, row in getattr(f, table).items()}}
    raw["own_does"] = [word for f in live for word in f.does]
    for table, part in (("affinity_kits", "kit"), ("affinity_basics", "basics")):
        raw[table] = {**raw.get(table, {}), **{f.id: getattr(f, part) for f in live if getattr(f, part)}}
    rules = raw["affinity_rules"]
    raw["affinity_rules"] = {
        **rules,
        "stat_of": {**rules["stat_of"], **{f.id: f.stat for f in live}},
        **{
            table: {**rules.get(table, {}), **{f.id: getattr(f, table) for f in live if getattr(f, table)}}
            for table in ("style_offer", "second_offer")
        },
        "choosable_rare": [*rules.get("choosable_rare", ()), *(f.id for f in live if f.kind == "rare")],
    }
    raw["backlash"] = {
        **raw["backlash"],
        "flavour": {**raw["backlash"].get("flavour", {}), **{f.id: f.backlash for f in live}},
    }
    raw["elements"] = {**raw["elements"], "affinities": _elements(raw["elements"]["affinities"], live)}
    if (talents := raw.get("talents")) is not None:
        raw["talents"] = {**talents, "talents": [*talents["talents"], *(t for f in live for t in f.talents)]}
    if (epics := raw.get("rare_skills")) is not None:
        raw["rare_skills"] = {**epics, "skills": [*epics["skills"], *(e for f in live for e in f.epics)]}
    if (beside := raw.get("ally_skills")) is not None:
        mine = {s: row for f in live for s, row in f.ally_skills.items()}
        raw["ally_skills"] = {**beside, "skills": {**beside["skills"], **mine}}
    raw["conditions"] = [
        _longer(row, "applied_by", (f.id for f in live if row["id"] in f.applies)) for row in raw["conditions"]
    ]
    raw["purposes"] = [
        _longer(row, "skills", (s for f in live for s in f.purposes.get(row["id"], ()))) for row in raw["purposes"]
    ]
    mapped = raw.get("martial_affinities", {})
    raw["martial_affinities"] = mapped | {
        s: [*mapped[s], *(f.id for f in live if s in f.martial)] for f in live for s in f.martial
    }
    if raw.get("mixes") is not None:
        raw["mixes"] = _mixes(raw["mixes"], live, [*raw["affinities"]["basic"], *raw["affinities"]["rare"]])
    return raw


def _longer(row: _Row, key: str, more: Iterable[str]) -> _Row:
    added = list(more)
    return {**row, key: [*row.get(key, ()), *added]} if added else row


def _elements(table: _Row, live: list[AffinityFile]) -> _Row:
    """The rows of `elements.yaml`. A row that names a closed affinity takes it in once that one opens."""
    rows = {a: {k: list(v) for k, v in row.items()} for a, row in table.items()}
    shapes = {f.id: f.element for f in live if f.element is not None}
    known = {*rows, *(f.id for f in live)}
    for a, e in shapes.items():
        rows[a] = {"weak_to": list(e.weak_to), "resists": list(e.resists)}
    for a, e in shapes.items():
        for others, key in ((e.beats, "weak_to"), (e.resisted_by, "resists")):
            for other in (o for o in others if o in rows and a not in rows[o].get(key, ())):
                rows[other].setdefault(key, []).append(a)
    waiting = {f for e in shapes.values() for f in (*e.weak_to, *e.resists)} - known
    return {a: {k: [n for n in v if n not in waiting] for k, v in row.items()} for a, row in rows.items()}


def _mixes(table: _Row, live: list[AffinityFile], order: list[str]) -> _Row:
    """The names of `mixes.yaml` and those with an open new affinity, each pair and trio in the order of
    `Affinities.all_named`. A name with a closed one waits."""
    place = {a: n for n, a in enumerate(order)}
    pairs = {a: dict(row) for a, row in table["pairs"].items()}
    for f in live:
        for other in (o for o in f.mixes if o in place):
            one, two = sorted((f.id, other), key=place.__getitem__)
            pairs.setdefault(one, {})[two] = f.mixes[other]
    trios = [
        [sorted(three, key=place.__getitem__), name]
        for f in live
        for three, name in f.trios
        if all(a in place for a in three)
    ]
    return {
        "pairs": pairs,
        "trios": [*table["trios"], *trios],
        "adds": {**table["adds"], **{f.id: f.adds for f in live}},
    }


def _problems(raw: dict[str, Any], files: list[AffinityFile]) -> list[str]:
    """What the tables' own checks don't see: a closed affinity's names, and what an open one still lacks."""
    old = [*raw["affinities"]["basic"], *raw["affinities"]["rare"]]
    order = [*old, *(f.id for f in files)]
    problems = [f"{a}: listed twice" for a in sorted({a for a in order if order.count(a) > 1})]
    if len({f.place for f in files}) != len(files):
        problems.append("two new affinities have one place")
    for n, f in enumerate(files):
        before = set(order[: len(old) + n])
        problems += [f"{f.id}: no name for its mix with {a}" for a in sorted(before - set(f.mixes))]
        problems += [f"{f.id}: names a mix with {a}, which is not before it" for a in sorted(set(f.mixes) - before)]
        problems += [
            f"{f.id}: {', '.join(three)} are not three affinities with it among them"
            for three, _ in f.trios
            if len({*three}) != 3 or f.id not in three or not set(three) <= set(order)
        ]
        if f.open:
            problems += _unfilled(f, set(order))
            kept = {
                "applies": {c["id"] for c in raw["conditions"]},
                "purposes": {p["id"] for p in raw["purposes"]},
                "martial": set(raw.get("martial_affinities", {})),
            }
            problems += [
                f"{f.id}: {part} names {i}, which the tables lack"
                for part, ids in kept.items()
                for i in sorted(set(getattr(f, part)) - ids)
            ]
    table = raw.get("mixes")
    names = [n for f in files for n in (*f.mixes.values(), *(t for _, t in f.trios), f"{f.name or f.id.capitalize()} Mage")]
    if table is not None:
        names += [n for row in table["pairs"].values() for n in row.values()] + [n for _, n in table["trios"]]
    problems += [f"{n}: names two mixes" for n in sorted({n for n in names if names.count(n) > 1})]
    threes = [frozenset(t) for f in files for t, _ in f.trios]
    problems += [f"{', '.join(sorted(t))}: named twice" for t in {t for t in threes if threes.count(t) > 1}]
    live = [f for f in files if f.open]
    for table_name in _MAPS:
        for a, b in combinations(live, 2):
            shared = set(getattr(a, table_name)) & set(getattr(b, table_name))
            problems += [f"{table_name} {k}: in both {a.id} and {b.id}" for k in sorted(shared)]
        taken = {k for f in live for k in getattr(f, table_name)} & set(raw.get(table_name, {}))
        problems += [f"{table_name} {k}: already in the game" for k in sorted(taken)]
    return problems


def _unfilled(f: AffinityFile, known: set[str]) -> list[str]:
    problems = [f"{f.id}: open, but has no {part}" for part in NEEDED if not getattr(f, part)]
    problems += [
        f"{f.id}: open, but has no {part}, and `without` does not say why"
        for part in PARTS
        if not getattr(f, part) and not f.without.get(part)
    ]
    problems += [f"{f.id}: without {k}, which is no part, or is there" for k in f.without if k not in PARTS or getattr(f, k)]
    for row in f.skills:
        if f.id not in (row.get("affinity"), row.get("joins")):
            problems.append(f"{f.id}: skill {row['id']} is not its own")
        if not row.get("affinity_only"):  # The class rules never offer a new affinity.
            problems.append(f"{f.id}: skill {row['id']} is not affinity_only")
    problems += [
        f"{f.id}: {table} {row['id']} is not its own"
        for table in ("own_things", "branches")
        for row in getattr(f, table)
        if row.get("affinity") != f.id
    ]
    if f.element is not None:
        e = f.element
        named = {*e.weak_to, *e.resists, *e.beats, *e.resisted_by}
        problems += [f"{f.id}: element names unknown affinity {a}" for a in sorted(named - known)]
    return problems

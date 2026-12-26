"""Rules with a draft's rows in them, in memory only: no game file changes (docs/skill-testing.md).

A draft is a YAML file shaped like those of `world/data/adapted/`: `skills`, `effects`, `changes`, `swaps`
and the like. Any other table of the game's may be named too (`own_things`, `cards`), with its rows as they
are in `world/data/`. A row with an id the game has replaces it, and a change is laid over the skill as it is
now. Two more keys: `with` names the skills one is tried beside, and `rules` a Python file beside the draft,
for what the engine has no rule for yet: its `RULES`, by skill id or by path id, run for the draft alone. A
`patch()` in it, for what no hook of the engine's can do, is called once and stays, so it must leave every
other skill as it is. That file is code and is run, so a draft is only ever one of our own.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path as File
from typing import Any

from pydantic import ValidationError

from pantheon.engine import own
from pantheon.engine.own import joined
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Path
from pantheon.engine.timeline import Rules
from pantheon.world.schemas import Adapted, Effect, GameData, Skill
from pantheon.world.yamlio import read_yaml

type Rows = Sequence[dict[str, Any]]


@dataclass(frozen=True)
class Draft:
    rules: Rules
    skills: tuple[str, ...]  # The ids of its skills, in its order.
    replaced: frozenset[str]  # Those the game already has: they are shown beside the old ones.
    hands: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    code: Mapping[str, Path] = field(default_factory=dict)  # Rules by skill id or path id.

    of_skills: frozenset[str] = frozenset()  # The keys of `code` that are skills; the others are paths.
    wordless: tuple[str, ...] = ()  # Its effects with no `says`: the lab fills one in, the game would not.

    @contextmanager
    def running(self) -> Iterator[None]:
        """Its own rules in the engine, and the engine's own back again after."""
        tables: tuple[dict[str, Any], dict[str, Any]] = (joined.RULES, own.RULES)
        kept = [dict(t) for t in tables]
        for key, rule in self.code.items():
            tables[0 if key in self.of_skills or isinstance(rule, Joined) else 1][key] = rule
        try:
            yield
        finally:
            for table, before in zip(tables, kept, strict=True):
                table.clear()
                table.update(before)


def _row(kind: type[Any], raw: dict[str, Any]) -> Any:
    """A row of the game's own type. An `own` effect may say words the engine does not know yet."""
    if kind is Effect and raw.get("kind") == "own":
        try:
            return Effect(**raw)
        except ValidationError:
            return Effect.model_construct(**{"grows": {}, "params": {}, **raw})
    return kind(**raw)


def _merged(data: GameData, table: str, rows: Any) -> Any:
    now = getattr(data, table)
    if isinstance(now, Mapping):
        kind = type(next(iter(now.values())))
        return {**now, **{k: _row(kind, v) if isinstance(v, dict) else v for k, v in rows.items()}}
    if not isinstance(now, tuple) or not now:
        raise ValueError(f"a draft cannot change {table}")
    fresh = {raw["id"]: _row(type(now[0]), raw) for raw in rows}
    return (*(fresh.pop(r.id, r) for r in now), *fresh.values())


def _code(path: File) -> dict[str, Path]:
    spec = importlib.util.spec_from_file_location(f"draft_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if (patch := getattr(module, "patch", None)) is not None:
        patch()
    return dict(module.RULES)


def _adapted(data: GameData, skills: Sequence[str], changes: Rows, swaps: Rows) -> tuple[Adapted, list[str]]:
    """What holds on the affinity rules alone, with the draft's in place of the game's for its skills."""
    now = {s.id: s for s in data.skills_on(True)}
    if missing := sorted({c["id"] for c in changes} - set(now)):
        raise ValueError(f"no such skill to change: {', '.join(missing)}")
    live = [c for c in changes if c.get("on", True)]
    rows = [Skill(**{**now[c["id"]].model_dump(), **c["to"]}) for c in live]
    drafted = {*skills, *(r.id for r in rows)}
    closed = {i: why for i, why in data.adapted.closed.items() if i not in drafted}
    closed |= {s["old"]: s["why"] for s in swaps if s.get("on", True)}
    kept = [s for s in data.adapted.changed if s.id not in drafted]
    update = {"changed": (*kept, *rows), "closed": closed}
    return data.adapted.model_copy(update=update), [r.id for r in rows]


def load(path: File, rules: Rules) -> Draft:
    raw = dict(read_yaml(path.read_text(encoding="utf-8")))
    for note in ("slice", "also"):  # What S7a's draft calls the line for the card changes no fight.
        raw.pop(note, None)
    hands = {k: tuple(v) for k, v in (raw.pop("with", None) or {}).items()}
    code = _code(path.parent / raw.pop("rules")) if raw.get("rules") else {}
    changes, swaps = (raw.pop(key, None) or () for key in ("changes", "swaps"))
    serves = raw.pop("purposes", None) or {}
    if unknown := sorted(set(raw) - set(GameData.model_fields)):
        raise ValueError(f"no such table in the game's data: {', '.join(unknown)}")
    data = rules.data
    wordless = [e for e in raw.get("effects", ()) if e["kind"] == "own" and "says" not in e.get("params", {})]
    for effect in wordless:
        effect["params"] = {**effect.get("params", {}), "says": "its words are not written yet"}
    tables = {table: _merged(data, table, rows) for table, rows in raw.items()}
    tables["purposes"] = tuple(
        p.model_copy(update={"skills": (*p.skills, *serves[p.id])}) if p.id in serves else p
        for p in data.purposes
    )
    skills = [row["id"] for row in raw.get("skills", ())]
    tables["adapted"], altered = _adapted(data, skills, changes, swaps)
    tested = tuple(dict.fromkeys([*skills, *altered]))
    replaced = frozenset(tested) & {s.id for s in data.skills_on(True)}
    fresh = replace(rules, data=data.model_copy(update=tables))
    of_skills = frozenset(code) & {s.id for s in fresh.data.skills_on(True)}
    return Draft(fresh, tested, replaced, hands, code, of_skills, tuple(e["id"] for e in wordless))

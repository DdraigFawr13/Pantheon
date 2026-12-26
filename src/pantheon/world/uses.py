"""What each skill can really do, in one line for its card (MF16.S3, D-251; docs/specs/ability-text.md, "What it
can do").

The lines are kept apart from the skills' rows: a file for each affinity in `world/data/uses/`, and `can` in the
file of a slice that gives skills new rules (`adapted.py`). A new affinity's rows hold theirs themselves.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml
from pydantic import TypeAdapter, ValidationError

from pantheon.world.yamlio import read_yaml

type Lines = dict[str, str]

_FILE = TypeAdapter(dict[str, str])


class UsesError(ValueError):
    """A line for a skill that does not exist, or a second one for a skill that has one."""


def read(folder: Path) -> Lines:
    """The lines of every file of the folder, by skill id; none if there is no folder."""
    found = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            found.append(_FILE.validate_python(read_yaml(path.read_text(encoding="utf-8"))))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise UsesError(f"{path}: {exc}") from exc
    return together(found)


def together(parts: Iterable[Lines]) -> Lines:
    """The lines of all the parts, none of which may write for a skill of another."""
    lines: Lines = {}
    for part in parts:
        if twice := sorted(lines.keys() & part.keys()):
            raise UsesError("; ".join(f"the line of {i}: twice" for i in twice))
        lines |= part
    return lines


def merge(raw: dict[str, Any], lines: Lines) -> dict[str, Any]:
    """The tables, before they are validated, with each line on its skill's row, as the affinity rules change
    it too."""
    if not lines:
        return raw
    rows = {row["id"]: row for row in raw["skills"]}
    problems = [f"the line of {i}: no such skill" for i in lines if i not in rows]
    problems += [f"the line of {i}: twice" for i in lines if rows.get(i, {}).get("can")]
    if problems:
        raise UsesError("; ".join(problems))
    made = {**raw, "skills": _with(raw["skills"], lines)}
    if changed := raw.get("adapted", {}).get("changed"):
        made["adapted"] = {**raw["adapted"], "changed": _with(changed, lines)}
    return made


def _with(rows: Iterable[dict[str, Any]], lines: Lines) -> list[dict[str, Any]]:
    return [{**row, "can": lines[row["id"]]} if row["id"] in lines else row for row in rows]

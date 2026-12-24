"""The deeds that earn Epic abilities and the hunts for Legendary ones, from `world/hunts/*.yaml` (MF4.S5, D-208).

The files are kept from the owner like hidden titles and companion stories (WLD-04, D-135 (1)): the owner
learns only how many there are, so no problem named here quotes a word of them. `engine/rare_finds.py` plays
them; the pace is in `world/data/rare_skills.yaml`.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from pantheon.world.companions import place_of
from pantheon.world.feats import when_problems
from pantheon.world.schemas import GameData, RareDeed, RareHunt
from pantheon.world.yamlio import read_yaml

_MARKS = re.compile(r"[\d{}]")


class HuntError(ValueError):
    """A deeds or hunts file does not load or does not fit canon."""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deeds: tuple[RareDeed, ...] = ()
    hunts: tuple[RareHunt, ...] = ()


def load_hunts(folder: Path, data: GameData) -> tuple[tuple[RareDeed, ...], tuple[RareHunt, ...]]:
    """Every deed and hunt in `folder`; raise HuntError naming every problem by its place alone."""
    deeds: list[RareDeed] = []
    hunts: list[RareHunt] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            file = _File.model_validate(read_yaml(path.read_text(encoding="utf-8")))
        except ValidationError as exc:
            raise HuntError(f"{path}: " + "; ".join(f"{place_of(e)}: {e['type']}" for e in exc.errors())) from None
        except (OSError, yaml.YAMLError) as exc:
            raise HuntError(f"{path}: cannot be read ({type(exc).__name__})") from None
        deeds += file.deeds
        hunts += file.hunts
    if problems := hunt_problems(tuple(deeds), tuple(hunts), data):
        raise HuntError(f"{folder}: " + "; ".join(problems))
    return tuple(deeds), tuple(hunts)


def hunt_problems(deeds: tuple[RareDeed, ...], hunts: tuple[RareHunt, ...], data: GameData) -> list[str]:
    """Each Epic has one deed and each Legendary one hunt; a `when` reads known facts; no text holds a number
    (NAR-04)."""
    rows = data.rare_skills.skills if data.rare_skills is not None else ()
    problems = []
    for rarity, named in (("epic", [d.skill for d in deeds]), ("legendary", [h.skill for h in hunts])):
        wanted = {s.id for s in rows if s.rarity == rarity}
        problems += [f"{rarity} {i}: nothing leads to it" for i in sorted(wanted - set(named))]
        problems += [f"{rarity} {i}: not in the list" for i in sorted(set(named) - wanted)]
        problems += [f"{rarity} {i}: named twice" for i, n in Counter(named).items() if n > 1]
    affinities = {*data.affinities.basic, *data.affinities.rare}
    for n, deed in enumerate(deeds, 1):
        if when_problems(deed.event, deed.when, affinities):  # They quote the condition: not told here.
            problems.append(f"deed {n}: its condition does not parse, or reads what no deed records")
    for n, hunt in enumerate(hunts, 1):
        if any(_MARKS.search(text) for step in hunt.steps for text in (step.hook, step.way)):
            problems.append(f"hunt {n}: write numbers in words, and no names in braces")
    return problems

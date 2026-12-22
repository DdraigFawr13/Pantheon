"""Story arcs from `world/arcs/*.yaml` (M4.S2, D-135, spec `docs/specs/branching.md` D1).

Arc files are kept from the owner like sealed canon (WLD-04, D-135 (1)). The loader checks each beat's `when`
against the M4 precondition language (the reveal-gate language widened by M4.S1) and each effect against
canon, so a bad arc fails at load, never in play. A beat's `when` may not read `hook.<id>`: hook ids belong to
one timeline, never to authored canon.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from pantheon.world.gates import GateError, parse
from pantheon.world.schemas import Arc, BeatEffects, GameData
from pantheon.world.yamlio import read_yaml

_PLAIN = ("tier", "level", "day", "place", "region")
_STORY_FLAG = re.compile(r"^story\.[a-z][a-z0-9_.]*$")


class ArcError(ValueError):
    """An arc file does not load or does not fit canon."""


def load_arcs(folder: Path, data: GameData, registered_flags: set[str]) -> tuple[Arc, ...]:
    """Every `*.yaml` in `folder`, one arc each, in file-name order; raise ArcError naming every problem."""
    arcs: list[Arc] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            arcs.append(Arc.model_validate(read_yaml(path.read_text(encoding="utf-8"))))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise ArcError(f"{path}: {exc}") from exc
    problems = arc_problems(tuple(arcs), data, registered_flags)
    if problems:
        raise ArcError(f"{folder}: " + "; ".join(problems))
    return tuple(arcs)


def arc_problems(arcs: tuple[Arc, ...], data: GameData, registered_flags: set[str]) -> list[str]:
    beat_ids = [b.id for a in arcs for b in a.beats]
    others = {b.id for b in data.bounties} | ({s.id for s in data.rival.scenes} if data.rival else set())
    problems = [f"beat {i}: id used twice" for i in sorted({i for i in beat_ids if beat_ids.count(i) > 1})]
    problems += [f"beat {i}: id is also a bounty or rival scene" for i in sorted(set(beat_ids) & others)]
    arc_ids = [a.id for a in arcs]
    problems += [f"arc {i}: id used twice" for i in sorted({i for i in arc_ids if arc_ids.count(i) > 1})]
    known_beats = set(beat_ids) | others
    with_ways = {b.id for a in arcs for b in a.beats if b.ways}
    regions = {r.id for r in data.regions.regions}
    for arc in arcs:
        if arc.region not in regions:
            problems.append(f"arc {arc.id}: unknown region {arc.region}")
        for beat in arc.beats:
            problems += [f"beat {beat.id}: {p}" for p in _when_problems(beat.when, data, known_beats, with_ways)]
            way_ids = [w.id for w in beat.ways]
            problems += [f"beat {beat.id}: way {i} used twice" for i in sorted({i for i in way_ids if way_ids.count(i) > 1})]
            if len(way_ids) == 1:
                problems.append(f"beat {beat.id}: one way is no choice; give two or more, or none")
            for taken in beat.ways:
                problems += [f"beat {beat.id} way {taken.id}: {p}" for p in _effect_problems(taken.effects, data, registered_flags)]
            named = (("on_done", beat.on_done), ("on_failed", beat.on_failed), ("on_missed", beat.on_missed))
            for name, effects in named:
                if effects is not None:
                    problems += [
                        f"beat {beat.id} {name}: {p}"
                        for p in _effect_problems(effects, data, registered_flags)
                    ]
    return problems


def clock_problems(data: GameData, registered_flags: set[str]) -> list[str]:
    """Each clock's `on_filled` effects against canon (M4.S4). A filled clock stays full, so its effects may
    not move the clock itself."""
    problems = []
    for clock in data.clocks:
        problems += [
            f"clock {clock.id} on_filled: {p}" for p in _effect_problems(clock.on_filled, data, registered_flags)
        ]
        if clock.id in clock.on_filled.clocks:
            problems.append(f"clock {clock.id} on_filled: moves its own clock, which stays full")
    return problems


def _when_problems(text: str, data: GameData, beats: set[str], with_ways: set[str]) -> list[str]:
    try:
        node = parse(text)
    except GateError as exc:
        return [f"when does not parse: {exc}"]
    problems = []
    for path in sorted(node.paths()):
        head, _, rest = path.partition(".")
        if head in _PLAIN and not rest:
            continue
        if head == "flags" and rest:
            continue
        if head == "standing" and (rest in data.god_ids() or rest in data.faction_ids()):
            continue
        if head == "clock" and rest in {c.id for c in data.clocks}:
            continue
        if head == "beat" and rest in beats:
            continue
        if head == "way" and rest in with_ways:
            continue
        problems.append(
            f"when reads {path}, which is not tier, level, day, place, region, flags.<key>, a known "
            "standing.<id>, clock.<id>, beat.<id> or way.<id> of a beat with ways"
        )
    return problems


def _effect_problems(effects: BeatEffects, data: GameData, registered_flags: set[str]) -> list[str]:
    problems = [
        f"flag {k} is neither story.<name> nor registered"
        for k in effects.flags
        if not _STORY_FLAG.match(k) and k not in registered_flags
    ]
    entities = {*data.faction_ids(), *data.god_ids()}
    for entity, change in effects.standing.items():
        if entity not in entities:
            problems.append(f"unknown Standing entity {entity}")
        if change[:1] not in ("+", "-") or change[1:] not in data.rewards.standing:
            problems.append(f"Standing change {change} is not like +notable")
    clocks = {c.id for c in data.clocks}
    problems += [f"unknown clock {c}" for c in effects.clocks if c not in clocks]
    problems += [f"clock {c} moves by 0" for c, n in effects.clocks.items() if n == 0]
    return problems

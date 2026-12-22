"""Repeatable jobs and small rifts from `world/jobs/*.yaml` (MF.S4, D-166).

The files hold what the engine deals from: job templates, rift themes and foe kinds. They are kept from the
owner like arcs and hidden titles (WLD-04, D-135 (1)). The rules and numbers are in `world/data/jobs.yaml`.
"""

from __future__ import annotations

import string
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from pantheon.world.schemas import FoeKind, GameData, JobRules, JobTemplate, RiftTheme
from pantheon.world.yamlio import read_yaml

_JOB_FIELDS = {"town", "place", "rift", "foe", "count"}
_RIFT_FIELDS = {"name", "town"}
CHECKED_KINDS = ("find", "road", "puzzle")  # Proved, at least in part, by job checks.


class JobError(ValueError):
    """A job file does not load or does not fit canon."""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    foes: tuple[FoeKind, ...] = ()
    jobs: tuple[JobTemplate, ...] = ()
    themes: tuple[RiftTheme, ...] = ()


def load_jobs(folder: Path, data: GameData) -> GameData:
    """`data` with every file in `folder` added; raise JobError naming every problem."""
    foes: list[FoeKind] = []
    jobs: list[JobTemplate] = []
    themes: list[RiftTheme] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            found = _File.model_validate(read_yaml(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise JobError(f"{path}: {exc}") from exc
        foes += found.foes
        jobs += found.jobs
        themes += found.themes
    whole = data.model_copy(
        update={"foes": (*data.foes, *foes), "job_templates": tuple(jobs), "rift_themes": tuple(themes)}
    )
    problems = job_problems(whole)
    if problems:
        raise JobError(f"{folder}: " + "; ".join(problems))
    return whole


def foe_problems(foes: Iterable[FoeKind], data: GameData) -> list[str]:
    """Foes name real threats, affinities, intents and items (D-116)."""
    problems: list[str] = []
    kinds = {i.id for i in data.combat.intents}
    named = set(data.affinities.all_named())
    items = {i.id for i in data.items}
    for foe in foes:
        if foe.threat not in data.combat.threats:
            problems.append(f"foe {foe.id}: unknown threat {foe.threat}")
        if foe.affinity is not None and foe.affinity not in named:
            problems.append(f"foe {foe.id}: unknown affinity {foe.affinity}")
        problems += [f"foe {foe.id}: unknown intent kind {i.kind}" for i in foe.intents if i.kind not in kinds]
        problems += [f"foe {foe.id}: unknown drop {d}" for d in foe.drops if d not in items]
    return problems


def job_problems(data: GameData) -> list[str]:
    if data.jobs is None:
        return ["world/data/jobs.yaml is missing"]
    problems = foe_problems(data.foes, data) + _rule_problems(data, data.jobs)
    for what, ids in (
        ("foe id", [f.id for f in data.foes]),
        ("foe name", [f.name.casefold() for f in data.foes]),
        ("job id", [*(j.id for j in data.job_templates), *(b.id for b in data.bounties)]),
        ("rift theme id", [t.id for t in data.rift_themes]),
        ("rift name", [n.casefold() for t in data.rift_themes for n in t.names]),
    ):
        problems += [f"{what} {i} is used twice" for i, n in Counter(ids).items() if n > 1]
    if problems:
        return problems  # The rest reads the rules, so they must hold first.
    for job in data.job_templates:
        problems += [f"job {job.id}: {p}" for p in _template_problems(job, data, data.jobs)]
    for theme in data.rift_themes:
        problems += [f"rift theme {theme.id}: {p}" for p in _theme_problems(theme, data, data.jobs)]
    return problems


def steps_for(kind: str, hard: bool, rules: JobRules) -> int:
    """How many job checks prove a job of this kind."""
    if kind not in CHECKED_KINDS:
        return 0
    return rules.checks["hard" if hard else "ordinary"] - (kind == "road")  # The road itself is one step.


def _rule_problems(data: GameData, rules: JobRules) -> list[str]:
    places = {p.id for p in data.regions.places}
    regions = {r.id for r in data.regions.regions}
    ranks = {r.id for r in rules.ranks}
    problems = [f"jobs.yaml: unknown board town {t}" for t in rules.towns if t not in places]
    problems += [f"jobs.yaml: unknown road region {r}" for r in rules.roads if r not in regions]
    problems += [f"jobs.yaml: unknown road place {p}" for ps in rules.roads.values() for p in ps if p not in places]
    problems += [f"jobs.yaml: unknown rank {r}" for t in rules.slots.values() for s in t for r in s if r not in ranks]
    problems += [f"jobs.yaml: unknown rank {r} in finds" for r in rules.rifts.finds if r not in ranks]
    problems += [f"jobs.yaml: no hunt size for {t}" for t in data.combat.threats if t not in rules.foes]
    if rules.poster not in data.faction_ids():
        problems.append(f"jobs.yaml: unknown poster {rules.poster}")
    if rules.rifts.clock not in {c.id for c in data.clocks}:
        problems.append(f"jobs.yaml: unknown clock {rules.rifts.clock}")
    if rules.rifts.floor_xp not in data.rewards.xp:
        problems.append(f"jobs.yaml: unknown XP kind {rules.rifts.floor_xp}")
    if set(rules.checks) != {"ordinary", "hard"}:
        problems.append("jobs.yaml: checks need ordinary and hard")
    return problems


def _fields(texts: Iterable[str]) -> set[str]:
    return {name for text in texts for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def _template_problems(job: JobTemplate, data: GameData, rules: JobRules) -> list[str]:
    ranks, regions = {r.id for r in rules.ranks}, {r.id for r in data.regions.regions}
    texts = (job.name, job.task, job.client, job.rumour_done, job.rumour_failed, *job.steps)
    allowed = {"town"} | {"hunt": {"foe", "count"}, "road": {"place"}, "rift": {"rift"}}.get(job.kind, set())
    problems = [f"cannot use {{{f}}}" for f in sorted(_fields(texts) - (allowed & _JOB_FIELDS))]
    problems += [f"unknown rank {r}" for r in job.ranks if r not in ranks]
    problems += [f"unknown region {r}" for r in job.regions if r not in regions]
    if (job.kind == "hunt") != (data.foe_of(job.foe) is not None):
        problems.append("a hunt, and only a hunt, names its foe")
    if (job.kind in CHECKED_KINDS) != bool(job.ranks):
        problems.append("only finding, road work and puzzles list ranks; a hunt and a rift job have their own")
    hard = any(r.hard for r in rules.ranks if r.id in job.ranks)
    steps = steps_for(job.kind, hard, rules)
    if len(job.steps) != steps:
        problems.append(f"needs {steps} steps")
    return problems


def _theme_problems(theme: RiftTheme, data: GameData, rules: JobRules) -> list[str]:
    texts = (theme.rumour_opened, theme.rumour_grown, theme.rumour_feeds, theme.rumour_closed)
    problems = [f"cannot use {{{f}}}" for f in sorted(_fields(texts) - _RIFT_FIELDS)]
    if theme.affinity not in data.affinities.basic:
        problems.append(f"affinity {theme.affinity} is not a basic affinity")
    if len(theme.floors) < rules.rifts.max_floors:
        problems.append(f"needs {rules.rifts.max_floors} floors so a grown rift repeats none")
    foes = [data.foe_of(f) for f in theme.foes]
    problems += [f"unknown foe {f}" for f, kind in zip(theme.foes, foes, strict=True) if kind is None]
    for tier in range(1, rules.rifts.max_tier + 1):
        held = {f.threat for f in foes if f is not None and f.tier == tier}
        problems += [f"no Tier {tier} {t}" for t in ("minion", "standard", "elite") if t not in held]
    return problems

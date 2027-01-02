"""Load and validate the canon in world/ (WLD-01, WLD-02, WLD-04).

Every Markdown file except README.md carries YAML frontmatter. Files are read-only at runtime.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations, pairwise
from pathlib import Path
from string import Formatter
from typing import Literal, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from pantheon.world import adapted, new_affinities, uses
from pantheon.world.arcs import ArcError, clock_problems, load_arcs
from pantheon.world.companions import StoryError, load_companions, people_problems
from pantheon.world.feats import FeatError, load_feats
from pantheon.world.hunts import HuntError, load_hunts
from pantheon.world.jobs import JobError, foe_problems, load_jobs
from pantheon.world.gates import GateError, Node, parse
from pantheon.world.schemas import (
    UNGROWN,
    ACTS,
    ANY_PURPOSE,
    EFFECT_WHEN,
    LATER_DOES,
    OWN_DOES,
    PLAIN,
    TIE_SHARES,
    FORMS,
    PRICES,
    RIDER_ADDS,
    Effect,
    Flag,
    FlagRegistry,
    GameData,
    Stat,
)
from pantheon.world.yamlio import read_yaml


class CanonError(ValueError):
    """A canon file that does not meet WLD-01."""


class Frontmatter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    type: str = Field(min_length=1)
    visibility: Literal["public", "secret"]
    tags: list[str] = Field(min_length=1)
    reveal_gate: str | None = None

    @model_validator(mode="after")
    def _gate_matches_visibility(self) -> Frontmatter:
        if self.visibility == "secret" and not self.reveal_gate:
            raise ValueError("secret entries need a reveal_gate")
        if self.visibility == "public" and self.reveal_gate:
            raise ValueError("public entries must not have a reveal_gate")
        return self


@dataclass(frozen=True)
class LoreEntry:
    id: str
    type: str
    visibility: str
    tags: tuple[str, ...]
    reveal_gate: str | None
    gate: Node | None
    body: str
    path: Path


@dataclass(frozen=True)
class RegisteredFlag:
    key: str
    kind: str
    set_by: str
    sealed: bool
    needs_npc_role: str | None = None


@dataclass
class World:
    root: Path
    lore: list[LoreEntry] = field(default_factory=list)
    data: GameData | None = None
    flags: dict[str, RegisteredFlag] = field(default_factory=dict)

    def by_id(self, entry_id: str) -> LoreEntry:
        return next(e for e in self.lore if e.id == entry_id)

    def secret_gates(self) -> tuple[tuple[str, Node], ...]:
        """The `world/secret/` entries and their parsed gates, by id; sealed canon is never here (NAR-02)."""
        return tuple(
            sorted(
                (e.id, e.gate)
                for e in self.lore
                if e.visibility == "secret" and e.type != "sealed-lore" and e.gate is not None
            )
        )


def _split(text: str, path: Path) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        raise CanonError(f"{path}: missing YAML frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise CanonError(f"{path}: frontmatter is not closed with ---")
    try:
        meta = read_yaml(text[4:end])
    except yaml.YAMLError as exc:
        raise CanonError(f"{path}: frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(meta, dict):
        raise CanonError(f"{path}: frontmatter must be a mapping")
    return meta, text[end + 4 :].lstrip("\n")


def load_entry(path: Path) -> LoreEntry:
    meta, body = _split(path.read_text(encoding="utf-8"), path)
    try:
        fm = Frontmatter.model_validate(meta)
    except ValidationError as exc:
        raise CanonError(f"{path}: {exc}") from exc
    try:
        gate = parse(fm.reveal_gate) if fm.reveal_gate else None
    except GateError as exc:
        raise CanonError(f"{path}: reveal_gate does not parse: {exc}") from exc
    return LoreEntry(fm.id, fm.type, fm.visibility, tuple(fm.tags), fm.reveal_gate, gate, body, path)


def load_world(root: Path) -> World:
    world = World(root=root)
    seen: dict[str, Path] = {}
    for path in sorted(root.rglob("*.md")):
        if path.name == "README.md":
            continue
        entry = load_entry(path)
        in_sealed = path.relative_to(root).parts[0] == "sealed"
        if in_sealed != (entry.type == "sealed-lore"):
            raise CanonError(f"{path}: type sealed-lore and the sealed/ folder must go together (WLD-04)")
        if entry.id in seen:
            raise CanonError(f"{path}: duplicate id {entry.id!r} (also in {seen[entry.id]})")
        seen[entry.id] = path
        world.lore.append(entry)
    if not world.lore:
        raise CanonError(f"{root}: no canon files found")
    if (root / "data").is_dir():
        world.data = load_data(root / "data")
    for folder, sealed in ((root / "data", False), (root / "sealed" / "data", True)):
        if (folder / "flags.yaml").is_file():
            for flag in load_flags(folder / "flags.yaml", sealed=sealed):
                if flag.key in world.flags:
                    raise CanonError(f"{folder / 'flags.yaml'}: flag {flag.key!r} is registered twice")
                world.flags[flag.key] = flag
    if world.data is not None and (problems := clock_problems(world.data, set(world.flags))):
        raise CanonError(f"{root / 'data' / 'clocks.yaml'}: " + "; ".join(problems))
    if world.data is not None and (root / "feats").is_dir():  # MF.S1: kept from the owner (D-163).
        try:
            feats = load_feats(root / "feats", world.data)
        except FeatError as exc:
            raise CanonError(str(exc)) from exc
        world.data = world.data.model_copy(update={"titles": (*world.data.titles, *feats)})
    if world.data is not None and (root / "jobs").is_dir():  # MF.S4: kept from the owner (D-166).
        try:
            world.data = load_jobs(root / "jobs", world.data)
        except JobError as exc:
            raise CanonError(str(exc)) from exc
    if world.data is not None and (root / "companions").is_dir():  # MF.S6b: kept from the owner (D-170).
        try:
            stories, people = load_companions(root / "companions")
        except StoryError as exc:
            raise CanonError(str(exc)) from exc
        world.data = world.data.model_copy(update={"companion_stories": stories, "written_people": people})
        if problems := people_problems(world.data):
            raise CanonError(f"{root / 'companions'}: " + "; ".join(problems))
    if world.data is not None and (root / "hunts").is_dir():  # MF4.S5: kept from the owner (D-208).
        try:
            deeds, hunts = load_hunts(root / "hunts", world.data)
        except HuntError as exc:
            raise CanonError(str(exc)) from exc
        world.data = world.data.model_copy(update={"rare_deeds": deeds, "rare_hunts": hunts})
    if world.data is not None and (root / "arcs").is_dir():  # Last: a story names no one else's person (D-236).
        try:
            arcs = load_arcs(root / "arcs", world.data, set(world.flags))
        except ArcError as exc:
            raise CanonError(str(exc)) from exc
        world.data = world.data.model_copy(update={"arcs": arcs})
    return world


def load_flags(path: Path, *, sealed: bool) -> list[RegisteredFlag]:
    """Read one part of the flag registry. Sealed flags are set by the engine or beats only (D-012)."""
    try:
        registry = FlagRegistry.model_validate(read_yaml(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise CanonError(f"{path}: {exc}") from exc
    keys = [f.key for f in registry.flags]
    duplicates = sorted({k for k in keys if keys.count(k) > 1})
    if duplicates:
        raise CanonError(f"{path}: duplicate flag keys {duplicates}")
    if sealed and any(f.set_by == "narrator" for f in registry.flags):
        raise CanonError(f"{path}: sealed flags are set by the engine or authored beats, never the narrator")
    return [_registered(f, sealed) for f in registry.flags]


def _registered(flag: Flag, sealed: bool) -> RegisteredFlag:
    return RegisteredFlag(flag.key, flag.kind, flag.set_by, sealed, flag.needs_npc_role)


STATE_FIELDS = ("tier", "level")


def gate_path_problems(world: World) -> list[str]:
    """Gate paths that are neither a registered flag nor a state field (NAR-02, D-024)."""
    gods = set(world.data.god_ids()) if world.data else set()
    problems = []
    for entry in world.lore:
        for path in sorted(entry.gate.paths() if entry.gate else ()):
            head, _, rest = path.partition(".")
            ok = (
                path in STATE_FIELDS
                or (head == "flags" and rest in world.flags)
                or (head == "standing" and rest in gods)
            )
            if not ok:
                problems.append(f"{entry.path.name}: {path}")
    return problems


_TABLES = (
    "gods",
    "affinities",
    "oaths",
    "classes",
    "peoples",
    "affinity_rules",
    "professions",
    "origins",
    "rewards",
    "clocks",
    "combat",
    "items",
    "regions",
    "bounties",
    "everyday_skills",
    "specialities",
    "factions",
    "forms",
    "purposes",
    "sizes",
    "skill_growth",
    "conditions",
    "effects",
    "elements",
    "backlash",
    "skills",
    "talents",
    "discoveries",
    "branches",
)

_LATER_TABLES = (  # M3.5 canon batches and the affinity ruleset's martial map and kits (MA.S3, S3b); optional.
    "titles", "evolutions", "foes", "rifts", "crafts", "petitions", "rival", "martial_affinities", "affinity_kits",
    "affinity_basics", "jobs", "companions", "home", "vows", "past",
    "ally_skills", "weeks", "counts", "own_things", "grounds", "rare_skills", "weathers", "mixes", "trial",
    "stories", "fight_tricks", "talent_growth", "ledger_tasks", "unique_talents",
    "weapon_skills", "skill_evolutions",
)


def load_data(folder: Path) -> GameData:
    raw: dict[str, object] = {}
    later = [name for name in _LATER_TABLES if (folder / f"{name}.yaml").is_file()]
    for name in (*_TABLES, *later):
        path = folder / f"{name}.yaml"
        try:
            raw[name] = read_yaml(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise CanonError(f"{path}: {exc}") from exc
    try:
        raw = new_affinities.merge(raw, new_affinities.read(folder / "affinities"))  # MF15.
    except new_affinities.NewAffinityError as exc:
        raise CanonError(str(exc)) from exc
    try:
        files = adapted.read(folder / "adapted")  # MF7.
        raw = adapted.merge(raw, files)
    except adapted.AdaptedError as exc:
        raise CanonError(str(exc)) from exc
    try:
        raw = uses.merge(raw, uses.together([uses.read(folder / "uses"), *(f.can for f in files)]))  # MF16.
    except uses.UsesError as exc:
        raise CanonError(str(exc)) from exc
    try:
        data = GameData.model_validate(raw)
    except ValidationError as exc:
        raise CanonError(f"{folder}: {exc}") from exc
    _check_references(data, folder)
    if files:
        changed = data.model_copy(update={"skills": data.skills_on(True)})
        problems = adapted.problems(data, files) + _effect_problems(changed, set(data.affinities.all_named()))
        problems += _joined_problems(changed, set(data.affinities.all_named()))
        if problems:
            raise CanonError(f"{folder / 'adapted'}: " + "; ".join(problems))
    return data


def _martial_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Every mapped skill is a martial skill with no affinity, naming 1 or 2 named affinities (MA.S3), beside
    any of MF15's that open it too."""
    skills = {s.id: s for s in data.skills}
    problems: list[str] = []
    for skill_id, names in data.martial_affinities.items():
        skill = skills.get(skill_id)
        if skill is None or skill.affinity is not None or skill.form not in _MARTIAL_FORMS or skill.cut:
            problems.append(f"martial_affinities: {skill_id} is not a martial skill with no affinity")
            continue
        first = [a for a in names if a not in data.affinities.later]
        if not names or len(first) > 2 or len(set(names)) != len(names):
            problems.append(f"martial_affinities: {skill_id} must name 1 or 2 different affinities")
        problems += [f"martial_affinities: {skill_id} names unknown affinity {a}" for a in names if a not in affinities]
    return problems


def _kit_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Every named affinity has a kit of 2 different Common skills of its own, none cut, path or
    evolution (MA.S3b). A world with no kits file has none to check."""
    if not data.affinity_kits:
        return []
    skills = {s.id: s for s in data.skills}
    problems = [f"affinity_kits: {a} has no kit" for a in sorted(affinities - set(data.affinity_kits))]
    for name, ids in data.affinity_kits.items():
        if name not in affinities:
            problems.append(f"affinity_kits: {name} is not a named affinity")
            continue
        if len(ids) != 2 or len(set(ids)) != 2:
            problems.append(f"affinity_kits: {name} must name 2 different skills")
        for skill_id in ids:
            s = skills.get(skill_id)
            if s is None or (s.affinity, s.rarity, s.path, s.evolution, s.cut) != (name, "common", None, None, False):
                problems.append(f"affinity_kits: {name} names {skill_id}, not a Common skill of {name}")
    return problems


def _mix_problems(data: GameData) -> list[str]:
    """Every pair of affinities has a name, every affinity a word to add, and no name is used twice (D-215)."""
    if data.mixes is None:
        return []
    order, mixes = data.affinities.all_named(), data.mixes
    pairs = {(a, b): name for a, row in mixes.pairs.items() for b, name in row.items()}
    every, trios = set(combinations(order, 2)), [three for three, _ in mixes.trios]
    problems = [f"mixes: {a} and {b} have no name" for a, b in sorted(every - set(pairs))]
    problems += [f"mixes: {a} and {b} are not two affinities in order" for a, b in sorted(set(pairs) - every)]
    problems += [f"mixes: {', '.join(t)} are not three affinities in order" for t in sorted(set(trios) - set(combinations(order, 3)))]
    problems += [f"mixes: {', '.join(t)} named twice" for t in sorted({t for t in trios if trios.count(t) > 1})]
    problems += [f"mixes: {a} has no word to add, or is unknown" for a in sorted(set(order) ^ set(mixes.adds))]
    named = [*pairs.values(), *(name for _, name in mixes.trios), *(f"{data.affinities.label(a)} Mage" for a in order)]
    problems += [f"mixes: {n} names two mixes" for n in sorted({n for n in named if named.count(n) > 1})]
    return problems


def _basic_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Every cheap basic is a mana Common skill of its own affinity, no class, no path, not in a kit (MA.S3b)."""
    skills = {s.id: s for s in data.skills}
    problems: list[str] = []
    for name, ids in data.affinity_basics.items():
        if name not in affinities:
            problems.append(f"affinity_basics: {name} is not a named affinity")
            continue
        for skill_id in ids:
            s = skills.get(skill_id)
            if (
                s is None
                or (s.affinity, s.rarity, s.pool, s.classes, s.path, s.evolution, s.cut)
                != (name, "common", "mana", (), None, None, False)
                or skill_id in data.affinity_kits.get(name, ())
            ):
                problems.append(f"affinity_basics: {name} names {skill_id}, not a cheap basic of {name}")
    return problems


def _people_skill_problems(data: GameData, everyday: set[str]) -> list[str]:
    """Each people's skill has an id of its own, two everyday uses and a wider speciality for one (D-286)."""
    taken = everyday | {s.id for s in data.skills} | {s.id for s in data.specialities}
    ids = [p.skill.id for p in data.peoples]
    problems = [f"people skill {i}: id used twice" for i in sorted(set(ids)) if ids.count(i) > 1 or i in taken]
    for people in data.peoples:
        unknown = [c for c in people.trait.kinds if c not in everyday]
        problems += [f"people {people.id}: trait names unknown everyday skill {c}" for c in unknown]
    for skill in (p.skill for p in data.peoples):
        problems += [f"people skill {skill.id}: unknown everyday skill {c}" for c in skill.uses if c not in everyday]
        wider = data.speciality_of(skill.wider)
        if wider is None or wider.category not in skill.uses:
            problems.append(f"people skill {skill.id}: {skill.wider} is no speciality of its two uses")
    return problems


def _speciality_problems(data: GameData, everyday: set[str]) -> list[str]:
    """Every speciality sits under a real category and has an id of its own (skills rework S6)."""
    ids = [s.id for s in data.specialities]
    problems = [f"speciality {i}: id used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    held = {s.id for s in data.skills} | everyday
    for s in data.specialities:
        if s.category not in everyday:
            problems.append(f"speciality {s.id}: unknown category {s.category}")
        if s.id in held:
            problems.append(f"speciality {s.id}: id is also a skill or category")
    return problems


def _gear_problems(data: GameData) -> list[str]:
    """Each gear step is a real item of its ladder's kind, that a trader may sell, better than the one before
    it and of no lower tier (D-230)."""
    terms = data.rewards.gear
    if terms is None:
        return []
    known = {i.id: i for i in data.items}
    problems = []
    for kind, ids in (("weapon", terms.weapons), ("armour", terms.armour)):
        problems += [f"gear: {i} is no {kind}" for i in ids if i not in known or known[i].kind != kind]
        steps = [known[i] for i in ids if i in known]
        problems += [f"gear: {s.id} is too rare to sell" for s in steps if s.rarity not in ("common", "uncommon")]
        problems += [
            f"gear: {b.id} is no step up from {a.id}"
            for a, b in pairwise(steps)
            if (b.damage or b.block_percent) <= (a.damage or a.block_percent) or b.tier < a.tier
        ]
    skills = {s.id for s in data.skills}
    return problems + [f"gear: unknown skill {s}" for s in terms.no_armour_skills if s not in skills]


def _craft_problems(data: GameData, items: set[str]) -> list[str]:
    """Recipes and gathering name real professions, items and check categories (D-121)."""
    crafts, trades = data.crafts, set(data.professions.all())
    everyday = set(data.everyday_ids())
    problems = [f"crafts: unknown profession {p}" for p in crafts.trades if p not in trades]
    problems += [
        f"crafts: trade {p} has unknown category {t.category}" for p, t in crafts.trades.items() if t.category not in everyday
    ]
    problems += [f"crafts: perk for unknown profession {p}" for p in crafts.perks if p not in trades]
    problems += [f"crafts: perk {k.name} has unknown category {k.check}" for k in crafts.perks.values() if k.check not in everyday]
    problems += [
        f"item {i.id}: charm helps unknown category {i.check}"
        for i in data.items
        if i.check is not None and i.check not in everyday
    ]
    ids = [r.id for r in crafts.recipes]
    problems += [f"recipe {i}: id used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for r in crafts.recipes:
        if r.profession not in crafts.trades:
            problems.append(f"recipe {r.id}: profession {r.profession} has no trade")
        named = [r.output, *r.inputs, *([r.fine] if r.fine else [])]
        problems += [f"recipe {r.id}: unknown item {i}" for i in named if i not in items]
    for g in crafts.gathering:
        if g.profession not in crafts.trades:
            problems.append(f"gathering {g.profession}: profession has no trade")
        problems += [f"gathering {g.profession}: unknown item {f.item}" for f in g.finds if f.item not in items]
    for sold in crafts.town_materials:  # Bought at list price, so each needs one.
        item = data.item_of(sold)
        if item is None or item.kind != "material" or item.value_cp <= 0:
            problems.append(f"crafts: town_materials names {sold}, which is no material with a price")
    return problems + _improve_problems(data)


def _improve_problems(data: GameData) -> list[str]:
    """Improving a piece uses real materials, and has a price for every step's tier (D-238)."""
    crafts, terms = data.crafts, data.crafts.improve
    if terms is None:
        return [f"crafts: trade {p} works on gear, but improve is missing" for p, t in crafts.trades.items() if t.works]
    kinds = {i.id: i.kind for i in data.items}
    named = (terms.part, terms.salvage, *terms.counts_as_salvage)
    problems = [f"crafts: improve names {i}, which is no material" for i in named if kinds.get(i) != "material"]
    problems += [f"recipe {r.id}: uses {i}, which only improve may" for r in crafts.recipes for i in named if i in r.inputs]
    if crafts.work is not None and kinds.get(crafts.work.glass) != "material":
        problems.append(f"crafts: gear work takes {crafts.work.glass}, which is no material")
    if (steps := data.rewards.gear) is not None:
        tiers = {i.tier for i in data.items if i.id in (*steps.weapons, *steps.armour)}
        problems += [f"crafts: improve has no salvage for Tier {t}" for t in sorted(tiers - set(terms.salvage_by_tier))]
    return problems


def _home_problems(data: GameData, items: set[str]) -> list[str]:
    """A home's rooms have ids of their own, its tonic is an item and its dearer towns have a board (D-176)."""
    if data.home is None:
        return []
    ids = [r.id for r in data.home.rooms]
    towns = data.jobs.towns if data.jobs is not None else ()
    problems = [f"home room {i}: id used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    problems += [f"home: {t} has no board, so no home stands there" for t in data.home.place_percent if t not in towns]
    if data.home.tonic_item not in items:
        problems.append(f"home: unknown item {data.home.tonic_item}")
    return problems


def _beast_problems(data: GameData, affinities: set[str], classes: set[str]) -> list[str]:
    """Beasts and ally skills name real classes, affinities, checks and live skills (D-181)."""
    live = {s.id for s in data.skills if not s.cut}
    named = [*data.ally_skills.skills, *data.ally_skills.beasts]
    problems = [f"ally_skills: {i} is not a live skill" for i in named if i not in live]
    rules = data.companions
    if rules is None or rules.beast is None:
        return problems
    if len(rules.ways) != 2 or not rules.tricks:
        problems.append("companions: a beast needs both ways and some tricks")
    problems += [f"companions: unknown class {c}" for c in (*rules.beast.classes, *rules.ally_traits) if c not in classes]
    if rules.beast.affinity not in affinities:
        problems.append(f"companions: unknown affinity {rules.beast.affinity}")
    everyday = data.everyday_ids()
    problems += [
        f"companions: trick {i} helps unknown check {t.check}" for i, t in rules.tricks.items() if t.check and t.check not in everyday
    ]
    return problems


def _past_problems(data: GameData) -> list[str]:
    """A past character's grave can hold one keepsake for each everyday skill (MF.S11)."""
    if data.past is None:
        return []
    kept = [i.check for i in data.items if i.keepsake]
    return [f"past: {s} needs one keepsake, not {kept.count(s)}" for s in data.everyday_ids() if kept.count(s) != 1]


def _people_problems(data: GameData) -> list[str]:
    """Residents live at real places and serve real factions; petitions come from real gods (M3.5 item 4)."""
    places = {p.id for p in data.regions.places}
    factions = set(data.faction_ids())
    problems: list[str] = []
    for person in data.regions.notables:
        if person.place is not None and person.place not in places:
            problems.append(f"notable {person.name}: unknown place {person.place}")
        if person.faction is not None and person.faction not in factions:
            problems.append(f"notable {person.name}: unknown faction {person.faction}")
    ids = [p.id for p in data.petitions]
    problems += [f"petition {i}: id used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    gods = set(data.god_ids())
    problems += [f"petition {p.id}: unknown god {p.god}" for p in data.petitions if p.god not in gods]
    if data.companions is not None:
        known = set(data.affinities.basic)
        for name, pair in data.companions.pairs.items():
            if name in {*data.companions.styles, *data.companions.ways}:
                problems.append(f"companion pair {name}: the id is a style's")
            if len(set(pair.affinities) & known) < 2:
                problems.append(f"companion pair {name}: needs two different basic affinities")
    if data.rival is not None:
        scenes = [s.id for s in data.rival.scenes]
        problems += [f"rival scene {i}: id used twice" for i in sorted({i for i in scenes if scenes.count(i) > 1})]
        for text in data.rival.rumours:
            try:
                text.format(name="", level=0, god="")
            except (KeyError, IndexError, ValueError):
                problems.append(f"rival rumour {text!r}: use only {{name}}, {{level}} and {{god}}")
    return problems


def _rift_problems(data: GameData, items: set[str]) -> list[str]:
    """Foes and rifts name real threats, intents, items, places and foes, and floors run 1, 2, 3 (D-116)."""
    problems = foe_problems(data.foes, data)
    foes = {f.id for f in data.foes}
    places = {p.id for p in data.regions.places}
    for rift in data.rifts:
        if rift.place not in places:
            problems.append(f"rift {rift.id}: unknown place {rift.place}")
        if rift.affinity is not None and rift.affinity not in data.affinities.basic:
            problems.append(f"rift {rift.id}: affinity {rift.affinity} is not a basic affinity")
        if rift.floor_xp not in data.rewards.xp:
            problems.append(f"rift {rift.id}: unknown XP kind {rift.floor_xp}")
        if [f.n for f in rift.floors] != list(range(1, len(rift.floors) + 1)):
            problems.append(f"rift {rift.id}: floors must run 1, 2, 3 in order")
        for floor in rift.floors:
            problems += [f"rift {rift.id} floor {floor.n}: unknown foe {f}" for f in floor.foes if f not in foes]
        if rift.core is not None:
            if rift.core.title not in {t.id for t in data.titles}:
                problems.append(f"rift {rift.id}: unknown core title {rift.core.title}")
            problems += [f"rift {rift.id}: unknown core item {i}" for i in rift.core.items if i not in items]
            entities = {*data.faction_ids(), *data.god_ids()}
            for entity, change in rift.core.standing.items():
                if entity not in entities:
                    problems.append(f"rift {rift.id}: unknown Standing entity {entity}")
                if change[:1] not in "+-" or change[1:] not in data.rewards.standing:
                    problems.append(f"rift {rift.id}: Standing change {change} is not like +notable")
    return problems


MARTIAL = "martial"  # The affinity an own effect of a no-affinity skill names (D-112).
_MARTIAL_FORMS = ("strike", "guard", "move")  # D-056 (1): skills with no affinity.
_LONG_FORMS = ("bolt", "strike", "bind", "ward", "guard", "wall")
_LONG_EFFECTS = ("retaliate", "summon", "sustain", "regrow", "bonus", "narrow", "deflect")


def _magic_problems(data: GameData, affinities: set[str], classes: set[str]) -> list[str]:
    """Forms, sizes, conditions and skills agree with each other (docs/specs/magic.md, S1)."""
    problems = [f"forms: no rule for {f}" for f in FORMS if data.form_rule(f) is None]
    if len({f.id for f in data.forms}) != len(data.forms):
        problems.append("form ids must be unique")
    if len({p.id for p in data.purposes}) != len(data.purposes):
        problems.append("purpose ids must be unique")
    skills = {s.id: s for s in data.skills}
    problems += [f"purpose {p.id}: unknown skill {s}" for p in data.purposes for s in p.skills if s not in skills]
    rules = data.affinity_rules  # One offer of an affinity's Common skills (MP.S3), and one more (MP2.S12).
    for table, rows in (("style_offer", rules.style_offer), ("second_offer", rules.second_offer)):
        problems += [
            f"{table} {affinity}: {s} is not a Common {affinity} skill"
            for affinity, offer in rows.items()
            for s in offer
            if s not in skills or (skills[s].affinity, skills[s].rarity) != (affinity, "common")
        ]
    problems += [
        f"second_offer {affinity}: {s} is in its first offer too"
        for affinity, offer in rules.second_offer.items()
        for s in offer
        if s in rules.style_offer.get(affinity, ())
    ]
    problems += _ground_problems(data, affinities)
    problems += _trick_problems(data)
    problems += _own_problems(data, affinities)
    for condition in data.conditions:
        problems += [
            f"condition {condition.id}: unknown affinity {a}" for a in condition.applied_by if a not in affinities
        ]
    conditions = {c.id for c in data.conditions}
    if data.elements is not None:
        for foe, row in data.elements.affinities.items():
            named = (foe, *row.weak_to, *row.resists)
            problems += [f"elements {foe}: unknown affinity {a}" for a in named if a not in affinities]
            problems += [f"elements {foe}: weak to and resists {a}" for a in set(row.weak_to) & set(row.resists)]
        for pair in data.elements.pairs:
            if pair.condition not in conditions:
                problems.append(f"pair {pair.id}: unknown condition {pair.condition}")
            if pair.affinity not in affinities:
                problems.append(f"pair {pair.id}: unknown affinity {pair.affinity}")
    if data.backlash is not None:
        problems += [f"backlash: unknown affinity {a}" for a in data.backlash.flavour if a not in affinities]
    if len({s.id for s in data.skills}) != len(data.skills):
        problems.append("skill ids must be unique")
    for skill in data.skills:
        if skill.form is None:
            problems.append(f"skill {skill.id}: no form")
        if skill.affinity is not None and skill.affinity not in affinities:
            problems.append(f"skill {skill.id}: unknown affinity {skill.affinity}")
        problems += [f"skill {skill.id}: unknown class {c}" for c in skill.classes if c not in classes]
        if (skill.pool is None) != (skill.cost == 0):
            problems.append(f"skill {skill.id}: a pool needs a cost and a cost needs a pool")
        if skill.affinity is None and skill.form is not None and skill.form not in _MARTIAL_FORMS:
            # A no-affinity spell form (the workshop's class tricks, D-098) draws on mana, never stamina.
            if skill.pool == "stamina":
                problems.append(f"skill {skill.id}: a no-affinity {skill.form} skill uses mana, not stamina")
    problems += [
        f"class {c.id}: unknown affinity {c.affinity}"
        for c in data.classes
        if c.affinity is not None and c.affinity not in affinities
    ]
    problems += _path_problems(data) + _effect_problems(data, affinities) + _joined_problems(data, affinities)
    return (
        problems
        + _talent_problems(data, affinities, classes)
        + _growth_problems(data, affinities)
        + _skill_evolution_problems(data)
        + _talent_growth_problems(data, affinities)
        + _unique_talent_problems(data, affinities)
        + _task_problems(data)
        + _rare_problems(data, affinities)
        + _discovery_problems(data, affinities)
        + _branch_problems(data, affinities)
    )


def _own_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Each own thing has its own id and place in its affinity, a count and skills that exist, and offers
    Common skills of its own; a skill `needs` another of its affinity (MP3, D-199)."""
    skills = {s.id: s for s in data.skills}
    ids = [t.id for t in data.own_things]
    problems = ["own thing ids must be unique"] if len(set(ids)) != len(ids) else []
    listed = [s for t in data.own_things for s in t.skills]
    problems += [f"skill {s}: in more than one own thing" for s in sorted({s for s in listed if listed.count(s) > 1})]
    places = [(t.affinity, t.order) for t in data.own_things]
    problems += [f"{a}: two own things of order {n}" for a, n in sorted({p for p in places if places.count(p) > 1})]
    for thing in data.own_things:
        where = f"own thing {thing.id}"
        if thing.affinity not in affinities:
            problems.append(f"{where}: unknown affinity {thing.affinity}")
        if thing.stock is not None and thing.stock not in data.counts:
            problems.append(f"{where}: unknown count {thing.stock}")
        if not thing.short or any(c.isdigit() for c in thing.short):
            problems.append(f"{where}: short must be one line without numbers")
        problems += [
            f"{where}: {s} is not a {thing.affinity} skill"
            for s in thing.skills
            if s not in skills or skills[s].affinity != thing.affinity
        ]
        problems += [f"{where}: {s} is older, but not in skills" for s in thing.older if s not in thing.skills]
        problems += [
            f"{where}: offers {s}, which is not a Common skill of its own"
            for s in thing.offer
            if s not in thing.skills or s not in skills or skills[s].rarity != "common"
        ]
    problems += [
        f"skill {s.id}: needs {s.needs}, which is not another {s.affinity} skill"
        for s in data.skills
        if s.needs is not None
        and (s.needs == s.id or s.needs not in skills or skills[s.needs].affinity != s.affinity)
    ]
    return problems


def _joined_problems(data: GameData, affinities: set[str]) -> list[str]:
    """A joined skill names two different affinities, is Uncommon, waits 3 turns (longer only where it was turned
    down, D-251), has its own effects and is for the affinity rules alone; it leans on a path of one of the two,
    and nothing but a full rest gives it (MP3, D-199)."""
    problems = [f"skill {s.id}: leans on a path but joins nothing" for s in data.skills if s.leans and not s.joins]
    offered = {s for t in data.own_things for s in t.skills}
    offered |= {s for row in data.affinity_rules.style_offer.values() for s in row} | data.basic_ids()
    offered |= {s for row in data.affinity_rules.second_offer.values() for s in row}
    offered |= {s for row in data.affinity_kits.values() for s in row}
    of = {t.id: t.affinity for t in data.own_things}
    for s in data.skills:
        if s.mix and (s.affinities or s.classes or not s.affinity_only or s.mix < 2 or s.id in offered):
            problems.append(f"skill {s.id}: a play for a mix has no affinity or class, needs 2 or more, "
                            "is affinity_only and comes only from a full rest")  # fmt: skip
        if s.joins is None:
            continue
        if s.joins not in affinities or s.affinity in (None, s.joins):
            problems.append(f"skill {s.id}: joins {s.affinity} and {s.joins}, which are not two affinities")
        shape = (s.rarity, s.cooldown >= 3, s.affinity_only, bool(s.effects), s.classes)
        if shape != ("uncommon", True, True, True, ()):
            problems.append(f"skill {s.id}: a joined skill is Uncommon, waits 3 or more, is affinity_only "
                            "and has effects")  # fmt: skip
        if s.path or s.evolution or s.needs or s.id in offered:
            problems.append(f"skill {s.id}: a joined skill comes only from a full rest")
        if s.leans is not None and of.get(s.leans) not in s.affinities:
            problems.append(f"skill {s.id}: leans on {s.leans}, which is not a path of either affinity")
    return problems


def _effect_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Signatures and the skills that use them agree (docs/specs/skills-rework.md, Data; D-102)."""
    problems = ["effect ids must be unique"] if len({e.id for e in data.effects}) != len(data.effects) else []
    conditions = {c.id for c in data.conditions}
    for effect in data.effects:
        if effect.affinity not in affinities and effect.affinity != MARTIAL:
            problems.append(f"effect {effect.id}: unknown affinity {effect.affinity}")
        named = effect.params.get("condition")
        if named is not None and named not in conditions:
            problems.append(f"effect {effect.id}: unknown condition {named}")
        when = effect.params.get("when", {})
        problems += [
            f"effect {effect.id}: unknown test {k} in when"
            for k in (when if isinstance(when, dict) else ())
            if k not in EFFECT_WHEN
        ]
        does = effect.params.get("does")
        if effect.kind == "own" and (does not in (*OWN_DOES, *data.own_does) or (does != "spend_all" and "says" not in effect.params)):
            problems.append(f"effect {effect.id}: an own effect does one of {(*OWN_DOES, *data.own_does)}, and says what in words")
        counted = effect.kind in ("charge", "release") or (effect.kind == "own" and does == "spend_all")
        if counted and effect.params.get("count") not in data.counts:
            problems.append(f"effect {effect.id}: unknown count {effect.params.get('count')}")
        problems += _stance_problems(data, effect) + _shell_problems(data, effect)
        problems += _answer_problems(data, effect) + _later_problems(effect)
        problems += _hold_problems(effect) + _body_problems(data, effect) + _ground_kind_problems(data, effect)
        add = effect.params.get("add")
        if effect.kind == "charge" and not (isinstance(add, int) and add >= 1):
            problems.append(f"effect {effect.id}: a charge adds 1 or more")
        problems += [
            f"effect {effect.id}: grows {k}, which is not a number in params"
            for k in effect.grows
            if not isinstance(effect.params.get(k), int)
        ]
    known = {e.id: e for e in data.effects}
    for skill in data.skills:
        if len(skill.effects) > 2 or len(set(skill.effects)) != len(skill.effects):
            problems.append(f"skill {skill.id}: effects are 0 to 2 different signatures")
        for effect_id in skill.effects:
            found = known.get(effect_id)
            if found is None:
                problems.append(f"skill {skill.id}: unknown effect {effect_id}")
            elif found.affinity != (skill.affinity or MARTIAL):
                problems.append(f"skill {skill.id}: effect {effect_id} is {found.affinity}, not its affinity")
    return problems + _long_problems(data)


def _long_problems(data: GameData) -> list[str]:
    """A long version (MF5, D-210) sits on a skill that costs something and is used in a fight, each turn of
    it does something, and what it names exists."""
    problems, effects = [], {e.id: e for e in data.effects}
    for skill in [s for s in data.skills if s.long is not None]:
        assert skill.long is not None
        if skill.pool is None or skill.form not in _LONG_FORMS:
            problems.append(f"skill {skill.id}: a long version needs a cost and a form that attacks, holds or guards")
        now, then = skill.long.casting, skill.long.lands
        late = now.hits or now.aimed or now.pierces or now.routs
        if late or then.eases or then.aside or then.rusher:
            problems.append(f"skill {skill.id}: hits come as it lands, and what meets a blow while it is cast")
        for part in (skill.long.casting, skill.long.lands):
            if not part.model_dump(exclude={"says", "turns"}, exclude_defaults=True):
                problems.append(f"skill {skill.id}: a turn of its long version does nothing")
            if part.ground is not None and part.ground not in data.grounds:
                problems.append(f"skill {skill.id}: unknown ground {part.ground}")
            problems += [
                f"skill {skill.id}: unknown condition {name}"
                for name in (part.condition, part.rusher)
                if name is not None and data.condition_of(name) is None
            ]
            problems += [
                f"skill {skill.id}: {name} is not a signature that stays on the character"
                for name in part.effects
                if (found := effects.get(name)) is None or found.kind not in _LONG_EFFECTS
            ]
    return problems


def _stance_problems(data: GameData, effect: Effect) -> list[str]:
    """A `stance` has 1 or 2 sides, and each names counts that exist (MP.S2, D-180)."""
    if effect.kind != "stance":
        return []
    sides = effect.params.get("sides")
    if not isinstance(sides, list) or not 1 <= len(sides) <= 2:
        return [f"effect {effect.id}: a stance has 1 or 2 sides"]
    problems = [
        f"effect {effect.id}: unknown count {count}"
        for side in sides
        for count in (side.gain, side.spend, side.keeps)
        if count is not None and count not in data.counts
    ]
    problems += [
        f"effect {effect.id}: count {side.gain} has no gains words"
        for side in sides
        if side.gain in data.counts and not data.counts[side.gain].gains
    ]
    known = {c.id for c in data.conditions}
    problems += [
        f"effect {effect.id}: unknown condition {side.strikers.condition}"
        for side in sides
        if side.strikers is not None and side.strikers.condition not in known
    ]
    return problems


def _shell_problems(data: GameData, effect: Effect) -> list[str]:
    """A `shell` is worth 1 % HP or more, its most is no less, and who breaks it gets a condition that exists;
    a `shed` adds 1 hit or more (MP2.S7, D-198)."""
    n = effect.params
    if effect.kind == "shed":
        hits = n.get("hits")
        return [] if isinstance(hits, int) and hits >= 1 else [f"effect {effect.id}: a shed adds 1 hit or more"]
    if effect.kind != "shell":
        return []
    problems = []
    size, most = n.get("percent", 0), n.get("to", n.get("percent", 0))
    if not (isinstance(size, int) and isinstance(most, int) and most >= max(size, 1)):
        problems.append(f"effect {effect.id}: a shell holds 1 % HP or more, and no less than one use gives")
    if not size and not n.get("overheal"):
        problems.append(f"effect {effect.id}: nothing fills the shell")
    burst = n.get("burst")
    if burst is not None:
        known = isinstance(burst, dict) and data.condition_of(str(burst.get("condition"))) is not None
        lasts = burst.get("exchanges") if isinstance(burst, dict) else None
        if not (known and isinstance(lasts, int) and lasts >= 1):
            problems.append(f"effect {effect.id}: a burst names a known condition and its exchanges")
    return problems


def _answer_problems(data: GameData, effect: Effect) -> list[str]:
    """An `answer` and a `foe_intent` test name a blow a foe can show, a `foresee` looks 1 move ahead or more,
    and a `tie` holds 2 foes or more and shares something (MP2.S8, D-198)."""
    n, problems = effect.params, []
    blows = [i.id for i in data.combat.intents if i.damage_percent]
    when = n.get("when")
    if isinstance(when, dict) and "foe_intent" in when and when["foe_intent"] not in blows:
        problems.append(f"effect {effect.id}: foe_intent is one of {blows}")
    if effect.kind == "answer":
        if n.get("intent") not in [*blows, "any"]:
            problems.append(f"effect {effect.id}: an answer meets one of {[*blows, 'any']}")
        if not _at_least(n.get("hits"), 1):
            problems.append(f"effect {effect.id}: an answer costs the foe 1 hit or more")
    if effect.kind == "foresee" and not _at_least(n.get("intents"), 1):
        problems.append(f"effect {effect.id}: a foresee shows 1 move or more")
    if effect.kind == "tie":
        if not _at_least(n.get("foes"), 2):
            problems.append(f"effect {effect.id}: a tie holds 2 foes or more")
        if n.get("shares") not in TIE_SHARES:
            problems.append(f"effect {effect.id}: a tie shares one of {list(TIE_SHARES)}")
    return problems


def _later_problems(effect: Effect) -> list[str]:
    """A `later` waits 1 turn or more for something of 1 or more, and one that grows has a most above it; a
    `pass_debt` adds 1 hit or more; an `away` lasts 1 exchange or more (MP2.S9, D-198)."""
    n, problems = effect.params, []
    if effect.kind == "later":
        if n.get("does") not in LATER_DOES:
            problems.append(f"effect {effect.id}: a later does one of {list(LATER_DOES)}")
        if not _at_least(n.get("turns"), 1) or not _at_least(n.get("amount"), 1):
            problems.append(f"effect {effect.id}: a later waits 1 turn or more for an amount of 1 or more")
        grows, most, amount = n.get("per_guard"), n.get("to"), n.get("amount")
        if grows is not None and not (
            _at_least(grows, 1) and isinstance(most, int) and isinstance(amount, int) and most > amount
        ):
            problems.append(f"effect {effect.id}: a later that grows has a most above its amount")
    if effect.kind == "pass_debt" and not _at_least(n.get("hits"), 1):
        problems.append(f"effect {effect.id}: a pass_debt adds 1 hit or more")
    if effect.kind == "away" and not _at_least(n.get("exchanges"), 1):
        problems.append(f"effect {effect.id}: an away lasts 1 exchange or more")
    return problems


def _hold_problems(effect: Effect) -> list[str]:
    """A `hold` spreads its harm over 1 turn or more, an `ease` takes 1 to 100 percent, and a `charge` that
    waits for something waits for a blow that hurts (MP2.S10, D-198)."""
    n, problems = effect.params, []
    if effect.kind == "hold" and not _at_least(n.get("turns"), 1):
        problems.append(f"effect {effect.id}: a hold spreads its harm over 1 turn or more")
    percent = n.get("percent")
    if effect.kind == "ease" and not (isinstance(percent, int) and 1 <= percent <= 100):
        problems.append(f"effect {effect.id}: an ease takes 1 to 100 percent")
    if effect.kind == "charge" and n.get("on", "hurt") != "hurt":
        problems.append(f"effect {effect.id}: a charge builds when cast, or on: hurt")
    return problems


def _body_problems(data: GameData, effect: Effect) -> list[str]:
    """A `body` has a name and takes 1 blow or more; a `mend_body`, a `spend_body` and a `body_stands` test
    name the `body` they work on, and the first two do something with it (MP2.S11, D-198)."""
    n, problems = effect.params, []
    if effect.kind == "body":
        if not n.get("name") or not _at_least(n.get("blows"), 1) or not _at_least(n.get("every"), 0):
            problems.append(f"effect {effect.id}: a body has a name, takes 1 blow or more and may strike")
    when = n.get("when")
    named = [str(n.get("of"))] if effect.kind in ("mend_body", "spend_body") else []
    named += [str(when["body_stands"])] if isinstance(when, dict) and "body_stands" in when else []
    if named:
        bodies = {e.id for e in data.effects if e.kind == "body"}
        problems += [f"effect {effect.id}: unknown body {b}" for b in named if b not in bodies]
    if effect.kind == "mend_body" and not _at_least(n.get("blows"), 1):
        problems.append(f"effect {effect.id}: a mend_body gives back 1 blow or more")
    if effect.kind == "spend_body" and not _at_least(n.get("hits"), 1):
        problems.append(f"effect {effect.id}: a spend_body does 1 hit or more")
    return problems


def _trick_problems(data: GameData) -> list[str]:
    """Each result of a trick that is a condition names one that exists (D-254)."""
    known = {None, *(c.id for c in data.conditions)}
    rows = data.fight_tricks.results if data.fight_tricks is not None else {}
    return [f"fight trick {i}: unknown condition {r.condition}" for i, r in rows.items() if r.condition not in known]


def _ground_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Each ground's row names affinities and conditions that exist, and none is called plain (MP2.S12)."""
    conditions = {c.id for c in data.conditions}
    problems = [f"ground {PLAIN}: plain ground has no row"] if PLAIN in data.grounds else []
    laid = [(w, row.ground) for w, row in data.weathers.items() if row.ground is not None]
    problems += [f"weather {w}: unknown ground {g}" for w, g in laid if g not in data.grounds]
    for ground, row in data.grounds.items():
        rows = (row.marks, row.holds, row.strikers, row.burst, row.worst)
        named = [m.condition for m in rows if m is not None] + ([row.bars] if row.bars else [])
        problems += [f"ground {ground}: unknown condition {c}" for c in named if c not in conditions]
        mine = [r.affinity for r in (row.skills, row.feeds, row.marks) if r is not None]
        mine += [row.ended_by] if row.ended_by else []
        problems += [f"ground {ground}: unknown affinity {a}" for a in mine if a not in affinities]
        if row.burst is not None and row.ended_by is None:
            problems.append(f"ground {ground}: nothing sets off its burst")
    return problems


def _ground_kind_problems(data: GameData, effect: Effect) -> list[str]:
    """A `ground` and a `when` that reads it name a row or plain ground, a `worst` has a condition of its own
    for plain ground, and a `throw` costs 1 hit or more (MP2.S12, D-198)."""
    n, problems = effect.params, []
    when, longer = n.get("when"), n.get("longer")
    named: list[object] = [n.get("to")] if effect.kind == "ground" else []
    named += [when["ground"]] if isinstance(when, dict) and "ground" in when else []
    named += [longer.get("ground")] if isinstance(longer, dict) else []
    problems += [f"effect {effect.id}: unknown ground {g}" for g in named if g not in (*data.grounds, PLAIN)]
    if effect.kind == "worst" and not (n.get("condition") and _at_least(n.get("exchanges"), 1)):
        problems.append(f"effect {effect.id}: a worst has a condition and its exchanges for plain ground")
    if effect.kind == "throw" and not _at_least(n.get("hits"), 1):
        problems.append(f"effect {effect.id}: a throw costs the next foe 1 hit or more")
    return problems


def _at_least(value: object, least: int) -> bool:
    return isinstance(value, int) and value >= least


def _rare_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Rarer abilities have ids of their own, shared with no other skill, and name real affinities (D-208)."""
    if data.rare_skills is None:
        return []
    rows = data.rare_skills.skills
    problems = ["rare skill ids must be unique"] if len({s.id for s in rows}) != len(rows) else []
    others = {s.id for s in data.skills}
    problems += [f"rare skill {s.id}: another skill has this id" for s in rows if s.id in others]
    problems += [
        f"rare skill {s.id}: unknown affinity {a}" for s in rows for a in s.affinities if a not in affinities
    ]
    return problems


def _growth_problems(data: GameData, affinities: set[str]) -> list[str]:
    """The ways a skill can grow: ids once each, known affinities, and texts whose gaps can be filled (D-258)."""
    if data.skill_growth is None:
        return []
    rows = data.skill_growth.rows
    problems = ["skill growth: way ids must be unique"] if len({w.id for w in rows}) != len(rows) else []
    for way in rows:  # One for an affinity that is still closed waits with it.
        if way.affinity is not None and way.affinity not in {*affinities, *data.affinities.closed}:
            problems.append(f"skill growth {way.id}: unknown affinity {way.affinity}")
        texts = [way.text, way.outside, *way.by_form.values()]
        gaps = {name for text in texts for _, name, _, _ in Formatter().parse(text) if name is not None}
        known = {"percent", "more", "affinity", *way.params}
        problems += [f"skill growth {way.id}: unknown gap {g}" for g in sorted(gaps - known)]
        if (way.affinity is not None or way.skill is not None) and not way.outside:
            problems.append(f"skill growth {way.id}: a way of its own says what it does outside fights")
    skills = [t.skill for t in data.skill_growth.techniques]
    problems += [f"skill growth: {s} has two techniques" for s in sorted(set(skills)) if skills.count(s) > 1]
    for t in data.skill_growth.techniques:  # One for a skill of an affinity that is not open yet waits with it.
        gaps = {name for _, name, _, _ in Formatter().parse(t.text) if name is not None}
        problems += [f"skill growth {t.name}: unknown gap {g}" for g in sorted(gaps - set(t.params))]
    whose = [w.skill for w in rows if w.skill is not None]  # One of an affinity not open yet waits with it.
    enough = data.skill_growth.ways + len(data.skill_growth.uses) - 1
    for s in dict.fromkeys(whose):  # Its last growth still offers a full choice.
        if whose.count(s) < enough:
            problems.append(f"skill growth: {s} has {whose.count(s)} ways of its own and needs {enough}")
    owners = [w.affinity for w in rows if w.affinity is not None]
    problems += [f"skill growth: {a} has two ways" for a in sorted({a for a in owners if owners.count(a) > 1})]
    return problems


def _skill_evolution_problems(data: GameData) -> list[str]:
    """Evolutions: ids once each, skills that exist, two sides, and texts whose gaps can be filled (D-327)."""
    if data.skill_evolutions is None:
        return []
    rows, skills = data.skill_evolutions.rows, {s.id for s in data.skills}
    problems = ["skill evolutions: ids must be unique"] if len({r.id for r in rows}) != len(rows) else []
    for row in rows:
        gaps = {name for t in (row.text, row.outside) for _, name, _, _ in Formatter().parse(t) if name is not None}
        problems += [f"skill evolution {row.id}: unknown gap {g}" for g in sorted(gaps - set(row.params))]
        problems += [f"skill evolution {row.id}: unknown skill {s}" for s in row.skills if s not in skills]
        if not row.outside:
            problems.append(f"skill evolution {row.id}: it says what it does outside fights")
    return problems


def _task_problems(data: GameData) -> list[str]:
    """The Ledger's small tasks: ids once each, items that exist, conditions that read an event, texts whose gaps
    can be filled, and enough that fit anyone to fill every place without the kind just done (D-256)."""
    table = data.ledger_tasks
    if table is None:
        return []
    ids, items = [r.id for r in table.rows], {i.id for i in data.items}
    problems = ["ledger tasks: ids must be unique"] if len(set(ids)) != len(ids) else []
    if sum(r.needs is None for r in table.rows) < table.held:
        problems.append("ledger tasks: too few fit every character")
    for row in table.rows:
        where = f"ledger task {row.id}"
        problems += [f"{where}: unknown item {i}" for i in row.pays if i not in items]
        gaps = {name for _, name, _, _ in Formatter().parse(row.how) if name is not None}
        filled = {"weaves": {"changes", "cost"}, "outside_spell": {"spell"}}.get(row.needs or "", set())
        problems += [f"{where}: unknown gap {g}" for g in sorted(gaps - filled)]
        for when in (c.when for c in row.counts if c.when is not None):
            try:
                paths = parse(when).paths()
            except GateError as exc:
                problems.append(f"{where}: {exc}")
                continue
            problems += [f"{where}: {p} is no field of an event" for p in sorted(paths) if not p.startswith("event.")]
    return problems


def _unique_talent_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Every affinity brings its parts, no id is said twice, and every pair that is named is a pair."""
    table = data.unique_talents
    if table is None:
        return []
    problems = [f"unique talents: no parts for {a}" for a in sorted(affinities - set(table.affinities))]
    rows = list(table.affinities.values())
    for what, ids in (
        ("moment", [p.id for r in rows for p in r.moments]),
        ("change", [p.id for r in rows for p in r.changes]),
    ):
        problems += [f"unique talents: {what} {i} is there twice" for i in {*ids} if ids.count(i) > 1]
    for pair in (*table.taken, *table.once, *table.never):
        moment, _, change = pair.partition(" ")
        if moment not in table.moments or change not in table.changes:
            problems.append(f"unique talents: {pair} is no moment and change")
    for own in table.pairs:
        if own.moment not in table.moments or own.change not in table.changes:
            problems.append(f"unique talents: {own.moment} {own.change} is no moment and change")
    for gift, feat in table.repeats.items():
        if table.gift(gift) is None or data.talent_of(feat) is None:
            problems.append(f"unique talents: {gift} is no gift or {feat} is no feat")
    return problems


def _talent_growth_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Every Talent that is no Legendary has its two ways, and both they and the pairs name known ones."""
    table = data.talent_growth
    if table is None or data.talents is None:
        return []
    known = {t.rule_key for t in data.talents.talents if t.rarity != "legendary"}
    offered = {t.rule_key for t in data.talents.talents if t.rarity != "legendary" and t.offered}
    problems = [f"talent growth: no ways for {k}" for k in sorted(offered - set(table.ways))]
    problems += [f"talent growth: no Talent is {k}" for k in sorted(set(table.ways) - known)]
    problems += [
        f"talent growth: a pair names {k}, and no Talent is that"
        for k in sorted({k for pair in table.pairs for k in pair.of} - known)
    ]
    problems += [
        f"talent growth {key}: says without being built"
        for key, ways in table.ways.items()
        if any(w.says and not w.built for w in ways)
    ]
    problems += [f"talent growth: no mark for {a}" for a in sorted(affinities - set(table.marks))]
    problems += [
        f"talent growth: {a}'s mark {c} is no condition, or one that stops an attack"
        for a, c in table.marks.items()
        if a in affinities and ((row := data.condition_of(c)) is None or row.effect == "no_blow")
    ]
    return problems


def _talent_problems(data: GameData, affinities: set[str], classes: set[str]) -> list[str]:
    """Talent tags, targets and growth name things that exist (docs/specs/magic.md A3, A4, A10)."""
    if data.talents is None:
        return []
    known = affinities | classes | {p.id for p in data.peoples} | {o.id for o in data.origins.origins}
    talents = data.talents.talents
    problems = ["talent ids must be unique"] if len({t.id for t in talents}) != len(talents) else []
    for talent in talents:
        problems += [f"talent {talent.id}: unknown tag {tag}" for tag in talent.tags if tag not in known]
        if talent.excludes_trait is not None and talent.excludes_trait not in classes:
            problems.append(f"talent {talent.id}: unknown class {talent.excludes_trait}")
        target = talent.params.get("target")
        if target is not None and target not in affinities and target not in FORMS:
            problems.append(f"talent {talent.id}: unknown target {target}")
        forms = talent.params.get("forms", [])
        if isinstance(forms, list):
            problems += [
                f"talent {talent.id}: unknown form {f}" for f in forms if f not in FORMS and f != "spell"
            ]
        for key in ("from", "also"):
            value = talent.params.get(key)
            if value is not None and value not in affinities:
                problems.append(f"talent {talent.id}: unknown affinity {value}")
        adds = talent.params.get("adds")
        if adds is not None and adds not in RIDER_ADDS:
            problems.append(f"talent {talent.id}: a rider adds one of {', '.join(RIDER_ADDS)}")
        pays_from = talent.params.get("pays_from")
        if pays_from is not None and pays_from != "stamina":
            problems.append(f"talent {talent.id}: Iron Breath pays from stamina (D-084)")
        if talent.params.get("pays", PRICES[0]) not in PRICES:
            problems.append(f"talent {talent.id}: pays in one of {', '.join(PRICES)}")
        purpose = talent.params.get("purpose")
        if purpose not in (None, ANY_PURPOSE) and data.purpose_of(str(purpose)) is None:
            problems.append(f"talent {talent.id}: unknown purpose {purpose}")
        if talent.kind == "once" and talent.params["act"] not in ACTS:
            problems.append(f"talent {talent.id}: unknown act {talent.params['act']}")
        condition = talent.params.get("condition")
        if condition is not None and data.condition_of(str(condition)) is None:
            problems.append(f"talent {talent.id}: unknown condition {condition}")
        if talent.kind == "wild" and not data.talents.wild:
            problems.append(f"talent {talent.id}: no wild rows")
        if talent.kind == "another_way" and not data.talents.ways:
            problems.append(f"talent {talent.id}: no ways")
        waits = talent.rarity == "legendary" or talent.kind in UNGROWN  # Theirs comes later (D-207, D-216).
        if talent.kind not in data.talents.growth and not waits:
            problems.append(f"talent {talent.id}: no growth for {talent.kind}")
    for row in data.talents.wild:
        if (row.does == "condition") != (row.condition is not None and data.condition_of(row.condition) is not None):
            problems.append(f"wild row {row.id}: a condition row names a known condition")
    for kind, steps in data.talents.growth.items():
        problems += [f"growth {kind}: tier {n} outside 2 to 7" for s in steps for n in s.tiers if not 2 <= n <= 7]
    return problems


def _branch_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Branch ids are unique, each names a known affinity, and each affinity with branches has 2 or 3 (S7).

    An `adds_condition` condition is not checked against `conditions.yaml`: S3 adds `shaken` and `blinded`, and
    until then those branches apply nothing (D-077)."""
    problems = []
    if len({b.id for b in data.branches}) != len(data.branches):
        problems.append("branch ids must be unique")
    counts: dict[str, int] = {}
    for branch in data.branches:
        if branch.affinity not in affinities:
            problems.append(f"branch {branch.id}: unknown affinity {branch.affinity}")
        counts[branch.affinity] = counts.get(branch.affinity, 0) + 1
    problems += [f"branches of {a}: {n}, not 2 or 3" for a, n in sorted(counts.items()) if not 2 <= n <= 3]
    return problems


def _path_problems(data: GameData) -> list[str]:
    """Paths and path skills agree (D-099 (2); docs/specs/skills-rework.md, Data)."""
    owner = {p.id: c.id for c in data.classes for p in c.paths}
    problems = [f"path {p}: used by more than one class" for p in {p for p in owner if _path_ids(data).count(p) > 1}]
    for skill in data.skills:
        if skill.path is None:
            continue
        if skill.path not in owner:
            problems.append(f"skill {skill.id}: unknown path {skill.path}")
        elif skill.classes != (owner[skill.path],):
            problems.append(f"skill {skill.id}: its classes must be exactly [{owner[skill.path]}] for path {skill.path}")
    for path, class_id in sorted(owner.items()):
        count = sum(1 for s in data.skills if s.path == path and s.tier == 1)
        if count != 2:
            problems.append(f"path {path} of {class_id}: {count} skills, not 2")
        for tier in sorted({s.tier for s in data.skills if s.path == path and s.tier > 1}):
            if sum(1 for s in data.skills if s.path == path and s.tier == tier) != 1:
                problems.append(f"path {path} of {class_id}: more than 1 Tier {tier} skill")  # D-128
    for c in data.classes:
        has_skills = any(c.id in s.classes for s in data.skills)
        if has_skills and len(c.paths) != 3:
            problems.append(f"class {c.id}: {len(c.paths)} paths, not 3")
    return problems


def _path_ids(data: GameData) -> list[str]:
    return [p.id for c in data.classes for p in c.paths]


def _discovery_problems(data: GameData, affinities: set[str]) -> list[str]:
    """Each discovery names a known skill that costs something, earned in that skill's own affinity (S6)."""
    skills = {s.id: s for s in data.skills}
    problems = []
    if len({d.skill for d in data.discoveries}) != len(data.discoveries):
        problems.append("discovery skills must be unique")
    for found in data.discoveries:
        skill = skills.get(found.skill)
        if skill is None:
            problems.append(f"discovery {found.skill}: unknown skill")
            continue
        if found.needs.affinity != "martial" and found.needs.affinity not in affinities:
            problems.append(f"discovery {found.skill}: unknown affinity {found.needs.affinity}")
        if found.needs.affinity != (skill.affinity or "martial"):
            problems.append(f"discovery {found.skill}: needs {found.needs.affinity} uses but is {skill.affinity}")
        if skill.classes:
            problems.append(f"discovery {found.skill}: a discovered skill is no class's offer")
        if skill.joins is not None:
            problems.append(f"discovery {found.skill}: a joined skill comes only from a full rest")
        if skill.cut:
            problems.append(f"discovery {found.skill}: a cut skill cannot be discovered")
    return problems


def _evolution_problems(data: GameData, affinities: set[str], classes: set[str], oaths: set[str]) -> list[str]:
    """Each evolved class names a real base class, affinities, stats and Oath, with an id of its own (D-117)."""
    ids = [e.id for e in data.evolutions]
    problems = [f"evolution {i}: id used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for e in data.evolutions:
        if e.id in classes:
            problems.append(f"evolution {e.id}: id is a base class")
        if e.from_class not in classes:
            problems.append(f"evolution {e.id}: unknown base class {e.from_class}")
        problems += [f"evolution {e.id}: unknown affinity {a}" for a in e.needs_affinity if a not in affinities]
        problems += [f"evolution {e.id}: unknown stat {s}" for s in e.needs_stat if s not in get_args(Stat)]
        if e.needs_oath is not None and e.needs_oath not in oaths:
            problems.append(f"evolution {e.id}: unknown Oath {e.needs_oath}")
    base_of = {e.id: e.from_class for e in data.evolutions}
    for skill in data.skills:  # Evolution skills (D-128): one evolution's own, offered from Tier 2.
        if skill.evolution is None:
            continue
        if skill.evolution not in base_of:
            problems.append(f"skill {skill.id}: unknown evolution {skill.evolution}")
        elif skill.classes != (base_of[skill.evolution],) or skill.path is not None:
            problems.append(f"skill {skill.id}: its classes must be exactly [{base_of[skill.evolution]}] and no path")
        if skill.tier < 2:
            problems.append(f"skill {skill.id}: an evolution skill is Tier 2 or higher")
    return problems


def _check_references(data: GameData, folder: Path) -> None:
    affinities = set(data.affinities.all_named())
    classes = {c.id for c in data.classes}
    oaths = {o.id: o for o in data.oaths}
    problems = [f"affinities: a name for unknown affinity {a}" for a in data.affinities.names if a not in affinities]
    for god in data.gods:
        problems += [f"god {god.id}: unknown affinity {a}" for a in god.affinities if a not in affinities]
        problems += [f"god {god.id}: unknown class {c}" for c in god.favoured_classes if c not in classes]
        oath = oaths.get(god.first_oath)
        if oath is None or oath.god != god.id:
            problems.append(f"god {god.id}: first_oath {god.first_oath} is not one of its Oaths")
    for god in data.gods:  # gods.yaml factions and factions.yaml gods must say the same (A9, G-28).
        listed = {f.id for f in data.factions if god.id in f.gods}
        if set(god.factions) != listed:
            problems.append(f"god {god.id}: factions {sorted(god.factions)} but factions.yaml lists {sorted(listed)}")
    item_ids = {i.id for i in data.items}
    for oath in data.oaths:
        if oath.affinity not in affinities:
            problems.append(f"oath {oath.id}: unknown affinity {oath.affinity}")
        for gift in oath.gifts.sworn:  # A forged boon names the items it grants (D-059).
            problems += [
                f"oath {oath.id}: gift {gift.id} names unknown item {gift.params[k]}"
                for k in ("weapon", "shield")
                if gift.kind == "item" and k in gift.params and gift.params[k] not in item_ids
            ]
    if data.weeks is not None and data.weeks.xp not in data.rewards.xp:  # MF.S10.
        problems.append(f"weeks: unknown XP kind {data.weeks.xp}")
    if data.vows is not None:  # Every reward a vow names is a real one (MF.S9).
        problems += [f"vows: unknown XP kind {k}" for k in data.vows.xp.values() if k not in data.rewards.xp]
    if set(data.affinity_rules.stat_of) != affinities:  # The named affinities, no more (MA.S1).
        problems.append(f"affinity_rules: stat_of must name exactly {sorted(affinities)}")
    problems += _martial_problems(data, affinities)
    known = {s.id for s in data.skills}
    problems += [f"weapon_skills: unknown skill {s}" for s in data.weapon_skills if s not in known]
    problems += _kit_problems(data, affinities)
    problems += _mix_problems(data)
    problems += _basic_problems(data, affinities)
    problems += _beast_problems(data, affinities, classes)
    special = {"any_basic", "birth_rift"}
    for people in data.peoples:
        problems += [
            f"people {people.id}: unknown affinity {a}"
            for a in people.innate_affinity
            if a not in affinities and a not in special
        ]
    items = {i.id for i in data.items}
    for name, table in data.rewards.loot.items():
        problems += [f"loot {name}: unknown item {e.item}" for e in table.entries if e.item and e.item not in items]
        for entry in table.entries:
            if entry.rune or entry.stars or entry.scale_tier:
                piece = data.item_of(entry.item or "")
                if not piece or not piece.equippable or piece.oath_item or piece.keepsake:
                    problems.append(f"loot {name}: stars and runes require ordinary equipment")
    problems += _evolution_problems(data, affinities, classes, set(oaths))
    evolved = {e.id for e in data.evolutions}
    for class_id, trait in data.combat.traits.items():
        if class_id not in classes and class_id not in evolved:
            problems.append(f"trait {trait.name}: unknown class {class_id}")
        problems += [f"trait {trait.name}: unknown affinity {a}" for a in trait.attunements if a not in affinities]
    problems += _magic_problems(data, affinities, classes)
    everyday = set(data.everyday_ids())
    regions = {r.id for r in data.regions.regions}
    gods = set(data.god_ids())
    for faction in data.factions:
        problems += [f"faction {faction.id}: unknown god {g}" for g in faction.gods if g not in gods]
        if faction.region is not None and faction.region not in regions:
            problems.append(f"faction {faction.id}: unknown region {faction.region}")
    entities = {*data.faction_ids(), *gods}
    for origin in data.origins.origins:
        if origin.skill not in everyday:
            problems.append(f"origin {origin.id}: skill {origin.skill} is not an everyday skill")
        problems += [f"origin {origin.id}: unknown kit item {i}" for i in origin.kit if i not in items]
        problems += [f"origin {origin.id}: unknown Standing {e}" for e in origin.standing if e not in entities]
    problems += _speciality_problems(data, everyday)
    problems += _people_skill_problems(data, everyday)
    for trait in data.combat.traits.values():
        problems += [f"trait {trait.name}: unknown category {c}" for c in trait.category_bonus if c not in everyday]
    problems += _rift_problems(data, items)
    problems += _craft_problems(data, items)
    problems += _gear_problems(data)
    problems += _people_problems(data)
    problems += _home_problems(data, items)
    problems += _past_problems(data)
    for title in data.titles:
        if title.check_kind is not None and title.check_kind not in everyday:
            problems.append(f"title {title.id}: unknown check category {title.check_kind}")
    for clock in data.clocks:
        problems += [
            f"clock {clock.id}: unknown Standing entity in {cause}"
            for cause in clock.causes
            if cause.startswith("standing:") and cause.removeprefix("standing:") not in entities
        ]
    clocks = {c.id for c in data.clocks}
    for bounty in data.bounties:
        if bounty.poster not in entities:
            problems.append(f"bounty {bounty.id}: unknown poster {bounty.poster}")
        if bounty.clock is not None and bounty.clock not in clocks:
            problems.append(f"bounty {bounty.id}: unknown clock {bounty.clock}")
    if len({b.id for b in data.bounties}) != len(data.bounties):
        problems.append("bounty ids must be unique")
    if problems:
        raise CanonError(f"{folder}: " + "; ".join(problems))

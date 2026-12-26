"""What a program can check in a design file: names, words and shape. Whether a rule repeats one we have
is for the fight test (`scripts/skill_lab.py`); the brief lists the rules in use."""

from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher
from functools import cache
from typing import Any

from designing.draft import KIND, ROOT, Skill, skills
from pantheon.ui.cli.cards import BANNED
from pantheon.world import new_affinities
from pantheon.world.schemas import GameData

MOST_WORDS = 3
FEWEST = 20  # Skills an affinity needs, joined ones aside (D-247).
MOST = 30  # What one form can list (form-types.json, `review`).
NEAR_NAME = 0.84  # How alike two names may be before it is worth a look.
SMALL = set(
    [
        "a",
        "an",
        "the",
        "of",
        "to",
        "and",
        "or",
        "for",
        "in",
        "on",
        "at",
        "it",
        "its",
        "is",
        "be",
        "you",
        "your",
        "one",
        "this",
        "that",
        "with",
        "from",
        "any",
        "not",
        "do",
        "does",
    ]
)


@cache
def _names_in_files() -> dict[str, str]:
    found: dict[str, str] = {}
    for file in sorted((ROOT / "world").rglob("*.yaml")):
        kept = file.parent.name not in ("data", "adapted", "affinities")
        for m in re.finditer(r"\bname: (?:\"([^\"]+)\"|([^,}\n#]+))", file.read_text(encoding="utf-8")):
            found.setdefault((m[1] or m[2]).strip().lower(), "kept from the owner" if kept else file.stem)
    return found


@cache
def _new_affinities() -> list[new_affinities.AffinityFile]:
    """The eight of MF15, built or not (docs/specs/new-affinities.md)."""
    return new_affinities.read(ROOT / "world/data/affinities")


def names_in_use(data: GameData, but: str = "") -> dict[str, str]:
    """Every name a player can meet, in lower case, and what it is. Kept files say only that they hold it."""
    found = dict(_names_in_files())
    for first, others in data.mixes.pairs.items():
        for second, name in others.items():
            found.setdefault(name.lower(), f"the mix of {first} and {second}")
    for one in _new_affinities():
        if one.id != but:  # A design may use the names its own affinity has.
            for other, name in one.mixes.items():
                found.setdefault(name.lower(), f"the mix of {other} and {one.id}")
    return found


def _key(name: str) -> str:
    """A name without small words and endings, so Build Heat and Building the Heat are one."""
    words = [w for w in re.findall(r"[a-z]+", name.lower().replace("'s", "")) if w not in SMALL]
    return " ".join(sorted(re.sub(r"(ing|ed|s)$", "", w) for w in words))


def name_problems(name: str, taken: dict[str, str], keys: dict[str, str]) -> list[str]:
    low = name.lower()
    if low in taken:
        return [f"ERROR {name}: the name is taken ({taken[low]})"]
    alike = keys.get(_key(name))
    if alike is None:
        close = [t for t in taken if abs(len(t) - len(low)) < 4 and _close(low, t)]
        alike = close[0] if close else None
    return [f"look  {name}: nearly {alike.title()} ({taken[alike]})"] if alike else []


@cache  # A design is checked again after each change, with mostly the same names.
def _close(a: str, b: str) -> bool:
    match = SequenceMatcher(None, a, b)
    return (
        match.real_quick_ratio() >= NEAR_NAME
        and match.quick_ratio() >= NEAR_NAME
        and match.ratio() >= NEAR_NAME
    )


def shape(design: dict[str, Any], new: list[Skill], data: GameData) -> list[str]:
    """The parts every design needs, and values the game knows."""
    need = [
        "id",
        "name",
        "round",
        "slice",
        "intro",
        "heart",
        *([] if design.get("rework") else ["apart", "paths"]),
    ]
    out = [f"ERROR {part}: missing" for part in need if not design.get(part)]
    known = {*data.affinities.basic, *data.affinities.rare, *(one.id for one in _new_affinities())}
    ids = {s.id for s in data.skills}
    for s in new:
        out += [f"ERROR {s.name}: no form {s.form!r}"] if s.form and s.form not in KIND else []
        out += [f"ERROR {s.name}: needs a form"] if not s.form and s.group != "epic" else []
        out += (
            [f"ERROR {s.name}: joins {s.joins!r}, no affinity"]
            if s.group == "joined" and s.joins not in known
            else []
        )
        out += (
            [f"ERROR {s.name}: replaces {s.replaces!r}, no skill"]
            if s.replaces and s.replaces not in ids
            else []
        )
    dull = [s.name for s in new if not s.clever]
    out += [f"look  no clever use named (D-251): {', '.join(dull)}"] if dull else []
    out += [f"ERROR skills: {len(new)}, and one form holds {MOST}; make two files"] if len(new) > MOST else []
    if design.get("rework"):
        return out
    count = sum(s.group != "joined" for s in new)
    out += [f"ERROR skills: {count}, and an affinity needs {FEWEST}"] if count < FEWEST else []
    out += [f"ERROR paths: {len(design['paths'])}, not 2"] if len(design.get("paths") or []) != 2 else []
    for get in ("free", "cheap"):
        n = sum(s.get == get for s in new)
        out += [f"ERROR outside: {n} skills with `get: {get}`, not 2"] if n != 2 else []
    lacking = sorted({*data.affinities.basic, *data.affinities.rare} - set(design.get("mixes") or {}))
    return out + ([f"ERROR mixes: no name with {', '.join(lacking)}"] if lacking else [])


def texts(design: dict[str, Any], new: list[Skill]) -> list[tuple[str, str]]:
    said = [(s.name, s.text) for s in new]
    return (
        said
        + [(p["name"], p["rule"]) for p in design.get("paths") or []]
        + [("meet", design.get("meet") or "")]
    )


def check(design: dict[str, Any], data: GameData) -> list[str]:
    new = list(skills(design))
    out = shape(design, new, data)
    names = [s.name for s in new] + [p["name"] for p in design.get("paths") or []]
    mixes = list((design.get("mixes") or {}).values())
    out += [f"ERROR {n}: used twice in this design" for n, k in Counter([*names, *mixes]).items() if k > 1]
    taken = names_in_use(data, but=design["id"])
    old = {s.name.lower() for s in data.skills if s.id in {n.replaces for n in new}}
    if design.get("rework"):  # A path or a skill that keeps its name is no clash with itself.
        old |= {r.name.lower() for r in data.own_things if r.affinity == design["id"]}
    taken = {name: where for name, where in taken.items() if name not in old}
    own = re.compile(rf"\b{re.escape(design['name'].lower())}\b") if not design.get("rework") else None
    out += [
        f"look  {n.title()} ({w}) has {design['name']} in its name"
        for n, w in taken.items()
        if own and own.search(n)
    ]
    keys = {_key(name): name for name in taken if _key(name)}
    for name in [*names, *mixes]:
        out += name_problems(name, taken, keys)
    for s in new:
        if len(s.name.split()) > MOST_WORDS and s.rarity not in ("rare", "epic"):
            out.append(f"look  {s.name}: {len(s.name.split())} words; a name has {MOST_WORDS} at most")
    for name, text in texts(design, new):
        said = sorted({m[0] for m in BANNED.finditer(text)})
        out += [f"ERROR {name}: says {', '.join(said)}; see the writing standard"] if said else []
        out += (
            [f"ERROR {name}: a sentence without an end"]
            if text and not text.rstrip().endswith((".", "?"))
            else []
        )
    return out

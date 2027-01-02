"""Stand-ins for the affinities of MF15 (D-247) that are not built yet: the least a file needs to be opened.

They show that the tables, the rite and an older save take a new affinity in, whichever build comes first.
"""

from pathlib import Path
from typing import Any

import yaml

from pantheon.world.yamlio import read_yaml

STATS = ("vigor", "agility", "intellect", "resolve", "presence")


def rows(name: str) -> dict[str, Any]:
    """What a build adds to the closed file: two everyday skills, one path of two skills, and its words."""
    skill = {"affinity": name, "rarity": "common", "pool": "mana", "cost": 5, "affinity_only": True}
    fights = [f"t_{name}_hit", f"t_{name}_wall"]
    return {
        "open": True,
        "stat": STATS[len(name) % 5],
        "about": f"{name.capitalize()}. A stand-in.",
        "backlash": "It hurts.",
        "kit": [f"t_{name}_one", f"t_{name}_two"],
        "style_offer": fights,
        "element": {"weak_to": ["flame"], "resists": [name], "beats": ["iron"]},
        "colour": ["prone", 2],
        "does": [f"t_{name}"],
        "applies": ["shaken"],
        "martial": ["heavy_cut"],
        "effects": [
            {"id": f"own_t_{name}", "affinity": name, "name": f"T {name}", "kind": "own", "grows": {},
             "params": {"does": f"t_{name}", "says": "something happens"}},
        ],
        "skills": [
            *({**skill, "id": f"t_{name}_{n}", "name": f"T {name} {n}", "form": "shape", "fx": "A small thing"}
              for n in ("one", "two")),
            {**skill, "id": fights[0], "name": f"T {name} hit", "form": "bolt", "fx": "Hit"},
            {**skill, "id": fights[1], "name": f"T {name} wall", "form": "ward", "fx": "Block",
             "effects": [f"own_t_{name}"]},
        ],
        "own_things": [
            {"id": f"t_{name}_path", "affinity": name, "name": f"T {name} path", "skills": fights, "older": fights,
             "short": "A stand-in.", "text": "It does nothing."},
        ],
        "without": dict.fromkeys(("basics", "second_offer", "epics"), "a stand-in"),
    }  # fmt: skip


def shut(folder: Path, name: str) -> dict[str, Any]:
    """Close this affinity in a copy of `world/data`, whether or not its build is done: its names alone. The skills
    that join two of them (MF15.S10) go too, as they need both."""
    (folder / "adapted" / "mf15_s10.yaml").unlink(missing_ok=True)
    path = folder / "affinities" / f"{name}.yaml"
    listed = ("id", "place", "kind", "name", "adds", "mixes")
    whole = read_yaml(path.read_text(encoding="utf-8"))
    kept = {k: v for k, v in whole.items() if k in listed}
    gone = {s["id"] for s in whole.get("skills", [])}  # Its weapon moves leave that list too (D-316).
    weapons = folder / "weapon_skills.yaml"
    left = [s for s in read_yaml(weapons.read_text(encoding="utf-8")) if s not in gone]
    weapons.write_text(yaml.safe_dump(left), encoding="utf-8")
    (folder / "skill_evolutions.yaml").unlink(missing_ok=True)  # Written for skills of such affinities (D-327).
    path.write_text(yaml.safe_dump({**kept, "open": False}), encoding="utf-8")
    return kept


def fill(folder: Path, *names: str, **changes: Any) -> None:
    """Open these affinities in a copy of `world/data`. `changes` replace what a stand-in has."""
    for name in names:
        path = folder / "affinities" / f"{name}.yaml"
        path.write_text(yaml.safe_dump({**shut(folder, name), **rows(name), **changes}), encoding="utf-8")

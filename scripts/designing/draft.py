"""The design file: read it and fill in what follows from a skill's rarity and form."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pantheon.world.yamlio import read_yaml

ROOT = Path(__file__).resolve().parents[2]
COST = {
    "common": 5,
    "uncommon": 8,
    "rare": 12,
    "epic": None,
}  # As every skill in skills.yaml is priced today.
CHEAP = 3  # A Common skill a teacher sells.
KIND = {
    "bolt": "attack",
    "strike": "weapon attack",
    "ward": "block",
    "guard": "block",
    "wall": "block",
    "move": "move",
    "mend": "heal",
    "bind": "spell on a foe",
    "sense": "",
    "shape": "",
}
GET = {"free": "comes free", "cheap": "cheap to learn"}
GROUPS = ("fight", "outside", "joined")


@dataclass(frozen=True)
class Skill:
    group: str  # path, fight, outside, joined or epic
    name: str
    rarity: str
    form: str
    text: str
    cost: int | None
    pool: str
    wait: int
    limit: str
    get: str
    joins: str
    replaces: str
    path: str
    affinity: str
    clever: str
    exact: str
    effects: tuple[str, ...]

    @property
    def tag(self) -> str:
        """The skill in a few words, as the owner reads it: "Common attack, 3 turns between uses"."""
        kind = KIND.get(self.form, self.form)
        words = [f"{self.rarity.capitalize()} {kind}".strip()]
        words += [GET[self.get]] if self.get else []
        words += [f"{self.wait} turn{'s' * (self.wait > 1)} between uses"] if self.wait else []
        words += [self.limit] if self.limit else []
        return ", ".join(words)


def _skill(row: dict[str, Any], group: str, path: str = "") -> Skill:
    rarity = str(
        row.get("rarity") or ("epic" if group == "epic" else "uncommon" if group == "joined" else "common")
    )
    get = str(row.get("get", ""))
    cost = row.get("cost", CHEAP if get == "cheap" else COST.get(rarity))
    return Skill(
        group=group,
        name=str(row["name"]),
        rarity=rarity,
        form=str(row.get("form", "")),
        text=" ".join(str(row["text"]).split()),
        cost=cost,
        pool=str(row.get("pool", "mana")),
        wait=int(row.get("wait", 3 if group == "joined" else 0)),
        limit=str(row.get("limit", "")),
        get=get,
        joins=str(row.get("with", "")),
        replaces=str(row.get("replaces", "")),
        path=path,
        affinity=str(row.get("affinity", "")),
        effects=tuple(row.get("effects") or ()),
        exact=" ".join(str(row.get("exact", "")).split()),
        clever=" ".join(str(row.get("clever", "")).split()),
    )


def skills(design: dict[str, Any]) -> Iterator[Skill]:
    for path in design.get("paths") or []:
        for row in path["skills"]:
            yield _skill(row, "path", path["name"])
    for group in GROUPS:
        for row in design.get(group) or []:
            yield _skill(row, group)
    if design.get("epic"):
        yield _skill(design["epic"], "epic")


def _id(s: Skill) -> str:
    return s.replaces or re.sub(r"[^a-z0-9]+", "_", s.name.lower().replace("'", "")).strip("_")


def rows(design: dict[str, Any]) -> dict[str, Any]:
    """The design as rows of `world/data/`: what the fight test reads, and where the build starts.

    The design file may hold `effects`, `counts`, `conditions`, `with` and `rules`, in the game's shape."""
    out: dict[str, Any] = {
        k: design[k] for k in ("effects", "counts", "conditions", "with", "rules") if design.get(k)
    }
    out["skills"] = []
    for s in skills(design):
        if s.group == "epic":
            continue  # Epic skills have rows of another shape (rare_skills.yaml).
        row = dict(id=_id(s), name=s.name, affinity=s.affinity or design["id"], form=s.form, rarity=s.rarity)
        row |= dict(pool=s.pool, cost=s.cost, fx=s.text)
        more = dict(cooldown=s.wait, joins=s.joins, effects=list(s.effects))
        out["skills"].append(row | {k: v for k, v in more.items() if v})
    ids = {s.name: _id(s) for s in skills(design)}
    out["own_things"] = [
        dict(id=p["id"], affinity=design["id"], order=n, name=p["name"], text=" ".join(p["rule"].split()))
        | dict(skills=[ids[s["name"]] for s in p["skills"]], params=p.get("params") or {})
        | ({"stock": p["stock"]} if p.get("stock") else {})
        for n, p in enumerate(design.get("paths") or [], 1)
    ]
    return out


def load(file: Path) -> dict[str, Any]:
    design = read_yaml(file.read_text(encoding="utf-8"))
    assert isinstance(design, dict), f"{file} is no design file"
    return design

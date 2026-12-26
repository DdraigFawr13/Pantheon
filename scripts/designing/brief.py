"""Everything a designer needs to know before drafting, in one read (docs/specs/skill-design.md).

Every line comes from the file that owns the fact, so the brief can't go stale.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

from designing.draft import ROOT
from pantheon.engine.state import GameState
from pantheon.ui.cli import cards
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.world.schemas import GameData

HITS = (
    "In a design, damage is told in hits (1 hit is the HP a foe loses to one good plain attack); the game's "
    "card turns it into HP. "
    f"The check refuses what this pattern finds: `{cards.BANNED.pattern}`"
)


def section(file: str, heading: str) -> str:
    """One `##` or `###` section of a document, without its heading."""
    text = (ROOT / file).read_text(encoding="utf-8")
    level = heading.split(" ")[0]
    found = re.search(rf"^{re.escape(heading)}[^\n]*\n(.*?)(?=^#{{1,{len(level)}}} |\Z)", text, re.M | re.S)
    if not found:
        raise SystemExit(f"{file} has no section {heading!r}: the brief needs its new name")
    return found[1].strip()


def decisions(name: str) -> str:
    """What the decisions on the new affinities say about this one, sentence by sentence."""
    text = section("docs/DECISIONS.md", "## D-247")
    said = re.split(r"(?<=[.;])\s+", text.replace("**", ""))
    return "\n".join(f"- {s}" for s in said if re.search(rf"\b{re.escape(name)}\b", s))


def reader() -> GameState:
    """Somebody to read a card as: its numbers are this character's."""
    stats = dict(vigor=24, agility=22, intellect=33, resolve=27, presence=18)
    return GameState(ruleset="affinity", level=1, stats=stats, affinities={"tide": 1})


def says(state: GameState, data: GameData, skill: Any) -> str:
    """What a skill does today, in the player's words: its card, or its line where it has none."""
    card = skill_card(state, data, skill.id)
    return " ".join([*card["does"]]) if card else skill.fx


def plain(text: str) -> str:
    return " ".join(cards.plain(text).split())


def affinity_skills(data: GameData, affinity: str, full: bool) -> str:
    state, lines = reader(), []
    for s in data.skills:
        if s.affinity != affinity or s.cut or s.evolution:
            continue
        wait = f", wait {s.cooldown}" if s.cooldown else ""
        does = plain(says(state, data, s)) if full else s.fx
        lines.append(f"- {s.name} (`{s.id}`, {s.rarity} {s.form}{wait}): {_cut(does)}")
    return "\n".join(lines) or "- none yet"


def paths(data: GameData, affinity: str = "") -> str:
    rows = [r for r in data.own_things if not affinity or r.affinity == affinity]
    if affinity:
        return "\n".join(f"- {r.name} (`{r.id}`): {r.text}" for r in rows) or "- none yet"
    return "\n".join(f"- {r.affinity}, {r.name}: {r.short}" for r in rows)


def prices(data: GameData) -> str:
    live = [s for s in data.skills if s.affinity and not s.cut]
    lines = []
    for rarity in ("common", "uncommon", "rare"):
        rows = [s for s in live if s.rarity == rarity]
        cost = Counter(s.cost for s in rows).most_common(2)
        wait = Counter(s.cooldown for s in rows).most_common(3)
        said = ", ".join(f"{c} ({n})" for c, n in cost)
        lines.append(f"- {rarity}: cost {said}; waits {', '.join(f'{w} ({n})' for w, n in wait)}")
    return "\n".join(lines)


def _cut(text: str, most: int = 260) -> str:
    """Whole sentences only: half a rule is worse than none."""
    if len(text) <= most:
        return text
    end = text[:most].rfind(". ")
    return text[: end + 1] + " (more on its card)" if end > 0 else text


def mix_names(data: GameData, ids: list[str]) -> str:
    """Every affinity by id, and the names some mixes have, as a model for the new ones."""
    lines = [f"All affinities, by id: {', '.join([*data.affinities.basic, *data.affinities.rare])}."]
    lines.append("What the mixes near it are called today:")
    for one in ids:
        names = [n for a, row in data.mixes.pairs.items() for b, n in row.items() if one in (a, b)]
        lines.append(f"- {one}: {', '.join(names)}")
    return "\n".join(lines)


def rules_in_use(data: GameData) -> str:
    """What skills do in a fight, without their numbers, and how many do it: what a new one may repeat."""
    kinds = {
        e.id: " ".join([e.kind, str(e.params.get("condition") or e.params.get("does") or "")]).strip()
        for e in data.effects
    }
    moves = {f.id: f.move for f in data.forms}
    seen: Counter[str] = Counter()
    for s in data.skills:
        if s.affinity and not s.cut and s.form and moves[s.form] != "none":
            seen[" + ".join([moves[s.form], *sorted(kinds[e] for e in s.effects)])] += 1
    return "; ".join(f"{rule} ({n})" for rule, n in seen.most_common() if n > 2)


def conditions(data: GameData) -> str:
    out = []
    for c in data.conditions:
        rest = c.model_dump(exclude_defaults=True, exclude={"id", "name", "verb", "applied_by"})
        out.append(f"{c.id} ({', '.join(f'{k} {v}' for k, v in rest.items())})")
    return "; ".join(out)


def foes(data: GameData) -> str:
    """How long a foe stands and what it does, so that a path is quick enough to matter."""
    all_told = sum(i.weight for i in data.combat.intents)
    lines = [f"- {size}: plain hits to fell it {t.hits}, {t.damage_percent} % of the damage below"
             for size, t in data.combat.threats.items()]  # fmt: skip
    lines += [f"- {i.id}: {i.weight} turns in {all_told}, {i.damage_percent} % of a character's HP"
              + (f", then always {i.then}" if i.then else "") for i in data.combat.intents]  # fmt: skip
    lines.append("- So a rule that pays only after three turns on one foe comes too late.")
    return "\n".join(lines)


def hooks() -> str:
    """The points in a turn where a path's rule can act, from `parts.Path`."""
    tree = ast.parse((ROOT / "src/pantheon/engine/own/parts.py").read_text(encoding="utf-8"))
    path = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Path")
    made = [
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in ("Blow", "Turn", "Check", "Act")
    ]
    held = [
        f"- {c.name}: {', '.join(ast.unparse(a) for a in c.body if isinstance(a, ast.AnnAssign))}"
        for c in made
    ]
    helpers = [f for f in tree.body if isinstance(f, ast.FunctionDef)]
    return "\n".join(
        [
            "Hooks of `Path`, each with `self` first:",
            *_defs(path.body),
            "What they are given:",
            *held,
            "Helpers in the same module:",
            *_defs(helpers),
        ]
    )


def _defs(body: Sequence[ast.stmt]) -> list[str]:
    lines = []
    for f in body:
        if isinstance(f, ast.FunctionDef):
            args = ast.unparse(f.args).removeprefix("self, ")
            says = (ast.get_docstring(f) or "").split("\n")[0]
            lines.append(f"- {f.name}({args}) -> {ast.unparse(f.returns) if f.returns else 'None'}: {says}")
    return lines


def example() -> str:
    """Two short files of the game to copy the shape of: a path's rule, and the plan that plays it."""
    files = ("src/pantheon/engine/own/stone.py", "scripts/own_kits/stone.py", "scripts/kit_base.py")
    return "\n\n".join(f"`{f}`:\n```python\n{(ROOT / f).read_text(encoding='utf-8')}```" for f in files)


def brief(data: GameData, affinity: str, name: str, near: list[str]) -> str:
    parts = [
        ("How to work", section("docs/specs/skill-design.md", "## The steps")),
        ("What a good skill is", section("docs/specs/skill-design.md", "## What a good skill is")),
        (f"What is decided about {name}", decisions(name) or "- nothing in D-247"),
        (f"{name}'s paths today", paths(data, affinity)),
        (f"{name}'s skills today", affinity_skills(data, affinity, True)),
        *((f"Near it: {n}", f"{paths(data, n)}\n{affinity_skills(data, n, False)}") for n in near),
        ("Every path in the game: a new one must differ", paths(data)),
        ("Names for mixes", mix_names(data, near)),
        ("Rules more than one skill has already (how many)", rules_in_use(data)),
        ("Prices and waits today (how many skills)", prices(data)),
        (
            "The strength band",
            section("docs/specs/affinity-own.md", "## Strength").split("**The band**")[1].split("S2 adds")[0],
        ),
        (
            "How paths may work",
            section("docs/specs/affinity-own.md", "## The rules, exactly").split("### ")[0],
        ),
        ("How foes fight (`combat.yaml`)", foes(data)),
        ("Conditions", conditions(data)),
        ("Where a path's rule can act (`engine/own/parts.py`)", hooks()),
        ("The two files of code a fight test needs, by example", example()),
        ("Names", section("docs/names.md", "# Names").split("## What was renamed")[0]),
        ("Words", f"{HITS}\n\n{section('docs/specs/ability-text.md', '## Writing standard')}"),
    ]
    return "\n\n".join(f"# {title}\n\n{text.strip()}" for title, text in parts) + "\n"

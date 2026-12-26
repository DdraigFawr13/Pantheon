"""The fight test of a design's paths: each played by a short plan, beside paths the game has.

Beside `<id>.yaml` stand two files: `<id>_rules.py` with `RULES` (path id to its rule, as in `engine/own/`),
named in the design as `rules`, and `<id>_kits.py` with `KITS` (as in `scripts/own_kits/`). The kit with no
path is made here, on a plain attack of the affinity: `plain_<id>`, which the plans may use too.
No game file changes."""

from __future__ import annotations

import importlib.util
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import balance_kits
import balance_sim
import yaml
from kit_base import Kit, plain
from lab import draft

from designing.draft import load, rows
from pantheon.world.schemas import GameData

TWO = balance_sim.Scenario("two", "2 strong foes", "elite", 2)
SHOWN = {"minions": "Three weak foes", "elite": "One strong foe", "two": "Two strong foes"}
PEERS = 2  # Kits of the game's own paths shown for each affinity near it.
NOISE = 0.03  # A smaller gap says nothing at 200 fights.
MOST = 0.97  # What a path may win against one strong foe (D-199).


def paths_file(file: Path, out: Path) -> Path:
    """The rows of the paths' own skills and the plain attack, as a draft the lab reads too."""
    design = load(file)
    found, plain_id = rows(design), f"plain_{design['id']}"
    held = {s for path in found["own_things"] for s in path["skills"]}
    found["skills"] = [s for s in found["skills"] if s["id"] in held]
    used = {e for s in found["skills"] for e in s.get("effects", ())}
    found["effects"] = [e for e in found.get("effects", ()) if e["id"] in used]
    row = dict(
        id=plain_id, name=f"Plain {design['name']}", affinity=design["id"], form="bolt", rarity="common"
    )
    found["skills"].append(row | dict(pool="mana", cost=5, fx="1 hit."))
    found.setdefault("with", {p: [plain_id, *(o for o in t["skills"] if o != p)] for t in found["own_things"]
                              for p in t["skills"]})  # fmt: skip
    if found.get("rules"):
        found["rules"] = str((file.parent / found["rules"]).resolve())
    out.mkdir(parents=True, exist_ok=True)
    made = out / "paths.yaml"
    made.write_text(yaml.safe_dump(found, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8")
    return made


def _kits_of(file: Path) -> tuple[Kit, ...]:
    path = file.with_name(f"{file.stem}_kits.py")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return tuple(module.KITS)


def kits(file: Path, near: list[str]) -> list[Kit]:
    design = load(file)
    bare = f"plain_{design['id']}"
    peers = [
        [k for k in balance_kits.KITS if k.affinity == a and k.path and not k.apart][:PEERS] for a in near
    ]
    return [
        Kit("No path", design["id"], (bare,), plain(bare), ""),
        *_kits_of(file),
        *(k for p in peers for k in p),
    ]


def near_of(design: dict[str, Any], data: GameData) -> list[str]:
    """The affinities it says it stays apart from, by id."""
    ids = {
        data.affinities.names.get(a, a).lower(): a for a in (*data.affinities.basic, *data.affinities.rare)
    }
    return [ids[str(who).lower()] for who, _ in design.get("apart") or [] if str(who).lower() in ids]


def _one(args: tuple[Path, Path, list[str], int, int]) -> dict[str, float]:
    file, made, near, which, runs = args
    fights = balance_sim.scenarios_for
    balance_sim.scenarios_for = lambda data: [*fights(data), TWO]
    balance_kits.FIGHTS = tuple(SHOWN)
    ready = draft.load(made, balance_sim.load_rules())
    with ready.running():
        return balance_kits.measure(ready.rules, kits(file, near)[which], runs)


def fight(file: Path, out: Path, near: list[str], runs: int, jobs: int) -> str:
    """The design's `tests` table, ready to paste, and what to look at."""
    made, played = paths_file(file, out), kits(file, near)
    with ProcessPoolExecutor(jobs) as pool:
        got = list(pool.map(_one, [(file, made, near, i, runs) for i in range(len(played))]))
    table = [["Wins against", *SHOWN.values()]]
    table += [
        [k.name if k.affinity == load(file)["id"] else f"{k.affinity.capitalize()}: {k.name}"]
        + [f"{row[f]:.0%}" for f in SHOWN]
        for k, row in zip(played, got, strict=True)
    ]
    look, bare = [], got[0]
    for k, row in zip(played[1:], got[1:], strict=True):
        if k.affinity != played[0].affinity:
            continue
        if all(row[f] <= bare[f] for f in SHOWN):
            look.append(f"look  {k.name}: no better than no path in any fight")
        worse = [SHOWN[f].lower() for f in SHOWN if row[f] < bare[f] - NOISE]
        look += [f"look  {k.name}: worse than no path against {', '.join(worse)}"] if worse else []
        if row["elite"] > MOST:
            look.append(f"look  {k.name}: wins {row['elite']:.0%} against one strong foe, over {MOST:.0%}")
    how = (
        f"Each path played by a short plan, {runs} fights of each kind, a new character with only its skills."
    )
    tests = {"how": how, "rows": table, "so": "..."}
    said = yaml.safe_dump(
        {"tests": tests}, sort_keys=False, allow_unicode=True, width=110, default_flow_style=None
    )
    return "\n".join([said, *look])


def lab_command(made: Path) -> list[str]:
    """The lab's quick checks on the same rows: faults, effects that do nothing, rules we have already."""
    return [
        sys.executable,
        str(Path(__file__).resolve().parents[1] / "skill_lab.py"),
        "--draft",
        str(made),
        "--quick",
    ]

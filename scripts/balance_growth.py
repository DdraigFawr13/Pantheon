"""How much stronger a character gets with levels (docs/specs/growth.md, MF9; D-222).

One plain character, with the stats of the 2026-12-24 playtest: Song's attack over and over, a guard on a
heavy blow, a dagger and no armour. The same fights at several levels, so what a level gives can be read.
Run: `uv run python scripts/balance_growth.py --runs 400 --date 2026-12-25 --jobs 4 --before <old>.json`.
`--save <file>.json` keeps the rows, for a later run to be held against.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import balance_kits as kits
import balance_sim as bench
from kit_base import Kit, first, plain

from pantheon.engine.state import WON
from pantheon.engine.timeline import Rules, Simulation

CAP = 40
WITHIN = 5.0  # A row's wins may differ this much from the spec's, in points of 100 (J6), and at Level 1:
AS_BEFORE = 3.0
STAT, SKILL = "presence", "strike_the_bell"
KIT = Kit("song", "song", (SKILL,), plain(SKILL), "", STAT)
VIGOR = 25
GROUPS = {
    "Standard and 2 minions": ("standard", "minion", "minion"),
    "Elite": ("elite",),
    "One standard": ("standard",),
}
# (fight, the foes' tier, the character's level): the wins that the spec measured for MF9.S1.
ROWS: dict[tuple[str, int, int], float | None] = {
    ("Standard and 2 minions", 1, 1): 55.8,
    ("Standard and 2 minions", 1, 5): 84.0,
    ("Standard and 2 minions", 1, 10): 96.5,
    ("Standard and 2 minions", 2, 11): 60.8,
    ("Standard and 2 minions", 2, 15): 74.8,
    ("Standard and 2 minions", 2, 20): 88.2,
    ("Elite", 1, 1): 76.5,
    ("Elite", 1, 5): 96.2,
    ("Elite", 1, 10): 99.8,
    ("One standard", 1, 1): None,
    ("One standard", 1, 10): None,
    ("One standard", 2, 5): 83.0,
    ("One standard", 2, 10): 96.2,
    ("Elite", 2, 1): None,
    ("Elite", 2, 5): None,
    ("Elite", 2, 10): None,
}


def stat_at(level: int) -> int:
    """The playtest's own growth: 33 at Level 1, 57 at Level 11."""
    return round(33 + 2.4 * (level - 1))


def ready(rules: Rules, level: int, seed: int) -> Simulation:
    sim = kits.build(rules, KIT, seed, level)
    state = sim.state
    state.equipped = {"weapon": "dagger"}
    state.stats[STAT], state.stats["vigor"] = stat_at(level), VIGOR
    state.wounds = state.mana_spent = state.stamina_spent = 0
    state.xp = -(10**9)  # No level comes in the middle of a fight.
    return sim


def fight(sim: Simulation, threats: Sequence[str], tier: int) -> dict[str, float]:
    foes = [
        {"name": f"Foe {n}", "tier": tier, "threat": t, "affinity": None, "person": True}
        for n, t in enumerate(threats, 1)
    ]
    bench._start(sim, foes)
    turns = 0
    while sim.state.fight is not None and not sim.state.downed and turns < CAP:
        heavy = any(f.intent == "heavy" for f in sim.state.fight.standing)
        attack = {"move": "attack", "stat": STAT, "target": first(sim).id}
        guard = [{"move": "guard", "stat": STAT}] if heavy else []
        bench.exchange(sim, [*guard, {**attack, "skill": SKILL}, attack])
        turns += 1
    won = any(p["result"] in WON for t, p in sim.events if t == "fight_ended")
    return {"wins": 100.0 * won, "turns": turns, "left": 100 * max(sim.state.hp, 0) / sim.state.max_hp}


def _part(args: tuple[Rules, tuple[str, int, int], Sequence[int]]) -> list[dict[str, float]]:
    rules, (group, tier, level), seeds = args
    return [fight(ready(rules, level, seed), GROUPS[group], tier) for seed in seeds]


def measure(rules: Rules, runs: int, jobs: int = 1) -> dict[str, dict[str, float]]:
    """Each row's wins in percent, turns, and HP left in percent, over seeds 1 to `runs`."""
    parts = [(rules, row, range(n, runs + 1, jobs)) for row in ROWS for n in range(1, min(jobs, runs) + 1)]
    if jobs == 1:
        done = [_part(p) for p in parts]
    else:
        with ProcessPoolExecutor(jobs) as pool:
            done = list(pool.map(_part, parts))
    found: dict[str, list[dict[str, float]]] = {}
    for (_, row, _), got in zip(parts, done, strict=True):
        found.setdefault(key(row), []).extend(got)
    return {
        name: {k: statistics.fmean(one[k] for one in got) for k in ("wins", "turns", "left")}
        for name, got in found.items()
    }


def key(row: tuple[str, int, int]) -> str:
    return f"{row[0]}, Tier {row[1]}, at Level {row[2]}"


def problems(now: dict[str, dict[str, float]], before: dict[str, dict[str, float]]) -> list[str]:
    """Where the rows are not what the spec asks (J6)."""
    found = []
    for row, wanted in ROWS.items():
        name = key(row)
        wins = now[name]["wins"]
        if row[2] >= 5 and wanted is not None and abs(wins - wanted) > WITHIN:
            found.append(f"{name}: {wins:.1f} % wins, the spec has {wanted:.1f} %.")
        same_tier = (row[2] + 9) // 10 == row[1]
        if row[2] == 1 and same_tier and name in before and abs(wins - before[name]["wins"]) > AS_BEFORE:
            found.append(f"{name}: {wins:.1f} % wins, {before[name]['wins']:.1f} % before.")
    return found


def _cells(got: dict[str, float] | None) -> list[str]:
    if got is None:
        return ["-"] * 3
    return [f"{got['wins']:.1f} %", f"{got['turns']:.1f}", f"{got['left']:.0f} %"]


def report(now: dict[str, Any], before: dict[str, Any], runs: int, date: str) -> str:
    lines = [
        f"# Growth with levels, {date}",
        "",
        f"Written by `scripts/balance_growth.py` (MF9.S1, D-222), rules {bench._version()}: {runs} seeds a "
        "fight, a standard error of up to 2.5 points at 400. One Song attack, a guard on heavy blows, a "
        f"dagger, no armour; Vigor {VIGOR} at every level. HP is what is left at the end, in % of full HP.",
        "",
        "| Fight | Wins before | Wins now | The spec | Turns before | Turns now | HP before | HP now |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row, wanted in ROWS.items():
        old, new = _cells(before.get(key(row))), _cells(now[key(row)])
        spec = "-" if wanted is None else f"{wanted:.1f} %"
        wins, *rest = zip(old, new, strict=True)
        cells = [key(row), *wins, spec, *(cell for pair in rest for cell in pair)]
        lines.append(f"| {' | '.join(cells)} |")
    wrong = problems(now, before)
    asked = f"Level 1 within {AS_BEFORE:.0f} points of before, Level 5 and up within {WITHIN:.0f} of the spec"
    lines += ["", f"Not as asked ({asked}):" if wrong else f"All as asked: {asked}."]
    return "\n".join([*lines, *(f"- {w}" for w in wrong)]) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=400)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--date", required=True)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args(argv)
    now = measure(bench.load_rules(), args.runs, args.jobs)
    if args.save:
        args.save.write_text(json.dumps(now, indent=1), encoding="utf-8")
    before = json.loads(args.before.read_text(encoding="utf-8")) if args.before else {}
    print(report(now, before, args.runs, args.date), end="")


if __name__ == "__main__":  # pragma: no cover
    main()

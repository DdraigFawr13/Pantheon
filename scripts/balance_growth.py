"""How much stronger a character gets with levels (docs/specs/growth.md, MF9; D-222).

One plain character, with the stats of the 2026-12-24 playtest: Song's attack over and over, a guard on a
heavy blow, a dagger and no armour. The same fights at several levels, so what a level gives can be read.
Run: `uv run python scripts/balance_growth.py --runs 400 --date 2026-12-25 --jobs 4 --before <old>.json`.
`--save <file>.json` keeps the rows, for a later run to be held against.
`--gear` plays each fight twice instead, with the dagger alone and with the gear that has turned up by that
level when every step is paid as it comes due (MF9.S2b, D-230).
`--steps` asks whether every third level can be felt: of three fights, at least one takes `FELT` turns less
than it did three levels before, with the gear found by then (MF9.S5).
`--crafter` sets a smith, who improves a piece every two levels, beside a finder (MF12.S5c, D-238): whether
their best plan leads by more than `LEAD` points at any level.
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

from pantheon.engine import foe_hp, gear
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
    "2 standard and a minion": ("standard", "standard", "minion"),
}
Row = tuple[str, int, int]
# (fight, the foes' tier, the character's level): the wins that the spec measured for MF9.S3.
ROWS: dict[tuple[str, int, int], float | None] = {
    ("Standard and 2 minions", 1, 1): 55.8,
    ("Standard and 2 minions", 1, 5): 84.0,
    ("Standard and 2 minions", 1, 10): 98.2,
    ("Standard and 2 minions", 2, 11): 60.8,
    ("Standard and 2 minions", 2, 15): 74.8,
    ("Standard and 2 minions", 2, 20): 88.2,
    ("Elite", 1, 1): 76.5,
    ("Elite", 1, 5): 98.5,
    ("Elite", 1, 10): 99.8,
    ("One standard", 1, 1): None,
    ("One standard", 1, 10): None,
    ("One standard", 2, 5): 68.8,
    ("One standard", 2, 10): 96.2,
    ("Elite", 2, 1): None,
    ("Elite", 2, 5): None,
    ("Elite", 2, 10): None,
}
# The most turns a fight may take (J6), so that a stronger hit is felt.
TURNS: dict[Row, float] = {("One standard", 1, 10): 2.0, ("Elite", 1, 10): 4.3}

# The levels at which a step comes due, for `--gear`: the spec's own table, "The list (S2a)".
STEPS = [("2 standard and a minion", 1 + (level > 10), level) for level in range(2, 21, 3)]

FELT = 0.3  # The turns a fight must lose in three levels, for `--steps`,
FELT_AT = range(4, 20, 3)  # at each of these levels,
FELT_IN = ("Standard and 2 minions", "Elite", "One standard")  # in one of these fights at the least.

LEAD = 15.0  # The most points of wins a crafter may lead a finder by, for `--crafter` (D-238),
CRAFTER_FIGHTS = ("2 standard and a minion", "Elite")  # in these fights,
CRAFTER_AT = (2, 4, 6, 8, 11, 13, 15, 17, 20)  # at these levels.
PLANS = {  # What a crafter spends each part on, while a step of that kind is left.
    "Crafter": None,  # The lower ladder, a tie to armour, as a find goes.
    "Armour first": ("armour", "weapon"),
    "Weapon first": ("weapon", "armour"),
}


def stat_at(level: int) -> int:
    """The playtest's own growth: 33 at Level 1, 57 at Level 11."""
    return round(33 + 2.4 * (level - 1))


def ready(rules: Rules, level: int, seed: int, found: bool = False) -> Simulation:
    sim = kits.build(rules, KIT, seed, level)
    state = sim.state
    state.equipped, state.inventory = {"weapon": "dagger"}, {"dagger": 1}
    if found:
        state.equipped |= found_by(sim, level)
    state.stats[STAT], state.stats["vigor"] = stat_at(level), VIGOR
    state.wounds = state.mana_spent = state.stamina_spent = 0
    state.xp = -(10**9)  # No level comes in the middle of a fight.
    return sim


def found_by(sim: Simulation, level: int) -> dict[str, str]:
    """The engine's own steps on the way to this level, each put on as it is found."""
    state, worn = sim.state, {}
    for state.level in range(1, level + 1):
        before = set(state.inventory)
        gear.find(sim, "a step")
        for item in set(state.inventory) - before:
            row = sim.rules.data.item_of(item)
            assert row is not None
            worn[row.kind] = item
    return worn


def made_by(sim: Simulation, level: int, first_kind: tuple[str, ...] | None) -> dict[str, str]:
    """The engine's own rare parts on the way to this level, each made into a step at once."""
    state, data = sim.state, sim.rules.data
    assert data.crafts.improve is not None
    state.profession = "smith"
    worn: dict[str, str] = {}
    for state.level in range(1, level + 1):
        gear.find(sim, "a deed")
        if not state.inventory.pop(data.crafts.improve.part, 0):
            continue
        low = sorted(("armour", "weapon"), key=lambda kind: gear.place(state, data, kind))
        steps = [s for kind in first_kind or low if (s := gear.above(state, data, kind)) is not None]
        worn[steps[0].kind] = steps[0].id
        state.inventory[steps[0].id] = 1
    return worn


def _crafter_part(args: tuple[Rules, Row, Sequence[int], str]) -> list[dict[str, float]]:
    rules, (group, tier, level), seeds, plan = args
    got = []
    for seed in seeds:
        sim = ready(rules, level, seed, plan == "Finder")
        if plan != "Finder":
            sim.state.equipped |= made_by(sim, level, PLANS[plan])
        got.append(fight(sim, GROUPS[group], tier))
    return got


def crafter_report(rules: Rules, runs: int, jobs: int, date: str) -> str:
    """A smith's gear against a finder's in the same fights, for each way to spend the parts."""
    rows = [(f, 1 + (level > 10), level) for f in CRAFTER_FIGHTS for level in CRAFTER_AT]
    plans, split = ("Finder", *PLANS), range(1, min(jobs, runs) + 1)
    parts = [(rules, row, range(n, runs + 1, jobs), plan) for row in rows for plan in plans for n in split]
    with ProcessPoolExecutor(jobs) as pool:
        done = list(pool.map(_crafter_part, parts))
    cells: dict[tuple[Row, str], list[dict[str, float]]] = {}
    for (_, row, _, plan), got in zip(parts, done, strict=True):
        cells.setdefault((row, plan), []).extend(got)
    lines = [
        f"# A crafter's gear against a finder's, {date}",
        "",
        f"Written by `scripts/balance_growth.py --crafter` (MF12.S5c, D-238), rules {bench._version()}: "
        f"{runs} seeds a fight, a standard error of up to 2.5 points at 400. The character of the growth "
        "report; the finder puts on every find as it comes due, the smith makes every rare part into a step "
        "at once. Each cell is wins and turns.",
    ]
    ahead = []
    for group in CRAFTER_FIGHTS:
        lines += ["", f"## {group}", "", f"| Level | {' | '.join(plans)} |", "|---" * (len(plans) + 1) + "|"]
        for row in (r for r in rows if r[0] == group):
            wins, turns = (
                {p: statistics.fmean(one[k] for one in cells[row, p]) for p in plans}
                for k in ("wins", "turns")
            )
            said = [f"{wins[p]:.1f} % ({turns[p]:.1f})" for p in plans]
            lines.append(f"| {row[2]} | {' | '.join(said)} |")
            ahead.append((max(wins[p] for p in PLANS) - wins["Finder"], key(row)))
    most, where = max(ahead)
    held = "as asked" if most <= LEAD else "NOT as asked"
    lines += [
        "",
        f"The best plan leads by at most {most:.1f} points ({where}); {LEAD:.0f} are allowed: {held}.",
    ]
    return "\n".join(lines) + "\n"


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


def _part(args: tuple[Rules, Row, Sequence[int], bool]) -> list[dict[str, float]]:
    rules, (group, tier, level), seeds, found = args
    return [fight(ready(rules, level, seed, found), GROUPS[group], tier) for seed in seeds]


def measure(
    rules: Rules, runs: int, jobs: int = 1, rows: Sequence[Row] | None = None, found: bool = False
) -> dict[str, dict[str, float]]:
    """Each row's wins in percent, turns, and HP left in percent, over seeds 1 to `runs`."""
    chosen = ROWS if rows is None else rows
    split = range(1, min(jobs, runs) + 1)
    parts = [(rules, row, range(n, runs + 1, jobs), found) for row in chosen for n in split]
    if jobs == 1:
        done = [_part(p) for p in parts]
    else:
        with ProcessPoolExecutor(jobs) as pool:
            done = list(pool.map(_part, parts))
    rows_done: dict[str, list[dict[str, float]]] = {}
    for (_, row, _, _), got in zip(parts, done, strict=True):
        rows_done.setdefault(key(row), []).extend(got)
    return {
        name: {k: statistics.fmean(one[k] for one in got) for k in ("wins", "turns", "left")}
        for name, got in rows_done.items()
    }


def key(row: Row) -> str:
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
    for row, most in TURNS.items():
        if row in ROWS and (turns := now[key(row)]["turns"]) > most:
            found.append(f"{key(row)}: {turns:.1f} turns, the spec allows {most:.1f}.")
    return found


def _cells(got: dict[str, float] | None) -> list[str]:
    if got is None:
        return ["-"] * 3
    return [f"{got['wins']:.1f} %", f"{got['turns']:.1f}", f"{got['left']:.0f} %"]


def report(now: dict[str, Any], before: dict[str, Any], runs: int, date: str) -> str:
    lines = [
        f"# Growth with levels, {date}",
        "",
        f"Written by `scripts/balance_growth.py` (MF9.S1 and S3, D-222), rules {bench._version()}: {runs} "
        "seeds a fight, a standard error of up to 2.5 points at 400. One Song attack, a guard on heavy "
        f"blows, a dagger, no armour; Vigor {VIGOR} at every level. HP is what is left at the end, in % of "
        "full HP.",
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
    slow = [f", {key(row)} in at most {most:.1f} turns" for row, most in TURNS.items()]
    asked += "".join(slow)
    lines += ["", f"Not as asked ({asked}):" if wrong else f"All as asked: {asked}."]
    return "\n".join([*lines, *(f"- {w}" for w in wrong)]) + "\n"


def gear_report(rules: Rules, runs: int, jobs: int, date: str) -> str:
    """Each fight with the dagger alone, and with what has turned up by then."""
    rows = [*ROWS, *STEPS]
    plain_rows, geared = (measure(rules, runs, jobs, rows, found) for found in (False, True))
    lines = [
        f"# Growth with the gear that turns up, {date}",
        "",
        f"Written by `scripts/balance_growth.py --gear` (MF9.S2b, D-230), rules {bench._version()}: {runs} "
        "seeds a fight, a standard error of up to 2.5 points at 400. The same character as in "
        "`growth-2026-12-25.md`, with a dagger and no armour, then with every step found and put on as it "
        "comes due. HP is what is left at the end, in % "
        "of full HP.",
        "",
        "| Fight | Block | Weapon | Wins, dagger | Wins, found gear | Turns, dagger | Turns, found gear "
        "| HP, dagger | HP, found gear |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        state = ready(rules, row[2], 1, True).state
        worn = [rules.data.item_of(state.equipped.get(kind, "")) for kind in ("armour", "weapon")]
        held = [str(i.block_percent or i.attack_bonus) if i is not None else "0" for i in worn]
        both = zip(_cells(plain_rows[key(row)]), _cells(geared[key(row)]), strict=True)
        lines.append(f"| {' | '.join([key(row), *held, *(cell for pair in both for cell in pair)])} |")
    return "\n".join(lines) + "\n"


def felt_rows() -> list[Row]:
    """Each fight of `--steps` against foes of the later level's tier, at that level and three before."""
    return list(
        dict.fromkeys(
            (fight, 1 + (level > 10), at)
            for level in FELT_AT
            for fight in FELT_IN
            for at in (level - 3, level)
        )
    )


def felt(now: dict[str, dict[str, float]], level: int) -> list[float]:
    """The turns each fight takes more, or less, than three levels before."""
    tier = 1 + (level > 10)
    return [now[key((f, tier, level))]["turns"] - now[key((f, tier, level - 3))]["turns"] for f in FELT_IN]


def steps_report(rules: Rules, runs: int, jobs: int, date: str) -> str:
    """Whether every third level shortens a fight, with the dagger alone and with the gear found by then."""
    lines = [
        f"# Which levels can be felt, {date}",
        "",
        f"Written by `scripts/balance_growth.py --steps` (MF9.S5, D-222), rules {bench._version()}: {runs} "
        "seeds a fight. The character of the growth report. Each cell is the fight's turns three levels "
        f"before and now. At every level here one of the three must be at least {FELT} turns shorter with "
        "the gear that has turned up by then.",
    ]
    for found, title in ((True, "With the gear found by then"), (False, "With the starting dagger alone")):
        now = measure(rules, runs, jobs, felt_rows(), found)
        lines += ["", f"## {title}", "", f"| Level | Foes | One hit | {' | '.join(FELT_IN)} | Felt |"]
        lines.append("|---" * (len(FELT_IN) + 4) + "|")
        for level in FELT_AT:
            tier = 1 + (level > 10)
            sizes = [
                foe_hp.hit(ready(rules, at, 1, found).state, rules.data, STAT) for at in (level - 3, level)
            ]
            pairs = [[now[key((f, tier, at))]["turns"] for at in (level - 3, level)] for f in FELT_IN]
            cells = [f"{was:.1f} to {n:.1f}" for was, n in pairs]
            said = "yes" if min(felt(now, level)) <= -FELT else "no"
            lines.append(
                f"| {level} | Tier {tier} | {sizes[0]} to {sizes[1]} HP | {' | '.join(cells)} | {said} |"
            )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=400)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--date", required=True)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--gear", action="store_true")
    parser.add_argument("--steps", action="store_true")
    parser.add_argument("--crafter", action="store_true")
    args = parser.parse_args(argv)
    if args.crafter:
        print(crafter_report(bench.load_rules(), args.runs, args.jobs, args.date), end="")
        return
    if args.steps:
        print(steps_report(bench.load_rules(), args.runs, args.jobs, args.date), end="")
        return
    if args.gear:
        print(gear_report(bench.load_rules(), args.runs, args.jobs, args.date), end="")
        return
    now = measure(bench.load_rules(), args.runs, args.jobs)
    if args.save:
        args.save.write_text(json.dumps(now, indent=1), encoding="utf-8")
    before = json.loads(args.before.read_text(encoding="utf-8")) if args.before else {}
    print(report(now, before, args.runs, args.date), end="")


if __name__ == "__main__":  # pragma: no cover
    main()

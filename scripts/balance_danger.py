"""How dangerous a fight is from Level 5 on, by who turns up (MF13.S5a, D-240).

Real characters, read from playtest saves, meet the same groups of foes at several levels. Each plays the
move that did best in a few tries of this turn only; it uses no tonic, no rarer ability and no spell held
before the fight, so it can lose more HP than a player: hold a row against another row here, never against a
playtest.
The fights a save met at Levels 6 to 10 stand beside `ASKED`, who D-240 asks for in their place.
`--openings` adds `OPEN` more chances in 100 against a foe that is knocked down, held or blinded.
`--rows <file>.jsonl` keeps each row as it is done and skips those it holds, so a stopped run goes on.
Run: `uv run python scripts/balance_danger.py --saves <save>.db ... --date 2026-12-25 --jobs 4`.
It is not in CI: a full run plays for minutes.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import statistics
import tempfile
from collections import Counter
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

import balance_sim as bench

from pantheon.engine import foe_hp, loot
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import WON, GameState, apply_event
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database

Rows = dict[tuple[str, int, str], dict[str, float]]  # By character, level and group.
Group = str  # Such as "E1+2S1": an elite and two standard foes of Tier 1.
THREATS = {"M": "minion", "S": "standard", "E": "elite"}
TRIES = 3  # Tries of each move before one is picked.
OPEN = 10
HELPLESS = ("prone", "held", "blinded")
WORTH = 0.05  # What leaving a foe helpless counts for beside the share of HP a move takes or saves.


def foes_in(group: Group) -> list[tuple[str, int]]:
    """Each foe's threat and tier."""
    found = []
    for part in group.split("+"):
        count, kind, tier = (part[:-2] or "1", part[-2], part[-1])
        found += [(THREATS[kind], int(tier))] * int(count)
    return found


def group_of(foes: Sequence[tuple[str, int]]) -> Group:
    """The name of these foes, strongest first."""
    short = {threat: letter for letter, threat in THREATS.items()}
    order = sorted(Counter(foes).items(), key=lambda one: (-one[0][1], "ESM".index(short[one[0][0]])))
    return "+".join(f"{n if n > 1 else ''}{short[threat]}{tier}" for (threat, tier), n in order)


# The characters ---------------------------------------------------------------------------------------------


def events_of(path: Path) -> list[dict[str, Any]]:
    """The events of a save's latest timeline, read from a copy, since opening one may upgrade it."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(shutil.copy(path, Path(folder) / "save.db"))
        with Database.open(copy) as db:
            timeline = db.latest_timeline()
            assert timeline is not None
            return db.events(timeline)


@cache
def saved(path: Path) -> tuple[dict[int, GameState], list[tuple[int, Group]]]:
    """The character as they last stood at each level outside a fight, and each fight's level and foes."""
    state, by_level, met = GameState(), {}, []
    for event in events_of(path):
        kind, payload = event["type"], event["payload"]
        if kind == "fight_started" and not payload.get("trial"):
            met.append((state.level, group_of([(f["threat"], f["tier"]) for f in payload["foes"]])))
        apply_event(state, kind, payload)
        if state.fight is None and not state.in_trial and not state.downed:
            by_level[state.level] = state.model_copy(deep=True)
    return by_level, met


def rested(rules: Rules, state: GameState, seed: int, whole: bool = True) -> Simulation:
    """The character of a save, whole and out of any rift, whom no level interrupts."""
    state = state.model_copy(deep=True)
    if whole:
        state.wounds = state.mana_spent = state.stamina_spent = 0
    state.rift, state.xp = None, -(10**9)
    return Simulation(state, RngStreams.from_seed(seed), rules, 10**6)


def opened(rules: Rules, more: int = OPEN) -> Rules:
    """The rules with `more` chances in 100 against a helpless foe."""
    rows = tuple(
        c.model_copy(update={"check_bonus": c.check_bonus + more}) if c.id in HELPLESS else c
        for c in rules.data.conditions
    )
    return replace(rules, data=rules.data.model_copy(update={"conditions": rows}))


# Playing ----------------------------------------------------------------------------------------------------


def _moves(sim: Simulation) -> Iterator[dict[str, Any]]:
    """Every attack and guard, with and without a skill, at the weakest and the strongest foe in reach."""
    state, data = sim.state, sim.rules.data
    assert state.fight is not None
    stat, near = foe_hp.best_stat(state), state.fight.reachable or state.fight.standing
    targets = {min(near, key=lambda f: f.hp).id, max(near, key=lambda f: (f.tier, f.max_hp)).id}
    forms = {s.id: s.form for s in data.skills_on(True)}
    yield {"move": "guard", "stat": stat}
    for target in sorted(targets):
        yield {"move": "attack", "stat": stat, "target": target}
    for skill in state.usable_skills:
        if forms.get(skill) in bench.ATTACK_FORMS:
            for target in sorted(targets):
                yield {"move": "attack", "stat": stat, "target": target, "skill": skill}
        elif forms.get(skill) in bench.GUARD_FORMS:
            yield {"move": "guard", "stat": stat, "skill": skill}
        elif forms.get(skill) == "bind":
            yield {"move": "cast", "stat": stat, "target": max(targets), "skill": skill}


def _worth(sim: Simulation, before: Simulation) -> float:
    """What a turn gained: the share of the foes' HP taken, less the share of the character's own lost."""
    was, now = before.state, sim.state
    assert was.fight is not None
    full = sum(f.hp for f in was.fight.foes)
    foes = now.fight.standing if now.fight is not None else []
    taken = 1 - sum(f.hp for f in foes) / full
    lost = (was.hp - max(0, now.hp)) / was.max_hp
    helpless = sum(any(f.conditions.get(c, 0) > 0 for c in HELPLESS) for f in foes)
    return taken - lost + 0.15 * (not foes) + WORTH * helpless - 2 * now.downed


def _turn(sim: Simulation, move: dict[str, Any]) -> bool:
    """One turn, a second move in it a plain attack. False when the engine refuses the move."""
    if not apply_tool(sim, "fight_move", move).accepted:
        return False
    fight = sim.state.fight
    if fight is not None and fight.extra_move and fight.reachable:
        again = {"move": "attack", "stat": move["stat"], "target": fight.reachable[0].id}
        apply_tool(sim, "fight_move", again)
    return True


def best_move(sim: Simulation, rng: random.Random) -> dict[str, Any]:
    """The move that did best in `TRIES` tries of this one turn, each on dice of its own."""
    best: tuple[float, dict[str, Any]] | None = None
    for move in _moves(sim):
        total = 0.0
        for _ in range(TRIES):
            tried = Simulation(sim.state, RngStreams.from_seed(rng.randrange(2**30)), sim.rules, sim.turn)
            if not _turn(tried, move):
                break
            total += _worth(tried, sim)
        else:
            if best is None or total > best[0]:
                best = total, move
    assert best is not None  # A plain guard is always allowed.
    return best[1]


def fight(group: Group, sim: Simulation, seed: int) -> dict[str, float]:
    """One fight: won or not, its turns, and the HP missing at its end, in % of the most."""
    bench._start(
        sim,
        [
            {"name": f"Foe {n}", "tier": tier, "threat": threat, "affinity": None, "person": True}
            for n, (threat, tier) in enumerate(foes_in(group), 1)
        ],
    )
    rng, turns = random.Random(seed), 0
    while sim.state.fight is not None and not sim.state.downed and turns < bench.EXCHANGE_CAP:
        assert _turn(sim, best_move(sim, rng))
        turns += 1
    won = any(p["result"] in WON for t, p in sim.events if t == "fight_ended")
    lost = 100 * (1 - max(0, sim.state.hp) / sim.state.max_hp)
    return {"wins": 100.0 * won, "turns": turns, "lost": lost}


def pay(rules: Rules, level: int, group: Group, villain: bool = False) -> int:
    """The XP for the whole group. With `villain`, a standard foe one Tier up pays what an elite of the
    character's own Tier does (D-240 (6))."""
    data, state = rules.data, GameState(level=level, tier=1 + (level > 10))
    worth, total = data.rewards.foe_xp, 0
    for threat, tier in foes_in(group):
        one = loot.gap_xp(state, data, worth[threat], tier)
        if villain and threat == "standard" and tier == state.tier + 1:
            one = max(one, loot.gap_xp(state, data, worth["elite"], state.tier))
        total += one
    return total


Job = tuple[Rules, Path, int, Group, range]


def _part(job: Job) -> list[dict[str, float]]:
    rules, path, level, group, seeds = job
    state = saved(path)[0][level]
    return [fight(group, rested(rules, state, seed), seed) for seed in seeds]


def summed(rows: Sequence[dict[str, float]]) -> dict[str, float]:
    found = {k: statistics.fmean(r[k] for r in rows) for k in ("wins", "turns", "lost")}
    return found | {"half": 100 * statistics.fmean(r["lost"] >= 50 for r in rows), "fights": len(rows)}


def measure(
    rules: Rules, people: dict[str, Path], wanted: Sequence[tuple[str, int, Group]], runs: int,
    jobs: int = 1, kept: Path | None = None, tag: str = "now",
) -> Rows:  # fmt: skip
    """Each (character, level, group) over seeds 1 to `runs`. `kept` is a file that rows are added to as they
    come and read from first, under `tag`."""
    done: Rows = {}
    if kept is not None and kept.exists():
        for line in kept.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if (row["tag"], row["runs"]) == (tag, runs):
                done[row["who"], row["level"], row["group"]] = row["got"]
    left = [w for w in dict.fromkeys(wanted) if w not in done]
    parts: list[Job] = [(rules, people[who], level, g, range(1, runs + 1)) for who, level, g in left]
    with ProcessPoolExecutor(jobs) as pool:
        for one, got in zip(left, pool.map(_part, parts), strict=True):
            done[one] = summed(got)
            if kept is not None:
                who, level, group = one
                row = {"tag": tag, "runs": runs, "who": who, "level": level, "group": group, "got": done[one]}
                with kept.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row) + "\n")
    return {one: done[one] for one in wanted}


# Who turns up -----------------------------------------------------------------------------------------------

# By the character's level: how many fights of ten are of each size, and the groups of that size. A light one
# stays, so that growth shows. A villain of the story may be an elite one Tier up before Level 9.
Band = dict[str, tuple[int, tuple[Group, ...]]]
ASKED: dict[int, Band] = {
    5: {
        "light": (3, ("2S1", "E1")),
        "usual": (5, ("S2", "E1+2M1")),
        "hard": (2, ("2M2", "S2+2M1")),
    },
    7: {
        "light": (3, ("2S1", "E1")),
        "usual": (5, ("S2", "S2+2M1", "2M2")),
        "hard": (2, ("3M2", "S2+M2")),
    },
    9: {
        "light": (3, ("2S1", "E1")),
        "usual": (5, ("S2+M2", "3M2")),
        "hard": (2, ("2S2", "E2")),
    },
}
AT = (5, 6, 7, 8, 9, 10)


def band(level: int) -> Band:
    return ASKED[max(first for first in ASKED if first <= level)]


def shares(level: int) -> dict[Group, float]:
    """How often each group turns up at this level."""
    return {group: weight / 10 / len(groups) for weight, groups in band(level).values() for group in groups}


# A small rift: the groups an ordinary floor draws from, its guardian and a hard one's.
RIFT_NOW = (("2M1", "S1"), "S1", "E1")  # `small_rifts._floor`.
RIFTS: dict[int, tuple[tuple[Group, ...], Group, Group]] = {
    5: (("2S1", "E1"), "S2", "2M2"),
    7: (("2S1", "E1"), "S2", "3M2"),
    9: (("E1", "S2"), "3M2", "E2"),
}


def rift_run(rules: Rules, plan: Any, level: int, seed: int, state: GameState) -> dict[str, float]:
    """A small rift from its first floor to its guardian with no rest: closed or not, turns, HP lost, XP."""
    floors, guardian, hard = plan
    terms, rng = rules.data.jobs.rifts, random.Random(seed)
    count = rng.randint(*terms.floors)
    last = hard if rng.randint(1, 100) <= terms.hard_percent else guardian
    turns = xp = 0
    for group in [*(rng.choice(floors) for _ in range(count - 1)), last]:
        sim = rested(rules, state, seed, whole=turns == 0)
        got, state = fight(group, sim, seed), sim.state
        turns += int(got["turns"])
        if not got["wins"]:
            return {"wins": 0.0, "turns": turns, "lost": 100.0, "xp": xp}
        xp += pay(rules, level, group, villain=True)
    return {"wins": 100.0, "turns": turns, "lost": 100 * state.wounds / state.max_hp, "xp": xp}


def _rift_part(job: tuple[Rules, Any, int, Path, range]) -> list[dict[str, float]]:
    rules, plan, level, path, seeds = job
    return [rift_run(rules, plan, level, seed, saved(path)[0][level]) for seed in seeds]


# The pace ---------------------------------------------------------------------------------------------------

FIRST, LAST = 6, 10  # The levels whose pace is worked out.


def told(path: Path) -> tuple[int, int, int]:
    """Of the levels from `FIRST` to `LAST` of a save: the turns outside fights, the XP that no foe paid and
    the XP that foes paid."""
    state, turns, fought, story, foes = GameState(), set(), set(), 0, 0
    for event in events_of(path):
        if FIRST <= state.level <= LAST:
            turns.add(event["turn"])
            if event["type"] == "exchange_ended":
                fought.add(event["turn"])
            elif event["type"] == "xp_gained" and event["payload"]["kind"] == "foes":
                foes += event["payload"]["amount"]
            elif event["type"] == "xp_gained":
                story += event["payload"]["amount"]
        apply_event(state, event["type"], event["payload"])
    return max(turns) - min(turns) + 1 - len(fought), story, foes


def pace(rules: Rules, rows: Rows, who: str, path: Path) -> list[float]:
    """The turns Levels 6 to 10 take, an estimate: as many fights to a turn of story as in the save, with the
    foes met there and today's pay, with the raised pay, then with who D-240 asks for, both ways."""
    met = [(level, group) for level, group in saved(path)[1] if FIRST <= level <= LAST]
    quiet, story, foes = told(path)
    asked = [
        (level, group, share / (LAST - FIRST + 1))
        for level in range(FIRST, LAST + 1)
        for group, share in shares(level).items()
    ]
    found = []
    for fights in ([(level, group, 1 / len(met)) for level, group in met], asked):
        for villain in (False, True):
            xp = sum(
                n * pay(rules, level, g, villain) * rows[who, level, g]["wins"] / 100
                for level, g, n in fights
            )
            turns = sum(n * rows[who, level, g]["turns"] for level, g, n in fights)
            found.append((story + foes) / (xp + story / len(met)) * (turns + quiet / len(met)))
    return found


# The report -------------------------------------------------------------------------------------------------


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    return ["", *(f"| {' | '.join(row)} |" for row in (head, ["---"] * len(head), *rows))]


def _mean(rows: Rows, who: str, level: int, key: str) -> float:
    return sum(share * rows[who, level, group][key] for group, share in shares(level).items())


def report(
    rules: Rules, people: dict[str, Path], runs: int, date: str, jobs: int, kept: Path | None, openings: bool
) -> str:
    met = [
        (who, level, group)
        for who, path in people.items()
        for level, group in saved(path)[1]
        if FIRST <= level <= LAST
    ]
    wide = [(who, level, group) for who in people for level in AT for group in shares(level)]
    paid = [(who, level, group) for who in people for level in (6, 8, 10) for group in ("S2", "E1")]
    rows = measure(rules, people, [*met, *wide, *paid], runs, jobs, kept)
    lines = [
        f"# How dangerous fights are at Levels 5 to 10, {date}",
        "",
        f"Written by `scripts/balance_danger.py` (MF13.S5a, D-240), rules {bench._version()}: {runs} seeds a "
        "fight. The characters are read from playtest saves and start each fight whole. HP lost is in % of "
        "max HP. `2S1` is two standard foes of Tier 1, `M` a minion, `E` an elite.",
        "",
        f"## The fights the testers met at Levels {FIRST} to {LAST}",
    ]
    cells = []
    for who in people:
        mine = [rows[one] for one in met if one[0] == who]
        got = [statistics.fmean(m[k] for m in mine) for k in ("wins", "turns", "lost")]
        cells.append([who, str(len(mine)), f"{got[0]:.1f} %", f"{got[1]:.1f}", f"{got[2]:.1f} %"])
    every = [rows[one] for one in met]
    got = [statistics.fmean(m[k] for m in every) for k in ("wins", "turns", "lost")]
    cells.append(["All", str(len(every)), f"{got[0]:.1f} %", f"{got[1]:.1f}", f"{got[2]:.1f} %"])
    lines += _table(["Character", "Fights", "Wins", "Turns", "HP lost"], cells)
    lines += ["", "## Who D-240 asks for"]
    cells = []
    for level in AT:
        sizes = [f"{name} {n} in 10: {', '.join(groups)}" for name, (n, groups) in band(level).items()]
        got = [statistics.fmean(_mean(rows, w, level, k) for w in people) for k in ("wins", "turns", "lost")]
        each = [f"{_mean(rows, who, level, 'lost'):.0f}" for who in people]
        row = [str(level), "; ".join(sizes), f"{got[0]:.1f} %", f"{got[1]:.1f}", f"{got[2]:.1f} %"]
        cells.append([*row, " / ".join(each)])
    lines += _table(["Level", "Fights", "Wins", "Turns", "HP lost", f"Each ({', '.join(people)})"], cells)
    lines += ["", "## A standard foe one Tier up beside an elite of the character's own"]
    cells = []
    for level in (6, 8, 10):
        for group in ("S2", "E1"):
            mine = [rows[who, level, group] for who in people]
            got = [statistics.fmean(m[k] for m in mine) for k in ("turns", "lost")]
            xp = [str(pay(rules, level, group, v)) for v in (False, True)]
            cells.append([str(level), group, f"{got[0]:.1f}", f"{got[1]:.1f} %", *xp])
    lines += _table(["Level", "Foe", "Turns", "HP lost", "XP now", "XP raised"], cells)
    lines += ["", f"## Turns that Levels {FIRST} to {LAST} take (an estimate)"]
    cells = []
    for who, path in people.items():
        first, *rest = pace(rules, rows, who, path)
        cells.append([who, f"{first:.0f}", *(f"{t:.0f} ({100 * (t / first - 1):+.0f} %)" for t in rest)])
    head = ["Character", "As met", "As met, raised pay", "As asked, today's pay", "As asked, raised pay"]
    lines += _table(head, cells)
    lines += ["", "## Small rifts, floor after floor with no rest and nobody turning back"]
    plans = [(RIFT_NOW, "now") for _ in (6, 8, 10)] + [
        (RIFTS[max(f for f in RIFTS if f <= level)], "asked") for level in (6, 8, 10)
    ]
    parts = [
        (rules, plan, level, path, range(1, runs + 1))
        for (plan, _), level in zip(plans, (6, 8, 10) * 2, strict=True)
        for path in people.values()
    ]
    with ProcessPoolExecutor(jobs) as pool:
        ran = list(pool.map(_rift_part, parts))
    cells = []
    for n, ((plan, name), level) in enumerate(zip(plans, (6, 8, 10) * 2, strict=True)):
        mine = ran[n * len(people) : (n + 1) * len(people)]
        got = [statistics.fmean(r[k] for one in mine for r in one) for k in ("wins", "turns", "lost", "xp")]
        each = " / ".join(f"{statistics.fmean(r['wins'] for r in one):.0f}" for one in mine)
        what = f"{name}: floors {', '.join(plan[0])}; guardian {plan[1]}, hard {plan[2]}"
        cells.append(
            [str(level), what, f"{got[0]:.0f} %", each, f"{got[1]:.1f}", f"{got[2]:.0f} %", f"{got[3]:.0f}"]
        )
    lines += _table(["Level", "Rift", "Closed", "Each", "Turns", "HP lost", "XP from foes"], cells)
    if openings:
        lines += ["", f"## {OPEN} more chances in 100 against a helpless foe: the fights D-240 asks for"]
        now = measure(opened(rules), people, wide, runs, jobs, kept, "open")
        cells = []
        for who in people:
            pairs = [
                [statistics.fmean(_mean(r, who, level, k) for level in AT) for r in (rows, now)]
                for k in ("wins", "turns", "lost")
            ]
            cells.append([who, *(f"{a:.1f} to {b:.1f}" for a, b in pairs)])
        lines += _table(["Character", "Wins", "Turns", "HP lost"], cells)
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saves", type=Path, nargs="+", required=True, help="each named by its file")
    parser.add_argument("--runs", type=int, default=24)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--date", required=True)
    parser.add_argument("--rows", type=Path)
    parser.add_argument("--openings", action="store_true")
    args = parser.parse_args(argv)
    people = {path.stem: path for path in args.saves}
    print(
        report(bench.load_rules(), people, args.runs, args.date, args.jobs, args.rows, args.openings), end=""
    )


if __name__ == "__main__":  # pragma: no cover
    main()

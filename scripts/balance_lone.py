"""Whether fights hurt from Level 4 on: foes that stand alone beside foes with company (MF20.S1, D-266).

Real characters, read from playtest saves, each with a unique Talent and the feats they hold, meet the same
groups of foes. How each is best played is searched for first, on dice of its own, among their skills, plain
moves, talking a foe down and a trick that pins one; so they play about as a careful player does. Then they
fight every group on new dice, a seed of its own for each fight. They start whole, use no tonic, and meet foes
with no affinity: hold a row against another row here, never against a playtest.
`--rare fall_upward` also plays those who know that ability with it, in the first turn.
`--rows <file>.jsonl` keeps each row as it is done and skips those it holds, so a stopped run goes on.
To compare two versions of the rules, run this file in a checkout of each with a rows file of its own.
Run: `uv run python scripts/balance_lone.py --saves <save>.db ... --jobs 4 --rows <file>.jsonl`.
It is not in CI: a full run plays for minutes.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path
from typing import Any

import balance_danger as danger
import balance_sim as bench
from balance_tricks import THINGS, TOLD
from lab import play
from lab.hand import FIGHT_FORMS, GUARDS, skill_of
from lab.plan import WHEN as LAB_WHEN

from pantheon.engine import foe_hp
from pantheon.engine.preview import offer_trick
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import WON, GameState, HeldTalent
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.unique import parts as unique

LEVELS = (4, 5, 6, 7, 8, 9, 10)
LONE = ("S1", "E1", "S2")
COMPANY = (
    "S1+M1",
    "S1+2M1",
    "2S1",
    "2S1+M1",
    "E1+M1",
    "E1+2M1",
    "S2+M1",
    "S2+2M1",
    "S2+S1",
    "2M2",
    "S2+M2",
    "3M2",
)
TUNED_ON = ("E1", "S2", "E1+M1", "S2+M1")
ROUNDS, QUICK, FULL = 50, 3, 12  # Changes tried to a plan, and the seeds of each group it is judged by.
TALK, PIN = "talk it down", "a trick that pins it"
Rule = tuple[str, str]
Plan = tuple[Rule, ...]
Got = dict[str, float]

WHEN: dict[str, Callable[[GameState], bool]] = {
    **LAB_WHEN,
    "it is the first turn": lambda s: s.fight is not None and s.fight.exchange == 1,
    "one foe stands": lambda s: s.fight is not None and len(s.fight.standing) == 1,
}


def fighter(rules: Rules, path: Path, level: int, seed: int) -> Simulation:
    """The character of a save as they stood at a level, whole, with a unique Talent if they had none yet."""
    state = danger.saved(path)[0][level]
    sim = danger.rested(rules, state, seed)
    sim.state.cooldowns, sim.told = {}, TOLD
    if unique.held(sim.state, rules.data) is None:
        dealt = unique.offer(sim.state, rules.data, RngStreams.from_seed(1), (), legend=False)
        sim.state.talents = [HeldTalent(id=dealt[0]), *sim.state.talents]
    return sim


def fight_skills(sim: Simulation) -> list[str]:
    forms = {s.id: s.form for s in sim.rules.data.skills_on(True)}
    return [s for s in sim.state.usable_skills if forms.get(s) in FIGHT_FORMS]


def _move(sim: Simulation, stat: str, name: str) -> play.Move:
    assert sim.state.fight is not None
    foe = play.targets(sim.state)[-1]
    if name == TALK:
        return {"move": "settle", "stat": "presence", "target": play.targets(sim.state)[0]}
    if name == PIN:
        thing = THINGS[len(sim.state.fight.tricks) % len(THINGS)]
        trick = {"result": "pinned", "uses": "told", "thing": thing, "seen": f"there is a {thing} here"}
        args = {"move": "trick", "stat": stat, "target": foe, "trick": trick}
        try:
            check = offer_trick(sim, {}, args, first=True)
        except Rejected:
            return args  # The engine will say no again, and the next move of the plan is tried.
        check["trick"]["graded"] = {"fit": "fair"}
        return check
    plain = dict(reversed(play.plain_moves(sim, stat)))
    return plain[name] if name in plain else play.moves_for(sim, stat, name)[0]


def turn(sim: Simulation, stat: str, plan: Plan, rnd: random.Random) -> str:
    """One move by the plan, and its name."""
    names = [name for name, when in plan if WHEN[when](sim.state)]
    for name in [*names, play.PLAIN_ATTACK, play.PLAIN_GUARD]:
        before = len(sim.events)
        if play.play(sim, _move(sim, stat, name), rnd)[0] and len(sim.events) > before:
            return name
    raise AssertionError("no move was accepted")


def fight(rules: Rules, path: Path, level: int, group: str, plan: Plan, seed: int, rare: str = "") -> Got:
    """One fight: won, its turns, HP lost and the lowest mana in % of the most, and the turns that cost no
    HP."""
    sim, rnd = fighter(rules, path, level, seed), random.Random(seed)
    stat = foe_hp.best_stat(sim.state)
    foes: list[dict[str, Any]] = [
        {"name": f"Foe {n}", "tier": tier, "threat": threat, "affinity": None, "person": True}
        for n, (threat, tier) in enumerate(danger.foes_in(group), 1)
    ]
    bench._start(sim, foes)
    sim.events, turns, quiet, low = [], 0, 0, 100.0
    if rare:
        guard = next((s for s in fight_skills(sim) if skill_of(rules.data, s).form in GUARDS), None)
        shield: play.Move = {"move": "guard", "stat": stat} | ({"skill": guard} if guard else {})
        first = {"move": "guard", "stat": stat, "rare": {"skill": rare}}
        for move in (first, shield):  # Whoever guards is spared when everyone falls.
            hp = sim.state.hp
            done, why = play.play(sim, move, rnd)
            if not done:
                done, why = play.play(sim, {"move": "guard", "stat": stat}, rnd)
            assert done, why
            turns, quiet = turns + 1, quiet + (sim.state.hp >= hp)
            low = min(low, 100 * sim.state.mana / sim.state.max_mana)
            if play.over(sim):
                break
    while not play.over(sim) and turns < bench.EXCHANGE_CAP:
        hp, at = sim.state.hp, sim.state.fight.exchange if sim.state.fight else 0
        turn(sim, stat, plan, rnd)
        low = min(low, 100 * sim.state.mana / sim.state.max_mana)
        if sim.state.fight is None or sim.state.fight.exchange != at:
            turns, quiet = turns + 1, quiet + (sim.state.hp >= hp)
    won = any(p["result"] in WON for t, p in sim.events if t == "fight_ended")
    lost = 100 * (1 - max(0, sim.state.hp) / sim.state.max_hp)
    return {"wins": 100.0 * won, "turns": turns, "lost": lost, "quiet": 100 * quiet / turns, "low": low}


def _score(rules: Rules, path: Path, level: int, plan: Plan, seeds: range, rare: str) -> float:
    got = [fight(rules, path, level, g, plan, s, rare) for g in TUNED_ON for s in seeds]
    return statistics.fmean(2 * g["wins"] - g["lost"] for g in got)


def tuned(rules: Rules, path: Path, level: int, rare: str = "") -> Plan:
    """The best way found to play this character, starting from a habit and changing a rule at a time."""
    sim, rnd = fighter(rules, path, level, 1), random.Random(f"{path.stem}|{level}")
    held = {s: str(skill_of(rules.data, s).form) for s in fight_skills(sim)}
    names = [*held, play.PLAIN_ATTACK, play.PLAIN_GUARD, TALK, PIN]
    best: Plan = (
        *((s, "a heavy blow is coming") for s, f in held.items() if f in GUARDS),
        (play.PLAIN_GUARD, "a heavy blow is coming"),
        *((s, "always") for s, f in reversed(held.items()) if f in ("bolt", "strike")),
    )

    @cache
    def quick(plan: Plan) -> float:
        return _score(rules, path, level, plan, range(1001, 1001 + QUICK), rare)

    @cache
    def whole(plan: Plan) -> float:
        rest = _score(rules, path, level, plan, range(1001 + QUICK, 1001 + FULL), rare)
        return (QUICK * quick(plan) + (FULL - QUICK) * rest) / FULL

    for _ in range(ROUNDS):
        rows, kind = list(best), rnd.random()
        at = rnd.randrange(len(rows)) if rows else 0
        if kind < 0.3 and rows:
            rows[at] = (rows[at][0], rnd.choice(list(WHEN)))
        elif kind < 0.5 and len(rows) > 1:
            rows.insert(rnd.randrange(len(rows)), rows.pop(at))
        elif kind < 0.6 and rows:
            rows.pop(at)
        else:
            rows.insert(rnd.randrange(len(rows) + 1), (rnd.choice(names), rnd.choice(list(WHEN))))
        other = tuple(rows)
        if other != best and quick(other) > quick(best) - 5 and whole(other) > whole(best):
            best = other
    return best


Job = tuple[Path, int, int, tuple[str, ...], str, Plan | None]


def _part(job: Job) -> list[dict[str, Any]]:
    path, level, runs, groups, rare, plan = job
    rules = bench.load_rules()
    plan = tuned(rules, path, level, rare) if plan is None else plan
    found: list[dict[str, Any]] = []
    for group in groups:
        dice = random.Random(f"{path.stem}|{level}|{group}")
        got = [
            fight(rules, path, level, group, plan, dice.randrange(10**6, 2**31), rare) for _ in range(runs)
        ]
        mean = {k: statistics.fmean(g[k] for g in got) for k in got[0]}
        mean["half"] = 100 * statistics.fmean(g["low"] < 50 for g in got)
        mean["free"] = 100 * statistics.fmean(g["lost"] < 1 for g in got)
        row = {"who": path.stem, "level": level, "group": group, "runs": runs, "rare": rare}
        found.append(row | {"plan": plan, "got": mean})
    return found


def report(rows: Sequence[dict[str, Any]]) -> str:
    """Each group's means over the characters, then the same for each level."""
    lines = [
        "| Foes | Level | Characters | Wins | Turns | HP lost | Fights that cost none | Turns that cost none "
        "| Lowest mana | Mana under half |",
        "| --- " * 10 + "|",
    ]
    for group in dict.fromkeys(r["group"] for r in rows):
        for level in (None, *LEVELS):
            mine = [r["got"] for r in rows if r["group"] == group and level in (None, r["level"])]
            if mine:
                m = {k: statistics.fmean(g[k] for g in mine) for k in mine[0]}
                lines.append(
                    f"| {group} | {level or 'all'} | {len(mine)} | {m['wins']:.1f} % | {m['turns']:.1f} | "
                    f"{m['lost']:.1f} % | {m['free']:.0f} % | {m['quiet']:.0f} % | {m['low']:.0f} % | "
                    f"{m['half']:.0f} % |"
                )
    return "\n".join(lines) + "\n"


def asked(rules: Rules, rows: Sequence[dict[str, Any]]) -> str:
    """The fights `turns_up` asks for at each level, each group by its share, where every group was played."""
    head = "| Level | Wins | HP lost | Fights that cost none | Mana under half | Turns | XP |"
    lines = [head, "| --- " * 7 + "|"]
    for level in LEVELS:
        if level < min(rules.data.combat.turns_up):
            continue
        cells = dict.fromkeys(("wins", "lost", "free", "half", "turns"), 0.0)
        pay, whole = 0.0, True
        for group, share in danger.shares(rules.data, level).items():
            mine = [r["got"] for r in rows if (r["group"], r["level"]) == (group, level)]
            whole = whole and bool(mine)
            pay += share * danger.pay(rules, level, group)
            for key in cells if mine else ():
                cells[key] += share * statistics.fmean(g[key] for g in mine)
        if whole:
            lines.append(
                f"| {level} | {cells['wins']:.1f} % | {cells['lost']:.1f} % | {cells['free']:.0f} % | "
                f"{cells['half']:.0f} % | {cells['turns']:.1f} | {pay:.0f} |"
            )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saves", type=Path, nargs="+", required=True, help="each named by its file")
    parser.add_argument("--runs", type=int, default=150)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--rows", type=Path)
    parser.add_argument("--groups", nargs="+", default=[*LONE, *COMPANY])
    parser.add_argument("--levels", type=int, nargs="+", default=[4, 5, 6, 7])
    parser.add_argument("--rare", default="", help="also play with this rarer ability in the first turn")
    args = parser.parse_args(argv)
    kept: list[dict[str, Any]] = []
    if args.rows is not None and args.rows.exists():
        kept = [json.loads(line) for line in args.rows.read_text(encoding="utf-8").splitlines()]
    done = {(r["who"], r["level"], r["group"], r["rare"]): r for r in kept if r["runs"] == args.runs}
    jobs: list[Job] = []
    for path in args.saves:
        by_level = danger.saved(path)[0]
        for level in [n for n in args.levels if n in by_level]:
            for rare in ("", args.rare) if args.rare in by_level[level].rare_ready else ("",):
                left = tuple(g for g in args.groups if (path.stem, level, g, rare) not in done)
                plans = (r["plan"] for k, r in done.items() if (*k[:2], k[3]) == (path.stem, level, rare))
                plan = next(plans, None)
                if left:
                    known = tuple((a, b) for a, b in plan) if plan else None
                    jobs.append((path, level, args.runs, left, rare, known))
    with ProcessPoolExecutor(args.jobs) as pool:
        for found in pool.map(_part, jobs):
            done |= {(r["who"], r["level"], r["group"], r["rare"]): r for r in found}
            if args.rows is not None:
                with args.rows.open("a", encoding="utf-8") as file:
                    file.writelines(json.dumps(r) + "\n" for r in found)
    wanted = [r for k, r in done.items() if k[2] in args.groups]
    plain = [r for r in wanted if not r["rare"]]
    print(f"{report(plain)}\nWho `turns_up` asks for:\n\n{asked(bench.load_rules(), plain)}", end="")
    if args.rare:
        print(f"\nWith {args.rare} in the first turn:\n\n{report([r for r in wanted if r['rare']])}", end="")


if __name__ == "__main__":  # pragma: no cover
    main()

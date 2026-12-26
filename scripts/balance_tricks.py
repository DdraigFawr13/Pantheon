"""How much a trick changes a fight (MF16.S2, D-254; docs/specs/tricks.md, "Measure").

Fourteen kits play the same seeded fights with no trick and with one, sent as the real `trick` move at a fit
that is taken as given. The trick is tried while the first foe stands free of any condition, until it works.

    BALANCE_LEVEL=1 V_ROUTINE=1 V_ALL=1 uv run python scripts/balance_tricks.py 200 '*' good,fair

Plans: a result, a ground, several joined with "+", "none", or `*` for none and every single one. A plan that
ends in "!" does each trick with a skill of the kit that costs, at its price.
"""

from __future__ import annotations

import statistics
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import balance_kits as bk
import balance_sim as bench

from pantheon.engine.preview import offer_trick
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import trick_price

NAMES = [
    "Frost today",
    "Water today",
    "Mind today",
    "Life today",
    "Song today",
    "Wind today",
    "Flame today",
    "Stone today",
    "Judge, Common",
    "Lullabist, Common",
    "Puppeteer",
    "Icicle Rack",
    "Slow Burner",
    "Bastion",
]
FIGHTS = [
    bench.Scenario("elite", "e", "elite", 1),
    bench.Scenario("two", "2 standard", "standard", 2),
    bench.Scenario("minions", "m", "minion", 3),
]
GROUNDS = ["icy", "wet", "dark", "overgrown", "broken"]
SINGLE = ["pinned", "down", "blinded", "unguarded", "disarmed", "cut_off", *GROUNDS, "opening", "cover"]
BUSY = ("frightened", "prone", "blinded", "disarmed", "off_guard", "held", "pinned", "sundered")
THINGS = ["crate", "lantern", "curtain", "barrel", "ladder", "bench", "kettle", "banner", "anvil"]
TOLD = [f"There is a {t} here, and it is loose near the {n} wall." for n, t in enumerate(THINGS)]
_RULES: Rules | None = None


def _rules() -> Rules:
    global _RULES
    if _RULES is None:
        _RULES = bench.load_rules()
    return _RULES


def _trick(sim: Simulation, stat: str, plan: list[str], fit: str, priced: bool) -> dict[str, Any] | None:
    """The next trick of the plan as the player's go sends it, or None when it isn't the time for one."""
    fight = sim.state.fight
    assert fight is not None
    foe = bk._first(sim)
    if fight.opening or not fight.reachable or foe.hits_left <= 1:
        return None
    if any(foe.conditions.get(c) for c in BUSY):
        return None
    worked = len(fight.tricks)
    if worked >= len(plan):
        return None
    result, thing = plan[worked], THINGS[worked]
    trick: dict[str, Any] = {"result": "ground" if result in GROUNDS else result, "uses": "told"}
    trick |= {"thing": thing, "seen": f"there is a {thing} here"}
    if result in GROUNDS:
        trick["ground"] = result
    skills: list[str | None] = [*sim.state.skills] if priced else [None]
    for skill in skills:
        args = {"move": "trick", "stat": stat, "target": foe.id, "skill": skill, "trick": trick}
        sim.told = TOLD
        try:
            check = offer_trick(sim, {}, args, first=True)
        except Rejected:
            continue
        if priced and not trick_price(sim.state, sim.rules.data, check):
            continue
        check["trick"]["graded"] = {"fit": fit}
        return check
    return None


def _policy(kit: bk.Kit, plan: list[str], fit: str, priced: bool) -> Callable[..., list[dict[str, Any]]]:
    def policy(sim: Simulation, stat: str, mode: str) -> list[dict[str, Any]]:
        trick = _trick(sim, stat, plan, fit, priced) if plan else None
        foe = bk._first(sim)
        plain = [{"move": "attack", "stat": stat, "target": foe.id}, {"move": "guard", "stat": stat}]
        return [*([trick] if trick else []), *kit.policy(sim, stat, mode), *plain]

    return policy


def run(job: tuple[str, str, str, int]) -> dict[str, tuple[float, float, float]]:
    """Wins, turns and HP left of one kit with one plan, per fight."""
    name, said, fit, runs = job
    priced = said.endswith("!")
    plan = [] if said == "none" else said.rstrip("!").split("+")
    rules = _rules()
    kit = next(k for k in bk.KITS if k.name == name)
    got = {s.id: [0.0, 0.0, 0.0] for s in FIGHTS}
    for seed in range(1, runs + 1):
        fresh = bench.fresh_copies(bk.build(rules, kit, seed))
        for s in FIGHTS:
            fought = bench.fight_once(fresh(), s, kit.stat, _policy(kit, plan, fit, priced))
            for i, key in enumerate(("win", "exchanges", "hp")):
                got[s.id][i] += fought[key]
    return {s: (w / runs, t / runs, h / runs) for s, (w, t, h) in got.items()}


def main() -> None:
    runs, plans, fits = int(sys.argv[1]), sys.argv[2].split(","), sys.argv[3].split(",")
    plans = ["none", *SINGLE] if plans == ["*"] else plans
    jobs = [(n, p, f, runs) for p in plans for f in (fits[:1] if p == "none" else fits) for n in NAMES]
    with ProcessPoolExecutor() as pool:
        done = dict(zip(jobs, pool.map(run, jobs), strict=True))
    for p, f in dict.fromkeys((j[1], j[2]) for j in jobs):
        rows = [done[(n, p, f, runs)] for n in NAMES]
        means = " | ".join(
            f"{s.id} {statistics.fmean(r[s.id][0] for r in rows):.1%}"
            f" {statistics.fmean(r[s.id][1] for r in rows):.1f}t"
            f" {statistics.fmean(r[s.id][2] for r in rows):.0f}hp"
            for s in FIGHTS
        )
        print(f"{p:12} {f:4} {means} | elite each " + " ".join(f"{r['elite'][0]:.0%}" for r in rows))


if __name__ == "__main__":
    main()

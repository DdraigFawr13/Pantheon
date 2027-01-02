"""How much the double cast (Inventive Formula) adds in the kits' fights (D-309, MF21.S3).

    uv run python scripts/balance_double_cast.py --levels 1,6,9 --fights 40 --every 30

Each kit that holds two skills or more fights without the Talent and with it, casting the pair as soon as it
can: with an attack as the second spell where it holds one. 18 kits at 40 fights take about 1 minute
a Level."""

from __future__ import annotations

import argparse
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import balance_kits as kits
from balance_sim import Rules, Scenario, fight_once, load_rules

from pantheon.engine import talent_draw, talents
from pantheon.engine.timeline import Simulation
from pantheon.engine.unique import fights, parts

TALENT = "unique_inventive_formula_arcane1"
ELITES = {1: 2, 6: 3, 9: 4}


def _casting(kit: kits.Kit, attacks: set[str]) -> Any:
    usual = kits._policy(kit)

    def policy(sim: Simulation, stat: str, mode: str) -> list[dict[str, Any]]:
        moves, held = usual(sim, stat, mode), parts.held(sim.state, sim.rules.data)
        if held is None or sim.state.fight is None:
            return moves
        ways = sorted(
            fights.options(sim.state, sim.rules.data, held), key=lambda w: w.split(":")[1] not in attacks
        )
        pairs = [
            {**move, "talent_says": {held.id: way}}
            for move in moves
            if move.get("skill")
            for way in ways
            if (way.count(":") == 2) == (way.split(":")[1] == move["skill"])  # Two weapons: one skill twice.
        ]
        return [*pairs, *moves]

    return policy


def wins(rules: Rules, kit: kits.Kit, level: int, runs: int, double: bool) -> float:
    """The share of its fights that the kit wins, over seeds 1 to `runs`."""
    attacks = {s.id for s in rules.data.skills_on(True) if s.form in ("bolt", "strike")}
    policy = _casting(kit, attacks) if double else kits._policy(kit)
    foes, won = Scenario("double", "elites", "elite", ELITES[level]), []
    with kits._apart(kit):
        for seed in range(1, runs + 1):
            sim = kits.build(rules, kit, seed, level)
            if double:
                sim.emit("talent_offered", {"options": [TALENT], "draw": talent_draw.DRAW})
                talents.choose_talent(sim, TALENT)
            won.append(fight_once(sim, foes, kit.stat, policy)["win"])
    return statistics.fmean(won)


def _row(job: tuple[str, int, int]) -> tuple[float, float]:
    name, level, runs = job
    rules, kit = load_rules(), next(k for k in kits.KITS if k.name == name)
    return wins(rules, kit, level, runs, False), wins(rules, kit, level, runs, True)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--levels", default="1,6,9", help=f"some of {', '.join(map(str, ELITES))}")
    parser.add_argument("--fights", type=int, default=40)
    parser.add_argument("--every", type=int, default=30, help="play every n-th kit")
    args = parser.parse_args(argv)
    names = [k.name for k in kits.KITS if len(k.skills) > 1][:: args.every]
    with ProcessPoolExecutor() as pool:
        for level in map(int, args.levels.split(",")):
            rows = list(pool.map(_row, [(name, level, args.fights) for name in names]))
            plain, double = (statistics.fmean(row[i] for row in rows) for i in (0, 1))
            print(
                f"Level {level}, {ELITES[level]} elites: without {plain:.1%}, with the pair {double:.1%}, "
                f"{double - plain:+.1%} over {len(rows)} kits",
                flush=True,
            )


if __name__ == "__main__":
    main()

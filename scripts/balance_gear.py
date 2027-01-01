"""How much worked gear adds in the kits' fights (D-307, D-309 MF21.S3).

    uv run python scripts/balance_gear.py --levels 4,6,12 --fights 40 --every 20

Each kit wears a dagger, a chain shirt and a silver ring: plain, and then with every star its Level has opened
and a rune of its own stat on all three. `LEAD` is the most the second may win by. Three times 28 kits at 40
fights take about 2 minutes on 4 cores."""

from __future__ import annotations

import argparse
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor

import balance_kits as kits
from balance_sim import Rules, Scenario, fight_once, load_rules

from pantheon.engine.equipment import Finish, set_copy
from pantheon.engine.timeline import Simulation

WORN = ("dagger", "chain_shirt", "silver_ring")
LEAD = 0.15  # As much as a crafter may lead by (D-238).
# Elites a fight, so that plain gear wins about a third of them: a fight nearly always won tells nothing.
ELITES = {1: 2, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4, 8: 4, 10: 4, 12: 2, 20: 3, 22: 2}


def opened(rules: Rules, kit: kits.Kit, level: int) -> Finish:
    """The most work a Level allows at the piece's own tier: each open star, and a rune of the kit's stat."""
    work = rules.data.crafts.work
    return Finish(
        stars=sum(level >= at for at in work.star_level), rune=kit.stat if level >= work.rune_level else ""
    )


def dress(sim: Simulation, rules: Rules, work: Finish) -> None:
    for item in WORN:
        sim.state.inventory[item] = 1
        sim.state.equipped[rules.data.item_of(item).kind] = item
        set_copy(sim.state, item, 0, work)


def wins(rules: Rules, kit: kits.Kit, level: int, work: Finish, fights: int) -> float:
    """The share of its fights that the kit wins in this gear, over seeds 1 to `fights`."""
    foes, won = Scenario("gear", "elites", "elite", ELITES[level]), []
    with kits._apart(kit):
        for seed in range(1, fights + 1):
            sim = kits.build(rules, kit, seed, level)
            dress(sim, rules, work)
            won.append(fight_once(sim, foes, kit.stat, kits._policy(kit))["win"])
    return statistics.fmean(won)


def _row(job: tuple[str, int, int]) -> tuple[float, float]:
    name, level, fights = job
    rules, kit = load_rules(), next(k for k in kits.KITS if k.name == name)
    return wins(rules, kit, level, Finish(), fights), wins(
        rules, kit, level, opened(rules, kit, level), fights
    )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--levels", default="4,6,12", help=f"some of {', '.join(map(str, ELITES))}")
    parser.add_argument("--fights", type=int, default=40)
    parser.add_argument("--every", type=int, default=20, help="play every n-th kit")
    args = parser.parse_args(argv)
    names = [k.name for k in kits.KITS][:: args.every]
    with ProcessPoolExecutor() as pool:
        for level in map(int, args.levels.split(",")):
            rows = list(pool.map(_row, [(name, level, args.fights) for name in names]))
            plain, worked = (statistics.fmean(row[i] for row in rows) for i in (0, 1))
            over = [sum(row[i] > kits.MOST_PAIR for row in rows) for i in (0, 1)]
            print(
                f"Level {level}, {ELITES[level]} elites: plain {plain:.1%}, worked {worked:.1%}, "
                f"lead {worked - plain:+.1%}; over the line {over[0]} and {over[1]} of {len(rows)} kits",
                flush=True,
            )


if __name__ == "__main__":
    main()

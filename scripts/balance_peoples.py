"""What the traits of the peoples would do in fights (MF21.S6b, D-309).

    uv run python scripts/balance_peoples.py --fights 100 --every 45

Rift-sense, +2 on every roll, and Kiln-hands, +2 on a block while a foe of Flame stands, as if they counted in
fights. Each kit fights two elites at Level 1, where the line for too strong is set (D-251), with the trait
and without it. Then Versatile: new Humans with the starting picks alone, and with the extra one. The
strongest kits are in `STRONGEST`; `--every` adds a spread of the others. About a minute on 4 cores."""

from __future__ import annotations

import argparse
import random
import statistics
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import partial
from typing import Any

import balance_kits as kits
from balance_sim import Rules, Scenario, fight_once, load_rules
from lab import plan, play
from lab.hand import Hand

from pantheon.engine import tools
from pantheon.engine.commands import RANDOM, CharacterChoices, choose_profession, create_character
from pantheon.engine.progression import is_extra_pick, pick_skill
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.lookup import row_of

BONUS = 10
# The 12 that won most of 30 fights each, of all 544 kits (2027-01-01).
STRONGEST = (
    "Living Torch",
    "Living Torch, Common",
    "Hunger with a wolf, 3 meals",
    "Bramblehide",
    "Red Mist",
    "A knot and an oath",
    "A knot and an oath, apart",
    "Furnace",
    "Golem-maker",
    "Feaster",
    "Blood-twin",
    "Blood-twin, Common",
)
FLAME = Scenario("flame2", "2 elites of Flame", "elite", 2, "flame")
ARMS = {"Rift-sense": kits.PAIR, "Kiln-hands": FLAME}


def _helps(trait: str, state: GameState, move: str | None) -> bool:
    if state.fight is None or move is None:
        return False
    burning = move == "guard" and any(f.affinity == "flame" for f in state.fight.standing)
    return burning if trait == "Kiln-hands" else trait == "Rift-sense"


@contextmanager
def counting(trait: str) -> Iterator[None]:
    """Let this trait count in fights, as the engine does not."""
    kept = tools.bonuses

    def more(
        state: GameState,
        data: Any,
        stat: str,
        skill: str | None,
        move: str | None = None,
        *rest: Any,
        **named: Any,
    ) -> list[tuple[str, int]]:
        found = kept(state, data, stat, skill, move, *rest, **named)
        return [*found, (trait, BONUS)] if _helps(trait, state, move) else found

    tools.bonuses = more
    try:
        yield
    finally:
        tools.bonuses = kept


def wins(rules: Rules, kit: kits.Kit, foes: Scenario, trait: str, fights: int) -> float:
    with kits._apart(kit), counting(trait):
        return statistics.fmean(
            fight_once(kits.build(rules, kit, seed, 1), foes, kit.stat, kits._policy(kit))["win"]
            for seed in range(1, fights + 1)
        )


def human(rules: Rules, seed: int, extra: bool) -> tuple[Simulation, str]:
    """A new Human with their starting skills, each the first on offer, and their strongest stat."""
    sim = Simulation(GameState(), RngStreams.from_seed(seed), rules, 1)
    stat = STATS[seed % len(STATS)]
    order = [stat, *(s for s in STATS if s != stat)]
    array = sorted(rules.data.origins.stat_array, reverse=True)
    create_character(
        sim,
        CharacterChoices(
            name="Sim", people="humans", people_stat=stat, origin="toll_ferry_orphan", age=20, flaw="None",
            debt="None", stats=dict(zip(order, array, strict=True)),
            innate_affinity=RANDOM, ruleset="affinity",
        ),
    )  # fmt: skip
    choose_profession(sim, "merchant")
    while sim.state.skill_offers and (extra or not is_extra_pick(sim.state)):
        pick_skill(sim, sim.state.skill_offers[0][0])
    sim.state.skill_offers.clear()
    return sim, stat


def human_wins(rules: Rules, extra: bool, seeds: Sequence[int]) -> list[bool]:
    """Two elites each, by the plain habit the skill lab starts from: no plan is tuned for them."""
    won = []
    for seed in seeds:
        sim, stat = human(rules, seed, extra)
        known = [
            s for s in sim.state.skills if row_of(rules.data.skills_on(True), s)
        ]  # Not the everyday ones.
        habit = plan.start_plan(rules, Hand(tuple(known), stat, 1))
        rnd, turns = random.Random(seed), 0
        play.start(sim, play.FIGHTS["2 elites"])
        while not play.over(sim) and turns < play.bench.EXCHANGE_CAP:
            plan.step(sim, stat, habit, rnd)
            turns += 1
        won.append(play.won(sim))
    return won


def _row(fights: int, job: tuple[str, str, bool]) -> float:
    name, trait, on = job
    kit = next(k for k in kits.KITS if k.name == name)
    return wins(load_rules(), kit, ARMS[trait], trait if on else "", fights)


def _humans(job: tuple[bool, range]) -> list[bool]:
    return human_wins(load_rules(), *job)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--fights", type=int, default=100)
    parser.add_argument("--every", type=int, default=45, help="play every n-th of the other kits too")
    parser.add_argument("--humans", type=int, default=800, help="how many new Humans fight")
    args = parser.parse_args(argv)
    others = [k.name for k in kits.KITS if k.name not in STRONGEST][:: args.every]
    with ProcessPoolExecutor() as pool:
        for trait in ARMS:
            jobs = [(name, trait, on) for name in (*STRONGEST, *others) for on in (False, True)]
            found = dict(zip(jobs, pool.map(partial(_row, args.fights), jobs), strict=True))
            for label, names in (("strongest", STRONGEST), ("others", others)):
                off, on = ([found[n, trait, x] for n in names] for x in (False, True))
                if off:
                    over = [sum(x > kits.MOST_PAIR for x in xs) for xs in (off, on)]
                    print(
                        f"{trait}, {len(names)} {label}: {statistics.fmean(off):.1%} without, "
                        f"{statistics.fmean(on):.1%} with; best {max(off):.0%} and {max(on):.0%}; "
                        f"over the line {over[0]} and {over[1]}",
                        flush=True,
                    )
        parts = [range(n, n + 50) for n in range(1, args.humans + 1, 50)]
        for extra in (False, True):
            won = [w for part in pool.map(_humans, [(extra, p) for p in parts]) for w in part]
            print(
                f"Versatile, {len(won)} Humans, extra pick {extra}: {statistics.fmean(won):.1%}", flush=True
            )


if __name__ == "__main__":
    main()

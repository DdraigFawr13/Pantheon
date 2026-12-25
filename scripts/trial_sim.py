"""How often a Trial is passed and what losing one costs (MF8.S10, D-233, `docs/specs/played-trial.md` J9).

The scene way's odds are exact: the engine's outcome bands over the d100, `trial.yaml`'s steps, and the
chance of a Routine roll a Tier up on the two best stats of the three playtest characters at Level 10. The
turns are an estimate: `pacing_sim.py`'s play pattern earns the XP back. The fight way is played: the plain
character of `balance_growth.py` at Level 10 opens a Trial and fights it with the engine's own rules,
`--fights` times a row. Run: `uv run python scripts/trial_sim.py` (6 s on 4 cores).
"""

from __future__ import annotations

import argparse
import random
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import balance_growth
import pacing_sim
from balance_sim import exchange, load_rules

from pantheon.engine import trial_fight, trials
from pantheon.engine.state import xp_to_next
from pantheon.engine.tools import apply_tool
from pantheon.world.loader import load_data

BEST = {"Fighter": (45, 41), "Talker": (44, 40), "Smith": (46, 39)}  # No stat twice in a row.
WORST = (36, 37)  # The weakest stats of the three, with no help.
TRIES = 20_000
FIGHTS = 400
LEVEL = 10
PARTS = 4  # The fights of a row are played in this many parts at once.
GOAL = "40 to 60 wins with found gear, in 4 to 8 turns"


def chances(two: tuple[int, int], *more: int) -> list[int]:
    """The three steps: the best stat, the next, the best again, each with what backs it."""
    return [c + m for c, m in zip((two[0], two[1], two[0]), more, strict=True)]


Ends = tuple[float, float, float]


def _turns(first: Ends, kept: Ends, prices: pacing_sim.Prices, earned: dict[float, list[int]]) -> list[int]:
    rng = random.Random(1)

    def earn(share: float) -> int:
        return rng.choice(earned[share])

    return sorted(pacing_sim.face_trial(first, kept, prices, earn, rng)[1] for _ in range(TRIES))


Fought = tuple[str, int]  # How a fight ended, and in how many turns.


def fought(geared: bool, kept: bool, seeds: Sequence[int]) -> list[Fought]:
    """The plain character's Trials taken as fights, from the opening to the end."""
    rules, stat, skill, ends = load_rules(), balance_growth.STAT, balance_growth.SKILL, []
    for seed in seeds:
        sim = balance_growth.ready(rules, LEVEL, seed, geared)
        sim.state.xp, sim.state.trial_kept = xp_to_next(LEVEL), kept
        trials.begin(sim)
        told = apply_tool(sim, "set_trial", trials.filled(sim.state, rules.data))
        assert told.accepted, told.reason
        trials.fight(sim)
        turns = 0
        while (fight := sim.state.fight) is not None:
            hit = {"move": "attack", "stat": stat, "target": "f1"}
            guard = [{"move": "guard", "stat": stat}] if fight.foes[0].intent == "heavy" else []
            exchange(sim, [*guard, {**hit, "skill": skill}, hit])
            turns += 1
        ends.append((next(p["result"] for t, p in sim.events if t == "trial_resolved"), turns))
    return ends


def fight_way(fights: int) -> None:
    print(f"The fight way at Level {LEVEL}, {fights} fights a row (played; the goal: {GOAL}):")
    rows = list(product((False, True), (False, True)))
    parts = [range(n, fights + 1, PARTS) for n in range(1, PARTS + 1)]
    with ProcessPoolExecutor() as pool:
        jobs = [[pool.submit(fought, *row, part) for part in parts] for row in rows]
        for (geared, kept), row in zip(rows, jobs, strict=True):
            ends = [end for job in row for end in job.result()]
            shares = {r: 100 * sum(e == r for e, _ in ends) / len(ends) for r in ("ascend", "setback")}
            what = f"{'found gear' if geared else 'a dagger'}{', the last try counts' if kept else ''}"
            print(
                f"  {what}: pass {shares['ascend']:.1f}, near miss {shares['setback']:.1f}, "
                f"{statistics.fmean(t for _, t in ends):.1f} turns"
            )
    sim = balance_growth.ready(load_rules(), LEVEL, 1, True)
    sim.state.xp = xp_to_next(LEVEL)
    trials.begin(sim)
    apply_tool(sim, "set_trial", trials.filled(sim.state, sim.rules.data))
    said = trial_fight.terms(sim.state, sim.rules)
    print(
        f"  Its card, with found gear: {said.hits} Successes with {said.attack or 'a plain attack'} "
        f"({said.odds.words}), and {said.strikes} plain attacks taken"
    )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--fights", type=int, default=FIGHTS)
    fight_way(parser.parse_args(argv).fights)

    data = load_data(Path(__file__).resolve().parents[1] / "world" / "data")
    rules = data.trial
    backed = {
        "no help": (0, 0, 0),
        "help on two steps": (rules.help, rules.help, 0),
        "help and a rank 1 skill on each": (rules.help + 5,) * 3,
    }

    def told(steps: list[int]) -> str:
        ends = [f"{100 * share:.0f}" for share in pacing_sim.trial_ends(rules, steps)]
        return f"pass {ends[0]}, near miss {ends[1]}, failure {ends[2]}; " + (
            f"with a kept step, pass {100 * pacing_sim.trial_ends(rules, steps, True)[0]:.0f}"
        )

    print("The scene way, in 100 tries (exact):")
    for name, two in BEST.items():
        for how, more in backed.items():
            print(f"  {name}, {how}: {told(chances(two, *more))}")
    print(f"  Weakest stats, no help: {told(chances(WORST, 0, 0, 0))}")

    args, rng = pacing_sim.parse_args([]), random.Random(5)
    lost = rules.xp_percent / 100
    earned = {
        share: [pacing_sim._earn(data, args, rng, round(xp_to_next(10) * share), 1.0) for _ in range(500)]
        for share in (lost, 2 * lost, 1.0)
    }
    earned[0.0] = [0]
    steps = chances(BEST["Talker"], *backed["help on two steps"])
    first, kept = (pacing_sim.trial_ends(rules, steps, k) for k in (False, True))
    print("Turns from a full bar to a pass, the talker with help on two steps (estimate):")
    for name, prices in {
        f"{rules.xp_percent} % of the bar, and a passed step counts (the rule)": (lost, lost, True),
        "the same, nothing counts": (lost, lost, False),
        "twice the price, and a passed step counts": (2 * lost, 2 * lost, True),
        "the whole bar for a near miss, none for a failure": (1.0, 0.0, False),
    }.items():
        turns = _turns(first, kept, pacing_sim.Prices(*prices), earned)
        print(f"  {name}: average {statistics.fmean(turns):.1f}, one in ten over {turns[TRIES * 9 // 10]}")


if __name__ == "__main__":
    main()

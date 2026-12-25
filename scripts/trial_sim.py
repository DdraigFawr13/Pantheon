"""How often a Trial is passed and what losing one costs (MF8.S10a, D-233, `docs/specs/played-trial.md` J9).

The odds are exact: the engine's outcome bands over the d100, `trial.yaml`'s steps, and the chance of a
Routine roll a Tier up on the two best stats of the three playtest characters at Level 10. The turns are an
estimate: `pacing_sim.py`'s play pattern earns the XP back. The fight way comes with MF8.S10b.
Run: `uv run python scripts/trial_sim.py`.
"""

from __future__ import annotations

import random
import statistics
from pathlib import Path

import pacing_sim

from pantheon.engine.state import xp_to_next
from pantheon.world.loader import load_data

BEST = {"Fighter": (45, 41), "Talker": (44, 40), "Smith": (46, 39)}  # No stat twice in a row.
WORST = (36, 37)  # The weakest stats of the three, with no help.
TRIES = 20_000


def chances(two: tuple[int, int], *more: int) -> list[int]:
    """The three steps: the best stat, the next, the best again, each with what backs it."""
    return [c + m for c, m in zip((two[0], two[1], two[0]), more, strict=True)]


Ends = tuple[float, float, float]


def _turns(first: Ends, kept: Ends, prices: pacing_sim.Prices, earned: dict[float, list[int]]) -> list[int]:
    rng = random.Random(1)

    def earn(share: float) -> int:
        return rng.choice(earned[share])

    return sorted(pacing_sim.face_trial(first, kept, prices, earn, rng)[1] for _ in range(TRIES))


def main() -> None:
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

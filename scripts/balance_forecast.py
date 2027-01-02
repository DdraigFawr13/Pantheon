"""How far off the warning before a fight is (MF22.S15, D-323): the game's own guess of the chance to win
(`engine/forecast.py`) beside how often a careful player wins the same fight.

The careful player is a plan that `balance_lone.py` searched for and keeps in its rows file. Each plan is
fought again here, on the rules as they are now, so both sides play the same game. The answer key is ours:
a plan found by search, not a person.
Run: `uv run python scripts/balance_forecast.py --saves <save>.db ... --rows <file>.jsonl --fights 40`.
It is not in CI: 40 fights take a little over a minute.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import balance_danger as danger
import balance_lone as lone
import balance_sim as bench

from pantheon.engine.danger import WARN, ahead

FOUGHT = 60  # Fights a plan plays: its wins are then right to about 6 in 100.
LIKELY = 60  # Plans that won fewer than this are where a warning matters, so most of the sample is theirs.


def one(row: dict[str, Any], path: Path) -> tuple[str, int, int, float]:
    """The fight, the guess, the plan's wins in 100, and how long the guess took."""
    rules = bench.load_rules()
    plan = tuple((name, when) for name, when in row["plan"])
    won = [lone.fight(rules, path, row["level"], row["group"], plan, seed)["wins"] for seed in range(FOUGHT)]
    foes = [
        {"name": f"Foe {n}", "tier": tier, "threat": threat, "person": True}
        for n, (threat, tier) in enumerate(danger.foes_in(row["group"]), 1)
    ]
    known: dict[str, int] = {}
    began = time.perf_counter()
    args = {"foes": foes, "reason": "a test"}
    ahead(lone.fighter(rules, path, row["level"], 1), "start_fight", args, known)
    took = time.perf_counter() - began
    label = f"{row['who']} Level {row['level']} {row['group']}"
    return label, next(iter(known.values())), round(statistics.mean(won)), took


def sample(rows: list[dict[str, Any]], saves: dict[str, Path], fights: int) -> list[dict[str, Any]]:
    """Three hard fights to every easy one."""
    held = [
        r
        for r in rows
        if not r["rare"] and r["who"] in saves and r["level"] in danger.saved(saves[r["who"]])[0]
    ]
    rnd, easy = random.Random(7), fights // 4
    hard = [r for r in held if r["got"]["wins"] < LIKELY]
    rest = [r for r in held if r["got"]["wins"] >= LIKELY]
    return rnd.sample(hard, min(len(hard), fights - easy)) + rnd.sample(rest, min(len(rest), easy))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saves", nargs="+", type=Path, required=True)
    parser.add_argument("--rows", nargs="+", type=Path, required=True)
    parser.add_argument("--fights", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    saves = {p.stem: p for p in args.saves}
    rows = [json.loads(line) for file in args.rows for line in file.read_text(encoding="utf-8").splitlines()]
    picked = sample(rows, saves, args.fights)
    with ProcessPoolExecutor(args.jobs) as pool:
        found = list(pool.map(one, picked, [saves[r["who"]] for r in picked]))
    for label, guess, won, took in sorted(found, key=lambda row: row[2]):
        print(f"{label}: guess {guess}, plan {won}, {took:.1f} s")
    off = [guess - won for _, guess, won, _ in found if won < 80 or guess < 80]
    print(f"{len(off)} in doubt: {statistics.mean(off):+.0f} on average, {statistics.pstdev(off):.0f} spread")
    print(f"within 20 of the plan: {sum(abs(o) <= 20 for o in off)} of {len(off)}")
    for name, low, high in (("under 35", 0, 35), ("35 to 64", 35, 65), ("65 and more", 65, 101)):
        part = [guess < WARN for _, guess, won, _ in found if low <= won < high]
        print(f"plan wins {name}: warned in {sum(part)} of {len(part)}")
    times = [took for *_, took in found]
    print(f"time: {statistics.mean(times):.1f} s on average, {max(times):.1f} s at most")


if __name__ == "__main__":
    main()

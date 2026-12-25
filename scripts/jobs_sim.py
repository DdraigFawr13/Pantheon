"""What repeatable jobs and small rifts add to Tier 1's pace and purse (MF.S4, D-166).

Plays `pacing_sim.py`'s Tier 1 pattern, then the same with a job paid every `--job-every` turns and a small
rift gone through every `--rift-every`. The tables are the real ones (`world/data/jobs.yaml`, `rewards.yaml`);
the pattern, those two numbers included, is an estimate. A job's own work is taken to be the pattern's turns.
`--week-every N` adds a week between adventures every N turns (MF.S10): one turn, one reward of XP, and no
coin, since a week's work pays its bed.
It also says in which session a home and each room are reached, cheapest first (D-176), when half or all of
the coin earned goes to it.
Run: `uv run python scripts/jobs_sim.py`.
"""

from __future__ import annotations

import argparse
import random
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pacing_sim as pacing

from pantheon.engine.loot import gap_xp, threat_xp, tier_scale
from pantheon.engine.small_rifts import CORE_LOOT, FLOOR_LOOT
from pantheon.engine.state import CP_PER_SP, GameState, xp_to_next
from pantheon.engine.turns_up import foes_in, from_level
from pantheon.world.loader import load_data
from pantheon.world.schemas import GameData, JobRules

TURNS_A_SESSION = 10  # About half an hour (D-080's measured 20 to 25 turns an hour).


@dataclass
class Totals:
    turns: int = 0
    run: pacing.Run = field(default_factory=pacing.Run)
    ranks: Counter[str] = field(default_factory=Counter)
    rifts: int = 0
    weeks: int = 0
    finds: Counter[str] = field(default_factory=Counter)
    earned: list[tuple[int, int]] = field(default_factory=list)  # Turn, and the copper earned by then.


UP_AS = {"minion": "standard", "standard": "elite", "elite": "elite"}


def job(data: GameData, rules: JobRules, rng: random.Random, totals: Totals) -> int:
    """The coin and XP of one job off a Tier 1 board."""
    state = GameState()
    state.level = 5
    rank = rules.rank(rng.choice(rng.choice(rules.slots[1])))
    totals.ranks[rank.id] += 1
    totals.run.coin_cp += round(rng.randint(*rank.coin_cp) * tier_scale(rank.tier, data))
    return gap_xp(state, data, rank.xp, rank.tier)


def rift(
    data: GameData,
    rules: JobRules,
    pattern: argparse.Namespace,
    rng: random.Random,
    totals: Totals,
    level: int,
) -> int:
    """One small rift, floor by floor, till it closes or a fight is lost. Returns the XP. A foe one Tier up
    takes as long as the next threat above it (an estimate: S5a's fights were a little longer)."""
    terms, xp = rules.rifts, 0
    totals.rifts += 1
    hard = rng.randint(1, 100) <= terms.hard_percent
    count, fights = rng.randint(*terms.floors), from_level(terms.fights, level)
    state = GameState(level=level)
    for n in range(1, count + 1):
        last = fights.hard_guardian if hard else fights.guardian
        [(threat, tier, many)] = foes_in(last if n == count else rng.choice(fights.floors), 1)
        foes, slow = [threat] * many, UP_AS[threat] if tier > 1 else threat
        totals.turns += 1 + pacing._fight_length(data, [slow] * many, pattern, rng)
        if rng.random() >= pattern.win:
            return xp
        xp += many * threat_xp(state, data, threat, tier) + data.rewards.xp[terms.floor_xp]
        for foe in foes:
            pacing._loot(data, f"foe:{foe}", totals.run, rng, totals.turns)
        pacing._loot(data, FLOOR_LOOT, totals.run, rng, totals.turns)
    totals.turns += 1
    pacing._loot(data, CORE_LOOT, totals.run, rng, totals.turns)
    odds, roll = terms.finds[rules.rank_of(1, hard).id], rng.randint(1, 100)
    if roll <= odds.very_rare + odds.rare:
        totals.finds["very rare" if roll <= odds.very_rare else "rare"] += 1
    return xp + data.rewards.xp[data.rewards.core_xp["small"]]


def play(data: GameData, args: argparse.Namespace, pattern: argparse.Namespace, rng: random.Random) -> Totals:
    assert data.jobs is not None
    totals, level, xp = Totals(), 1, 0
    threats, mix = ("minion", "standard", "elite"), (pattern.minion, pattern.standard, pattern.elite)
    next_job, next_rift, last_week = args.job_every, args.rift_every, 0
    while level < 10 or xp < xp_to_next(10):
        if args.rift_every and (args.only_rifts or totals.turns >= next_rift):
            next_rift = totals.turns + args.rift_every
            xp += rift(data, data.jobs, pattern, rng, totals, level)
        else:
            totals.turns += 1
            if rng.random() < pattern.fight_start:
                foes = [rng.choices(threats, mix)[0] for _ in range(rng.randint(1, pattern.max_foes))]
                totals.turns += pacing._fight_length(data, foes, pattern, rng) - 1
                if rng.random() < pattern.win:
                    xp += sum(data.rewards.foe_xp[f] for f in foes)
                    for foe in foes:
                        pacing._loot(data, f"foe:{foe}", totals.run, rng, totals.turns)
            else:
                xp += pacing._story_xp(data, pattern, rng)
                if rng.random() < pattern.cache:
                    pacing._loot(data, "cache", totals.run, rng, totals.turns)
        if args.job_every and totals.turns >= next_job:
            next_job = totals.turns + args.job_every
            xp += job(data, data.jobs, rng, totals)
        if args.week_every and totals.turns - last_week >= args.week_every:
            assert data.weeks is not None
            totals.turns += 1
            last_week = totals.turns
            totals.weeks += 1
            xp += data.rewards.xp[data.weeks.xp]
        totals.earned.append((totals.turns, totals.run.coin_cp))
        while level < 10 and xp >= xp_to_next(level):
            xp -= xp_to_next(level)
            level += 1
    return totals


def report(label: str, runs: list[Totals]) -> str:
    def mid(values: list[float]) -> float:
        return statistics.median(values)

    finds = sum((r.finds for r in runs), Counter[str]())
    coin = mid([r.run.coin_cp / 100 / (r.turns / TURNS_A_SESSION) for r in runs])
    fragments = statistics.mean(sum(r.run.fragments.values()) for r in runs)
    return (
        f"{label:34} Level 10 done at turn {mid([r.turns for r in runs]):4.0f}; coin {coin:5.1f} sp a session"
        f"; jobs {mid([r.ranks.total() for r in runs]):3.0f}; rifts {mid([r.rifts for r in runs]):3.0f}; "
        f"weeks {mid([r.weeks for r in runs]):2.0f}; "
        f"fragments {fragments:4.1f}; rare finds a run {finds['rare'] / len(runs):.2f}, "
        f"very rare {finds['very rare'] / len(runs):.2f}"
    )


def report_home(data: GameData, runs: list[Totals], share: float) -> str:
    """The median session each step of a Cinder Ford home is paid for, among runs that get there in Tier 1."""
    assert data.home is not None
    start, total, steps = data.origins.start_coin_silver * CP_PER_SP, 0, []
    for cost in [data.home.place_cp, *sorted(r.cost_cp for r in data.home.rooms)]:
        total += cost
        paid = [next((t for t, cp in r.earned if start + cp * share >= total), None) for r in runs]
        there = [t / TURNS_A_SESSION for t in paid if t is not None]
        reached = (
            f"{statistics.median(there):.1f} ({len(there) / len(runs):.0%})" if there else "not in Tier 1"
        )
        steps.append(reached)
    return f"  home, {share:.0%} of coin: place {steps[0]}; rooms {', '.join(steps[1:])}"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--job-every", type=int, default=20, help="turns between paid jobs")
    parser.add_argument("--rift-every", type=int, default=60, help="turns between small rifts")
    parser.add_argument("--week-every", type=int, default=0, help="turns between weeks; 0 takes none")
    parser.add_argument(
        "--only-rifts", action="store_true", help="nothing but small rifts, one after another"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    data = load_data(Path(__file__).resolve().parents[1] / "world" / "data")
    pattern = pacing.parse_args([])
    cases = {
        "without jobs or small rifts": {"job_every": 0, "rift_every": 0, "only_rifts": False},
        "jobs only": {"rift_every": 0, "only_rifts": False},
        "jobs and small rifts": {"only_rifts": False},
        "nothing but small rifts": {"job_every": 0, "only_rifts": True},
    }
    for label, change in cases.items():
        case = argparse.Namespace(**{**vars(args), **change})
        rng = random.Random(args.seed)
        runs = [play(data, case, pattern, rng) for _ in range(args.runs)]
        print(report(label, runs))
        for share in (0.5, 1.0):
            print(report_home(data, runs, share))


if __name__ == "__main__":
    main()

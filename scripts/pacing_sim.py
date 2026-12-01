"""Pacing check for the reward tables (M1e, D-014, D-047): how long Tier 1 takes in typical play.

Reads the real tables (`world/data/rewards.yaml`, the canon XP curve) and plays many simulated Tier 1 runs.
The play pattern is an estimate, not a measurement; every input is a flag, so the owner's playtests can
replace it. It stops when XP fills at Level 10, so its hours run to the Tier 2 Trial and leave out
Trial retries (a Setback loses the level's XP, D-037). Later tiers are not simulated; their 1.5x growth comes
from the reward formula alone. It also estimates when a god first offers its Oath (D-059,
`docs/specs/oaths.md` A1): witnessed deeds for the god the player courts raise Standing
until a deed at the notice line. Deeds use their own random stream, so the XP numbers match runs made
before the Oath estimate.
Run: `uv run python scripts/pacing_sim.py`.
"""

from __future__ import annotations

import argparse
import random
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pantheon.engine.loot import LEVELS_PER_TIER
from pantheon.engine.state import xp_to_next
from pantheon.world.loader import load_data
from pantheon.world.schemas import GameData

TIER_ONE_LEVELS = LEVELS_PER_TIER
FIGHT_CAP = 12  # A fight this long ends in flight.


@dataclass
class Run:
    turns_to_gate: int = 0
    level_turns: list[int] = field(default_factory=list)
    coin_cp: int = 0
    items: int = 0
    fragments: Counter[str] = field(default_factory=Counter)
    fight_turns: list[int] = field(default_factory=list)
    first_shard_turn: int | None = None
    first_oath_turn: int | None = None


def play(
    data: GameData, args: argparse.Namespace, rng: random.Random, deeds: random.Random | None = None
) -> Run:
    run, level, xp, turn, standing = Run(), 1, 0, 0, 0
    deeds = deeds or random.Random(args.seed + 1)
    threats = ("minion", "standard", "elite")
    mix = (args.minion, args.standard, args.elite)
    while turn < 5000:
        turn += 1
        gained = 0
        if rng.random() < args.fight_start:
            foes = [rng.choices(threats, mix)[0] for _ in range(rng.randint(1, args.max_foes))]
            exchanges = _fight_length(data, foes, args, rng)
            run.fight_turns.append(exchanges)
            turn += exchanges - 1  # One exchange per turn (D-039).
            if rng.random() < args.win:
                gained += sum(data.rewards.foe_xp[t] for t in foes)
                for threat in foes:
                    _loot(data, f"foe:{threat}", run, rng, turn)
        else:
            roll = rng.random()
            if roll < args.milestone:
                gained += data.rewards.xp["milestone"]
            elif roll < args.milestone + args.major:
                gained += data.rewards.xp["major"]
            elif roll < args.milestone + args.major + args.minor:
                gained += data.rewards.xp["minor"]
            if rng.random() < args.cache:
                _loot(data, "cache", run, rng, turn)
            if run.first_oath_turn is None and deeds.random() < args.deed:
                standing += data.rewards.standing["grave" if deeds.random() < args.grave else "notable"]
                if standing >= data.rewards.oath.notice_standing:  # A witnessed deed at the line: notice.
                    run.first_oath_turn = turn
        xp += gained
        while level < TIER_ONE_LEVELS and xp >= xp_to_next(level):
            xp -= xp_to_next(level)
            level += 1
            run.level_turns.append(turn)
        if level == TIER_ONE_LEVELS and xp >= xp_to_next(level):
            run.turns_to_gate = turn
            return run
    raise SystemExit("a run never reached the Trial; the tables pay too little")


def _loot(data: GameData, name: str, run: Run, rng: random.Random, turn: int) -> None:
    table = data.rewards.loot[name]
    for _ in range(table.rolls):
        entry = rng.choices(table.entries, [e.weight for e in table.entries])[0]
        if entry.coin_cp:
            run.coin_cp += rng.randint(*entry.coin_cp)
        elif entry.item:
            run.items += 1
        else:
            # Loot draws a fragment's affinity from the basic fifteen unless the narrator names the place's;
            # fusing needs three of one affinity (design audit 2026-11-06 F8).
            affinity = rng.choice(data.affinities.basic)
            run.fragments[affinity] += 1
            if run.fragments[affinity] == 3 and run.first_shard_turn is None:
                run.first_shard_turn = turn


def _fight_length(data: GameData, foes: list[str], args: argparse.Namespace, rng: random.Random) -> int:
    """Exchanges until every foe has taken its hits, from the check odds and the guard intent (F9).

    Magic S3 (D-078): a share of attacks use an elemental skill. A clean one may meet a weak (+1) or resistant
    (-1, never below 1) foe; a Flame one burns for 1 more hit at the exchange's end; a hold, blinding or
    shaking cancels the target's guard next exchange. Bolt extra targets and Talents are left out (estimate).
    """
    combat = data.combat
    guard_share = sum(i.weight for i in combat.intents if i.guards) / sum(i.weight for i in combat.intents)
    hits_left = [combat.threats[f].hits for f in foes]
    exchanges, unguarded = 0, False
    while hits_left and exchanges < FIGHT_CAP:
        exchanges += 1
        roll = rng.random()
        outcome = "triumph" if roll < args.triumph else "success" if roll < args.check_chance else "failure"
        guarded = rng.random() < guard_share and not unguarded
        hits = max(combat.attack_hits[outcome] - (1 if guarded else 0), 0)
        unguarded = False
        if hits and rng.random() < args.skill_share:
            element = rng.random()
            hits = (
                hits + 1
                if element < args.weak
                else max(1, hits - 1)
                if element < args.weak + args.resists
                else hits
            )
            kind = rng.random()
            if outcome != "failure" and kind < args.burning:
                hits += 1  # Burning: 1 hit at the exchange's end.
            elif outcome != "failure" and kind < args.burning + args.holding:
                unguarded = True  # Held, blinded or shaken through the foe's next action.
        hits_left[0] -= hits
        if hits_left[0] <= 0:
            hits_left.pop(0)
            unguarded = False
    return exchanges


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--turns-per-hour", type=float, default=20, help="estimate: about 3 minutes a turn")
    parser.add_argument("--session-minutes", type=float, default=30)
    parser.add_argument("--fight-start", type=float, default=0.15, help="free turns that start a fight")
    parser.add_argument(
        "--check-chance", type=float, default=0.57, help="attack success or better (the M1 fight check)"
    )
    parser.add_argument("--triumph", type=float, default=0.1, help="share of attacks that triumph")
    parser.add_argument("--max-foes", type=int, default=3)
    parser.add_argument(
        "--skill-share",
        type=float,
        default=0.5,
        help="estimate: attacks made with an elemental skill (magic S3)",
    )
    parser.add_argument("--weak", type=float, default=0.15, help="estimate: of those, foes weak to it")
    parser.add_argument("--resists", type=float, default=0.15, help="estimate: of those, foes that resist it")
    parser.add_argument("--burning", type=float, default=0.2, help="estimate: of those, Flame hits")
    parser.add_argument(
        "--holding", type=float, default=0.4, help="estimate: of those, hits that hold, blind or shake"
    )
    parser.add_argument("--minion", type=float, default=0.4)
    parser.add_argument("--standard", type=float, default=0.45)
    parser.add_argument("--elite", type=float, default=0.15)
    parser.add_argument("--win", type=float, default=0.85)
    parser.add_argument("--minor", type=float, default=0.45, help="share of other turns that earn minor XP")
    parser.add_argument("--major", type=float, default=0.15)
    parser.add_argument("--milestone", type=float, default=0.03)
    parser.add_argument("--cache", type=float, default=0.08, help="share of other turns that find a cache")
    parser.add_argument(
        "--deed",
        type=float,
        default=0.08,
        help="estimate: other turns with a witnessed deed for the courted god",
    )
    parser.add_argument(
        "--grave", type=float, default=0.15, help="estimate: share of those deeds that are grave"
    )
    parser.add_argument(
        "--days-per-turn", type=float, default=0.5, help="estimate: in-world days a turn covers"
    )
    return parser.parse_args(argv)


def oath_days(runs: list[Run], days_per_turn: float) -> tuple[float, float, float]:
    """Median days to the first Oath offer (runs with none count as never), median days to the Tier 2 Trial,
    and the share of runs offered an Oath before the Trial."""
    gate = statistics.median(r.turns_to_gate for r in runs) * days_per_turn
    firsts = sorted(r.first_oath_turn if r.first_oath_turn is not None else 10**9 for r in runs)
    first = statistics.median(firsts) * days_per_turn
    share = sum(r.first_oath_turn is not None for r in runs) / len(runs)
    return first, gate, share


def main() -> None:
    args = parse_args()

    data = load_data(Path(__file__).resolve().parents[1] / "world" / "data")
    rng = random.Random(args.seed)
    runs = [play(data, args, rng) for _ in range(args.runs)]
    hours = sorted(r.turns_to_gate / args.turns_per_hour for r in runs)
    per_session = args.turns_per_hour * args.session_minutes / 60

    def at(q: float) -> float:
        return hours[int(q * (len(hours) - 1))]

    pace = f"{args.turns_per_hour:g} turns an hour"
    print(f"Simulated {args.runs} Tier 1 runs; the play pattern and {pace} are estimates.")
    spread = f"middle half {at(0.25):.1f} to {at(0.75):.1f}"
    print(f"Hours to the Tier 2 Trial, excluding Trial retries: median {at(0.5):.1f}, {spread}.")
    for level in range(2, TIER_ONE_LEVELS + 1):
        turns = statistics.median(r.level_turns[level - 2] for r in runs)
        print(f"  Level {level}: median turn {turns:.0f} (session {turns / per_session + 1:.1f})")
    sessions = statistics.median(r.turns_to_gate for r in runs) / per_session
    coin = statistics.median(r.coin_cp for r in runs) / sessions
    items = statistics.median(r.items for r in runs) / sessions
    session = f"{args.session_minutes:g}-minute session"
    print(f"Per {session}: about {coin / 12:.0f} sp of loot coin, {items:.1f} items.")
    fights = [n for r in runs for n in r.fight_turns]
    print(f"Fight length: median {statistics.median(fights):.0f} exchanges, {_share(fights, 4):.0%} over 4.")
    plain = parse_args(["--skill-share", "0"])
    before = [_fight_length(data, f, plain, rng) for f in _fight_sets(rng, plain, 2000)]
    print(
        f"  Without elemental skills: median {statistics.median(before):.0f}, "
        f"{_share(before, 4):.0%} over 4; mean {statistics.mean(before):.2f} "
        f"against {statistics.mean(fights):.2f} (magic S3)."
    )
    firsts = [r.first_shard_turn for r in runs if r.first_shard_turn]
    if firsts:
        first = statistics.median(firsts) / per_session + 1
        print(f"First fusable shard (3 fragments of one affinity): median session {first:.1f}.")
    oath, gate, share = oath_days(runs, args.days_per_turn)
    print(f"Days to first Oath offer: median {oath:.0f}; days to Tier 2: median {gate:.0f}.")
    pace = f"{args.days_per_turn:g} in-world days a turn"
    print(f"  ({pace} is an estimate.) {share:.0%} of runs are offered an Oath in Tier 1.")


def _fight_sets(rng: random.Random, args: argparse.Namespace, count: int) -> list[list[str]]:
    threats, mix = ("minion", "standard", "elite"), (args.minion, args.standard, args.elite)
    return [
        [rng.choices(threats, mix)[0] for _ in range(rng.randint(1, args.max_foes))] for _ in range(count)
    ]


def _share(values: list[int], above: int) -> float:
    return sum(v > above for v in values) / len(values)


if __name__ == "__main__":
    main()

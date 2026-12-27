"""What two rules for play outside fights would do, measured on real saves (MF14.S2a, D-242): a bonus for a
plan on something already easy, and spells that cost their mana outside fights.

It replays each save's own events and dice. Odds are worked out as the rules stand today, so a save from
before D-239 gets that rule's edge for a high stat. Trials, jobs, vows and grudges are left out of the plan's
part, since their difficulty is fixed and they take no plan, and so is a Routine thing below the character's
Tier, which can't fail (D-239).
A spell used with no roll leaves no event, so those are given by hand, from reading the turns: `--unrolled
<save>:<turn>:<skill id>`.
Run: `uv run python scripts/outside_play.py <save>.db ... --unrolled ...`. It takes seconds and plays nothing.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pantheon.engine import prices
from pantheon.engine.checks import Outcome, outcome_for, outside_edge, shown_chance, stat_edge
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.tools import skill_data
from pantheon.engine.traits import skill_cost
from pantheon.world.loader import load_data
from pantheon.world.schemas import GameData

HIGH_STATS_COUNT = (2026, 12, 166)  # The rules version that brought D-239.
OWN_TERMS = ("trial_", "job_progressed", "vow_", "grudge_")  # Events of a check that takes no plan.
USUAL_COST = 10  # What most Common spells cost, for the player who casts at every roll.
CLEAN = (Outcome.SUCCESS, Outcome.TRIUMPH)
Bonus = Callable[[int], int]
Event = tuple[int, str, dict[str, Any]]  # Its turn, type and payload.


def up_to(bonus: int, most: int = 999) -> Bonus:
    """The chance with a plan's bonus, which never lifts it past `most` and never lowers it."""
    return lambda chance: max(chance, min(chance + bonus, most))


RULES: dict[str, Bonus] = {
    "none, as now": up_to(0),
    "5": up_to(5),
    "10": up_to(10),
    "10, not past 80": up_to(10, 80),
    "10, not past 85": up_to(10, 85),
    "15": up_to(15),
}


@dataclass(frozen=True)
class Roll:
    save: str
    turn: int
    level: int
    chance: int  # As the rules stand today.
    die: int
    routine: bool
    planned: bool
    best_stat: bool
    seen: bool  # The scene had already shown the recorded number.


@dataclass
class Mana:
    """One save's bar under one way of charging."""

    casts: int = 0  # Uses outside fights that the way charges for and the save did not.
    lowest: float = 1.0  # The least left, as a share of the bar.
    lowest_at: tuple[int, int, int] = (0, 0, 0)  # Turn, mana left, whole bar.
    short: list[int] = field(default_factory=list)  # Turns where a spell cost more than was left.
    into_fights: list[float] = field(default_factory=list)  # The share of the bar each fight began with.
    refills: int = 0
    longest: int = 0  # Most uses charged between two full bars.


def events_of(path: Path) -> tuple[tuple[int, ...], list[Event]]:
    """The save's rules version and its events. A save with more than one timeline is refused."""
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        lines = conn.execute("SELECT rules_version FROM timeline").fetchall()
        if len(lines) != 1:
            raise SystemExit(f"{path} has {len(lines)} timelines; this reads a save with one")
        rows = conn.execute("SELECT turn, type, payload_json FROM event ORDER BY seq").fetchall()
    return tuple(int(n) for n in lines[0][0].split(".")), [(t, k, json.loads(p)) for t, k, p in rows]


def misread(data: GameData, events: Sequence[Event]) -> list[str]:
    """Where today's rules don't give what the save wrote down: a roll's outcome, or the mana that came back.
    None means that the odds and the bar below can be trusted."""
    state, found = GameState(), []
    for turn, kind, p in events:
        rolled = kind == "check_resolved" and p["roll"] is not None and state.fight is None
        if rolled and outcome_for(p["chance"], p["roll"]) != p["outcome"]:
            found.append(f"turn {turn}: {p['chance']} and {p['roll']} gave {p['outcome']}")
        if _regen_missed(state, data, kind, p):
            found.append(f"turn {turn}: more mana came back than written")
        apply_event(state, kind, p)
    return found


def rolls_of(
    save: str, version: tuple[int, ...], events: Sequence[Event], start: GameState | None = None
) -> list[Roll]:
    """The rolls outside fights that a plan could help, with today's odds."""
    own = {t for t, k, _ in events if k.startswith(OWN_TERMS)}
    shown = {t: {n for _, n in p["seen"]} for t, k, p in events if k == "odds_shown" and "seen" in p}
    state, found = start or GameState(), []
    for turn, kind, p in events:
        if kind == "check_resolved" and state.fight is None and p["chance"] is not None and turn not in own:
            chance, stat = p["chance"] - p.get("plan_adds", 0), p["stat_value"]  # Without a plan's bonus.
            if version < HIGH_STATS_COUNT:
                chance += outside_edge(stat, state.tier) - stat_edge(stat, state.tier)
            routine = p["difficulty"] == "routine"
            if not (routine and p["challenge_tier"] < state.tier):
                found.append(
                    Roll(
                        save, turn, state.level, chance, p["roll"], routine, bool(p.get("plan")),
                        stat == max(state.stats.values()), p["chance"] in shown.get(turn - 1, set()),
                    )
                )  # fmt: skip
        apply_event(state, kind, p)
    return found


def mana_of(
    data: GameData,
    events: Sequence[Event],
    unrolled: dict[int, list[str]],
    charge: str,
    start: GameState | None = None,
) -> Mana:
    """Replay a save's mana. `charge` is "no" (as saved), "named" (each spell named in a roll or used with
    none pays its price) or "every" (every roll outside a fight is a spell at the usual price as well)."""
    state, bar = start or GameState(), Mana()
    paid = {(t, p["skill"]) for t, k, p in events if k == "skill_spent"}
    since, last = 0, 0

    def pay(turn: int, cost: int) -> None:
        nonlocal since
        if cost > state.mana:
            bar.short.append(turn)  # Refused, so nothing is spent.
            return
        state.mana_spent += cost
        bar.casts += 1
        since += 1
        bar.longest = max(bar.longest, since)

    def price(skill_id: str) -> int:
        skill = skill_data(state, data, skill_id)
        return skill_cost(state, data, skill) if skill is not None and skill.pool == "mana" else 0

    for turn, kind, p in events:
        if turn != last and charge != "no" and state.fight is None:
            for skill_id in unrolled.get(turn, []):
                if cost := price(skill_id):
                    pay(turn, cost)
        last = turn
        if kind == "check_resolved" and state.fight is None and charge != "no":
            free = p["skill"] is not None and (turn, p["skill"]) not in paid
            cost = price(p["skill"]) if free else 0
            if not cost and charge == "every" and (p["skill"] is None or free):
                cost = USUAL_COST
            if cost:
                pay(turn, cost)
        if kind == "skill_spent" and p["pool"] == "mana" and p["cost"] > state.mana:
            bar.short.append(turn)
        if kind == "fight_started":
            bar.into_fights.append(state.mana / state.max_mana)
        # The save's bar was full, or nearly, and this one is not.
        more = _regen_missed(state, data, kind, p)
        before = state.mana_spent
        apply_event(state, kind, p)
        state.mana_spent = max(0, state.mana_spent - more)
        if before and not state.mana_spent:
            bar.refills += 1
            since = 0
        if state.max_mana and state.mana / state.max_mana < bar.lowest:
            bar.lowest, bar.lowest_at = state.mana / state.max_mana, (turn, state.mana, state.max_mana)
    return bar


def _regen_missed(state: GameState, data: GameData, kind: str, p: dict[str, Any]) -> int:
    """What an exchange's end or a short rest gives beyond what the save wrote down, which stopped at a full
    bar."""
    if kind == "exchange_ended":
        percent, got = prices.back_percent(state, data, "mana"), p["mana_regen"]
    elif kind == "short_rested":
        percent, got = data.rewards.short_rest.mana_percent, p["mana"]
    else:
        return 0
    return int(max(0, min(state.mana_spent, math.ceil(state.max_mana * percent / 100)) - got))


def exact(chances: Iterable[int]) -> dict[Outcome, float]:
    """The share of each outcome over every face of the die, in 100."""
    chances = list(chances)
    count = Counter(outcome_for(c, die) for c in chances for die in range(1, 101))
    return {o: count[o] / len(chances) for o in Outcome}


def plan_table(title: str, rolls: Sequence[Roll]) -> list[str]:
    if not rolls:
        return [f"\n**{title}**: no rolls."]
    lines = [
        f"\n**{title}** ({len(rolls)} rolls)\n",
        "| Bonus | Mean odds | Fails | At a cost | Clean | Same dice: failed | Can't fail |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, rule in RULES.items():
        now = [rule(r.chance) for r in rolls]
        share = exact(now)
        failed = sum(outcome_for(c, r.die) is Outcome.FAILURE for c, r in zip(now, rolls, strict=True))
        lines.append(
            f"| {name} | {statistics.mean(map(shown_chance, now)):.1f} | {share[Outcome.FAILURE]:.1f} "
            f"| {share[Outcome.SUCCESS_AT_COST]:.1f} | {sum(share[o] for o in CLEAN):.1f} "
            f"| {failed} | {sum(c >= 90 for c in now)} |"
        )
    return lines


def pace(rolls: Sequence[Roll], events: dict[str, list[Event]]) -> list[str]:
    """An estimate: with the same dice, a roll that turns clean earns what clean ones earned beyond the rest
    at those levels."""
    lines = ["\n| XP, if every roll had a plan (estimate) | " + " | ".join(list(RULES)[1:]) + " |"]
    lines.append("|---" * len(RULES) + "|")
    for save, log in events.items():
        by_turn: dict[int, int] = defaultdict(int)
        total = 0
        for turn, kind, p in log:
            if kind == "xp_gained":
                total += p["amount"]
                by_turn[turn] += 0 if p["kind"] == "foes" else p["amount"]
        mine = [r for r in rolls if r.save == save]
        earned: dict[tuple[int, bool], list[int]] = defaultdict(list)
        for r in mine:
            earned[(r.level - 1) // 4, outcome_for(r.chance, r.die) in CLEAN].append(by_turn[r.turn])

        def more(r: Roll, earned: dict[tuple[int, bool], list[int]] = earned) -> float:
            band = (r.level - 1) // 4
            clean, rest = earned[band, True], earned[band, False]
            return statistics.mean(clean) - statistics.mean(rest) if clean and rest else 0.0

        gains = []
        for rule in list(RULES.values())[1:]:
            turned = [
                r for r in mine
                if r.routine and outcome_for(r.chance, r.die) not in CLEAN
                and outcome_for(rule(r.chance), r.die) in CLEAN
            ]  # fmt: skip
            gains.append(f"{100 * sum(map(more, turned)) / total:+.1f} %")
        lines.append(f"| {save} | " + " | ".join(gains) + " |")
    return lines


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("saves", nargs="+", type=Path)
    parser.add_argument("--unrolled", nargs="*", default=[], metavar="SAVE:TURN:SKILL")
    args = parser.parse_args(argv)
    data = load_data(Path(__file__).resolve().parents[1] / "world" / "data")
    unrolled: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for tag in args.unrolled:
        save, turn, skill_id = tag.split(":")
        unrolled[save][int(turn)].append(skill_id)
    events, rolls = {}, []
    for path in args.saves:
        version, events[path.stem] = events_of(path)
        for line in misread(data, events[path.stem]):
            print(f"{path.stem} is misread, {line}")
        rolls += rolls_of(path.stem, version, events[path.stem])

    print("## The plan's bonus")
    routine = [r for r in rolls if r.routine]
    plans = [r for r in routine if r.planned]
    print(f"\n{len(rolls)} rolls outside fights that a plan could help; {len(routine)} of them Routine.")
    seen = sum(r.seen for r in plans)
    print(f"{len(plans)} Routine rolls had a plan credited; the scene had shown {seen} of those numbers.")
    groups = {
        "Every Routine roll, as if each had a plan": routine,
        "Routine rolls that had a plan credited": plans,
        "Routine, on the best stat, Levels 8 to 11": [r for r in routine if r.best_stat and r.level >= 8],
    }
    for title, group in groups.items():
        print("\n".join(plan_table(title, group)))
    print("\n".join(pace(rolls, events)))
    print("\n| Odds without a plan | " + " | ".join(f"{name}: fails" for name in RULES) + " |")
    print("|---" * (len(RULES) + 1) + "|")
    for chance in (35, 40, 50, 60, 65, 70, 75, 80, 85, 90):
        cells = [
            f"{shown_chance(rule(chance))}: {exact([rule(chance)])[Outcome.FAILURE]:.0f}"
            for rule in RULES.values()
        ]
        print(f"| {chance} | " + " | ".join(cells) + " |")

    print("\n## Mana\n")
    print("| Save | Charge | Uses charged | Most between two full bars | Full again | Least left "
          "| Too dear | Fights begun, mean bar |")  # fmt: skip
    print("|---" * 8 + "|")
    for save, log in events.items():
        for charge in ("no", "named", "every"):
            bar = mana_of(data, log, unrolled[save], charge)
            turn, left, whole = bar.lowest_at
            begun = f"{100 * statistics.mean(bar.into_fights):.0f} %" if bar.into_fights else "none"
            print(f"| {save} | {charge} | {bar.casts} | {bar.longest} | {bar.refills} "
                  f"| {left} of {whole} (turn {turn}) | {len(bar.short)} | {begun} |")  # fmt: skip
    costs: dict[str, Counter[int]] = defaultdict(Counter)
    for skill in data.skills:
        if skill.pool == "mana":
            costs[skill.rarity][skill.cost] += 1
    print("\n| Rarity | What its mana spells cost: how many |\n|---|---|")
    for rarity, count in costs.items():
        print(f"| {rarity} | " + ", ".join(f"{c}: {n}" for c, n in sorted(count.items())) + " |")


if __name__ == "__main__":
    main()

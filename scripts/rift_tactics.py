"""Offline matched encounter probes. Run with PYTHONPATH=. and no campaign loaded."""

from __future__ import annotations

import argparse
import csv
import sys
from typing import Any

import balance_danger as danger
import balance_growth as growth
import balance_kits as kits
import balance_sim as bench
from kit_base import Kit, Move, heavy

from pantheon.engine.combat import guards
from pantheon.engine.commands import allocate_point
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.turns_up import foes_in, from_level
from tests.test_strange_rift_story_d264 import FOE

NAMES = ("Icebreaker", "Arms-breaker", "Field Healer", "Reaper", "Spells in a row", "Things That Stand")
TACTICS = ("baseline", "ward_first", "retarget", "reserve", "combined")


def choices(sim: Simulation, kit: Kit, tactic: str) -> list[Move]:
    """Rank offers from the visible situation. Never inspect future dice."""
    base = bench.choose_move(sim, kit.stat, kit.policy) + bench.choose_move(sim, kit.stat, "id-order")
    if tactic == "skip_mend":
        return [m for m in base if m.get("skill") != "clean_hands"]
    if tactic == "baseline":
        return base
    fight = sim.state.fight
    assert fight
    if tactic == "tier_first" and fight.reachable:
        target = max(fight.reachable, key=lambda foe: (foe.tier, foe.threat == "elite"))
        return [{**m, "target": target.id} if m["move"] == "attack" else m for m in base]
    if tactic in ("retarget", "combined"):
        targets = [f for f in fight.reachable if not guards(sim.rules.data, f)]
        if targets:
            target = min(targets, key=lambda f: (f.hp, f.intent != "heavy"))
            base = [{**m, "target": target.id} if m["move"] == "attack" else m for m in base]
    if tactic in ("ward_first", "combined") and heavy(sim):
        base.sort(key=lambda m: m.get("skill") != "steady_pulse")
    if tactic in ("reserve", "combined"):
        base = [m for m in base if m.get("skill") != "lifesear" or sim.state.mana >= 26]
    return base


def build(rules: Rules, kit: Kit, level: int) -> Simulation:
    sim = kits.build(rules, kit, 1, level)
    while sim.state.free_points:
        allocate_point(sim, kit.stat)
    sim.state.equipped.update(growth.found_by(sim, level))
    assert sim.state.steps == level
    return sim


def composition(table: int, tier: int, change: str) -> list[tuple[str, int]]:
    """Keep creature type fixed. Reverse order separately from changing the second foe."""
    group = foes_in(from_level(FOE.strength, table), tier)
    members = [(a, t) for a, t, n in group for _ in range(n)]
    if change == "as_written":
        return members
    assert table == 8 and tier == 1
    assert members == [("standard", 2), ("elite", 1), ("minion", 1)]
    if change == "drop_minion":
        return members[:2]
    if change == "weaken_second":
        return [members[0], ("standard", 1)]
    if change == "reverse":
        return members[::-1]
    raise ValueError(change)


def probe(
    built: Simulation, kit: Kit, seed: int, tactic: str, table: int, change: str = "as_written"
) -> dict[str, Any]:
    sim = danger.rested(built.rules, built.state, seed)
    members = composition(table, sim.state.tier, change)
    bench._start(
        sim,
        [dict(name=f"Foe {i}", tier=t, threat=a, creature=FOE.creature) for i, (a, t) in enumerate(members)],
    )

    def choose() -> list[Move]:
        return choices(sim, kit, tactic)

    healed = turns = 0
    while sim.state.fight and not sim.state.downed and turns < bench.EXCHANGE_CAP:
        healed += bench.exchange(sim, choose(), choose)["healed"]
        turns += 1
    assert not sim.state.fight or sim.state.downed
    end = [p["result"] for t, p in sim.events if t == "fight_ended"]
    return dict(
        kit=kit.name,
        level=built.state.level,
        table=table,
        change=change,
        seed=seed,
        tactic=tactic,
        won=int(bool(end) and end[-1] in bench.WON),
        turns=turns,
        lost=1 - max(0, sim.state.hp) / sim.state.max_hp,
        healed=healed,
        mana=sim.state.mana,
        blocked=sum(t == "guard_stopped" for t, p in sim.events),
    )


def comparisons(study: str, level: int, name: str) -> list[tuple[int, str, str]]:
    """Profile, experimental change and move policy for one build and level."""
    if study == "targeting":
        return [(8, order, "tier_first") for order in ("as_written", "reverse")]
    if study == "composition":
        rows = []
        for table, change in (
            (8, "as_written"),
            (8, "drop_minion"),
            (8, "weaken_second"),
            (9, "as_written"),
            (8, "reverse"),
        ):
            rows.append((table, change, "baseline"))
            if name == "Field Healer" and change == "as_written":
                rows.append((table, change, "skip_mend"))
        return rows
    if study == "curve":
        return [(n, "as_written", "baseline") for n in (8, 9)]
    tactics = TACTICS if study == "healer" else ("baseline", "combined")
    return [(level, "as_written", tactic) for tactic in tactics]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--study", choices=("healer", "curve", "confirm", "composition", "targeting"), default="healer"
    )
    parser.add_argument("--runs", type=int, default=50)
    parser.add_argument("--first", type=int, default=1)
    args = parser.parse_args()
    rules = bench.load_rules()
    healer_only = args.study in ("healer", "confirm")
    writer = None
    for kit in kits.KITS:
        if kit.name not in NAMES or (healer_only and kit.name != "Field Healer"):
            continue
        for level in range(6, 12) if healer_only else (8, 9, 10):
            built = build(rules, kit, level)
            for table, change, tactic in comparisons(args.study, level, kit.name):
                for seed in range(args.first, args.first + args.runs):
                    row = probe(built, kit, seed, tactic, table, change)
                    if args.study not in ("composition", "targeting"):
                        del row["change"]
                    if writer is None:
                        writer = csv.DictWriter(sys.stdout, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                sys.stdout.flush()


if __name__ == "__main__":
    main()

"""Measure conditional skills on every decision in matched, unstaged fights.

Run with the project interpreter. No campaign data are read. Only bestiary history carries
between encounters. The player starts each fight fresh. Never pool these fixtures as a campaign rate.
"""

from __future__ import annotations

import argparse
import random
from collections import Counter
from copy import deepcopy

import balance_sim as bench
import companion_sim
from lab import plan, play
from lab.hand import character, hand_of, skill_of

from pantheon.engine.state import Creature
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.traits import skill_cost

SPELL = "x_arcanist_counterspell"
SHAPE = "take_its_shape"
REVIVE = "call_them_back"


def eligible(sim: Simulation, skill: str) -> bool:
    fight = sim.state.fight
    assert fight
    if skill == SPELL:
        return any(f.affinity for f in fight.standing)
    if skill == SHAPE:
        return any(c.down or c.settled for c in sim.state.creatures.values())
    ally = fight.ally
    return bool(ally and not ally.hits_left and not ally.raised)


def refusal(sim: Simulation, stat: str, skill: str, overspend: bool = False) -> str:
    # Use the same initial state and dice for all targets. Leave the ongoing fight untouched.
    rules = sim.rules
    try:
        fresh = bench.fresh_copies(sim)
    finally:
        sim.rules = rules
    moves = play.moves_for(sim, stat, skill)
    if skill == SPELL:
        assert sim.state.fight
        moves = [{**moves[0], "target": f.id} for f in sim.state.fight.standing]
    reason = ""
    for move in moves:
        accepted, reason = play.play(fresh(), {**move, "overspend": overspend}, random.Random(1))
        if accepted:
            return ""
    assert reason
    return reason


def run(rules: Rules, skill: str, scenario: str, runs: int) -> Counter[str]:
    hand = hand_of(rules.data, skill)
    policy = plan.start_plan(rules, hand)
    counts: Counter[str] = Counter()
    for seed in range(1, runs + 1):
        history: dict[str, Creature] = {}
        for n, threats in enumerate(play.FIGHTS.values()):
            key = seed * 100 + n
            sim = character(rules, hand, key)
            if skill == REVIVE and scenario != "solo":
                sim = companion_sim._fresh(sim, scenario)
            sim.state.creatures = deepcopy(history)
            foes = []
            for i, t in enumerate(threats):
                magical = scenario == "mixed" and i == len(threats) - 1
                creature = scenario == "hunting" and n % 2 == 0
                foes.append(
                    {
                        "name": f"Hound {i}" if creature else f"Guard {i}",
                        "tier": max(1, sim.state.tier),
                        "threat": t,
                        "affinity": "flame" if magical else None,
                        "person": not creature,
                        "creature": "hound" if creature else None,
                    }
                )
            bench._start(sim, foes)
            rnd = random.Random(key)
            seen = usable = possible = False
            for _ in range(bench.EXCHANGE_CAP):
                if play.over(sim):
                    break
                met = eligible(sim, skill)
                reason = refusal(sim, hand.stat, skill)
                allowed = not reason
                if met and reason:
                    # The first refusal can hide an overspend ceiling. Probe on a disposable copy only.
                    risk = refusal(sim, hand.stat, skill, overspend=True)
                    possible |= not risk
                    counts["blocked: " + risk if risk else "overspend only"] += 1
                assert not allowed or met, (skill, scenario, key)
                counts["moves"] += 1
                counts["met"] += met
                counts["legal"] += allowed
                seen |= met
                usable |= allowed
                plan.step(sim, hand.stat, policy, rnd)
            counts["fights"] += 1
            counts["seen"] += seen
            counts["usable"] += usable
            counts["any payment"] += possible or usable
            counts["capped"] += not play.over(sim)
            history = sim.state.creatures
    return counts


def rescue_comparison(rules: Rules, style: str, runs: int) -> Counter[str]:
    """Matched teams and seeds. Both plans try a legal rescue first. Neither overspends."""
    counts: Counter[str] = Counter()
    hand = hand_of(rules.data, REVIVE)
    policy = plan.start_plan(rules, hand)
    for seed in range(1, runs + 1):
        for n, threats in enumerate(play.FIGHTS.values()):
            key = seed * 100 + n
            start = companion_sim._fresh(character(rules, hand, key), style)
            play.start(start, threats)
            fresh = bench.fresh_copies(start)
            winners = []
            for mode in ("ordinary", "reserve"):
                sim, rnd = fresh(), random.Random(key)
                attempted = False
                for _ in range(bench.EXCHANGE_CAP):
                    if play.over(sim):
                        break
                    fight = sim.state.fight
                    assert fight and fight.ally
                    if not attempted and eligible(sim, REVIVE):
                        move = play.moves_for(sim, hand.stat, REVIVE)[0]
                        if play.play(sim, move, rnd)[0]:
                            counts[mode + " attempts"] += 1
                            attempted = True
                            continue
                    reserve = 0
                    if mode == "reserve" and not attempted and fight.ally.hits_left:
                        reserve = skill_cost(sim.state, rules.data, skill_of(rules.data, REVIVE))
                    for move in plan.moves_of(sim, hand.stat, policy):
                        if move.get("skill") == REVIVE:
                            continue
                        if reserve and move.get("skill"):
                            row = skill_of(rules.data, move["skill"])
                            if (
                                row.pool == "mana"
                                and sim.state.mana - skill_cost(sim.state, rules.data, row) < reserve
                            ):
                                continue
                        if play.play(sim, move, rnd)[0]:
                            break
                    else:
                        raise AssertionError("no move available")
                assert play.over(sim), (key, mode)
                counts[mode + " rescues"] += any(
                    t == "ally_part" and p["part"] == "raise" for t, p in sim.events
                )
                counts[mode + " wins"] += play.won(sim)
                if play.won(sim):
                    winners.append(mode)
            counts["pairs"] += 1
            if len(winners) == 1:
                counts[winners[0] + " alone won"] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--rescue", action="store_true")
    args = parser.parse_args()
    rules = bench.load_rules()
    if args.rescue:
        for style in companion_sim.PEOPLE:
            print(style, dict(rescue_comparison(rules, style, args.runs)), flush=True)
        raise SystemExit
    for skill, groups in [
        (SPELL, ("mundane", "mixed")),
        (SHAPE, ("people", "hunting")),
        (REVIVE, ("solo", "blade", "shield", "mender")),
    ]:
        for scenario in groups:
            print(skill, scenario, dict(run(rules, skill, scenario, args.runs)), flush=True)

"""Matched two-encounter samples with the live engine, using disposable characters."""

from collections import Counter
from statistics import mean

from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from scripts.tabletop_audit import opening
from scripts.tier_playtest import act, journey
from tests.engine.test_rest_skills_regions import call, turn


def cross(sim: Simulation, move: str, name: str) -> tuple[Simulation, str, int]:
    sim = turn(sim)
    foe = dict(name=name, tier=sim.state.tier, threat="standard", person=True)
    call(sim, "start_fight", foes=[foe], reason="The watch blocks the towpath")
    for decision in range(1, 41):
        sim = turn(sim)
        if move == "trained":
            act(sim, True)
        elif move == "flee":
            call(sim, "fight_move", move=move, stat="agility")
        else:
            stat = "presence" if move == "settle" else "vigor"
            call(sim, "fight_move", move=move, stat=stat, target="f1")
        if sim.state.downed:
            return sim, "down", decision
        if sim.state.fight is None:
            return sim, next(p["result"] for t, p in sim.events if t == "fight_ended"), decision
    raise AssertionError("unresolved fight")


def sample(base: Simulation, moves: tuple[str, ...], seeds: int = 25) -> None:
    print("Level", base.state.level, "Tier", base.state.tier, "initial wounds", base.state.wounds, flush=True)
    print(
        "Rest rows give mean second decisions, elapsed minutes, entry wounds, final wounds, "
        "total XP earned, copper change, stamina and mana still spent"
    )
    for move in moves:
        first = []
        for seed in range(1, seeds + 1):
            start = Simulation(base.state, RngStreams.from_seed(seed), base.rules, base.turn + 1)
            sim, result, choices = cross(start, move, "Gatekeeper")
            assert replay([*sim.history, *sim.events], base.state) == sim.state
            first.append((sim, result, choices))
        print(move, Counter(r for _, r, _ in first), mean(n for _, _, n in first), flush=True)
        for rest in ("none", "short_rest", "rest"):
            rows = []
            for before, result, _ in first:
                if result == "down":
                    continue
                # turn() normally shares the live stream. These are alternative histories.
                dice = before.rng.state()
                sim = Simulation(before.state, RngStreams.from_state(dice), before.rules, before.turn + 1)
                sim.history = [*before.history, *before.events]
                if rest != "none":
                    call(sim, "advance_time", span=rest, reason="a pause in a safe place")
                after, ending, count = cross(sim, "trained" if move == "trained" else "attack", "Ferryman")
                assert before.rng.state() == dice
                assert replay([*after.history, *after.events], base.state) == after.state
                rows.append(
                    (
                        ending,
                        count,
                        sim.state.minutes - before.state.minutes,
                        sim.state.wounds,
                        after.state.wounds,
                        sum(p["amount"] for t, p in [*after.history, *after.events] if t == "xp_gained"),
                        after.state.purse_cp - base.state.purse_cp,
                        after.state.stamina_spent,
                        after.state.mana_spent,
                    )
                )
            print(
                rest,
                Counter(r[0] for r in rows),
                [round(mean(col), 2) for col in list(zip(*rows, strict=True))[1:]],
                flush=True,
            )


if __name__ == "__main__":
    sample(opening(), ("attack", "settle", "flee"))
    snapshots: dict[int, Simulation] = {}
    journey(snapshots=snapshots)
    for level in sorted(snapshots):
        sample(snapshots[level], ("attack", "trained"))

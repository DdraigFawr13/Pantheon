"""Compare two exchanges of cover, with and without a net. No live save or NPC damage model."""

from collections import Counter

from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from scripts.tabletop_audit import opening
from tests.engine.test_rest_skills_regions import call, turn


def cover(start: Simulation, seed: int, threats: tuple[str, ...], net: bool, leave: bool) -> Counter[str]:
    sim = Simulation(start.state, RngStreams.from_seed(seed), start.rules, 10)
    foes = [dict(name=f"Watchman {n}", person=True, tier=1, threat=t) for n, t in enumerate(threats)]
    call(sim, "start_fight", foes=foes, reason="Hold the landing while the skiff clears the steps")
    result: Counter[str] = Counter()
    for i in range(2):
        sim = turn(sim)
        assert sim.state.fight and not sim.state.downed
        move = dict(move="guard", stat="intellect")
        if i == 0 and net:
            move["skill"] = "conjure_net"
        if i == 1 and leave:
            move = dict(move="flee", stat="agility")
        outcome = call(sim, "fight_move", **move)
        if "net falls on" in outcome["summary"]:
            result["caught"] += 1
    result["unhurt"] = int(sim.state.hp == start.state.hp)
    result["damage"] = start.state.hp - sim.state.hp
    result["escaped"] = int(any(t == "fight_ended" and p["result"] == "fled" for t, p in sim.events))
    assert replay([*sim.history, *sim.events], start.state) == sim.state
    return result


if __name__ == "__main__":
    start = opening()
    for group in [("standard",), ("standard", "minion"), ("elite",)]:
        for leave in (False, True):
            for net in (False, True):
                total: Counter[str] = Counter()
                for seed in range(1, 51):
                    total.update(cover(start, seed, group, net, leave))
                print(group, "leave" if leave else "stay", "net" if net else "guard", total, flush=True)

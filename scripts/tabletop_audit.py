"""Run .venv/bin/python -m scripts.tabletop_audit for disposable matched encounters."""

from collections import Counter
from statistics import mean

from pantheon.engine import quick
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_terms
from tests.engine.test_affinity_rite import _made
from tests.engine.test_rest_skills_regions import call, turn


def opening() -> Simulation:
    sim = _made(
        9,
        name="Wren",
        people="riftborn",
        origin="road_mender",
        age=18,
        fate="fated",
        rite="twin",
        innate_affinity="conjuring",
        second_affinity="arcane",
    )
    quick.settle(sim)
    assert {"conjure_net", "mana_blade"} <= sim.state.skills.keys()
    assert replay(sim.events) == sim.state
    return sim


def bout(start: Simulation, seed: int, group: str, style: str) -> tuple[str, int, int]:
    sim = Simulation(start.state, RngStreams.from_seed(seed), start.rules, 10)
    foes = [
        dict(name=name, person=True, tier=1, threat=threat)
        for name, threat in zip(("Gatekeeper", "Deputy"), group.split()[0].split("+"), strict=False)
    ]
    call(sim, "start_fight", foes=foes, reason="The gate is barred")
    fallback = 0
    for n in range(1, 41):
        sim = turn(sim)
        fight = sim.state.fight
        assert fight
        target = fight.standing[-1 if group.endswith(" deputy") else 0].id
        args = dict(move="attack", stat="vigor", target=target)
        if style == "settle":
            args.update(move="settle", stat="presence")
        elif style == "blade":
            blade = dict(args, skill="mana_blade", stat="intellect")
            try:
                check_terms(sim.state, sim.rules.data, blade)
            except Rejected as error:
                if "overspend" not in str(error):
                    raise
                fallback += 1
            else:
                args = blade
        elif style == "net" and n == 1:
            args = dict(move="guard", skill="conjure_net", stat="intellect")
        elif style == "flee":
            args = dict(move="flee", stat="agility")
        call(sim, "fight_move", **args)
        if sim.state.downed or not sim.state.fight:
            break
    else:
        raise AssertionError("Unfinished encounter")
    result = next((p["result"] for t, p in sim.events if t == "fight_ended"), "down")
    assert result != "down" or sim.state.downed
    assert replay([*sim.history, *sim.events], start.state) == sim.state
    return result, n, fallback


if __name__ == "__main__":
    start = opening()
    for group in [
        "minion",
        "standard",
        "minion+minion",
        "elite",
        "standard+minion",
        "standard+minion deputy",
    ]:
        for style in ["plain", "settle", "blade", "flee", "net"]:
            rows = [bout(start, k, group, style) for k in range(1, 51)]
            print(
                group,
                style,
                Counter(x[0] for x in rows),
                "first",
                sum(x[1] == 1 for x in rows),
                "mean",
                round(mean(x[1] for x in rows), 2),
                "fallback",
                sum(x[2] > 0 for x in rows),
                flush=True,
            )

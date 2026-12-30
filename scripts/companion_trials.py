"""Run python -m scripts.companion_trials on disposable, matched party fights."""

from statistics import mean
from typing import NamedTuple

from pantheon.engine import companion
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from scripts.tabletop_audit import opening
from tests.engine.test_companion import VALUES
from tests.engine.test_rest_skills_regions import call, turn


class Result(NamedTuple):
    exchanges: int
    wounds: int
    ally_hits: int
    down: bool
    victory: bool


def party(pair: str) -> Simulation:
    """Isolate the style. Hold trust, gear and player sheet constant across the three trials."""
    sim = opening()
    data = sim.rules.data
    assert data.rival
    person = next(n for n in sim.state.npcs if n.id == data.rival.id)
    sim.state.rival_affinities = pair.split("_")
    person.disposition, person.trust = "trusted", 80
    companion.offer(sim, person.name, "blade", **VALUES)
    companion.answer(sim, yes=True)
    return sim


def encounter(start: Simulation, seed: int, order: str, mixed: bool) -> Result:
    sim = Simulation(start.state, RngStreams.from_seed(seed), start.rules, 10)
    foes = [dict(name="Gatekeeper", person=True, tier=1, threat="standard")]
    if mixed:
        foes.append(dict(name="Deputy", person=True, tier=1, threat="minion"))
    call(sim, "start_fight", foes=foes, reason="Keep the gate open")
    companion.order(sim, order)
    for exchanges in range(1, 41):  # noqa: B007 - report the exchange that ended the fight
        sim = turn(sim)
        fight = sim.state.fight
        assert fight is not None
        call(sim, "fight_move", move="attack", stat="vigor", target=fight.standing[0].id)
        if sim.state.downed or sim.state.fight is None:
            break
    else:
        raise AssertionError("Encounter did not resolve")
    events = [*sim.history, *sim.events]
    assert replay(events, start.state) == sim.state
    hits = sum(p["hits"] for t, p in events if t == "companion_hit")
    result = next((p["result"] for t, p in events if t == "fight_ended"), "")
    return Result(exchanges, sim.state.wounds, hits, sim.state.downed, result == "victory")


def main(runs: int = 25) -> None:
    for pair in ("stone_life", "wind_growth", "iron_light"):
        start = party(pair)
        for mixed in (False, True):
            orders = [*companion.style_of(start.rules.data, pair).acts, "combine"]
            for order in orders:
                rows = [encounter(start, seed, order, mixed) for seed in range(1, runs + 1)]
                print(
                    pair,
                    "mixed" if mixed else "single",
                    order,
                    sum(r.victory for r in rows),
                    sum(r.down for r in rows),
                    sum(r.exchanges == 1 for r in rows),
                    round(mean(r.exchanges for r in rows), 2),
                    round(mean(r.wounds for r in rows), 2),
                    round(mean(r.ally_hits for r in rows), 2),
                    flush=True,
                )


if __name__ == "__main__":
    main()

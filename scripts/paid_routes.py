"""Actual board checks and receipts for a disposable Wayfinder. Print only aggregates."""

from collections import Counter
from statistics import mean

from pantheon.engine import jobs
from pantheon.engine.due import mark_due
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.memory.scenes import template
from scripts.campaign_recall import picks
from tests.engine.test_rest_skills_regions import call, make, refused, turn
from tests.engine.test_weeks import settled


def sample(seed: int) -> tuple[str, int, int, int] | None:
    start = settled(make(class_id="wayfinder"))
    sim = Simulation(start.state, RngStreams.from_seed(seed), start.rules, 1)
    mark_due(sim)
    job = next(
        (j for j in jobs.posted(sim.state, sim.rules.data) if j.steps and not (j.place or j.foes or j.rift)),
        None,
    )
    if not job:
        return None
    rows = []

    def capture() -> None:
        rows.extend(dict(type=k, payload=v, turn=sim.turn) for k, v in sim.events)

    before = sim.state.purse_cp
    sim = turn(sim)
    call(sim, "take_bounty", bounty_id=job.id)
    mark_due(sim)
    capture()
    terms = dict(beat_id=job.id, outcome="done", reason="proof at the board")
    sim = turn(sim)
    refused(sim, "record_beat", **terms)
    attempts = 0
    while sim.state.jobs and jobs.needs(sim.state.jobs[0]):
        assert attempts < 20
        call(
            sim,
            "request_check",
            stat="vigor",
            difficulty="hard" if job.hard else "routine",
            challenge_tier=job.tier,
            job=job.id,
        )
        mark_due(sim)
        capture()
        attempts += 1
        sim = turn(sim)
    assert sim.state.purse_cp == before
    proof = template(rows, 2, sim.turn - 1, 150)
    if sim.state.jobs:
        assert "awaiting payment" in proof
        result = call(sim, "record_beat", **terms)
        picks(sim)
        paid = sim.state.purse_cp - before
        xp = result["xp"]
        assert paid == job.pay_cp and xp > 0
        capture()
        summary = template(rows, 2, sim.turn, 150)
        assert "was paid" in summary and "awaiting payment" not in summary
        sim = turn(sim)
    else:
        paid = xp = 0
        assert "failed" in proof
    refused(sim, "record_beat", **terms)
    assert sim.state.purse_cp == before + paid
    assert replay([*sim.history, *sim.events], start.state) == sim.state
    return job.rank, attempts, paid, xp


def main() -> None:
    rows = [row for seed in range(1, 101) if (row := sample(seed)) is not None]
    assert rows
    print("Boards", 100, "eligible", len(rows), "ranks", Counter(r[0] for r in rows))
    print(
        "Paid",
        sum(r[2] > 0 for r in rows),
        "Mean checks, copper and XP per accepted job",
        [round(mean(values), 2) for values in list(zip(*rows, strict=True))[1:]],
    )


if __name__ == "__main__":
    main()

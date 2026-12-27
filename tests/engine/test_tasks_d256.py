"""The Ledger's small tasks (MF18.S8b, D-256 "S8a"): dealt by seeded dice, counted by the engine and
paid at once."""

from typing import Any

import pytest

from pantheon.engine import affinity, tasks, travel
from pantheon.engine.checks import Outcome
from pantheon.engine.progression import pick_skill
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import weave_takers
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _task_problems
from tests.engine.test_affinity_rite import made
from tests.engine.test_jobs import Play, give, prove
from tests.engine.test_magic import HOUND, character, fight, force, move, of  # noqa: F401
from tests.engine.test_magic_outside import PERSUADE_TAM, cast, meet
from tests.engine.test_own import DATA
from tests.engine.test_rest_skills_regions import assert_replays, call, make, turn

assert DATA.ledger_tasks is not None
TABLE = DATA.ledger_tasks


def started(seed: int = 1) -> Simulation:
    """A character whose starting skills are picked."""
    sim = made(seed)
    while sim.state.skill_offers:
        pick_skill(sim, sim.state.skill_offers[0][0])
    return sim


def begun(sim: Simulation | None = None) -> Simulation:
    """The turn after the one that dealt the first three tasks."""
    sim = sim or started()
    tasks.settle(sim)
    assert sim.state.tasks_begun
    return turn(sim)


def holding(*ids: str, sim: Simulation | None = None, pays: str = "silver") -> Simulation:
    """These tasks in hand, in this order."""
    sim = begun(sim)
    for old in list(sim.state.tasks):
        sim.emit("task_done", {"task": old.id, "name": "", "done": 1, "of": 1, "pays": pays, "cp": 0})
    sim.emit("tasks_begun", {"swaps": 1})
    for i in ids:
        sim.emit("task_dealt", {"task": {"id": i, "pays": pays, "turn": 0}, "name": ""})
    return turn(sim)


def count_of(sim: Simulation, task_id: str) -> int:
    return next(t.done for t in sim.state.tasks if t.id == task_id)


def settled(sim: Simulation, story: bool = True) -> list[tuple[str, dict[str, Any]]]:
    before = len(sim.events)
    tasks.settle(sim, story=story)
    return sim.events[before:]


# Dealing.


def test_eng07_d256_the_first_story_turn_deals_three_different_tasks_and_counts_nothing_old() -> None:
    sim = started()
    sim.emit("fight_ended", {"result": "victory"})
    assert settled(sim, story=False) == []  # A choice of the player's before the first scene.
    events = settled(sim)
    assert [t for t, _ in events] == ["tasks_begun", *["task_dealt"] * 3]
    assert len({t.id for t in sim.state.tasks}) == 3 and sim.state.task_swaps == 1
    assert all(t.done == 0 for t in sim.state.tasks)
    assert_replays(sim)


def test_eng05_d256_the_same_seed_deals_the_same_tasks_and_seeds_differ() -> None:
    def dealt(seed: int) -> list[str]:
        sim = started(seed)
        tasks.settle(sim)
        return [t.id for t in sim.state.tasks]

    assert dealt(1) == dealt(1)
    assert len({tuple(dealt(n)) for n in range(1, 7)}) > 1


def test_eng07_d256_no_task_comes_before_the_opening_is_over_or_after_the_end() -> None:
    sim = made(1)
    sim.state.awakened = False
    assert settled(sim) == []
    sim.state.awakened, sim.state.dead = True, True
    assert settled(sim) == []
    sim.state.dead, sim.state.level = False, 0
    assert settled(sim) == []
    sim.state.flags["unwritten_path"] = True
    assert sim.state.unwritten and next(t for t, _ in settled(sim)) == "tasks_begun"


def test_eng07_d256_a_task_is_dealt_only_to_who_can_do_it_and_use_its_pay() -> None:
    fighter = make()  # A class with no spell, and a trade that makes nothing.
    assert not affinity.on(fighter.state)
    fits = [r.id for r in TABLE.rows if tasks._fits(fighter.state, DATA, r)]
    assert fits == ["place", "win", "trick", "study", "job"]
    sim = holding("place", "win", "study", sim=fighter)
    trick = TABLE.row("trick")
    assert trick is not None
    tasks._deal(sim, trick)
    has_mana = any(s.pool == "mana" and s.cost for s in tasks._known(sim.state, DATA))
    assert sim.state.tasks[-1].pays == ("focus_draught" if has_mana else "healing_tonic")
    mage = begun()
    tasks._deal(mage, trick)
    assert mage.state.tasks[-1].pays == "focus_draught"


# What counts.


def test_eng07_d256_wins_count_and_a_flight_does_not() -> None:
    sim = holding("win", "place", "study")
    for result in ("fled", "death", "victory", "settled"):
        sim.emit("fight_ended", {"result": result})
        said = settled(sim)
        sim = turn(sim)
        assert [p["done"] for p in of(said, "task_moved")] == {"victory": [1], "settled": [2]}.get(result, [])


@pytest.mark.parametrize(
    ("outcome", "count"),
    [(Outcome.SUCCESS, 1), (Outcome.TRIUMPH, 1), (Outcome.SUCCESS_AT_COST, 0), (Outcome.FAILURE, 0)],
)
def test_eng07_d256_a_spell_outside_a_fight_counts_when_it_works(
    force: Any,  # noqa: F811
    outcome: Outcome,
    count: int,
) -> None:
    sim = holding("outside", "place", "study", sim=character("quiet_word"))
    meet(sim)
    force(outcome)
    cast(sim, **PERSUADE_TAM)
    settled(sim)
    assert count_of(sim, "outside") == count


def test_eng07_d256_a_reroll_decides_and_a_check_without_a_spell_counts_nothing(force: Any) -> None:  # noqa: F811
    sim = holding("outside", "place", "study", sim=character("quiet_word"))
    meet(sim)
    force(Outcome.SUCCESS)
    call(sim, "request_check", stat="presence", difficulty="routine", challenge_tier=1)
    settled(sim)
    assert count_of(sim, "outside") == 0
    sim = turn(sim)
    cast(sim, **PERSUADE_TAM)
    sim.checks[next(reversed(sim.checks))] = Outcome.FAILURE  # As a reroll left it.
    settled(sim)
    assert count_of(sim, "outside") == 0


def test_eng07_d256_a_new_place_counts_once_and_home_never() -> None:
    sim = holding("place", "win", "study")
    call(sim, "travel_to", place="cinder_ford", reason="home")
    assert settled(sim) == []
    other = next(p.id for p in DATA.regions.places if p.region == sim.state.region and p.id != "cinder_ford")
    for count in (1, 1):
        sim = turn(sim)
        travel.arrive(sim, travel.known_place(sim.state, DATA, other), "the road")
        settled(sim)
        assert count_of(sim, "place") == count
    assert sim.state.been == ["cinder_ford", other]
    assert_replays(sim)


@pytest.mark.parametrize(
    ("task", "event", "counts"),
    [
        ("trick", {"left": True}, 0),
        ("trick", {}, 1),
        ("study", {"how": "fallen"}, 0),
        ("study", {"how": "study"}, 1),
        ("craft", {"made": None}, 0),
        ("craft", {"made": "rope"}, 1),
        ("job", {"job": "j1", "outcome": "failed"}, 0),
        ("job", {"outcome": "done"}, 0),  # A story beat, not a job.
        ("job", {"job": "j1", "outcome": "done"}, 1),
        ("weave", {}, 1),
    ],
)
def test_eng07_d256_each_task_counts_its_own_event_alone(
    task: str, event: dict[str, Any], counts: int
) -> None:
    sim = holding("win")
    row = TABLE.row(task)
    assert row is not None
    assert (
        tasks._counted(sim, row, [(row.counts[0].event, event), ("fight_ended", {"result": "x"})]) == counts
    )


def test_eng07_d256_a_paid_job_reaches_the_count_through_the_real_tools() -> None:
    play = Play()
    play.state.ruleset = "affinity"
    job = give(play, play.board()[0].kind)
    prove(play, job)
    play.do("record_beat", beat_id=job.id, outcome="done", reason="proof shown")
    row = TABLE.row("job")
    assert row is not None and tasks._counted(play.sim, row, play.sim.events) == 1


def test_eng07_d256_a_woven_spell_counts_in_a_fight() -> None:
    assert not tasks.changes(started(1).state, DATA)  # Its spells take no change, so it is never dealt this.
    sim = holding("weave", "win", "place", sim=started(2))
    names = tasks.changes(sim.state, DATA)["Flame"]
    effect = next(e for e in DATA.effects if e.name == names[0])
    skill = weave_takers(sim.state, DATA, effect.id)[0]
    fight(sim, "guard", foes=(HOUND,))
    kind = "attack" if skill.form in ("strike", "bolt", "drain") else "cast"
    move(sim, move=kind, target="f1", skill=skill.id, weave=[effect.id], confirmed=True)
    settled(sim)
    assert count_of(sim, "weave") == 1


# Paying.


def test_eng07_d256_a_done_task_pays_at_once_gives_a_swap_and_leaves_its_place_to_another() -> None:
    sim = holding("win", "place", "study")
    purse = sim.state.purse_cp
    for _ in range(4):
        sim.emit("fight_ended", {"result": "victory"})
    said = settled(sim)
    assert [t for t, _ in said] == ["task_done", "currency_changed", "task_dealt"]
    assert said[0][1]["done"] == 3 and said[0][1]["cp"] == 300 == sim.state.purse_cp - purse
    held = [t.id for t in sim.state.tasks]
    assert held[:2] == ["place", "study"] and len(held) == 3 and "win" not in held
    assert sim.state.task_swaps == 2 and not of(said, "xp_gained")
    lines = ledger_lines(said, DATA)
    assert "[bold]Task done:[/bold] win 3 fights" in lines
    assert_replays(sim)


def test_eng07_d256_an_item_is_paid_as_an_item_and_a_step_has_one_line() -> None:
    sim = holding("win", pays="healing_tonic")
    had = sim.state.inventory.get("healing_tonic", 0)
    sim.emit("fight_ended", {"result": "victory"})
    sim.emit("fight_ended", {"result": "settled"})
    assert "[bold]Task:[/bold] win 3 fights, 2 of 3" in ledger_lines(settled(sim), DATA)
    sim = turn(sim)
    sim.emit("fight_ended", {"result": "victory"})
    settled(sim, story=False)  # A player command counts and pays too.
    assert sim.state.inventory["healing_tonic"] == had + 1


# Swapping.


def test_eng07_d256_a_swap_costs_one_and_loses_the_count() -> None:
    sim = holding("win", "place", "study")
    sim.emit("task_moved", {"task": "win", "name": "", "done": 2, "of": 3})
    tasks.swap(sim, "win")
    held = [t.id for t in sim.state.tasks]
    assert held[1:] == ["place", "study"] and held[0] not in ("win", "place", "study")
    assert sim.state.tasks[0].done == 0 and sim.state.task_swaps == 0
    mark = len(sim.events)
    for wrong, why in (("place", "no swap left"), ("win", "not one of your small tasks")):
        with pytest.raises(Rejected, match=why):
            tasks.swap(sim, wrong)
    assert len(sim.events) == mark
    assert_replays(sim)


def test_eng07_d256_the_last_task_to_go_does_not_come_straight_back() -> None:
    for seed in range(1, 9):
        sim = holding("win", "place", "study", sim=started(seed))
        sim.state.task_swaps = 2
        tasks.swap(sim, "win")
        tasks.swap(sim, "place")
        assert {"win", "place"}.isdisjoint(t.id for t in sim.state.tasks)


# The written list.


def test_wld_d256_the_list_is_sound_and_the_loader_finds_what_is_not() -> None:
    def problems(**row: Any) -> list[str]:
        rows = tuple(r.model_copy(update=row) if r.id == "win" else r for r in TABLE.rows)
        table = TABLE.model_copy(update={"rows": rows})
        return _task_problems(DATA.model_copy(update={"ledger_tasks": table}))

    assert problems() == []
    assert problems(pays=("no_such_item",)) == ["ledger task win: unknown item no_such_item"]
    assert problems(how="{spell}") == ["ledger task win: unknown gap spell"]
    assert problems(id="place") == ["ledger tasks: ids must be unique"]
    count = TABLE.rows[0].counts[0]
    assert "is no field of an event" in problems(counts=(count.model_copy(update={"when": "state.hp"}),))[0]
    assert problems(counts=(count.model_copy(update={"when": "event.("}),))
    few = TABLE.model_copy(update={"rows": tuple(r for r in TABLE.rows if r.needs)})
    assert _task_problems(DATA.model_copy(update={"ledger_tasks": few})) == [
        "ledger tasks: too few fit every character"
    ]

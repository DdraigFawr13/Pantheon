"""MF18.S5 (D-256 "S8a"): on the affinity rules big deeds bring new skills, and levels don't."""

from collections.abc import Iterator
from typing import Any

import pytest

from pantheon.engine import affinity, threads
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import pay_settled
from pantheon.engine.progression import (
    _outside_skills,
    can_decline,
    level_up,
    offer_missed_picks,
    pick_skill,
    start_pool,
)
from pantheon.engine.state import GameState, Job, apply_event
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import ledger_lines, skill_offer_title
from tests.engine.test_affinity_rite import made
from tests.engine.test_bounties import beat, passed_check, take
from tests.engine.test_jobs import Play, give, prove
from tests.engine.test_magic import fight, force, move, of  # noqa: F401
from tests.engine.test_own import DATA, awake
from tests.engine.test_rest_skills_regions import assert_replays, call, make, turn
from tests.engine.test_small_rifts import go_down, opened

SKILLS = {s.id: s for s in DATA.skills}
ELITE = {"name": "Garrow", "tier": 1, "threat": "elite", "person": True}
PLAIN = {"name": "Teague", "tier": 1, "threat": "standard", "person": True}
STRONGER = {"name": "Old Tithe", "tier": 2, "threat": "standard", "person": True}
BOTH = {"name": "Sedge", "tier": 2, "threat": "elite", "person": True}


def settled_start(seed: int = 1) -> Simulation:
    """A character whose starting skills are picked."""
    sim = made(seed)
    while sim.state.skill_offers:
        pick_skill(sim, sim.state.skill_offers[0][0])
    return sim


def deeds(sim: Simulation) -> list[tuple[str, int, int]]:
    return [(p["kind"], p["done"], p["of"]) for p in of(sim.events, "big_deed")]


def fell(sim: Simulation, *foes: dict[str, Any]) -> None:
    """Win a fight against these foes, all down before its last move."""
    fight(sim, *["guard"] * len(foes), foes=foes)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        sim.emit("foe_hit", {"foe": foe.id, "hits": foe.hits_left, "damage": foe.hp})
    call(sim, "end_fight", reason="it is over")


@pytest.fixture(name="play")
def _play() -> Iterator[Play]:
    """A run on the affinity rules that can take jobs and find rifts."""
    run = Play()
    run.sim.state.ruleset = "affinity"
    yield run


# What counts.


@pytest.mark.parametrize(
    ("foe", "count"), [(PLAIN, 0), (ELITE, 1), (STRONGER, 1), (BOTH, 1), (ELITE | {"tier": 0}, 1)]
)
def test_eng07_d256_an_elite_or_a_foe_of_a_higher_tier_counts_once(foe: dict[str, Any], count: int) -> None:
    sim = settled_start()
    fell(sim, foe)
    assert deeds(sim) == [("beaten", 1, 4)] * count and sim.state.big_deeds == count
    assert_replays(sim)


def test_eng07_d256_an_elite_talked_down_counts_at_once_and_only_once(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(settled_start(), "guard", "guard", foes=(ELITE, PLAIN))
    while sim.state.fight is not None and sim.state.fight.foes[0].hp:
        move(sim, move="settle", stat="presence", target="f1")
    assert sim.state.fight is not None and deeds(sim) == [("settled", 1, 4)]
    line = ledger_lines(sim.events, DATA)
    assert "[bold]Big deed:[/bold] you talked down Garrow. 1 of 4 toward a new skill" in line
    while sim.state.fight is not None:
        move(sim, move="settle", stat="presence", target="f2")
    assert len(deeds(sim)) == 1


def test_eng07_d256_a_grudge_with_an_elite_talked_round_counts() -> None:
    sim = settled_start()
    pay_settled(sim, "Garrow", "elite", 1)
    pay_settled(sim, "Teague", "standard", 1)
    assert deeds(sim) == [("settled", 1, 4)]


def test_eng07_d256_a_paid_bounty_counts_and_a_failed_one_does_not() -> None:
    for outcome, count in (("done", 1), ("failed", 0)):
        sim = settled_start()
        assert take(sim).accepted
        sim = turn(sim)
        passed_check(sim)
        sim.checks[next(iter(sim.checks))] = Outcome.SUCCESS
        assert beat(sim, outcome).accepted
        assert deeds(sim) == [("bounty", 1, 4)] * count


@pytest.mark.parametrize(("rank", "count"), [("F", 0), ("D", 1), ("C", 1)])
def test_eng07_d256_a_job_counts_from_rank_d_up(play: Play, rank: str, count: int) -> None:
    job: Job = give(play, _kind(play, rank), rank)
    prove(play, job)
    begun = play.state.big_deeds
    play.do("record_beat", beat_id=job.id, outcome="done", reason="proof shown")
    assert [d[0] for d in deeds(play.sim)] == ["job"] * count and play.state.big_deeds == begun + count


def _kind(play: Play, rank: str) -> str:
    """The kind of the first job of this rank that a board shows: any will do, as each is paid the same."""
    for _ in range(200):
        for job in play.board():
            if job.rank == rank and not job.foes and job.rift is None:
                return job.kind
        play.days(7)
    raise AssertionError(f"no job of rank {rank}")


def test_eng07_d256_each_rift_floor_cleared_counts(play: Play) -> None:
    small = opened(play)
    go_down(play, small)
    events = [e for e in play.log if e[0] == "big_deed" and e[1]["kind"] == "floor"]
    assert len(events) == len(small.rift.floors)


@pytest.mark.parametrize(("turns", "count"), [(19, 0), (20, 1)])
def test_eng07_d256_a_thread_counts_after_twenty_turns_whatever_else_paid(turns: int, count: int) -> None:
    sim = settled_start()
    told = {"description": "a", "due_condition": "soon", "known": "Ann waits at the ferry."}
    hook = call(sim, "register_hook", **told)["hook_id"]
    for _ in range(turns):
        sim = turn(sim)
    sim.emit("xp_gained", {"amount": 5, "kind": "minor", "reason": "a roll"})
    call(sim, "resolve_hook", hook_id=hook, reason="Osk came home")
    threads.settle(sim)
    assert deeds(sim) == [("thread", 1, 4)] * count
    if count:
        assert "you ended a Thread: Ann waits at the ferry. 1 of 4" in ledger_lines(sim.events, DATA)[-1]


def test_eng07_d256_a_class_counts_no_deeds_and_keeps_its_picks_at_levels() -> None:
    sim = make()
    fell(sim, ELITE)
    assert not deeds(sim)
    offers = len(sim.state.skill_offers)
    while sim.state.level < 3:
        level_up(sim)
    assert len(sim.state.skill_offers) == offers + 1
    assert skill_offer_title(sim.state, DATA) == "Your class offers a skill"


# What it pays.


def test_eng07_d256_no_level_brings_a_skill_on_the_affinity_rules() -> None:
    sim = settled_start()
    begun = len(sim.events)
    while sim.state.level < 10:
        level_up(sim)
    assert not of(sim.events[begun:], "skill_offered")


def test_eng07_d256_the_fourth_deed_offers_three_skills_once_the_fight_is_over() -> None:
    sim = settled_start()
    fell(sim, ELITE, ELITE, ELITE)
    assert sim.state.skill_offers == [] and sim.state.big_deeds == 3
    sim = turn(sim)
    fight(sim, "guard", "guard", "guard", foes=(ELITE, ELITE, PLAIN))
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes[:2]:
        sim.emit("foe_hit", {"foe": foe.id, "hits": foe.hits_left, "damage": foe.hp})
    call(sim, "fight_move", move="guard", stat="vigor", target="f3")
    assert sim.state.fight is not None and deeds(sim) == [("beaten", 4, 4), ("beaten", 1, 4)]
    assert sim.state.skill_offers == []  # Not in the middle of a fight.
    call(sim, "end_fight", reason="Teague runs")
    [offer] = sim.state.skill_offers
    assert len(set(offer)) == 3 and sim.state.big_deeds == 1  # The fifth deed counts toward the next.
    assert skill_offer_title(sim.state, DATA) == "Your big deeds earned a new skill"
    assert not can_decline(sim.state)
    pick_skill(sim, offer[1])
    assert sim.state.skills[offer[1]] == 1 and sim.state.skill_offers == sim.state.deed_offers == []
    assert_replays(sim)


def test_eng07_d256_the_three_can_be_learned_and_one_is_for_life_outside_fights() -> None:
    everyday, offered = DATA.everyday_magic(), set()
    for seed in range(1, 9):  # Real starts.
        sim = settled_start(seed)
        for _ in range(6):
            sim.state.big_deeds = 4
            offer_missed_picks(sim)
            [offer] = sim.state.skill_offers
            offered |= set(offer)
            assert len(set(offer)) == 3 and not set(offer) & set(sim.state.skills)
            if everyday & set(offer):  # Only once nothing else for life outside fights is left (D-242).
                assert set(_outside_skills(sim.state, DATA)) <= everyday
            for skill in (SKILLS[s] for s in offer):
                assert skill.rarity == "common" and affinity.learnable(sim.state, DATA, skill)
            pick_skill(sim, offer[-1])
    assert {SKILLS[s].affinity is None for s in offered} == {True, False}  # Weapon skills come too.


def test_eng07_d256_two_offers_never_hold_the_same_skill() -> None:
    sim = made()
    waiting = [list(o) for o in sim.state.skill_offers]
    for _ in range(3):
        sim.state.big_deeds = 4
        offer_missed_picks(sim)
    assert sim.state.skill_offers[: len(waiting)] == waiting  # The start's own picks still come first.
    everything = [s for offer in sim.state.skill_offers for s in offer]
    assert len(sim.state.skill_offers) == len(waiting) + 3 and len(set(everything)) == len(everything)
    pool = start_pool(sim.state, DATA)  # The start's first pick may be any of these.
    with pytest.raises(Rejected, match="not on offer"):
        pick_skill(sim, next(s for s in sim.state.skill_offers[-1] if s not in pool))


# Games in progress.


def from_before(ruleset: str = "affinity") -> Simulation:
    """A game made when levels still brought skills, rebuilt from events that say nothing of deeds."""
    sim = settled_start() if ruleset == "affinity" else make()
    state = GameState()
    for kind, payload in sim.events:
        apply_event(state, kind, {k: v for k, v in payload.items() if k != "deeds"})
    sim.state = state
    return sim


def test_eng10_d256_an_old_game_is_told_once_and_counts_from_then_on() -> None:
    sim = from_before()
    sim.emit("skill_offered", {"level": 3, "options": ["ember_brand"]})  # A level's pick, still open.
    fell(sim, ELITE)
    assert not deeds(sim)  # Not told yet.
    held = dict(sim.state.skills)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    [told] = of(sim.events, "deeds_told")
    assert "Every 4 big deeds do." in told["text"] and "[[" not in told["text"] and "{" not in told["text"]
    assert sim.state.skills == held and sim.state.skill_offers == [["ember_brand"]]
    fell(sim, ELITE)
    assert deeds(sim) == [("beaten", 1, 4)]


def test_eng10_d256_an_old_game_is_told_in_a_fight_too_so_that_it_counts() -> None:
    sim = fight(from_before(), "guard", foes=(ELITE,))
    offer_missed_picks(sim)
    assert sim.state.fight is not None and of(sim.events, "deeds_told")


def test_eng10_d256_a_class_and_a_new_character_are_told_nothing() -> None:
    for sim in (from_before("classes"), settled_start(), awake("cinder_shot")):
        offer_missed_picks(sim)
        assert not of(sim.events, "deeds_told")

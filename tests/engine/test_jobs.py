"""MF.S4 (D-166, ENG-02, ENG-06): repeatable jobs the engine posts, proves and pays."""

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import jobs, small_rifts
from pantheon.engine.checks import Outcome
from pantheon.engine.due import mark_due
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import EventRecord, GameState, Job, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.jobs import steps_for
from tests.conftest import WORLD
from tests.engine.test_story_tools import DATA, next_turn, sworn

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

assert DATA.jobs is not None
JOBS = DATA.jobs


class Play:
    """A run of turns that keeps its events, so a test can replay the whole of it (ENG-06)."""

    def __init__(self, seed: int = 1, data: Any = DATA) -> None:
        first = sworn()
        self.log: list[EventRecord] = list(first.events)
        rng = type(first.rng).from_seed(seed)
        self.sim = Simulation(first.state, rng, replace(first.rules, data=data), 1)
        self.commit()

    @property
    def state(self) -> GameState:
        return self.sim.state

    def commit(self) -> list[EventRecord]:
        mark_due(self.sim)
        events = list(self.sim.events)
        self.log += events
        self.sim = next_turn(self.sim)
        return events

    def do(self, tool: str, **args: Any) -> dict[str, Any]:
        result = apply_tool(self.sim, tool, args)
        assert result.accepted, result.reason
        return result.data

    def refused(self, tool: str, **args: Any) -> str:
        before = len(self.sim.events)
        result = apply_tool(self.sim, tool, args)
        assert not result.accepted and len(self.sim.events) == before
        return result.reason

    def days(self, count: int) -> list[EventRecord]:
        self.do("advance_time", span="days", count=count, reason="the road")
        return self.commit()

    def board(self) -> list[Job]:
        return jobs.posted(self.state, DATA)


def give(play: Play, kind: str, rank: str | None = None) -> Job:
    """Hold a job of this kind, dealt by the engine: boards are posted until one shows it."""
    for _ in range(200):
        for job in play.board():
            if job.kind == kind and rank in (None, job.rank):
                play.do("take_bounty", bounty_id=job.id)
                play.commit()
                return play.state.jobs[-1]
        play.days(JOBS.renew_days)
    raise AssertionError(f"no {kind} job of rank {rank} was dealt")


def job_check(play: Play, job: Job, outcome: Outcome) -> None:
    args = {"stat": "vigor", "difficulty": "hard" if job.hard else "routine", "challenge_tier": job.tier}
    play.do("request_check", **args, job=job.id)
    check_id = next(reversed(play.sim.checks))
    play.sim.checks[check_id] = outcome


def bring_down(play: Play, job: Job, count: int, kind: str | None = None) -> None:
    quarry = DATA.foe_of(kind or job.foe)
    assert quarry is not None
    foe = {"name": quarry.name, "tier": quarry.tier, "threat": quarry.threat, "kind": quarry.id}
    play.do("start_fight", foes=[foe] * count, reason="found them")
    assert play.state.fight is not None
    for f in play.state.fight.foes:
        play.sim.emit("foe_hit", {"foe": f.id, "hits": f.hits_left, "damage": f.hp})
    play.do("end_fight", reason="it is over")
    play.commit()


def prove(play: Play, job: Job) -> None:
    if job.foes:
        for _ in range(job.foes):
            bring_down(play, job, 1)
    if job.place:
        play.do("travel_to", place=job.place, reason="the errand")
        play.commit()
    for _ in job.steps:
        job_check(play, job, Outcome.SUCCESS)
        play.commit()
    if jobs.town_of(play.state, DATA) is None or job.place:
        play.do("travel_to", place="cinder_ford", reason="back")
        play.commit()


@pytest.fixture(name="play")
def _play() -> Iterator[Play]:
    play = Play()
    yield play
    play.commit()
    assert replay(play.log) == play.state  # ENG-06: whatever the test did, the log rebuilds it.


# The board.


def test_eng02_a_town_board_shows_three_ranked_jobs_within_one_tier(play: Play) -> None:
    board = play.board()
    assert len(board) == 3 and len({j.kind for j in board}) == 3
    ranks = [r.id for r in JOBS.ranks]
    assert ranks == ["F", "D", "C", "B", "A", "S"]
    for job in board:
        assert job.rank in ranks and job.tier <= play.state.tier + 1
        assert f"- {job.id}: rank {job.rank}, {job.name}" in due_material(play.state, WORLD)


def test_eng02_the_board_is_new_every_week_and_repeats_nothing_from_the_last(play: Play) -> None:
    for _ in range(40):
        old = {j.template for j in play.board() if j.kind != "rift"}
        posted = play.days(JOBS.renew_days - 1)
        assert not [t for t, _ in posted if t == "board_posted"]
        assert [t for t, _ in play.days(1) if t == "board_posted"]
        new = {j.template for j in play.board() if j.kind != "rift"}
        assert len(play.board()) == 3 and not old & new


def test_eng02_all_five_kinds_and_every_rank_a_tier_allows_come_up(play: Play) -> None:
    seen: set[tuple[str, str]] = set()
    for _ in range(120):
        seen |= {(j.kind, j.rank) for j in play.board()}
        play.days(JOBS.renew_days)
    assert {k for k, _ in seen} == {"hunt", "rift", "find", "road", "puzzle"}
    assert {r for _, r in seen} == {"F", "D", "C", "B"}  # Tier 1: up to one tier above.


def test_eng02_away_from_a_board_there_is_no_work_to_take(play: Play) -> None:
    job = play.board()[0]
    play.do("travel_to", place="rooks_road", reason="off to the road")
    play.commit()
    assert not play.board() and "board" not in due_material(play.state, WORLD)
    assert "no Tallyhouse board here" in play.refused("take_bounty", bounty_id=job.id)
    assert "no Tallyhouse board here" in play.refused("take_bounty", bounty_id="stair_mouth")


def test_eng02_an_inn_inside_a_town_still_reaches_its_board(play: Play) -> None:
    inn = {"name": "The Bent Oar", "region": "ford_reaches", "description": "Low beams and river mud."}
    assert "not a canon place" in play.refused("introduce_location", **inn, within="halewick")
    play.do("introduce_location", **inn, within="cinder_ford")
    play.do("travel_to", place="The Bent Oar", reason="supper")
    play.commit()
    assert jobs.town_of(play.state, DATA) == "cinder_ford" and len(play.board()) == 3


def test_game01_the_same_seed_deals_the_same_work() -> None:
    def run(seed: int) -> list[EventRecord]:
        play = Play(seed)
        for _ in range(10):
            play.days(10)
        return play.log

    assert run(4) == run(4) != run(5)


def test_eng02_jobs_draw_nothing_from_the_dice_other_rules_use() -> None:
    play = Play()
    before = play.sim.rng.state()
    for _ in range(8):
        play.days(10)
    after = play.sim.rng.state()
    changed = {k for k in before if before[k] != after[k]}
    assert "jobs" in changed and not changed & {"checks", "combat", "loot", "opening"}


# Taking one.


def test_nar05_a_taken_job_is_a_thread_with_a_deadline_and_someone_waiting(play: Play) -> None:
    posted = play.board()[0]
    data = play.do("take_bounty", bounty_id=posted.id)
    hook = play.state.hooks[-1]
    assert (hook.job, hook.who, hook.wants) == (posted.id, posted.client, posted.task)
    assert hook.deadline_day == play.state.day + posted.days
    assert f"rank {posted.rank}" in hook.description and data["rank"] == posted.rank
    play.commit()
    assert posted.id not in {j.id for j in play.board()}
    assert posted.client in {w.who for w in left_off(play.state, DATA).waiting}
    assert "Jobs held" in due_material(play.state, WORLD)
    assert "record_beat closes" in play.refused("resolve_hook", hook_id=hook.id, reason="done with it")


def test_eng02_nobody_holds_more_than_two_jobs(play: Play) -> None:
    first, second, third = play.board()
    for job in (first, second):
        play.do("take_bounty", bounty_id=job.id)
        play.commit()
    assert "more than 2" in play.refused("take_bounty", bounty_id=third.id)


# Proof.


def test_eng02_the_narrator_cannot_call_an_unproved_job_done(play: Play) -> None:
    job = give(play, "find")
    play.do("request_check", stat="vigor", difficulty="routine", challenge_tier=0)
    play.sim.checks["c1"] = Outcome.TRIUMPH  # A check that has nothing to do with the job.
    assert "not proved yet" in play.refused("record_beat", beat_id=job.id, outcome="done", reason="trust me")


@pytest.mark.parametrize("kind", ["hunt", "find", "road", "puzzle"])
def test_eng02_each_kind_is_proved_by_play_then_paid_once_at_a_board(play: Play, kind: str) -> None:
    job = give(play, kind)
    prove(play, job)
    assert not jobs.needs(play.state.jobs[-1])
    coin, standing = play.state.purse_cp, play.state.standing.get("tallyhouse", 0)
    data = play.do("record_beat", beat_id=job.id, outcome="done", reason="shown at the board")
    rank = JOBS.rank(job.rank)
    assert play.state.purse_cp - coin == job.pay_cp
    assert play.state.standing["tallyhouse"] - standing == rank.standing
    assert play.sim.xp_this_turn == data["xp"] > 0
    assert play.state.jobs == [] and play.state.hooks[job.hook_id - 1].resolved
    assert f"[bold]Job done:[/bold] {job.name} (rank {job.rank})" in ledger_lines(play.sim.events)
    assert "not a taken" in play.refused("record_beat", beat_id=job.id, outcome="done", reason="again")


def test_eng02_a_proved_job_is_paid_only_at_a_board(play: Play) -> None:
    job = give(play, "find")
    prove(play, job)
    play.do("travel_to", place="rooks_road", reason="wandering")
    assert "paid at a Tallyhouse board" in play.refused(
        "record_beat", beat_id=job.id, outcome="done", reason="here"
    )


def test_eng02_grant_xp_cannot_pay_a_job_twice(play: Play) -> None:
    job = give(play, "find")
    prove(play, job)
    play.do("request_check", stat="vigor", difficulty="routine", challenge_tier=0)
    play.do("record_beat", beat_id=job.id, outcome="done", reason="paid")
    assert "a job was paid this turn" in play.refused("grant_xp", kind="major", reason="the job")


def test_eng02_a_hunt_counts_only_its_own_quarry(play: Play) -> None:
    job = give(play, "hunt")
    bring_down(play, job, 1, kind="silt_crawler")
    assert play.state.jobs[-1].fallen == 0
    bring_down(play, job, 1)
    assert play.state.jobs[-1].fallen == 1


def test_eng02_a_weaker_foe_with_the_quarrys_name_does_not_count(play: Play) -> None:
    job = give(play, "hunt", "C")
    quarry = DATA.foe_of(job.foe)
    assert quarry is not None
    foe = {"name": "a small one", "creature": quarry.name, "tier": 0, "threat": "minion"}
    play.do("start_fight", foes=[foe], reason="a runt")
    play.sim.emit("foe_hit", {"foe": "f1", "hits": 1, "damage": 32})
    play.do("end_fight", reason="over")
    play.commit()
    assert play.state.jobs[-1].fallen == 0


def test_eng02_a_job_check_must_be_as_hard_as_the_job(play: Play) -> None:
    job = give(play, "find", "C")
    easy = {"stat": "vigor", "difficulty": "routine", "challenge_tier": job.tier, "job": job.id}
    low = {"stat": "vigor", "difficulty": "hard", "challenge_tier": job.tier - 1, "job": job.id}
    assert "at least hard" in play.refused("request_check", **easy)
    assert "at least hard" in play.refused("request_check", **low)
    with pytest.raises(ValueError, match="at least hard"):
        check_preview(play.state, DATA, easy)  # The odds and the roll agree (GAME-02).
    assert "not a job" in play.refused("request_check", **{**easy, "job": "job_999"})


def test_eng02_one_job_check_a_turn(play: Play) -> None:
    job = give(play, "puzzle")
    job_check(play, job, Outcome.SUCCESS)
    args = {"stat": "vigor", "difficulty": "hard", "challenge_tier": job.tier, "job": job.id}
    assert "one job check a turn" in play.refused("request_check", **args)


def test_eng02_a_reroll_replaces_the_job_checks_first_result(play: Play) -> None:
    job = give(play, "puzzle")
    job_check(play, job, Outcome.FAILURE)
    play.sim.checks[next(iter(play.sim.checks))] = Outcome.SUCCESS  # As `oaths.reroll` does.
    play.commit()
    assert (play.state.jobs[-1].passed, play.state.jobs[-1].missed) == (1, 0)


def test_eng02_three_failed_checks_lose_the_job(play: Play) -> None:
    job = give(play, "puzzle")
    before = play.state.standing.get("tallyhouse", 0)
    for n in range(JOBS.misses):
        assert play.state.jobs, n
        job_check(play, job, Outcome.FAILURE)
        last = play.commit()
    assert play.state.jobs == [] and play.state.beats[job.id] == "failed"
    assert play.state.standing["tallyhouse"] == before - JOBS.miss_standing
    assert any("Job failed" in line for line in ledger_lines(last))


def test_m2d_a_job_past_its_deadline_lapses(play: Play) -> None:
    job = give(play, "find")
    before = play.state.standing.get("tallyhouse", 0)
    play.days(job.days)
    assert play.state.jobs, "the last day still counts"
    play.days(1)
    assert play.state.beats[job.id] == "lapsed" and not play.state.jobs
    assert play.state.standing["tallyhouse"] == before - JOBS.miss_standing


# Pay.


def test_eng09_coin_xp_and_standing_rise_with_the_rank() -> None:
    from pantheon.engine.loot import gap_xp, tier_scale

    state = sworn().state
    ranks = [r for r in JOBS.ranks if r.tier <= state.tier + 1]
    xp = [gap_xp(state, DATA, r.xp, r.tier) for r in ranks]
    coin = [sum(r.coin_cp) / 2 * tier_scale(r.tier, DATA) for r in JOBS.ranks]
    assert xp == sorted(set(xp)) and coin == sorted(set(coin))
    assert [r.standing for r in JOBS.ranks] == sorted(r.standing for r in JOBS.ranks)
    tier_one = [r.coin_cp for r in JOBS.ranks if r.tier == 1]
    assert min(low for low, _ in tier_one) == 500 and max(high for _, high in tier_one) == 3000


def test_d166_grant_loot_no_longer_pays_a_bounty_nobody_took(play: Play) -> None:
    play.do("request_check", stat="vigor", difficulty="routine", challenge_tier=0)
    play.sim.checks["c1"] = Outcome.SUCCESS
    assert play.refused("grant_loot", source="bounty:the Tallyhouse", reason="pay me")


def test_old_saves_and_worlds_without_jobs_play_as_before() -> None:
    bare = DATA.model_copy(update={"jobs": None, "job_templates": (), "rift_themes": ()})
    sim = sworn()
    sim = Simulation(sim.state, sim.rng, Rules(bare, sim.rules.flag_setters), 1)
    mark_due(sim)
    assert not sim.events and apply_tool(sim, "take_bounty", {"bounty_id": "stair_mouth"}).accepted
    assert GameState.model_validate({}).boards == {}


def test_eng02_an_ordinary_job_ends_on_the_step_that_settles_it(play: Play) -> None:
    for template in (t for t in DATA.job_templates if t.steps):
        for rank in (JOBS.rank(r) for r in template.ranks):
            job = jobs._make(play.sim, JOBS, template, rank.id, "halewick", "Halewick", None)
            assert len(job.steps) == len(set(job.steps)) == steps_for(job.kind, rank.hard, JOBS), job.template
            assert job.steps[-1] == small_rifts.fill(template.steps[-1], {"town": "Halewick"}), job.template


def test_eng02_road_work_leaves_time_for_the_walk_there_and_back(play: Play) -> None:
    for template in (t for t in DATA.job_templates if t.kind == "road"):
        job = jobs._make(play.sim, JOBS, template, template.ranks[0], "saltmere", "Saltmere", None)
        assert job.place is not None
        assert job.days == template.days + 2 * JOBS.roads["southern_coast"][job.place]


def test_place_names_read_right_inside_a_sentence() -> None:
    said = {"town": "The Tallyhouse of Brannock"}
    assert small_rifts.fill("Trouble at {town}.", said) == "Trouble at the Tallyhouse of Brannock."
    assert small_rifts.fill("{town} is quiet.", said) == "The Tallyhouse of Brannock is quiet."

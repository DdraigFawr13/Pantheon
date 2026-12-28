"""MF20.S2 (D-266 (2), ENG-02): a job's step that the story settled counts, a finished job is not lost with
its date, and the job says what is left."""

import json
from typing import Any

import pytest

from pantheon.engine import jobs, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.leftoff import dated, left_off
from pantheon.engine.state import GameState, Job, replay
from pantheon.engine.tools import apply_tool
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import hook_lines, ledger_lines
from tests.engine.test_jobs import DATA, JOBS, Play, give, job_check

SCENE = "The wind dropped. Wren put the bundle into the old man's arms, and he sat down with it."
SHOWN = "put the bundle into the old man's arms"


@pytest.fixture(name="play")
def _play() -> Any:
    play = Play()
    yield play
    play.commit()
    assert replay(play.log) == play.state  # ENG-06.


def tell(play: Play, scene: str = SCENE) -> None:
    play.sim.told = ["An older scene.", scene]


def plain_check(
    play: Play, outcome: Outcome, difficulty: str = "routine", tier: int = 1, **more: Any
) -> None:
    """A check that names no job, as a narrator who forgot would ask for it."""
    args = {"stat": "vigor", "difficulty": difficulty, "challenge_tier": tier, **more}
    play.do("request_check", **args)
    play.sim.checks[next(reversed(play.sim.checks))] = outcome


def settle(play: Play, job: Job, shown: str = SHOWN) -> Any:
    return apply_tool(play.sim, "job_step", {"job": job.id, "shown": shown})


def held(play: Play, job: Job) -> Job:
    found = jobs.held(play.state, job.id)
    assert found is not None
    return found


def one_step_left(play: Play, rank: str = "D") -> Job:
    job = give(play, "find", rank)
    job_check(play, job, Outcome.SUCCESS)
    play.commit()
    return held(play, job)


# The playtest's own case: one roll, then the story ended it with none, and the day passed.


def test_eng02_the_playtests_job_counts_when_the_story_ends_it(play: Play) -> None:
    job = one_step_left(play)
    tell(play)
    done = settle(play, job)
    assert done.accepted, done.reason
    assert not jobs.needs(held(play, job))
    assert any("Job proved" in line for line in ledger_lines(play.sim.events))
    play.commit()
    standing = play.state.standing.get("tallyhouse", 0)
    for _ in range(3):  # Days go by, far past its date.
        play.days(job.days)
    assert held(play, job) and play.state.standing.get("tallyhouse", 0) == standing
    coin = play.state.purse_cp
    play.do("record_beat", beat_id=job.id, outcome="done", reason="shown at the board")
    assert play.state.purse_cp - coin == job.pay_cp and not play.state.jobs


def test_eng02_an_unfinished_job_still_lapses(play: Play) -> None:
    job = one_step_left(play)
    play.days(job.days + 1)
    assert play.state.beats[job.id] == "lapsed"


def test_eng02_a_step_done_on_the_last_day_counts_though_the_night_passes_first(play: Play) -> None:
    job = one_step_left(play)
    play.days(job.deadline_day - play.state.day)
    tell(play)
    play.do("advance_time", span="days", count=1, reason="they slept")  # The narrator's calls in any order.
    assert settle(play, job).accepted
    play.commit()
    assert held(play, job)


def test_eng02_a_road_walked_too_late_proves_nothing(play: Play) -> None:
    job = give(play, "road")
    play.do("advance_time", span="days", count=job.days + 1, reason="dawdled")
    play.do("travel_to", place=job.place, reason="the errand")
    play.commit()
    assert play.state.beats[job.id] == "lapsed"


# What keeps it honest.


def test_eng02_no_job_is_done_without_one_passed_roll(play: Play) -> None:
    job = give(play, "find", "D")
    tell(play)
    refused = settle(play, job)
    assert not refused.accepted and "passed check" in refused.reason
    assert held(play, job).passed == 0


def test_eng02_a_passed_check_that_named_no_job_can_be_its_first_step(play: Play) -> None:
    job = give(play, "find", "D")
    tell(play)
    plain_check(play, Outcome.SUCCESS)
    assert settle(play, job).accepted
    assert (held(play, job).passed, held(play, job).settled) == (1, 0)  # It rolled, so words may end it.


@pytest.mark.parametrize(
    ("outcome", "difficulty", "tier"),
    [(Outcome.FAILURE, "routine", 1), (Outcome.SUCCESS, "routine", 0)],
)
def test_eng02_a_failed_or_easier_check_is_no_first_step(
    play: Play, outcome: Outcome, difficulty: str, tier: int
) -> None:
    job = give(play, "find", "D")
    tell(play)
    plain_check(play, outcome, difficulty, tier)
    assert "passed check" in settle(play, job).reason


def test_eng02_a_check_for_a_hard_job_must_be_hard(play: Play) -> None:
    job = give(play, "find", "C")
    tell(play)
    plain_check(play, Outcome.SUCCESS, "routine", job.tier)
    assert "passed check" in settle(play, job).reason
    plain_check(play, Outcome.SUCCESS, "hard", job.tier)
    assert settle(play, job).accepted


def test_eng02_words_do_not_undo_a_failed_job_check(play: Play) -> None:
    job = one_step_left(play)
    tell(play)
    job_check(play, job, Outcome.FAILURE)
    assert "failed" in settle(play, job).reason
    play.commit()
    assert (held(play, job).passed, held(play, job).missed) == (1, 1)
    tell(play)
    assert settle(play, job).accepted  # Another turn's scene may still end it.


def test_eng02_the_words_stand_in_a_scene_and_are_enough(play: Play) -> None:
    job = one_step_left(play)
    tell(play)
    assert "no scene" in settle(play, job, "put the bundle into the river").reason
    assert "at least 4 words" in settle(play, job, "the bundle").reason
    assert held(play, job).passed == 1


def test_eng02_one_check_and_one_settled_step_fit_in_a_turn(play: Play) -> None:
    job = give(play, "find", "D")
    job_check(play, job, Outcome.SUCCESS)
    tell(play)
    assert settle(play, job).accepted  # The roll found the way, and the same scene brought it home.
    assert (held(play, job).passed, held(play, job).settled) == (2, 1)


def test_eng02_one_settled_step_a_turn_and_none_once_all_are_done(play: Play) -> None:
    job = one_step_left(play, "C")
    tell(play)
    assert settle(play, job).accepted
    assert "limit" in settle(play, job).reason
    play.commit()
    tell(play)
    assert settle(play, job).accepted and not jobs.needs(held(play, job))
    play.commit()
    tell(play)
    assert "no step left" in settle(play, job).reason
    assert "not a job" in apply_tool(play.sim, "job_step", {"job": "job_999", "shown": SHOWN}).reason


def test_eng02_a_roll_for_one_job_does_not_prove_another(play: Play) -> None:
    while len(two := [j for j in play.board() if j.steps]) < 2:
        play.days(JOBS.renew_days)
    for job in two[:2]:
        play.do("take_bounty", bounty_id=job.id)
        play.commit()
    first, second = play.state.jobs
    job_check(play, first, Outcome.SUCCESS)
    tell(play)
    assert "passed check" in settle(play, second).reason


# The narrator is told.


def test_eng02_the_tool_is_offered_only_while_a_held_job_has_a_step(play: Play) -> None:
    def offered() -> bool:
        return "job_step" in turn_tools(play.state, "I look around", narrated=True)

    assert not offered()
    job = give(play, "find", "D")
    assert offered() and "job_step" not in turn_tools(play.state, "I look around")
    assert any("job_step" in line for line in jobs.lines(play.state, DATA))
    play.state.jobs[-1].passed = len(job.steps)
    assert not offered()
    play.state.jobs[-1].passed = 0


def test_eng02_a_refused_pay_names_the_tool(play: Play) -> None:
    job = one_step_left(play)
    assert "job_step" in play.refused("record_beat", beat_id=job.id, outcome="done", reason="home")


# The player reads what is left.


def bare(kind: str = "find", **more: Any) -> Job:
    row = {
        "id": "job_1",
        "template": "t",
        "kind": kind,
        "rank": "D",
        "tier": 1,
        "name": "The mule",
        "task": "t",
    }
    return Job(**row, client="c", days=3, pay_cp=1, rumour_done="", rumour_failed="", **more)


@pytest.mark.parametrize(
    ("job", "words"),
    [
        (bare(steps=["a", "b"]), "still to do: 2 steps"),
        (bare(steps=["a", "b"], passed=1), "still to do: one last step"),
        (bare("hunt", foes=4, fallen=1), "still to do: 3 more to bring down"),
        (
            bare("road", place="tb", place_name="The Tallyhouse of Brannock", steps=["a"]),
            "still to do: reach the Tallyhouse of Brannock, one last step",
        ),
        (bare("rift", rift="r1"), "still to do: close the rift"),
        (bare(steps=["a"], passed=1), "finished; any Tallyhouse board pays it"),
    ],
)
def test_d266_a_job_says_what_is_left(job: Job, words: str) -> None:
    assert jobs.left_words(GameState(jobs=[job]), DATA, job.id) == words


def test_d266_what_is_left_and_the_failed_rolls_stand_together() -> None:
    state = GameState(jobs=[bare(steps=["a", "b"], passed=1, missed=1)])
    said = jobs.left_words(state, DATA, "job_1")
    assert said == "still to do: one last step; 1 failed roll so far; 2 more and you lose this job"
    assert jobs.left_words(state, DATA, None) == ""


def test_d266_the_steps_own_words_stay_with_the_narrator(play: Play) -> None:
    """They give away what comes next, so the page only counts them."""
    job = one_step_left(play)
    said = jobs.left_words(play.state, DATA, job.id)
    assert job.steps[1] not in said and job.steps[1] in " ".join(jobs.lines(play.state, DATA))


def test_d266_the_ledger_says_what_is_left_when_a_job_moves_on(play: Play) -> None:
    job = give(play, "find", "D")
    job_check(play, job, Outcome.SUCCESS)
    lines = ledger_lines(play.commit())
    assert f"Job: {job.name} moves on; still to do: one last step" in lines
    old = {"job": job.id, "name": job.name, "rank": "D", "now": {"passed": 1}, "proved": False}
    assert ledger_lines([("job_progressed", old)]) == [f"Job: {job.name} moves on"]  # From an older save.


def test_d266_a_finished_job_has_no_date_and_waits_to_be_paid(play: Play) -> None:
    job = one_step_left(play)
    hook = play.state.hooks[job.hook_id - 1]
    assert "(by " in dated(hook)
    assert any("(still to do: one last step)" in line for line in hook_lines(play.state))
    tell(play)
    assert settle(play, job).accepted
    play.commit()
    hook = play.state.hooks[job.hook_id - 1]
    assert "(by " not in dated(hook)
    card = next(w for w in left_off(play.state, DATA).waiting if w.who == job.client)
    assert (card.why, card.when) == ("The job is finished. Any Tallyhouse board pays it.", "")
    assert not [w for w in weeks.warnings(play.state, DATA, 60) if job.name in w]
    line = next(line for line in jobs.lines(play.state, DATA) if line.startswith(f"- {job.id},"))
    assert "days left" not in line and "proved" in line


def test_eng06_a_job_of_an_older_save_loads(play: Play) -> None:
    job = json.loads(give(play, "find").model_dump_json())
    del job["settled"]
    assert Job.model_validate(job).settled == 0

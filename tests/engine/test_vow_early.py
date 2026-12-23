"""MF2.S3 (D-190): a vow settled by rolls can end early. The owner's round `questions-vow-early-1`: once the
story has done the deed, the player may make the last roll now, as hard as a last roll always is, for a
share of the pay: the steps passed, plus that roll."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import vows
from pantheon.engine.checks import Outcome
from pantheon.engine.oaths import reroll
from pantheon.engine.state import GameState, Hook, Vow
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines, offer_choices, offer_terms, settle_offer
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused
from tests.engine.test_vows import (
    BOAR,
    FIND,
    HARD,
    RULES,
    all_events,
    commit,
    only,
    person,
    roll,
    swear,
    tam,
    wait,
)


def done(sim: Simulation, vow: int = 1) -> dict[str, Any]:
    return call(sim, "offer_vow_end", vow=vow, reason="the letter is in hand")


def held(steps: int = 1, size: str = "ordinary") -> Simulation:
    """A vow Tam heard, with `steps` passed, whose deed the story has just done."""
    sim = swear(tam(make()), size=size, heard_by="Tam")
    for _ in range(steps):
        sim = wait(roll(sim, Outcome.SUCCESS), RULES.roll_gap - 1)
    done(sim)
    return commit(sim)


def finish(sim: Simulation) -> Simulation:
    settle_offer(sim, "vow:finish")
    return commit(sim, story=False)


def paid(sim: Simulation) -> list[int]:
    return [p["amount"] for t, p in all_events(sim) if t == "xp_gained" and p["kind"] == "vow"]


@pytest.mark.parametrize(
    ("size", "steps", "xp"),
    [
        ("ordinary", 1, 80),  # 2 of 4 steps of 161.
        ("ordinary", 2, 120),
        ("great", 1, 134),  # 2 of 6 steps of 403.
        ("great", 4, 335),
    ],
)
def test_eng01_mf2_s3_finishing_early_pays_the_steps_passed_and_the_last_roll(
    size: str, steps: int, xp: int
) -> None:
    sim = held(steps, size)
    card = vows.card(sim.state, DATA)
    assert card is not None and any(f"{xp} XP" in text for _, text in card["terms"])
    sim = roll(finish(sim), Outcome.SUCCESS, difficulty="severe" if size == "great" else "hard")
    assert not sim.state.vows and paid(sim) == [xp]
    assert person(sim).trust == 10 and person(sim).deeds[-1].text.endswith("and kept your word.")
    kept = next(line for line in ledger_lines(all_events(sim), DATA) if "Vow kept:" in line)
    assert f"+{xp} XP" in kept and f"{steps + 1} of" in kept
    assert_replays(sim)


def test_eng01_mf2_s3_a_vow_seen_through_still_pays_in_full() -> None:
    sim = held(2)
    settle_offer(sim, "vow:carry")
    sim = wait(roll(commit(sim, story=False), Outcome.SUCCESS), RULES.roll_gap - 1)
    assert vows.card(sim.state, DATA) is None  # The next roll is the last one anyway.
    assert vows.rows(sim.state, DATA)[0]["end"] == ""
    assert "the player decides" not in due_material(sim.state, WORLD)
    assert "last" in refused(sim, "offer_vow_end", vow=1, reason="x")
    sim = roll(sim, Outcome.SUCCESS)
    assert paid(sim) == [161]


def test_eng01_mf2_s3_the_last_roll_is_as_hard_as_ever_and_needs_no_wait() -> None:
    sim = swear(make(), size="great")
    call(sim, "request_check", **HARD, vow=1)
    sim.checks[next(reversed(sim.checks))] = Outcome.SUCCESS
    done(sim)  # The step and the deed in one turn.
    sim = commit(sim)
    assert "moved on lately" in refused(sim, "request_check", **HARD, vow=1)  # Not chosen yet.
    sim = finish(sim)
    assert "at least severe" in refused(sim, "request_check", **HARD, vow=1)
    call(sim, "request_check", **{**HARD, "difficulty": "severe"}, vow=1)


def test_eng01_mf2_s3_a_failed_last_roll_costs_a_step_and_can_be_tried_again() -> None:
    sim = roll(finish(held(2)), Outcome.FAILURE)
    assert only(sim).done == 1 and not only(sim).closing and not paid(sim)
    assert vows.card(sim.state, DATA) is not None  # A step is left.
    sim = roll(finish(sim), Outcome.FAILURE)
    assert only(sim).done == 0 and vows.card(sim.state, DATA) is None
    with pytest.raises(Rejected):
        vows.answer_end(sim, True, 1)
    sim = roll(wait(sim, RULES.roll_gap - 1), Outcome.SUCCESS)
    assert vows.card(sim.state, DATA) is not None  # Earned again; the deed is still done.
    assert_replays(sim)


def test_eng01_mf2_s3_no_step_passed_no_early_end() -> None:
    sim = swear(make())
    done(sim)
    sim = commit(sim)
    assert vows.card(sim.state, DATA) is None
    with pytest.raises(Rejected, match="one step"):
        vows.answer_end(sim, True, 1)


def test_eng01_mf2_s3_only_the_story_and_then_the_player_end_it() -> None:
    sim = roll(swear(make()), Outcome.SUCCESS)
    with pytest.raises(Rejected, match="not done"):
        vows.answer_end(sim, True, 1)  # The player alone cannot.
    done(sim)
    assert "already" in refused(sim, "offer_vow_end", vow=1, reason="x")
    sim = commit(sim)
    assert only(sim).done == 1 and not paid(sim)  # Nor can the narrator alone.
    sim = wait(sim, RULES.roll_gap)
    sim = roll(sim, Outcome.SUCCESS)  # Not chosen: an ordinary step.
    assert only(sim).done == 2 and not paid(sim)


def test_mf2_s3_counted_vows_cannot_end_early() -> None:
    sim = swear(make(), "I vow to work for the house", kind="jobs")
    assert "counted" in refused(sim, "offer_vow_end", vow=1, reason="x")
    assert "no vow 4" in refused(sim, "offer_vow_end", vow=4, reason="x")


def test_mf2_s3_carrying_on_is_free_and_can_be_changed() -> None:
    sim = held()
    before = (person(sim).trust, sim.state.xp, only(sim).done)
    assert [i for i, _ in offer_choices(sim.state, WORLD)] == ["vow:finish", "vow:carry"]
    assert set(offer_terms(sim.state, WORLD)) >= {"vow:finish", "vow:carry"}
    settle_offer(sim, "vow:carry")
    sim = commit(sim, story=False)
    assert vows.card(sim.state, DATA) is None and (person(sim).trust, sim.state.xp, only(sim).done) == before
    assert "finish" in vows.rows(sim.state, DATA)[0]["end"]
    vows.answer_end(sim, True, 1)
    sim = commit(sim, story=False)
    assert only(sim).closing and vows.card(sim.state, DATA) is None
    with pytest.raises(Rejected, match="settled already"):
        vows.answer_end(sim, True, 1)
    vows.answer_end(sim, False, 1)
    assert not only(sim).closing
    with pytest.raises(Rejected, match="settled already"):
        vows.answer_end(sim, False, 1)


def test_mf2_s3_the_card_asks_again_once_a_step_moves() -> None:
    sim = held(1, "great")
    settle_offer(sim, "vow:carry")
    sim = wait(commit(sim, story=False), RULES.roll_gap)
    assert vows.card(sim.state, DATA) is None
    sim = roll(sim, Outcome.SUCCESS)
    card = vows.card(sim.state, DATA)
    assert card is not None and any("201 XP" in text for _, text in card["terms"])  # 3 of 6 steps now.


def test_eng01_mf2_s3_a_reroll_replaces_the_early_last_roll(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = finish(held())
    call(sim, "request_check", **HARD, vow=1)
    check = next(reversed(sim.checks))
    sim.checks[check] = Outcome.FAILURE
    monkeypatch.setattr("pantheon.engine.oaths.rerollable", lambda _sim: check)
    reroll(sim, check)
    sim.checks[check] = Outcome.SUCCESS  # The second roll stands, whatever the seed gave.
    sim = commit(sim)
    assert not sim.state.vows and paid(sim) == [80]


def test_mf2_s3_never_in_a_fight() -> None:
    sim = held()
    call(sim, "start_fight", foes=[BOAR], reason="x")
    assert vows.card(sim.state, DATA) is None
    with pytest.raises(Rejected, match="fight"):
        vows.answer_end(sim, True, 1)
    assert "fight" in refused(sim, "offer_vow_end", vow=1, reason="x")


def test_mf2_s3_a_new_vows_card_goes_first() -> None:
    sim = held()
    sim.said = "I vow to work for the house"
    call(sim, "propose_vow", words=sim.said, kind="jobs")
    shown = vows.card(sim.state, DATA)
    assert shown is not None and [c["id"] for c in shown["choices"]] == ["swear", "leave"]
    sim.state.offered_on = {"kept_light": 9}  # A god's offer holds the new vow back; the old one waits too.
    assert vows.card(sim.state, DATA) is None
    sim.state.offered_on = {}
    vows.answer(sim, False)
    shown = vows.card(sim.state, DATA)
    assert shown is not None and [c["id"] for c in shown["choices"]] == ["finish", "carry"]


def test_eng01_mf2_s3_the_engine_pays_a_vow_finished_early() -> None:
    sim = finish(held())
    call(sim, "request_check", **HARD, vow=1)
    sim.checks[next(reversed(sim.checks))] = Outcome.SUCCESS
    assert "engine pays" in refused(sim, "grant_xp", kind="major", reason="kept the vow")
    sim = commit(sim)
    sim.said = "I vow to find another way"
    assert "until the next level" in refused(sim, "propose_vow", words=sim.said, kind="rolls")


def test_eng01_mf2_s3_one_roll_cannot_finish_a_vow_and_settle_something_else() -> None:
    sim = finish(held())
    trial = Hook(id=7, turn=0, description="A Trial", due_condition="soon", oath_request="trial")
    sim.state.hooks.append(trial)
    primary = DATA.class_of(sim.state.class_id)
    assert primary is not None
    for other in (
        {"job": "job_1"},
        {"grudge": 1},
        {"trial_hook": 7, "stat": primary.primary, "challenge_tier": sim.state.tier + 1},
    ):
        assert "vow's last roll" in refused(sim, "request_check", **{**HARD, "vow": 1, **other})
    call(sim, "request_check", **HARD, vow=1)


def test_mf2_s3_the_tool_is_offered_only_while_a_vow_could_use_it() -> None:
    def offered(sim: Simulation) -> bool:
        return "offer_vow_end" in turn_tools(sim.state, "I look around", narrated=True)

    sim = make()
    assert not offered(sim)
    sim = swear(sim)
    assert offered(sim)
    done(sim)
    assert not offered(sim)
    assert not offered(swear(make(), "I vow to work for the house", kind="jobs"))


def test_mf2_s3_the_narrator_reads_what_the_player_chose() -> None:
    sim = held()
    assert "the player decides" in due_material(sim.state, WORLD)
    told = due_material(finish(sim).state, WORLD)
    assert "makes the last roll" in told and "request_check with vow 1, hard" in told


def test_game05_mf2_s3_a_vow_from_an_older_save_can_end_early() -> None:
    sim = roll(swear(make()), Outcome.SUCCESS)
    old = sim.state.model_dump(mode="json")
    for name in ("deed_done", "closing", "carried"):
        del old["vows"][0][name]
    vow: Vow = GameState.model_validate(old).vows[0]
    assert not vow.deed_done and not vow.closing and vow.words == FIND
    sim.state.vows = [vow]
    done(sim)
    assert vows.card(sim.state, DATA) is not None

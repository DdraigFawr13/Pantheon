"""MF8.S7 (D-226): ending a story thread pays XP with no roll, and so does closing a rift."""

from typing import Any

import pytest

from pantheon.engine import threads
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import scaled_xp
from pantheon.engine.state import Hook, xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import Rewards
from tests.engine.test_jobs import Play
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_small_rifts import close, opened
from tests.engine.test_sunken_stair import _on_core_floor

MINOR, MAJOR, MILESTONE = 69, 161, 403
NOTE = "Behind the door waits her brother Osk"  # The narrator's own words, never the player's.


def later(turns: int, count: int = 1, **more: Any) -> tuple[Simulation, list[int]]:
    """A character with threads noted now, `turns` turns on."""
    sim = make()
    args = {"description": NOTE, "due_condition": "soon", "known": "Ann waits at the ferry", **more}
    ids = [int(call(sim, "register_hook", **args)["hook_id"]) for _ in range(count)]
    for _ in range(turns):
        sim = turn(sim)
    return sim, ids


def end(sim: Simulation, hook_id: int, **more: Any) -> None:
    call(sim, "resolve_hook", hook_id=hook_id, reason="Osk came home", **more)


def paid(sim: Simulation) -> list[tuple[str, int, str]]:
    return [(p["kind"], p["amount"], p["reason"]) for t, p in sim.events if t == "xp_gained"]


@pytest.mark.parametrize(
    ("turns", "xp"), [(1, 0), (4, 0), (5, MINOR), (19, MINOR), (20, MAJOR), (150, MAJOR)]
)
def test_eng09_a_thread_pays_for_the_turns_it_was_open(turns: int, xp: int) -> None:
    sim, [hook] = later(turns)
    end(sim, hook)
    assert paid(sim) == []  # Not before the turn's end: a roll may still pay for it.
    threads.settle(sim)
    assert paid(sim) == ([("thread", xp, "thread ended: Ann waits at the ferry")] if xp else [])
    assert_replays(sim)


def test_eng09_one_thread_a_turn_pays_and_it_is_the_longest_open() -> None:
    sim, [old] = later(16)
    new = int(
        call(sim, "register_hook", description="A rope", due_condition="soon", known="A rope is owed")[
            "hook_id"
        ]
    )
    for _ in range(6):
        sim = turn(sim)
    end(sim, new)
    end(sim, old)
    threads.settle(sim)
    assert paid(sim) == [("thread", MAJOR, "thread ended: Ann waits at the ferry")]
    sim = turn(sim)  # Once for each thread: neither is there to pay again.
    threads.settle(sim)
    assert paid(sim) == []


def test_eng09_a_turn_that_paid_xp_pays_nothing_for_its_thread() -> None:
    sim, [hook] = later(30)
    sim.checks["c1"] = Outcome.SUCCESS
    end(sim, hook)
    call(sim, "grant_xp", kind="minor", reason="the climb")  # Whichever comes first.
    threads.settle(sim)
    assert paid(sim) == [("minor", MINOR, "the climb")]


def test_eng09_a_thread_that_ended_without_the_character_pays_nothing() -> None:
    sim, [hook] = later(30)
    end(sim, hook, faded=True)
    threads.settle(sim)
    assert paid(sim) == []


@pytest.mark.parametrize(("kept", "xp"), [(True, [MAJOR]), (False, [])])
def test_eng09_a_promise_pays_only_when_it_was_kept(kept: bool, xp: list[int]) -> None:
    sim = make()
    call(sim, "introduce_npc", name="Ann Reed", role="ferrywoman", tier=1, disposition="friendly")
    args = {"description": NOTE, "due_condition": "soon", "who": "Ann Reed", "wants": "her rope back"}
    hook = int(call(sim, "register_hook", promise="bring the rope back", **args)["hook_id"])
    for _ in range(20):
        sim = turn(sim)
    end(sim, hook, kept=kept)
    threads.settle(sim)
    assert [amount for _, amount, _ in paid(sim)] == xp


def test_eng09_what_pays_by_itself_or_is_another_persons_doing_does_not_count() -> None:
    sim = make()
    for more in ({"tests_vow": 1}, {"deal": 7}):
        threads.note(sim, Hook(id=7, turn=0, description="x", due_condition="x", **more), None, False)
    assert sim.ended_threads == []


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"hunt": "ember_crown"}, "a trail followed"),
        ({"companion_step": 2, "who": "Ann Reed"}, "Ann Reed's own trouble"),
        ({"known": ""}, "something settled"),
        ({"known": "Ann waits at the ferry with the rope you lost, the boat you broke and a face"}, "Ann"),
    ],
)
def test_nar05_the_ledger_line_never_shows_the_narrators_note(more: dict[str, Any], said: str) -> None:
    sim, [hook] = later(20)
    kept = next(h for h in sim.state.hooks if h.id == hook)
    for key, value in more.items():
        setattr(kept, key, value)
    threads.note(sim, kept, True, False)
    threads.settle(sim)
    [(_, _, reason)] = paid(sim)
    assert reason.startswith(f"thread ended: {said}") and "Osk" not in reason and "ember" not in reason
    assert len(reason) <= 90


def test_eng09_a_thread_can_bring_a_level_and_pays_more_at_a_higher_tier() -> None:
    sim, [hook] = later(20)
    sim.emit("xp_gained", {"amount": xp_to_next(1) - 1, "kind": "minor", "reason": "setup"})
    sim = turn(sim)
    end(sim, hook)
    threads.settle(sim)
    assert sim.state.level == 2
    sim, [hook] = later(20)
    sim.state.level = 15
    end(sim, hook)
    threads.settle(sim)
    [(_, amount, _)] = paid(sim)
    assert amount == scaled_xp(MAJOR, sim.state, DATA) > MAJOR


def test_eng09_the_dead_are_paid_for_nothing() -> None:
    sim, [hook] = later(20)
    end(sim, hook)
    sim.state.dead = True
    threads.settle(sim)
    assert paid(sim) == []


def test_eng09_closing_a_small_rift_pays_a_major_once() -> None:
    play = Play(3)
    small = opened(play)
    data = close(play, small)
    closed = [p for t, p in play.log if t == "xp_gained" and p["reason"] == f"closed {small.rift.name}"]
    assert [p["amount"] for p in closed] == [MAJOR] and data["xp"] == MAJOR


def test_eng09_closing_a_written_rift_pays_a_milestone_and_the_narrator_adds_none() -> None:
    sim = _on_core_floor()
    sim.checks["c1"] = Outcome.SUCCESS
    assert call(sim, "close_core", reason="strike the column")["xp"] == MILESTONE
    assert paid(sim) == [("milestone", MILESTONE, "closed The Sunken Stair")]
    assert "a rift closed this turn" in refused(sim, "grant_xp", kind="minor", reason="the column")


def test_d223_no_thread_pays_more_than_a_major_and_kinds_must_exist() -> None:
    table = DATA.rewards
    assert max(table.xp[kind] for kind in table.thread_xp.values()) == table.xp["major"]
    for field in ({"thread_xp": {5: "huge"}}, {"core_xp": {"small": "huge"}}):
        with pytest.raises(ValueError, match="unknown XP kind huge"):
            Rewards(**{**table.model_dump(), **field})

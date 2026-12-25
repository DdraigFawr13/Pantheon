"""What was made quicker for the test run still does what it did (D-229)."""

from __future__ import annotations

import coverage
import pytest

from pantheon.engine.affinity import learnable
from pantheon.engine.effects import is_step
from pantheon.engine.own import shared_wait
from pantheon.engine.progression import _commons
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.traits import known_skills
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import marked, shown_in
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data


def test_one_recorder_counts_in_each_process() -> None:
    """Under `-n auto` pytest-cov leaves a second one running that nothing reads."""
    recorder = coverage.Coverage.current()
    if recorder is None:
        pytest.skip("run without --cov")
    recorder.stop()
    try:
        assert coverage.Coverage.current() is None
    finally:
        recorder.start()


def test_what_a_skill_does_is_its_own_again_after_it_even_when_refused() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), Rules(DATA, {}), 1)
    with sim.done_by("outer"):
        with pytest.raises(ValueError, match="refused"), sim.done_by("inner"):
            assert sim.by == "inner"
            raise ValueError("refused")
        assert sim.by == "outer"
        with sim.done_by(None):
            assert sim.by is None
        assert sim.by == "outer"
    assert sim.by is None


def test_marked_words_come_once_each_in_the_order_they_are_met() -> None:
    made = {
        "lead": "No mark [here]",
        "does": ["[[b|B]] and [[a|A]]", "[[b|B]] again"],
        "rolls": {"say": "[[c|C]]", "rows": [["Triumph", "[[a|A]] [[d|D]]"]]},
    }
    assert marked(made) == ["b", "a", "c", "d"]
    assert marked("[[a|A]] [[a|A]]") == ["a", "a"]  # One text gives every mark, repeats too.
    assert marked([]) == []


def test_every_card_on_a_screen_is_found_at_any_depth() -> None:
    one, two, three = {"lead": "1"}, {"lead": "2"}, {"lead": "3"}
    screen = {
        "about": one,
        "rows": [{"name": "x", "about": two}, ({"deep": {"about": three}},)],
        "other": {"about": "not a card"},
        "count": 3,
    }
    assert shown_in(screen) == [one, two, three]
    assert shown_in("words") == [] == shown_in({"about": {"lead": "x", "about": two}})[1:]


@pytest.mark.parametrize("ruleset", ["classes", "affinity"])
def test_known_skills_are_every_row_in_order_with_the_invented_ones_first(ruleset: str) -> None:
    state = GameState(ruleset=ruleset)
    rows = DATA.skills_on(ruleset == "affinity")
    mine = rows[0].model_copy(update={"id": "made_up", "name": "Made Up"})
    before = known_skills(state, DATA)
    state.invented["made_up"] = mine
    assert list(known_skills(state, DATA).items()) == [("made_up", mine), *((s.id, s) for s in rows)]
    before["spoiled"] = mine  # Each caller has a dict of its own.
    assert "spoiled" not in known_skills(state, DATA)


def test_a_step_is_a_move_with_a_fight_effect_that_is_not_a_sure_flight() -> None:
    kinds = {e.id: e.kind for e in DATA.effects}
    for skill in DATA.skills:
        has = {kinds[e] for e in skill.effects if e in kinds}
        assert is_step(DATA, skill) is (skill.form == "move" and bool(has) and "sure_flee" not in has)


def test_a_shared_wait_names_only_the_skills_held() -> None:
    """All that slip share one wait; the character waits only for what they can use."""
    state = GameState(ruleset="affinity")
    slips = [s for s in DATA.skills if any((e := DATA.effect_of(i)) and e.kind == "slip" for i in s.effects)]
    first = next(
        s
        for s in slips
        if shared_wait(GameState(ruleset="affinity", skills={x.id: 1 for x in slips}), DATA, s)
    )
    assert shared_wait(state, DATA, first) == []
    others = shared_wait(state.model_copy(update={"skills": {s.id: 1 for s in slips}}), DATA, first)
    state.skills = {first.id: 1, others[0]: 1}
    assert shared_wait(state, DATA, first) == [others[0]]


def test_the_rows_a_level_offer_reads_leave_out_nothing_it_could_offer() -> None:
    names = DATA.affinities.all_named()
    state = GameState(
        ruleset="affinity",
        level=3,
        affinities=dict.fromkeys(names, 3),
        affinity_values=dict.fromkeys(names, 40),
    )
    rows = DATA.skills_on(True)
    open_now = [s for s in rows if learnable(state, DATA, s)]
    assert len(open_now) > 100
    assert [s for s in _commons(rows) if learnable(state, DATA, s)] == open_now


def test_a_skill_invented_in_one_game_is_not_named_in_the_next() -> None:
    def said(events: list[tuple[str, dict[str, object]]]) -> str:
        return "\n".join(ledger_lines(events, DATA))

    row = {"id": "made_up_x", "name": "Quiet Name", "rarity": "common", "form": "bolt"}
    gained = ("skill_gained", {"skill": "made_up_x", "rank": 1, "rarity": "common"})
    assert "Skill:[/bold] Quiet Name" in said([("skill_invented", {"skill": row}), gained])
    assert "Quiet Name" not in said([gained])

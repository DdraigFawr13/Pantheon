"""MF11.S13 (D-236, ENG-01, NAR-04): five fixes from the blind playtest of the three newest stories. A
story's own people can be met under their whole name, words settle a step beside a roll about something else,
one evening stays one evening, nobody asks while somebody else waits, and what the page says about talk, a
paid roll and a used-up ability is plain. Every story here is made up."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import first_names, stories
from pantheon.engine.checks import Outcome
from pantheon.engine.preview import preview_text
from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.narrator.notices import CHECK_MARKER, place_notices
from pantheon.ui.cli import fight_cards, foe_lines, phone, rare_cards
from pantheon.ui.cli.cards import as_text, plain
from pantheon.world.arcs import arc_problems
from pantheon.world.schemas import Arc
from tests.engine.test_magic import HOUND, character, fight, force, move
from tests.engine.test_outside_feats_d257 import grown
from tests.test_stories_d236 import EVENING, later, near, of, record, running, shape, sim_of
from tests.test_stories_s3_d236 import DATA, settle, told
from tests.test_story_fixes_d236 import FAR, go

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
WHO = "Testa Quillfeather"
WAITER = {"name": "Bram the waiter"}
FAILED = {"check_id": "c1", "stat": "presence", "outcome": "failure"}
DICE = {"chance": 50, "roll": 88, "modifier": 3, "needed": 13}


def peopled(**more: Any) -> Arc:
    """A story of one step with one person of its own."""
    raw = shape("single", {"a": ""}, ("one", "two")).model_dump(mode="json")
    person = {"name": WHO, "role": "ferry keeper", "knows": "x", "wants": "x", "voice": "x"}
    return Arc.model_validate({**raw, "people": [person], **more})


def meets(sim: Any, name: str, role: str) -> str:
    """Why this person could not be introduced, or nothing."""
    args = {"name": name, "role": role, "tier": 0, "disposition": "neutral"}
    return apply_tool(sim, "introduce_npc", args).reason or ""


# Names.


@pytest.mark.parametrize("asked", [False, True])
def test_d236_a_person_of_the_story_is_not_their_namesake(asked: bool) -> None:
    sim = sim_of(peopled())
    assert meets(sim, "Testa", "copyist") == ""
    sim = near(later(sim))
    if asked:
        stories.offer(sim, "single")
        stories.answer(sim, yes=True)
        sim = later(settle(sim))
    assert meets(sim, WHO, "keeper of the ferry") == ""
    assert [n.name for n in sim.state.npcs][-2:] == ["Testa", WHO]
    assert "already known" in meets(sim, WHO, "keeper of the ferry")


def test_d236_who_was_met_in_the_story_is_met_once() -> None:
    sim = near(sim_of(peopled()))
    assert meets(sim, "Testa", "stranger") == ""  # Heard by a first name, once the story was near.
    stories.offer(sim, "single")
    stories.answer(sim, yes=True)
    sim = later(settle(sim))
    assert sim.state.story is not None
    assert "already known" in meets(sim, WHO, "keeper of the ferry")


def test_d236_a_story_that_comes_near_again_keeps_who_was_met() -> None:
    sim = near(sim_of(peopled()))
    first = sim.turn
    assert meets(sim, "Testa", "stranger of the road") == ""
    sim.emit("story_passed", {"story": "single", "waited": 1})
    sim = later(sim, 30)
    sim.emit("story_near", {"story": "single", "name": "x", "turn": sim.turn})
    assert sim.state.story_first["single"] < first
    assert "already known" in meets(sim, WHO, "keeper of the ferry")


def test_d236_a_role_shared_is_the_same_person() -> None:
    sim = sim_of(peopled())
    assert meets(sim, "Testa", "ferry hand") == ""
    assert "already known" in meets(near(later(sim)), WHO, "keeper of the ferry")


def test_d236_nobody_outside_a_story_gets_this() -> None:
    sim = sim_of(peopled())
    assert meets(sim, "Testa", "copyist") == ""
    assert "already known" in meets(near(later(sim)), "Testa Marrow", "miller")


def test_d240_a_description_has_no_first_name() -> None:
    assert first_names.first_name("the cousin with the ears", "cousin") == ""
    assert first_names.first_name("Testa with the ears") == "testa"


# Steps.


def test_d236_words_count_beside_a_roll_about_something_else() -> None:
    sim = running(shape("single", {"a": ""}))
    sim.said = "I push him in the river and let the other one go"
    sim.checks["x"] = Outcome.FAILURE
    assert "other_roll" in record(sim, "single_a", chosen="push him in the river")
    assert "exactly as they typed" in record(sim, "single_a", chosen="I kiss him", other_roll="the other one")
    assert record(sim, "single_a", chosen="push him in the river", other_roll="letting the other go") == ""


def test_d236_words_with_a_step_that_happens_are_no_fault() -> None:
    raw = shape("single", {"a": ""}).model_dump(mode="json")
    raw["beats"][0]["proof"] = "happens"
    sim = running(Arc.model_validate(raw))
    sim.said = "I sit down"
    assert record(sim, "single_a", chosen="I sit down") == ""


def evening(proof: str = "choice", **more: Any) -> Arc:
    raw = EVENING.model_dump(mode="json")
    raw["beats"][1]["proof"] = proof
    raw["endings"][0]["place"] = {"id": FAR, "text": "The test road is quiet."}
    return Arc.model_validate({**raw, "one_evening": True, **more})


def sleeps(sim: Any, span: str = "rest") -> dict[str, Any]:
    done = apply_tool(sim, "advance_time", {"span": span, "reason": "to bed"})
    assert done.accepted, done.reason
    return done.data


def brief(sim: Any) -> str:
    return "\n".join(stories.lines(sim.state, sim.rules.data, sim.turn))


def under_way(arc: Arc) -> Any:
    """The turn after the first step closed: the second one is three turns off."""
    sim = running(arc)
    sim.said = "I tell them the whole of it"
    assert record(sim, "eve_a", chosen="I tell them the whole") == ""
    return go(later(settle(sim)), FAR)


@pytest.mark.parametrize("span", ["rest", "day", "days"])
def test_d236_one_evening_does_not_end_in_bed(span: str) -> None:
    sim = under_way(evening())
    assert "No morning comes yet" in brief(sim)
    start, clock = sim.state.model_copy(deep=True), (sim.state.day, sim.state.minutes)
    assert "eve_b" in sleeps(sim, span)["no_time_passed"]
    assert (sim.state.day, sim.state.minutes) == clock and not of(sim, "time_advanced")
    assert replay(sim.events, start) == sim.state
    sim = later(settle(sim))
    assert sim.state.story is not None and "eve_b" in sim.state.story.opened  # At once, not two turns on.
    assert "no_time_passed" not in sleeps(sim)  # A choice never keeps anybody up.
    assert sim.state.day > clock[0]


def test_d236_what_only_has_to_happen_is_played_before_bed() -> None:
    sim = under_way(evening("happens"))
    sleeps(sim)
    sim = later(settle(sim))
    assert "record it done first" in sleeps(sim)["no_time_passed"]
    assert record(sim, "eve_b") == ""
    assert "eve_c" in sleeps(sim)["no_time_passed"]  # The one after it is still to come.
    sim = later(settle(sim))
    assert "no_time_passed" not in sleeps(sim)


def test_d236_other_stories_let_the_character_sleep() -> None:
    sim = under_way(EVENING)
    assert "No morning comes yet" not in brief(sim)
    assert "no_time_passed" not in sleeps(sim)
    assert "no_time_passed" not in sleeps(under_way(evening()), "short_rest")


def test_d236_healing_by_sleep_waits_too() -> None:
    sim = under_way(evening())
    sim.state.wounds = 5
    heal = {"kind": "heal", "source": "rest", "reason": "to bed"}
    assert "eve_b" in apply_tool(sim, "apply_effect", heal).data["no_time_passed"]
    assert sim.state.wounds == 5 and not of(sim, "time_advanced")


def test_d236_away_from_the_evening_the_character_sleeps() -> None:
    sim = go(under_way(evening()), "cinder_ford")
    assert "No morning comes yet" not in brief(sim)
    assert "no_time_passed" not in sleeps(sim)


def test_d236_one_evening_needs_a_step_that_waits() -> None:
    wrong = "one_evening is for a story with a step that waits for turns"
    assert any(wrong in p for p in arc_problems((peopled(one_evening=True),), DATA, set()))
    assert not any(wrong in p for p in arc_problems((evening(),), DATA, set()))


# A calm moment.


def test_d236_nobody_asks_while_somebody_else_waits() -> None:
    sim = near(sim_of(peopled()))
    assert "nor while somebody else holds the character up or waits for their answer" in told(sim.state, sim)


# Words.


@pytest.mark.parametrize(
    ("sign", "said"),
    [
        ("he wants that key.", "He wants that key."),
        ("he wants that key.\u201d", "He wants that key."),
        ("does he want that key?", "Does he want that key?"),
    ],
)
def test_d236_one_full_stop_on_the_card(sign: str, said: str) -> None:
    check = {"stat": "presence", "difficulty": "hard", "challenge_tier": 0, "sign": sign}
    assert preview_text(GameState(), DATA, check).startswith(said)
    assert ".." not in preview_text(GameState(), DATA, check) and "?." not in preview_text(
        GameState(), DATA, check
    )


def test_d236_a_bought_success_is_paid_not_rerolled() -> None:
    bought = {"check_id": "c1", "outcome": "success", "roll": None, "toll": "Pay the Toll"}
    events = [("check_resolved", {**FAILED, **DICE}), ("check_rerolled", bought)]
    card = phone.roll_moment(events, False)
    assert card is not None and card["paid"] == "yes" and not card["rerolled"]
    line = place_notices(CHECK_MARKER, events)
    assert line.count("***") == 2 and "Pay the Toll: success" in line


def test_d236_a_used_up_ability_says_so() -> None:
    row = {"name": "Take a Test", "status": "Used: ready again in 5 days"}
    assert rare_cards.spent(row) == "Take a Test is used up: ready again in 5 days."
    assert "not ready" in rare_cards.spent({**row, "status": "Not ready"})
    assert rare_cards.spent({**row, "status": "Ready: 1 left"}) == ""


def test_d236_the_page_uses_these_words() -> None:
    page = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert 'r.paid ? " (paid)"' in page and "if (r.note)" in page
    assert page.count("foe.lost_says ??") == 2
    assert 'id="ownSpent"' in page and "x.spent" in page


def test_d236_talk_is_not_lost_hp(force: Any) -> None:
    sim = fight(character(), "strike", foes=({**HOUND, **WAITER},))
    check = {"move": "settle", "target": "f1", "stat": "presence"}
    card = plain(as_text(fight_cards.fight_card(sim.state, sim.rules, check) or {}))
    assert "You talk to them" in card and "Failure: Bram the waiter isn't moved." in card
    force(Outcome.SUCCESS)
    events = move(sim, **check)["events"]
    on = sim.state.fight
    assert on is not None
    lost, talked = foe_lines.last_losses(on, events), foe_lines.last_talks(on, events)
    row = foe_lines.hp_row(sim.state, DATA, on.foes[0], lost["f1"], talked["f1"])
    assert row["lost"] == lost["f1"] and row["lost_says"] == f"{lost['f1']} closer to giving in"
    both = foe_lines.hp_row(sim.state, DATA, on.foes[0], lost["f1"] + 9, talked["f1"])
    assert both["lost_says"].startswith("lost 9 HP, ")
    assert "lost_says" not in foe_lines.hp_row(sim.state, DATA, on.foes[0], 9)


def test_d236_a_toll_used_today_says_so() -> None:
    sim = grown("pay_the_toll", 1)
    assert phone.toll_spent(sim.state, DATA, []) == ""
    sim.emit("toll_paid", {"talent": "pay_the_toll"})
    assert "used up for today" in phone.toll_spent(sim.state, DATA, [])
    paid = [("check_rerolled", {"toll": "Pay the Toll"})]
    assert phone.toll_spent(sim.state, DATA, paid) == ""  # That was this very roll.


def test_night_warning_is_public_and_only_previews_blocked_sleep() -> None:
    sim = under_way(evening())
    before = sim.state.model_copy(deep=True)
    warning = stories.night_warning(sim.state, sim.rules.data, sim.turn)
    assert "full rest" in warning and "eve_b" not in warning
    assert sim.state == before
    sleeps(sim)
    sim = later(settle(sim))
    assert not stories.night_warning(sim.state, sim.rules.data, sim.turn)
    sim = under_way(EVENING)
    assert not stories.night_warning(sim.state, sim.rules.data, sim.turn)
    sim = under_way(evening("happens"))
    sleeps(sim)
    sim = later(settle(sim))
    assert stories.night_warning(sim.state, sim.rules.data, sim.turn)

"""D-207, MF3.S2.4 (docs/specs/legendary-talents.md): the Legendary Talents about people and beasts. A test
gives one by its id."""

from typing import Any

import pytest

from pantheon.engine import beasts, legend_people, talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.due import mark_due
from pantheon.engine.state import GameState, Hook
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine import one_talent
from tests.engine.test_grudges import wait, warned
from tests.engine.test_legendary_d207 import LEGENDS
from tests.engine.test_magic import force, move, of
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, refused, turn
from tests.engine.test_settle import MARA, TALK, WOLF, calm, settle
from tests.engine.test_talent_moves_d197 import held
from tests.engine.test_trust import next_day, who

_ = force  # The fixture, re-exported for pytest.
PEOPLE = ("unbreakable_deal", "a_truth_for_a_truth", "foes_become_friends", "chosen_by_a_beast")
DEAL = {"npc": "Tam", "theirs": "open the north gate", "yours": "bring back the tally-books"}
ASKED = {"npc": "Tam", "question": "who paid for the fire", "answered": True, "answer": "the miller did"}


def near(talent: str, role: str = "rifter") -> Simulation:
    """Someone holding this Talent, with Tam known, on a later turn."""
    sim = held(talent)
    call(sim, "introduce_npc", name="Tam", role=role, tier=1, disposition="neutral")
    return turn(sim)


def told(sim: Simulation) -> str:
    return due_material(sim.state, WORLD)


def dealt(**more: Any) -> Simulation:
    sim = near("unbreakable_deal")
    call(sim, "make_deal", **DEAL, **more)
    return sim


def sides(sim: Simulation) -> tuple[Hook, Hook]:
    theirs, mine = (h for h in sim.state.hooks if h.deal is not None)
    return theirs, mine


def test_d207_each_is_legendary_switched_off_and_owns_its_tool() -> None:
    assert set(PEOPLE) <= set(LEGENDS)
    kinds = {LEGENDS[i].kind for i in PEOPLE}
    assert kinds == {"deal", "truth", "befriend", "beast_bond"}
    for tool, talent in legend_people.TOOLS.items():
        assert talent in LEGENDS
        for holder in PEOPLE:
            state = near(holder).state
            assert (tool in turn_tools(state, "I look", narrated=True, checked=True)) is (holder == talent)
            assert tool not in turn_tools(state, "I look")  # Never before the prose.


def test_d207_a_save_from_before_reads_and_no_talent_means_no_lines() -> None:
    old = GameState().model_dump()
    for field in ("truths", "truth_owed", "friend"):
        del old[field]
    assert legend_people.lines(GameState.model_validate(old), DATA) == []


# Unbreakable Deal -------------------------------------------------------------------------------------------


def test_d207_a_deal_binds_both_sides_and_theirs_cannot_be_broken() -> None:
    sim = near("unbreakable_deal")
    assert "make_deal with both sides" in told(sim)
    call(sim, "make_deal", **DEAL)
    theirs, mine = sides(sim)
    assert "open the north gate" in theirs.description and "tally-books" in mine.description
    assert any("A deal nobody can break" in line for line in ledger_lines(sim.events, DATA))
    sim = turn(sim)
    assert "nobody can break" in refused(sim, "resolve_hook", hook_id=theirs.id, reason="x", kept=False)
    assert "They do exactly that and no more" in told(sim)
    call(sim, "resolve_hook", hook_id=theirs.id, reason="the gate stood open", kept=True)
    theirs, mine = sides(sim)
    assert theirs.resolved and not mine.resolved
    assert "They do exactly that" not in told(sim)
    assert_replays(sim)


def test_d207_a_deal_kept_is_a_help_and_leaves_the_talent_alone() -> None:
    sim = turn(dealt())
    before = who(sim).trust
    call(sim, "resolve_hook", hook_id=sides(sim)[1].id, reason="the books are back", kept=True)
    assert who(sim).trust > before
    assert one_talent.kind(sim.state, DATA) == "deal" and not sides(sim)[0].resolved
    assert_replays(sim)


def test_d207_a_deal_broken_is_a_betrayal_and_silences_the_talent_for_30_days() -> None:
    sim = turn(dealt())
    before = who(sim).trust
    call(sim, "resolve_hook", hook_id=sides(sim)[1].id, reason="the books were burned", kept=False)
    assert who(sim).trust < before
    assert of(sim.events, "deed_remembered")[-1]["kind"] == "betrayal"
    assert sides(sim)[0].resolved  # They are free of it too.
    assert one_talent.kind(sim.state, DATA) is None
    sim = next_day(sim, 29)
    assert "make_deal" not in told(sim) and refused(sim, "make_deal", **DEAL)
    sim = next_day(sim, 1)
    call(sim, "make_deal", **DEAL)
    assert_replays(sim)


def test_d207_a_deal_with_a_day_named_breaks_when_the_day_is_missed() -> None:
    sim = turn(dealt(days=3))
    assert sides(sim)[1].deadline_day == sim.state.day + 3
    for _ in range(5):
        sim = next_day(sim)
        mark_due(sim)
    assert sides(sim)[1].resolved and one_talent.kind(sim.state, DATA) is None
    assert_replays(sim)


def test_d207_one_deal_a_week() -> None:
    sim = turn(dealt())
    assert "has been used" in refused(sim, "make_deal", **DEAL)
    sim = next_day(sim, 6)
    assert refused(sim, "make_deal", **DEAL)
    call(next_day(sim, 1), "make_deal", **DEAL)


def test_d207_what_a_deal_refuses() -> None:
    sim = near("unbreakable_deal")
    assert refused(sim, "make_deal", **{**DEAL, "npc": "Nobody"})
    assert "no digits" in refused(sim, "make_deal", **{**DEAL, "theirs": "pay 40 silver"})
    assert "say what" in refused(sim, "make_deal", **{**DEAL, "yours": " . "})
    vessel = near("unbreakable_deal", role="vessel:veshra")
    assert "an Oath, not a deal" in refused(vessel, "make_deal", **DEAL)
    call(sim, "start_fight", foes=[WOLF], reason="x")
    assert "not in a fight" in refused(sim, "make_deal", **DEAL)
    assert "no Talent" in refused(near("foes_become_friends"), "make_deal", **DEAL)


def test_d207_nobody_gone_for_good_still_owes_a_deal() -> None:
    sim = turn(dealt())
    who(sim).gone = "dead"
    legend_people.settle(sim)
    assert sides(sim)[0].resolved and one_talent.kind(sim.state, DATA) == "deal"


# A Truth for a Truth ----------------------------------------------------------------------------------------


def test_d207_a_true_answer_holds_and_the_question_back_waits_one_turn() -> None:
    sim = near("a_truth_for_a_truth")
    assert "Record it with ask_truth" in told(sim)
    done = call(sim, "ask_truth", **ASKED, asks="why you came back alone")
    assert "never write that answer" in done["note"]
    words = "\n".join(ledger_lines(sim.events, DATA))
    assert "answers truly: the miller did" in words and "why you came back alone" in words
    legend_people.settle(sim)
    sim = turn(sim)  # The player's next turn: it is theirs to answer.
    assert "never contradict one" in told(sim) and "Tam asked in return: why you came back alone" in told(sim)
    legend_people.settle(sim)  # The player's own turn is over: the moment has passed.
    assert "asked in return" not in told(sim) and "the miller did" in told(sim)
    assert_replays(sim)


def test_d207_someone_may_not_answer_and_that_is_no_truth() -> None:
    sim = near("a_truth_for_a_truth")
    refusal = {**ASKED, "answered": False}
    assert "gives no answer" in refused(sim, "ask_truth", **refusal)
    call(sim, "ask_truth", **{**refusal, "answer": ""})
    assert not sim.state.truths and "never contradict" not in told(sim)
    assert any("will not say" in line for line in ledger_lines(sim.events, DATA))
    assert "has been used" in refused(sim, "ask_truth", **ASKED)
    call(next_day(sim), "ask_truth", **ASKED)


# Foes Become Friends ----------------------------------------------------------------------------------------


def spared(force: Any) -> Simulation:
    """Split-Ear gave in, in a fight that is over."""
    sim = held("foes_become_friends")
    force(Outcome.SUCCESS)
    call(sim, "start_fight", foes=[WOLF], reason="x")
    while sim.state.fight is not None:
        settle(calm(sim))
    return turn(sim)


def struck(sim: Simulation, foe: dict[str, Any] = MARA) -> list[dict[str, Any]]:
    """The damage of three blows, one an exchange."""
    call(sim, "start_fight", foes=[foe | {"threat": "elite"}], reason="x")
    start = len(sim.events)
    for _ in range(3):
        assert sim.state.fight is not None
        sim.state.fight.foes[0].intent = "strike"
        move(sim, move="attack", stat="vigor", target="f1")
    return of(sim.events[start:], "effect_applied")


def test_d207_a_foe_that_gave_in_halves_the_next_fights_first_two_blows(force: Any) -> None:
    sim = spared(force)
    assert sim.state.friend == "Split-Ear" and "will stand with them in their next fight" in told(sim)
    assert "In your next fight: Split-Ear." in one_talent.summary(sim.state, DATA)["rule"]  # type: ignore[index]
    force(Outcome.FAILURE)
    first, second, third = (d["amount"] for d in struck(sim))
    assert first == second and abs(first * 2 - third) <= 1
    assert [p["name"] for p in of(sim.events, "friend_took")] == ["Split-Ear"] * 2
    assert sim.state.friend is None and "stands with them in this fight" not in told(sim)
    words = "\n".join(ledger_lines(sim.events, DATA)).replace("[bold]", "").replace("[/bold]", "")
    assert "Split-Ear stands with you" in words and "takes part of Mara Voss's blow" in words
    assert_replays(sim)


def test_d207_without_the_talent_a_foe_that_gave_in_just_leaves(force: Any) -> None:
    sim = held("far_eye")
    force(Outcome.SUCCESS)
    call(sim, "start_fight", foes=[WOLF], reason="x")
    while sim.state.fight is not None:
        settle(calm(sim))
    assert sim.state.friend is None


def test_d207_a_friend_never_fights_beside_you_against_itself(force: Any) -> None:
    sim = held("foes_become_friends")
    sim.emit("friend_made", {"name": "Mara Voss", "talent": "Mine"})
    force(Outcome.FAILURE)
    first, _, third = (d["amount"] for d in struck(sim))
    assert first == third and not of(sim.events, "friend_took") and sim.state.friend is None


def test_d207_a_foe_beaten_down_is_no_friend(force: Any) -> None:
    sim = held("foes_become_friends")
    force(Outcome.SUCCESS)
    call(sim, "start_fight", foes=[WOLF], reason="x")
    for _ in range(2):
        assert sim.state.fight is not None
        sim.state.fight.foes[0].intent = "strike"  # A foe on its guard takes no hit.
        move(sim, move="attack", stat="vigor", target="f1")
    assert sim.state.fight is None
    assert sim.state.friend is None


def test_d207_a_grudge_talked_round_stands_with_you_too() -> None:
    sim = warned(MARA, held("foes_become_friends"))
    check_id = call(sim, "request_check", grudge=1, **TALK)["check_id"]
    sim.checks[check_id] = Outcome.SUCCESS
    sim = wait(sim, 1)
    assert sim.state.friend == "Mara Voss"
    assert_replays(sim)


# Chosen by a Beast ------------------------------------------------------------------------------------------


def test_d207_a_beast_that_guards_bonds_with_anyone() -> None:
    plain = held("far_eye")
    plain.state.affinity_values["beast"] = 0
    assert "nothing in this character's" in refused(plain, "offer_beast", kind="marsh wolf", way="fang")
    sim = held("chosen_by_a_beast")
    sim.state.affinity_values["beast"] = 0
    assert "chosen by it whatever they are" in told(sim)
    call(sim, "offer_beast", kind="marsh wolf", way="fang")
    beasts.answer(sim, yes=True)
    assert sim.state.beast is not None and sim.state.beast.way == "hide"  # It guards, whatever was asked.
    assert sim.state.companion is not None and sim.state.companion.beast  # The companion's place.
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF, WOLF | {"name": "Grey"}], reason="x")
    assert sim.state.fight is not None and sim.state.fight.ally is not None
    assert sim.state.fight.ally.style == "hide"


def test_d207_it_is_not_for_someone_a_beast_bonds_with_anyway() -> None:
    state, row = held("far_eye").state, LEGENDS["chosen_by_a_beast"]
    assert DATA.companions is not None and DATA.companions.beast is not None
    needs = DATA.companions.beast.affinity_value
    for value, fits in ((0, True), (needs - 1, True), (needs, False)):
        state.affinity_values["beast"] = value
        assert talent_draw.fits(state, DATA, row) is fits, value


@pytest.mark.parametrize("talent", PEOPLE)
def test_d207_its_rule_reads_plainly(talent: str) -> None:
    row = LEGENDS[talent]
    said = talents.rule(row.kind, dict(row.params))
    assert said.endswith(".") and "{" not in said and "  " not in said

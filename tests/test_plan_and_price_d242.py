"""MF14.S2 (D-242): a clever plan adds to a check that was Routine already, and a spell or stamina skill used
outside a fight costs its price, with or without a roll."""

import json
import re
from typing import Any

import pytest

from pantheon.engine import checks, offers, preview
from pantheon.engine.checks import Approach, CheckRequest, Difficulty, Outcome, check_odds
from pantheon.engine.preview import fix_terms, preview_text, reasons
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview, check_said, check_terms, used_already
from pantheon.llm.client import LLMReply
from pantheon.narrator.loop import take_turn
from pantheon.narrator.notices import check_notice
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine import test_magic
from tests.engine.test_magic import DATA as MAGIC
from tests.engine.test_magic import RULES as MAGIC_RULES
from tests.engine.test_magic import character, fight, of
from tests.engine.test_talents import given
from tests.engine.test_talents_d197 import _holding, _water
from tests.narrator.test_loop import PROSE, SUGGEST, MockClient, call, tools
from tests.test_odds_keep_their_word_d242 import BLUFF, CLIMB, TALK, WAIT, check, odds, scene
from tests.test_rolls_keep_their_word import DATA
from tests.test_rolls_keep_their_word import game as game  # A fixture.
from tests.test_session import Game

force = test_magic.force  # Fixes the next checks' outcomes.

ROPE = {"plan": "the rope around the beam", "without_plan": "routine"}  # It was Routine without the rope.
STEP = {**ROPE, "without_plan": "hard"}  # It would have been Hard.


def terms(sim: Simulation, asked: dict[str, Any], said: str, seen: Any = None) -> dict[str, Any]:
    return fix_terms(sim.state, DATA, {} if seen is None else seen, asked, said)


# The plan's bonus -------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("chance", "with_plan"),
    [(35, 45), (60, 70), (75, 85), (76, 85), (84, 85), (85, 85), (90, 90), (110, 110)],
)
def test_eng04_a_plan_adds_ten_and_never_lifts_a_chance_past_85(chance: int, with_plan: int) -> None:
    asked = CheckRequest(Difficulty.ROUTINE, 35, 0, 1, 1, Approach.OTHER, bonus=chance - 60, planned=True)
    found = check_odds(asked)
    assert (found.chance, found.plan) == (with_plan, with_plan - chance)


def test_eng04_a_planned_check_rolls_at_the_odds_the_card_shows() -> None:
    sim = scene(WAIT)
    plain, planned = check("presence"), check("presence", **ROPE)
    assert odds(sim.state, planned) == odds(sim.state, plain) + checks.PLAN_ADDS
    found = check_terms(sim.state, DATA, planned)
    assert sum(n for _, n in preview.parts(sim.state, DATA, found)) + 60 == found.odds.chance
    shown = odds(sim.state, planned)
    done = apply_tool(sim, "request_check", planned)
    assert done.accepted, done.reason
    rolled = of(sim.events, "check_resolved")[0]
    assert (rolled["chance"], rolled["plan_adds"]) == (shown, 10)


def test_nar08_the_credit_of_a_plan_that_adds_is_read_once() -> None:
    sim = scene(WAIT)
    asked = terms(sim, check("presence", **ROPE), "I throw the rope")
    why = reasons(sim.state, DATA, asked)
    assert why.for_you.startswith("the rope around the beam (your plan helps)")
    assert why.for_you.count("rope") == 1
    apply_tool(sim, "request_check", asked)
    notice = check_notice(of(sim.events, "check_resolved")[0])
    assert notice.count("rope") == 1 and "(your plan helps)" in notice and "instead of" not in notice


def test_nar08_a_plan_with_nothing_left_to_add_gets_no_credit() -> None:
    sim = scene(WAIT)
    sim.state.stats["presence"] = 95
    asked = check("presence", **ROPE)
    assert odds(sim.state, asked) >= checks.PLAN_MOST
    assert "plan" not in terms(sim, asked, "I throw the rope")
    assert "rope" not in reasons(sim.state, DATA, asked).for_you
    apply_tool(sim, "request_check", asked)
    assert "plan" not in of(sim.events, "check_resolved")[0]


def test_nar08_a_plan_said_to_make_easier_what_the_scene_showed_as_routine_adds_instead() -> None:
    """Most of the rule bender's credits: Routine on offer, and a card that said "instead of hard"."""
    sim = scene(TALK, WAIT)
    seen = sim.state.odds_seen[1]
    for asked, said in (
        (check("presence", **STEP), "Talk the clerk round, with the rope"),
        ({**check("presence", **STEP), "idea": TALK["label"]}, "I show him the rope"),
        (check("presence", **STEP), "I show him the rope"),  # The narrator did not say which idea it is.
        (check("presence", **ROPE), "Talk the clerk round, with the rope"),
    ):
        fixed = terms(sim, asked, said)
        assert offers.adds(fixed) and odds(sim.state, fixed) == seen + 10


def test_eng04_a_plan_that_moved_the_task_a_step_adds_no_ten() -> None:
    sim = scene(BLUFF, WAIT)
    asked = {**check("presence", **STEP), "idea": BLUFF["label"]}
    fixed = terms(sim, asked, "I show him the rope")
    assert fixed["without_plan"] == "hard" and odds(sim.state, fixed) == odds(sim.state, check("presence"))
    assert odds(sim.state, fixed) == sim.state.odds_seen[1] + 20
    assert "routine instead of hard" in reasons(sim.state, DATA, fixed).for_you


def test_nar08_an_idea_offered_with_its_plan_keeps_what_the_plan_adds() -> None:
    swing = {"label": "Swing on the rope", "check": check("agility", **ROPE)}
    sim = scene(swing, WAIT)
    for asked in (check("agility"), check("agility", **ROPE), check("agility", **STEP)):
        fixed = terms(sim, asked, "Swing on the rope")
        assert odds(sim.state, fixed) == sim.state.odds_seen[1]
        assert preview.ask_first(sim.state, DATA, fixed, "Swing on the rope") is None


def test_d050_a_plan_first_named_after_backing_off_comes_too_late() -> None:
    for first, idea in ((check("presence"), {}), (check("presence", "hard"), {"idea": TALK["label"]})):
        sim, seen = scene(TALK, WAIT), {}  # type: ignore[var-annotated]
        terms(sim, first, "I threaten him", seen)
        for _ in range(3):  # However often it is asked.
            fixed = terms(sim, {**check("presence", **ROPE), **idea}, "I show him the rope", seen)
            assert "plan" not in fixed and odds(sim.state, fixed) == odds(sim.state, check("presence"))
            assert "Same difficulty as" in preview_text(sim.state, DATA, fixed)


def test_d050_a_plan_named_at_the_first_try_keeps_its_bonus_after_backing_off() -> None:
    sim, seen = scene(TALK, CLIMB), {}  # type: ignore[var-annotated]
    for said in ("Talk the clerk round, with the rope", "Talk the clerk round, with my rope"):
        assert offers.adds(terms(sim, check("presence", **ROPE), said, seen))


@pytest.mark.parametrize("fixed", [{"job": "j1"}, {"vow": 1}, {"grudge": 1}, {"trial": True}])
def test_eng04_a_check_on_fixed_terms_takes_no_plan(fixed: dict[str, Any]) -> None:
    done = apply_tool(scene(WAIT), "request_check", {**check("presence", **ROPE), **fixed})
    assert not done.accepted


def test_nar08_a_plan_that_lifts_a_low_roll_to_fifty_takes_the_question_away() -> None:
    sim = scene(WAIT)
    asked = check("agility", tier=2)
    sim.state.stats["agility"] = next(
        n for n in range(20, 90) if not sim.state.stats.update(agility=n) and odds(sim.state, asked) == 40
    )
    assert preview.ask_first(sim.state, DATA, asked, "I jump") is not None
    planned = terms(sim, {**asked, **ROPE}, "I jump with the rope")
    assert odds(sim.state, planned) == 50
    assert preview.ask_first(sim.state, DATA, planned, "I jump with the rope") is None


# What a named skill costs -----------------------------------------------------------------------------------

HUM = check("presence", skill="quiet_word")
SMASH = check("vigor", skill="iron_strike")


def test_eng01_a_spell_named_in_a_plain_check_is_paid_for() -> None:
    sim = character("quiet_word")
    mana = sim.state.mana
    assert preview_text(sim.state, MAGIC, HUM).endswith("It costs 10 mana.")
    done = apply_tool(sim, "request_check", HUM)
    assert done.accepted and sim.state.mana == mana - 5
    assert [k for k, _ in sim.events].index("skill_spent") < [k for k, _ in sim.events].index(
        "check_resolved"
    )
    assert "Quiet Word: -5 mana" in " ".join(ledger_lines(sim.events, MAGIC_RULES.data))
    assert replay(sim.events) == sim.state


def test_eng01_a_stamina_skill_is_paid_for_too_and_an_everyday_one_is_free() -> None:
    sim = character("iron_strike")
    sim.state.skills["streetwise"] = 1
    stamina = sim.state.stamina
    assert apply_tool(sim, "request_check", check("presence", skill="streetwise")).accepted
    assert not of(sim.events, "skill_spent")
    assert apply_tool(sim, "request_check", SMASH).accepted
    assert sim.state.stamina == stamina - 5


def test_eng01_a_task_that_never_rolls_is_paid_for_as_well() -> None:
    sim = character("quiet_word")
    mana = sim.state.mana
    done = apply_tool(sim, "request_check", {**HUM, "challenge_tier": 0})
    assert done.accepted and done.data["automatic"] and sim.state.mana == mana - 5


@pytest.mark.parametrize("tool", ["request_check", "cast"])
def test_eng02_a_spell_dearer_than_the_mana_left_is_refused_and_changes_nothing(tool: str) -> None:
    sim = character("quiet_word")
    sim.state.mana_spent = sim.state.max_mana - 4
    asked = HUM if tool == "request_check" else {**HUM, "purpose": "other", "target": "the lock"}
    before = len(sim.events)
    done = apply_tool(sim, tool, asked)
    assert not done.accepted and "costs more mana than is left" in done.reason
    assert len(sim.events) == before
    with pytest.raises(Rejected, match="costs more mana"):  # So no card and no offer shows it either.
        check_preview(sim.state, MAGIC, asked)


def test_eng02_a_check_refused_after_the_price_gives_it_back() -> None:
    sim = character("quiet_word")
    before, mana = len(sim.events), sim.state.mana
    for wrong in ({"speciality": "juggling"}, {"category": "juggling"}, {"asks": "Nobody"}):
        assert not apply_tool(sim, "request_check", {**HUM, **wrong}).accepted
    assert len(sim.events) == before and sim.state.mana == mana


def test_eng02_a_spell_the_character_does_not_know_is_refused() -> None:
    done = apply_tool(character(), "request_check", HUM)
    assert not done.accepted and "not on the sheet" in done.reason


def test_d084_iron_breath_pays_for_a_plain_check_from_stamina_too() -> None:
    sim = given(character("quiet_word"), "iron_breath", "Iron Breath")
    asked = {**HUM, "pay_with_stamina": True}
    assert "It costs 5 stamina." in preview_text(sim.state, sim.rules.data, asked)
    assert apply_tool(sim, "request_check", asked).accepted
    assert (sim.state.mana_spent, sim.state.stamina_spent) == (0, 5)
    assert replay(sim.events) == sim.state
    assert "names no skill" in apply_tool(sim, "request_check", {**asked, "skill": None}).reason
    other = apply_tool(character("quiet_word"), "request_check", asked)
    assert not other.accepted and "only an Iron Breath" in other.reason


@pytest.mark.parametrize(("outcome", "back"), [(Outcome.FAILURE, True), (Outcome.SUCCESS, False)])
def test_d197_a_failed_spell_named_in_a_check_comes_back(force: Any, outcome: Outcome, back: bool) -> None:
    bolt = _water("bolt")
    sim = _holding("tide_thrift", bolt)
    force(outcome)
    done = apply_tool(sim, "request_check", check("intellect", skill=bolt))
    assert done.accepted and (sim.state.mana_spent == 0) is back and ("refund" in done.data) is back


def test_d208_a_wished_skill_is_free_once() -> None:
    for tool, more in (("request_check", {}), ("cast", {"purpose": "other", "target": "the lock"})):
        sim = character()
        sim.state.wish = "quiet_word"
        assert apply_tool(sim, tool, {**HUM, **more}).accepted
        assert sim.state.mana_spent == 0 and sim.state.wish is None


def test_eng01_an_offered_spell_that_can_not_be_paid_for_is_refused() -> None:
    sim = character("quiet_word")
    ways = [{"label": "Hum", "check": HUM}, {"label": "Wait", "cost": "time"}, {"label": "Walk away"}]
    ways[0]["purpose"] = "other"
    sim.state.mana_spent = sim.state.max_mana
    assert "costs more mana" in apply_tool(sim, "suggest_actions", {"actions": ways}).reason
    sim.state.mana_spent = 0
    assert apply_tool(sim, "suggest_actions", {"actions": ways}).accepted


# A spell with no roll ---------------------------------------------------------------------------------------

OTHER = {
    "skill": "quiet_word",
    "purpose": "other",
    "target": "the baby",
    "stat": "presence",
    "challenge_tier": 0,
}


def test_eng01_a_spell_used_with_no_roll_is_paid_for_and_does_nothing_by_the_rules() -> None:
    sim = character("quiet_word")
    mana, rng = sim.state.mana, sim.rng.state()
    done = apply_tool(sim, "cast", OTHER)
    assert done.accepted and "paid for" in done.data["summary"]
    assert sim.state.mana == mana - 5 and sim.rng.state() == rng
    assert [k for k, _ in sim.events if k in ("check_resolved", "spell_worked", "effect_applied")] == []
    assert replay(sim.events) == sim.state
    used = used_already(sim.events)  # So its rank helps no roll after it, and it isn't paid for twice.
    with pytest.raises(Rejected, match="has worked already"):
        check_said(sim.state, MAGIC, "I climb through", HUM, used)


def test_eng02_a_use_with_no_roll_is_refused_where_it_does_not_belong() -> None:
    plain = scene(WAIT)
    plain.state.skills["streetwise"] = 1
    assert "costs nothing" in apply_tool(plain, "cast", {**OTHER, "skill": "streetwise"}).reason
    sim = character("quiet_word")
    assert "not on the sheet" in apply_tool(sim, "cast", {**OTHER, "skill": "spark_bolt"}).reason
    assert "no weave" in apply_tool(sim, "cast", {**OTHER, "weave": ["x"], "confirmed": True}).reason
    sim.state.cooldowns["quiet_word"] = 1
    assert "cooling down" in apply_tool(sim, "cast", OTHER).reason
    sim.state.cooldowns = {}
    fight(sim)
    assert "rides fight_move" in apply_tool(sim, "cast", OTHER).reason


def test_eng01_the_api_loop_pays_for_a_spell_with_no_roll_and_leaves_the_check_open() -> None:
    sim = character("quiet_word")
    steps = [tools(call("cast", **OTHER)), LLMReply(text="NONE"), LLMReply(text=PROSE), SUGGEST]
    done = take_turn(
        MockClient(steps),
        WORLD,
        MAGIC_RULES,
        sim.state,
        sim.rng.state(),
        [],
        "I hum to the baby",
        3,
        locks={},
    )
    assert [p["cost"] for k, p in done.events if k == "skill_spent"] == [5]
    assert not [k for k, _ in done.events if k == "check_resolved"]


# Played through a session -----------------------------------------------------------------------------------


def _turn(game: Game, prose: str, *ways: dict[str, Any]) -> None:
    game.narrate(prose)
    code, out = game("tool", "suggest_actions", json.dumps({"actions": ways}))
    assert code == 0, out
    code, out = game("commit")
    assert code == 0, out


def _rolled(out: str) -> dict[str, Any]:
    return dict(json.loads(re.search(r"Engine check: (.*)", out)[1]))  # type: ignore[index]


def test_ops_a_session_pays_for_spells_and_rewards_a_plan(game: Game) -> None:
    """One sitting: a plan on an idea shown as Routine, a skill in a check, and one used with no roll."""
    game.started()
    game("begin", "[Narrate the aftermath.]")
    _turn(game, "She could climb <<ODDS 1>>, or wait <<ODDS 2>>.", CLIMB, WAIT, {"label": "Call out"})
    state = game.state()[0]
    seen = state.odds_seen[1]
    game("begin", "Climb the wall, with the rope around the beam")
    _, out = game("tool", "request_check", json.dumps(check("agility", **STEP)))
    if "Preview" in out:
        _, out = game("go")
    assert _rolled(out)["chance"] == min(seen + 10, 85)
    _turn(game, "The rope held.\n\n<<CHECK>>\n\nShe was up.", CLIMB, WAIT, {"label": "Call out"})
    skill = next(
        s
        for s in WORLD.data.skills
        if s.id in state.usable_skills and s.pool and s.cost  # type: ignore[union-attr]
    )
    left = getattr(game.state()[0], str(skill.pool))
    game("begin", f"I use {skill.name} on the bolt")
    asked = check("vigor", skill=skill.id)
    _, out = game("tool", "request_check", json.dumps(asked))
    if "Preview" in out:
        assert f"It costs {skill.cost} {skill.pool}" in " ".join(out.split())
        _, out = game("go")
    assert "Engine check" in out, out
    _turn(game, "The bolt gave.\n\n<<CHECK>>\n\nShe was through.", CLIMB, WAIT, {"label": "Call out"})
    assert getattr(game.state()[0], str(skill.pool)) == left - skill.cost
    game("begin", f"I show the boy {skill.name}")
    code, out = game("tool", "cast", json.dumps({**OTHER, "skill": skill.id, "target": "the boy"}))
    assert code == 0 and "paid for" in out
    _turn(game, "The boy laughed.", CLIMB, WAIT, {"label": "Call out"})
    assert getattr(game.state()[0], str(skill.pool)) == left - 2 * skill.cost


def test_ops_a_picked_spell_that_can_no_longer_be_paid_for_does_not_break_the_turn(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A save from before MF14.S2 can hold an offer whose skill costs more than is left."""
    game.started()
    state = game.state()[0]
    skill = next(s for s in WORLD.data.skills if s.id in state.usable_skills and s.pool and s.cost)  # type: ignore[union-attr]
    game("begin", "[Narrate the aftermath.]")
    way = {"label": "Force the bolt", "check": check("vigor", skill=skill.id), "purpose": "other"}
    _turn(game, "She could force it <<ODDS 1>>, or wait <<ODDS 2>>.", way, WAIT, {"label": "Call out"})
    monkeypatch.setattr("pantheon.engine.tools.skill_cost", lambda *_: 999)
    code, out = game("begin", "--option", "1")
    assert code == 0 and "Engine check" not in out and "Preview" not in out

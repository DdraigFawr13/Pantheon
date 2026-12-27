"""D-207, MF3.S2.2 (docs/specs/legendary-talents.md): the Legendary Talents that act in a fight. A test
gives one by its id."""

import math
from collections.abc import Callable
from typing import Any

import pytest

from pantheon.engine import affinity, foe_hp, legend_fights, progression, talent_days
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, GrowthOffer, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import Train, apply_tool, check_preview, training_terms
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule
from tests.engine import one_talent
from tests.engine.test_legendary_d207 import days
from tests.engine.test_magic import HOUND, WOLF, force, move, of
from tests.engine.test_talent_moves_d197 import DATA, fight, held, hurt, refused

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.
THIRD = {"name": "Marsh Adder", "tier": 1, "threat": "standard", "person": True}
KIT = ("cinder_shot", "ember_mantle")  # A bolt and a guard.
SUCCESS, TRIUMPH, COST, FAILURE = Outcome.SUCCESS, Outcome.TRIUMPH, Outcome.SUCCESS_AT_COST, Outcome.FAILURE


def struck(sim: Simulation, *intents: str) -> None:
    """Set what each standing foe is about to do."""
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.standing, intents, strict=False):
        foe.intent = intent


def hits(done: dict[str, Any], foe: str = "f1") -> int:
    return sum(int(p["hits"]) for p in of(done["events"], "foe_hit") if p["foe"] == foe)


def rule(sim: Simulation) -> str:
    found = one_talent.summary(sim.state, DATA)
    assert found is not None
    return str(found["rule"])


# Late Wounds ------------------------------------------------------------------------------------------------


def test_d207_late_wounds_hurts_one_turn_late(force: Any) -> None:
    plain, late = fight(held("far_eye"), "strike", "strike"), fight(held("late_wounds"), "strike", "strike")
    force(FAILURE)
    took = move(plain, move="guard")["result"]["damage"]
    first = move(late, move="guard")
    assert took > 0 and first["result"]["damage"] == 0 and late.state.hp == late.state.max_hp
    assert "hurts next turn" in first["result"]["summary"]
    assert "No blow lands" not in first["result"]["summary"]
    due = legend_fights.owed_now(late.state, DATA)
    assert abs(due - took) <= 1 and f"Due next: {due} HP" in rule(late)
    struck(late, "guard", "guard")
    assert move(late, move="guard")["result"]["damage"] == due
    assert legend_fights.owed_now(late.state, DATA) == 0
    assert replay(late.events) == late.state


def test_d207_late_wounds_from_a_fallen_foe_never_hurt(force: Any) -> None:
    sim = fight(held("late_wounds"), "strike", "strike")
    force(FAILURE)
    move(sim, move="guard")
    assert sim.state.fight is not None
    whole, sim.state.fight.foes[0].hits_left = legend_fights.owed_now(sim.state, DATA), 1
    struck(sim, "strike", "guard")  # A guard would take the hit off.
    force(SUCCESS)
    done = move(sim, move="attack", target="f1")
    assert 0 < done["result"]["damage"] <= math.ceil(whole / 2) + 1  # Only the wolf's share.
    assert "Ash Hound's last blow never hurts" in done["result"]["summary"]


@pytest.mark.parametrize("ending", ["won", "fled"])
def test_d207_late_wounds_are_not_paid_when_the_fight_ends(force: Any, ending: str) -> None:
    sim = fight(held("late_wounds"), "strike", foes=(HOUND,))
    force(FAILURE)
    move(sim, move="guard")
    assert sim.state.fight is not None and legend_fights.owed_now(sim.state, DATA) > 0
    sim.state.fight.foes[0].hits_left = 1
    force(SUCCESS)
    done = move(sim, move="attack", target="f1") if ending == "won" else move(sim, move="flee")
    assert done["result"]["fight_over"] and sim.state.hp == sim.state.max_hp
    force(FAILURE)
    fight(sim, "guard", foes=(WOLF,))
    assert move(sim, move="guard")["result"]["damage"] == 0  # Nor in the next fight.


def test_d207_late_wounds_from_before_a_turn_spent_downed_are_past(force: Any) -> None:
    sim = fight(held("late_wounds"), "strike", "strike")
    force(FAILURE)
    move(sim, move="guard")
    assert sim.state.fight is not None
    sim.emit("talent_marked", {"set": {"owed_at": sim.state.fight.exchange - 2}})
    struck(sim, "guard", "guard")
    assert legend_fights.owed_now(sim.state, DATA) == 0
    assert move(sim, move="guard")["result"]["damage"] == 0


def test_d207_late_wounds_still_bring_the_character_down(force: Any) -> None:
    sim = fight(held("late_wounds"), "heavy", "heavy")
    hurt(sim, 95)
    force(FAILURE)
    move(sim, move="guard")
    assert not sim.state.downed
    struck(sim, "guard", "guard")
    move(sim, move="guard")
    assert sim.state.downed


# Never Twice ------------------------------------------------------------------------------------------------


def _bonus(sim: Simulation, **args: Any) -> int:
    state = sim.state
    return dict(legend_fights.check_bonus(state, DATA, args["move"], args.get("skill"))).get("Mine", 0)


def test_d207_never_twice_pays_for_what_is_new_in_the_fight(force: Any) -> None:
    sim = fight(held("never_twice", *KIT), "guard", "guard")
    force(FAILURE)
    shot = {"move": "attack", "target": "f1", "skill": "cinder_shot"}
    fresh = check_preview(sim.state, DATA, {"stat": "intellect", **shot}).chance
    assert _bonus(sim, **shot) == 10
    move(sim, **shot)
    again = check_preview(sim.state, DATA, {"stat": "intellect", **shot}).chance
    assert _bonus(sim, **shot) == -5
    assert fresh is not None and again is not None and fresh - again == 15
    assert _bonus(sim, move="guard") == 10 and _bonus(sim, move="attack") == 10
    move(sim, move="attack", target="f1")  # A plain attack is a move of its own.
    assert _bonus(sim, move="attack") == -5 and _bonus(sim, move="guard") == 10
    sim.emit("fight_ended", {"result": "fled"})
    assert _bonus(sim, **shot) == 0  # Only in a fight.
    fight(sim)
    assert _bonus(sim, **shot) == 10
    assert replay(sim.events) == sim.state


# A Skill for a Life -----------------------------------------------------------------------------------------


def _falling(answer: Callable[[list[str]], str | None] | None, force: Any) -> Simulation:
    sim = held("a_skill_for_a_life", *KIT)
    hurt(sim, 95)
    fight(sim, "heavy", "heavy")
    sim.forget = answer
    force(FAILURE)
    return sim


def test_d207_a_skill_for_a_life_gives_one_up_and_stays_up(force: Any) -> None:
    asked: list[list[str]] = []

    def answer(skills: list[str]) -> str:
        asked.append(skills)
        return "ember_mantle"

    sim = _falling(answer, force)
    sim.state.growth_offer = GrowthOffer(skill="ember_mantle", growth=1, options=["half"], did={})
    done = move(sim, move="guard")
    assert sim.state.growth_offer is None  # What it could grow into goes with it (D-258).
    assert not sim.state.downed and sim.state.hp == math.ceil(sim.state.max_hp * 10 / 100)
    assert set(KIT) <= set(asked[0]) and "streetwise" not in asked[0]  # Fight skills only.
    assert "ember_mantle" not in sim.state.skills and sim.state.forgotten == ["ember_mantle"]
    assert "is forgotten for good" in done["result"]["summary"]
    assert any("forgotten for good" in line for line in ledger_lines(sim.events, DATA))
    hurt(sim, 5)
    struck(sim, "heavy", "heavy")
    move(sim, move="guard")
    assert sim.state.downed and len(asked) == 1  # Once a fight.
    assert replay(sim.events) == sim.state


@pytest.mark.parametrize("answer", [None, lambda _: None, lambda _: "streetwise"])
def test_d207_a_skill_for_a_life_is_only_given_up_by_choice(force: Any, answer: Any) -> None:
    sim = _falling(answer, force)
    before = dict(sim.state.skills)
    move(sim, move="guard")
    assert sim.state.downed and sim.state.skills == before and not sim.state.forgotten


def test_d207_a_forgotten_skill_is_never_learned_again(force: Any) -> None:
    sim = _falling(lambda _: "cinder_shot", force)
    sim.state.affinity_values["flame"] = 40
    move(sim, move="guard")
    sim.emit("fight_ended", {"result": "fled"})
    row = next(s for s in DATA.skills if s.id == "cinder_shot")
    assert affinity.learn_refusal(sim.state, DATA, row, "common") == f"{row.name} was given up for good"
    train = Train(skill="cinder_shot", days=3, reason="again")
    with pytest.raises(Rejected, match="given up for good"):
        training_terms(sim.state, DATA, train, 3, None)
    with pytest.raises(Rejected, match="given up for good"):
        progression._absorb_skill(sim, "cinder_shot", "common")
    assert all("cinder_shot" not in offer for offer in sim.state.skill_offers)
    lent = {s.id for s in talent_days.lendable(sim.state, DATA)}
    assert "cinder_shot" not in lent


# All or Nothing ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("outcome", "times"), [(SUCCESS, 2), (TRIUMPH, 2), (COST, 0), (FAILURE, 0)])
def test_d207_all_or_nothing_doubles_a_clean_hit_or_takes_none(force: Any, outcome: Any, times: int) -> None:
    done = {}
    for called in (False, True):
        sim = fight(held("all_or_nothing"), "strike", "strike", foes=({**HOUND, "threat": "elite"}, WOLF))
        assert sim.state.fight is not None
        sim.state.fight.foes[0].hits_left = 9
        force(outcome)
        done[called] = move(sim, move="attack", target="f1", talent=called)
    plain, all_in = done[False], done[True]
    assert hits(all_in) == hits(plain) * times and (times == 0 or hits(plain) > 0)
    hurts, usual = all_in["result"]["damage"], plain["result"]["damage"]
    assert usual > 0
    if times:
        assert hurts == usual
    else:
        assert abs(hurts - usual * 1.5) <= 1.5


def test_d207_all_or_nothing_needs_more_than_one_hit_left(force: Any) -> None:
    sim = fight(held("all_or_nothing"), "guard", "guard")
    assert sim.state.fight is not None
    force(COST)
    move(sim, move="attack", target="f1", talent=True)
    move(sim, move="attack", target="f1", talent=True)  # As often as the player likes.
    sim.state.fight.foes[0].hits_left = 1
    assert "more than 35 HP left" in refused(sim, move="attack", target="f1", talent=True)
    assert refused(sim, move="guard", talent=True)


# No Wasted Blow ---------------------------------------------------------------------------------------------


def test_d207_no_wasted_blow_keeps_two_misses_for_a_clean_hit(force: Any) -> None:
    sim = fight(held("no_wasted_blow"), "strike", "strike")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 9
    attack = {"move": "attack", "target": "f1"}
    before = move_rule(sim.state, DATA, {**attack, "stat": "might"})
    force(FAILURE)
    for kept in (1, 2, 2):
        sim.state.wounds = 0
        move(sim, **attack)
        assert f"Kept now: {kept * foe_hp.hit(sim.state, DATA)} more HP" in rule(sim)
    force(COST)
    move(sim, **attack)  # Neither a miss nor a clean hit.
    struck(sim, "strike", "strike")
    assert "success takes 35 HP " in before
    assert "success takes 105 HP" in move_rule(sim.state, DATA, {**attack, "stat": "might"})
    force(SUCCESS)
    assert hits(move(sim, **attack)) == 3
    assert hits(move(sim, **attack)) == 1
    assert replay(sim.events).talent_ids == ["no_wasted_blow"]


def test_d207_no_wasted_blow_is_gone_with_the_fight(force: Any) -> None:
    sim = fight(held("no_wasted_blow"), "guard", "guard")
    force(FAILURE)
    move(sim, move="attack", target="f1")
    sim.emit("fight_ended", {"result": "fled"})
    fight(sim, "strike", "strike")
    force(SUCCESS)
    assert hits(move(sim, move="attack", target="f1")) == 1


# Who Is Next ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("talent", "left", "safe"), [("who_is_next", 1, True), ("who_is_next", 2, False),
                                                      ("far_eye", 1, False)])  # fmt: skip
def test_d207_who_is_next_stops_the_rest_after_a_kill(force: Any, talent: str, left: int, safe: bool) -> None:
    sim = fight(held(talent), "strike", "strike", "strike", foes=(HOUND, WOLF, THIRD))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = left
    force(SUCCESS)
    done = move(sim, move="attack", target="f1")
    assert (done["result"]["damage"] == 0) is safe
    assert ("the others hold back this turn" in done["result"]["summary"]) is safe
    struck(sim, "strike", "strike")
    force(FAILURE)
    assert move(sim, move="guard")["result"]["damage"] > 0  # Only that turn.
    assert replay(sim.events).talent_ids == [talent]


# Two at Once ------------------------------------------------------------------------------------------------


def test_d207_two_at_once_takes_two_attacks_before_the_blows(force: Any) -> None:
    sim = fight(
        held("two_at_once", *KIT, "iron_hail"), "strike", "strike", "strike", foes=(HOUND, WOLF, THIRD)
    )
    force(SUCCESS)
    mana, hp = sim.state.mana, sim.state.hp
    first = move(sim, move="attack", target="f1", skill="cinder_shot", talent=True)
    assert first["result"]["second_move"] and sim.state.hp == hp
    assert "the second of the two attacks" in refused(sim, move="guard")
    assert refused(sim, move="attack", target="f2", talent=True)  # Once a fight.
    assert "its own skill" in refused(sim, move="attack", target="f2", skill="cinder_shot")
    assert _bonus(sim, move="attack") == -10
    spent = mana - sim.state.mana
    second = move(sim, move="attack", target="f2", skill="iron_hail")
    assert spent > 0 and mana - sim.state.mana > spent  # Each at its own cost.
    assert hits(first) == 1 and hits(second, "f2") >= 1
    landed = second["result"]["damage"]
    alone = fight(held("two_at_once", *KIT), "strike", foes=(THIRD,))
    force(FAILURE)
    assert landed == move(alone, move="guard")["result"]["damage"] > 0  # Both targets' blows are stopped.
    assert _bonus(sim, move="attack") == 0  # On the second attack only.
    move(sim, move="guard")
    assert "second_move" not in move(sim, move="guard")["result"]
    again = replay(sim.events)
    assert (again.fight and again.fight.talent_marks) == (sim.state.fight and sim.state.fight.talent_marks)
    assert (again.hp, again.mana) == (sim.state.hp, sim.state.mana)


def test_d207_two_at_once_can_always_be_finished_with_plain_attacks(force: Any) -> None:
    sim = fight(held("two_at_once"), "strike", "strike")
    force(COST)
    move(sim, move="attack", target="f1", talent=True)
    assert move(sim, move="attack", target="f1")["result"]["damage"] > 0


def test_d207_two_at_once_ends_the_fight_with_the_last_foe(force: Any) -> None:
    sim = fight(held("two_at_once"), "strike", foes=(HOUND,))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 1
    force(SUCCESS)
    assert move(sim, move="attack", target="f1", talent=True)["result"]["fight_over"]


# Swear It Off -----------------------------------------------------------------------------------------------


def test_d207_swear_it_off_pays_while_it_holds(force: Any) -> None:
    sim = held("swear_it_off", *KIT)
    assert "Nothing is given up yet" in rule(sim)
    fight(sim, "guard", "guard")
    assert _bonus(sim, move="attack") == 0
    with pytest.raises(Rejected, match="outside a fight"):
        legend_fights.swear_off(sim, "guard")
    sim.emit("fight_ended", {"result": "fled"})
    with pytest.raises(Rejected, match="one of: guard"):
        legend_fights.swear_off(sim, "dancing")
    legend_fights.swear_off(sim, "guard")
    assert "Given up now: guarding." in rule(sim)
    with pytest.raises(Rejected, match="sworn off already"):
        legend_fights.swear_off(sim, "flee")
    fight(sim, "guard", "guard")
    assert _bonus(sim, move="attack") == 5
    before = len(sim.events)
    assert "session swear-off break" in refused(sim, move="guard")
    assert len(sim.events) == before  # Never broken by accident.
    force(SUCCESS)
    move(sim, move="attack", target="f1")
    assert replay(sim.events) == sim.state


def test_d207_swear_it_off_broken_is_silent_then_chosen_again(force: Any) -> None:
    sim = held("swear_it_off", *KIT)
    with pytest.raises(Rejected, match="nothing has been sworn off"):
        legend_fights.swear_off(sim, "break")
    legend_fights.swear_off(sim, "guard")
    fight(sim, "guard", "guard")
    legend_fights.swear_off(sim, "break")  # In a fight too: that is when it hurts.
    assert _bonus(sim, move="attack") == 0 and sim.state.sworn_off == ""
    force(SUCCESS)
    move(sim, move="guard")
    sim.emit("fight_ended", {"result": "fled"})
    with pytest.raises(Rejected, match="silent"):
        legend_fights.swear_off(sim, "flee")
    days(sim, 30)
    legend_fights.swear_off(sim, "flee")
    lines = ledger_lines(sim.events, DATA)
    assert any("no more guarding" in x for x in lines) and any("taken up again" in x for x in lines)
    fight(sim)
    assert "swore off running away" in refused(sim, move="flee")
    assert replay(sim.events) == sim.state


def test_d207_swear_it_off_an_affinity_bars_its_skills_everywhere() -> None:
    sim = held("swear_it_off", *KIT)
    sim.state.affinities["flame"], sim.state.affinity_values["flame"] = 1, 20
    assert "flame" in legend_fights.can_swear_off(sim.state, DATA)
    legend_fights.swear_off(sim, "Flame")
    cast = {"skill": "cinder_shot", "purpose": "open", "target": "a door", "stat": "intellect",
            "difficulty": "standard", "challenge_tier": 1, "stakes": "the door"}  # fmt: skip
    outside = apply_tool(sim, "cast", cast)
    assert not outside.accepted and "swore off Flame" in str(outside.reason)
    fight(sim, "guard", "guard")
    assert "swore off Flame" in refused(sim, move="attack", target="f1", skill="cinder_shot")
    assert _bonus(sim, move="attack") == 5


def test_d207_a_new_talent_takes_the_vow_with_it() -> None:
    sim = held("swear_it_off")
    legend_fights.swear_off(sim, "guard")
    sim.emit("talent_swapped", {"from": "swear_it_off", "to": "far_eye"})
    assert sim.state.sworn_off == ""


def test_d207_a_save_from_before_this_reads_the_same() -> None:
    old = GameState().model_dump()
    del old["sworn_off"], old["forgotten"]
    read = GameState.model_validate(old)
    assert read == GameState() and not read.forgotten

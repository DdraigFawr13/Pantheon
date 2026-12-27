"""MF18.S2 (D-256): a character holds several Talents at once. Nothing offers a second one in play yet."""

from typing import Any

import pytest

from pantheon.engine import magic, talent_days, talent_draw, talent_limits, talents, talents_held
from pantheon.engine.checks import Outcome
from pantheon.engine.own.summoning import LIFT_FOE
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, HeldTalent, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.engine.traits import skill_cost
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli import talent_cards, tier_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.fight_cards import fight_card
from tests.engine import one_talent
from tests.engine.own.test_force import use
from tests.engine.test_legendary_d207 import days
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_own import facing
from tests.engine.test_talent_days_d197 import rest
from tests.engine.test_talent_moves_d197 import held, hurt, refused

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture, re-exported for pytest.
SKILLS = {s.id: s for s in DATA.skills}
ENDED = {"exchange": 1, "mana_regen": 0, "stamina_regen": 0, "intents": {}}
OGRE = {"name": "Hill Ogre", "tier": 1, "threat": "elite", "person": True}
BOLT = "spark_bolt"


def adds(sim: Simulation, *more: str) -> Simulation:
    """One Talent more for each id, each from an offer that adds."""
    for talent in more:
        sim.emit("talent_offered", {"options": [talent], "draw": talent_draw.DRAW, "adds": True})
        talents.choose_talent(sim, talent)
    return sim


def several(first: str, *more: str, skills: tuple[str, ...] = (), seed: int = 3) -> Simulation:
    """The first is called "Mine"; the others keep their own names."""
    return adds(held(first, *skills, seed=seed), *more)


def named(sim: Simulation, talent: str) -> talents_held.Held:
    found = talents_held.of_id(sim.state, sim.rules.data, talent)
    assert found is not None
    return found


def shown(sim: Simulation, *intents: str) -> None:
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.foes, intents, strict=True):
        foe.intent = intent


def bonuses(sim: Simulation, move_: str, skill: str | None = None) -> dict[str, int]:
    return dict(magic.bonuses(sim.state, DATA, skill, move_, "f1"))


# One more ---------------------------------------------------------------------------------------------------


def test_d256_an_offer_that_adds_leaves_the_others_held() -> None:
    sim = held("stubborn_heart")
    start = len(sim.events)
    talents.offer_talents(sim, adds=True)
    (offer,) = of(sim.events[start:], "talent_offered")
    assert offer["adds"] is True and "swap" not in offer
    assert len(set(offer["options"])) == 3 and "stubborn_heart" not in offer["options"]
    assert not talents.swap_open(sim.state)
    with pytest.raises(Rejected, match="no swap offer"):
        talents.choose_talent(sim, "keep")
    pick = offer["options"][0]
    talents.choose_talent(sim, pick)
    assert sim.state.talent_ids == ["stubborn_heart", pick] and not sim.state.talent_offers
    assert sim.state.talents[0].name == "Mine" and sim.state.talents[1].name is None
    lines = ledger_lines(sim.events[start:], DATA)
    assert any("one more Talent" in line for line in lines)
    assert replay(sim.events) == sim.state


def test_d256_the_same_talent_is_never_held_twice() -> None:
    sim = held("spite")
    sim.emit("talent_offered", {"options": ["spite"], "adds": True})
    with pytest.raises(Rejected, match="already has"):
        talents.choose_talent(sim, "spite")


def test_d256_who_holds_several_is_owed_no_offer_and_no_swap() -> None:
    sim = several("far_eye", "spite")
    sim.state.fated, sim.state.talent_draw, sim.state.talent_swap_done = True, 0, False
    start = len(sim.events)
    talents.ensure_talent_offer(sim)
    assert not sim.events[start:]
    one_talent.hold(sim.state, "far_eye")  # Alone, from before the Legendaries, it is owed the swap.
    talents.ensure_talent_offer(sim)
    assert of(sim.events[start:], "talent_offered")[0]["swap"] is True


def test_d256_each_is_named_and_the_first_without_a_name_comes_first() -> None:
    sim = several("far_eye", "spite", "second_wind")
    assert [t["name"] for t in talents.summaries(sim.state, DATA)] == ["Mine", "Spite", "Second Wind"]
    talents.name_talent(sim, "Old Anger")
    talents.name_talent(sim, "Long Breath")
    talents.name_talent(sim, "Clear Sight", "Mine")
    assert [t.name for t in sim.state.talents] == ["Clear Sight", "Old Anger", "Long Breath"]
    with pytest.raises(Rejected, match="far_eye, spite, second_wind"):
        talents.name_talent(sim, "Nobody", "unbowed")
    assert replay(sim.events) == sim.state


# Growing ----------------------------------------------------------------------------------------------------


def test_d256_each_gains_its_own_facets_and_a_late_one_catches_up() -> None:
    sim = several("follow_through", "iron_thrift")
    while sim.state.level < 11:
        level_up(sim)
    assert [t.facets for t in sim.state.talents] == [[2], [2]]
    grown = of(sim.events, "talent_facet_gained")
    assert [(p["talent"], p["name"]) for p in grown] == [
        ("follow_through", "Mine"),
        ("iron_thrift", "Iron Thrift"),
    ]
    adds(sim, "turned_edge")
    assert sim.state.talents[2].facets == [2]
    assert replay(sim.events) == sim.state


def test_d256_a_talent_grows_each_way_once() -> None:
    sim = several("far_eye", "spite")
    talents.grow(sim, "spite", 2)
    talents.grow(sim, "spite", 1)
    assert [t.ways for t in sim.state.talents] == [[], [2, 1]]
    with pytest.raises(Rejected, match="grown that way already"):
        talents.grow(sim, "spite", 2)
    with pytest.raises(Rejected, match="way 1 or 2"):
        talents.grow(sim, "spite", 3)
    with pytest.raises(Rejected, match="far_eye, spite"):
        talents.grow(sim, "unbowed", 1)
    assert any("Spite grows" in line for line in ledger_lines(sim.events, DATA))
    assert replay(sim.events) == sim.state


# Several of one kind ----------------------------------------------------------------------------------------


def test_d256_free_skill_uses_add_up_one_talent_at_a_time(force: Any) -> None:
    sim = fight(several("opening_spark", "ready_hands", skills=(BOLT,)), "strike", "strike")
    force(Outcome.FAILURE)
    paid = []
    for _ in range(3):
        sim.state.cooldowns.clear()
        (spent,) = of(move(sim, move="attack", target="f1", skill=BOLT)["events"], "skill_spent")
        paid.append((spent.get("talent"), spent["cost"] == 0))
    assert paid == [("opening_spark", True), ("ready_hands", True), (None, False)]


def test_d256_last_stands_save_once_each(force: Any) -> None:
    sim = several("stubborn_heart", "spite")
    force(Outcome.FAILURE)
    sim.emit("effect_applied", {"kind": "damage", "amount": sim.state.hp - 3, "source": "x", "reason": "x"})
    fight(sim, "heavy", foes=(OGRE,))
    for talent in ("stubborn_heart", "spite"):
        shown(sim, "heavy")
        (saved,) = of(move(sim, move="guard")["events"], "last_stand")
        assert saved["talent"] == talent and sim.state.hp == 1
    shown(sim, "heavy")
    assert not of(move(sim, move="guard")["events"], "last_stand") and sim.state.downed


def test_d256_marks_last_longer_for_each(force: Any) -> None:
    lasts = []
    for more in ((), ("long_hold",), ("long_hold", "lasting_mark")):
        sim = held("far_eye", "rime_dart")
        fight(adds(sim, *more), "guard", "guard")
        force(Outcome.SUCCESS)
        done = move(sim, move="attack", target="f1", skill="rime_dart")
        lasts.append(of(done["events"], "condition_applied")[0]["exchanges"])
    assert lasts == [lasts[0], lasts[0] + 1, lasts[0] + 2]


def test_d256_streaks_run_apart_and_both_add_to_a_roll(force: Any) -> None:
    sim = fight(several("follow_through", "rolling_stone", skills=("rock_fist",)), "guard", foes=(OGRE,))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1")
    assert bonuses(sim, "attack")["Mine"] == 5 and "Rolling Stone" not in bonuses(sim, "attack")
    sim.state.cooldowns.clear()
    move(sim, move="attack", target="f1", skill="rock_fist")
    assert (bonuses(sim, "guard")["Mine"], bonuses(sim, "guard")["Rolling Stone"]) == (10, 5)
    force(Outcome.FAILURE)
    move(sim, move="attack", target="f1")
    assert not {"Mine", "Rolling Stone"} & {*bonuses(sim, "guard")}


def test_d256_of_two_cuts_to_a_repeated_form_the_larger_counts() -> None:
    sim = fight(several("practised_form", "second_chorus", skills=(BOLT,)), "guard", "guard")
    assert sim.state.fight is not None
    skill, own = SKILLS[BOLT], sim.state.fight.talents
    full = skill_cost(sim.state, DATA, skill)
    for talent in ("practised_form", "second_chorus"):
        own.setdefault(talent, type(sim.state.fight.of_talent(talent))()).echo_form = skill.form
    assert skill_cost(sim.state, DATA, skill) == max(1, full * 50 // 100)


def test_d256_each_gift_has_its_own_use_a_day() -> None:
    sim = several("homeward", "leaning_flame")
    find = {"skill": "gift", "purpose": "find", "target": "the way back", "stat": "resolve"}
    names = []
    for _ in range(2):
        assert apply_tool(sim, "cast", {**find, "challenge_tier": 1}).accepted
        names.append(of(sim.events, "gift_used")[-1]["talent"])
    assert names == ["homeward", "leaning_flame"]
    assert not apply_tool(sim, "cast", {**find, "challenge_tier": 1}).accepted
    days(sim, 1)
    assert apply_tool(sim, "cast", {**find, "challenge_tier": 1}).accepted
    assert replay(sim.events) == sim.state


def test_d256_a_gift_for_one_purpose_goes_before_one_for_any() -> None:
    sim = several("lucky_pockets", "homeward")
    find = {"skill": "gift", "purpose": "find", "target": "the way back", "stat": "resolve"}
    assert apply_tool(sim, "cast", {**find, "challenge_tier": 1}).accepted
    assert of(sim.events, "gift_used")[-1]["talent"] == "homeward"


# Kinds side by side -----------------------------------------------------------------------------------------


def test_d256_a_visiting_affinity_and_a_morning_gift_come_together() -> None:
    sim = several("guest_in_the_blood", "morning_gift")
    for _ in range(3):
        rest(sim)
        state = sim.state
        assert state.guest is not None and state.guest_skills and state.morning_skill is not None
        assert state.morning_skill not in state.guest_skills
        assert {*state.lent_skills} == {*state.guest_skills, state.morning_skill}
        assert {*state.lent_skills} <= {*state.usable_skills}
    assert replay(sim.events) == sim.state


def test_d256_a_silent_one_leaves_the_others_at_work() -> None:
    sim = several("swear_it_off", "far_eye", "always_another_way")
    talent_limits.silence(sim, named(sim, "swear_it_off"))
    talent_limits.spend(sim, named(sim, "always_another_way"))
    assert [t.id for t in talents_held.working(sim.state, DATA)] == ["far_eye", "always_another_way"]
    assert "silent" in str(talents.refusal(sim.state, DATA, "swear_off"))
    assert "has been used" in str(talents.refusal(sim.state, DATA, "another_way"))
    assert [t.spent_on is None for t in sim.state.talents] == [True, True, False]
    assert replay(sim.events) == sim.state


def test_d256_a_fight_that_ends_clears_what_each_kept(force: Any) -> None:
    sim = fight(several("follow_through", "opening_spark", skills=(BOLT,)), "guard", foes=(HOUND,))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1", skill=BOLT)
    assert sim.state.fight is not None and {*sim.state.fight.talents} == {"follow_through", "opening_spark"}
    sim.emit("fight_ended", {"result": "fled"})
    fight(sim, "guard", foes=(HOUND,))
    assert sim.state.fight is not None and sim.state.fight.talents == {}


# Calling on one ---------------------------------------------------------------------------------------------


def test_d256_which_talent_is_needed_only_when_two_could_go_with_the_move(force: Any) -> None:
    sim = fight(several("cornered_wolf", "quiet_exit", "take_the_hit"), "strike", "strike")
    hurt(sim, 55)
    force(Outcome.FAILURE)
    args = {"move": "attack", "target": "f1", "talent": True}
    why = refused(sim, **args)
    assert "which_talent" in why and "cornered_wolf" in why and "take_the_hit" in why
    assert "quiet_exit" not in why  # It goes with fleeing alone.
    assert "Talents are" in refused(sim, **args, which_talent="spite")
    assert "talent: true" in refused(sim, move="attack", target="f1", which_talent="cornered_wolf")
    done = move(sim, **args, which_talent="cornered_wolf")
    assert done["result"]["outcome"] == "success"
    assert [p["talent"] for p in of(done["events"], "talent_used")] == ["cornered_wolf"]
    assert "spent for this fight" in refused(sim, **args, which_talent="cornered_wolf")
    fled = move(sim, move="flee", talent=True)  # Only one goes with it, so it needs no name.
    assert [p["talent"] for p in of(fled["events"], "talent_used")] == ["quiet_exit"]
    assert replay(sim.events) == sim.state


def test_d256_a_talent_that_works_by_itself_cannot_be_called_on() -> None:
    sim = fight(several("cornered_wolf", "far_eye"), "strike", "strike")
    args = {"move": "attack", "target": "f1", "talent": True}
    assert "not one to call on" in refused(sim, **args, which_talent="far_eye")
    odds = check_preview(sim.state, DATA, {"stat": "vigor", "move": "attack", "target": "f1"})
    assert odds.chance is not None


def test_d256_an_attack_twice_over_is_the_called_one_alone(force: Any) -> None:
    """Two at Once and All or Nothing both ride an attack; the one named is the one that works."""
    force(Outcome.SUCCESS)
    args = {"move": "attack", "target": "f1", "talent": True}
    twice = fight(several("two_at_once", "all_or_nothing"), "guard", foes=(OGRE,))
    done = move(twice, **args, which_talent="two_at_once")
    assert done["result"].get("second_move") and twice.state.fight is not None
    double = fight(several("two_at_once", "all_or_nothing"), "strike", foes=(OGRE,))
    done = move(double, **args, which_talent="all_or_nothing")
    assert done["result"]["hits"] == 2 and not done["result"].get("second_move")


def test_d256_the_card_of_a_spell_let_go_knows_which_talent_lets_it() -> None:
    sim = several("spell_in_hand", "take_the_hit", skills=("rime_dart",))
    talent_days.hold(sim, "rime_dart")
    fight(sim, "strike", "strike")
    args = {"move": "attack", "target": "f1", "stat": "intellect", "skill": "rime_dart", "talent": True}
    assert fight_card(sim.state, sim.rules, {**args, "which_talent": "spell_in_hand"}) is not None
    assert fight_card(sim.state, sim.rules, {**args, "which_talent": "take_the_hit"}) is None


# Loose Magic's other half ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "how", "choice"),
    [
        ("thin", "flee", "its plan"),
        ("carry_a_voice", "flee", None),
        ("winged_guardian", "guard", LIFT_FOE),
    ],
)
def test_d256_a_skill_whose_foe_loose_magic_has_just_beaten_does_nothing(
    force: Any, monkeypatch: pytest.MonkeyPatch, skill: str, how: str, choice: str | None
) -> None:
    """The Talent goes first, and its stray spark may be all that the last foe had left."""
    assert DATA.talents is not None and DATA.talents.wild[0].does == "hit"
    sim = facing(skill, hits=1)
    one_talent.hold(sim.state, "loose_magic")
    monkeypatch.setattr(RngStreams, "roll", lambda *_: 1)
    force(Outcome.SUCCESS)
    more = {"choice": choice} if choice else {}
    done = use(sim, skill, how, target="f1", **more)
    assert of(done["events"], "wild_rolled")
    assert sim.state.fight is None  # Won, also by Carry a Voice, which comes before the turn's own move.


# What is shown ----------------------------------------------------------------------------------------------


def test_d256_the_narrator_sees_one_as_before_and_several_as_a_list() -> None:
    one = state_view(held("homeward").state, DATA)
    assert one["talent"]["name"] == "Mine" and "id" not in one["talent"] and "talents" not in one
    view = state_view(several("homeward", "cornered_wolf").state, DATA)
    assert "talent" not in view
    assert [(t["id"], t["name"]) for t in view["talents"]] == [
        ("homeward", "Mine"),
        ("cornered_wolf", "Cornered Wolf"),
    ]
    assert view["talents"][0]["gift_uses_left_today"] == 1


def test_d256_each_has_a_card_and_the_next_tier_names_those_that_grow() -> None:
    sim = several("follow_through", "swear_it_off", "iron_thrift")
    views = talent_cards.talent_views(sim.state, DATA)
    assert [v["name"] for v in views] == ["Mine", "Swear It Off", "Iron Thrift"]
    assert all(v["about"]["lead"] for v in views)
    assert "Mine and Iron Thrift get stronger." in tier_cards.next_tier(sim.state, DATA)
    assert "Your Talent gets stronger." in tier_cards.next_tier(held("follow_through").state, DATA)


# Older saves ------------------------------------------------------------------------------------------------


def test_d256_events_from_when_a_character_held_one_alone_replay() -> None:
    """As they stand in saves made before: they do not say which Talent they are about."""
    state = replay(
        [
            ("talent_chosen", {"talent": "follow_through", "name": "x", "rarity": "uncommon"}),
            ("talent_named", {"name": "Mine"}),
            ("talent_facet_gained", {"tier": 2, "params": {}}),
            ("gift_used", {"purpose": "find", "target": "x"}),
            ("fight_started", {"foes": []}),
            ("exchange_ended", {**ENDED, "talent": {"streak": 5}}),
        ]
    )
    (only,) = state.talents
    assert (only.id, only.name, only.facets, only.used) == ("follow_through", "Mine", [2], 1)
    assert one_talent.mark(state).streak == 5


def test_d256_an_event_about_a_talent_nobody_holds_is_an_error() -> None:
    state = GameState(talents=[HeldTalent(id="far_eye"), HeldTalent(id="spite")])
    for payload in ({"name": "Mine"}, {"name": "Mine", "talent": "unbowed"}):
        with pytest.raises(ValueError, match="does not hold"):
            replay([("talent_named", payload)], state)

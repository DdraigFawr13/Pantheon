"""D-208, MF4.S4 (docs/specs/rare-abilities.md): the rare skills about people and the world."""

import math
from typing import Any

import pytest

from pantheon.engine import combat, companion, grudges, rare, rare_field, rare_story, trust
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.due import mark_due
from pantheon.engine.rare import RareUse
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_terms
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_companion import battle, intents, joined, now, rig
from tests.engine.test_grudges import wait, warned
from tests.engine.test_magic import of
from tests.engine.test_oath_levels import _sworn
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_settle import MARA, WOLF, calm, fight
from tests.engine.test_trust import deed, meet, next_day, who

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).


def use(sim: Simulation, skill: str, **args: str) -> str:
    return str(rare_story.HANDLERS[skill].use(sim, RareUse(skill=skill, **args))["summary"])


def wont(sim: Simulation, skill: str, **args: str) -> str:
    before = len(sim.events)
    with pytest.raises(Rejected) as why:
        rare_story.HANDLERS[skill].use(sim, RareUse(skill=skill, **args))
    assert len(sim.events) == before  # A refusal changes nothing (ENG-02).
    return str(why.value)


def able(sim: Simulation, skill: str, *, ready: bool = True) -> Simulation:
    """Someone who has found it."""
    sim.state.rare_known, sim.state.rare_ready = [skill], [skill] if ready else []
    return sim


def told(sim: Simulation) -> str:
    return due_material(sim.state, WORLD)


def won(foe: dict[str, Any] = WOLF, sim: Simulation | None = None) -> Simulation:
    """A fight against this one foe, won."""
    sim = fight(foe, sim=sim)
    assert sim.state.fight is not None
    up = sim.state.fight.foes[0]
    sim.emit(
        "foe_hit",
        {"foe": up.id, "name": up.name, "hits": up.hits_left, "damage": up.hp, "source": "x", "tag": "x"},
    )
    resolve_exchange(sim, "rare", None, None, done={"summary": ""})
    assert sim.state.fight is None
    return turn(sim)


def test_d208_a_save_from_before_reads_and_nothing_held_means_no_lines() -> None:
    old = GameState().model_dump()
    del old["wonders"]
    state = GameState.model_validate(old)
    assert rare_story.lines(state, DATA) == [] and rare_story.rows(state, DATA) == {}
    assert rare_story.light_shut(state) and "come_to_light" not in turn_tools(state, "x", narrated=True)


# The shared call --------------------------------------------------------------------------------------------


def test_d208_all_eleven_are_in_play() -> None:
    assert DATA.rare_skills is not None
    live = {s.id for s in DATA.rare_skills.skills if s.live}
    assert len(rare_story.HANDLERS) == 15 and set(rare_story.HANDLERS) <= live
    assert set(rare_story.ASKS) == set(rare_story.HANDLERS)
    assert "Ride the Wind takes target" in told(able(make(), "ride_the_wind"))


def test_d208_the_call_counts_the_use_and_a_second_waits() -> None:
    sim = able(meet("friendly"), "take_a_memory")
    call(sim, "use_rare_skill", skill="take_a_memory", target="Tam", words="my face")
    assert "again in 7 days" in refused(
        sim, "use_rare_skill", skill="take_a_memory", target="Tam", words="my name"
    )
    assert who(sim).taken == ["my face"]


def test_d208_thawing_costs_no_use_and_works_though_the_skill_is_not_ready() -> None:
    sim = able(make(), "frozen_sleep")
    call(sim, "use_rare_skill", skill="frozen_sleep", target="the cup")
    able(sim, "frozen_sleep", ready=False)
    assert "not ready" in refused(sim, "use_rare_skill", skill="frozen_sleep", target="a rose")
    call(sim, "use_rare_skill", skill="frozen_sleep", target="The cup")
    assert sim.state.wonders.ice is None and len(of(sim.events, "rare_used")) == 1


def test_d208_the_bottle_breaks_on_top_of_a_move() -> None:
    sim = able(won(sim=make()), "bottle_a_foe")
    call(sim, "use_rare_skill", skill="bottle_a_foe", target="Split-Ear")
    sim = able(fight({**WOLF, "name": "Grey Muzzle"}, sim=turn(sim)), "bottle_a_foe", ready=False)
    call(sim, "fight_move", move="guard", stat="vigor", rare={"skill": "bottle_a_foe"})
    assert of(sim.events, "check_resolved") and sim.state.wonders.bottle is None
    assert not of(sim.events, "rare_used")


def test_d208_false_death_ends_the_fight_and_the_move_it_rode_is_never_made() -> None:
    sim = able(fight(WOLF), "false_death")
    call(sim, "fight_move", move="attack", stat="vigor", target="f1", rare={"skill": "false_death"})
    assert sim.state.fight is None and rare_story.thought_dead(sim.state)
    assert not of(sim.events, "check_resolved") and of(sim.events, "rare_used")
    assert "in 7 days" in refused(sim, "use_rare_skill", skill="false_death")


def test_d208_a_giant_still_wanders_off_when_false_death_ends_the_fight() -> None:
    sim = fight(WOLF, sim=make())
    rare.mark(sim, {rare_field.GIANT: 1})
    before = len(sim.state.hooks)
    use(sim, "false_death")
    assert sim.state.fight is None and len(sim.state.hooks) == before + 1


# Frozen Sleep -----------------------------------------------------------------------------------------------


def test_d208_frozen_sleep_stops_a_persons_time_and_their_promise_waits() -> None:
    sim = meet("friendly")
    bring = {"description": "Tam waits", "due_condition": "soon", "source_choice": "x", "who": "Tam"}
    call(sim, "register_hook", **bring, wants="the rope", promise="bring the rope", days=3)
    sim = turn(sim)
    use(sim, "frozen_sleep", target="Tam")
    assert "Tam is in ice" in told(sim)
    assert "in the ice" in refused(
        sim, "remember_deed", npc="Tam", kind="help", deed="You sang to them", how="saw"
    )
    sim = next_day(sim, 10)
    assert not sim.state.hooks[-1].resolved and not who(sim).deeds
    rare_story.thaw(sim)
    assert sim.state.hooks[-1].deadline_day == 13 and sim.state.wonders.ice is None
    sim = next_day(sim, 4)
    assert sim.state.hooks[-1].resolved  # The rest of the time ran on once it thawed.
    assert_replays(sim)


def test_d208_frozen_sleep_holds_one_thing_and_nothing_that_resists() -> None:
    sim = meet("hostile")
    assert "resist" in wont(sim, "frozen_sleep", target="Tam")
    assert "themselves" in wont(sim, "frozen_sleep", target="me")
    use(sim, "frozen_sleep", target="the poisoned cup")
    assert "thaw that first" in wont(sim, "frozen_sleep", target="a rose")
    assert "the poisoned cup is in the ice" in rare_story.rows(sim.state, DATA)["frozen_sleep"]
    assert_replays(sim)


def test_d208_frozen_sleep_a_due_thread_waits_with_what_it_is_about() -> None:
    sim = make()
    hook = {"description": "The cup spoils", "due_condition": "tomorrow", "source_choice": "x"}
    call(sim, "register_hook", **hook, due="day >= 1")
    sim = turn(sim)
    use(sim, "frozen_sleep", target="the cup", other=str(sim.state.hooks[-1].id))
    sim = next_day(sim, 3)
    mark_due(sim)
    assert sim.state.hooks[-1].due_day is None
    rare_story.thaw(sim)
    mark_due(sim)
    assert sim.state.hooks[-1].due_day == 3
    assert_replays(sim)


def test_d208_frozen_sleep_takes_a_companion_from_the_characters_side() -> None:
    sim = joined()
    use(sim, "frozen_sleep", target="Tam")
    assert companion.with_you(sim.state) is None and not who(sim).gone
    assert any("sleep in the ice" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)


# Ride the Wind ----------------------------------------------------------------------------------------------


def test_d208_ride_the_wind_crosses_a_days_road_in_an_hour_and_no_fight_finds_them() -> None:
    sim = make()
    before = sim.state.minutes
    use(sim, "ride_the_wind", target="The Tallyhouse of Brannock")
    assert sim.state.place == "tallyhouse_of_brannock" and sim.state.minutes == before + 60
    assert "nothing on the road" in refused(sim, "start_fight", foes=[WOLF], reason="x")
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF], reason="x")
    assert_replays(sim)


def test_d208_ride_the_wind_reaches_a_days_road_and_no_further() -> None:
    sim = make()
    assert "more than a day" in wont(sim, "ride_the_wind", target="Saltmere")
    assert "no known place" in wont(sim, "ride_the_wind", target="Nowhere")
    assert "not in a fight" in wont(fight(WOLF), "ride_the_wind", target="Greywater Shrine")


# Send Your Shadow -------------------------------------------------------------------------------------------


def test_d208_a_shadow_sent_comes_back_in_six_hours_and_is_told_of_once() -> None:
    sim = make()
    assert "one of" in wont(sim, "send_your_shadow", target="Tam", choice="kill")
    use(sim, "send_your_shadow", target="the reeve", choice="follow")
    assert "Tell nothing of what it finds" in told(sim)
    assert "still away" in wont(sim, "send_your_shadow", target="the reeve", choice="listen")
    sim = turn(sim)
    call(sim, "advance_time", span="hours", count=6, reason="waiting")
    rare_story.settle(sim)
    sim = turn(sim)
    assert "The shadow is back from following the reeve" in told(sim)
    rare_story.settle(sim)
    assert sim.state.wonders.errand is None
    assert_replays(sim)


def test_d208_shadow_skills_are_weaker_while_the_shadow_is_away() -> None:
    skill = next(s.id for s in DATA.skills if s.affinities == ("shadow",) or list(s.affinities) == ["shadow"])
    other = next(s.id for s in DATA.skills if list(s.affinities) == ["flame"])
    sim = make()
    sim.state.skills |= {skill: 1, other: 1}  # Nobody uses a spell they don't know (D-242).
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1}

    def labels(name: str) -> list[str]:
        return [label for label, _ in check_terms(sim.state, DATA, {**check, "skill": name}).found]

    assert "No shadow" not in labels(skill)
    use(sim, "send_your_shadow", target="the reeve", choice="listen")
    assert "No shadow" in labels(skill) and "No shadow" not in labels(other)


# Move a Wound -----------------------------------------------------------------------------------------------


def hurt(sim: Simulation) -> Simulation:
    combat.injure_stat(sim, "agility", "a fall")
    return turn(sim)


def test_d208_an_injury_moves_into_a_foe_beaten_today() -> None:
    sim = won(sim=make())
    agility = sim.state.stats["agility"]
    sim = hurt(sim)
    assert "not someone" in wont(sim, "move_a_wound", target="me", other="Grey Muzzle")
    use(sim, "move_a_wound", target="me", other="Split-Ear")
    assert sim.state.injuries == [] and sim.state.stats["agility"] == agility
    assert_replays(sim)


def test_d208_a_foe_beaten_yesterday_can_take_no_wound() -> None:
    sim = next_day(hurt(won(sim=make())))
    assert "not someone" in wont(sim, "move_a_wound", target="me", other="Split-Ear")


def test_d208_only_the_willing_carry_a_wound_and_it_lays_them_low() -> None:
    sim = hurt(meet("neutral"))
    assert "not willing" in wont(sim, "move_a_wound", target="me", other="Tam")
    sim = hurt(meet("friendly"))
    use(sim, "move_a_wound", target="me", other="Tam")
    assert not sim.state.injuries and who(sim).hurt_until == sim.state.day + rare_story.WOUND_DAYS
    assert "Tam carries what was moved into them" in told(sim)
    assert_replays(sim)


def test_d208_a_wound_taken_on_oneself_is_an_injury_and_a_help_remembered() -> None:
    sim = meet("neutral")
    use(sim, "move_a_wound", target="Tam", other="me", words="the grey fever")
    assert len(sim.state.injuries) == 1 and who(sim).trust > 0 and who(sim).deeds[-1].kind == "help"
    assert "from one living thing into another" in wont(sim, "move_a_wound", target="me", other="me")
    assert_replays(sim)


# False Death ------------------------------------------------------------------------------------------------


def test_d208_false_death_ends_a_fight_with_nothing_taken_and_no_grudge() -> None:
    sim = fight(WOLF)
    before = (sim.state.purse_cp, dict(sim.state.inventory), sim.state.hp)
    use(sim, "false_death")
    assert sim.state.fight is None and not sim.state.grudges
    assert (sim.state.purse_cp, sim.state.inventory, sim.state.hp) == before
    assert "already" in wont(sim, "false_death")
    assert_replays(sim)


def test_d208_whoever_hunts_the_character_stops_until_someone_sees_them_alive() -> None:
    sim = warned()
    sim = turn(sim)
    call(sim, "introduce_npc", name="Tam", role="rifter", tier=1, disposition="neutral")
    sim = turn(sim)
    use(sim, "false_death")
    assert sim.state.grudges[0].hook_id is None
    for _ in range(4):
        sim = wait(sim, 10)
    assert sim.state.grudges[0].hook_id is None and "thinks the character is dead" in told(sim)
    assert "come_to_light" in turn_tools(sim.state, "x", narrated=True, checked=True)
    deed(sim, "help", "You carried their pack")
    assert not rare_story.thought_dead(sim.state)
    grudges.refresh(sim)
    assert sim.state.grudges[0].hook_id is not None
    assert_replays(sim)


def test_d208_word_of_a_deed_shows_nobody_alive_but_asking_does() -> None:
    sim = meet("friendly")
    use(sim, "false_death")
    call(sim, "remember_deed", npc="Tam", kind="help", deed="You left them your coat", how="told")
    assert rare_story.thought_dead(sim.state)
    ask = {"stat": "presence", "difficulty": "routine", "challenge_tier": 1, "asks": "Tam"}
    call(sim, "request_check", **ask)
    assert not rare_story.thought_dead(sim.state)


def test_d208_a_companion_always_knew() -> None:
    sim = joined()
    use(sim, "false_death")
    assert "always knew" in refused(sim, "come_to_light", what="false_death", npc="Tam")


# Take a Memory ----------------------------------------------------------------------------------------------


def test_d208_a_deed_forgotten_takes_back_what_it_did_to_their_trust() -> None:
    sim = meet("neutral")
    deed(sim, "harm", "You sold their boat")
    sim = turn(sim)
    use(sim, "take_a_memory", target="Tam", words="You sold their boat")
    assert who(sim).trust == 0 and not who(sim).deeds
    assert "Tam has forgotten" in told(sim)
    call(turn(sim), "come_to_light", what="memory", npc="Tam")
    assert_replays(sim)


def test_d208_a_memory_found_out_is_a_betrayal() -> None:
    sim = meet("friendly")
    use(sim, "take_a_memory", target="Tam", words="the face of the man at the gate")
    before = who(sim).trust
    sim = turn(sim)
    call(sim, "come_to_light", what="memory", npc="Tam")
    assert who(sim).betrayed and who(sim).trust == before + trust.SIZES["betrayal"] and not who(sim).taken
    assert "no memory" in refused(sim, "come_to_light", what="memory", npc="Tam")
    assert_replays(sim)


def test_d208_a_betrayal_forgotten_is_one_no_longer() -> None:
    sim = meet("friendly")
    start = who(sim).trust
    deed(sim, "betrayal", "You sold their name")
    sim = turn(sim)
    use(sim, "take_a_memory", target="Tam", words="sold their name")
    assert not who(sim).betrayed and who(sim).trust == start
    assert_replays(sim)


def test_d208_a_debt_forgotten_is_owed_no_more() -> None:
    sim = meet("neutral")
    owed = {"description": "Tam waits", "due_condition": "soon", "source_choice": "x", "who": "Tam"}
    call(sim, "register_hook", **owed, wants="their silver", promise="pay back the silver")
    sim = turn(sim)
    use(sim, "take_a_memory", target="Tam", words="pay back the silver")
    assert sim.state.hooks[-1].resolved and not who(sim).deeds
    assert_replays(sim)


def test_d208_someone_who_forgets_the_fight_holds_no_grudge() -> None:
    sim = warned(MARA)
    text = who(sim, "Mara Voss").deeds[0].text
    use(sim, "take_a_memory", target="Mara Voss", words=text)
    assert not sim.state.grudges
    assert any("no longer knows" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)


# Blood Kin --------------------------------------------------------------------------------------------------


def kindred(sim: Simulation) -> Simulation:
    use(sim, "blood_kin", target="Tam")
    return sim


def test_d208_kin_must_be_willing_and_there_is_one() -> None:
    assert "only someone friendly" in wont(meet("neutral"), "blood_kin", target="Tam")
    sim = kindred(meet("friendly"))
    assert "Blood Kin: Tam is in The Ford Reaches, well" in told(sim)
    call(sim, "introduce_npc", name="Ulla", role="rifter", tier=1, disposition="friendly")
    use(sim, "blood_kin", target="Ulla")
    assert sim.state.wonders.kin == who(sim, "Ulla").id
    sim.emit("disposition_changed", {"id": "ulla", "npc": "Ulla", "from": "friendly", "to": "wary"})
    rare_story.settle(sim)
    assert sim.state.wonders.kin is None
    assert_replays(sim)


def low(sim: Simulation, hp: int) -> None:
    lost = {"kind": "damage", "amount": sim.state.hp - hp, "source": "exchange", "reason": "x"}
    sim.emit("effect_applied", lost)


def test_d208_a_blow_that_would_down_the_character_is_halved_and_lays_the_kin_low() -> None:
    sim = fight(WOLF, sim=kindred(meet("friendly")))
    amount = 10
    low(sim, 8)
    assert combat._lose(sim, amount, "exchange", "x") == 5
    assert sim.state.hp == 3 and not sim.state.downed
    assert who(sim).hurt_until == sim.state.day + rare_story.KIN_HURT_DAYS
    combat._lose(sim, amount, "exchange", "x")
    assert sim.state.downed  # Hurt, they can take no more.
    again = replay([*getattr(sim, "history", []), *sim.events])
    assert again.fight is not None  # `calm` set the foe's intent by hand; all the rest replays.
    assert again.model_copy(update={"fight": sim.state.fight}) == sim.state


def test_d208_kin_spend_nothing_on_a_blow_half_of_which_is_still_too_much() -> None:
    sim = fight(WOLF, sim=kindred(meet("friendly")))
    low(sim, 4)
    combat._lose(sim, 20, "exchange", "x")
    assert sim.state.downed and who(sim).hurt_until is None


def test_d208_the_character_takes_half_of_the_blow_that_would_fell_their_kin() -> None:
    sim = battle()
    sim.state.wonders.kin = who(sim).id
    ally = now(sim).ally
    assert ally is not None
    ally.hits_left = 1
    intents(sim, *("strike" if n == 0 else "guard" for n in range(len(now(sim).foes))))
    rig(sim, 1)
    hp = sim.state.hp
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert ally.hits_left == 1 and sim.state.hp < hp
    assert [p["how"] for p in of(sim.events, "companion_spared")] == ["kin"]


# One More Day -----------------------------------------------------------------------------------------------


def test_d208_the_dead_live_until_dawn_and_never_twice() -> None:
    sim = meet("friendly")
    use(sim, "one_more_day", target="Tam")
    assert "was dead and lives until the next dawn" in told(sim) and not who(sim).gone
    sim = next_day(sim, 2)
    assert who(sim).gone and who(sim).fate == "dies" and "Tam is dead" in trust.out_of_reach(who(sim))
    assert "one day" in wont(sim, "one_more_day", target="Tam")
    assert "introduce_npc" in wont(sim, "one_more_day", target="Nobody")
    assert_replays(sim)


def test_d208_a_dawn_is_never_less_than_half_a_day_off_and_ice_does_not_stretch_it() -> None:
    state = GameState(minutes=1430)
    assert rare_story.dawn(state) == 2880 and rare_story.dawn(GameState(minutes=600)) == 1440
    sim = meet("friendly")
    use(sim, "one_more_day", target="Tam")
    assert "does not stretch" in wont(sim, "frozen_sleep", target="Tam")


# Everyone Believes ------------------------------------------------------------------------------------------


def test_d208_a_lie_is_believed_until_dawn_and_then_held_against_the_character() -> None:
    sim = meet("friendly")
    before = who(sim).trust
    assert "no digits" in wont(sim, "everyone_believes", words="There are 3 kings")
    use(sim, "everyone_believes", target="Cinder Ford", other="Tam", words="The reeve is dead")
    assert "takes this as true: The reeve is dead" in told(sim)
    sim = next_day(sim, 2)
    assert sim.state.wonders.lie is None and who(sim).trust == before + trust.SIZES["harm"]
    assert "Cinder Ford knows you lied" in sim.state.hooks[-1].shown
    assert_replays(sim)


# Bottle a Foe -----------------------------------------------------------------------------------------------


def test_d208_a_beaten_foe_fights_one_fight_and_then_holds_a_grudge() -> None:
    sim = won(sim=make())
    use(sim, "bottle_a_foe", target="Split-Ear", other="glass bead")
    assert "one at a time" in wont(sim, "bottle_a_foe", target="Split-Ear")
    sim = fight({**WOLF, "name": "Grey Muzzle"}, sim=turn(sim))
    use(sim, "bottle_a_foe")
    assert now(sim).body is not None and now(sim).body.name == "Split-Ear"  # type: ignore[union-attr]
    calm(sim)
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    calm(sim)
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    assert now(sim).foes[0].hits_left == 1  # It strikes every second exchange.
    call(sim, "end_fight", reason="it runs", got_away=False)
    assert [(g.name, g.cause) for g in sim.state.grudges] == [("Split-Ear", "bottled")]
    assert_replays(sim)


def test_d208_only_a_foe_beaten_today_goes_in_the_bottle() -> None:
    assert "nobody" in wont(make(), "bottle_a_foe", target="Split-Ear")
    assert "Split-Ear" in wont(won(sim=make()), "bottle_a_foe", target="Grey Muzzle")
    assert "nobody" in wont(next_day(won(sim=make())), "bottle_a_foe", target="Split-Ear")
    swept = fight(WOLF, {**WOLF, "name": "Grey Muzzle"}, sim=make())
    swept.emit("foes_swept", {"foes": ["f1"], "tag": "x"})
    down = now(swept).foes[1]
    swept.emit(
        "foe_hit",
        {
            "foe": "f2",
            "name": down.name,
            "hits": down.hits_left,
            "damage": down.hp,
            "source": "x",
            "tag": "x",
        },
    )
    resolve_exchange(swept, "rare", None, None, done={"summary": ""})
    assert [b.name for b in swept.state.wonders.beaten] == ["Grey Muzzle"]  # Carried off is not beaten.
    fled = fight(WOLF)
    call(fled, "end_fight", reason="x")
    assert "nobody" in wont(fled, "bottle_a_foe", target="Split-Ear")


# Perfect Poison (MF15.S4, D-247) ----------------------------------------------------------------------------


def test_d247_perfect_poison_waits_for_its_hour_and_is_told_once() -> None:
    sim = make()
    for wrong, why in (
        ({"choice": "madness"}, "sleep"),
        ({"target": ""}, "meant for"),
        ({"other": "soon"}, "a number"),
        ({"other": "0"}, "a number"),
        ({"other": "145"}, "a number"),
    ):
        ask = {"choice": "sleep", "target": "the judge", "other": "10", **wrong}
        assert why in wont(sim, "perfect_poison", **ask)
    use(sim, "perfect_poison", choice="sleep", target="the judge", other="10")
    assert "not worked yet" in wont(sim, "perfect_poison", choice="death", target="a rat", other="1")
    assert rare_story.rows(sim.state, DATA)["perfect_poison"].endswith("in 10 hours.")
    assert "nothing before its hour" in told(turn(sim))
    call(sim, "advance_time", span="day", reason="travel")
    assert "The hour of Perfect Poison has come" in told(sim) and "can't be woken" in told(sim)
    assert_replays(sim)
    rare_story.settle(sim := turn(sim))
    assert "Perfect Poison" not in told(sim) and sim.state.wonders.brew is None


def test_d247_perfect_poison_is_used_with_the_shared_tool_and_not_in_a_fight() -> None:
    ask = {"choice": "sleep", "target": "the judge", "other": "10"}
    sim = able(make(), "perfect_poison")
    call(sim, "use_rare_skill", skill="perfect_poison", **ask)
    assert sim.state.wonders.brew is not None and of(sim.events, "rare_used")
    assert "fight" in wont(fight(WOLF, sim=make()), "perfect_poison", **ask)


# False Place (MF15.S6, D-247) -------------------------------------------------------------------------------


def test_eng01_false_place_looks_like_another_until_dawn_one_at_a_time() -> None:
    sim = make()
    ask = {"target": "the mill", "words": "a burnt ruin"}
    assert "which place" in wont(sim, "false_place", **{**ask, "target": ""})
    assert "looks like" in wont(sim, "false_place", **{**ask, "words": ""})
    use(sim, "false_place", **ask)
    assert "another place" in wont(sim, "false_place", target="the inn", words="a barn")
    assert rare_story.rows(sim.state, DATA)["false_place"] == "Until dawn, the mill looks like a burnt ruin."
    assert "the mill looks like a burnt ruin" in told(turn(sim))
    call(sim, "advance_time", span="day", reason="travel")
    assert sim.state.wonders.mask is None and of(sim.events, rare_story.PREFIX + "place_shown")
    assert "burnt ruin" not in told(turn(sim))
    assert_replays(sim)
    assert "fight" in wont(fight(WOLF, sim=make()), "false_place", **ask)


# Summon Colossus (MF15.S8, D-247) ---------------------------------------------------------------------------


def test_eng01_a_colossus_does_one_thing_and_goes_home_after_ten_minutes() -> None:
    sim = make()
    ask = {"choice": "break", "target": "the wall of the old keep"}
    assert "one of" in wont(sim, "summon_colossus", **{**ask, "choice": "fight"})
    assert "what it breaks" in wont(sim, "summon_colossus", **{**ask, "target": ""})
    use(sim, "summon_colossus", **ask)
    held = "It is breaking the wall of the old keep."
    assert rare_story.rows(sim.state, DATA)["summon_colossus"] == held
    assert "tall as a tower is breaking the wall of the old keep" in told(turn(sim))
    call(sim, "advance_time", span="hours", reason="travel")
    assert sim.state.wonders.colossus is None and of(sim.events, rare_story.PREFIX + "colossus_left")
    assert "tall as a tower" not in told(turn(sim))
    assert_replays(sim)
    assert "fight" in wont(fight(WOLF, sim=make()), "summon_colossus", **ask)


# Call a Miracle ---------------------------------------------------------------------------------------------

ASK = {"words": "let me live", "other": "carry a lamp to the last grave on the hill"}


def sworn(*foes: dict[str, Any]) -> Simulation:
    """Someone who has sworn and kept the Kept Light, in a fight if foes are named."""
    sim = make()
    sim.state = _sworn("kept_light")
    return fight(*foes, sim=sim) if foes else sim


def god(sim: Simulation) -> str:
    return next(o.god for o in DATA.oaths if o.id == "kept_light")


def test_d208_only_a_god_whose_oath_is_kept_can_be_asked() -> None:
    assert "sworn and kept" in wont(make(), "call_a_miracle", choice="sign", **ASK)
    sim = sworn()
    assert "sworn and kept" in wont(sim, "call_a_miracle", target="drovash", choice="sign", **ASK)
    assert "one of" in wont(sim, "call_a_miracle", choice="gold", **ASK)
    assert "only in a fight" in wont(sim, "call_a_miracle", choice="strike", **ASK)
    assert "no wounds" in wont(sim, "call_a_miracle", choice="mend", **ASK)
    sim.emit("oath_breached", {"oath": "kept_light", "god": god(sim), "by": "x"})
    assert "sworn and kept" in wont(sim, "call_a_miracle", choice="sign", **ASK)


def test_d208_a_miracle_mends_and_the_price_paid_costs_nothing_more() -> None:
    sim = sworn(WOLF)
    low(sim, 1)
    use(sim, "call_a_miracle", choice="mend", **ASK)
    assert sim.state.hp == 1 + math.ceil(sim.state.max_hp * rare_story.MIRACLE_MEND / 100)
    price = sim.state.hooks[-1]
    assert price.miracle == "kept_light" and "carry a lamp" in price.shown
    call(sim, "end_fight", reason="x")
    assert "still waits" in wont(sim, "call_a_miracle", choice="sign", **ASK)
    sim = turn(sim)
    standing = dict(sim.state.standing)
    call(sim, "resolve_petition", hook_id=price.id, granted=True, reason="the lamp burns")
    assert sim.state.standing == standing and not sim.state.breached


@pytest.mark.parametrize("late", [True, False])
def test_d208_a_miracles_price_refused_or_left_undone_is_a_breach(late: bool) -> None:
    sim = sworn()
    use(sim, "call_a_miracle", choice="sign", **ASK)
    price = sim.state.hooks[-1].id
    sim = turn(sim)
    if late:
        for _ in range(4):
            sim = next_day(sim, 10)
    else:
        call(sim, "resolve_petition", hook_id=price, granted=False, reason="no")
    assert sim.state.breached == ["kept_light"]


def test_d208_a_miracle_strikes_a_foe_down_or_ends_the_fight() -> None:
    sim = sworn(WOLF)
    assert "only in need" in wont(sim, "call_a_miracle", choice="strike", **ASK)
    low(sim, 3)
    now(sim).foes[0].hits_left = 1
    able(sim, "call_a_miracle")
    called = {"skill": "call_a_miracle", "choice": "strike", **ASK}
    call(sim, "fight_move", move="attack", stat="vigor", target="f1", rare=called)
    assert sim.state.fight is None and of(sim.events, "fight_ended")[-1]["result"] == "victory"
    assert of(sim.events, "xp_gained") and not of(sim.events, "check_resolved")
    sim = sworn(WOLF)
    use(sim, "call_a_miracle", choice="shelter", **ASK)
    assert sim.state.fight is None and not sim.state.grudges and not of(sim.events, "xp_gained")


def test_d208_a_miracle_can_lift_an_injury() -> None:
    sim = hurt(sworn())
    use(sim, "call_a_miracle", choice="cure", **ASK)
    assert not sim.state.injuries

"""MF18.S3d (D-257, docs/specs/new-talents.md): the six feats for outside fights with their two ways each, and
the ways of the older ones that S3b and S3c left open. Each is tried with the way and, where the same moment
shows it, without."""

from collections.abc import Iterator
from typing import Any

import pytest

from pantheon.engine import (
    adapted_talents,
    companion,
    outside_feats,
    own_talents,
    talent_days,
    talent_draw,
    talents,
)
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, Npc
from pantheon.engine.talents_held import of_id
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_terms
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli import talent_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world import adapted
from tests.conftest import WORLD_DIR
from tests.engine.own.test_own_talents import STEPS, give, holding, starts
from tests.engine.test_adapted_s5 import MIND, TALK, after, meet, told
from tests.engine.test_magic import DATA, fight, force, move, of
from tests.engine.test_own import awake
from tests.engine.test_rest_skills_regions import assert_replays, call
from tests.engine.test_rest_skills_regions import refused as no
from tests.engine.test_talent_moves_d197 import _skill, hurt, refused
from tests.engine.test_talent_ways_d257 import aided, ended, grown, now, rested, tough
from tests.engine.test_trust import next_day

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS, COST = Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST
MEND = _skill("tide", "mend")
BOLT = _skill("flame", "bolt")
FILE = next(f for f in adapted.read(WORLD_DIR / "data" / "adapted") if f.slice == "mf18_s3d")
SIX = [t["id"] for t in FILE.talents]
CAST = {"purpose": "mend", "target": "self", "stat": "intellect", "challenge_tier": 1}


@pytest.fixture(autouse=True)
def _forced(force: Any) -> Iterator[None]:
    yield


def use(sim: Simulation, kind: str, **more: Any) -> str:
    return str(call(sim, "use_feat", use=kind, **more)["summary"])


def refuse(sim: Simulation, kind: str, **more: Any) -> str:
    return no(sim, "use_feat", use=kind, **{"what": "x", **more})


def town(sim: Simulation) -> Simulation:
    call(sim, "travel_to", place="cinder_ford", reason="the road")
    return after(sim)


def minutes(sim: Simulation) -> int:
    return sim.state.day * 1440 + sim.state.minutes % 1440


def paid(sim: Simulation, pool: str = "mana") -> int:
    return sum(p["cost"] for p in of(sim.events, "skill_spent") if p["pool"] == pool)


def command(sim: Simulation, word: str) -> None:
    adapted_talents.command(sim, word)


def tags(sim: Simulation) -> str:
    return " ".join(ledger_lines(sim.events, DATA))


# All six ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("feat", SIX)
def test_d257_each_of_the_six_has_a_rule_a_card_two_ways_and_partners(feat: str) -> None:
    row = DATA.talent_of(feat)
    assert row is not None and DATA.talent_growth is not None
    assert "{" not in talents.rule(row.kind, dict(row.params))
    state = grown(feat, 1, BOLT).state
    (view,) = talent_cards.talent_views(state, DATA)
    assert view["about"]["lead"] and any("Grown: " in x for x in view["about"]["does"])
    assert all(way.built for way in DATA.talent_growth.ways[row.kind])
    assert any(row.kind in pair.of for pair in DATA.talent_growth.pairs)


def test_d257_every_way_is_built() -> None:
    assert DATA.talent_growth is not None
    assert not [key for key, pair in DATA.talent_growth.ways.items() for w in pair if not w.built]


def test_d257_the_tool_is_offered_to_who_can_use_it_alone() -> None:
    def offered(state: GameState) -> bool:
        return "use_feat" in turn_tools(state, "I look", narrated=True, checked=True)

    assert not offered(grown("steady_mender", 0, MEND).state)
    assert offered(grown("what_they_want", 0).state) and offered(grown("far_eye", 1).state)
    assert not offered(grown("far_eye", 2).state)
    assert "nothing the character has" in refuse(grown("far_eye", 2), "plan", who="Tam")


# Take Your Time ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_an_hour_pays_for_a_skill_outside_a_fight(force: Any, way: int) -> None:
    sim = grown("take_your_time", way, MEND)
    hurt(sim, 40)
    force(HIT)
    before, mana = minutes(sim), sim.state.mana
    call(sim, "cast", skill=MEND, pay_with_time=True, **CAST)
    assert minutes(sim) - before == 60 and sim.state.mana == mana and not paid(sim)
    (rolled,) = of(sim.events, "check_resolved")
    assert rolled.get("bonuses", []) == ([["Mine", 10]] if way == 1 else [])
    assert ("nothing disturbs it" in tags(sim)) == (way == 2)
    assert_replays(sim)


def test_d257_an_hour_is_refused_where_it_buys_nothing() -> None:
    sim = grown("take_your_time", 0, MEND)
    hurt(sim, 40)
    ask = {"skill": MEND, **CAST, "pay_with_time": True}
    assert "one way" in no(sim, "cast", **ask, pay_with_stamina=True)
    assert "only the feat" in no(_hurt(grown("far_eye", 0, MEND)), "cast", **ask)
    assert "names" in no(sim, "request_check", **MIND, pay_with_time=True)


def _hurt(sim: Simulation) -> Simulation:
    hurt(sim, 40)
    return sim


# Quick Recovery ---------------------------------------------------------------------------------------------


def _fought(way: int) -> Simulation:
    sim = fight(grown("quick_recovery", way, BOLT), "strike", "strike")
    hurt(sim, 50)
    sim.emit("skill_spent", {"skill": BOLT, "pool": "mana", "cost": 20, "cooldown": 0})
    return ended(sim)


def test_d257_quick_recovery_is_a_short_rest_in_no_time() -> None:
    sim = _fought(0)
    hp, mana, before = sim.state.hp, sim.state.mana, minutes(sim)
    command(sim, "recover")
    assert sim.state.hp > hp and sim.state.mana > mana and minutes(sim) == before
    assert sim.state.short_rests == 0 and "Right after the fight" in tags(sim)
    with pytest.raises(Rejected):
        command(sim, "recover")
    assert_replays(sim)


def test_d257_quick_recovery_gives_what_a_short_rest_gives() -> None:
    quick, slow = _fought(0), _fought(0)
    command(quick, "recover")
    rested(slow, "short_rest")
    a, b = (of(s.events, "short_rested")[0] for s in (quick, slow))
    assert [a[k] for k in ("hp", "mana", "stamina")] == [b[k] for k in ("hp", "mana", "stamina")]


def test_d257_quick_recovery_waits_for_nobody() -> None:
    sim = _fought(0)
    sim.emit("time_advanced", {"minutes": 60, "span": "hours", "reason": "a walk"})
    with pytest.raises(Rejected, match="right after a fight"):
        command(sim, "recover")
    with pytest.raises(Rejected, match="right after a fight"):
        command(grown("quick_recovery", 0), "recover")
    fighting = fight(grown("quick_recovery", 0), "strike")
    with pytest.raises(Rejected, match="not in one"):
        command(fighting, "recover")


@pytest.mark.parametrize("way", [0, 2])
def test_d257_quick_recovery_ends_a_bad_condition(way: int) -> None:
    sim = _fought(way)
    sim.state.strains["agility"] = sim.state.day + 3
    command(sim, "recover")
    assert ("agility" in sim.state.strains) == (way == 0)


# Start a Rumour ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_a_rumour_is_believed_within_three_days(way: int) -> None:
    sim = grown("start_a_rumour", way)
    call(sim, "travel_to", place="greywater_shrine", reason="the road")
    sim = after(sim)
    assert "in a town" in refuse(sim, "rumour", what="the mill is haunted")
    sim = town(sim)
    assert "use_feat, use: rumour" in told(sim)
    if way != 1:
        assert "its source" in refuse(sim, "rumour", what="the mill is haunted", who="Tam")
    said = use(sim, "rumour", what="the mill is haunted", who="Tam" if way == 1 else "")
    assert "the mill is haunted" in said and ("next town" in said) == (way == 2)
    assert "by" in told(sim) and ("Tam is taken for its source" in told(sim)) == (way == 1)
    assert refuse(sim, "rumour", what="the mill burnt down")
    sim = next_day(sim, 3)
    assert "believe this: the mill is haunted" in told(sim)
    sim = next_day(sim, 4)
    use(sim, "rumour", what="the miller is a hero")
    assert_replays(sim)


def test_d257_no_digits_reach_the_narrator() -> None:
    assert "no digits" in refuse(town(grown("start_a_rumour", 0)), "rumour", what="3 men drowned")


# What They Want ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 2])
def test_d257_what_a_person_wants_most(way: int) -> None:
    sim = grown("what_they_want", way)
    if way == 2:
        assert "fear" in refuse(sim, "want", who="the guard", what="to go home")
    said = use(sim, "want", who="the guard", what="to go home", more="his post")
    assert "the guard most wants to go home" in said and ("his post" in said) == (way == 2)
    assert "the character knows that the guard most wants to go home" in told(sim)
    assert refuse(sim, "want", who="the guard")
    use(next_day(sim), "want", who="the cook", what="a rest", more="her kitchen")


@pytest.mark.parametrize("way", [0, 1])
def test_d257_what_a_foe_wants(way: int) -> None:
    sim = fight(grown("what_they_want", way), "strike", "strike")
    if way == 0:
        assert "not in a fight" in refuse(sim, "want", who="f1")
        return
    assert "in a fight, who is one of" in refuse(sim, "want", who="the cook")
    assert "Ash Hound most wants" in use(sim, "want", who="f1", what="to be fed")


# Friend in Need ---------------------------------------------------------------------------------------------


def _friends(way: int) -> Simulation:
    return meet(grown("friend_in_need", way), "Tam", "Ivo", disposition="friendly")


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_friend_turns_up_once_a_week(way: int) -> None:
    assert "nobody" in refuse(grown("friend_in_need", way), "friend", who="Tam")
    sim = meet(_friends(way), "Nell")  # Neutral, so never one of them.
    held = of_id(sim.state, DATA, "friend_in_need")
    assert held is not None
    comes = outside_feats._who_comes(sim.state, held)
    assert comes is not None and comes.name in ("Tam", "Ivo")
    other = "Ivo" if comes.name == "Tam" else "Tam"
    if way == 0:
        assert f"{comes.name} turns up" in told(sim)
        assert comes.name in refuse(sim, "friend", who=other)
    assert "Nell" not in told(sim).split("Mine is ready")[1].split("use_feat")[0]
    assert refuse(sim, "friend", who="Nell")
    who = other if way else comes.name
    assert who in use(sim, "friend", who=who, what="distracts the guards")
    assert refuse(next_day(sim, 6), "friend", who=who)
    assert "turns up" in told(next_day(sim, 7))
    assert_replays(sim)


@pytest.mark.parametrize("way", [0, 1])
def test_d257_a_friend_stops_a_foe_on_the_first_turn(force: Any, way: int) -> None:
    force(MISS)
    sim = tough(fight(_friends(way), "strike", "strike"))
    if way == 0:
        assert refused(sim, move="guard", talent_says={"friend_in_need": "f2"})
        return
    done = move(sim, move="guard", talent_says={"friend_in_need": "f2"})
    assert ("f2", "held") in [(p["foe"], p["condition"]) for p in of(done["events"], "condition_applied")]
    hurt_by = {b["foe"] for p in of(done["events"], "exchange_ended") for b in p.get("blows", []) if b}
    assert "f2" not in hurt_by
    assert refused(sim, move="guard", talent_says={"friend_in_need": "f1"})  # The first turn alone.
    assert of_id(sim.state, DATA, "friend_in_need").own.spent_on == sim.state.day  # type: ignore[union-attr]


def test_d257_nobody_stops_a_foe_for_a_stranger() -> None:
    sim = fight(grown("friend_in_need", 1), "strike", "strike")
    assert refused(sim, move="guard", talent_says={"friend_in_need": "f2"})


# Leave a Spell ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_a_skill_left_behind_goes_off(way: int) -> None:
    sim = grown("leave_a_spell", way, BOLT)
    mana = sim.state.mana
    use(sim, "leave_spell", skill=BOLT, who="the cellar door", what="someone opens it")
    assert sim.state.mana < mana and "waits on the cellar door" in told(sim)
    assert refuse(sim, "leave_spell", skill=BOLT, who="the gate")
    sim = next_day(sim)
    said = use(sim, "leave_spell", skill=BOLT, who="the gate", what="a rider comes")
    held = of_id(sim.state, DATA, "leave_a_spell")
    assert held is not None
    assert len(outside_feats.kept(sim.state, held)["spells"]) == (2 if way == 1 else 1)
    assert ("fades" in said) == (way != 1)
    if way == 2:
        assert "set it off" in refuse(sim, "spell_goes_off", skill=BOLT)
    done = use(sim, "spell_goes_off", skill="the gate", who="a thief", what="burns the lock")
    assert "with no roll" in done and ("a thief set it off" in done) == (way == 2)
    assert not of(sim.events, "check_resolved")
    (worked,) = of(sim.events, "spell_worked")  # A fight that starts here can build on it.
    assert (worked["skill"], worked["target"]) == (BOLT, "the gate")
    assert_replays(sim)


def test_d257_leave_a_spell_takes_a_skill_with_a_price_that_is_paid() -> None:
    sim = grown("leave_a_spell", 0, BOLT)
    assert "has a price" in refuse(sim, "leave_spell", skill="nothing", who="the door")
    sim.state.mana_spent = sim.state.max_mana
    assert refuse(sim, "leave_spell", skill=BOLT, who="the door")
    assert "waiting" in refuse(sim, "spell_goes_off", skill=BOLT)


# Older ones that take `use_feat` ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("talent", "way", "what"),
    [("far_eye", 1, "plan"), ("grave_gleaner", 2, "shade"), ("stare_down", 1, "backs_down")],
)
def test_d257_once_a_day_outside_a_fight(talent: str, way: int, what: str) -> None:
    sim = grown(talent, way)
    assert f"use: {what}" in told(sim)
    assert "Tam" in use(sim, what, who="Tam", what="leaves by the back")
    assert "today" in refuse(sim, what, who="Tam") and f"use: {what}" not in told(sim)
    use(next_day(sim), what, who="Tam", what="leaves by the back")
    assert "not in a fight" in refuse(fight(grown(talent, way), "strike"), what, who="Tam")


def test_d257_an_everyday_spell_holds_someone_outside_a_fight() -> None:
    shape = _skill("tide", "shape")
    sim = grown("party_tricks", 2, shape, BOLT)
    assert "everyday spell" in refuse(sim, "holds", who="the guard", skill=BOLT)
    use(sim, "holds", who="the guard", what="water grips his boots", skill=shape)
    assert "today" in refuse(sim, "holds", who="the guard", skill=shape)


# First skills, last stands and cures ------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 2])
def test_d257_the_first_skill_after_a_short_rest_is_free(force: Any, way: int) -> None:
    sim = grown("opening_spark", way, MEND)
    hurt(sim, 60)
    rested(sim, "short_rest")
    force(HIT)
    sim = after(sim)
    call(sim, "cast", skill=MEND, **CAST)
    assert (paid(sim) == 0) == (way == 2)
    sim = next_day(sim)  # A Mend works once a day.
    hurt(sim, 20)
    call(sim, "cast", skill=MEND, **CAST)
    assert paid(sim) > 0


@pytest.mark.parametrize("way", [0, 1])
def test_d257_head_start_after_a_short_rest(way: int) -> None:
    path = next(p for p, row in sorted(STEPS.items()) if row.step and row.stock)
    sims = []
    for rest in (False, True):
        sim = give(awake(starts(path)), "head_start")
        if way:
            talents.grow(sim, "head_start", way)
        if rest:
            hurt(sim, 30)
            rested(sim, "short_rest")
            sim = after(sim)
        sims.append(fight(sim, "guard", "guard"))
    stock = STEPS[path].stock
    before, more = (now(s).counts.get(stock, 0) for s in sims)
    assert (more > before) == (way == 1), (before, more)


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_last_stand_outside_a_fight_once_a_day(way: int) -> None:
    sim = grown("stubborn_heart", way)
    fall = {"kind": "damage", "source": "hazard:deadly", "reason": "a fall"}
    hurt(sim, 97)
    call(sim, "apply_effect", **fall)
    if way == 0:
        assert sim.state.downed
        return
    assert not sim.state.downed and sim.state.hp == 1
    sim = after(sim)
    call(sim, "apply_effect", **fall)
    assert sim.state.downed
    assert_replays(sim)


def test_d257_steady_mender_cures_someone_else(force: Any) -> None:
    force(HIT)
    ask = {**CAST, "target": "Tam", "skill": MEND}
    sim = meet(grown("steady_mender", 0, MEND), "Tam")
    assert "target self" in no(sim, "cast", **ask)
    sim = meet(grown("steady_mender", 1, MEND), "Tam")
    assert "a known person" in no(sim, "cast", **{**ask, "target": "the fever"})
    next(n for n in sim.state.npcs if n.name == "Tam").ailments = ["a fever"]
    done = call(sim, "cast", **ask)
    assert "Tam is cured" in done["summary"] and "Tam is well again" in tags(sim)
    assert not next(n for n in sim.state.npcs if n.name == "Tam").ailments
    assert "too lately" in no(after(sim), "cast", **ask)
    assert_replays(sim)


def test_d257_steady_mender_cures_a_poison(force: Any) -> None:
    ask = {**CAST, "target": "the fever", "skill": MEND}
    sim = grown("steady_mender", 2, MEND)
    force(MISS)
    assert "cures nothing" in call(sim, "cast", **ask)["summary"]
    force(HIT)
    sim = next_day(sim)
    assert "The fever is cured" in call(sim, "cast", **ask)["summary"]
    assert "too lately" in no(after(sim), "cast", **ask)


# Trades -----------------------------------------------------------------------------------------------------


def _gatherer(talent: str, way: int, trade: str = "herbalist") -> Simulation:
    sim = grown(talent, way)
    sim.state.profession = trade
    return sim


def test_d257_green_thumb_sees_what_grows_here(force: Any) -> None:
    sim = _gatherer("green_thumb", 1)
    command(sim, "finds")
    held = of_id(sim.state, DATA, "green_thumb")
    assert held is not None
    seen = list(outside_feats.kept(sim.state, held)["finds"])
    assert seen and "you would find" in tags(sim)
    with pytest.raises(Rejected, match="looked here today"):
        command(sim, "finds")
    force(HIT)
    sim = after(sim)
    call(sim, "gather", reason="x")
    got = [p["item"] for p in of(sim.events, "item_changed") for _ in range(p["quantity"])]
    assert sorted(got) == sorted(seen[: len(got)])
    assert not outside_feats.kept(sim.state, held).get("finds")


@pytest.mark.parametrize("way", [0, 2])
def test_d257_green_thumb_takes_one_more(way: int) -> None:
    sim = _gatherer("green_thumb", way)
    assert talents.finds_chosen(sim.state, DATA) == 1 + bool(way)


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_sure_hands_sells_or_tries_again(force: Any, way: int) -> None:
    sim = _gatherer("sure_hands", way, "alchemist")
    sim.emit("currency_changed", {"delta_cp": 50_000, "reason": "savings"})
    sim.emit("item_changed", {"item": "healing_herbs", "quantity": 6, "reason": "bought"})
    force(MISS)
    call(sim, "craft", recipe="healing_tonic", reason="x")
    assert len(of(sim.events, "check_resolved")) == (2 if way == 2 else 1)
    sold = [p for p in of(sim.events, "currency_changed") if "flawed" in p["reason"]]
    assert bool(sold) == (way == 1) and all(p["delta_cp"] > 0 for p in sold)


# Odd gifts, rivers and guests -------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_an_odd_gift_once_more_or_for_two(way: int) -> None:
    sim = grown("honest_tongue", way)
    held = of_id(sim.state, DATA, "honest_tongue")
    assert held is not None
    assert talents.day_left(sim.state, held) == int(held.params["uses"]) + (way == 1)
    assert ("take one other person along" in told(sim)) == (way == 2)


def test_d257_two_rivers_shares_everyday_spells() -> None:
    assert "what an everyday" in told(grown("two_rivers", 2))
    assert "what an everyday" not in told(grown("two_rivers", 1))


def test_d257_two_guests_come_and_one_may_bring_a_fight_skill() -> None:
    sim = grown("guest_in_the_blood", 1)
    rested(sim, "rest")
    first, held = sim.state.guest, of_id(sim.state, DATA, "guest_in_the_blood")
    assert held is not None
    other = outside_feats.kept(sim.state, held)["other"]["affinity"]
    assert other != first
    command(sim, "guest")
    assert sim.state.guest == other
    with pytest.raises(Rejected, match="no other guest"):
        command(sim, "guest")
    sims = [grown("guest_in_the_blood", way) for way in (0, 2)]
    for one_ in sims:
        rested(one_, "rest")
    assert sims[0].state.guest == sims[1].state.guest
    fights = [[s for s in x.state.guest_skills if s not in sims[0].state.guest_skills] for x in sims]
    assert not fights[0] and len(fights[1]) == 1
    assert fights[1][0] in sims[1].state.usable_skills
    row = next(s for s in DATA.skills if s.id == fights[1][0])
    assert row.rarity == "common" and talent_draw.in_fights(DATA, row)


# Prices -----------------------------------------------------------------------------------------------------


def _failed(way: int, force: Any) -> tuple[Simulation, str]:
    sim = grown("pay_the_toll", way)
    force(MISS)
    return sim, call(sim, "request_check", **MIND)["check_id"]


@pytest.mark.parametrize("way", [0, 1])
def test_d257_the_toll_in_mana(force: Any, way: int) -> None:
    sim, check = _failed(way, force)
    hp, mana = sim.state.hp, sim.state.mana
    if way == 0:
        with pytest.raises(Rejected, match="mana"):
            talent_days.toll(sim, check, mana=True)
        return
    done = talent_days.toll(sim, check, mana=True)
    assert done["outcome"] == "success" and sim.state.hp == hp and sim.state.mana < mana
    assert talent_days.tollable(sim) is None
    assert_replays(sim)


def test_d257_mana_pays_the_toll_when_hp_cannot(force: Any) -> None:
    sim, check = _failed(1, force)
    sim.state.wounds = sim.state.max_hp - 3
    assert talent_days.tollable(sim) == check
    with pytest.raises(Rejected, match="mana can pay"):
        talent_days.toll(sim, check)
    talent_days.toll(sim, check, mana=True)


@pytest.mark.parametrize("way", [0, 2])
def test_d257_the_toll_for_a_companions_miss(force: Any, way: int) -> None:
    force(MISS)
    sim = tough(fight(grown("pay_the_toll", way), "guard", "guard"))
    aided(sim, roll=100)
    say = {"talent_says": {"pay_the_toll": "companion"}}
    if way == 0:
        assert refused(sim, move="guard", **say)
        return
    hp = sim.state.hp
    done = move(sim, move="guard", **say)
    assert of(done["events"], "toll_paid") and sum(p["hits"] for p in of(done["events"], "foe_hit"))
    assert sim.state.hp < hp
    again = move(sim, move="guard", **say)
    assert not of(again["events"], "toll_paid")  # Once a day.


@pytest.mark.parametrize("way", [0, 2])
@pytest.mark.parametrize(("talent", "pay"), [("paid_in_silver", "pay_with_coin"), ("red_ink", "pay_with_hp")])
def test_d257_a_failed_skill_gives_its_other_price_back(force: Any, talent: str, pay: str, way: int) -> None:
    force(MISS)
    sim = grown(talent, way, BOLT)
    sim.emit("currency_changed", {"delta_cp": 5_000, "reason": "savings"})
    tough(fight(sim, "guard", "guard"))
    hp, coin = sim.state.hp, sim.state.purse_cp
    move(sim, move="attack", target="f1", skill=BOLT, **{pay: True})
    lost = (hp - sim.state.hp) + (coin - sim.state.purse_cp)
    assert (lost == 0) == (way == 2)
    force(HIT)
    hp, coin = sim.state.hp, sim.state.purse_cp
    move(sim, move="attack", target="f1", skill=BOLT, **{pay: True})
    assert (hp - sim.state.hp) + (coin - sim.state.purse_cp) > 0


# The affinity's own thing -----------------------------------------------------------------------------------


def test_d257_spend_early_on_a_roll_just_seen(force: Any) -> None:
    seen = 0
    for seed in range(1, 60):
        sim = give(awake("recall_the_tide"), "spend_early")
        talents.grow(sim, "spend_early", 2)
        for _ in range(seed):
            sim.rng.roll("checks", 100)
        hard = {**MIND, "difficulty": "hard"}
        check = call(sim, "request_check", **hard)["check_id"]
        was = sim.checks[check]
        if (found := own_talents.can_spend_late(sim)) is None:
            continue
        seen += 1
        done = own_talents.spend_late(sim, found)
        assert done["outcome"] != was.value and sim.state.own_early == own_talents.SPENT
        assert not sim.state.rerolls_on and own_talents.can_spend_late(sim) is None
        assert_replays(sim)
    assert seen


def test_d257_spend_early_on_the_companion(force: Any) -> None:
    sim = give(awake("recall_the_tide"), "spend_early")
    with pytest.raises(Rejected, match="only the character's"):
        own_talents.spend_for_ally(sim)
    talents.grow(sim, "spend_early", 1)
    own_talents.spend_for_ally(sim)
    held = of_id(sim.state, DATA, "spend_early")
    assert held is not None and outside_feats.kept(sim.state, held)["ally"]
    fight(sim, "guard", "guard")
    assert not outside_feats.kept(sim.state, held).get("ally")


@pytest.mark.parametrize("double", [False, True])
def test_d257_a_steadied_companion_hits_for_twice_as_much(double: bool) -> None:
    sim = tough(fight(grown("spend_early", 1), "guard", "guard"))
    aided(sim, roll=90)  # A miss without it.
    companion.steadied(sim, "spend_early", "Spend Early", double=double)
    done = move(sim, move="guard")
    assert sum(p["hits"] for p in of(done["events"], "foe_hit")) == (2 if double else 1)
    assert not of(move(sim, move="guard")["events"], "foe_hit")


@pytest.mark.parametrize("way", [0, 1])
def test_d257_carry_over_through_a_full_rest(way: int) -> None:
    sim = holding("carry_over", "heat_burst")
    if way:
        talents.grow(sim, "carry_over", way)
    path = next(p for p in STEPS if "heat_burst" in STEPS[p].skills)
    now(sim).counts[STEPS[path].stock or ""] = 3
    ended(sim)
    kept = sim.state.own_kept
    assert kept is not None
    sim = after(sim)
    rested(sim, "rest")
    assert sim.state.own_kept == (kept if way else None)


# People -----------------------------------------------------------------------------------------------------


def test_d257_half_right_says_which_is_false(force: Any) -> None:
    force(MISS)
    sim = grown("half_right", 1)
    call(sim, "request_check", category="lore", **MIND)
    call(sim, "record_half_truth", first="the bridge is out", second="the ford is guarded")
    assert "knows which is which" not in told(sim)
    command(sim, "false")
    false = sim.state.half_truths[-1].false
    assert false in tags(sim) and "knows which is which" in told(sim)
    with pytest.raises(Rejected, match="today"):
        command(sim, "false")


@pytest.mark.parametrize("way", [0, 2])
def test_d257_half_right_when_a_person_says_nothing(force: Any, way: int) -> None:
    force(MISS)
    sim = grown("half_right", way)
    done = call(sim, "request_check", category="persuasion", **{**MIND, "stat": "presence"})
    assert ("learns" in done) == (way == 2)


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_win_the_room_reaches_further(force: Any, way: int) -> None:
    sim = meet(grown("win_the_room", way), "Tam", "Ivo")
    force(HIT)
    call(sim, "request_check", **TALK)
    what = "the ferry must run"
    if way != 2:
        assert "leave crowd out" in no(sim, "win_the_room", listeners=["Ivo"], crowd="the dockers", what=what)
        call(sim, "win_the_room", listeners=["Ivo"], what=what)
    else:
        assert "the dockers" in call(sim, "win_the_room", listeners=[], crowd="the dockers")["summary"]
    assert ("were not there have heard it" in told(sim)) == (way == 1)
    assert ("were not there have heard it" in told(next_day(sim, 2))) is False


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_knows_someone_again_and_on_the_road(way: int) -> None:
    ask = {"name": "Tam", "gives": "news", "what": "the bridge is out"}
    new = {"role": "ferryman", "tier": 1, "met": "You pulled Tam out of the river"}
    sim = grown("knows_someone", way)
    call(sim, "travel_to", place="greywater_shrine", reason="the road")
    sim = after(sim)
    if way == 2:
        assert "call_contact" in told(sim)
        call(sim, "call_contact", **ask, **new)
        return
    assert "works in a town" in no(sim, "call_contact", **ask, **new)
    sim = town(sim)
    call(sim, "call_contact", **ask, **new)
    sim = next_day(sim)
    if way == 0:
        assert no(sim, "call_contact", **ask)
        return
    assert "go back to Tam" in told(sim)
    call(sim, "call_contact", **ask)
    assert no(sim, "call_contact", **ask) and "go back to Tam" not in told(sim)
    assert_replays(sim)


# What is seen, switched off or sent -------------------------------------------------------------------------


def test_d257_know_the_outcome_outside_a_fight() -> None:
    sim, plain = grown("know_the_outcome", 1), grown("know_the_outcome", 1)
    command(sim, "look")
    roll = adapted_talents.next_roll(sim.state)
    assert roll is not None and "your next roll is" in tags(sim)
    for each in (sim, plain):
        call(each, "request_check", **MIND)
    a, b = (of(s.events, "check_resolved")[0]["roll"] for s in (sim, plain))
    assert a == b == roll and adapted_talents.next_roll(sim.state) is None
    with pytest.raises(Rejected, match="today"):
        command(sim, "look")
    assert_replays(sim)


def test_d257_a_flaw_switched_off_for_an_hour() -> None:
    sim = grown("a_useful_curse", 1)
    held = of_id(sim.state, DATA, "a_useful_curse")
    assert held is not None
    with pytest.raises(Rejected, match="no flaw"):
        command(sim, "off")
    command(sim, "loud")
    assert adapted_talents.curse(sim.state, DATA) == "loud"
    command(sim, "off")
    assert adapted_talents.curse(sim.state, DATA) is None
    assert not adapted_talents.gives(sim.state, DATA, "loud")
    assert "neither the flaw" in told(sim) and "off now" in outside_feats.now(sim.state, DATA, held)
    with pytest.raises(Rejected, match="for good"):
        command(sim, "pale")
    sim.emit("time_advanced", {"minutes": 61, "span": "hours", "reason": "x"})
    assert adapted_talents.curse(sim.state, DATA) == "loud"
    with pytest.raises(Rejected, match="today"):
        command(sim, "off")


@pytest.mark.parametrize("way", [0, 1])
@pytest.mark.parametrize("errand", ["fetch", "hide"])
def test_d257_the_animal_fetches_and_hides(way: int, errand: str) -> None:
    sim = grown("small_companion", way, BOLT)
    ask = {"errand": errand, "where": "the cellar", "what": "a brass key"}
    if way == 0:
        assert "carries a message" in no(sim, "send_animal", **ask)
        return
    call(sim, "send_animal", **ask)
    assert "a brass key" in tags(sim)


def test_d257_the_animal_holds_two_skills(force: Any) -> None:
    second = _skill("frost", "bolt")
    sim = grown("small_companion", 2, BOLT, second)
    command(sim, BOLT)
    assert adapted_talents.carried(sim.state, DATA) == [BOLT]
    command(sim, second)
    assert set(adapted_talents.carried(sim.state, DATA)) == {BOLT, second}
    names = [s.name for s in DATA.skills if s.id in (BOLT, second)]
    (view,) = talent_cards.talent_views(sim.state, DATA)
    assert all(n in str(view) for n in names)
    for skill in (BOLT, second):
        fighting = tough(fight(sim, "strike", "strike")) if sim.state.fight is None else sim
        done = move(fighting, move="attack", target="f1", skill=skill, talent=True)
        assert of(done["events"], "foe_hit")
        ended(sim)
        sim = after(sim)


# With a companion, or a joined skill ------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_guard_against_a_heavy_attack(way: int) -> None:
    bonus = []
    for intent in ("heavy", "strike"):
        sim = fight(grown("far_eye", way), intent, "strike")
        request = check_terms(sim.state, DATA, {"move": "guard", "stat": "vigor"}).request
        assert request is not None
        bonus.append(request.bonus)
    assert bonus[0] - bonus[1] == (10 if way else 0)


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_companion_uses_the_weakness(way: int, force: Any) -> None:
    sim = tough(fight(grown("make_a_weakness", way, BOLT), "guard", "guard"))
    foe = now(sim).foes[0]
    foe.own[f"{adapted_talents.WEAK}flame"] = 2
    assert adapted_talents.ally_uses_weakness(sim, foe, 10) == (15 if way else 10)
    assert adapted_talents.ally_uses_weakness(sim, now(sim).foes[1], 10) == 10


def test_d257_a_person_who_is_gone_or_dead_never_turns_up() -> None:
    sim = _friends(0)
    for person in sim.state.npcs:
        assert isinstance(person, Npc)
        person.gone = "left the country"
    assert not outside_feats.friends(sim.state)
    assert not apply_tool(sim, "use_feat", {"use": "friend", "who": "Tam", "what": "x"}).accepted

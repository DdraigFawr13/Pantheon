"""MF.S7 (D-171): foes with a grudge. The rules come from the owner's form `questions-grudge-1`: a foe that
beat the character, was run from or got away comes back 7 to 14 days later, one step stronger up to a tougher
elite of the character's own tier, after a warning, twice at most, and running from it always works."""

from typing import Any

import pytest

from pantheon.engine import grudges
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange
from pantheon.engine.due import mark_due
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState, Grudge, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview
from pantheon.engine.trust import visitor
from pantheon.engine.wayback import way_back
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

WOLF = {"name": "Split-Ear", "tier": 1, "threat": "minion", "creature": "wolf"}
MARA = {"name": "Mara Voss", "tier": 1, "threat": "standard", "person": True}
TALK = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1}
FLEE = {"move": "flee", "stat": "agility"}


def commit(sim: Simulation) -> Simulation:
    mark_due(sim)
    return turn(sim)


def fought(foe: dict[str, Any] = WOLF, sim: Simulation | None = None, *more: dict[str, Any]) -> Simulation:
    """A fight that ends with the foe getting away, and the turn committed."""
    sim = sim or make()
    call(sim, "start_fight", foes=[foe, *more], reason="x")
    call(sim, "end_fight", reason="it breaks off", got_away=True)
    return commit(sim)


def wait(sim: Simulation, days: int) -> Simulation:
    call(sim, "advance_time", span="days", count=days, reason="time passes")
    return commit(sim)


def warned(foe: dict[str, Any] = WOLF, sim: Simulation | None = None) -> Simulation:
    sim = fought(foe, sim)
    while only(sim).hook_id is None:
        sim = wait(sim, 1)
    return sim


def arrived(foe: dict[str, Any] = WOLF) -> Simulation:
    sim = warned(foe)
    while hook(sim).due_day is None:
        sim = wait(sim, 1)
    return sim


def only(sim: Simulation) -> Grudge:
    assert len(sim.state.grudges) == 1
    return sim.state.grudges[0]


def hook(sim: Simulation) -> Any:
    return next(h for h in sim.state.hooks if h.id == only(sim).hook_id)


def rematch(sim: Simulation) -> Simulation:
    call(sim, "start_fight", grudge=only(sim).id, reason="it comes")
    return sim


def beat(sim: Simulation) -> None:
    """Down the character, then let three Last Breaths bring a Reckoning."""
    sim.emit(
        "effect_applied", {"kind": "damage", "amount": sim.state.hp, "source": "exchange", "reason": "x"}
    )
    sim.emit("downed", {"reason": "x"})
    for _ in range(3):
        downed_exchange(sim)


# Who holds a grudge.


def test_mf_s7_a_foe_that_beats_the_character_holds_a_grudge() -> None:
    sim = make()
    call(sim, "start_fight", foes=[WOLF], reason="x")
    beat(sim)
    assert (only(sim).name, only(sim).cause, only(sim).person) == ("Split-Ear", "beat", False)
    assert "Split-Ear will not forget you." in ledger_lines(sim.events)
    assert_replays(sim)


def test_mf_s7_running_away_leaves_a_grudge() -> None:
    sim = make()
    call(sim, "start_fight", foes=[MARA], reason="x")
    while sim.state.fight is not None:
        call(sim, "fight_move", **FLEE)
    assert only(sim).cause == "fled"
    assert_replays(sim)


def test_mf_s7_only_a_foe_that_got_away_holds_one_after_a_story_ending() -> None:
    assert only(fought()).cause == "got_away"
    sim = make()
    call(sim, "start_fight", foes=[MARA], reason="x")
    call(sim, "end_fight", reason="she yields")
    assert not sim.state.grudges


def test_mf_s7_a_won_fight_leaves_none() -> None:
    sim = make()
    call(sim, "start_fight", foes=[WOLF], reason="x")
    win(sim)
    assert not sim.state.grudges


def win(sim: Simulation) -> None:
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    foe.hits_left = 0  # Burned down by the last exchange; the next one finds nobody standing.
    from pantheon.engine.combat import _end_exchange

    _end_exchange(sim, None)
    assert sim.state.fight is None


def test_mf_s7_the_strongest_one_standing_holds_it() -> None:
    boss = {**MARA, "name": "The Captain", "threat": "elite"}
    assert only(fought(WOLF, None, boss, MARA)).name == "The Captain"


def test_mf_s7_at_most_two_are_open_at_a_time() -> None:
    sim = fought()
    sim = fought(MARA, sim)
    sim = fought({**WOLF, "name": "Old Tusk", "creature": "boar"}, sim)
    assert [g.name for g in sim.state.grudges] == ["Split-Ear", "Mara Voss"]


def test_mf_s7_the_rival_and_friends_hold_none() -> None:
    assert DATA.rival is not None
    sim = make()
    sim.state.level = 11  # Tier 2: the rival may be fought.
    sim = fought({**MARA, "name": DATA.rival.name}, sim)
    assert not sim.state.grudges
    sim = make()
    call(sim, "introduce_npc", name="Tam", role="rifter", tier=1, disposition="friendly")
    assert not fought({**MARA, "name": "Tam"}, sim).state.grudges


def test_mf_s7_a_person_joins_the_people_list_as_hostile_with_the_reason() -> None:
    sim = fought(MARA)
    person = next(n for n in sim.state.npcs if n.name == "Mara Voss")
    assert person.disposition == "hostile"
    assert [d.text for d in person.deeds] == ["You fought them, and they got away."]
    sim = make()
    call(sim, "introduce_npc", name="Mara Voss", role="toll-keeper", tier=1, disposition="neutral")
    sim = fought(MARA, sim)
    person = next(n for n in sim.state.npcs if n.name == "Mara Voss")
    assert (person.disposition, person.role) == ("hostile", "toll-keeper")
    assert not any(n.name == "Split-Ear" for n in fought().state.npcs)
    assert_replays(sim)


def test_mf_s7_a_person_with_an_open_grudge_makes_no_other_visit() -> None:
    sim = wait(fought(MARA), 1)
    assert visitor(sim.state) is None


# When it returns, and how much stronger.


def test_mf_s7_it_is_heard_of_first_and_arrives_7_to_14_days_after_the_fight() -> None:
    days = set()
    sim = fought()
    for _ in range(40):
        days.add(grudges.away_days(sim))
    assert days == set(range(7, 15))
    fight_day, returns_on = only(sim).day, only(sim).returns_on
    assert 7 <= returns_on - fight_day <= 14
    while only(sim).hook_id is None:
        assert "no foe" in refused(sim, "start_fight", grudge=1, reason="x")
        sim = wait(sim, 1)
    assert sim.state.day == returns_on - 3 and hook(sim).due_day is None
    assert "is looking for you, stronger than before" in hook(sim).description
    sim = wait(sim, 3)
    assert hook(sim).due_day == returns_on
    thread = way_back(sim.state, DATA.model_copy(update={"arcs": ()}))  # Nothing else is due.
    assert thread is not None and thread.id == f"hook:{hook(sim).id}"


def test_mf_s7_a_long_wait_still_leaves_two_days_after_the_warning() -> None:
    sim = wait(fought(), 60)
    assert only(sim).comes_on == sim.state.day + 2 and hook(sim).due_day is None
    assert_replays(sim)


@pytest.mark.parametrize(
    ("start", "rises"),
    [
        (("minion", 0), ("standard", 0)),
        (("standard", 0), ("elite", 0)),
        (("elite", 0), ("elite", 1)),
        (("elite", 1), ("elite", 1)),
    ],
)
def test_mf_s7_it_rises_one_step_up_to_a_tougher_elite(
    start: tuple[str, int], rises: tuple[str, int]
) -> None:
    assert grudges.risen(*start) == rises


def test_mf_s7_the_rematch_is_with_the_stronger_foe_alone() -> None:
    sim = arrived({**WOLF, "threat": "elite"})
    assert "comes alone" in refused(sim, "start_fight", grudge=1, foes=[MARA], reason="x")
    rematch(sim)
    assert sim.state.fight is not None
    (foe,) = sim.state.fight.foes
    assert (foe.name, foe.tier, foe.threat) == ("Split-Ear", 1, "elite")
    assert (foe.hits_left, foe.creature) == (4, "wolf")
    assert_replays(sim)


def test_mf_s7_it_keeps_to_the_characters_tier_and_never_passes_it() -> None:
    sim = fought()
    sim.state.level = 11
    sim = wait(sim, 14)
    assert only(sim).tier == 2
    above = fought({**WOLF, "tier": 2})
    assert only(wait(above, 60)).hook_id is None  # Above the character: it stays away.
    above.state.level = 11
    assert only(wait(above, 1)).hook_id is not None


def test_mf_s7_only_one_comes_at_once() -> None:
    sim = wait(fought(MARA, fought()), 30)
    assert [g.hook_id is not None for g in sim.state.grudges].count(True) == 1


def test_mf_s7_none_comes_in_a_fight_downed_or_in_a_rift() -> None:
    for spoil in ("fight", "downed", "rift"):
        sim = fought()
        call(sim, "advance_time", span="days", count=30, reason="x")
        if spoil == "fight":
            call(sim, "start_fight", foes=[MARA], reason="x")
        elif spoil == "downed":
            sim.state.downed = True
        else:
            sim.emit("rift_entered", {"rift": "sunken_stair"})
        mark_due(sim)
        assert sim.state.grudges[0].hook_id is None, spoil


# The rematch: no lock-in (the coordinator's acceptance), and twice at most.


def test_mf_s7_running_from_a_rematch_never_fails_and_is_never_rolled() -> None:
    sim = rematch(arrived())
    assert check_preview(sim.state, DATA, FLEE).outcome is Outcome.TRIUMPH
    assert "no roll" in move_rule(sim.state, DATA, FLEE)
    hp, before = sim.state.hp, len(sim.events)
    result = call(sim, "fight_move", **FLEE)
    assert result["outcome"] == "triumph" and sim.state.fight is None and sim.state.hp == hp
    assert "check_resolved" not in [t for t, _ in sim.events[before:]]
    plain = make()
    call(plain, "start_fight", foes=[WOLF], reason="x")
    assert check_preview(plain.state, DATA, FLEE).outcome is None  # An ordinary flight still rolls.


def test_mf_s7_it_comes_back_twice_then_has_had_its_fill() -> None:
    sim = arrived(MARA)
    old_hook = hook(sim)
    call(rematch(sim), "fight_move", **FLEE)
    assert only(sim).hook_id is None and only(sim).returns == 1
    assert next(h for h in sim.state.hooks if h.id == old_hook.id).resolved
    assert only(sim).returns_on - sim.state.day in range(7, 15)
    sim = commit(sim)
    while only(sim).hook_id is None:
        sim = wait(sim, 1)
    assert (only(sim).threat, only(sim).extra_hits) == ("elite", 1)
    call(rematch(sim), "fight_move", **FLEE)
    assert not sim.state.grudges
    assert "Mara Voss has had enough of you, and lets you be." in ledger_lines(sim.events)
    assert not any(h.grudge and not h.resolved for h in sim.state.hooks)
    assert_replays(sim)


def test_mf_s7_beating_it_settles_the_grudge_and_searches_it_once_more() -> None:
    sim = rematch(arrived())
    win(sim)
    assert not sim.state.grudges
    assert [p["source"] for t, p in sim.events if t == "loot_granted"].count("Split-Ear's remains") == 2
    assert "Settled: Split-Ear holds no more grudge." in ledger_lines(sim.events)


def test_mf_s7_a_foe_nobody_meets_loses_the_trail() -> None:
    sim = wait(arrived(), 11)
    assert only(sim).hook_id is None and only(sim).returns == 1
    while sim.state.grudges:  # A character who always hides is left alone in the end.
        sim = wait(sim, 5)
        assert sim.state.day < 120
    assert way_back(sim.state, DATA) is None or "Split-Ear" not in way_back(sim.state, DATA).line  # type: ignore[union-attr]


# Without a fight.


def outcome_of(sim: Simulation, wanted: Outcome) -> str:
    check_id = call(sim, "request_check", grudge=1, **TALK)["check_id"]
    sim.checks[check_id] = wanted
    return str(check_id)


@pytest.mark.parametrize("passed", [Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST])
def test_mf_s7_a_hard_check_can_end_it_without_a_fight(passed: Outcome) -> None:
    sim = warned(MARA)
    outcome_of(sim, passed)
    sim = commit(sim)
    assert not sim.state.grudges and all(h.resolved for h in sim.state.hooks if h.grudge)
    assert next(n for n in sim.state.npcs if n.name == "Mara Voss").disposition == "wary"
    assert_replays(sim)


def test_mf_s7_there_is_one_try_each_time_it_comes() -> None:
    sim = warned()
    outcome_of(sim, Outcome.FAILURE)
    assert "one" in refused(sim, "request_check", grudge=1, **TALK)
    sim = commit(sim)
    assert only(sim).refused
    assert "no more talk" in refused(sim, "request_check", grudge=1, **TALK)
    call(rematch(sim), "fight_move", **FLEE)
    assert not only(sim).refused


def test_mf_s7_the_check_is_at_least_hard_at_the_foes_tier() -> None:
    sim = warned()
    assert "at least hard" in refused(sim, "request_check", grudge=1, **{**TALK, "difficulty": "routine"})
    assert "at least hard" in refused(sim, "request_check", grudge=1, **{**TALK, "challenge_tier": 0})
    assert "no foe" in refused(sim, "request_check", grudge=9, **TALK)


def test_mf_s7_a_yielding_foe_in_a_rematch_settles_it() -> None:
    sim = rematch(arrived())
    call(sim, "end_fight", reason="it slinks off for good")
    assert not sim.state.grudges


def test_mf_s7_the_narrator_cannot_close_or_dodge_it() -> None:
    sim = arrived(MARA)
    assert "grudge" in refused(sim, "resolve_hook", hook_id=hook(sim).id, reason="it left")
    assert "grudge" in refused(sim, "start_fight", foes=[{**MARA, "threat": "minion"}], reason="x")


# Rifts.


def test_mf_s7_a_rift_foe_waits_on_its_floor_and_ends_with_the_rift() -> None:
    def in_rift() -> Simulation:
        sim = make()
        sim.emit("rift_entered", {"rift": "sunken_stair"})
        floor = next(r for r in DATA.rifts if r.id == "sunken_stair").floors[0]
        kind = DATA.foe_of(floor.foes[0])
        assert kind is not None
        foe = {"name": kind.name, "tier": kind.tier, "threat": kind.threat, "kind": kind.id}
        call(sim, "start_fight", foes=[foe] * (floor.group or 1), reason="x")
        call(sim, "end_fight", reason="x", got_away=True)
        sim.emit("rift_left", {"rift": "sunken_stair", "reason": "x"})
        return wait(sim, 20)

    sim = in_rift()
    assert "waits for you in" in hook(sim).description and hook(sim).due_day is None
    assert "waits in" in refused(sim, "start_fight", grudge=1, reason="x")
    sim.emit("rift_entered", {"rift": "sunken_stair"})
    rematch(sim)
    assert sim.state.fight is not None and sim.state.fight.foes[0].kind == only(sim).kind
    sim = in_rift()
    sim.emit("rift_closed", {"rift": "sunken_stair", "name": "x", "reason": "x"})
    mark_due(sim)
    assert not sim.state.grudges and all(h.resolved for h in sim.state.hooks if h.grudge)


# What the narrator and the player see.


def test_mf_s7_the_narrator_is_told_what_it_may_do() -> None:
    assert "Split-Ear" not in due_material(make().state, WORLD)
    sim = fought()
    assert "Grudge" not in due_material(sim.state, WORLD)  # Not before the engine lets it return.
    sim = warned()
    assert "has not found the character yet" in due_material(sim.state, WORLD)
    sim = arrived()
    told = due_material(sim.state, WORLD)
    assert "start_fight with grudge 1" in told and "introduce_npc each one" not in told
    assert "running always works" in due_material(rematch(sim).state, WORLD)


def test_mf_s7_the_left_off_card_names_who_is_coming() -> None:
    first = left_off(arrived().state, DATA).waiting[0]
    assert (first.who, first.why) == ("Split-Ear", "to settle the score with you")


def test_mf_s7_older_saves_load_and_start_with_their_next_fight() -> None:
    old = GameState().model_dump()
    del old["grudges"]
    old["hooks"] = [{"id": 1, "turn": 1, "description": "A debt", "due_condition": "soon"}]
    state = GameState.model_validate(old)
    assert state.grudges == [] and state.hooks[0].grudge is None
    assert replay([("fight_ended", {"result": "fled"})]).grudges == []


def test_mf_s7_the_same_seed_gives_the_same_return() -> None:
    assert only(warned()).model_dump() == only(warned()).model_dump()

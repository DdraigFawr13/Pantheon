"""MF7.S9 (D-216, docs/specs/pathfinder.md): the other twelve Rares, Light to Spirit."""

import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, answers, own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import adapted_s9 as s9
from pantheon.engine.own.parts import can_stop
from pantheon.engine.state import Ally, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world import adapted
from pantheon.world.loader import load_data
from tests.engine.own.test_shadow import the
from tests.engine.test_adapted_s8 import (
    ALL,
    CLEAN,
    HIT,
    MISS,
    PAIR,
    THREE,
    TOUGH,
    blows,
    cast,
    dice,
    guard,
    left,
    swing,
    tough,
    use,
)
from tests.engine.test_magic import DATA, character, damage, force, move, of
from tests.engine.test_own import attack, awake
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ELITE = {**TOUGH, "threat": "elite"}
GHOST = {**TOUGH, "name": "Ghost", "affinity": "spirit"}
PERSON = {**TOUGH, "name": "Osk", "person": True}


def refused(sim: Simulation, skill: str, how: str = "attack", **more: Any) -> str:
    """Why this skill can't be used in the fight now."""
    more = {"target": "f1", **more} if how == "attack" else more
    return no(armed(sim), "fight_move", move=how, stat="resolve", skill=skill, **more)


def attacks(force: Any, done: dict[str, Any]) -> int:
    """How many foes' attacks reached the character in a turn. Every roll after this is a Failure."""
    force(MISS)
    each = damage(guard(tough())["events"])
    came = [e for e in of(done["events"], "effect_applied") if e["source"] == "exchange"]
    return round(sum(e["amount"] for e in came) / each)


def know(sim: Simulation, name: str = "Tam", disposition: str = "friendly") -> Any:
    do(sim, "introduce_npc", name=name, role="ferryman", tier=1, disposition=disposition)
    return next(n for n in sim.state.npcs if n.name == name)


def won(sim: Simulation) -> Simulation:
    """The running fight, ended by beating every foe."""
    for foe in the(sim).foes:
        foe.hits_left = 1
    while sim.state.fight is not None:
        swing(sim, the(sim).standing[0].id)
    return sim


# All of them ------------------------------------------------------------------------------------------------


def mine() -> Any:
    return next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s9")


def test_the_slice_adds_twelve_rares_for_eight_old_ones() -> None:
    assert {s["id"] for s in mine().skills} == set(s9.RULES) and len(s9.RULES) == 12
    assert {s["rarity"] for s in mine().skills} == {"rare"} and not mine().changes
    assert {s["cost"] for s in mine().skills} == {24}
    news = {s.new for s in mine().swaps}
    beside = {"its_worst_fear", "call_them_back", "call_an_ancestor", "send_it_home"}
    assert len(mine().swaps) == len(news) == 8 and set(s9.RULES) - news == beside


@pytest.mark.parametrize("skill", sorted(s9.RULES))
def test_who_may_learn_them(skill: str) -> None:
    row = next(s for s in DATA.skills if s.id == skill)
    assert row.affinity is not None
    sim = awake()
    if row.affinity not in sim.state.affinities:
        sim.emit("affinity_woke", {"affinity": row.affinity, "value": 13, "rank": 1, "reason": "test"})
    sim.state.affinity_values[row.affinity] = 49
    assert affinity.learn_refusal(sim.state, DATA, row, row.rarity) is not None
    sim.state.affinity_values[row.affinity] = 50  # What a Rare needs.
    assert affinity.learn_refusal(sim.state, DATA, row, row.rarity) is None
    of_a_class = character("cinder_shot", rules=CANON).state
    assert affinity.closed_to(of_a_class, DATA, row) == f"{row.name} is only for the affinity rules"


@pytest.mark.parametrize("skill", sorted(s9.RULES))
def test_their_words_are_plain(skill: str) -> None:
    sim = awake(skill)
    row = next(s for s in DATA.skills if s.id == skill)
    effect = DATA.effect_of(row.effects[0])
    assert effect is not None and "—" not in row.fx + str(effect.params["says"])
    assert row.fx in sheet_words(sim.state, DATA, row)
    if row.form != "sense":  # A Sense carries no effect into a fight: its `fx` tells it.
        assert str(effect.params["says"]) in skill_words(sim.state, DATA, skill)


def test_each_swap_can_be_switched_off(tmp_path: Path) -> None:
    swaps = {s.old: s.new for s in mine().swaps}
    closed = set(DATA.adapted.closed)
    assert closed >= swaps.keys() and not closed & set(swaps.values())
    folder = shutil.copytree(WORLD / "data", tmp_path / "data")
    page = folder / "adapted" / "s9.yaml"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace(", why: ", ', "on": false, why: '), encoding="utf-8")
    off = set(load_data(folder).adapted.closed)
    assert off == closed - swaps.keys() | set(swaps.values())


def test_a_holder_of_a_replaced_skill_keeps_it(force: Any) -> None:
    sim = tough("t2_reaver_crimson_spear")
    force(HIT)
    assert attack(sim, "t2_reaver_crimson_spear")["result"]["outcome"] == "success"


# See All ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_see_all_reads_every_foe_and_leaves_your_move(force: Any, outcome: Outcome) -> None:
    sim = tough("see_all", foes=PAIR)
    turn = the(sim).exchange
    force(outcome)
    move(armed(sim), move="cast", skill="see_all", target="f1")
    assert the(sim).exchange == turn  # The move is still to come.
    assert [f.sense_bonus for f in the(sim).foes] == ([10, 10] if outcome in CLEAN else [0, 0])
    assert bool(own.lasting(sim.state, DATA)) == (outcome in CLEAN)


def test_see_all_lasts_an_hour_outside_a_fight() -> None:
    sim = awake("see_all")
    use(sim, "see_all", "the whole hall")
    assert "can't tell a lie" in str(own.lasting(sim.state, DATA))
    assert "already" in no(
        sim, "cast", skill="see_all", purpose="use", target="x", stat="resolve", challenge_tier=1
    )
    sim.state.minutes += 60
    assert not own.lasting(sim.state, DATA)


# End All Curses ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_end_all_curses_ends_backlash_in_a_fight(force: Any, outcome: Outcome) -> None:
    sim = tough("end_all_curses")
    sim.state.exhausted, sim.state.strains = True, {"resolve": 10}
    force(outcome)
    done = move(armed(sim), move="cast", skill="end_all_curses")
    ends = outcome is not MISS
    assert (sim.state.exhausted, bool(sim.state.strains)) == (not ends, not ends)
    assert len(of(done["events"], "backlash_cleansed")) == (2 if ends else 0)


def test_end_all_curses_frees_you_or_someone_else_outside_a_fight() -> None:
    sim = awake("end_all_curses")
    sim.state.exhausted = True
    use(sim, "end_all_curses", "self")
    assert not sim.state.exhausted
    sim = awake("end_all_curses")
    tam = know(sim)
    tam.ailments.append("a fever")
    sim.state.exhausted = True
    said = use(sim, "end_all_curses", "Tam")["result"]
    assert "learns who put it there" in str(said) and sim.state.exhausted  # Only theirs ends.
    assert not next(n for n in sim.state.npcs if n.name == "Tam").ailments
    sim = awake("end_all_curses")
    assert "the old miller" in str(use(sim, "end_all_curses", "the old miller")["result"])


# Its Worst Fear ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_its_worst_fear_keeps_a_foe_busy_and_hurts_it(
    force: Any, monkeypatch: pytest.MonkeyPatch, outcome: Outcome
) -> None:
    sim = tough("its_worst_fear", foes=PAIR)
    dice(sim, monkeypatch, 2)  # It never sees through it.
    force(outcome)
    done = attack(sim, "its_worst_fear")
    if outcome not in CLEAN:
        assert left(sim) == [9, 9] and blows(sim)[0] > 0
        return
    assert left(sim) == [8, 9] and attacks(force, done) == 1  # Only the other one attacks.
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"fights its worst fear, not you": 2}
    for after in (7, 6):
        assert blows(sim)[0] == 0 < blows(sim)[1]
        guard(sim)
        assert left(sim) == [after, 9]
    assert blows(sim)[0] > 0  # Three turns, and it is over.


def test_its_worst_fear_ends_once_the_foe_sees_through_it(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = tough("its_worst_fear")
    dice(sim, monkeypatch, 1)
    force(HIT)
    attack(sim, "its_worst_fear")
    assert left(sim) == [9] and blows(sim)[0] > 0


# Call Them Back ---------------------------------------------------------------------------------------------


def test_call_them_back_brings_back_who_just_died() -> None:
    sim = awake("call_them_back")
    know(sim)
    use(sim, "call_them_back", "Tam")
    for state in (sim.state, replay(sim.events)):
        assert state.npcs[-1].hurt_until == state.day + 7 and not state.npcs[-1].gone and state.exhausted
    rest(sim)
    assert not sim.state.exhausted


def test_call_them_back_is_only_for_who_has_just_died() -> None:
    args = {"skill": "call_them_back", "purpose": "use", "stat": "resolve", "challenge_tier": 1}
    for kind, why in {"lost": "not dead", "dead": "died too long ago"}.items():
        sim = awake("call_them_back")
        tam = know(sim)
        tam.gone, tam.dead = True, kind == "dead"
        assert why in no(sim, "cast", target="Tam", **args)


def test_call_them_back_works_for_someone_only_the_story_knows() -> None:
    sim = awake("call_them_back")
    assert "the drowned girl" in str(use(sim, "call_them_back", "the drowned girl")["result"])
    assert sim.state.exhausted


@pytest.mark.parametrize("outcome", ALL)
def test_call_them_back_in_a_fight_is_for_a_companion_who_is_down(force: Any, outcome: Outcome) -> None:
    sim = tough("call_them_back")
    assert "nobody at your side is down" in refused(sim, "call_them_back", "cast")
    dog = the(sim).ally = Ally(name="Dog", style="blade", tier=1, hits_left=1, act="strike")
    assert "nobody at your side is down" in refused(sim, "call_them_back", "cast")
    dog.hits_left = 0
    force(outcome)
    done = move(armed(sim), move="cast", skill="call_them_back")
    assert len(of(done["events"], "ally_part")) == (outcome in CLEAN) and dog.raised == (outcome in CLEAN)
    assert sim.state.exhausted  # Whatever the roll, as its card says.


# Touch of the Grave -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_touch_of_the_grave_leaves_one_hit(force: Any, outcome: Outcome) -> None:
    sim = tough("touch_of_the_grave", foes=PAIR)
    force(outcome)
    attack(sim, "touch_of_the_grave")
    assert left(sim) == [1 if outcome in CLEAN else 9, 9]


@pytest.mark.parametrize("hits", [9, 4, 3, 2])
def test_touch_of_the_grave_halves_an_elite(force: Any, hits: int) -> None:
    sim = tough("touch_of_the_grave", foes=(ELITE,), hits=hits)
    force(HIT)
    attack(sim, "touch_of_the_grave")
    assert the(sim).foes[0].hp == hits * 35 // 2


def test_touch_of_the_grave_never_takes_the_last_hit() -> None:
    sim = tough("touch_of_the_grave", hits=1)
    assert "works only on a foe with more than 35" in refused(sim, "touch_of_the_grave")


# Take Control -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_take_control_turns_a_foe_to_your_side(force: Any, outcome: Outcome) -> None:
    sim = tough("take_control", foes=THREE)
    force(outcome)
    done = attack(sim, "take_control")
    foe = the(sim).foes[0]
    if outcome not in CLEAN:
        assert not foe.ours and "choose" not in done["result"]
        return
    assert foe.ours and left(sim) == [9, 8, 9] and attacks(force, done) == 2
    assert own.foe_marks(sim.state, DATA, foe) == {"on your side": 1}
    assert blows(sim)[0] == 0 and not can_stop(sim, foe)  # Nothing is left of it to stop.
    assert "one of ['f2', 'f3']" in no(armed(sim), "fight_move", move="attack", stat="vigor", target="f1")
    guard(sim)
    assert left(sim) == [9, 7, 9]
    the(sim).foes[1].hits_left = 0
    guard(sim)
    assert left(sim) == [9, 0, 8]


def test_the_last_ones_on_your_side_run_and_may_come_back(force: Any) -> None:
    sim = tough("take_control", foes=(PERSON, TOUGH))
    force(HIT)
    attack(sim, "take_control")
    the(sim).foes[1].hits_left = 1
    done = guard(sim)  # Osk takes the last hit of the other, then runs.
    assert sim.state.fight is None and len(of(done["events"], "fight_ended")) == 1
    assert [g.name for g in sim.state.grudges] == ["Osk"]


def test_an_elite_makes_one_attack_that_you_choose(force: Any) -> None:
    sim = tough("take_control", foes=(ELITE, TOUGH))
    force(HIT)
    assert attack(sim, "take_control")["result"]["choose"] == ["attack f1", "attack f2"]
    for choice, after in {"attack f2": [9, 7], "attack f1": [7, 9]}.items():
        sim = tough("take_control", foes=(ELITE, TOUGH))
        attack(sim, "take_control")
        move(sim, move="attack", skill="take_control", target="f1", choice=choice)
        assert left(sim) == after and not the(sim).foes[0].ours and blows(sim)[0] > 0


def test_an_elite_alone_attacks_itself(force: Any) -> None:
    sim = tough("take_control", foes=(ELITE,))
    force(HIT)
    done = attack(sim, "take_control")
    assert "choose" not in done["result"] and left(sim) == [7]


def test_a_last_guardian_is_free_again_and_does_not_run(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(s9, "_last_floor", lambda sim: True)
    sim = tough("take_control", foes=PAIR)
    force(HIT)
    attack(sim, "take_control")
    assert the(sim).foes[0].ours
    the(sim).foes[1].hits_left = 1
    guard(sim)
    assert left(sim) == [9, 0] and not the(sim).foes[0].ours and blows(sim)[0] > 0


# Turn Them on Each Other ------------------------------------------------------------------------------------


def test_turn_them_on_each_other_sends_attacks_round(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("turn_them_on_each_other", foes=THREE)
    dice(sim, monkeypatch, 1)  # Each one goes astray.
    force(HIT)
    done = attack(sim, "turn_them_on_each_other")
    assert not damage(done["events"]) and left(sim) == [8, 9, 8]  # The first does not attack this turn.
    assert "Turn Them on Each Other: 2 turns" in str(own.chips(sim.state, DATA))
    guard(sim)
    assert left(sim) == [7, 8, 7]
    guard(sim)
    force(MISS)
    done = guard(sim)  # A fourth turn: the song is over.
    assert left(sim) == [6, 7, 6] and attacks(force, done) == 3


def test_turn_them_on_each_other_goes_by_chance(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("turn_them_on_each_other", foes=PAIR)
    dice(sim, monkeypatch, 2)
    force(HIT)
    assert attacks(force, attack(sim, "turn_them_on_each_other")) == 1 and left(sim) == [9, 9]
    dice(sim, monkeypatch, 1)
    the(sim).foes[1].hits_left = 0
    assert not damage(guard(sim)["events"]) and left(sim) == [9, 0]  # Alone, it does nothing.


@pytest.mark.parametrize("outcome", [Outcome.SUCCESS_AT_COST, MISS])
def test_turn_them_on_each_other_needs_a_clean_roll(force: Any, outcome: Outcome) -> None:
    sim = tough("turn_them_on_each_other", foes=PAIR)
    force(outcome)
    attack(sim, "turn_them_on_each_other")
    assert not own.chips(sim.state, DATA)


# Set a Task -------------------------------------------------------------------------------------------------


def test_set_a_task_on_someone_who_agrees_one_at_a_time() -> None:
    sim = awake("set_a_task")
    know(sim)
    know(sim, "Ulla", "hostile")
    args = {"skill": "set_a_task", "purpose": "use", "stat": "intellect", "challenge_tier": 1}
    assert "a colon" in no(sim, "cast", target="Tam", **args)
    assert "agrees" in no(sim, "cast", target="Ulla: go home", **args)
    assert "agrees" in no(sim, "cast", target="Nobody: go home", **args)
    use(sim, "set_a_task", "Tam: bring back the bell")
    task = sim.state.hooks[-1]
    assert task.who == "Tam" and task.deadline_day == sim.state.day + 7 and not task.resolved
    assert "Tam must do the task" in str(own.lasting(sim.state, DATA))
    assert "one at a time" in no(sim, "cast", target="Tam: sing", **args)
    task.resolved = True
    assert not own.lasting(sim.state, DATA)
    assert not next(n for n in sim.state.npcs if n.name == "Tam").deeds  # They agreed to it.


def test_set_a_task_on_someone_you_have_beaten_today() -> None:
    sim = won(tough("set_a_task", foes=(PERSON,)))
    know(sim, "Osk", "hostile")
    use(sim, "set_a_task", "Osk: leave the valley")
    assert sim.state.hooks[-1].who == "Osk"
    osk = next(n for n in sim.state.npcs if n.name == "Osk")
    assert [d.kind for d in osk.deeds] == ["harm"]


def test_set_a_task_is_a_plain_bind_in_a_fight(force: Any) -> None:
    sim = tough("set_a_task")
    force(HIT)
    move(armed(sim), move="cast", skill="set_a_task", target="f1")
    assert the(sim).foes[0].conditions["held"] == 1 and blows(sim) == [0]
    assert "cooling down" in refused(sim, "set_a_task", "cast", target="f1")


# Nothing Gets Through ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_nothing_gets_through_either_way_for_two_turns(force: Any, outcome: Outcome) -> None:
    sim = tough("nothing_gets_through", foes=PAIR)
    force(outcome)
    assert not damage(cast(sim, "nothing_gets_through")["events"])
    assert blows(sim) == [0, 0]
    assert no(armed(sim), "fight_move", move="attack", stat="vigor", target="f1")
    force(MISS)
    assert not damage(guard(sim)["events"])
    assert min(blows(sim)) > 0 and not own.chips(sim.state, DATA)
    force(HIT)
    swing(sim)
    assert left(sim)[0] < 9


def test_you_can_talk_or_leave_while_nothing_gets_through(force: Any) -> None:
    sim = tough("nothing_gets_through", foes=(PERSON, PERSON))
    force(HIT)
    cast(sim, "nothing_gets_through")
    talk = move(armed(sim), move="settle", stat="presence", target="f1")
    assert talk["result"]["outcome"] == "success"
    sim = tough("nothing_gets_through", foes=PAIR)
    cast(sim, "nothing_gets_through")
    force(MISS)  # No roll is asked for.
    move(armed(sim), move="flee", stat="agility")
    assert sim.state.fight is None


# Pull the Strings -------------------------------------------------------------------------------------------


def bleeding(*foes: dict[str, Any]) -> Simulation:
    sim = tough("pull_the_strings", foes=foes)
    the(sim).foes[0].conditions["bleeding"] = 5
    return sim


def test_pull_the_strings_needs_a_bleeding_foe() -> None:
    assert "bleeding" in refused(tough("pull_the_strings"), "pull_the_strings")


@pytest.mark.parametrize("outcome", ALL)
def test_pull_the_strings_asks_after_a_clean_roll(force: Any, outcome: Outcome) -> None:
    sim = bleeding(*PAIR)
    force(outcome)
    done = attack(sim, "pull_the_strings")
    asked = ["attack f1", "attack f2", "fall"] if outcome in CLEAN else None
    assert done["result"].get("choose") == asked
    assert not [e for e in of(done["events"], "effect_applied") if e["source"] == "own"]


@pytest.mark.parametrize("choice", ["attack f1", "attack f2", "fall"])
def test_pull_the_strings_does_what_you_choose(force: Any, choice: str) -> None:
    sim = bleeding(*PAIR)
    force(HIT)
    attack(sim, "pull_the_strings")
    done = move(sim, move="attack", skill="pull_the_strings", target="f1", choice=choice)
    drawn = [h for h in of(done["events"], "foe_hit") if "attack" in str(h.get("tag"))]
    assert [(h["foe"], h["hits"]) for h in drawn] == ([] if choice == "fall" else [(choice[-2:], 2)])
    assert ("prone" in the(sim).foes[0].conditions) == (choice == "fall")
    paid = [e for e in of(done["events"], "effect_applied") if e["source"] == "own"]
    assert [e["amount"] for e in paid] == [7] and sim.state.max_hp == 70
    assert "cooling down" in refused(sim, "pull_the_strings")


# Call an Ancestor -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_the_soldier_hits_every_third_turn_to_the_end(force: Any, outcome: Outcome) -> None:
    sim = tough("call_an_ancestor", foes=PAIR)
    assert "soldier" in refused(sim, "call_an_ancestor", "guard")
    force(outcome)
    cast(sim, "call_an_ancestor", choice="soldier")
    waits = ["in 1 turn", "at the end of this turn", "in 2 turns", "in 1 turn", "at the end of this turn"]
    for when, after in zip(waits, (9, 8, 8, 8, 7), strict=True):
        assert f"Call an Ancestor: the soldier hits {when}" in str(own.chips(sim.state, DATA))
        guard(sim)
        assert left(sim) == [after, 9]


def test_the_healer_heals_each_turn(force: Any) -> None:
    sim = tough("call_an_ancestor")
    force(HIT)
    cast(sim, "call_an_ancestor", choice="healer")
    sim.state.wounds = 50
    move(armed(sim), move="guard")
    assert sim.state.wounds < 50 and left(sim) == [9]


def test_the_liar_makes_one_attack_in_four_miss(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("call_an_ancestor", foes=PAIR)
    force(HIT)
    cast(sim, "call_an_ancestor", choice="liar")
    dice(sim, monkeypatch, 1, 2)
    force(MISS)
    assert attacks(force, guard(sim)) == 1 and left(sim) == [9, 9]


# Send It Home -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_send_it_home_sends_a_spirit_away(force: Any, outcome: Outcome) -> None:
    sim = tough("send_it_home", foes=(GHOST, TOUGH))
    force(outcome)
    attack(sim, "send_it_home")
    assert (the(sim).foes[0] in the(sim).standing) == (outcome not in CLEAN)


def test_send_it_home_halves_a_great_spirit(force: Any) -> None:
    sim = tough("send_it_home", foes=({**GHOST, "threat": "elite"},))
    force(HIT)
    attack(sim, "send_it_home")
    assert the(sim).foes[0].hp == 9 * 35 // 2


def test_send_it_home_stops_a_living_foe_for_a_turn(force: Any) -> None:
    sim = tough("send_it_home", foes=PAIR)
    force(HIT)
    attack(sim, "send_it_home")
    assert left(sim) == [8, 9] and blows(sim)[0] == 0 < blows(sim)[1]
    guard(sim)
    assert blows(sim)[0] > 0


def test_what_works_only_on_the_story_is_told() -> None:
    for skill, target in {
        "send_it_home": "the ghost on the stair",
        "nothing_gets_through": "the gate",
    }.items():
        assert target in str(use(awake(skill), skill, target)["result"])


# Saves ------------------------------------------------------------------------------------------------------


def test_a_fight_with_them_in_it_is_kept_by_a_save(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("take_control", "call_an_ancestor", foes=THREE)
    force(HIT)
    attack(sim, "take_control")
    cast(sim, "call_an_ancestor", choice="soldier")
    again = GameState.model_validate_json(sim.state.model_dump_json())
    assert again == sim.state and own.chips(again, DATA) == own.chips(sim.state, DATA)
    assert again.fight is not None and again.fight.foes[0].ours


def test_a_fight_goes_on_from_an_elite_that_waits_for_its_order(force: Any) -> None:
    sim = tough("take_control", foes=(ELITE, TOUGH))
    force(HIT)
    attack(sim, "take_control")
    said = "Take Control works: choose now (attack itself or attack Brute)"
    assert answers.chips(sim.state, DATA) == [said]
    assert "waits for the player's choice" in no(armed(sim), "fight_move", move="guard", stat="vigor")


def test_revive_budget_is_a_preview_only() -> None:
    from pantheon.ui.cli.foe_lines import revive_budget

    sim = tough("call_them_back")
    state, data = sim.state, sim.rules.data
    assert not revive_budget(state, data)
    ally = the(sim).ally = Ally(name="Dog", style="blade", tier=1, hits_left=1, act="strike")
    before = state.model_copy(deep=True)
    assert "mana" in revive_budget(state, data).lower()
    assert before == state
    ally.hits_left = 0
    state.mana_spent = state.max_mana
    assert "overspend" in revive_budget(state, data)
    assert state.mana == 0
    ally.raised = True
    assert not revive_budget(state, data)

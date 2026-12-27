"""MF7.S3 (D-216, docs/specs/pathfinder.md): the twelve plays of the other ten affinities."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, own, talent_days
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import adapted_s3
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.narrator.notices import check_notice
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import skill_words
from pantheon.world import adapted
from pantheon.world.loader import _effect_problems, _magic_problems
from pantheon.world.yamlio import read_yaml
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_own import CLASSES, NAMES, attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

TOP, HIT, COST, MISS = Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
ALL = (TOP, HIT, COST, MISS)
FILE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s3")
NEW = tuple(str(s["id"]) for s in FILE.skills)
ROWS = {s.id: s for s in DATA.skills}
SPEC = Path(WORLD).parent / "docs" / "specs" / "pathfinder"


def blow(sim: Simulation, foe: int = 0) -> int:
    armed(sim)
    return blow_percent(sim.state, DATA, the(sim).foes[foe])


def bonus(sim: Simulation, move_: str | None, target: str | None = None, category: str | None = None) -> int:
    return sum(n for _, n in own.check_bonuses(sim.state, DATA, own.Check(move_, None, target, category)))


def guard(sim: Simulation, skill: str, target: str | None = None) -> dict[str, Any]:
    aim = {"target": target} if target else {}
    return move(armed(sim), move="guard", skill=skill, **aim)


def used(skill: str, target: str) -> dict[str, Any]:
    return {"skill": skill, "purpose": "use", "target": target, "stat": "resolve", "challenge_tier": 1}


def cut_down(sim: Simulation, foe: int, left: int) -> None:
    the(sim).foes[foe].hits_left = left


def replayed(sim: Simulation) -> GameState:
    again = GameState()
    for kind, payload in sim.events:
        apply_event(again, kind, payload)
    return again


# The rows ---------------------------------------------------------------------------------------------------


def test_the_twelve_are_those_of_the_spec() -> None:
    spec = {
        r["id"]: r
        for r in read_yaml((SPEC / "abilities.yaml").read_text(encoding="utf-8"))
        if r.get("slice") == "S3"
    }
    assert set(spec) == {*NEW, *(c.id for c in FILE.changes)} == set(adapted_s3.RULES)
    for id_, row in spec.items():
        assert (ROWS[id_].name, ROWS[id_].rarity) == (row["name"], row["rarity"])
        assert (ROWS[id_].affinity,) == tuple(row["affinities"])
    assert {(s.old, s.new) for s in FILE.swaps} == {(o, i) for i, r in spec.items() for o in r["replaces"]}


def test_the_loader_finds_no_problem() -> None:
    assert not _effect_problems(DATA, NAMES) and not _magic_problems(DATA, NAMES, CLASSES)


@pytest.mark.parametrize("swap", FILE.swaps, ids=lambda s: s.old)
def test_a_swap_can_be_switched_off(swap: adapted.Swap) -> None:
    """On: the new one is offered and the old one is not. Off: the other way round."""
    assert swap.new is not None
    sim, name = awake(), ROWS[swap.new].affinity
    assert name is not None

    def offered(on: bool) -> tuple[bool, bool]:
        file = FILE.model_copy(update={"swaps": (swap.model_copy(update={"on": on}),)})
        raw = {"skills": [{"id": i} for i in (*ROWS, *())], "talents": {"talents": []}, "purposes": []}
        raw["skills"] = [r for r in raw["skills"] if r["id"] not in NEW]  # type: ignore[index]
        closed = adapted.merge(raw, [file])["adapted"]["closed"]
        now = DATA.model_copy(update={"adapted": DATA.adapted.model_copy(update={"closed": closed})})
        old, new = (affinity.closed_to(sim.state, now, ROWS[str(i)]) is None for i in (swap.old, swap.new))
        return old, new

    assert offered(True) == (False, True) and offered(False) == (True, False)


def test_a_skill_that_needs_another_is_never_lent() -> None:
    pool = {s.id for s in talent_days.lendable(awake().state, DATA)}
    assert not pool & {"boil_the_blood", "big_finish", "smoke_burst"}
    assert {"final_mercy", "lend_luck", "slow_down"} <= pool


# Mark with Light


@pytest.mark.parametrize("outcome", ALL)
def test_mark_with_light(force: Any, outcome: Outcome) -> None:
    sim = facing("mark_with_light", foes=TWO)
    force(outcome)
    done = attack(sim, "mark_with_light")
    clean = outcome in (TOP, HIT)
    assert struck(done) == {TOP: 2, MISS: 0}.get(outcome, 1)
    assert not of(done["events"], "condition_applied")
    assert (bonus(sim, "attack", "f1"), bonus(sim, "attack", "f2")) == (10 * clean, 0)
    assert bonus(sim, "guard", "f1") == 0
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == ({"glowing": 3} if clean else {})


def test_the_light_lasts_three_more_turns_through_attacks(force: Any) -> None:
    sim = facing("mark_with_light", hits=30)
    force(HIT)
    attack(sim, "mark_with_light")
    for _ in range(3):
        assert bonus(sim, "attack", "f1") == 10
        attack(sim)
    assert bonus(sim, "attack", "f1") == 0


# Unseen by One


def test_unseen_by_one_stops_one_foe_for_three_turns() -> None:
    sim = facing("unseen_by_one", foes=TWO)
    done = move(armed(sim), move="flee", target="f1", skill="unseen_by_one")
    assert not of(done["events"], "check_resolved") and damage(done["events"])  # The other one strikes.
    for _ in range(2):
        assert blow(sim, 0) == 0 < blow(sim, 1)
        move(armed(sim), move="guard")
    assert blow(sim, 0) > 0
    why = no(sim, "fight_move", move="flee", target="f1", skill="unseen_by_one", stat="agility")
    assert "once on each foe" in why


def test_unseen_by_one_spares_the_turn_it_is_used_in() -> None:
    sim = facing("unseen_by_one")
    done = move(armed(sim, "heavy"), move="flee", target="f1", skill="unseen_by_one")
    assert not damage(done["events"])


@pytest.mark.parametrize("outcome", ALL)
def test_an_attack_on_it_does_one_more_hit_and_ends_it(force: Any, outcome: Outcome) -> None:
    sim = facing("unseen_by_one", foes=TWO)
    move(armed(sim), move="flee", target="f1", skill="unseen_by_one")
    force(HIT)
    assert struck(move(armed(sim), move="attack", target="f2"), "f2") == 1 and blow(sim) == 0
    force(outcome)
    assert struck(attack(sim)) == {TOP: 3, HIT: 2, COST: 1, MISS: 0}[outcome]
    assert blow(sim) > 0
    force(HIT)
    assert struck(attack(sim)) == 1


def test_unseen_by_one_gets_past_a_person_outside(force: Any) -> None:
    sim = awake("unseen_by_one")
    force(HIT)
    do(sim, "cast", skill="unseen_by_one", purpose="pass", target="guard", stat="agility", challenge_tier=1)
    assert sim.state.lasting["pass"].skill == "unseen_by_one"


# Do No Harm


@pytest.mark.parametrize("outcome", ALL)
def test_do_no_harm_lets_half_the_attacks_miss(force: Any, outcome: Outcome) -> None:
    sim = facing("do_no_harm")
    force(outcome)
    guard(sim, "do_no_harm")
    assert "Do No Harm" in own.chips(sim.state, DATA) and bonus(sim, "settle", "f1") == 10
    assert bonus(sim, "attack", "f1") == 0
    force(COST)
    hurt = 0
    for _ in range(200):
        sim.state.wounds = 0
        hurt += bool(damage(move(armed(sim), move="guard")["events"]))
    assert 75 <= hurt <= 125
    assert "Do No Harm" in own.chips(sim.state, DATA)  # A guard hurts nobody.


@pytest.mark.parametrize("outcome", ALL)
def test_do_no_harm_ends_with_the_first_hit(force: Any, outcome: Outcome) -> None:
    sim = facing("do_no_harm")
    force(HIT)
    guard(sim, "do_no_harm")
    force(outcome)
    done = attack(sim)
    ends = outcome is not MISS
    assert ("Do No Harm ends: a foe was hurt" in done["result"]["summary"]) == ends
    assert bonus(sim, "settle", "f1") == (0 if ends else 10)
    assert "once a fight" in no(sim, "fight_move", move="guard", skill="do_no_harm", stat="resolve")


def test_do_no_harm_ends_with_a_hit_from_a_condition(force: Any) -> None:
    sim = facing("do_no_harm")
    the(sim).foes[0].conditions["bleeding"] = 3
    force(HIT)
    done = guard(sim, "do_no_harm")
    assert of(done["events"], "foe_hit") and bonus(sim, "settle", "f1") == 0
    assert "Do No Harm ends: a foe was hurt" in ledger_lines(done["events"], DATA)


def test_a_companions_hit_does_not_end_it(force: Any) -> None:
    sim = facing("do_no_harm")
    force(HIT)
    guard(sim, "do_no_harm")
    sim.emit("foe_hit", {"foe": "f1", "name": "Brute", "hits": 1, "damage": 35, "source": "companion"})
    move(armed(sim), move="guard")
    assert bonus(sim, "settle", "f1") == 10


# Final Mercy


def test_final_mercy_needs_a_foe_on_its_last_hit() -> None:
    sim = facing("final_mercy", hits=2)
    mana = sim.state.mana
    why = no(sim, "fight_move", move="attack", target="f1", skill="final_mercy", stat="resolve")
    assert "at 35 HP or less" in why and sim.state.mana == mana


@pytest.mark.parametrize("intent", ["strike", "guard"])
def test_final_mercy_fells_it_with_no_roll_and_heals(intent: str) -> None:
    sim = facing("final_mercy", foes=TWO, hits=1)
    the(sim).foes[0].threat = "standard"  # An elite takes a roll.
    sim.state.wounds = 30
    cut_down(sim, 1, 1)
    check = {"move": "attack", "target": "f1", "skill": "final_mercy", "stat": "resolve"}
    assert check_terms(sim.state, DATA, check).sure == "Final Mercy always works"
    done = move(armed(sim, intent), move="attack", target="f1", skill="final_mercy")
    assert not of(done["events"], "check_resolved")
    assert [f.id for f in the(sim).standing] == ["f2"]  # And no other foe is hit.
    healed = [p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
    assert healed == [-(-sim.state.max_hp * 8 // 100)]
    again = {"move": "attack", "target": "f2", "skill": "final_mercy", "stat": "resolve"}
    assert "cooling down" in no(sim, "fight_move", **again)


@pytest.mark.parametrize(("outcome", "falls"), [(HIT, True), (MISS, False)])
def test_final_mercy_rolls_against_an_elite(force: Any, outcome: Outcome, falls: bool) -> None:
    sim = facing("final_mercy", foes=TWO, hits=1)
    sim.state.wounds = 30
    check = {"move": "attack", "target": "f1", "skill": "final_mercy", "stat": "resolve"}
    assert the(sim).foes[0].threat == "elite" and not check_terms(sim.state, DATA, check).sure
    force(outcome)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="final_mercy")
    assert of(done["events"], "check_resolved") and (the(sim).foes[0].hits_left == 0) == falls
    assert any(p["kind"] == "heal" for p in of(done["events"], "effect_applied")) == falls


def test_final_mercy_wins_a_fight() -> None:
    sim = facing("final_mercy", foes=(HOUND,), hits=1)
    done = attack(sim, "final_mercy")
    assert of(done["events"], "fight_ended")[0]["result"] == "victory" and of(done["events"], "xp_gained")


# Move by Thought


@pytest.mark.parametrize("outcome", ALL)
def test_move_by_thought_halves_one_foes_attack_this_turn(force: Any, outcome: Outcome) -> None:
    def paid(skill: str | None) -> int:
        sim = facing("move_by_thought")
        force(outcome)
        done = guard(sim, skill, "f1") if skill else move(armed(sim), move="guard")
        if skill:
            assert blow(sim) == blow(facing())  # Over by the next turn.
            assert "cooling down" in no(
                sim, "fight_move", move="guard", skill=skill, target="f1", stat="intellect"
            )
        return damage(done["events"])

    whole, halved = paid(None), paid("move_by_thought")
    assert halved <= -(-whole // 2)


def test_move_by_thought_outside_a_fight() -> None:
    sim = awake("move_by_thought")
    mana = sim.state.mana
    done = do(sim, "cast", **used("move_by_thought", "the key"))
    assert "the key" in done["result"]["summary"] and sim.state.mana == mana - 10
    assert not of(done["events"], "check_resolved")


# Marching Song


def test_marching_song_makes_a_flight_sure() -> None:
    sim = facing("marching_song")
    flight = {"move": "flee", "stat": "agility"}
    assert not check_terms(sim.state, DATA, flight).sure
    move(armed(sim), move="flee", skill="marching_song")
    assert check_terms(sim.state, DATA, flight).sure == "Marching Song always works"
    done = move(sim, **flight)
    assert of(done["events"], "fight_ended")[0]["result"] == "fled" and not damage(done["events"])


def test_marching_song_helps_a_flight_on_its_own_turn_only(force: Any) -> None:
    sim = facing("marching_song")
    move(armed(sim), move="flee", skill="marching_song")
    force(HIT)
    assert struck(move(armed(sim), move="attack", target="f1")) == 1
    assert not check_terms(sim.state, DATA, {"move": "flee", "stat": "agility"}).sure


def test_marching_song_on_the_road_once_a_day() -> None:
    sim = awake("marching_song")
    use = used("marching_song", "the road")
    done = do(sim, "cast", **use)
    assert "half the time" in done["result"]["summary"].replace("\n", " ")
    [row] = own.lasting(sim.state, DATA)
    assert row["name"] == "Marching Song" and "twice as fast" in row["does"]
    assert "today" in no(sim, "cast", **use)
    rest(sim)
    rest(sim)
    rest(sim)
    rest(sim)
    assert not own.lasting(sim.state, DATA)
    do(sim, "cast", **use)


def test_marching_song_stays_as_it_was_on_the_class_rules() -> None:
    sim = fight(character("marching_song", rules=CANON), "strike", foes=(BRUTE,))
    move(armed(sim), move="flee", skill="marching_song")
    assert not check_terms(sim.state, DATA, {"move": "flee", "stat": "agility"}).sure


# Big Finish


def ready(*skills: str) -> Simulation:
    sim = facing("big_finish", *skills, hits=30)
    sim.emit("own_changed", {"key": "big_finish", "to": 1})
    return sim


def test_big_finish_waits_for_a_song(force: Any) -> None:
    sim = facing("big_finish")
    force(HIT)
    guard(sim, "big_finish")
    assert "Big Finish ready" in own.chips(sim.state, DATA)
    force(MISS)
    done = attack(sim)  # Nothing is running.
    assert "second" not in of(done["events"], "check_resolved")[0]
    assert "Big Finish ready" in own.chips(sim.state, DATA)
    assert "once a fight" in no(sim, "fight_move", move="guard", skill="big_finish", stat="presence")


@pytest.mark.parametrize("first", ALL)
def test_big_finish_rolls_a_failure_again_and_ends_the_verses(force: Any, first: Outcome) -> None:
    sim = ready("bring_it_home", "resounding_chorus")
    sim.emit("count_changed", {"count": "verse", "to": 2, "tag": "set by the test"})
    force(first, HIT)
    done = attack(sim)
    [check] = of(done["events"], "check_resolved")
    again = first is MISS
    assert check["outcome"] == (HIT if again else first).value and ("second" in check) == again
    assert the(sim).counts.get("verse", 0) == (0 if again else 2)
    assert ("The verses end" in done["result"]["summary"]) == again
    assert ("rolled again after a failure with Big Finish" in check_notice(check)) == again
    assert ("Big Finish ready" in own.chips(sim.state, DATA)) != again


def test_big_finish_ends_a_held_note(force: Any) -> None:
    sim = ready("hold_the_note", "let_it_ring")
    force(HIT)
    move(armed(sim, "guard"), move="guard", skill="hold_the_note")
    move(armed(sim, "guard"), move="guard")
    assert the(sim).counts["note"] and the(sim).own["holding"]
    force(MISS, HIT)
    attack(sim)
    assert not the(sim).counts.get("note") and not the(sim).own.get("holding")


def test_big_finish_ends_one_song_and_keeps_the_verses(force: Any) -> None:
    song = next(
        s
        for s in DATA.skills
        if s.affinity == "song"
        and s.form == "ward"
        and any((e := DATA.effect_of(i)) is not None and e.kind == "regrow" for i in s.effects)
        and not s.cut
    )
    sim = ready(song.id, "bring_it_home", "resounding_chorus")
    force(HIT)
    move(armed(sim, "guard"), move="guard", skill=song.id)
    sim.emit("count_changed", {"count": "verse", "to": 2, "tag": "set by the test"})
    up = [e for e in the(sim).self_effects if e.left > 0]
    assert len(up) == 1
    force(MISS, HIT)
    done = attack(sim)
    assert not [e for e in the(sim).self_effects if e.left > 0] and the(sim).counts["verse"] == 2
    assert f"{up[0].name} ends with the big finish" in done["result"]["summary"]


# Lend Luck


@pytest.mark.parametrize("outcome", ALL)
def test_lend_luck_helps_two_rolls(force: Any, outcome: Outcome) -> None:
    sim = facing("lend_luck", hits=30)
    force(outcome)
    done = guard(sim, "lend_luck")
    assert "second" not in of(done["events"], "check_resolved")[0]  # Its own roll is not one of the two.
    assert "Lend Luck: 2 rolls" in own.chips(sim.state, DATA)
    force(MISS, HIT, HIT, MISS, MISS, HIT)
    results = [of(attack(sim)["events"], "check_resolved")[0] for _ in range(3)]
    assert [r["outcome"] for r in results] == ["success", "success", "failure"]
    assert ["second" in r for r in results] == [True, True, False]
    assert not own.chips(sim.state, DATA)


def test_lend_luck_says_so_on_the_card() -> None:
    sim = facing("lend_luck")
    check = {"move": "attack", "target": "f1", "stat": "intellect"}
    before = check_terms(sim.state, DATA, check)
    guard(sim, "lend_luck")
    terms = check_terms(sim.state, DATA, check)
    assert before.second is None and terms.second is not None and terms.second[1] == "Lend Luck"
    assert terms.odds == before.odds  # A second roll is a line, never a number (D-259).


# Boil the Blood


def test_boil_the_blood_needs_a_bleeding_foe() -> None:
    sim = facing("boil_the_blood")
    use = {"move": "attack", "target": "f1", "skill": "boil_the_blood", "stat": "vigor"}
    assert "bleeding foe" in no(sim, "fight_move", **use)


@pytest.mark.parametrize("outcome", ALL)
def test_boil_the_blood_costs_a_foe_a_hit_for_each_attack(force: Any, outcome: Outcome) -> None:
    sim = facing("boil_the_blood", foes=(BRUTE,), hits=20)
    foe = the(sim).foes[0]
    whole = blow(sim)
    foe.conditions["bleeding"] = 1
    force(outcome)
    done = attack(sim, "boil_the_blood")
    clean = outcome in (TOP, HIT)
    own_hits = [h["hits"] for h in of(done["events"], "foe_hit") if h["source"] != "bleeding"]
    assert own_hits == ([1] if clean else [])  # Its own attack, which is not stopped, cost it one.
    assert damage(done["events"])
    assert blow(sim) == (whole * 125 // 100 if clean else whole)
    assert own.foe_marks(sim.state, DATA, foe) == ({"boiling": 2} if clean else {})
    left = foe.hits_left
    move(armed(sim, "guard"), move="guard")  # It doesn't attack, so it costs nothing.
    assert foe.hits_left == left
    for _ in range(2):
        sim.state.wounds = 0
        move(armed(sim), move="guard")
    assert left - foe.hits_left == int(clean)  # One of its three turns was left.
    assert blow(sim) == whole


def test_boil_the_blood_reaches_no_other_foe_and_says_so(force: Any) -> None:
    sim = facing("boil_the_blood", foes=TWO, hits=20)
    the(sim).foes[0].conditions["bleeding"] = 3
    said = skill_words(sim.state, DATA, "boil_the_blood")
    assert "more foe" not in said
    force(HIT)
    done = attack(sim, "boil_the_blood")
    assert not struck(done, "f2") and not the(sim).foes[1].own.get("boiling")
    again = {"move": "attack", "target": "f1", "skill": "boil_the_blood", "stat": "vigor"}
    assert "already" in no(sim, "fight_move", **again)


# Hidden Room


def test_hidden_room_once_a_day_until_dawn() -> None:
    sim = awake("hidden_room")
    use = used("hidden_room", "the alley")
    done = do(sim, "cast", **use)
    assert "up to 4 people" in done["result"]["summary"] and "dawn" in done["result"]["summary"]
    assert [r["name"] for r in own.lasting(sim.state, DATA)] == ["Hidden Room"]
    assert "Hidden Room: open until dawn" in ledger_lines(done["events"], DATA)
    assert "still open" in no(sim, "cast", **use)
    assert replayed(sim).skill_notes == sim.state.skill_notes
    sim.state.minutes += 36 * 60
    assert not own.lasting(sim.state, DATA)
    do(sim, "cast", **use)
    fight(sim, "strike")
    assert "only outside fights" in no(sim, "fight_move", move="guard", skill="hidden_room", stat="agility")


# Spirit Helper


def test_spirit_helper_hands_over_one_item_a_fight() -> None:
    sim = awake("spirit_helper")
    use = used("spirit_helper", "watch the door")
    do(sim, "cast", **use)
    assert "already" in no(sim, "cast", **use)
    assert "surprise you in your sleep" in own.lasting(sim.state, DATA)[0]["does"]
    sim.emit("item_changed", {"item": "trail_rations", "quantity": 3, "reason": "test"})
    fight(sim, "strike", foes=(BRUTE,))
    sim.state.wounds = 30
    first = move(armed(sim), move="item", item="trail_rations")
    assert first["result"]["second_move"] and not damage(first["events"])
    second = move(armed(sim), move="item", item="trail_rations")
    assert damage(second["events"])
    third = move(armed(sim), move="item", item="trail_rations")
    assert "second_move" not in third["result"]
    sim.emit("fight_ended", {"result": "fled"})
    sim.state.minutes += 24 * 60
    assert not own.lasting(sim.state, DATA)
    do(sim, "cast", **use)


# Host a Teacher


@pytest.mark.parametrize(
    ("who", "kind"),
    [("climber", "athletics"), ("healer", "medicine"), ("thief", "stealth"), ("scholar", "lore")],
)
def test_a_teacher_helps_one_kind_of_roll(force: Any, who: str, kind: str) -> None:
    sim = awake("host_a_teacher")
    assert "must name one" in no(sim, "cast", **used("host_a_teacher", "a cook"))
    do(sim, "cast", **used("host_a_teacher", f"an old {who}"))
    kinds = ("athletics", "medicine", "stealth", "lore")
    assert [k for k in kinds if bonus(sim, None, category=k)] == [kind] and bonus(
        sim, None, category=kind
    ) == 15
    assert "already" in no(sim, "cast", **used("host_a_teacher", "scholar"))
    check = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "category": kind}
    force(MISS)
    done = do(sim, "request_check", **check)  # Any result will do: it has seen its work done.
    assert ["Host a Teacher", 15] in of(done["events"], "check_resolved")[0]["bonuses"]
    rest(sim)
    assert not own.lasting(sim.state, DATA)
    do(sim, "cast", **used("host_a_teacher", who))


def test_a_teacher_who_saw_nothing_stays_away_a_week() -> None:
    sim = awake("host_a_teacher")
    do(sim, "cast", **used("host_a_teacher", "thief"))
    rest(sim)
    back = sim.state.skill_notes["host_a_teacher"]["thief_back"]
    assert back == sim.state.day + 7
    assert f"before day {back}" in no(sim, "cast", **used("host_a_teacher", "thief"))
    do(sim, "cast", **used("host_a_teacher", "climber"))  # Another one still comes.
    assert replayed(sim).skill_notes == sim.state.skill_notes
    sim.state.skill_notes["host_a_teacher"].pop("guest")
    sim.state.minutes += 7 * 24 * 60
    do(sim, "cast", **used("host_a_teacher", "thief"))

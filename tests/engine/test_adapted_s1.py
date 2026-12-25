"""MF7.S1 (D-216, docs/specs/pathfinder.md): the five repairs and the 35 skills no longer offered."""

from typing import Any

import pytest

from pantheon.engine import affinity, own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.ui.cli.words import skill_words
from pantheon.world import adapted
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ALL = (Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE)
CLEAN, HIT, MISS = ALL[:2], Outcome.SUCCESS, Outcome.FAILURE
REPAIRED = ("spark_bolt", "y_seed_pod", "y_snarl", "y_death_rattle", "thunderclap_kick")
S1 = {s.old for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s1" for s in f.swaps}
PACK = (HOUND, HOUND, {**HOUND, "threat": "elite"})


def helped(sim: Simulation, target: str = "f1", move_: str = "attack") -> list[tuple[str, int]]:
    return own.check_bonuses(sim.state, DATA, own.Check(move_, None, target, None))


def blows(sim: Simulation) -> list[int]:
    armed(sim)
    return [blow_percent(sim.state, DATA, f) for f in the(sim).standing]


@pytest.mark.parametrize("skill", REPAIRED)
def test_class_characters_see_no_change(force: Any, skill: str) -> None:
    sim = fight(character(skill, rules=CANON), "strike", foes=(BRUTE,))
    force(HIT)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert not the(sim).foes[0].own and the(sim).ground is None
    named = {p["condition"] for p in of(done["events"], "condition_applied")}
    assert named <= {"held", "frightened"} and "works in a new way" not in done["result"]["summary"]


@pytest.mark.parametrize("skill", REPAIRED)
def test_the_words_are_the_new_ones(skill: str) -> None:
    row = {s.id: s for s in DATA.adapted.changed}[skill]
    assert row.fx in skill_words(awake(skill).state, DATA, skill) or row.effects
    assert "held" not in skill_words(awake(skill).state, DATA, skill)


# Static Dart


@pytest.mark.parametrize("outcome", ALL)
def test_static_dart_jolts_on_a_clean_hit(force: Any, outcome: Outcome) -> None:
    sim = facing("spark_bolt", foes=TWO)
    force(outcome)
    done = attack(sim, "spark_bolt")
    clean = outcome in CLEAN
    assert helped(sim) == ([("Static Dart", 10)] if clean else [])
    assert helped(sim, "f2") == helped(sim, move_="guard") == []
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == ({"jolted": 2} if clean else {})
    assert ("is jolted" in done["result"]["summary"]) == clean


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_static_dart_helps_one_attack(force: Any, outcome: Outcome) -> None:
    sim = facing("spark_bolt", foes=TWO)
    force(HIT)
    attack(sim, "spark_bolt")
    move(armed(sim), move="attack", target="f2")  # Another foe: the jolt stays.
    assert helped(sim)
    force(outcome)
    attack(sim)
    assert not helped(sim)


def test_static_dart_lasts_two_more_turns_and_comes_again(force: Any) -> None:
    sim = facing("spark_bolt")
    force(HIT)
    attack(sim, "spark_bolt")
    move(armed(sim), move="guard")
    assert helped(sim)
    move(armed(sim), move="guard")
    assert not helped(sim)
    attack(sim, "spark_bolt")
    attack(sim, "spark_bolt")  # It uses the jolt and leaves a new one.
    assert helped(sim)


# Seed Pod


@pytest.mark.parametrize("outcome", ALL)
def test_seed_pod_overgrows_the_ground(force: Any, outcome: Outcome) -> None:
    sim = facing("y_seed_pod")
    force(outcome)
    done = attack(sim, "y_seed_pod")
    ground = the(sim).ground
    assert (ground.id if ground else None) == ("overgrown" if outcome in CLEAN else None)
    assert struck(done) == {"triumph": 2, "failure": 0}.get(outcome.value, 1)
    assert not of(done["events"], "condition_applied")


# Snarl


@pytest.mark.parametrize("outcome", ALL)
def test_snarl_sends_a_foe_on_its_last_hit_away(force: Any, outcome: Outcome) -> None:
    sim = facing("y_snarl", foes=(HOUND, HOUND), hits=3 if outcome is Outcome.TRIUMPH else 2)
    force(outcome)
    done = attack(sim, "y_snarl")
    gone = outcome in CLEAN
    assert [f.id for f in the(sim).standing] == (["f2"] if gone else ["f1", "f2"])
    assert the(sim).foes[0].settled == gone and ("runs away" in done["result"]["summary"]) == gone


def test_snarl_wins_a_fight_and_pays_for_it(force: Any) -> None:
    sim = facing("y_snarl", foes=(HOUND,), hits=2)
    force(HIT)
    done = attack(sim, "y_snarl")
    assert sim.state.fight is None and of(done["events"], "fight_ended")[0]["result"] == "settled"
    assert of(done["events"], "xp_gained")


@pytest.mark.parametrize(("threat", "hits"), [("elite", 2), ("standard", 3)])
def test_snarl_leaves_an_elite_and_one_with_more_hits(force: Any, threat: str, hits: int) -> None:
    sim = facing("y_snarl", foes=({**HOUND, "threat": threat},), hits=hits)
    force(HIT)
    attack(sim, "y_snarl")
    assert the(sim).standing and not the(sim).foes[0].settled


# Death Rattle


def test_death_rattle_frightens_the_others_each_time_one_falls(force: Any) -> None:
    sim = facing("y_death_rattle", foes=(*PACK, HOUND), hits=1)
    force(HIT)
    attack(sim, "y_death_rattle")  # It fells the first itself.
    assert "Death Rattle: 2 turns" in own.chips(sim.state, DATA)
    assert blows(sim) == [0, 0, 0]
    move(sim, move="guard")
    assert all(blows(sim))  # One turn, no more.


@pytest.mark.parametrize("outcome", [Outcome.SUCCESS_AT_COST, MISS])
def test_death_rattle_needs_a_clean_hit(force: Any, outcome: Outcome) -> None:
    sim = facing("y_death_rattle", foes=PACK)
    force(outcome)
    attack(sim, "y_death_rattle")
    the(sim).foes[0].hits_left = 1
    force(HIT)
    attack(sim)
    assert all(blows(sim))


@pytest.mark.parametrize(("waits", "works"), [(1, True), (2, False)])
def test_death_rattle_lasts_three_turns(force: Any, waits: int, works: bool) -> None:
    sim = facing("y_death_rattle", foes=PACK)
    force(HIT)
    attack(sim, "y_death_rattle")
    for _ in range(waits):
        move(armed(sim), move="guard")
    the(sim).foes[0].hits_left = 1
    attack(sim)
    assert (not any(blows(sim))) == works


# Thunderclap Kick


@pytest.mark.parametrize("outcome", ALL)
def test_thunderclap_kick_halves_the_foes_attacks(force: Any, outcome: Outcome) -> None:
    sim, plain = facing("thunderclap_kick"), facing("thunderclap_kick")
    whole = blows(plain)[0]
    force(outcome)
    attack(sim, "thunderclap_kick")
    clean = outcome in CLEAN
    assert blows(sim) == [whole // 2 if clean else whole]
    move(sim, move="guard")
    assert blows(sim) == [whole]


# Ten that answer the first foe to strike (found by D-211 S3)

ANSWERS = {  # What the foe has on the turn after its attack.
    "t2_cutpurse_kestrel_drop": "prone",
    "t2_wayfinder_foreseen": "prone",
    "t2_wildblood_ride_the_bolt": "held",
    "t2_fistsworn_turned_force": "prone",
    "t2_marshal_portcullis": "prone",
    "t2_riftwalker_maze": "confused",
    "t2_gravewalker_ribcage": "held",
    "t2_skinchanger_crushing_embrace": "held",
    "t2_runesmith_struck_true": "prone",
    "t2_gearwright_tripwire": "held",
}


@pytest.mark.parametrize("skill", ANSWERS)
def test_an_answer_still_works_on_the_foes_next_turn(force: Any, skill: str) -> None:
    sim = facing(skill)
    whole = blows(sim)[0]
    force(HIT)
    form = next(s.form for s in DATA.skills if s.id == skill)
    move(sim, move="flee" if form == "move" else "guard", skill=skill)
    if form == "move" and not the(sim).foes[0].conditions:  # The turn waits for the second move.
        move(sim, move="guard")
    foe = the(sim).foes[0]
    assert foe.conditions == {ANSWERS[skill]: 1}
    now = whole - (15 if skill == "t2_runesmith_struck_true" else 0)  # Its defence, still up.
    assert blows(sim) == [{"held": 0, "prone": now // 2, "confused": now}[ANSWERS[skill]]]
    move(sim, move="guard")
    assert not foe.conditions and blows(sim) == [whole]


@pytest.mark.parametrize("skill", ANSWERS)
def test_an_answers_card_says_what_the_foe_has_next_turn(skill: str) -> None:
    made = skill_card(awake(skill).state, DATA, skill)
    assert made is not None and "for the turn after its attack" in as_text(made)


# What is no longer offered


def test_the_plain_retirements() -> None:
    assert len(S1) == 35 and set(DATA.adapted.closed) >= S1
    assert {"listen_to_the_leaves", "y_blood_trail"} <= S1 and not S1 & DATA.everyday_magic()


@pytest.mark.parametrize("name", DATA.affinities.all_named())
def test_every_affinity_still_has_enough_to_learn(name: str) -> None:
    """A first pick of three, and more in towns after it, besides the everyday magic. No path loses its way
    in, and no Uncommon skill of Tier 1 is gone."""
    sim = awake()
    if name not in sim.state.affinities:
        sim.emit("affinity_woke", {"affinity": name, "value": 13, "rank": 1, "reason": "test"})
    sim.state.affinity_values[name] = 13
    closed = DATA.adapted.closed
    left = [
        s
        for s in DATA.skills
        if (s.affinity, s.rarity) == (name, "common")
        and s.id not in DATA.everyday_magic()
        and (s.id in sim.state.skills or affinity.learn_refusal(sim.state, DATA, s, "common") is None)
    ]
    assert len(left) >= 9
    assert not [i for t in DATA.own_things if t.affinity == name for i in t.offer if i in closed]
    s1 = [s for s in DATA.skills if s.id in closed and s.affinity == name and s.tier == 1]
    assert all(s.rarity == "common" for s in s1 if s.id in S1)

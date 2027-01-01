"""What each of the 54 changes of a unique Talent does, as `world/data/unique_talents.yaml` words it (D-261).

With `even_hits` a hit takes 35 HP. An attack costs the character 9 of 70 HP and a heavy one 18, except one by
the foe that they have just hit; half of 9 is 5, as HP lost is rounded up."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.state import FAR
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.engine.unique import changes, kept, parts
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_talent_moves_d197 import refused
from tests.engine.test_talent_ways_d257 import burn, now
from tests.engine.unique.scene import (
    BOLT,
    FROST,
    GUARD,
    HIT_AT,
    MEND,
    WARD,
    brings,
    foe,
    healed,
    lost,
    no,
    plan,
    say,
    scene,
    took,
    wound,
)

pytestmark = pytest.mark.usefixtures("even_hits")
__all__ = ["force"]

HIT, MISS, COST, TRIUMPH = Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST, Outcome.TRIUMPH
CAST = {**HIT_AT, "skill": BOLT}
HARD = ("heavy", "strike", "strike")


def given(change: str, *skills: str, **more: Any) -> Simulation:
    """The change has just come, and the next turn begins."""
    sim = scene("merciful", change, *skills, **more)
    assert brings(sim, change)
    return sim


def turn(sim: Simulation, **args: Any) -> dict[str, Any]:
    """A move by somebody who has all their HP again."""
    sim.state.wounds = 0
    return move(sim, **args)


def felt(sim: Simulation, turns: int, does: str = "strike") -> list[int]:
    """The HP that each of so many turns costs somebody who does no harm, when every foe does this."""
    found = []
    for _ in range(turns):
        plan(sim, *[does] * 4)
        found.append(lost(turn(sim, **HIT_AT)))
    return found


def waits(sim: Simulation, change: str) -> bool:
    return kept.num(sim.state, change) > 0


# Attacks on the character -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("threat", "left"), [("standard", 18), ("elite", 20)])
def test_d261_roots_hold_the_foe_that_is_named(force: Any, threat: str, left: int) -> None:
    force(MISS)
    sim = given("roots", threat=threat, foes=2 if threat == "elite" else 3)
    whole = lost(move(scene("merciful", "roots", threat=threat, foes=len(now(sim).foes)), **HIT_AT))
    done = lost(say(sim, "roots:f2", **HIT_AT))
    assert (done, whole) == (left, 27)
    assert lost(turn(sim, **HIT_AT)) == whole  # For that turn alone.


def test_d261_roots_take_the_block_away(force: Any) -> None:
    force(HIT)
    assert took(move(scene("merciful", "roots", does="guard"), **HIT_AT)) == 0
    assert took(say(given("roots", does="guard"), "roots:f1", **HIT_AT)) == 35


def test_d261_with_no_word_the_engine_takes_the_worst_foe(force: Any) -> None:
    force(MISS)
    assert lost(move(given("roots", does=("strike", "heavy", "strike")), **HIT_AT)) == 18


def test_d261_shadow_hides_from_all_and_from_one_by_half(force: Any) -> None:
    force(MISS)
    sim, alone = given("shadow"), given("shadow", foes=1)
    assert felt(sim, 2) == [0, 27]
    assert felt(alone, 3) == [5, 5, 9]


def test_d261_mask_sends_the_next_attack_at_another_foe(force: Any) -> None:
    force(MISS)
    sim, alone = given("mask", foes=2), given("mask", foes=1)
    done = say(sim, "mask:f1", **GUARD)
    assert (lost(done), took(done, "f2") > 0, took(done, "f1")) == (9, True, 0)
    assert lost(turn(sim, **HIT_AT)) == 18
    assert felt(alone, 2) == [5, 9]


def test_d261_mask_waits_for_an_attack(force: Any) -> None:
    force(MISS)
    sim = given("mask", foes=2, does=("guard", "strike"))
    say(sim, "mask:f1", **GUARD)
    plan(sim, "strike", "strike")
    done = turn(sim, **HIT_AT)
    assert lost(done) == 9 and took(done, "f2") > 0


def test_d261_shade_takes_the_next_attack(force: Any) -> None:
    force(MISS)
    sim = given("shade", foes=1)
    assert felt(sim, 2) == [0, 9]


def test_d261_mountain_caps_every_attack_for_two_turns(force: Any) -> None:
    force(MISS)
    assert felt(given("mountain", foes=1), 3, "heavy") == [7, 7, 18]


def test_d261_weight_stops_a_foe_and_it_does_the_same_after(force: Any) -> None:
    force(MISS)
    sim = given("weight", foes=2, does=("heavy", "strike"))
    assert lost(say(sim, "weight:f1", **HIT_AT)) == 9
    assert foe(sim).intent == "heavy"
    plan(sim, "heavy", "strike")
    assert lost(turn(sim, **HIT_AT)) == 27


def test_d261_howl_scares_the_hurt_ones_and_halves_the_others(force: Any) -> None:
    force(MISS)
    sim = scene("merciful", "howl", does="heavy")
    foe(sim, "f2").hits_left = 1
    assert foe(sim, "f2").hp * 2 < foe(sim, "f2").max_hp and foe(sim, "f1").hp * 2 >= foe(sim, "f1").max_hp
    assert brings(sim, "howl") and lost(turn(sim, **HIT_AT)) == 18  # Two halves of 18.


def test_d261_glare_halves_and_then_blinds_those_who_attacked(force: Any) -> None:
    force(MISS)
    sim, alone = given("glare", does=("heavy", "heavy", "guard")), given("glare", foes=1)
    first = lost(turn(sim, **HIT_AT))
    plan(sim, "strike", "strike", "strike")
    assert (first, lost(turn(sim, **HIT_AT))) == (18, 9)  # The third had not attacked.
    assert felt(alone, 3) == [5, 5, 9]


@pytest.mark.parametrize(("does", "left"), [("nothing", 18), ("guard", 18), ("strike", 27)])
def test_d261_thought_chooses_what_a_foe_does(force: Any, does: str, left: int) -> None:
    force(MISS)
    assert lost(say(given("thought", does=HARD), f"thought:f1:{does}", **HIT_AT)) == left
    assert lost(move(given("thought", foes=1), **HIT_AT)) == 5
    force(HIT)
    done = say(given("thought", does=HARD), f"thought:f1:{does}", **HIT_AT)
    assert took(done) == (0 if does == "guard" else 35)


def test_d261_lullaby_ends_when_something_hurts(force: Any) -> None:
    force(MISS)
    sim, alone = given("lullaby"), given("lullaby", foes=1)
    assert lost(say(sim, "lullaby:f2", **HIT_AT)) == 18
    assert felt(sim, 2) == [18, 27]
    assert felt(alone, 2) == [5, 9]
    woken = given("lullaby")
    say(woken, "lullaby:f2", **HIT_AT)
    burn(woken, "f2", 1)  # It wakes at the end of this turn.
    assert felt(woken, 2) == [18, 27]


def test_d261_leash_lets_a_foe_attack_only_when_attacked(force: Any) -> None:
    force(MISS)
    assert lost(say(given("leash"), "leash:f1", **HIT_AT)) == 27
    sim = given("leash")
    assert lost(say(sim, "leash:f2", **HIT_AT)) == 18 and lost(turn(sim, **HIT_AT)) == 27


def test_d261_pocket_catches_the_worst_attack_and_lets_it_out(force: Any) -> None:
    force(MISS)
    sim = given("pocket", foes=2, does=("heavy", "strike"))
    assert no(sim, "pocket:f1", **HIT_AT)  # Nothing is caught yet.
    assert lost(turn(sim, **HIT_AT)) == 9
    done = say(sim, "pocket:f2", **HIT_AT)
    assert took(done, "f2") == 9 and not took(done)  # Half of the 18 it was worth.


def test_d261_door_stays_until_it_is_used(force: Any) -> None:
    force(MISS)
    sim = given("door")
    assert lost(turn(sim, **HIT_AT)) == 27
    assert lost(say(sim, "door", **HIT_AT)) == 9 and lost(turn(sim, **HIT_AT)) == 27


def test_d261_cure_heals_a_quarter_of_the_attack(force: Any) -> None:
    force(MISS)
    sim = given("cure", foes=1, does="heavy")
    wound(sim, 30)
    done = move(sim, **HIT_AT)
    assert (lost(done), healed(done)) == (0, 5)
    plan(sim, "strike")
    assert lost(turn(sim, **HIT_AT)) == 9


def test_d261_a_change_for_an_attack_that_hurts_waits_past_a_perfect_block(force: Any) -> None:
    force(HIT)
    for change in ("cure", "pocket"):
        sim = given(change, WARD)
        assert lost(move(sim, **GUARD)) == 0 and waits(sim, change)


@pytest.mark.parametrize(("what", "left"), [("weapon", 6), ("shield", 9), ("boots", 9)])
def test_d261_dust_takes_one_thing_away_for_good(force: Any, what: str, left: int) -> None:
    force(MISS)
    sim = given("dust", foes=1)
    assert lost(say(sim, f"dust:f1:{what}", **HIT_AT)) == left
    for _ in range(3):
        force(HIT)
        plan(sim, "guard")
        assert took(turn(sim, **HIT_AT)) == (35 if what == "shield" else 0)
        force(MISS)
        plan(sim, "strike")
        assert lost(turn(sim, **HIT_AT)) == left


def test_d261_dune_piles_up(force: Any) -> None:
    force(MISS)
    sim = scene("merciful", "dune", foes=1)
    assert brings(sim, "dune") and brings(sim, "dune") and kept.num(sim.state, "dune") == 18  # 9 each.
    assert felt(sim, 3) == [0, 0, 9]


def test_d261_vision_halves_and_opens_for_two_turns(force: Any) -> None:
    force(HIT)
    sim, seen = given("vision"), []
    for _ in range(3):
        plan(sim, "guard", "strike", "strike")
        done = turn(sim, **HIT_AT)
        seen.append((lost(done), took(done)))
    assert seen == [(10, 35), (10, 35), (18, 0)]


def test_d261_wall_keeps_the_others_away_both_ways(force: Any) -> None:
    force(MISS)
    sim, other = given("wall"), {"move": "attack", "target": "f2"}
    assert lost(say(sim, "wall:f1", **HIT_AT)) == 9
    assert refused(sim, **other)
    plan(sim, "strike", "strike", "strike")
    assert lost(turn(sim, **HIT_AT)) == 9
    plan(sim, "strike", "strike", "strike")
    assert lost(turn(sim, **other)) == 27
    assert lost(say(given("wall"), "wall:f1:f3", **HIT_AT)) == 18
    assert lost(move(given("wall", foes=1), **HIT_AT)) == 5


def test_d261_a_wall_with_nobody_left_on_this_side_falls(force: Any) -> None:
    sim = given("wall")
    foe(sim).hits_left = 1
    say(sim, "wall:f1", **HIT_AT)
    assert [f.id for f in now(sim).reachable] == ["f2", "f3"]


def test_d261_visitor_bites_and_takes_one_attack(force: Any) -> None:
    force(MISS)
    sim = given("visitor")
    seen = []
    for words in ("visitor:f2", "visitor:takes", ""):
        plan(sim, *HARD)
        done = say(sim, words, **HIT_AT) if words else move(sim, **HIT_AT)
        sim.state.wounds = 0
        seen.append((lost(done), took(done, "f2")))
    assert seen == [(36, 6), (18, 6), (36, 0)]  # 15 % of a hit; then the heavy attack; then it is gone.


def test_d261_hourglass_hands_a_wait_on(force: Any) -> None:
    force(MISS)
    sim = scene("merciful", "hourglass", BOLT)
    assert not brings(sim, "hourglass")  # Nothing waits, so nothing is spent.
    sim.state.cooldowns[BOLT] = 3
    assert brings(sim, "hourglass")
    assert lost(say(sim, f"hourglass:f2:{BOLT}", **CAST)) == 18


# HP that comes back -----------------------------------------------------------------------------------------


def test_d261_return_gives_back_the_next_turns_losses(force: Any) -> None:
    force(HIT)
    sim = given("return")
    first, second, third = (move(sim, **HIT_AT) for _ in range(3))
    assert [(lost(d), healed(d)) for d in (first, second, third)] == [(18, 0), (18, 18), (18, 0)]


def test_d261_dawn_begins_a_new_day(force: Any) -> None:
    sim = scene("merciful", "dawn", BOLT)
    assert not brings(sim, "dawn")
    sim.state.cooldowns[BOLT] = 3
    sim.state.strains["vigor"] = 3
    wound(sim, 30)
    assert brings(sim, "dawn")
    assert (sim.state.hp, sim.state.cooldowns, sim.state.strains) == (52, {}, {})  # A sixth of 70, up.


def test_d261_rewind_goes_back_two_turns(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "rewind")
    assert not brings(sim, "rewind")
    for _ in range(3):
        move(sim, **HIT_AT)  # 70, 52, 34, 16.
    assert brings(sim, "rewind") and sim.state.hp == 52
    assert not brings(sim, "rewind")  # Nothing left to go back to.


def test_d261_thirst_drinks_what_the_attack_takes_up_to_a_quarter(force: Any) -> None:
    force(MISS, HIT)
    sim = given("thirst", foes=1)
    wound(sim, 40)
    assert healed(move(sim, **HIT_AT)) == 0 and healed(move(sim, **HIT_AT)) == 18


# The next attack --------------------------------------------------------------------------------------------


def test_d261_spark_goes_on_to_every_other_foe(force: Any) -> None:
    force(MISS, HIT)
    sim = given("spark")
    move(sim, **HIT_AT)
    done = move(sim, **HIT_AT)
    assert [took(done, f) for f in ("f1", "f2", "f3")] == [35, 35, 35]
    assert took(move(sim, **HIT_AT), "f2") == 0


def test_d261_edge_adds_the_last_attack_made_on_you(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "edge", foes=1, does="heavy")
    move(sim, **GUARD)
    assert brings(sim, "edge")
    assert took(move(sim, **HIT_AT), ours=True) == 18


def test_d261_blaze_burns_a_skill_and_doubles_the_next_attack(force: Any) -> None:
    force(HIT)
    sim = given("blaze", BOLT, FROST)
    assert "can't be the one" in no(sim, f"blaze:{BOLT}", **CAST)
    assert took(say(sim, f"blaze:{FROST}", **HIT_AT)) == 70
    assert refused(sim, **HIT_AT, skill=FROST) and took(move(sim, **HIT_AT)) == 35


def test_d261_fangs_bite_when_the_roll_is_too_low(force: Any) -> None:
    force(MISS)
    sim = given("fangs")
    assert [took(move(sim, **HIT_AT)) for _ in range(2)] == [27, 0]  # Three quarters of 35.


def test_d261_impact_goes_through_a_block_and_the_rest_goes_on(force: Any) -> None:
    force(HIT)
    sim = given("impact", does="guard")
    assert took(move(sim, **HIT_AT)) == 53
    small = given("impact", does="guard")
    foe(small).hits_left = 1
    done = move(small, **HIT_AT)
    assert (took(done), took(done, "f2") + took(done, "f3")) == (35, 17)


def test_d261_whirl_goes_on_until_one_misses(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    sim = given("whirl")
    _numbers(monkeypatch, 50, 100, stream="combat")
    done = move(sim, **HIT_AT)
    assert [took(done, f) for f in ("f1", "f2", "f3")] == [35, 35, 0]


def test_d261_whirl_hits_a_lone_foe_twice(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    sim = given("whirl", foes=1)
    _numbers(monkeypatch, 50, stream="combat")
    assert took(move(sim, **HIT_AT)) == 70


def test_d261_reflection_names_an_affinity_and_leaves_its_mark(force: Any) -> None:
    force(HIT)
    sim = given("reflection", BOLT)
    assert "for a skill" in no(sim, "reflection:frost", **HIT_AT)
    done = say(sim, "reflection:frost", **CAST)
    assert DATA.talent_growth is not None
    assert DATA.talent_growth.marks["frost"] in [
        p["condition"] for p in of(done["events"], "condition_applied")
    ]
    assert no(sim, "reflection:frost", **CAST)


def test_d261_bargain_pays_with_hp_and_takes_twice_that(force: Any) -> None:
    force(HIT)
    sim = given("bargain", BOLT)
    mana = sim.state.mana
    done = say(sim, "bargain", **CAST)
    (price,) = [p["amount"] for p in of(done["events"], "effect_applied") if p["source"] == "surge"]
    assert sim.state.mana >= mana and price > 0 and took(done, ours=True) == 2 * price
    assert no(sim, "bargain", **CAST)  # Next turn alone.


# On top of the move -----------------------------------------------------------------------------------------


def test_d261_seed_goes_off_two_turns_later_for_nothing(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "seed", BOLT)
    assert not brings(sim, "seed")
    move(sim, **CAST)
    assert brings(sim, "seed")
    first = move(sim, **GUARD)
    mana = sim.state.mana
    second = move(sim, **GUARD)
    assert took(first) == 0 and took(second, "f1") + took(second, "f2") + took(second, "f3") >= 35
    assert sim.state.mana >= mana and not of(second["events"], "skill_spent")


def test_d261_a_seed_of_a_ward_halves_the_attacks(force: Any) -> None:
    force(HIT, MISS)
    sim = scene("merciful", "seed", WARD)
    move(sim, **GUARD, skill=WARD)
    assert brings(sim, "seed")
    assert felt(sim, 3)[1:] == [15, 27]  # What the Ward did itself is still at work on the first.


def test_d261_echo_repeats_the_turn(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "echo", does=("strike", "guard", "heavy"))
    move(sim, **HIT_AT)
    assert brings(sim, "echo")
    assert [f.intent for f in now(sim).foes] == ["strike", "guard", "heavy"]
    done = move(sim, move="attack", target="f3")
    assert took(done, "f1") == 18 and took(done, "f3") == 35  # Half of 35, on top.


def test_d261_echo_of_a_block_or_of_healing(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "echo")
    move(sim, **GUARD)
    assert brings(sim, "echo") and lost(move(sim, **HIT_AT)) == 10
    sim = scene("merciful", "echo", MEND)
    wound(sim, 40)
    back = healed(move(sim, move="cast", target="self", skill=MEND))
    assert back and brings(sim, "echo") and healed(move(sim, **HIT_AT)) == -(-back // 2)


def test_d261_ember_is_thrown_on_top_and_three_can_be_held(force: Any) -> None:
    force(MISS)
    sim = scene()
    assert [brings(sim, "ember") for _ in range(4)] == [True, True, True, False]
    done = say(sim, "ember:f2", **HIT_AT)
    assert took(done, "f2") == 27 and kept.num(sim.state, "ember") == 2


def test_d261_throw_hurts_both_and_calms_them(force: Any) -> None:
    force(MISS)
    sim = given("throw", does="heavy")
    done = say(sim, "throw:f1:f2", **HIT_AT)
    assert [took(done, f) for f in ("f1", "f2", "f3")] == [9, 9, 0]
    assert lost(done) == 36  # Two make a normal attack, one a heavy one: 9 + 9 + 18.
    alone = move(given("throw", foes=1, does="heavy"), **HIT_AT)
    assert (took(alone), lost(alone)) == (9, 9)


@pytest.mark.parametrize(("turns", "percent"), [(1, 50), (2, 95), (3, 145)])
def test_d261_arrival_lands_harder_the_longer_it_falls(force: Any, turns: int, percent: int) -> None:
    force(MISS)
    sim = given("arrival")
    harm = [took(say(sim, f"arrival:f2:{turns}", **HIT_AT), "f2")]
    harm += [took(turn(sim, **HIT_AT), "f2") for _ in range(3)]
    assert harm == [-(-35 * percent // 100) if n == turns else 0 for n in range(1, 5)]


def test_d261_venom_bites_until_the_foe_spends_a_turn_on_it(force: Any) -> None:
    force(MISS)
    sim = given("venom")
    harm = [took(say(sim, "venom:f1", **HIT_AT))]
    for does in ("strike", "guard", "strike"):
        plan(sim, does)
        harm.append(took(turn(sim, **HIT_AT)))
    assert harm == [6, 6, 0, 0]


def test_d261_chain_pulls_both_until_one_falls(force: Any) -> None:
    force(HIT)
    sim = given("chain")
    done = say(sim, "chain:f1:f2", **HIT_AT)
    assert [took(done, f) for f in ("f1", "f2", "f3")] == [35, 35, 0]
    foe(sim, "f2").hits_left = 1
    assert took(move(sim, **HIT_AT), "f2") == 35 and not foe(sim, "f2").hp
    assert took(move(sim, **HIT_AT)) == 35
    alone = move(given("chain", foes=1), **HIT_AT)
    assert took(alone) == 35 + lost(alone)


def test_d261_bond_makes_a_foe_lose_two_for_one(force: Any) -> None:
    force(MISS)
    sim = given("bond")
    done = say(sim, "bond:f3", **HIT_AT)
    assert took(done, "f3") == 2 * lost(done) == 54 and took(move(sim, **HIT_AT), "f3") == 0


def test_d261_thorns_pass_healing_on_as_harm(force: Any) -> None:
    force(HIT)
    sim = given("thorns", MEND)
    wound(sim, 40)
    assert took(move(sim, **HIT_AT), "f2") == 0
    done = say(sim, "thorns:f2", move="cast", target="self", skill=MEND)
    assert took(done, "f2") == 2 * healed(done) > 0


def test_d261_current_moves_every_mark(force: Any) -> None:
    force(MISS)
    sim = given("current")
    assert no(sim, "current:f1:f2", **HIT_AT)  # No mark is there.
    burn(sim, "f1", 3)
    done = say(sim, "current:f1:f2", **HIT_AT)
    assert "burning" not in foe(sim, "f1").conditions and foe(sim, "f2").conditions["burning"]
    assert [p["foe"] for p in of(done["events"], "condition_applied")] == ["f2"]


def test_d261_formula_is_two_skills_for_one_roll(force: Any) -> None:
    force(HIT)
    sim = given("formula", BOLT, FROST)
    assert "another one" in no(sim, f"formula:{BOLT}", **CAST)
    done = say(sim, f"formula:{FROST}", **CAST)
    assert {p["skill"] for p in of(done["events"], "skill_spent")} == {BOLT, FROST}
    assert took(done) == 105 and len(of(done["events"], "check_resolved")) == 1  # Frost on fire shatters.
    force(MISS)
    failed = given("formula", BOLT, FROST)
    assert took(say(failed, f"formula:{FROST}", **CAST)) == 0


# Moves and rolls --------------------------------------------------------------------------------------------


def test_d261_step_gives_a_second_move(force: Any) -> None:
    force(HIT)
    sim = given("step")
    turn = now(sim).exchange
    first = move(sim, **HIT_AT)
    assert (lost(first), now(sim).exchange) == (0, turn)
    assert lost(move(sim, **HIT_AT)) == 18 and now(sim).exchange == turn + 1
    move(sim, **HIT_AT)
    assert now(sim).exchange == turn + 2


def test_d261_gust_gives_another_move_when_one_fails(force: Any) -> None:
    force(MISS, HIT)
    sim = given("gust", BOLT)
    first = move(sim, **CAST)
    assert lost(first) == 0 and [p["amount"] for p in of(first["events"], "skill_refunded")]
    assert "different move" in refused(sim, **CAST)
    assert lost(move(sim, **HIT_AT)) == 18
    force(HIT)
    assert lost(move(given("gust"), **HIT_AT)) == 18  # It worked, so there is nothing to make up for.


def test_d261_gust_never_asks_for_a_move_that_nobody_can_make(force: Any) -> None:
    """Found by the bench: a guard failed with every foe far off, and Gust took no second guard."""
    force(MISS)
    sim = given("gust")
    assert sim.state.fight is not None
    for row in sim.state.fight.foes:
        row.own[FAR] = 3
    turn = now(sim).exchange
    move(sim, **GUARD)
    assert now(sim).exchange == turn + 1


def test_d261_ghost_does_the_other_half(force: Any) -> None:
    force(HIT)
    attacks = move(given("ghost"), **HIT_AT)
    blocks = move(given("ghost"), **GUARD)
    assert (took(attacks), lost(attacks)) == (35, 10) and (took(blocks), lost(blocks)) == (18, 0)


def test_d261_shield_never_fails(force: Any) -> None:
    force(MISS)
    sim = given("shield")
    assert check_terms(sim.state, DATA, {"stat": "vigor", **GUARD}).sure
    assert lost(move(sim, **GUARD)) == 0 and lost(move(sim, **GUARD)) == 27


def test_d261_favour_saves_one_failed_move(force: Any) -> None:
    force(MISS)
    sim = given("favour")
    assert [move(sim, **HIT_AT)["result"]["outcome"] for _ in range(2)] == ["success_at_cost", "failure"]


def _numbers(monkeypatch: pytest.MonkeyPatch, *rolls: int, stream: str = "checks") -> list[int]:
    """The numbers the fight's dice show next. Returns those that were asked for."""
    from pantheon.engine.rng import RngStreams

    left, seen = list(rolls), []
    real = RngStreams.roll

    def roll(self: RngStreams, name: str, sides: int) -> int:
        if sides != 100 or name != stream or not left:
            return real(self, name, sides)
        seen.append(left[0])
        return left.pop(0)

    monkeypatch.setattr(RngStreams, "roll", roll)
    return seen


def test_d261_double_keeps_the_better_of_two_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = given("double")
    seen = _numbers(monkeypatch, 99, 1, 99, 2, 99)
    made = [of(move(sim, **HIT_AT)["events"], "check_resolved")[-1]["roll"] for _ in range(3)]
    assert made == [1, 2, 99] and len(seen) == 5


def test_d261_refrain_uses_the_number_again_once_a_fight(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = scene("merciful", "refrain")
    _numbers(monkeypatch, 7, 98, 97)
    move(sim, **HIT_AT)
    assert brings(sim, "refrain")
    assert of(move(sim, **HIT_AT)["events"], "check_resolved")[-1]["roll"] == 98  # Only when it is called.
    assert of(say(sim, "refrain", **HIT_AT)["events"], "check_resolved")[-1]["roll"] == 7
    assert not brings(sim, "refrain")


# Skills -----------------------------------------------------------------------------------------------------


def test_d261_keepsake_is_free_and_has_no_wait(force: Any) -> None:
    force(HIT)
    sim = scene("merciful", "keepsake", BOLT)
    move(sim, **CAST)
    assert brings(sim, "keepsake")
    sim.state.cooldowns[BOLT] = 3
    done = move(sim, **CAST)
    assert sum(p["cost"] for p in of(done["events"], "skill_spent")) == 0
    sim.state.cooldowns[BOLT] = 3
    assert "cooling" in refused(sim, **CAST)


def test_d261_memory_lends_a_common_skill_of_the_characters_own_affinities(force: Any) -> None:
    force(HIT)
    sim = given("memory")
    known = [s for s in parts.common(sim.state, DATA) if s.form in ("bolt", "strike")]
    skill = known[0].id
    assert skill not in sim.state.skills and {*known[0].affinities} <= {*sim.state.affinities}
    assert refused(sim, **HIT_AT, skill=skill)
    mana = sim.state.mana
    assert took(say(sim, f"memory:{skill}", **HIT_AT, skill=skill)) and sim.state.mana >= mana
    assert refused(sim, **HIT_AT, skill=skill) and no(sim, f"memory:{skill}", **HIT_AT, skill=skill)


def test_d261_tool_makes_the_first_trick_work(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = given("tool")
    trick = {"result": "cover", "uses": "place", "thing": "door", "seen": "a door"}
    act = {"move": "trick", "trick": trick, "confirmed": True}
    assert "trick" in no(sim, "tool", **HIT_AT)
    done = say(sim, "tool", **act)
    assert done["result"]["outcome"] == "success" and not of(done["events"], "check_resolved")
    assert no(sim, "tool", **act)


def test_d261_wonder_shows_two_changes_and_the_player_takes_one(force: Any) -> None:
    force(HIT)
    sim = given("wonder")
    first, second = kept.word(sim.state, "wonder").split(":")
    assert first != second and "wonder" not in (first, second)
    kept.set_word(sim, "wonder", "roots:favour")
    assert lost(say(sim, "wonder:favour", **HIT_AT)) == 18 and waits(sim, "favour")
    again = given("wonder")
    kept.set_word(again, "wonder", "favour:roots")
    assert lost(say(again, "wonder:roots:f2", **HIT_AT)) == 9
    later = given("wonder", BOLT)
    kept.set_word(later, "wonder", "bargain:roots")
    say(later, "wonder:bargain", **HIT_AT)
    assert took(say(later, "bargain", **CAST), ours=True) > 0


def test_d261_every_change_has_a_rule_and_a_test() -> None:
    assert DATA.unique_talents is not None
    known = {*changes.BEGINS, *changes.CHOSEN, changes.WONDER}
    assert known == {*DATA.unique_talents.changes} and len(known) == 54
    with open(__file__, encoding="utf-8") as here:
        text = here.read()
    assert [c for c in known if f'"{c}"' not in text] == []


def test_inventive_formula_opens_ready_once(force: Any) -> None:
    force(HIT)
    sim = scene("inventive", "formula", BOLT, FROST)
    done = say(sim, f"formula:{FROST}", **CAST)
    assert took(done) == 105 and len(of(done["events"], "check_resolved")) == 1
    assert no(sim, f"formula:{FROST}", **CAST)


def test_formula_weapon_edge(force: Any) -> None:
    force(HIT)
    sim = scene("inventive", "formula", "conjure_weapon", "mana_blade", hits=100)
    sim.state.ruleset = "affinity"
    done = say(sim, "formula:mana_blade", **HIT_AT, skill="conjure_weapon", choice="spear")
    assert sim.state.conjured == "spear" and sim.state.edge_attacks == 2
    assert len(of(done["events"], "skill_spent")) == 2
    assert len(of(done["events"], "check_resolved")) == 1


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_formula_checked_pair(force: Any, outcome: Outcome) -> None:
    from tests.engine.test_magic_outside import cast
    from tests.engine.test_talent_moves_d197 import held

    force(outcome)
    sim = held("unique_inventive_formula_arcane1", BOLT, FROST)
    done = cast(
        sim,
        skill=BOLT,
        purpose="open",
        target="gate",
        stat="intellect",
        challenge_tier=1,
        formula={"skill": FROST, "purpose": "open", "target": "latch"},
    )
    assert len(of(done["events"], "check_resolved")) == 1
    assert [e["outcome"] for e in of(done["events"], "spell_worked")] == [outcome.value] * 2


def test_formula_ward_and_mend(force: Any) -> None:
    force(HIT)
    for second in (WARD, MEND):
        sim = scene("inventive", "formula", BOLT, second)
        wound(sim, 25)
        done = say(sim, f"formula:{second}", **CAST)
        assert any(e["skill"] == second for e in of(done["events"], "form_applied"))


def test_formula_miss_spends_the_pair(force: Any) -> None:
    force(MISS)
    sim = scene("inventive", "formula", BOLT, FROST)
    done = say(sim, f"formula:{FROST}", **CAST)
    assert took(done) == 0 and len(of(done["events"], "skill_spent")) == 2
    assert no(sim, f"formula:{FROST}", **CAST)

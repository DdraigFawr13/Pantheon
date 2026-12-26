"""The rarer skills of Stone, Growth, Beast, Life, Death and Light that were copies (MF16.S12b, D-251;
docs/specs/varied-skills/s12.md): one test or more for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import foe_hp, own
from pantheon.engine.own import varied_s12 as rules
from pantheon.engine.own.parts import Check, can_stop, note
from pantheon.engine.state import WALLED, Ally, Foe, Shell
from pantheon.engine.timeline import Simulation
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_hooks import MISS as FAILURE
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, PLAIN, THREE, blow, card, play, shows
from tests.engine.own.test_varied_s13 import came, chips, coming, hits, marks, refused, soon, well
from tests.engine.test_magic import DATA, HOUND, force
from tests.engine.test_own import facing, struck
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

PACK = (BRUTE, HOUND, HOUND)  # An elite and two lesser foes.


def left(sim: Simulation, n: int = 0) -> int:
    return the(sim).foes[n].hits_left


def held(sim: Simulation, turns: int = 2, n: int = 0) -> Foe:
    foe = the(sim).foes[n]
    foe.conditions["held"] = turns
    return foe


def low(sim: Simulation, percent: int) -> None:
    sim.state.wounds = sim.state.max_hp - sim.state.max_hp * percent // 100


def talks(sim: Simulation, foe: str = "f1") -> int:
    found = own.check_bonuses(sim.state, DATA, Check("settle", None, foe, None))
    return sum(n for _, n in found)


# Stone ------------------------------------------------------------------------------------------------------


def test_eng01_the_bank_lets_only_your_side_attack_and_you_choose_it_each_turn(force: Any) -> None:
    sim = facing("earthen_rampart", foes=THREE)
    force(COST)
    play(armed(sim), "earthen_rampart", "guard", choice="right side")
    assert [n > 0 for n in coming(armed(sim))] == [False, False, True]  # Two and one: the odd one is left.
    play(armed(sim), how="guard", choice="left side")
    assert [n > 0 for n in coming(armed(sim))] == [True, True, False]
    play(armed(sim), how="guard")  # The third turn, and the last.
    assert all(coming(armed(sim))) and not any(f.own.get(WALLED) for f in the(sim).foes)
    assert "nothing to choose" in refused(sim, "guard", choice="left side")


def test_eng01_an_attack_goes_to_the_side_its_foe_is_on(force: Any) -> None:
    sim = facing("earthen_rampart", foes=THREE)
    force(COST)
    play(armed(sim), "earthen_rampart", "guard")  # The left side, as nothing was said.
    assert "side that foe is on" in refused(sim, target="f3", choice="right side")
    shown = card(armed(sim), move="attack", target="f3")
    assert "Hound" in shown
    before = sim.state.hp
    done = play(armed(sim), target="f3")
    assert struck(done, "f3") == 1 and sim.state.hp < before
    assert [f.walled for f in the(sim).foes] == [True, True, False]
    assert not no_talk(sim)


def no_talk(sim: Simulation) -> bool:
    """Whether the foe across the bank can't be talked to."""
    return "f1" not in own.heard(sim.state, DATA)


def test_eng01_a_bank_with_all_foes_on_one_side_is_cover(force: Any) -> None:
    sim = facing("earthen_rampart", foes=TWO)
    force(HIT)
    hits(sim, 1, 9)
    play(armed(sim), "earthen_rampart", "guard")
    play(armed(sim))  # The only foe on this side falls.
    foe = the(sim).foes[1]
    assert blow(armed(sim), foe) == PLAIN * 85 // 100
    alone = facing("earthen_rampart")
    play(armed(alone), "earthen_rampart", "guard")
    the(alone).wall = 0
    assert coming(armed(alone)) == [PLAIN * 85 // 100]


def test_eng01_granite_cracks_in_place_of_hp_and_shatters_on_the_second(force: Any) -> None:
    sim = facing("t2_elementalist_statue", foes=TWO)
    hits(sim, 9, 9)
    force(COST)
    shows(sim, "strike", "guard")
    assert came(play(sim, "t2_elementalist_statue", "guard")) == 0
    assert "1 crack until it shatters" in chips(sim)
    assert "too heavy" in refused(sim, "flee")
    shows(sim, "strike", "guard")
    done = play(sim, how="guard")
    assert came(done) == 0
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 1]
    assert came(play(armed(sim))) > 0


def test_eng01_a_heavy_attack_makes_two_cracks(force: Any) -> None:
    sim = facing("t2_elementalist_statue", hits=9)
    force(COST)
    done = play(armed(sim, "heavy"), "t2_elementalist_statue", "guard")
    assert came(done) == 0 and struck(done) == 1
    assert "crack" not in chips(sim)


def test_eng01_a_held_foe_breaks_and_its_friends_are_hit_for_each_turn(force: Any) -> None:
    for turns, lost in ((1, 1), (2, 2), (5, 2)):
        sim = facing("last_expression", foes=TWO)
        hits(sim, 9, 9)
        force(HIT)
        held(sim, turns)
        done = play(armed(sim), "last_expression")
        assert [struck(done, f) for f in ("f1", "f2")] == [2, lost]
        assert not the(sim).foes[0].conditions.get("held")
    done = play(armed(sim), "last_expression")
    assert struck(done, "f2") == 0


def test_eng01_the_avalanche_comes_down_on_its_turn_harder_on_who_is_caught(force: Any) -> None:
    sim = facing("avalanche", foes=PACK)
    hits(sim, 9, 9, 9)
    force(HIT)
    play(armed(sim), "avalanche", "guard")
    for _ in range(2):
        done = play(armed(sim), how="guard")
        assert not any(struck(done, f) for f in ("f1", "f2", "f3"))
    assert "at the end of this turn" in chips(sim)
    the(sim).foes[0].conditions["prone"] = 1  # Its last turn on the ground still counts.
    the(sim).foes[1].conditions["blinded"] = 1
    done = play(armed(sim), how="guard")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [2, 3, 1]


# Growth -----------------------------------------------------------------------------------------------------


def test_eng01_roots_go_deep_on_one_foe_or_wide_on_all(force: Any) -> None:
    for choice, now in ((rules.DEEP, [0, 2, 0]), (rules.WIDE, [0, 0, 0])):
        sim = facing("grasping_roots", foes=PACK)
        hits(sim, 9, 9, 9)
        force(HIT)
        before = sim.state.hp
        play(armed(sim), "grasping_roots", "cast", target="f2", choice=choice)
        assert (sim.state.hp == before) is (choice == rules.WIDE)
        assert [f.conditions.get("held", 0) for f in the(sim).foes] == now
    sim = facing("grasping_roots")
    play(armed(sim), "grasping_roots", "cast", target="f1", choice=rules.DEEP)
    assert the(sim).foes[0].conditions["held"] == 1  # An elite is free a turn sooner.


def test_eng01_the_hedge_stands_as_long_as_it_is_fed_up_to_five_turns(force: Any) -> None:
    sim = facing("bramble_hedge", "thorn_spray", hits=90)
    force(COST)
    play(armed(sim), "bramble_hedge", "guard")
    the(sim).wall = 0
    up = []
    for _ in range(6):
        up.append(blow(armed(sim), the(sim).foes[0]) < PLAIN)
        if up[-1]:
            the(sim).wall = 0
            assert blow(armed(sim), the(sim).foes[0]) == PLAIN * 70 // 100
        play(armed(sim), "thorn_spray")
    assert up == [True] * 4 + [False] * 2
    sim = facing("bramble_hedge")
    play(armed(sim), "bramble_hedge", "guard")
    play(armed(sim))  # No Growth skill: it is gone.
    assert "Bramble Hedge" not in chips(sim)


def test_eng01_a_sting_wakes_nobody_and_does_more_for_it(force: Any) -> None:
    sim = facing("t2_greenwarden_nettle", hits=30)
    force(HIT)
    foe = the(sim).foes[0]
    assert struck(play(armed(sim), "t2_greenwarden_nettle")) == 1
    assert foe.conditions["poisoned"] == 1
    foe.conditions["lulled"] = 3
    assert struck(play(armed(sim), "t2_greenwarden_nettle")) == 2
    assert foe.conditions["lulled"] == 2
    play(armed(sim))
    assert "lulled" not in foe.conditions


def test_eng01_a_sting_does_not_give_you_away(force: Any) -> None:
    for key in (rules.STALKS, rules.NinthLife.HIDES):
        sim = facing("t2_greenwarden_nettle", "t2_skinchanger_ninth_life", "night_hunter", hits=30)
        force(HIT)
        note(sim, key, 1)
        assert struck(play(armed(sim), "t2_greenwarden_nettle")) == 2
        assert the(sim).own.get(key) == 1
        assert struck(play(armed(sim))) == 2 and not the(sim).own.get(key)


def test_eng01_heartwood_grows_a_ring_for_each_turn_that_hurts(force: Any) -> None:
    sim = facing("t2_greenwarden_heartwood", hits=30)
    force(COST)
    play(armed(sim, "guard"), "t2_greenwarden_heartwood", "guard")
    seen = []
    for _ in range(5):
        seen.append(blow(armed(sim), the(sim).foes[0]))
        sim.state.wounds = 0
        play(armed(sim))
    assert seen == [PLAIN * (100 - 8 * n) // 100 for n in (1, 2, 3, 4, 4)]


def test_eng01_a_squeeze_keeps_the_hold_and_does_more_each_time(force: Any) -> None:
    sim = facing("t2_greenwarden_constrict", foes=(HOUND,))
    hits(sim, 90)
    force(HIT)
    assert "needs a foe that is held" in refused(sim, skill="t2_greenwarden_constrict", target="f1")
    foe = held(sim, 1)
    lost = []
    for _ in range(3):
        lost.append(struck(play(armed(sim), "t2_greenwarden_constrict")))
    assert lost == [2, 3, 4] and not foe.conditions.get("held")
    assert not can_stop(sim, foe)


def test_eng01_a_squeezed_foe_is_free_after_any_other_move(force: Any) -> None:
    sim = facing("t2_greenwarden_constrict", hits=30)
    force(HIT)
    foe = held(sim, 1)
    play(armed(sim), "t2_greenwarden_constrict")
    assert foe.conditions["held"] == 1 and marks(sim) == {"squeezed in a row, times": 1}
    play(armed(sim), how="guard")
    assert not foe.conditions.get("held")
    play(armed(sim), how="guard")  # A foe just free can't be held at once.
    held(sim, 1)
    assert struck(play(armed(sim), "t2_greenwarden_constrict")) == 2  # It starts anew.
    assert struck(play(armed(sim), "t2_greenwarden_constrict")) == 3
    assert not foe.conditions.get("held")  # An elite can be kept for two.


def test_eng01_a_thorn_is_lost_to_an_attacker_or_thrown(force: Any) -> None:
    sim = facing("bristle", foes=TWO)
    hits(sim, 9, 9)
    force(COST)
    shows(sim, "strike", "guard")
    done = play(sim, "bristle", "guard")
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 0] and "1 left" in chips(sim)
    assert "only with an attack" in refused(sim, "guard", choice=rules.THROW)
    force(HIT)
    assert struck(play(armed(sim), choice=rules.THROW, target="f2"), "f2") == 2
    assert "Sharp Thorns" not in chips(sim)
    assert "nothing to choose" in refused(sim, target="f1", choice=rules.THROW)


# Beast ------------------------------------------------------------------------------------------------------


def test_eng01_an_attack_may_go_at_the_beast_which_then_lets_go(force: Any, monkeypatch: Any) -> None:
    rolled = iter([2, 1])
    sim = facing("pack_hold", foes=PACK)
    hits(sim, 9, 9, 9)
    force(HIT)
    monkeypatch.setattr(type(sim.rng), "roll", lambda self, stream, size: next(rolled, 1))
    shows(sim, "strike", "strike", "guard")
    done = play(sim, "pack_hold", "cast", target="f2")  # Of the others only the Brute attacks.
    assert came(done) > 0 and the(sim).foes[1].conditions["held"] == 2
    assert "in the jaws of a wolf" in marks(sim, 1)
    shows(sim, "strike", "strike", "guard")
    assert came(play(sim, how="guard")) == 0
    assert not the(sim).foes[1].conditions.get("held")


def test_eng01_a_beast_holds_the_last_foe_to_the_end(force: Any) -> None:
    sim = facing("pack_hold", foes=(HOUND,))
    hits(sim, 9)
    force(HIT)
    turns = [play(armed(sim), "pack_hold", "cast", target="f1")]
    turns += [play(armed(sim), how="guard") for _ in range(2)]
    assert [came(t) for t in turns] == [0, 0, 0]
    assert blow(armed(sim), the(sim).foes[0]) > 0


def test_eng01_the_pack_bites_the_foe_you_leave_alone(force: Any) -> None:
    sim = facing("circling_pack", foes=THREE)
    hits(sim, 9, 5, 7)
    force(HIT)
    assert struck(play(armed(sim), "circling_pack", "guard"), "f1") == 1  # The most HP left.
    done = play(armed(sim))
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 1]
    play(armed(sim), how="guard")
    assert struck(play(armed(sim), how="guard"), "f1") == 0  # They are gone.
    sim = facing("circling_pack", hits=9)
    play(armed(sim), "circling_pack", "guard")
    assert struck(play(armed(sim))) == 1  # Your own: with one foe that you attack, they wait.


def test_eng01_a_bite_let_go_bleeds_and_one_hung_on_to_tears(force: Any) -> None:
    sim = facing("t2_wildkin_harry", hits=30)
    force(HIT)
    play(armed(sim), "t2_wildkin_harry")
    play(sim, "t2_wildkin_harry", choice=rules.LET_GO)
    assert the(sim).foes[0].conditions["bleeding"] == 1
    sim = facing("t2_wildkin_harry", hits=30)
    play(armed(sim), "t2_wildkin_harry")
    play(sim, "t2_wildkin_harry", choice=rules.HANG_ON)
    assert "can't block or run" in refused(sim, "guard") and "can't block or run" in refused(sim, "flee")
    done = play(armed(sim, "guard"))
    assert struck(done) == 2  # A block stops nothing, and it is torn.
    assert the(sim).foes[0].conditions["bleeding"] == 2
    assert struck(play(armed(sim), how="guard")) == 1


def test_eng01_a_heavy_attack_is_plain_while_you_look_strong(force: Any) -> None:
    sim = facing("t2_wildkin_hackles", foes=(HOUND, HOUND))
    hits(sim, 9, 9)
    force(HIT)
    plain = coming(armed(sim))[0]
    low(sim, 50)
    assert "look hurt" in refused(sim, "guard", skill="t2_wildkin_hackles")
    sim.state.wounds = 0
    play(armed(sim), "t2_wildkin_hackles", "guard")
    assert coming(armed(sim, "heavy")) == [plain, plain]
    low(sim, 50)
    play(armed(sim, "guard"), how="guard")
    sim.state.wounds = 0
    assert coming(armed(sim, "heavy"))[0] > plain  # It ended for good.


def test_eng01_an_elite_is_awed_for_three_turns(force: Any) -> None:
    sim = facing("t2_wildkin_hackles", hits=30)
    force(HIT)
    play(armed(sim, "guard"), "t2_wildkin_hackles", "guard")
    seen = []
    for _ in range(3):
        seen.append(coming(armed(sim, "heavy"))[0])
        play(armed(sim, "guard"), how="guard")
    assert seen == [PLAIN, PLAIN, BIG]


def test_eng01_a_tusk_answers_the_foe_that_hurt_you_last_turn(force: Any) -> None:
    sim = facing("t2_skinchanger_tusk", foes=TWO)
    hits(sim, 30, 30)
    force(COST)
    shows(sim, "strike", "guard")
    play(sim)
    force(HIT)
    assert struck(play(armed(sim, "guard"), "t2_skinchanger_tusk", target="f2"), "f2") == 2  # It did nothing.
    sim = facing("t2_skinchanger_tusk", foes=TWO)
    hits(sim, 30, 30)
    force(COST)
    play(sim)
    force(HIT)
    assert struck(play(armed(sim), "t2_skinchanger_tusk")) == 3
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN // 2
    play(armed(sim, "guard"), how="guard")
    assert struck(play(armed(sim), "t2_skinchanger_tusk")) == 2  # A quiet turn, and the fury is gone.


def test_eng01_a_fallen_foe_is_dragged_off_from_the_rest(force: Any) -> None:
    sim = facing("t2_skinchanger_worry", foes=THREE)
    hits(sim, 30, 30, 30)
    force(HIT)
    the(sim).foes[0].conditions["prone"] = 2
    assert struck(play(armed(sim), "t2_skinchanger_worry")) == 3
    assert [f.walled for f in the(sim).foes] == [False, True, True]
    assert "target must be" in refused(sim, target="f2")
    play(armed(sim))
    assert not any(f.walled for f in the(sim).foes)
    the(sim).foes[0].conditions["prone"] = 2
    play(armed(sim), "t2_skinchanger_worry")
    hits(sim, 1)
    play(armed(sim))  # It falls, and the others are back at once.
    assert not any(f.walled for f in the(sim).foes)


def test_eng01_a_life_is_spent_and_comes_back_with_a_level(force: Any) -> None:
    sim = facing("t2_skinchanger_ninth_life", hits=30)
    force(COST)
    play(armed(sim), "t2_skinchanger_ninth_life", "guard")
    low(sim, 5)
    before = sim.state.hp
    play(armed(sim))
    assert sim.state.hp == before and not sim.state.downed
    kept, rule = sim.state.skill_notes["t2_skinchanger_ninth_life"], rules.NinthLife()
    row = next(r for _, r in own._paths(sim.state, DATA) if r.id == "t2_skinchanger_ninth_life")
    assert kept["lives"] == 8 and rule.lives(sim.state, row) == 8
    assert "8 of 9 lives left" in rule.lasts(sim.state, row)
    force(HIT)
    assert struck(play(armed(sim))) == 2  # From hiding.
    assert struck(play(armed(sim))) == 1
    sim.state.level += 1
    assert rule.lives(sim.state, row) == 9
    kept["lives"], kept["level"] = 0, sim.state.level
    sim = facing("t2_skinchanger_ninth_life", hits=30)
    sim.state.skill_notes["t2_skinchanger_ninth_life"] = {"lives": 0, "level": sim.state.steps}
    play(armed(sim), "t2_skinchanger_ninth_life", "guard")
    low(sim, 5)
    force(COST)
    play(armed(sim))
    assert sim.state.downed


def test_eng01_a_reckless_bite_costs_you_unless_the_foe_falls(force: Any) -> None:
    for left_, outcome, gain in ((9, HIT, -10), (3, HIT, 5), (9, FAILURE, -10)):
        sim = facing("taste_of_it", foes=TWO)
        hits(sim, left_, 9)
        force(outcome)
        low(sim, 50)
        before = sim.state.hp
        shows(sim, "guard", "guard") if outcome is FAILURE or left_ == 3 else shows(sim, "strike", "guard")
        done = play(sim, "taste_of_it")
        assert came(done) == (0 if gain > 0 else -(-sim.state.max_hp * 10 // 100)) or gain > 0
        assert sim.state.hp - before == (-(-sim.state.max_hp * gain // 100) if gain > 0 else -came(done))
        assert struck(done) == (3 if outcome is HIT and left_ == 9 else struck(done))


# Life -------------------------------------------------------------------------------------------------------


def test_eng01_nobody_falls_on_holy_ground(force: Any) -> None:
    sim = facing("sanctuary", foes=TWO)
    hits(sim, 1, 1)
    force(COST)
    play(armed(sim), "sanctuary", "guard")
    low(sim, 2)
    play(armed(sim, "heavy"))
    assert sim.state.hp == 1 and the(sim).foes[0].hp == 1
    the(sim).foes[0].conditions["bleeding"] = 2
    assert struck(play(armed(sim))) == 0 and the(sim).foes[0].hp == 1
    assert not the(sim).holy  # Three turns are over.
    force(HIT)
    play(armed(sim, "guard"), how="guard")
    assert not the(sim).foes[0].hp or not the(sim).foes[0].conditions.get("bleeding")


def test_eng01_a_foe_with_its_last_hp_is_easier_to_talk_down(force: Any) -> None:
    sim = facing("sanctuary", foes=TWO)
    force(HIT)
    play(armed(sim), "sanctuary", "guard")
    assert talks(sim) == 0
    the(sim).foes[0].hp = 1
    assert talks(sim) == 20 and talks(sim, "f2") == 0
    play(armed(sim), how="settle", target="f1")
    assert the(sim).foes[0].settled  # It can still give in.


def test_eng01_holy_ground_keeps_a_companion_up(force: Any, monkeypatch: Any) -> None:
    sim = facing("sanctuary", foes=TWO)
    force(COST)
    play(armed(sim, "guard"), "sanctuary", "guard")
    dog = the(sim).ally = Ally(name="Dog", style="blade", tier=1, hits_left=1, act="strike")
    monkeypatch.setattr(type(sim.rng), "roll", lambda self, stream, size: 1)  # Every attack goes at it.
    play(armed(sim, "heavy"), how="guard")
    assert dog.hits_left == 1


def test_eng01_a_last_breath_wins_the_life_back_if_a_foe_falls(force: Any) -> None:
    for left_, lives in ((4, True), (30, False)):
        sim = facing("t2_votary_last_breath", foes=TWO)
        hits(sim, 30, 30)
        force(COST)
        play(armed(sim), "t2_votary_last_breath", "guard")
        low(sim, 5)
        play(armed(sim))
        assert sim.state.hp == 1 and "your last turn" in chips(sim)
        assert "last turn" in refused(sim, "flee")
        assert own.sure(sim.state, DATA, "attack", None, "f1") == "Last Breath"
        hits(sim, left_ - 1, 30)
        force(HIT)
        done = play(armed(sim))
        assert struck(done) == 3
        if lives:
            assert sim.state.hp == -(-sim.state.max_hp * 30 // 100)
        assert sim.state.downed is not lives


def test_eng01_a_last_breath_that_ends_the_fight_heals_too(force: Any) -> None:
    sim = facing("t2_votary_last_breath")
    force(COST)
    hits(sim, 9)
    play(armed(sim), "t2_votary_last_breath", "guard")
    low(sim, 5)
    play(armed(sim))
    hits(sim, 1)
    play(armed(sim))
    assert sim.state.fight is None and sim.state.hp >= sim.state.max_hp * 30 // 100


def test_eng01_recovery_gives_back_half_of_three_turns(force: Any) -> None:
    sim = facing("back_on_your_feet", hits=90)
    force(COST)
    lost = [came(play(armed(sim))) for _ in range(3)]
    before = sim.state.hp
    done = play(armed(sim, "guard"), "back_on_your_feet", "guard")
    back = min((lost[1] + lost[2] + 1) // 2, -(-sim.state.max_hp // 4))
    assert came(done) == 0 and sim.state.hp - before == back > 0


# Death ------------------------------------------------------------------------------------------------------


def test_eng01_the_dead_hold_one_more_for_each_that_fell(force: Any) -> None:
    for fallen, how_many in ((0, 1), (1, 2)):
        sim = facing("hands_of_the_dead", foes=THREE)
        hits(sim, 9, 9, 9)
        force(HIT)
        if fallen:
            foe_hp.fell(sim, the(sim).foes[2])
        play(armed(sim), "hands_of_the_dead", "cast", target="f1")
        assert sum(f.conditions.get("held", 0) == 1 for f in the(sim).foes) == how_many


def test_eng01_no_foe_crosses_the_barrow_unless_all_do(force: Any) -> None:
    lesser = (HOUND, HOUND)
    sim = facing("barrow_wall", foes=lesser)
    hits(sim, 9, 9)
    force(COST)
    play(armed(sim), "barrow_wall", "guard")
    shows(sim, "strike", "guard")
    assert came(play(sim, how="guard")) == 0
    assert came(play(armed(sim))) > 0  # Both together.
    for foes, how_much in (((HOUND, BRUTE), True), ((HOUND,), True)):
        sim = facing("barrow_wall", foes=foes)
        hits(sim, 9, 9)
        play(armed(sim), "barrow_wall", "guard")
        the(sim).wall = 0
        shows(sim, *(("guard", "strike") if len(foes) > 1 else ("strike",)))
        assert (came(play(sim, target="f1")) > 0) is how_much  # An elite, and the last one, need nobody.


def test_eng01_wrappings_are_torn_off_only_when_you_do_not_block(force: Any) -> None:
    sim = facing("t2_gravewalker_cerements", foes=TWO)
    hits(sim, 30, 30)
    force(COST)
    play(armed(sim), "t2_gravewalker_cerements", "guard")
    assert "5 layers, attacks on you do 40 % less damage" in chips(sim)
    play(armed(sim), how="guard")
    assert "5 layers" in chips(sim)
    play(armed(sim))
    assert "3 layers" in chips(sim)
    assert [f.conditions.get("withered") for f in the(sim).foes] == [1, 1]
    play(armed(sim), "t2_gravewalker_cerements", "guard")
    assert "5 layers" in chips(sim)


@pytest.mark.parametrize(("choice", "bones"), [(rules.KEEP, 2), (rules.SPEND, 4)])
def test_eng01_bones_and_a_thrown_shell_are_a_gamble(
    force: Any, monkeypatch: Any, choice: str, bones: int
) -> None:
    sim = facing("rattle", hits=30)
    force(HIT)
    assert "nothing to choose" in refused(sim, skill="rattle", target="f1", choice=choice)
    size = -(-sim.state.max_hp * 8 // 100)
    the(sim).shell = Shell(effect="bones", name="Bone", hp=2 * size + 1, max=99)
    monkeypatch.setattr(type(sim.rng), "roll", lambda self, stream, sides: 1)
    done = play(armed(sim, "guard"), "rattle", choice=choice)
    assert struck(done) == bones  # The attack itself is blocked.
    assert (the(sim).shell is None) is (choice == rules.SPEND)
    assert f"{bones} of {bones} bones" in done["result"]["summary"]


# Light ------------------------------------------------------------------------------------------------------


def test_eng01_a_foe_is_judged_by_what_it_did(force: Any) -> None:
    sim = facing("searing_truth", foes=TWO)
    hits(sim, 30, 30)
    force(HIT)
    assert struck(play(armed(sim, "guard"), "searing_truth")) == 0
    assert talks(sim) == 20 and talks(sim, "f2") == 0
    force(COST)
    play(armed(sim))
    sim.state.wounds = 0
    force(HIT)
    assert struck(play(armed(sim), "searing_truth")) == 2
    force(COST)
    play(armed(sim, "heavy"))
    sim.state.wounds = 0
    force(HIT)
    assert struck(play(armed(sim), "searing_truth")) == 3
    assert struck(play(armed(sim, "guard"), "searing_truth")) == 2


def test_eng01_an_accusation_needs_something_to_say(force: Any) -> None:
    sim = facing("t2_inquisitor_accusation", hits=30)
    force(HIT)
    play(armed(sim), "t2_inquisitor_accusation")
    assert not the(sim).foes[0].conditions.get("shaken") and talks(sim) == 0
    the(sim).foes[0].sense_bonus = 5
    play(armed(sim), "t2_inquisitor_accusation")
    assert the(sim).foes[0].conditions["shaken"] == 2 and talks(sim) >= 15


def test_eng01_a_vow_to_attack_or_to_talk_pays_when_it_is_kept(force: Any) -> None:
    sim = facing("t2_inquisitor_conviction", hits=30)
    force(HIT)
    play(armed(sim), "t2_inquisitor_conviction", "guard", choice=rules.ATTACK)
    assert struck(play(armed(sim))) == 2 and struck(play(armed(sim))) == 1
    play(armed(sim), "t2_inquisitor_conviction", "guard", choice=rules.TALK)
    assert talks(sim) == 20
    play(armed(sim), how="settle", target="f1")
    assert talks(sim) == 0
    play(armed(sim), "t2_inquisitor_conviction", "guard", choice=rules.TALK)
    play(armed(sim))
    assert "broke your word" in refused(sim, "guard", skill="t2_inquisitor_conviction", choice=rules.TALK)


def test_eng01_a_vow_to_block_blinds_and_may_be_kept_with_the_next(force: Any) -> None:
    sim = facing("t2_inquisitor_conviction", hits=30)
    force(HIT)
    play(armed(sim), "t2_inquisitor_conviction", "guard", choice=rules.BLOCK)
    assert own.sure(sim.state, DATA, "guard", None, None) == "Conviction"
    play(armed(sim), "t2_inquisitor_conviction", "guard", choice=rules.ATTACK)
    assert the(sim).foes[0].conditions["blinded"] == 1
    assert struck(play(armed(sim))) == 2


def test_eng01_a_third_censure_ends_it_and_costs_an_elite_most(force: Any) -> None:
    sim = facing("t2_oathknight_censure", foes=(HOUND, BRUTE))
    hits(sim, 9, 8)
    force(HIT)
    foe = the(sim).foes[0]
    play(armed(sim), "t2_oathknight_censure")
    assert foe.conditions["blinded"] == 1
    play(armed(sim), "t2_oathknight_censure")
    assert blow(armed(sim), foe) == 0
    assert struck(play(armed(sim), "t2_oathknight_censure")) == 0 and foe.settled
    for _ in range(2):
        play(armed(sim), "t2_oathknight_censure", target="f2")
    play(armed(sim), "t2_oathknight_censure", target="f2")
    assert left(sim, 1) == 2


def test_eng01_a_foe_stopped_a_moment_ago_still_hears_the_censure(force: Any) -> None:
    sim = facing("t2_oathknight_censure", hits=9)
    force(HIT)
    play(armed(sim), "t2_oathknight_censure")
    soon(sim)
    play(armed(sim), "t2_oathknight_censure")
    assert blow(armed(sim), the(sim).foes[0]) > 0
    assert marks(sim) == {"censured, times": 2}


def test_eng01_the_more_you_are_hurt_the_less_attacks_do(force: Any) -> None:
    sim = facing("t2_oathknight_unbowed", hits=30)
    force(HIT)
    play(armed(sim, "guard"), "t2_oathknight_unbowed", "guard")
    seen = []
    for percent in (100, 75, 50, 25):
        low(sim, percent)
        seen.append(coming(armed(sim))[0])
    assert seen == [PLAIN * (100 - n) // 100 for n in (0, 15, 30, 45)]


# What the player says and sees ------------------------------------------------------------------------------


def test_eng01_what_is_chosen_is_told_on_the_card(force: Any) -> None:
    sim = facing("grasping_roots", "t2_inquisitor_conviction", "earthen_rampart", "bristle", foes=THREE)
    for check, said in (
        (
            {"move": "cast", "target": "f1", "skill": "grasping_roots", "choice": rules.WIDE},
            "No foe can attack",
        ),
        ({"move": "guard", "skill": "t2_inquisitor_conviction", "choice": rules.BLOCK}, "can't fail"),
        ({"move": "guard", "skill": "earthen_rampart", "choice": "right side"}, "can attack you"),
    ):
        assert said in card(armed(sim), **check)
    force(HIT)
    play(armed(sim, "guard"), "bristle", "guard")
    assert "1 more hit" in card(armed(sim), move="attack", target="f1", choice=rules.THROW)


def test_eng01_what_is_at_work_shows_on_you(force: Any) -> None:
    for skill, shown in (
        ("sanctuary", "Sanctuary: 2 turns"),
        ("barrow_wall", "Barrow Wall: 2 turns"),
        ("circling_pack", "Circling Pack: 2 turns"),
        ("t2_votary_last_breath", "leaves you one last turn"),
        ("t2_oathknight_unbowed", "once you are at three quarters"),
        ("t2_skinchanger_ninth_life", "does nothing"),
        ("t2_wildkin_hackles", "only as much as a plain one"),
        ("t2_greenwarden_heartwood", "1 ring, attacks on you do 8 % less damage"),
    ):
        sim = facing(skill, hits=30)
        force(HIT)
        play(well(sim), skill, "guard")
        assert shown in chips(sim)


@pytest.mark.parametrize("skill", ["grasping_roots", "pack_hold", "hands_of_the_dead"])
def test_eng01_no_foe_is_held_again_too_soon(force: Any, skill: str) -> None:
    sim = facing(skill, hits=30)
    force(HIT)
    soon(sim)
    more = {"choice": rules.DEEP} if skill == "grasping_roots" else {}
    done = play(armed(sim), skill, "cast", target="f1", **more)
    assert came(done) > 0 and not the(sim).foes[0].conditions.get("held")
    assert "can't be stopped again so soon" in done["result"]["summary"]

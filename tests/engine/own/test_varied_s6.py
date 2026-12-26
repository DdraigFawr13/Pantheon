"""The Common skills of Flame, Frost, Water, Storm and Wind that were copies (MF16.S6b, D-251;
docs/specs/varied-skills/s6.md): one test or two for each rule, at the moment it matters."""

from itertools import pairwise
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.combat import blow_percent
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import varied_s6 as rules
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import fight_cards
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

MINION, STANDARD = {**HOUND, "threat": "minion"}, {**HOUND, "threat": "standard"}
PLAIN, BIG = 22, 45  # An elite's attack and its heavy one, in percent.
THREE = (BRUTE, {**HOUND, "threat": "elite"}, {**HOUND, "threat": "elite"})


def play(sim: Simulation, skill: str | None = None, how: str = "attack", **more: Any) -> dict[str, Any]:
    """A move while the foes show what they show; an attack goes at the first unless told."""
    sim.state.cooldowns.clear()
    at = {"target": "f1"} if how == "attack" and "target" not in more else {}
    return move(sim, move=how, **({"skill": skill} if skill else {}), **at, **more)


def shows(sim: Simulation, *intents: str) -> list[Foe]:
    foes = the(sim).foes
    for foe, intent in zip(foes, intents, strict=False):
        foe.intent = intent
        foe.intent_queue.clear()
    return foes


def blow(sim: Simulation, foe: Foe) -> int:
    return blow_percent(sim.state, DATA, foe)


def card(sim: Simulation, **check: Any) -> str:
    made = fight_cards.fight_card(sim.state, sim.rules, {"stat": "intellect", "skill": None, **check})
    assert made is not None
    return str(made)


# Flame ------------------------------------------------------------------------------------------------------


def test_eng01_a_brand_is_woken_with_a_later_move_and_opens_the_guard(force: Any) -> None:
    sim = facing("ember_brand", foes=TWO)
    force(HIT)
    play(armed(sim), "ember_brand")
    (first, _) = shows(sim, "guard", "strike")
    assert own.foe_marks(sim.state, DATA, first) == {"branded": 1}
    shown = card(sim, move="attack", target="f1", choice=rules.WAKE)
    assert "First you wake the brand on Brute." in shown
    assert "is blocking" not in shown  # The card already knows that the brand opens its guard.
    done = play(sim, choice=rules.WAKE)
    assert struck(done) == 2  # The brand, then a plain hit that no block takes.
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice=rules.WAKE)


def test_eng01_a_brand_that_fells_the_last_foe_wins_before_the_move(force: Any) -> None:
    sim = facing("ember_brand", hits=2)
    force(HIT)
    play(armed(sim), "ember_brand")
    shown = card(sim, move="attack", target="f1", choice=rules.WAKE)
    assert fight_cards.FINDS_NOBODY in shown
    assert play(armed(sim), choice=rules.WAKE)["result"]["fight_over"]


def test_eng01_a_brand_is_not_woken_in_the_turn_it_is_put_on(force: Any) -> None:
    sim = facing("ember_brand", "tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "tailwind", "flee")  # Two moves next turn.
    play(sim, "ember_brand")
    assert "nothing to choose" in no(sim, "fight_move", move="attack", stat="vigor", choice=rules.WAKE)


def test_eng01_the_mantle_saves_heat_for_the_next_flame_attack(force: Any) -> None:
    sim = facing("ember_mantle", "cinder_shot", foes=THREE)
    force(HIT)
    play(armed(sim), "ember_mantle", "guard")  # Three attack, two count.
    assert "Ember Mantle: heat for 2 more hits" in own.chips(sim.state, DATA)
    assert struck(play(armed(sim))) == 1  # No Flame attack: the heat stays.
    fire = play(armed(sim), "cinder_shot", target="f2")
    assert next(e["hits"] for t, e in fire["events"] if t == "foe_hit") == 3
    assert not any("heat" in c for c in own.chips(sim.state, DATA))


def test_eng01_the_fire_goes_from_foe_to_foe_once_each(force: Any) -> None:
    sim = facing("tinderline", foes=THREE)
    force(HIT)
    play(armed(sim), "tinderline")
    lit = []
    for _ in range(3):
        lit.append([f.id for f in the(sim).foes if f.conditions.get("burning")])
        play(armed(sim), how="guard")
    assert lit == [["f2"], ["f3"], []]


def test_eng01_a_red_hot_hilt_costs_a_block_and_halves_a_heavy_attack(force: Any) -> None:
    sim = facing("glowing_hilt")
    force(HIT)
    shows(sim, "guard")
    assert struck(play(sim, "glowing_hilt")) == 1  # The block takes the hit, and pays for it.
    (foe,) = shows(sim, "heavy")
    assert blow(sim, foe) == BIG // 2
    foe.intent = "strike"
    assert blow(sim, foe) == PLAIN


def test_eng01_the_blast_burns_whoever_attacks_into_it(force: Any) -> None:
    for how, burnt in (("attack", True), ("guard", False)):
        sim = facing("delayed_blast", foes=TWO)
        force(HIT)
        play(armed(sim), "delayed_blast", "guard")
        shows(sim, "guard", "guard")
        hp = sim.state.hp
        done = play(sim, how=how, target="f1") if how == "attack" else play(sim, how=how)
        assert [struck(done, f) for f in ("f1", "f2")] == [1, 1]
        assert (sim.state.hp < hp) is burnt


def test_eng01_detonate_sets_the_blast_off_early_and_spares_you(force: Any) -> None:
    sim = facing("delayed_blast", "detonate", foes=TWO)
    force(HIT)
    play(armed(sim), "delayed_blast", "guard")
    shows(sim, "guard", "guard")
    done = play(sim, "detonate")
    assert struck(done, "f2") == 1
    assert damage(done["events"]) == 0


# Frost ------------------------------------------------------------------------------------------------------


def test_eng01_on_ice_no_attack_reaches_a_skater_who_still_moves(force: Any) -> None:
    sim = facing("y_ice_skates", "hairline")
    force(HIT)
    play(armed(sim), "y_ice_skates", "flee")
    assert the(sim).extra_move
    assert blow(sim, the(sim).foes[0]) == PLAIN * 75 // 100
    apply_condition(sim, the(sim).foes[0], "chilled", 2)
    done = play(armed(sim), "hairline")
    assert struck(done) == 2
    assert not the(sim).foes[0].conditions.get("chilled")
    assert the(sim).ground is not None and the(sim).ground.id == "icy"  # type: ignore[union-attr]
    play(armed(sim), "y_ice_skates", "flee")
    assert blow(sim, the(sim).foes[0]) == 0


def test_eng01_frostbite_grows_while_the_foe_is_left_alone(force: Any) -> None:
    sim = facing("frostbite_cut", foes=TWO)
    force(HIT)
    play(armed(sim), "frostbite_cut")
    play(armed(sim), target="f2")
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"frostbite, extra hits": 1}
    for _ in range(2):
        play(armed(sim), how="guard")
    assert struck(play(armed(sim))) == 3  # 2 at most.
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}


# Water ------------------------------------------------------------------------------------------------------


def test_eng01_ebb_is_out_of_reach_for_the_turns_chosen(force: Any) -> None:
    sim = facing("tideward")
    force(HIT)
    assert "choice" in no(sim, "fight_move", move="flee", stat="agility", skill="tideward")
    assert damage(play(armed(sim), "tideward", "flee", choice="2")["events"]) == 0
    assert "out of reach" in no(sim, "fight_move", move="attack", stat="vigor", target="f1")
    force(COST)
    assert damage(play(armed(sim), how="guard")["events"]) == 0
    assert damage(play(armed(sim), how="guard")["events"]) > 0


def test_eng01_a_foe_pulled_in_front_takes_the_next_ones_attack(force: Any) -> None:
    sim = facing("water_lash", foes=THREE)
    force(HIT)
    done = play(armed(sim), "water_lash", choice="front")
    assert struck(done) == 2  # Yours and the second foe's; the third one's reaches you.
    assert "Ash Hound's attack hits Brute instead." in done["result"]["summary"]
    assert damage(done["events"]) > 0
    play(armed(sim), "water_lash", choice="feet")
    assert the(sim).foes[0].conditions["prone"] == 1  # This turn's end has counted one off.


def test_eng01_the_front_needs_a_second_foe(force: Any) -> None:
    sim = facing("water_lash")
    why = no(
        sim, "fight_move", move="attack", stat="agility", skill="water_lash", target="f1", choice="front"
    )
    assert "feet" in why


def test_eng01_the_spring_heals_until_an_attack_costs_hp(force: Any) -> None:
    sim = facing("clear_spring")
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "test", "reason": "test"})
    force(HIT)
    hp = sim.state.hp
    play(armed(sim), "clear_spring", "guard")
    assert sim.state.hp > hp
    force(COST)
    play(armed(sim), how="guard")
    assert "clear_spring" not in the(sim).own


def test_eng01_the_wave_comes_back_only_while_you_block(force: Any) -> None:
    sim = facing("round_again", foes=TWO)
    force(HIT)
    assert struck(play(armed(sim), "round_again", "guard")) == 0
    assert [struck(play(armed(sim), how="guard")) for _ in range(3)] == [1, 1, 0]
    play(armed(sim), "round_again", "guard")
    play(armed(sim), target="f2")
    assert struck(play(armed(sim), how="guard")) == 0


# Storm ------------------------------------------------------------------------------------------------------


def test_eng01_thunder_takes_a_hit_from_a_heavy_attack_alone(force: Any) -> None:
    sim = facing("thunderstep", foes=TWO)
    force(COST)
    shows(sim, "heavy", "strike")
    play(sim, "thunderstep", "flee")
    done = play(sim, how="guard")
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 0]
    assert damage(done["events"]) > 0
    assert no(sim, "fight_move", move="flee", stat="agility", skill="thunderstep")  # Once a fight.


def test_eng01_the_shock_waits_for_a_touch(force: Any) -> None:
    sim = facing("static_skin", "cinder_shot", foes=TWO)
    force(HIT)
    play(armed(sim), "static_skin", "guard")
    armed(sim)
    play(sim, target="f2")
    assert the(sim).foes[1].conditions.get("held") == 1
    assert "static_skin" not in the(sim).own


def test_eng01_the_shock_takes_a_foe_that_hurts_you(force: Any) -> None:
    sim = facing("static_skin")
    force(COST)
    play(armed(sim), "static_skin", "guard")
    assert not the(sim).foes[0].conditions.get("held")  # It is ready from next turn on.
    play(armed(sim), how="guard")
    assert the(sim).foes[0].conditions.get("held") == 1


def test_eng01_wild_surge_shows_what_it_adds_and_never_twice_running(force: Any) -> None:
    sim = facing("x_wildblood_wild_surge", foes=TWO, hits=30)
    force(HIT)
    seen = []
    for _ in range(12):
        kind = rules.surge(sim.state)
        seen.append(kind)
        assert f"Wild Surge: {kind} this turn" in own.chips(sim.state, DATA)
        the(sim).foes[1].hits_left = 9
        the(sim).foes[0].conditions.clear()  # A held foe takes a Storm hit worse.
        sim.state.wounds = 0
        done = play(armed(sim), "x_wildblood_wild_surge")
        assert struck(done) == (2 if kind == rules.STRONG else 1)
        assert struck(done, "f2") == (kind == rules.WIDE)
    assert all(a != b for a, b in pairwise(seen))
    assert set(seen) == set(rules.SURGES)


def test_eng01_a_bang_moves_heavy_attacks_a_turn_on_once_each(force: Any) -> None:
    sim = facing("y_bang", foes=TWO)
    force(HIT)
    shows(sim, "heavy", "heavy")
    done = play(sim, "y_bang")
    assert damage(done["events"]) == 0
    assert [f.intent for f in the(sim).foes] == ["heavy", "heavy"]
    assert damage(play(sim, "y_bang")["events"]) > 0  # The second foe has jumped already.


def test_eng01_the_kick_is_strong_out_of_a_move_skill(force: Any) -> None:
    sim = facing("thunderclap_kick", "in_and_out")
    force(HIT)
    assert struck(play(armed(sim), "thunderclap_kick")) == 1
    play(armed(sim), "in_and_out", "flee")
    assert struck(play(sim, "thunderclap_kick")) == 2
    assert the(sim).foes[0].conditions["prone"] == 1


def test_eng01_the_bolt_flies_on_as_long_as_foes_fall(force: Any) -> None:
    sim = facing("before_the_thunder", foes=(MINION, MINION, BRUTE), hits=1)
    force(HIT)
    shows(sim, "strike", "guard", "guard")
    done = play(sim, "before_the_thunder")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 1]


def test_eng01_each_charge_makes_the_worst_attack_left_miss(force: Any) -> None:
    sim = facing("spark_dodge", "static_coat", foes=THREE)
    assert "no charge" in no(sim, "fight_move", move="flee", stat="agility", skill="spark_dodge")
    sim.emit("count_changed", {"count": "static", "to": 3, "tag": "set by the test"})
    force(COST)
    shows(sim, "strike", "heavy", "strike")
    play(sim, "spark_dodge", "flee", choice="1")
    done = play(sim, how="guard")
    said = done["result"]["summary"]
    assert said.count("attack misses.") == 1
    assert the(sim).counts["static"] < 3 and damage(done["events"]) > 0


# Wind -------------------------------------------------------------------------------------------------------

EDGE = "The bridge has no rail, and the river is far below."


def shove(sim: Simulation, choice: str, **more: Any) -> dict[str, Any]:
    return play(armed(sim), "hard_gust", choice=choice, **more)


def test_eng01_what_is_behind_the_foe_decides_a_shove(force: Any) -> None:
    sim = facing("hard_gust", foes=TWO)
    sim.told = [EDGE]
    force(HIT)
    done = shove(sim, "into f2")
    assert struck(done) == 1
    assert "Prone" in card(sim, move="attack", target="f1", skill="hard_gust", choice="nothing")
    same = {"move": "attack", "stat": "agility", "skill": "hard_gust", "target": "f1"}
    assert "itself" in no(sim, "fight_move", **same, choice="into f1")
    assert "needs a wall" in no(sim, "fight_move", **same, choice="wall")
    assert "no scene" in no(sim, "fight_move", **same, choice="wall", seen="a thick stone wall")
    assert "seen goes only" in no(sim, "fight_move", **same, choice="nothing", seen="the river is far below")
    assert struck(shove(sim, "wall", seen="the bridge has no rail")) == 2
    assert "choice must be one of" in no(sim, "fight_move", **same, choice="drop", seen="river is far below")


def test_eng01_a_drop_takes_out_all_but_an_elite(force: Any) -> None:
    for threat, up in (("elite", 2), ("standard", 1)):
        sim = facing("hard_gust", foes=({**BRUTE, "threat": threat}, STANDARD))
        sim.told = [EDGE]
        force(HIT)
        shove(sim, "drop", seen="the river is far below")
        assert len(the(sim).standing) == up


def test_eng01_tailwind_gives_two_moves_next_turn(force: Any) -> None:
    sim = facing("tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "tailwind", "flee")
    assert "Tailwind: two moves this turn" in own.chips(sim.state, DATA)
    turn = the(sim).exchange
    play(armed(sim))
    assert the(sim).exchange == turn
    play(sim, how="guard")
    assert the(sim).exchange == turn + 1
    play(armed(sim))
    assert the(sim).exchange == turn + 2


def test_eng01_turning_wind_lets_only_heavy_attacks_through(force: Any) -> None:
    sim = facing("turning_wind")
    force(HIT)
    play(armed(sim), "turning_wind", "guard")
    (foe,) = shows(sim, "strike")
    assert blow(sim, foe) == 0
    foe.intent = "heavy"
    assert blow(sim, foe) == BIG


def test_eng01_the_dust_is_thrown_from_the_next_turn_on(force: Any) -> None:
    sim = facing("y_dust_devil", foes=TWO)
    force(HIT)
    play(armed(sim), "y_dust_devil", "guard")
    foes = shows(sim, "strike", "strike")
    assert blow(sim, foes[0]) == PLAIN * 80 // 100
    assert "Blinded" in card(sim, move="guard", choice=rules.THROW)
    done = play(sim, how="guard", choice=rules.THROW)
    assert [e["foe"] for t, e in done["events"] if t == "condition_applied"] == ["f1", "f2"]
    assert "y_dust_devil" not in the(sim).own


def test_ops_a_retired_skill_stays_with_its_holder_and_is_offered_to_nobody(force: Any) -> None:
    rows = {s.id: s for s in DATA.skills_on(True)}
    for skill in ("grounding_strike", "empty_fist", "y_feather_fall"):
        assert skill in DATA.adapted.closed
    assert rows["y_water_walk"].form == rows["y_water_breathing"].form == "shape"
    sim = facing("grounding_strike")
    force(HIT)
    assert struck(play(armed(sim), "grounding_strike")) == 1

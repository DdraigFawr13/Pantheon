"""The Common weapon moves that were copies, and Quick Fix, Rally Cry and Taunt (MF16.S10b, D-251;
docs/specs/varied-skills/s10.md): one test or two for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Foe, Ground
from pantheon.engine.timeline import Simulation
from tests.engine.own.test_hooks import COST, HIT, MISS
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import STANDARD, THREE, card, play, shows
from tests.engine.own.test_varied_s8 import healed, part, wound
from tests.engine.test_magic import DATA, damage, force
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

RATIONS = "trail_rations"
BEAST = {"name": "Boar", "tier": 1, "threat": "elite", "creature": "boar"}  # It can be looked over.


def foe(sim: Simulation, n: int = 0) -> Foe:
    return the(sim).foes[n]


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, foe(sim, n))


def hurt(done: dict[str, Any]) -> int:
    return damage(done["events"])


# Blocks -----------------------------------------------------------------------------------------------------


def test_eng01_iron_guard_stops_as_much_on_a_failure_as_at_a_cost(force: Any) -> None:
    lost = []
    for roll in (COST, MISS):
        sim = facing("iron_guard")
        force(roll)
        lost.append(hurt(play(armed(sim), "iron_guard", "guard")))
    assert lost[0] == lost[1] > 0


def test_eng01_duck_and_weave_needs_two_attackers_and_a_clean_block(force: Any) -> None:
    sim = facing("duck_and_weave", foes=TWO)
    force(HIT)
    assert struck(play(armed(sim), "duck_and_weave", "guard", target="f2"), "f2") == 1
    shows(sim, "strike", "guard")
    assert struck(play(sim, "duck_and_weave", "guard", target="f2"), "f2") == 0
    force(COST)
    assert struck(play(armed(sim), "duck_and_weave", "guard", target="f2"), "f2") == 0


def test_eng01_brace_throws_back_only_a_heavy_attack_it_stops(force: Any) -> None:
    sim = facing("brace", foes=TWO)
    force(HIT)
    shows(sim, "heavy", "strike")
    done = play(sim, "brace", "guard")
    assert (struck(done), struck(done, "f2")) == (1, 0)
    assert foe(sim).conditions.get("prone") == 1 and not foe(sim, 1).conditions
    sim = facing("brace")
    force(COST)
    assert struck(play(armed(sim, "heavy"), "brace", "guard")) == 0 and not foe(sim).conditions


def test_eng01_cover_holds_next_turn_for_a_calm_move_only(force: Any) -> None:
    def next_turn(**how: Any) -> int:
        sim = facing("take_cover", "mending_tide", foes=(BEAST,))
        wound(sim, 30)
        force(MISS)
        play(armed(sim), "take_cover", "guard")
        if how.get("how") == "item":
            sim.emit("item_changed", {"item": RATIONS, "quantity": 1, "reason": "test"})
        lost = hurt(play(armed(sim), **how))
        assert hurt(play(armed(sim), how="study", target="f1")) > 0  # Never the turn after that.
        return lost

    assert next_turn(how="item", item=RATIONS) == 0
    assert next_turn(how="study", target="f1") == 0
    assert next_turn(skill="mending_tide", how="cast") == 0
    assert next_turn(how="attack") > 0


def test_eng01_turn_the_blade_leaves_an_attacker_only_a_block(force: Any) -> None:
    sim = facing("turn_the_blade", foes=TWO)
    force(HIT)
    play(armed(sim), "turn_the_blade", "guard", target="f2")
    assert foe(sim, 1).intent == "guard"
    sim = facing("turn_the_blade")
    force(COST)
    play(armed(sim), "turn_the_blade", "guard", target="f1")
    assert foe(sim).intent != "guard"


def test_eng01_spell_parry_gives_mana_only_for_magic_foes(force: Any) -> None:
    def gained(*affinities: str | None) -> int:
        sim = facing("x_spellblade_spell_parry", foes=tuple({**BRUTE, "affinity": a} for a in affinities))
        sim.state.mana_spent = sim.state.max_mana - 5
        force(HIT)
        done = play(armed(sim), "x_spellblade_spell_parry", "guard")
        return sum(p["mana"] for t, p in done["events"] if t == "pools_restored" and "Parry" in p["reason"])

    assert [gained(None), gained("flame", None), gained("flame", "flame", "storm")] == [0, 8, 16]


# Moves ------------------------------------------------------------------------------------------------------


def test_eng01_light_foot_leaves_the_move_and_ground_trips_the_chaser() -> None:
    def chased(ground: bool, seed: int) -> tuple[int, bool]:
        """The attacks that came, and whether the chaser fell."""
        sim = facing("light_foot", foes=(BEAST, {**BEAST, "threat": "minion"}))
        sim.rng = RngStreams.from_seed(seed)
        the(sim).ground = Ground(id="broken") if ground else None
        turn = fight_turn(sim)
        play(armed(sim), "light_foot", "flee", target="f1")
        assert fight_turn(sim) == turn and marks(sim) == {"chases you": 1}
        shows(sim, "strike", "guard")
        came = hurt(play(sim, how="study", target="f2"))
        assert not foe(sim, 1).conditions
        return came, foe(sim).conditions.get("prone") == 1

    plain, broken = ([chased(ground, n) for n in range(8)] for ground in (False, True))
    assert {came > 0 for came, _ in plain} == {True, False} and not any(fell for _, fell in plain)
    assert {(came > 0, fell) for came, fell in broken} == {(True, False), (False, True)}


def fight_turn(sim: Simulation) -> int:
    return the(sim).exchange


def test_eng01_disengage_adds_nothing_and_a_failed_run_costs_no_hp(force: Any) -> None:
    sim = facing("disengage", "bound_away")
    force(MISS)
    assert hurt(play(armed(sim), "disengage", "flee")) == 0
    assert hurt(play(armed(sim), "bound_away", "flee")) > 0
    force(COST)
    play(armed(sim), "disengage", "flee")
    assert sim.state.fight is None


def test_eng01_the_line_goes_up_trips_and_swings_away_once_each(force: Any) -> None:
    sim = facing("grapple_line", foes=TWO)
    assert "choice" in no(sim, "fight_move", move="flee", stat="agility", skill="grapple_line", choice="away")
    assert hurt(play(armed(sim), "grapple_line", "flee", choice="up")) == 0
    force(HIT)
    play(armed(sim), "grapple_line", "flee", choice="trip f2")
    assert foe(sim, 1).conditions.get("prone") == 1
    for used in ("up", "trip f1"):
        ask = {"move": "flee", "stat": "agility", "skill": "grapple_line", "choice": used}
        assert "choice" in no(sim, "fight_move", **ask)
    force(MISS)
    play(armed(sim), "grapple_line", "flee", choice="away")
    assert sim.state.fight is None


def test_eng01_a_missed_trip_is_used_up_too(force: Any) -> None:
    sim = facing("grapple_line")
    force(MISS)
    play(armed(sim), "grapple_line", "flee", choice="trip f1")
    assert not foe(sim).conditions
    play(armed(sim), "grapple_line", "flee", choice="up")
    said = no(sim, "fight_move", move="flee", stat="agility", skill="grapple_line", choice="up")
    assert "foe on the ground" in said


# Attacks ----------------------------------------------------------------------------------------------------


def loot(done: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for t, p in done["events"] if t == "loot_granted"]


def test_eng09_steal_takes_a_foes_loot_once_and_its_fall_leaves_none(force: Any) -> None:
    sim = facing("x_cutpurse_lift", foes=(STANDARD, STANDARD))
    assert "loot" not in card(sim, move="attack", skill="x_cutpurse_lift", target="f1").replace("'s loot", "")
    force(MISS)
    assert not loot(play(armed(sim), "x_cutpurse_lift"))
    sim = facing("x_cutpurse_lift", foes=(STANDARD, STANDARD))
    force(HIT)
    done = play(armed(sim, "guard"), "x_cutpurse_lift")
    assert len(loot(done)) > 0 and struck(done) == 0
    assert "takes from" in done["result"]["summary"] and marks(sim) == {"robbed": 1}
    foe(sim).hits_left = foe(sim, 1).hits_left = 1
    play(armed(sim))
    ended = play(armed(sim), target="f2")
    assert sim.state.fight is None
    assert len(loot(ended)) == len(loot(done))  # Only the other one's.


def test_eng01_a_pressure_point_stops_one_later_attack(force: Any) -> None:
    sim = facing("x_fistsworn_pressure_point", foes=(BEAST, BEAST))
    force(HIT)
    play(armed(sim), "x_fistsworn_pressure_point")
    assert marks(sim) == {"pressure point": 1}
    shows(sim, "guard", "strike")
    assert "nothing to stop" in no(sim, "fight_move", move="study", stat="intellect", target="f1",
                                   choice="press f1")  # fmt: skip
    shows(sim, "heavy", "guard")
    assert "does not happen" in card(sim, move="attack", target="f1", choice="press f1")
    assert hurt(play(sim, how="study", target="f1", choice="press f1")) == 0
    assert not marks(sim)
    assert "nothing to choose" in no(
        sim, "fight_move", move="study", stat="intellect", target="f1", choice="press f1"
    )


def test_eng01_weapon_master_counts_other_attack_skills_that_hit(force: Any) -> None:
    sim = facing("x_sellsword_weapon_master", "heavy_cut", "x_wayfinder_first_shot", "brace", hits=30)
    force(HIT)

    def master() -> int:
        return struck(play(armed(sim), "x_sellsword_weapon_master"))

    assert master() == 1
    play(armed(sim), "x_wayfinder_first_shot")
    play(armed(sim), "x_wayfinder_first_shot")  # The same one counts once.
    play(armed(sim))
    assert any("1 more hit ready" in tag for tag in own.chips(sim.state, DATA))
    assert [master(), master()] == [2, 1]
    force(MISS)
    play(armed(sim), "heavy_cut")
    force(HIT)
    assert master() == 1


def test_eng01_edgecast_carries_a_bolts_condition_for_its_price(force: Any) -> None:
    sim = facing("x_spellblade_edgecast")
    assert "no Bolt" in no(sim, "fight_move", move="attack", stat="vigor", target="f1",
                           skill="x_spellblade_edgecast")  # fmt: skip
    sim = facing("x_spellblade_edgecast", "spark_bolt", "rime_dart", "cinder_shot")
    ask = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "x_spellblade_edgecast"}
    assert "costs you" in card(sim, **ask, choice="icicle")
    force(HIT)
    mana = sim.state.mana
    done = play(armed(sim, "guard"), "x_spellblade_edgecast", choice="icicle")
    assert struck(done) == 1 and foe(sim).conditions
    assert sim.state.mana < mana
    force(MISS)
    sim = facing("x_spellblade_edgecast", "rime_dart")
    play(armed(sim), "x_spellblade_edgecast", choice="icicle")
    assert not foe(sim).conditions and sim.state.mana < mana  # It is paid for all the same.
    sim.state.mana_spent = sim.state.max_mana
    assert "no Bolt" in no(sim, "fight_move", **ask)


def test_eng01_first_shot_gives_a_move_only_when_the_foe_falls(force: Any) -> None:
    sim = facing("x_wayfinder_first_shot", foes=TWO, hits=1)
    force(HIT)
    turn = fight_turn(sim)
    assert hurt(play(armed(sim), "x_wayfinder_first_shot")) == 0
    assert fight_turn(sim) == turn
    play(sim, target="f2")
    assert fight_turn(sim) == turn + 1
    play(armed(sim), "x_wayfinder_first_shot", target="f2")
    assert fight_turn(sim) == turn + 2


# Without an affinity ----------------------------------------------------------------------------------------


def test_eng01_quick_fix_gives_back_the_last_item_once_a_rest(force: Any) -> None:
    sim = facing("x_hearthwright_quick_fix")
    sim.emit("item_changed", {"item": RATIONS, "quantity": 1, "reason": "test"})
    ask = {"move": "guard", "stat": "vigor", "skill": "x_hearthwright_quick_fix", "choice": "item"}
    assert "choice" in no(sim, "fight_move", **ask)
    held = sim.state.inventory[RATIONS]
    force(MISS)
    wound(sim, 30)
    play(armed(sim), how="item", item=RATIONS)
    assert sim.state.inventory.get(RATIONS, 0) == held - 1
    play(armed(sim), "x_hearthwright_quick_fix", "guard", choice="item")
    assert sim.state.inventory[RATIONS] == held
    play(armed(sim), how="item", item=RATIONS)
    assert "choice" in no(sim, "fight_move", **ask)


def test_eng01_patched_armour_softens_the_next_harm_and_no_more(force: Any) -> None:
    sim = facing("x_hearthwright_quick_fix", foes=(BEAST,))
    force(HIT)
    play(armed(sim), "x_hearthwright_quick_fix", "guard", choice="armour")
    force(MISS)
    less, plain = (hurt(play(armed(sim), how="study", target="f1")) for _ in range(2))
    assert less == plain * 60 // 100


def test_eng01_rally_cry_heals_more_for_each_foe_after_the_first(force: Any) -> None:
    def heals(foes: Any, roll: Any) -> int:
        sim = facing("x_marshal_rally_cry", foes=foes)
        wound(sim, 80)
        force(roll)
        return healed(play(armed(sim), "x_marshal_rally_cry", "cast"))

    sim = facing()
    assert heals(THREE, HIT) == part(sim, 10) + part(sim, 8)
    assert heals((BRUTE,), HIT) == part(sim, 10)
    assert heals(THREE, MISS) == 0


def test_eng01_a_taunted_foe_attacks_hard_next_turn_and_the_move_stays(force: Any) -> None:
    sim = facing("x_warden_taunt", "brace", foes=(BEAST, BEAST))
    force(HIT)
    turn = fight_turn(sim)
    play(armed(sim, "guard"), "x_warden_taunt", "cast", target="f1")
    assert fight_turn(sim) == turn and marks(sim) == {"heavy attack next turn": 1}
    play(sim, how="study", target="f2")
    assert foe(sim).intent == "heavy"
    play(sim, "brace", "guard")
    assert foe(sim).conditions.get("prone") == 1
    sim = facing("x_warden_taunt")
    force(COST)
    play(armed(sim, "guard"), "x_warden_taunt", "cast", target="f1")
    assert not marks(sim)

"""The Common skills of Stone, Iron, Growth and Beast that were copies (MF16.S7b, D-251;
docs/specs/varied-skills/s7.md): one test or two for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.own import iron
from pantheon.engine.own import varied_s7 as rules
from pantheon.engine.state import Ground
from pantheon.engine.timeline import Simulation
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, PLAIN, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, HOUND, damage, force
from tests.engine.test_own import MISS as FAILURE
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ELITE = ({**BRUTE, "threat": "elite"},)


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[n])


def ground(sim: Simulation, kind: str) -> None:
    up = Ground(id=kind, since=the(sim).exchange)
    sim.emit("ground_changed", {"ground": up.model_dump(), "tag": "set by the test"})


def rested(sim: Simulation) -> int:
    return int(next(p["mana_regen"] for t, p in reversed(sim.events) if t == "exchange_ended"))


def shell(sim: Simulation) -> int:
    up = the(sim).shell
    return up.hp if up is not None else 0


def hurt(sim: Simulation, to: int) -> None:
    sim.state.wounds = sim.state.max_hp - to


# Stone ------------------------------------------------------------------------------------------------------


def test_eng01_the_layer_of_stone_halves_one_heavy_attack_whatever_you_do(force: Any) -> None:
    sim = facing("granite_hide", hits=9)
    force(HIT)
    (foe,) = shows(sim, "heavy")
    play(sim, "granite_hide", "guard")
    force(COST)  # An attack that doesn't stop the foe's.
    shows(sim, "strike")
    assert blow(sim, foe) == PLAIN
    play(sim)  # A plain attack leaves it whole.
    shows(sim, "heavy")
    assert blow(sim, foe) == BIG // 2
    play(sim)
    shows(sim, "heavy")
    assert blow(sim, foe) == BIG


def test_eng01_anchored_makes_what_helps_last_a_turn_longer_once(force: Any) -> None:
    sim = facing("rooted", "dig_in")
    force(HIT)
    play(armed(sim), "dig_in", "guard")

    def left() -> list[int]:
        return [e.left for e in the(sim).self_effects if e.effect == "own_dig_in"]

    was = left()
    assert was
    play(armed(sim), "rooted", "guard")
    assert left() == was  # A turn has passed, and one was added.
    play(armed(sim), "rooted", "guard")
    assert left() == [n - 1 for n in was if n > 1]


def test_eng01_the_wall_falls_to_a_step_out_and_not_to_a_bolt(force: Any) -> None:
    sim = facing("x_warden_bulwark", "y_pebble_shot")
    force(COST)
    play(armed(sim), "x_warden_bulwark", "guard")
    up = own.defence_bonus(sim.state, DATA)
    play(armed(sim), "y_pebble_shot")
    assert own.defence_bonus(sim.state, DATA) == up > 0
    play(armed(sim))
    assert own.defence_bonus(sim.state, DATA) == 0


def test_eng01_a_pebble_brings_the_loose_stones_and_levels_the_ground(force: Any) -> None:
    sim = facing("y_pebble_shot", foes=THREE)
    force(HIT)
    done = play(armed(sim), "y_pebble_shot")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 0]
    ground(sim, "broken")
    done = play(armed(sim), "y_pebble_shot")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 1]
    assert the(sim).ground is None


def test_eng01_bad_ground_helps_the_sure_of_foot(force: Any) -> None:
    sim = facing("y_sure_footing")
    (foe,) = shows(sim, "strike")
    play(sim, "y_sure_footing", "flee")
    assert the(sim).standing and blow(sim, foe) == PLAIN
    assert not own.attack_bonuses(sim.state, DATA, "attack") and not own.defence_bonus(sim.state, DATA)
    ground(sim, "icy")
    assert own.attack_bonuses(sim.state, DATA, "attack") == [("Sure Footing", 10)]
    assert own.defence_bonus(sim.state, DATA) == 5


@pytest.mark.parametrize(("foes", "turns"), [((HOUND,), [0, 1, 0, 1, 1]), (ELITE, [0, 1, 1])])
def test_eng01_stone_feet_lose_every_second_turn(force: Any, foes: Any, turns: list[int]) -> None:
    sim = facing("heavy_feet", foes=foes)
    force(HIT)
    play(armed(sim), "heavy_feet")
    force(COST)
    seen = []
    for _ in turns:
        (foe,) = shows(sim, "strike")
        seen.append(blow(sim, foe))
        play(sim, how="guard")
    assert [bool(n) for n in seen] == [n != 0 for n in turns]


def test_eng01_the_rocks_fall_on_who_attacks_in_that_turn(force: Any) -> None:
    for how, lost in (("guard", 2), ("attack", 1)):
        sim = facing("start_a_rockslide", foes=TWO)
        force(COST)
        play(armed(sim), "start_a_rockslide", "guard")
        play(armed(sim), how="guard")
        shows(sim, "strike", "guard")
        done = play(sim, how=how, **({"target": "f2"} if how == "attack" else {}))
        assert struck(done, "f1") == lost
        assert struck(play(armed(sim), how="guard")) == 0


# Iron -------------------------------------------------------------------------------------------------------


def test_eng01_a_blade_off_a_block_is_harder_for_two_attacks(force: Any) -> None:
    sim = facing("tempered_edge", hits=20)
    force(HIT)
    shows(sim, "strike")
    assert struck(play(sim, "tempered_edge")) == 1
    assert struck(play(armed(sim))) == 1
    shows(sim, "guard")
    assert struck(play(sim, "tempered_edge")) == 1
    assert [struck(play(armed(sim))) for _ in range(3)] == [2, 2, 1]


def test_eng01_iron_skin_costs_mana_and_bars_the_way_out(force: Any) -> None:
    sim = facing("iron_skin")
    force(COST)
    play(armed(sim), "iron_skin", "guard")
    had = sim.state.mana  # Less than all of it, so what a turn gives back shows.
    assert "too heavy to run in" in no(armed(sim), "fight_move", move="flee", stat="agility")
    play(armed(sim), how="guard")
    assert own.defence_bonus(sim.state, DATA) == 10 and sim.state.mana == had + rested(sim) - 6
    play(armed(sim), "iron_skin", "guard")
    assert own.defence_bonus(sim.state, DATA) == 0


def test_eng01_iron_skin_ends_when_the_mana_does(force: Any) -> None:
    sim = facing("iron_skin")
    force(COST)
    play(armed(sim), "iron_skin", "guard")
    sim.state.mana_spent = sim.state.max_mana - 2
    play(armed(sim), how="guard")
    assert own.defence_bonus(sim.state, DATA) == 0


def test_eng01_the_hail_goes_wide_or_together(force: Any) -> None:
    sim = facing("iron_hail", foes=THREE)
    force(HIT)
    shows(sim, "strike", "strike", "guard")
    done = play(sim, "iron_hail", choice=rules.WIDE)
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 0]
    done = play(armed(sim), "iron_hail", choice=rules.TOGETHER)
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 0]
    assert "sundered" in the(sim).foes[0].conditions


def test_eng01_rust_needs_two_turns_or_water(force: Any) -> None:
    for wet in (False, True):
        sim = facing("y_rust")
        force(HIT)
        play(armed(sim), "y_rust")
        if wet:
            ground(sim, "wet")
        else:
            assert marks(sim) == {"rusting": 2}
            play(armed(sim))
        play(armed(sim))
        assert marks(sim) == {"rusted through": 1}
        (foe,) = shows(sim, "strike")
        assert blow(sim, foe) == PLAIN * 75 // 100


def test_eng01_a_weapon_that_is_held_is_thrown_and_goes_back(force: Any) -> None:
    sim = facing("ironhand_wrench", foes=TWO)
    force(HIT)
    play(armed(sim), "ironhand_wrench")
    foe = shows(sim, "strike", "strike")[0]
    assert blow(sim, foe) == PLAIN // 2 and marks(sim) == {"you hold its weapon": 3}
    assert "together with an attack" in no(sim, "fight_move", move="guard", stat="vigor", choice=rules.THROW)
    done = play(sim, target="f2", choice=rules.THROW)
    assert struck(done, "f2") == 2 and marks(sim) == {}
    shows(sim, "strike", "strike")
    assert blow(sim, foe) == PLAIN


def test_eng01_a_broken_guard_takes_the_heavy_attack_with_it(force: Any) -> None:
    sim = facing("shear_the_rivets")
    force(HIT)
    shows(sim, "guard")
    play(sim, "shear_the_rivets")
    assert the(sim).foes[0].intent == "strike"


def test_eng01_metal_that_is_pulled_off_adds_to_a_shell(force: Any) -> None:
    sim = facing("drag_by_the_mail", hits=20)
    whole = sim.state.max_hp
    force(HIT)
    shows(sim, "strike")
    play(sim, "drag_by_the_mail")
    first = shell(sim)
    assert first == -(-whole * 4 // 100)
    for _ in range(8):
        shows(sim, "strike")
        play(sim, "drag_by_the_mail")
    assert shell(sim) == -(-whole * 24 // 100)


@pytest.mark.parametrize("choice", [iron.KEEP, iron.LET_GO])
def test_eng01_a_magnet_that_is_let_go_throws_them_further(force: Any, choice: str) -> None:
    sim = facing("push_away", foes=TWO)
    for foe in the(sim).foes:
        foe.own[iron.MAGNET] = 1
    play(armed(sim), "push_away", "guard", choice=choice)
    foe = shows(sim, "heavy", "heavy")[0]
    kept = choice == iron.KEEP
    assert blow(sim, foe) == (BIG if kept else 0)
    assert marks(sim) == ({"magnetised": 1} if kept else {"thrown far back": 1})
    play(armed(sim), how="guard")
    shows(sim, "heavy", "heavy")
    assert blow(sim, foe) == BIG


# Growth -----------------------------------------------------------------------------------------------------


def test_eng01_thorns_sprout_with_the_next_growth_attack(force: Any) -> None:
    sim = facing("thorn_spray", "strangle", foes=THREE)
    force(HIT)
    play(armed(sim), "thorn_spray")
    assert [bool(marks(sim, n)) for n in range(3)] == [True, True, False]
    done = play(armed(sim), "strangle", target="f3")
    sprouted = [p["foe"] for t, p in done["events"] if t == "foe_hit" and p.get("tag") == "the thorns"]
    assert sprouted == ["f1", "f2"]
    assert not marks(sim)


def test_eng01_thorns_hold_with_any_other_growth_skill(force: Any) -> None:
    sim = facing("thorn_spray", "barkskin", foes=TWO)
    force(HIT)
    play(armed(sim), "thorn_spray")
    force(FAILURE)
    done = play(armed(sim), "barkskin", "guard")
    assert not damage(done["events"]) and not marks(sim)
    assert damage(play(armed(sim), how="guard")["events"])


def test_eng01_bark_thickens_until_an_attack_costs_hp(force: Any) -> None:
    sim = facing("barkskin")
    force(HIT)
    grown = []
    for skill in ("barkskin", None, None, None):
        play(armed(sim), skill, "guard")
        grown.append(own.defence_bonus(sim.state, DATA))
    assert grown == [8, 12, 16, 16]
    force(FAILURE)
    shows(sim, "heavy")
    assert damage(play(sim, how="guard")["events"])
    assert own.defence_bonus(sim.state, DATA) == 4


def test_eng01_thorns_nobody_ran_into_sharpen_the_next_hit(force: Any) -> None:
    sim = facing("thornbark_guard")
    force(HIT)
    shows(sim, "guard")
    play(sim, "thornbark_guard", "guard")
    assert [struck(play(armed(sim))) for _ in range(2)] == [2, 1]
    play(armed(sim), "thornbark_guard", "guard")  # Attacked: the thorns did their work.
    assert struck(play(armed(sim))) == 1


@pytest.mark.parametrize("choice", [rules.STAY, rules.RUN])
def test_eng01_nobody_gets_through_the_thicket(force: Any, choice: str) -> None:
    sim = facing("through_the_thicket", foes=TWO)
    force(FAILURE)
    shows(sim, "heavy", "heavy")
    done = play(sim, "through_the_thicket", "flee", choice=choice)
    assert not damage(done["events"]) and len(the(sim).standing) == 2
    up = the(sim).ground
    assert up is not None and up.id == "overgrown"


def test_eng01_the_thicket_holds_an_elite_only_once(force: Any) -> None:
    sim = facing("through_the_thicket", foes=(*ELITE, HOUND), hits=9)
    force(FAILURE)
    held = []
    for turn in range(6):
        shows(sim, "guard", "guard")
        play(sim, "through_the_thicket", "flee", choice=rules.STAY) if not turn else play(sim)
        held.append([bool(foe.conditions.get("held")) for foe in the(sim).foes])
    assert [turn for turn, (elite, _) in enumerate(held) if elite] == [2]
    assert [turn for turn, (_, other) in enumerate(held) if other] == [2, 5]


def test_eng01_the_thicket_lets_a_runner_out(force: Any) -> None:
    sim = facing("through_the_thicket", foes=TWO)
    force(HIT)
    play(armed(sim), "through_the_thicket", "flee", choice=rules.RUN)
    assert sim.state.fight is None


def test_eng01_bark_taken_back_in_heals_what_it_had_left(force: Any) -> None:
    sim = facing("new_bark")
    force(HIT)
    play(armed(sim), "new_bark", "guard")
    left = shell(sim)
    hurt(sim, 10)
    play(armed(sim), "new_bark", "guard")
    assert left and shell(sim) == 0 and sim.state.hp == 10 + left


# Beast ------------------------------------------------------------------------------------------------------


def test_eng01_poison_lasts_longer_in_a_foe_that_attacks(force: Any) -> None:
    left = []
    for intent in ("strike", "guard"):
        sim = facing("viper_spit")
        force(HIT)
        play(armed(sim), "viper_spit")
        shows(sim, intent)
        play(sim, how="guard")
        left.append(the(sim).foes[0].conditions["poisoned"])
    assert left[0] == left[1] + 1


def test_eng01_weak_attacks_do_not_get_through_a_thick_hide(force: Any) -> None:
    sim = facing("thick_hide", foes=({**BRUTE, "threat": "minion"}, BRUTE))
    force(COST)
    play(armed(sim), "thick_hide", "guard")
    small, plain = shows(sim, "strike", "strike")
    assert blow(sim, small) == 0 and blow(sim, plain) == PLAIN
    plain.threat = "standard"
    assert blow(sim, plain) > 0
    plain.conditions["disarmed"] = 2  # Half as strong, and no more than a small foe's.
    assert blow(sim, plain) == 0


def test_eng01_the_hide_splits_at_a_heavy_attack_you_do_not_block(force: Any) -> None:
    sim = facing("thick_hide")
    force(COST)
    shows(sim, "heavy")
    assert damage(play(sim, "thick_hide", "guard")["events"])
    assert "Thick Hide" in " ".join(own.chips(sim.state, DATA))
    shows(sim, "heavy")
    assert damage(play(sim)["events"])
    assert "Thick Hide" not in " ".join(own.chips(sim.state, DATA))


def test_eng01_the_wolf_bites_on_its_way_out(force: Any) -> None:
    sim = facing("running_wolf", foes=TWO)
    done = play(armed(sim), "running_wolf", "flee", choice="bite f2")
    assert (struck(done, "f1"), struck(done, "f2")) == (0, 1) and sim.state.fight is None


def test_eng01_a_last_bite_wins_but_never_over_an_elite(force: Any) -> None:
    for foes, won in (((HOUND,), True), (ELITE, False)):
        sim = facing("running_wolf", foes=foes, hits=1)
        done = play(armed(sim), "running_wolf", "flee")
        ended = [p for t, p in done["events"] if t == "fight_ended"]
        assert sim.state.fight is None and (ended[0]["result"] != "fled") is won


def test_eng01_wounds_are_licked_once_each(force: Any) -> None:
    sim = facing("lick_the_wound", hits=20)
    call = {"move": "cast", "stat": "vigor", "skill": "lick_the_wound"}
    assert "no attack has cost you HP" in no(armed(sim), "fight_move", **call)
    force(FAILURE)
    for _ in range(2):
        shows(sim, "strike")
        play(sim, how="guard")
    hurt(sim, 10)
    force(HIT)
    shows(sim, "guard")
    play(sim, "lick_the_wound", "cast")
    assert sim.state.hp == 10 + -(-sim.state.max_hp * 20 // 100)
    sim.state.cooldowns.clear()
    assert "no attack has cost you HP" in no(armed(sim), "fight_move", **call)


def test_eng01_each_part_changes_once_a_fight(force: Any) -> None:
    sim = facing("x_skinchanger_half_change", foes=TWO, hits=20)
    force(HIT)
    skill = "x_skinchanger_half_change"
    assert struck(play(armed(sim), skill, choice="claws")) == 2
    assert "claws" not in own.asks(sim.state, DATA, DATA_SKILLS[skill], "f1")
    play(armed(sim), skill, choice="jaws")
    assert "sundered" in the(sim).foes[0].conditions
    shows(sim, "strike", "heavy")
    done = play(sim, skill, choice="legs")
    whole = damage(done["events"])
    shows(sim, "strike", "heavy")
    assert 0 < whole < damage(play(sim)["events"])
    hurt(sim, sim.state.max_hp)
    play(armed(sim), skill, choice="nose")
    assert all(len(f.intent_queue) >= 1 for f in the(sim).standing)
    assert "has changed once" in no(
        armed(sim), "fight_move", move="attack", stat="vigor", skill=skill, target="f1"
    )


def test_eng01_a_scent_is_ready_again_when_a_foe_falls(force: Any) -> None:
    sim = facing("blood_scent", foes=TWO, hits=1)
    the(sim).foes[1].hits_left = 1
    force(HIT)
    play(armed(sim), "blood_scent", "flee")
    done = play(armed(sim))
    assert struck(done) >= 1 and len(the(sim).standing) == 1
    assert own.ready(sim.state, DATA, DATA_SKILLS["blood_scent"])
    play(armed(sim), target="f2")
    assert sim.state.fight is None


def test_eng01_a_scent_makes_attacks_on_a_hurt_foe_surer(force: Any) -> None:
    sim = facing("blood_scent", foes=TWO)
    the(sim).foes[1].hp -= 1
    aims = [own.Check("attack", None, f, None) for f in ("f1", "f2")]
    assert not any(own.check_bonuses(sim.state, DATA, c) for c in aims)
    play(armed(sim), "blood_scent", "flee")
    assert [own.check_bonuses(sim.state, DATA, c) for c in aims] == [[], [("Blood Scent", 20)]]


def test_eng01_the_hunt_goes_on_to_another_foe(force: Any) -> None:
    sim = facing("run_it_down", foes=THREE, hits=1)
    force(HIT)
    play(armed(sim), "run_it_down")
    assert sum("bleeding" in f.conditions for f in the(sim).standing) == 1


# Cards ------------------------------------------------------------------------------------------------------


def test_eng01_the_choice_is_on_the_card(force: Any) -> None:
    sim = facing("iron_hail", foes=THREE)
    text = card(armed(sim), move="attack", skill="iron_hail", target="f1", choice=rules.TOGETHER)
    assert "can't block for 3 turns" in text


DATA_SKILLS = {s.id: s for s in DATA.skills_on(True)}

"""The rarer weapon moves that were copies (MF16.S14b, D-251; docs/specs/varied-skills/s14.md): one test or
more for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import varied_s14 as rules
from pantheon.engine.own.parts import can_stop, note
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.engine.traits import skill_cost, skill_data
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_hooks import MISS as FAILURE
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import PLAIN, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, HOUND, damage, force
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

TRIUMPH = Outcome.TRIUMPH
STANDARD = {**HOUND, "threat": "standard"}
MIXED = (STANDARD, BRUTE)  # The first is no elite.


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[n])


def chips(sim: Simulation) -> str:
    return " ".join(own.chips(sim.state, DATA))


def soon(sim: Simulation, n: int = 0) -> Foe:
    """The foe, stopped a turn ago: nothing may stop it now."""
    foe = the(sim).foes[n]
    note(sim, "stopped", the(sim).exchange - 1, foe)
    return foe


def hits(sim: Simulation, *left: int) -> None:
    for foe, n in zip(the(sim).foes, left, strict=False):
        foe.hits_left = n


def coming(sim: Simulation) -> list[int]:
    return [blow(sim, f) for f in the(sim).standing]


def refused(sim: Simulation, move: str = "attack", **more: Any) -> str:
    sim.state.cooldowns.clear()
    return no(sim, "fight_move", move=move, stat="vigor", **more)


def came(done: dict[str, Any]) -> int:
    """What the foes' attacks took from the character."""
    return damage(done["events"])


def price(sim: Simulation, skill: str) -> int:
    known = skill_data(sim.state, DATA, skill)
    assert known is not None
    cost = skill_cost(sim.state, DATA, known)
    return cost.amount if hasattr(cost, "amount") else int(cost)


# Shared: how many hits the skill itself does ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "clean"),
    [
        ("twin_shafts", 1),
        ("maul", 1),
        ("t2_cutpurse_low_blow", 1),
        ("t2_reaver_gut_hook", 1),
        ("t2_wayfinder_arrowrain", 1),
        ("flurry", 2),
        ("hew", 2),
        ("t2_fistsworn_hollow_strike", 3),
    ],
)
def test_eng01_a_strike_does_the_hits_its_own_rule_says(force: Any, skill: str, clean: int) -> None:
    for roll, lost in ((HIT, clean), (TRIUMPH, clean + 1), (COST, 1), (FAILURE, 0)):
        if skill == "t2_cutpurse_low_blow" and roll is not HIT:
            continue  # It never rolls.
        sim = facing(skill)
        force(roll)
        assert struck(play(armed(sim), skill)) == lost


# Attacks ----------------------------------------------------------------------------------------------------


def test_eng01_a_shoved_foe_stops_the_one_it_falls_against(force: Any) -> None:
    sim = facing("shoulder_in", foes=THREE)
    force(HIT)
    shows(sim, "guard", "strike", "heavy")
    done = play(sim, "shoulder_in")
    assert struck(done) == 2
    assert not can_stop(sim, the(sim).foes[2]) and can_stop(sim, the(sim).foes[1])  # The heavier attack.
    sim = facing("shoulder_in", foes=THREE)
    shows(sim, "guard", "strike", "heavy")
    play(sim, "shoulder_in", also=["f2"])
    assert not can_stop(sim, the(sim).foes[1]) and can_stop(sim, the(sim).foes[2])


def test_eng01_a_foe_that_was_shoved_into_loses_its_attack_for_one_turn(force: Any) -> None:
    sim = facing("shoulder_in", foes=TWO)
    force(HIT)
    assert came(play(armed(sim), "shoulder_in")) == 0
    assert came(play(armed(sim))) > 0  # Only that turn.
    sim = facing("shoulder_in", foes=TWO)
    soon(sim, 1)
    done = play(armed(sim), "shoulder_in")
    assert came(done) > 0 and "can't be stopped again" in done["result"]["summary"]


def test_eng01_a_shove_with_nobody_behind_opens_the_foes_guard(force: Any) -> None:
    sim = facing("shoulder_in")
    force(HIT)
    play(armed(sim), "shoulder_in")
    shows(sim, "guard")
    assert struck(play(sim)) == 1  # A block would take a plain hit.
    shows(sim, "guard")
    assert struck(play(sim)) == 0


def test_eng01_a_lame_foe_falls_after_its_heavy_attack(force: Any) -> None:
    sim = facing("hamstring", hits=30)
    force(HIT)
    play(armed(sim), "hamstring")
    assert marks(sim) == {"lame": 1}
    force(FAILURE)
    assert came(play(armed(sim, "heavy"))) > 0  # The attack itself still lands.
    shows(sim, "guard")
    force(HIT)
    assert struck(play(sim)) == 1  # It lies there: no block.
    force(FAILURE)
    play(armed(sim, "strike"), how="attack")
    shows(sim, "strike")
    assert blow(sim, the(sim).foes[0]) == PLAIN


@pytest.mark.parametrize(("foe", "falls"), [(BRUTE, 2), (STANDARD, 3)])
def test_eng01_an_elite_falls_twice_at_most(force: Any, foe: dict[str, Any], falls: int) -> None:
    sim = facing("hamstring", foes=(foe,), hits=40)
    force(HIT)
    play(armed(sim), "hamstring")
    force(FAILURE)
    fell = 0
    for _ in range(3):
        sim.state.wounds = 0
        play(armed(sim, "heavy"))
        fell += blow(armed(sim), the(sim).foes[0]) == 0
        for _ in range(5):
            sim.state.wounds = 0
            play(armed(sim), how="guard")
    assert fell == falls


def test_eng01_each_hew_goes_deeper_into_the_same_foe(force: Any) -> None:
    sim = facing("hew", foes=TWO, hits=40)
    force(HIT)
    lost = []
    for _ in range(4):
        lost.append(struck(play(armed(sim), "hew")))
        play(armed(sim), how="guard")  # What is done in between doesn't matter.
        sim.state.wounds = 0
        sim.state.stamina_spent = 0
    assert lost == [2, 3, 4, 4]
    assert struck(play(armed(sim), "hew", target="f2"), "f2") == 2  # A cut of its own.


def test_eng01_the_second_arrow_goes_with_a_block_or_a_move_only(force: Any) -> None:
    sim = facing("twin_shafts", "tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "twin_shafts")
    assert "an arrow is on the string" in chips(sim)
    assert "only with a block or a Move" in refused(armed(sim), target="f1", choice="shoot f2")
    shows(sim, "strike", "guard")
    assert "is blocking" in refused(sim, "guard", choice="shoot f2")
    done = play(armed(sim), how="guard", choice="shoot f2")
    assert struck(done, "f2") == 1 and "The second arrow hits" in done["result"]["summary"]
    assert "nothing to choose" in refused(sim, "guard", choice="shoot f2")
    play(armed(sim), "twin_shafts")
    assert struck(play(armed(sim), "tailwind", "flee", choice="shoot f1")) == 1


def test_eng01_the_second_arrow_waits_three_turns(force: Any) -> None:
    sim = facing("twin_shafts", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "twin_shafts")
    for _ in range(2):
        sim.state.wounds = 0
        play(armed(sim))
    assert "f2" in str(own.orders(sim.state, DATA))
    play(armed(sim))
    assert "shoot" not in str(own.orders(sim.state, DATA))


def test_eng01_a_lunge_is_pulled_back_or_driven_on(force: Any) -> None:
    sim = facing("lunge", foes=THREE, hits=30)
    force(HIT)
    play(armed(sim), "lunge")
    done = play(sim, "lunge", choice=rules.BACK)
    full = facing("hew", foes=THREE, hits=30)
    plain = play(armed(full), "hew")
    assert struck(done) == 2 and 0 < came(done) <= came(plain) // 2 + 1
    play(armed(sim), how="guard")  # It costs no block.
    play(armed(sim), "lunge")
    done = play(sim, "lunge", choice=rules.ON)
    assert struck(done) == 3
    assert "can't block this turn" in refused(armed(sim), "guard")
    play(armed(sim))
    play(armed(sim), how="guard")


def test_eng01_a_flurry_trades_odds_for_hits(force: Any) -> None:
    odds, lost = [], []
    for choice in (rules.TWO, rules.THREE, rules.FOUR):
        sim = facing("flurry")
        force(HIT)
        row = own.choice_bonus(sim.state, DATA, skill_data(sim.state, DATA, "flurry"), choice)
        odds.append(sum(n for _, n in row))
        lost.append(struck(play(armed(sim), "flurry", choice=choice)))
    assert (odds, lost) == ([0, -15, -35], [2, 3, 4])


def test_eng01_a_flurry_rolls_at_the_odds_it_shows() -> None:
    chance: dict[str, int] = {}
    for choice in (rules.TWO, rules.FOUR):
        sim = facing("flurry")
        args = {"move": "attack", "stat": "vigor", "skill": "flurry", "target": "f1", "choice": choice}
        odds = check_terms(sim.state, DATA, args).odds
        assert odds is not None
        chance[choice] = odds.percent
    assert 25 <= chance[rules.TWO] - chance[rules.FOUR] <= 35  # The odds have a floor.


@pytest.mark.parametrize(("foe", "left", "gives"), [(0, 2, True), (0, 3, False), (1, 1, True), (1, 2, False)])
def test_eng01_a_badly_hurt_foe_gives_up_after_a_last_warning(
    force: Any, foe: int, left: int, gives: bool
) -> None:
    sim = facing("last_warning", foes=MIXED)
    force(HIT)
    hits(sim, *([left, 9] if foe == 0 else [9, left]))
    done = play(armed(sim), "last_warning", target=f"f{foe + 1}")
    assert struck(done, f"f{foe + 1}") == 0
    assert (len(the(sim).standing) == 1) is gives


def test_eng01_a_warned_foe_pays_for_its_next_attack_once(force: Any) -> None:
    sim = facing("last_warning", hits=9)
    force(HIT)
    play(armed(sim), "last_warning")
    assert marks(sim) == {"warned": 1}
    shows(sim, "guard")
    assert struck(play(sim, how="guard")) == 0  # It didn't attack.
    assert struck(play(armed(sim), how="guard")) == 2
    assert struck(play(armed(sim), how="guard")) == 0


def test_eng01_a_mauled_foe_stays_down_while_it_is_attacked(force: Any) -> None:
    sim = facing("maul", foes=MIXED, hits=30)
    force(HIT)
    play(armed(sim), "maul")
    assert marks(sim) == {"pinned under you": 2}
    assert coming(armed(sim)) == [0, PLAIN * 3 // 2]
    force(FAILURE)
    play(sim)  # A miss keeps it there too.
    assert coming(armed(sim)) == [0, PLAIN * 3 // 2]
    play(sim)
    assert coming(armed(sim))[0] > 0 and coming(sim)[1] == PLAIN  # Three turns at most.
    assert not can_stop(sim, the(sim).foes[0])


def test_eng01_a_mauled_foe_gets_up_when_you_do_anything_else(force: Any) -> None:
    sim = facing("maul", foes=MIXED, hits=30)
    force(HIT)
    play(armed(sim), "maul")
    shows(sim, "guard", "strike")
    assert "gets up" in card(sim, move="guard")
    assert "gets up" not in card(sim, move="attack", target="f1")
    assert struck(play(sim)) == 1  # Held down, it can't block.
    before = coming(armed(sim))
    done = play(sim, target="f2")
    assert before[0] == 0 and "gets up" in done["result"]["summary"] and came(done) > 0


def test_eng01_an_elite_is_held_down_for_two_turns_and_not_soon_again(force: Any) -> None:
    sim = facing("maul", hits=30)
    force(HIT)
    play(armed(sim), "maul")
    assert coming(armed(sim)) == [0]
    play(sim)
    assert coming(armed(sim)) == [PLAIN]
    assert "can't be stopped again" in play(sim, "maul")["result"]["summary"]


def test_eng01_a_dent_helps_each_other_attack_skill_once(force: Any) -> None:
    sim = facing("hammer_blow", "hew", "lunge", "flurry", "shoulder_in", hits=60)
    force(HIT)
    play(armed(sim), "hammer_blow")
    lost = [struck(play(armed(sim)))]
    for skill in ("shoulder_in", "shoulder_in", "flurry", "hammer_blow", "t2", "hew"):
        sim.state.stamina_spent = 0
        sim.state.wounds = 0
        if skill == "t2":
            play(armed(sim), "lunge")
            lost.append(struck(play(sim, "lunge", choice=rules.BACK)))
        else:
            lost.append(struck(play(armed(sim), skill)))
    # A plain attack, then: the first and second Shoulder In, Flurry, itself, Lunge, and a fourth skill.
    assert lost == [1, 3, 2, 3, 2, 3, 2]


def test_eng01_another_strike_is_free_the_turn_after_a_pommel_blow(force: Any) -> None:
    sim = facing("t2_sellsword_pommel_blow", "hew", "tailwind", hits=30)
    force(HIT)
    full = price(sim, "hew")
    play(armed(sim), "t2_sellsword_pommel_blow")
    assert (price(sim, "hew"), full) == (0, 16)
    assert price(sim, "t2_sellsword_pommel_blow") > 0 and price(sim, "tailwind") > 0
    spent = sim.state.stamina_spent
    play(armed(sim), "hew")
    assert sim.state.stamina_spent <= spent
    assert price(sim, "hew") == full
    play(armed(sim), "t2_sellsword_pommel_blow")
    play(armed(sim), how="guard")
    assert price(sim, "hew") == full  # Next turn only.


def test_eng01_a_low_blow_never_rolls_and_works_once_on_a_foe(force: Any) -> None:
    sim = facing("t2_cutpurse_low_blow", foes=TWO)
    force(FAILURE)
    shows(sim, "guard", "guard")
    done = play(sim, "t2_cutpurse_low_blow")
    assert struck(done) == 1 and not [e for t, e in done["events"] if t == "check_rolled"]
    assert "won't fall for" in refused(sim, target="f1", skill="t2_cutpurse_low_blow")
    alone = facing("t2_cutpurse_low_blow")
    assert came(play(armed(alone, "heavy"), "t2_cutpurse_low_blow")) == 0


def test_eng01_the_hook_pulls_on_turns_the_foe_is_left_alone(force: Any) -> None:
    sim = facing("t2_reaver_gut_hook", foes=TWO, hits=30)
    force(HIT)
    assert struck(play(armed(sim), "t2_reaver_gut_hook")) == 1
    lost = [
        struck(play(armed(sim), how="guard")),
        struck(play(armed(sim))),
        struck(play(armed(sim), target="f2")),
    ]
    assert lost == [1, 1, 1]  # Pulled, attacked and so not pulled, pulled.
    assert struck(play(armed(sim), how="guard")) == 0


def test_eng01_a_foe_shot_in_the_leg_misses_whoever_moves(force: Any) -> None:
    sim = facing("t2_wayfinder_leg_shot", "tailwind", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "t2_wayfinder_leg_shot")
    shows(sim, "strike", "guard")
    assert "can't keep up" in card(sim, move="flee", skill="tailwind")
    force(FAILURE)
    done = play(sim, "tailwind", "flee")
    assert came(done) == 0 and [e["foe"] for t, e in done["events"] if t == "blow_strayed"] == ["f1"]
    shows(sim, "strike", "guard")
    play(sim)  # The first of two moves.
    assert came(play(sim)) > 0  # Not while the character stands still.


def test_eng01_running_from_lame_foes_needs_no_roll(force: Any) -> None:
    sim = facing("t2_wayfinder_leg_shot", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "t2_wayfinder_leg_shot")
    assert own.sure(sim.state, DATA, "flee", None, None) is None
    play(armed(sim), "t2_wayfinder_leg_shot", target="f2")
    assert own.sure(sim.state, DATA, "flee", None, None) == "Leg Shot"
    force(FAILURE)
    assert play(armed(sim), how="flee")["result"]["fight_over"]


def test_eng01_a_low_sweep_hurts_one_and_a_wide_one_fells_every_open_foe(force: Any) -> None:
    sim = facing("t2_fistsworn_leg_sweep", foes=THREE, hits=9)
    force(HIT)
    done = play(armed(sim), "t2_fistsworn_leg_sweep", choice=rules.LOW)
    assert struck(done) == 2
    assert [f.conditions.get("prone", 0) for f in the(sim).foes] == [1, 0, 0]
    sim = facing("t2_fistsworn_leg_sweep", foes=THREE, hits=9)
    force(TRIUMPH)
    shows(sim, "strike", "guard", "strike")
    done = play(sim, "t2_fistsworn_leg_sweep", choice=rules.WIDE)
    assert not sum(struck(done, f.id) for f in the(sim).foes)
    assert [f.conditions.get("prone", 0) for f in the(sim).foes] == [1, 0, 1]
    assert coming(armed(sim)) == [PLAIN // 2, PLAIN, PLAIN // 2]


def test_eng01_a_groundfall_on_a_fallen_foe_breaks_the_ground(force: Any) -> None:
    sim = facing("t2_warden_hammerfall", hits=30)
    force(HIT)
    assert struck(play(armed(sim), "t2_warden_hammerfall")) == 2 and the(sim).ground is None
    the(sim).foes[0].conditions["prone"] = 2
    assert struck(play(armed(sim), "t2_warden_hammerfall")) == 4
    ground = the(sim).ground
    assert ground is not None and ground.id == "broken"
    the(sim).foes[0].conditions.clear()
    play(armed(sim), how="guard")
    assert the(sim).foes[0].conditions.get("prone")


def test_eng01_a_rain_of_arrows_hits_every_foe_that_is_not_blocking(force: Any) -> None:
    sim = facing("t2_wayfinder_arrowrain", foes=THREE, hits=9)
    force(HIT)
    shows(sim, "strike", "guard", "strike")
    done = play(sim, "t2_wayfinder_arrowrain")
    assert [struck(done, f.id) for f in the(sim).foes] == [1, 0, 1]
    shows(sim, "guard", "strike", "strike")
    force(TRIUMPH)
    done = play(sim, "t2_wayfinder_arrowrain")
    assert [struck(done, f.id) for f in the(sim).foes] == [0, 1, 1]  # Not even a Triumph.


def test_eng01_a_rain_kept_up_is_cheaper_and_more_dangerous(force: Any) -> None:
    sim = facing("t2_wayfinder_arrowrain", foes=THREE, hits=30)
    force(FAILURE)  # A miss is a turn of shooting too.
    assert price(sim, "t2_wayfinder_arrowrain") == 24
    first = came(play(armed(sim), "t2_wayfinder_arrowrain"))
    assert price(sim, "t2_wayfinder_arrowrain") == 12
    shown = card(armed(sim), move="attack", skill="t2_wayfinder_arrowrain", target="f1")
    assert "You keep shooting" in shown
    sim.state.wounds = 0
    assert came(play(armed(sim), "t2_wayfinder_arrowrain")) > first
    sim.state.wounds = 0
    play(armed(sim), how="guard")
    assert price(sim, "t2_wayfinder_arrowrain") == 24


def test_eng01_what_a_foe_does_not_need_of_a_hollow_strike_goes_on(force: Any) -> None:
    sim = facing("t2_fistsworn_hollow_strike", foes=THREE)
    force(HIT)
    hits(sim, 1, 1, 9)
    shows(sim, "strike", "guard", "guard")
    done = play(sim, "t2_fistsworn_hollow_strike")
    assert [struck(done, f"f{n}") for n in (1, 2, 3)] == [1, 1, 1]
    sim = facing("t2_fistsworn_hollow_strike", foes=THREE)
    hits(sim, 1, 1, 9)
    done = play(armed(sim), "t2_fistsworn_hollow_strike", also=["f3"])
    assert [struck(done, f"f{n}") for n in (1, 2, 3)] == [1, 0, 2]


# Blocks -----------------------------------------------------------------------------------------------------


def test_eng01_a_line_held_for_two_turns_makes_one_foe_pay(force: Any) -> None:
    sim = facing("hold_the_line", foes=THREE, hits=9)
    force(HIT)
    shows(sim, "strike", "strike", "guard")
    assert not sum(
        struck(play(sim, "hold_the_line", "guard", choice=rules.SHORT), f.id) for f in the(sim).foes
    )
    shows(sim, "guard", "guard", "guard")
    done = play(sim, how="guard", choice="answer f2")
    assert [struck(done, f"f{n}") for n in (1, 2, 3)] == [0, 2, 0]
    done = play(armed(sim), how="guard")
    assert not struck(done)  # Once.


def test_eng01_a_foe_that_never_attacked_the_line_pays_nothing(force: Any) -> None:
    sim = facing("hold_the_line", foes=THREE, hits=9)
    force(HIT)
    shows(sim, "guard", "strike", "guard")
    play(sim, "hold_the_line", "guard", choice=rules.SHORT)
    shows(sim, "guard", "guard", "guard")
    done = play(sim, how="guard", choice="answer f1")
    assert [struck(done, f"f{n}") for n in (1, 2, 3)] == [0, 2, 0]  # The one that did.


def test_eng01_a_line_held_for_three_turns_makes_each_attacker_pay(force: Any) -> None:
    sim = facing("hold_the_line", foes=THREE, hits=9)
    force(HIT)
    shows(sim, "strike", "guard", "guard")
    play(sim, "hold_the_line", "guard", choice=rules.LONG)
    shows(sim, "guard", "strike", "guard")
    assert not struck(play(sim, how="guard"))
    shows(sim, "guard", "guard", "guard")
    done = play(sim, how="guard")
    assert [struck(done, f"f{n}") for n in (1, 2, 3)] == [1, 1, 0]


def test_eng01_anything_but_a_block_gives_up_the_line(force: Any) -> None:
    sim = facing("hold_the_line", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "hold_the_line", "guard", choice=rules.SHORT)
    assert "This ends Hold the Line" in card(sim, move="attack", target="f2")
    assert "This ends" not in card(sim, move="guard")
    done = play(armed(sim), target="f2")
    assert struck(done) == 0 and struck(done, "f2") == 1
    assert not chips(sim)


def test_eng01_a_shieldwall_halves_attacks_and_makes_yours_small(force: Any) -> None:
    sim = facing("shieldwall", "hew", "shoulder_in", foes=TWO, hits=30)
    force(HIT)
    assert coming(armed(sim)) == [PLAIN, PLAIN]
    play(sim, "shieldwall", "guard")
    for _ in range(2):
        assert coming(armed(sim)) == [PLAIN // 2, PLAIN // 2]
        done = play(sim, "hew")
        assert struck(done) == 1
    assert coming(armed(sim)) == [PLAIN, PLAIN]
    assert struck(play(sim, "hew")) == 4  # The cut is still there.


def test_eng01_a_move_ends_a_shieldwall(force: Any) -> None:
    sim = facing("shieldwall", "tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "shieldwall", "guard")
    assert "This ends Shieldwall" in card(armed(sim), move="flee", skill="tailwind")
    play(sim, "tailwind", "flee")
    assert coming(armed(sim)) == [PLAIN, PLAIN]


def test_eng01_one_who_did_not_attack_is_already_a_stone(force: Any) -> None:
    sim = facing("unmoving", foes=THREE, hits=30)
    force(FAILURE)
    shown = card(armed(sim, "heavy"), move="guard", skill="unmoving")
    assert "No attack costs you HP this turn" in shown
    assert came(play(sim, "unmoving", "guard")) == 0  # The first turn counts.
    play(armed(sim))
    sim.state.wounds = 0
    assert "only a block" in card(armed(sim), move="guard", skill="unmoving")
    assert came(play(armed(sim), "unmoving", "guard")) > 0  # An attack last turn, and a failed roll.
    sim.state.wounds = 0
    assert came(play(armed(sim), "unmoving", "guard")) == 0


def test_eng01_feet_stay_set_while_one_foe_is_faced(force: Any) -> None:
    sim = facing("t2_warden_dig_in", foes=THREE, hits=2)
    force(HIT)
    play(armed(sim), "t2_warden_dig_in", "guard")
    assert coming(armed(sim)) == [PLAIN - 5] * 3
    play(sim)
    assert "turned to Brute" in chips(sim)
    assert "This ends Set Your Feet" in card(armed(sim), move="attack", target="f2")
    play(armed(sim))  # It falls, and the character can turn.
    assert len(the(sim).standing) == 2
    play(armed(sim), target="f2")
    assert coming(armed(sim)) == [PLAIN - 5] * 2
    sim.state.wounds = 0
    play(armed(sim), target="f3")
    assert coming(armed(sim))[0] == PLAIN


def test_eng01_a_move_takes_the_feet_from_where_they_were_set(force: Any) -> None:
    sim = facing("t2_warden_dig_in", "tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "t2_warden_dig_in", "guard")
    assert coming(armed(sim)) == [PLAIN - 5] * 2
    play(sim, "tailwind", "flee")
    assert coming(armed(sim)) == [PLAIN, PLAIN]


@pytest.mark.parametrize(("foes", "count"), [((BRUTE,), 1), (TWO, 2), ((*THREE, HOUND), 3)])
def test_eng01_a_horse_stance_lives_off_the_attacks_on_it(
    force: Any, foes: tuple[dict[str, Any], ...], count: int
) -> None:
    sim = facing("t2_fistsworn_rooted_stance", foes=foes, hits=30)
    force(HIT)
    sim.state.stamina_spent = sim.state.max_stamina - 20
    back = -(-sim.state.max_stamina // 10)
    done = play(armed(sim), "t2_fistsworn_rooted_stance", "guard")
    gave = [e["stamina"] for t, e in done["events"] if t == "pools_restored"]
    assert gave == [back * count]
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN - 10
    assert [
        e["stamina"] for t, e in play(sim, how="guard")["events"] if t == "pools_restored"
    ]  # The next turn too.
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN


def test_eng01_the_unbroken_stay_up_and_hit_harder_for_it(force: Any) -> None:
    sim = facing("t2_sellsword_unbroken", foes=TWO, hits=30)
    force(FAILURE)
    play(armed(sim), "t2_sellsword_unbroken", "guard")
    for _ in range(2):
        sim.state.wounds = sim.state.max_hp - 1
        play(armed(sim, "heavy"))
        assert sim.state.hp == 1
    assert "your next hit does 2 more" in chips(sim)
    shows(sim, "strike", "guard")
    force(HIT)
    assert struck(play(sim)) == 3
    assert "your next hit" not in chips(sim)
    force(FAILURE)
    play(armed(sim, "heavy"))
    assert sim.state.hp == 0  # Three turns, and no more.


def test_eng01_nothing_heals_the_unbroken(force: Any) -> None:
    sim = facing("t2_sellsword_unbroken", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "t2_sellsword_unbroken", "guard")
    assert sim.state.healing_barred
    for _ in range(2):
        sim.state.wounds = 0
        play(armed(sim), how="guard")
    assert not sim.state.healing_barred

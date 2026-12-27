"""The Common skills of Life, Death, Blood, Light and Spirit that were copies (MF16.S8b, D-251;
docs/specs/varied-skills/s8.md): one test or two for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import varied_s8 as rules
from pantheon.engine.own.parts import Check
from pantheon.engine.state import WALLED, Foe
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_hooks import COST, HIT, MISS
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, STANDARD, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, damage, force
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def wound(sim: Simulation, percent: int) -> None:
    """The character is missing this much of their full HP."""
    sim.state.wounds = sim.state.max_hp * percent // 100


def healed(done: dict[str, Any]) -> int:
    return sum(p["amount"] for t, p in done["events"] if t == "effect_applied" and p["kind"] == "heal")


def part(sim: Simulation, percent: int) -> int:
    """A percent of full HP, rounded up as every heal is."""
    return -(-sim.state.max_hp * percent // 100)


def first(sim: Simulation) -> Foe:
    return the(sim).foes[0]


def surer(sim: Simulation, move: str, foe: str = "f1") -> int:
    """What the rules in play add to a roll of this kind, in chances of 100."""
    return sum(n for _, n in own.check_bonuses(sim.state, DATA, Check(move, None, foe, None)))


def move_asks(sim: Simulation, skill: str) -> list[str]:
    """What the skill asks after its roll, with the roll made and nothing answered yet."""
    done = play(armed(sim), skill)
    return list(done["result"]["choose"])


def left(sim: Simulation, percent: int, foe: int = 0) -> None:
    """The foe has this much of its HP left."""
    the(sim).foes[foe].hits_left = 1  # Sets its HP too.
    the(sim).foes[foe].hp = the(sim).foes[foe].max_hp * percent // 100


# Life -------------------------------------------------------------------------------------------------------


def test_eng01_the_warmth_grows_until_attacks_cost_hp(force: Any) -> None:
    sim = facing("hearthward")
    wound(sim, 50)
    force(COST)
    assert healed(play(armed(sim), "hearthward", "guard")) == 0  # Not in the turn it is put on.
    force(HIT)
    assert healed(play(armed(sim), how="guard")) == 0  # Nothing came through.
    force(COST)
    assert healed(play(armed(sim), how="guard")) == part(sim, 14)
    assert healed(play(armed(sim), how="guard")) == 0


def test_eng01_calm_gives_hp_back_and_ends_when_the_foe_is_hurt(force: Any) -> None:
    sim = facing("bid_stillness", foes=TWO, hits=2)
    force(HIT)
    hp = first(sim).hp
    done = play(armed(sim), "bid_stillness", "cast", target="f1")
    assert first(sim).hp > hp and first(sim).conditions.get("lulled")
    assert any("HP back" in line for line in ledger_lines(done["events"], DATA))
    play(armed(sim))
    assert not first(sim).conditions.get("lulled")


def test_eng01_a_laid_hand_heals_you_more_or_wins_a_weak_foe_over(force: Any) -> None:
    sim = facing("x_oathknight_lay_on_hands", foes=TWO)
    wound(sim, 50)
    force(HIT)
    left(sim, 40)
    assert "choice" in no(sim, "fight_move", move="cast", stat="resolve", skill="x_oathknight_lay_on_hands",
                          choice="foe f2")  # fmt: skip
    assert healed(play(armed(sim), "x_oathknight_lay_on_hands", "cast", choice="you")) == part(
        sim, 10
    ) + part(sim, 5)
    hp = first(sim).hp
    play(armed(sim), "x_oathknight_lay_on_hands", "cast", choice="foe f1")
    assert first(sim).hp > hp
    assert [surer(sim, "settle", f) for f in ("f1", "f2")] == [25, 0]


def test_eng01_a_blessing_is_for_one_kind_of_roll_and_three_turns(force: Any) -> None:
    sim = facing("x_votary_blessing")
    force(HIT)
    play(armed(sim), "x_votary_blessing", "guard", choice="words")
    assert [surer(sim, m) for m in ("settle", "attack", "guard")] == [20, 0, 0]
    play(armed(sim), "x_votary_blessing", "guard", choice="attacks")
    seen = []
    for _ in range(4):
        seen.append(surer(sim, "attack"))
        play(armed(sim), how="guard")
    assert seen == [20, 20, 20, 0] and surer(sim, "settle") == 0


def test_eng01_soothe_leaves_the_move(force: Any) -> None:
    sim = facing("y_soothe")
    wound(sim, 50)
    force(MISS)
    turn = the(sim).exchange
    play(armed(sim), "y_soothe", "cast")
    assert the(sim).exchange == turn
    play(sim)
    assert the(sim).exchange == turn + 1


def test_eng01_a_bandage_heals_until_you_attack(force: Any) -> None:
    sim = facing("y_stop_bleeding")
    wound(sim, 60)
    force(HIT)
    assert healed(play(armed(sim), "y_stop_bleeding", "cast")) == part(sim, 10) + part(sim, 4)
    assert healed(play(armed(sim), how="guard")) == part(sim, 4)
    assert healed(play(armed(sim))) == 0
    assert healed(play(armed(sim), how="guard")) == 0


def test_eng01_vigour_pays_for_three_stamina_skills(force: Any) -> None:
    sim = facing("y_vigour", "bloodletting_cut", "glare", hits=40)
    force(HIT)
    play(armed(sim), "y_vigour", "guard")
    spent = []
    for skill in ("bloodletting_cut", "glare", *["bloodletting_cut"] * 3):
        done = play(armed(sim, "guard"), skill)
        spent.append(next(p["cost"] for t, p in done["events"] if t == "skill_spent"))
    assert spent == [0, 10, 0, 0, 10]  # The mana skill in between counts for nothing.


def test_eng01_a_healing_strike_counts_every_foe_that_stood(force: Any) -> None:
    for foes, n in (((BRUTE,), 1), (THREE, 3)):
        sim = facing("give_and_take", foes=foes, hits=1)
        wound(sim, 50)
        force(HIT)
        assert healed(play(armed(sim), "give_and_take")) == part(sim, 3 * n)  # One that falls counts too.


def test_eng01_below_half_refuse_to_fall_needs_no_roll(force: Any) -> None:
    for hurt, safe in ((40, False), (60, True)):
        sim = facing("one_more")
        wound(sim, hurt)
        force(MISS)
        assert (damage(play(armed(sim), "one_more", "guard")["events"]) == 0) is safe


def test_eng01_a_heal_takes_the_pain_of_that_turn_away(force: Any) -> None:
    for skill, lost in ((None, True), ("laying_on", False)):
        sim = facing("take_their_pain", "laying_on")
        force(MISS)
        play(armed(sim, "heavy"), "take_their_pain", "guard")
        force(HIT)
        had = sim.state.hp
        play(armed(sim, "guard"), skill, "cast" if skill else "guard")
        assert (sim.state.hp < had) is lost


# Death ------------------------------------------------------------------------------------------------------


def test_eng01_the_cold_deepens_while_the_foe_is_left_alone(force: Any) -> None:
    sim = facing("grave_chill", foes=(BRUTE, STANDARD), hits=30)
    the(sim).foes[1].hits_left = 30
    force(HIT)
    play(armed(sim), "grave_chill")
    play(armed(sim), "grave_chill", target="f2")
    seen = []
    for _ in range(3):
        seen.append([own.foe_marks(sim.state, DATA, f)["grave cold, % less damage"] for f in the(sim).foes])
        play(armed(sim), how="guard")
    assert seen == [[50, 25], [50, 50], [50, 75]]
    whole = facing(foes=(BRUTE,))
    armed(sim), armed(whole)
    assert blow(sim, first(sim)) == blow(whole, first(whole)) // 2
    play(sim)
    assert own.foe_marks(sim.state, DATA, first(sim)) == {"grave cold, % less damage": 50}


def test_eng01_a_second_withering_stays(force: Any) -> None:
    sim = facing("witherhand_blow", hits=30)
    force(HIT)
    play(armed(sim), "witherhand_blow")
    play(armed(sim), "witherhand_blow")
    for _ in range(4):
        play(armed(sim), how="guard")
    assert first(sim).conditions.get("withered")


def test_eng01_grave_dust_waits_for_any_foe_to_fall(force: Any) -> None:
    sim = facing("grave_shroud", foes=THREE, hits=1)
    force(HIT)
    shows(sim, "guard", "strike", "guard")
    play(sim, "grave_shroud", "guard")
    done = play(armed(sim))
    assert [struck(done, f) for f in ("f2", "f3")] == [1, 0]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[1]) == {}


def test_eng01_borrowed_breath_is_paid_back_if_the_foe_still_stands(force: Any) -> None:
    for hits, back in ((30, True), (1, False)):
        sim = facing("borrowed_breath", foes=TWO, hits=hits)
        wound(sim, 50)
        force(HIT)
        got = healed(play(armed(sim), "borrowed_breath"))
        assert got == part(sim, 12)
        had = sim.state.hp
        for _ in range(3):
            play(armed(sim, "guard"), how="guard")
        assert had - sim.state.hp == (got if back else 0)


def test_eng01_grave_step_takes_a_weak_attacker_but_no_elite(force: Any) -> None:
    for foe, falls in ((STANDARD, True), (BRUTE, False)):
        sim = facing("grave_step", foes=(foe, BRUTE), hits=1)
        done = play(armed(sim), "grave_step", "flee")
        assert damage(done["events"]) == 0 and (len(the(sim).standing) == 1) is falls


def test_eng01_rot_takes_the_armour_or_all_wounds_at_once(force: Any) -> None:
    sim = facing("hasten_rot", hits=30)
    force(HIT)
    done = play(armed(sim), "hasten_rot")
    assert struck(done) == 1 and first(sim).conditions["sundered"] == 2
    for condition, turns in (("burning", 2), ("bleeding", 5)):
        apply_condition(sim, first(sim), condition, turns)
    asked = move_asks(sim, "hasten_rot")
    assert asked == [rules.ARMOUR, rules.WOUNDS]
    done = play(sim, choice=rules.WOUNDS, skill="hasten_rot")
    assert struck(done) == 4  # Its own hit, and 3 at most.
    assert not first(sim).conditions.get("burning") and not first(sim).conditions.get("bleeding")


def test_eng01_a_grave_bond_pays_by_the_turns_tied(force: Any) -> None:
    sim = facing("x_gravewalker_grave_bond", foes=TWO, hits=1)
    wound(sim, 80)
    force(HIT)
    play(armed(sim, "guard"), "x_gravewalker_grave_bond", "cast", choice="foe f1")
    play(armed(sim), how="guard")
    shows(sim, "strike", "guard")
    assert healed(play(sim)) == part(sim, 12)
    assert healed(play(armed(sim), how="guard")) == 0


def test_eng01_a_bond_pays_when_the_last_foe_falls(force: Any) -> None:
    sim = facing("x_gravewalker_grave_bond", hits=1)
    wound(sim, 80)
    force(HIT)
    play(armed(sim), "x_gravewalker_grave_bond", "cast", choice="foe f1")
    two_turns = part(sim, 8)  # Before the win pays XP.
    done = play(armed(sim))
    assert done["result"]["fight_over"] and healed(done) == two_turns


def test_eng01_thick_bones_that_break_hurt_the_last_attacker(force: Any) -> None:
    for uses, hurt in ((1, 0), (2, 1)):
        sim = facing("gather_bones", foes=TWO)
        force(HIT)
        for _ in range(uses):
            play(armed(sim, "guard"), "gather_bones", "guard")
        force(MISS)
        done = play(armed(sim, "heavy"), how="guard")
        assert the(sim).shell is None and [struck(done, f) for f in ("f1", "f2")] == [0, hurt]


# Blood ------------------------------------------------------------------------------------------------------


def test_eng01_a_cut_bleeds_until_the_foe_blocks(force: Any) -> None:
    sim = facing("bloodletting_cut", hits=30)
    force(HIT)
    assert struck(play(armed(sim, "guard"), "bloodletting_cut")) == 2  # Its block of this turn is past.
    assert struck(play(armed(sim), how="guard")) == 1
    assert struck(play(armed(sim, "guard"), how="guard")) == 0
    assert not first(sim).conditions.get("bleeding")


def test_eng01_blood_lash_bleeds_longer_from_the_badly_hurt(force: Any) -> None:
    for hurt, turns in ((0, 2), (55, 4)):
        sim = facing("blood_lash", hits=30)
        wound(sim, hurt)
        force(HIT)
        play(armed(sim), "blood_lash")
        assert first(sim).conditions["bleeding"] == turns - 1


def test_eng01_a_clot_pays_the_next_two_prices_in_hp(force: Any) -> None:
    sim = facing("scab_over", "pay_up_front", hits=60)
    wound(sim, 30)
    force(HIT)
    play(armed(sim, "guard"), "scab_over", "cast")
    lost = [damage(play(armed(sim, "guard"), "pay_up_front")["events"]) > 0 for _ in range(3)]
    assert lost == [False, False, True]


def test_eng01_a_clot_pays_a_price_that_a_rule_of_another_affinity_takes(force: Any) -> None:
    sim = facing("scab_over", "blood_for_mana", hits=60)
    force(HIT)
    play(armed(sim, "guard"), "scab_over", "cast")
    lost = []
    for _ in range(3):
        sim.state.mana_spent = sim.state.max_mana  # Only for one who has mana to get back.
        lost.append(damage(play(armed(sim, "guard"), "blood_for_mana", "guard")["events"]) > 0)
    assert lost == [False, False, True]


def test_eng01_tasting_blood_drinks_every_wound(force: Any) -> None:
    sim = facing("x_reaver_taste_of_blood", foes=TWO)
    wound(sim, 60)
    force(HIT)
    for foe, turns in zip(the(sim).foes, (1, 2), strict=True):
        apply_condition(sim, foe, "bleeding", turns)
    done = play(armed(sim), "x_reaver_taste_of_blood", "cast")
    assert healed(done) == part(sim, 10) + part(sim, 15)
    assert not any(f.conditions.get("bleeding") for f in the(sim).foes)


def test_eng01_thick_blood_weakens_every_attack_but_the_first(force: Any) -> None:
    sim = facing("thick_blood", foes=THREE)
    force(HIT)
    whole = [blow(armed(sim), f) for f in the(sim).foes]
    play(armed(sim), "thick_blood", "guard")
    assert [blow(armed(sim), f) for f in the(sim).foes] == [whole[0], *(w * 25 // 100 for w in whole[1:])]
    shows(sim, "guard", "strike", "strike")  # The first that attacks, not the first on the list.
    assert blow(sim, the(sim).foes[1]) == whole[1]


def test_eng01_warm_blood_heals_on_the_turns_you_attack(force: Any) -> None:
    sim = facing("y_warm_blood")
    wound(sim, 70)
    force(MISS)
    play(armed(sim, "guard"), "y_warm_blood", "guard")
    ways = ("attack", "guard", "attack", "attack")
    assert [healed(play(armed(sim, "guard"), how=w)) for w in ways] == [part(sim, 4), 0, part(sim, 4), 0]


def test_eng01_pain_is_paid_after_the_roll_and_only_for_what_lands(force: Any) -> None:
    sim = facing("y_pain_to_power", "scab_over", hits=60)
    force(HIT)
    shown = card(sim, move="attack", target="f1", skill="y_pain_to_power")
    assert "You pay nothing" in shown and f"You pay {part(sim, 16)} HP" in shown
    asked = move_asks(sim, "y_pain_to_power")
    assert asked == [rules.NOTHING, "1 more hit", "2 more hits", "3 more hits"]
    done = play(sim, "y_pain_to_power", choice="2 more hits")
    assert struck(done) == 3
    paid = [
        p["amount"] for t, p in done["events"] if t == "effect_applied" and p["reason"] == "Pain to Power"
    ]
    assert paid == [part(sim, 16)]
    row = next(e for e in DATA.effects if e.id == "own_mf7_y_pain_to_power")
    assert (row.params["price"], row.params["most"]) == (rules.PAY, rules.PainToPower.MOST)


def test_eng01_a_costly_strike_that_fells_is_free(force: Any) -> None:
    for hits, back in ((3, True), (9, False)):
        sim = facing("pay_up_front", foes=TWO, hits=hits)
        force(HIT)
        had = sim.state.hp
        play(armed(sim, "guard"), "pay_up_front")
        assert (sim.state.hp == had) is back


# Light ------------------------------------------------------------------------------------------------------


def test_eng01_glare_flashes_off_wet_ground(force: Any) -> None:
    sim = facing("glare", foes=TWO)
    force(HIT)
    play(armed(sim), "glare")
    assert [bool(f.conditions.get("blinded")) for f in the(sim).foes] == [True, False]
    sim.emit("ground_changed", {"ground": {"id": "wet"}, "tag": "set by the test"})
    play(armed(sim), "glare")
    assert all(f.conditions.get("blinded") for f in the(sim).foes)


def test_eng01_a_lit_edge_makes_every_attack_light_too(force: Any) -> None:
    sim = facing("radiant_edge", hits=60)
    first(sim).affinity = "death"
    force(HIT)
    plain = struck(play(armed(sim, "guard")))
    play(armed(sim), "radiant_edge")
    first(sim).conditions.clear()
    lit = [struck(play(armed(sim))) for _ in range(4)]
    assert lit[:3] == [lit[0]] * 3 and lit[0] > lit[3] >= plain


def test_eng01_a_fair_duel_has_no_blocks_and_no_heavy_attack(force: Any) -> None:
    sim = facing("x_oathknight_oathbound_strike", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "x_oathknight_oathbound_strike")
    armed(sim, "heavy")
    assert blow(sim, first(sim)) == 0 and blow(sim, the(sim).foes[1]) == BIG
    assert "duel" in no(sim, "fight_move", move="guard", stat="vigor")
    assert struck(play(armed(sim, "guard"))) == 1
    play(armed(sim))
    play(armed(sim), how="guard")


# Spirit -----------------------------------------------------------------------------------------------------


def test_eng01_a_ghost_hand_reaches_behind_a_wall(force: Any) -> None:
    sim = facing("cold_hand", foes=TWO, hits=30)
    force(HIT)
    assert struck(play(armed(sim), "cold_hand")) == 1
    first(sim).own[WALLED] = 3
    assert no(sim, "fight_move", move="attack", stat="vigor", target="f1")
    assert struck(play(armed(sim), "cold_hand")) == 2


def test_eng01_each_ghostpalm_shakes_the_foe_more(force: Any) -> None:
    sim = facing("ghostpalm_strike", hits=60)
    force(HIT)
    seen = []
    for _ in range(4):
        play(armed(sim), "ghostpalm_strike")
        seen.append(surer(sim, "settle"))
    assert seen == [10, 20, 30, 30] and surer(sim, "attack") == 0


def test_eng01_the_guide_gives_a_failed_skill_back(force: Any) -> None:
    sim = facing("y_lend_a_spirit", "glare")
    force(MISS)
    play(armed(sim), "y_lend_a_spirit", "guard")
    turn, mana = the(sim).exchange, sim.state.mana
    play(armed(sim), "glare")
    assert (the(sim).exchange, sim.state.mana) == (turn, mana)
    play(sim, "glare")
    assert the(sim).exchange == turn + 1 and sim.state.mana < mana


def test_eng01_the_spirit_stays_away_once_you_do_what_it_warned_of(force: Any) -> None:
    sim = facing("aunts_warning")
    force(HIT)
    assert damage(play(armed(sim), "aunts_warning", "guard")["events"]) == 0
    assert "Spirit's Warning: don't attack this turn" in own.chips(sim.state, DATA)
    play(armed(sim), how="guard")
    play(armed(sim), "aunts_warning", "guard")
    assert "Spirit's Warning: don't spend mana this turn" in own.chips(sim.state, DATA)
    play(armed(sim))
    play(armed(sim), "aunts_warning", "guard")
    play(armed(sim), how="guard")  # What it warned of this time.
    sim.state.cooldowns.clear()
    assert "won't come again" in no(sim, "fight_move", move="guard", stat="resolve", skill="aunts_warning")


def test_ops_a_retired_skill_stays_with_its_holder_and_is_offered_to_nobody(force: Any) -> None:
    assert {"lifebloom_guard", "y_ghost_touch"} <= set(DATA.adapted.closed)
    sim = facing("y_ghost_touch")
    force(HIT)
    assert struck(play(armed(sim), "y_ghost_touch")) == 1

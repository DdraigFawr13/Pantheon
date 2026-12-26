"""The rarer skills of Flame, Storm, Wind and Iron that were copies (MF16.S11b, D-251;
docs/specs/varied-skills/s11.md): one test or more for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import own, way_out
from pantheon.engine.own import varied_s11 as rules
from pantheon.engine.own.parts import note
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import OwnThing
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_hooks import MISS as FAILURE
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, PLAIN, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

FOUR = (*THREE, {**HOUND, "threat": "elite"})
PLAIN_ONES = ({**HOUND, "threat": "standard"},) * 3


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[n])


def chips(sim: Simulation) -> str:
    return " ".join(own.chips(sim.state, DATA))


def soon(sim: Simulation, n: int = 0) -> Foe:
    """The foe, stopped a turn ago: nothing may stop it now."""
    foe = the(sim).foes[n]
    note(sim, "stopped", the(sim).exchange - 1, foe)
    return foe


def hits(sim: Simulation, *left: int) -> Simulation:
    for foe, n in zip(the(sim).foes, left, strict=False):
        foe.hits_left = n
    return sim


def left(sim: Simulation) -> list[int]:
    return [f.hits_left for f in the(sim).foes]


def on(sim: Simulation, condition: str) -> list[int]:
    return [f.conditions.get(condition, 0) for f in the(sim).foes]


def coming(sim: Simulation) -> list[int]:
    return [blow(sim, f) for f in the(sim).standing]


def refused(sim: Simulation, how: str = "attack", **more: Any) -> str:
    sim.state.cooldowns.clear()
    return no(sim, "fight_move", move=how, stat="vigor", **more)


def came(done: dict[str, Any]) -> int:
    """What the foes' attacks took from the character."""
    return damage(done["events"])


def row(sim: Simulation, skill: str) -> OwnThing:
    return next(r for _, r in own._paths(sim.state, DATA) if r.id == skill)


def well(sim: Simulation) -> Simulation:
    """Every foe attacks, and the character has all their HP."""
    sim.state.wounds = 0
    return armed(sim)  # type: ignore[no-any-return]


# Flame ------------------------------------------------------------------------------------------------------


def test_eng01_a_weak_foe_does_not_cross_the_fire_and_the_rest_burn(force: Any) -> None:
    sim = hits(facing("flame_curtain", foes=(HOUND, BRUTE)), 1, 9)
    force(COST)
    play(armed(sim), "flame_curtain", "guard")
    assert marks(sim) == {"kept off by your fire": 1} and marks(sim, 1) == {}
    assert left(sim)[0] == 1 and left(sim)[1] < 9  # It burned in the same turn.
    armed(sim)
    assert coming(sim)[0] == 0 and coming(sim)[1] > 0


def test_eng01_an_elite_crosses_the_fire(force: Any) -> None:
    sim = hits(facing("flame_curtain"), 1)
    force(COST)
    play(armed(sim), "flame_curtain", "guard")
    assert sim.state.fight is None  # It came through, and burned.


@pytest.mark.parametrize(("choice", "burn"), [(rules.LIT, [True, True, False]), (rules.UNLIT, [False] * 3)])
def test_eng01_a_firepot_burns_two_now_or_oils_all(force: Any, choice: str, burn: list[bool]) -> None:
    sim = hits(facing("firepot", foes=THREE), 9, 9, 9)
    force(HIT)
    play(armed(sim, "guard"), "firepot", choice=choice)
    assert [bool(n) for n in on(sim, "burning")] == burn
    assert [bool(marks(sim, n)) for n in range(3)] == [choice == rules.UNLIT] * 3


def test_eng01_oil_waits_for_flame_and_then_burns_on_all(force: Any) -> None:
    sim = hits(facing("firepot", foes=THREE), 9, 9, 9)
    force(HIT)
    play(armed(sim), "firepot", choice=rules.UNLIT)
    play(armed(sim))
    assert on(sim, "burning") == [0, 0, 0]
    play(armed(sim), "firepot", choice=rules.LIT)
    assert all(on(sim, "burning")) and not any(marks(sim, n) for n in range(3))


@pytest.mark.parametrize(("fires", "turns"), [(0, 1), (1, 2), (3, 3)])
def test_eng01_a_mirage_lasts_longer_among_fires(force: Any, fires: int, turns: int) -> None:
    sim = hits(facing("t2_spellblade_heat_shimmer", foes=THREE), 99, 99, 99)
    force(FAILURE)
    for foe in the(sim).foes[:fires]:
        foe.conditions["burning"] = 9
    lost = [came(play(well(sim), "t2_spellblade_heat_shimmer", "guard"))]
    lost += [came(play(well(sim))) for _ in range(3)]
    assert [n == 0 for n in lost] == [n < turns for n in range(4)]


def test_eng01_an_apron_halves_what_flame_foes_do(force: Any) -> None:
    sim = facing("t2_hearthwright_leather_apron", foes=TWO)
    force(COST)
    the(sim).foes[0].affinity = "flame"
    armed(sim)
    before = coming(sim)
    play(sim, "t2_hearthwright_leather_apron", "guard")
    after = coming(armed(sim))
    assert after[0] < before[0] // 2 + 1 and before[1] // 2 < after[1] < before[1]
    assert "less damage from attacks" in chips(sim)


def test_eng01_soft_metal_is_hit_harder_or_sets(force: Any) -> None:
    for attacked in (True, False):
        sim = facing("slagged_plate", hits=30, foes=TWO)
        force(HIT)
        shows(sim, "guard", "guard")
        play(sim, "slagged_plate")
        assert marks(sim) == {"soft metal": 1} and on(sim, "sundered")[0]
        assert struck(play(armed(sim), target="f1" if attacked else "f2")) == (2 if attacked else 0)
        assert (blow(armed(sim), the(sim).foes[0]) == 0) is not attacked
        assert ("stuck in its set armour" in marks(sim)) is not attacked


def test_eng01_a_missed_attack_on_soft_metal_still_keeps_it_from_setting(force: Any) -> None:
    sim = facing("slagged_plate", hits=30)
    force(HIT)
    play(armed(sim), "slagged_plate")
    force(FAILURE)
    play(armed(sim))
    assert marks(sim) == {}


def test_eng01_each_foe_that_falls_feeds_the_ring(force: Any) -> None:
    sim = hits(facing("gutter", foes=FOUR), 1, 9, 9, 9)
    force(HIT)
    play(armed(sim), "gutter")
    assert on(sim, "burning")[1:] == [1, 1, 1]
    play(well(sim), target="f2")
    assert not any(on(sim, "burning"))
    hits(sim, 0, 1)
    play(well(sim), target="f2")  # The ring's last turn.
    assert on(sim, "burning")[2:] == [1, 1]
    play(well(sim), target="f3")
    hits(sim, 0, 0, 1)
    play(well(sim), target="f3")
    assert on(sim, "burning")[3] == 0


# Storm ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "blocks", "lost"),
    [
        ("f1", None, [1, 1, 1, 0]),
        ("f3", None, [1, 0, 1, 1]),
        ("f1", 1, [1, 0, 0, 0]),
        ("f1", 0, [0, 0, 0, 0]),
    ],
)
def test_eng01_the_bolt_goes_down_the_line_till_a_block(
    force: Any, target: str, blocks: int | None, lost: list[int]
) -> None:
    sim = hits(facing("chain_lightning", foes=FOUR), 9, 9, 9, 9)
    force(HIT)
    armed(sim)
    if blocks is not None:
        the(sim).foes[blocks].intent = "guard"
    play(sim, "chain_lightning", target=target)
    assert [9 - n for n in left(sim)] == lost
    assert [bool(n) for n in on(sim, "sundered")] == [n == blocks for n in range(4)]


def test_eng01_the_fence_stops_the_attacks_paid_for(force: Any) -> None:
    sim = hits(facing("cordon", foes=THREE), 9, 9, 9)
    force(COST)
    play(armed(sim), "cordon", "guard")
    shows(sim, "strike", "heavy", "guard")
    options = rules.RULES["cordon"].orders(sim.state, row(sim, "cordon"))
    assert "fence f1 f2" in options and not any("f3" in o for o in options)
    held = sim.state.mana
    force(FAILURE)
    done = play(sim, choice="fence f1 f2")
    assert held - sim.state.mana in (23, 20) and came(done) == 0  # Some mana may come back each turn.
    shows(well(sim), "strike", "heavy", "guard")
    assert came(play(sim, choice="fence f2")) > 0
    sim.state.mana_spent = sim.state.max_mana - 4
    assert "mana" in refused(armed(sim), target="f1", choice="fence f1")


def test_eng01_the_fence_is_down_after_three_turns(force: Any) -> None:
    sim = facing("cordon", hits=30)
    force(COST)
    play(armed(sim), "cordon", "guard")
    for _ in range(3):
        assert "Stormfence" in chips(sim)
        play(armed(sim))
    assert "Stormfence" not in chips(sim)
    refused(armed(sim), target="f1", choice="fence f1")


def test_eng01_a_wired_foe_pays_for_the_others_attack(force: Any) -> None:
    sim = hits(facing("tripwire_arc", foes=THREE), 9, 9, 9)
    force(COST)
    play(shows(sim, "guard", "strike", "strike") and sim, "tripwire_arc", "guard", choice="wire f1 f3")
    assert left(sim) == [8, 9, 9] and [bool(marks(sim, n)) for n in range(3)] == [True, False, True]
    play(shows(sim, "strike", "strike", "strike") and sim, how="guard")
    assert left(sim) == [8, 9, 8]  # Once a turn, though both attacked.
    play(shows(sim, "guard", "strike", "guard") and sim, how="guard")
    assert left(sim) == [8, 9, 8] and marks(sim) == {}


def test_eng01_a_wire_on_a_foe_alone_bites_once(force: Any) -> None:
    sim = facing("tripwire_arc")
    force(COST)
    play(armed(sim), "tripwire_arc", "guard")
    assert left(sim) == [8] and marks(sim) == {}
    play(armed(sim), how="guard")
    assert left(sim) == [8]


def test_eng01_the_wire_is_gone_when_one_of_them_falls(force: Any) -> None:
    sim = hits(facing("tripwire_arc", foes=THREE), 1, 9, 9)
    force(HIT)
    play(armed(sim, "guard"), "tripwire_arc", "guard", choice="wire f1 f2")
    play(armed(sim))
    assert marks(sim, 1) == {} and left(sim) == [0, 9, 9]


def test_eng01_a_hit_on_a_bolted_foe_jumps_on(force: Any) -> None:
    sim = hits(facing("seizing_arc", foes=THREE), 9, 9, 9)
    force(HIT)
    play(armed(sim), "seizing_arc", "cast", target="f1")
    assert marks(sim)["carries your current"] == 1 and coming(armed(sim))[0] == 0
    play(sim)
    assert left(sim) == [8, 8, 9]
    play(armed(sim))
    assert left(sim) == [7, 8, 9]


@pytest.mark.parametrize("n", [1, 2, 3])
def test_eng01_each_bolt_costs_hp_and_finds_the_tallest(force: Any, n: int) -> None:
    sim = hits(facing("t2_elementalist_skyfall", foes=THREE), 5, 7, 6)
    force(HIT)
    before = sim.state.wounds
    play(armed(sim, "guard"), "t2_elementalist_skyfall", choice=rules.Skyfall.BOLTS[n - 1])
    assert left(sim)[1:] == {1: [6, 6], 2: [5, 6], 3: [5, 5]}[n]
    assert sim.state.wounds - before == pytest.approx(sim.state.max_hp * n * 0.05, abs=n)


def test_eng01_a_missed_skyfall_still_costs_hp(force: Any) -> None:
    sim = facing("t2_elementalist_skyfall")
    force(FAILURE)
    before = sim.state.wounds
    play(armed(sim, "guard"), "t2_elementalist_skyfall", choice="3 bolts")
    assert sim.state.wounds > before and left(sim) == [9]


def test_eng01_the_crown_adds_a_hit_or_bites(force: Any) -> None:
    sim = facing("t2_wildblood_stormcrown", hits=30)
    force(HIT)
    before = sim.state.wounds
    play(armed(sim, "guard"), "t2_wildblood_stormcrown", "guard")
    assert sim.state.wounds == before  # Not in the turn it is put on.
    assert struck(play(armed(sim))) == 3 and sim.state.wounds == before
    play(armed(sim, "guard"), how="guard")
    assert sim.state.wounds > before
    assert struck(play(armed(sim))) == 3
    assert struck(play(armed(sim))) == 1


def test_eng01_the_ball_goes_to_the_last_attacker_or_to_you(force: Any) -> None:
    sim = hits(facing("t2_wildblood_ball_lightning", foes=THREE), 9, 9, 9)
    force(HIT)
    play(shows(sim, "strike", "strike", "guard") and sim, "t2_wildblood_ball_lightning")
    assert left(sim)[1:] == [8, 9]
    force(FAILURE)
    play(shows(sim, "strike", "strike", "strike") and sim)
    assert left(sim)[1:] == [8, 8]
    before = sim.state.wounds
    play(armed(sim, "guard"), how="guard")
    assert sim.state.wounds > before
    play(armed(sim), how="guard")
    assert left(sim)[1:] == [8, 8]


@pytest.mark.parametrize("outcome", [HIT, FAILURE])
def test_eng01_after_a_discharge_there_is_no_storm_left(force: Any, outcome: Any) -> None:
    sim = facing("t2_wildblood_discharge", "chain_lightning", hits=30)
    force(outcome)
    assert struck(play(armed(sim), "t2_wildblood_discharge")) == (4 if outcome is HIT else 0)
    for _ in range(3):
        assert "no lightning left" in refused(sim, target="f1", skill="chain_lightning")
        play(armed(sim, "guard"), how="guard")
    play(armed(sim), "chain_lightning")


def test_eng01_three_weights_go_where_they_are_sent(force: Any) -> None:
    force(HIT)
    whole = coming(armed(facing("t2_gearwright_bolas", foes=THREE)))
    for choice in rules.Bolas.WAYS:
        sim = hits(facing("t2_gearwright_bolas", foes=THREE), 9, 9, 9)
        play(armed(sim), "t2_gearwright_bolas", choice=choice)
        now = coming(armed(sim))
        less = [n < w for n, w in zip(now, whole, strict=True)]
        assert less == [True, choice != rules.Bolas.ONE, choice == rules.Bolas.THREE]
        assert (now[0] == 0) is (choice == rules.Bolas.ONE)
        assert bool(on(sim, "prone")[0]) is (choice == rules.Bolas.TWO)
        play(armed(sim))
        assert coming(armed(sim)) == whole


def test_eng01_a_foe_stopped_a_moment_ago_shrugs_off_the_cord(force: Any) -> None:
    sim = facing("t2_gearwright_bolas")
    force(COST)
    soon(sim)
    play(armed(sim), "t2_gearwright_bolas", choice=rules.Bolas.ONE)
    assert coming(armed(sim))[0] > 0


def test_eng01_lightning_speed_takes_a_skill_that_is_not_ready(force: Any) -> None:
    sim = facing("eyeblink", "slagged_plate", hits=60)
    force(HIT)
    sim.state.cooldowns = {"slagged_plate": 3}
    assert "cooling" in no(sim, "fight_move", move="attack", stat="vigor", target="f1", skill="slagged_plate")
    done = move(sim, move="flee", skill="eyeblink")
    assert not of(done["events"], "exchange_ended") and the(sim).extra_move
    assert struck(move(sim, move="attack", target="f1", skill="slagged_plate")) == 2
    assert sim.state.cooldowns["slagged_plate"] > 0
    assert (
        way_out.way(sim.state, DATA, next(s for s in DATA.skills if s.id == "eyeblink"), None)
        == way_out.STAYS
    )


# Wind -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("intent", "worth"), [("strike", 1), ("heavy", 2)])
def test_eng01_a_caught_attack_is_thrown_back_later(force: Any, intent: str, worth: int) -> None:
    sim = hits(facing("return_post", foes=TWO), 9, 9)
    force(FAILURE)
    done = play(shows(sim, intent, "guard") and sim, "return_post", "guard")
    assert came(done) == 0 and "you hold" in chips(sim)
    assert "throw it back first" in refused(sim, "guard", skill="return_post")
    play(armed(sim, "guard"), how="guard", choice="throw back f2")
    assert left(sim) == [9, 9 - worth] and "you hold" not in chips(sim)


# Iron -------------------------------------------------------------------------------------------------------


def test_eng01_the_wall_takes_an_attack_a_turn_and_falls(force: Any) -> None:
    sim = facing("iron_bulwark", hits=30)
    force(FAILURE)
    assert came(play(armed(sim), "iron_bulwark", "guard")) > 0
    assert [came(play(armed(sim))) == 0 for _ in range(4)] == [True, True, True, False]


def test_eng01_a_heavy_attack_goes_over_the_wall(force: Any) -> None:
    sim = facing("iron_bulwark", hits=30)
    force(FAILURE)
    play(armed(sim), "iron_bulwark", "guard")
    assert came(play(armed(sim, "heavy"))) > 0 and "3 more attacks" in chips(sim)


def test_eng01_the_wall_is_pushed_over_with_a_block(force: Any) -> None:
    sim = hits(facing("iron_bulwark", foes=TWO), 9, 9)
    force(FAILURE)
    play(armed(sim), "iron_bulwark", "guard")
    play(armed(sim))
    assert "block" in refused(armed(sim), target="f1", choice="push the wall on f2")
    play(armed(sim, "guard"), how="guard", choice="push the wall on f2")
    assert left(sim) == [9, 7] and "Iron Bulwark" not in chips(sim)


def test_eng01_a_chained_foe_reaches_only_who_comes_close(force: Any) -> None:
    sim = facing("iron_fetters", "chain_lightning", foes=PLAIN_ONES[:1], hits=30)
    force(HIT)
    play(armed(sim), "iron_fetters", "cast", target="f1")
    assert marks(sim) == {"chained to the spot": 3}
    force(FAILURE)
    assert came(play(armed(sim), "chain_lightning")) == 0
    assert came(play(armed(sim))) > 0


def test_eng01_an_elite_is_chained_a_turn_less(force: Any) -> None:
    sim = facing("iron_fetters", hits=30)
    force(HIT)
    play(armed(sim), "iron_fetters", "cast", target="f1")
    assert marks(sim) == {"chained to the spot": 2}
    soon(sim).own.pop("iron_fetters")
    assert "can't be stopped" in str(play(armed(sim), "iron_fetters", "cast", target="f1")["result"])
    assert marks(sim) == {}


def test_eng01_a_rune_forbids_one_thing_at_a_time(force: Any) -> None:
    sim = facing("nail_rune", hits=30)
    force(HIT)
    play(armed(sim), "nail_rune", "cast", target="f1", choice=rules.BLOCK)
    assert on(sim, "sundered") == [3]
    shows(sim, "heavy")
    assert blow(sim, the(sim).foes[0]) == BIG
    play(sim, "nail_rune", "cast", target="f1", choice=rules.HEAVY_ONES)
    assert on(sim, "sundered") == [0] and marks(sim) == {"forbidden heavy attacks": 1}
    shows(sim, "heavy")
    assert blow(sim, the(sim).foes[0]) == pytest.approx(PLAIN, abs=1)
    seen = set()
    for _ in range(12):
        play(sim, how="guard")
        seen.add(the(sim).foes[0].intent)
    assert "heavy" not in seen
    sim = facing("nail_rune", foes=PLAIN_ONES[:1], hits=30)
    play(armed(sim), "nail_rune", "cast", target="f1", choice=rules.ATTACK)
    assert marks(sim) == {"forbidden to attack": 1} and coming(armed(sim)) == [0]


@pytest.mark.parametrize(("held", "turns"), [(0, 2), (1, 4), (2, 6)])
def test_eng01_a_locked_blade_is_held_with_plain_blocks_and_twisted(
    force: Any, held: int, turns: int
) -> None:
    sim = facing("t2_sellsword_bind_the_blade", foes=PLAIN_ONES[:1], hits=30)
    force(HIT)
    assert came(play(armed(sim), "t2_sellsword_bind_the_blade", "cast", target="f1")) == 0
    for n in range(held):
        force(FAILURE)
        assert marks(sim) == {"weapon locked with yours": n + 1}
        assert came(play(armed(sim), how="guard")) == 0
    if held < 2:
        play(armed(sim))
        turns -= 1  # The turn of the twist is the first.
    assert on(sim, "disarmed") == [turns] and marks(sim) == {}


def test_eng01_a_wrench_takes_the_guard_and_keeps_it(force: Any) -> None:
    sim = facing("t2_marshal_wrench", hits=30)
    force(HIT)
    play(armed(sim, "guard"), "t2_marshal_wrench")
    assert on(sim, "sundered")[0] > 20 and "stops the next attack" in chips(sim)
    force(FAILURE)
    assert [came(play(armed(sim))) == 0 for _ in range(2)] == [True, False]


def test_eng01_a_wrench_on_a_foe_that_does_not_block_takes_nothing(force: Any) -> None:
    sim = facing("t2_marshal_wrench", hits=30)
    force(HIT)
    play(armed(sim), "t2_marshal_wrench")
    assert on(sim, "sundered") == [0] and "Wrench" not in chips(sim)


def test_eng01_the_same_skill_again_costs_half_and_is_surer(force: Any) -> None:
    sim = facing("t2_marshal_cadence", "chain_lightning", "slagged_plate", hits=90)
    force(HIT)
    play(armed(sim), "t2_marshal_cadence", "guard")
    price = [of(play(armed(sim), "chain_lightning")["events"], "skill_spent")[0]["cost"] for _ in range(3)]
    assert price[1] == price[2] == price[0] // 2
    rows = {s.id: s for s in DATA.skills_on(True)}
    rhythm, its = rules.RULES["t2_marshal_cadence"], row(sim, "t2_marshal_cadence")
    whole = rows["chain_lightning"].cost
    assert rhythm.price(sim.state, DATA, its, rows["chain_lightning"], whole) == whole // 2
    play(armed(sim))
    assert rhythm.price(sim.state, DATA, its, rows["chain_lightning"], whole) == whole


def test_eng01_a_heavy_attack_breaks_a_notched_weapon(force: Any) -> None:
    sim = facing("t2_runesmith_notch", hits=30)
    force(HIT)
    play(armed(sim), "t2_runesmith_notch")
    assert marks(sim) == {"notch in its weapon": 1}
    force(FAILURE)
    assert came(play(armed(sim))) > 0 and marks(sim)
    assert came(play(shows(sim, "heavy") and sim)) == 0
    assert marks(sim) == {} and on(sim, "disarmed")[0] > 20


def spare(sim: Simulation, rarity: str) -> str:
    item = next(i for i in DATA.items if i.kind == "weapon" and i.rarity == rarity and not i.oath_item)
    sim.emit("item_changed", {"item": item.id, "quantity": 1, "reason": "test"})
    return item.id


@pytest.mark.parametrize(("rarity", "more"), [("common", 1), ("uncommon", 2)])
def test_eng01_a_spare_piece_is_broken_for_more_hits(force: Any, rarity: str, more: int) -> None:
    sim = facing("finders_keepers", hits=30)
    base = struck(play(armed(sim), "finders_keepers", choice="break nothing")) if force(HIT) is None else 0
    item = spare(sim, rarity)
    had = sim.state.inventory[item]
    assert struck(play(armed(sim), "finders_keepers", choice=f"break {item}")) == base + more
    assert sim.state.inventory.get(item, 0) == had - 1


def test_eng01_what_is_in_use_is_never_broken(force: Any) -> None:
    sim = facing("finders_keepers", hits=30)
    skill = next(s for s in DATA.skills if s.id == "finders_keepers")
    options = rules.RULES["finders_keepers"].options(sim.state, DATA, row(sim, skill.id), skill)
    worn = [i for i in sim.state.equipped.values() if sim.state.inventory.get(i) == 1]
    assert worn and not any(f"break {i}" in options for i in worn)


def test_eng01_armour_burst_off_protects_nobody(force: Any) -> None:
    sim = facing("burst_the_buckles", hits=30)
    if "armour" not in sim.state.equipped:
        armour = next(i for i in DATA.items if i.kind == "armour" and i.block_percent)
        sim.emit("item_changed", {"item": armour.id, "quantity": 1, "reason": "test"})
        sim.state.equipped["armour"] = armour.id
    before = blow(armed(sim), the(sim).foes[0])
    force(HIT)
    assert struck(play(armed(sim), "burst_the_buckles", choice=rules.BurstArmour.ARMOUR)) == 3
    assert blow(armed(sim), the(sim).foes[0]) > before and "armour is off" in chips(sim)
    assert "needs a shell" in refused(sim, target="f1", skill="burst_the_buckles")


def test_eng01_the_card_says_what_a_choice_does(force: Any) -> None:
    sim = facing("return_post", foes=TWO)
    force(FAILURE)
    play(armed(sim), "return_post", "guard")
    said = card(armed(sim), move="attack", target="f1", choice="throw back f1")
    assert "You throw the attack you hold at Brute." in said
    said = card(armed(facing("firepot")), move="attack", target="f1", skill="firepot", choice=rules.UNLIT)
    assert "oil covers every foe" in said

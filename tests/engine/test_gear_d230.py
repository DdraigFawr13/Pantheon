"""MF9.S2b (D-222, D-230): a better weapon or armour turns up about every three levels, also for a player who
talks. The list, the rule and the walks are in docs/specs/growth.md, "The list (S2a)"."""

from collections.abc import Sequence
from typing import Any

import pytest

from pantheon.engine import gear, grudges, jobs, professions
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, Job, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.item_cards import item_card
from pantheon.world.loader import _gear_problems
from tests.engine.test_grudges import arrived
from tests.engine.test_magic import force, of  # noqa: F401
from tests.engine.test_rest_skills_regions import DATA, call, make, refused, turn
from tests.engine.test_rifts import RAT_ARG, inside, won
from tests.engine.test_settle import calm, fight, settle

ELITE = {"name": "Old Tusk", "tier": 1, "threat": "elite", "creature": "boar"}
CAPTAIN = {"name": "Captain Orre", "tier": 1, "threat": "elite", "person": True}
W1, W2, W3, W4, W5 = "sword", "keen_sword", "longsword", "rune_sword", "core_glass_sword"
A1, A2, A3, A4, A5 = "padded_jerkin", "chain_shirt", "breastplate", "plate_armour", "rune_plate"


def at(level: int, *owned: str, sim: Simulation | None = None, step: int | None = None) -> Simulation:
    """A character of this level who owns these things and nothing else."""
    sim = sim or make()
    state = sim.state
    state.level, state.xp, state.gear_step = level, -(10**6), step
    state.inventory, state.equipped = {i: 1 for i in owned}, {}
    return sim


def step_for(state: GameState) -> str | None:
    found = gear.next_step(state, DATA)
    return found.id if found is not None else None


def found(sim: Simulation) -> list[str]:
    return [p["item"] for p in of(sim.events, "item_changed") if "gives" in p]


# The list.


def test_eng09_mf9_the_ladders_hold_the_approved_numbers() -> None:
    items = {i.id: i for i in DATA.items}
    weapons = [(items[i].tier, items[i].attack_bonus, items[i].damage) for i in (W1, W2, W3, W4, W5)]
    assert weapons == [(1, 10, 10), (1, 12, 12), (2, 14, 20), (2, 15, 30), (2, 16, 40)]
    armour = [(items[i].tier, items[i].block_percent) for i in (A1, A2, A3, A4, A5)]
    assert armour == [(1, 3), (1, 5), (2, 7), (2, 9), (2, 10)]
    terms = DATA.rewards.gear
    assert (
        terms is not None and terms.weapons == (W1, W2, W3, W4, W5) and terms.armour == (A1, A2, A3, A4, A5)
    )
    others = [i for i in DATA.items if i.kind == "weapon" and i.id not in (W3, W4, W5)]
    assert others and all(i.damage == i.attack_bonus for i in others)
    assert not any(i.damage for i in DATA.items if i.kind != "weapon")


def test_eng09_mf9_a_wrong_ladder_does_not_load() -> None:
    assert DATA.rewards.gear is not None and _gear_problems(DATA) == []

    def problems(**change: Any) -> str:
        terms = DATA.rewards.gear.model_copy(update=change)  # type: ignore[union-attr]
        rewards = DATA.rewards.model_copy(update={"gear": terms})
        return "; ".join(_gear_problems(DATA.model_copy(update={"rewards": rewards})))

    assert "chain_shirt is no weapon" in problems(weapons=(A2,))
    assert "sword is no step up from keen_sword" in problems(weapons=(W2, W1))
    assert "fine_keen_sword is too rare" in problems(weapons=("fine_keen_sword",))
    assert "unknown skill nobodys" in problems(no_armour_skills=("nobodys",))


# Which step (the four numbered points).


@pytest.mark.parametrize(
    ("level", "owned", "wanted"),
    [
        (5, ("dagger", "hide_vest"), A1),  # Below the first step: nothing owned that counts, and a tie.
        (11, ("fine_sword", A2), A3),  # Damage 12 stands at the second weapon step, a tie with block 5.
        (11, (W2, "warded_shirt"), W3),  # Block 7 stands at the third armour step.
        (11, (W4, "kauls_shield"), W5),  # Block 10 stands at the last.
    ],
)
def test_eng09_mf9_what_is_owned_counts_by_its_number(level: int, owned: Sequence[str], wanted: str) -> None:
    assert step_for(at(level, *owned).state) == wanted


def test_eng09_mf9_an_oaths_growth_counts() -> None:
    sim = at(5, "kauls_blade", A1)
    blade = next(i for i in DATA.items if i.id == "kauls_blade")
    oath = next(o for o in DATA.oaths if any(g.params.get("weapon") == blade.id for g in o.gifts.sworn))
    sim.state.oaths, sim.state.main_oath, sim.state.boon_choice = [oath.id], oath.id, "weapon"
    sim.state.oath_levels = {oath.id: "sworn"}
    assert gear.number(sim.state, DATA, blade) == 5 and step_for(sim.state) == W1
    sim.state.oath_levels = {oath.id: "chosen"}
    assert gear.number(sim.state, DATA, blade) > 5
    grown = gear.number(sim.state, DATA, blade)
    assert gear.gives(sim.state, DATA, blade) == {"chance": grown, "damage": grown}


def test_eng09_mf9_no_find_is_below_the_characters_tier() -> None:
    assert step_for(at(11, "dagger").state) == A3
    assert step_for(at(11, "dagger", A3).state) == W3


def test_eng09_mf9_no_find_is_above_the_characters_tier_and_the_step_waits() -> None:
    assert step_for(at(8, "dagger", A2).state) == W1  # The other ladder pays when the lower has none left...
    assert step_for(at(8, W1, A2).state) == W2
    assert step_for(at(8, W2, A1).state) == A2
    sim = at(10, W2, A2)
    assert step_for(sim.state) is None and gear.find(sim, "x") == {}  # ...and with neither, it stays due.
    assert sim.state.gear_step is None and gear.due(sim.state, DATA)
    sim.state.level = 11
    gear.find(sim, "x")
    assert found(sim) == [A3]


def test_eng09_mf9_who_fights_unarmoured_finds_weapons_first() -> None:
    skilled = at(5, "dagger")
    skilled.state.skills["x_fistsworn_iron_body"] = 1
    assert step_for(skilled.state) == W1
    skilled.state.inventory = {W2: 1}
    assert step_for(skilled.state) == A1  # Armour once no weapon step is left.
    bare = at(5, W1)
    bare.state.class_id = "fistsworn"
    assert step_for(bare.state) == W2
    bare.state.class_id = "warden"
    assert step_for(bare.state) == A1


# When: the spec's three walks, every step paid as it comes due.


@pytest.mark.parametrize(
    ("player", "wanted"),
    [
        ("buys nothing", [(2, A1), (5, W1), (8, A2), (11, W3), (14, A3), (17, A4), (20, W4)]),
        ("unarmoured", [(2, W1), (5, W2), (8, A1), (11, W3), (14, W4), (17, W5), (20, A3)]),
        ("kauls_shield", [(2, W1), (5, W2), (11, W3), (14, W4), (17, W5)]),
    ],
)
def test_eng09_mf9_the_walks_of_the_spec(player: str, wanted: list[tuple[int, str]]) -> None:
    sim = at(1, "dagger", *(["kauls_shield"] if player == "kauls_shield" else []))
    if player == "unarmoured":
        sim.state.skills["x_fistsworn_iron_body"] = 1
    walked = []
    for level in range(1, 21):
        sim.state.level = level
        before = len(found(sim))
        gear.find(sim, "x")
        gear.find(sim, "x")  # A second deed at the same level pays nothing.
        walked += [(level, i) for i in found(sim)[before:]]
    assert walked == wanted


def test_eng09_mf9_renown_steps_count_for_who_has_no_level() -> None:
    sim = at(0, "dagger")
    sim.state.flags["unwritten_path"] = True
    sim.state.renown = 1
    assert not gear.due(sim.state, DATA)
    sim.state.renown = 2
    gear.find(sim, "x")
    assert found(sim) == [A1] and sim.state.gear_step == 2


# What pays it.


def test_eng09_mf9_a_player_who_talks_and_works_is_paid_three_steps_in_tier_1(force: Any) -> None:  # noqa: F811
    """J3: every elite settled, and a job paid at each level, from Level 1 to 10."""
    force(Outcome.TRIUMPH)
    sim, walked = at(1, "dagger"), []
    for level in range(1, 11):
        sim.state.level, sim.state.xp = level, -(10**6)
        before = len(found(sim))
        if level % 2:
            jobs._pay(sim, DATA.jobs.ranks[0], job())  # type: ignore[union-attr]
        else:
            fight({**ELITE, "name": f"Tusk {level}"}, sim=sim)
            while sim.state.fight is not None:
                settle(calm(sim))
        walked += [(level, i) for i in found(sim)[before:]]
        sim = turn(sim)
        sim.events.clear()
    assert walked == [(2, A1), (5, W1), (8, A2)]


def job() -> Job:
    assert DATA.jobs is not None
    return Job(
        id="job_1", template="t", kind="find", rank=DATA.jobs.ranks[0].id, tier=1, name="Lost ring", task="x",
        client="Oda", days=5, pay_cp=100, rumour_done="x", rumour_failed="x",
    )  # fmt: skip


def test_eng09_mf9_a_beaten_elite_pays_before_the_level_it_brings(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = at(1, "dagger")
    sim.state.xp = 0
    beat(sim, ELITE)
    assert sim.state.level > 1 and found(sim) == []  # It was not due yet when the elite fell.
    beat(sim, ELITE)
    assert found(sim) == [A1]


def beat(sim: Simulation, *foes: dict[str, Any]) -> dict[str, Any]:
    fight(*foes, sim=sim)
    result: dict[str, Any] = {}
    while sim.state.fight is not None:
        target = calm(sim).state.fight.standing[0].id  # type: ignore[union-attr]
        result = call(sim, "fight_move", move="attack", stat="vigor", target=target)
    return result


def test_eng09_mf9_no_other_foe_pays_and_nothing_is_lost_by_waiting(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = at(5, "dagger")
    beat(sim, {**ELITE, "threat": "standard"})
    assert found(sim) == [] and gear.due(sim.state, DATA)


def test_eng09_mf9_a_fight_fled_pays_nothing(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(ELITE, {**ELITE, "name": "Its mate"}, sim=at(5, "dagger"))
    while sim.state.fight is not None and len(sim.state.fight.standing) == 2:
        calm(sim)
        call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    call(calm(sim), "fight_move", move="flee", stat="agility")
    assert sim.state.fight is None and of(sim.events, "xp_gained") and found(sim) == []


def test_eng09_mf9_an_elite_that_pays_no_experience_does_not_count(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = at(5, "dagger")
    sim.state.settled_people.append("captain orre")
    fight(CAPTAIN, sim=sim)
    while sim.state.fight is not None:
        settle(calm(sim))
    assert not of(sim.events, "xp_gained") and found(sim) == []
    beat(sim, CAPTAIN)
    assert found(sim) == [A1]
    for change in ({"extra": True}, {"swept": True, "settled": True}, {"hits_left": 1}):
        other = fight(ELITE, sim=at(5, "dagger"))
        assert other.state.fight is not None
        foe = other.state.fight.foes[0]
        other.state.fight.foes[0] = foe.model_copy(update={"hits_left": 0} | change)
        gear.won(other, other.state.fight)
        assert found(other) == []


def test_eng09_mf9_a_grudge_talked_round_counts_as_an_elite_settled() -> None:
    for threat, wanted in (("minion", []), ("standard", [A1])):  # It came back one threat stronger (MF.S7).
        sim = at(5, "dagger", sim=arrived({**ELITE, "threat": threat}))
        grudges._talked_round(sim, sim.state.grudges[0])
        assert found(sim) == wanted


def test_eng09_mf9_a_cleared_rift_floor_pays() -> None:
    sim = at(5, "dagger", sim=inside())
    won(sim, RAT_ARG)
    result = call(sim, "clear_floor", reason="done")
    assert found(sim) == [A1] and "Padded jerkin" in result["better_gear"]


def test_eng09_mf9_a_bounty_and_a_job_pay_and_a_failed_one_does_not() -> None:
    bounty = DATA.bounties[0]
    for outcome, wanted in (("failed", []), ("done", [A1])):
        sim = make()
        call(sim, "take_bounty", bounty_id=bounty.id)
        at(5, "dagger", sim=sim)
        sim.checks["c0"] = Outcome.SUCCESS
        result = call(sim, "record_beat", beat_id=bounty.id, outcome=outcome, reason="x")
        assert found(sim) == wanted and ("better_gear" in result) == bool(wanted)


# Buying and making.


def test_eng09_mf9_a_step_bought_counts_as_the_last_one() -> None:
    sim = at(3, "dagger")
    call(sim, "adjust_inventory", item="spear", quantity=1, reason="bought")
    assert sim.state.gear_step is None  # No better than the dagger.
    call(sim, "adjust_inventory", item=W1, quantity=1, reason="bought")
    assert sim.state.gear_step == 3 and found(sim) == []
    call(sim, "adjust_inventory", item=W1, quantity=-1, reason="sold")
    assert sim.state.gear_step == 3
    for level, wanted in ((4, False), (5, True)):  # The next gear level, not three on (D-256).
        sim.state.level = level
        assert gear.due(sim.state, DATA) is wanted


def test_eng09_mf9_a_step_made_counts_as_the_last_one() -> None:
    recipe = next(r for r in DATA.crafts.recipes if r.output == W1)
    sim = at(4, "dagger")
    sim.state.inventory |= recipe.inputs
    sim.state.profession = recipe.profession
    professions.finish_craft(sim, recipe, Outcome.SUCCESS, "x")
    assert sim.state.inventory[W1] == 1 and sim.state.gear_step == 4


def test_eng09_mf9_a_trader_sells_up_to_the_characters_tier() -> None:
    assert "beyond" in refused(at(10), "adjust_inventory", item=W3, quantity=1, reason="bought")
    for item in (W3, W4, W5, A3, A4, A5):
        call(at(11), "adjust_inventory", item=item, quantity=1, reason="bought")


def test_eng09_mf9_the_narrator_is_offered_only_what_can_be_sold() -> None:
    from pantheon.narrator.assemble import due_material
    from tests.conftest import WORLD

    low, high = (due_material(at(level).state, WORLD) for level in (10, 11))
    assert f"{W2} (" in low and f"{W3} (" not in low and f"{W3} (" in high


# What the player and the narrator see, and the save.


def test_mf9_a_find_waits_in_the_pack_beside_what_is_worn(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = make()
    sim.state.level, sim.state.xp, sim.state.inventory = 5, -(10**6), {"dagger": 1, A1: 1}
    sim.state.equipped = {"weapon": "dagger"}
    result = beat(sim, ELITE)
    assert "Sword" in result["summary"] and "in the pack" in result["summary"]
    assert sim.state.equipped == {"weapon": "dagger"} and sim.state.inventory[W1] >= 1
    (line,) = [x for x in ledger_lines(sim.events, DATA) if "Better gear" in x]
    assert line == (
        "[bold]Better gear:[/bold] Sword (Old Tusk). It gives your attacks 10 more chances in 100 to "
        "succeed and 10 more damage. Your Dagger gives your attacks 5 more chances in 100 to succeed and 5 "
        "more damage. It is in your pack: put it on to use it."
    )
    ledger_lines(sim.events)  # Also with no data at hand.


def test_mf9_an_armour_find_says_what_it_takes_off_an_attack() -> None:
    sim = at(2, "dagger")
    gear.find(sim, "Oda")
    (line,) = ledger_lines(sim.events[-1:], DATA)
    assert "It takes 2 HP off each attack on you. You wear no armour now." in line
    high = at(11, A2)
    high.state.equipped = {"armour": A2}
    high.state.inventory[W4] = 1
    gear.find(high, "Oda")
    (line,) = ledger_lines(high.events[-1:], DATA)
    assert "takes 12 HP off" in line and "Your Chain shirt takes 8 HP off" in line


def test_mf9_an_items_card_stands_beside_the_one_in_use() -> None:
    sim = at(5, "dagger", W1, A1, A2)
    state, by_id = sim.state, {i.id: i for i in DATA.items}

    def said(item: str) -> str:
        return " ".join(str(v) for v in item_card(state, DATA, by_id[item]).values())

    assert "You use no weapon now." in said(W1) and "You wear no armour now." in said(A1)
    state.equipped = {"weapon": "dagger", "armour": A1}
    assert "The one you use now, Dagger, gives 5 more chances" in said(W1)
    assert "What you wear now, Padded jerkin, takes about 2 HP off." in said(A2)
    assert "you use now" not in said("dagger") and "What you wear now" not in said(A1)


def test_mf9_a_save_from_before_has_a_step_due_at_once_and_replays() -> None:
    old = at(9, "dagger").state.model_dump(mode="json")
    del old["gear_step"]
    state = GameState.model_validate(old)
    assert state.gear_step is None and gear.due(state, DATA)
    sim = make()
    sim.emit("item_changed", {"item": "rope", "quantity": 1, "reason": "an old event"})
    assert sim.state.gear_step is None
    gear.find(sim, "x") if gear.due(sim.state, DATA) else sim.emit(
        "item_changed", {"item": A1, "quantity": 1, "reason": "x", "step": 2}
    )
    assert replay([*getattr(sim, "history", []), *sim.events]) == sim.state

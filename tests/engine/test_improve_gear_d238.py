"""MF12.S5c (D-238, ENG-01, ENG-02, ENG-09): rare parts, improving a piece that keeps its name, and salvage in
tonics and meals. Spec: docs/specs/crafting.md, S5c (J4 to J8)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import combat, foe_hp, gear, improve, professions, tools, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material, state_view
from pantheon.storage.db import Database
from pantheon.ui.cli import cards, improve_words, sheet_cards
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.ui.cli.item_cards import item_card
from pantheon.world.loader import _craft_problems
from tests.conftest import WORLD
from tests.engine import one_talent
from tests.engine.test_craft_in_town_d238 import away, worker
from tests.engine.test_gear_d230 import (
    A1,
    A2,
    A3,
    A4,
    A5,
    ELITE,
    W1,
    W2,
    W3,
    W4,
    beat,
    found,
    job,
)
from tests.engine.test_magic import force, of
from tests.engine.test_rest_skills_regions import DATA, call, refused, turn
from tests.engine.test_settle import calm, fight, settle
from tests.engine.test_weeks import BED, pick, ready
from tests.test_session import SUGGEST, Game

_ = force  # The fixture, re-exported for pytest.
PART, SALVAGE = "rare_part", "salvage"
RAT = {"name": "Rat", "tier": 1, "threat": "minion", "creature": "rat"}


def at(profession: str, level: int, purse: int = 5_000, **pack: int) -> Simulation:
    """In a board town at this level, with this pack; a hand axe or hide vest in it is in use."""
    sim = worker(profession, purse, **pack)
    sim.state.level, sim.state.xp, sim.state.gear_step = level, -(10**6), None
    for slot, item in (("weapon", "hand_axe"), ("armour", "hide_vest")):
        if item in pack:
            sim.emit("item_equipped", {"slot": slot, "item": item})
    return turn(sim)


def assert_replays(sim: Simulation) -> None:
    """The saved events give the same pack and names; `at` sets the level by hand, so no more is compared."""
    told = replay([*getattr(sim, "history", []), *sim.events])
    for kept in ("inventory", "equipped", "own_names", "gear_step", "purse_cp", "profession_xp"):
        assert getattr(told, kept) == getattr(sim.state, kept), kept


def parts(sim: Simulation) -> list[dict[str, Any]]:
    return [p for p in of(sim.events, "item_changed") if p["item"] == PART and p["quantity"] > 0]


def improves(sim: Simulation, what: str = "improve_weapon", **more: Any) -> dict[str, Any]:
    return call(sim, "craft", recipe=what, reason="at the forge", **more)


# J4: a deed pays a part, for who improves gear.


def test_j4_eng09_a_beaten_elite_pays_a_smith_a_part_and_no_finished_gear(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = at("smith", 2, hand_axe=1, hide_vest=1)
    result = beat(sim, ELITE)
    assert len(parts(sim)) == 1 and found(sim) == [] and sim.state.gear_step == 2
    assert "a rare part, now in the pack" in str(result) and "their Hand axe or their Hide vest" in str(
        result
    )
    said = "\n".join(ledger_lines(sim.events, DATA))
    line = "With it you can improve your Hand axe (damage 5 to 10) or improve your Hide vest"
    assert f"{line} (some attacks on you do 1 HP less than now)." in said and "(Old Tusk)" in said
    sim.state.level = 9  # The next deed pays nothing while it is held.
    beat(sim, {**ELITE, "name": "Its mate"})
    assert len(parts(sim)) == 1 and found(sim) == [] and sim.state.gear_step == 2


def test_j4_a_settled_elite_and_a_job_pay_a_part_too(force: Any) -> None:
    from pantheon.engine import jobs

    force(Outcome.TRIUMPH)
    sim = at("enchanter", 4)
    fight(ELITE, sim=sim)
    while sim.state.fight is not None:
        settle(calm(sim))
    assert len(parts(sim)) == 1
    paid = at("tailor", 4)
    assert DATA.jobs is not None
    assert "a rare part" in jobs._pay(paid, DATA.jobs.ranks[0], job())["rare_part"]


def test_j4_a_part_waits_two_levels_and_only_comes_when_it_could_be_used() -> None:
    sim = at("smith", 1)
    assert gear.find(sim, "x") == {}
    sim.state.level = 3
    gear.find(sim, "x")
    sim.emit("item_changed", {"item": PART, "quantity": -1, "reason": "used"})
    sim.state.level = 4
    assert not gear.part_due(sim.state, DATA)
    sim.state.level = 5
    assert gear.part_due(sim.state, DATA)
    sim.state.inventory |= {W2: 1, A2: 1}
    assert not gear.part_due(sim.state, DATA) and gear.find(sim, "x") == {}
    sim.state.level = 11  # A new tier has steps again.
    assert gear.part_due(sim.state, DATA)


def test_j4_nobody_else_gets_parts() -> None:
    for profession in ("hunter", "alchemist", "cook", "merchant", "jeweller", "scribe"):
        sim = at(profession, 2)
        gear.find(sim, "x")
        assert not parts(sim) and found(sim) == [A1]


def test_who_goes_without_armour_gets_parts_for_weapons_alone() -> None:
    smith = at("smith", 8)
    smith.state.skills["x_fistsworn_iron_body"] = 1
    gear.find(smith, "x")
    assert parts(smith)
    smith.state.level = 10
    assert gear.next_step(smith.state, DATA) is None  # A weapon step is left, so no armour is found...
    smith.state.inventory = {W2: 1}
    assert not gear.part_due(smith.state, DATA)
    found_now = gear.next_step(smith.state, DATA)
    assert found_now is not None and found_now.id == A1  # ...and with none left it is, as before.
    tailor = at("tailor", 8)
    tailor.state.skills["x_fistsworn_iron_body"] = 1
    gear.find(tailor, "x")
    assert found(tailor) == [W1] and not parts(tailor)


def test_a_reckoning_leaves_the_part() -> None:
    sim = at("smith", 3, hand_axe=1, rare_part=1, salvage=4)
    sim.state.reckonings = 1
    combat._die(sim)
    assert sim.state.inventory == {"hand_axe": 1, PART: 1}


def test_the_story_can_never_hand_a_part_over() -> None:
    assert "must be looted" in refused(
        at("smith", 3), "adjust_inventory", item=PART, quantity=1, reason="a gift"
    )
    assert "rare_part" not in due_material(at("smith", 3).state, WORLD)


# J5: every step paid and made at once, Level 1 to 20.


@pytest.mark.parametrize(
    ("profession", "made", "finds"),
    [
        (
            "smith",
            [(2, A1), (4, W1), (6, A2), (8, W2), (11, A3), (13, W3), (15, A4), (17, W4), (19, A5)],
            [],
        ),
        (
            "leatherworker",
            [(2, A1), (4, A2), (12, A3), (14, A4), (16, A5)],
            [(7, W1), (10, W2), (19, W3)],
        ),
        ("hunter", [], [(2, A1), (5, W1), (8, A2), (11, W3), (14, A3), (17, A4), (20, W4)]),
    ],
)
def test_j5_the_walks_of_the_spec(
    profession: str, made: list[tuple[int, str]], finds: list[tuple[int, str]], force: Any
) -> None:
    force(Outcome.TRIUMPH)
    sim, walked, turned_up = at(profession, 1, purse=100_000), [], []
    for level in range(1, 21):
        sim = turn(sim)
        sim.state.level = level
        gear.find(sim, "x")
        turned_up += [(level, i) for i in found(sim)]
        if parts(sim):
            state = sim.state  # The ladder where they stand lower, a tie to armour, as a find goes.
            order = sorted(
                (k for k in gear.works(state, DATA) if gear.above(state, DATA, k)),
                key=lambda k: (gear.place(state, DATA, k), k),
            )
            walked.append((level, improves(sim, f"improve_{order[0]}")["made"]))
    assert walked == made and turned_up == finds


# J6: the piece keeps its name and gets the step's numbers, everywhere.


def _screens(sim: Simulation) -> str:
    state = sim.state
    item = DATA.item_of(state.equipped["weapon"])
    spear = DATA.item_of("spear")
    assert item is not None and spear is not None
    brief = "\n".join(
        line for line in due_material(state, WORLD).splitlines() if not line.startswith("Item ids for")
    )
    shown = [
        json.dumps(gear.carried_as(state, item)),
        cards.as_text(item_card(state, DATA, item)),
        cards.as_text(item_card(state, DATA, spear)),
        str(sheet(state, WORLD).renderable),
        "\n".join(ledger_lines(sim.events, DATA)),
        brief,
    ]
    return "\n".join(shown)


def test_j6_eng01_the_improved_axe_is_still_a_hand_axe_everywhere(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, hand_axe=1, rare_part=1, salvage=3)
    before = foe_hp.hit(sim.state, DATA, "vigor")
    result = improves(sim)
    assert (
        result["made"] == W1 and result["called"] == "Hand axe" and result["spent"] == {PART: 1, SALVAGE: 3}
    )
    state = sim.state
    assert (
        state.inventory == {W1: 1} and state.equipped["weapon"] == W1 and state.own_names == {W1: "Hand axe"}
    )
    assert foe_hp.hit(state, DATA, "vigor") == before + 5  # What the preview, the card and the fight all use.
    assert state.gear_step is None  # Using a part doesn't move the clock.
    assert sim.state.minutes == 8 * 60 + at("smith", 2).state.minutes
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert "your Hand axe (success): damage 5 to 10" in said
    call(sim, "adjust_inventory", item="spear", quantity=1, reason="bought")
    shown = _screens(sim)
    assert "Hand axe" in shown and "Sword" not in shown and "sword" not in shown
    assert "The one you use now, Hand axe, gives" in shown
    assert state_view(state, DATA)["called"] == {W1: "Hand axe"}
    assert GameState.model_validate_json(state.model_dump_json()) == state
    assert_replays(sim)
    fight(RAT, sim=sim)
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    left, foe.intent = foe.hp, "strike"
    call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    hits = [p["damage"] for p in of(sim.events, "foe_hit")]
    assert hits and hits[0] == min(left, foe_hp.hit(state, DATA, "vigor"))


def test_j6_a_piece_improved_twice_keeps_its_first_name(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, hand_axe=1, rare_part=2, salvage=6)
    improves(sim)
    sim = turn(sim)
    assert improves(sim)["called"] == "Hand axe"
    assert sim.state.inventory == {W2: 1} and sim.state.own_names == {W2: "Hand axe"}
    assert_replays(sim)


def test_a_piece_in_the_pack_stays_in_the_pack_and_the_best_one_is_taken(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, rare_part=1, salvage=3, dagger=1, fine_dagger=1)
    improves(sim)
    assert sim.state.equipped.get("weapon") is None
    assert sim.state.inventory == {"dagger": 1, W1: 1} and sim.state.own_names == {W1: "Fine dagger"}


def test_an_oaths_weapon_is_never_the_piece(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, rare_part=1, salvage=3, kauls_blade=1)
    sim.emit("item_equipped", {"slot": "weapon", "item": "kauls_blade"})
    improves(sim)
    assert sim.state.inventory == {"kauls_blade": 1, W1: 1} and sim.state.own_names == {}
    assert sim.state.equipped["weapon"] == "kauls_blade"
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert "Sword (success): damage 10. It is in your pack" in said
    sim = turn(sim)
    sim.emit("item_changed", {"item": PART, "quantity": 1, "reason": "x"})
    sim.emit("item_changed", {"item": "hand_axe", "quantity": 1, "reason": "x"})
    improves(sim)  # The best one carried, now that there is another.
    assert sim.state.inventory == {"kauls_blade": 1, "hand_axe": 1, W2: 1}


def test_the_player_may_give_it_a_new_name_in_their_own_words_only(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, hand_axe=1, rare_part=1, salvage=3)
    sim.said = "I work the claw into my axe and call it Widow's Tooth."
    for wrong, why in (("Grief", "only the player names"), ("W" * 41, "2 to 40"), ("Axe 9", "2 to 40")):
        assert why in refused(sim, "craft", recipe="improve_weapon", reason="x", name=wrong)
    assert "takes a name" in refused(sim, "craft", recipe="dagger", reason="x", name="Widow's Tooth")
    assert improves(sim, name="Widow's Tooth")["called"] == "Widow's Tooth"
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert "your Hand axe, now called Widow's Tooth (success)" in said


def test_a_named_copy_is_used_up_and_lost_last(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("enchanter", 2, hand_axe=1, rare_part=1, salvage=3, stairglass=2)
    improves(sim)
    sim = turn(sim)
    sim.emit("profession_levelled", {"level": 5, "cost": 0})
    assert "1 sword (no town sells that)" in refused(sim, "craft", recipe="keen_sword", reason="x")
    sim.emit("item_changed", {"item": W1, "quantity": 1, "reason": "found"})
    item = DATA.item_of(W1)
    assert item is not None and gear.carried_as(sim.state, item) == ("Hand axe and 1 Sword", 1)
    assert call(sim, "craft", recipe="keen_sword", reason="x")["made"] == "keen_sword"
    assert sim.state.inventory[W1] == 1 and sim.state.own_names == {W1: "Hand axe"}
    sold = len(sim.events)
    call(sim, "adjust_inventory", item=W1, quantity=-1, reason="sold")
    assert sim.state.own_names == {} and W1 not in sim.state.inventory
    assert "-1 Hand axe (sold)" in "\n".join(ledger_lines(sim.events[sold:], DATA))
    assert_replays(sim)


# J7 and the other results.


@pytest.mark.parametrize(
    ("outcome", "left", "made"),
    [
        (Outcome.TRIUMPH, {SALVAGE: 5}, W1),
        (Outcome.SUCCESS, {SALVAGE: 2}, W1),
        (Outcome.SUCCESS_AT_COST, {SALVAGE: 1}, W1),
        (Outcome.FAILURE, {SALVAGE: 4, PART: 1}, None),
    ],
)
def test_j7_what_each_result_costs(
    outcome: Outcome, left: dict[str, int], made: str | None, force: Any
) -> None:
    force(outcome)
    sim = at("smith", 2, hand_axe=1, rare_part=1, salvage=5)
    result = improves(sim)
    assert result["made"] == made and result["profession_xp"] == (60 if made else 19)
    assert sim.state.inventory == {made or "hand_axe": 1, **left}
    assert sim.state.equipped["weapon"] == (made or "hand_axe")
    if made is None:
        said = "\n".join(ledger_lines(sim.events, DATA))
        assert "The rare part and your Hand axe are safe." in said and sim.state.own_names == {}
    assert_replays(sim)


def test_a_tier_two_step_takes_more_salvage_and_pays_more(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = at("smith", 11, hand_axe=1, rare_part=1, salvage=6)
    improves(sim)
    assert sim.state.inventory[SALVAGE] == 3
    force(Outcome.SUCCESS)
    sim = turn(sim)
    result = improves(sim)
    assert result["made"] == W3 and result["profession_xp"] == 100 and result["bought"] == "3 salvage, 3 sp"


def test_what_counts_as_salvage_goes_first_and_a_town_sells_the_rest(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = at("smith", 2, hand_axe=1, rare_part=1, rat_pelt=1, crawler_plate=1)
    result = improves(sim)
    assert result["bought"] == "1 salvage, 1 sp" and sim.state.purse_cp == 4_900
    assert result["spent"] == {PART: 1, "rat_pelt": 1, "crawler_plate": 1, SALVAGE: 1}
    assert sim.state.inventory == {W1: 1}


def test_eng02_every_refusal_comes_before_anything_is_spent() -> None:
    ask = {"recipe": "improve_weapon", "reason": "x"}
    assert "1 rare_part (no town sells that)" in refused(
        at("smith", 2, hand_axe=1, salvage=3), "craft", **ask
    )
    assert "no better weapon is left to make at Tier 1" in refused(
        at("smith", 9, keen_sword=1, rare_part=1, salvage=3), "craft", **ask
    )
    assert "a tailor cannot improve a weapon" in refused(at("tailor", 2, rare_part=1), "craft", **ask)
    poor = at("smith", 2, purse=0, hand_axe=1, rare_part=1)
    assert "3 salvage (3 sp in this town" in refused(poor, "craft", **ask)
    assert "in a town with a job board" in refused(away(poor), "craft", **ask)
    assert "improve_weapon, improve_armour" in refused(at("smith", 2), "craft", recipe="nothing", reason="x")
    assert "salvage does nothing" in refused(
        at("smith", 2, hand_axe=1, rare_part=1), "craft", salvage=True, **ask
    )


def test_sure_hands_keeps_the_salvage_and_a_master_adds_nothing(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    force(Outcome.FAILURE)
    monkeypatch.setattr("pantheon.engine.talents.no_waste", lambda state, data: True)
    sim = at("smith", 2, hand_axe=1, rare_part=1, salvage=3)
    assert improves(sim)["spent"] == {}
    cook = at("cook", 2, game_meat=1, salvage=2)
    assert call(cook, "craft", recipe="trail_rations", salvage=True, reason="x")["spent"] == {}
    master = at("smith", 2, hand_axe=1, rare_part=1, salvage=3)
    one_talent.hold(master.state, "master_for_a_day")
    said = refused(master, "craft", recipe="improve_weapon", talent=True, reason="x")
    assert said == "the character can do that as well without it"
    tonic = at("alchemist", 2)
    one_talent.hold(tonic.state, "master_for_a_day")
    both = refused(tonic, "craft", recipe="healing_tonic", talent=True, salvage=True, reason="x")
    assert "leave salvage out" in both


# J8: salvage in a tonic or a meal.


@pytest.mark.parametrize(
    ("outcome", "made", "left"),
    [
        (Outcome.TRIUMPH, "fine_healing_tonic", {SALVAGE: 2}),
        (Outcome.SUCCESS, "fine_healing_tonic", {}),
        (Outcome.SUCCESS_AT_COST, "healing_tonic", {}),
        (Outcome.FAILURE, None, {"healing_herbs": 1, SALVAGE: 1}),
    ],
)
def test_j8_salvage_makes_the_fine_tonic_on_a_success(
    outcome: Outcome, made: str | None, left: dict[str, int], force: Any
) -> None:
    force(outcome)
    sim = at("alchemist", 1, healing_herbs=2, salvage=2)
    result = call(sim, "craft", recipe="healing_tonic", salvage=True, reason="x")
    assert result["made"] == made
    assert sim.state.inventory == ({made: 1} if made else {}) | left
    assert_replays(sim)


def test_j8_salvage_is_only_for_what_is_eaten_or_drunk_and_never_a_rare_one() -> None:
    fit = {r.id for r in DATA.crafts.recipes if improve.takes_salvage(DATA, r)}
    for recipe in DATA.crafts.recipes:
        output, fine = DATA.item_of(recipe.output), DATA.item_of(recipe.fine or "")
        assert output is not None
        eaten = output.kind == "consumable" and fine is not None and fine.rarity != "rare"
        assert (recipe.id in fit) is eaten, recipe.id
    assert {"healing_tonic", "trail_rations"} <= fit
    said = refused(at("smith", 2, iron_ore=2, salvage=2), "craft", recipe="dagger", salvage=True, reason="x")
    assert "salvage does nothing for dagger" in said


# Salvage from foes.


def test_salvage_comes_to_crafters_from_foes_brought_down_only(force: Any, monkeypatch: Any) -> None:
    force(Outcome.TRIUMPH)
    sure = DATA.model_copy(update={"rewards": DATA.rewards.model_copy(update={"foe_drop_percent": 100})})

    def after(profession: str, *foes: dict[str, Any], settled: bool = False) -> int:
        sim = at(profession, 2)
        sim.rules = sim.rules.__class__(**{**vars(sim.rules), "data": sure})
        if settled:
            fight(*foes, sim=sim)
            while sim.state.fight is not None:
                settle(calm(sim))
        else:
            beat(sim, *foes)
        return sum(p["quantity"] for p in of(sim.events, "item_changed") if p["item"] == SALVAGE)

    assert [after(p, RAT, RAT) for p in DATA.professions.crafting] == [2] * 8
    assert after("smith", {**RAT, "tier": 2}) == 2 and after("smith", {**RAT, "tier": 0}) == 1
    assert after("hunter", RAT) == 0 and after("merchant", RAT) == 0
    assert after("smith", RAT, settled=True) == 0
    assert after("smith", {"name": "Hob", "tier": 1, "threat": "minion", "person": True}) == 0  # MF11.S5d.


def test_nobody_elses_loot_moves(force: Any) -> None:
    force(Outcome.TRIUMPH)
    hunter, smith = at("hunter", 1), at("smith", 1)
    beat(hunter, RAT, RAT)
    beat(smith, RAT, RAT)

    def loot(sim: Simulation) -> list[tuple[str, dict[str, Any]]]:
        kinds = ("item_changed", "currency_changed", "shard_gained")
        return [(t, p) for t, p in sim.events if t in kinds and p.get("item") != SALVAGE]

    assert loot(hunter) == loot(smith)


# A week, the narrator and the cards.


def test_a_week_can_improve_a_piece_and_prices_it(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = ready(profession="smith", purse=BED + 300)
    assert not any("mprove" in t["name"] for t in pick(sim, "trade")["targets"])
    sim.emit("item_changed", {"item": PART, "quantity": 1, "reason": "x"})
    row = next(t for t in pick(sim, "trade")["targets"] if t["id"] == "improve_weapon")
    assert row["name"] == "Improve your Dagger (3 sp, up to 4 sp in all)"
    train = pick(sim, "train")["targets"][0]["id"]
    weeks.spend(sim, f"trade improve_weapon; train {train}")
    assert sim.state.own_names == {W1: "Dagger"} and sim.state.purse_cp == 0
    told = " ".join(of(sim.events, "week_spent")[0]["lines"])
    assert told.count("improved your Dagger") == 1 and "bought 3 salvage, 3 sp" in told
    assert_replays(sim)


def test_the_narrator_is_told_while_something_can_be_improved_now() -> None:
    sim = at("smith", 2, hand_axe=1, rare_part=1)
    line = "`craft` with improve_weapon or improve_armour"
    assert line in due_material(sim.state, WORLD)
    recipes = state_view(sim.state, DATA)["trade"]["recipes"]
    assert (
        "improve_weapon: improve the character's Hand axe with 1 rare_part, 3 salvage; craft buys 3 salvage "
        "here for 3 sp" in recipes
    )
    assert "salvage_makes_finer" not in state_view(sim.state, DATA)["trade"]
    assert "healing_tonic" in state_view(at("alchemist", 1).state, DATA)["trade"]["salvage_makes_finer"]
    assert "rare part and can improve" not in due_material(at("smith", 2, hand_axe=1).state, WORLD)
    assert "rare part and can improve" not in due_material(away(sim).state, WORLD)


def test_the_cards_say_how_what_is_in_the_pack_and_what_a_town_charges() -> None:
    state = at("smith", 2, hand_axe=1, hide_vest=1, rare_part=1, rat_pelt=1).state

    def text(item_id: str, who: GameState = state) -> str:
        item = DATA.item_of(item_id)
        assert item is not None
        return cards.as_text(item_card(who, DATA, item))

    part = text(PART)
    assert "improve your Hand axe (damage 5 to 10) or improve your Hide vest" in part and "Worth" not in part
    needs = "3 salvage and 8 hours. You have 1 rare part and 1 salvage. The other 2 cost 2 sp"
    assert needs in part and "you lose 1 salvage. You never lose the rare part or your gear" in part
    trade = cards.as_text(sheet_cards.profession_card(state, DATA, "smith"))
    assert needs in trade and "improve a weapon or armour you carry" in trade
    assert "improve armour you carry" in cards.as_text(sheet_cards.profession_card(state, DATA, "tailor"))
    assert "3 for Tier 1 gear and 6 for Tier 2 gear" in text(SALVAGE)
    assert "counts as 1 salvage" in text("rat_pelt")
    assert "Add 2 salvage" in cards.as_text(sheet_cards.profession_card(state, DATA, "cook"))
    assert "Only a smith, leatherworker, tailor or enchanter can use it" in text(PART, at("cook", 2).state)
    assert "as good as it gets at Tier 1" in text(PART, at("smith", 9, keen_sword=1, chain_shirt=1).state)
    bare = improve_words.now(at("smith", 2).state, DATA)
    assert bare == "make a sword (damage 10) or make a padded jerkin (each attack on you does 2 HP less)"


def test_wrong_improve_data_does_not_load() -> None:
    items = {i.id for i in DATA.items}

    def problems(**change: Any) -> str:
        assert DATA.crafts.improve is not None
        terms = DATA.crafts.improve.model_copy(update=change)
        crafts = DATA.crafts.model_copy(update={"improve": terms})
        return "; ".join(_craft_problems(DATA.model_copy(update={"crafts": crafts}), items))

    assert problems() == ""
    assert "names sword, which is no material" in problems(part="sword")
    assert "which only improve may" in problems(salvage="iron_ore")
    assert "no salvage for Tier 2" in problems(salvage_by_tier={1: 3})
    bare = DATA.crafts.model_copy(update={"improve": None})
    said = _craft_problems(DATA.model_copy(update={"crafts": bare}), items)
    assert "crafts: trade smith works on gear, but improve is missing" in said


def test_a_smith_improves_their_axe_through_the_session(tmp_path: Path, capsys: Any, force: Any) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    game.pick_class_skill()
    assert game("choose", "profession", "smith")[0] == 0
    game.settle_talent()
    game.opening(create=False)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        gifts = [("item_changed", {"item": i, "quantity": 1, "reason": "x"}) for i in ("hand_axe", PART)]
        worn = ("item_equipped", {"slot": "weapon", "item": "hand_axe"})
        db.commit_events(tid, db.last_turn(tid) + 1, [*gifts, worn], db.rng_state(tid))
    force(Outcome.SUCCESS)
    assert game("begin", "I work the claw into my axe and call it Old Grin.")[0] == 0
    asked = {"recipe": "improve_weapon", "name": "Old Grin", "reason": "the forge"}
    code, out = game("tool", "craft", json.dumps(asked))
    assert code == 0 and "Old Grin" in out, out
    assert game.narrate("The claw took to the steel. <<CHECK>> The axe bit deeper now.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and "your Hand axe, now called Old Grin" in " ".join(out.split()), out
    after = game.state()[0]
    assert after.own_names == {W1: "Old Grin"} and after.equipped["weapon"] == W1
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    shown = json.loads(page.read_text(encoding="utf-8"))
    row = next(g for g in shown["gear"] if g["id"] == W1)
    assert row["name"] == "Old Grin" and row["in_use"] and row["count"] == 1
    assert "Sword" not in json.dumps(shown["gear"])
    assert game("unequip", "weapon")[0] == 0
    code, out = game("equip", W1)
    assert code == 0 and "Equipped: Old Grin" in out, out


def test_only_craft_can_name_the_improvement() -> None:
    fields = tools.Craft.model_fields
    assert "improve_weapon" in str(fields["recipe"].description) and set(improve.KINDS) == {
        "improve_weapon",
        "improve_armour",
    }
    assert professions.salvage_held(at("smith", 2, rat_pelt=2, salvage=1).state, DATA) == 3

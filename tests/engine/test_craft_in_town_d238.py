"""MF12.S5b (D-238, ENG-01, ENG-02): a crafter in a town with a job board buys what the pack lacks and makes
something; a failure loses the cheapest materials first. Spec: docs/specs/crafting.md, S5b (J1 to J3)."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import professions, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material, state_view
from pantheon.ui.cli import cards, sheet_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.item_cards import item_card
from pantheon.world.loader import _craft_problems
from tests.conftest import WORLD
from tests.engine.test_magic import force, of
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_weeks import BED, pick, ready, says
from tests.test_session import SUGGEST, Game

_ = force  # The fixture, re-exported for pytest.

# The first recipe of each crafting profession, what a town charges for its materials, and the item made.
FIRST = {
    "alchemist": ("healing_tonic", {"healing_herbs": 2}, 66),
    "smith": ("dagger", {"iron_ore": 2}, 100),
    "leatherworker": ("hide_vest", {"raw_hide": 2}, 134),
    "tailor": ("padded_jerkin", {"linen": 3}, 600),
    "jeweller": ("silver_ring", {"silver_ore": 2}, 600),
    "enchanter": ("ward_charm", {"stairglass": 1}, 1000),
    "scribe": ("rune_lore", {"ink_vellum": 1}, 100),
    "cook": ("trail_rations", {"game_meat": 1}, 25),
}


def worker(profession: str, purse: int = 5_000, level: int = 1, **pack: int) -> Simulation:
    """In Cinder Ford, which has a job board, with this coin and nothing else but this pack."""
    sim = make(profession=profession)
    sim.emit("currency_changed", {"delta_cp": purse - sim.state.purse_cp, "reason": "savings"})
    for item, n in list(sim.state.inventory.items()):
        sim.emit("item_changed", {"item": item, "quantity": -n, "reason": "left at home"})
    for item, n in pack.items():
        sim.emit("item_changed", {"item": item, "quantity": n, "reason": "packed"})
    if level > 1:
        sim.emit("profession_levelled", {"level": level, "cost": 0})
    return turn(sim)


def away(sim: Simulation) -> Simulation:
    sim.state.place = "sunken_stair"
    return sim


# J1: make something in a town with an empty pack.


def test_j1_every_crafting_profession_is_covered() -> None:
    assert set(FIRST) == set(DATA.professions.crafting)


@pytest.mark.parametrize("profession", FIRST)
def test_j1_eng01_an_empty_pack_in_a_town_buys_what_the_first_recipe_needs(
    profession: str, force: Any
) -> None:
    recipe, needs, price = FIRST[profession]
    force(Outcome.SUCCESS)
    sim = worker(profession)
    assert call(sim, "craft", recipe=recipe, reason="work")["made"] == recipe
    assert sim.state.purse_cp == 5_000 - price
    assert sim.state.inventory == {recipe: 1}
    assert [p["delta_cp"] for p in of(sim.events, "currency_changed")] == [-price]  # One payment.
    kinds = [t for t, _ in sim.events]
    assert kinds.index("currency_changed") < kinds.index("check_resolved")  # Before the roll.
    bought = [(p["item"], p["quantity"]) for p in of(sim.events, "item_changed") if p["quantity"] > 0]
    assert bought == [*needs.items(), (recipe, 1)]
    assert_replays(sim)


def test_j1_only_what_is_lacking_is_bought_and_said(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = worker("smith", level=2, iron_ore=1)
    result = call(sim, "craft", recipe="hand_axe", reason="work")
    assert result["bought"] == "2 iron ore, 1 sp" and sim.state.purse_cp == 4_900
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert "-1 silver (bought 2 iron ore)" in said
    full = worker("smith", iron_ore=2)
    assert "bought" not in call(full, "craft", recipe="dagger", reason="work")
    assert full.state.purse_cp == 5_000


def test_j1_eng02_too_little_coin_is_refused_with_the_price_and_changes_nothing() -> None:
    sim = worker("smith", purse=99)
    rng = sim.rng.state()
    said = refused(sim, "craft", recipe="dagger", reason="work")
    assert said == "missing materials: 2 iron_ore (1 sp in this town, and the character has 9 lcp 9 cp)"
    assert not sim.events and sim.rng.state() == rng
    assert call(worker("smith", purse=100), "craft", recipe="dagger", reason="work")["bought"]


def test_j1_what_no_town_has_must_be_in_the_pack(force: Any) -> None:
    said = refused(worker("smith", level=5), "craft", recipe="sword", reason="work")
    assert said.startswith("missing materials: 1 drowned_iron (no town sells that); 4 iron_ore (2 sp in ")
    # A recipe's sword is not bought either, though it has a price.
    said = refused(worker("enchanter", level=5), "craft", recipe="keen_sword", reason="work")
    assert "1 sword (no town sells that)" in said
    force(Outcome.SUCCESS)
    sim = worker("enchanter", level=5, sword=1)
    assert call(sim, "craft", recipe="keen_sword", reason="work")["bought"].startswith("2 stairglass")


def test_j1_away_from_a_board_town_the_pack_must_hold_it_all(force: Any) -> None:
    said = refused(away(worker("smith")), "craft", recipe="dagger", reason="work")
    assert said == "missing materials: 2 iron_ore (1 sp in a town with a job board)"
    force(Outcome.SUCCESS)
    sim = away(worker("smith", iron_ore=2))
    assert call(sim, "craft", recipe="dagger", reason="work")["made"] == "dagger"
    assert sim.state.purse_cp == 5_000


# A week at the trade.


def test_j1_a_week_prices_the_first_try_and_buys_for_both(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = ready(profession="smith", purse=BED + 200)
    assert "iron_ore" not in sim.state.inventory
    row = next(t for t in pick(sim, "trade")["targets"] if t["id"] == "dagger")
    assert row["name"] == "Dagger (1 sp, up to 2 sp in all)"
    assert "You buy the common materials you lack." in pick(sim, "trade")["gives"]
    train = pick(sim, "train")["targets"][0]["id"]
    weeks.spend(sim, f"trade dagger; train {train}")
    assert sim.state.purse_cp == 0 and sim.state.inventory["dagger"] == 3  # One was in the starting pack.
    told = " ".join(of(sim.events, "week_spent")[0]["lines"])
    assert told.count("bought 2 iron ore, 1 sp, and made Dagger") == 2
    assert_replays(sim)


def test_j1_a_weeks_second_try_is_skipped_when_the_purse_is_short(force: Any) -> None:
    force(Outcome.SUCCESS)  # A failure would leave an ore for the second try.
    sim = ready(profession="smith", purse=BED + 199)
    train = pick(sim, "train")["targets"][0]["id"]
    weeks.spend(sim, f"trade dagger; train {train}")
    assert len(of(sim.events, "crafted")) == 1 and sim.state.purse_cp == 99


def test_j1_a_weeks_own_pay_covers_the_materials(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = ready(profession="smith", purse=100)  # The bed takes seven times that.
    train = pick(sim, "train")["targets"][0]["id"]
    assert "short" in says(sim, f"trade dagger; train {train}")
    weeks.spend(sim, "trade dagger; work")
    assert len(of(sim.events, "crafted")) == 1 and sim.state.purse_cp == 0
    broke = ready(profession="smith", purse=0)  # The pay and the bed are level, so nothing is left for ore.
    assert pick(broke, "trade")["off"] == "Smith: you have no materials, and can't pay for any."


# J2: a failure loses the cheapest materials first.


def _loses(profession: str, recipe: str, outcome: Outcome, force: Any, **pack: int) -> dict[str, int]:
    force(outcome)
    sim = worker(profession, level=5, **pack)
    spent: dict[str, int] = call(sim, "craft", recipe=recipe, reason="work")["spent"]
    assert_replays(sim)
    return spent


def test_j2_a_failed_enchanting_loses_glass_and_not_the_sword(force: Any) -> None:
    assert _loses("enchanter", "keen_sword", Outcome.FAILURE, force, sword=1, stairglass=2) == {
        "stairglass": 1
    }
    assert _loses("enchanter", "warded_shirt", Outcome.FAILURE, force, chain_shirt=1, warden_scale=1) == {
        "warden_scale": 1
    }


def test_j2_a_failure_starts_with_the_cheapest(force: Any) -> None:
    pack = {"eel_skin": 3, "raw_hide": 1}  # The recipe names the dearer skins first.
    lost = _loses("leatherworker", "eelskin_coat", Outcome.FAILURE, force, **pack)
    assert lost == {"raw_hide": 1, "eel_skin": 1}


def test_j2_a_success_at_a_cost_wastes_the_cheapest_and_never_gear(force: Any) -> None:
    spare = {"eel_skin": 4, "raw_hide": 2}
    lost = _loses("leatherworker", "eelskin_coat", Outcome.SUCCESS_AT_COST, force, **spare)
    assert lost == {"eel_skin": 3, "raw_hide": 2}
    gear = {"sword": 2, "stairglass": 3}
    lost = _loses("enchanter", "keen_sword", Outcome.SUCCESS_AT_COST, force, **gear)
    assert lost == {"sword": 1, "stairglass": 3}


def test_j2_gear_is_lost_last_even_when_it_is_the_cheapest() -> None:
    recipe = DATA.crafts.recipe_of("keen_sword")
    assert recipe is not None
    cheap = tuple(i.model_copy(update={"value_cp": 1}) if i.id == "sword" else i for i in DATA.items)
    data = DATA.model_copy(update={"items": cheap})
    assert professions._cheapest_first(data, recipe) == ["stairglass", "sword"]


# J3 and the other words.


def test_j3_no_material_says_that_nobody_uses_it() -> None:
    state = worker("smith").state
    for item in (i for i in DATA.items if i.kind == "material"):
        text = cards.as_text(item_card(state, DATA, item))
        assert "No profession uses it" not in text
        improves = DATA.crafts.improve
        assert improves is not None
        if item.id in improves.counts_as_salvage:  # Used, and still worth selling (S5c).
            assert "counts as 1 salvage" in text and "a trader gives you" in text
            continue
        if item.id == improves.part:
            assert "Towns don't sell rare parts" in text
            continue
        used = item.id == improves.salvage or any(item.id in r.inputs for r in DATA.crafts.recipes)
        assert ("a trader gives you" in text) is not used, item.id
        assert ("you buy what you lack" in text) is (item.id in DATA.crafts.town_materials), item.id
        assert ("Towns don't sell it" in text) is (used and item.id not in DATA.crafts.town_materials)
    pelt = DATA.item_of("rat_pelt")
    assert (
        pelt is not None and "16 copper" not in cards.as_text(item_card(state, DATA, pelt)).split("Worth")[1]
    )
    assert "a trader gives you 1 large copper and 6 copper for it" in cards.as_text(
        item_card(state, DATA, pelt)
    )


def test_the_profession_card_says_that_a_town_sells_what_is_missing() -> None:
    state = worker("smith").state
    for job in DATA.professions.crafting:
        text = cards.as_text(sheet_cards.profession_card(state, DATA, job))
        assert "you buy the common materials you don't have as you work" in text
        assert "the cheapest first" in text


def test_the_narrator_is_told_what_craft_buys_before_it_refuses() -> None:
    def told(sim: Simulation) -> str:
        return str(state_view(sim.state, DATA)["trade"]["recipes"][0])

    assert told(worker("smith")) == "dagger: dagger from 2 iron_ore; craft buys 2 iron_ore here for 1 sp"
    assert told(worker("smith", iron_ore=2)) == "dagger: dagger from 2 iron_ore"
    assert "missing materials" in told(worker("smith", purse=0))
    assert "in a town with a job board" in told(away(worker("smith")))
    assert "a trader pays the character half" in due_material(worker("smith").state, WORLD)


def test_a_town_material_must_be_a_material_with_a_price() -> None:
    items = {i.id for i in DATA.items}
    assert _craft_problems(DATA, items) == []
    for wrong in ("sword", "nothing"):
        crafts = DATA.crafts.model_copy(update={"town_materials": (wrong,)})
        problems = _craft_problems(DATA.model_copy(update={"crafts": crafts}), items)
        assert problems == [f"crafts: town_materials names {wrong}, which is no material with a price"]


def test_a_smith_makes_a_dagger_through_the_session_to_a_saved_turn(tmp_path: Path, capsys: Any) -> None:
    """LESSONS engine: a tool is also played once through `session tool`, not only called."""
    game = Game(tmp_path, capsys)
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    game.pick_class_skill()
    assert game("choose", "profession", "smith")[0] == 0
    game.settle_talent()
    game.opening(create=False)
    before = game.state()[0]
    assert "iron_ore" not in before.inventory and before.purse_cp >= 100
    assert game("begin", "I go to the forge and make a dagger.")[0] == 0
    code, out = game("tool", "craft", '{"recipe": "dagger", "reason": "the forge"}')
    assert code == 0 and "2 iron ore, 1 sp" in out, out
    assert game.narrate("The iron took the hammer. <<CHECK>> It cooled on the stone.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and "bought 2 iron ore" in out, out
    after = game.state()[0]
    assert after.purse_cp == before.purse_cp - 100 and after.profession_xp > 0

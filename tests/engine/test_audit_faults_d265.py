"""MF19.S1 (D-265): four faults ChatGPT's audit found, and a home's rooms shown before it is bought."""

from typing import Any

import pytest

from pantheon.engine import companion, gear, home, professions, trust, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.loot import format_cp
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import _home_text
from pantheon.ui.cli.level_page import road
from tests.engine import test_improve_gear_d238 as improving
from tests.engine.test_companion import VALUES, WOLF, fell, someone
from tests.engine.test_craft_in_town_d238 import worker
from tests.engine.test_magic import force, of
from tests.engine.test_rest_skills_regions import DATA, call, refused, turn
from tests.engine.test_trust import PROMISE, VISIT, assert_replays, deed, meet, next_day, who
from tests.engine.test_weeks import BED, grudge, pick, ready

_ = force  # The fixture, re-exported for pytest.


# F1: someone who is gone for good leaves no visit behind that keeps everyone else away.


def lost_with_a_visit_open() -> Simulation:
    """Tam visits, joins, falls and is left behind; Ode has a deed to come about."""
    sim = someone("trusted")
    deed(sim, "help", "You hauled the load for them")
    sim = next_day(sim)
    call(sim, "register_hook", **VISIT)
    sim = turn(sim)
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    sim = turn(sim)
    call(sim, "introduce_npc", name="Ode", role="porter", tier=1, disposition="friendly")
    deed(sim, "help", "You carried her bags", name="Ode")
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="they come")
    fell(sim)
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    return turn(sim)


@pytest.mark.parametrize("given_up", [True, False])
def test_mf19_eng09_a_lost_companions_visit_ends_and_others_may_come(given_up: bool) -> None:
    sim = lost_with_a_visit_open()
    companion.settle(sim)
    assert [h.resolved for h in sim.state.hooks if h.visit] == [False]  # They may still be found.
    if given_up:
        companion.part(sim)
    sim = next_day(sim, 8)
    companion.settle(sim)
    assert who(sim).gone and all(h.resolved for h in sim.state.hooks if h.visit)
    coming = trust.visitor(sim.state)
    assert coming is not None and coming[0].name == "Ode"
    closed = len(of(sim.events, "hook_closed"))
    companion.settle(sim)
    assert len(of(sim.events, "hook_closed")) == closed  # Once.
    assert_replays(sim)


def test_mf19_a_save_left_with_a_dead_persons_visit_is_mended_by_any_commit() -> None:
    sim = lost_with_a_visit_open()
    companion.part(sim)  # As old rules left it: gone, and the visit still open.
    if not who(sim).gone:
        sim = next_day(sim, 8)
        companion._settle(sim, True)
    assert who(sim).gone and any(h.visit and not h.resolved for h in sim.state.hooks)
    sim = turn(sim)
    companion.settle(sim, story=False)
    assert all(h.resolved for h in sim.state.hooks if h.visit)
    assert_replays(sim)


# F2: the same words promised again are another promise.


@pytest.mark.parametrize(("end", "word"), [(True, "friendly"), (False, "wary"), (None, "wary")])
def test_mf19_eng09_a_promise_kept_or_broken_twice_counts_twice(end: bool | None, word: str) -> None:
    sim = meet()
    for loan in ("one", "two"):  # Two loans, the same words promised.
        promise = {**PROMISE, "description": f"Loan {loan}."}
        if end is None:  # Its deadline passes.
            call(sim, "register_hook", **promise, days=2)
            sim = next_day(sim, 3)
        else:
            hook = call(sim, "register_hook", **promise)["hook_id"]
            sim = turn(sim)
            call(sim, "resolve_hook", hook_id=hook, reason="due", kept=end)
        sim = next_day(sim)
    assert len(who(sim).deeds) == 2 and who(sim).trust == (20 if end else -20)
    assert who(sim).disposition == word
    assert_replays(sim)


def test_mf19_one_promise_still_pays_once_and_told_deeds_never_twice() -> None:
    sim = meet()
    hook = call(sim, "register_hook", **PROMISE)["hook_id"]
    sim = turn(sim)
    call(sim, "resolve_hook", hook_id=hook, reason="due", kept=True)
    refused(sim, "resolve_hook", hook_id=hook, reason="due", kept=True)
    told = who(sim).deeds[0].text
    refused(next_day(sim), "remember_deed", npc="Tam", kind="help", deed=told, how="saw")
    assert who(sim).trust == 10


# F3: the road keeps what came, and calls each step what it is.


def gear_rows(sim: Simulation) -> dict[int, str]:
    kinds = {"A rare part for your trade": "part", "Better gear": "find"}
    return {n: kinds[k] for n, said in road(sim.state, DATA) for k in kinds if k.lower() in said.lower()}


@pytest.mark.parametrize(("trade", "kinds"), [("leatherworker", {"part", "find"}), ("smith", {"part"})])
def test_mf19_the_road_of_a_crafter_keeps_what_came_and_foretells_the_rest(
    trade: str, kinds: set[str], force: Any
) -> None:
    force(Outcome.TRIUMPH)
    sim = improving.at(trade, 1, purse=100_000)
    came: dict[int, str] = {}
    roads: list[dict[int, str]] = []  # Before a deed, with the part in hand, and after it is used.
    for level in range(1, 11):
        sim = turn(sim)
        sim.state.level = level
        roads.append(gear_rows(sim))
        got = gear.find(sim, "a won fight")
        if got and level > 1:  # The road starts at Level 2.
            came[level] = "part" if improving.parts(sim) else "find"
        roads.append(gear_rows(sim))
        if improving.parts(sim):
            works = [k for k in gear.works(sim.state, DATA) if gear.above(sim.state, DATA, k)]
            improving.improves(sim, f"improve_{works[0]}")
        roads.append(gear_rows(sim))
    assert set(came.values()) == kinds
    assert roads == [came] * len(roads)
    improving.assert_replays(sim)


def test_mf19_the_road_of_who_finds_gear_is_as_it_was() -> None:
    sim = improving.at("herbalist", 1)
    assert set(gear.levels(sim.state, DATA, 10).values()) == {"find"}


# F4: a week at the trade says what both tries can cost.


def dagger(sim: Simulation) -> str:
    return next(t["name"] for t in pick(sim, "trade")["targets"] if t["id"] == "dagger")


@pytest.mark.parametrize(("spare", "tries", "left"), [(199, 1, 99), (200, 2, 0)])
def test_mf19_eng01_the_week_names_the_price_of_both_tries(
    spare: int, tries: int, left: int, force: Any
) -> None:
    force(Outcome.SUCCESS)
    sim = ready(profession="smith", purse=BED + spare)
    assert dagger(sim) == "Dagger (1 sp, up to 2 sp in all)"
    assert "If your coin runs short, you stop after one." in pick(sim, "trade")["gives"]
    train = pick(sim, "train")["targets"][0]["id"]
    weeks.spend(sim, f"trade dagger; train {train}")
    assert len(of(sim.events, "crafted")) == tries and sim.state.purse_cp == left


@pytest.mark.parametrize(
    ("ore", "said"),
    [
        (1, "Dagger (5 lcp, up to 1 sp 5 lcp in all)"),
        (2, "Dagger (up to 1 sp in all)"),
        (3, "Dagger (up to 1 sp in all)"),  # One more is lost at a cost.
        (4, "Dagger (up to 5 lcp in all)"),
        (5, "Dagger"),
    ],
)
def test_mf19_ore_in_the_pack_lowers_both_prices(ore: int, said: str) -> None:
    sim = ready(profession="smith", purse=BED + 500)
    sim.emit("item_changed", {"item": "iron_ore", "quantity": ore, "reason": "packed"})
    assert dagger(sim) == said


def test_mf19_a_week_cut_short_has_one_try_and_one_price() -> None:
    sim = ready(profession="smith", purse=BED + 200)
    grudge(sim, 2)  # They arrive in two days.
    assert dagger(sim) == "Dagger (1 sp for materials)"
    assert "you stop after one" not in pick(sim, "trade")["gives"]


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("ore", range(6))
def test_mf19_no_outcome_costs_more_than_the_price_said(outcome: Outcome, ore: int, force: Any) -> None:
    force(outcome)
    sim = worker("smith", purse=5_000, **({"iron_ore": ore} if ore else {}))
    recipe = DATA.crafts.recipe_of("dagger")
    assert recipe is not None
    most = professions.most_cost(sim.state, DATA, recipe, 2)
    for _ in range(2):
        call(sim, "craft", recipe="dagger", reason="work")
        sim = turn(sim)
    assert 5_000 - sim.state.purse_cp <= most


def test_mf19_an_improvement_with_one_rare_part_can_only_be_tried_again_after_a_failure(force: Any) -> None:
    sim = improving.at("smith", 3, purse=5_000, hand_axe=1, rare_part=1)
    recipe = professions.named_recipe(sim.state, DATA, "improve_weapon")
    assert recipe is not None
    one, most = (professions.most_cost(sim.state, DATA, recipe, n) for n in (1, 2))
    force(Outcome.FAILURE)
    for _ in range(2):
        improving.improves(sim)
        sim = turn(sim)
    assert 0 < one < 5_000 - sim.state.purse_cp == most < 2 * one


# F5: what a home could hold is read before it is bought.


def test_mf19_the_home_offer_lists_every_room_with_its_price() -> None:
    sim = worker("smith")
    offer = home.screen(sim.state, DATA)
    assert offer is not None and "buy" in offer
    rooms = DATA.home.rooms  # type: ignore[union-attr]
    assert [(r["name"], r["price"]) for r in offer["could"]] == [
        (r.name, format_cp(r.cost_cp)) for r in rooms
    ]
    assert all(r["gives"] for r in offer["could"])
    text = "\n".join(_home_text(sim.state, DATA, "home"))
    assert all(r["name"] in text and r["price"] in text and r["gives"] in text for r in offer["could"])

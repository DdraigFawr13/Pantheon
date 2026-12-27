"""D-197 (docs/specs/talents-rework.md): an offer whose Talents all work, and Talents that do something."""

from typing import Any

import pytest

from pantheon.engine import talent_draw, talents, tools
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import _trade_view
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import OUTSIDE_KINDS, Talent
from tests.engine import one_talent
from tests.engine.test_affinity_rite import _choices, made
from tests.engine.test_magic import DATA, RULES, fight, force, move, of

_ = force  # The fixture, re-exported for pytest.
assert DATA.talents is not None
FIGHT_KINDS = ("once", "jump", "shade", "second_wind", "foresight", "wild")
CANON = {t.id: t for t in DATA.talents.talents}


def _classed(seed: int, cls: str) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
    create_character(sim, CharacterChoices(**{**_choices().__dict__, "ruleset": "classes"}))
    choose_class(sim, cls)
    return sim


def _holding(talent: str, *skills: str, profession: str = "herbalist", name: str = "Mine") -> Simulation:
    """An affinity character with this Talent and these skills, on day 1."""
    sim = made(3)
    choose_profession(sim, profession)
    for skill in skills:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    sim.emit("talent_offered", {"options": [talent], "draw": talent_draw.DRAW})
    talents.choose_talent(sim, talent)
    talents.name_talent(sim, name)
    return sim


def _next_turn(sim: Simulation, days: int = 0) -> None:
    if days:
        sim.emit("time_advanced", {"minutes": days * 1440, "span": "days", "reason": "test"})
    sim.turn += 1
    sim.counts = {}  # type: ignore[attr-defined]


# The offer --------------------------------------------------------------------------------------------------


def _check_offer(sim: Simulation) -> None:
    offered = [CANON[t] for t in sim.state.talent_offers]
    assert len({t.id for t in offered}) == 3 and len({t.kind for t in offered}) == 3
    outside = [t.kind in OUTSIDE_KINDS for t in offered]
    assert True in outside and False in outside
    skills = talent_draw.in_reach(sim.state, DATA)
    assert skills is not None
    for t in offered:
        assert t.offered and talent_draw.fits(sim.state, DATA, t), t.id
        assert talent_draw.works(DATA, t, skills), t.id


@pytest.mark.usefixtures("before_unique")
def test_d197_every_offer_has_one_for_fights_one_for_outside_and_all_three_work() -> None:
    for seed in range(1, 61):
        sim = made(seed)
        talents.ensure_talent_offer(sim)
        _check_offer(sim)
    for seed, cls in enumerate([c.id for c in DATA.classes] * 2, start=1):
        sim = _classed(seed, cls)
        sim.state.talent_offers = []
        talents.offer_talents(sim)
        _check_offer(sim)


def test_d197_works_reads_skill_forms_not_only_affinities() -> None:
    """The measured fault: a Bolt Talent offered to someone with no Bolt."""
    skills = {s.id: s for s in DATA.skills}
    bolt = next(s for s in DATA.skills if s.form == "bolt" and s.affinity == "flame")
    shape = next(s for s in DATA.skills if s.form == "shape")
    assert skills and talent_draw.works(DATA, CANON["forked_path"], [bolt])
    assert not talent_draw.works(DATA, CANON["forked_path"], [shape])
    mend = next(s for s in DATA.skills if s.form == "mend")
    assert talent_draw.works(DATA, CANON["steady_mender"], [mend])
    assert not talent_draw.works(DATA, CANON["steady_mender"], [bolt])


@pytest.mark.usefixtures("before_unique")
def test_d197_an_unpicked_offer_from_an_older_draw_is_drawn_again_once() -> None:
    sim = made(4)
    sim.emit("talent_offered", {"options": ["watchful_step", "second_wind", "steady_mender"]})
    assert talents.stale(sim.state) and talents.due(sim.state)
    start = len(sim.events)
    talents.ensure_talent_offer(sim)
    talents.ensure_talent_offer(sim)
    assert len(of(sim.events[start:], "talent_offered")) == 1
    _check_offer(sim)
    talents.choose_talent(sim, sim.state.talent_offers[0])
    assert not talents.due(sim.state)
    assert replay(sim.events) == sim.state


def test_d197_a_talent_set_aside_is_never_drawn() -> None:
    assert DATA.talents is not None
    aside = CANON["far_eye"].model_copy(update={"offered": False})
    pool = tuple(aside if t.id == "far_eye" else t for t in CANON.values())
    data = DATA.model_copy(update={"talents": DATA.talents.model_copy(update={"talents": pool})})
    assert "far_eye" in {t.id for t in talent_draw.eligible(made(5).state, DATA)}
    assert "far_eye" not in {t.id for t in talent_draw.eligible(made(5).state, data)}


def test_d197_the_same_seed_draws_the_same_offer() -> None:
    assert made(9).state.talent_offers == made(9).state.talent_offers


# Refund -----------------------------------------------------------------------------------------------------


def _water(form: str) -> str:
    return next(
        s.id for s in DATA.skills if s.affinity == "tide" and s.form == form and s.pool == "mana" and s.cost
    )


@pytest.mark.parametrize(("outcome", "back"), [(Outcome.FAILURE, True), (Outcome.SUCCESS_AT_COST, False)])
def test_d197_a_failed_water_skill_gives_its_cost_back(force: Any, outcome: Outcome, back: bool) -> None:
    bolt = _water("bolt")
    sim = _holding("tide_thrift", bolt)
    fight(sim, "strike", "strike")
    force(outcome)
    done = move(sim, move="attack", target="f1", skill=bolt)
    spent = of(done["events"], "skill_spent")[0]["cost"]
    assert spent > 0
    assert (sim.state.mana_spent == 0) is back  # The exchange's own regain covers less than the cost.
    assert bool(of(done["events"], "skill_refunded")) is back
    if back:
        assert "comes back" in done["result"]["summary"]
        assert any("mana back" in line for line in ledger_lines(sim.events, DATA))
    assert replay(sim.events) == sim.state


def test_d197_a_refund_is_for_its_own_affinity_only(force: Any) -> None:
    bolt = next(s.id for s in DATA.skills if s.affinity == "flame" and s.form == "bolt" and s.pool == "mana")
    sim = _holding("tide_thrift", bolt)
    fight(sim, "strike", "strike")
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", skill=bolt)
    assert not of(done["events"], "skill_refunded") and sim.state.mana_spent > 0


# Cure -------------------------------------------------------------------------------------------------------


def _mend(sim: Simulation) -> Any:
    args = {"skill": MEND, "purpose": "mend", "target": "self", "stat": "resolve", "challenge_tier": 1}
    return apply_tool(sim, "cast", args)


MEND = next(s.id for s in DATA.skills if s.form == "mend" and s.tier <= 1 and s.pool == "mana")
HURT = {"stat": "agility", "amount": 5, "reason": "a fall"}


def test_d197_a_clean_mend_cures_an_injury_once_a_week_even_at_full_hp(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = _holding("steady_mender", MEND)
    refused = _mend(sim)
    assert not refused.accepted and "HP is full" in refused.reason
    sim.emit("injury_gained", HURT)
    sim.emit("injury_gained", HURT)
    done = _mend(sim)
    assert done.accepted, done.reason
    assert len(sim.state.injuries) == 1 and "injury_cured" in done.data
    _next_turn(sim, days=1)
    refused = _mend(sim)  # A second Injury waits for the week.
    assert not refused.accepted and len(sim.state.injuries) == 1
    _next_turn(sim, days=6)
    assert _mend(sim).accepted and not sim.state.injuries
    assert replay(sim.events) == sim.state


def test_d197_a_mend_that_is_not_clean_cures_nothing(force: Any) -> None:
    force(Outcome.SUCCESS_AT_COST)
    sim = _holding("steady_mender", MEND)
    sim.emit("injury_gained", HURT)
    assert _mend(sim).accepted
    assert len(sim.state.injuries) == 1 and one_talent.held(sim.state).cured_on is None


# Work -------------------------------------------------------------------------------------------------------


def test_d197_green_thumb_chooses_a_find_and_others_may_not(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = _holding("green_thumb")
    assert _trade_view(sim.state, DATA)["trade"]["finds"] == ["healing_herbs", "glowcap"]
    over = apply_tool(sim, "gather", {"reason": "herbs", "want": ["glowcap", "glowcap"]})
    assert not over.accepted
    wrong = apply_tool(sim, "gather", {"reason": "herbs", "want": ["iron_ore"]})
    assert not wrong.accepted and "iron_ore" in wrong.reason
    assert apply_tool(sim, "gather", {"reason": "herbs", "want": ["glowcap"]}).accepted
    found = [p for p in of(sim.events, "item_changed") if p["item"] == "glowcap"]
    assert sum(p["quantity"] for p in found) == 1
    other = _holding("light_feet")
    assert "finds" not in _trade_view(other.state, DATA)["trade"]
    assert not apply_tool(other, "gather", {"reason": "herbs", "want": ["glowcap"]}).accepted


def test_d197_green_thumb_is_not_offered_to_a_trade_that_does_not_gather() -> None:
    sim = made(3)
    sim.state.affinities = {"growth": 1}
    for trade, offered in (("herbalist", True), ("smith", False)):
        sim.state.profession = trade
        assert ("green_thumb" in {t.id for t in talent_draw.eligible(sim.state, DATA)}) is offered


@pytest.mark.parametrize(("talent", "lost", "finds"), [("sure_hands", 0, 1), ("light_feet", 1, 0)])
def test_d197_sure_hands_wastes_nothing(force: Any, talent: str, lost: int, finds: int) -> None:
    force(Outcome.FAILURE)
    sim = _holding(talent)
    assert apply_tool(sim, "gather", {"reason": "herbs"}).accepted
    assert sum(p["quantity"] for p in of(sim.events, "item_changed") if p["reason"] == "gathered") == finds
    smith = _holding(talent, profession="alchemist")
    recipe = next(r for r in DATA.crafts.recipes if r.profession == "alchemist" and r.level == 1)
    for item, n in recipe.inputs.items():
        smith.emit("item_changed", {"item": item, "quantity": n, "reason": "bought"})
    start = len(smith.events)
    assert apply_tool(smith, "craft", {"recipe": recipe.id, "reason": "work"}).accepted
    used = -sum(p["quantity"] for p in of(smith.events[start:], "item_changed"))
    assert (used > 0) is (lost > 0)


# Gifts ------------------------------------------------------------------------------------------------------


def test_d197_lucky_pockets_serves_open_find_or_cross_and_nothing_else() -> None:
    for purpose in ("open", "find", "cross"):
        sim = _holding("lucky_pockets")
        args = {"skill": "gift", "purpose": purpose, "target": "the gate", "stat": "agility"}
        done = apply_tool(sim, "cast", {**args, "challenge_tier": 1})
        assert done.accepted, done.reason
        again = apply_tool(sim, "cast", {**args, "challenge_tier": 1})
        assert not again.accepted
    sim = _holding("lucky_pockets")
    sim.emit("effect_applied", {"kind": "damage", "amount": 5, "source": "hazard:x", "reason": "x"})
    args = {"skill": "gift", "purpose": "mend", "target": "self", "stat": "resolve", "challenge_tier": 1}
    refused = apply_tool(sim, "cast", args)
    assert not refused.accepted and "open, find or cross" in refused.reason


def test_d197_no_offered_talent_is_only_a_number() -> None:
    """Morgan, 2026-12-23: "not just straight numbers all the time". The kinds that only add or discount."""
    plain = {"discount", "purpose_bonus", "wounded_power", "study_bonus", "tradecraft"}
    assert {t.id for t in CANON.values() if t.offered and t.kind in plain} == set()


def test_d197_every_new_kind_reads_and_grows() -> None:
    for kind in ("refund", "cure", "choose_find", "no_waste", *FIGHT_KINDS):
        chosen: Talent = next(t for t in CANON.values() if t.kind == kind)
        assert talents.rule(kind, chosen.params)
        assert "Grows:" in talents.growth_words(kind, DATA)
    assert tools.GatherArgs(reason="x").want == []

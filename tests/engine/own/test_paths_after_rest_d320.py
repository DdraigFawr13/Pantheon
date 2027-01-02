"""MF22.S12 (D-320): a skill learned between a full rest and the next fight or day can be used straight away,
although it starts a third path."""

from collections import Counter
from typing import Any

import pytest

from pantheon.engine import lessons, own_paths
from pantheon.engine.progression import carry_paths, pick_skill
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.skill_cards import offer_text
from tests.engine.own.test_paths import carried, learn
from tests.engine.test_magic import DATA, character, fight, force, move
from tests.engine.test_own import CANON, awake
from tests.engine.test_play_types_outside import do
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

THIRD = "mana_shield"  # Of Mana You Pour In, which two paths of other affinities leave no room for.


def two_paths(*more: str) -> Simulation:
    """Two paths known, with an offer of a skill on a third still to come."""
    sim = awake("slip_away", "stoop", *more)
    sim.emit("affinity_woke", {"affinity": "arcane", "value": 25, "rank": 2, "reason": "rite"})
    sim.state.affinity_values["arcane"] = 25
    return sim


def rest(sim: Simulation) -> dict[str, Any]:
    sim.rested, sim.call_counts = False, Counter()
    return do(sim, "advance_time", span="rest", reason="sleep")["result"]


def offered(sim: Simulation) -> Simulation:
    sim.emit("skill_offers_cleared", {})
    sim.emit("skill_offered", {"level": 0, "options": [THIRD], "taught": True, "rest": True})
    return sim


def test_d320_a_skill_picked_after_a_rest_is_used_straight_away(force: Any) -> None:
    """As in the run `Stair`: two paths known, a full rest, a pick on a third path, the swap, the use."""
    sim = two_paths()
    assert "paths" not in rest(sim)
    offered(sim)
    start = len(sim.events)
    pick_skill(sim, THIRD)
    third = own_paths.path_of(DATA, next(s for s in DATA.skills if s.id == THIRD))
    assert third is not None and third.id not in carried(sim)
    assert any("which 2 paths to carry" in line for line in ledger_lines(sim.events[start:], DATA))
    page = own_paths.screen(sim.state, DATA)
    assert page is not None and page["open"]
    carry_paths(sim, ["hidden", third.id])
    assert carried(sim) == ["hidden", third.id]
    fight(sim, "strike", foes=(BRUTE,))
    move(armed(sim), move="guard", skill=THIRD)
    with pytest.raises(Rejected, match="at the end of a full rest"):
        carry_paths(sim, ["hidden", "momentum"])


def test_d320_a_save_that_learned_before_this_rule_may_swap_too() -> None:
    """`Stair` picked Mana Shield on the old rules, so its log holds the rest and the pick and no more."""
    sim = offered(two_paths())
    events = [
        *sim.events,
        ("time_advanced", {"minutes": 600, "span": "rest", "reason": "sleep"}),
        ("time_advanced", {"minutes": 60, "span": "hours", "reason": "a plan"}),
        ("skill_gained", {"skill": THIRD, "rank": 1, "rarity": "common", "from_offer": True}),
    ]
    sim.state = replay(events)
    assert not sim.state.own_swap
    page = own_paths.screen(sim.state, DATA)
    assert page is not None and page["open"]
    carry_paths(sim, ["hidden", "momentum"])


def test_d320_the_window_closes_with_a_fight_and_with_the_day() -> None:
    for close in ("fight", "day"):
        sim = offered(two_paths())
        rest(sim)
        if close == "fight":
            fight(sim, "strike", foes=(BRUTE,))
        else:
            sim.emit("time_advanced", {"minutes": 1440, "span": "day", "reason": "a walk"})
        start = len(sim.events)
        learn(sim, THIRD)
        assert not any(t == "own_swap_opened" for t, _ in sim.events[start:])
        page = own_paths.screen(sim.state, DATA)
        assert page is not None and not page["open"], close
        with pytest.raises(Rejected, match="at the end of a full rest"):
            carry_paths(sim, ["hidden", "momentum"])


def test_d320_a_lesson_after_a_rest_opens_the_choice_and_says_so(monkeypatch: Any) -> None:
    monkeypatch.setattr(lessons, "refusal", lambda state, data: "")
    sim = two_paths()
    sim.emit("currency_changed", {"delta_cp": 100_000, "reason": "a purse"})
    assert "paths" not in lessons.learn(sim, THIRD)  # No rest has just ended.
    sim = two_paths()
    sim.emit("currency_changed", {"delta_cp": 100_000, "reason": "a purse"})
    rest(sim)
    sim.emit("skill_offers_cleared", {})  # A skill on offer is not for sale.
    said = lessons.learn(sim, THIRD)
    assert "which 2 paths to carry" in said["paths"] and sim.state.own_swap


def test_d320_the_card_says_before_the_pick_that_a_path_is_missing() -> None:
    def first(sim: Simulation, skill: str = THIRD) -> str:
        return str(offer_text(sim.state, DATA, skill)["about"]["does"][0])

    sim = two_paths()
    assert first(sim).startswith("You can't use this at first.") and "after your next full rest" in first(sim)
    rest(sim)
    assert first(sim).startswith("To use this, change your paths.") and "until your next fight" in first(sim)
    assert "path" not in first(sim, "unseen_strike")  # Hidden is carried.
    one = awake("slip_away")
    one.emit("affinity_woke", {"affinity": "arcane", "value": 25, "rank": 2, "reason": "rite"})
    assert not first(one).startswith(("You can't use", "To use this"))  # There is room for its path.


def test_d320_old_states_load_and_class_characters_choose_nothing() -> None:
    sim = two_paths()
    old = sim.state.model_dump()
    del old["rest_over"]
    assert GameState.model_validate(old).rest_over is False
    plain = character("unseen", "stoop", rules=CANON)
    rest(plain)
    assert own_paths.may_choose(plain.state, DATA) is False
    with pytest.raises(Rejected, match="more than 2 paths"):
        carry_paths(plain, ["hidden", "momentum"])

"""D-009's skill-rank Injury (M3.5 item 6; D-115 Assumed): "-10 to one stat, or -1 rank to one skill".

An Injury from overspending a skill takes 1 rank from that skill when it has rank 2 or more; otherwise, and
for Reckonings and Breakings, it stays the stat form. A cure gives the rank back, up to the skill's cap.
"""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import injury_text, ledger_lines
from tests.engine.test_backlash import fixed_roll, overspent
from tests.engine.test_magic import HOUND, character, fight, force, move, of

__all__ = ["force"]


def _overspent_bolt(
    monkeypatch: pytest.MonkeyPatch, force: Any, rank: int
) -> tuple[Simulation, dict[str, Any]]:
    sim = character("spark_bolt")
    sim.emit("skill_gained", {"skill": "spark_bolt", "rank": rank, "rarity": "common"})
    sim.emit("affinity_raised", {"affinity": "storm", "rank": 3})
    fight(sim, "strike", foes=(HOUND,))
    overspent(sim, "mana", 5, 20)
    fixed_roll(monkeypatch, sim, 30)  # At or below the 40 % chance: an Injury.
    force(Outcome.FAILURE)
    return sim, move(sim, move="attack", target="f1", skill="spark_bolt", overspend=True)


def _folded(sim: Simulation) -> bool:
    """The events alone rebuild the ranks and Injuries (fight helpers set pools by hand)."""
    again = replay(sim.events)
    return again.skills == sim.state.skills and again.injuries == sim.state.injuries


def test_d009_skill_rank_injury_overspending_a_rank_2_skill_costs_a_rank(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, done = _overspent_bolt(monkeypatch, force, 2)
    [injury] = of(done["events"], "injury_gained")
    assert injury == {"stat": "", "skill": "spark_bolt", "amount": 1, "reason": "overspending spark_bolt"}
    assert sim.state.skills["spark_bolt"] == 1
    assert sim.state.injuries[0].skill == "spark_bolt"
    assert _folded(sim)


def test_d009_skill_rank_injury_a_rank_1_skill_keeps_the_stat_form(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, done = _overspent_bolt(monkeypatch, force, 1)
    [injury] = of(done["events"], "injury_gained")
    assert injury["stat"] and injury.get("skill", "") == ""
    assert sim.state.skills["spark_bolt"] == 1


def test_d009_skill_rank_injury_a_cure_gives_the_rank_back(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, _ = _overspent_bolt(monkeypatch, force, 2)
    apply_tool(sim, "end_fight", {"reason": "they fled"})
    sim.emit("currency_changed", {"delta_cp": 20_000, "reason": "set the purse"})
    result = apply_tool(sim, "cure_injury", {"healer": "shrine_priest", "reason": "poultices"})
    assert result.accepted, result.reason
    assert result.data["skill"] == "spark_bolt" and result.data["restored"] == 1
    assert sim.state.skills["spark_bolt"] == 2 and sim.state.injuries == []
    assert _folded(sim)


def test_d009_skill_rank_injury_a_cure_never_lifts_a_rank_past_its_cap(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, _ = _overspent_bolt(monkeypatch, force, 2)
    apply_tool(sim, "end_fight", {"reason": "they fled"})
    sim.emit(
        "skill_gained", {"skill": "spark_bolt", "rank": 2, "rarity": "common"}
    )  # Trained back meanwhile.
    sim.emit("currency_changed", {"delta_cp": 20_000, "reason": "set the purse"})
    result = apply_tool(sim, "cure_injury", {"healer": "shrine_priest", "reason": "poultices"})
    assert result.accepted, result.reason
    assert result.data["restored"] == 0 and sim.state.skills["spark_bolt"] == 2  # Tier 1's cap is 2.
    assert sim.state.injuries == []


def test_d009_skill_rank_injury_shows_on_the_sheet_and_ledger(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, _ = _overspent_bolt(monkeypatch, force, 2)
    assert injury_text(sim.state.injuries[0], {}) == "spark_bolt -1 rank"
    assert any("Injury:" in line and "spark_bolt -1 rank" in line for line in ledger_lines(sim.events))


def test_d009_skill_rank_injury_old_stat_injuries_still_replay() -> None:
    sim = character()
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "an old save"})
    assert sim.state.injuries[0].skill == "" and replay(sim.events) == sim.state

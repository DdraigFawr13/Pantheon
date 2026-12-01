"""Magic S4: backlash on overspending (docs/specs/magic.md J6, A8; D-009 amended by D-056).

The backlash d100 is fixed per test, so each band is tested, not the dice. The skills are S1's fixtures.
"""

import math
from typing import Any

import pytest

from pantheon.engine import magic
from pantheon.engine.checks import Outcome
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from tests.engine.test_magic import HOUND, character, fight, force, move, of

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def overspent(sim: Simulation, pool: str, cost: int, percent: int) -> None:
    """Leave the pool so that paying `cost` overspends it by exactly `percent` of its maximum."""
    maximum = sim.state.max_mana if pool == "mana" else sim.state.max_stamina
    over = maximum * percent // 100
    assert math.ceil(over * 100 / maximum) == percent, "pick a percent the maximum divides"
    setattr(sim.state, f"{pool}_spent", maximum + over - cost)


def fixed_roll(monkeypatch: pytest.MonkeyPatch, sim: Simulation, value: int) -> None:
    """Fix the combat stream's d100 (the backlash roll); every other roll stays seeded."""
    real = RngStreams.roll

    def roll(rng: RngStreams, stream: str, sides: int) -> int:
        return value if (stream, sides) == ("combat", 100) else real(rng, stream, sides)

    monkeypatch.setattr(RngStreams, "roll", roll)


def bolt(monkeypatch: pytest.MonkeyPatch, force: Any, roll: int) -> tuple[Simulation, dict[str, Any]]:
    """Spark Bolt (mana 5) overspent by 20 % (chance 40, D-009's 2 per 1 %), with the backlash roll fixed."""
    sim = fight(character("spark_bolt"), "strike", foes=(HOUND,))
    overspent(sim, "mana", 5, 20)
    fixed_roll(monkeypatch, sim, roll)
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", skill="spark_bolt", overspend=True)
    return sim, done


def test_d056_backlash_bands_keep_d009_injury_odds_injury_at_or_below_the_chance(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    _, done = bolt(monkeypatch, force, 30)
    [rolled] = of(done["events"], "backlash_rolled")
    assert rolled == {
        "skill": "spark_bolt",
        "pool": "mana",
        "stat": "intellect",
        "percent": 20,
        "chance": 40,
        "roll": 30,
        "row": "injury",
        "amount": 0,
    }
    assert len(of(done["events"], "injury_gained")) == 1
    assert done["result"]["backlash"] == "injury"
    assert not of(done["events"], "overspend_rolled")


def test_d056_backlash_bands_keep_d009_injury_odds_hp_loss_just_above(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, done = bolt(monkeypatch, force, 55)
    [rolled] = of(done["events"], "backlash_rolled")
    assert rolled["row"] == "hp_loss"  # 55 - 40 = 15, the top of the hp_loss rows.
    assert rolled["amount"] == math.ceil(sim.state.max_hp * 10 / 100)
    lost = [p for p in of(done["events"], "effect_applied") if p["source"] == "backlash"]
    assert lost == [
        {
            "kind": "damage",
            "amount": rolled["amount"],
            "source": "backlash",
            "reason": "backlash from spark_bolt",
        }
    ]
    assert not of(done["events"], "injury_gained")


def test_d056_backlash_bands_keep_d009_injury_odds_none_past_the_band(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, done = bolt(monkeypatch, force, 90)
    [rolled] = of(done["events"], "backlash_rolled")
    assert rolled["row"] == "none" and rolled["amount"] == 0
    assert not of(done["events"], "injury_gained")
    assert not [p for p in of(done["events"], "effect_applied") if p["source"] == "backlash"]
    assert sim.state.strains == {} and not sim.state.exhausted


def test_d056_backlash_hp_loss_never_drops_the_character(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim = fight(character("spark_bolt"), "guard", foes=(HOUND,))
    sim.state.wounds = sim.state.max_hp - 1
    overspent(sim, "mana", 5, 20)
    fixed_roll(monkeypatch, sim, 50)
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", skill="spark_bolt", overspend=True)
    [rolled] = of(done["events"], "backlash_rolled")
    assert rolled["row"] == "hp_loss" and rolled["amount"] == 0
    assert not [p for p in of(done["events"], "effect_applied") if p["source"] == "backlash"]
    assert sim.state.hp == 1 and not sim.state.downed


def test_d056_backlash_stamina_strain_lowers_the_moves_stat_until_a_rest(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    """Stamina overspending rolls the same table; strain is -5 to the move's stat, shown in every preview."""
    sim = fight(character("iron_strike"), "guard", foes=(HOUND,))
    overspent(sim, "stamina", 5, 20)
    fixed_roll(monkeypatch, sim, 60)  # 60 - 40 = 20: strain.
    force(Outcome.FAILURE)
    args = {"move": "attack", "target": "f1", "skill": "iron_strike", "stat": "vigor", "overspend": True}
    done = move(sim, **args)
    [rolled] = of(done["events"], "backlash_rolled")
    assert (rolled["pool"], rolled["stat"], rolled["row"]) == ("stamina", "vigor", "strain")
    assert rolled["strain"] == -5
    assert sim.state.strains == {"vigor": -5}
    look = {"move": "attack", "target": "f1", "stat": "vigor"}
    strained = check_preview(sim.state, sim.rules.data, look).chance
    rested = check_preview(sim.state.model_copy(update={"strains": {}}), sim.rules.data, look).chance
    assert strained is not None and rested is not None and rested - strained == 5
    found = magic.bonuses(sim.state, sim.rules.data, None, "attack", "f1", stat="vigor")
    assert ("Strain", -5) in found
    assert not magic.bonuses(sim.state, sim.rules.data, None, "attack", "f1", stat="agility")
    assert replay(sim.events).strains == {"vigor": -5}  # The pool was set by hand, so compare only this.


def test_d056_backlash_strain_stops_at_minus_fifteen(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim = fight(character("spark_bolt"), "guard", foes=(HOUND,))
    fixed_roll(monkeypatch, sim, 60)
    force(Outcome.FAILURE)
    for _ in range(4):
        sim.state.cooldowns = {}
        overspent(sim, "mana", 5, 20)
        sim.state.fight.foes[0].hits_left = 9  # type: ignore[union-attr]
        move(sim, move="attack", target="f1", skill="spark_bolt", overspend=True)
    assert sim.state.strains == {"intellect": -15}


def test_d056_backlash_exhausted_stops_pool_regen_until_a_full_rest(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, done = bolt(monkeypatch, force, 75)  # 75 - 40 = 35: exhausted.
    assert of(done["events"], "backlash_rolled")[0]["row"] == "exhausted"
    assert sim.state.exhausted
    ended = of(done["events"], "exchange_ended")
    assert ended and ended[-1]["mana_regen"] == 0 and ended[-1]["stamina_regen"] == 0
    assert replay(sim.events).exhausted


def test_d056_backlash_a_full_rest_clears_strain_and_exhausted(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim, _ = bolt(monkeypatch, force, 75)
    sim.state.strains = {"intellect": -5}
    sim.state.fight = None
    assert apply_tool(sim, "advance_time", {"span": "short_rest", "reason": "a breather"}).accepted
    assert sim.state.exhausted and sim.state.strains  # A short rest ends nothing that lasts until a rest.
    assert apply_tool(sim, "advance_time", {"span": "rest", "reason": "slept"}).accepted
    assert sim.state.strains == {} and not sim.state.exhausted


def test_d056_backlash_alone_is_reason_enough_to_rest(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim, _ = bolt(monkeypatch, force, 90)
    sim.state.fight = None
    sim.state.wounds = sim.state.mana_spent = sim.state.stamina_spent = 0
    sim.state.cooldowns = {}
    sim.state.exhausted = True
    before = len(sim.events)
    assert apply_tool(sim, "advance_time", {"span": "rest", "reason": "slept"}).accepted
    assert [p for p in of(sim.events[before:], "effect_applied") if p["source"] == "rest"]
    assert not sim.state.exhausted


def test_d056_backlash_shows_on_the_ledger(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    from pantheon.ui.cli.app import ledger_lines

    sim, done = bolt(monkeypatch, force, 75)
    lines = ledger_lines(done["events"], sim.rules.data)
    flavour = sim.rules.data.backlash.flavour["storm"]  # type: ignore[union-attr]
    assert (
        f"[bold]Backlash[/bold] from Spark Bolt (20% over, 40% Injury risk, rolled 75): {flavour} "
        "No pool regen in fights until a full rest."
    ) in lines


def test_d056_backlash_shows_on_the_sheet_and_to_the_narrator(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    from rich.console import Console

    from pantheon.narrator.assemble import state_view
    from pantheon.ui.cli.app import sheet
    from tests.engine.test_magic import WORLD

    sim, _ = bolt(monkeypatch, force, 75)
    sim.state.strains = {"intellect": -5}
    view = state_view(sim.state, sim.rules.data)
    assert view["strains"] == {"intellect": -5} and view["exhausted"] is True
    console = Console(width=120, record=True)
    console.print(sheet(sim.state, WORLD))
    assert "Backlash until a full rest: intellect -5, exhausted" in console.export_text()

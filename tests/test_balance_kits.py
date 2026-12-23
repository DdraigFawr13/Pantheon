"""The affinity play types hold in the real engine (docs/specs/play-types.md, balance; D-180)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SEEDS = 20  # The full report uses 200 (docs/playtests/kits-*.md).


@pytest.fixture
def kits(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("balance_sim", "balance_kits"):  # Another test may have loaded the first by its path.
        monkeypatch.delitem(sys.modules, name, raising=False)
    found = importlib.import_module("balance_kits")
    monkeypatch.setitem(sys.modules, "balance_kits", found)
    return found


def test_frost_kits_hold(kits: Any) -> None:
    rules = kits.bench.load_rules()
    rows = {k.name: kits.measure(rules, k, SEEDS) for k in kits.KITS if k.affinity == "frost"}
    assert set(rows) == {
        "Frost today", "Icebreaker", "Icicle Rack", "Long Freeze", "Cold Shell", "Cold Shell, Common",
    }  # fmt: skip
    frost = [k for k in kits.KITS if k.name in rows]
    wrong = {k.name: kits.problems(k, rows[k.name], rows["Frost today"]) for k in frost}
    assert wrong["Icebreaker"] == wrong["Long Freeze"] == [], rows
    # The Icicle Rack's one lead over today is about 2 points against an elite (1,000 seeds), too small for 20
    # seeds to show, so only its wins are held here; the 200-seed report holds the rest.
    assert [w for w in wrong["Icicle Rack"] if w.startswith("wins")] == [], rows


@pytest.mark.parametrize(("affinity", "size"), [("tide", 6), ("spirit", 7)])
def test_water_and_spirit_kits_hold(kits: Any, affinity: str, size: int) -> None:
    rules = kits.bench.load_rules()
    mine = [k for k in kits.KITS if k.affinity == affinity and not k.aside]
    rows = {k.name: kits.measure(rules, k, SEEDS) for k in mine}
    (today,) = (rows[k.name] for k in mine if k.today)
    assert len(mine) == size
    wrong = {k.name: kits.problems(k, rows[k.name], today) for k in mine}
    assert {name: w for name, w in wrong.items() if w} == {}, rows


# One kit for each affinity of MP2 (D-198): the fewest elite wins in the 200-seed report among those that also
# hold at seeds 1 to 20. Skydancer wins fewer, but not 75 % of 20.
PUSHED = {
    "shadow": "Terror, Common",
    "wind": "Breath-taker",
    "storm": "First Strike, Common",
    "stone": "Statue-maker",
    "iron": "Lodestone, Common",
    "growth": "Seed-sower, Common",
    "beast": "Many-shapes",
    "light": "Judge, Common",
    "life": "Burden-bearer, Common",
    "death": "Reaper, Common",
    "flame": "Smelter, Common",
    "mind": "Illusionist, Common",
    "song": "Lullabist, Common",
    "binding": "Jinx-layer, Common",
    "space": "Exiler",
    "blood": "Blood-payer",
}


@pytest.mark.parametrize("affinity", sorted(PUSHED))  # One test each, so `-n auto` can share them out.
def test_one_kit_for_each_affinity(kits: Any, affinity: str) -> None:
    (kit,) = (k for k in kits.KITS if k.name == PUSHED[affinity])
    (today,) = (k for k in kits.KITS if k.affinity == affinity and k.today)
    assert kit.affinity == affinity
    rules = kits.bench.load_rules()
    row, before = (kits.measure(rules, k, SEEDS) for k in (kit, today))
    assert kits.problems(kit, row, before) == [], row


def test_a_weak_kit_is_named(kits: Any) -> None:
    rack = next(k for k in kits.KITS if k.name == "Icicle Rack")
    row = dict.fromkeys(kits.COLUMNS, 0.5)
    assert kits.problems(rack, row, row) == [
        "wins 50% of standard, under 75%",
        "wins 50% of minions, under 75%",
        "wins 50% of elite, under 75%",
        "beats its affinity's today row in nothing",
    ]
    better = {**row, "standard": 0.75, "minions": 0.75, "elite": 0.76}
    assert kits.problems(rack, better, {**better, "elite": 0.75}) == []


@pytest.mark.parametrize("name", ["Raiser", "Raiser, Common"])
def test_a_kit_that_needs_a_fallen_foe_is_held_in_a_crowd(kits: Any, name: str) -> None:
    """MP2.S11 (D-198): against four minions a raised corpse shows what it does; alone it never rises."""
    (kit,) = (k for k in kits.KITS if k.name == name)
    (today,) = (k for k in kits.KITS if k.affinity == "death" and k.today)
    rules = kits.bench.load_rules()
    row, before = (kits.measure(rules, k, SEEDS) for k in (kit, today))
    assert row["crowd"] > before["crowd"] and kits.problems(kit, row, before) == [], (row, before)
    level = {**dict.fromkeys(kits.COLUMNS, 0.9), "crowd": 0.9}
    assert kits.problems(kit, level, level) == ["beats its affinity's today row in nothing"]
    assert kits.problems(kit, {**level, "crowd": 0.91}, level) == []

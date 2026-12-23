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
    assert set(rows) == {"Frost today", "Icebreaker", "Icicle Rack", "Long Freeze"}
    frost = [k for k in kits.KITS if k.name in rows]
    wrong = {k.name: kits.problems(k, rows[k.name], rows["Frost today"]) for k in frost}
    assert wrong["Icebreaker"] == wrong["Long Freeze"] == [], rows
    # The Icicle Rack's one lead over today is about 2 points against an elite (1,000 seeds), too small for 20
    # seeds to show, so only its wins are held here; the 200-seed report holds the rest.
    assert [w for w in wrong["Icicle Rack"] if w.startswith("wins")] == [], rows


def test_water_and_spirit_kits_hold(kits: Any) -> None:
    rules = kits.bench.load_rules()
    mine = [k for k in kits.KITS if k.affinity in ("tide", "spirit") and not k.aside]
    rows = {k.name: kits.measure(rules, k, SEEDS) for k in mine}
    today = {k.affinity: rows[k.name] for k in mine if k.today}
    assert set(today) == {"tide", "spirit"} and len(mine) == 13
    wrong = {k.name: kits.problems(k, rows[k.name], today[k.affinity]) for k in mine}
    assert {name: w for name, w in wrong.items() if w} == {}, rows


# One kit for each affinity of MP2 (D-198): the fewest elite wins in the 200-seed report among those that also
# hold at seeds 1 to 20. Skydancer wins fewer, but not 75 % of 20.
PUSHED = {"shadow": "Terror, Common", "wind": "Breath-taker"}


def test_one_kit_for_each_affinity(kits: Any) -> None:
    rules = kits.bench.load_rules()
    named = {k.name: k for k in kits.KITS}
    assert {named[name].affinity: name for name in PUSHED.values()} == PUSHED
    for affinity, name in PUSHED.items():
        (today,) = (k for k in kits.KITS if k.affinity == affinity and k.today)
        row, before = (kits.measure(rules, k, SEEDS) for k in (named[name], today))
        assert kits.problems(named[name], row, before) == [], (name, row)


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

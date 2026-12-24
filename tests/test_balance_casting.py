"""The balance report of spells cast over two turns plays every one of them, both ways (MF5.S1, D-210)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.mark.usefixtures("uncounted")
def test_d210_the_report_casts_every_long_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("balance_sim", "balance_kits", "balance_casting"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    found: Any = importlib.import_module("balance_casting")
    rules = found.bench.load_rules()
    assert set(found.SPELLS) == {s.id for s in rules.data.skills if s.long is not None}
    monkeypatch.setattr(found, "FIGHTS", {"2 standard": ("standard",) * 2})
    short, *_, ambush = found.WAYS
    for spell in found.SPELLS:
        got = found.measure(rules, spell, 2, (short, ambush))
        assert got[short.name]["2 standard"]["landed"] == 0 < got[ambush.name]["2 standard"]["landed"]


def test_d210_a_spell_outside_the_target_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    found: Any = importlib.import_module("balance_casting")
    monkeypatch.setattr(found, "FIGHTS", {"near": (), "strong": (), "weak": ()})

    def wins(near: float, strong: float, weak: float) -> dict[str, Any]:
        return {"near": {"win": near}, "strong": {"win": strong}, "weak": {"win": weak}}

    ways = {w.name: wins(0.5, 0.5, 0.5) for w in found.WAYS}
    for way in found.WAYS:
        if way.long == "worth":
            ways[way.name] = wins(0.54, 0.6, 0.4) if way.hold else wins(0.1, 0.1, 0.1)
    assert found.over(ways) == ["strong +10%", "weak -10%"]

"""The balance report of the rarer abilities about time and ground uses every one of them (MF4.S3, D-208)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.mark.usefixtures("uncounted")
def test_d208_the_report_uses_all_nine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("balance_sim", "balance_kits", "balance_talents", "balance_rare_field"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    found: Any = importlib.import_module("balance_rare_field")
    rules = found.bench.load_rules()
    assert {a for a, *_ in found.ABILITIES} == set(found.rare_field.HANDLERS)
    assert found.every(rules, "falling_star") == 7 and found.every(rules, "spell_trigger") == 1
    monkeypatch.setattr(found.talents, "FIGHTS", found.talents.FIGHTS[1:2])
    used = []
    real = found.use_free

    def watched(sim: Any, ability: str, **args: str) -> None:
        real(sim, ability, **args)
        used.append(ability)

    monkeypatch.setattr(found, "use_free", watched)
    for ability, before, args, says in found.ABILITIES:
        found.measure(rules, found.Row(ability, "Mind", False, before, tuple(args.items()), says), 1)
    assert used == [a for a, *_ in found.ABILITIES]
